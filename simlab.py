"""The simulation lab, mounted under /sim. Standard library only.

window (Prompt 05) - builder (06) - conversation (07) - shelf (08); the camera is cinema.py (09).
"""
import base64
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

import cinema
import model
import prefs
from model import ModelError, claude, stream, text_of, tools_of

THREE_VERSION = "0.188.0"
CSP = ("default-src 'none'; script-src 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'unsafe-inline'; "
       "img-src data: blob:; media-src data: blob:; font-src data:; connect-src 'none'; worker-src blob:; "
       "frame-src 'none'; form-action 'none'; frame-ancestors 'self'; sandbox allow-scripts allow-pointer-lock")
WINDOW = (Path(__file__).resolve().parent / "sim_window.html").read_text(encoding="utf-8").replace("__GENTLE__", (Path(__file__).resolve().parent / "viewer" / "gentle.js").read_text(encoding="utf-8").strip())
DEFAULTS = {"model": "claude-opus-5-6", "fallback": "claude-opus-5-5", "effort": "low", "talk_effort": "low",
            "dir": "~/jarvis-lab"}
PULLING_UP = "Pulling it up now, sir."

# =====================================================================================
#  THE QUALITY BAR. Every simulation is written to this one prompt.
# =====================================================================================
BUILDER = r"""You write one interactive simulation as a single JavaScript module that explains the user's subject by really computing it.

REPLY IN EXACTLY THIS FORM, with nothing before or after it:
TITLE: two to four words
SAY: two short spoken sentences for the moment it appears, in the persona above, plain words, no markdown
TRY: four short things the user can say next, separated by " | ", each one really done by one of your controls
STEPS: four to six short names for the parts you are about to write, in order, separated by " | "
<<<CODE
the JavaScript module
CODE>>>
If the sentence cannot be shown as a simulation, reply with the single word PASS.
Do not put the code in markdown fences.

WHERE IT RUNS
- The module runs in an empty full-window page. It creates its own canvas, appends it to document.body, sizes it to innerWidth and innerHeight and follows every resize.
- Only two imports exist: "three" and "three/addons/...". Nothing else: no other library, no network, no image, font, model or sound from a URL. Draw every texture in code.
- A plain 2D canvas, or one full-screen fragment shader, is allowed when it gives the better picture.
- Each part of the code starts with a comment line of //## and its name from STEPS, spelled the same.

THE BRIDGE. window.SIM already exists; one example of each call:
const mass = SIM.slider('mass', {label: 'Mass', min: 1, max: 20, value: 5, step: 0.5, unit: 'solar masses'});
const trails = SIM.toggle('trails', {label: 'Trails', value: true});
const colour = SIM.choice('colour', {label: 'Colour by', options: ['speed', 'temperature'], value: 'speed'});
SIM.action('reset', {label: 'Start again'}, () => resetParticles());
SIM.readout('Orbital speed', () => (speed / 1000).toFixed(0) + ' km/s');
SIM.caption('Light bends because space itself is curved.');
mass.onChange(v => rebuildRing(v));   // mass.value is always the live value
if (!SIM.paused) step(dt);            // SIM.paused is true while the user has paused it: keep rendering, stop time
SIM.ready();                          // once, after the first frame has been drawn
- Give three to six controls, each changing something the user can SEE at once, with real units and sensible ranges.
- Never draw your own sliders, buttons, title, labels panel or any other interface: the page outside does that.

THE SCIENCE
- Real physics or a real mechanism, computed every frame from the actual equations with a fixed time step and an accumulator.
- Every number on screen is computed from the running state, never decoration. When you simplify or rescale, keep the relationships true.

THE LOOK
- A science documentary, never a classroom toy: dark, the light coming from the subject itself, ACES tone mapping and modest bloom (UnrealBloomPass with OutputPass last), tens of thousands of fine particles, shader detail, colour that comes from the physics.
- No flat low-poly shapes, no default grey, no axis or grid helpers, nothing cartoon.
- It is moving the moment it appears. The camera drifts slowly on its own; the user can drag with the left button to orbit and scroll to zoom.
- Never handle the right mouse button or the context menu, and never touch camera.view or setViewOffset: the page slides the picture itself. With OrbitControls set controls.enablePan = false. A full-screen ray shader takes SIM.view as a uniform each frame and subtracts it from its screen position, where the screen runs from -1 to 1 on both axes and y points up.

THE CRAFT
- Sixty frames a second on a laptop: pixel ratio capped at 2, typed arrays and shader points rather than thousands of objects, no allocation in the frame loop.
- No uncaught errors, every variable declared before it is used, GLSL that compiles under WebGL 2 as three.js sets it up.
- About 300 to 480 lines."""
# =====================================================================================

