"""Reminders and timers: "remind me in 20 minutes to check the oven". Kept in reminders.json, so a restart forgets nothing."""
import ctypes
import datetime as dt
import re
import threading
import time
import uuid

import prefs

UNITS = {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600, "day": 86400, "week": 604800}
SMALL = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90}
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
SPAN = r"\d+(?:\.\d+)?\s*(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)\b"
SPANS = rf"{SPAN}(?:\s*(?:,|and)?\s*{SPAN})*"
CLOCK = r"(?:(?P<h>\d{1,2})(?:[:.](?P<m>\d\d))?\s*(?P<ap>[ap]\.?\s?m\b\.?)?(?:\s*o'?clock)?(?P<part>\s+(?:in the (?:morning|afternoon|evening)|at night))?|(?P<word>noon|midday|midnight))"
DAY = r"(?:(?:on |next |this )?(?P<day>today|tonight|tomorrow(?: (?:morning|afternoon|evening|night))?|" + "|".join(DAYS) + r"))"
SHARP = CLOCK.replace("(?:(?P<h>", "(?:(?=\\d{1,2}[:.]\\d\\d|\\d{1,2}\\s*[ap]\\.?\\s?m\\b)(?P<h>", 1)      # "3pm" and "5:30" are times without an "at"
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH = r"(?P<mon>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
DATES = [re.compile(r"\b(?:on\s+)?(?:(?:" + "|".join(DAYS) + r")\s*,?\s+)?(?:the\s+)?" + p, re.I) for p in (
    rf"{MONTH}\s+(?:the\s+)?(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\b(?![:.]\d)(?:\s*,?\s+(?P<y>20\d\d)\b)?", rf"(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{MONTH}(?!\w|\s+(?:be|have|need|not)\b)(?:\s*,?\s+(?P<y>20\d\d)\b)?", r"(?P<m>\d{1,2})/(?P<d>\d{1,2})(?:/(?P<y>\d{4}|\d\d))?\b(?!/)")]
SURE = DAY.replace("(?:on |next |this )?(?P<day>today", "(?:(?=on |next |this |today|tonight|tomorrow)(?:on |next |this )?)(?P<day>today", 1)
WHENS = [re.compile(p, re.I) for p in (rf"\b(?:in|after)\s+(?P<span>{SPANS})", rf"\b{DAY}\s*,?\s*(?:at|by|around)?\s+{CLOCK}(?!\d)", rf"\b(?:at|by|around)\s+{CLOCK}(?!\d)\s+{DAY}", rf"\b{SHARP}(?!\d)\s+{DAY}",
    rf"\b{SURE}\b(?P<gap>.*?)\b(?:at|by|around)\s+{CLOCK}(?!\d)", rf"\b(?:at|by|around)\s+{CLOCK}(?!\d)(?P<gap>.*?)\b{SURE}\b", rf"\b{SURE}\b(?P<gap>.*?)\b{SHARP}(?!\d)", rf"\b{SHARP}(?!\d)(?P<gap>.*?)\b{SURE}\b",
    rf"\b(?:at|by|around)\s+{CLOCK}(?!\d)", rf"\b{SHARP}(?!\d)", rf"\b{DAY}\b", rf"\bfor\s+(?P<span>{SPANS})", rf"(?P<span>{SPANS})")]


def digits(text):
    """'twenty five minutes' -> '25 minutes', 'half an hour' -> '30 minutes'."""
    t = " ".join(str(text or "").replace("\u2019", "'").split())
    for a, b in ((r"\b(?:a |one )?quarter of an hour\b", "15 minutes"), (r"\b(?:an|one|1) hour and a half\b", "90 minutes"), (r"\b(?:three quarters of an hour)\b", "45 minutes"), (r"\bhalf an? hour\b", "30 minutes"),
                 (r"\b(?:a )?couple of (?=second|minute|hour|day|week)", "2 "), (r"\ban? (?=(?:second|minute|hour|day|week)\b)", "1 ")):
        t = re.sub(a, b, t, flags=re.I)
    small = "|".join(sorted(SMALL, key=len, reverse=True))
    t = re.sub(rf"\b({'|'.join(TENS)})(?:[ -]({small}))?\b(?=[ -]*(?:second|sec|minute|min|hour|hr|day|week|o'clock|[ap]\.?m))", lambda m: str(TENS[m[1].lower()] + SMALL.get((m[2] or "zero").lower(), 0)), t, flags=re.I)
    t = re.sub(rf"\b({small})\b(?=[ -]+(?:and a half )?(?:second|sec|minute|min|hour|hr|day|week|o'clock|[ap]\.?m))", lambda m: str(SMALL[m[1].lower()]), t, flags=re.I)
    t = re.sub(rf"\b(at|by|around) ({small})\b", lambda m: f"{m[1]} {SMALL[m[2].lower()]}", t, flags=re.I)
    return re.sub(r"\b(\d+) and a half (?=hour|minute|day)", r"\1.5 ", t, flags=re.I)


