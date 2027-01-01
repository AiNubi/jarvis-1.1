"""Prompts 11 and 12 offline: a FAKE pair of hands and recorded replies. Your real mouse is never touched."""
from bench_kit import *
from cdp import Chrome
import hands_drive
from hands_drive import Drive, Driver, HALT, ORDERS, NEVER_CLICK, PUZZLE_TASK
from model import ModelError

assert "hands" not in sys.modules


class FakeHands:
    NEEDS = "grant me the permission"

    def __init__(self):
        self.did, self.at, self.fail = [], (100, 100), None

    def _do(self, name, *a):
        if self.fail == name:
            raise OSError("blocked")
        self.did.append((name, *a))

    def screenshot(self):
        self._do("screenshot")
        return b"\xff\xd8fake"

    def zoom(self, *r):
        self._do("zoom", *r)
        return b"\xff\xd8zoom"

    def cursor(self):
        return self.at

    def move(self, x, y):
        self._do("move", x, y)
        self.at = (x, y)

    def click(self, x=None, y=None, button="left", count=1, mods=""):
        self._do("click", x, y, button, count)
        self.at = (x, y) if x is not None else self.at

    def drag(self, x0, y0, x1, y1, mods=""):
        self._do("drag", x0, y0, x1, y1)
        self.at = (x1, y1)

    def scroll(self, d, n, x=None, y=None, mods=""):
        self._do("scroll", d, n)

    def type_text(self, t):
        self._do("type", t)

    def key(self, k, repeat=1):
        self._do("key", k)


count = [0]


def act(name, **inp):
    count[0] += 1
    return {"type": "tool_use", "id": f"toolu_{count[0]}", "name": name, "input": inp, "toolset_name": "computer"}


def turn(*blocks, text="", stop="tool_use"):
    return {"model": "claude-opus-5-6", "stop_reason": stop, "content": ([{"type": "text", "text": text}] if text else []) + list(blocks)}


CONF = {"model": "claude-opus-5-6", "effort": "low", "steps": 400, "seconds": 1500}


def drive(replies, conf=None, hands=None, clock=None, during=None):
    hands, log, sent = hands or FakeHands(), list(replies), []

    def ask(system, messages, **k):
        sent.append({"system": system, "messages": json.loads(json.dumps(messages)), **k})
        r = log.pop(0)
        if callable(r):
            r = r()
        if isinstance(r, Exception):
            raise r
        return r
    t = [0.0]

    def sleep(s):
        t[0] += s
    d = Drive("test", "sys", {**CONF, **(conf or {})}, hands, ask, clock or (lambda: t[0]), sleep)
    if during:
        during(d, hands)
    d.run()
    return d, hands, sent


def every_block():
    a, b, c = act("screenshot"), act("left_click", coordinate=[10, 20]), act("zoom", region=[0, 0, 50, 50])
    d, h, sent = drive([turn(a, b, c, text="Opening the menu."), turn(text="All done, sir.", stop="end_turn")])
    eq((d.status, d.say), ("done", "All done, sir."))
    res = sent[1]["messages"][-1]["content"]
    eq([(r["type"], r["tool_use_id"], r["toolset_name"]) for r in res], [("tool_result", x["id"], "computer") for x in (a, b, c)])
    eq([isinstance(r["content"], list) for r in res], [True, False, True])
    eq(sent[1]["messages"][:1], sent[0]["messages"])                      # the history only grows
    first = sent[0]
    eq((first["tools"][0]["type"], len(first["tools"]), set(first["tools"][0])), ("computer_toolset_20260801", 1, {"type", "configs"}))
    eq((first["max_tokens"], first["effort"], first["extra"]["cache_control"]), (16000, "low", {"type": "ephemeral"}))
    eq([x["text"] for x in d.log if x["kind"] == "say"], ["Opening the menu."])


def failed_action():
    h = FakeHands()
    h.fail = "click"
    a, b, c = act("screenshot"), act("left_click", coordinate=[1, 1]), act("type", text="never")
    d, h, sent = drive([turn(a, b, c), turn(text="Ah.", stop="end_turn")], hands=h)
    res = sent[1]["messages"][-1]["content"]
    eq([r.get("is_error", False) for r in res], [False, True, True])
    eq(res[2]["content"], HALT)
    assert not any(x[0] == "type" for x in h.did), h.did


