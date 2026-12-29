"""Shared by the offline tests: a fake Anthropic, a fake film studio, and a Jarvis with throwaway folders.

Nothing here touches your key, your notes, your shelf, your screen or your money.
"""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(HERE)]
sys.stdout.reconfigure(encoding="utf-8")

import model  # noqa: E402

FAKE_KEY, FAKE_STUDIO_KEY = "sk-test-SECRETSECRET", "hf-test-HUSHHUSH"
results, worlds = [], []


def check(name, fn):
    try:
        fn()
        results.append((True, name))
        print(f"ok   {name}", flush=True)
    except Exception as e:
        results.append((False, name))
        where = traceback.extract_tb(e.__traceback__)[-1]
        print(f"FAIL {name}: {type(e).__name__}: {str(e)[:600]} ({Path(where.filename).name}:{where.lineno} {where.line})", flush=True)


def done():
    sys.stdout.flush()
    if not os.environ.get("JARVIS_KEEP_SHOTS"):
        for w in worlds:
            shutil.rmtree(w.tmp, ignore_errors=True)
    sys.exit(0 if all(ok for ok, _ in results) else 1)


def eq(got, want):
    assert got == want, f"got {got!r}, wanted {want!r}"


class FakeClaude:
    """answer(body) returns text, a (tool name, input) pair, a list of content blocks, an int status, or a full reply dict."""

    def __init__(self, answer):
        self.answer, self.seen, self.heads = answer, [], []
        outer = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.seen.append(body), outer.heads.append(dict(self.headers))
                out = outer.answer(body)
                if isinstance(out, int) or (isinstance(out, tuple) and isinstance(out[0], int)):
                    code, kind, msg = (out, "api_error", "x") if isinstance(out, int) else out
                    return self.send(code, "application/json", json.dumps({"type": "error", "error": {"type": kind, "message": msg}}).encode())
                reply = {"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"], "stop_reason": "end_turn"}
                if isinstance(out, str):
                    reply["content"] = [{"type": "text", "text": out}]
                elif isinstance(out, tuple):
                    reply["content"] = [{"type": "tool_use", "id": f"toolu_{len(outer.seen)}", "name": out[0], "input": out[1]}]
                    reply["stop_reason"] = "tool_use"
                elif isinstance(out, list):
                    reply["content"] = out
                else:
                    reply.update(out)
                if not body.get("stream"):
                    return self.send(200, "application/json", json.dumps(reply).encode())
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()
                text, slow = reply["content"][0]["text"], reply.get("slow", 0)
                ev = [{"type": "message_start", "message": {"model": reply["model"]}}, {"type": "ping"},
                      {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}]
                parts = [text[i:i + 97] for i in range(0, len(text), 97)]
                ev += [{"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": p}} for p in parts]
                ev += [{"type": "content_block_stop", "index": 0}, {"type": "message_delta", "delta": {"stop_reason": reply["stop_reason"]}}, {"type": "message_stop"}]
                try:
                    for e in ev:
                        self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())
                        self.wfile.flush()
                        time.sleep(slow / max(len(parts), 1))
                except OSError:
                    pass
                self.close_connection = True

            def send(self, code, ctype, data):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        model.URL = f"http://127.0.0.1:{self.srv.server_port}/v1/messages"


