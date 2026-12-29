"""The browser inside Jarvis: a real Chrome window with its own sign-ins, held exactly over a frame on his page.

These websites refuse to be shown inside another page, so theirs is a true window that follows his. He works in it through Chrome's
own control channel (this PC only), so the user's mouse and ordinary Chrome are never touched. Passwords are typed by the user alone.
"""
import base64
import ctypes
import importlib.util
import io
import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path
from urllib.parse import urlparse

import shows
import window
from hands_drive import Stop

ROOT = Path(__file__).resolve().parent
PROFILE = Path(os.environ.get("JARVIS_BROWSER", ROOT / "browser"))   # his browser's sign-ins; never uploaded
THEATRE = Path(os.environ.get("JARVIS_THEATRE", ROOT / "theatre"))   # the sign-ins of the entertainment services; never uploaded
SITES = {"clonevoice": ("CloneVoice", "https://app.clonevoice.ai/"), "artistly": ("Artistly", "https://app.artistly.ai/"), "videoexpress": ("VideoExpress", "https://app.videoexpress.ai/")}
WIDTH = 1280
U = window.U
U.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
U.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
U.GetWindow.argtypes, U.GetWindow.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
EACH = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
KEYS = {"return": ("Enter", 13), "enter": ("Enter", 13), "kp_enter": ("Enter", 13), "tab": ("Tab", 9), "escape": ("Escape", 27), "esc": ("Escape", 27), "backspace": ("Backspace", 8), "delete": ("Delete", 46),
        "home": ("Home", 36), "end": ("End", 35), "page_up": ("PageUp", 33), "pageup": ("PageUp", 33), "page_down": ("PageDown", 34), "pagedown": ("PageDown", 34),
        "left": ("ArrowLeft", 37), "up": ("ArrowUp", 38), "right": ("ArrowRight", 39), "down": ("ArrowDown", 40), "space": (" ", 32)}
MAKES = re.compile(r"\b(generate|create|render|clone|produce|make|convert|synthesi[sz]e)\b", re.I)      # these spend the credits of the user's account
SECRET = """(() => { let e = document.activeElement; while (e?.shadowRoot?.activeElement) e = e.shadowRoot.activeElement; if (!e) return '';
  if (e.tagName === 'IFRAME') { try { if (e.contentDocument) return ''; } catch {} return 'other'; }
  const a = `${e.type} ${e.autocomplete} ${e.name} ${e.id}`.toLowerCase(); return /password|passwd|one-time|\\botp\\b|\\bcc-|card.?num|cvc|cvv|\\bssn\\b/.test(a) ? 'secret' : ''; })()"""
LABEL = """((x, y) => { let e = document.elementFromPoint(x, y); while (e?.shadowRoot) { const i = e.shadowRoot.elementFromPoint(x, y); if (!i || i === e) break; e = i; } if (!e) return 'plain page';
  if (e.tagName === 'IFRAME') return '';
  const b = e.closest('button,a,input,textarea,select,label,summary,[role],[onclick],[contenteditable=true]'); if (!b && getComputedStyle(e).cursor !== 'pointer') return 'plain page';
  const t = b || e, say = [t.getAttribute('aria-label'), t.innerText, /^(?:button|submit|reset)$/.test(t.type) ? t.value : '', t.placeholder, t.title, t.querySelector?.('img[alt]')?.alt].find(s => s && s.trim());
  const field = /^(?:TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable || t.tagName === 'INPUT' && !/^(?:button|submit|reset|image)$/.test(t.type);
  return field ? 'text field' : (say || '').trim().replace(/\\s+/g, ' ').slice(0, 80) || (t.type === 'submit' ? 'Submit' : ''); })"""


class WebError(Exception):
    """str(e) is the line he says."""


