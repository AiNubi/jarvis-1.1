"""Prompts 01 to 04 offline: the galaxy, the brain, the voice, the butler and the memory."""
from bench_kit import *
from cdp import Chrome

mode = {"reply": None}


def brain(body):
    if mode["reply"] is not None:
        return mode["reply"]
    q = user_text(body)
    system = body["system"][1]["text"]
    found = [int(x) for x in __import__("re").findall(r"NOTE (\d+):", system)]
    if "favourite" in q:
        return "NOTES: none\nTea, sir, though nobody asks."
    if "everything" in q:
        return "NOTES: " + ", ".join(map(str, found)) + "\nA panoramic view, sir."
    return f"NOTES: {found[0] if found else 'none'}, 999\nEighteen kilos a week, sir."


w = World(brain)


def chat_shape():
    r = w.post("/chat", {"message": "What does the Harbour Hotel take?", "session": "a"})
    eq(r["nodes"], [w.brain.notes.index(next(n for n in w.brain.notes if n["label"] == "Harbour Hotel Account"))])
    eq((r["answer"], r["model"]), ("Eighteen kilos a week, sir.", "claude-sonnet-5-6"))
    b, h = w.claude.seen[-1], {k.lower(): v for k, v in w.claude.heads[-1].items()}
    eq(b["output_config"], {"effort": "low"})
    assert not {"temperature", "top_p", "top_k", "thinking", "tools"} & set(b), b.keys()
    eq((h["anthropic-version"], h["x-api-key"]), ("2023-06-01", FAKE_KEY))


def prefix():
    w.post("/chat", {"message": "And when does it renew?", "session": "a"})
    a, b = w.claude.seen[-2:]
    eq(a["system"][0], b["system"][0])
    assert "Your underlying model is claude-sonnet-5-6." in a["system"][0]["text"] and "razor wit" in a["system"][0]["text"]
    eq([m["role"] for m in b["messages"]], ["user", "assistant", "user"])
    assert "Harbour" in b["system"][1]["text"], "the follow-up lost its subject"


def failures():
    import model as m
    for reply, word in [((401, "authentication_error", "x"), "refused the API key"), ((404, "not_found_error", "model"), "cannot use the model"),
                        ((400, "invalid_request_error", "Your credit balance is too low"), "no credit"), ((529, "overloaded_error", "x"), "busy"),
                        ({"stop_reason": "refusal", "content": []}, "declined"), ({"content": []}, "train of thought")]:
        mode["reply"] = reply
        r = w.post("/chat", {"message": "hello"})
        assert word in r["answer"] and "\n" not in r["answer"] and "Traceback" not in r["answer"], (reply, r)
    mode["reply"] = None
    w.conf["model"]["api_key"] = m.PLACEHOLDER
    w.write()
    n = len(w.claude.seen)
    r = w.post("/chat", {"message": "hello"})
    w.conf["model"]["api_key"] = FAKE_KEY
    w.write()
    assert "key is missing" in r["answer"] and len(w.claude.seen) == n, r


def sealed_server():
    for p in ("/config.json", "/../config.json", "/..%2fconfig.json", "/%2e%2e/config.json", "/..%5cconfig.json", "/server.py", "/notes/Company/Staff%20Rota.md", "/C:/Windows/win.ini"):
        s, _, data = w.raw(p)
        assert s == 404 and b"api_key" not in data, (p, s)
    eq(w.raw("/chat", {"message": "x"}, {"Origin": "https://evil.example"})[0], 403)
    eq(w.raw("/chat", {"message": "x"}, {"Origin": "null"})[0], 403)
    eq(w.raw("/index.html", None, {"Host": "evil.example"})[0], 403)
    eq(w.raw("/chat", {"message": "x"}, {"Content-Type": "text/plain"})[0], 415)
    for p in ("/", "/graph-data.js", "/voice.js", "/lab.js"):
        assert FAKE_KEY.encode() not in w.raw(p)[2]


def capture_fails_aloud():
    old, w.brain.notes_dir = w.brain.notes_dir, w.tmp / "config.json" / "nowhere"
    r = w.post("/remember", {"text": "this cannot be written"})
    w.brain.notes_dir = old
    assert r["ok"] is False and "not remembered" in r["say"], r


check("P01 /chat returns answer, nodes and the model that replied", chat_shape)
check("P03 the system prefix is identical between turns and names the model", prefix)
check("P01 every key and balance failure is one plain sentence", failures)
check("P01 config.json, notes and code are not reachable; other sites are refused", sealed_server)
check("P04 a capture that cannot be written says so", capture_fails_aloud)