def ways_to_stop():
    # "stop", in the middle of a turn of several
    h = FakeHands()
    holder = {}

    def stop_in_click(x=None, y=None, **k):
        h.did.append(("click",))
        holder["d"].stop_asked = True
    h.click = stop_in_click
    d, h, _ = drive([turn(act("left_click", coordinate=[1, 1]), act("type", text="never"))], hands=h, during=lambda d, h: holder.update(d=d))
    assert d.status == "stopped" and "Stopping" in d.say and h.did[-1] == ("click",), (d.say, h.did)
    # the user takes the mouse, in the middle of a turn
    h = FakeHands()

    def grabbed_while_typing(t):
        h.did.append(("type", t))
        h.at = (500, 500)
    h.type_text = grabbed_while_typing
    d, h, _ = drive([turn(act("left_click", coordinate=[100, 100]), act("type", text="a"), act("type", text="never"))], hands=h)
    assert "taken the mouse" in d.say and h.did[-1] == ("type", "a"), (d.say, h.did)
    # 80 pixels is a nudge, not a grab
    h = FakeHands()

    def nudge(t):
        h.at = (h.at[0] + 80, h.at[1])
    h.type_text = nudge
    d, *_ = drive([turn(act("left_click", coordinate=[100, 100]), act("type", text="a"), act("screenshot")), turn(text="Fine.", stop="end_turn")], hands=h)
    eq(d.status, "done")
    # the step limit, inside a turn
    d, h, _ = drive([turn(*[act("type", text=str(i)) for i in range(9)])], conf={"steps": 5})
    eq((d.steps, sum(x[0] == "type" for x in h.did), d.status), (5, 5, "stopped"))
    assert "limit of 5 steps" in d.say
    # the time limit
    d, h, _ = drive([turn(act("wait", duration=30), act("type", text="never"))], conf={"seconds": 10})
    assert "out of the time" in d.say and not any(x[0] == "type" for x in h.did), d.say
    # two failures in a row; one is forgiven
    busy = ModelError("busy", "Anthropic is busy.")
    d, *_ = drive([busy, busy])
    assert d.status == "stopped" and "let go of the mouse" in d.say, d.say
    d, *_ = drive([busy, turn(act("screenshot")), busy, turn(text="Done.", stop="end_turn")])
    eq(d.status, "done")


def more_room():
    d, _, sent = drive([turn(stop="max_tokens"), turn(stop="max_tokens"), turn(text="Done.", stop="end_turn")])
    eq([s["max_tokens"] for s in sent], [16000, 32000, 64000])
    d, _, sent = drive([ModelError("bad_request", "no such beta"), turn(text="Done.", stop="end_turn")])
    assert "thinking" in sent[0]["extra"] and "thinking" not in sent[1]["extra"] and sent[1]["beta"] is None and d.status == "done"


def orders():
    eq(NEVER_CLICK, ["Send", "Post", "Publish", "Pay", "Buy", "Order", "Delete", "Confirm"])
    assert "NEVER click a final Send, Post, Publish, Pay, Buy, Order, Delete or Confirm button and never submit a payment" in ORDERS
    assert ("cmd" if sys.platform == "darwin" else "ctrl") in ORDERS[-8:]
    h = FakeHands()
    h.fail = "screenshot"
    d, h, sent = drive([], hands=h)
    assert "grant me the permission" in d.say and not sent and not h.did, d.say


check("P11 every block gets its result, images only where they belong, history only grows", every_block)
check("P11 a failed action halts the rest of its turn", failed_action)
check("P11 stop, a mouse grab, the step limit, the time limit and two failures each end the run", ways_to_stop)
check("P11 a turn cut off before any action gets double the room", more_room)
check("P11 the orders hold the never-click list; no screenshot means he only names the permission", orders)

# ---- the page and the words, still with fake hands ----
opened, script = [], []


