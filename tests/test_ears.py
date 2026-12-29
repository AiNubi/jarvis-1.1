"""His own ears offline: real speech, made by his own voice, goes through a pretend microphone and comes out as the question he is asked. The browser has no internet at all."""
import base64
import os
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

from bench_kit import *
import cdp  # noqa: E402
import ears  # noqa: E402
import sound  # noqa: E402

# Tests draw the hologram on the processor, which starves the pretend microphone until it loses sound. Four pictures a second leave it room; the hearing itself is not touched.
CALM = SPEECH_STUB + ";{ const wait = {}; let n = 0; window.requestAnimationFrame = f => { const k = ++n; wait[k] = setTimeout(() => { delete wait[k]; f(performance.now()); }, 250); return k; }; window.cancelAnimationFrame = k => { clearTimeout(wait[k]); delete wait[k]; }; }"
w = World(lambda body: "NOTES: none\nIt is far, sir.")
mod = w.srv.modules["/ears/"]
HAVE = not mod.why() and not sound.missing("voice")


def pcm(x):
    return base64.b64encode((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()).decode()


def speech(text, voice="am_michael"):
    x, rate = w.srv.modules["/voice/"].load().create(text, voice=voice, speed=1.05, lang="en-us")
    x = np.asarray(x).reshape(-1)
    x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * 16000 / rate)), np.arange(len(x)), x)
    return np.concatenate([np.zeros(4000), x * .05 / np.sqrt((x ** 2).mean()), np.zeros(6000)])


def tidy():
    for said, want in (("Wait Wait", "Wait"), ("next hologram next hologram next hologram", "next hologram"), ("no no I mean the red one", "no no I mean the red one"), ("very very good", "very very good")):
        eq(ears.once(said), want)
    for said, want in (("Adult Modon", "adult mode on"), ("Adult Modons", "adult mode on"), ("Adult mode of.", "adult mode off"), ("Jarvis, adult mode on, please.", "Jarvis, adult mode on, please"), ("What is adult mode on a phone?", None), ("Tell me about a modern on-ramp", None)):
        m = ears.ADULT.match(said)
        eq(m and ears.ADULT.sub(lambda m: f"{m[1]}{m[2] or ''}adult mode {'on' if m[3].lower()[:2] == 'on' else 'off'}{m[4]}", said), want)
    eq([bool(ears.GHOSTS.match(t)) for t in ("Thank you for watching!", "you", ".", "stop", "thank you", "you are late")], [True, True, True, False, False, False])


def server():
    eq(w.get("/ears/state")["own"], True)
    for line in ("What is a black hole?", "Hide the menu"):
        r = w.post("/ears/hear", {"sound": pcm(speech(line)), "final": True})
        eq(r["text"].lower().strip(".?"), line.lower().strip(".?"))
        assert r["ms"] < 4000, r
    noise = np.random.default_rng(1).normal(0, .03, 32000)
    eq([w.post("/ears/hear", {"sound": pcm(x), "final": True})["text"] for x in (np.zeros(32000), noise, np.zeros(10))], ["", "", ""])
    eq(w.post("/ears/hear", {"sound": "not sound!", "final": True})["ok"], False)
    w.conf["hearing"] = {"engine": "chrome"}
    w.write()
    eq(w.get("/ears/state")["own"], False)
    w.conf["hearing"] = {"dir": str(Path(w.tmp) / "nowhere")}
    w.write()
    assert "not installed" in w.get("/ears/state")["why"]
    w.conf.pop("hearing")
    w.write()


def tapping():
    """Knocks on the desk and a quiet television: they do not wake him, they do not hold up the answer, and they are not read as your words."""
    r, rate = np.random.default_rng(5), 16000
    t = np.arange(1900) / rate
    knock = np.sin(2 * np.pi * 190 * t) * np.exp(-t / .018) + r.normal(0, .5, len(t)) * np.exp(-t / .004)
    taps = np.zeros(rate * 10)
    for at in range(3000, len(taps) - 2000, 5300):
        taps[at:at + len(t)] += knock / np.abs(knock).max() * r.uniform(.15, .4)
    you, tv = np.zeros(len(taps)), np.resize(speech("Tell me the latest news about space", "bf_emma"), len(taps)) * .06
    line = speech("What is a black hole?")
    you[rate * 2:rate * 2 + len(line)] = line
    with cdp.Chrome(400, 300) as c:
        p = c.page()
        p.js((Path(ears.__file__).parent / "viewer/ears.js").read_text(encoding="utf-8").replace("const LocalEars =", "window.LocalEars =") + ";0")
        for x, starts in ((taps, 0), (you + taps, 1), (you + tv, None)):
            x = x + r.normal(0, .0008, len(x))
            got = p.js("""(() => { const s = atob('%s'), f = new Float32Array(s.length / 2); for (let i = 0; i < f.length; i++) { const v = s.charCodeAt(2 * i) | s.charCodeAt(2 * i + 1) << 8; f[i] = (v > 32767 ? v - 65536 : v) / 32768; }
              const e = new LocalEars(), out = []; let n = 0; Object.assign(e, {on: true, turn: 1, past: [], floor: -60, near: -99, quiet: 0, sent: {then(g) { g(); return this; }}, onspeechstart() { n++; }}); e.reset();
              let k = 0; e.send = (t, final) => { if (final) out.push([k, t.blocks.length]); return Promise.resolve(); }; for (; (k + 1) * 512 <= f.length; k++) e.block(f.slice(k * 512, k * 512 + 512)); return {out, n}; })()""" % pcm(x))
            if starts is not None:
                eq(got["n"], starts)
            if starts != 0:
                heard = [mod.read(x[max(0, k - n + 1) * 512:(k + 1) * 512].astype("float32"), True) for k, n in got["out"]]
                assert "what is a black hole" in " ".join(heard).lower(), heard
            if starts == 1:
                assert got["out"][0][0] * 512 / rate < 2 + len(line) / rate + 1, got


