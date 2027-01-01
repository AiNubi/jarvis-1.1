"""Offline: briefing, reminders, files and apps, story studio, YouTube, memory and trip. No real pop-up, program, film or web request."""
import datetime as dt

from bench_kit import *
import briefing
import cinema
import finder
import memory
import news
import remind
import sound
import story
import study
import studios
import youtube

pops, launched, made, asked = [], [], [], []
remind.popup, remind.Reminders.TICK = pops.append, .1
news.stories = lambda topic="top", search="": [{"title": "Moon base opens", "link": "https://e.test", "source": "BBC", "at": 0}]
finder.start_menu = lambda: [{"name": "Wondershare Filmora 16", "id": "F.exe"}, {"name": "SimpliGen", "id": "com.simpligen.app"}, {"name": "Notepad", "id": "N"}]
finder.launch = launched.append

SCENES = [{"say": f"Pip hops to hill {i}.", "picture": f"A small green rabbit on hill {i}."} for i in range(1, 5)]
BOX = {"ideas": [{"title": f"Rain Song {i}", "why": "Rain did well."} for i in range(6)]}


def answer(body):
    asked.append(body)
    names = tool_names(body)
    if "story" in names:
        return "story", {"title": "Pip's: Hill?", "cast": "Pip, a small green rabbit.", "scenes": SCENES}
    if "music" in names:
        return "music", {"title": "Kite: Song?", "tags": "bright folk, ukulele", "lyrics": "[Verse]\nA red kite flies up over the hill", "bpm": 900, "key": "H major"}
    return ("ideas", BOX) if "ideas" in names else "NOTES: none\nQuite so, sir."


ZONE = "BEGIN:VTIMEZONE\r\nTZID:New York\r\nBEGIN:DAYLIGHT\r\nTZOFFSETTO:-0400\r\nDTSTART:19700308T020000\r\nRRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU\r\nEND:DAYLIGHT\r\nBEGIN:STANDARD\r\nTZOFFSETTO:-0500\r\nDTSTART:19701101T020000\r\nRRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU\r\nEND:STANDARD\r\nEND:VTIMEZONE\r\n"


def cal(*events):
    return ("BEGIN:VCALENDAR\r\n" + ZONE + "".join("BEGIN:VEVENT\r\n" + "\r\n".join(e) + "\r\nEND:VEVENT\r\n" for e in events) + "END:VCALENDAR\r\n").encode()


FEED = b"""<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom"><title>MyExampleToons</title>
<entry><yt:videoId>abcdefghij1</yt:videoId><title>New one</title><published>2026-12-20T10:00:00+00:00</published><media:group><media:community><media:statistics views="50"/></media:community></media:group></entry>
<entry><yt:videoId>abcdefghij2</yt:videoId><title>The Rabbit</title><published>2026-12-01T10:00:00+00:00</published><media:group><media:community><media:statistics views="1200"/></media:community></media:group></entry></feed>"""
UC = "UC" + "a" * 22


def own_voice():
    import io, wave
    import numpy as np
    import voice
    lines, real = [], (sound.missing, voice.Voice.load)

    class Reader:
        def create(self, text, voice, speed, lang):
            lines.append((text, voice, speed, lang))
            if "broken" in text:
                raise RuntimeError("cannot say it")
            return np.sin(np.arange(int(24000 * max(.5, len(text) / 60))) / 20).astype("f4") * .3, 24000
    w = World(answer)
    v = w.srv.modules["/voice/"]
    eq(w.post("/voice/say", {"text": "Good evening, sir."})["why"], "the settings ask for the Windows voice")
    w.conf["speech"] = {}
    w.write()
    try:
        sound.missing = lambda kind: ["kokoro-v1.0.onnx"]
        got = w.post("/voice/say", {"text": "Good evening, sir."})
        assert got["gone"] and not got["ok"] and not w.get("/voice/state")["own"]           # not installed: the page takes the Windows voice
        sound.missing, voice.Voice.load = lambda kind: [], lambda self: Reader()
        eq(w.get("/voice/state"), {"own": True, "name": "George", "why": ""})
        code, kind, data = v.say("Good evening, sir.")
        with wave.open(io.BytesIO(data)) as f:
            x = np.frombuffer(f.readframes(f.getnframes()), "<i2") / 32768
        assert kind == "audio/wav" and .05 < np.sqrt((x ** 2).mean()) < .11 and abs(x).max() < .96
        eq(lines, [("Good evening, sir.", "bm_george", .92, "en-gb")])
        v.say("Good evening, sir."), eq(len(lines), 1)                                      # kept, not made twice
        assert "gone" not in v.say("a broken line") and v.state()["own"]                     # one bad line does not cost him his voice
        with study._chrome()(1000, 700) as c:
            p = c.page(w.url + "/", SPEECH_STUB + "window.__v = []; addEventListener('jarvis-voice', e => __v.push([e.detail.kind, e.detail.text || '', performance.now()]));")
            p.until("!!(window.Menu && window.Hologram)", 40), p.click(600, 300)
            p.until("__v.some(e => e[0] === 'end')", 10)
            eq(p.js("[__v[0][0], __v[0][1], __said.length]"), ["start", "Hello, sir.", 0])
            p.js("__v = []; window.__done = 0; tell('The first sentence is here, and it is long enough to stand alone. Mr. Hill has the second one, which is also of a good length, sir.').then(() => { __done = 1 }); 0")
            p.until("Hologram.state.talking && Hologram.state.level > .02", 10)               # the hologram moves with him
            eq(p.js("(Ears.free = true, Ears.hear('the first sentence is here', true), Ears.hear('it is long enough to stand', false), [Ears.buffer, Mouth.talking])"), ["", 1])      # he does not answer himself
            p.until("__done === 1", 15)
            eq(p.js("__v.filter(e => e[0] === 'start').map(e => e[1].slice(0, 9))"), ["The first", "Mr. Hill "])
            assert p.js("__v.filter(e => e[0] === 'word').length") > 20 and p.js("__said.length") == 0
            p.until("!Hologram.state.talking && Mouth.talking === 0")
            p.js("await new Promise(r => setTimeout(r, 800)); Ears.hear('what is a comet', true); 0"), eq(p.js("Ears.buffer"), "what is a comet")      # and hears you again afterwards
            p.js("Ears.clear(); __v = []; tell('One rather long sentence that goes on for quite some time so that it can be stopped halfway, sir. And another one that must never be heard at all, sir.'); tell('Nor this one.'); 0")
            p.until("__v.some(e => e[0] === 'word')", 10)
            p.js("Ears.hear('stop', false); 0"), eq(p.js("[Mouth.talking, Hologram.state.talking]"), [0, False])
            p.js("await new Promise(r => setTimeout(r, 2500)); 0"), eq(p.js("[__v.filter(e => e[0] === 'start').length, __v.at(-1)[0], __said.length]"), [1, "end", 0])
            p.js("Ears.clear(); __v = []; tell('One rather long sentence that goes on for quite some time so that it can be stopped halfway, sir.'); 0"), p.until("__v.some(e => e[0] === 'word')", 10)
            eq(p.js("(Ears.hear('how warm will tomorrow get', false), [Mouth.talking, Ears.buffer])"), [0, ""])                      # you talk over him: silent at the first words
            eq(p.js("(Ears.hear('how warm will tomorrow get', true), Ears.buffer)"), "how warm will tomorrow get"), p.js("Ears.clear(); 0")      # and the whole sentence is taken
            eq(p.js("Own.parts('When the first sentence is a long one, he begins with its first half so that you wait less. Then the rest.').length"), 3)
            p.js("tell('This first part is perfectly fine and it is spoken by himself, sir. This part is broken, so the spare voice says it instead, sir.'); 0")
            p.until("__said.length === 1 && Mouth.talking === 0", 15)
            eq(p.js("[__said[0].slice(0, 19), __voice, Own.on]"), ["This part is broken", "Google UK English Male", True])
            sound.missing = lambda kind: ["voices-v1.0.bin"]
            p.js("tell('Gone.'); 0"), p.until("__said.at(-1) === 'Gone.' && Mouth.talking === 0"), eq(p.js("Own.on"), False)
    finally:
        sound.missing, voice.Voice.load = real


