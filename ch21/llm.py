"""Minimal Anthropic Messages API client for the live labs (stdlib only).

Reads ANTHROPIC_API_KEY from the environment; the key is never printed or stored, and any key-like string in a
response is redacted. `system` may be a string or a list of content blocks (so a block can carry cache_control).
Model: LAB_MODEL, default claude-haiku-5-5. No temperature is sent; give max_tokens of at least ~600, because the
model thinks before it answers and a small budget can come back with no text."""
import json, os, re, time, urllib.request, urllib.error

MODEL = os.environ.get("LAB_MODEL", "claude-haiku-5-5")
KEYLIKE = re.compile(r"sk-ant-[A-Za-z0-9_-]+")

def ask(system, user, max_tokens=800):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("set ANTHROPIC_API_KEY to run the live labs")
    body = json.dumps({"model": MODEL, "max_tokens": max_tokens, "system": system,
                       "messages": [{"role": "user", "content": user}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    for attempt in range(4):
        try:
            out = json.load(urllib.request.urlopen(req, timeout=90))
            text = "".join(b.get("text", "") for b in out["content"] if b.get("type") == "text")
            if not text.strip() and out.get("stop_reason") == "max_tokens":
                raise RuntimeError("budget spent on thinking before any text; raise max_tokens")
            return KEYLIKE.sub("[redacted]", text).strip(), out["usage"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 529, 500) and attempt < 3:
                time.sleep(5 * (attempt + 1)); continue
            raise
