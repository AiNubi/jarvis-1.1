"""Jarvis's own window: a solid panel without a frame that floats on the desktop, or fills it. Chrome's engine, apart from the user's own Chrome.

He is an ordinary Chrome app window whose title bar and edges are cut away, so Chrome always knows his true size.
"""
import ctypes
import json
import os
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILE, TITLE = Path(os.environ.get("JARVIS_WINDOW", ROOT / "window")), "Jarvis"                           # his window's own settings; never uploaded
PAGE = os.environ.get("JARVIS_PAGE", "http://127.0.0.1:4700/?app=1")
U = ctypes.WinDLL("user32", use_last_error=True)
U.FindWindowExW.restype = wintypes.HWND
U.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
for _f in ("ShowWindow", "SetForegroundWindow", "IsIconic", "IsWindowVisible"):
    getattr(U, _f).argtypes = [wintypes.HWND] + ([ctypes.c_int] if _f == "ShowWindow" else [])
U.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
MINIMISE, RESTORE, WM_CLOSE = 6, 9, 0x10
U.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
U.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
U.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
G = ctypes.WinDLL("gdi32")
D = ctypes.WinDLL("dwmapi")
D.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
G.CreateRoundRectRgn.restype = wintypes.HRGN
G.CombineRgn.argtypes = [wintypes.HRGN, wintypes.HRGN, wintypes.HRGN, ctypes.c_int]
G.DeleteObject.argtypes = [wintypes.HGDIOBJ]
U.GetWindowRgnBox.argtypes = U.GetWindowRect.argtypes
U.IsZoomed.argtypes = [wintypes.HWND]
U.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
U.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
TOP, QUIET = wintypes.HWND(-1), 0x0010 | 0x0400      # no activation; 0x0400: he may be a little larger than the screen, so that his edges fall outside it
SMALL = 640, 520
FRAME = 0x00C40000                                                   # title bar and sizing border: with them Windows paints a strip that cutting does not remove
_moving, _memory = threading.Lock(), threading.RLock()


def sharp():
    """Real pixels for this thread, whatever the display scaling."""
    try:
        U.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        U.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:
        pass


def screen():
    sharp()
    return U.GetSystemMetrics(0), U.GetSystemMetrics(1)


def _patient(do):
    """The round button's own program uses the same file: when it is busy for a moment, try again."""
    for left in range(40, -1, -1):
        try:
            return do()
        except PermissionError:
            if not left:
                raise
            time.sleep(.01)


def memory(**new):
    p = PROFILE / "place.json"
    with _memory:
        try:
            old = json.loads(_patient(lambda: p.read_text(encoding="utf-8")))
        except (FileNotFoundError, ValueError):
            old = {}
        if new:
            PROFILE.mkdir(exist_ok=True)
            part = p.with_suffix(f".{os.getpid()}.tmp")
            part.write_text(json.dumps({**old, **new}), encoding="utf-8")
            _patient(lambda: os.replace(part, p))
    return {**old, **new}


def stretched():
    """Spread over the whole screen, which he is until the user makes him small."""
    return bool(memory().get("full", True))


def room():
    """The screen without the taskbar; at night all of it, so that nothing shines."""
    sharp()
    if memory().get("night"):
        return (0, 0, *screen())
    a = wintypes.RECT()
    return (a.left, a.top, a.right - a.left, a.bottom - a.top) if U.SystemParametersInfoW(48, 0, ctypes.byref(a), 0) else (0, 0, *screen())


def spot():
    """Where he floats: as the user left him, always whole and on the screen."""
    w, h = screen()
    try:
        x, y, cx, cy = (int(n) for n in memory()["float"])
    except (KeyError, TypeError, ValueError):
        cx, cy = min(980, w - 80), min(740, h - 120)
        x, y = w - cx - 130, (h - cy) // 2 - 20
    cx, cy = max(min(SMALL[0], w), min(cx, w)), max(min(SMALL[1], h), min(cy, h))
    return max(0, min(x, w - cx)), max(0, min(y, h - cy)), cx, cy


def edge():
    """What is cut away, in pixels: the sides and the title bar, as the page measured them."""
    try:
        side, top = (int(n) for n in memory()["edge"])
        return (side, top) if 0 <= side <= 60 and 0 <= top <= 200 else (8, 31)
    except (KeyError, TypeError, ValueError):
        return 8, 31


def bare(w):
    """No title bar, no border, and none of the tinted glass that Windows 11 paints behind a window."""
    plain = ctypes.c_int(1)
    D.DwmSetWindowAttribute(w, 38, ctypes.byref(plain), 4)
    none, square = wintypes.DWORD(0xFFFFFFFE), ctypes.c_int(1)
    D.DwmSetWindowAttribute(w, 34, ctypes.byref(none), 4)            # no thin line that Windows 11 draws around windows
    D.DwmSetWindowAttribute(w, 33, ctypes.byref(square), 4)
    style = U.GetWindowLongW(w, -16)
    if style & FRAME:
        U.SetWindowLongW(w, -16, style & ~FRAME)
        U.SetWindowPos(w, None, 0, 0, 0, 0, 0x0037)


