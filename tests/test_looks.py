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
                    kinds = p.js("['#sheet button:not(.x,.go,.dictate)', '#clean', '#menu-open'].map(q => { const s = getComputedStyle(document.querySelector(q)); return [s.borderTopLeftRadius, s.borderTopRightRadius, s.cornerTopLeftShape, s.fontFamily, s.textTransform, s.borderTopWidth].join() })")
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


def types():
    """He writes what you say into the boxes on the menu pages, and only there."""
    w = World(lambda body: "NOTES: none\nA cloud, sir.")
    with study._chrome()(1280, 800) as c:
        p = c.page(w.url + "/?mute=1", "window.CHROME_EARS = true; window.__on = 0; window.webkitSpeechRecognition = window.SpeechRecognition = class { start() { __on++; window.__rec = this; this.onaudiostart?.(); } stop() { __on = 0; this.onend?.(); } }; navigator.mediaDevices && (navigator.mediaDevices.getUserMedia = async () => { throw new Error('none'); });")
        p.until("!!(window.Typing && window.Skins && window.Icons3D)", 40)
        p.js("window.__asked = []; const real = ask; ask = (t, ...r) => { __asked.push(t); return real(t, ...r); }; window.heard = t => __rec.onresult({resultIndex: 0, results: [Object.assign([{transcript: t}], {isFinal: true})]}); 0")
        for page in p.js("[...document.querySelectorAll('#menu button')].map(b => b.dataset.page)"):      # every box on every page has one; a password never does
            p.js(f"Menu.open('{page}'); 0"), p.until(f"Menu.state.page === '{page}' && !document.querySelector('#sheet').hidden"), time.sleep(.12)
            eq((page, p.js("[...document.querySelectorAll('#sheet textarea, #sheet input[type=text]')].filter(b => !b.parentNode.querySelector('.dictate')).length + document.querySelectorAll('#sheet [type=password] ~ .dictate').length")), (page, 0))
        def hear(t):
            p.js(f"heard({json.dumps(t)}); 0"), time.sleep(.95)
        value = lambda q="#sheet textarea": p.js(f"document.querySelector({json.dumps(q)}).value")
        p.js("Menu.open('story'); 0"), p.until("Menu.state.page === 'story' && document.querySelector('#sheet h2').textContent === 'Story studio' && !!document.querySelector('#sheet .dictate')"), eq(p.js("document.activeElement.tagName"), "TEXTAREA")
        p.js("document.querySelector('#sheet .dictate').click(); 0"), p.until("Typing.on && __on > 0")
        hear("A shy dragon who learns to sing."), eq(value(), "A shy dragon who learns to sing.")
        hear("He is green."), eq(value(), "A shy dragon who learns to sing. He is green.")
        hear("Delete that."), eq(value(), "A shy dragon who learns to sing."), eq(p.js("[Typing.on, __asked.length]"), [True, 0])
        hear("Clear the box."), eq(value(), ""), hear("New one."), hear("New line."), hear("Second."), eq(value(), "New one.\nSecond.")
        hear("Done."), eq(p.js("[Typing.on, Ears.on, __asked.length]"), [False, False, 0])
        p.js("document.querySelector('#sheet .dictate').click(); 0"), p.until("Typing.on && Ears.on"), hear("Jarvis, what time is it?"), eq(p.js("[Typing.on, __asked.length]"), [False, 1]), eq(value(), "New one.\nSecond.")
        p.js("Menu.open('phone'); 0"), p.until("Menu.state.page === 'phone'"), time.sleep(.5)
        def ask_(t):
            p.js(f"ask({json.dumps(t)}); 0"), time.sleep(.2)
        ask_("type Ana in the name box"), eq(value("#sheet input[placeholder=Name]"), "Ana")
        p.js("Typing.begin(document.querySelector('#sheet input[placeholder=Number]')); 0"), p.until("Typing.on && Ears.on"), hear("Five five five, zero one double two."), eq(value("#sheet input[placeholder=Number]"), "5550122")
        p.js("Menu.shut(); 0"), p.until("!Typing.on && !Ears.on")          # the page closes: he stops listening
        p.js("Menu.open('web'); 0"), p.until("Menu.state.page === 'web'"), time.sleep(.5)
        ask_("type canva dot com slash home"), eq(value("#sheet input"), "canva.com/home")
        p.js("Menu.open('story'); 0"), p.until("Menu.state.page === 'story'"), time.sleep(.5), p.js("Typing.begin(document.querySelector('#sheet textarea')); 0"), p.until("Typing.on && Ears.on")
        p.js("window.__sent = 0; document.querySelector('#sheet form').addEventListener('submit', e => { e.preventDefault(); e.stopImmediatePropagation(); __sent++; }, true); 0")
        hear("A lost whale."), hear("Send it."), eq(p.js("[__sent, Typing.on]"), [1, False])
        eq(p.errors, [])