with Chrome() as chrome:
    p = chrome.page(w.url + "/", before=SPEECH_STUB)

    def loads():
        p.until("window.Galaxy && window.Lab && window.Bench && !!document.querySelector('#galaxy canvas')", 40, "the galaxy")
        eq(p.js("document.querySelector('#count').textContent"), f"{len(w.brain.notes)} notes indexed")
        assert p.js("GRAPH.nodes.every((n, i) => n.id === i) && GRAPH.links.length >= 2")
        assert p.js("Galaxy.G.controls().autoRotate"), "no idle rotation"
        eq(p.errors, [])

    def in_frame():
        p.until("""Galaxy.nodes.every(n => { const s = Galaxy.G.graph2ScreenCoords(n.x, n.y, n.z);
            return s.x > 0 && s.x < innerWidth && s.y > 0 && s.y < innerHeight; })""", 10, "every star to be on screen")

    def greeting():
        time.sleep(.4)
        eq(p.js("__said"), [])
        p.click(640, 300)
        p.until("__said.length")
        eq(p.js("__said"), ["Hello, sir."])
        eq(p.js("__voice"), "Google UK English Male")

    def moves():
        p.js("Galaxy.dim(); 0")                                         # the first click may have landed on a star
        p.js("document.querySelector('#say').value='What does the Harbour Hotel take?'; document.querySelector('#send').click(); 0")
        p.until("Galaxy.chosen !== null")
        eq(p.js("document.querySelector('#panel-title').textContent"), "Harbour Hotel Account")
        eq(p.js("document.querySelector('#chip').textContent"), "claude-sonnet-5-6")
        p.until("__said.at(-1) === 'Eighteen kilos a week, sir.'")
        p.js("Galaxy.dim(); ask('What is your favourite drink?').then(() => window.__x = 1); 0")
        p.until("window.__x")
        eq(p.js("Galaxy.chosen"), None)
        assert p.js("document.querySelector('#panel').hidden"), "small talk moved the camera"
        p.js("ask('Tell me everything about the hotel, tier, rent, weekend and shop'); 0")
        p.until("Galaxy.lit && Galaxy.lit.length >= 4")
        eq(p.js("Galaxy.chosen"), None)

    def finish_window():
        p.js("window.__sent = []; window.__post = post; post = async (u, b) => { __sent.push([u, b.message || b.text, performance.now()]); return {answer: 'x', nodes: []}; }; Ears.on = true; 0")
        p.until("!Mouth.talking && performance.now() - Mouth.endedAt > 750")      # while he speaks he rightly ignores what he hears
        t = p.js("const t0 = performance.now(); Ears.hear('What does the', true); setTimeout(() => Ears.hear('Harbour Hotel take', true), 600); t0")
        p.until("__sent.length")
        sent = p.js("__sent")
        eq(sent[0][1], "What does the Harbour Hotel take")
        assert 1280 <= sent[0][2] - t <= 2000, sent[0][2] - t
        p.js("__sent = []; window.__speakMs = 5000; speak('a very long line'); 0")
        p.until("Mouth.talking")
        p.js("Ears.hear('stop', false); 0")
        eq(p.js("Mouth.talking"), 0)
        eq(p.js("__sent.length"), 0)
        p.js("window.__speakMs = 30; 0")

    def free():
        p.js("__sent = []; Ears.on = true; Ears.free = true; Ears.hear('what does the hotel take', true); 0")
        p.until("__sent.length")
        eq(p.js("__sent[0][1]"), "what does the hotel take")                     # no name needed
        p.js("__sent = []; Ears.hear('um', true); 0")
        time.sleep(1.2)
        eq(p.js("__sent.length"), 0)
        p.until("!Mouth.talking")
        p.js("Ears.hear('hey Jarvis, what does the shop take', true); 0")
        p.until("__sent.length")
        eq(p.js("__sent[0][1]"), "what does the shop take")                      # but the name still works
        eq(p.js("['Jarvis stop', 'ok Travis, hello', 'Jervis news', 'the jarvis film'].map(t => NAME.test(t))"), [True, True, True, False])

    def own_voice():
        p.until("!Mouth.talking")
        p.js("__sent = []; window.__speakMs = 600; speak('Eighteen kilos a week for the hotel, sir'); Ears.hear('eighteen kilos', false); 0")
        p.until("!Mouth.talking")
        p.js("Ears.hear('eighteen kilos a week for the hotel sir', true); 0")    # his echo, arriving after he has finished
        time.sleep(1.2)
        eq(p.js("__sent.length"), 0)
        p.js("Ears.hear('go ahead with the hotel', true); 0")                    # you, once he is quiet, even in his words
        p.until("__sent.length")
        eq(p.js("__sent[0][1]"), "go ahead with the hotel")
        p.until("__sent.length && !Mouth.talking")
        p.js("__sent = []; speak('Adult mode is on, sir. This is a long story about a cat'); Ears.hear('adult mode on', true); 0")
        eq(p.js("[Ears.buffer, Mouth.talking]"), ["", 1])
        p.js("Ears.hear('adult mode off', true); 0")                             # always counts, also said over him
        eq(p.js("Mouth.talking"), 0)
        p.until("__sent.length")
        eq(p.js("__sent[0][1]"), "adult mode off")
        p.js("window.__speakMs = 30; 0")

    def hands_free():
        p.js('''window.CHROME_EARS = true; window.webkitSpeechRecognition = window.SpeechRecognition = class { start() { this.onaudiostart?.(); } stop() {} }; Ears.on = false; Ears.rec = null; document.querySelector('#wake').click(); 0''')
        p.until('Ears.live', 10)
        eq(p.js("[Ears.on, Ears.free, Ears.live, localStorage.getItem('jarvis-hands-free')]"), [True, True, True, "1"])
        p.js("Ears.rec.onerror({error: 'network'}); 0")
        eq(p.js("[Ears.on, document.querySelector('#answer').textContent.includes('speech service')]"), [False, True])
        p.js("Ears.rec = null; localStorage.clear(); 0")
        p.js("post = __post; Ears.on = Ears.free = false; 0")

    def cleaned():
        p.js('''window.__asked = []; window.__old = [Mic.open, Mic.peaks]; Mic.release(); Mic.peaks = async () => null; localStorage.removeItem('jarvis-mic');
            Mic.open = async (id, more) => { __asked.push(more || null); if (window.__refuse && more?.voiceIsolation) throw new Error('no'); const t = {readyState: 'live', stop() {}, getSettings: () => ({noiseSuppression: true, echoCancellation: more?.voiceIsolation ? 'all' : true})}; return {getTracks: () => [t], getAudioTracks: () => [t]}; }; 0''')
        p.js("await Mic.pick(); 0")                                      # no microphone stood out: still never a raw one
        eq(p.js("[__asked.at(-1).echoCancellation, __asked.at(-1).noiseSuppression, !!Mic.track, Mic.cleaning]"), [{"ideal": "all"}, True, True, "background noise is reduced, everything this PC plays is removed"])
        p.js("window.__refuse = true; Mic.release(); await Mic.pick(); 0")
        eq(p.js("[__asked.at(-1).echoCancellation, Mic.cleaning]"), [True, "background noise is reduced, my own voice is removed"])
        p.js("Mic.release(); [Mic.open, Mic.peaks] = __old; 0"), eq(p.js("Mic.cleaning"), "")

    def remember():
        n = p.js("Galaxy.nodes.length")
        p.js("ask('Remember that the finish window should be 900 milliseconds for the Harbour Hotel Account'); 0")
        p.until(f"Galaxy.nodes.length === {n + 1} && Galaxy.chosen === {n}", 10)
        eq(p.js("document.querySelector('#count').textContent"), f"{n + 1} notes indexed")
        assert p.js(f"Galaxy.links.some(l => (l.target.id ?? l.target) === {n})"), "the new star has no link"
        assert "Committed to memory" in p.js("__said.at(-1)")
        files = list((w.tmp / "notes" / "captures").glob("*.md"))
        eq(len(files), 1)
        text = files[0].read_text(encoding="utf-8")
        assert time.strftime("%Y-%m-%d") in text and "900 milliseconds" in text
        r = w.post("/chat", {"message": "What should the finish window be, in milliseconds?", "session": "fresh"})
        eq(r["nodes"][0], n)
        eq(len(json.loads((w.tmp / "graph-data.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))["nodes"]), n + 1)

    def mute():
        q = chrome.page(w.url + "/?mute=1", before=SPEECH_STUB)
        q.until("window.Galaxy", 40)
        q.click(640, 300)
        q.js("await speak('nothing'); await tell('nothing at all')")
        time.sleep(.3)
        eq(q.js("__said"), [])

    check("P01 the page loads and the graph renders, ids equal indexes, no errors", loads)
    check("P01 the opening view holds every star, linked or not", in_frame)
    check("P02/03 the greeting waits for the first click, then one line in a British voice", greeting)
    check("P03 a source flies the camera, small talk does not, four or more light a cluster", moves)
    check("P02 a mid-sentence pause is one sentence; stop is instant", finish_window)
    check("P02 hands-free answers without his name, and ignores an um", free)
    check("P02 hands-free does not answer his own voice", own_voice)
    check("P02 hands-free turns on, is remembered, and says when it fails", hands_free)
    check("P02 the microphone is always cleaned of noise and of his own voice", cleaned)
    check("P04 remember that: file, live star, link, and a source in the next answer", remember)
    check("P02 a ?mute=1 tab never speaks", mute)
done()
