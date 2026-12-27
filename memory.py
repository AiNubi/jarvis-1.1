"""What he knows about you, and your trip. Facts are ordinary notes, given to him with every question; forgetting moves the note aside."""
import datetime as dt
import re
import threading

import prefs

ABOUT, TRIP = "about me", "trip"
FIELDS = ("name", "leave", "back", "flight", "hotel", "plans")
_lock = threading.Lock()


def personal(text):
    return re.search(r"\b(?:i|i'm|i've|my|me|mine|we|we're|our|us)\b", str(text).replace("\u2019", "'"), re.I) is not None


def day(text):
    try:
        return dt.date.fromisoformat(str(text or ""))
    except ValueError:
        return None


class Memory:
    def __init__(self, brain, home):
        self.brain, self.home, self.file = brain, home, home / "trip.json"

    def facts(self):
        return [{"file": n["file"], "text": re.sub(r"^Date: \S+\s*", "", n["excerpt"]).strip()} for n in self.brain.notes if n["group"] == ABOUT]

    def trip(self):
        got = prefs.read(self.file, {})
        return {k: str(got.get(k) or "") for k in FIELDS}

    def countdown(self, t, today=None):
        today, leave, back = today or dt.date.today(), day(t["leave"]), day(t["back"])
        if not leave:
            return ""
        n = (leave - today).days
        if n > 0:
            return f"{t['name']} is {'tomorrow' if n == 1 else f'in {n} days'}"
        return f"{t['name']} starts today" if n == 0 else f"You are on {t['name']} now" if back and today <= back else f"{t['name']} is behind you"

    def save_trip(self, body):
        t = {k: str(body.get(k) or "").strip()[:4000 if k == "plans" else 500] for k in FIELDS}
        t["name"] = re.sub(r'[<>:"/\\|?*\x00-\x1f\[\]#]', "", prefs.line(t["name"], 60)).strip(" .") or "My trip"
        if any(t[k] and not day(t[k]) for k in ("leave", "back")) or (t["leave"] and t["back"] and t["back"] < t["leave"]):
            return {"ok": False, "say": "Those dates do not work, sir."}
        with _lock:
            old = self.brain.notes_dir / TRIP / f"{self.trip()['name']}.md"
            new = self.brain.notes_dir / TRIP / f"{t['name']}.md"
            new.parent.mkdir(parents=True, exist_ok=True)
            names = {"leave": "Leaving", "back": "Coming back", "flight": "Flight", "hotel": "Hotel", "plans": "Plans"}
            tmp = new.with_suffix(".tmp")
            tmp.write_text(f"# {t['name']}\n\n" + "\n".join(f"{names[k]}: {f'{day(t[k]):%A %d %B %Y}' if k in ('leave', 'back') else t[k]}" for k in names if t[k]) + "\n", encoding="utf-8")
            tmp.replace(new)
            if old != new and self.file.exists():
                old.unlink(missing_ok=True)                          # only the page he wrote himself for the same trip
            prefs.write(self.file, t)
            self.brain.reload()
        return {"ok": True, "say": f"{t['name']} is saved, sir."}

    def forget(self, file):
        note = next((n for n in self.brain.notes if n["file"] == file and n["group"] == ABOUT), None)
        if not note:
            return {"ok": False, "say": "I did not find that one, sir."}
        with _lock:
            away = self.home / "forgotten"
            away.mkdir(exist_ok=True)
            target, n = away / f"{note['label']}.md", 2
            while target.exists():
                target, n = away / f"{note['label']} {n}.md", n + 1
            (self.brain.notes_dir / file).rename(target)
            self.brain.reload()
        return {"ok": True, "say": "Forgotten, sir."}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "facts":
            got = self.facts()
            say = "You have told me nothing about yourself yet, sir. Say: remember that my favourite colour is blue." if not got else f"I remember {len(got)} thing{'s' if len(got) != 1 else ''}, sir. " + " ".join(f["text"].rstrip(".") + "." for f in got[-5:])
            return {"facts": got[::-1], "say": say}
        if method == "GET" and path == "trip":
            t = self.trip()
            if not self.file.exists():
                return {"trip": t, "say": "I have no trip details yet, sir. Type them on the My trip page."}
            head = self.countdown(t) or t["name"]
            return {"trip": t, "say": f"{head}, sir. " + " ".join(f"{n}: {t[k].rstrip('.')}." for k, n in (("flight", "Flight"), ("hotel", "Hotel")) if t[k])}
        if method != "POST":
            return None
        if path == "forget":
            return self.forget(str(body.get("file") or ""))
        if path == "trip":
            return self.save_trip(body)
        return None
