"""The interfaces and the displays beside him. Offline, with throwaway folders."""
import json
import time

from bench_kit import *
import study
import window


def interfaces():
    """Every look has the same things in it, inside the screen and clear of each other, on a large screen, a usual one and his smallest window."""
    w = World(lambda body: "NOTES: none\nA cloud, sir.")
    v = w.get("/vitals/now")
    assert all(0 <= v[k] <= 100 for k in ("cpu", "memory", "disk")) and v["up"] > 0 and v["memory_all"] >= 1, v
    with study._chrome()(1920, 1080) as c:
        p = c.page(w.url + "/?mute=1")
        p.until("!!(window.Skins && window.Hologram && window.Icons3D)", 40)
        ids = p.js("Skins.list.map(s => s.id)")
        eq((len(ids), len(set(ids)), p.js("Skins.chosen")), (9, 9, "command"))
        entries = p.js("[...document.querySelectorAll('#menu button')].map(b => b.dataset.page).sort()")
        assert len(entries) >= 26, entries
        box = """(() => { const on = e => e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden', r = q => { const e = document.querySelector(q); return on(e) ? e.getBoundingClientRect() : null }, hit = (a, b) => a && b && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
          const all = ['#menu', '#sheet', '#dock', '#hud', '#days', '#menu-open'].map(q => [q, r(q)]).filter(x => x[1]), bad = all.filter(([, b]) => b.left < -1 || b.top < -1 || b.right > innerWidth + 1 || b.bottom > innerHeight + 1).map(x => x[0] + ' off');
          all.forEach(([a, x], i) => all.slice(i + 1).forEach(([b, y]) => { if (hit(x, y)) bad.push(a + ' on ' + b) }));
          for (const b of document.querySelectorAll('#menu button')) if (!on(b) || !on(b.querySelector('span')) || !b.innerText.trim()) bad.push('lost ' + b.dataset.page); return bad })()"""
        looks_ = set()
        for size in ((1920, 1080), (1366, 768), (3840, 2160)):
            p.call("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=1, mobile=False), time.sleep(.2)
            for i in ids:
                p.js(f"Skins.choose('{i}', true); Menu.open('settings'); 0"), p.until("Menu.state.page === 'settings' && !!document.querySelector('#sheet h2') && document.querySelector('#sheet h2').textContent === 'Settings'")
                time.sleep(.12)
                if i != "original":
                    eq((size, i, p.js(box)), (size, i, []))
                    # one kind of key everywhere: in a page, beside the typing line and in the corner
                    kinds = p.js("['#sheet button:not(.x,.go)', '#clean', '#menu-open'].map(q => { const s = getComputedStyle(document.querySelector(q)); return [s.borderTopLeftRadius, s.borderTopRightRadius, s.cornerTopLeftShape, s.fontFamily, s.textTransform, s.borderTopWidth].join() })")
                    eq((i, len(set(kinds))), (i, 1)), looks_.add(kinds[0])
                eq(p.js("[...document.querySelectorAll('#menu button')].map(b => b.dataset.page).sort()"), entries)
        eq(len(looks_), 8)                                           # and no two alike
        p.call("Emulation.clearDeviceMetricsOverride"), p.js("Menu.shut(); 0")
        def ask(t):
            p.js(f"ask({json.dumps(t)}); 0"), time.sleep(.35)
        for text, want in (("switch to the neon interface", "neon"), ("next interface", "stealth"), ("Jarvis, change the interface to gold please", "titan"), ("use the green theme", "ghost"), ("go back to the original look", "original"), ("change your look to orange", "ignition")):
            ask(text), eq((text, p.js("Skins.chosen")), (text, want))
        eq(p.js("Hologram.chosen"), "ignition")
        ask("switch to the reactor hologram"), eq(p.js("[Hologram.chosen, Skins.chosen]"), ["reactor", "ignition"])      # any hologram goes with any interface
        ask("show me the interfaces"), p.until("Menu.state.page === 'looks' && document.querySelectorAll('.looks button').length === 9")
        p.js("document.querySelector('[data-look=aurora]').click(); 0"), eq(p.js("[Skins.chosen, document.querySelector('.looks [aria-pressed=true]').dataset.look]"), ["aurora", "aurora"])
        p.until("/^\\d+$/.test(document.querySelector('.hud-pc .ring b').textContent) && document.querySelector('.hud .time').textContent.includes(':')", 10)
        ask("hide the displays"), eq(p.js("document.querySelector('#hud').getClientRects().length"), 0), ask("show the displays"), eq(p.js("document.querySelector('#hud').getClientRects().length"), 1)
        ask("hide everything"), eq(p.js("document.querySelector('#hud').getClientRects().length"), 0), ask("show everything")
        p.call("Page.reload"), time.sleep(.5), p.until("!!(window.Skins && window.Hologram)", 40), eq(p.js("Skins.chosen"), "aurora")
        eq(p.errors, [])
    with study._chrome()(640, 520) as c:
        p = c.page(w.url + "/?mute=1")
        p.until("!!(window.Skins && window.Icons3D)", 40)
        for i in ids:
            p.js(f"Skins.choose('{i}', true); Menu.open('looks'); 0"), p.until("Menu.state.page === 'looks'"), time.sleep(.1)
            assert p.js("(r => r.right <= innerWidth && r.left >= 0 && r.bottom <= innerHeight)(document.querySelector('#sheet').getBoundingClientRect())"), i
    window.PROFILE = w.tmp / "win"                                    # never his real place on the screen
    good = {"main": "#45d9ff", "second": "#ff9b45", "hot": "#ff5a5a", "back": "#030b10", "ink": "#dff7ff"}
    w.post("/window/skin", good), eq(window.memory().get("skin"), good)
    w.post("/window/skin", {**good, "main": "url(x)"}), eq(window.memory().get("skin"), {})
    w.post("/window/shape", {"shapes": [[0, 0, 100, 50, 0, [0, 0, 90, 0, 100, 10, 100, 50, 0, 50]]]}), eq(window.shapes(500, 400), [(0, 0, 100, 50, 0, [0, 0, 90, 0, 100, 10, 100, 50, 0, 50])])
    eq([w.post("/window/shape", {"shapes": [s]})["ok"] for s in ([0, 0, 9, 9], [0, 0, 9, 9, 0, [1, 2, 3]], [0, 0, 9, 9, 0, []])], [False] * 3)
    w.post("/window/shape", {"shapes": []})


if __name__ == "__main__":
    check("INTERFACES nine to change into by hand or voice, each keeps every page, stays on the screen and is remembered; the displays show real numbers", interfaces)
    done()
