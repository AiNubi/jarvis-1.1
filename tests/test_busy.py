"""Before heavy work he waits while the PC is busy, says why on the screen, and starts by himself."""
import threading
import time

from bench_kit import *
import busy
import gentle
import sound
import story
import studios
from cinema import Cancelled, StudioError

CALM = dict(gpu=5, heat=45, cpu=10, free=8, left=20)
busy.REST = .3


def says(*rows):
    """Pretend the PC gives these numbers, one after another; the last one stays."""
    rows = list(rows)
    busy.look = lambda: {**CALM, **(rows.pop(0) if len(rows) > 1 else rows[0])}


def job(**more):
    return {"id": "a" * 12, "step": 0, "steps": ["Making room", "Filming"], "stop": False, "at": time.time(), **more}


def real():
    n = LOOK()
    assert 0 <= n["gpu"] <= 100 and 0 <= n["heat"] < 120 and 0 <= n["cpu"] <= 100 and .05 < n["free"] < 4096 and n["left"] > 0, n


def reasons():
    for row, want in (({}, ""), (dict(gpu=95), "gpu"), (dict(heat=88, gpu=99), "heat"), (dict(cpu=97), "cpu"), (dict(free=.4), "free")):
        says(row); eq((row, busy.why()), (row, want))
    says(dict(gpu=95), {}); eq(busy.why(), "")                        # a short peak
    says(dict(gpu=95), dict(cpu=95), {}); eq(busy.why(), "")


def waits():
    j, seen = job(), []
    says(*[dict(gpu=95)] * 6, {})
    t = threading.Thread(target=lambda: seen.append(busy.wait(j)))
    t.start(); time.sleep(.15)
    eq(j["steps"], ["Waiting, because the graphics card is busy", "Filming"])
    t.join(5); assert seen and .5 < seen[0] < 3, seen
    eq(j["steps"], ["Making room", "Filming"])
    says({}); eq(busy.wait(job()), 0)


def stops():
    j, got = job(), []
    says(dict(cpu=99))
    def go():
        try: busy.wait(j)
        except Cancelled: got.append("cancelled")
    t = threading.Thread(target=go); t.start(); time.sleep(.2); j["stop"] = True; t.join(3)
    eq((got, j["steps"][0]), (["cancelled"], "Making room"))


def gives_up():
    was, busy.PATIENCE = busy.PATIENCE, .4
    try:
        says(dict(gpu=99)); busy.wait(job()); raise AssertionError("he started on a busy card")
    except StudioError as e:
        assert "ten minutes" in str(e) and "gentle mode off" in str(e), e
    finally:
        busy.PATIENCE = was


def off():
    was, gentle.on = gentle.on, lambda *a: False
    try:
        says(dict(gpu=99)); eq(busy.wait(job()), 0)
    finally:
        gentle.on = was


def scene():
    film = job(studio="ltx"); part = story._Scene(film)
    says(*[dict(gpu=95)] * 3, {}); assert busy.wait(part) > 0
    eq(film["steps"], ["Making room", "Filming"])


def asked_before():
    """Films, songs and sound effects all ask first, before the engine is woken."""
    order, was = [], (busy.wait, studios.Ltx.wake, sound.helper)
    class Enough(Exception): pass
    def wake(self, j): order.append("wake"); raise Enough
    def helper(*a, **k): order.append("make")
    busy.wait, studios.Ltx.wake, sound.helper = lambda j: order.append("look") or 0, wake, helper
    try:
        for s in (studios.STUDIOS["ltx"], sound.MUSIC):
            order.clear()
            try: s.film(None, job(), {} if s is sound.MUSIC else "a boat", False, 100)
            except Enough: pass
            eq(order, ["look", "wake"])
        order.clear(); sound.effect(job(), "rain", 5, None); eq(order, ["look", "make"])
    finally:
        busy.wait, studios.Ltx.wake, sound.helper = was


def guard():
    """At work: three bad looks in a row stop it; a short peak, and a card that is simply busy with the film, do not."""
    was, busy.EVERY = busy.EVERY, 0
    try:
        for rows, want in (([dict(gpu=100, cpu=99, heat=80)], ""), ([dict(heat=90)], "the graphics card was getting too hot"), ([dict(left=.4)], "the memory was almost used up"), ([dict(heat=90)] * 2 + [{}], "")):
            says(*rows); g = busy.Guard(); eq((rows, [g.trouble() for _ in range(4)][2]), (rows, want))
        busy.EVERY = 60; says(dict(heat=99)); eq([busy.Guard().trouble() for _ in range(3)], [""] * 3)      # not at every turn
        busy.EVERY, on, gentle.on = 0, gentle.on, lambda *a: False
        try:
            g = busy.Guard(); eq([g.trouble() for _ in range(4)], [""] * 4)
        finally:
            gentle.on = on
    finally:
        busy.EVERY = was


def film_stops():
    """A film that is being made is called back, its memory is freed, and the reason is said."""
    asked, told, L = [], [], studios.Ltx
    was = L.wake, L.ask, L.POLL, L.graph, busy.EVERY
    class Cam:
        def tell_studio(self, j): told.append(j["cancel_url"])
    def ask(self, path, *a, **k): asked.append(path); return b'{"prompt_id": "t1"}' if path == "/prompt" else b"{}"
    L.wake, L.ask, L.POLL, L.graph, busy.EVERY = lambda s, j: None, ask, .01, lambda *a: {}, 0
    try:
        says(*[{}] * 5, dict(heat=91))
        try: studios.STUDIOS["ltx"].film(Cam(), job(), "a boat", False, 100); raise AssertionError("not stopped")
        except StudioError as e: assert "too hot" in str(e) and "crash" in str(e), e
        eq((told, asked[-1]), (["t1"], "/free"))
    finally:
        L.wake, L.ask, L.POLL, L.graph, busy.EVERY = was