def _cdp():
    spec = importlib.util.spec_from_file_location("cdp", ROOT / "tests" / "cdp.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def address(text):
    """A web address the user typed, or '' when it is not one. Only ordinary websites: no files, no Chrome pages, nothing on this PC or network."""
    t = str(text or "").strip()
    if not re.match(r"[a-z][a-z0-9+.-]*:", t, re.I) or re.match(r"[\w.-]+\.[a-z]{2,}:\d", t, re.I):
        t = "https://" + t
    u = urlparse(t)
    host = (u.hostname or "").lower()
    return t if u.scheme in ("http", "https") and not u.username and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", host) and not host.endswith((".local", ".localhost", ".internal")) else ""


class Tab:
    """The same functions as hands.py, on the page instead of the screen."""
    __name__, NEEDS = "browser", "open a website in my browser"

    def __init__(self):
        self.port = self.proc = self.pid = None
        self.link, self.target, self.at, self.made = None, None, (0, 0), 0
        self.lock = threading.RLock()

    # ---- the control channel ---------------------------------------------------------------
    def ask(self, path, method="GET"):
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method), timeout=5) as r:
            return json.loads(r.read())

    def alive(self):
        if not self.port:
            try:
                self.port = int((PROFILE / "DevToolsActivePort").read_text().split()[0])
            except (OSError, ValueError, IndexError):
                return False
        try:
            return any(t["type"] == "page" for t in self.ask("/json/list"))
        except (OSError, ValueError):
            self.port = self.link = self.pid = None
            return False

    def launch(self, url):
        exe = window.chrome()
        if not exe:
            raise WebError("I need Google Chrome for my browser, sir.")
        PROFILE.mkdir(exist_ok=True)
        (PROFILE / "DevToolsActivePort").unlink(missing_ok=True)
        self.port = self.link = self.pid = None
        subprocess.Popen([str(exe), f"--app={url}", f"--user-data-dir={PROFILE}", "--remote-debugging-port=0", "--window-size=1000,760", "--no-first-run", "--no-default-browser-check",
                          "--disable-backgrounding-occluded-windows", *EXTRA])
        end = time.time() + 20
        while not self.alive():
            if time.time() > end:
                raise WebError("My browser did not open, sir. Try once more.")
            time.sleep(.1)

    def call(self, method, **params):
        with self.lock:
            for attempt in (0, 1):
                try:
                    pages = [t for t in self.ask("/json/list") if t["type"] == "page"]
                    if not pages:
                        raise WebError("My browser is closed, sir.")
                    t = pages[0]                                     # the page used last, so a sign-in window comes first
                    if not self.link or self.target != t["id"]:
                        self.link, self.target = _Page(t["webSocketDebuggerUrl"]), t["id"]
                    return self.link.call(method, **params)
                except (OSError, ValueError, KeyError) as e:
                    self.link = None
                    if attempt:
                        raise WebError("I have lost touch with my browser, sir.") from e

    def js(self, code):
        r = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        return None if "exceptionDetails" in r else r["result"].get("value")

    def process(self):
        if not self.pid and self.port:
            try:
                info = _Page(self.ask("/json/version")["webSocketDebuggerUrl"]).call("SystemInfo.getProcessInfo")
                self.pid = next(p["id"] for p in info["processInfo"] if p["type"] == "browser")
            except (OSError, ValueError, KeyError, StopIteration, RuntimeError):
                return None
        return self.pid

    def view(self):
        w, h = json.loads(self.js("JSON.stringify([innerWidth, innerHeight])") or "[1280,800]")
        return max(w, 1), max(h, 1)

    # ---- the hands ---------------------------------------------------------------------------
    def shot(self):
        from PIL import Image
        img = Image.open(io.BytesIO(base64.b64decode(self.call("Page.captureScreenshot", format="jpeg", quality=88)["data"]))).convert("RGB")
        return img

    @staticmethod
    def jpeg(img):
        out = io.BytesIO()
        img.save(out, "JPEG", quality=85)
        return out.getvalue()

    def screenshot(self):
        img = self.shot()
        return self.jpeg(img.resize((WIDTH, max(1, round(img.height * WIDTH / img.width)))))

    def size(self):
        w, h = self.view()
        return WIDTH, round(h * WIDTH / w)

    def real(self, x, y):
        w, h = self.view()
        return min(max(float(x) * w / WIDTH, 0), w - 1), min(max(float(y) * w / WIDTH, 0), h - 1)

    def zoom(self, x0, y0, x1, y1):
        img = self.shot()
        s = img.width / WIDTH
        part = img.crop((round(min(x0, x1) * s), round(min(y0, y1) * s), round(max(x0, x1) * s), round(max(y0, y1) * s)))
        k = min(WIDTH / part.width, 800 / part.height)
        return self.jpeg(part.resize((max(1, round(part.width * k)), max(1, round(part.height * k)))))

    def cursor(self):
        return self.at                                               # his own pointer: the user's mouse stays free

    def mouse(self, kind, x, y, **more):
        self.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, **more)

    def move(self, x, y):
        self.at = (x, y)
        self.mouse("mouseMoved", *self.real(x, y))

    def click(self, x=None, y=None, button="left", count=1, mods=""):
        x, y = self.at if x is None else (x, y)
        self.move(x, y)
        p = self.real(x, y)
        for n in range(1, count + 1):
            self.mouse("mousePressed", *p, button=button, clickCount=n)
            self.mouse("mouseReleased", *p, button=button, clickCount=n)

    def drag(self, x0, y0, x1, y1, mods=""):
        self.move(x0, y0)
        self.mouse("mousePressed", *self.real(x0, y0), button="left", clickCount=1)
        for i in range(1, 13):
            self.mouse("mouseMoved", *self.real(x0 + (x1 - x0) * i / 12, y0 + (y1 - y0) * i / 12), button="left", buttons=1)
        self.mouse("mouseReleased", *self.real(x1, y1), button="left", clickCount=1)
        self.at = (x1, y1)

    def scroll(self, direction, amount, x=None, y=None, mods=""):
        x, y = self.at if x is None else (x, y)
        step = max(1, min(int(amount), 50)) * 100
        dx, dy = {"up": (0, -step), "down": (0, step), "left": (-step, 0), "right": (step, 0)}[direction]
        self.mouse("mouseWheel", *self.real(x, y), deltaX=dx, deltaY=dy)

    def private(self):
        kind = self.js(SECRET)
        if kind:
            raise Stop("This field wants a password or a card, sir. Fill it in yourself, then ask me again." if kind == "secret" else "I cannot see into this field, sir, so I will not type in it. It is yours.")

    def type_text(self, text):
        self.private()
        self.call("Input.insertText", text=text)

    def key(self, combo, repeat=1):
        *mods, last = [k.strip().lower() for k in str(combo).split("+")]
        bits = sum({"alt": 1, "ctrl": 2, "control": 2, "meta": 4, "cmd": 4, "super": 4, "shift": 8}.get(m, 0) for m in set(mods))
        name, code = KEYS.get(last) or ((last, ord(last.upper())) if len(last) == 1 else (None, None))
        if not name:
            raise ValueError(f"I do not know the key {last}")
        if len(last) == 1 and not bits & 7:
            self.private()
        text = "\r" if name == "Enter" else name if len(name) == 1 and not bits & 7 else ""
        more = {"commands": [{"a": "selectAll", "c": "copy", "v": "paste", "x": "cut", "z": "undo"}[last]]} if bits == 2 and last in "acvxz" else {}
        for _ in range(max(1, min(int(repeat), 50))):
            self.call("Input.dispatchKeyEvent", type="keyDown" if text else "rawKeyDown", key=name, windowsVirtualKeyCode=code, modifiers=bits, **({"text": text} if text else {}), **more)
            self.call("Input.dispatchKeyEvent", type="keyUp", key=name, windowsVirtualKeyCode=code, modifiers=bits)

    # ---- what the safety rules ask ------------------------------------------------------------
    def label(self, x, y):
        """The words on whatever is at that point, read from the page itself; '' when they cannot be read."""
        px, py = self.real(x, y)
        said = self.js(f"{LABEL}({px}, {py})") or ""
        if MAKES.search(said) and said != "text field":
            if self.made:
                raise Stop("I have already pressed a create button once, sir, and each press may spend your credits. The next one is yours.")
            self.made += 1
        return said

    def begin(self):
        self.made = 0