def shapes(cx, cy, corner=28):
    """What remains of him while he floats: only the parts his page names. Nothing named: the whole panel."""
    kept = [(max(0, a), max(0, b), min(cx, a + c), min(cy, b + d), r, *at) for a, b, c, d, r, *at in memory().get("shape") or []]
    return [k for k in kept if k[2] - k[0] > 3 and k[3] - k[1] > 3] or [(0, 0, cx, cy, corner)]


def cut(w, cx, cy, full):
    side, top = edge()
    whole = G.CreateRoundRectRgn(0, 0, 0, 0, 0, 0)
    for a, b, c, d, r, *at in shapes(cx, cy, 0 if full else 28):
        if at:                                                       # cut or scooped corners: the outline itself
            spots = [wintypes.POINT(side + x + (x >= c), top + y + (y >= d)) for x, y in zip(at[0][::2], at[0][1::2])]
            part = G.CreatePolygonRgn((wintypes.POINT * len(spots))(*spots), len(spots), 2)
        else:
            part = G.CreateRoundRectRgn(side + a, top + b, side + c + 1, top + d + 1, r, r)
        G.CombineRgn(whole, whole, part, 2)
        G.DeleteObject(part)
    U.SetWindowRgn(w, whole, True)                                   # Windows owns the region now


def put(w, x, y, cx, cy, full=False, again=False):
    bare(w)
    side, top = edge()
    U.SetWindowPos(w, TOP, x - side, y - top, cx + 2 * side, cy + top + side, QUIET)
    if again or not trimmed(w):
        cut(w, cx, cy, full)


def bounds(w):
    r, (side, top) = wintypes.RECT(), edge()
    U.GetWindowRect(w, ctypes.byref(r))
    return r.left + side, r.top + top, r.right - r.left - 2 * side, r.bottom - r.top - top - side


def trimmed(w, whole=False):
    """Chrome sometimes puts its own outline back, and with it the title bar."""
    r, (_, _, cx, cy), (side, top) = wintypes.RECT(), bounds(w), edge()
    return not U.GetWindowLongW(w, -16) & FRAME and U.GetWindowRgnBox(w, ctypes.byref(r)) > 1 and all(abs(a - b) < 4 for a, b in zip((r.left - side, r.top - top, r.right - side, r.bottom - top), _box(cx, cy, whole)))


def _box(cx, cy, whole):
    kept = [(0, 0, cx, cy, 0)] if whole else shapes(cx, cy)
    return min(k[0] for k in kept), min(k[1] for k in kept), max(k[2] for k in kept), max(k[3] for k in kept)


def loose():
    """Maximised by Windows, or his title bar came back."""
    w = find()
    if not w or memory().get("film") or U.IsIconic(w):
        return False
    sharp()
    return bool(U.IsZoomed(w)) or not trimmed(w)


def place(again=False):
    w = find()
    if not w:
        return False
    if memory().get("film"):                                         # a video fills the screen: nothing is cut away until it is over
        sharp()
        U.SetWindowRgn(w, None, True)
        U.SetWindowPos(w, TOP, 0, 0, *screen(), QUIET)
        return True
    if U.IsZoomed(w):
        U.ShowWindow(w, RESTORE)
    full = stretched()
    put(w, *(room() if full else spot()), full, again)
    return True


def carry(size=False):
    """Follow the mouse while its left button is down: move him, or resize him."""
    w = find()
    if not w or stretched() or not _moving.acquire(blocking=False):
        return False
    try:
        sharp()
        a, b = wintypes.POINT(), wintypes.POINT()
        U.GetCursorPos(ctypes.byref(a))
        x, y, cx, cy = now = bounds(w)
        end = time.time() + 60
        while U.GetAsyncKeyState(2 if U.GetSystemMetrics(23) else 1) & 0x8000 and time.time() < end:      # left-handed mice swap the buttons
            U.GetCursorPos(ctypes.byref(b))
            dx, dy = b.x - a.x, b.y - a.y
            new = (x, y, max(SMALL[0], cx + dx), max(SMALL[1], cy + dy)) if size else (x + dx, max(0, y + dy), cx, cy)
            if new != now:
                now = new
                put(w, *now)
            time.sleep(.012)
        memory(float=now)
        put(w, *spot())
    finally:
        _moving.release()
    return True


def chrome():
    return next((p for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if (p := Path(os.environ.get(v, "")) / "Google/Chrome/Application/chrome.exe").exists()), None)


def find():
    """His own window only: a tab in ordinary Chrome is called "Jarvis - Google Chrome"."""
    w = None
    while w := U.FindWindowExW(None, w, "Chrome_WidgetWin_1", TITLE):
        if U.IsWindowVisible(w):
            return w
    return None


def show():
    w = find()
    if w:
        if U.IsIconic(w):
            U.ShowWindow(w, RESTORE)
        place()
        U.SetForegroundWindow(w)
    return bool(w)


def switch():
    """The round button that brings him back, and keeps him floating; a second copy leaves by itself."""
    python = Path(sys.executable).with_name("pythonw.exe")
    subprocess.Popen([str(python if python.exists() else sys.executable), str(ROOT / "switch.pyw")], cwd=ROOT)


