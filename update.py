"""Upgrades from GitHub: fetch, look, take the new version, prove it loads, or go straight back to the old one.

Only the address the user typed in Settings is used. Private files never travel in either direction.
"""
import os
import re
import subprocess
import sys
import threading
import time

import build

VERSION = "1.0"
ROOT, BRANCH = build.ROOT, "main"
PRIVATE = re.compile(r"^(?:(?:config|contacts|settings|reminders|trip)\.json|.*\.damaged-|(?:notes|forgotten|window|browser|theatre|ears|venv)/|brain/.*\.gguf|viewer/graph-data\.js)", re.I)
ADDRESS = re.compile(r"https://github\.com/[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+")
PROOF = "import server, menu, news, phone, remind, finder, briefing, youtube, story, sound, memory, health, window, orb, shows, recorder, browser, voice, ears, update, simlab, cinema, studios, study, sculpt, hands_drive, local"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_lock = threading.Lock()
BORN = time.time()


class UpdateError(Exception):
    pass


def git(*args, timeout=60):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}      # never hang on a hidden sign-in question
    try:
        r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=timeout, creationflags=HIDDEN)
    except (OSError, subprocess.TimeoutExpired):
        raise UpdateError("Git did not answer")
    return r.returncode, r.stdout.strip()


def must(why, *args, **k):
    code, out = git(*args, **k)
    if code:
        raise UpdateError(why)
    return out


def address():
    code, out = git("remote", "get-url", "origin") if (ROOT / ".git").exists() else (1, "")
    return "" if code else re.sub(r"\.git$", "", out)


def link(url):
    url = re.sub(r"(?:\.git)?/*$", "", str(url or "").strip())
    if not ADDRESS.fullmatch(url):
        raise UpdateError("that is not a GitHub address like https://github.com/name/jarvis")
    must("this folder is not set up for upgrades", "remote", "set-url" if address() else "add", "origin", url + ".git")


def version():
    code, out = git("log", "-1", "--format=%h, %cd", "--date=format:%d %B %Y") if (ROOT / ".git").exists() else (1, "")
    return VERSION if code else f"{VERSION} ({out})"


def check():
    if not address():
        raise UpdateError("I am not linked to a GitHub repository yet")
    must("GitHub did not let me in: the address may be wrong, the repository private, or the internet down", "fetch", "--quiet", "origin", timeout=120)
    if git("rev-parse", "--verify", "--quiet", f"origin/{BRANCH}")[0]:
        raise UpdateError("that repository is still empty")
    new = must("I cannot compare the versions", "log", "--format=%s", f"HEAD..origin/{BRANCH}").splitlines()
    return [line[:120] for line in new]


def install():
    """Returns how many changes were taken. Any trouble leaves the version that was running."""
    if not _lock.acquire(blocking=False):
        raise UpdateError("an upgrade is already under way")
    try:
        new = check()
        if not new:
            return 0
        if must("I cannot read the folder", "status", "--porcelain", "--untracked-files=no"):
            raise UpdateError("my files here were edited by hand, and an upgrade would lose that work")
        if git("merge-base", "--is-ancestor", "HEAD", f"origin/{BRANCH}")[0]:
            raise UpdateError("this copy and the one on GitHub have gone separate ways")
        names = must("I cannot list the new files", "-c", "core.quotepath=off", "ls-tree", "-r", "--name-only", f"origin/{BRANCH}").splitlines()
        if any(PRIVATE.match(n) for n in names):                     # git would write over an ignored file without a word
            raise UpdateError("that version contains a private file such as config.json, so it would overwrite yours")
        old = must("I cannot read my own version", "rev-parse", "HEAD")
        must("the new version did not fit", "merge", "--ff-only", "--quiet", f"origin/{BRANCH}")
        try:
            ok = subprocess.run([sys.executable, "-c", PROOF], cwd=ROOT, capture_output=True, timeout=90, creationflags=HIDDEN).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        if not ok:
            must("the new version is broken and I could not go back", "reset", "--keep", "--quiet", old)
            raise UpdateError("the new version does not start, so I went back to the old one")
        return len(new)
    finally:
        _lock.release()


def restart():
    """A new server waits for this one to let go of the port."""
    info = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=7)
    subprocess.Popen([sys.executable, str(ROOT / "server.py"), "--wait"], cwd=ROOT, startupinfo=info, creationflags=subprocess.CREATE_NEW_CONSOLE)
    threading.Thread(target=lambda: (time.sleep(1), os._exit(0)), daemon=True).start()


def stale():
    """The code on disk is newer than the Jarvis that is running."""
    return any(p.stat().st_mtime > BORN for p in ROOT.glob("*.py"))


class Update:
    def __init__(self, lab, hands):
        self.lab, self.hands, self.recorder = lab, hands, None

    def busy(self):
        film = self.lab.camera.job
        return bool(film and film["status"] == "running") or any(j["status"] == "running" for j in list(self.lab.jobs.values())) or self.hands.busy() or bool(self.recorder and self.recorder.busy())

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "state":
            return {"address": address(), "version": version(), "stale": stale()}
        if method != "POST" or path not in ("link", "check", "install", "restart"):
            return None
        try:
            if path == "link":
                link(body.get("address"))
                return {"ok": True, "say": "Linked, sir."}
            if path == "check":
                new = check()
                return {"ok": True, "new": new, "say": f"{len(new)} new change{'s' * (len(new) != 1)} ready to install." if new else "I am up to date, sir."}
            if self.busy():
                return {"ok": False, "say": f"I am in the middle of something, sir. {'Restart' if path == 'restart' else 'Upgrade'} me when it is finished."}
            if path == "restart":
                restart()
                return {"ok": True, "restart": True, "say": "Restarting, sir."}
            n = install()
            if n:
                restart()
            return {"ok": True, "restart": bool(n), "say": "Upgraded, sir. I am restarting." if n else "I am up to date, sir."}
        except UpdateError as e:
            return {"ok": False, "say": f"No upgrade, sir: {e}."}