def spoken():
    """Ask for any page by voice, then just speak: he types there. Hands-free, and with one press of the microphone."""
    w = World(lambda body: "NOTES: none\nA cloud, sir.")
    with study._chrome()(1280, 800) as c:
        p = c.page(w.url + "/?mute=1", "window.CHROME_EARS = true; window.webkitSpeechRecognition = window.SpeechRecognition = class { start() { window.__rec = this; this.onaudiostart?.(); } stop() { this.onend?.(); } }; navigator.mediaDevices && (navigator.mediaDevices.getUserMedia = async () => { throw new Error('none'); });")
        p.until("!!(window.Typing && window.Skins && window.Icons3D)", 40)
        p.js("window.__chat = []; const real = post; post = (u, b) => { if (u === '/chat') __chat.push(b.message); return real(u, b); }; window.heard = t => __rec.onresult({resultIndex: 0, results: [Object.assign([{transcript: t}], {isFinal: true})]}); 0")
        def hear(t, wait=1.5):
            p.js(f"heard({json.dumps(t)}); 0"), time.sleep(wait)
        value = lambda: p.js("Typing.on ? document.activeElement.value : null")
        pages = p.js("[...document.querySelectorAll('#menu button')].map(b => [b.textContent.trim(), b.dataset.page])")
        p.js("Ears.start(true); 0"), p.until("Ears.on && Ears.free && !!window.__rec")
        bad, typed = [], []
        for name, page in pages:
            hear(f"Open the {name} page." if page == 'youtube' else f"Open {name}.", 1.3)      # "open YouTube" is YouTube itself
            try:
                p.until(f"Menu.state.page === '{page}'", 6)
            except Exception:
                bad.append((name, "did not open", p.js("Menu.state.page"))); continue
            time.sleep(.6)
            if not p.js("[...document.querySelectorAll('#sheet textarea,#sheet input[type=text]')].some(b => b.getClientRects().length && !b.disabled && !b.readOnly)"):
                continue
            if not p.js("Typing.on"):
                bad.append((name, "is not typing")); continue
            before = value(); hear("Seven green whales.", 1.1); after = value()
            typed.append(name) if after != before or "Number" in (p.js("Typing.box") or "") else bad.append((name, "typed nothing", after))
        print("   types on:", ", ".join(typed)); eq(bad, []), eq(p.js("__chat"), [])
        hear("Close it."), hear("Open YouTube."), p.until("!!Web.show"), hear("Seven whales."), eq(p.js("[__chat.length, Typing.on]"), [0, False]), hear("Open notes."), p.until("Menu.state.page === 'notes' && Typing.on")      # over a film
        hear("Close it."), eq(p.js("[Menu.state.page, Typing.on, Ears.free]"), ["", False, True])
        hear("Jarvis, can you open the story studio please?"), p.until("Menu.state.page === 'story' && Typing.on"), hear("A shy dragon learns to sing.", 1.1), eq(value(), "A shy dragon learns to sing.")
        hear("Jarvis, type he is green.", 1.1), eq(value(), "A shy dragon learns to sing. he is green.")
        hear("Jarvis, change green to blue.", 1.1), eq(value(), "A shy dragon learns to sing. he is blue.")
        hear("Done.", 1.1), eq(p.js("[Typing.on, Ears.free, Menu.state.page]"), [False, True, "story"])
        hear("Close the page."), hear("Open story studio and type a lost whale."), p.until("Typing.on"), eq(value().lower().rstrip("."), "a lost whale")
        hear("Close it."), p.js("Ears.stop(); Ears.start(false); 0"), p.until("Ears.on && !Ears.free")      # one press of the microphone
        hear("Open the story studio."), p.until("Menu.state.page === 'story' && Typing.on && Ears.on"), hear("A small robot.", 1.1), eq(value(), "A small robot.")
        hear("The dog will open the door.", 1.1), eq(value(), "A small robot. The dog will open the door."), eq(p.js("[Typing.on, Menu.state.page]"), [True, "story"])      # a story, not an order
        eq(p.js("__chat"), []), eq(p.errors, [])


