"""The camera: a short film of any subject. config.json, films.provider, picks the studio:
ltx (free, on this PC), minimax (MiniMax H3) - both in studios.py - or higgsfield, painted and animated here.

Standard library only. Every render costs money, so: one at a time, a cap per hour, and a
film that is already on the shelf is played, never made again.
"""
import json
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlparse

import model
import prefs
import study
from model import ModelError, claude, tools_of
from studios import STUDIOS, Cancelled, StudioError

BASE = "https://api.higgsfield.ai"
STUDIO = ("higgsfield.ai",)             # the key goes to these hosts (and their subdomains) and nowhere else
SCHEMES = ("https",)
POLL_SECONDS = 4
TIME_LIMIT = 25 * 60
DOWNLOADS = Path.home() / "Downloads"
SHOT = {"still": "/meta/muse-image-2.0/text-to-image", "video": "/kling-video/v4.5-preview/image-to-video",
        "seconds": 10, "resolution": "1080p", "per_hour": 6}
STEPS = ["Writing the shot", "Painting the frame", "Rolling the camera"]

DIRECTOR = """You direct one cinematic shot of the subject you are given. Call exactly one tool.
shot:
- title: two to four words.
- still: 90 to 160 words describing ONE frame. Photorealistic, shot on large-format film, one dominant light, one colour family and true black, enormous scale, the subject made of fine real matter, physically honest. End with exactly: no text, no watermark, no faces, not an illustration.
- motion: 40 to 80 words for one continuous take: a slow push-in or orbit plus the subject's own natural movement, with nothing new appearing.
- say: one spoken sentence in the persona for the moment the film appears.
not_a_shot, with one polite spoken sentence, for a real named person, a brand or a logo, anything violent, sexual or cruel, or when there is no visual subject."""
_s = {"type": "string"}
TOOLS = [
    {"name": "shot", "description": "The shot, ready to render.", "input_schema": {
        "type": "object", "properties": {"title": _s, "still": _s, "motion": _s, "say": _s}, "required": ["title", "still", "motion", "say"]}},
    {"name": "not_a_shot", "description": "This cannot be filmed.", "input_schema": {
        "type": "object", "properties": {"say": _s}, "required": ["say"]}}]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_studio = urllib.request.build_opener(_NoRedirect)


def _key():
    key = str(model.section("higgsfield").get("api_key") or "").strip()
    if not key or key == model.PLACEHOLDER:
        raise StudioError("The film studio key is missing, sir; type it into the higgsfield line of config.json.")
    return key


def _is_studio(url):
    u = urlparse(url)
    host = u.hostname or ""
    return u.scheme in SCHEMES and any(host == h or host.endswith("." + h) for h in STUDIO)