def sound_stops():
    import sys
    was, busy.EVERY = busy.EVERY, 0
    try:
        says(dict(left=.3)); t = time.time()
        try: sound.helper(job(), [sys.executable, "-c", "import time; time.sleep(30)"], {}, Path("nothing.wav"), "late", "bad"); raise AssertionError("not stopped")
        except StudioError as e: assert "memory was almost used up" in str(e), e
        assert time.time() - t < 10
    finally:
        busy.EVERY = was


check("BUSY real numbers from this PC", real)
check("BUSY knows why, and ignores a short peak", reasons)
check("BUSY waits, says why, and starts by himself", waits)
check("BUSY Stop works while he waits", stops)
check("BUSY gives up kindly after ten minutes", gives_up)
check("BUSY gentle mode off means no waiting", off)
check("BUSY a story waits before every scene", scene)
check("BUSY films, songs and sound effects all ask first", asked_before)
check("BUSY at work, only real trouble stops him", guard)
check("BUSY a film is stopped safely before the PC is overloaded", film_stops)
check("BUSY a sound is stopped safely, too", sound_stops)


def colours():
    """Blue, green, red and back, on the real page: the middle of the hologram really has that colour."""
    from cdp import Chrome
    was, busy.Busy.AGAIN = busy.Busy.AGAIN, 0
    w = World(lambda body: "NOTES: none\nHello.")
    says({})
    try:
        with Chrome(1280, 720) as c:
            p = c.page(w.url + "/"); p.until("!!(window.Mood && window.Hologram && document.querySelector('#hologram canvas'))", 25)
            for state, mood in (("thinking", "thinking"), ("speaking", "speaking"), ("ready", "")):
                p.js(f"status('{state}'); 0"); p.until(f"Mood.now === '{mood}'", 4)
                if mood:
                    p.until("Hologram.state.running && Hologram.state.shown > .8 && !document.querySelector('#hologram').hidden" if mood == "thinking" else "1", 8); time.sleep(.5)
                    r, g, b = p.js(MIDDLE); assert (b > r + 15 and b > g) if mood == "thinking" else (g > r + 15 and g > b + 15), (state, r, g, b)
            p.until("document.querySelector('#hologram').hidden", 10)
            p.js("performance.now = (f => () => f() + 60000)(performance.now.bind(performance)); 0")
            says(dict(gpu=97)); p.until("Mood.look(), Mood.now === 'alert'", 12)
            eq(p.js("document.querySelector('#status').dataset.why"), "the graphics card is busy")
            eq(p.js("getComputedStyle(document.querySelector('#hologram canvas')).animationName"), "alert")
            time.sleep(.5); r, g, b = p.js(MIDDLE); assert r > g + 40 and r > b + 40, ("alert", r, g, b)
            says({}); p.until("Mood.look(), Mood.now === ''", 12)
    finally:
        busy.Busy.AGAIN = was


# the hologram as it is seen: drawn once more through its own filter, and the mean colour of the middle
MIDDLE = """await new Promise(f => requestAnimationFrame(() => requestAnimationFrame(() => { Hologram.rest(); const h = document.querySelector('#hologram canvas'), c = document.createElement('canvas'); c.width = c.height = 90;
  const x = c.getContext('2d'), g = document.createElement('canvas'); g.width = g.height = 90; const y = g.getContext('2d'); const q = y.createLinearGradient(0, 0, 90, 0); ['#0af', '#fa4', '#9ff', '#b5f'].forEach((k, i) => q.addColorStop(i / 3, k)); y.fillStyle = q; y.fillRect(0, 0, 90, 90);
  x.filter = getComputedStyle(h).filter; x.drawImage(g, 0, 0); const d = x.getImageData(20, 20, 50, 50).data, m = [0, 0, 0]; for (let i = 0; i < d.length; i += 4) for (let j = 0; j < 3; j++) m[j] += d[i + j] / 2500; f(m); })))"""


def red_reasons():
    """Red while he waits, for a while after he stopped, and not because of his own work."""
    was, busy.Busy.AGAIN = busy.Busy.AGAIN, 0
    b, now = busy.Busy(), lambda q="1": (b.handle("GET", "now", {"quiet": q}, None, {}), time.sleep(.1), b.handle("GET", "now", {"quiet": q}, None, {})["why"])[2]
    try:
        busy.WORDS.clear(); busy._worked = 0
        says(dict(gpu=99)); eq((now("0"), now("1")), ("", "the graphics card is busy"))
        busy._worked = time.time(); says(dict(gpu=99)); eq((now(), now())[1], "")
        says(dict(heat=95)); eq((now(), now())[1], "the graphics card is very warm")
        busy._worked = 0; says({}); eq((now(), now())[1], "")
        busy.WORDS["wait"] = "the computer is busy"; eq(now(), "the computer is busy"); busy.WORDS.clear()
        busy.WORDS["stopped"] = "the memory was almost used up", time.time() + 5; eq(now(), "the memory was almost used up"); busy.WORDS.clear()
    finally:
        busy.Busy.AGAIN = was; busy.WORDS.clear(); busy._worked = 0


check("BUSY red for good reasons only", red_reasons)
check("MOOD blue, green, flashing red, and his own colours again", colours)
done()