def edits():
    """He changes and erases what stands in the box when you ask, by voice and typed; undo brings it back; other words are still written down."""
    w = World(lambda body: "The kind whale sings at night." if "You edit a text" in json.dumps(body["system"]) else "NOTES: none\nA cloud, sir.")
    with study._chrome()(1280, 800) as c:
        p = c.page(w.url + "/?mute=1", "window.CHROME_EARS = true; window.webkitSpeechRecognition = window.SpeechRecognition = class { start() { window.__rec = this; this.onaudiostart?.(); } stop() { this.onend?.(); } }; navigator.mediaDevices && (navigator.mediaDevices.getUserMedia = async () => { throw new Error('none'); });")
        p.until("!!(window.Typing && window.Skins && window.Icons3D)", 40)
        p.js("Menu.open('story'); 0"), p.until("document.querySelector('#sheet h2')?.textContent === 'Story studio' && !!document.querySelector('#sheet .dictate')")
        p.js("window.T = document.querySelector('#sheet textarea'); Typing.begin(T); 0"), p.until("Typing.on && !!window.__rec")
        def after(start, order):
            return p.js(f"T.value = {json.dumps(start)}; Typing.hear({json.dumps(order)}); T.value")
        S = "A shy dragon sings. The dragon is green, and he loves the sea."
        for order, want in (
                ("Delete the last word.", "A shy dragon sings. The dragon is green, and he loves the"), ("Erase the last three words.", "A shy dragon sings. The dragon is green, and he"),
                ("Delete the last sentence.", "A shy dragon sings."), ("Change dragon to whale.", "A shy dragon sings. The whale is green, and he loves the sea."),
                ("Replace all dragon with whale", "A shy whale sings. The whale is green, and he loves the sea."), ("Change shy to brave, please.", "A brave dragon sings. The dragon is green, and he loves the sea."),
                ("Delete the word green", "A shy dragon sings. The dragon is, and he loves the sea."), ("Remove and he loves the sea.", "A shy dragon sings. The dragon is green,."),
                ("Add blue after shy.", "A shy blue dragon sings. The dragon is green, and he loves the sea."), ("Insert very before green", "A shy dragon sings. The dragon is very green, and he loves the sea."),
                ("Add Hello at the beginning", "Hello " + S), ("Capitalize shy dragon", "A Shy Dragon sings. The dragon is green, and he loves the sea."), ("Clear the box", ""),
                ("Change the word elephant to mouse", S), ("Remove the hats and they laugh.", S + " Remove the hats and they laugh."), ("He may change his mind.", S + " He may change his mind.")):
            eq((order, after(S, order)), (order, want))
        eq(after("One.\nTwo.\nThree.", "Delete the last line"), "One.\nTwo.")
        after(S, "Change dragon to whale"), eq(p.js("Typing.hear('Undo that.'); T.value"), S), eq(p.js("Typing.hear('Redo'); T.value"), S.replace("The dragon", "The whale"))
        p.js(f"T.value = {json.dumps(S)}; Typing.hear('Make it shorter and kinder.'); 0"), p.until("T.value === 'The kind whale sings at night.'", 10)
        assert "Make it shorter and kinder" in json.dumps(w.claude.seen[-1]["messages"]) and "loves the sea" in json.dumps(w.claude.seen[-1]["messages"])
        eq(p.js("Typing.hear('Undo'); T.value"), S), assert_on(p)
        p.js("Typing.end(); T.value = 'A red kite.'; window.__asked = 0; 0")                                   # the same without the microphone, in the line below
        def ask(t):
            p.js(f"ask({json.dumps(t)}); 0"), time.sleep(.3)
            return p.js("T.value")
        eq((ask("change red to blue"), ask("delete the last word"), ask("undo")), ("A blue kite.", "A blue", "A blue kite."))
        n = len(w.claude.seen); ask("make a wish list for my garden"), ask("what is the moon"), time.sleep(.5)
        eq(p.js("T.isConnected ? T.value : 'closed'") in ("A blue kite.", "closed"), True); assert len(w.claude.seen) > n
        p.js("Menu.open('sims'); 0"), time.sleep(.5), p.js("window.T = document.querySelector('#sheet textarea'); Typing.begin(T); 0"), eq(after("a red kite", "change red to blue"), "a blue kite")
        eq(p.errors, [])
    assert not w.post("/edits/change", {"text": "", "order": "x"})["ok"]