def call(url, body=None, method=None):
    """One request to the studio, with the key. Refuses any other host."""
    if not _is_studio(url):
        raise StudioError("The studio sent me to an address I do not trust, so I stopped.")
    headers = {"Authorization": "Key " + _key(), "User-Agent": "Jarvis/1.0", "Content-Type": "application/json"}
    data = None if body is None else json.dumps(body).encode("utf-8")
    if data is not None:
        headers["Idempotency-Key"] = uuid.uuid4().hex
    try:
        req = urllib.request.Request(url, data, headers, method=method or ("POST" if data is not None else "GET"))
        with _studio.open(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            detail = str(json.loads(e.read().decode("utf-8", "replace")).get("detail") or "")
        except Exception:
            detail = ""
        low = detail.lower()
        if e.code == 402 or (e.code == 403 and not re.search(r"credential|key|forbidden", low)):
            raise StudioError("The film studio account has no credit left, sir.") from None
        if e.code in (401, 403):
            raise StudioError("The film studio refused the key in config.json, sir.") from None
        if e.code in (404, 423, 503):
            raise StudioError("That film model is switched off or has moved; check the shot lines in config.json, sir.") from None
        if e.code == 429:
            raise StudioError("The film studio's queue is full, sir; try again in a few minutes.") from None
        if e.code in (400, 422):
            raise StudioError("The film studio did not accept that request, sir.") from None
        raise StudioError("The film studio is having trouble, sir; try again later.") from None
    except StudioError:
        raise
    except (OSError, ValueError):
        raise StudioError("I could not reach the film studio, sir.") from None


def download(url, path):
    """A finished file lives on a public address: fetched WITHOUT the key."""
    if urlparse(url).scheme not in SCHEMES:
        raise StudioError("The studio sent an address I do not trust, so I stopped.")
    tmp = Path(str(path) + ".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        if not tmp.stat().st_size:
            raise OSError
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise StudioError("The film was made but the download failed, sir.") from None


NAMED = re.compile(r"\b(?:with|using|use|on|in|via|through|by)\s+(?:the\s+|my\s+)?(?:(?P<free>local|free)\s+)?"
                   r"(?P<name>ltx|wan(?=\s*(?:2\b|2\.2|model|studio|locally|$))|mini ?max|hailuo|higgsfield)\b(?:[ -]?(?:h3|2\.5|2\.2|2))?(?:\s+(?:model|studio))?(?P<here>\s+(?:local(?:ly)?|free))?", re.I)


class Camera:
    def __init__(self, lab):
        self.lab, self.job, self.films, self.lock = lab, None, {}, threading.RLock()
        self.renders = []                                            # when each render was started
        self.priced = self.minimax_priced = False
        for p in lab.dir().glob("film_*.json"):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                if re.fullmatch(r"[0-9a-f]{12}", rec["id"]) and self.path(rec["id"], "mp4").exists():
                    self.films[rec["id"]] = rec
                    if not getattr(STUDIOS.get(rec.get("studio")), "FREE", False):                   # a film made on this PC costs nothing, so it is not counted
                        self.renders.append(rec["at"])
                    self.priced = self.priced or rec.get("studio", "higgsfield") == "higgsfield"
            except (OSError, ValueError, KeyError, TypeError):
                continue

    def path(self, fid, ext):
        return self.lab.dir() / f"film_{fid}.{ext}"

    def conf(self):
        return {**SHOT, **(self.lab.conf().get("shot") or {})}

    @staticmethod
    def studio(named=""):
        """(name, the studio object or None for Higgsfield), read on every film. A studio named in the request wins."""
        name = named or str(model.section("films").get("provider") or "higgsfield").strip().lower()
        if name not in STUDIOS and name != "higgsfield":
            raise StudioError("The films line of config.json must say ltx, wan, minimax-local, minimax or higgsfield, sir.")
        return name, STUDIOS.get(name)

    def find(self, subject, vertical=None, studio=""):
        from simlab import keywords
        said = keywords(re.sub(r"\b(cinematic|film|shot|vertical|video)\b", " ", str(subject), flags=re.I))
        best = None
        for rec in self.films.values():
            if vertical is not None and bool(rec["vertical"]) != bool(vertical):
                continue
            if studio and rec.get("studio", "higgsfield") != studio:
                continue
            for have in (keywords(rec["title"]), keywords(rec["q"])):
                if said and have:
                    score = len(said & have) / len(said | have)
                    if (score >= .6 or (len(said) >= 2 and said <= have)) and (best is None or score > best[0]):
                        best = (score, rec)
        return best and best[1]

    # ---- one shot -----------------------------------------------------------------------
    def start(self, subject, vertical=False, context="", link="", studio_id=""):
        found = study.LINK.match(str(link or "").strip())
        link = found.group(0).rstrip(".,;)") if found else ""
        subject, named = str(subject or "").strip()[:prefs.LONG], studio_id if studio_id in (*STUDIOS, "higgsfield") else ""
        said = None if named else NAMED.search(subject)
        if said:                                                     # "... with minimax": this film only
            named = said["name"].lower().replace(" ", "").replace("hailuo", "minimax")
            if named == "minimax" and (said["free"] or said["here"]):
                named = "minimax-local"
            subject = " ".join((subject[:said.start()] + " " + subject[said.end():]).split())
        subject = subject or ("something similar" if link else "")
        if not subject:
            return {"kind": "answer", "say": "A film of what, sir?"}
        saved = None if link else self.find(subject, vertical, named)
        if saved:
            return {"kind": "film", "film": saved}
        with self.lock:
            if self.job and self.job["status"] == "running":
                return {"kind": "answer", "say": "One film at a time, sir. The current one is still rendering."}
            now, cap = time.time(), int(self.conf()["per_hour"])
            self.renders = [t for t in self.renders if now - t < 3600]
            try:
                name, studio = self.studio(named)
                studio.ready() if studio else _key()
            except (StudioError, ModelError) as e:
                return {"kind": "answer", "say": str(e)}
            if len(self.renders) >= cap and not (studio and studio.FREE):
                return {"kind": "answer", "say": f"That is {cap} films this hour, sir, which is the limit you set."}
            self.job = {"id": uuid.uuid4().hex[:12], "status": "running", "step": 0, "steps": (["Studying the video"] if link else []) + (studio.STEPS if studio else STEPS), "lead": 0, "studio": name, "title": subject[:60], "still": False,
                        "say": "", "note": "", "film": None, "at": now, "stop": False, "cancel_url": None, "model": None}
        threading.Thread(target=self.run, args=(self.job, subject, bool(vertical), str(context)[:3000], link), daemon=True).start()
        return {"kind": "shotjob", "job": self.job["id"]}

    def render(self, job, path, body, counts=False):
        """Submit, then poll the address EXACTLY as the studio gave it."""
        if job["stop"]:
            raise Cancelled
        sent = call(BASE + path, body)
        if counts:                                                  # an order the studio refused is not a film
            with self.lock:
                self.renders.append(time.time())
        url, job["cancel_url"] = sent.get("status_url"), sent.get("cancel_url")
        if not url:
            raise StudioError("The film studio took the order but gave me no ticket, sir.")
        misses = 0
        while True:
            if job["stop"]:
                self.tell_studio(job)
                raise Cancelled
            if time.time() - job["at"] > TIME_LIMIT:
                raise StudioError("The film has taken more than twenty-five minutes, sir, so I have stopped waiting.")
            try:
                st, misses = call(url), 0
            except StudioError:
                misses += 1
                if misses >= 4:
                    raise
                st = {}
            status = st.get("status")
            if status == "completed":
                job["cancel_url"] = None
                return st
            if status == "nsfw":
                raise StudioError("The film studio's censor blocked that one, sir. Nothing was charged for it.")
            if status == "failed":
                raise StudioError("The film studio tried and failed to render it, sir.")
            if status in ("canceled", "cancelled"):
                raise Cancelled
            time.sleep(POLL_SECONDS)

    def estimate(self, still_body, video_body):
        """Free: nothing is rendered."""
        c, total = self.conf(), 0.0
        for path, body in ((c["still"], still_body), (c["video"], video_body)):
            try:
                total += float(call(BASE + "/estimate" + path, body)["usd"])
            except (KeyError, TypeError, ValueError):
                raise StudioError("The film studio would not quote a price, sir, so I have not spent anything.") from None
        return total

    def run(self, job, subject, vertical, context, link=""):
        c = self.conf()
        fid = job["id"]
        try:
            lab = self.lab.conf()
            system = self.lab.core.system_prefix(lab["model"]) + "\n\n" + DIRECTOR
            brief = ""
            if link:
                job["title"] = "A study"
                seen = study.watch(link, lambda: job["stop"])
                if job["stop"]:
                    raise Cancelled
                if seen.get("opening"):
                    job["note"] = f"That site let me see only the first {seen['opening']} seconds, sir, so I studied those."
                brief = "\n" + study.BRIEF.format(notes=study.notes(seen, lab["model"], lab["effort"]))
                vertical, job["lead"] = vertical or bool(seen["vertical"]), 1
            ask = f"Subject: {subject}" + (f"\nIt is on screen now as a simulation; film it as it stands:\n{context}" if context else "") + \
                  brief + ("\nThe frame is vertical, 9:16." if vertical else "")
            reply = claude(system, [{"role": "user", "content": ask}], tools=TOOLS, model=lab["model"], effort=lab["effort"], max_tokens=6000)
            job["model"] = reply.get("model")
            calls = tools_of(reply)
            shot = (calls[0].get("input") or {}) if calls else {}
            if not calls or calls[0]["name"] != "shot":
                return self.end(job, "error", shot.get("say") or "I cannot see a picture in that, sir.")
            if not shot.get("still") or not shot.get("motion"):
                return self.end(job, "error", "The shot did not come out whole, sir. Nothing was spent.")
            job["title"] = str(shot.get("title") or subject)[:60]
            if job["studio"] in STUDIOS:
                still = str(shot["still"]).replace("not an illustration.", "").strip()
                STUDIOS[job["studio"]].film(self, job, f"{still} {shot['motion']}", vertical, TIME_LIMIT)
                return self.keep(job, subject, shot, vertical)
            still_body = {"prompt": shot["still"], "aspect_ratio": "9:16" if vertical else "16:9", "resolution": "2k"}
            video_body = {"prompt": shot["motion"], "image_url": "https://example.com/frame.jpg", "duration": int(c["seconds"]), "resolution": c["resolution"]}
            if not self.priced:
                price = self.estimate(still_body, video_body)
                self.priced = True
                job["note"] = f"One film costs about {price:.2f} dollars, sir."
            job["step"] = 1
            done = self.render(job, c["still"], still_body, counts=True)
            image = done["images"][0]["url"]
            download(image, self.path(fid, "jpg"))
            job["still"], job["step"] = True, 2
            done = self.render(job, c["video"], {**video_body, "image_url": image})
            download(done["video"]["url"], self.path(fid, "mp4"))
            self.keep(job, subject, shot, vertical)
        except Cancelled:
            self.end(job, "stopped", "The shot is cancelled, sir.")
        except (StudioError, ModelError) as e:
            self.end(job, "error", str(e))
        except (KeyError, IndexError, TypeError):
            self.end(job, "error", "The film studio's answer had no film in it, sir.")
        except Exception:
            self.end(job, "error", "Something went wrong on my side with the film, sir.")

    def keep(self, job, subject, shot, vertical):
        rec = {"id": job["id"], "title": job["title"], "q": subject, "say": str(shot.get("say") or ""), "vertical": vertical,
               "model": job["model"], "studio": job["studio"], "at": time.time()}
        self.path(rec["id"], "json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        self.films[rec["id"]] = rec
        job["film"] = rec
        self.end(job, "done", rec["say"])

    @staticmethod
    def end(job, status, say):
        job["say"], job["status"] = say, status

    def cancel(self):
        job = self.job
        if not job or job["status"] != "running":
            return {"ok": False, "say": "There is no shot to cancel, sir."}
        job["stop"] = True                                           # an order still on its way is cancelled by render()
        if self.tell_studio(job) is False and job["studio"] != "ltx":
            return {"ok": True, "say": "I have stopped waiting, sir, but the studio had already started, so it may still charge for it."}
        return {"ok": True, "say": "Cancelled, sir."}

    def tell_studio(self, job):
        """Call the cancel address once. None when there is nothing to call."""
        with self.lock:
            url, job["cancel_url"] = job["cancel_url"], None
        if not url:
            return None
        if job["studio"] in STUDIOS:
            return STUDIOS[job["studio"]].cancel(url)
        try:
            call(url, method="POST")
            return True
        except StudioError:
            return False

    def save_copy(self, fid):
        rec = self.films.get(fid)
        if not rec:
            return {"ok": False, "say": "I have no film to save, sir."}
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", rec["title"]).strip(" .") or "Jarvis film"
        n = 1
        while True:
            target = DOWNLOADS / (f"{name}.mp4" if n == 1 else f"{name} ({n}).mp4")
            try:
                with open(target, "xb") as out, open(self.path(fid, "mp4"), "rb") as src:
                    shutil.copyfileobj(src, out)
                return {"ok": True, "say": f"Saved to your downloads as {target.stem}, sir."}
            except FileExistsError:
                n += 1
            except OSError:
                return {"ok": False, "say": "I could not write to your downloads folder, sir."}

    # ---- the wire (still under /sim) ----------------------------------------------------
    def handle(self, method, path, query, body, headers):
        if method == "GET":
            if path == "shotjob":
                j = self.job
                return {k: j[k] for k in ("id", "status", "step", "steps", "title", "still", "say", "note", "film", "at", "model")} | \
                    {"secs": round(time.time() - j["at"]), "step": j["step"] + j["lead"]} if j and j["id"] == query.get("id") else None
            m = re.fullmatch(r"(film|still)/([0-9a-f]{12})", path)
            if m:
                p = self.path(m.group(2), "mp4" if m.group(1) == "film" else "jpg")
                if not p.exists():
                    return None
                data = p.read_bytes()
                ctype = "video/mp4" if m.group(1) == "film" else "image/jpeg"
                r = re.fullmatch(r"bytes=(\d+)-(\d*)", headers.get("Range") or "")
                if r and int(r.group(1)) < len(data):
                    a = int(r.group(1))
                    z = min(int(r.group(2) or len(data) - 1), len(data) - 1)
                    return 206, ctype, data[a:z + 1], {"Content-Range": f"bytes {a}-{z}/{len(data)}", "Accept-Ranges": "bytes"}
                return 200, ctype, data, {"Accept-Ranges": "bytes"}
            return None
        if path == "shot":
            return self.start(body.get("subject"), body.get("vertical"), body.get("context") or "", body.get("link") or "", body.get("studio") or "")
        if path == "shot/find":
            rec = self.find(body.get("q") or "")
            return {"kind": "film", "film": rec} if rec else {"kind": "none"}
        if path == "shot/cancel":
            return self.cancel()
        if path == "shot/save":
            return self.save_copy(body.get("id"))
        return None