def hears():
    w = World(lambda body: "NOTES: none\nJarvis here, sir.")
    with study._chrome()(1400, 860) as c:
        p = c.page(w.url + "/", SPEECH_STUB)
        p.until("!!(window.Menu && Menu.state)", 40), p.click(700, 300), p.until("__said.length === 1 && !Mouth.talking")
        quiet = "!Mouth.talking && performance.now() - Mouth.endedAt > 800"
        p.js("Menu.open('hearing'); 0"), p.until("document.querySelector('#heard')?.textContent.includes('nothing yet')")
        p.until(quiet), p.js("Ears.free = true; Ears.guesses = ['a comment']; Ears.hear('Jarvis what is a comet', true); 0")
        p.until("document.querySelector('#answer').textContent.includes('Jarvis here, sir.') && document.querySelector('#heard').textContent.includes('what is a comet')", 10)
        p.until(quiet, 10), p.js("Menu.shut(); Ears.hear('what did you hear', true); 0")
        p.until("Menu.state.page === 'hearing' && /last heard: .Jarvis what is a comet/.test(document.querySelector('#heard').textContent) && document.querySelector('#sheet').textContent.includes('Chrome also guessed: a comment')", 10)
        eq([p.js(f"INTERRUPT.test({json.dumps(t)})") for t in ("stop", "Jarvis stop", "stop talking", "be quiet", "stop the film", "wait for me")], [True] * 4 + [False] * 2)
        p.until(quiet, 10), p.js("window.__speakMs = 5000; speak('a very long line indeed'); 0"), p.until("Mouth.talking")
        p.js("dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})); 0"), eq(p.js("Mouth.talking"), 0)
        eq(p.errors, [])


def looks():
    w = World(lambda body: "NOTES: none\nA cloud, sir.")
    with study._chrome()(1280, 860) as c:
        p = c.page(w.url + "/?mute=1")
        p.until("!!(window.Hologram && window.Hud && window.Galaxy && window.Icons3D)", 40)
        p.js("Skins.choose('original'); 0")
        seen = lambda *q: p.js("[%s].map(q => { const e = document.querySelector(q); return !!e && e.getClientRects().length > 0 })" % ",".join(json.dumps(x) for x in q))
        def ask(t):
            p.js(f"ask({json.dumps(t)}); 0"), time.sleep(.35)
        eq(seen("#menu", "#reveal"), [True, False])
        wide = p.js("document.querySelector('#dock').getBoundingClientRect().left")
        p.js("document.querySelector('#menu-open').click(); 0"), eq(seen("#menu", "#menu-open", "#bar"), [False, True, True])
        assert p.js("document.querySelector('#dock').getBoundingClientRect().left") < wide, "his words take the room the menu leaves"
        eq(p.js("localStorage.getItem('jarvis-menu')"), "off")
        p.js("Menu.open('notes'); 0"), p.until("Menu.state.page === 'notes' && !document.querySelector('#sheet').hidden")
        eq([seen("#menu"), p.js("document.querySelector('#sheet').getBoundingClientRect().left")], [[False], 16])      # a page opens without it
        ask("show the menu"), eq(seen("#menu"), [True]), ask("Jarvis, hide the menus please"), eq(seen("#menu"), [False])
        p.js("dispatchEvent(new KeyboardEvent('keydown', {key: 'F2'})); 0"), eq(seen("#menu"), [True])
        ask("hide everything"), eq(seen("#menu", "#menu-open", "#bar", "#top", "#status", "#sheet", "#reveal"), [False] * 6 + [True])
        p.until("!document.querySelector('#hologram').hidden && Hologram.state.shown > .3", 20)
        p.js("ask('what is a cloud'); 0"), p.until("document.querySelector('#answer').textContent.includes('A cloud')", 10), eq(seen("#answer", "#bar"), [True, False])      # his answer can still be read
        p.js("dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})); 0"), eq(seen("#menu", "#bar", "#reveal"), [True, True, False])
        ask("hide all"), p.js("document.querySelector('#reveal').click(); 0"), eq(seen("#bar", "#reveal"), [True, False])

        ids = p.js("Hologram.designs.map(d => d.id)")
        eq((len(ids), len(set(ids))), (16, 16))
        ask("show me the holograms"), p.until("Menu.state.page === 'hologram' && document.querySelectorAll('.samples button').length === 16")
        p.until("[...document.querySelectorAll('.samples canvas')].every(c => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 40) if (d[i + 1] + d[i + 2] > 120) n++; return n > 60 })", 45, "every sample to be drawn")
        for d in ("eye", "core"):
            p.js(f"document.querySelector('[data-design={d}]').click(); 0"), eq(p.js("[Hologram.chosen, localStorage.getItem('jarvis-hologram'), document.querySelector('.samples [aria-pressed=true]').dataset.design]"), [d] * 3)
        p.js("Menu.shut(); 0")
        for text, want in (("next hologram", "reactor"), ("switch to the black hole", "hole"), ("change the hologram to the brain", "mind"), ("use the DNA hologram", "helix"), ("show me the globe hologram", "world"), ("turn into a hypercube", "cube")):
            ask(text), eq((text, p.js("Hologram.chosen")), (text, want))
        meant = lambda t: p.js(f"ROUTES.filter(r => ['hologram', 'holograms', 'next hologram', 'hide menu', 'show menu', 'hide all', 'show all'].includes(r.name) && r.pattern.exec({json.dumps(t)})).map(r => r.name).filter(n => n !== 'hologram')")
        eq([t for t in ("simulate a black hole", "tell me about the brain", "what is a hologram", "hide yourself", "show me the news", "check the menus", "make a film about a hologram") if meant(t)], [])
        p.js("Hologram.choose('nonsense'); 0"), eq(p.js("Hologram.chosen"), "cube")
        p.call("Page.reload"), time.sleep(.5), p.until("!!(window.Hologram && window.Hud)", 40), eq(p.js("Hologram.chosen"), "cube")      # remembered
        eq(p.errors, [])
    with study._chrome()(640, 520) as c:                              # as small as his window gets
        p = c.page(w.url + "/?mute=1")
        p.until("!!(window.Hud && window.Icons3D)", 40)
        p.js("Menu.open('hologram'); 0"), p.until("Menu.state.page === 'hologram'")
        eq(p.js("[Menu.shown, document.querySelector('#sheet').getBoundingClientRect().right <= innerWidth]"), [False, True])
        p.js("document.querySelector('#menu-open').click(); 0"), eq(p.js("[Menu.shown, Menu.state.page]"), [True, ""])
        assert p.js("(r => r.bottom <= innerHeight && r.right <= innerWidth)(document.querySelector('#menu').getBoundingClientRect())"), "the menu runs off a small window"
        eq(p.errors, [])


