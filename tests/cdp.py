"""A tiny headless Chrome driver over the DevTools protocol. Standard library only.

It starts its OWN Chrome with a throwaway profile; your browser, tabs and mouse are never touched.
"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request

PLACES = [os.path.join(os.environ.get(v, ""), "Google", "Chrome", "Application", "chrome.exe") for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")] + \
    ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("google-chrome") or "", shutil.which("chromium") or ""]


class Chrome:
    def __init__(self, width=1280, height=800):
        exe = next((p for p in PLACES if p and os.path.isabs(p) and os.path.exists(p)), None)
        if not exe:
            raise RuntimeError("Google Chrome was not found")
        self.profile = tempfile.mkdtemp(prefix="jarvis-test-")
        self.proc = subprocess.Popen(
            [exe, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.profile}", f"--window-size={width},{height}",
             "--no-first-run", "--no-default-browser-check", "--mute-audio", "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.size = (width, height)
        port_file, end = os.path.join(self.profile, "DevToolsActivePort"), time.time() + 20
        while True:
            try:
                with open(port_file) as f:
                    self.port = int(f.readline())
                break
            except (OSError, ValueError):
                if time.time() > end:
                    self.close()
                    raise RuntimeError("Chrome did not start")
                time.sleep(.05)

    def page(self, url="about:blank", before=""):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/json/new?about:blank", method="PUT")
        info = json.load(urllib.request.urlopen(req, timeout=10))
        p = Page(info["webSocketDebuggerUrl"])
        p.call("Page.enable"), p.call("Runtime.enable"), p.call("Log.enable")
        p.call("Emulation.setDeviceMetricsOverride", width=self.size[0], height=self.size[1], deviceScaleFactor=1, mobile=False)
        p.call("Emulation.setFocusEmulationEnabled", enabled=True)
        if before:
            p.call("Page.addScriptToEvaluateOnNewDocument", source=before)
        if url != "about:blank":
            p.call("Page.navigate", url=url)
        return p

    def close(self):
        if self.proc.poll() is None:
            if sys.platform == "win32":                              # Chrome is a family of processes; end this one's own
                subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True)
            else:
                self.proc.terminate()
            self.proc.wait(10)
        for _ in range(20):
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile):
                break
            time.sleep(.1)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class Page:
    def __init__(self, ws):
        host, path = ws[5:].split("/", 1)
        h, p = host.split(":")
        self.s = socket.create_connection((h, int(p)), 10)
        self.s.settimeout(60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(f"GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            self.buf += self.s.recv(4096)
        self.buf = self.buf.split(b"\r\n\r\n", 1)[1]
        self.n, self.errors, self.frames = 0, [], {}

    def _take(self, n):
        while len(self.buf) < n:
            more = self.s.recv(1 << 16)
            if not more:
                raise ConnectionError("the page closed")
            self.buf += more
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _read(self):
        data = b""
        while True:
            a, b = self._take(2)
            size = b & 127
            if size == 126:
                size = struct.unpack(">H", self._take(2))[0]
            elif size == 127:
                size = struct.unpack(">Q", self._take(8))[0]
            part = self._take(size)
            if a & 15 in (0, 1, 2):
                data += part
            if a & 128 and a & 15 in (0, 1, 2):
                return json.loads(data)

    def _write(self, text):
        raw, mask = text.encode(), os.urandom(4)
        size = len(raw)
        head = bytes([129]) + (bytes([128 | size]) if size < 126 else bytes([254]) + struct.pack(">H", size) if size < 65536 else bytes([255]) + struct.pack(">Q", size))
        key = int.from_bytes((mask * (size // 4 + 1))[:size], "big")
        self.s.sendall(head + mask + (int.from_bytes(raw, "big") ^ key).to_bytes(size, "big"))

    def call(self, method, **params):
        self.n += 1
        me = self.n
        self._write(json.dumps({"id": me, "method": method, "params": params}))
        while True:
            m = self._read()
            if m.get("id") == me:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error'].get('message')}")
                return m["result"]
            if m.get("method") == "Runtime.exceptionThrown":
                d = m["params"]["exceptionDetails"]
                self.errors.append((d.get("exception") or {}).get("description") or d.get("text"))
            elif m.get("method") == "Log.entryAdded" and m["params"]["entry"]["level"] == "error":
                self.errors.append(m["params"]["entry"]["text"] + " " + m["params"]["entry"].get("url", ""))

    def js(self, code):
        """Evaluate an expression (await allowed) and return its value."""
        r = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True, userGesture=False, replMode=True)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError((d.get("exception") or {}).get("description") or d.get("text"))
        return r["result"].get("value")

    def until(self, code, seconds=20, what=None):
        end = time.time() + seconds
        while True:
            try:
                v = self.js(code)
            except RuntimeError as e:
                v, last = None, e
            if v:
                return v
            if time.time() > end:
                raise AssertionError(f"timed out waiting for {what or code}; page errors: {self.errors[-3:]}")
            time.sleep(.05)

    def mouse(self, kind, x, y, button="left", buttons=0, count=1, modifiers=0):
        self.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button=button, buttons=buttons, clickCount=count, modifiers=modifiers)

    def click(self, x, y, button="left", count=1):
        bits = {"left": 1, "right": 2, "middle": 4}[button]
        self.mouse("mouseMoved", x, y, "none")
        for i in range(1, count + 1):
            self.mouse("mousePressed", x, y, button, bits, i)
            self.mouse("mouseReleased", x, y, button, 0, i)

    def double(self, x, y, button="left"):
        """Two quick clicks sent in one burst, as a hand would, however busy the page is."""
        bits = {"left": 1, "right": 2}[button]
        for kind, held in (("mousePressed", bits), ("mouseReleased", 0)) * 2:
            self.n += 1
            self._write(json.dumps({"id": self.n, "method": "Input.dispatchMouseEvent", "params": {
                "type": kind, "x": x, "y": y, "button": button, "buttons": held, "clickCount": 1}}))
        self.js("0")

    def drag(self, x0, y0, x1, y1, button="left", steps=8):
        bits = {"left": 1, "right": 2}[button]
        self.mouse("mouseMoved", x0, y0, "none")
        self.mouse("mousePressed", x0, y0, button, bits)
        for i in range(1, steps + 1):
            self.mouse("mouseMoved", x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps, button, bits)
        self.mouse("mouseReleased", x1, y1, button, 0)

    def shot(self, path=None, quality=80, clip=None):
        extra = {"clip": {**clip, "scale": clip.get("scale", 1)}} if clip else {}
        data = base64.b64decode(self.call("Page.captureScreenshot", format="jpeg", quality=quality, **extra)["data"])
        if path:
            with open(path, "wb") as f:
                f.write(data)
        return data
