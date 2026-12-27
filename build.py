"""The indexer: every .md file under NOTES becomes a star in viewer/graph-data.js.

Run it after editing notes by hand:  python build.py
server.py uses the same functions, so a note captured by voice is linked the same way.
"""
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NOTES = ROOT / "notes"                      # change this line to point at another notes folder
GRAPH_FILE = ROOT / "viewer" / "graph-data.js"
EXCERPT = 700

WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")


def read_note(path, notes_dir=None):
    """One note as a dict. 'text' stays on the server; only the excerpt goes to the browser."""
    notes_dir = Path(notes_dir or NOTES)
    text = path.read_text(encoding="utf-8", errors="replace")
    rel = path.relative_to(notes_dir)
    group = rel.parts[-2] if len(rel.parts) > 1 else "notes"
    body = re.sub(r"^\s*---\n.*?\n---\n", "", text, count=1, flags=re.S)
    body = re.sub(r"^\s*#\s+.*\n", "", body, count=1)
    body = WIKILINK.sub(lambda m: m.group(1).strip(), body).strip()
    return {"label": path.stem, "group": group, "file": rel.as_posix(),
            "excerpt": body[:EXCERPT], "text": text}


def _wikilinks(note):
    return {w.strip().lower() for w in WIKILINK.findall(note["text"])}


def _mentions(note, title):
    return re.search(r"(?<!\w)" + re.escape(title.lower()) + r"(?!\w)", note["text"].lower()) is not None


def linked(a, b):
    """True when one note mentions the other's title, or both share a [[wikilink]]."""
    return _mentions(a, b["label"]) or _mentions(b, a["label"]) or bool(_wikilinks(a) & _wikilinks(b))


def scan(notes_dir=None):
    notes_dir = Path(notes_dir or NOTES)
    paths = sorted(notes_dir.rglob("*.md"), key=lambda p: p.as_posix().lower())
    return [read_note(p, notes_dir) for p in paths]


def make_links(notes):
    return [{"source": i, "target": j}
            for i in range(len(notes)) for j in range(i + 1, len(notes))
            if linked(notes[i], notes[j])]


def public_node(index, note):
    """The id is ALWAYS the index in the nodes array: everything looks nodes up by it."""
    return {"id": index, "label": note["label"], "group": note["group"],
            "file": note["file"], "excerpt": note["excerpt"]}


def write_graph(notes, links, out=None):
    out = Path(out or GRAPH_FILE)
    graph = {"nodes": [public_node(i, n) for i, n in enumerate(notes)], "links": links}
    data = json.dumps(graph, ensure_ascii=False, indent=1).replace("</", "<\\/")
    tmp = out.with_suffix(".tmp")
    tmp.write_text("const GRAPH = " + data + ";\n", encoding="utf-8")
    os.replace(tmp, out)


if __name__ == "__main__":
    found = scan()
    edges = make_links(found)
    write_graph(found, edges)
    print(f"{len(found)} notes, {len(edges)} links -> {GRAPH_FILE}")