EXTRA = []                                                           # the tests add --mute-audio and the like


class _Page:
    def __new__(cls, url):
        return _cdp().Page(url)


def tops(pid):
    """Chrome's own top windows of one process, hidden ones too, the front one first."""
    found = []

    @EACH
    def each(h, _):
        p = wintypes.DWORD()
        U.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            b = ctypes.create_unicode_buffer(40)
            U.GetClassNameW(wintypes.HWND(h), b, 40)
            if b.value == "Chrome_WidgetWin_1" and U.GetWindowTextLengthW(wintypes.HWND(h)):
                found.append(h)
        return True
    if pid:
        U.EnumWindows(each, 0)
    return found


class Theatre:
    """An ordinary Chrome window for watching and listening. He places it and can close it; he cannot see, read or press anything in it."""
    KEYS = {"back": 1, "forward": 2, "reload": 3}                    # the same signals the extra keys of a keyboard send

    def __init__(self):
        self.pid, self.show = None, ""

    def process(self):
        if not self.pid:
            try:
                self.pid = int((THEATRE / "jarvis.pid").read_text())  # still open from before he was restarted
            except (OSError, ValueError):
                pass
        return self.pid

    def alive(self):
        return bool(tops(self.process()))

    def launch(self, url):
        """Opens the address in a window of its own and returns that window; older ones close."""
        exe = window.chrome()
        if not exe:
            raise WebError("I need Google Chrome for that, sir.")
        THEATRE.mkdir(exist_ok=True)
        old = tops(self.process())
        p = subprocess.Popen([str(exe), f"--app={url}", f"--user-data-dir={THEATRE}", "--window-size=1000,760", "--no-first-run", "--no-default-browser-check", *EXTRA])
        if not old:
            self.pid = p.pid
            (THEATRE / "jarvis.pid").write_text(str(p.pid))
        end = time.time() + 20
        while not (new := [h for h in tops(self.pid) if h not in old]):
            if time.time() > end:
                raise WebError("The window did not open, sir. Try once more.")
            time.sleep(.1)
        for h in old:
            U.PostMessageW(wintypes.HWND(h), 0x10, 0, 0)
        return new[0]

    def title(self, main):
        b = ctypes.create_unicode_buffer(200)
        U.GetWindowTextW(wintypes.HWND(main), b, 200)
        return b.value

    def press(self, main, what):
        U.PostMessageW(wintypes.HWND(main), 0x319, main, self.KEYS[what] << 16)

    def shut(self):
        for h in tops(self.process()):
            U.PostMessageW(wintypes.HWND(h), 0x10, 0, 0)
        self.pid, self.show = None, ""


