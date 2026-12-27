"""The recorder: his page captures the screen or the microphone, and every second of it is written to this PC at once."""
import base64
import json
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import cinema
import prefs
import window
from studios import STUDIOS

HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TYPES = {"mp4": "video/mp4", "webm": "video/webm", "m4a": "audio/mp4", "weba": "audio/webm"}
ROOM, PIECE = 3e9, 4_000_000                                         # stop when this little disk is left; the most sent to a player at once
TIDY = """import av, sys
with av.open(sys.argv[1]) as a, av.open(sys.argv[2], "w", format="mp4", options={"movflags": "faststart"}) as b:
    to = {s.index: b.add_stream_from_template(s) for s in a.streams if s.type in ("video", "audio")}
    for p in a.demux():
        if p.dts is not None and p.stream.index in to:
            p.stream = to[p.stream.index]
            b.mux(p)"""


class Recorder:
    def __init__(self, lab):
        self.dir, self.live, self.lock = lab.dir() / "recordings", None, threading.Lock()
        for p in self.dir.glob("*.json") if self.dir.is_dir() else []:
            r = prefs.read(p, {})
            if r.get("id") and not r.get("done"):                    # Jarvis or the PC stopped in the middle: what was written is kept
                prefs.write(p, {**r, "done": True, "cut": True})

    def path(self, r):
        return self.dir / f"{r['id']}.{r['ext']}"

    def all(self):
        got = [prefs.read(p, {}) for p in self.dir.glob("*.json")] if self.dir.is_dir() else []
        got = [r for r in got if r.get("done") and r.get("ext") in TYPES and re.fullmatch(r"[0-9a-f]{12}", str(r.get("id"))) and self.path(r).is_file() and self.path(r).stat().st_size]
        return sorted(({**r, "size": self.path(r).stat().st_size} for r in got), key=lambda r: -r["at"])

    def busy(self):
        return bool(self.live and time.time() - self.live["heard"] < 15)

    def start(self, body):
        kind, ext = body.get("kind"), body.get("ext")
        if kind not in ("screen", "voice") or ext not in TYPES:
            return {"ok": False, "say": "The screen or your voice, sir?"}
        if self.busy():
            return {"ok": False, "say": "I am already recording, sir."}
        self.dir.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.dir).free < ROOM:
            return {"ok": False, "say": "The disk is almost full, sir, so I cannot record."}
        now = time.time()
        title = ("Screen " if kind == "screen" else "Voice ") + time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(now))
        r = {"id": uuid.uuid4().hex[:12], "kind": kind, "ext": ext, "title": title, "at": now, "done": False}
        self.path(r).touch()
        prefs.write(self.dir / f"{r['id']}.json", r)
        self.live = {**r, "next": 0, "heard": now, "sign": bool(body.get("sign")), "halt": False, "pause": False, "ran": 0, "from": now}
        self.sign(True)
        return {"ok": True, "id": r["id"], "say": "Recording, sir."}

    def sign(self, on):
        """Tells switch.pyw to show its red Stop button, which Windows leaves out of the recording. Refreshed with every second that arrives."""
        f = window.PROFILE / "recording.json"
        try:
            if on and self.live["sign"]:
                window.PROFILE.mkdir(exist_ok=True)
                f.write_text(json.dumps({"since": self.live["at"], "ran": self.ran(), "paused": self.live["pause"], "now": time.time()}), encoding="utf-8")
            elif not on:
                f.unlink(missing_ok=True)
        except OSError:                                              # being read at this moment; the next second tries again
            pass

    def ran(self):
        r = self.live
        return r["ran"] + (0 if r["pause"] else time.time() - r["from"])

    def hold(self, body):
        """Pause, or go on. Asked by the button beside Stop, or by his page."""
        r, on = self.live, bool(body.get("on"))
        if not r:
            return {"ok": False}
        if on != r["pause"]:
            r["ran"], r["from"] = self.ran(), time.time()
            r["pause"] = on
            self.sign(True)
        return {"ok": True, "paused": on}

    def halt(self, body):
        if self.live:
            self.live["halt"] = True                                 # his page hears it with its next second
        return {"ok": bool(self.live)}

    def beat(self, body):
        """Every second, also when nothing on the screen moves: has the red button been pressed?"""
        r = self.live
        if not r or body.get("id") != r["id"]:
            return {"ok": False}
        r["heard"] = time.time()
        self.sign(True)
        return {"ok": True, "stop": r["halt"], "pause": r["pause"]}

    def piece(self, body):
        r = self.live
        if not r or body.get("id") != r["id"] or body.get("n") != r["next"]:
            return {"ok": False, "say": "That recording is closed, sir."}
        with open(self.path(r), "ab") as f:
            f.write(base64.b64decode(str(body.get("data") or ""), validate=True))
        r["next"], r["heard"] = r["next"] + 1, time.time()
        return {"ok": True, "full": shutil.disk_usage(self.dir).free < ROOM}

    def end(self, body):
        r = self.live
        if not r or body.get("id") != r["id"]:
            return {"ok": False, "say": "That recording is closed, sir."}
        self.live = None
        self.sign(False)
        if not self.path(r).stat().st_size:
            self.erase(r)
            return {"ok": False, "say": "Nothing was recorded, sir."}
        self.tidy(r)
        try:
            secs = max(0, min(round(float(body.get("secs") or 0)), 10 ** 6))
        except (TypeError, ValueError):
            secs = 0
        prefs.write(self.dir / f"{r['id']}.json", {**{k: r[k] for k in ("id", "kind", "ext", "title", "at")}, "secs": secs, "done": True})
        return {"ok": True, "id": r["id"], "say": "Your recording is ready, sir."}

    def tidy(self, r):
        """Chrome writes a recording in slices without its length. Put in order, every player and Filmora can jump about in it. The picture is not touched."""
        python = Path(STUDIOS["ltx"].conf()["dir"] or "nowhere").expanduser() / "python_embeded" / "python.exe"
        if r["ext"] not in ("mp4", "m4a") or not python.is_file():
            return
        src, tmp = self.path(r), self.dir / f"{r['id']}.tidy"
        try:
            p = subprocess.run([str(python), "-s", "-c", TIDY, str(src), str(tmp)], capture_output=True, text=True, timeout=600, creationflags=HIDDEN)
            if p.returncode == 0 and tmp.stat().st_size > src.stat().st_size * .8:
                tmp.replace(src)
            else:
                print("The recording was kept as Chrome wrote it:", p.stderr[-500:], file=sys.stderr)
        except (OSError, subprocess.TimeoutExpired) as e:
            print("The recording was kept as Chrome wrote it:", e, file=sys.stderr)
        tmp.unlink(missing_ok=True)

    def erase(self, r):
        self.path(r).unlink(missing_ok=True)
        (self.dir / f"{r['id']}.json").unlink(missing_ok=True)

    def save(self, r):
        for n in range(1, 100):
            target = cinema.DOWNLOADS / (f"{r['title']}.{r['ext']}" if n == 1 else f"{r['title']} ({n}).{r['ext']}")
            try:
                with open(target, "xb") as out, open(self.path(r), "rb") as src:
                    shutil.copyfileobj(src, out, 1 << 22)
                return {"ok": True, "file": target.name, "say": f"Saved to your downloads as {target.stem}, sir."}
            except FileExistsError:
                continue
            except OSError:
                break
        return {"ok": False, "say": "I could not write to your downloads folder, sir."}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "state":
            return {"recordings": self.all()[:60], "busy": self.busy()}
        m = re.fullmatch(r"play/([0-9a-f]{12})", path)
        if method == "GET" and m:
            r = next((r for r in self.all() if r["id"] == m[1]), None)
            if not r:
                return None
            size, ask = r["size"], re.fullmatch(r"bytes=(\d+)-(\d*)", headers.get("Range") or "")
            a = int(ask[1]) if ask else 0
            if a >= size:
                return 416, TYPES[r["ext"]], b"", {"Content-Range": f"bytes */{size}"}
            z = min(int(ask[2]) if ask and ask[2] else size - 1, size - 1, a + PIECE - 1)       # a film of an hour never goes through memory whole
            with open(self.path(r), "rb") as f:
                f.seek(a)
                data = f.read(z - a + 1)
            return (206 if ask or len(data) < size else 200), TYPES[r["ext"]], data, {"Content-Range": f"bytes {a}-{z}/{size}", "Accept-Ranges": "bytes"}
        if method != "POST":
            return None
        if path in ("start", "piece", "end", "halt", "beat", "hold"):
            with self.lock:
                return getattr(self, path)(body)
        r = next((r for r in self.all() if r["id"] == body.get("id")), None)
        if path == "save":
            return self.save(r) if r else {"ok": False, "say": "I cannot find that recording, sir."}
        if path == "folder":                                         # the Downloads folder, with the saved film marked in it
            name = str(body.get("file") or "")
            target = cinema.DOWNLOADS / name
            there = bool(name) and name == Path(name).name and target.is_file()
            subprocess.Popen(f'explorer.exe /select,"{target}"' if there else ["explorer.exe", str(cinema.DOWNLOADS)])
            return {"ok": True, "say": "Here it is, sir."}
        if path == "delete":
            if not r:
                return {"ok": False, "say": "I cannot find that recording, sir."}
            self.erase(r)
            return {"ok": True, "say": "Deleted, sir."}
        return None
