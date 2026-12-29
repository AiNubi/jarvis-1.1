"""One command that proves the build works:  python preflight.py

The live checks talk to the running Jarvis (one is started if none is running) and make three small
requests to the model in config.json (free with Ollama, a few cents with a Claude key). The offline checks use a fake model, a fake studio and fake hands: they
cost nothing and never touch your mouse.  --offline runs only those.
"""
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
sys.stdout.reconfigure(encoding="utf-8")
import model  # noqa: E402
import server  # noqa: E402

BASE = f"http://{server.HOST}:{server.PORT}"
passed = failed = 0


def mark(ok, name, detail=""):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print(("✓ " if ok else "✗ ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def live(name, fn):
    try:
        mark(True, name, fn() or "")
    except Exception as e:
        mark(False, name, str(e)[:300] or type(e).__name__)


def http(path, body=None):
    req = urllib.request.Request(BASE + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"} if body is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def up():
    status, _, page = http("/")
    assert status == 200 and b"<title>Jarvis</title>" in page, "something else is answering on this port"


def graph():
    data = json.loads(http("/graph-data.js")[2].decode().split("=", 1)[1].strip().rstrip(";"))
    assert data["nodes"] and all(n["id"] == i for i, n in enumerate(data["nodes"])), "no nodes, or ids that are not indexes"
    return f"{len(data['nodes'])} notes, {len(data['links'])} links"


def key():
    assert model.key_is_set(), "still the placeholder: type your key into config.json"
    return "Ollama, no key needed" if model.is_local() else "Claude"


def films():
    from cinema import Camera, _key
    name, studio = Camera.studio()
    studio.ready() if studio else _key()
    return name


def answers():
    t = time.time()
    r = model.claude("Reply with one word.", [{"role": "user", "content": "Say ready."}])
    assert model.text_of(r), "an empty answer"
    return f"{r['model']}, {time.time() - t:.1f} s"


def chat():
    label = json.loads(http("/graph-data.js")[2].decode().split("=", 1)[1].strip().rstrip(";"))["nodes"][0]["label"]
    t = time.time()
    r = json.loads(http("/chat", {"message": f"What do my notes say about {label}?", "session": "preflight"})[2])
    assert not r.get("error"), r["answer"]
    assert isinstance(r["nodes"], list) and r["nodes"] and r["model"], r
    return f"{r['model']}, {time.time() - t:.1f} s"


def remember():
    word = f"quagga{int(time.time())}"
    r = json.loads(http("/remember", {"text": f"Preflight zebra test {word}: the zebra weighs 311 kilos."})[2])
    assert r["ok"], r["say"]
    path = server.build.NOTES / r["node"]["file"]
    try:
        assert path.exists() and word in path.read_text(encoding="utf-8"), "no file on disk"
        if not model.key_is_set():
            raise AssertionError("the file was written, but /chat cannot be asked without a key")
        a = json.loads(http("/chat", {"message": f"How many kilos does the {word} zebra weigh?", "session": word})[2])
        assert r["index"] in a["nodes"] and "311" in a["answer"], a["answer"]
    finally:
        gone = json.loads(http("/forget-test", {"index": r["index"]})[2])["ok"]
    assert gone and not path.exists(), f"the test note is still there: {path}"


def private():
    for p in ("/config.json", "/../config.json", "/%2e%2e/config.json", "/..%5cconfig.json", "/server.py", "/viewer/../config.json"):
        status, _, body = http(p)
        assert status == 404 and b"api_key" not in body, f"{p} answered {status}"


def silent():
    from bench_kit import SPEECH_STUB
    from cdp import Chrome
    with Chrome() as c:
        heard = {}
        for q in ("?mute=1", ""):                                   # the unmuted tab proves that the ear works
            p = c.page(BASE + "/" + q, before=SPEECH_STUB)
            p.until("!!window.Galaxy", 40, "the galaxy")
            p.click(640, 300)
            time.sleep(.5)
            heard[q] = p.js("__said")
        assert heard == {"?mute=1": [], "": ["Hello, sir."]}, heard


def engine():
    folder = Path(model.section("sculpt")["dir"]).expanduser()
    for url, disk in (("edge.mjs", "lib/edge.mjs"), ("sculta.wasm", "wasm/sculta.wasm")):
        status, _, body = http("/sculpt/lib/" + url)
        assert status == 200 and body == (folder / disk).read_bytes(), f"{url} answered {status}"


def suite(name):
    try:
        r = subprocess.run([sys.executable, str(ROOT / "tests" / f"test_{name}.py")], capture_output=True, text=True, encoding="utf-8", timeout=240)
    except subprocess.TimeoutExpired:
        return [(False, f"{name}: the tests did not finish in four minutes", "")]
    out = []
    for line in r.stdout.splitlines():
        if line.startswith(("ok   ", "FAIL ")):
            text, _, detail = line[5:].partition(": AssertionError: ") if line.startswith("FAIL") else (line[5:], "", "")
            out.append((line.startswith("ok"), text, detail[:300]))
    if not out or (r.returncode and all(ok for ok, *_ in out)):
        out.append((False, f"{name}: the tests stopped early", r.stderr.strip()[-300:]))
    return out


def main():
    offline = "--offline" in sys.argv
    with ThreadPoolExecutor(3) as pool:                             # three at a time keeps the timing checks honest
        jobs = [pool.submit(suite, n) for n in ("lab", "core", "bench", "camera", "hands", "puzzle", "local", "skills", "ears", "gentle")]
        if not offline:
            print("LIVE")
            own = None
            try:
                urllib.request.urlopen(BASE + "/", timeout=3).close()
            except OSError:
                own = server.make_server()
                threading.Thread(target=own.serve_forever, daemon=True).start()
            for name, fn in (("the server is up", up), ("the graph has notes", graph), ("the model needs no key, or has one", key),
                             ("the model in config.json answers", answers), ("/chat answers with its notes and names its model", chat),
                             ("/remember writes a file that /chat finds at once, then takes it back", remember),
                             ("config.json is not reachable from the browser", private), ("a ?mute=1 tab is silent", silent),
                             ("the two Sculta files are served byte for byte", engine), ("the film studio in config.json is ready", films)):
                live(name, fn)
            if own:
                own.shutdown()
        print("OFFLINE")
        for j in jobs:
            for row in j.result():
                mark(*row)
    print(f"\n{passed} pass, {failed} fail")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
