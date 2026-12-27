"""Prompt 09 offline: the studio is faked, so nothing is spent."""
import contextlib
import io

from bench_kit import *
from cdp import Chrome
import cinema
import study

log, studio = [], {"error": None, "status": "completed", "wait": 1}


class Studio(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, code, obj, ctype="application/json"):
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(size) or b"{}")
        log.append(("POST", self.path, body, self.headers.get("Authorization"), self.headers.get("User-Agent")))
        if studio["error"]:
            return self.out(*studio["error"])
        if self.path.startswith("/estimate"):
            return self.out(200, {"usd": "0.01" if "muse" in self.path else "1.20"})
        n = len(log)
        kind = "still" if "text-to-image" in self.path else "film"
        self.out(200, {"request_id": f"r{n}", "status_url": f"{OTHER}/queue/{kind}/r{n}?token=as-given", "cancel_url": f"{OTHER}/queue/{kind}/r{n}/cancel"})

    def do_GET(self):
        log.append(("GET", self.path, None, self.headers.get("Authorization"), self.headers.get("User-Agent")))
        if self.path == "/files/a.jpg":
            return self.out(200, JPEG, "image/jpeg")
        if self.path == "/files/a.mp4":
            return self.out(200, b"\0\0\0\x18ftypmp42" + b"x" * 5000, "video/mp4")
        polls = sum(1 for x in log if x[1] == self.path)
        if polls <= studio["wait"]:
            return self.out(200, {"status": "in_progress"})
        if studio["status"] != "completed":
            return self.out(200, {"status": studio["status"]})
        self.out(200, {"status": "completed", **({"images": [{"url": BASE + "/files/a.jpg"}]} if "/still/" in self.path else {"video": {"url": BASE + "/files/a.mp4"}})})


JPEG = __import__("base64").b64decode("/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AVN//2Q==")
servers = [ThreadingHTTPServer(("127.0.0.1", 0), Studio) for _ in range(2)]
for s in servers:
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
BASE, OTHER = (f"http://127.0.0.1:{s.server_port}" for s in servers)
cinema.BASE, cinema.STUDIO, cinema.SCHEMES, cinema.POLL_SECONDS = BASE, ("127.0.0.1",), ("http",), .05

noise = io.StringIO()                       # everything the server prints while the tests run
wordy = {"title": "Black Hole", "still": "A black hole. " * 30 + "no text, no watermark, no faces, not an illustration.", "motion": "A slow push-in. " * 12, "say": "Mind the event horizon, sir."}


def brain(body):
    names, q = tool_names(body), user_text(body)
    if "shot" in names:
        return ("not_a_shot", {"say": "I would rather not film that, sir."}) if "president" in q else ("shot", {**wordy, "title": "Nebula" if "nebula" in q else "Black Hole"})
    return "NOTES: none\nThe main brain speaks."