def page():
    quiet = lambda s: np.zeros(int(16000 * s))
    x = np.concatenate([quiet(7), speech("How far away is the moon?"), quiet(5), speech("Hide the menu", "bf_emma"), quiet(60)])
    path = os.path.join(tempfile.mkdtemp(prefix="jarvis-test-"), "mic.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000), f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    real = cdp.subprocess.Popen
    more = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={path}%noloop", "--autoplay-policy=no-user-gesture-required", "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"]
    cdp.subprocess.Popen = lambda a, *k, **o: real([*a[:-1], *more, a[-1]], *k, **o)
    try:
        c = cdp.Chrome()
    finally:
        cdp.subprocess.Popen = real
    with c:
        p = c.page(w.url + "/", CALM)
        p.until("!!(window.Menu && window.Hologram && window.Galaxy)", 40, "the page without internet")
        eq(p.js("performance.getEntriesByType('resource').map(r => r.name).filter(n => /^https?:/.test(n) && !n.startsWith(location.origin))"), [])
        p.click(640, 300)
        p.js("window.__asked = []; const real = ask; ask = (t, ...r) => { __asked.push(t); return real(t, ...r); }; window.webkitSpeechRecognition = window.SpeechRecognition = class { start() { __asked.push('GOOGLE'); } stop() {} }; Ears.start(true); 0")
        p.until("__asked.length > 1", 45)
        eq([t.lower().strip(".?") for t in p.js("__asked")], ["how far away is the moon", "hide the menu"])
        assert p.js("Ears.own && Ears.on")
        p.js("Ears.stop(); 0")
        eq(p.js("[Ears.rec.on, Ears.rec.busy, !!Mic.track]"), [False, False, False])


def typing():
    quiet = lambda s: np.zeros(int(16000 * s))
    x = np.concatenate([quiet(9), speech("A lighthouse who helps a lost whale."), quiet(3), speech("Done", "bf_emma"), quiet(60)])
    path = os.path.join(tempfile.mkdtemp(prefix="jarvis-test-"), "mic.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000), f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    real = cdp.subprocess.Popen
    more = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={path}%noloop", "--autoplay-policy=no-user-gesture-required", "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"]
    cdp.subprocess.Popen = lambda a, *k, **o: real([*a[:-1], *more, a[-1]], *k, **o)
    try:
        c = cdp.Chrome()
    finally:
        cdp.subprocess.Popen = real
    with c:
        p = c.page(w.url + "/", CALM)
        p.until("!!(window.Menu && window.Typing && window.Hologram)", 40)
        p.click(640, 300)
        p.js("window.__asked = []; const real = ask; ask = (t, ...r) => { __asked.push(t); return real(t, ...r); }; Menu.open('story'); 0")
        p.until("document.querySelector('#sheet h2')?.textContent === 'Story studio' && !!document.querySelector('#sheet .dictate')")
        p.js("document.querySelector('#sheet .dictate').click(); 0")
        p.until("Typing.on && Ears.own"), p.until("document.querySelector('#sheet textarea').value.length > 20", 30)
        got = p.js("document.querySelector('#sheet textarea').value").lower().strip(".")
        assert "lighthouse who helps a lost whale" in got, got
        p.until("!Typing.on && !Ears.on", 20)                          # "done"
        eq((p.js("__asked"), p.js("document.querySelector('#sheet textarea').value").lower().strip(".")), ([], got))


def asked_aloud():
    """Hands-free: "open the story studio", then the story itself. Nothing is pressed."""
    quiet = lambda s: np.zeros(int(16000 * s))
    x = np.concatenate([quiet(8), speech("Jarvis, open the story studio."), quiet(4), speech("A lighthouse who helps a lost whale.", "bf_emma"), quiet(60)])
    path = os.path.join(tempfile.mkdtemp(prefix="jarvis-test-"), "mic.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000), f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    real = cdp.subprocess.Popen
    more = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={path}%noloop", "--autoplay-policy=no-user-gesture-required", "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"]
    cdp.subprocess.Popen = lambda a, *k, **o: real([*a[:-1], *more, a[-1]], *k, **o)
    try:
        c = cdp.Chrome()
    finally:
        cdp.subprocess.Popen = real
    with c:
        p = c.page(w.url + "/", CALM)
        p.until("!!(window.Menu && window.Typing && window.Hologram)", 40)
        p.click(640, 300), p.js("Ears.start(true); 0")
        p.until("Menu.state.page === 'story' && Typing.on", 40)
        p.until("document.querySelector('#sheet textarea').value.length > 20", 30)
        got = p.js("document.querySelector('#sheet textarea').value").lower()
        assert "lighthouse who helps a lost whale" in got and "story studio" not in got, got


check("EARS drops film subtitles and stutters", tidy)
if HAVE:
    check("EARS turns speech into text on this PC, and noise into nothing", server)
    check("EARS is not woken or held up by tapping and a quiet television", tapping)
    check("EARS hears a question and an order through the page, with no internet and without Google", page)
    check("EARS writes what you say into a box on a menu page", typing)
    check("EARS opens a page when asked aloud, and types what is said next", asked_aloud)
done()
