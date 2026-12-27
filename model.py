"""The one door to the model. Everything Jarvis asks goes through claude() or stream().

config.json, model.provider: "ollama" is the free local model (local.py), "claude" is the paid Claude API.
"""
import http.client
import json
import socket
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_FILE = ROOT / "config.json"
URL = "https://api.anthropic.com/v1/messages"
VERSION = "2023-06-01"              # still served; 2026-10-21 is the newest and also works with these requests
PLACEHOLDER = "PUT-YOUR-KEY-HERE"


class ModelError(Exception):
    """str(e) is always one plain sentence that can be spoken. kind says which failure it was."""

    def __init__(self, kind, sentence):
        super().__init__(sentence)
        self.kind = kind


# failures that another model cannot fix
FATAL = {"missing_key", "bad_key", "no_credit", "config", "no_ollama", "no_local_model"}


def config():
    """Read on every call, so an edit to config.json works without a restart."""
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise ModelError("config", "I cannot find config.json in the project folder.")
    except ValueError:
        raise ModelError("config", "config.json is not valid JSON; a missing quote or comma, most likely.")


# the sections that name a Claude model, and the line of the "ollama" section that can give each its own local one
ROLES = {"model": "chat_model", "simlab": "simulation_model", "sculpt": "bench_model", "takeover": "takeover_model"}


def is_local(conf=None):
    return str(((conf or config()).get("model") or {}).get("provider") or "claude").strip().lower() == "ollama"


def section(name, defaults=None):
    """One section of config.json. While Ollama is switched on, every Claude model name in it reads as the local model."""
    conf = config()
    out = {**(defaults or {}), **(conf.get(name) or {})}
    if name in ROLES and is_local(conf):
        ollama = conf.get("ollama") or {}
        out["model"] = out["fallback"] = str(ollama.get(ROLES[name]) or ollama.get("model") or local.DEFAULTS["model"])
        out["local"] = True
    return out


def key_is_set():
    """True when there is nothing left to type in: the local model needs no key."""
    if is_local():
        return True
    key = str(section("model").get("api_key") or "").strip()
    return bool(key) and key != PLACEHOLDER


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The key must never follow a redirect to another host."""

    def redirect_request(self, *a, **k):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _http_error(err, model):
    try:
        body = json.loads(err.read().decode("utf-8", "replace")).get("error") or {}
    except Exception:
        body = {}
    kind, message = str(body.get("type", "")), str(body.get("message", ""))
    return _api_error(err.code, kind, message, model)


def _api_error(code, kind, message, model):
    low = message.lower()
    if code == 402 or kind == "billing_error" or "credit balance" in low:
        return ModelError("no_credit", "The Anthropic account has no credit left; add some under Billing in the Console.")
    if code == 401 or kind == "authentication_error":
        return ModelError("bad_key", "Anthropic refused the API key in config.json; it looks wrong or revoked.")
    if code in (403, 404) or kind in ("permission_error", "not_found_error") or "data retention" in low:
        return ModelError("no_model", f"This account cannot use the model {model}; check the model line in config.json.")
    if code == 429 or kind == "rate_limit_error":
        return ModelError("rate", "Anthropic says we are asking too often, or have reached a spending limit; try again shortly.")
    if code == 413 or kind == "request_too_large":
        return ModelError("too_large", "That request was too large to send.")
    if (code or 0) >= 500 or kind in ("overloaded_error", "api_error", "timeout_error"):
        return ModelError("busy", "Anthropic is busy or having trouble; try again in a moment.")
    return ModelError("bad_request", "Anthropic did not accept the request: " + (message[:160] or f"error {code}") + ".")


def _request(system, messages, tools, model, effort, max_tokens, streaming, extra, beta):
    conf = section("model")
    if not key_is_set():
        raise ModelError("missing_key", "My API key is missing; type it into config.json in the project folder.")
    model = model or conf.get("model")
    body = {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages,
            "output_config": {"effort": effort or conf.get("effort") or "low"}}
    if tools:
        body["tools"] = tools
    if streaming:
        body["stream"] = True
    body.update(extra or {})
    headers = {"x-api-key": str(conf["api_key"]).strip(), "anthropic-version": VERSION,
               "content-type": "application/json"}
    if beta:
        headers["anthropic-beta"] = beta
    try:
        req = urllib.request.Request(URL, json.dumps(body).encode("utf-8"), headers, method="POST")
        return model, _opener.open(req, timeout=120 if streaming else 600)
    except urllib.error.HTTPError as err:
        raise _http_error(err, model) from None
    except ValueError:                       # a key with a line break or odd characters in it
        raise ModelError("bad_key", "The API key in config.json contains characters a key cannot have.") from None
    except (urllib.error.URLError, socket.timeout, OSError, http.client.HTTPException):
        raise ModelError("network", "I could not reach Anthropic; check the internet connection.") from None


def _check_refusal(stop_reason):
    if stop_reason == "refusal":
        raise ModelError("refusal", "The model declined to answer that one.")


def claude(system, messages, tools=None, model=None, effort=None, max_tokens=2000, extra=None, beta=None):
    """One request, one reply (the API's own dict). extra/beta are used only by the hands, and only with Claude."""
    if is_local():
        return local.claude(system, messages, tools, model, effort, max_tokens)
    model, res = _request(system, messages, tools, model, effort, max_tokens, False, extra, beta)
    try:
        with res:
            reply = json.loads(res.read().decode("utf-8"))
    except (OSError, ValueError, http.client.HTTPException):
        raise ModelError("network", "The connection to Anthropic dropped before the answer arrived.") from None
    _check_refusal(reply.get("stop_reason"))
    return reply


def stream(system, messages, model, effort, max_tokens, on_text, should_stop):
    """The same request read as server-sent events. Returns {text, model, stop_reason}."""
    if is_local():
        return local.stream(system, messages, model, effort, max_tokens, on_text, should_stop)
    model, res = _request(system, messages, None, model, effort, max_tokens, True, None, None)
    out = {"text": "", "model": model, "stop_reason": None}
    try:
        with res:
            for raw in res:                  # ping events keep this loop turning during long thinking
                if should_stop():
                    out["stop_reason"] = "stopped"
                    return out
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                ev = json.loads(line[5:])
                kind = ev.get("type")
                if kind == "message_start":
                    out["model"] = ev["message"].get("model") or model
                elif kind == "content_block_delta" and ev["delta"].get("type") == "text_delta":
                    out["text"] += ev["delta"]["text"]
                    on_text(ev["delta"]["text"])
                elif kind == "message_delta":
                    out["stop_reason"] = ev["delta"].get("stop_reason") or out["stop_reason"]
                elif kind == "error":
                    e = ev.get("error") or {}
                    raise _api_error(None, str(e.get("type", "")), str(e.get("message", "")), model)
                elif kind == "message_stop":
                    break
    except (OSError, ValueError, http.client.HTTPException):
        raise ModelError("network", "The connection to Anthropic dropped in the middle of the answer.") from None
    _check_refusal(out["stop_reason"])
    return out


def text_of(reply):
    return "".join(p.get("text", "") for p in reply.get("content", []) if p.get("type") == "text").strip()


def tools_of(reply):
    return [p for p in reply.get("content", []) if p.get("type") == "tool_use"]


import local  # noqa: E402  (last: local.py uses the names above)
