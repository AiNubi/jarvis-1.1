"""The health check: is every entry of the menu ready? By itself shortly after start and every six hours, or when asked.

It only looks: nothing is sent, dialled, filmed or paid for. He repairs what is safe to repair (REPAIRS) and explains the rest.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cinema
import finder
import local
import model
import news
import update
import youtube
from model import ModelError, claude, text_of
from studios import STUDIOS, StudioError

HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
NAMES = {"brain": "My brain", "briefing": "Morning briefing", "reminders": "Reminders", "news": "News", "phone": "Phone calls", "texts": "Text messages", "finder": "Files and apps", "story": "Story studio", "sound": "Sound studio", "record": "Recorder", "films": "Make a film",
         "library": "My films", "youtube": "YouTube", "web": "Web studio", "fun": "Entertainment", "sims": "Simulations", "objects": "3D objects", "notes": "Notes", "memory": "Memory", "trip": "My trip", "hands": "Take over", "adult": "Adult mode", "settings": "Settings"}
ADVISER = """One of your own parts has a problem. Using ONLY the facts below, say in at most three short plain sentences what is wrong and what the user should do first.
Never invent a button, setting, command or cause that is not in the facts, and never say that you have fixed anything. If the facts do not show the cause, say so and suggest restarting you, then asking Claude."""


def ok(say):
    return {"state": "ok", "say": say}


def setup(say, **more):
    return {"state": "setup", "say": say, **more}


def broken(say, **more):
    return {"state": "broken", "say": say, **more}


def installed():
    """The models Ollama has, or None when it is not running."""
    try:
        with local._opener.open(local.conf()["url"].rstrip("/") + "/api/tags", timeout=5) as r:
            return {m["name"] for m in json.loads(r.read())["models"]}
    except (OSError, ValueError, KeyError):
        return None


def start_ollama():
    app = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama app.exe"
    if not app.exists():
        return False
    subprocess.Popen([str(app)], startupinfo=subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=7))
    end = time.time() + 40
    while time.time() < end:
        if installed() is not None:
            return True
        time.sleep(1)
    return False


def phone_state():
    """'none' (no Phone Link), 'unpaired', 'away' or 'here'. A phone is a Bluetooth device this PC can make calls through."""
    script = r"""if (-not (Test-Path Registry::HKEY_CLASSES_ROOT\tel) -or -not (Get-AppxPackage Microsoft.YourPhone)) { 'none'; exit }
