"""Prompt 10 offline: the real Sculta engine, a faked model."""
from bench_kit import *
from cdp import Chrome
import sculpt

BOX = '''units("mm")
_o = box(80,50,30,z0=0) | bevel(vertical,4,segs=3)
body = _o | cut(box(%s,40,z0=3)) | mat("walnut", color=(0.36,0.2,0.1))
lid = box(80,50,3,z0=30) | bevel(vertical,4,segs=3) | add(box(73.4,43.4,4,z0=26.5)) | mat("brass", color=(0.83,0.62,0.22))
'''
HINGE = '''units("mm")
leaf_a = box(30,60,3,z0=0) | move(-19,0,0) | add(cyl(4,19.6) | rot(90,0,0) | move(0,-20,4)) | add(cyl(4,19.6) | rot(90,0,0) | move(0,20,4)) | cut(cyl(2.3,80,segs=64) | rot(90,0,0) | move(0,0,4)) | mat("steel", color=(0.35,0.42,0.5))
leaf_b = box(30,60,3,z0=0) | move(19,0,0) | add(cyl(4,19.6) | rot(90,0,0) | move(0,0,4)) | cut(cyl(2.3,80,segs=64) | rot(90,0,0) | move(0,0,4)) | mat("brass", color=(0.83,0.62,0.22))
pin = cyl(2,64,segs=64) | rot(90,0,0) | move(0,0,4) | mat("dark", color=(0.6,0.15,0.1))
'''


def brain(body):
    q = user_text(body)
    if not tool_names(body):
        return "NOTES: none\nThe main brain speaks."
    if "REFUSED IT" in q:
        return ("model", {"name": "Repaired", "code": BOX % "74,44", "say": "Mended, sir."}) if "hopeless" not in q else ("model", {"name": "x", "code": "a = boxx(1)", "say": "no"})
    if "hinge" in q:
        return ("model", {"name": "Hinge", "code": HINGE, "say": "A hinge with its pin, sir."})
    if "calendar" in q:
        return ("not_for_the_bench", {})
    if "walls" in q:
        return ("model", {"name": "Lidded Box", "code": BOX % "74,44", "say": "Three millimetres, sir."})
    if "wonky" in q or "hopeless" in q:
        return ("model", {"name": "x", "code": "a = boxx(1)", "say": "no"})
    return ("model", {"name": "Lidded Box", "code": BOX % "76,46", "say": "The lid slides in with 0.3 millimetres to spare, sir."})


w = World(brain)
folder = Path(json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["sculpt"]["dir"]).expanduser()


def engine_files():
    for url, disk in (("edge.mjs", "lib/edge.mjs"), ("sculta.wasm", "wasm/sculta.wasm")):
        s, h, data = w.raw("/sculpt/lib/" + url)
        assert s == 200 and data == (folder / disk).read_bytes(), url
    eq(h["Content-Type"], "application/wasm")
    for other in ("/sculpt/lib/../SKILL.md", "/sculpt/SKILL.md", "/sculpt/lib/node.mjs", "/sculpt/LICENSE"):
        eq(w.raw(other)[0], 404)


def rules():
    w.post("/sculpt/ask", {"q": "design me a box", "session": "s", "code": ""})
    b = w.claude.seen[-1]
    assert "cache_control" in b["system"][0] and "Sculta-Pipe Language Reference" in b["system"][0]["text"][:300], b["system"][0]["text"][:200]
    t = b["system"][1]["text"]
    for word in ('units("mm")', "0.3 mm", "0.1 mm", "ASSEMBLED", "knuckles", "never a patch"):
        assert word in t, word
    eq((b["max_tokens"], len(b["tools"]), b["output_config"]["effort"], b["model"]), (12000, 4, "medium", "claude-opus-5-6"))


check("P10 the two engine files are served byte for byte, and nothing else from that folder", engine_files)
check("P10 the reference is cached and the bench rules are complete", rules)

