"""Offline: the free local brain (a fake Ollama), LTX on this PC (a fake ComfyUI) and MiniMax H3 (a fake MiniMax). Nothing is spent."""
import contextlib
import io

from bench_kit import *
import cinema
import hands_drive
import local
import study
import studios

FAKE_MM_KEY = "mm-test-SHUSHSHUSH"
log, st = [], {"ollama": None, "comfy": "ok", "polls": 1, "mm": None, "mm_status": "succeeded"}
FILM = b"\0\0\0\x18ftypmp42" + b"y" * 4000
shot = {"title": "Black Hole", "still": "A black hole. no text, no watermark, no faces, not an illustration.", "motion": "A slow push-in.", "say": "Mind the horizon, sir."}


def ollama(body):
    if st.get("garbled"):
        st["garbled"] -= 1
        return 500, {"error": "invalid arguments in call to tool \"story\": invalid character 'V' after object key:value pair repair failed to produce valid JSON arguments."}
    if st["ollama"]:
        return st["ollama"]
    names = {t["function"]["name"] for t in body.get("tools") or []}
    if "shot" in names:
        return 200, {"message": {"content": "", "tool_calls": [{"id": "c1", "function": {"name": "shot", "arguments": shot}}]}, "done_reason": "stop"}
    return 200, {"message": {"content": "NOTES: 0\nAt seven, sir."}, "done_reason": "stop"}


def garbled():
    tool = [{"name": "shot", "description": "x", "input_schema": {"type": "object"}}]
    asked = lambda: sum(1 for x in log if x[1] == "/api/chat")
    st["ollama"], n, st["garbled"] = None, asked(), 2
    r = local.claude("s", [{"role": "user", "content": "a film"}], tools=tool, name="gemma4:12b")
    assert r["content"][0]["name"] == "shot" and asked() == n + 3, "a garbled answer was not asked for again"
    n, st["garbled"] = asked(), 9
    try:
        local.claude("s", [{"role": "user", "content": "a film"}], tools=tool, name="gemma4:12b")
        raise AssertionError("nine garbled answers were accepted")
    except local.model.ModelError as e:
        assert "garbled" in str(e) and "JSON" not in str(e) and asked() == n + 3, e
    finally:
        st["garbled"] = 0


