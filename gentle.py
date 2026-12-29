"""Gentle mode: Jarvis draws himself without working the graphics card hard.

On unless the user turns it off (settings.json, "gentle"). His window is drawn by the PC's built-in graphics where there are any, at most thirty pictures a second,
the hologram is never finer than the screen, and simulations are drawn a little coarser on very large screens. Before a film, a song or a sound effect he waits while the PC is busy (busy.py). His brain and the films themselves are not changed by it.
"""
import json
from pathlib import Path

import prefs

ROOT = Path(__file__).resolve().parent
FLAGS = ["--force_low_power_gpu"]                                    # Chrome: the graphics that use less power, when a PC has two


def on(home=ROOT):
    return prefs.Prefs(Path(home)).get("gentle", True) is not False


def flags(home=ROOT):
    return FLAGS if on(home) else []


class Gentle:
    def __init__(self, home=ROOT):
        self.home = Path(home)

    def handle(self, method, path, query, body, headers):
        if method in ("GET", "HEAD") and path == "now.js":
            return 200, "text/javascript; charset=utf-8", f"window.Gentle = {json.dumps(on(self.home))};\n".encode()
        if method == "POST" and path == "choose":
            want = body.get("on")
            if not isinstance(want, bool):
                return {"ok": False, "say": "Say gentle mode on, or gentle mode off."}
            changed = want != on(self.home)
            prefs.Prefs(self.home).put(gentle=want)
            say = "Gentle mode is on, sir. I go easy on your graphics card." if want else "Gentle mode is off, sir. I draw as finely as I can."
            return {"ok": True, "on": want, "say": say + (" Close my window and open it again to finish the change." if changed else "")}
        return None