def main():
    w = World(answer)

    def times():
        now = dt.datetime(2026, 12, 25, 11, 0)                       # a Friday
        for said, want, left in (("in twenty minutes to check the oven", (25, 11, 20), "check the oven"), ("to call Ana tomorrow at 9", (26, 9, 0), "call Ana"), ("at 5 p.m. to feed the cat", (25, 17, 0), "feed the cat"),
                                 ("at five to call mom", (25, 17, 0), "call mom"), ("in an hour and a half to leave", (25, 12, 30), "leave"), ("on Monday at 7:30 to run", (28, 7, 30), "run"),
                                 ("to take the bins out tonight", (25, 20, 0), "take the bins out"), ("to buy 3 eggs at 10:15 am", (26, 10, 15), "buy 3 eggs"), ("at midnight to sleep", (26, 0, 0), "sleep"), ("call mom 12/26 at 3pm", (26, 15, 0), "call mom"), ("December 27 at 3pm call mom", (27, 15, 0), "call mom"),
                                 ("call mom 3pm tomorrow", (26, 15, 0), "call mom"), ("tomorrow to call mom at 3pm", (26, 15, 0), "call mom"), ("at 3pm to stretch for 10 minutes", (25, 15, 0), "stretch for 10 minutes"),
                                 ("to pay rent on the 5th of January", (5, 9, 0), "pay rent"), ("5:30 dinner", (25, 17, 30), "dinner"), ("at 5 to buy the Sunday paper", (25, 17, 0), "buy the Sunday paper")):
            at, rest = remind.when(said, now)
            eq((at.day, at.hour, at.minute), want)
            assert left in " ".join(rest.split()), (said, rest)
        for bad in ("to buy milk", "at 27 to sleep", "in 0 minutes to go", "2/30 at 5 to go"):
            eq(remind.when(bad, now)[0], None)

    def reminders():
        r = w.post("/remind/add", {"text": "in 1 second to look up"})
        assert r["ok"] and "look up" in r["say"], r
        end = time.time() + 5
        while not pops and time.time() < end:
            time.sleep(.05)
        eq(pops, ["A reminder, sir: look up."])
        eq((w.post("/remind/due")["say"], w.post("/remind/due")["say"]), (pops, []))      # spoken once only
        assert w.post("/remind/add", {"text": "for ten minutes", "kind": "timer"})["ok"]
        assert w.post("/remind/add", {"text": "tomorrow at 9 to call Ana"})["ok"]
        assert not w.post("/remind/add", {"text": "every day at 9 to stretch"})["ok"] and not w.post("/remind/add", {"text": "to buy milk"})["ok"]
        w.restart()
        eq([x["what"] for x in w.get("/remind/list")["items"]], ["", "call Ana"])          # a restart forgets nothing
        assert w.post("/remind/cancel", {"which": "", "kind": "timer"})["ok"] and w.post("/remind/cancel", {"which": "ana"})["ok"]
        eq((w.get("/remind/list")["items"], len(pops)), ([], 1))

    def files():
        base, real, opened, start = w.tmp / "files", finder.roots, [], os.startfile
        for i, n in enumerate(("a/Cat thumbnail.png", "a/dog thumbnail.png", "b/holiday.mp4", "b/setup thumbnail.exe", "node_modules/thumbnail.png", ".hidden/thumbnail.png")):
            (base / n).parent.mkdir(parents=True, exist_ok=True)
            (base / n).write_bytes(b"x")
            os.utime(base / n, (1e9 + i, 1e9 + i))
        (w.tmp / "secret.txt").write_text("x")
        finder.roots, os.startfile = lambda: [base], opened.append
        try:
            eq([f["name"] for f in w.post("/find/files", {"q": "my latest thumbnail"})["files"]], ["dog thumbnail.png", "Cat thumbnail.png"])
            eq([f["name"] for f in w.post("/find/files", {"q": "the holiday video"})["files"]], ["holiday.mp4"])
            eq(w.post("/find/files", {"q": "zebra"})["files"], [])
            assert w.post("/find/open", {"path": str(base / "a/dog thumbnail.png")})["ok"] and not w.post("/find/open", {"path": str(base / "b/setup thumbnail.exe")})["ok"]
            eq(w.raw("/find/open", {"path": str(w.tmp / "secret.txt")})[0], 400)            # outside the folders he may look in
            eq(w.raw("/find/open", {"path": str(base / "../secret.txt")})[0], 400)
            eq(len(opened), 1)
        finally:
            finder.roots, os.startfile = real, start

    def apps():
        for said in ("Filmora", "wondershare filmora", "simply gen", "SimpliGen app"):
            assert w.post("/find/app", {"name": said})["ok"], said
        eq(launched, ["F.exe", "F.exe", "com.simpligen.app", "com.simpligen.app"])
        r = w.post("/find/app", {"name": "OBS"})
        assert not r["ok"] and "no program called OBS" in r["say"] and len(launched) == 4, r

    def calendar():
        day = dt.date(2026, 12, 25)
        data = cal(["UID:1", "DTSTART;TZID=New York:20261204T090000", "RRULE:FREQ=WEEKLY;BYDAY=FR", "SUMMARY:Weekly\\, call"], ["UID:2", "DTSTART;VALUE=DATE:20261224", "DTEND;VALUE=DATE:20261227", "SUMMARY:Holi", " day"],
                   ["UID:3", "DTSTART:20261227T090000Z", "SUMMARY:Later"], ["UID:4", "DTSTART;VALUE=DATE:20261225", "STATUS:CANCELLED", "SUMMARY:Off"],
                   ["UID:5", "DTSTART;TZID=New York:20261211T100000", "RRULE:FREQ=WEEKLY;COUNT=2", "SUMMARY:Finished"], ["UID:6", "DTSTART;TZID=New York:20261218T100000", "RRULE:FREQ=WEEKLY", "EXDATE;TZID=New York:20261225T100000", "SUMMARY:Skipped"])
        got = briefing.events(data, day)
        nine = dt.datetime(2026, 12, 25, 14, tzinfo=dt.timezone.utc).astimezone()             # nine in New York, on this PC's clock
        eq(got, [(None, "Holiday"), (nine.time().replace(tzinfo=None), "Weekly, call")])
        z = briefing.Zone()
        z.parts = [{"start": dt.datetime(1970, 3, 8, 2), "to": 1, "month": 3, "day": "2SU"}, {"start": dt.datetime(1970, 11, 1, 2), "to": 2, "month": 11, "day": "1SU"}]
        eq([z.offset(dt.datetime(2026, m, 15)) for m in (1, 7, 12)], [2, 1, 2])

    def morning():
        real, seen = briefing.fetch, []

        def fake(url):
            seen.append(url)
            if "geocoding" in url:
                return json.dumps({"results": [{"name": "Las Vegas", "admin1": "New Mexico", "country": "United States", "country_code": "US", "latitude": 1, "longitude": 2}, {"name": "Las Vegas", "admin1": "Nevada", "country": "United States", "country_code": "US", "latitude": 3, "longitude": 4}]}).encode()
            if "forecast" in url:
                return json.dumps({"current": {"temperature_2m": 47.4, "weather_code": 0}, "daily": {"weather_code": [0], "temperature_2m_max": [53], "temperature_2m_min": [30], "precipitation_probability_max": [40]}}).encode()
            return cal(["DTSTART;VALUE=DATE:" + dt.date.today().strftime("%Y%m%d"), "SUMMARY:Dentist"]) if url.endswith(".ics") else b"<html>"
        briefing.fetch = fake
        try:
            assert "finish the set-up" in w.get("/brief/now")["say"]
            assert "Nevada" in w.post("/brief/city", {"city": "Las Vegas, NV"})["say"]
            assert not w.post("/brief/calendar", {"address": "http://x.test/a.ics"})["ok"] and not w.post("/brief/calendar", {"address": "https://x.test/page"})["ok"]
            assert w.post("/brief/calendar", {"address": "https://x.test/SECRETADDRESS.ics"})["ok"]
            say = w.get("/brief/now")["say"]
            for part in ("47 degrees and clear", "40 percent chance of rain", "all day, Dentist", "Moon base opens"):
                assert part in say, (part, say)
            assert b"SECRETADDRESS" not in w.raw("/brief/setup")[2] and w.get("/brief/setup")["calendar"]
            eq(w.raw("/settings.json")[0], 404)
        finally:
            briefing.fetch = real

    def remembers():
        r = w.post("/remember", {"text": "my dog is called Biscuit"})
        eq(r["node"]["group"], "about me")
        eq(w.post("/remember", {"text": "The finish window is 900"})["node"]["group"], "captures")
        w.post("/chat", {"message": "suggest a present", "session": "new"})
        assert "Biscuit" in json.dumps(asked[-1]["system"]), "a fact must reach every new chat"
        assert w.post("/memory/trip", {"name": "Las Vegas", "leave": "2099-01-02", "back": "2099-01-05", "flight": "Test Air 12 at 9:40", "hotel": "The Test"})["ok"]
        assert not w.post("/memory/trip", {"name": "x", "leave": "2099-01-05", "back": "2099-01-02"})["ok"]
        w.post("/chat", {"message": "when do I fly", "session": "new"})
        assert "Test Air 12" in json.dumps(asked[-1]["system"])
        assert "Test Air 12" in w.get("/memory/trip")["say"]
        assert w.post("/memory/trip", {"name": "Vegas", "flight": "Test Air 13"})["ok"]
        eq([p.name for p in (w.tmp / "notes" / "trip").iterdir()], ["Vegas.md"])
        f = w.get("/memory/facts")["facts"]
        eq([x["text"] for x in f], ["my dog is called Biscuit"])
        assert not w.post("/memory/forget", {"file": "../config.json"})["ok"] and not w.post("/memory/forget", {"file": "Company/Staff Rota.md"})["ok"]
        assert w.post("/memory/forget", {"file": f[0]["file"]})["ok"] and len(list((w.tmp / "forgotten").iterdir())) == 1
        w.post("/chat", {"message": "suggest a present", "session": "newer"})
        assert "Biscuit" not in json.dumps(asked[-1]["system"])

    def tube():
        real, seen = youtube.fetch, []

        def fake(url):
            seen.append(url)
            return FEED if "feeds" in url else f'<link rel="canonical" href="https://www.youtube.com/channel/{UC}">'.encode()
        youtube.fetch = fake
        try:
            assert w.post("/youtube/stats")["none"]
            assert not w.post("/youtube/add", {"address": "https://evil.test/@x"})["ok"] and not seen
            assert w.post("/youtube/add", {"address": "https://www.youtube.com/@MyExampleToons/videos"})["ok"]
            eq(seen[0], "https://www.youtube.com/@MyExampleToons")
            say = w.post("/youtube/stats", {"which": "my example toons"})["say"]
            assert "1,250 views" in say and "The Rabbit, with 1,200" in say, say
            r = w.post("/youtube/ideas")
            eq(len(r["ideas"]), 5)
            assert "The Rabbit | 1200 views" in user_text(asked[-1])
        finally:
            youtube.fetch = real

    def stories():
        lt, joined = studios.STUDIOS["ltx"], []

        def film(self, cam, job, prompt, vertical, limit):
            if len(made) == 2 and not joined:
                made.append("broken")
                raise studios.StudioError("The graphics card ran out of memory, sir.")
            made.append(prompt)
            cam.path(job["id"], "mp4").write_bytes(b"clip")

        def join(out, clips):
            joined.append([p.name for p in clips])
            out.write_bytes(b"film")
        real = type(lt).film, type(lt).ready, story.join, cinema.DOWNLOADS
        type(lt).film, type(lt).ready, story.join, cinema.DOWNLOADS = film, lambda self: None, join, w.tmp
        try:
            r = w.post("/story/write", {"idea": "a shy rabbit", "scenes": 4})
            sid = r["story"]["id"]
            eq(len(r["story"]["scenes"]), 4)
            assert w.post("/story/save", {"id": sid})["ok"]
            text = (w.tmp / "Pip's Hill - script.txt").read_text(encoding="utf-8")
            assert "Pip hops to hill 4." in text and "green rabbit" not in text, text          # only what is read aloud

            def go():
                job, end = w.post("/story/film", {"id": sid})["job"], time.time() + 8
                while (s := w.get("/sim/shotjob?id=" + job))["status"] == "running" and time.time() < end:
                    time.sleep(.05)
                return s
            s = go()
            eq((s["status"], w.get("/story/list")["stories"][0]["clips"]), ("error", 2))
            joined.append("retry")
            s = go()
            eq((s["status"], joined[1:], len(made)), ("done", [["0.mp4", "1.mp4", "2.mp4", "3.mp4"]], 5))      # the two finished scenes were not made again
            assert all("green rabbit" in p for p in made if p != "broken")
            eq(w.get("/story/list")["stories"][0]["film"], s["film"]["id"])
            eq(w.raw("/sim/film/" + s["film"]["id"])[2], b"film")
        finally:
            type(lt).film, type(lt).ready, story.join, cinema.DOWNLOADS = real

    def sounds():
        real = sound.missing, sound.Music.film, sound.speak, sound.effect, cinema.DOWNLOADS
        plans, hold = [], []

        def film(self, cam, job, plan, vertical, limit):
            plans.append((self.NAME, plan))
            json.dumps(self.graph(plan, False, "x"))
            while hold and not job["stop"]:
                time.sleep(.02)
            if job["stop"]:
                raise studios.Cancelled
            if "break" in plan["tags"]:
                raise studios.StudioError("The local film studio stopped, sir.")
            cam.path(job["id"], self.EXT).write_bytes(b"0123456789")

        def go(**body):
            r, end = w.post("/sound/make", body), time.time() + 8
            assert r["ok"], r
            while (j := w.get("/sound/state")["job"])["status"] == "running" and time.time() < end:
                time.sleep(.03)
            return j
        def effect(job, text, secs, out):
            plans.append(("effects", text, secs))
            while hold and not job["stop"]:
                time.sleep(.02)
            if job["stop"]:
                raise studios.Cancelled
            if "break" in text:
                raise studios.StudioError("The local film studio stopped, sir.")
            out.write_bytes(b"RIFF")
        sound.effect = effect
        sound.missing, sound.Music.film, sound.speak, cinema.DOWNLOADS = lambda kind: [], film, lambda job, text, voice, speed, out: (plans.append((voice, text, speed)), out.write_bytes(b"RIFF")), w.tmp
        try:
            eq(go(kind="song", text="a two minute song about a red kite")["status"], "done")
            name, plan = plans[-1]
            eq((name, plan["seconds"], plan["bpm"], plan["key"], plan["title"]), ("music", 120, 220, "C major", "Kite: Song?"))      # what the brain gets wrong is put right
            assert "red kite" in plan["lyrics"]
            go(kind="music", text="soft piano", seconds=9999)
            eq((plans[-1][1]["seconds"], plans[-1][1]["lyrics"]), (240, "[Instrumental]"))
            go(kind="song", text="my song", lyrics="These are my own words, sir")
            eq(plans[-1][1]["lyrics"], "These are my own words, sir")
            go(kind="effect", text="rain on a roof")
            eq(plans[-1], ("effects", "rain on a roof", 5))
            go(kind="voice", text="Hello there.", voice="nobody", speed=99)
            eq(plans[-1], ("bm_george", "Hello there.", 1))
            j = go(kind="effect", text="break it")
            eq((j["status"], j["say"]), ("error", "The local sound studio stopped, sir."))
            have = w.get("/sound/state")["sounds"]
            eq([s["kind"] for s in have], ["voice", "effect", "song", "music", "song"])
            song = have[-1]["id"]
            eq(w.raw("/sound/play/" + song)[2], b"0123456789")
            eq([w.post("/sound/save", {"id": song})["ok"], (w.tmp / "Kite Song.mp3").read_bytes()], [True, b"0123456789"])
            assert not w.post("/sound/save", {"id": "../../config"})["ok"]
            hold.append(1)
            assert w.post("/sound/make", {"kind": "effect", "text": "wind"})["ok"]
            assert "One thing" in w.post("/sound/make", {"kind": "voice", "text": "Hi"})["say"]                 # one at a time
            assert w.post("/sound/stop")["ok"]
            end = time.time() + 5
            while w.get("/sound/state")["job"]["status"] == "running" and time.time() < end:
                time.sleep(.03)
            eq((w.get("/sound/state")["job"]["status"], len(w.get("/sound/state")["sounds"])), ("stopped", 5))
            for bad in ({"kind": "x", "text": "a"}, {"kind": "song", "text": " "}, {"kind": "effect", "text": "a" * 12001}):
                assert not w.post("/sound/make", bad)["ok"]
            sound.missing = lambda kind: ["model"]
            assert "not on this PC" in w.post("/sound/make", {"kind": "music", "text": "a"})["say"]
        finally:
            sound.missing, sound.Music.film, sound.speak, sound.effect, cinema.DOWNLOADS = real

    def recordings():
        import base64
        import recorder
        post, real, b64 = w.post, (recorder.Recorder.tidy, cinema.DOWNLOADS), lambda b: base64.b64encode(b).decode()
        recorder.Recorder.tidy, cinema.DOWNLOADS = lambda self, r: None, w.tmp
        rec = w.srv.modules["/record/"]
        try:
            r = post("/record/start", {"kind": "voice", "ext": "m4a"})
            assert r["ok"] and w.srv.modules["/update/"].busy()                                     # no restart in the middle
            assert "already" in post("/record/start", {"kind": "screen", "ext": "mp4"})["say"]
            assert post("/record/piece", {"id": r["id"], "n": 0, "data": b64(b"0123")})["ok"]
            assert not post("/record/piece", {"id": r["id"], "n": 0, "data": b64(b"0123")})["ok"]          # never twice
            assert post("/record/piece", {"id": r["id"], "n": 1, "data": b64(b"456789")})["ok"]
            assert post("/record/hold", {"on": True})["paused"] and post("/record/beat", {"id": r["id"]})["pause"]
            held = rec.ran()
            time.sleep(.15)
            eq(rec.ran(), held)                                      # the clock stands still while he is paused
            assert not post("/record/hold", {"on": False})["paused"] and rec.ran() >= held
            assert not post("/record/beat", {"id": r["id"]})["stop"] and post("/record/halt")["ok"] and post("/record/beat", {"id": r["id"]})["stop"]
            post("/window/film", {"on": True})
            assert recorder.window.memory()["film"] and not recorder.window.loose()                         # a video at full size is left whole
            post("/window/film", {"on": False})
            assert not recorder.window.memory()["film"]
            assert not (recorder.window.PROFILE / "recording.json").exists()                                 # only his own window asks for the bar
            eq(w.get("/record/state")["recordings"], [])
            assert post("/record/end", {"id": r["id"], "secs": 2.4})["ok"] and not w.srv.modules["/update/"].busy()
            have = w.get("/record/state")["recordings"]
            eq([(x["kind"], x["secs"], x["size"]) for x in have], [("voice", 2, 10)])
            eq(w.raw("/record/play/" + r["id"])[2], b"0123456789")
            code, _, data, more = rec.handle("GET", "play/" + r["id"], {}, None, {"Range": "bytes=4-6"})
            eq((code, data, more["Content-Range"]), (206, b"456", "bytes 4-6/10"))
            eq(rec.handle("GET", "play/" + r["id"], {}, None, {"Range": "bytes=99-"})[0], 416)
            assert post("/record/save", {"id": r["id"]})["ok"] and (w.tmp / (have[0]["title"] + ".m4a")).read_bytes() == b"0123456789"
            s = post("/record/start", {"kind": "screen", "ext": "mp4"})
            post("/record/piece", {"id": s["id"], "n": 0, "data": b64(b"half")})
            again = recorder.Recorder(w.srv.modules["/sim/"])                                        # the PC went off in the middle
            eq([(x["kind"], x.get("cut")) for x in again.all()], [("screen", True), ("voice", None)])
            rec.live = None
            for bad in ({"kind": "screen", "ext": "exe"}, {"kind": "x", "ext": "mp4"}):
                assert not post("/record/start", bad)["ok"]
            assert not post("/record/delete", {"id": "../../config"})["ok"]
            assert post("/record/delete", {"id": s["id"]})["ok"] and not list(rec.dir.glob(s["id"] + "*"))
        finally:
            recorder.Recorder.tidy, cinema.DOWNLOADS = real

    def page():
        n = len(launched)
        with study._chrome()(1280, 860) as c:
            p = c.page(w.url + "/?mute=1")
            p.until("!!(window.Menu && window.Lab && window.Bench && window.Galaxy && window.Icons3D)", 40)
            p.js("Skins.choose('original'); 0")                         # the first look keeps its promise: no outlines
            for x in ("briefing", "reminders", "finder", "story", "youtube", "memory", "trip", "health", "web", "sound", "fun", "record", "hearing"):
                p.js(f"document.querySelector('#menu [data-page={x}]').click(); 0")
                p.until(f"Menu.state.page === '{x}' && !document.querySelector('#sheet').hidden && !!document.querySelector('#sheet h2')")
                eq(p.js("""[...document.querySelectorAll('*')].filter(e => { const c = getComputedStyle(e); return ['Top', 'Left', 'Right', 'Bottom'].some(s => parseFloat(c['border' + s + 'Width']) && c['border' + s + 'Color'] !== 'rgba(0, 0, 0, 0)')
                    || c.outlineStyle !== 'none' && parseFloat(c.outlineWidth) }).map(e => e.tagName + '#' + e.id)"""), [])                      # no outlines, not even around what has the keyboard

            def lists():                                              # they stay open whatever happens to the window, until something is chosen
                page = lambda x: (p.js(f"Menu.open('{x}'); 0"), p.until(f"Menu.state.page === '{x}' && !!document.querySelector('#sheet h2')"))
                spot = lambda sel: p.js(f"(e => {{ e.scrollIntoView({{block: 'nearest'}}); const r = e.getBoundingClientRect(); return [r.right - (e.closest('.typed') ? 48 : 14), r.y + r.height / 2] }})({sel})")
                shown = "document.querySelectorAll('#sheet .drop button').length"
                page("finder"), p.until("document.querySelector('.names').names.length === 3")
                eq(p.js(shown), 0)                                   # not in the way before it is asked for
                p.click(*spot("document.querySelector('.names')")), eq(p.js(shown), 3)
                p.js("dispatchEvent(new Event('resize')); dispatchEvent(new Event('blur')); document.querySelector('.names').blur(); await new Promise(r => setTimeout(r, 2500)); 0")
                eq(p.js(shown), 3)
                p.click(*spot("document.querySelectorAll('#sheet .drop button')[1]"))
                eq(p.js(f"[document.querySelector('.names').value, {shown}]"), ["SimpliGen", 0])
                p.js("(i => { i.value = 'film'; i.dispatchEvent(new Event('input', {bubbles: true})) })(document.querySelector('.names')); 0")
                eq(p.js("[...document.querySelectorAll('#sheet .drop button')].map(b => b.textContent)"), ["Wondershare Filmora 16"])
                p.js("dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})); 0")
                eq(p.js(f"[{shown}, Menu.state.page]"), [0, "finder"])      # Escape closes the list first, then the page
                page("sound"), p.until("!!document.querySelector('#sheet select')"), p.click(*spot("document.querySelector('#sheet select')")), eq(p.js(shown), 4)
                p.js("await new Promise(r => setTimeout(r, 2000)); 0"), eq(p.js(shown), 4)
                p.click(*spot("document.querySelectorAll('#sheet .drop button')[2]"))
                eq(p.js(f"[document.querySelector('#sheet select').value, document.querySelectorAll('#sheet select')[1].value, {shown}]"), ["effect", "5", 0])
                eq(p.js("document.querySelectorAll('datalist, [list]').length"), 0)
                page("trip"), p.until("!!document.querySelector('#sheet input[type=date]')")
                p.js("await new Promise(r => setTimeout(r, 400)); document.querySelector('#sheet input[type=date]').value = '2028-02-10'; document.querySelectorAll('#sheet input[type=date]')[1].value = ''; 0")
                p.click(*spot("document.querySelectorAll('#sheet input[type=date]')[1]"))       # coming back starts at the month of leaving
                p.js("dispatchEvent(new Event('resize')); dispatchEvent(new Event('blur')); await new Promise(r => setTimeout(r, 2500)); 0")
                eq(p.js("[document.querySelector('.cal-top b').textContent, document.querySelectorAll('.cal [data-day]').length, document.querySelector('.cal [data-day]').style.gridColumnStart]"), ["February 2028", 29, "3"])
                p.click(*spot("document.querySelector('.cal [aria-label=\"Next month\"]')")), eq(p.js("document.querySelectorAll('.cal [data-day]').length"), 31)
                p.click(*spot("document.querySelector('.cal [data-day=\"2028-03-04\"]')"))
                eq(p.js("[...document.querySelectorAll('#sheet input[type=date]')].map(i => i.value).concat(!!document.querySelector('.cal'))"), ["2028-02-10", "2028-03-04", False])
                p.click(*spot("document.querySelector('#sheet input[type=date]')"))
                p.js("(d => { d.focus(); d.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowUp', bubbles: true})); d = document.activeElement; d.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowUp', bubbles: true})) })(document.querySelector('.cal [data-day=\"2028-02-10\"]')); 0")
                eq(p.js("document.activeElement.dataset.day"), "2028-01-27")
                p.js("dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})); 0"), eq(p.js("[!!document.querySelector('.cal'), Menu.state.page]"), [False, "trip"])
            lists()
            p.until("Icons3D.state.count === document.querySelectorAll('#menu button').length", 20)
            assert p.js("[...document.querySelectorAll('#menu button')].every(b => b.getBoundingClientRect().bottom < innerHeight)"), "the menu runs off the screen"

            def ask(text, want):
                p.js(f"show(''); ask({json.dumps(text)}); 0")
                p.until(f"document.querySelector('#answer').textContent.includes({json.dumps(want)})", 10, f"{text!r} to answer {want!r}")
            ask("please set a timer for ten minutes", "Timer set")
            ask("remind me tomorrow at 9 to call Ana", "9:00 AM tomorrow, sir: call Ana")
            ask("what are my reminders", "You have 2")
            import browser
            tab, went = w.srv.modules["/web/"], []
            real_go, real_alive, tab.go = tab.go, tab.tab.alive, went.append
            tab.tab.alive = lambda: False
            try:
                ask("open video express", "VideoExpress, sir")
                ask("in artistly, make a poster of a red kite", "I am to make a poster of a red kite")
                eq(went, ["https://app.videoexpress.ai/", "https://app.artistly.ai/"])
                assert p.js("Web.on && !!document.querySelector('.web-slot')")
                ask("go ahead", "your own click")
                x, y = p.js("(() => { const r = document.querySelector('#drive-go').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
                p.click(x, y)
                p.until("document.querySelector('#answer').textContent.includes('My browser is closed')", 10)
                ask("close the browser", "You stay signed in")
                seen, real_launch = [], tab.theatre.launch
                tab.theatre.launch, tab.theatre.alive = lambda url: seen.append(url), lambda: True
                try:
                    for text, want in (("watch Netflix", "Netflix, sir"), ("open ESPN two", "ESPN 2, sir"), ("play smooth jazz on Spotify", "Spotify, sir"), ("youtube music", "YouTube Music, sir"), ("Jarvis, put on Pluto TV please", "Pluto TV, sir"),
                                       ("watch the matrix on hulu", "I cannot search there"), ("open youtube", "YouTube, sir"), ("find red kites on YouTube", "YouTube, sir"), ("open Disney plus", "Disney+, sir")):
                        ask(text, want)
                    eq(seen, ["https://www.netflix.com/", "https://www.espn.com/watch/player?network=espn2", "https://open.spotify.com/search/smooth%20jazz", "https://music.youtube.com/", "https://pluto.tv/", "https://www.hulu.com/",
                              "https://www.youtube.com/", "https://www.youtube.com/results?search_query=red%20kites", "https://www.disneyplus.com/"])
                    eq(w.post("/web/open", {"url": "netflix.com"})["show"], "netflix")                                    # typed by hand, still not under his control
                    assert w.srv.modules["/hands/"].browser is tab.tab and not tab.tab.alive()
                    p.js("Ears.free = true; Ears.hear('close the browser', true); 0")                                     # the film said it, not the user
                    eq(p.js("[Ears.buffer, Web.show]"), ["", "disney"])
                    p.js("Ears.hear('Jarvis close the browser', true); 0")
                    p.until("!Web.on", 10)
                    p.js("Ears.free = false; 0")
                finally:
                    tab.theatre.launch = real_launch
                    del tab.theatre.alive
                assert not p.js("Web.on || document.querySelector('.stage')")
            finally:
                tab.go, tab.tab.alive = real_go, real_alive
            ask("check everything", "I checked 23 parts")
            p.until("Menu.state.page === 'health' && document.querySelectorAll('#sheet .health > div').length === 26 && document.querySelector('#sheet .health').innerText.includes('Every page opens')", 20)
            ask("cancel all my reminders", "Cancelled")
            ask("open Filmora", "open Wondershare Filmora 16")
            ask("could you launch simply gen", "open SimpliGen")
            ask("open OBS", "no program called OBS")
            eq(len(launched) - n, 3)
            ask("good morning", "Moon base opens")
            ask("what do you remember about me", "nothing about yourself")
            ask("my trip", "Test Air 13")
            ask("write me a story about a shy rabbit", "I have written")
            p.until("document.querySelectorAll('#sheet .story').length >= 1", 10)
            made_ = []
            snd = w.srv.modules["/sound/"]
            real_make, snd.make = snd.make, lambda b: made_.append((b["kind"], b["text"][:60])) or {"ok": False, "say": f"Sound {len(made_)}, sir."}
            try:
                for i, text in enumerate(("make music for a bedtime story", "write me a happy song about a red kite", "create a sound effect of rain on a roof", "make a thunder sound effect", "narrate: once upon a time", "narrate the story", "compose a 30 second jingle for my channel"), 1):
                    ask(text, f"Sound {i}, sir")
            finally:
                snd.make = real_make
            eq([k for k, _ in made_], ["music", "song", "effect", "effect", "voice", "voice", "song"])
            eq((made_[2][1], made_[3][1], made_[4][1], made_[5][1][:4]), ("rain on a roof", "thunder", "once upon a time", "Pip "))
            p.js("window.did = []; window.keep = Rec.start; Rec.start = k => { did.push(k); tell('Would record ' + k); }; 0")
            for text, want in (("record my screen", "Would record screen"), ("start a screen recording", "Would record screen"), ("record my voice", "Would record voice"), ("voice recorder", "Would record voice"), ("stop recording", "I am not recording")):
                ask(text, want)
            p.js("Rec.start = keep; 0")
            go = lambda text: (p.js(f"cut(); await ask({json.dumps(text)}); 0"), p.js("[Menu.state.page, Menu.shown]"))[1]
            for text, page in (("open the recorder", "record"), ("Jarvis, can you please pull up the settings menu", "settings"), ("go to my files", "finder"), ("show me the sound studio page", "sound"), ("take me to the holograms", "hologram"), ("open notes", "notes")):
                p.js("Menu.shut(); 0")
                eq((text, go(text)[0]), (text, page))
            for text, want in (("can you please close this page", ["", True]), ("Jarvis, can you please close those menus?", ["", False]), ("pull up the menu", ["", True]), ("I want you to close all of the menus now", ["", False]), ("bring the menu back", ["", True])):
                eq((text, go(text)), (text, want))
            go("open the recorder menu")
            eq(p.js("document.querySelectorAll('#sheet input')[2].checked"), False)
            go("tick show Jarvis in the recording")
            eq(p.js("document.querySelectorAll('#sheet input')[2].checked"), True)
            p.js("Rec.start = k => { did.push('pressed ' + k); }; 0")
            go("press record screen")
            eq(p.js("did.at(-1)"), "pressed screen")
            p.js("Rec.start = keep; 0")
            eq(go("close the recorder")[0], "")
            # Chrome's box with the screens is open: he is whole until it is answered, still listens, and "stop recording" leaves nothing running
            p.js("""window.answer_ = null; navigator.mediaDevices.getDisplayMedia = () => new Promise((yes, no) => { answer_ = no; }); Rec.start('screen', false); 0""")
            p.until("!!answer_")
            eq(p.js("[Rec.on, !!Rec.rec]"), [True, False])
            ask("stop recording", "Press Cancel in the box")
            p.js("answer_(new DOMException('no', 'NotAllowedError')); 0")
            p.until("!Rec.on && !Desk.whole")
            for text in ("where is my flight", "open question for you", "what is a trip hazard"):
                ask(text, "Quite so, sir." if text != "open question for you" else "no program called")
            p.js("Menu.open('memory'); 0")
            p.until("document.querySelector('#sheet h2')?.textContent === 'Memory'")
            p.js("document.querySelector('#sheet textarea').value = 'I like tea'; document.querySelector('#sheet form').requestSubmit(); 0")
            p.until("document.querySelectorAll('#sheet .people > div').length === 1", 10)
            p.js("(b => { b.click(); b.click(); })([...document.querySelectorAll('#sheet .people button')].at(-1)); 0")
            p.until("document.querySelector('#answer')?.textContent === 'Forgotten, sir.' && window.Menu?.state.page === 'memory'", 40)
            eq(p.errors, [])

    def button():
        import update
        real, left, born = update.restart, [], update.BORN
        update.restart = lambda: left.append(1)
        try:
            with study._chrome()(1280, 860) as c:
                p = c.page(w.url + "/?mute=1")
                p.until("window.Menu && window.Galaxy", 40)
                assert not p.js("!!document.querySelector('#stale')")
                p.js("Menu.open('reminders'); 0")
                p.until("document.querySelector('#sheet h2')?.textContent === 'Reminders'")
                p.js("document.querySelector('#sheet textarea').value = 'in 20 minutes to check the oven'; document.querySelector('#sheet .go').click(); 0")
                p.until("document.querySelector('#sheet [role=status]').textContent.includes('check the oven') && document.querySelectorAll('#sheet .people > div').length === 1", 10)
                assert "restarted" in p.js("(await post('/not/there')).say")                 # an older server behind a newer page
                update.BORN = 0
                q = c.page(w.url + "/?mute=1")
                q.until("!!document.querySelector('#stale button')", 40)
                q.js("document.querySelector('#stale button').click(); 0")
                q.until("document.querySelector('#stale').textContent.includes('Restarting')", 10)
                eq((left, [e for e in p.errors if '/not/there' not in e], q.errors), ([1], [], []))
        finally:
            update.restart, update.BORN = real, born
            w.post("/remind/cancel", {"which": "all"})

    def health_check():
        import health
        real = health.phone_state, health.installed, health.start_ollama, os.startfile
        opened, started = [], []
        health.phone_state, os.startfile = lambda: "away", opened.append
        w.conf["model"]["provider"] = "ollama"
        w.write()
        health.installed = lambda: {"gemma4:12b"} if started else None
        health.start_ollama = lambda: started.append(1) or True
        world_claude, health.claude = health.claude, lambda *a, **k: {"content": [{"type": "text", "text": "Ready."}], "model": "m"}
        try:
            r = w.post("/health/run")
            rows = {x["id"]: x for x in r["rows"]}
            eq((started, r["repaired"], rows["brain"]["state"]), ([1], ["started Ollama"], "ok"))           # repaired by himself, then looked again
            eq((rows["phone"]["state"], rows["phone"]["fix"], rows["news"]["state"]), ("setup", "bluetooth", "ok"))
            assert "Not connected: Phone calls and Text messages" in r["say"] and "Everything" not in r["say"], r["say"]
            assert rows["phone"]["off"] and rows["texts"]["off"] and "off" not in rows["youtube"]
            assert w.post("/health/fix", {"fix": "bluetooth"})["ok"] and opened == ["ms-settings:bluetooth"]
            (w.tmp / "trip.json").write_text("{broken")
            row = next(x for x in w.post("/health/run")["rows"] if x["id"] == "trip")
            eq((row["state"], row["fix"]), ("broken", "aside:trip.json"))
            eq(w.post("/health/advise", {"id": "trip"})["say"], "Ready.")
            assert w.post("/health/fix", {"fix": "aside:trip.json"})["ok"]
            eq([p.read_text() for p in w.tmp.glob("trip.json.damaged-*")], ["{broken"])                    # kept, not deleted
            assert not w.post("/health/fix", {"fix": "aside:config.json"})["ok"] and not w.post("/health/fix", {"fix": "format c:"})["ok"]
            (w.tmp / "trip.json").unlink(missing_ok=True)
        finally:
            health.phone_state, health.installed, health.start_ollama, os.startfile = real
            health.claude = world_claude
            w.conf["model"]["provider"] = "claude"
            w.write()

    def own_window():
        import window
        real, did, old = (window.hide, window.close, window.carry, window.place), [], (window.PROFILE, window.screen)
        window.PROFILE, window.screen = w.tmp / "window", lambda: (1920, 1080)
        window.carry, window.place = lambda size=False: did.append("size" if size else "move") or True, lambda *a: True
        drawn, w.srv.modules["/window/"].orb.draw = [], lambda *a: drawn.append(a[:2])      # never on the real desktop
        assert window.stretched()
        window.memory(full=False)
        x, y, cx, cy = window.spot()
        assert x >= 0 and y >= 0 and x + cx <= 1920 and y + cy <= 1080 and cx >= 640, "he must float whole on the screen"
        import threading
        crowd = [threading.Thread(target=lambda n=n: [window.memory(**{f"k{n}": i}) for i in range(25)]) for n in range(6)]
        [c.start() for c in crowd], [c.join() for c in crowd]
        eq([window.memory().get(f"k{n}") for n in range(6)], [24] * 6)                              # nobody's change is lost
        window.memory(float=[5000, -40, 9000, 100])                                                 # saved on a bigger screen
        eq(window.spot(), (0, 0, 1920, 520))
        window.hide, window.close = lambda: did.append("hide") or True, lambda: did.append("close") or True
        try:
            with study._chrome()(1280, 860) as c:
                tab = c.page(w.url + "/", before=SPEECH_STUB)
                tab.until("window.Menu && window.Galaxy", 40)
                p = c.page(w.url + "/?app=1", before=SPEECH_STUB)
                p.until("!!document.querySelector('#frame') && window.__said.includes('Hello, sir.')", 40)      # no click needed in his own window
                tab.until("Mouth.away && document.querySelector('#answer').textContent.includes('my own window')", 12)
                p.until("document.body.classList.contains('floating')", 5)
                for spot in ("#top .brand", "#grip"):
                    p.js(f"document.querySelector('{spot}').dispatchEvent(new MouseEvent('mousedown', {{bubbles: true, button: 0}})); 0")
                    time.sleep(.4)
                eq(did, ["move", "size"])
                p.js("ask('full screen'); 0")
                p.until("!document.body.classList.contains('floating')", 5)
                assert window.memory()["full"]
                p.js("ask('float'); 0")
                p.until("document.body.classList.contains('floating')", 5)
                end = time.time() + 5
                while not window.memory().get("shape") and time.time() < end:
                    time.sleep(.1)
                shape = window.memory()["shape"]
                assert 6 < len(shape) < 80 and p.js("document.body.classList.contains('bare')"), f"no background: only his parts remain, got {shape}"
                assert sum(s[2] * s[3] for s in shape) < 1280 * 860 * .45
                size = p.js("Desk.spot && Desk.spot.size")
                assert size and size >= 120 and drawn
                p.js("ask('night mode'); 0")
                p.until("Desk.night && document.querySelector('#night').textContent === 'Day'", 5)
                time.sleep(.4)
                eq((window.memory()["shape"], window.room()), ([], (0, 0, 1920, 1080)))                  # nothing cut away: black behind him
                p.js("ask('day mode'); 0")
                p.until("!Desk.night", 5)
                p.js("Web.build(); Desk.look(); 0")                                                # a website needs the whole panel
                time.sleep(.5)
                eq(window.memory()["shape"], [])
                p.js("Web.close(); 0")
                did.clear()
                p.js("ask('hide yourself'); 0")
                p.until("true")
                time.sleep(.5)
                p.js("document.querySelectorAll('#frame button')[2].click(); 0")
                time.sleep(.5)
                eq(did, ["hide", "close"])
                p.js("location.href = 'about:blank'; 0")                          # the window is gone, as after a real close
                tab.until("!Mouth.away", 22)
                marks = tab.js("Menu.lamps([{id:'news',state:'ok',say:'a'},{id:'phone',state:'setup',off:true,say:'b'},{id:'films',state:'broken',say:'c'},{id:'trip',state:'setup',say:'d'}]); ['news','phone','films','trip'].map(i => getComputedStyle(document.querySelector(`#menu [data-page=${i}]`), '::after').content).join('')")
                eq(marks.replace('"', ''), "\u2713\u2715\u2715!")
                for x in ("#sheet", "#bar"):
                    colour = tab.js(f"getComputedStyle(document.querySelector('{x}')).backgroundColor")
                    assert colour.startswith("rgb("), f"{x} is see-through: {colour}"
                eq(tab.js("getComputedStyle(document.body).backgroundColor"), "rgb(0, 0, 0)")
        finally:
            window.hide, window.close, window.carry, window.place = real
            window.PROFILE, window.screen = old

    def web_hands():
        import browser
        import hands_drive
        good, bad = ["app.artistly.ai", "https://canva.com/a?b=1", "http://example.org:8080/x"], ["file:///c:/windows", "javascript:alert(1)", "chrome://settings", "localhost:4700", "127.0.0.1", "http://192.168.1.1", "me:pw@site.com", "https://nas.local", "http://intranet", ""]
        assert all(browser.address(u) for u in good), [u for u in good if not browser.address(u)]
        eq([u for u in bad if browser.address(u)], [])
        html = """<title>Practice</title><style>body{margin:0;font:20px sans-serif}button,input,textarea,div{position:absolute;width:200px;height:50px;box-sizing:border-box}</style>
<textarea id=t style=left:0;top:0></textarea><button id=g style=left:300px;top:0 onclick=window.made=(window.made||0)+1>Generate</button><button style=left:600px;top:0 onclick=window.bad=1>Publish</button>
<input type=password id=p style=left:0;top:100px><button style=left:300px;top:100px onclick=window.bad=1><svg width=9 height=9></svg></button><button style=left:600px;top:100px onclick=window.fine=1>Next step</button><p style=margin-top:3000px>end"""
        with study._chrome()(1280, 800) as c:
            tab = browser.Tab()
            tab.port = c.port
            tab.call("Emulation.setDeviceMetricsOverride", width=1280, height=800, deviceScaleFactor=1, mobile=False)
            tab.js("document.write(" + json.dumps(html) + "); document.close()")
            conf = {"model": "m", "effort": "low", "steps": 9, "seconds": 60, "local": True}
            d = hands_drive.Drive("t", "s", conf, tab, ask=lambda *a, **k: {"content": [{"type": "text", "text": "NO"}], "model": "m"}, sleep=lambda s: None)
            at = lambda x, y: {"coordinate": [x / 1.28, y / .8]}
            assert Image_ok(tab.screenshot()) and tab.size() == (1280, 800)

            def stops(name, a, words):
                try:
                    d.act(name, a)
                except hands_drive.Stop as e:
                    assert words in str(e), e
                    return
                raise AssertionError(f"{name} {words} was not stopped")
            d.act("left_click", at(100, 25)), d.act("type", {"text": "a red kite"}), d.act("key", {"text": "ctrl+a"}), d.act("type", {"text": "a blue kite"})
            eq(tab.js("document.querySelector('#t').value"), "a blue kite")
            d.act("left_click", at(700, 125)), d.act("left_click", at(400, 25))
            eq(tab.js("[window.fine, window.made]"), [1, 1])
            stops("left_click", at(400, 25), "already pressed a create button")
            stops("left_click", at(700, 25), "Publish")
            stops("left_click", at(400, 125), "Submit")
            d.act("left_click", at(100, 125))
            stops("type", {"text": "secret"}, "password")
            eq(tab.js("[document.querySelector('#p').value, window.made, window.bad || 0]"), ["", 1, 0])
            d.act("scroll", {**at(600, 400), "scroll_direction": "down", "scroll_amount": 5})
            time.sleep(.4)
            assert tab.js("scrollY") > 100

    def Image_ok(jpeg):
        return jpeg[:2] == b"\xff\xd8" and len(jpeg) > 2000

    def microphone():
        import tempfile
        import window
        old = window.PROFILE, window.PAGE
        with tempfile.TemporaryDirectory() as d:
            try:
                window.PROFILE, window.PAGE = Path(d) / "w", "http://127.0.0.1:4700/?app=1"
                f = window.PROFILE / "Default/Preferences"
                rules = lambda: json.loads(f.read_text(encoding="utf-8"))["profile"]["content_settings"]["exceptions"]
                assert window.allow_microphone() and list(rules()) == ["media_stream_mic"]                       # the very first start
                assert list(rules()["media_stream_mic"]) == ["http://127.0.0.1:4700,*"]
                f.write_text(json.dumps({"keep": 1, "profile": {"content_settings": {"exceptions": {"media_stream_mic": {"http://127.0.0.1:4700,*": {"setting": 2}, "https://e.test,*": {"setting": 2}}}}}}), encoding="utf-8")
                assert window.allow_microphone() and json.loads(f.read_text(encoding="utf-8"))["keep"] == 1
                assert {k: v["setting"] for k, v in rules()["media_stream_mic"].items()} == {"http://127.0.0.1:4700,*": 1, "https://e.test,*": 2}
                f.write_text("damaged", encoding="utf-8")
                assert not window.allow_microphone() and f.read_text(encoding="utf-8") == "damaged"
                f.unlink()
                (window.PROFILE / "lockfile").touch()                # his Chrome is running
                assert not window.allow_microphone() and not f.exists()
            finally:
                window.PROFILE, window.PAGE = old

    check("WEB he types and clicks in his browser; passwords, final buttons and a second Generate are left to the user", web_hands)
    check("HEALTH every part is looked at; safe repairs are made, damaged files kept, the rest explained", health_check)
    check("WINDOW his own window greets at once, can hide and close, is solid, and quiets an old tab", own_window)
    check("WINDOW his own page may use the microphone at once; the camera, other sites and an open window are left alone", microphone)
    check("REMIND the button sets it; an outdated Jarvis says so and can be restarted", button)
    check("REMIND times are understood the way people say them", times)
    check("REMIND a reminder pops up and is spoken once, survives a restart, and can be cancelled", reminders)
    check("FIND files by name and kind, newest first; opens nothing risky and nothing outside your folders", files)
    check("APPS Filmora and SimpliGen open, also when misheard; a missing one is said plainly", apps)
    check("BRIEF the calendar: time zones, repeats, whole days, cancelled and skipped", calendar)
    check("BRIEF weather, calendar, news; the private address never leaves the server", morning)
    check("MEMORY facts and the trip reach every new chat; forgetting moves the note aside", remembers)
    check("YOUTUBE stats and ideas from the public feed; other sites refused", tube)
    check("STORY a script, its text saved, the scenes filmed, kept after a failure, and joined", stories)
    check("SOUND music, songs, effects and narration: made one at a time, stopped, kept, played and saved", sounds)
    check("RECORD every second is on the disk at once, nothing twice, half recordings kept, played in parts, saved, deleted", recordings)
    check("VOICE his own voice speaks, moves the hologram, stops at once and is not taken for yours; the Windows voice steps in", own_voice)
    check("SKILLS every page opens and every spoken command lands", page)
    check("LOOKS the menu and everything else can be hidden; eight holograms can be seen, chosen by hand or voice, and are remembered", looks)
    check("HEARING the last sentences are shown, stop and Escape silence him", hears)      # last: it plugs in a pretend brain of its own


main()
done()
