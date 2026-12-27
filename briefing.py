"""The morning briefing: the date, the weather (Open-Meteo, no key), your calendar (its private iCal address), reminders and headlines."""
import datetime as dt
import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import news
import prefs

GEO, SKY = "https://geocoding-api.open-meteo.com/v1/search?", "https://api.open-meteo.com/v1/forecast?"
CODES = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "foggy", 48: "foggy", 51: "drizzle", 53: "drizzle", 55: "drizzle", 56: "freezing drizzle", 57: "freezing drizzle", 61: "light rain", 63: "rain",
         65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow", 80: "showers", 81: "showers", 82: "heavy showers", 85: "snow showers", 86: "snow showers", 95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with hail"}
WEEK = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, url):
        return super().redirect_request(req, fp, code, msg, headers, url) if url.startswith("https://") else None


_web = urllib.request.build_opener(_HttpsOnly)


def fetch(url):
    with _web.open(urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"}), timeout=15) as r:
        return r.read(12_000_000)


# ---- weather --------------------------------------------------------------------------
def place(city):
    name, _, region = city.partition(",")
    got = json.loads(fetch(GEO + urllib.parse.urlencode({"name": name.strip(), "count": 10}))).get("results") or []
    region = region.strip().lower()
    STATE = {"nv": "nevada", "ca": "california", "tx": "texas", "ny": "new york", "fl": "florida", "hi": "hawaii", "wa": "washington", "az": "arizona", "uk": "united kingdom", "usa": "united states"}
    fits = [g for g in got if region and STATE.get(region, region) in f"{g.get('admin1', '')} {g.get('country', '')}".lower()]
    if not got or (region and not fits):
        return None
    g = (fits or got)[0]
    return {"name": g["name"], "where": ", ".join(x for x in (g["name"], g.get("admin1"), g.get("country")) if x), "lat": g["latitude"], "lon": g["longitude"], "us": g.get("country_code") == "US"}


def weather(p):
    r = json.loads(fetch(SKY + urllib.parse.urlencode({"latitude": p["lat"], "longitude": p["lon"], "timezone": "auto", "forecast_days": 1, "current": "temperature_2m,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max", "temperature_unit": "fahrenheit" if p["us"] else "celsius"})))
    d = r["daily"]
    rain = d["precipitation_probability_max"][0]
    return f"In {p['name']} it is {round(r['current']['temperature_2m'])} degrees and {CODES.get(r['current']['weather_code'], 'changeable')}, with a high of {round(d['temperature_2m_max'][0])} and a low of {round(d['temperature_2m_min'][0])}" + \
        (f", and a {round(rain)} percent chance of rain." if rain and rain >= 20 else ".")


# ---- calendar: just enough of the iCal format, standard library only ---------------------
def lines(data):
    text = re.sub(r"\r?\n[ \t]", "", data.decode("utf-8", "replace"))
    for row in text.splitlines():
        m = re.match(r"([A-Za-z-]+)((?:;[A-Za-z-]+=(?:\"[^\"]*\"|[^;:]*))*):(.*)$", row)
        if m:
            yield m[1].upper(), {k.upper(): v.strip('"') for k, v in re.findall(r";([A-Za-z-]+)=(\"[^\"]*\"|[^;:]*)", m[2])}, m[3]


def plain(text):
    return prefs.line(re.sub(r"\\([,;\\])", r"\1", re.sub(r"\\[nN]", " ", text)), 150)


def nth(year, month, spec):
    """'2SU' in March: the second Sunday."""
    m = re.fullmatch(r"(-?\d)?([A-Z]{2})", spec)
    n, wd = int(m[1] or 1), WEEK.index(m[2])
    if n > 0:
        first = dt.date(year, month, 1)
        return first + dt.timedelta((wd - first.weekday()) % 7 + 7 * (n - 1))
    last = dt.date(year + month // 12, month % 12 + 1, 1) - dt.timedelta(1)
    return last - dt.timedelta((last.weekday() - wd) % 7 + 7 * (-n - 1))


class Zone:
    """A time zone as the calendar itself describes it; Windows has no list of its own that Python can read."""

    def __init__(self):
        self.parts = []

    def offset(self, at):
        best = None
        for p in self.parts:
            for year in (at.year - 1, at.year):
                start = p["start"]
                if p.get("month"):
                    if year < start.year:
                        continue
                    start = dt.datetime.combine(nth(year, p["month"], p["day"]), start.time())
                if start <= at and (best is None or start > best[0]):
                    best = (start, p["to"])
        return best[1] if best else self.parts[0]["to"] if self.parts else None


def stamp(value, params, zones):
    """(this PC's local time, whole day?)"""
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        return dt.datetime.strptime(value[:8], "%Y%m%d"), True
    at = dt.datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return at.replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None), False
    zone = zones.get(params.get("TZID"))
    off = zone.offset(at) if zone else None
    return (at.replace(tzinfo=dt.timezone(off)).astimezone().replace(tzinfo=None) if off is not None else at), False


def repeats(rule, start, day):
    """Does an event that began on `start` (a date) happen again on `day`?"""
    if day < start:
        return False
    r = dict(x.split("=", 1) for x in rule.upper().split(";") if "=" in x)
    if "UNTIL" in r and day > dt.datetime.strptime(r["UNTIL"][:8], "%Y%m%d").date():
        return False
    step, by, freq = max(1, int(r.get("INTERVAL", 1))), [x for x in r.get("BYDAY", "").split(",") if x], r.get("FREQ")

    def on(d):
        months = (d.year - start.year) * 12 + d.month - start.month
        if freq == "DAILY":
            return (d - start).days % step == 0 and (not by or WEEK[d.weekday()] in by)
        if freq == "WEEKLY":
            weeks = ((d - dt.timedelta(d.weekday())) - (start - dt.timedelta(start.weekday()))).days // 7
            return weeks % step == 0 and WEEK[d.weekday()] in (by or [WEEK[start.weekday()]])
        if freq == "MONTHLY":
            if months % step:
                return False
            if by:
                return any(nth(d.year, d.month, b) == d if re.match(r"-?\d", b) else WEEK[d.weekday()] == b for b in by)
            return d.day in [int(x) for x in r["BYMONTHDAY"].split(",")] if "BYMONTHDAY" in r else d.day == start.day
        return freq == "YEARLY" and (d.month, d.day) == (start.month, start.day) and (d.year - start.year) % step == 0
    if not on(day):
        return False
    if "COUNT" in r:
        return sum(on(start + dt.timedelta(i)) for i in range((day - start).days + 1)) <= int(r["COUNT"])
    return True


def events(data, day):
    """Everything on one day: [(time or None, title)]."""
    if b"BEGIN:VCALENDAR" not in data[:2000]:
        raise ValueError("not a calendar")
    zones, raw, box, part = {}, [], None, None
    for key, params, value in lines(data):
        if key == "BEGIN":
            v = value.upper()
            if v == "VTIMEZONE":
                box = {"zone": Zone()}
            elif v in ("STANDARD", "DAYLIGHT") and box and "zone" in box:
                part = {}
            elif v == "VEVENT":
                box = {"skip": []}
            elif v == "VALARM" and box:
                part = {"alarm": True}
        elif key == "END":
            v = value.upper()
            if v == "VEVENT" and box:
                raw.append(box)
                box = None
            elif v in ("STANDARD", "DAYLIGHT") and part is not None:
                if "start" in part and "to" in part:
                    box["zone"].parts.append(part)
                part = None
            elif v == "VALARM":
                part = None
            elif v == "VTIMEZONE":
                box = None
        elif box is None:
            continue
        elif "zone" in box:
            if key == "TZID":
                zones[value] = box["zone"]
            elif part is not None and key == "DTSTART":
                part["start"] = dt.datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
            elif part is not None and key == "TZOFFSETTO":
                sign = -1 if value[0] == "-" else 1
                part["to"] = sign * dt.timedelta(hours=int(value[1:3]), minutes=int(value[3:5]))
            elif part is not None and key == "RRULE":
                r = dict(x.split("=", 1) for x in value.split(";") if "=" in x)
                if "BYMONTH" in r and "BYDAY" in r:
                    part["month"], part["day"] = int(r["BYMONTH"]), r["BYDAY"]
        elif part is None:
            if key == "EXDATE":
                box["skip"] += [(v, params) for v in value.split(",")]
            elif key in ("DTSTART", "DTEND", "RECURRENCE-ID"):
                box[key] = (value, params)
            elif key in ("SUMMARY", "RRULE", "STATUS", "UID"):
                box[key] = value
    out, moved = [], set()
    for e in raw:
        if "RECURRENCE-ID" in e:
            moved.add((e.get("UID"), stamp(*e["RECURRENCE-ID"], zones)[0].date()))
    for e in raw:
        try:
            if "DTSTART" not in e or e.get("STATUS", "").upper() == "CANCELLED":
                continue
            at, whole = stamp(*e["DTSTART"], zones)
            if e.get("RRULE"):
                if not repeats(e["RRULE"], at.date(), day) or (e.get("UID"), day) in moved or any(stamp(v, p, zones)[0].date() == day for v, p in e["skip"]):
                    continue
            elif whole and "DTEND" in e:
                if not at.date() <= day < max(stamp(*e["DTEND"], zones)[0].date(), at.date() + dt.timedelta(1)):
                    continue
            elif at.date() != day:
                continue
            out.append((None if whole else at.time(), plain(e.get("SUMMARY") or "Something without a name")))
        except (ValueError, KeyError, IndexError, AttributeError):
            continue                                                 # one odd event must not hide the others
    return sorted(out, key=lambda x: (x[0] is not None, x[0] or dt.time()))


def clock(t):
    return t.strftime("%I:%M %p").lstrip("0").replace(":00", "")


class Briefing:
    def __init__(self, store, reminders):
        self.store, self.reminders = store, reminders

    def sky(self):
        p = self.store.get("place")
        if not p:
            return None
        try:
            return weather(p)
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return "I cannot reach the weather office."

    def diary(self, day):
        url = self.store.get("calendar")
        if not url:
            return None
        try:
            got = events(fetch(url), day)
        except (OSError, ValueError):
            return "I cannot read your calendar."
        return "Your calendar is empty today." if not got else f"You have {len(got)} thing{'s' if len(got) != 1 else ''} on your calendar: " + "; ".join((f"{clock(t)}, " if t else "all day, ") + n.rstrip(".") for t, n in got[:8]) + "."

    @staticmethod
    def papers():
        try:
            return [s for s in news.stories("top")[:3]]
        except OSError:
            return None

    def brief(self):
        now = dt.datetime.now()
        with ThreadPoolExecutor(3) as pool:
            sky, diary, papers = pool.submit(self.sky), pool.submit(self.diary, now.date()), pool.submit(self.papers)
            sky, diary, papers = sky.result(), diary.result(), papers.result()
        today = [r for r in self.reminders.upcoming() if dt.date.fromtimestamp(r["at"]) == now.date()]
        parts = [f"Good {'morning' if now.hour < 12 else 'afternoon' if now.hour < 18 else 'evening'}, sir. It is {now:%A}, {now.day} {now:%B}.", sky, diary]
        if today:
            parts.append(f"You asked me for {len(today)} reminder{'s' if len(today) != 1 else ''} today: " + "; ".join(f"{clock(dt.datetime.fromtimestamp(r['at']).time())}, {r['what'] or 'a timer'}" for r in today[:5]) + ".")
        parts.append("In the news. " + " ".join(s["title"].rstrip(".") + ("" if s["title"][-1] in "?!" else ".") for s in papers) if papers else "I cannot reach the newspapers.")
        lack = [n for n, v in (("weather", sky), ("calendar", diary)) if v is None]
        if lack:
            parts.append(f"For the {' and the '.join(lack)}, finish the set-up on the Morning briefing page.")
        return {"ok": True, "parts": [p for p in parts if p], "say": " ".join(p for p in parts if p)}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "now":
            return self.brief()
        if method == "GET" and path == "setup":
            return {"city": (self.store.get("place") or {}).get("where", ""), "calendar": bool(self.store.get("calendar"))}     # the address itself stays here
        if method != "POST":
            return None
        if path == "city":
            city = prefs.line(body.get("city"), 80)
            try:
                p = place(city) if city else None
            except (OSError, ValueError, KeyError):
                return {"ok": False, "say": "I cannot reach the weather office, sir."}
            if city and not p:
                return {"ok": False, "say": f"I do not know a place called {city}, sir."}
            self.store.put(place=p)
            return {"ok": True, "say": f"Saved, sir: {p['where']}." if p else "Removed, sir."}
        if path == "calendar":
            url = re.sub(r"^webcal://", "https://", str(body.get("address") or "").strip())
            if url:
                if not re.match(r"https://[^\s/]+/\S+$", url):
                    return {"ok": False, "say": "That address must start with https, sir."}
                try:
                    events(fetch(url), dt.date.today())
                except (OSError, ValueError):
                    return {"ok": False, "say": "That address did not give me a calendar, sir. It should end in .ics."}
            self.store.put(calendar=url)
            return {"ok": True, "say": "Your calendar is connected, sir." if url else "Your calendar is disconnected, sir."}
        return None
