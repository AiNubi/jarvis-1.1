"""The hands: see the screen, move the mouse, press the keys. Main display only.

Every coordinate that comes in or goes out is in the pixels of the 1280-wide picture the
model was sent; the scaling to real screen pixels happens here and nowhere else.
"""
import io
import subprocess
import sys
import time

WIDTH = 1280
MAC = sys.platform == "darwin"
NEEDS = ("switch on your terminal under Screen Recording and Accessibility, in System Settings, Privacy and Security"
         if MAC else "install Pillow with the command python -m pip install pillow, and unlock the screen")

if not MAC:
    import ctypes
    from ctypes import wintypes
    U = ctypes.WinDLL("user32", use_last_error=True)
    try:
        U.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))         # real pixels on a scaled display
    except Exception:
        U.SetProcessDPIAware()

    ULONG_PTR = ctypes.c_size_t

    class _Mouse(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("data", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("extra", ULONG_PTR)]

    class _Key(ctypes.Structure):
        _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ULONG_PTR)]

    class _Union(ctypes.Union):
        _fields_ = [("mi", _Mouse), ("ki", _Key)]

    class _Input(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _Union)]

    def _send(*events):
        arr = (_Input * len(events))(*events)
        if U.SendInput(len(events), arr, ctypes.sizeof(_Input)) != len(events):
            raise OSError("Windows blocked the input; the window in front may be running as administrator")

    def _mouse(flags, dx=0, dy=0, data=0):
        _send(_Input(0, _Union(mi=_Mouse(dx, dy, data & 0xFFFFFFFF, flags, 0, 0))))

    def _vk(code, up=False):
        extended = 1 if code in (0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B) else 0
        _send(_Input(1, _Union(ki=_Key(code, U.MapVirtualKeyW(code, 0), extended | (2 if up else 0), 0, 0))))

    VK = {"return": 13, "enter": 13, "kp_enter": 13, "tab": 9, "escape": 27, "esc": 27, "space": 32, "backspace": 8, "delete": 46,
          "insert": 45, "home": 36, "end": 35, "page_up": 33, "pageup": 33, "prior": 33, "page_down": 34, "pagedown": 34, "next": 34,
          "left": 37, "up": 38, "right": 39, "down": 40, "shift": 16, "ctrl": 17, "control": 17, "alt": 18, "super": 0x5B, "win": 0x5B,
          "cmd": 0x5B, "meta": 0x5B, "caps_lock": 20, "print": 44, "menu": 93, "minus": 0xBD, "plus": 0xBB, "equal": 0xBB,
          "comma": 0xBC, "period": 0xBE, "slash": 0xBF, "semicolon": 0xBA, **{f"f{i}": 111 + i for i in range(1, 13)}}
    BUTTONS = {"left": (2, 4), "right": (8, 16), "middle": (32, 64)}