def hide():
    w = find()
    if w:
        switch()                                                     # never hidden without a way back
    return bool(w and (U.ShowWindow(w, MINIMISE) or True))


def close():
    w = find()
    return bool(w and U.PostMessageW(w, WM_CLOSE, 0, 0))


def allow_microphone():
    """Let his own page use the microphone. Without an address bar Chrome's question is easily missed, and then he hears nothing.

    Only the microphone, only his own address, and only in his own window's settings: never the camera, a website or the user's Chrome.
    """
    if (PROFILE / "lockfile").exists():                              # his Chrome is running and would write over this
        return False
    file, site = PROFILE / "Default/Preferences", "/".join(PAGE.split("/")[:3]) + ",*"
    try:
        saved = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
        rules = saved.setdefault("profile", {}).setdefault("content_settings", {}).setdefault("exceptions", {})
        if (rules.get("media_stream_mic") or {}).get(site, {}).get("setting") == 1:
            return True
        rules["media_stream_mic"] = {**(rules.get("media_stream_mic") or {}), site: {"last_modified": str(int((time.time() + 11644473600) * 1e6)), "setting": 1}}
        file.parent.mkdir(parents=True, exist_ok=True)
        new = file.with_name("Preferences.jarvis")
        new.write_text(json.dumps(saved), encoding="utf-8")
        os.replace(new, file)
        return True
    except (OSError, ValueError, TypeError, AttributeError):         # settings he cannot read stay as they are; Chrome then asks
        return False


def start():
    """Bring him to the front, or open him. False when Chrome is missing."""
    if show():
        return True
    exe = chrome()
    if not exe:
        return False
    allow_microphone()
    memory(film=False)
    import gentle
    x, y, cx, cy = spot()
    side, top = edge()
    subprocess.Popen([str(exe), f"--app={PAGE}", f"--user-data-dir={PROFILE}", f"--window-position={x - side},{y - top}", f"--window-size={cx + 2 * side},{cy + top + side}", "--no-first-run", "--no-default-browser-check",
                      "--auto-select-desktop-capture-source=Entire screen",        # Record screen starts at once; only his own page is ever in this window
                      "--autoplay-policy=no-user-gesture-required", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows", *gentle.flags()])
    end = time.time() + 25
    while not find() and time.time() < end:
        time.sleep(.1)
    for pause in (0, .3, .7, 1.5):                                   # Chrome moves itself about while it opens
        time.sleep(pause)
        place()
    switch()
    return True


class Window:
    def __init__(self):
        import orb
        self.seen, self.orb = 0, orb.Orb()

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "state":
            return {"open": time.time() - self.seen < 15, "full": stretched(), "night": bool(memory().get("night"))}
        if method != "POST":
            return None
        if path == "here":
            self.seen = time.time()
            try:
                got = [round(float(body["side"])), round(float(body["top"]))]
            except (KeyError, TypeError, ValueError):
                return {"ok": True}
            if 0 <= got[0] <= 60 and 0 <= got[1] <= 200 and list(edge()) != got and not memory().get("film") and find():
                memory(edge=got)
                place()
            return {"ok": True}
        if path == "shape":
            try:
                whole = lambda v: max(0, min(20000, round(float(v))))
                got = [[whole(v) for v in one[:5]] + ([[whole(v) for v in one[5][:80]]] if len(one) > 5 else []) for one in body["shapes"][:80]]
            except (KeyError, TypeError, ValueError):
                return {"ok": False}
            if any(len(one) < 5 or len(one) > 5 and (len(one[5]) < 6 or len(one[5]) % 2) for one in got):
                return {"ok": False}
            if got != memory().get("shape"):
                memory(shape=got)
                place(True)
            return {"ok": True}
        if path == "orb":
            if not body.get("picture"):
                self.orb.hide()
                return {"ok": True}
            try:
                self.orb.draw(round(float(body["x"])), round(float(body["y"])), str(body["picture"])[:2_000_000])
            except (KeyError, TypeError, ValueError, OSError):
                return {"ok": False}
            return {"ok": True}
        if path == "skin":                                           # the colours of his interface, for the round button and the recording bar
            got = {k: str(body.get(k, "")).strip().lower() for k in ("main", "second", "hot", "back", "ink")}
            memory(skin=got if all(re.fullmatch("#[0-9a-f]{6}", v) for v in got.values()) else {})
            return {"ok": True}
        if path == "film":
            on = bool(body.get("on"))
            if on == bool(memory().get("film")):
                return {"ok": True}
            memory(film=on)
            return {"ok": place(True)}
        if path in ("move", "size"):
            return {"ok": carry(path == "size")}
        if path == "night":
            night = not memory().get("night")
            memory(night=night)
            return {"ok": place(True), "night": night}
        if path == "full":
            full = not stretched()
            memory(full=full)
            return {"ok": place(), "full": full}
        if path in ("hide", "show", "close"):
            if path == "close":
                self.seen = 0
            return {"ok": {"hide": hide, "show": show, "close": close}[path]()}
        return None
