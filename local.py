"""The free brain: the same two calls as model.py, answered by Ollama on this PC. Nothing leaves the machine.

Requests and replies keep the shape of the Claude API, so no other file has to know which brain is in use.
"""
import http.client
import json
import socket
import urllib.error
import urllib.request

import model

# context is the model's whole memory in tokens: more needs more graphics memory
DEFAULTS = {"url": "http://127.0.0.1:11434", "model": "gemma4:12b", "context": 32768, "keep_alive": "30m"}
KEEP_IMAGES = 2                          # only the newest screenshots are sent again; older ones would fill the memory
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def conf():
    return {**DEFAULTS, **{k: v for k, v in (model.config().get("ollama") or {}).items() if v not in (None, "")}}


def _error(err, name):
    try:
        message = str(json.loads(err.read().decode("utf-8", "replace")).get("error") or "")
    except Exception:
        message = ""
    return _said(message, name, err.code)


def _said(message, name, code=None):
    low = message.lower()
    if "tool" in low and ("json" in low or "invalid argument" in low):    # the model wrote its answer in a form that cannot be read
        return model.ModelError("garbled", "My answer came out garbled, sir; please ask me again.")
    if code == 404 or "not found" in low:
        return model.ModelError("no_local_model", f"The local model {name} is not installed; run: ollama pull {name}")
    if "context" in low or "too long" in low or "truncat" in low:
        return model.ModelError("too_large", "That was too much for the local model's memory; try something shorter.")
    if "memory" in low or "vram" in low or "cuda" in low:
        return model.ModelError("busy", "The graphics card is out of memory; close whatever else is using it and ask again.")
    return model.ModelError("bad_request", "The local model could not answer: " + (message[:160] or f"error {code}") + ".")


def _parts(content):
    return [{"type": "text", "text": content}] if isinstance(content, str) else list(content or [])


def _messages(system, messages):
    """Claude-shaped messages in, Ollama-shaped messages out."""
    out = [{"role": "system", "content": system if isinstance(system, str) else "\n\n".join(p["text"] for p in system)}]
    names = {}
    for m in messages:
        text, images, calls, after = [], [], [], []
        for p in _parts(m["content"]):
            kind = p.get("type")
            if kind == "text":
                text.append(p["text"])
            elif kind == "image":
                images.append(p["source"]["data"])
            elif kind == "tool_use":
                names[p["id"]] = p["name"]
                calls.append({"id": p["id"], "function": {"name": p["name"], "arguments": p.get("input") or {}}})
            elif kind == "tool_result":
                inner = _parts(p.get("content"))
                images += [q["source"]["data"] for q in inner if q.get("type") == "image"]
                said = " ".join(q["text"] for q in inner if q.get("type") == "text")
                after.append({"role": "tool", "tool_name": names.get(p["tool_use_id"], ""), "tool_call_id": p["tool_use_id"],
                              "content": said or "The picture follows."})
        out += after
        if text or images or calls:
            msg = {"role": m["role"], "content": "\n\n".join(text) or ("This is the screen now." if images else "")}
            if images:
                msg["images"] = images
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
    left = KEEP_IMAGES
    for msg in reversed(out):
        if "images" in msg:
            keep = msg["images"][-left:] if left else []
            left -= len(keep)
            if keep:
                msg["images"] = keep
            else:
                del msg["images"]
                msg["content"] = "(an older screenshot, no longer shown)"
    return out


