"""The news: public headlines from the BBC, the Guardian and, for a search, Google News. Free, no key, nothing stored on disk."""
import datetime
import html
import re
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, urlparse

BBC, GUARDIAN = "https://feeds.bbci.co.uk/", "https://www.theguardian.com/"
TOPICS = {"top": ("Top stories", BBC + "news/rss.xml", GUARDIAN + "international/rss"),
          "world": ("World", BBC + "news/world/rss.xml", GUARDIAN + "world/rss"),
          "technology": ("Technology", BBC + "news/technology/rss.xml", GUARDIAN + "technology/rss"),
          "business": ("Business", BBC + "news/business/rss.xml", GUARDIAN + "business/rss"),
          "science": ("Science", BBC + "news/science_and_environment/rss.xml", GUARDIAN + "science/rss"),
          "sport": ("Sport", BBC + "sport/rss.xml", GUARDIAN + "sport/rss"),
          "culture": ("Entertainment", BBC + "news/entertainment_and_arts/rss.xml", GUARDIAN + "culture/rss")}
SEARCH = "https://news.google.com/rss/search?q={}&hl=en&gl=US&ceid=US:en"
KEEP, SPOKEN, MAX = 600, 5, 3_000_000                                # seconds a page of news stays fresh, headlines read aloud, bytes
_cache, _lock = {}, threading.Lock()


def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (news reader)"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read(MAX)


def _plain(text):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", html.unescape(text or ""))).split())


def read(data, source=""):
    """One feed into plain stories. Text only; a link that is not a web address is dropped with its story."""
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("not a plain feed")
    out = []
    for item in ET.fromstring(data).iter("item"):
        title, link, name = _plain(item.findtext("title")), (item.findtext("link") or "").strip(), source or _plain(item.findtext("source"))
        if name and title.endswith(" - " + name):
            title = title[:-len(name) - 3]
        if not title or urlparse(link).scheme not in ("http", "https"):
            continue
        try:
            at = parsedate_to_datetime(item.findtext("pubDate") or "").timestamp()
        except (TypeError, ValueError):
            at = 0
        out.append({"title": title[:300], "link": link, "source": name[:80], "at": at})
    return out


def _try(url, source):
    try:
        return read(_fetch(url), source)
    except (OSError, ValueError, ET.ParseError):
        return None


def stories(topic="top", search=""):
    """Up to 20 stories: the two papers in turn, each in its own order of importance. A search is newest first."""
    key = ("q", search.lower()) if search else ("t", topic)
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < KEEP:
            return hit[1]
    if search:
        got = [_try(SEARCH.format(quote_plus(search + " when:14d")), "")]
        if got[0]:
            got[0] = sorted(got[0][:30], key=lambda s: -s["at"])
    else:
        _, bbc, guardian = TOPICS[topic]
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(_try, (bbc, guardian), ("BBC", "The Guardian")))
    if all(g is None for g in got):
        raise OSError("no paper answered")
    out, seen = [], set()
    lists = [g for g in got if g]
    for i in range(max(map(len, lists), default=0)):
        for g in lists:
            if i < len(g) and g[i]["title"].lower() not in seen:
                seen.add(g[i]["title"].lower())
                out.append(g[i])
    out = out[:20]
    with _lock:
        if len(_cache) > 40:
            _cache.clear()
        _cache[key] = (time.time(), out)
    return out


def spoken(found, topic, search):
    if not found:
        return f"I found nothing recent about {search}, sir." if search else "The papers are empty, sir."
    about = f"The latest on {search}" if search else "The top stories" if topic == "top" else f"The {TOPICS[topic][0].lower()} headlines"
    # headlines are read exactly as printed: no model rewrites them, so none can be made up
    return f"{about}, sir. " + " ".join(f"From {s['source'] or 'the web'}: {s['title'].rstrip('.')}" + ("" if s["title"][-1] in "?!" else ".") for s in found[:SPOKEN])


class News:
    def handle(self, method, path, query, body, headers):
        if method != "GET" or path != "stories":
            return None
        search, topic = " ".join(str(query.get("q") or "").split())[:100], query.get("topic") or "top"
        if topic not in TOPICS:
            raise ValueError
        topics = [{"id": k, "name": v[0]} for k, v in TOPICS.items()]
        try:
            found = stories(topic, search)
        except OSError:
            return {"ok": False, "topics": topics, "stories": [], "say": "I cannot reach the newspapers, sir. Is the internet working?"}
        return {"ok": True, "topics": topics, "stories": found, "say": spoken(found, topic, search), "at": datetime.datetime.now().strftime("%H:%M")}
