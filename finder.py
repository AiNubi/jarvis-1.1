"""Find files by name and open programs. He only looks at names, opens only harmless kinds of file, and deletes nothing."""
import difflib
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

import prefs

HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
KINDS = {"picture": ("picture pictures photo photos image images thumbnail thumbnails screenshot screenshots", ".png .jpg .jpeg .webp .gif .bmp .heic .psd .svg"),
         "video": ("video videos film films movie movies clip clips", ".mp4 .mov .mkv .avi .webm .m4v"), "sound": ("song songs music sound sounds audio voiceover recording recordings", ".mp3 .wav .m4a .flac .ogg .aac"),
         "document": ("document documents doc docs script scripts text letter resume", ".docx .doc .pdf .txt .md .rtf .odt"), "pdf": ("pdf pdfs", ".pdf"),
         "spreadsheet": ("spreadsheet spreadsheets excel sheet", ".xlsx .xls .csv"), "project": ("filmora", ".wfp")}
KIND_OF = {w: k for k, (names, _) in KINDS.items() for w in names.split()}
EXTS = {k: set(e.split()) for k, (_, e) in KINDS.items()}
SAFE = set().union(*EXTS.values()) - {".svg", ".md"} | {".pptx"}
SKIP = {"node_modules", "__pycache__", "site-packages", "venv", ".venv", "appdata", "models", "dist", "build"}
NOISE = set("my the a an of for in on from named called file files folder latest newest recent last most please about with me some any one that this to".split())
LIMIT, SECONDS = 150_000, 12


def roots():
    home = Path.home()
    folders = [home / n for n in ("Downloads", "Desktop", "Documents", "Pictures", "Videos", "Music")] + [home / "OneDrive" / n for n in ("Desktop", "Documents", "Pictures")]
    return [f for f in folders if f.is_dir()]


def walk(folders):
    """(path, changed, size) of every ordinary file. Hidden folders and program parts are passed over."""
    end, seen, stack = time.time() + SECONDS, 0, list(folders)
    while stack:
        try:
            with os.scandir(stack.pop()) as here:
                for e in here:
                    if e.name.startswith((".", "~$")):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if e.name.lower() not in SKIP and not (Path(e.path) / "pyvenv.cfg").exists():
                            stack.append(e.path)
                    elif e.is_file(follow_symlinks=False):
                        seen += 1
                        st = e.stat(follow_symlinks=False)
                        yield Path(e.path), st.st_mtime, st.st_size
        except OSError:
            continue
        if seen > LIMIT or time.time() > end:
            return


def find(text, folders=None):
    words = re.findall(r"[a-z0-9]+", str(text or "").lower())
    newest = bool({"latest", "newest", "recent", "last"} & set(words))
    kinds = {KIND_OF[w] for w in words if w in KIND_OF}
    names = [w for w in words if w not in NOISE and w not in KIND_OF]
    said = [w for w in words if w in KIND_OF]
    if not names and not kinds:
        return []
    out = []
    for path, at, size in walk(folders or roots()):
        name, place = re.sub(r"[^a-z0-9]+", " ", path.name.lower()), re.sub(r"[^a-z0-9]+", " ", path.parent.as_posix().lower())
        flat, score = name.replace(" ", ""), 0
        hits = [w in flat or w.rstrip("s") in flat for w in names]
        near = [h or w in place for h, w in zip(hits, names)]
        if names and not all(near):
            continue
        right = any(path.suffix.lower() in EXTS[k] for k in kinds)
        word = any(w.rstrip("s") in flat for w in said)              # "thumbnail" in the name itself is better than any picture
        if kinds and not right and not word:
            continue
        score = 4 * sum(hits) + (3 if word else 0) + (1 if right else 0)
        out.append((score, at, path, size))
    out.sort(key=lambda x: (-x[0], -x[1]))
    if newest and out:
        out = [x for x in out if x[0] == out[0][0]]
    return [{"name": p.name, "folder": p.parent.name, "path": str(p), "at": at, "size": size, "opens": p.suffix.lower() in SAFE} for _, at, p, size in out[:12]]


