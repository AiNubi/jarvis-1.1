"""Fetches the sound studio, about 27 GB with its programs, and checks every model file against its publisher's fingerprint.
python setup_sound.py                      says what is missing
python setup_sound.py --yes                fetches all of it
python setup_sound.py --yes voice effect   fetches only narration (0.4 GB) and sound effects (17 GB); music is 10 GB and needs the local film engine
Licences: ACE-Step 1.5 (music), MOSS-SoundEffect 2.0 (effects) and Kokoro (narration) are all Apache 2.0."""
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import sound
from studios import STUDIOS

MOSS_CODE = "6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0"               # the version Jarvis was tested with
want = [k for k in ("music", "effect", "voice") if k in sys.argv] or ["music", "effect", "voice"]
lost = {k: sound.missing(k) for k in want if sound.missing(k)}
print("\n".join(f"Missing for {sound.NAMES[k]}: {', '.join(v)}" for k, v in lost.items()) or "Everything is in place.")
if not lost or "--yes" not in sys.argv:
    sys.exit()


def ask(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def model(repo, folder, only=None):
    info = ask(f"https://huggingface.co/api/models/{repo}?blobs=true")
    for s in info["siblings"]:
        n = s["rfilename"]
        if n == only or not only and not n.startswith(".") and not n.endswith((".png", ".wav", ".mp4")):
            yield f"https://huggingface.co/{repo}/resolve/{info['sha']}/{n}", Path(folder) / (Path(n).name if only else n), s["size"], (s.get("lfs") or {}).get("sha256"), s["blobId"]


def get(job):
    url, to, size, sha, blob = job
    if to.exists():
        return f"{to.name}: already there"
    to.parent.mkdir(parents=True, exist_ok=True)
    part = to.with_name(to.name + ".part")
    r = subprocess.run(["curl", "-sSfL", "--retry", "8", "--retry-all-errors", "-C", "-", "-o", str(part), url], capture_output=True, text=True)
    if r.returncode:
        return f"{to.name}: FAILED {r.stderr[-200:]}"
    got = hashlib.sha256() if sha else hashlib.sha1(f"blob {part.stat().st_size}\0".encode())
    with open(part, "rb") as f:
        while b := f.read(1 << 24):
            got.update(b)
    if part.stat().st_size != size or (sha or blob) and got.hexdigest() != (sha or blob):
        return f"{to.name}: WRONG CONTENT, not used"
    os.replace(part, to)
    return f"{to.name}: complete" + ("" if sha or blob else " (its publisher gives no fingerprint, only the size was checked)")


def run(*cmd):
    subprocess.run([str(c) for c in cmd], check=True)


jobs = []
if "music" in lost:
    jobs += model("Comfy-Org/ace_step_1.5_ComfyUI_files", Path(STUDIOS["ltx"].conf()["dir"]).expanduser() / "ComfyUI/models/checkpoints", "checkpoints/ace_step_1.5_turbo_aio.safetensors")
if "effect" in lost:
    jobs += model("OpenMOSS-Team/MOSS-SoundEffect-v2.0", sound.effect_dir() / "model")
if "voice" in lost:
    for a in ask("https://api.github.com/repos/thewh1teagle/kokoro-onnx/releases/tags/model-files-v1.0")["assets"]:
        if a["name"] in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
            jobs.append((a["browser_download_url"], sound.voice_dir() / a["name"], a["size"], (a.get("digest") or "").replace("sha256:", ""), ""))
    run(sys.executable, "-m", "pip", "install", "kokoro-onnx")
with ThreadPoolExecutor(3) as pool:
    for line in pool.map(get, jobs):
        print(line, flush=True)
if "effect" in lost:                                                 # the effects model has its own Python, so that it cannot upset the others
    home = sound.effect_dir()
    if not (home / "code/.git").exists():
        run("git", "clone", "--filter=blob:none", "--no-checkout", "https://github.com/OpenMOSS/MOSS-TTS.git", home / "code")
        run("git", "-C", home / "code", "sparse-checkout", "set", "moss_soundeffect_v2")
        run("git", "-C", home / "code", "checkout", "-q", MOSS_CODE)
    if not (home / sound.PYTHON).exists():
        run(sys.executable, "-m", "venv", home / "env")
    run(home / sound.PYTHON, "-m", "pip", "install", "--extra-index-url", "https://download.pytorch.org/whl/cu128", "-e", str(home / "code/moss_soundeffect_v2") + "[torch-cu128]")
print("\n".join(f"Still missing for {sound.NAMES[k]}: {', '.join(sound.missing(k))}" for k in want if sound.missing(k)) or "The sound studio is complete.")