else:
    MACKEYS = {"return": 36, "enter": 36, "tab": 48, "space": 49, "backspace": 51, "escape": 53, "esc": 53, "delete": 117, "home": 115,
               "end": 119, "page_up": 116, "pageup": 116, "page_down": 121, "pagedown": 121, "left": 123, "right": 124, "down": 125, "up": 126,
               "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12, "w": 13, "e": 14, "r": 15,
               "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "=": 24, "9": 25, "7": 26, "-": 27, "8": 28, "0": 29,
               "]": 30, "o": 31, "u": 32, "[": 33, "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, ";": 41, ",": 43, "/": 44, "n": 45, "m": 46, ".": 47}


def _screen():
    if MAC:
        import Quartz
        b = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
        return b.size.width, b.size.height
    return U.GetSystemMetrics(0), U.GetSystemMetrics(1)


def _real(x, y):
    w, h = _screen()
    s = w / WIDTH
    return min(max(float(x) * s, 0), w - 1), min(max(float(y) * s, 0), h - 1)


def _grab():
    from PIL import Image, ImageGrab
    if MAC:
        return Image.open(io.BytesIO(_mac_shot())).convert("RGB")
    return ImageGrab.grab().convert("RGB")


def _mac_shot(region=None):
    import os
    import tempfile
    fd, path = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    try:
        where = ["-R", ",".join(str(round(v)) for v in region)] if region else []
        subprocess.run(["screencapture", "-x", "-m", "-t", "jpg", *where, path], check=True, timeout=20)
        if not region:
            subprocess.run(["sips", "--resampleWidth", str(WIDTH), path], check=True, timeout=20, capture_output=True)
        else:
            subprocess.run(["sips", "--resampleHeightWidthMax", str(WIDTH), path], check=True, timeout=20, capture_output=True)
        with open(path, "rb") as f:
            return f.read()
    finally:
        os.unlink(path)


def _jpeg(img):
    out = io.BytesIO()
    img.save(out, "JPEG", quality=82)
    return out.getvalue()


# ---- the functions -----------------------------------------------------------------------
def screenshot():
    """The whole main display as a JPEG 1280 wide."""
    if MAC:
        return _mac_shot()
    img = _grab()
    return _jpeg(img.resize((WIDTH, round(img.height * WIDTH / img.width))))


def size():
    """The size of the picture screenshot() returns."""
    w, h = _screen()
    return WIDTH, round(h * WIDTH / w)


def zoom(x0, y0, x1, y1):
    """One region at full resolution, scaled to fit the usual picture."""
    (a, b), (c, d) = _real(min(x0, x1), min(y0, y1)), _real(max(x0, x1), max(y0, y1))
    if c - a < 2 or d - b < 2:
        raise ValueError("that region is empty")
    if MAC:
        return _mac_shot((a, b, c - a, d - b))
    img = _grab().crop((round(a), round(b), round(c), round(d)))
    s = min(WIDTH / img.width, 800 / img.height)
    return _jpeg(img.resize((max(1, round(img.width * s)), max(1, round(img.height * s)))))


def cursor():
    s = _screen()[0] / WIDTH
    if MAC:
        import Quartz
        p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
        return p.x / s, p.y / s
    p = wintypes.POINT()
    U.GetCursorPos(ctypes.byref(p))
    return p.x / s, p.y / s


def _mac_event(kind, x, y, button=0, count=1):
    import Quartz
    e = Quartz.CGEventCreateMouseEvent(None, kind, (x, y), button)
    Quartz.CGEventSetIntegerValueField(e, Quartz.kCGMouseEventClickState, count)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, e)


def _to(rx, ry, dragging=False):
    if MAC:
        _mac_event(6 if dragging else 5, rx, ry)
        return
    w, h = _screen()
    _mouse(0x8001, round(rx * 65535 / (w - 1)), round(ry * 65535 / (h - 1)))


def move(x, y):
    _to(*_real(x, y))
    time.sleep(.03)


def _hold(mods, up=False):
    names = [m.strip().lower() for m in (mods or "").split("+") if m.strip()]
    if MAC:
        return
    for m in (reversed(names) if up else names):
        if m not in ("shift", "ctrl", "control", "alt", "super", "win", "cmd", "meta"):
            raise ValueError(f"{m} is not a modifier key")
        _vk(VK[m], up)


def click(x=None, y=None, button="left", count=1, mods=""):
    if x is not None:
        move(x, y)
    _hold(mods)
    try:
        for n in range(1, count + 1):
            if MAC:
                px, py = _real(*cursor())
                down, up, b = {"left": (1, 2, 0), "right": (3, 4, 1), "middle": (25, 26, 2)}[button]
                _mac_event(down, px, py, b, n)
                _mac_event(up, px, py, b, n)
            else:
                _mouse(BUTTONS[button][0])
                time.sleep(.02)
                _mouse(BUTTONS[button][1])
            time.sleep(.05)
    finally:
        _hold(mods, up=True)