class World:
    """A complete Jarvis in a temporary folder."""

    def __init__(self, answer=lambda body: "NOTES: none\nQuite so, sir.", key=FAKE_KEY, modules=None):
        import server
        self.tmp = Path(tempfile.mkdtemp(prefix="jarvis-world-"))
        worlds.append(self)
        conf = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        conf["model"]["api_key"], conf["higgsfield"]["api_key"] = key, FAKE_STUDIO_KEY
        conf["model"]["model"], conf["simlab"]["dir"] = "claude-sonnet-5-6", str(self.tmp / "shelf")
        conf["model"]["provider"], conf["films"] = "claude", {"provider": "higgsfield"}      # the local brain and studios: test_local.py
        conf["speech"] = {"voice": "windows"}                        # his own voice: own_voice() in test_skills.py
        self.conf = conf
        model.CONFIG_FILE = self.tmp / "config.json"
        self.write()
        notes = self.tmp / "notes"
        for folder, title, text in NOTES:
            (notes / folder).mkdir(parents=True, exist_ok=True)
            (notes / folder / f"{title}.md").write_text(text, encoding="utf-8")
        self.claude = FakeClaude(answer)
        self.server_module, self.modules = server, modules
        self.brain = server.Brain(notes, self.tmp / "graph-data.js")
        self.boot()

    def boot(self, port=0):
        self.srv = self.server_module.make_server(self.brain, port, self.modules)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        self.open_sockets, take = [], self.srv.process_request

        def remember(request, address):
            self.open_sockets.append(request)
            take(request, address)
        self.srv.process_request = remember
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()

    def restart(self):
        """The same port, a new server, nothing left in memory."""
        port = self.srv.server_port
        self.srv.shutdown(), self.srv.server_close()
        for s in self.open_sockets:                                  # a dead process drops its connections too
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.brain = self.server_module.Brain(self.tmp / "notes", self.tmp / "graph-data.js")
        self.boot(port)

    def write(self):
        model.CONFIG_FILE.write_text(json.dumps(self.conf), encoding="utf-8")

    @property
    def lab(self):
        return self.srv.modules["/sim/"]

    def raw(self, path, body=None, headers=None):
        req = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(),
                                     {"Content-Type": "application/json", **(headers or {})} if body is not None else (headers or {}))
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def get(self, path):
        return json.loads(self.raw(path)[2])

    def post(self, path, body=None):
        return json.loads(self.raw(path, body or {})[2])


NOTES = [
    ("Company", "Opening Hours", "The shop opens at seven and closes at four. See [[Staff Rota]]."),
    ("Company", "Staff Rota", "Maya opens on Mondays. Two people cover every weekend."),
    ("Wholesale", "Harbour Hotel Account", "The Harbour Hotel takes 18 kilos a week at the gold tier. The contract renews in March."),
    ("Wholesale", "Pricing Tiers", "Gold tier is eleven pounds a kilo. The Harbour Hotel Account is on gold."),
    ("Finance", "Rent Review", "The rent review is due in September. The landlord wants eight percent."),
]


def tool_names(body):
    return {t.get("name") for t in body.get("tools") or []}


def user_text(body):
    c = body["messages"][-1]["content"]
    return c if isinstance(c, str) else json.dumps(c)


# A silent stand-in for the browser's voice that records every line.
SPEECH_STUB = """
window.__said = []; window.__cuts = 0;
(() => { let q = []; const run = () => { const u = q[0]; if (!u) return; u.onstart && u.onstart(); u.__t = setTimeout(() => { q.shift(); u.onend && u.onend(); run(); }, window.__speakMs || 30); };
Object.defineProperty(window, 'speechSynthesis', {configurable: true, value: {getVoices: () => [{name: 'Google US English', lang: 'en-US'}, {name: 'Google UK English Male', lang: 'en-GB'}],
  speak(u) { window.__said.push(u.text); window.__voice = u.voice && u.voice.name; q.push(u); if (q.length === 1) run(); }, cancel() { window.__cuts++; q.forEach(u => clearTimeout(u.__t)); const o = q; q = []; o.forEach(u => u.onerror && u.onerror()); }, addEventListener() {}}});
window.SpeechSynthesisUtterance = function (t) { this.text = t; }; })();
"""

import studios
import busy
LOOK, busy.look = busy.look, lambda: dict(gpu=0, heat=40, cpu=5, free=9, left=20)      # and never wait for the programs of this PC
studios.USUAL = studios.Path("nowhere")                                # the tests never look at the SimpliGen of this PC