with Chrome() as chrome:
    p = chrome.page(w.url + "/?mute=1")
    p.until("!!(window.Lab && window.Galaxy && window.Bench)", 40)

    def gate():
        said = ["Design me a box with a lid that fits", "model me a hinge", "make me a 3D model of a gear", "simulate it, then design me a box", "what is our business model", "make me a coffee"]
        eq(p.js(f"{json.dumps(said)}.map(Bench.gate)"), [True, True, True, False, False, False])

    def order():
        part = lambda lo, hi: {"bbox_min": lo, "bbox_max": hi, "size": [h - l for l, h in zip(lo, hi)]}
        tower = {"base": part([-40, -40, 0], [40, 40, 10]), "ring": part([-20, -20, 10], [20, 20, 20]), "peg": part([-5, -5, 2], [5, 5, 60]), "cap": part([-8, -8, 55], [8, 8, 70])}
        m = p.js(f"Bench.explode({json.dumps(tower)})")
        assert m["base"] == [0, 0, 0] and 0 < m["ring"][2] < m["peg"][2] < m["cap"][2], m
        step = m["ring"][2]
        assert abs(m["peg"][2] - 2 * step) < 1e-6 and abs(m["cap"][2] - 3 * step) < 1e-6, "one step more each"
        gears = {"gear_a": part([-20, -20, 0], [20, 20, 8]), "gear_b": part([18, -12, 0], [42, 12, 8])}
        m = p.js(f"Bench.explode({json.dumps(gears)})")
        assert m["gear_a"] == [0, 0, 0] and m["gear_b"][0] > 0 and m["gear_b"][1:] == [0, 0], m
        feet = {"top": part([-40, -40, 0], [40, 40, 10]), **{f"screw{i}": part([x, x, 5], [x + 4, x + 4, 16]) for i, x in enumerate((-30, 0, 26))}}
        m = p.js(f"Bench.explode({json.dumps(feet)})")
        assert m["screw0"] == m["screw1"] == m["screw2"] and m["screw0"][2] > 0, m

    def box():
        p.js("ask('Design me a box with a lid that fits.'); 0")
        p.until("Bench.state.name === 'Lidded Box'", 20)
        p.until("document.querySelector('#answer').textContent.includes('0.3 millimetres')")
        eq(p.js("[...document.querySelectorAll('#bench .ctl')].map(e => e.textContent)"), ["body80 × 50 × 30 mm", "lid80 × 50 × 6.5 mm"])
        eq(p.js("document.querySelector('#bench .chip').textContent"), "claude-opus-5-6")
        assert p.js("Galaxy.asleep")
        n = len(w.claude.seen)
        time.sleep(1.5)
        p.shot(str(w.tmp / "box.jpg"))
        p.js("ask('Pull it apart.'); 0")
        p.until("Bench.state.apart && Bench.state.at.lid[1] > 5 && Math.abs(Bench.state.at.lid[1] - Bench.state.moves.lid[2]) < .2")
        eq(p.js("Bench.state.at.body"), [0, 0, 0])
        assert p.js("Bench.state.moves.lid[2]") > 3.5, "the lip has not cleared the wall"
        p.until("Bench.state.settled")
        p.shot(str(w.tmp / "apart.jpg"))
        p.js("ask('put it back together'); 0")
        p.until("!Bench.state.apart && Math.abs(Bench.state.at.lid[1]) < .2")
        p.js("ask('Save it for printing.'); 0")
        p.until("!!Bench.saved")
        saved = p.js("Bench.saved")
        assert saved["name"] == "Lidded Box.3mf" and saved["size"] > 5000, saved
        eq(len(w.claude.seen), n)                                      # none of that needed the model

    def change():
        p.js("ask('Make the walls three millimetres thick.'); 0")
        p.until("Bench.state.code.includes('box(74,44,40')")
        assert "ON THE BENCH NOW" in user_text(w.claude.seen[-1]) and "box(76,46,40" in user_text(w.claude.seen[-1])
        p.js("ask('what is on my calendar'); 0")
        p.until("document.querySelector('#answer').textContent === 'The main brain speaks.'")
        assert p.js("Bench.state.open")

    def hinge():
        p.js("ask('Design me a hinge with a pin.'); 0")
        p.until("Bench.state.name === 'Hinge'", 20)
        m = p.js("Bench.state.moves")
        assert abs(m["pin"][1]) >= 60 and m["pin"][0] == m["pin"][2] == 0, m      # the pin leaves along its own length
        eq(sum(1 for k in ("leaf_a", "leaf_b") if m[k] == [0, 0, 0]), 1)
        p.js("Bench.pull(true); 0")
        time.sleep(2)
        p.shot(str(w.tmp / "hinge.jpg"))

    def fixing():
        p.js("ask('design me something wonky'); 0")
        p.until("Bench.state.name === 'Repaired'", 20)
        assert "unknown function 'boxx'" in user_text(w.claude.seen[-1]), user_text(w.claude.seen[-1])[-400:]
        n = len(w.claude.seen)
        p.js("ask('design me something hopeless'); 0")
        p.until("document.querySelector('#answer').textContent.includes('corrected it twice')", 20)
        eq((len(w.claude.seen) - n, p.js("Bench.state.name")), (3, "Repaired"))
        p.js("ask('close the bench'); 0")
        p.until("!Bench.state.open && !Galaxy.asleep")
        eq([e for e in p.errors if "favicon" not in e], [])

    check("P10 the gate: design me opens the bench, simulate belongs to the lab", gate)
    check("P10 the order the pieces lift in: lowest stays, one step more each, sides go outward", order)
    check("P10 a box with a lid: parts in millimetres, apart, together, saved, no model call", box)
    check("P10 a change sends the script that is on the bench; other sentences go to the brain", change)
    check("P10 a hinge: the pin slides out along its own length", hinge)
    check("P10 an engine error is corrected, twice at most, then admitted", fixing)
    if os.environ.get("JARVIS_KEEP_SHOTS"):
        print("shots in", w.tmp)
done()