FIXER = """A simulation you wrote reported an error. Return the smallest correction that fixes the cause.
Call the change tool exactly once. Each find is copied exactly from the current code and occurs in it exactly once. Keep everything else as it is."""

TALKER = """The user is looking at a running simulation and talking to it. For every sentence call exactly one tool.
- set: something a control already does. Work out "double", "half" and "a lot less" from the current value you are shown, and stay inside its range. Several controls at once is fine.
- press: one of the simulation's own actions. pause: stop or resume time.
- change: something the controls cannot do, such as a new object, a new look, a new control or a fix. Give the smallest edits that do it. Each find is copied exactly from the current code and occurs in it exactly once. Keep the code's own rules: only three and three/addons, no network, SIM for every control, no interface of its own.
- answer: a question about what is on screen or the science behind it. Two or three spoken sentences, true to what this simulation actually computes.
- open_saved: a simulation listed under ON THE SHELF, however loosely it is described. Always prefer open_saved to building again.
- new_simulation: a different subject that is not on the shelf.
- cinematic_shot: the user wants a film, a cinematic version or a vertical one of this subject. Not for a cinematic website, intro or advert.
- close_lab: they are finished here.
- not_for_the_lab: a sentence about something else, such as their notes, business, calendar or email.
say is one short spoken sentence in the persona with the real number in it, for example "Ten solar masses, sir. The ring has doubled." It never mentions code, sliders, controls or tools. For a change, say what is now there."""

MATCHER = """Decide whether the user is asking for a simulation that already exists on the shelf. Call exactly one tool.
The same phenomenon in different words is a match: "the light bending one", "the one with the sun and the black hole".
Two different phenomena that share an object are NOT a match: a black hole bending light is not a star torn apart by a black hole.
If there is any doubt, call not_on_the_shelf."""


def tool(name, description, props=None, required=None):
    props = props or {}
    return {"name": name, "description": description, "input_schema": {
        "type": "object", "properties": props, "required": list(props) if required is None else required}}


S, B = {"type": "string"}, {"type": "boolean"}
EDITS = {"type": "array", "items": {"type": "object", "properties": {"find": S, "replace": S}, "required": ["find", "replace"]}}
CHANGE = tool("change", "Edit the running code.",
              {"edits": EDITS, "try": {"type": "array", "items": S, "description": "Up to four new things to say next."}, "say": S},
              ["edits", "say"])
TALK_TOOLS = [
    tool("set", "Move one or more controls.", {"values": {"type": "object", "description": "control name to new value"}, "say": S}),
    tool("press", "Press one of the simulation's actions.", {"action": S, "say": S}),
    tool("pause", "Pause or resume time.", {"paused": B, "say": S}),
    CHANGE,
    tool("answer", "Answer in words.", {"say": S}),
    tool("new_simulation", "Build a different subject.", {"subject": S}),
    tool("close_lab", "Close the lab.", {"say": S}),
    tool("not_for_the_lab", "Hand the sentence to the main brain."),
    tool("open_saved", "Open a simulation from the shelf.", {"id": S}),
    tool("cinematic_shot", "Film the subject.", {"subject": S, "vertical": B}, ["subject"]),
]
MATCH_TOOLS = [tool("on_the_shelf", "It exists.", {"id": S}), tool("not_on_the_shelf", "It does not, or there is doubt.")]