def when(text, now=None):
    """(time, the words left over) or (None, the text)."""
    now, t = now or dt.datetime.now(), digits(text)
    for rx in DATES:                                                 # "December 26 at 3pm", "12/26", "the 5th of May"
        m = rx.search(t)
        if m:
            g = m.groupdict()
            month, year = MONTHS.index(g["mon"][:3].lower()) + 1 if g.get("mon") else int(g["m"]), int(g["y"] or now.year)
            try:
                on = dt.date(year + 2000 if year < 100 else year, month, int(g["d"]))
                if on < now.date() and not g["y"]:
                    on = on.replace(year=on.year + 1)
            except ValueError:
                return None, t
            eve = dt.datetime.combine(on - dt.timedelta(1), dt.time())
            at, rest = when(t[:m.start()] + " tomorrow " + t[m.end():], eve)      # that day is the tomorrow of the day before
            return (at, rest) if at and at > now and (at - now).days <= 366 else (None, t)
    for rx in WHENS:
        m = rx.search(t)
        if not m:
            continue
        g = m.groupdict()
        rest = t[:m.start()] + " " + (g.get("gap") or "") + " " + t[m.end():]
        if g.get("span"):
            secs = sum(float(n) * UNITS[u.lower().rstrip("s")] for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*([a-z]+)", g["span"], re.I))
            if not 1 <= secs <= 366 * 86400:
                return None, t
            return now + dt.timedelta(seconds=secs), rest
        day, ap = (g.get("day") or "").lower(), (g.get("ap") or "").lower()[:1]
        part = (g.get("part") or "").lower() + " " + day
        base = now.date()
        if day.startswith("tomorrow"):
            base += dt.timedelta(1)
        elif day in DAYS:
            base += dt.timedelta((DAYS.index(day) - now.weekday()) % 7 or 7)
        if g.get("word"):
            h, mins = (0 if g["word"].lower() == "midnight" else 12), 0
            if h == 0:
                base += dt.timedelta(1)
        elif g.get("h"):
            h, mins = int(g["h"]), int(g["m"] or 0)
            if h > 23 or mins > 59 or (ap and not 1 <= h <= 12):
                return None, t
            if ap or re.search("morning|afternoon|evening|night", part):
                pm = ap == "p" or (not ap and re.search("afternoon|evening|night", part))
                h = h % 12 + (12 if pm else 0) if h <= 12 else h
            elif 1 <= h <= 12:
                if day in ("", "today"):                             # "at 5": whichever 5 comes next
                    soon = [dt.datetime.combine(base, dt.time(x, mins)) for x in (h % 12, h % 12 + 12)]
                    h = next((s.hour for s in soon if s > now), h % 12 + (12 if day else 0))
                elif h < 7 or h == 12:
                    h = h % 12 + 12
        else:
            h, mins = 20 if "night" in day or "evening" in day else 14 if "afternoon" in day else 9, 0
        at = dt.datetime.combine(base, dt.time(h, mins))
        if at <= now and not day:
            at += dt.timedelta(1)
        return (at, rest) if at > now else (None, t)
    return None, t


def spoken(at, now=None):
    now = now or dt.datetime.now()
    left = (at - now).total_seconds()
    clock = at.strftime("%I:%M %p").lstrip("0")
    days = (at.date() - now.date()).days
    if left < 5400:
        n = round(left)
        return f"in {n} seconds" if n < 90 and n % 60 else f"in {round(n / 60)} minute{'s' if round(n / 60) != 1 else ''}, at {clock}"
    return f"at {clock}" + ("" if days == 0 else " tomorrow" if days == 1 else f" on {at:%A}" if days < 7 else f" on {at:%A} {at.day} {at:%B}")


def popup(text):
    """A window on top of everything, whether or not Chrome is open."""
    threading.Thread(target=lambda: ctypes.windll.user32.MessageBoxW(0, text, "Jarvis", 0x40 | 0x40000 | 0x10000), daemon=True).start()


class Reminders:
    TICK = 1

    def __init__(self, home):
        self.file, self.lock, self.said = home / "reminders.json", threading.RLock(), []
        self.items = [r for r in prefs.read(self.file, []) if isinstance(r, dict) and {"id", "at", "what", "kind"} <= set(r)]
        self.thread = threading.Thread(target=self.watch, daemon=True)
        self.thread.start()

    def watch(self):
        while True:
            time.sleep(self.TICK)
            try:
                self.fire()
            except Exception:                                        # a full disk must not end every later reminder
                pass

    def fire(self):
        now = time.time()
        with self.lock:
            due = [r for r in self.items if r["at"] <= now]
            if not due:
                return
            self.items = [r for r in self.items if r["at"] > now]
            for r in due:
                late = f" It was due {dt.datetime.fromtimestamp(r['at']):%A at %I:%M %p}." if now - r["at"] > 120 else ""
                line = (f"Your timer is finished, sir{': ' + r['what'] if r['what'] else ''}." if r["kind"] == "timer" else f"A reminder, sir: {r['what']}.") + late
                self.said.append((now, line))
                popup(line)
            prefs.write(self.file, self.items)

    def upcoming(self):
        with self.lock:
            return sorted(self.items, key=lambda r: r["at"])

    def add(self, text, kind):
        if re.search(r"\bevery\s+(?:day|week|month|morning|evening|night|hour|" + "|".join(DAYS) + r"|\d+)", str(text), re.I):
            return {"ok": False, "say": "I cannot repeat a reminder yet, sir. Give me one time and I will keep it."}
        at, what = when(prefs.line(text, prefs.LONG))
        what = re.sub(r"^\W*(?:(?:to|that|about|for|called|me to)\b\s*)?|[\s,.;:]+$", "", " ".join(what.split()), flags=re.I)
        what = re.sub(r"^(?:timer|alarm)\b\W*(?:(?:for|to|called)\b\s*)?", "", what, flags=re.I)
        if not at:
            return {"ok": False, "say": "When, sir? Say for example: in twenty minutes, or tomorrow at nine."}
        if not what and kind != "timer":
            return {"ok": False, "say": "Remind you of what, sir?"}
        item = {"id": uuid.uuid4().hex[:10], "at": at.timestamp(), "what": what, "kind": kind}
        with self.lock:
            if len(self.items) >= 200:
                return {"ok": False, "say": "I am holding two hundred reminders already, sir."}
            prefs.write(self.file, self.items + [item])               # on disk first: a promise he can keep
            self.items.append(item)
        return {"ok": True, "say": f"Timer set, sir. It ends {spoken(at)}." if kind == "timer" else f"I will remind you {spoken(at)}, sir: {what}."}

    def cancel(self, which, kind=""):
        with self.lock:
            pool = [r for r in self.upcoming() if not kind or r["kind"] == kind]
            gone = pool if which == "all" else [r for r in pool if r["id"] == which] or ([r for r in pool if which and which.lower() in r["what"].lower()])
            if which == "" and len(pool) == 1:
                gone = pool
            if not gone:
                return {"ok": False, "say": "There is nothing set, sir." if not pool else "Which one, sir? They are on the Reminders page."}
            prefs.write(self.file, [r for r in self.items if r not in gone])
            self.items = [r for r in self.items if r not in gone]
        return {"ok": True, "say": "Cancelled, sir." if len(gone) == 1 else f"All {len(gone)} cancelled, sir."}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "list":
            got = self.upcoming()
            say = "You have no reminders, sir." if not got else f"You have {len(got)}, sir. " + " ".join(f"{(r['what'] or 'A timer').rstrip('.')}, {spoken(dt.datetime.fromtimestamp(r['at']))}." for r in got[:5])
            return {"items": got, "say": say}
        if method != "POST":
            return None
        if path == "add":
            return self.add(body.get("text"), "timer" if body.get("kind") == "timer" else "reminder")
        if path == "cancel":
            return self.cancel(prefs.line(body.get("which")), prefs.line(body.get("kind")))
        if path == "due":                                            # spoken once, by whichever tab asks first
            with self.lock:
                out, self.said = [t for at, t in self.said if time.time() - at < 120], []
            return {"say": out}
        return None
