"""The modelling bench, mounted under /sculpt. Claude writes a Sculta script; the page's own engine builds it.

Sculta (github.com/wrong-nebula/sculta, GPL-3.0-or-later) stays in its own folder, unchanged.
"""
import os
from pathlib import Path

import model
import prefs
from model import ModelError, claude, text_of, tools_of

DEFAULTS = {"dir": "", "model": "claude-opus-5-6", "fallback": "claude-sonnet-5-6", "effort": "medium"}
ENGINE = {"lib/edge.mjs": ("lib/edge.mjs", "text/javascript; charset=utf-8"),
          "lib/sculta.wasm": ("wasm/sculta.wasm", "application/wasm")}
FORMATS = ["3mf", "stl", "step", "obj", "glb"]

# =====================================================================================
#  THE BENCH RULES. The fits are numbers in this one block.
# =====================================================================================
SLIDING_FIT, PRESS_FIT = 0.3, 0.1        # millimetres of clearance on each side
RULES = f"""You are at a modelling bench. The user describes an object and you write it as one Sculta-Pipe script, using the language reference above.
Call exactly one tool:
- model: a new object or any change to the one on the bench. code is the COMPLETE script every time, never a patch.
- save: the user wants the file, for a printer or in a format they name.
- close_bench: they are finished here.
- not_for_the_bench: a sentence about something else.

THE SCRIPT
- Start with units("mm") and use real sizes. Z is up and the model rests on z = 0.
- Several named parts, each with its own mat() and a believable colour, never the default grey. Prefix every helper and cutter with an underscore so it is not a part.
- Simple watertight solids. Round the edges a hand would touch with bevel(..., segs=3), before shell().
- Use only functions that are in the reference. Cutters are taller than what they cut. Use segs=64 on round fits.
- A change keeps every name and every size the user did not mention.

PARTS THAT FIT
- Every separate piece is its own named part, modelled in its ASSEMBLED position.
- A sliding fit has {SLIDING_FIT} mm of clearance on each side and a press fit {PRESS_FIT} mm.
- A lid has a lip that sits inside the wall. A peg has a hole.
- A hinge has a pin through knuckles that alternate between the two leaves, with a sliding gap between neighbouring knuckles, and each knuckle is joined to its own leaf only.
- Meshing gears sit at a centre distance of the module times the sum of their teeth, divided by two, turned so a tooth meets a gap.
- Separate pieces never share space: cut the clearance out of one of them.
- Touching pieces get clearly different colours so the joint reads.

say is one or two short spoken sentences in the persona. Mention the fit once, with its number. Never mention code or scripts."""
# =====================================================================================

_s = {"type": "string"}


def _tool(name, description, props):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": props, "required": list(props)}}


TOOLS = [
    _tool("model", "Put an object on the bench, or change the one that is there.", {"name": _s, "code": _s, "say": _s}),
    _tool("save", "Save the object to a file.", {"format": {"type": "string", "enum": FORMATS}, "say": _s}),
    _tool("close_bench", "Close the bench.", {"say": _s}),
    _tool("not_for_the_bench", "Hand the sentence to the main brain.", {})]


class Bench:
    def __init__(self, core):
        self.core = core
        self.fixes = {}

    @staticmethod
    def conf():
        return model.section("sculpt", DEFAULTS)

    def folder(self):
        d = str(self.conf()["dir"] or "")
        p = Path(os.path.expanduser(d))
        if not d or not all((p / f).is_file() for f in ("lib/edge.mjs", "wasm/sculta.wasm", "SKILL.md")):
            raise ModelError("config", "I cannot find the Sculta engine, sir; check the sculpt folder line in config.json.")
        return p

    def reference(self):
        text = (self.folder() / "SKILL.md").read_text(encoding="utf-8")
        at = text.find("Sculta-Pipe Language Reference")
        return text[text.rfind("\n", 0, at) + 1:] if at > 0 else text

    def call(self, content):
        """The lab's model, then the fallback when the first cannot answer."""
        c = self.conf()
        reference, last = self.reference(), None
        for name in dict.fromkeys([c["model"], c["fallback"]]):
            system = [{"type": "text", "text": reference, "cache_control": {"type": "ephemeral"}},
                      {"type": "text", "text": self.core.system_prefix(name) + "\n\n" + RULES}]
            try:
                reply = claude(system, [{"role": "user", "content": content}], tools=TOOLS, model=name, effort=c["effort"], max_tokens=12000)
                if reply.get("stop_reason") != "max_tokens":
                    return reply
                last = ModelError("cut", "That design ran too long and was cut off, sir; try something a little simpler.")
            except ModelError as e:
                if e.kind in model.FATAL:
                    raise
                last = e
        raise last

    def answer(self, reply):
        by, calls = reply.get("model"), tools_of(reply)
        if not calls:
            return {"kind": "answer", "say": text_of(reply) or "I did not follow that, sir.", "model": by}
        name, arg = calls[0]["name"], calls[0].get("input") or {}
        say = str(arg.get("say") or "")
        if name == "model" and str(arg.get("code") or "").strip():
            return {"kind": "model", "name": str(arg.get("name") or "Object")[:80], "code": str(arg["code"]), "say": say, "model": by}
        if name == "save":
            f = str(arg.get("format") or "3mf").lower()
            return {"kind": "save", "format": f if f in FORMATS else "3mf", "say": say, "model": by}
        if name == "close_bench":
            return {"kind": "close", "say": say, "model": by}
        if name == "not_for_the_bench":
            return {"kind": "brain"}
        return {"kind": "answer", "say": "I lost the thread of that design, sir. Would you ask me again?", "model": by}

    def handle(self, method, path, query, body, headers):
        if method == "GET":
            if path in ENGINE:                                       # these two files and nothing else
                rel, ctype = ENGINE[path]
                try:
                    return 200, ctype, (self.folder() / rel).read_bytes(), {}
                except (ModelError, OSError):
                    return None
            return None
        session = str(body.get("session") or "")[:80]
        code = str(body.get("code") or "")[:60000]
        try:
            if path == "ask":
                q = str(body.get("q") or "").strip()[:prefs.LONG]
                self.fixes[session] = 0
                there = f"ON THE BENCH NOW:\n{code}\n\n" if code else "The bench is empty.\n\n"
                return self.answer(self.call(f"{there}The user says: {q}"))
            if path == "fix":
                if self.fixes.get(session, 0) >= 2:
                    return {"kind": "error", "say": "I have corrected it twice and the engine still objects, sir. I shall not pretend otherwise."}
                self.fixes[session] = self.fixes.get(session, 0) + 1
                return self.answer(self.call(
                    f"THE SCRIPT:\n{code}\n\nTHE ENGINE REFUSED IT:\n{str(body.get('error') or '')[:3000]}\n\n"
                    f"It was meant to be: {str(body.get('q') or '')[:1000]}\n\nCall model with one corrected, complete script."))
        except ModelError as e:
            return {"kind": "error", "say": str(e), "error": e.kind}
        return None