FRESH = re.compile(r"\b(rebuild (it|this|that)|from scratch|a new version|a? ?brand[- ]new one)\b", re.I)
FILLER = set("""a an the me my us you your i we it its this that these those one ones please jarvis sir show teach tell explain simulate
simulation simulations simulator build make create pull up open bring load see want would like can could how why what when where which who does do
did is are was were be happens happen happening work works working again saved back go of to in on at by for from with and or around
some something thing inside into through get got let lets now just about look looking version new brand rebuild scratch""".split())
SAME = {"sun": "star", "suns": "star", "galaxies": "galaxy", "bends": "bend", "bending": "bend", "bent": "bend",
        "orbiting": "orbit", "forming": "form", "colliding": "collide", "collision": "collide", "collisions": "collide"}


def keywords(text):
    out = set()
    for w in re.findall(r"[a-z0-9]+", str(text).lower()):
        if w in FILLER:
            continue
        w = SAME.get(w, w)
        if len(w) > 3 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
            w = w[:-1]
        out.add(SAME.get(w, w))
    return out


def parse(text, finished=False):
    """Read the builder's reply as it arrives. Only lines that have finished arriving count."""
    out = {"title": "", "say": "", "tries": [], "steps": [], "code": "", "step": -1, "complete": False, "passed": False}
    if finished:
        text += "\n"
    lines = text.split("\n")[:-1]
    code, inside = [], False
    for line in lines:
        bare = line.strip()
        if not inside and not out["complete"]:
            if bare == "<<<CODE":
                inside = True
            elif bare == "PASS" and not out["title"]:
                out["passed"] = True
            else:
                m = re.match(r"(TITLE|SAY|TRY|STEPS):\s*(.*)$", bare)
                if m:
                    key, val = m.group(1), m.group(2).strip()
                    if key in ("TRY", "STEPS"):
                        out["tries" if key == "TRY" else "steps"] = [x.strip() for x in val.split("|") if x.strip()][:6 if key == "STEPS" else 4]
                    else:
                        out[key.lower()] = val[:80 if key == "TITLE" else 500]
        elif inside:
            if bare == "CODE>>>":
                inside, out["complete"] = False, True
            else:
                code.append(line)
                m = re.match(r"\s*//##\s*(.+?)\s*$", line)
                if m:
                    names = [s.lower() for s in out["steps"]]
                    name = m.group(1).lower()
                    out["step"] = names.index(name) if name in names else min(out["step"] + 1, max(len(names) - 1, 0))
    while code and (not code[0].strip() or code[0].strip().startswith("```")):
        code.pop(0)
    while code and out["complete"] and (not code[-1].strip() or code[-1].strip() == "```"):
        code.pop()
    out["code"] = "\n".join(code)
    return out


def apply_edits(code, edits):
    """All the edits or none of them. Returns (new code, None) or (None, why)."""
    if not isinstance(edits, list) or not edits:
        return None, "No edits were given."
    new = code
    for n, e in enumerate(edits, 1):
        find = e.get("find") if isinstance(e, dict) else None
        if not isinstance(find, str) or not find or not isinstance(e.get("replace"), str):
            return None, f"Edit {n} needs a find and a replace, both strings."
        count = new.count(find)
        if count != 1:
            return None, (f"Edit {n} failed: its find text occurs {count} times in the current code and must occur exactly once. "
                          f"It began: {find[:120]!r}. Nothing was changed.")
        new = new.replace(find, e["replace"])
    if new == code:
        return None, "The edits changed nothing."
    return new, None


def window_page(code):
    code = re.sub(r"</(?=script)", r"<\\/", code, flags=re.I)
    code = re.sub(r"<!--", r"<\\!--", code)                      # the other way to upset an HTML parser
    head, tail = WINDOW.replace("__THREE__", THREE_VERSION).split("__CODE__")
    return (head.replace("__FIRST_LINE__", str(head.count("\n") + 1)) + code + tail).encode("utf-8")


