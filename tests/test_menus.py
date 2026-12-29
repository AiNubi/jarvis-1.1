"""Offline: every choice in every pull-down menu is clicked with the mouse, and each one does something."""
from bench_kit import *
import finder
import shows
import sound
import study

launched = []
finder.start_menu = lambda: [{"name": "Wondershare Filmora 16", "id": "F.exe"}, {"name": "SimpliGen", "id": "S"}, {"name": "Notepad", "id": "N"}]
finder.launch = launched.append


def menus():
    w = World(lambda body: "NOTES: none\nQuite so, sir.")
    with study._chrome()(1280, 860) as c:
        p = c.page(w.url + "/?mute=1", "window.__went = []; window.open = (...a) => { __went.push(a[0]); return null; };")
        p.until("!!(window.Menu && window.Lab && window.Web && window.Icons3D)", 40)
        p.js("Web.open = async o => { __went.push(o); return true; }; 0")
        opt = "document.querySelectorAll('#sheet .drop button')"

        def page(x):
            p.js(f"Menu.open('{x}'); 0"), p.until(f"Menu.state.page === '{x}' && !!document.querySelector('#sheet h2')"), p.js("await new Promise(r => setTimeout(r, 350)); 0")

        def click(sel):
            x, y, seen = p.js(f"(e => {{ e.scrollIntoView({{block: 'nearest'}}); const r = e.getBoundingClientRect(), x = r.right - (e.closest('.typed') ? 48 : 14), y = r.y + r.height / 2; return [x, y, e === document.elementFromPoint(x, y) || e.contains(document.elementFromPoint(x, y))] }})({sel})")
            assert seen, "covered: " + sel
            p.click(x, y)

        def every(n):                                                 # the n-th pull-down of the page: [(value, what is shown)]
            s, got = f"[...document.querySelectorAll('#sheet select')].filter(e => e.offsetWidth)[{n}]", []
            for i in range(p.js(s + ".options.length")):
                click(s), eq(p.js(opt + ".length"), p.js(s + ".options.length")), click(f"{opt}[{i}]")
                eq(p.js(f"[{s}.selectedIndex, {opt}.length]"), [i, 0])
                got.append(p.js(s + ".value"))
            return got

        page("fun"), p.until("document.querySelectorAll('#sheet select option').length > 5")
        eq(set(every(0)), set(shows.SHOWS))                           # all services are there, and picking one opens it
        eq(len(p.js("__went")), len(shows.SHOWS))
        p.js("__went = []; document.querySelector('#sheet input').value = 'jazz'; 0"), click("document.querySelector('#sheet .line button:not(.dictate)')")
        eq(p.js("__went[0].words"), "jazz")

        page("sound")
        for i, kind in enumerate(("music", "song", "effect", "voice")):
            click("document.querySelector('#sheet select')"), click(f"{opt}[{i}]")
            eq(p.js("document.querySelector('#sheet select').value"), kind)
            for n in ((1, 2) if kind == "voice" else (1,)):
                assert len(every(n)) > 2, kind
        real, sound.missing = sound.missing, lambda kind: ["x"]
        try:
            p.js("(f => { f.querySelector('textarea').value = 'rain'; f.requestSubmit() })(document.querySelector('#sheet form')); 0")
            p.until("/jarvis-1\\.\\d-setup/.test(document.querySelector('#sheet a.get')?.href)", 10)
        finally:
            sound.missing = real

        page("story"), eq(every(0), ["4", "6", "8", "10", "12"])

        page("finder"), p.until("document.querySelector('.names').names.length === 3")
        for i in range(3):
            p.js("document.querySelector('.names').value = ''; 0"), click("document.querySelector('.names')"), click(f"{opt}[{i}]"), p.js("await new Promise(r => setTimeout(r, 300)); 0")
        eq(sorted(launched), ["F.exe", "N", "S"])                     # picked is opened

        page("films")
        state = p.js("Menu.state.studios || null") or w.get("/menu/state")["studios"]
        away = [s for s in state if s["why_not"]]
        eq(p.js("[...document.querySelectorAll('#sheet a.get')].map(a => [a.target, a.textContent])"), [["_blank", s["get"][0]] for s in away])
        assert away, "the pretend PC has no film models"
        for i, s in enumerate(state):
            p.js("__went = []; 0"), click(f"document.querySelectorAll('#sheet .pick')[{i}]")
            if s["why_not"]:
                eq(p.js("document.querySelector('#sheet .go').textContent"), s["get"][0])
                p.js("document.querySelector('#sheet textarea').value = 'a lighthouse'; document.querySelector('#sheet form').requestSubmit(); 0")
                eq(p.js("[__went[0], Menu.state.page]"), [s["get"][1], "films"])
        page("settings")
        before = (w.tmp / "config.json").read_bytes() if (w.tmp / "config.json").exists() else None
        assert p.js("[...document.querySelectorAll('#sheet a.get')].every(a => a.href.startsWith('https://'))")
        if before is not None:
            for i, s in enumerate(state):
                if s["why_not"] and not p.js(f"document.querySelectorAll('#sheet fieldset')[1].querySelectorAll('input')[{i}].checked"):
                    p.js(f"document.querySelectorAll('#sheet fieldset')[1].querySelectorAll('input')[{i}].click(); await new Promise(r => setTimeout(r, 200)); 0")
            eq((w.tmp / "config.json").read_bytes(), before)          # a part that is not here is never made the usual one
        eq(p.errors, [])


