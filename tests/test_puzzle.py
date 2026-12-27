"""Prompt 12 offline: the puzzle page, played in a headless browser through its own pointer events."""
import re

from bench_kit import *
from cdp import Chrome

w = World()
with Chrome() as chrome:
    p = chrome.page(w.url + "/puzzle.html?n=12")
    p.until("!!window.__puzzle")
    state = lambda: p.js("__puzzle.state()")

    def fresh():
        eq(p.js("document.title"), "Jigsaw")
        p.shot(str(w.tmp / "puzzle12.jpg"))
        for n, (cols, rows) in {12: (4, 3), 24: (6, 4), 48: (8, 6)}.items():
            p.js(f"start({n}); 0")
            s = state()
            eq((s["total"], len(s["pieces"]), s["placed"], s["solved"], s["clock"]), (n, n, 0, False, "0:00"))
            eq((round(s["board"]["w"] / s["cell"]), round(s["board"]["h"] / s["cell"])), (cols, rows))
            right = s["board"]["x"] + s["board"]["w"]
            for a in s["pieces"]:
                assert a["x"] - s["cell"] / 2 > right and a["x"] + s["cell"] * .75 <= 1282 and a["y"] + s["cell"] * .7 <= 800, (n, a)
                for b in s["pieces"]:
                    if a is not b:
                        assert max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"])) >= s["cell"] * 1.5 - 1, "pieces hide each other"
        p.shot(str(w.tmp / "puzzle48.jpg"))
        # every tab has its socket: neighbours share one edge record
        assert p.js("edges.h[1][0].s === -back(edges.h[1][0]).s && pieces.length === 48")
        p.js("start(12); 0")

    def plays():
        s = state()
        a = s["pieces"][0]
        off = s["cell"] * .4
        p.drag(a["x"], a["y"], a["homeX"] + off, a["homeY"])
        b = state()["pieces"][0]
        eq((b["locked"], state()["placed"]), (False, 0))
        assert abs(b["x"] - a["homeX"] - off) < 2, "it did not stay where it was left"
        near = s["cell"] * .2
        p.drag(b["x"], b["y"], a["homeX"] + near, a["homeY"])
        b = state()["pieces"][0]
        eq((b["locked"], b["x"], b["y"], state()["placed"]), (True, a["homeX"], a["homeY"], 1))
        p.drag(b["x"], b["y"], 900, 400)
        eq(state()["pieces"][0]["x"], a["homeX"])                      # locked means locked
        time.sleep(1.1)
        assert re.fullmatch(r"0:0[1-5]", state()["clock"]), state()["clock"]

    def touch():
        s = state()
        a = s["pieces"][1]
        p.call("Emulation.setTouchEmulationEnabled", enabled=True)
        pt = lambda x, y: [{"x": x, "y": y}]
        p.call("Input.dispatchTouchEvent", type="touchStart", touchPoints=pt(a["x"], a["y"]))
        for i in range(1, 6):
            p.call("Input.dispatchTouchEvent", type="touchMove", touchPoints=pt(a["x"] + (a["homeX"] - a["x"]) * i / 5, a["y"] + (a["homeY"] - a["y"]) * i / 5))
        p.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        p.call("Emulation.setTouchEmulationEnabled", enabled=False)
        eq(state()["pieces"][1]["locked"], True)

    def finishes():
        for a in state()["pieces"]:
            if not a["locked"]:
                eq(state()["solved"], False)
                p.drag(a["x"], a["y"], a["homeX"], a["homeY"], steps=4)
        s = state()
        eq((s["placed"], s["solved"]), (12, True))
        time.sleep(1.2)
        eq(state()["clock"], s["clock"])                               # the timer stopped
        time.sleep(.2)
        eq(p.js("(() => { const d = g.getImageData(20 * dpr, (H - 20) * dpr, 1, 1).data; return [d[0], d[1], d[2]]; })()"), [232, 183, 101])   # the solved line is drawn
        p.shot(str(w.tmp / "solved.jpg"))

    def own_picture():
        p.js("(async () => { const c = document.createElement('canvas'); c.width = 300; c.height = 500; const x = c.getContext('2d'); x.fillStyle = '#00ff00'; x.fillRect(0, 0, 300, 500); c.toBlob(b => use(new File([b], 'a.png', {type: 'image/png'}))); })(); 0")
        p.until("photo && !__puzzle.state().solved")
        eq(p.js("[...picture.getContext('2d').getImageData(5, 5, 1, 1).data]"), [0, 255, 0, 255])
        eq(p.errors, [])

    check("P12 three sizes, shuffled a piece and a half apart, nothing hidden", fresh)
    check("P12 on its place it locks, elsewhere it does not, counter and timer are right", plays)
    check("P12 it plays with touch", touch)
    check("P12 the last piece stops the clock and shows the solved line", finishes)
    check("P12 a puzzle of your own picture", own_picture)
    if os.environ.get("JARVIS_KEEP_SHOTS"):
        print("shots in", w.tmp)
done()