def _open(system, messages, tools, name, effort, max_tokens, streaming):
    c = conf()
    name = name or model.section("model")["model"]
    sent = _messages(system, messages)
    size = sum(len(m["content"]) + len(json.dumps(m.get("tool_calls", ""))) for m in sent) // 3 + 1200 * sum(len(m.get("images", [])) for m in sent)
    room = int(c["context"]) - size - len(json.dumps(tools or [])) // 3
    if room < 256:
        raise model.ModelError("too_large", "That was too much for the local model's memory; try something shorter.")
    body = {"model": name, "messages": sent, "stream": streaming, "keep_alive": c["keep_alive"],
            "think": str(effort or "low") not in ("low", "none"),          # effort "medium" or more: think before answering
            "options": {"num_ctx": int(c["context"]), "num_predict": min(max_tokens, room)}}
    if tools:
        body["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""), "parameters": t["input_schema"]}}
                         for t in tools]
    try:
        req = urllib.request.Request(str(c["url"]).rstrip("/") + "/api/chat", json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
        return name, _opener.open(req, timeout=600)
    except urllib.error.HTTPError as err:
        raise _error(err, name) from None
    except (urllib.error.URLError, socket.timeout, OSError, ValueError, http.client.HTTPException):
        raise model.ModelError("no_ollama", "Ollama is not answering; start the Ollama app and ask me again.") from None


def _dropped():
    return model.ModelError("network", "The local model stopped before it had finished; ask me again.")


def claude(system, messages, tools=None, name=None, effort=None, max_tokens=2000):
    for left in (2, 1, 0):                                           # a garbled answer is a slip of the model: the next one is usually fine
        try:
            return _once(system, messages, tools, name, effort, max_tokens)
        except model.ModelError as e:
            if e.kind != "garbled" or not left:
                raise


def _once(system, messages, tools, name, effort, max_tokens):
    name, res = _open(system, messages, tools, name, effort, max_tokens, False)
    try:
        with res:
            reply = json.loads(res.read().decode("utf-8"))
    except (OSError, ValueError, http.client.HTTPException):
        raise _dropped() from None
    if reply.get("error"):
        raise _said(str(reply["error"]), name)
    msg = reply.get("message") or {}
    content = [{"type": "text", "text": msg["content"]}] if (msg.get("content") or "").strip() else []
    for i, call in enumerate(msg.get("tool_calls") or []):
        f = call.get("function") or {}
        args = f.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        content.append({"type": "tool_use", "id": str(call.get("id") or f"call_{reply.get('created_at', '')}_{i}"), "name": str(f.get("name") or ""),
                        "input": args if isinstance(args, dict) else {}})
    stop = "max_tokens" if reply.get("done_reason") == "length" else "tool_use" if msg.get("tool_calls") else "end_turn"
    return {"role": "assistant", "model": reply.get("model") or name, "content": content, "stop_reason": stop}


def stream(system, messages, name, effort, max_tokens, on_text, should_stop):
    name, res = _open(system, messages, None, name, effort, max_tokens, True)
    out = {"text": "", "model": name, "stop_reason": None}
    try:
        with res:                                                    # leaving early closes the line, and Ollama stops work
            for raw in res:
                if should_stop():
                    out["stop_reason"] = "stopped"
                    return out
                if not raw.strip():
                    continue
                ev = json.loads(raw)
                if ev.get("error"):
                    raise _said(str(ev["error"]), name)
                piece = (ev.get("message") or {}).get("content") or ""
                if piece:
                    out["text"] += piece
                    on_text(piece)
                if ev.get("done"):
                    out["stop_reason"] = "max_tokens" if ev.get("done_reason") == "length" else "end_turn"
                    return out
    except (OSError, ValueError, http.client.HTTPException):
        raise _dropped() from None
    raise _dropped()


def release():
    """Hand the graphics card back, so a film can have all of it. The next question loads the model again."""
    c = conf()
    try:
        base = str(c["url"]).rstrip("/")
        with _opener.open(base + "/api/ps", timeout=5) as r:
            loaded = [m["name"] for m in json.loads(r.read())["models"]]
        ours = {model.section(s)["model"] for s in model.ROLES} | {c.get("adult_model")}
        for name in ours & set(loaded):
            _opener.open(urllib.request.Request(base + "/api/generate", json.dumps({"model": name, "keep_alive": 0}).encode("utf-8"),
                                                {"Content-Type": "application/json"}), timeout=30).close()
    except (OSError, ValueError, KeyError, http.client.HTTPException):
        pass                                                         # not running, so not in the way