NAMES = {'briefing': ['morning briefing', 'briefing'], 'news': ['news'], 'reminders': ['reminders', 'reminder'], 'trip': ['my trip'], 'phone': ['phone calls', 'phone'], 'texts': ['text messages', 'texts'], 'films': ['make a film', 'film maker', 'movie maker'], 'library': ['films library', 'my movies'], 'story': ['story studio', 'story studios', 'stories'], 'sound': ['sound studio', 'sounds', 'music studio'], 'objects': ['3D objects', '3 D objects', 'three D objects'], 'sims': ['simulation'], 'fun': ['entertainment'], 'web': ['web studio'], 'youtube': ['YouTube page', 'YouTube menu'], 'record': ['recorder'], 'notes': ['notes'], 'memory': ['memory'], 'finder': ['files and apps', 'files', 'apps'], 'hands': ['take over'], 'hologram': ['holograms'], 'hearing': ['my hearing'], 'health': ['health check page'], 'settings': ['settings', 'setting']}
WAYS = ("open {}", "can you open the {} please", "show me the {}", "go to {} menu", "Jarvis, open up the {} page")


def spoken():
    """Every page opens for every usual way of asking, also over a simulation; lists open and are chosen from by voice; words are typed."""
    w = World(lambda body: "NOTES: none\nBRAIN")
    with study._chrome()(1280, 860) as c:
        p = c.page(w.url + "/?mute=1", "window.open = () => null;")
        p.until("!!(window.Menu && window.Lab && window.Bench && window.Typing && window.Hologram && window.Icons3D)", 40)
        p.js("Rec.start = () => {}; Web.open = async () => true; 0")
        say = lambda text: p.js(f"(cut(), show(''), await Promise.race([ask({json.dumps(text)}), new Promise(r => setTimeout(r, 6000))]), [Menu.state.page, document.querySelector('#answer').textContent.slice(0, 80)])")
        bad = []
        for page, names in NAMES.items():
            for name in names:
                for way in WAYS:
                    text = way.format(name).replace("page page", "page").replace("menu menu", "menu")
                    if page == "hands" and "show" in way:
                        continue
                    p.js("Menu.shut(); 0"); got = say(text)
                    if got[0] != page:
                        bad.append((text, got))
        eq(bad, [])
        say("open the simulations"), p.until("Lab.state.open"), eq(say("open the sound studio")[0], "sound"), eq(p.js("Lab.state.open"), False)      # the screen is cleared by itself
        shown = "document.querySelectorAll('#sheet .drop button').length"
        value = lambda n: p.js(f"[...document.querySelectorAll('#sheet select')].filter(e => e.offsetWidth)[{n}].value")
        say("open the pull down menu"), eq(p.js(shown), 4), say("choose sound effect"), eq((value(0), p.js(shown)), ("effect", 0))
        say("Jarvis, can you select music please"), eq(value(0), "music")
        say("open the second list"), assert_(p.js(shown) > 2)
        say("open the story studio"), say("choose twelve scenes"), eq(value(0), "12"), say("pick 4 scenes"), eq(value(0), "4")
        say("open the film maker"), say("choose Wan"), eq(p.js("document.querySelector('#sheet .pick:has(:checked) b').textContent.includes('Wan')"), True)
        say("open the story studio and type a shy dragon"), p.until("document.querySelector('#sheet textarea').value.includes('a shy dragon')")
        say("type who learns to sing"), eq(p.js("document.querySelector('#sheet textarea').value"), "a shy dragon who learns to sing")
        eq(p.errors, [])


def assert_(ok):
    assert ok


def main():
    check("ORDERS every page opens by voice, lists open and are chosen from, and words are typed", spoken)
    check("MENUS every choice in every pull-down opens, chooses, or leads to the page the missing part comes from", menus)


main()
done()
