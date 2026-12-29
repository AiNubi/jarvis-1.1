"""His own ears: speech becomes text on this PC (Whisper, English), so talking to him needs no internet. Nothing heard is stored or sent anywhere.

The page cuts what the microphone hears into sentences (viewer/ears.js) and posts each one here. config.json, "hearing", "engine": "local" (usual) or "chrome",
which is Google's service over the internet, as in version 1.0. If this one is not installed, the page uses Chrome's and says so.
"""
import base64
import importlib.util
import os
import re
import sys
import threading
import time
import traceback
from pathlib import Path

import model

FILES = ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
RATE, LONGEST, LATEST, ROOM = 16000, 30, 12, 6                       # samples a second; seconds in one sentence; seconds looked at while you still talk; silence left after them
# Whisper was trained on film subtitles. Given noise, it "hears" these; nobody says them to a butler as a whole sentence.
GHOSTS = re.compile(r"^\W*(?:thanks? (?:you )?(?:so much |very much )?for (?:watching|listening)|(?:please )?(?:like and )?subscribe.*|bye[ -]?bye|you|\W*|.*\b(?:amara\.org|subtitles by|captions by)\b.*)\W*$", re.I)
SOUNDS = re.compile(r"\[[^\]]*\]|\([^)]*\)|[\u266a\u266b*]+")        # [music], (coughs)

# "Adult mode on", run together, is written down as "Adult Modon". Only when it is the whole sentence, so talk about something else never switches it.
ADULT = re.compile(r"^\W*((?:(?:hey|ok|okay|please|jarvis)[\s,]+)*)(turn |switch )?(?:an? )?(?:adult|dalt|delt|a dull|add all)['s]* ?(?:mode|mod|mood|moat|mold)[\s,-]*(ons?|off?)((?:[\s,]+(?:please|now|jarvis|sir))*)\W*$", re.I)

NAME = re.compile(r"^(\W*(?:(?:hey|hi|hello|ok|okay)[\s,]+)?)(?:javis|java's|jervis)\b", re.I)      # his own name, misspelt


def folder():
    given = model.section("hearing").get("dir")
    return Path(given).expanduser() if given else model.ROOT / "ears"