def brain(body):
    if any(t.get("type") == "computer_toolset_20260801" for t in body.get("tools") or []):
        time.sleep(.15)
        return script.pop(0) if script else turn(text="All finished, sir.", stop="end_turn")
    return "NOTES: none\nThe main brain speaks."


class Mods(dict):
    pass


w = World(brain)
driver = w.srv.modules["/hands/"]
driver._hands, driver.open_url, driver.on_screen, driver.settle = FakeHands(), opened.append, lambda t: bool(opened), 0

with Chrome() as chrome:
    p = chrome.page(w.url + "/", before=SPEECH_STUB)
    p.until("!!(window.Lab && window.Galaxy && window.Takeover)", 40)
    p.click(640, 300)

    def go():
        p.until("Takeover.waiting && !document.querySelector('#drive-go').hidden")
        time.sleep(.3)
        x, y = p.js("(() => { const r = document.querySelector('#drive-go').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
        p.click(x, y)

    def words():
        n = len(w.claude.seen)
        p.js("ask('Take over and open the calculator.'); 0")
        p.until("Takeover.waiting")
        time.sleep(.4)
        assert len(w.claude.seen) == n and "open the calculator" in p.js("__said.at(-1)"), "he started without being told"
        script.extend([turn(act("screenshot"), text="Looking first."), turn(act("left_click", coordinate=[5, 5]), text="Opening it.")])
        p.js("ask('go ahead'); 0")                                  # a voice alone never starts him, and neither does a click made by a program
        p.until("__said.at(-1).includes('your own click')")
        p.js("document.querySelector('#drive-go').click(); 0")
        time.sleep(.4)
        assert p.js("Takeover.waiting") and len(w.claude.seen) == n, "he started without a real click"
        go()
        p.until("__said.at(-1) === 'All finished, sir.'", 15)
        said = p.js("__said.slice(__said.findIndex(s => s.includes('at the wheel')))")
        assert said[0] == "Opus 5.6 at the wheel, sir." and "Opening it." in said, said
        eq(p.js("document.querySelector('#drive-model').textContent"), "claude-opus-5-6")
        eq(p.js("[...document.querySelectorAll('#drive-log li')].map(l => l.textContent)"), ["Looking first.", "Looking at the screen", "Opening it.", "Clicking"])
        n = len(w.claude.seen)
        p.js("ask('go ahead'); 0")                                  # nothing is waiting: just a sentence
        p.until("__said.at(-1) === 'The main brain speaks.'")

    def halt():
        script.extend([turn(act("wait", duration=30))] * 3)
        p.js("ask('do this for me: tidy the desktop'); 0")
        go()
        p.until("Takeover.watching && document.querySelector('#drive-log').textContent.includes('Waiting')")
        p.js("ask('stop'); 0")
        p.until("__said.at(-1) === 'Stopping there, sir. The mouse is yours.'", 5)
        script.clear()

    def puzzle():
        p.js("ask('give me a twenty-four piece puzzle'); 0")
        p.until("__said.at(-1) === '24 pieces, sir, and no picture on the box.'")
        eq(opened, [w.url + "/puzzle.html?n=24"])
        opened.clear()
        p.js("ask('Solve this puzzle.'); 0")
        go()
        p.until("__said.includes('Opus 5.6 at the wheel, sir. No picture on the box, so I shall work it out from the pieces.')")
        p.until("__said.at(-1) === 'All finished, sir.'", 15)
        eq(len(opened), 1)                                          # not on screen yet, so he opened one first
        first = next(b for b in reversed(w.claude.seen) if b.get("tools"))
        eq(first["messages"][0]["content"], PUZZLE_TASK)
        assert "NEVER click a final" in json.dumps(first["system"]) and "razor wit" in json.dumps(first["system"])

    check("P11 take over waits for go ahead, then narrates, lists and closes", words)
    check("P11 saying stop on the page ends the drive", halt)
    check("P12 open the puzzle, and solve this puzzle starts at once with the exact task", puzzle)
check("P11 the real hands module was never loaded", lambda: eq("hands" in sys.modules, False))
done()