class Browser:
    """Keeps the window over its frame, and answers the page."""

    def __init__(self):
        self.tab, self.slot, self.shown, self.main = Tab(), None, False, None
        self.theatre = Theatre()
        self.now = self.tab                                          # one of the two is on the screen at a time
        self.lifted, self.lock = set(), threading.Lock()
        self.seen = 0
        threading.Thread(target=self.follow, daemon=True).start()

    def windows(self):
        return [h for h in tops(self.now.process()) if h == self.main or U.IsWindowVisible(h)]

    def under(self, home):
        """Is he, wrongly, in front of the website?"""
        h, n = self.main, 0
        while n < 400 and (h := U.GetWindow(h, 3)):                  # 3: the window in front of this one
            if h == home:
                return True
            n += 1
        return False

    def dock(self):
        """Put the window exactly over the frame, or out of sight. True while it is docked."""
        with self.lock:
            home, mine = window.find(), self.windows()
            if not mine:
                self.main = None
                self.lifted.clear()
                return False
            window.sharp()
            if self.main not in mine:
                self.main = mine[-1]
                if home:
                    U.SetWindowLongPtrW(self.main, -8, home)         # owned by him: above him, and hidden along with him
            for h in mine:                                           # a sign-in window that a website opens must not hide behind him
                if h != self.main and h not in self.lifted:
                    U.SetWindowPos(h, window.TOP, 0, 0, 0, 0, 0x0013)
                    self.lifted.add(h)
            if not home or not self.slot:
                return False
            if U.IsIconic(home) or not self.shown or time.time() - self.seen > 6:
                if U.IsWindowVisible(self.main):
                    U.ShowWindow(self.main, 0)
                return True
            if not U.IsWindowVisible(self.main):
                U.ShowWindow(self.main, 8)
            hx, hy, hw, hh = window.bounds(home)
            x, y, w, h = self.slot
            w, h = min(w, hw - x), min(h, hh - y)
            if w > 80 and h > 80:
                side, top = window.edge()
                now = (hx + x - side, hy + y - top, w + 2 * side, h + top + side)
                r = wintypes.RECT()
                U.GetWindowRect(self.main, ctypes.byref(r))
                if (r.left, r.top, r.right - r.left, r.bottom - r.top) != now or not window.trimmed(self.main, True) or self.under(home):
                    window.bare(self.main)
                    U.SetWindowPos(self.main, window.TOP, *now, window.QUIET)
                    U.SetWindowPos(self.main, None, 0, 0, 0, 0, 0x0013)      # to the front of the floating ones, without taking the keyboard
                    U.SetWindowRgn(self.main, window.G.CreateRoundRectRgn(side, top, side + w + 1, top + h + 1, 0, 0), True)
            return True

    def follow(self):
        while True:
            docked = False
            if self.slot:
                try:
                    docked = self.dock()
                except Exception as e:
                    print("Browser:", type(e).__name__, e)
            time.sleep(.03 if docked and window._moving.locked() else .15 if docked else .5)

    def watch(self, show, words):
        url, fits = shows.where(show, words)
        if self.now is self.tab:
            self.shut(keep=True)
        with self.lock:
            self.now, self.theatre.show = self.theatre, show
            main = self.theatre.launch(url)
            home = window.find()
            if home:
                U.SetWindowLongPtrW(main, -8, home)
            self.main = main
        return fits

    def go(self, url):
        if self.now is self.theatre:
            self.shut(keep=True)
        self.now = self.tab
        if self.tab.alive():
            self.tab.call("Page.navigate", url=url)
        else:
            self.main = None
            self.tab.launch(url)

    def shut(self, keep=False):
        if not keep:                                                 # the frame stays when another window takes the place
            self.slot, self.shown = None, False
        if self.now is self.theatre:
            self.theatre.shut()
            self.main, self.now = None, self.tab
            return
        if self.tab.alive():
            try:
                _Page(self.tab.ask("/json/version")["webSocketDebuggerUrl"]).call("Browser.close")
            except (OSError, ValueError, KeyError):
                pass
        self.tab.port = self.tab.link = self.tab.pid = self.main = None

    def handle(self, method, path, query, body, headers):
        try:
            if method == "GET" and path == "shows":
                return shows.listing()
            if method == "GET" and path == "state" and self.now is self.theatre:
                up = self.theatre.alive()
                return {"open": up, "title": self.theatre.title(self.main)[:120] if up and self.main else "", "host": shows.SHOWS.get(self.theatre.show, ("",))[0], "show": self.theatre.show}
            if method == "GET" and path == "state":
                if not self.tab.alive():
                    return {"open": False, "sites": [{"id": k, "name": n} for k, (n, _) in SITES.items()]}
                page = next(t for t in self.tab.ask("/json/list") if t["type"] == "page")
                return {"open": True, "title": page.get("title", "")[:120], "host": urlparse(page.get("url", "")).hostname or "", "sites": [{"id": k, "name": n} for k, (n, _) in SITES.items()]}
            if method != "POST":
                return None
            if path == "open":
                name, url = SITES.get(str(body.get("site") or ""), ("", ""))
                url = url or address(body.get("url"))
                show = str(body.get("show") or "") or shows.named(urlparse(url).hostname if url else "")
                if show in shows.SHOWS:
                    name = shows.SHOWS[show][0]
                    fits = self.watch(show, body.get("words"))
                    return {"ok": True, "show": show, "name": name, "search": bool(shows.SHOWS[show][3]), "say": f"{name}, sir." if fits else f"{name}, sir. I cannot search there, so please look for it yourself."}
                if not url:
                    return {"ok": False, "say": "That is not a website address, sir."}
                self.go(url)
                return {"ok": True, "say": f"{name or urlparse(url).hostname}, sir."}
            if path == "slot":
                try:
                    self.slot = tuple(max(0, min(20000, round(float(v)))) for v in body["rect"])[:4]
                except (KeyError, TypeError, ValueError):
                    return {"ok": False}
                if len(self.slot) != 4:
                    self.slot = None
                self.shown, self.seen = bool(body.get("show")), time.time()
                return {"ok": True, "open": self.now.alive()}
            if path in ("back", "forward", "reload") and self.now is self.theatre:
                if self.main:
                    self.theatre.press(self.main, path)
                return {"ok": True}
            if path in ("back", "forward", "reload"):
                self.tab.js({"back": "history.back()", "forward": "history.forward()", "reload": "location.reload()"}[path])
                return {"ok": True}
            if path == "close":
                self.shut()
                return {"ok": True}
        except (WebError, StopIteration, OSError, RuntimeError) as e:
            return {"ok": False, "say": str(e) if isinstance(e, WebError) else "My browser did not answer, sir. Try once more."}
        return None