class Everything(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, code, obj):
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def go(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        body, p = json.loads(raw) if raw else None, self.path
        log.append((self.command, p, body, self.headers.get("Authorization")))
        seen = sum(1 for x in log if x[1] == p)
        if p == "/api/chat":
            code, r = ollama(body)
            if body["stream"] and code == 200:
                lines = [{"message": {"content": w}, "done": False} for w in ("one ", "two")] + [{"message": {"content": ""}, "done": True, "done_reason": "stop"}]
                return self.out(200, b"".join(json.dumps(x).encode() + b"\n" for x in lines))
            return self.out(code, {**r, "model": body["model"]} if code == 200 else r)
        if p == "/api/ps":
            return self.out(200, {"models": [{"name": "gemma4:12b"}, {"name": "somebody-elses:7b"}]})
        if p == "/system_stats":
            return self.out(200, {"system": {"comfyui_version": "0.50.0"}})
        if p == "/prompt":
            return self.out(200, {"prompt_id": f"p{len(log)}"}) if st["comfy"] != "refuse" else self.out(400, {"error": "bad node"})
        if p.startswith("/history/"):
            if seen <= st["polls"]:
                return self.out(200, {})
            if st["comfy"] == "oom":
                return self.out(200, {p[9:]: {"status": {"status_str": "error", "messages": [["execution_error", {"exception_message": "CUDA out of memory"}]]}}})
            return self.out(200, {p[9:]: {"status": {"status_str": "success"}, "outputs": {"save": {"images": [{"filename": "film_1.mp4", "subfolder": "jarvis", "type": "output"}], "animated": [True]}}}})
        if p.startswith("/view?") or p == "/files/h3.mp4":
            return self.out(200, FILM)
        if p.startswith("/object_info/"):
            return self.out(200, {"models": [v for x in studios.STUDIOS.values() if isinstance(x, studios.Ltx) for v in x.DEFAULTS.values()]})
        if p == "/watch":
            return self.out(200, PAGE)
        if p == "/v2/video_generation":
            return self.out(*st["mm"]) if st["mm"] else self.out(200, {"task_id": f"{len(log)}"})
        if p.startswith("/v2/query/"):
            status = "running" if seen <= st["polls"] else st["mm_status"]
            return self.out(200, {"task": {"status": status, "content": {"url": BASE + "/files/h3.mp4"}}})
        self.out(200, {})
    do_GET = do_POST = do_DELETE = go


# a page with a real three-second video that turns from red to blue
PAGE = b"""<!doctype html><title>Red to blue</title><body style="background:#333"><h1>Clip</h1><video width=640 height=360 muted src="data:video/mp4;base64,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"></video>"""

srv = ThreadingHTTPServer(("127.0.0.1", 0), Everything)
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
cinema.SCHEMES = ("http",)
studios.MiniMax.BASE, studios.MiniMax.POLL, studios.Ltx.POLL = BASE, .03, .03

noise = io.StringIO()
with contextlib.redirect_stderr(noise):
    w = World()
    w.conf["model"]["provider"] = "ollama"
    w.conf["ollama"] = {"url": BASE, "model": "gemma4:12b", "context": 32768}
    w.conf["films"] = {"provider": "ltx"}
    w.conf["ltx"] = {"dir": str(w.tmp / "ltx"), "port": srv.server_port}
    w.conf["minimax"] = {"api_key": "PUT-YOUR-KEY-HERE", "model": "MiniMax-H3", "resolution": "768P", "seconds": 6}
    w.write()

    def paths(since=0):
        return [f"{m} {p.split('?')[0]}" for m, p, *_ in log[since:]]

    def shoot(subject, **k):
        r = w.post("/sim/shot", {"subject": subject, **k})
        if r["kind"] != "shotjob":
            return r
        for _ in range(900):
            s = w.get("/sim/shotjob?id=" + r["job"])
            if s["status"] != "running":
                return s
            time.sleep(.02)
        raise AssertionError("the shot never ended")

    def brain():
        r = w.post("/chat", {"message": "When does the shop open?"})
        eq((r["answer"], r["model"], r["nodes"]), ("At seven, sir.", "gemma4:12b", [0]))
        body = log[-1][2]
        eq((body["options"]["num_ctx"], body["think"], body["model"]), (32768, False, "gemma4:12b"))
        assert "Your underlying model is gemma4:12b" in body["messages"][0]["content"]
        assert not w.claude.seen and all(x[3] is None for x in log), "the paid API was called, or a key was sent"

    def shapes():
        img = {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "QUJD"}}
        msgs = [{"role": "user", "content": "go"}]
        for i in range(4):
            msgs += [{"role": "assistant", "content": [{"type": "tool_use", "id": f"t{i}", "name": "screenshot", "input": {}}]},
                     {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": [img]}]}]
        out = local._messages([{"type": "text", "text": "a"}, {"type": "text", "text": "b"}], msgs)
        eq((out[0]["content"], out[2]["tool_calls"][0]["function"], out[3]["tool_name"]), ("a\n\nb", {"name": "screenshot", "arguments": {}}, "screenshot"))
        eq([bool(m.get("images")) for m in out if m["role"] == "user"], [False, False, False, True, True])
        got = []
        r = model.stream("s", [{"role": "user", "content": "x"}], None, "low", 100, got.append, lambda: False)
        eq((r["text"], got, r["stop_reason"]), ("one two", ["one ", "two"], "end_turn"))

    def adult():
        w.conf["ollama"]["adult_model"] = "wild:12b"
        w.write()
        assert "your own click" in w.post("/chat", {"message": "Jarvis, adult mode on", "session": "a"})["answer"] and "a" not in w.brain.adult, "a voice turned adult mode on"
        assert "is on" in w.post("/menu/adult", {"session": "a"})["say"]
        r = w.post("/chat", {"message": "When does the shop open?", "session": "a"})
        body = json.dumps(log[-1][2])
        eq((r["model"], r["nodes"], log[-1][2]["model"]), ("wild:12b", [], "wild:12b"))
        assert "opens at seven" not in body and "Harbour" not in body, "the notes reached the uncensored model"
        eq(w.post("/chat", {"message": "hello", "session": "b"})["model"], "gemma4:12b")          # another tab is not in it
        assert "is off" in w.post("/chat", {"message": "turn off adult mode", "session": "a"})["answer"]
        w.post("/chat", {"message": "hello", "session": "a"})
        assert log[-1][2]["model"] == "gemma4:12b" and len(log[-1][2]["messages"]) == 2, "adult talk leaked into the standard brain"
        n = len(log)
        w.post("/chat", {"message": "what do my notes say about adult mode on phones", "session": "a"})
        eq((len(log), "a" in w.brain.adult), (n + 1, False))
        import server
        asks = ["What is the alarm code for my shop?", "what's my wifi password", "Who is my accountant?", "remind me of my card number"]
        fine = ["Write a toast for my friend's stag night", "What should I say to my date?", "Tell me a filthy joke", "What is a number station?"]
        eq([bool(server.ADULT_PRIVATE.match(t)) for t in asks + fine], [True] * 4 + [False] * 4)

    def brain_failures():
        for out, kind in (((404, {"error": "model 'gemma4:12b' not found"}), "no_local_model"), ((500, {"error": "CUDA out of memory"}), "busy")):
            st["ollama"] = out
            eq(w.post("/chat", {"message": "hello"})["error"], kind)
        st["ollama"] = None
        w.conf["ollama"]["url"] = "http://127.0.0.1:9"
        w.write()
        r = w.post("/chat", {"message": "hello"})
        w.conf["ollama"]["url"] = BASE
        w.write()
        assert r["error"] == "no_ollama" and "start the Ollama app" in r["answer"], r

    def not_installed():
        n = len(log)
        r = shoot("a black hole")
        assert "not installed" in r["say"] and len(log) == n, r

    def install():
        base, lt = w.tmp / "ltx", studios.STUDIOS["ltx"]
        for part in lt.missing():
            folder = next((base / "ComfyUI" / "models" / f[0] for k, f in lt.FOLDERS.items() if lt.conf()[k] == part), base)
            (folder / part).parent.mkdir(parents=True, exist_ok=True)
            (folder / part).write_bytes(b"x")
        eq(lt.missing(), [])

    def ltx():
        install()
        n = len(log)
        s = shoot("a black hole")
        eq((s["status"], s["say"], s["film"]["studio"], s["steps"]), ("done", shot["say"], "ltx", studios.Ltx.STEPS))
        eq(w.raw("/sim/film/" + s["film"]["id"])[2], FILM)
        eq([p for p in paths(n) if "/history" not in p], ["POST /api/chat", "GET /api/ps", "POST /api/generate", "GET /system_stats", "GET /object_info/UNETLoader", "GET /object_info/UnetLoaderGGUF", "GET /system_stats", "POST /prompt", "GET /view", "POST /free"])
        eq(next(x for x in log[n:] if x[1] == "/api/generate")[2], {"model": "gemma4:12b", "keep_alive": 0})
        g = next(x for x in log[n:] if x[1] == "/prompt")[2]["prompt"]
        eq((g["video"]["inputs"]["width"], g["video"]["inputs"]["height"], g["video"]["inputs"]["length"]), (640, 352, 121))
        for node in g.values():                                      # every wire leads to a node
            assert all(v[0] in g for v in node["inputs"].values() if isinstance(v, list)), node
        n = len(log)
        shoot("a black hole", vertical=True)
        g = next(x for x in log[n:] if x[1] == "/prompt")[2]["prompt"]
        eq((g["video"]["inputs"]["width"], g["video"]["inputs"]["height"]), (352, 640))
        eq(w.lab.camera.renders, [])                                 # free, so never counted against the hourly limit

    def studied():
        for bad in ("http://127.0.0.1/x", "http://192.168.1.1/x", "http://localhost/x"):
            try:
                study.check(bad)
                raise AssertionError("allowed " + bad)
            except cinema.StudioError as e:
                assert "public" in str(e), e
        from PIL import Image
        study.PRIVATE_OK = True
        seen = study.watch(BASE + "/watch")
        eq((seen["title"], len(seen["frames"]), seen["vertical"]), ("Red to blue", 8, False))
        first, last = (Image.open(io.BytesIO(seen["frames"][i])).convert("RGB") for i in (0, -1))
        a, b = first.getpixel((first.width // 2, first.height // 2)), last.getpixel((last.width // 2, last.height // 2))
        assert a[0] > 150 > a[2] and b[2] > 150 > b[0], ("the pictures must run from the start to the end", a, b)
        n = len(log)
        r = w.post("/sim/shot", {"subject": "but with a cat", "link": BASE + "/watch"})
        for _ in range(900):
            s = w.get("/sim/shotjob?id=" + r["job"])
            if s["status"] != "running":
                break
            time.sleep(.03)
        eq((s["status"], s["steps"][0], s["step"]), ("done", "Studying the video", 3))
        asked = [x[2] for x in log[n:] if x[1] == "/api/chat"]
        eq((len(asked), len(asked[0]["messages"][1]["images"])), (2, 2))
        assert "At seven, sir." in asked[1]["messages"][1]["content"] and "but with a cat" in asked[1]["messages"][1]["content"] and "ORIGINAL" in asked[1]["messages"][1]["content"]
        with study._chrome()() as c:
            p = c.page(w.url + "/?mute=1")
            p.until("!!window.Lab", 40)
            said = ["https://youtu.be/abc", "make a similar video https://youtu.be/abc", "study this https://x.com/v/1 but vertical", "what do my notes say about https://tidewater.example", "make me a video", "with minimax https://youtu.be/abc"]
            eq(p.js(f"{json.dumps(said)}.map(t => !!Lab.studyGate(t))"), [True, True, True, False, False, True])

    def other_models():
        base = w.tmp / "ltx" / "ComfyUI" / "models"
        for name, asked in (("wan", "a windmill with wan 2.2"), ("minimax-local", "a windmill with local minimax")):
            x = studios.STUDIOS[name]
            assert "not installed" in shoot(asked)["say"], name
            for k, folders in x.FOLDERS.items():
                (base / folders[0]).mkdir(parents=True, exist_ok=True)
                (base / folders[0] / x.conf()[k]).write_bytes(b"x")
            n = len(log)
            s = shoot(asked)
            eq((s["status"], s["film"]["studio"], s["film"]["q"]), ("done", name, "a windmill"))
            g = next(v for v in log[n:] if v[1] == "/prompt")[2]["prompt"]
            for node in g.values():
                assert all(v[0] in g for v in node["inputs"].values() if isinstance(v, list)), node
            assert not any(v[1].startswith("/v2/") for v in log[n:]), "a free model must never reach the paid site"
        s = shoot("a canyon", studio="wan")
        eq((s["film"]["studio"], w.lab.camera.renders), ("wan", []))
        say = lambda t: (lambda m: m and (m["name"].lower(), bool(m["free"] or m["here"])))(cinema.NAMED.search(t))
        eq([say(t) for t in ("x with minimax", "x with the local minimax h3", "x using minimax locally", "a woman with wan skin", "x with wan")],
           [("minimax", False), ("minimax", True), ("minimax", True), None, ("wan", False)])

    def menu_pages():
        import menu
        raw = '{\n  "model": {"api_key": "k",  "provider": "ollama"},\n  "films": {\n    "provider": "ltx"\n  },\n  "other": {"provider": "leave me"}\n}\n'
        real, model.CONFIG_FILE = model.CONFIG_FILE, w.tmp / "menu.json"
        try:
            model.CONFIG_FILE.write_text(raw, encoding="utf-8", newline="")
            menu.set_provider("films", "wan")
            eq(model.CONFIG_FILE.read_bytes().decode(), raw.replace('"ltx"', '"wan"'))
        finally:
            model.CONFIG_FILE = real
        eq(w.post("/menu/choose", {"what": "studio", "value": "evil"}).get("error"), "bad request")
        with study._chrome()(1280, 800) as c:
            p = c.page(w.url + "/?mute=1")
            p.until("!!(window.Menu && window.Lab && window.Bench && window.Galaxy)", 40)
            for page in ("news", "phone", "texts", "films", "library", "sims", "objects", "notes", "hands", "adult", "settings"):
                p.js(f"document.querySelector('#menu [data-page={page}]').click(); 0")
                p.until(f"Menu.state.page === '{page}' && document.querySelector('#sheet h2')?.textContent === document.querySelector('#menu [data-page={page}]').innerText.trim()")
            p.js("Skins.choose('original'); 0")                         # the look with the 3D icons
            p.until("window.Icons3D?.state.count === document.querySelectorAll('#menu button').length && Icons3D.state.frames > 2", 20)
            eq(p.js("[...document.querySelectorAll('#menu canvas')].filter(c => !c.getContext('2d').getImageData(0, 0, 112, 112).data.some((v, i) => i % 4 === 3 && v > 200)).length"), 0)
            assert FAKE_KEY not in p.js("JSON.stringify(Menu.state)") and FAKE_MM_KEY not in p.js("JSON.stringify(Menu.state)")
            p.js("[...document.querySelectorAll('#sheet .pick')].find(x => x.innerText.includes('Wan')).querySelector('input').click(); 0")
            p.until("!!document.querySelector('#sheet [role=status]').textContent")
            eq(p.js("document.querySelector('#sheet [role=status]').textContent"), "Saved: Wan 2.2.")
            eq(model.config()["films"]["provider"], "wan")
            p.js("document.querySelector('#menu [data-page=films]').click(); 0")
            p.until("Menu.state.page === 'films' && !!document.querySelector('#sheet .go')")
            p.js("document.querySelector('#sheet textarea').value = 'a quiet harbour'; document.querySelector('#sheet .go').click(); 0")
            p.until("Lab.state.film?.studio === 'wan' && document.body.classList.contains('busy-stage')", 20)
            eq(p.errors, [])
        w.conf["films"]["provider"] = "ltx"
        w.write()

    def the_news():
        import news
        feed = lambda *items: ("<rss><channel>" + "".join(f"<item><title>{t}</title><link>{u}</link><pubDate>Fri, 25 Dec 2026 10:00:00 GMT</pubDate>{x}</item>" for t, u, x in items) + "</channel></rss>").encode()
        asked, real = [], news._fetch
        def fake(url):
            asked.append(url)
            if "google" in url:
                return feed(("Moon base opens - Space Paper", "https://e.test/m", "<source url='https://e.test'>Space Paper</source>"))
            if "guardian" in url:
                raise OSError
            return feed(("&lt;img src=x onerror=alert(1)&gt;Rain &amp;amp; wind", "https://e.test/1", ""), ("Bad", "javascript:alert(1)", ""), ("Is it over?", "https://e.test/2", ""))
        news._fetch = fake
        news._cache.clear()
        try:
            r = w.get("/news/stories")
            eq(([s["title"] for s in r["stories"]], r["say"]), (["Rain & wind", "Is it over?"], "The top stories, sir. From BBC: Rain & wind. From BBC: Is it over?"))
            n = len(asked)
            w.get("/news/stories")
            eq(len(asked), n)
            eq(w.get("/news/stories?q=moon%20base")["say"], "The latest on moon base, sir. From Space Paper: Moon base opens.")
            try:
                news.read(b"<!DOCTYPE x [<!ENTITY a 'b'>]><rss/>")
                raise AssertionError("a feed with entities was read")
            except ValueError:
                pass
            with study._chrome()(1280, 800) as c:
                p = c.page(w.url + "/?mute=1")
                p.until("!!(window.Menu && window.Lab && window.Bench && window.Galaxy)", 40)
                hits = "(t => ROUTES.find(r => r.pattern.test(t))?.name || '')"
                for text in ("what's the news", "Jarvis, tech news please", "read me the headlines", "any news today?"):
                    eq((text, p.js(f"{hits}({json.dumps(text)})")), (text, "news"))
                eq(p.js(f"{hits}('what is the latest news about space')"), "news about")
                for text in ("any news on my invoice", "that is good news", "make a film about the news"):
                    assert not p.js(f"{hits}({json.dumps(text)})").startswith("news"), text
                p.js("ask('news about moon base'); 0")
                p.until("Menu.state.page === 'news' && document.querySelector('#sheet .news a')?.innerText.includes('Moon base opens')", 10)
                assert "Moon base opens" in p.js("document.querySelector('#answer').textContent")
                eq(p.errors, [])
            news._cache.clear()
            news._fetch = lambda url: (_ for _ in ()).throw(OSError())
            assert "cannot reach" in w.get("/news/stories")["say"]
        finally:
            news._fetch = real
            news._cache.clear()

    def calls():
        import phone
        dialled, real, file = [], phone.dial, phone.FILE
        phone.dial, phone.FILE = dialled.append, w.tmp / "contacts.json"
        call = lambda who: w.post("/phone/call", {"who": who})
        try:
            assert w.post("/phone/save", {"name": "Ana Test", "number": "+1 (555) 010-0199"})["ok"]
            assert not w.post("/phone/save", {"name": "Evil", "number": "*21*555#"})["ok"]
            assert call("ana")["ok"] and call("555 010 0123")["ok"]
            eq(dialled, ["+15550100199", "5550100123"])
            for bad in ("911", "*21*555#", "nobody", "555&calc", ""):
                assert not call(bad)["ok"], bad
            w.post("/phone/save", {"name": "Ana Other", "number": "5550100"})
            assert "Which one" in call("Ana")["say"]
            eq(len(dialled), 2)
            with study._chrome()(1280, 800) as c:
                p = c.page(w.url + "/?mute=1")
                p.until("!!(window.Menu && window.Lab && window.Bench && window.Galaxy)", 40)
                p.js("ask('please call Ana Other'); 0")
                p.until("document.querySelector('#answer').textContent.includes('Press Call there')", 10)
                eq(dialled[2:], ["5550100"])
                p.js("ask('call it a day'); 0")
                p.until("document.querySelector('#answer').textContent.length > 0 && !document.querySelector('#answer').textContent.includes('Press Call')", 20)
                p.js("ask('ring Zelda'); 0")
                p.until("Menu.state.page === 'phone' && document.querySelectorAll('#sheet .people > div').length === 2", 10)
                eq((len(dialled), p.errors), (3, []))
            assert w.post("/phone/remove", {"name": "Ana Other"})["ok"]
            eq([x["name"] for x in w.get("/phone/people")["people"]], ["Ana Test"])
        finally:
            phone.dial, phone.FILE = real, file

    def texts():
        import phone
        sent, real, file = [], (phone.draft, os.startfile), phone.FILE
        phone.FILE = w.tmp / "text-contacts.json"
        phone.FILE.write_text(json.dumps([{"name": "Ana Test", "number": "+15550100199"}, {"name": "Mom", "number": "5550100"}]), encoding="utf-8")
        try:
            os.startfile = sent.append
            assert w.post("/phone/text", {"who": "mom", "message": "50% & more? #1"})["ok"]
            eq(sent, ["sms:5550100?body=50%25%20%26%20more%3F%20%231"])
            os.startfile = real[1]
            phone.draft = lambda n, m: sent.append((n, m))
            sent.clear()
            for said, want in (("Mom I'm running late", ("5550100", "I'm running late")), ("to Ana Test saying hello there", ("+15550100199", "hello there")),
                               ("ana: see you at 5", ("+15550100199", "see you at 5")), ("555 010 0123 on my way", ("5550100123", "on my way"))):
                assert w.post("/phone/text", {"what": said})["ok"], said
                eq(sent.pop(), want)
            for who, message in (("911", "help"), ("Zelda", "hi"), ("*21*555#", "hi"), ("Mom", "")):
                assert not w.post("/phone/text", {"who": who, "message": message})["ok"], who
            eq(sent, [])
            with study._chrome()(1280, 800) as c:
                p = c.page(w.url + "/?mute=1")
                p.until("!!(window.Menu && window.Lab && window.Bench && window.Galaxy)", 40)
                p.js("ask(\"please text Mom I'm running late\"); 0")
                p.until("document.querySelector('#answer').textContent.includes('press Send there') && Menu.state.page === 'texts'", 10)
                eq(p.js("[document.querySelector('#sheet input').value, document.querySelector('#sheet textarea').value]"), ["Mom", "I'm running late"])
                p.js("ask('send a text to Zelda saying hi'); 0")
                p.until("document.querySelector('#answer').textContent.includes('no number for Zelda')", 10)
                p.js("Menu.shut(); ask('text messages'); 0")
                p.until("Menu.state.page === 'texts'", 10)
                eq((sent, p.errors), ([("5550100", "I'm running late")], []))
        finally:
            (phone.draft, os.startfile), phone.FILE = real, file

    def upgrades():
        import subprocess
        import update
        hub, mine, theirs = (w.tmp / n for n in ("hub.git", "mine", "theirs"))
        def g(where, *a):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], cwd=where, check=True, capture_output=True)
        def ship(name, text, say):
            (theirs / name).write_text(text)
            g(theirs, "add", "-f", "."), g(theirs, "commit", "-qm", say), g(theirs, "push", "-q", "origin", "main")
        g(w.tmp, "init", "-q", "--bare", "-b", "main", str(hub)), g(w.tmp, "init", "-q", "-b", "main", str(theirs))
        g(theirs, "remote", "add", "origin", str(hub))
        ship("app.py", "V = 1\n", "one")
        g(w.tmp, "clone", "-q", str(hub), str(mine))
        (mine / "config.json").write_text("my key")
        real, left = (update.ROOT, update.PROOF, update.restart), []
        update.ROOT, update.PROOF, update.restart = mine, "import app", lambda: left.append(1)
        go = lambda: w.post("/update/install", {})
        try:
            eq(w.post("/update/check", {})["say"], "I am up to date, sir.")
            ship("app.py", "V = 2\n", "two")
            eq(w.post("/update/check", {})["new"], ["two"])
            r = go()
            eq((r["ok"], r["restart"], (mine / "app.py").read_text(), left), (True, True, "V = 2\n", [1]))
            ship("app.py", "V = (\n", "broken")
            assert "went back" in go()["say"] and (mine / "app.py").read_text() == "V = 2\n"
            ship("app.py", "V = 3\n", "mended"), ship("config.json", "their key", "oops")
            assert "private file" in go()["say"] and (mine / "config.json").read_text() == "my key"
            g(theirs, "rm", "-q", "config.json"), g(theirs, "commit", "-qm", "gone"), g(theirs, "push", "-q", "origin", "main")
            (mine / "app.py").write_text("V = 'mine'\n")
            assert "edited by hand" in go()["say"] and (mine / "app.py").read_text() == "V = 'mine'\n"
            for bad in ("https://evil.test/a/b", "--upload-pack=x", "https://github.com/a/b;calc", "file:///c:/x", ""):
                assert not w.post("/update/link", {"address": bad})["ok"], bad
            assert w.post("/update/link", {"address": "https://github.com/someone/jarvis.git"})["ok"]
            eq((w.get("/update/state")["address"], left), ("https://github.com/someone/jarvis", [1]))
        finally:
            update.ROOT, update.PROOF, update.restart = real

    def hologram():
        with study._chrome()(1280, 800) as c:
            p = c.page(w.url + "/?mute=1")
            p.until("!!window.Hologram", 40)
            p.js("window.V = (kind, more) => dispatchEvent(new CustomEvent('jarvis-voice', {detail: {kind, ...more}})); V('start', {text: 'Good evening'}); window.W = setInterval(() => V('word', {text: 'Good evening', at: 5, long: 7}), 350); 0")
            p.until("Hologram.state.level > .3 && Hologram.state.shown > .3", 10)
            p.js("clearInterval(W); V('end'); 0")
            p.until("!Hologram.state.running && document.querySelector('#hologram').hidden", 10)
            eq(p.errors, [])

    def ltx_failures():
        st["comfy"] = "oom"
        assert "ran out of memory" in shoot("a volcano")["say"]
        st["comfy"] = "refuse"
        assert "did not accept" in shoot("a volcano")["say"]
        st["comfy"], st["polls"] = "ok", 10 ** 6
        r = w.post("/sim/shot", {"subject": "a volcano"})
        for _ in range(200):
            if w.lab.camera.job["cancel_url"]:
                break
            time.sleep(.02)
        eq(w.post("/sim/shot/cancel"), {"ok": True, "say": "Cancelled, sir."})
        assert "POST /interrupt" in paths(), r
        time.sleep(.2)
        st["polls"] = 1

    def minimax():
        w.conf["films"]["provider"] = "minimax"
        w.write()
        n = len(log)
        assert "key is missing" in shoot("a nebula")["say"] and len(log) == n
        w.conf["minimax"]["api_key"] = FAKE_MM_KEY
        w.write()
        s = shoot("a nebula")
        eq((s["status"], s["film"]["studio"]), ("done", "minimax"))
        assert "0.48 dollars" in s["note"], s["note"]
        sent = next(x for x in log[n:] if x[1] == "/v2/video_generation")
        eq({k: v for k, v in sent[2].items() if k != "content"}, {"model": "MiniMax-H3", "resolution": "768P", "duration": 6, "ratio": "16:9"})
        for m, p, b, auth in log[n:]:
            eq(auth, "Bearer " + FAKE_MM_KEY if p.startswith("/v2/") else None)       # the key goes to MiniMax only, never with the download
        eq(len(w.lab.camera.renders), 1)
        n = len(log)                                                 # one film from another studio, by name; config.json stays as it is
        s = shoot("a lighthouse using LTX 2.5")
        eq((s["film"]["studio"], s["film"]["q"], any(x[1].startswith("/v2/") for x in log[n:])), ("ltx", "a lighthouse", False))
        s = shoot("a lighthouse with MiniMax H3")
        eq((s["film"]["studio"], s["film"]["q"]), ("minimax", "a lighthouse"))
        s = shoot("with minimax", link=BASE + "/watch")
        eq((s["status"], s["film"]["studio"], s["steps"]), ("done", "minimax", ["Studying the video"] + studios.MiniMax.STEPS))
        w.conf["higgsfield"]["api_key"] = "PUT-YOUR-KEY-HERE"
        w.write()
        assert "key is missing" in shoot("a lighthouse with higgsfield")["say"], "a studio without a key says so, and no other one steps in"
        w.lab.camera.renders = []
        for code, word in ((401, "refused the key"), (402, "no credit"), (429, "too often"), (422, "would not film"), (500, "trouble")):
            st["mm"] = (code, {"error": {"message": "x"}})
            assert word in shoot("a glacier")["say"], code
        st["mm"], st["mm_status"] = None, "failed"
        assert "tried and failed" in shoot("a glacier")["say"]
        w.lab.camera.renders = [time.time()] * 6
        assert "limit" in shoot("a glacier")["say"]

    def wrong_word():
        w.conf["films"]["provider"] = "disney"
        w.write()
        assert "must say ltx" in shoot("a comet")["say"]

    def hands():
        did = []

        class H:
            def screenshot(self): return b"\xff\xd8x"
            def size(self): return 1280, 720
            def cursor(self): return 0, 0
            def zoom(self, *a): return b"\xff\xd8z"
            def click(self, *a, **k): did.append((a, k["button"]))
        turns_click = ("left_click", {"coordinate": [500, 500]})
        turns = [turns_click, ("left_click", {"coordinate": [5000, 1]}), None]
        seen, label = [], ["Name"]

        def ask(system, messages, tools=None, **k):
            if system == hands_drive.READER:
                return {"content": [{"type": "text", "text": label[0]}]}
            seen.append(json.loads(json.dumps(messages)))
            assert tools is hands_drive.LOCAL_TOOLS and k["beta"] is None
            t = turns.pop(0)
            return {"model": "gemma4:12b", "stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "a", "name": t[0], "input": t[1]}] if t else [{"type": "text", "text": "Done, sir."}]}
        d = hands_drive.Drive("t", "s", {"model": "gemma4:12b", "effort": "low", "steps": 9, "seconds": 99, "local": True}, H(), ask, sleep=lambda s: None)
        d.run()
        eq((d.status, d.say, did), ("done", "Done, sir.", [((640, 360), "left")]))
        eq(seen[1][-1]["content"][0]["content"][1]["type"], "image")                  # shown the screen after an action
        assert seen[2][-1]["content"][0]["is_error"], "a point off the picture must be refused"
        eq(hands_drive.spoken_name("gemma4:12b"), "Gemma 4")
        for words, t in (("Send", turns_click), ("Place order", turns_click), ("", turns_click), ("YES", ("key", {"text": "Return"})), ("YES", ("type", {"text": "hi\n"}))):
            label[0], turns[:] = words, [t, None]
            del did[:]
            d = hands_drive.Drive("t", "s", {"model": "gemma4:12b", "effort": "low", "steps": 9, "seconds": 99, "local": True}, H(), ask, sleep=lambda s: None)
            d.run()
            assert d.status == "stopped" and "yours" in d.say and not did, (words, d.say, did)

    def back():
        w.conf["model"]["provider"] = "claude"
        w.write()
        n = len(log)
        eq(w.post("/chat", {"message": "hello"})["model"], "claude-sonnet-5-6")
        eq((len(log), model.section("simlab")["model"], model.section("takeover").get("local")), (n, w.conf["simlab"]["model"], None))

    check("LOCAL /chat is answered by Ollama, names the local model, and no key is used", brain)
    check("LOCAL tools, results, screenshots and streaming are translated", shapes)
    check("ADULT on and off by voice, never sees the notes, never leaks into the standard brain", adult)
    check("LOCAL Ollama off, model missing or memory full: one plain sentence each", brain_failures)
    check("LTX not installed is said at once, before anything runs", not_installed)
    check("LTX the shot, the card freed, the graph, the film, free of the hourly limit", ltx)
    check("STUDY a link is watched start to end, noted, and filmed as something new; private addresses are refused", studied)
    check("LOCAL Wan and the open MiniMax H3: chosen by name or menu, whole graphs, free, never mixed up with the paid one", other_models)
    check("MENU every page opens, the studio and brain are saved, nothing else in config.json moves", menu_pages)
    check("NEWS headlines word for word, by voice and menu, unsafe links dropped, plain line when offline", the_news)
    check("TEXTS a draft goes to Phone Link, never sent; unknown people and codes are refused", texts)
    check("PHONE a number or a saved person is handed to Phone Link; codes, emergencies and idle talk are not", calls)
    check("UPGRADE from GitHub: taken when it works, undone when it is broken, never over your keys or your own edits", upgrades)
    check("HOLOGRAM wakes with his voice, beats with the words, sleeps after", hologram)
    check("LTX out of memory, refused, cancelled", ltx_failures)
    check("H3 the key placeholder, the request, the price, the failures, the limit", minimax)
    check("FILMS a wrong studio name is one plain line", wrong_word)
    check("LOCAL take-over: points are scaled, bad ones refused, the screen shown after each action", hands)
    check("LOCAL a garbled answer is asked for again, and never read out as a technical error", garbled)
    check("SWITCH one word in config.json brings Claude back", back)


def secret():
    kept = noise.getvalue() + "".join(p.read_text(encoding="utf-8", errors="ignore") for p in (w.tmp / "shelf").glob("*.json"))
    assert FAKE_MM_KEY not in kept and not any(FAKE_MM_KEY in json.dumps(x[2]) for x in log), "the key leaked"


check("H3 the key appears in no reply, log or file", secret)
done()
