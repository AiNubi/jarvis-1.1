"""The real proof of Prompt 12, without your mouse: Claude solves a 12 piece puzzle in a headless browser.

    python tests/live_puzzle.py            the real model, on your key (this costs money)
    python tests/live_puzzle.py --rehearse  no model: a script that knows the answers plays the model's part,
                                            to prove the loop, the pictures and the drags all connect
"""
import json
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from cdp import Chrome  # noqa: E402
import hands_drive  # noqa: E402
import model  # noqa: E402
import server  # noqa: E402

PIECES = 12


class BrowserHands:
    """The functions of hands.py, pointed at a headless page 1280 wide instead of your screen."""
    NEEDS = "check that Chrome is installed"

    def __init__(self, page):
        self.p, self.at = page, (640, 400)

    def screenshot(self):
        return self.p.shot(quality=85)

    def zoom(self, x0, y0, x1, y1):
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return self.p.shot(quality=85, clip={"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0, "scale": min(1280 / (x1 - x0), 800 / (y1 - y0))})

    def cursor(self):
        return self.at

    def move(self, x, y):
        self.p.mouse("mouseMoved", x, y, "none")
        self.at = (x, y)

    def click(self, x=None, y=None, button="left", count=1, mods=""):
        self.at = (x, y) if x is not None else self.at
        self.p.click(*self.at, button=button, count=count)

    def drag(self, x0, y0, x1, y1, mods=""):
        self.p.drag(x0, y0, x1, y1, steps=24)
        self.at = (x1, y1)

    def scroll(self, direction, amount, x=None, y=None, mods=""):
        pass

    def type_text(self, text):
        self.p.call("Input.insertText", text=text)

    def key(self, combo, repeat=1):
        raise ValueError("there is no keyboard in this browser")


def run(rehearse=False, show=True):
    srv = server.make_server(port=0, modules={})
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    conf = {**hands_drive.DEFAULTS} if rehearse else model.section("takeover", hands_drive.DEFAULTS)
    with Chrome(1280, 800) as chrome:
        page = chrome.page(f"http://127.0.0.1:{srv.server_port}/puzzle.html?n={PIECES}")
        page.until("!!window.__puzzle")
        state = lambda: page.js("__puzzle.state()")
        ask = model.claude
        if rehearse:
            left = [p for p in state()["pieces"]]

            def ask(system, messages, **k):                          # three drags and a look, like a real turn
                turn = [left.pop() for _ in range(min(3, len(left)))]
                acts = [("left_click_drag", {"start_coordinate": [round(p["x"]), round(p["y"])], "coordinate": [round(p["homeX"]) + 3, round(p["homeY"]) - 2]}) for p in turn]
                blocks = [{"type": "tool_use", "id": f"t{len(messages)}_{i}", "name": n, "input": a, "toolset_name": "computer"}
                          for i, (n, a) in enumerate(acts + [("screenshot", {})])]
                return {"model": "rehearsal", "stop_reason": "tool_use", "content": blocks} if turn else \
                    {"model": "rehearsal", "stop_reason": "end_turn", "content": [{"type": "text", "text": "Every piece is home, sir."}]}
        system = server.system_prefix(conf["model"]) + "\n\n" + hands_drive.ORDERS
        d = hands_drive.Drive(hands_drive.PUZZLE_TASK, system, conf, BrowserHands(page), ask)
        t = threading.Thread(target=d.run)
        t.start()
        n = 0
        while t.is_alive():
            t.join(.5)
            if show:
                for line in d.log[n:]:
                    print(f"  {line['text']}", flush=True)
            n = len(d.log)
        out = state()
        page.shot(str(Path(server.build.ROOT) / "tests" / "live_puzzle.jpg"))
    srv.shutdown()
    return {"solved": out["solved"], "placed": out["placed"], "model": d.model, "seconds": round(d.ended - d.began, 1), "model_calls": d.calls, "actions": d.steps, "he_says": d.say}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rehearse" not in sys.argv and not model.key_is_set():
        sys.exit("The API key in config.json is still the placeholder. Type it in first, or add --rehearse.")
    result = run("--rehearse" in sys.argv)
    print(json.dumps(result, indent=1, ensure_ascii=False))
    sys.exit(0 if result["solved"] else 1)