$n = @(Get-PnpDevice -Class System -PresentOnly -ErrorAction SilentlyContinue | Where-Object FriendlyName -match ' Hands-Free HF$' | ForEach-Object { $_.FriendlyName -replace ' Hands-Free HF$','' })
if (-not $n) { 'unpaired'; exit }
$on = Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match '^BTHENUM\\DEV_' -and $n -contains $_.FriendlyName } | Where-Object { (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName '{83DA6326-97A6-4088-9453-A1923F573B29} 15' -ErrorAction SilentlyContinue).Data }
if ($on) { 'here' } else { 'away' }"""
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True, timeout=30, creationflags=HIDDEN)
    return r.stdout.strip() or "none"


def writable(folder):
    probe = folder / f".jarvis-{os.getpid()}-{threading.get_ident()}.tmp"
    probe.write_text("x")
    probe.unlink()


class Health:
    EVERY, FIRST = 6 * 3600, 20

    def __init__(self, core, modules, home):
        self.core, self.modules, self.home = core, modules, home
        self.last, self.lock = {"at": 0, "rows": [], "repaired": [], "say": ""}, threading.Lock()

    # ---- one look at each part ------------------------------------------------------------
    def brain(self, full):
        if not model.is_local():
            return ok("Claude is chosen and has a key.") if model.key_is_set() else broken("Claude is chosen but its key is missing. Choose Local brain in Settings, or type the key into config.json.", go="settings")
        have, name = installed(), model.section("model")["model"]
        if have is None:
            return broken("Ollama is not running, so I cannot think.", fix="ollama", label="Start Ollama")
        if not {name, name + ":latest"} & have:
            return broken(f"The model {name} is not on this PC. It is a large download: run ollama pull {name} in PowerShell.")
        film = self.modules["/sim/"].camera.job
        if full and not (film and film["status"] == "running"):
            t = time.time()
            if not text_of(claude("Reply with one word.", [{"role": "user", "content": "Say ready."}], max_tokens=20)):
                return broken("My brain is running but gave an empty answer. Restart me.", fix="restart", label="Restart Jarvis")
            return ok(f"{name} answered in {time.time() - t:.1f} seconds.")
        return ok(f"{name} is ready.")

    def file(self, name, empty):
        """A private file that cannot be read would look empty, and the next save would lose what is in it."""
        p = self.home / name
        try:
            if not p.exists() or isinstance(json.loads(p.read_text(encoding="utf-8")), type(empty)):
                return None
        except (OSError, ValueError):
            pass
        return broken(f"{name} is damaged and cannot be read. I can set it aside, keep it, and start a clean one.", fix="aside:" + name, label="Set it aside")

    def briefing(self, full):
        bad = self.file("settings.json", {})
        if bad:
            return bad
        b, lack = self.modules["/brief/"], []
        sky, diary = b.sky(), b.diary(datetime.date.today())
        if sky and "cannot" in sky:
            return broken("The weather office does not answer. If the News works, try again later; if not, check the internet.")
        if diary and "cannot" in diary:
            return broken("Your calendar does not answer. Its private address may have been reset: copy it again from Google Calendar.", go="briefing")
        lack += ["your city"] * (sky is None) + ["your calendar"] * (diary is None)
        return setup(f"It works, but I still need {' and '.join(lack)}.", go="briefing") if lack else ok("Weather and calendar both answer.")

    def reminders(self, full):
        bad = self.file("reminders.json", [])
        if bad:
            return bad
        r = self.modules["/remind/"]
        if not r.thread.is_alive():
            return broken("My clock has stopped, so no reminder would ring. Restart me.", fix="restart", label="Restart Jarvis")
        writable(self.home)
        n = len(r.upcoming())
        return ok(f"The clock is running, with {n} reminder{'s' * (n != 1)} set.")

    def news(self, full):
        try:
            return ok(f"{len(news.stories('top'))} stories are in.")
        except OSError:
            return broken("The newspapers do not answer. Check that this PC is on the internet.")

    def phone(self, full):
        s = self.line
        if s == "none":
            return broken("Phone Link is not set up on this PC. Install it from the Microsoft Store.")
        if s == "unpaired":
            return setup("No phone is paired for calls. Open Phone Link and pair it with the QR code.", fix="phonelink", label="Open Phone Link", off=True)
        if s == "away":
            return setup("Your phone is paired but not connected. Unlock it, keep it near, then tap this PC in its Bluetooth settings.", fix="bluetooth", label="Open Bluetooth settings", off=True)
        return self.file("contacts.json", []) or ok("Your phone is connected.")

    def texts(self, full):
        r = self.phone(full)
        return ok("Your phone is connected. If Phone Link asks, allow messages on the phone; I cannot see that switch.") if r["state"] == "ok" else r

    def finder(self, full):
        n, f = len(self.modules["/find/"].programs(fresh=full)), len(finder.roots())
        if not n:
            return broken("Windows did not give me its list of programs. Restart me.", fix="restart", label="Restart Jarvis")
        return ok(f"I see {n} programs and {f} folders.") if f else broken("I cannot open your Downloads or Documents folders.")

    def studio(self, name):
        free = shutil.disk_usage(self.modules["/sim/"].dir()).free / 1e9
        if free < 5:
            return broken(f"Only {free:.0f} gigabytes are free on the disk, too little for films. Delete files you no longer need.")
        try:
            STUDIOS[name].ready() if name in STUDIOS else cinema._key()
        except (StudioError, ModelError) as e:
            lost = STUDIOS[name].missing() if name in STUDIOS and STUDIOS[name].FREE else []
            return broken(str(e) + (f" Missing: {', '.join(Path(x).name for x in lost[:4])}." if lost else ""), go="settings")
        return None

    def story(self, full):
        return self.studio("ltx") or (ok("The script writer, LTX and the joiner are in place.") if (Path(STUDIOS["ltx"].conf()["dir"]).expanduser() / "python_embeded/Lib/site-packages/av").is_dir() else broken("The part that joins the scenes is missing from the local film studio. Ask Claude to put it back."))

    def sound(self, full):
        import sound
        lost = {name: [Path(f).name for f in sound.missing(kind)] for kind, name in (("music", "music"), ("effect", "sound effects"), ("voice", "narration"))}
        bad = [f"{name} (missing {', '.join(files[:2])})" for name, files in lost.items() if files]
        return setup(f"Not installed on this PC: {'; '.join(bad)}. Ask Claude to install the sound studio.") if bad else ok("Music, songs, sound effects and narration have all their files.")

    def films(self, full):
        name = cinema.Camera.studio()[0]
        return self.studio(name) or ok(f"The {name} studio has all its files.")

    def library(self, full):
        cam = self.modules["/sim/"].camera
        lost = [r["title"] for i, r in list(cam.films.items()) if not cam.path(i, "mp4").exists()]
        return broken(f"The file of {len(lost)} film{'s' * (len(lost) != 1)} is gone: {', '.join(lost[:3])}. Restart me and the list will be right.", fix="restart", label="Restart Jarvis") if lost else ok(f"{len(cam.films)} films, all playable.")

    def youtube(self, full):
        got = self.modules["/youtube/"].channels()
        if not got:
            return setup("It works, but I do not know your channels yet.", go="youtube")
        try:
            for c in got[:3]:
                youtube.videos(c["id"])
        except youtube.TubeError as e:
            return broken(str(e), go="youtube")
        return ok(f"{len(got)} channel{'s' * (len(got) != 1)} answer{'s' * (len(got) == 1)}.")

    def record(self, full):
        free = shutil.disk_usage(self.modules["/sim/"].dir()).free / 1e9
        return ok(f"Ready, with room for recordings: {free:.0f} gigabytes free.") if free > 10 else broken(f"Only {free:.0f} gigabytes are free on the disk, too little for recordings. Delete files you no longer need.")

    def fun(self, full):
        import shows
        import window
        return ok(f"{len(shows.SHOWS)} services are ready. Each asks for your own sign-in or subscription where it needs one.") if window.chrome() else broken("Entertainment needs Google Chrome, and I cannot find it on this PC.")

    def web(self, full):
        import window
        if not window.chrome():
            return broken("My browser needs Google Chrome, and I cannot find it on this PC.")
        import browser

        def answers(site):
            try:
                with urllib.request.urlopen(urllib.request.Request(site[1], headers={"User-Agent": "Mozilla/5.0"}), timeout=12) as r:
                    return r.status < 500
            except urllib.error.HTTPError as e:
                return e.code < 500                                  # it refuses robots, but it is there
            except OSError:
                return False
        with ThreadPoolExecutor(3) as pool:
            silent = [s[0] for s, up in zip(browser.SITES.values(), pool.map(answers, browser.SITES.values())) if not up]
        return broken(f"{' and '.join(silent)} did not answer. Check the internet, or try again later.") if silent else ok(f"{', '.join(s[0] for s in browser.SITES.values())} answer. I cannot see whether you are signed in.")

    def sims(self, full):
        writable(self.modules["/sim/"].dir())
        return ok("The laboratory is open.") if (model.ROOT / "sim_window.html").is_file() else broken("The simulation window's file is missing. Check for upgrades in Settings.", go="settings")

    def objects(self, full):
        from sculpt import ENGINE
        folder = self.modules["/sculpt/"].folder()
        lost = [rel for rel, _ in ENGINE.values() if not (folder / rel).is_file()]
        return broken(f"The 3D engine is missing {', '.join(lost)} in {folder}. Ask Claude to put it back.") if lost else ok("The 3D engine is in place.")

    def notes(self, full):
        d = self.core.brain.notes_dir
        if not d.is_dir():
            return broken("The notes folder is missing.", fix="notes", label="Make the folder")
        writable(d)
        return ok(f"{len(self.core.brain.notes)} notes, and I can write new ones.")

    def memory(self, full):
        n = len(self.modules["/memory/"].facts())
        return ok(f"I know {n} thing{'s' * (n != 1)} about you.") if n else setup("It works, but you have told me nothing about yourself yet.", go="memory")

    def trip(self, full):
        return self.file("trip.json", {}) or (ok("Your trip is saved.") if (self.home / "trip.json").exists() else setup("It works, but there is no trip in it yet.", go="trip"))

    def hands(self, full):
        try:
            import PIL  # noqa: F401
        except ImportError:
            return broken("Pillow is missing, so I cannot see the screen. In PowerShell run: python -m pip install pillow")
        return ok("I can see the screen and move the mouse. I still wait for your go ahead.")

    def adult(self, full):
        name, have = local.conf().get("adult_model"), installed()
        if not name:
            return setup("No adult brain is chosen. That is fine if you do not want one.")
        if have is None:
            return broken("Ollama is not running.", fix="ollama", label="Start Ollama")
        return ok("The adult brain is on this PC.") if {name, name + ":latest"} & have else broken(f"The model {name} is not on this PC. It is a large download: run ollama pull {name} in PowerShell.")

    def settings(self, full):
        model.config()
        if update.stale():
            return broken("I have been upgraded but not restarted.", fix="restart", label="Restart Jarvis")
        return ok("Settings are readable" + (", and upgrades are linked to GitHub." if update.address() else ". Upgrades are not linked to GitHub."))

    # ---- all of them ----------------------------------------------------------------------
    def one(self, part, full):
        try:
            got = getattr(self, part)(full)
        except ModelError as e:
            got = broken(str(e))
        except Exception as e:                                       # a check that trips is itself the finding
            print("Health:", part, type(e).__name__, e, file=sys.stderr)
            got = broken(f"This part tripped over an error: {type(e).__name__}. Restart me; if it comes back, tell Claude.", fix="restart", label="Restart Jarvis")
        return {"id": part, "name": NAMES[part], **got}

    def look(self, full):
        try:
            self.line = phone_state()
        except (OSError, subprocess.TimeoutExpired):
            self.line = "away"
        with ThreadPoolExecutor(6) as pool:
            return list(pool.map(lambda p: self.one(p, full), NAMES))

    def run(self, full=True):
        with self.lock:
            rows, repaired = self.look(full), []
            for fix in dict.fromkeys(r["fix"] for r in rows if r["state"] == "broken" and r.get("fix") in ("ollama", "notes")):       # safe to do without asking
                if self.repair(fix)["ok"]:
                    repaired.append({"ollama": "started Ollama", "notes": "made the notes folder"}[fix])
            if repaired:
                rows = self.look(full)
            bad, todo = [r for r in rows if r["state"] == "broken"], [r for r in rows if r["state"] == "setup" and not r.get("off")]
            say = f"I checked {len(rows)} parts, sir. " + (f"I {' and '.join(repaired)}. " if repaired else "")
            off = [r["name"] for r in rows if r.get("off")]
            if bad:
                say += f"{len(bad)} need{'s' * (len(bad) == 1)} attention: " + " ".join(f"{r['name']}. {r['say']}" for r in bad[:3])
            elif not off:
                say += "Everything works."
            if off:
                say = say.rstrip() + f" Not connected: {' and '.join(off)}." + " The rest works." * (not bad)
            if todo:
                say += f" {len(todo)} still need{'s' * (len(todo) == 1)} something from you: {', '.join(r['name'] for r in todo)}."
            self.last = {"at": time.time(), "rows": rows, "repaired": repaired, "say": say}
            return self.last

    def routine(self):
        def watch():
            time.sleep(self.FIRST)
            while True:
                try:
                    self.run(full=False)
                except Exception as e:
                    print("Health:", type(e).__name__, e, file=sys.stderr)
                time.sleep(self.EVERY)
        threading.Thread(target=watch, daemon=True).start()

    def repair(self, fix):
        if fix == "ollama":
            good = installed() is not None or start_ollama()
            return {"ok": good, "say": "Ollama is running, sir." if good else "Ollama did not start, sir. Open it from the Start menu."}
        if fix == "notes":
            self.core.brain.notes_dir.mkdir(parents=True, exist_ok=True)
            return {"ok": True, "say": "The notes folder is back, sir."}
        if fix in ("phonelink", "bluetooth"):
            os.startfile({"phonelink": "ms-phone:", "bluetooth": "ms-settings:bluetooth"}[fix])
            return {"ok": True, "say": "It is open on your screen, sir. Check me again when the phone says connected."}
        m = re.fullmatch(r"aside:((?:settings|reminders|trip|contacts)\.json)", str(fix))
        if m and (self.home / m[1]).exists():
            target = self.home / f"{m[1]}.damaged-{time.strftime('%Y%m%d-%H%M%S')}"
            (self.home / m[1]).rename(target)
            return {"ok": True, "say": f"Set aside, sir, as {target.name}. The page starts clean."}
        return {"ok": False, "say": "I have no repair for that, sir."}

    def advise(self, part):
        row = next((r for r in self.last["rows"] if r["id"] == part), None)
        if not row or row["state"] == "ok":
            return {"ok": True, "say": "That part is working, sir."}
        others = "; ".join(f"{r['name']}: {r['state']}" for r in self.last["rows"] if r is not row)
        try:
            r = claude(ADVISER, [{"role": "user", "content": f"Part: {row['name']}\nState: {row['state']}\nFinding: {row['say']}\nButton beside it: {row.get('label') or 'none'}\nThe other parts: {others}"}], max_tokens=300)
            return {"ok": True, "say": text_of(r) or row["say"], "model": r.get("model")}
        except ModelError:
            return {"ok": True, "say": row["say"]}                   # no brain, no matter: the finding already holds the advice

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "last":
            return self.last
        if method != "POST":
            return None
        if path == "run":
            return self.run()
        if path == "fix":
            return self.repair(str(body.get("fix") or ""))
        if path == "advise":
            return self.advise(str(body.get("id") or ""))
        return None

