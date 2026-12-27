"""The story studio: one idea becomes a children's script in scenes, ready for a voice; the scenes become clips on this PC; the clips become one film."""
import json
import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

import cinema
import model
import prefs
from model import ModelError, claude, tools_of
from studios import STUDIOS, Cancelled, StudioError

WRITER = """You write short, original stories for young children, to be read aloud over a film. Call the tool once.
- Kind, playful and clear, with a small problem and a happy ending. Nothing frightening, violent or unkind, and no romance.
- Invent every character. Never use a character, name or world from an existing film, show, book, game or toy, and never a real person.
- cast: one sentence that fixes how each character LOOKS (animal or person, colours, clothes, size), so that every picture matches.
- scenes: exactly {n}. In each, say is the narrator's line, 8 to 13 simple words, about five seconds aloud. picture is 25 to 50 words describing what is seen: which characters, what they do, the place, the light and one slow camera move. Name characters by how they look, never by name alone. No words or letters in the picture."""
LOOK = "A shot from a warm, colourful 3D animated film for young children, soft light, rounded shapes, gentle smooth movement, no text."
_s = {"type": "string"}
TOOL = [{"name": "story", "description": "The finished story.", "input_schema": {"type": "object", "required": ["title", "cast", "scenes"], "properties": {"title": _s, "cast": _s, "scenes": {
    "type": "array", "items": {"type": "object", "required": ["say", "picture"], "properties": {"say": _s, "picture": _s}}}}}}]
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SCENE_LIMIT = 25 * 60


class _Scene(dict):
    """One clip's own job; "stop" is always the whole film's."""

    def __init__(self, film):
        super().__init__(id=uuid.uuid4().hex[:12], step=0, at=time.time(), cancel_url=None, studio=film["studio"])
        self.film = film

    def __getitem__(self, key):
        return self.film["stop"] if key == "stop" else super().__getitem__(key)


def join(out, clips):
    python = Path(STUDIOS["ltx"].conf()["dir"]).expanduser() / "python_embeded" / "python.exe"
    r = subprocess.run([str(python), "-s", str(Path(__file__).with_name("join_clips.py")), str(out), *map(str, clips)], capture_output=True, text=True, timeout=900, creationflags=HIDDEN)
    if r.returncode or not out.exists():
        print("The clips did not join:", r.stderr[-1500:], flush=True)
        raise StudioError("I made the scenes, sir, but could not join them. They are kept; ask me to film the story again.")


