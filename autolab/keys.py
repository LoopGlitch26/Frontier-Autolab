"""Model providers a person can connect, and the keys they give Autolab.

A key is typed once on the Providers screen, goes from the browser to this machine's daemon only, and is saved in
the data folder in a file only this user can read (mode 600). It is never sent back to the interface (only its last
four characters), never logged, never put in a prompt, and never given to code an agent wrote. An environment
variable works too, for people who keep keys there. A built-in provider's address is fixed, so its key can only go
to that provider; only a custom or local endpoint's address can be changed.
"""

import json
import os
import pathlib
import threading
import urllib.parse

# kind: "anthropic" speaks the Messages API, "openai" the OpenAI-compatible chat API, "cli" drives an installed CLI
CATALOG = {
    "anthropic": {"label": "Anthropic", "kind": "anthropic", "base_url": "https://api.anthropic.com",
                  "env": "ANTHROPIC_API_KEY", "needs_key": True, "editable_url": False,
                  "models": ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2",
                             "claude-fable-5-1"]},
    "openai": {"label": "OpenAI", "kind": "openai", "base_url": "https://api.openai.com/v1",
               "env": "OPENAI_API_KEY", "needs_key": True, "editable_url": False, "models": []},
    "gemini": {"label": "Google Gemini", "kind": "openai",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
               "env": "GEMINI_API_KEY", "needs_key": True, "editable_url": False, "models": []},
    "openrouter": {"label": "OpenRouter", "kind": "openai", "base_url": "https://openrouter.ai/api/v1",
                   "env": "OPENROUTER_API_KEY", "needs_key": True, "editable_url": False, "models": []},
    # any model server on this computer (Ollama, LM Studio, llama.cpp, vLLM...); the id stays "ollama", its first default
    "ollama": {"label": "Local models", "kind": "openai", "base_url": "http://127.0.0.1:11434/v1",
               "env": None, "needs_key": False, "editable_url": True, "free": True, "models": []},
    "custom": {"label": "Custom endpoint", "kind": "openai", "base_url": "", "env": None, "needs_key": False,
               "key_optional": True, "editable_url": True, "models": []},
    "claude-code": {"label": "Claude Code", "kind": "cli", "base_url": "", "env": None, "needs_key": False,
                    "editable_url": False,
                    "models": ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-1"]},
}

# Anthropic list prices in dollars per million tokens: input, output, cache read (platform.claude.com pricing page,
# read 2026-12-04). Five-minute cache writes cost 1.25 times input. Haiku 5.5's price holds for prompts up to 100K
# tokens. Web search costs $10 per 1,000 searches on top of tokens.
ANTHROPIC_PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-fable-5-2": (8.00, 40.00, 0.20),
    "claude-fable-5-1": (10.00, 50.00, 0.25),
}
WEB_SEARCH_PRICE = 0.01  # dollars per search


def is_local(url):
    """True for an address on this computer: a model served here costs nothing per token."""
    host = urllib.parse.urlparse(url or "").hostname or ""
    return host in ("localhost", "127.0.0.1", "::1") or host.endswith(".localhost")


class KeyStore:
    def __init__(self, data_dir):
        self.path = pathlib.Path(data_dir) / "providers.json"
        self.lock = threading.Lock()

    def _load(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else {}

    def _save(self, saved):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(saved, f)
        os.chmod(tmp, 0o600)
        tmp.replace(self.path)

    def settings(self, pid):
        """Everything Autolab needs to call a provider, key included. For the engine only, never for the interface."""
        if pid not in CATALOG:
            raise KeyError(pid)
        spec = CATALOG[pid]
        with self.lock:
            saved = self._load().get(pid, {})
        key = saved.get("key") or (os.environ.get(spec["env"]) if spec["env"] else None)
        base = saved.get("base_url") if spec["editable_url"] and saved.get("base_url") else spec["base_url"]
        return {"key": key, "base_url": (base or "").rstrip("/"), "price_in": saved.get("price_in"),
                "price_out": saved.get("price_out"), "source": "saved" if saved.get("key") else
                ("environment" if key else None)}

    def update(self, pid, key=None, base_url=None, price_in=None, price_out=None, forget=False):
        if pid not in CATALOG:
            raise KeyError(pid)
        spec = CATALOG[pid]
        with self.lock:
            saved = self._load()
            entry = saved.get(pid, {})
            if forget:
                entry.pop("key", None)
            if key is not None:
                key = str(key).strip()
                if not key or len(key) > 400 or any(c.isspace() for c in key):
                    raise ValueError("a key is one line with no spaces")
                entry["key"] = key
            if base_url is not None:
                if not spec["editable_url"]:
                    raise ValueError(f"{spec['label']}'s address is fixed")
                url = str(base_url).strip().rstrip("/")
                if not url.startswith(("http://", "https://")):
                    raise ValueError("the address starts with http:// or https://")
                entry["base_url"] = url
            for name, value in (("price_in", price_in), ("price_out", price_out)):
                if value is not None:
                    value = float(value)
                    if not 0 <= value <= 1000:
                        raise ValueError("a price is dollars per million tokens, 0 to 1000")
                    entry[name] = value
            saved[pid] = entry
            self._save(saved)

    def public(self, pid):
        """What the interface may see: never the key, only whether there is one and its last four characters."""
        s = self.settings(pid)
        return {"source": s["source"], "key_hint": f"…{s['key'][-4:]}" if s["key"] else None,
                "base_url": s["base_url"], "price_in": s["price_in"], "price_out": s["price_out"]}
