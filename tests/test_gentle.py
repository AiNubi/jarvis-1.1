"""Gentle mode: on by itself, half the pictures, no more dots than the screen, and off again when he is told."""
import shutil

from bench_kit import *
from cdp import Chrome
import gentle

w = World(lambda body: "NOTES: none\nHello.")
COUNT = "new Promise(f => { let n = 0; const a = performance.now(), t = now => { n++; if (now - a < 1500) requestAnimationFrame(t); else f(n / ((now - a) / 1000)); }; requestAnimationFrame(t); })"


def setting():
    home = Path(tempfile.mkdtemp(prefix="jarvis-gentle-"))
    try:
        g = gentle.Gentle(home)
        eq((gentle.on(home), gentle.flags(home)), (True, ["--force_low_power_gpu"]))
        assert g.handle("GET", "now.js", {}, None, {})[2] == b"window.Gentle = true;\n"
        r = g.handle("POST", "choose", {}, {"on": False}, {})
        assert r["ok"] and "off" in r["say"] and "open it again" in r["say"], r
        eq((gentle.on(home), gentle.flags(home)), (False, []))
        assert "open it again" not in g.handle("POST", "choose", {}, {"on": False}, {})["say"]
        eq(g.handle("POST", "choose", {}, {"on": "yes"}, {})["ok"], False)
        eq(gentle.on(home), False)
    finally:
        shutil.rmtree(home, ignore_errors=True)


def window_flag():
    import window
    text = (ROOT / "window.py").read_text(encoding="utf-8")
    assert "*gentle.flags()])" in text and hasattr(window, "start")


def page():
    with Chrome(1600, 900) as c:
        p = c.page(w.url + "/")
        p.until("window.Hologram || document.querySelector('#menu button')", 20)
        eq(p.js("window.Gentle"), True)
        fps = p.js("await " + COUNT); assert 5 < fps < 34, f"{fps} pictures a second"
        eq(p.js("await (() => { let n = 0; const id = requestAnimationFrame(() => n++); cancelAnimationFrame(id); return new Promise(f => setTimeout(() => f(n), 200)); })()"), 0)
        eq(p.js("await (async () => { const r = []; requestAnimationFrame(() => { r.push('a'); }); requestAnimationFrame(() => { r.push('b'); }); await new Promise(f => setTimeout(f, 400)); return r.join(''); })()"), "ab")
        say = "ROUTES.find(r => r.name === 'gentle mode').pattern.test(%s)"
        for t in ("gentle mode", "turn on gentle mode", "Jarvis, turn gentle mode off please", "go into gentle mode", "gentle mode off"):
            eq((t, p.js(say % json.dumps(t))), (t, True))
        for t in ("what is gentle mode for", "a gentle song"):
            eq((t, p.js(say % json.dumps(t))), (t, False))
        p.js("void Menu.open('settings')")
        p.until("[...document.querySelectorAll('#sheet legend')].some(x => x.textContent === 'Graphics')", 10)
        eq(p.js("[...document.querySelectorAll('#sheet fieldset')].find(x => x.querySelector('legend').textContent === 'Graphics').querySelector('input:checked').closest('label').querySelector('b').textContent"), "Gentle")
        pick = "[...document.querySelectorAll('#sheet label')].find(x => x.querySelector('b')?.textContent === '%s').querySelector('input').click()"
        p.js(pick % "Finest"), p.until("window.Gentle === false", 5)
        p.js(pick % "Gentle"), p.until("window.Gentle === true", 5)


def sealed():
    import simlab
    html = simlab.window_page("SIM.ready();").decode("utf-8")
    assert "__GENTLE__" not in html and "waiting.set(++n, f)" in html
    probe = "const c = document.createElement('canvas'); document.body.append(c); window.D = devicePixelRatio; SIM.ready();"
    (w.tmp / "g.html").write_bytes(simlab.window_page(probe))
    with Chrome(3840, 2160) as c:
        for q, top, low, high in (("?gentle=1", 34, .6, .72), ("", 999, 1, 1)):
            p = c.page((w.tmp / "g.html").as_uri() + q)
            p.until("window.D", 15)
            assert low <= p.js("devicePixelRatio") <= high, (q, p.js("devicePixelRatio"))
            fps = p.js("await " + COUNT); assert fps < top, (q, fps)


check("on by itself, and off when told", setting)
check("his window asks for the gentle graphics", window_flag)
check("the page draws at most thirty pictures a second", page)
check("a simulation is held back too", sealed)
done()