def drag(x0, y0, x1, y1, mods=""):
    """Press, move in small steps, release: a web page misses anything quicker."""
    (ax, ay), (bx, by) = _real(x0, y0), _real(x1, y1)
    _to(ax, ay)
    time.sleep(.06)
    _hold(mods)
    try:
        _mac_event(1, ax, ay) if MAC else _mouse(2)
        try:
            time.sleep(.06)
            steps = 24
            for i in range(1, steps + 1):
                _to(ax + (bx - ax) * i / steps, ay + (by - ay) * i / steps, dragging=True)
                time.sleep(.012)
            time.sleep(.08)
        finally:                                                     # never leave the button held down
            _mac_event(2, bx, by) if MAC else _mouse(4)
    finally:
        _hold(mods, up=True)


def scroll(direction, amount, x=None, y=None, mods=""):
    if x is not None:
        move(x, y)
    amount = max(1, min(int(amount), 50))
    dx, dy = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}[direction]
    if MAC:
        import Quartz
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, Quartz.CGEventCreateScrollWheelEvent(None, 1, 2, dy * amount, -dx * amount))
        return
    _hold(mods)
    try:
        for _ in range(amount):
            _mouse(0x0800 if dy else 0x1000, data=(dy or dx) * 120)
            time.sleep(.01)
    finally:
        _hold(mods, up=True)


def type_text(text):
    if MAC:
        import Quartz
        for ch in text:
            for down in (True, False):
                e = Quartz.CGEventCreateKeyboardEvent(None, 0, down)
                Quartz.CGEventKeyboardSetUnicodeString(e, len(ch), ch)
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, e)
            time.sleep(.008)
        return
    for ch in text.replace("\r\n", "\n"):
        if ch in "\n\t":
            _vk(13 if ch == "\n" else 9)
            _vk(13 if ch == "\n" else 9, True)
        else:
            raw = ch.encode("utf-16-le")
            for i in range(0, len(raw), 2):
                unit = int.from_bytes(raw[i:i + 2], "little")
                _send(_Input(1, _Union(ki=_Key(0, unit, 4, 0, 0))), _Input(1, _Union(ki=_Key(0, unit, 6, 0, 0))))
        time.sleep(.008)


def key(combo, repeat=1):
    names = [n.strip() for n in (combo.split("+") if len(combo) > 1 else [combo]) if n.strip()]
    if MAC:
        import Quartz
        flags = {"cmd": 1 << 20, "super": 1 << 20, "meta": 1 << 20, "shift": 1 << 17, "ctrl": 1 << 18, "control": 1 << 18, "alt": 1 << 19, "option": 1 << 19}
        mask = sum({flags[n.lower()] for n in names if n.lower() in flags})
        main = [n.lower() for n in names if n.lower() not in flags]
        if len(main) != 1 or main[0] not in MACKEYS:
            raise ValueError(f"I do not know the key {combo}")
        for _ in range(max(1, min(int(repeat), 100))):
            for down in (True, False):
                e = Quartz.CGEventCreateKeyboardEvent(None, MACKEYS[main[0]], down)
                Quartz.CGEventSetFlags(e, mask)
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, e)
            time.sleep(.02)
        return
    codes = []
    for n in names:
        if n.lower() in VK:
            codes.append(VK[n.lower()])
        elif len(n) == 1:
            scan = U.VkKeyScanW(ctypes.c_wchar(n if len(names) == 1 else n.lower()))
            if scan == -1:
                raise ValueError(f"I do not know the key {n}")
            if scan >> 8 & 1:
                codes.append(16)
            codes.append(scan & 0xFF)
        else:
            raise ValueError(f"I do not know the key {n}")
    for _ in range(max(1, min(int(repeat), 100))):
        pressed = []
        try:
            for c in codes:
                _vk(c)
                pressed.append(c)
        finally:
            for c in reversed(pressed):
                _vk(c, True)
        time.sleep(.02)
