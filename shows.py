"""Entertainment: the streaming, sports and music services Jarvis can put on his screen. {} is where the words of a search go."""
import re
from urllib.parse import quote, urlparse

GROUPS = ["Sports", "Films and series", "Free to watch", "Music and radio"]
SHOWS = {                                                            # id: name, group, address, search address, other things people call it
    "espn": ("ESPN", 0, "https://www.espn.com/watch/player?network=espn", "", ""),
    "espn2": ("ESPN 2", 0, "https://www.espn.com/watch/player?network=espn2", "", "espntwo"),
    "espnwatch": ("ESPN schedule", 0, "https://www.espn.com/watch/", "", "watchespn espnplus espnapp"),
    "foxsports": ("FOX Sports", 0, "https://www.foxsports.com/live", "", ""),
    "nflplus": ("NFL+", 0, "https://www.nfl.com/plus/", "", "nfl"),
    "netflix": ("Netflix", 1, "https://www.netflix.com/", "https://www.netflix.com/search?q={}", ""),
    "appletv": ("Apple TV", 1, "https://tv.apple.com/", "https://tv.apple.com/search?term={}", "appletvplus"),
    "disney": ("Disney+", 1, "https://www.disneyplus.com/", "", "disney"),
    "hulu": ("Hulu", 1, "https://www.hulu.com/", "", ""),
    "prime": ("Prime Video", 1, "https://www.primevideo.com/", "https://www.primevideo.com/search?phrase={}", "amazonprime amazonprimevideo amazonvideo primevideo"),
    "hbomax": ("HBO Max", 1, "https://play.hbomax.com/", "", "hbo max"),
    "peacock": ("Peacock", 1, "https://www.peacocktv.com/", "", "peacocktv"),
    "paramount": ("Paramount+", 1, "https://www.paramountplus.com/", "", "paramount"),
    "starz": ("STARZ", 1, "https://www.starz.com/", "", "stars"),
    "crunchyroll": ("Crunchyroll", 1, "https://www.crunchyroll.com/", "https://www.crunchyroll.com/search?q={}", ""),
    "youtubetv": ("YouTube TV", 1, "https://tv.youtube.com/", "", ""),
    "sling": ("Sling TV", 1, "https://www.sling.com/", "", "sling"),
    "fubo": ("Fubo", 1, "https://www.fubo.tv/", "", "fubotv"),
    "youtube": ("YouTube", 2, "https://www.youtube.com/", "https://www.youtube.com/results?search_query={}", ""),
    "tubi": ("Tubi", 2, "https://tubitv.com/", "https://tubitv.com/search/{}", "tubitv toby"),
    "pluto": ("Pluto TV", 2, "https://pluto.tv/", "", "pluto"),
    "roku": ("The Roku Channel", 2, "https://therokuchannel.roku.com/", "", "roku rokuchannel"),
    "plex": ("Plex", 2, "https://watch.plex.tv/", "", ""),
    "kanopy": ("Kanopy", 2, "https://www.kanopy.com/", "", "canopy"),
    "twitch": ("Twitch", 2, "https://www.twitch.tv/", "https://www.twitch.tv/search?term={}", ""),
    "spotify": ("Spotify", 3, "https://open.spotify.com/", "https://open.spotify.com/search/{}", ""),
    "ytmusic": ("YouTube Music", 3, "https://music.youtube.com/", "https://music.youtube.com/search?q={}", ""),
    "applemusic": ("Apple Music", 3, "https://music.apple.com/", "https://music.apple.com/us/search?term={}", ""),
    "amazonmusic": ("Amazon Music", 3, "https://music.amazon.com/", "", ""),
    "pandora": ("Pandora", 3, "https://www.pandora.com/", "", ""),
    "iheart": ("iHeart", 3, "https://www.iheart.com/", "", "iheartradio"),
    "siriusxm": ("SiriusXM", 3, "https://www.siriusxm.com/player/", "", "sirius siriusxmradio"),
    "soundcloud": ("SoundCloud", 3, "https://soundcloud.com/", "https://soundcloud.com/search?q={}", ""),
    "tunein": ("TuneIn Radio", 3, "https://tunein.com/", "", "tunein"),
}


def plain(name):
    t = str(name or "").lower().replace("+", " plus")
    return re.sub(r"[^a-z0-9]|^the\b", "", t)


CALLED = {plain(w): k for k, (name, _, _, _, more) in SHOWS.items() for w in (name, k, *more.split())}


def named(host):
    """The service a typed address belongs to: these always open in the window he does not control."""
    host = re.sub(r"^www\.", "", str(host or "").lower())
    return next((k for k, s in SHOWS.items() if host == re.sub(r"^www\.", "", urlparse(s[2]).hostname)), "")


def listing():
    return {"groups": GROUPS, "called": CALLED, "shows": [{"id": k, "name": n, "group": g, "search": bool(s)} for k, (n, g, _, s, _) in SHOWS.items()]}


def where(show, words=""):
    """(address, did the search fit)"""
    _, _, home, search, _ = SHOWS[show]
    words = " ".join(str(words or "").split())[:120]
    return (search.format(quote(words, safe="")), True) if words and search else (home, not words)
