"""The desktop icon: wake Ollama, start Jarvis, open him floating on the desktop. Safe to double-click again; nothing is started twice."""
import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

import update
import window

HERE, PAGE = Path(__file__).resolve().parent, "http://127.0.0.1:4700"
OLLAMA = "http://127.0.0.1:11434/api/version"
MINIMISED = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=7)


def up(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200 and (url != PAGE or b"jarvis" in r.read().lower())
    except OSError:
        return False


def wait(url, seconds):
    end = time.time() + seconds
    while not up(url):
        if time.time() > end:
            return False
        time.sleep(.4)
    return True


def ask(path, body=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(PAGE + path, body, {"Content-Type": "application/json"}), timeout=15) as r:
            return json.loads(r.read())
    except (OSError, ValueError):
        return {}


def say(text):
    ctypes.windll.user32.MessageBoxW(0, text, "Jarvis", 0x30)


if not up(OLLAMA):
    app = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ollama" / "ollama app.exe"
    if app.exists():
        subprocess.Popen([str(app)], startupinfo=MINIMISED)
    if not wait(OLLAMA, 40):
        say("Ollama did not start, so Jarvis will open but cannot think yet. Open Ollama from the Start menu.")
if not up(PAGE):
    python = Path(sys.executable).with_name("python.exe")            # its own small window on the taskbar: close it to stop Jarvis
    subprocess.Popen([str(python), str(HERE / "server.py")], cwd=HERE, startupinfo=MINIMISED, creationflags=subprocess.CREATE_NEW_CONSOLE)
    if not wait(PAGE, 40):
        say("Jarvis did not start. Look at the Jarvis window on the taskbar for the reason.")
        sys.exit(1)
elif not str(ask("/update/state").get("version", "")).startswith(update.VERSION):      # another Jarvis has the place
    say(f"Another version of Jarvis is running. Close his small window on the taskbar first, then open Jarvis {update.VERSION} again.")
    sys.exit()
elif ask("/update/state").get("stale"):                              # new files, old Jarvis: restart him, unless he is busy
    r = ask("/update/restart", b"{}")
    if r.get("restart"):
        time.sleep(2)
        wait(PAGE, 40)
    elif r.get("say"):
        say(r["say"])
if not window.start():
    webbrowser.open(PAGE)
