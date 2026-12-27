"""The small round button on the desktop while Jarvis is hidden: one click and he is back. It leaves when his window is closed."""
import ctypes
import sys
import time
import tkinter as tk

import window

ctypes.windll.kernel32.CreateMutexW(None, False, "JarvisSwitch")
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
c.create_oval(3, 3, SIZE - 3, SIZE - 3, fill=DARK, outline=DARK)
c.create_text(SIZE // 2, SIZE // 2 - 6, text="J", fill=GOLD, font=("Segoe UI", 22, "bold"))
c.create_text(SIZE // 2, SIZE - 19, text="JARVIS", fill=GOLD, font=("Segoe UI", 7, "bold"))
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


def look():
    global seen
    w = window.find()
    if w:
        seen = time.time()
        hidden = bool(window.U.IsIconic(w))
        if hidden and root.state() == "withdrawn":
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
look()
root.mainloop()