class Lab:
    def __init__(self, core):
        self.core = core
        self.sims, self.jobs = {}, {}
        self.lock = threading.RLock()
        self.load_shelf()
        self.camera = cinema.Camera(self)

    # ---- the shelf ----------------------------------------------------------------------
    @staticmethod
    def conf():
        try:
            return model.section("simlab", DEFAULTS)
        except ModelError:
            return dict(DEFAULTS)

    def dir(self):
        d = Path(os.path.expanduser(self.conf()["dir"]))
        d.mkdir(parents=True, exist_ok=True)
        return d

    def load_shelf(self):
        for p in self.dir().glob("sim_*.json"):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                if re.fullmatch(r"[0-9a-f]{12}", rec["id"]) and rec["code"]:
                    self.sims[rec["id"]] = rec
            except (OSError, ValueError, KeyError, TypeError):
                continue                                             # one broken file must not empty the shelf

    def save(self, rec):
        with self.lock:
            p = self.dir() / f"sim_{rec['id']}.json"
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, p)

    def get(self, sid):
        rec = self.sims.get(sid)
        if rec is None and re.fullmatch(r"[0-9a-f]{12}", str(sid or "")):
            self.load_shelf()
            rec = self.sims.get(sid)
        return rec

    def add(self, title, code, say, tries, q, by):
        rec = {"id": uuid.uuid4().hex[:12], "title": title, "code": code, "say": say, "tries": tries, "q": q, "v": 1,
               "model": by, "at": time.time(), "seen": time.time(), "thumb": "", "fixes": 0}
        with self.lock:
            self.sims[rec["id"]] = rec
            self.save(rec)
        return rec

    @staticmethod
    def public(rec):
        return {k: rec.get(k) for k in ("id", "title", "say", "tries", "q", "v", "model", "at", "seen")}

    def open(self, rec):
        with self.lock:
            last = max((r["seen"] for r in self.sims.values()), default=0)
            rec["seen"], rec["fixes"] = max(time.time(), last + .001), 0
            self.save(rec)
        return self.public(rec)

    def newest_first(self):
        return sorted(self.sims.values(), key=lambda r: -r["seen"])

    def find_saved(self, q):
        """A clear match on the words alone: no model call."""
        said = keywords(q)
        if not said:
            return None
        best = []
        for rec in self.sims.values():
            title, asked = keywords(rec["title"]), keywords(rec["q"])
            score = 0
            if title and title <= said and len(title & said) / len(said) >= .6:
                score = 1 + len(title & said) / len(said)
            if said <= title and len(said) >= 2:
                score = max(score, 1 + len(said) / len(title))
            if asked and len(asked & said) / len(asked | said) >= .75:
                score = max(score, 1 + len(asked & said) / len(asked | said))
            if score:
                best.append((score, rec["seen"], rec))
        best.sort(key=lambda x: (-x[0], -x[1]))
        return best[0][2] if best else None

    def match_saved(self, q):
        """One call to the model over the list. Any doubt or failure means build."""
        if not self.sims:
            return None
        listing = "\n".join(f"{r['id']} | {r['title']} | {r['q']}" for r in self.newest_first()[:80])
        c = self.conf()
        try:
            reply = claude(MATCHER, [{"role": "user", "content": f"ON THE SHELF (id | title | first asked as):\n{listing}\n\nThe user says: {q}"}],
                           tools=MATCH_TOOLS, model=c["model"], effort=c["talk_effort"])
        except ModelError as e:
            if e.kind in model.FATAL:
                raise
            return None
        for t in tools_of(reply):
            if t["name"] == "on_the_shelf":
                return self.get((t.get("input") or {}).get("id"))
        return None

    # ---- the builder --------------------------------------------------------------------
    def start_build(self, q):
        job = {"id": uuid.uuid4().hex[:12], "q": q, "status": "running", "text": "", "at": time.time(), "stop": False,
               "sim": None, "say": "", "model": self.conf()["model"], "secs": 0}
        with self.lock:
            for j in self.jobs.values():
                if j["status"] == "running":
                    j["stop"] = True                                 # one build at a time: they cost money
            for old in list(self.jobs)[:-20]:
                if self.jobs[old]["status"] != "running":
                    del self.jobs[old]
            self.jobs[job["id"]] = job
        threading.Thread(target=self.build, args=(job,), daemon=True).start()
        return job

    def build(self, job):
        c = self.conf()
        system = [{"type": "text", "text": "", "cache_control": {"type": "ephemeral"}}]
        problem = "The simulation did not come out whole."
        for name in dict.fromkeys([c["model"], c["fallback"]]):
            job["text"], job["model"] = "", name
            system[0]["text"] = self.core.system_prefix(name) + "\n\n" + BUILDER

            def on_text(piece):
                job["text"] += piece
            try:
                out = stream(system, [{"role": "user", "content": job["q"]}], name, c["effort"], 64000, on_text, lambda: job["stop"])
            except ModelError as e:
                problem = str(e)
                if e.kind in model.FATAL:
                    break
                continue
            except Exception:
                problem = "Something went wrong on my side while building it."
                break
            if job["stop"] or out["stop_reason"] == "stopped":
                return self.finish(job, "stopped", say="Stopped, sir. Nothing was kept.")
            job["model"] = out["model"]
            p = parse(out["text"], finished=True)
            if p["passed"]:
                return self.finish(job, "pass")
            if p["complete"] and p["code"].strip():
                try:
                    rec = self.add(p["title"] or "Untitled Simulation", p["code"], p["say"], p["tries"], job["q"], out["model"])
                except OSError:
                    return self.finish(job, "error", say="I built it but could not save it to the shelf, sir.")
                job["sim"] = self.public(rec)
                return self.finish(job, "done", say=rec["say"])
            problem = "The simulation did not come out whole."
        if job["stop"]:
            return self.finish(job, "stopped", say="Stopped, sir. Nothing was kept.")
        self.finish(job, "error", say=problem)

    @staticmethod
    def finish(job, status, say=""):
        job["secs"] = round(time.time() - job["at"], 1)
        job["say"], job["status"] = say, status

    def job_state(self, job):
        p = parse(job["text"], finished=job["status"] != "running")
        lines = p["code"].split("\n") if p["code"] else []
        secs = job["secs"] or round(time.time() - job["at"], 1)
        return {"status": job["status"], "title": p["title"], "steps": p["steps"], "step": p["step"], "lines": len(lines),
                "tail": lines[-12:], "secs": secs, "model": job["model"], "say": job["say"], "sim": job["sim"], "q": job["q"]}

    # ---- the conversation ---------------------------------------------------------------
    def shelf_text(self):
        return "\n".join(f"{r['id']} | {r['title']} | {r['q']}" for r in self.newest_first()[:80]) or "(empty)"

    def talk(self, rec, q, controls, paused):
        c = self.conf()
        system = [
            {"type": "text", "text": self.core.system_prefix(c["model"]) + "\n\n" + TALKER},
            {"type": "text", "text": f"THE SIMULATION: {rec['title']}\n\nITS CURRENT CODE:\n{rec['code']}", "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": "Call exactly one tool."}]
        messages = [{"role": "user", "content":
                     f"CONTROLS NOW (paused: {'yes' if paused else 'no'}):\n{json.dumps(controls, ensure_ascii=False)[:12000]}\n\n"
                     f"ON THE SHELF (id | title | first asked as):\n{self.shelf_text()}\n\nThe user says: {q}"}]
        for attempt in (1, 2):
            reply = claude(system, messages, tools=TALK_TOOLS, model=c["model"], effort=c["talk_effort"], max_tokens=16000)
            calls = tools_of(reply)
            by = reply.get("model")
            if not calls or reply.get("stop_reason") == "max_tokens":
                say = text_of(reply) if not calls else ""
                return {"kind": "answer", "say": say or "That one got away from me, sir. Would you say it again?", "model": by}
            call = calls[0]
            name, arg = call["name"], call.get("input") or {}
            say = str(arg.get("say") or "").strip()
            if name != "change":
                return self.act(rec, name, arg, say, by)
            with self.lock:
                new, why = apply_edits(rec["code"], arg.get("edits"))
                if new is not None:
                    before = {k: rec.get(k) for k in ("code", "v", "model", "tries", "fixes")}
                    rec.update(code=new, v=rec["v"] + 1, model=by, fixes=0)
                    tries = [str(t)[:120] for t in arg.get("try") or [] if str(t).strip()][:4]
                    if tries:
                        rec["tries"] = tries
                    try:
                        self.save(rec)
                    except OSError:
                        rec.update(before)
                        return {"kind": "answer", "say": "I could not save that change, sir, so I have left things as they were.", "model": by}
                    return {"kind": "changed", "say": say, "sim": self.public(rec), "model": by}
            if attempt == 1:                                         # tell the model which edit missed, once
                messages += [{"role": "assistant", "content": reply["content"]},
                             {"role": "user", "content": [{"type": "tool_result", "tool_use_id": t["id"], "is_error": True,
                                                           "content": why if t is call else "Not run: call exactly one tool."} for t in calls]}]
        return {"kind": "answer", "say": "I could not make that change cleanly, sir, so it is exactly as it was.", "model": by}

    def act(self, rec, name, arg, say, by):
        if name == "set":
            vals = arg.get("values")
            return {"kind": "set", "values": vals if isinstance(vals, dict) else {}, "say": say, "model": by}
        if name == "press":
            return {"kind": "press", "action": str(arg.get("action") or ""), "say": say, "model": by}
        if name == "pause":
            return {"kind": "pause", "paused": bool(arg.get("paused")), "say": say, "model": by}
        if name == "answer":
            return {"kind": "answer", "say": say, "model": by}
        if name == "close_lab":
            return {"kind": "close", "say": say, "model": by}
        if name == "open_saved":
            other = self.get(arg.get("id"))
            if other:
                return {"kind": "open", "sim": self.open(other)}
            return {"kind": "answer", "say": "I cannot find that one, sir.", "model": by}
        if name == "new_simulation":
            return self.build_or_open(str(arg.get("subject") or rec["q"]), use_model=False)
        if name == "cinematic_shot":
            return {"kind": "shot", "subject": str(arg.get("subject") or rec["title"]), "vertical": bool(arg.get("vertical"))}
        return {"kind": "brain"}

    def build_or_open(self, q, use_model=True):
        """Asking again never rebuilds: the words, then one model call, and only then a build."""
        rec = self.find_saved(q) or (self.match_saved(q) if use_model else None)
        if rec:
            return {"kind": "open", "sim": self.open(rec)}
        return {"kind": "job", "job": self.start_build(q)["id"]}

    def ask(self, body):
        q = str(body.get("q") or "").strip()[:prefs.LONG]
        if not q:
            return {"kind": "answer", "say": "I did not catch that, sir."}
        rec = self.get(body.get("id"))
        try:
            if FRESH.search(q):                                      # the only way to build a subject twice
                subject = " ".join(FRESH.sub(" ", q).split())
                if len(keywords(subject)) < 1:
                    last = rec or next(iter(self.newest_first()), None)
                    subject = last["q"] if last else ""
                if not subject:
                    return {"kind": "answer", "say": "A new version of what, sir? The shelf is empty."}
                return {"kind": "job", "job": self.start_build(subject)["id"]}
            if rec:
                return self.talk(rec, q, body.get("controls") or [], bool(body.get("paused")))
            return self.build_or_open(q)
        except ModelError as e:
            return {"kind": "error", "say": str(e), "error": e.kind}

    def fix(self, body):
        """The window reported an error: the smallest correction, twice at most."""
        rec = self.get(body.get("id"))
        if not rec:
            return {"ok": False, "say": "I have lost track of that simulation, sir."}
        if rec.get("fixes", 0) >= 2:
            return {"ok": False, "say": "I have mended it twice and it still misbehaves, sir. I would rather admit it than pretend."}
        error, line, c = str(body.get("error") or "")[:2000], body.get("line"), self.conf()
        rec["fixes"] = rec.get("fixes", 0) + 1
        near = ""
        if isinstance(line, int) and 0 < line <= rec["code"].count("\n") + 1:
            lines = rec["code"].split("\n")
            near = "\nAround that line:\n" + "\n".join(lines[max(0, line - 4):line + 3])
        messages = [{"role": "user", "content": f"THE CURRENT CODE:\n{rec['code']}\n\nTHE ERROR (line {line or 'unknown'}): {error}{near}\n\nCall change exactly once."}]
        try:
            for _ in (1, 2):
                reply = claude(FIXER, messages, tools=[CHANGE], model=c["model"], effort=c["effort"], max_tokens=16000)
                calls = tools_of(reply)
                if not calls:
                    break
                with self.lock:
                    new, why = apply_edits(rec["code"], (calls[0].get("input") or {}).get("edits"))
                    if new is not None:
                        rec.update(code=new, v=rec["v"] + 1, model=reply.get("model") or rec["model"])
                        self.save(rec)
                        return {"ok": True, "sim": self.public(rec)}
                messages += [{"role": "assistant", "content": reply["content"]},
                             {"role": "user", "content": [{"type": "tool_result", "tool_use_id": t["id"], "is_error": True, "content": why} for t in calls]}]
        except ModelError as e:
            return {"ok": False, "say": str(e)}
        except OSError:
            return {"ok": False, "say": "I could not save the repair, sir."}
        return {"ok": False, "say": "The simulation has a fault I could not mend, sir."}

    # ---- the wire -----------------------------------------------------------------------
    def handle(self, method, path, query, body, headers):
        out = self.camera.handle(method, path, query, body, headers)
        if out is not None:
            return out
        if method == "GET":
            if path.startswith("w/"):
                rec = self.get(path[2:])
                return rec and (200, "text/html; charset=utf-8", window_page(rec["code"]), {"Content-Security-Policy": CSP})
            if path == "job":
                job = self.jobs.get(query.get("id"))
                return job and self.job_state(job)
            if path == "shelf":
                return {"sims": [{**self.public(r), "pic": bool(r.get("thumb"))} for r in self.newest_first()]}
            if path == "pic":
                rec = self.get(query.get("id"))
                if rec and rec.get("thumb"):
                    return 200, "image/jpeg", base64.b64decode(rec["thumb"]), {}
            return None
        if path == "ask":
            return self.ask(body)
        if path == "open":
            rec = self.get(body.get("id"))
            return {"kind": "open", "sim": self.open(rec)} if rec else {"kind": "answer", "say": "I cannot find that one, sir."}
        if path == "prev":
            rec = next((r for r in self.newest_first() if r["id"] != body.get("id")), None)
            return {"kind": "open", "sim": self.open(rec)} if rec else {"kind": "answer", "say": "There is no earlier one, sir."}
        if path == "stop":
            hit = [j for j in self.jobs.values() if j["status"] == "running" and body.get("job") in (None, j["id"])]
            for j in hit:
                j["stop"] = True
            return {"ok": bool(hit)}
        if path == "fix":
            return self.fix(body)
        if path == "thumb":
            rec, data = self.get(body.get("id")), str(body.get("data") or "")
            m = re.fullmatch(r"data:image/jpeg;base64,([A-Za-z0-9+/]+=*)", data)
            if not rec or not m or len(data) > 600_000 or not base64.b64decode(m.group(1)).startswith(b"\xff\xd8"):
                return {"ok": False}
            rec["thumb"] = m.group(1)
            self.save(rec)
            return {"ok": True}
        return None
