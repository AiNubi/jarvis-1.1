"""The sound studio: music and songs (ACE-Step 1.5), sound effects (MOSS-SoundEffect 2.0) and narration (Kokoro). All free and on this PC."""
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import busy
import cinema
import local
import model
import prefs
from model import ModelError, claude, text_of, tools_of
from studios import STUDIOS, Cancelled, Ltx, StudioError, node

VOICES = [("bm_george", "George, British man"), ("bm_fable", "Fable, British man, storyteller"), ("am_michael", "Michael, American man"), ("am_puck", "Puck, American man, lively"),
          ("bf_emma", "Emma, British woman"), ("af_heart", "Heart, American woman, warm"), ("af_bella", "Bella, American woman, bright"), ("af_nicole", "Nicole, American woman, soft")]
KINDS = {"music": (10, 240, 60), "song": (30, 240, 90), "effect": (1, 30, 5)}           # shortest, longest, usual, in seconds
NAMES = {"music": "music", "song": "song", "effect": "sound effect", "voice": "narration"}
KEYS = [f"{root} {q}" for q in ("major", "minor") for root in ("C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B")]
COMPOSER = """You prepare one original piece of music for a music generator. Call the tool once.
- tags: 25 to 60 words: genre, mood, tempo, the instruments, and for a song the kind of voice. Never name a real artist, band, song or film.
- lyrics: {lyrics}
- bpm: 60 to 180. key: such as "C major" or "A minor". title: at most five words."""
SUNG = "original words that fit about {n} seconds, simple and singable, with section marks on their own lines such as [Verse], [Chorus] and [Outro]. Never copy existing lyrics."
_s = {"type": "string"}
TOOL = [{"name": "music", "description": "The finished plan.", "input_schema": {"type": "object", "required": ["title", "tags", "lyrics", "bpm", "key"], "properties": {"title": _s, "tags": _s, "lyrics": _s, "bpm": {"type": "integer"}, "key": _s}}}]
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LIMIT, TEXT, SONG = 15 * 60, 20000, 4000
HERE, PYTHON = Path(__file__).resolve().parent, "env/Scripts/python.exe"
MOSS = [PYTHON, "code/moss_soundeffect_v2/pipeline_moss_soundeffect.py", "model/transformer/diffusion_pytorch_model.safetensors", "model/text_encoder/model-00001-of-00002.safetensors", "model/text_encoder/model-00002-of-00002.safetensors", "model/vae/vae_128d_48k.pth"]
TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav"}


class Music(Ltx):
    """The official ComfyUI recipe for ACE-Step 1.5 Turbo: eight steps."""
    NAME, NEEDS, EXT = "music", "python setup_sound.py fetches its files", "mp3"
    DEFAULTS = {"dir": "", "port": 8199, "model": "ace_step_1.5_turbo_aio.safetensors"}
    FOLDERS = {"model": ("checkpoints",)}

    def offers(self):
        try:
            return json.dumps(self.conf()["model"]).encode() in self.ask("/object_info/CheckpointLoaderSimple")
        except OSError:
            return True

    def graph(self, p, vertical, fid):
        seed, secs = random.randrange(2 ** 48), float(p["seconds"])
        return {
            "load": node("CheckpointLoaderSimple", ckpt_name=self.conf()["model"]), "shift": node("ModelSamplingAuraFlow", model=["load", 0], shift=3),
            "pos": node("TextEncodeAceStepAudio1.5", clip=["load", 1], tags=p["tags"], lyrics=p["lyrics"], seed=seed, bpm=p["bpm"], duration=secs, timesignature="4", language="en", keyscale=p["key"],
                        generate_audio_codes=True, cfg_scale=2.0, temperature=.85, top_p=.9, top_k=0, min_p=0.0),
            "neg": node("ConditioningZeroOut", conditioning=["pos", 0]), "empty": node("EmptyAceStep1.5LatentAudio", seconds=secs, batch_size=1),
            "one": node("KSampler", model=["shift", 0], positive=["pos", 0], negative=["neg", 0], latent_image=["empty", 0], seed=seed, steps=8, cfg=1, sampler_name="euler", scheduler="simple", denoise=1),
            "wave": node("VAEDecodeAudio", samples=["one", 0], vae=["load", 2]), "soft": node("AudioAdjustVolume", audio=["wave", 0], volume=-4), "save": node("SaveAudioMP3", audio=["soft", 0], filename_prefix=f"jarvis/sound_{fid}", quality="320k"),
        }