class Story:
    def __init__(self, core, lab):
        self.core, self.lab, self.dir = core, lab, lab.dir() / "stories"

    def path(self, sid):
        return self.dir / f"{sid}.json"

    def load(self, sid):
        if not re.fullmatch(r"[0-9a-f]{12}", str(sid or "")):
            return None
        return prefs.read(self.path(sid), {}) or None

    def all(self):
        got = [prefs.read(p, {}) for p in self.dir.glob("*.json")] if self.dir.is_dir() else []
        return sorted((s for s in got if s.get("scenes")), key=lambda s: -s["at"])

    def view(self, s):
        done = sum((self.dir / s["id"] / f"{i}.mp4").exists() for i in range(len(s["scenes"])))
        film = s.get("film") if s.get("film") in self.lab.camera.films else None
        return {**{k: s[k] for k in ("id", "title", "cast", "scenes", "idea", "at", "model")}, "clips": done, "film": film}

    def write(self, idea, n):
        idea, n = prefs.line(idea, prefs.LONG), max(2, min(int(n or 8), 16))
        if not idea:
            return {"ok": False, "say": "A story about what, sir?"}
        system = self.core.system_prefix(model.section("model").get("model")) + "\n\n" + WRITER.format(n=n)
        for _ in range(2):                                           # a small brain sometimes miscounts
            reply = claude(system, [{"role": "user", "content": f"The idea: {idea}\nScenes: {n}"}], tools=TOOL, max_tokens=6000)
            calls = tools_of(reply)
            got = (calls[0].get("input") or {}) if calls else {}
            scenes = [{"say": prefs.line(x.get("say"), 300), "picture": prefs.line(x.get("picture"), 700)} for x in got.get("scenes") or [] if isinstance(x, dict) and x.get("say") and x.get("picture")] if isinstance(got.get("scenes"), list) else []
            if len(scenes) >= n:
                break
        if len(scenes) < 2:
            return {"ok": False, "say": "The story did not come out whole, sir. Ask me again."}
        s = {"id": uuid.uuid4().hex[:12], "title": prefs.line(got.get("title"), 60) or "A story", "cast": prefs.line(got.get("cast"), 500), "scenes": scenes[:n], "idea": idea, "at": time.time(), "model": reply.get("model")}
        prefs.write(self.path(s["id"]), s)
        return {"ok": True, "story": self.view(s), "say": f"I have written {s['title']}, sir, in {len(s['scenes'])} scenes. Say: film the story, when you are happy with it."}

    def save(self, s):
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s["title"]).strip(" .") or "Story"
        text = f"{s['title']}\n\n" + "\n\n".join(x["say"] for x in s["scenes"]) + "\n"
        for n in range(1, 100):
            target = cinema.DOWNLOADS / (f"{name} - script.txt" if n == 1 else f"{name} - script ({n}).txt")
            try:
                with open(target, "x", encoding="utf-8") as f:
                    f.write(text)
                return {"ok": True, "say": f"Saved to your downloads as {target.stem}, sir."}
            except FileExistsError:
                continue
            except OSError:
                break
        return {"ok": False, "say": "I could not write to your downloads folder, sir."}

    # ---- the film ------------------------------------------------------------------------
    def film(self, s, vertical):
        cam, studio, n = self.lab.camera, STUDIOS["ltx"], len(s["scenes"])
        with cam.lock:
            if cam.job and cam.job["status"] == "running":
                return {"kind": "answer", "say": "One film at a time, sir. The current one is still rendering."}
            try:
                studio.ready()
            except (StudioError, ModelError) as e:
                return {"kind": "answer", "say": str(e)}
            job = cam.job = {"id": uuid.uuid4().hex[:12], "status": "running", "step": 0, "steps": [f"Scene {i + 1}" for i in range(n)] + ["Joining the scenes"], "lead": 0, "studio": "ltx", "title": s["title"], "still": False,
                             "say": "", "note": "", "film": None, "at": time.time(), "stop": False, "cancel_url": None, "model": s.get("model")}
        threading.Thread(target=self.run, args=(cam, studio, job, s, bool(vertical)), daemon=True).start()
        return {"kind": "shotjob", "job": job["id"], "say": f"{n} scenes, sir, one after another. This takes a while; I keep every finished scene if you stop me."}

    def run(self, cam, studio, job, s, vertical):
        folder = self.dir / s["id"]
        try:
            folder.mkdir(parents=True, exist_ok=True)
            shape = "v" if vertical else ""                          # upright and wide clips never mix
            clips = [folder / f"{shape}{i}.mp4" for i in range(len(s["scenes"]))]
            for i, (clip, x) in enumerate(zip(clips, s["scenes"])):
                if job["stop"]:
                    raise Cancelled
                job["step"] = i
                if clip.exists():
                    continue
                part = _Scene(job)
                studio.film(cam, part, f"{LOOK} {s['cast']} {x['picture']}", vertical, SCENE_LIMIT)
                os.replace(cam.path(part["id"], "mp4"), clip)
            if job["stop"]:
                raise Cancelled
            job["step"] = len(clips)
            tmp = folder / "joined.mp4"
            tmp.unlink(missing_ok=True)
            join(tmp, clips)
            os.replace(tmp, cam.path(job["id"], "mp4"))
            cam.keep(job, s["title"], {"say": f"{s['title']}, sir. All {len(clips)} scenes."}, vertical)
            prefs.write(self.path(s["id"]), {**s, "film": job["id"]})
        except Cancelled:
            cam.end(job, "stopped", "The story film is stopped, sir. The finished scenes are kept.")
        except (StudioError, ModelError) as e:
            cam.end(job, "error", str(e))
        except Exception as e:
            print("The story film failed:", type(e).__name__, e, flush=True)
            cam.end(job, "error", "Something went wrong on my side with the story film, sir. The finished scenes are kept.")

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "list":
            return {"stories": [self.view(s) for s in self.all()[:40]]}
        if method != "POST":
            return None
        if path == "write":
            try:
                return self.write(body.get("idea"), body.get("scenes"))
            except ModelError as e:
                return {"ok": False, "say": str(e)}
        s = self.load(body.get("id")) if body.get("id") else next(iter(self.all()), None)
        if not s:
            return {"ok": False, "kind": "answer", "say": "I have written no story yet, sir. Say: write a story about a shy dragon."}
        if path == "save":
            return self.save(s)
        if path == "film":
            return self.film(s, body.get("vertical"))
        return None