with contextlib.redirect_stderr(noise):
    w = World(brain)
    cinema.DOWNLOADS = w.tmp / "downloads"
    cinema.DOWNLOADS.mkdir()
    replies = []

    def finish(r):
        for _ in range(200):
            s = w.get("/sim/shotjob?id=" + r["job"])
            replies.append(json.dumps(s))
            if s["status"] != "running":
                return s
            time.sleep(.03)
        raise AssertionError("the shot never ended")

    def shoot(subject, **k):
        r = w.post("/sim/shot", {"subject": subject, **k})
        replies.append(json.dumps(r))
        return r

    def three_steps():
        s = finish(shoot("a black hole", context="Black Hole. Control values now: {\"mass\": 10}"))
        eq((s["status"], s["say"], s["film"]["model"]), ("done", wordy["say"], "claude-opus-5-6"))
        assert "1.21 dollars" in s["note"], s["note"]
        eq([(m, p.split("?")[0].rsplit("/", 1)[0] if "/queue/" in p else p) for m, p, *_ in log],
           [("POST", "/estimate/meta/muse-image-2.0/text-to-image"), ("POST", "/estimate/kling-video/v4.5-preview/image-to-video"),
            ("POST", "/meta/muse-image-2.0/text-to-image"), ("GET", "/queue/still"), ("GET", "/queue/still"), ("GET", "/files/a.jpg"),
            ("POST", "/kling-video/v4.5-preview/image-to-video"), ("GET", "/queue/film"), ("GET", "/queue/film"), ("GET", "/files/a.mp4")])
        still, film = log[2], log[6]
        eq((still[2]["aspect_ratio"], still[2]["resolution"], still[2]["prompt"]), ("16:9", "2k", wordy["still"]))
        eq(film[2], {"prompt": wordy["motion"], "image_url": BASE + "/files/a.jpg", "duration": 10, "resolution": "1080p"})
        assert "mass" in user_text(w.claude.seen[-1])

    def as_given():
        polls = [x for x in log if "/queue/" in x[1]]
        assert polls and all(x[1].endswith("?token=as-given") for x in polls)
        for m, p, b, auth, agent in log:
            eq(auth, None if "/files/" in p else "Key " + FAKE_STUDIO_KEY)      # downloads never carry the key
            assert agent.startswith("Jarvis"), agent

    def replay():
        n = len(log)
        r = shoot("that black hole")
        eq((r["kind"], r["film"]["title"], len(log)), ("film", "Black Hole", n))
        r = shoot("a black hole", vertical=True)
        eq(r["kind"], "shotjob")                                                # a vertical one is a different film
        finish(r)
        eq(next(x for x in log[n:] if "text-to-image" in x[1])[2]["aspect_ratio"], "9:16")
        assert not any("/estimate" in x[1] for x in log[n:]), "the price is told once"

    def limits():
        studio["wait"] = 40
        a = shoot("a nebula")
        b = shoot("a volcano")
        for _ in range(100):
            if any("/queue/still" in x[1] and x[0] == "GET" for x in log[-3:]):
                break
            time.sleep(.02)
        assert "One film at a time" in b["say"], b
        r = w.post("/sim/shot/cancel")
        replies.append(json.dumps(r))
        eq(finish(a)["status"], "stopped")
        assert any(x[0] == "POST" and x[1].endswith("/cancel") for x in log), "the studio was not told"
        studio["wait"] = 0
        w.lab.camera.renders = [time.time()] * 6
        n = len(log)
        r = shoot("a glacier")
        assert "limit" in r["say"] and len(log) == n, r
        w.lab.camera.renders = []

    def failures():
        for err, word in [((401, {"detail": "Invalid credentials"}), "refused the key"), ((403, {"detail": "Insufficient balance"}), "no credit"),
                          ((423, {"detail": "blocked"}), "switched off"), ((404, {"detail": "model_not_found"}), "switched off"), ((500, {}), "having trouble")]:
            studio["error"] = err
            s = finish(shoot("a waterfall"))
            assert s["status"] == "error" and word in s["say"], (err, s["say"])
        studio["error"] = None
        studio["status"] = "nsfw"
        assert "blocked" in finish(shoot("a waterfall"))["say"]
        studio["status"], studio["wait"], cinema.TIME_LIMIT = "completed", 10 ** 6, .2
        assert "twenty-five minutes" in finish(shoot("a waterfall"))["say"]
        studio["wait"], cinema.TIME_LIMIT = 0, 1500
        n = len(log)
        assert "rather not" in finish(shoot("the president"))["say"] and len(log) == n
        w.conf["higgsfield"]["api_key"] = "PUT-YOUR-KEY-HERE"
        w.write()
        r = shoot("a comet")
        w.conf["higgsfield"]["api_key"] = FAKE_STUDIO_KEY
        w.write()
        assert "key is missing" in r["say"] and len(log) == n, r

    def studied():
        watch, study.watch = study.watch, lambda url, stopped: {"title": "Waves", "frames": [], "vertical": True}
        note, study.notes = study.notes, lambda *a: "Slow grey waves at dawn."
        try:
            n = len(log)
            s = finish(shoot("something similar", link="https://example.com/v"))
        finally:
            study.watch, study.notes = watch, note
        eq((s["status"], s["steps"], s["film"]["vertical"], s["film"]["studio"]), ("done", ["Studying the video"] + cinema.STEPS, True, "higgsfield"))
        assert "Slow grey waves" in user_text(w.claude.seen[-1])
        eq([x[1] for x in log[n:] if x[0] == "POST"], ["/meta/muse-image-2.0/text-to-image", "/kling-video/v4.5-preview/image-to-video"])

    def other_hosts():
        cinema.STUDIO, cinema.SCHEMES = ("higgsfield.ai",), ("https",)       # refused before anything is sent
        try:
            for bad in ("https://evil.example/x", "https://higgsfield.ai.evil.example/x", "http://api.higgsfield.ai/x", "https://nothiggsfield.ai/x"):
                try:
                    cinema.call(bad)
                    raise AssertionError("the key went to " + bad)
                except cinema.StudioError as e:
                    assert "do not trust" in str(e), e
        finally:
            cinema.STUDIO, cinema.SCHEMES = ("127.0.0.1",), ("http",)

    def copies():
        fid = next(iter(w.lab.camera.films))
        for _ in range(2):
            assert w.post("/sim/shot/save", {"id": fid})["ok"]
        eq(sorted(f.name for f in cinema.DOWNLOADS.iterdir()), ["Black Hole (2).mp4", "Black Hole.mp4"])

    def page():
        with Chrome() as chrome:
            p = chrome.page(w.url + "/?mute=1")
            p.until("!!(window.Lab && window.Galaxy && window.Bench)", 40)
            p.js("ask('show me a cinematic nebula'); 0")
            p.until("!!Lab.state.film && Lab.state.film.title === 'Nebula' && !!document.querySelector('video.film')", 15)
            p.until("document.querySelector('#answer').textContent === 'Mind the event horizon, sir.'")
            eq(p.js("document.querySelector('video.film').loop"), True)
            n = len(log)
            p.js("ask('play the black hole shot'); 0")
            p.until("Lab.state.film?.title === 'Black Hole'")
            eq(len(log), n)
            p.js("ask('save it to my downloads'); 0")
            p.until("document.querySelector('#answer').textContent.startsWith('Saved to your downloads')")
            p.js("ask('close the lab'); 0")
            p.until("!Lab.state.open")
            p.js("ask('make a cinematic website for my business'); 0")
            p.until("document.querySelector('#answer').textContent === 'The main brain speaks.'")
            assert FAKE_STUDIO_KEY not in p.js("document.documentElement.outerHTML")

    check("P09 the shot, the still, the film, in order, priced once before the first render", three_steps)
    check("P09 the poll uses the address exactly as given; downloads never carry the key", as_given)
    check("P09 a second ask replays the saved film", replay)
    check("P09 one at a time, the hourly cap, and cancel reaches the studio", limits)
    check("P09 every failure is one plain line, and a refusal costs nothing", failures)
    check("STUDY a studied link is filmed by Higgsfield too, still first, in the shape of the original", studied)
    check("P09 the key goes to no other host", other_hosts)
    check("P09 a saved copy never overwrites", copies)
    check("P09 the page: cinematic from anywhere, play the shot, save it, close", page)


def secret():
    said = noise.getvalue() + "".join(replies) + "".join(p.read_text(encoding="utf-8", errors="ignore") for p in (w.tmp / "shelf").glob("*.json"))
    assert FAKE_STUDIO_KEY not in said and FAKE_KEY not in said, "a key leaked"
    assert not any(FAKE_STUDIO_KEY in json.dumps(b) for b in w.claude.seen)


check("P09 neither key appears in any reply, log or file", secret)
done()