def start_menu():
    """Every program Windows itself lists in the Start menu."""
    cmd = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True, timeout=40, creationflags=HIDDEN)
    got = json.loads(r.stdout.decode("utf-8", "replace") or "[]")
    got = got if isinstance(got, list) else [got]
    return [{"name": a["Name"], "id": a["AppID"]} for a in got if a.get("Name") and a.get("AppID") and not re.search(r"uninstall|remove|reset|https?:", a["Name"] + a["AppID"], re.I)]


def launch(app_id):
    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app_id])


def flat(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


class Finder:
    def __init__(self):
        self.apps, self.at, self.lock = [], 0, threading.Lock()

    def programs(self, fresh=False):
        with self.lock:
            if fresh or not self.apps or time.time() - self.at > 600:
                try:
                    self.apps, self.at = start_menu(), time.time()
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    pass
            return self.apps

    def match(self, said):
        want, words, apps = flat(said), re.findall(r"[a-z0-9]+", said.lower()), self.programs()
        if not want:
            return []
        exact = [a for a in apps if flat(a["name"]) == want]
        if exact:
            return exact[:1]
        within = [a for a in apps if all(any(t.startswith(w) for t in re.findall(r"[a-z0-9]+", a["name"].lower())) for w in words)]
        if within:                                                   # "filmora": the plainest name first
            within.sort(key=lambda a: len(a["name"]))
            return within[:6]
        close = lambda a: max(difflib.SequenceMatcher(None, want, x).ratio() for x in [flat(a["name"]), *(flat(t) for t in a["name"].split())])
        return [a for a in sorted(apps, key=close, reverse=True)[:1] if len(want) > 4 and close(a) >= .8]     # "simply gen" -> SimpliGen

    def open_app(self, said):
        said = re.sub(r"^(?:the|my|up)\s+|\s+(?:app|application|program)$", "", prefs.line(said, 80), flags=re.I)
        got = self.match(said)
        if not got:
            return {"ok": False, "missing": True, "say": f"I find no program called {said} on this PC, sir."}
        if len(got) > 1 and len({flat(a["name"]) for a in got}) > 1 and len(got[0]["name"]) > len(said) + 14:
            return {"ok": False, "say": f"Which one, sir: {', '.join(a['name'] for a in got[:4])}?"}
        try:
            launch(got[0]["id"])
        except OSError:
            return {"ok": False, "say": f"Windows would not open {got[0]['name']}, sir."}
        return {"ok": True, "say": f"I have asked Windows to open {got[0]['name']}, sir."}

    @staticmethod
    def allowed(path):
        p = Path(str(path or "")).resolve()
        if not p.is_file() or not any(p.is_relative_to(r.resolve()) for r in roots()):
            raise ValueError("not a file I found")
        return p

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "apps":
            return {"apps": [a["name"] for a in self.programs()]}
        if method != "POST":
            return None
        if path == "files":
            found = find(prefs.line(body.get("q")))
            if not found:
                return {"files": [], "say": "I found no file like that, sir. I look at names in Downloads, Desktop, Documents, Pictures, Videos and Music."}
            f = found[0]
            return {"files": found, "say": f"The best match is {Path(f['name']).stem}, in {f['folder']}, sir." + (f" There are {len(found) - 1} more on the page." if len(found) > 1 else "")}
        if path == "app":
            return self.open_app(body.get("name"))
        if path == "show":
            subprocess.Popen(f'explorer.exe /select,"{self.allowed(body.get("path"))}"')
            return {"ok": True}
        if path == "open":
            p = self.allowed(body.get("path"))
            if p.suffix.lower() not in SAFE:
                return {"ok": False, "say": "I open only pictures, videos, sounds and documents, sir. Use Show in folder for that one."}
            os.startfile(p)
            return {"ok": True}
        return None
