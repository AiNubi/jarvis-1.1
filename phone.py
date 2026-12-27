"""Phone calls and texts: Jarvis hands the number, or a draft, to Windows Phone Link; you press Call or Send. Both go through your own phone.

He never presses Call or Send himself, and never reads your messages. People are kept in contacts.json beside this file, which the web page's folder does not contain.
"""
import json
import os
import re
import threading
import urllib.parse

import build
import prefs

FILE = build.ROOT / "contacts.json"
EMERGENCY = {"911", "112", "999", "000", "111", "110", "118", "119"}
_lock = threading.Lock()


def number(text):
    """A dialable number, or nothing. Digits and one leading plus only: codes with * or # can change settings on a phone."""
    text = str(text or "").strip()
    if not re.fullmatch(r"\+?[\d\s().\-/]{3,30}", text):
        return ""
    digits = re.sub(r"\D", "", text)
    return ("+" if text.startswith("+") else "") + digits if 3 <= len(digits) <= 15 else ""


def people():
    try:
        got = json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    return [p for p in got if isinstance(p, dict) and p.get("name") and number(p.get("number"))]


def _save(got):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, FILE)


def _name(text):
    return " ".join(str(text or "").split())[:60]


def find(who):
    """Exact name first; otherwise a first or last name, only when it fits one person."""
    who, got = _name(who).lower(), people()
    exact = [p for p in got if p["name"].lower() == who]
    return exact or [p for p in got if who in p["name"].lower().split()]


def dial(num):
    os.startfile("tel:" + num)                                       # Windows opens Phone Link with the number typed in


HANDED = 1000                                                        # letters: Windows passes no longer message on to Phone Link


def draft(num, message):
    os.startfile("sms:" + num + "?body=" + urllib.parse.quote(message, safe=""))   # Phone Link opens at a message to that number


def split(text):
    """'Ana I am late', 'to Ana saying I am late', '555 0100: hello' -> (who, message)."""
    text = re.sub(r"^to\s+", "", " ".join(str(text or "").split()), flags=re.I)
    tidy = lambda s: re.sub(r"^\s*(?:(?:saying|that says|to say|and say|and tell (?:him|her|them)|that)\b)?[\s,:\-]*", "", s, flags=re.I).strip()
    m = re.match(r"(\+?[\d(][\d\s().\-/]{1,28}\d)(?!\w)(.*)$", text)
    if m and number(m[1]):
        return m[1], tidy(m[2])
    words = text.split()
    for n in range(min(4, len(words)), 0, -1):                       # the longest name you have saved
        who = re.sub(r"(?:'s)?[,:]*$", "", " ".join(words[:n]))
        if who and find(who):
            return who, tidy(" ".join(words[n:]))
    m = re.match(r"(.{1,60}?)(?:\s*[:,]\s*|\s+(?:saying|that says|to say|and say)\s+)(.+)$", text, re.I)
    return (m[1], tidy(m[2])) if m else (words[0] if words else "", tidy(" ".join(words[1:])))


class Phone:
    def look_up(self, who):
        """(number, name, None), or a last item that says why not."""
        num, name = number(who), ""
        if not num:
            found = find(who)
            if len(found) > 1:
                return "", "", {"ok": False, "say": f"I know {len(found)} people by that name, sir: {', '.join(p['name'] for p in found)}. Which one?"}
            if not found:
                return "", "", {"ok": False, "missing": _name(who), "say": f"I have no number for {_name(who) or 'that person'}, sir. Add it on the Phone calls page."}
            num, name = number(found[0]["number"]), found[0]["name"]
        if num.lstrip("+") in EMERGENCY:
            return "", "", {"ok": False, "say": "Please dial emergency numbers on your phone itself, sir. It is faster and it knows where you are."}
        return num, name, None

    def text(self, who, message):
        num, name, wrong = self.look_up(who)
        message = str(message or "").strip()[:prefs.LONG]
        if wrong:
            return {**wrong, "who": _name(who), "message": message}
        if not message:
            return {"ok": False, "who": name or num, "message": "", "say": f"What should I say to {name or 'them'}, sir?"}
        try:
            draft(num, message if len(message) <= HANDED else "")
        except OSError:
            return {"ok": False, "who": name or num, "message": message, "say": "Windows has no app for text messages, sir. Set up Phone Link first."}
        if len(message) > HANDED:
            return {"ok": True, "who": name or num, "message": message, "say": f"That message is too long to hand over, sir. I have opened {name or 'that number'} in Phone Link: press Copy message here, and paste it there."}
        return {"ok": True, "who": name or num, "message": message, "say": f"Your message to {name or 'that number'} is ready in Phone Link, sir. Check it and press Send there."}

    def call(self, who):
        num, name, wrong = self.look_up(who)
        if wrong:
            return wrong
        try:
            dial(num)
        except OSError:
            return {"ok": False, "say": "Windows has no app for phone calls, sir. Set up Phone Link first."}
        return {"ok": True, "say": f"I have asked Phone Link to dial {name or 'that number'}, sir. Press Call there when you are ready."}

    def handle(self, method, path, query, body, headers):
        if method == "GET" and path == "people":
            return {"people": sorted(people(), key=lambda p: p["name"].lower())}
        if method != "POST":
            return None
        if path == "call":
            return self.call(body.get("who"))
        if path == "text":
            who, message = split(body["what"]) if body.get("what") else (body.get("who"), body.get("message"))
            return self.text(who, message)
        if path == "save":
            name, num = _name(body.get("name")), number(body.get("number"))
            if not name or not num:
                return {"ok": False, "say": "I need a name and a phone number, sir."}
            with _lock:
                _save([p for p in people() if p["name"].lower() != name.lower()] + [{"name": name, "number": num}])
            return {"ok": True, "say": f"Saved, sir: {name}."}
        if path == "remove":
            name = _name(body.get("name"))
            with _lock:
                got = people()
                left = [p for p in got if p["name"] != name]
                _save(left)
            return {"ok": len(left) < len(got), "say": f"Removed: {name}." if len(left) < len(got) else "I did not find that person, sir."}
        return None