def assert_on(p):
    assert p.js("Typing.on"), "he goes on typing after a change"


def long():
    """Ten thousand letters fit into every large box, and all of them arrive where they are used."""
    text = ("A small lighthouse helps a lost whale find its way home through the storm. " * 140)[:9990] + " THE END."
    assert len(text) >= 9999
    w = World(lambda body: "NOTES: none\nA cloud, sir.")
    last = lambda: json.dumps(w.claude.seen[-1]["messages"])
    w.post("/chat", {"message": text, "session": "l"}), check_in(last())
    for _ in range(5):
        w.post("/chat", {"message": text, "session": "l"})
    assert last().count("THE END.") <= 4 and w.claude.seen[-1]["messages"][0]["role"] == "user"      # older long texts make room
    r = w.post("/remember", {"text": text}); assert r["ok"], r
    w.post("/story/write", {"idea": text, "scenes": 2}), check_in(last())
    w.post("/sim/ask", {"q": text, "session": "l"}), check_in(last())
    before = len(w.claude.seen); w.post("/sculpt/ask", {"q": text, "session": "l"}); assert len(w.claude.seen) > before; check_in(last())
    assert "THE END" in w.post("/hands/ask", {"task": text})["say"]
    import phone
    import sound
    sent, real, file = [], (phone.draft, phone.os.startfile), phone.FILE
    try:
        phone.FILE, phone.draft = w.tmp / "contacts.json", lambda n, m: sent.append((n, m))
        r = w.post("/phone/text", {"who": "555 0100", "message": text}); assert r["ok"] and r["message"].endswith("THE END.") and "Copy message" in r["say"] and sent[-1][1] == "", (r["say"], sent)
        w.post("/phone/text", {"who": "555 0100", "message": "Short."}), eq(sent[-1][1], "Short.")
    finally:
        (phone.draft, phone.os.startfile), phone.FILE = real, file
    assert sound.TEXT >= 10000 and 3900 < len(sound.sung("la la la\n" * 1100)) <= sound.SONG and len(sound.brief(text)) <= 800
    with study._chrome()(1280, 800) as c:
        p = c.page(w.url + "/?mute=1")
        p.until("!!(window.Typing && window.Skins && window.Icons3D)", 40)
        n = 0
        for page in p.js("[...document.querySelectorAll('#menu button')].map(b => b.dataset.page)"):
            p.js(f"Menu.open('{page}'); 0"), p.until(f"Menu.state.page === '{page}' && !document.querySelector('#sheet').hidden"), time.sleep(.12)
            got = p.js(f"[...document.querySelectorAll('#sheet textarea')].map(b => {{ Typing.put(b, {json.dumps(text)}); return b.value.length }})"); n += len(got)
            assert all(x == len(text) for x in got), (page, got)
        assert n >= 6, n
        p.js(f"window.__t = performance.now(); document.querySelector('#say').value = {json.dumps(text)}; document.querySelector('#bar').requestSubmit(); 0"), p.until("document.querySelector('#answer').textContent.includes('cloud')", 15), check_in(last())
        eq(p.errors, [])


def check_in(seen):
    assert "THE END." in seen, seen[-300:]


if __name__ == "__main__":
    check("INTERFACES nine to change into by hand or voice, each keeps every page, stays on the screen and is remembered; the displays show real numbers", interfaces)
    check("TYPING every box on the menu pages can be spoken into; orders stay orders; passwords are left alone", types)
    check("SPOKEN every menu page opens when asked, and then you just speak and he types", spoken)
    check("EDITS he changes, erases and undoes what stands in a box when asked, and still writes down everything else", edits)
    check("LONG ten thousand letters fit into every large box and arrive whole", long)
    done()
