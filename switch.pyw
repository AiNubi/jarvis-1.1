"""The small round button on the desktop while Jarvis is hidden: one click and he is back. It leaves when his window is closed."""
import ctypes
import json
import os
import sys
import threading
import time
import tkinter as tk
import urllib.request

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageTk

import window

ctypes.windll.kernel32.CreateMutexW(None, False, "JarvisSwitch" + os.environ.get("JARVIS_WINDOW", "").replace("\\", "/"))
if ctypes.GetLastError() == 183:                                     # one is enough
    sys.exit()
try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass
SIZE, GOLD, DARK, CLEAR = 76, "#e8b765", "#0b0f15", "#010203"
root = tk.Tk()
root.title("Jarvis switch")
root.overrideredirect(True)
root.attributes("-topmost", True, "-transparentcolor", CLEAR)
root.geometry(f"{SIZE}x{SIZE}+{root.winfo_screenwidth() - SIZE - 24}+{int(root.winfo_screenheight() * .4)}")
c = tk.Canvas(root, width=SIZE, height=SIZE, bg=CLEAR, highlightthickness=0, cursor="hand2")
c.pack()
c.create_oval(3, 3, SIZE - 3, SIZE - 3, fill=DARK, outline=DARK, width=2, tags="disc")
c.create_arc(8, 8, SIZE - 8, SIZE - 8, start=20, extent=250, style="arc", outline=DARK, width=2, tags="ring")
c.create_text(SIZE // 2, SIZE // 2 - 6, text="J", fill=GOLD, tags="word", font=("Segoe UI", 22, "bold"))
c.create_text(SIZE // 2, SIZE - 19, text="JARVIS", fill=GOLD, tags="word", font=("Segoe UI", 7, "bold"))
grab = {"x": 0, "y": 0, "moved": False}
seen = time.time()


def down(e):
    grab.update(x=e.x, y=e.y, moved=False)


def drag(e):
    if grab["moved"] or abs(e.x - grab["x"]) + abs(e.y - grab["y"]) > 6:
        grab["moved"] = True
        root.geometry(f"+{e.x_root - grab['x']}+{e.y_root - grab['y']}")


def up(e):
    if not grab["moved"]:
        window.show()
        root.withdraw()


# ---- RECORDING ---- a red Stop button that is seen on the screen and never in the recording: Windows leaves this window out of every capture
sign, since, state = tk.Toplevel(root), 0, {}
WIDE, HIGH = 420, 112
CYAN, AMBER, RED, BACK = (18, 223, 240), (255, 176, 40), (255, 74, 28), (5, 9, 14)
worn = {}
ZONES = {"hold": (222, 310), "halt": (314, 402)}                     # where Pause and Stop stand on it
sign.title("Jarvis recording")
sign.overrideredirect(True)
sign.attributes("-topmost", True)
sign.geometry(f"{WIDE}x{HIGH}+{(root.winfo_screenwidth() - WIDE) // 2}+10")
face = tk.Label(sign, bd=0, bg="#050d15")
face.pack()
sign.withdraw()
pic = {"over": "", "saving": False, "drawn": None}


def letters(size, bold=False):
    for name in (("bahnschrift.ttf",) if not bold else ("bahnschrift.ttf", "segoeuib.ttf")) + ("segoeui.ttf",):
        try:
            f = ImageFont.truetype(name, size)
            if name.startswith("bahn"):
                f.set_variation_by_name("Bold" if bold else "SemiBold")
            return f
        except (OSError, ValueError):
            continue
    return ImageFont.load_default(size)


def paint(clock, held, beat):
    """Neon tubes: every line is a colour that glows, with a white-hot line in its middle. Drawn three times as large, then made small, so that it is smooth."""
    what = (clock, held, beat, pic["over"], pic["saving"])
    if what == pic["drawn"]:
        return
    pic["drawn"] = what
    k = 3
    base, gas, core = (Image.new("RGB", (WIDE * k, HIGH * k), c) for c in (BACK, 0, 0))
    d, g, c = (ImageDraw.Draw(i) for i in (base, gas, core))
    white = lambda one: tuple(int(v + (255 - v) * .85) for v in one)

    def tube(shape, at, colour, f=1.0, **more):
        at = [v * k for v in at]
        for one, wide, tint in ((g, 3.4, colour), (c, 1.2, white(colour))):
            tint, w = tuple(int(v * f) for v in tint), round(wide * k)
            grow = w / 2                                             # the line stays centred on its path
            if shape == "line":
                one.line(at, fill=tint, width=w, joint="curve")
                for x, y in (at[:2], at[-2:]):
                    one.ellipse([x - grow, y - grow, x + grow, y + grow], fill=tint)
            else:
                box = [at[0] - grow, at[1] - grow, at[2] + grow, at[3] + grow]
                if shape == "ring":
                    one.ellipse(box, outline=tint, width=w)
                else:
                    one.rounded_rectangle(box, more["r"] * k + grow, outline=tint, width=w)
    main = AMBER if held else CYAN
    tube("box", (6, 6, WIDE - 7, HIGH - 7), main, .55, r=14)
    x, y = 44, HIGH // 2
    tube("ring", (x - 15, y - 15, x + 15, y + 15), RED if not held else AMBER, 1)
    tube("ring", (x - 5, y - 5, x + 5, y + 5), RED if not held else AMBER, 1 if held or beat < 5 else .3)
    d.text((76 * k, (y - 16) * k), "PAUSED" if held else "RECORDING", font=SMALL, fill=main, anchor="lm")
    for one, tint in ((g, tuple(v // 2 for v in main)), (c, (240, 252, 255))):
        one.text((75 * k, (y + 11) * k), clock, font=BIG, fill=tint, anchor="lm")
    for name, colour, text in (("hold", CYAN, "Resume" if held else "Pause"), ("halt", RED, "Saving" if pic["saving"] else "Stop")):
        f = 1.0 if pic["over"] == name else .86
        x0, x1 = ZONES[name]
        x, y, r = (x0 + x1) / 2, 47, 32
        tube("box", (x - r, y - r, x + r, y + r), colour, f, r=8)
        tube("ring", (x - 21, y - 21, x + 21, y + 21), colour, f)
        if name == "halt":
            tube("box", (x - 8, y - 8, x + 8, y + 8), colour, f, r=2)
        elif held:
            tube("line", (x - 6, y - 10, x + 12, y, x - 6, y + 10, x - 6, y - 10, x + 12, y), colour, f)
        else:
            tube("line", (x - 5, y - 9, x - 5, y + 9), colour, f)
            tube("line", (x + 5, y - 9, x + 5, y + 9), colour, f)
        d.text((x * k, 94 * k), text, font=WORDS, fill=white(colour), anchor="mm")
    img = base
    for light in (gas.filter(ImageFilter.GaussianBlur(9 * k)), gas.filter(ImageFilter.GaussianBlur(3 * k)), gas, core):
        img = ImageChops.screen(img, light)
    pic["shown"] = ImageTk.PhotoImage(img.resize((WIDE, HIGH), Image.LANCZOS))
    face.config(image=pic["shown"])


SMALL, WORDS, BIG = letters(36), letters(40, True), letters(84, True)


def zone(e):
    return next((n for n, (a, b) in ZONES.items() if a <= e.x <= b and 14 <= e.y <= HIGH - 14), "")


def unseen():
    U = ctypes.WinDLL("user32")
    U.GetAncestor.argtypes, U.GetAncestor.restype = [ctypes.c_void_p, ctypes.c_uint], ctypes.c_void_p
    U.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    return bool(U.SetWindowDisplayAffinity(U.GetAncestor(sign.winfo_id(), 2), 0x11))


def no_bar():
    """Chrome's own bar, "127.0.0.1 is sharing your screen", would be in the film. Only the one of his own page is put away."""
    U, w, mine = window.U, None, window.PAGE.split("/")[2]
    while w := U.FindWindowExW(None, w, "Chrome_WidgetWin_1", None):
        name = ctypes.create_unicode_buffer(200)
        U.GetWindowTextW(ctypes.c_void_p(w), name, 200)
        if mine in name.value and w != window.find() and U.IsWindowVisible(w):
            U.ShowWindow(w, 0)


def halt(e=None):
    if not pic["saving"]:
        pic["saving"] = True
        tell("halt", {})


def hold(e=None):
    if not pic["saving"]:
        tell("hold", {"on": not state.get("paused")})


def tell(what, body):

    def go():
        try:
            urllib.request.urlopen(urllib.request.Request("/".join(window.PAGE.split("/")[:3]) + "/record/" + what, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=5).read()
        except OSError:
            pass
    threading.Thread(target=go, daemon=True).start()


def press(e):
    name = zone(e)
    grab.update(x=e.x, y=e.y, on=not name)
    if name:
        {"hold": hold, "halt": halt}[name]()


def pull(e):
    if grab.get("on"):
        sign.geometry(f"+{e.x_root - grab['x']}+{e.y_root - grab['y']}")


def over(e):
    pic["over"] = zone(e)
    face.config(cursor="hand2" if pic["over"] else "fleur")


face.bind("<ButtonPress-1>", press)
face.bind("<B1-Motion>", pull)
face.bind("<Motion>", over)
face.bind("<Leave>", lambda e: pic.update(over=""))


def recording():
    """The moment it began, or 0. The note is refreshed every second; an old one is from a recording that was cut off."""
    f = window.PROFILE / "recording.json"
    try:
        if time.time() - f.stat().st_mtime > 12:
            return 0
        got = json.loads(f.read_text(encoding="utf-8"))
        state.clear()
        state.update(got)
        return got["since"]
    except FileNotFoundError:
        return 0
    except (OSError, ValueError, KeyError):
        return since                                                 # being written at this moment


def watch():
    global since
    now = recording()
    if now and now != since:
        pic.update(saving=False, drawn=None)
        unseen()
        sign.deiconify()
        unseen()
        sign.attributes("-topmost", True)
    if not now and since:
        sign.withdraw()
    since = now
    if now:
        no_bar()
        held = state.get("paused")
        s = int(max(0, state["ran"] + (0 if held else time.time() - state["now"])))
        paint(f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60:02}:{s % 60:02}", bool(held), 0 if held else int(time.time() * 5) % 8)
    root.after(200, watch)


def dress():
    """The colours of the interface he wears; the ones he was born with when it names none."""
    global CYAN, AMBER, RED, BACK
    got = window.memory().get("skin") or {}
    if got == worn:
        return
    worn.clear()
    worn.update(got)
    rgb = lambda name, usual: tuple(int(got[name][i:i + 2], 16) for i in (1, 3, 5)) if name in got else usual
    CYAN, AMBER, RED, BACK = rgb("main", (18, 223, 240)), rgb("second", (255, 176, 40)), rgb("hot", (255, 74, 28)), rgb("back", (5, 9, 14))
    pic["drawn"] = None
    main, back = got.get("main", GOLD), got.get("back", DARK)
    c.itemconfig("disc", fill=back, outline=got.get("main", DARK))
    c.itemconfig("ring", outline=got.get("second", DARK))
    c.itemconfig("word", fill=main)


def look():
    global seen
    w = window.find()
    if w:
        dress()
        seen = time.time()
        hidden = bool(window.U.IsIconic(w))
        if since:
            if root.state() != "withdrawn":
                root.withdraw()                                      # the round button would be in the film
        elif hidden and root.state() == "withdrawn":
            root.deiconify()
            root.attributes("-topmost", True)
        elif window.loose():
            window.place()
        if not hidden and root.state() != "withdrawn":
            root.withdraw()
    elif time.time() - seen > 30:
        root.destroy()
        return
    root.after(250, look)


c.bind("<Button-1>", down)
c.bind("<B1-Motion>", drag)
c.bind("<ButtonRelease-1>", up)
root.withdraw()
watch()
look()
root.mainloop()
