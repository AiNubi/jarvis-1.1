"""The menu on the left of the page: what Jarvis can do, which film studio and which brain he uses."""
import json
import os
import re

import cinema
import local
import model
from cinema import STUDIOS, StudioError

STUDIO_NAMES = [("ltx", "LTX 2.5", "Free, on this PC. With sound."), ("minimax-local", "MiniMax H3 local", "Free, on this PC. With sound."),
                ("wan", "Wan 2.2", "Free, on this PC. No sound."), ("minimax", "MiniMax H3 online", "Paid, on the MiniMax site."),
                ("higgsfield", "Higgsfield", "Paid, on the Higgsfield site.")]
BRAINS = [("ollama", "Local brain", "Free, on this PC."), ("claude", "Claude", "Paid, needs a Claude key. Better at simulations.")]


SETUP = "https://github.com/AiNubi/jarvis-1.1-setup/releases/latest"
GET = {"ltx": ("Get it with Jarvis Setup", SETUP), "minimax-local": ("Get it with SimpliGen", "https://www.simpligen.io/"), "wan": ("Get it with SimpliGen", "https://www.simpligen.io/"),
       "minimax": ("Get a MiniMax key", "https://platform.minimax.io/console/keys"), "higgsfield": ("Get a Higgsfield key", "https://open.higgsfield.ai/"),
       "claude": ("Get a Claude key", "https://platform.claude.com/")}      # where a part that is not ready comes from


def _price(name):
    if name != "minimax":
        return ""
    c = STUDIOS["minimax"].conf()
    rate = STUDIOS["minimax"].PRICE.get((c["model"], c["resolution"]))
    return f"about ${rate * max(4, min(int(c['seconds']), 15)):.2f} a film" if rate else ""


def _why_not(name):
    try:
        STUDIOS[name].ready() if name in STUDIOS else cinema._key()
        return ""
    except (StudioError, model.ModelError) as e:
        return "its files are not on this PC" if name in STUDIOS and STUDIOS[name].FREE else "its key is missing in config.json"


def set_provider(section, value):
    """Change one word in config.json and nothing else: layout, keys and every other line stay as they were."""
    raw = model.CONFIG_FILE.read_bytes()
    text = raw.decode("utf-8-sig")
    old = json.loads(text)
    new, n = re.subn(r'("%s"\s*:\s*\{[^{}]*?"provider"\s*:\s*)"[^"]*"' % section, lambda m: m.group(1) + json.dumps(value), text, count=1)
    want = json.loads(text)
    want.setdefault(section, {})["provider"] = value
    if not n or json.loads(new) != want:
        raise ValueError("config.json is not laid out the way I expect; change it by hand")
    if old == want:
        return
    tmp = model.CONFIG_FILE.with_suffix(".tmp")
    tmp.write_bytes((b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + new.encode("utf-8"))
    os.replace(tmp, model.CONFIG_FILE)


class Menu:
    def __init__(self, core, lab):
        self.core, self.lab = core, lab

    def state(self, session):
        conf = model.config()
        films = sorted(self.lab.camera.films.values(), key=lambda r: -r["at"])
        brain = str((conf.get("model") or {}).get("provider") or "claude").lower()
        return {"studio": str((conf.get("films") or {}).get("provider") or "higgsfield").lower(),
                "studios": [{"id": i, "name": n, "about": a, "free": i in STUDIOS and STUDIOS[i].FREE, "price": _price(i), "why_not": _why_not(i), "get": GET[i]} for i, n, a in STUDIO_NAMES],
                "brain": brain, "brains": [{"id": i, "name": n, "about": a, "why_not": "" if i != "claude" or str(model.section("model").get("api_key") or model.PLACEHOLDER).strip() != model.PLACEHOLDER else "its key is missing in config.json", "get": GET.get(i)} for i, n, a in BRAINS], "brain_name": model.section("model").get("model"),
                "adult": session in self.core.brain.adult, "has_adult": bool(local.conf().get("adult_model")),
                "films": [{k: r.get(k) for k in ("id", "title", "say", "vertical", "model", "studio", "q")} for r in films[:60]]}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "state":
            return self.state(str(query.get("session") or "")[:80])
        if method == "POST" and path == "adult":                         # the button on his page, pressed by hand
            session = body.get("session")
            if not isinstance(session, str) or not 0 < len(session) <= 80 or not local.conf().get("adult_model"):
                raise ValueError
            self.core.brain.adult.add(session)
            self.core.brain.history.pop("adult:" + session, None)
            return {"ok": True, "say": "Adult mode is on, sir. I cannot see your notes in here, and I should not be trusted with facts."}
        if method == "POST" and path == "choose":
            section, value = {"studio": "films", "brain": "model"}.get(body.get("what")), body.get("value")
            allowed = [i for i, *_ in (STUDIO_NAMES if section == "films" else BRAINS)]
            if not section or value not in allowed:
                raise ValueError
            try:
                set_provider(section, value)
            except (OSError, ValueError):
                return {"ok": False, "say": "I could not change config.json, sir; nothing was altered."}
            return {"ok": True, "say": ""}
        return None