MUSIC = Music()


def voice_dir():
    given = model.section("narrator").get("dir")
    return Path(given).expanduser() if given else Path(STUDIOS["ltx"].conf()["dir"] or "nowhere").expanduser().parent / "kokoro"


def effect_dir():
    given = model.section("effects").get("dir")
    return Path(given).expanduser() if given else Path(STUDIOS["ltx"].conf()["dir"] or "nowhere").expanduser().parent / "moss"


def missing(kind):
    """What is not there yet for one kind of sound."""
    if kind == "voice":
        return [f for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin") if not (voice_dir() / f).is_file()] + ["kokoro-onnx"] * (importlib.util.find_spec("kokoro_onnx") is None)
    if kind == "effect":
        return [f for f in MOSS if not (effect_dir() / f).is_file()]
    return MUSIC.missing()


def length(kind, given, words=""):
    """Seconds: from the menu, else from the words ("a two minute song"), else the usual."""
    low, high, usual = KINDS[kind]
    m = re.search(r"\b(\d+|one|two|three|four|half a|a)[ -]?(second|sec|minute|min)s?\b", str(words), re.I)
    if not given and m:
        n = {"one": 1, "a": 1, "two": 2, "three": 3, "four": 4, "half a": .5}.get(m[1].lower()) or float(m[1])
        given = n * (60 if m[2].lower().startswith("min") else 1)
    try:
        return max(low, min(round(float(given or usual)), high))
    except (TypeError, ValueError, OverflowError):
        return usual


def helper(job, program, wish, out, late, bad):
    """Voices and effects run as programs of their own, so that Jarvis stays small and Stop works at once."""
    p = subprocess.Popen([*map(str, program), str(out)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=HIDDEN)
    fed, err, guard = json.dumps(wish).encode(), b"", busy.Guard()
    while True:
        try:
            _, err = p.communicate(fed, timeout=.3)
            break
        except subprocess.TimeoutExpired:
            fed = None
            over = time.time() - job["at"] > LIMIT
            if job["stop"] or over:
                p.kill()
                p.communicate()
                raise StudioError(late) if over else Cancelled
            why = guard.trouble()
            if why:
                p.kill()
                p.communicate()
                raise StudioError(busy.STOPPED % why)
    if p.returncode or not out.exists():
        print("The sound helper failed:", err.decode("utf-8", "replace")[-1500:], file=sys.stderr)
        raise StudioError("The graphics card ran out of memory for that sound, sir. Close other heavy programs and try again." if b"out of memory" in err.lower() else bad)


def speak(job, text, voice, speed, out):
    helper(job, [sys.executable, HERE / "narrate.py", voice_dir()], {"text": text, "voice": voice, "speed": speed}, out,
           "The narration took more than fifteen minutes, sir, so I have stopped it.", "The narrator could not read that, sir.")


def effect(job, text, secs, out):
    """MOSS-SoundEffect 2.0. It needs the graphics card to itself, so the brain and the film studio let go of it first."""
    if model.is_local():
        local.release()
    job["at"] += busy.wait(job)                                      # the waiting does not count as work
    try:
        MUSIC.ask("/free", {"unload_models": True, "free_memory": True}, timeout=5)
    except OSError:
        pass                                                         # the studio is asleep
    job["step"] = 1
    helper(job, [effect_dir() / PYTHON, HERE / "effects.py", effect_dir() / "model"], {"text": text, "seconds": secs, "seed": random.randrange(2 ** 31)}, out,
           "The sound effect took more than fifteen minutes, sir, so I have stopped it.", "The sound effect did not come out, sir.")


def sung(words):
    """The words one song can hold, ended at a whole line."""
    words = str(words or "").strip()
    return words if len(words) <= SONG else words[:SONG].rsplit("\n", 1)[0].strip()


def brief(text):
    """The effect engine reads about two hundred words. A longer wish is told to it in one sentence."""
    if len(text) <= 800:
        return text
    try:
        said = prefs.line(text_of(claude("Say in ONE plain English sentence of at most 40 words which sound is described. Only that sentence.", [{"role": "user", "content": text}], max_tokens=200)), 400)
    except ModelError:
        said = ""
    return said or text[:800]


class Sound:
    def __init__(self, core, lab):
        self.core, self.lab, self.dir = core, lab, lab.dir() / "sounds"

    # the engine writes its file and cancels through these two, as it does for films
    def path(self, sid, ext):
        return self.dir / f"{sid}.{ext}"

    def tell_studio(self, job):
        return self.lab.camera.tell_studio(job)

    def all(self):
        got = [prefs.read(p, {}) for p in self.dir.glob("*.json")] if self.dir.is_dir() else []
        return sorted((s for s in got if s.get("ext") in TYPES and re.fullmatch(r"[0-9a-f]{12}", str(s.get("id"))) and self.path(s["id"], s["ext"]).exists()), key=lambda s: -s["at"])

    def compose(self, kind, idea, secs, lyrics):
        plan = {"title": idea[:60], "tags": idea[:700], "lyrics": lyrics or "[Instrumental]", "bpm": 110, "key": "C major", "seconds": secs}
        want = "exactly [Instrumental]" if kind == "music" else "leave this empty; the user has written the words" if lyrics else SUNG.format(n=secs)
        try:
            calls = tools_of(claude(COMPOSER.format(lyrics=want), [{"role": "user", "content": f"The {NAMES[kind]}: {idea}\nLength: {secs} seconds" + (f"\nThe user's words:\n{lyrics}" if lyrics else "")}], tools=TOOL, max_tokens=2500))
            got = (calls[0].get("input") or {}) if calls else {}
        except ModelError:
            got = {}
        if kind == "song" and not lyrics:
            plan["lyrics"] = str(got.get("lyrics") or "").strip()[:4000]
            if len(plan["lyrics"]) < 20:
                raise StudioError("The words of the song did not come out, sir. Ask me again, or write your own words.")
        plan["title"], plan["tags"] = prefs.line(got.get("title"), 60) or idea[:60], prefs.line(got.get("tags"), 700) or idea[:700]
        if kind == "music":
            plan["tags"] += ", instrumental, no vocals"
        if isinstance(got.get("bpm"), (int, float)):
            plan["bpm"] = max(40, min(int(got["bpm"]), 220))
        if got.get("key") in KEYS:
            plan["key"] = got["key"]
        return plan

    def make(self, body):
        kind = body.get("kind")
        if kind not in NAMES:
            return {"ok": False, "say": "Music, a song, a sound effect or a narration, sir?"}
        text = str(body.get("text") or "").replace("\r", "").strip()
        if not text:
            return {"ok": False, "say": "What shall I read, sir?" if kind == "voice" else f"What should the {NAMES[kind]} be like, sir?"}
        if len(text) > (TEXT if kind == "voice" else prefs.LONG):
            return {"ok": False, "say": "That is too long for one piece, sir. Give it to me in parts."}
        if missing(kind):
            return {"ok": False, "say": f"The files for the {NAMES[kind]} are not on this PC yet, sir. Jarvis Setup adds them.", "get": ("Get it with Jarvis Setup", "https://github.com/AiNubi/jarvis-1.1-setup/releases/latest")}
        cam = self.lab.camera
        with cam.lock:
            if cam.job and cam.job["status"] == "running":
                return {"ok": False, "say": "One thing at a time, sir. I am still making the last one."}
            job = cam.job = {"id": uuid.uuid4().hex[:12], "status": "running", "step": 0, "steps": ["Reading it aloud"] if kind == "voice" else ["Making room on the graphics card", "Making the sound"] if kind == "effect" else ["Planning it", "Waking the local studio", "Making the sound"], "lead": 0, "studio": "ltx",
                             "title": prefs.line(body.get("title") or text, 60), "still": False, "say": "", "note": "", "film": None, "at": time.time(), "stop": False, "cancel_url": None, "model": None, "sound": kind}
        threading.Thread(target=self.run, args=(cam, job, kind, text, dict(body)), daemon=True).start()
        cut = kind == "song" and len(str(body.get("lyrics") or "").strip()) > SONG
        return {"ok": True, "job": job["id"], "say": f"Making the {NAMES[kind]}, sir." + (" Your words are more than one song can hold, so I sing the first part." if cut else "")}

    def run(self, cam, job, kind, text, body):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            rec = {"id": job["id"], "kind": kind, "title": job["title"], "text": text[:4000], "ext": "mp3", "at": time.time()}
            if kind == "voice":
                voice = body.get("voice") if body.get("voice") in dict(VOICES) else VOICES[0][0]
                speed = body.get("speed") if body.get("speed") in (.85, 1, 1.15) else 1
                rec.update(ext="wav", voice=dict(VOICES)[voice].split(",")[0])
                speak(job, text, voice, speed, self.path(job["id"], "wav"))
            elif kind == "effect":
                rec.update(ext="wav", seconds=length(kind, body.get("seconds"), text))
                effect(job, brief(text), rec["seconds"], self.path(job["id"], "wav"))
            else:
                secs = length(kind, body.get("seconds"), text)
                plan = self.compose(kind, text, secs, sung(body.get("lyrics")))
                if job["stop"]:
                    raise Cancelled
                rec.update(seconds=secs, lyrics=plan["lyrics"] if kind == "song" else "", title=plan.get("title") or rec["title"])
                MUSIC.film(self, job, plan, False, LIMIT)
            if job["stop"]:
                raise Cancelled
            prefs.write(self.path(job["id"], "json"), rec)
            job["title"] = rec["title"]
            cam.end(job, "done", f"Your {NAMES[kind]} is ready, sir.")
        except Cancelled:
            cam.end(job, "stopped", "Stopped, sir.")
        except (StudioError, ModelError) as e:
            cam.end(job, "error", str(e).replace("film", "sound"))
        except Exception as e:
            print("The sound failed:", type(e).__name__, e, file=sys.stderr, flush=True)
            cam.end(job, "error", "Something went wrong on my side with the sound, sir.")

    def save(self, s):
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s["title"]).strip(" .")[:60] or "Sound"
        for n in range(1, 100):
            target = cinema.DOWNLOADS / (f"{name}.{s['ext']}" if n == 1 else f"{name} ({n}).{s['ext']}")
            try:
                with open(target, "xb") as out, open(self.path(s["id"], s["ext"]), "rb") as src:
                    shutil.copyfileobj(src, out)
                return {"ok": True, "say": f"Saved to your downloads as {target.stem}, sir."}
            except FileExistsError:
                continue
            except OSError:
                break
        return {"ok": False, "say": "I could not write to your downloads folder, sir."}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "state":
            j = self.lab.camera.job
            job = {k: j[k] for k in ("id", "status", "step", "steps", "title", "say", "sound")} | {"secs": round(time.time() - j["at"])} if j and j.get("sound") else None
            return {"sounds": self.all()[:60], "job": job, "voices": VOICES}
        m = re.fullmatch(r"play/([0-9a-f]{12})", path)
        if method == "GET" and m:
            s = next((s for s in self.all() if s["id"] == m[1]), None)
            if not s:
                return None
            data = self.path(s["id"], s["ext"]).read_bytes()
            r = re.fullmatch(r"bytes=(\d+)-(\d*)", headers.get("Range") or "")
            if r and int(r[1]) < len(data):
                a, z = int(r[1]), min(int(r[2] or len(data) - 1), len(data) - 1)
                return 206, TYPES[s["ext"]], data[a:z + 1], {"Content-Range": f"bytes {a}-{z}/{len(data)}", "Accept-Ranges": "bytes"}
            return 200, TYPES[s["ext"]], data, {"Accept-Ranges": "bytes"}
        if method != "POST":
            return None
        if path == "make":
            return self.make(body)
        if path == "stop":
            j = self.lab.camera.job
            return self.lab.camera.cancel() if j and j.get("sound") else {"ok": False, "say": "I am not making a sound, sir."}
        if path == "save":
            s = next((s for s in self.all() if s["id"] == body.get("id")), None)
            return self.save(s) if s else {"ok": False, "say": "I cannot find that sound, sir."}
        return None
