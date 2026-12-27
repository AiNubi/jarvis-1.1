"""Small private settings typed on the menu pages (city, calendar address, channels). settings.json is never uploaded or served."""
import json
import os
import threading

_lock = threading.RLock()


def read(path, empty):
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
        return got if isinstance(got, type(empty)) else empty
    except (OSError, ValueError):
        return empty


def write(path, obj):
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)


class Prefs:
    def __init__(self, home):
        self.file = home / "settings.json"

    def get(self, key, default=None):
        return read(self.file, {}).get(key, default)

    def put(self, **new):
        with _lock:
            write(self.file, {**read(self.file, {}), **new})


LONG = 12000                                                         # letters: the most anyone may type or say into one box


def line(text, most=200):
    return " ".join(str(text or "").split())[:most]
