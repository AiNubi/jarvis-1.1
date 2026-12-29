"""Before heavy work (a film, a song, a sound effect) Jarvis looks how busy this PC is, and waits while something else needs it.

While he works he keeps looking, and stops his own work safely when the card grows too hot or the memory runs out, before the PC is overloaded.
Part of gentle mode: with gentle mode off he starts at once and does not look. Only numbers from Windows and from the NVIDIA driver are read; nothing is changed and no program is stopped.
"""
import ctypes
import subprocess
import threading
import time
from ctypes import wintypes

import gentle

GPU, HOT, CPU, FREE = 60, 83, 85, 1.5                                # percent, degrees Celsius, percent, gigabytes of memory left
TOO_HOT, LAST = 88, 1.0                                              # while he works: degrees, and gigabytes Windows can still hand out
EVERY, LOW = 6, 0x4000                                               # seconds between two looks at work; Windows' "below normal", so other programs go first
LOOKS, REST, PATIENCE = 3, 5, 600                                    # looks in a row, seconds between two rounds, seconds until he gives up
WAITING = "Waiting, because %s"
SAID = {"heat": "the graphics card is very warm", "gpu": "the graphics card is busy", "cpu": "the computer is busy", "free": "the memory is nearly full"}


class _Memory(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("load", wintypes.DWORD)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e")]


def _ticks():
    """(idle, all) processor time since Windows started."""
    idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    one = lambda f: (f.dwHighDateTime << 32) + f.dwLowDateTime
    return one(idle), one(kernel) + one(user)                        # Windows counts the idle time inside the kernel time


def _card():
    """(percent, degrees) of the busiest NVIDIA card; nothing for cards of other makers, which are not asked."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        rows = [[float(x) for x in line.split(",")] for line in out.splitlines() if line.strip()]
        return max(r[0] for r in rows), max(r[1] for r in rows)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return 0, 0


def look():
    """One second of this PC: {gpu, heat, cpu, free, left}; left is all Windows can still hand out, its page file included."""
    a = _ticks()
    time.sleep(1)
    b, (gpu, heat), m = _ticks(), _card(), _Memory(ctypes.sizeof(_Memory))
    free, left = (m.free / 2 ** 30, m.b / 2 ** 30) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else (99, 99)
    return {"gpu": gpu, "heat": heat, "cpu": 100 * (1 - (b[0] - a[0]) / (b[1] - a[1])) if b[1] > a[1] else 0, "free": free, "left": left}


def why():
    """What keeps this PC busy ("heat", "gpu", "cpu", "free"), or nothing. A short peak does not count: it has to last through every look."""
    left = None
    for _ in range(LOOKS):
        n = look()
        now = [w for w, yes in (("heat", n["heat"] >= HOT), ("gpu", n["gpu"] >= GPU), ("cpu", n["cpu"] >= CPU), ("free", n["free"] < FREE)) if yes]
        left = now if left is None else [w for w in left if w in now]
        if not left:
            return ""
    return left[0]


WORDS = {}                                                           # what is wrong now, for the red hologram: {"wait": words, "look": words, "stopped": (words, until)}
_worked = 0                                                          # when his own film or sound was last being made


class Busy:
    """GET /busy/now: is this PC overloaded? Looks at most every fifteen seconds, and never while he is busy himself: then only heat and memory count."""
    AGAIN = 15

    def __init__(self):
        self.at, self.lock = 0, threading.Lock()

    def check(self, mine):
        try:
            if mine:
                n = look()
                kind = "heat" if n["heat"] >= TOO_HOT else "free" if n["left"] < LAST else ""
            else:
                kind = why()
            WORDS["look"] = SAID.get(kind, "")
        except (OSError, ValueError, AttributeError):
            WORDS["look"] = ""
        finally:
            self.lock.release()

    def handle(self, method, path, query, body, headers):
        if method != "GET" or path != "now":
            return None
        if not gentle.on() or not hasattr(ctypes, "windll"):
            WORDS.clear()
            return {"why": ""}
        mine = time.time() - _worked < 3 * EVERY or query.get("quiet") != "1"
        if time.time() - self.at > self.AGAIN and self.lock.acquire(blocking=False):
            self.at = time.time()
            threading.Thread(target=self.check, args=(mine,), daemon=True).start()
        words, until = WORDS.get("stopped", ("", 0))
        return {"why": WORDS.get("wait") or (words if time.time() < until else "") or WORDS.get("look", "")}


def wait(job):
    """Returns the seconds waited. The step on the screen says why; Stop works as always."""
    from cinema import Cancelled, StudioError
    if not hasattr(ctypes, "windll") or not gentle.on():             # on a Mac there is nothing to ask
        return 0
    shown, start, label, reason = getattr(job, "film", job), time.time(), None, why()      # a scene of a story shows it on the whole film
    try:
        while reason:
            if label is None:
                label = shown["step"], shown["steps"][shown["step"]]
            WORDS["wait"] = SAID[reason]
            shown["steps"][label[0]] = WAITING % SAID[reason]
            if time.time() - start > PATIENCE:
                raise StudioError(f"I waited ten minutes, sir, but {SAID[reason]}. Close what you do not need and ask me again, or say: gentle mode off.")
            until = time.time() + REST
            while time.time() < until:
                if job["stop"]:
                    raise Cancelled
                time.sleep(.2)
            reason = why()
    finally:
        WORDS.pop("wait", None)
        if label:
            shown["steps"][label[0]] = label[1]
    return time.time() - start if label else 0


class Guard:
    """Looks every few seconds while a film or a sound is being made. trouble() gives the reason to stop, after three bad looks in a row."""

    def __init__(self):
        self.next, self.bad = time.time() + EVERY, 0

    def trouble(self):
        global _worked
        _worked = time.time()
        if time.time() < self.next or not hasattr(ctypes, "windll") or not gentle.on():
            return ""
        n = look()
        self.next = time.time() + EVERY
        what = "the graphics card was getting too hot" if n["heat"] >= TOO_HOT else "the memory was almost used up" if n["left"] < LAST else ""
        self.bad = self.bad + 1 if what else 0
        if self.bad < LOOKS:
            return ""
        WORDS["stopped"] = what, time.time() + 20                    # red for a little while, so that it is seen
        return what


STOPPED = "I stopped the film, sir, because %s, and I did not want the computer to crash. Let it rest a little and ask me again."
