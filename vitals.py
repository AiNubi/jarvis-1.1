"""How this PC is doing, for the displays beside him: real numbers from Windows only, nothing made up and nothing sent anywhere."""
import ctypes
import shutil
import threading
import time
from ctypes import wintypes
from pathlib import Path

K = ctypes.WinDLL("kernel32", use_last_error=True)


class Memory(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("load", wintypes.DWORD)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e")]


class Power(ctypes.Structure):
    _fields_ = [("plugged", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("left", wintypes.DWORD), ("full", wintypes.DWORD)]


def ticks():
    """(idle, all) processor time since Windows started."""
    idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
    if not K.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        return 0, 0
    one = lambda f: (f.dwHighDateTime << 32) + f.dwLowDateTime
    return one(idle), one(kernel) + one(user)                        # Windows counts the idle time inside the kernel time


class Vitals:
    def __init__(self):
        self.lock, self.was, self.at, self.got = threading.Lock(), ticks(), time.time(), None

    def now(self):
        with self.lock:
            if self.got and time.time() - self.at < .8:              # two windows asking at once share one answer
                return self.got
            idle, every = ticks()
            spent, self.was, self.at = (idle - self.was[0], every - self.was[1]), (idle, every), time.time()
            m = Memory(ctypes.sizeof(Memory))
            K.GlobalMemoryStatusEx(ctypes.byref(m))
            disk = shutil.disk_usage(Path.home().anchor)
            K.GetTickCount64.restype = ctypes.c_ulonglong
            p = Power()
            battery = p.percent if K.GetSystemPowerStatus(ctypes.byref(p)) and not p.flag & 128 and p.percent <= 100 else None
            self.got = {"cpu": max(0, min(100, round(100 * (1 - spent[0] / spent[1])))) if spent[1] > 0 else 0, "memory": m.load, "memory_gb": round((m.total - m.free) / 2**30, 1), "memory_all": round(m.total / 2**30),
                        "disk": round(100 * disk.used / disk.total), "disk_free": round(disk.free / 2**30), "up": K.GetTickCount64() // 1000, "battery": battery, "plugged": p.plugged == 1}
            return self.got

    def handle(self, method, path, query, body, headers):
        return self.now() if method == "GET" and path == "now" else None
