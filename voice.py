"""His own voice: Kokoro on this PC, British George, calm and a little slowed. Whenever it cannot speak, the page uses the Windows voice instead."""
import io
import re
import sys
import threading
import traceback
import wave
from collections import OrderedDict

import model
import sound

USUAL = {"voice": "bm_george", "speed": .92}                         # config.json, "speech"; the voice "windows" means: always the Windows voice
LOUD, LONGEST, KEPT = .1, 1500, 40


class Voice:
    def __init__(self):
        self.reader, self.kept, self.lock, self.broken = None, OrderedDict(), threading.Lock(), ""

    def wish(self):
        conf = model.section("speech", USUAL)
        name = str(conf["voice"] or "").lower()
        try:
            speed = max(.6, min(float(conf["speed"]), 1.5))
        except (TypeError, ValueError):
            speed = USUAL["speed"]
        return (name if name == "windows" or name in dict(sound.VOICES) else USUAL["voice"]), speed

    def state(self):
        name = self.wish()[0]
        lost = [] if name == "windows" else sound.missing("voice")
        return {"own": name != "windows" and not lost and not self.broken, "name": dict(sound.VOICES).get(name, "").split(",")[0],
                "why": "the settings ask for the Windows voice" if name == "windows" else "it is not installed on this PC" if lost else self.broken}

    def load(self):
        if not self.reader:
            from kokoro_onnx import Kokoro
            home = sound.voice_dir()
            self.reader = Kokoro(str(home / "kokoro-v1.0.onnx"), str(home / "voices-v1.0.bin"))
        return self.reader

    def make(self, text):
        import numpy as np
        name, speed = self.wish()
        key = text, name, speed
        with self.lock:
            if key not in self.kept:
                wave_, rate = self.load().create(text, voice=name, speed=speed, lang="en-gb" if name[0] == "b" else "en-us")
                x = np.asarray(wave_, dtype=np.float32).reshape(-1)
                level = float(np.sqrt((x ** 2).mean())) if x.size else 0
                if level < 1e-5:
                    raise ValueError("silence")
                x = x * min(3, LOUD / level, .95 / float(np.abs(x).max()))      # every line equally loud, and none too loud
                out = io.BytesIO()
                with wave.open(out, "wb") as f:
                    f.setnchannels(1), f.setsampwidth(2), f.setframerate(rate)
                    f.writeframes((x * 32767).astype("<i2").tobytes())
                self.kept[key] = out.getvalue()
                while len(self.kept) > KEPT:
                    self.kept.popitem(last=False)
            self.kept.move_to_end(key)
            return self.kept[key]

    def warm(self):
        """Load it while he starts, so that his first words do not wait."""
        def go():
            if self.state()["own"]:
                self.say("Hello, sir.")
        threading.Thread(target=go, daemon=True).start()

    def say(self, text):
        now = self.state()
        if not now["own"]:
            return {"ok": False, "gone": True, "why": now["why"]}      # do not ask again: the Windows voice it is
        try:
            return 200, "audio/wav", self.make(text)
        except (ImportError, OSError) as e:
            self.broken = f"it does not start ({type(e).__name__})"
            traceback.print_exc(file=sys.stderr)
            return {"ok": False, "gone": True, "why": self.broken}
        except Exception:                                            # this one line only
            traceback.print_exc(file=sys.stderr)
            return {"ok": False, "why": "it could not say that line"}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "state":
            return self.state()
        if method == "POST" and path == "say":
            text = " ".join(str(body.get("text") or "").split())[:LONGEST]
            return self.say(text) if re.search(r"\w", text) else {"ok": False, "why": "nothing to say"}
        return None
