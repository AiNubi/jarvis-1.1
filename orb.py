"""The voice hologram as light on the desktop: a window with no background at all, drawn from the pictures his page sends."""
import base64
import ctypes
import io
import threading
import time
from ctypes import wintypes

import window

U, G, K = window.U, window.G, ctypes.WinDLL("kernel32")
LRESULT = ctypes.c_ssize_t
PROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
U.DefWindowProcW.argtypes, U.DefWindowProcW.restype = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], LRESULT
U.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD] + [ctypes.c_int] * 4 + [wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
U.CreateWindowExW.restype = wintypes.HWND
U.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
K.GetModuleHandleW.argtypes, K.GetModuleHandleW.restype = [wintypes.LPCWSTR], wintypes.HMODULE
G.CreateCompatibleDC.argtypes, G.CreateCompatibleDC.restype = [wintypes.HDC], wintypes.HDC
G.SelectObject.argtypes, G.SelectObject.restype = [wintypes.HDC, wintypes.HGDIOBJ], wintypes.HGDIOBJ
G.DeleteObject.argtypes = [wintypes.HGDIOBJ]


class _Class(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("proc", PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("icon", wintypes.HICON),
                ("cursor", wintypes.HANDLE), ("brush", wintypes.HBRUSH), ("menu", wintypes.LPCWSTR), ("name", wintypes.LPCWSTR)]


class _Header(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("w", wintypes.LONG), ("h", wintypes.LONG), ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("compression", wintypes.DWORD),
                ("image", wintypes.DWORD), ("x", wintypes.LONG), ("y", wintypes.LONG), ("used", wintypes.DWORD), ("important", wintypes.DWORD), ("colours", wintypes.DWORD)]


class _Blend(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]


G.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(_Header), wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
G.CreateDIBSection.restype = wintypes.HBITMAP
U.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT),
                                  wintypes.DWORD, ctypes.POINTER(_Blend), wintypes.DWORD]


class Orb:
    TITLE, CURSOR = "Jarvis hologram", 32646

    def __init__(self):
        self.handle, self.spot, self.at, self.dc, self.bitmap, self.bits, self.size, self.owner, self.wide = None, None, 0, None, None, None, 0, None, True
        self.count = 0
        self.lock, self.ready = threading.Lock(), threading.Event()

    def start(self):
        threading.Thread(target=self.life, daemon=True).start()
        self.ready.wait(5)

    def life(self):
        window.sharp()

        def proc(h, message, a, b):
            if message == 0x0201:
                self.press()
                return 0
            if message == 0x0021:                                    # and never takes the keyboard
                return 3
            if message == 0x0113:
                self.follow()
                return 0
            return U.DefWindowProcW(h, message, a, b)
        self.proc = PROC(proc)
        U.LoadCursorW.argtypes, U.LoadCursorW.restype = [wintypes.HINSTANCE, ctypes.c_void_p], wintypes.HANDLE
        kind = _Class(proc=self.proc, instance=K.GetModuleHandleW(None), cursor=U.LoadCursorW(None, self.CURSOR), name=f"JarvisOrb{id(self)}")
        U.RegisterClassW(ctypes.byref(kind))
        self.handle = U.CreateWindowExW(0x00080000 | 0x80 | 0x08000000 | 8, kind.name, self.TITLE, 0x80000000, 0, 0, 1, 1, None, None, kind.instance, None)
        U.SetTimer(wintypes.HWND(self.handle), 1, 15, None)
        self.ready.set()
        m = wintypes.MSG()
        while U.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            U.DispatchMessageW(ctypes.byref(m))

    def press(self):
        """Held by the light itself, he can be carried about."""
        threading.Thread(target=window.carry, daemon=True).start()

    def follow(self):
        """Stay in place over him; vanish with him, or when his page stops sending."""
        home = window.find()
        there = bool(home and self.spot and not U.IsIconic(home) and time.time() - self.at < 1.5)
        if not there:
            if U.IsWindowVisible(self.handle):
                U.ShowWindow(self.handle, 0)
            return
        if self.owner != home:
            U.SetWindowLongPtrW(self.handle, -8, home)               # above him, never above a website or a page of his
            self.owner = home
        style = U.GetWindowLongW(self.handle, -20)                   # spread over the screen, his light must not catch clicks meant for what is behind it
        want = style | 0x20 if self.wide else style & ~0x20
        if want != style:
            U.SetWindowLongW(self.handle, -20, want)
        x, y, _, _ = window.bounds(home)
        r = wintypes.RECT()
        U.GetWindowRect(self.handle, ctypes.byref(r))
        now = x + self.spot[0], y + self.spot[1]
        if (r.left, r.top) != now or not U.IsWindowVisible(self.handle):
            U.SetWindowPos(self.handle, window.TOP, *now, 0, 0, 0x0001 | 0x0010 | 0x0040)

    def draw(self, x, y, picture):
        """Light on black in, light on nothing out: the brighter a point, the more solid it is."""
        from PIL import Image, ImageChops
        img = Image.open(io.BytesIO(base64.b64decode(picture)))
        if img.width != img.height or not 16 <= img.width <= 1200:
            raise ValueError("not a hologram")
        red, green, blue = img.convert("RGB").split()
        solid = ImageChops.lighter(ImageChops.lighter(red, green), blue).point([0 if v < 7 else v for v in range(256)])      # the picture format leaves faint noise in the dark
        black = Image.new("L", img.size)
        seen = solid.point([0] + [255] * 255)
        data = Image.merge("RGBA", [Image.composite(c, black, seen) for c in (blue, green, red)] + [solid]).tobytes()
        if not self.count % 20:
            self.wide = window.stretched()
        self.paint(x, y, img.width, data)

    def paint(self, x, y, size, data):
        with self.lock:
            if not self.handle:
                self.start()
            if self.size != size:
                self.dc = self.dc or G.CreateCompatibleDC(None)
                head, bits = _Header(size=40, w=size, h=-size, planes=1, bits=32), ctypes.c_void_p()
                new = G.CreateDIBSection(self.dc, ctypes.byref(head), 0, ctypes.byref(bits), None, 0)
                G.SelectObject(self.dc, new)
                if self.bitmap:
                    G.DeleteObject(self.bitmap)
                self.bitmap, self.bits, self.size = new, bits, size
            ctypes.memmove(self.bits, data, len(data))
            self.spot, self.at = (x, y), time.time()
            self.count += 1
            U.UpdateLayeredWindow(self.handle, None, None, ctypes.byref(wintypes.SIZE(self.size, self.size)), self.dc, ctypes.byref(wintypes.POINT()), 0, ctypes.byref(_Blend(0, 0, 255, 1)), 2)

    def hide(self):
        self.spot = None