def once(text):
    """"next hologram next hologram next hologram": Whisper stuck on its own words. What was said once is given back once."""
    parts = text.split()
    w = [re.sub(r"[^a-z0-9']", "", p.lower()) for p in parts]
    for n in range(1, min(8, len(w) // 2) + 1):
        times = 1
        while w[-n * (times + 1):len(w) - n * times] == w[-n:]:
            times += 1
        if times > 1 and (n > 1 or times > 3 or times == len(w)):
            return " ".join(parts[:len(parts) - n * (times - 1)])
    return text


class Ears:
    def __init__(self):
        self.reader, self.words, self.lock, self.broken = None, None, threading.Lock(), ""

    def why(self):
        if str(model.section("hearing").get("engine") or "local").lower() == "chrome":
            return "the settings ask for Chrome's hearing"
        if importlib.util.find_spec("faster_whisper") is None or any(not (folder() / f).is_file() for f in FILES):
            return "it is not installed on this PC"
        return self.broken

    def state(self):
        why = self.why()
        return {"own": not why, "why": why, "awake": bool(self.reader)}

    def load(self):
        if not self.reader:
            os.environ["HF_HUB_OFFLINE"] = "1"                       # it must never look for a newer model by itself
            from faster_whisper import WhisperModel
            self.reader = WhisperModel(str(folder()), device="cpu", compute_type="int8", cpu_threads=max(2, min(8, (os.cpu_count() or 4) // 2)), local_files_only=True)
        return self.reader

    def warm(self):
        """The first sentence should not wait for the model to wake up."""
        def go():
            try:
                import numpy as np
                with self.lock:
                    self.look(self.load(), np.zeros(RATE, dtype="float32"), 1 + ROOM, True)
            except Exception as e:
                self.fail(e)
        if not self.why():
            threading.Thread(target=go, daemon=True).start()

    def fail(self, e):
        traceback.print_exc(file=sys.stderr)
        self.broken = f"it does not work here ({type(e).__name__})"

    def read(self, sound, final):
        """Whisper is made for pieces of 30 seconds and spends a second on each, however short. A short sentence is given a shorter piece, which takes a fifth of that;
        when the answer looks doubtful, a whole sentence is read again the long way."""
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        reader = self.load()
        voice = get_speech_timestamps(sound, VadOptions(min_silence_duration_ms=400, speech_pad_ms=200))
        if not voice:
            return ""                                                # a door, a fan, a keyboard: no voice in it
        level = [float((sound[p["start"]:p["end"]] ** 2).mean()) for p in voice]
        voice = [p for p, v in zip(voice, level) if v > max(level) / 63]      # 18 dB quieter than you: somebody else, far away
        only = sound * 0                                             # taps before, between and after the words are silenced
        for part in voice:
            only[part["start"]:part["end"]] = sound[part["start"]:part["end"]]
        sound = only
        seconds = len(sound) // RATE + ROOM
        text, sure = self.look(reader, sound, min(seconds, LONGEST), final)
        if not sure and final and seconds < LONGEST:
            text, sure = self.look(reader, sound, LONGEST, True)
            sure = sure or once(text) != text                        # said, but written down more than once
        text = once(" ".join(SOUNDS.sub(" ", text).split())) if sure else ""
        text = NAME.sub(r"\1Jarvis", text)
        text = re.sub(r"^\W*don't (?:mode|move|mod) off\W*$", "adult mode off", text, flags=re.I)      # only ever towards off
        text = ADULT.sub(lambda m: f"{m[1]}{m[2] or ''}adult mode {'on' if m[3].lower()[:2] == 'on' else 'off'}{m[4]}", text)
        return "" if GHOSTS.match(text) else text

    def look(self, reader, sound, seconds, careful):
        import numpy as np
        if not self.words:
            from faster_whisper.tokenizer import Tokenizer
            self.words = Tokenizer(reader.hf_tokenizer, False)
        shape = reader.feature_extractor(sound, padding=0)[:, :seconds * 100]
        shape = np.pad(shape, ((0, 0), (0, seconds * 100 - shape.shape[1])), constant_values=shape.min()).astype("float32")
        r = reader.model.generate(reader.encode(shape), [[self.words.sot, self.words.no_timestamps]], beam_size=5 if careful else 1, return_scores=True, return_no_speech_prob=True, max_length=200)[0]
        text = self.words.decode(r.sequences_ids[0]).strip()
        return text, r.scores[0] > -1 and not (r.no_speech_prob > .6 and r.scores[0] < -.6) and once(text) == text

    def hear(self, body):
        why = self.why()
        if why:
            return {"ok": False, "why": why}
        import numpy as np
        final = bool(body.get("final"))
        try:
            raw = base64.b64decode(str(body.get("sound") or ""), validate=True)
        except ValueError:
            return {"ok": False, "why": "that is not sound"}
        sound = np.frombuffer(raw[:len(raw) // 2 * 2], dtype="<i2").astype("float32") / 32768
        sound = sound[:RATE * LONGEST] if final else sound[-RATE * LATEST:]
        if len(sound) < RATE // 10:
            return {"ok": True, "text": ""}
        if not self.lock.acquire(blocking=final):                    # a glance at a half sentence never holds up a whole one
            return {"ok": True, "busy": True, "text": ""}
        t = time.time()
        try:
            return {"ok": True, "text": self.read(sound, final), "ms": round(1000 * (time.time() - t))}
        except Exception as e:
            self.fail(e)
            return {"ok": False, "why": self.broken}
        finally:
            self.lock.release()

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "state":
            return self.state()
        if method == "POST" and path == "hear":
            return self.hear(body)
        return None
