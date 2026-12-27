"""Reads a text aloud into a sound file. Run by sound.py: python narrate.py <folder with the voices> <out.wav>, with the text as JSON on its input."""
import json
import os
import re
import sys
import wave
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro

home, out = Path(sys.argv[1]), Path(sys.argv[2])
want = json.loads(sys.stdin.buffer.read())
reader = Kokoro(str(home / "kokoro-v1.0.onnx"), str(home / "voices-v1.0.bin"))
part, rate = out.with_suffix(".tmp"), 24000
with wave.open(str(part), "wb") as f:
    f.setnchannels(1), f.setsampwidth(2), f.setframerate(rate)
    for paragraph in re.split(r"\n\s*\n|\n", want["text"]):
        if not re.search(r"\w", paragraph):
            continue
        sound, got = reader.create(paragraph.strip(), voice=want["voice"], speed=want["speed"], lang="en-gb" if want["voice"][0] == "b" else "en-us")
        assert got == rate
        f.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
        f.writeframes(bytes(2 * int(rate * .45)))                    # a breath between paragraphs
    if not f.getnframes():
        sys.exit("nothing to read")
os.replace(part, out)
