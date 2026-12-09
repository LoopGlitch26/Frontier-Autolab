"""Model providers: each turns (system, prompt) into text and a cost. The daemon owns tools and records.

The main way in is a model API with the person's own key: Anthropic's Messages API, or any OpenAI-compatible chat
API (OpenAI, Gemini, OpenRouter, a local Ollama, a custom endpoint). Cost is computed from the tokens each reply
reports and the provider's prices. Keys come from keys.KeyStore and are never put in a prompt or an error message.

claude-code (optional) drives the Claude Code CLI already on this machine, headless, with its built-in tools off and a
per-call budget, so Autolab never handles an API key. It runs from an empty folder with CLAUDE.md loading off, so
an agent sees only its role's prompt, not the person's own instructions; hooks stay on, so any recorder the person
runs (Tracekit, for one) still sees every call. mock answers offline from the call's context, for dry runs and
tests; its text is generic on purpose and the interface labels every dry run.
"""

import datetime
import hashlib
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

from .keys import ANTHROPIC_PRICES, CATALOG, WEB_SEARCH_PRICE
from .worlds import CHANNELS, SEGMENTS
from .worlds import LAYERS as SIM_LAYERS

TEMPLATES = pathlib.Path(__file__).resolve().parent / "templates"
# what the offline model "builds": a small web product, an example output and never a rule for real builds
SAMPLE = [TEMPLATES / "sample"]
SAMPLE_RUN = {"test": "python3 -I -B -m unittest discover -s tests -t .", "start": "python3 -E -s -B -m app.platform"}


class ProviderError(Exception):
    """A call that failed. `again`: another try could succeed (the service was busy or unreachable), unlike a failure
    that would repeat (a budget, a sign-in, a bad request). `cost`: what the failed call still cost, when known.
    `timed_out`: it hung for its whole timeout, so it is tried again only once."""

    def __init__(self, message, again=False, cost=None, timed_out=False):
        super().__init__(message)
        self.again, self.cost, self.timed_out = again, cost, timed_out


# what a busy or unreachable service says; anything else would fail again the same way
AGAIN_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}
AGAIN_TEXT = re.compile(r"\b(?:408|429|500|502|503|504|529)\b|overloaded|rate.?limit(?:ed)?\b|ECONNRESET|ETIMEDOUT|"
                        r"connection (?:error|reset|refused)|socket hang up|temporarily unavailable", re.I)
# a plan's limit, hours away (12-06, Claude Code: "You've hit your session limit · resets 4pm (<the person's zone>)")
USAGE_LIMIT = re.compile(r"usage limit|session limit|weekly limit|limit reached|hit your (?:\w+ )?limit|"
                         r"limit will reset|resets? (?:at |on )?\d", re.I)
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
RESETS = re.compile(r"resets?\s+(?:at\s+|on\s+)?(?:(" + "|".join(MONTHS) + r")[a-z]*\.?\s+(\d{1,2}),?\s+(?:at\s+)?)?"
                    r"(\d{1,2})(?::(\d{2}))?\s*([ap]m)\b(?:\s*\(([^)]+)\))?", re.I)


class UsageLimit(BaseException):
    """A plan's usage limit: no call can succeed until it resets, and it says nothing about the work. A BaseException,
    so no handler inside a stage takes it for a failed call, search or bet (12-06: a bench lab's bets were marked
    failed one by one, and the next eight labs failed at $0). The stage stops where it is, as in a crash, and continues
    from its record once the limit resets. `resets`: when, in epoch seconds, if the message says."""

    def __init__(self, message, cost=None, now=None):
        super().__init__(message)
        self.cost, self.resets = cost, resets_at(message, now)


def resets_at(text, now=None):
    """The next time a limit message says it resets ("resets 4pm (Europe/Lisbon)", "resets at 3:30am", a weekly
    limit's "resets Dec 9, 9am"), in epoch seconds, or None when it names no time of day."""
    m = RESETS.search(text or "")
    if not m:
        return None
    month, day, hour, minute, half, zone = m.groups()
    hour, minute = int(hour) % 12 + (12 if half.lower() == "pm" else 0), int(minute or 0)
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(zone.strip()) if zone else None
    except Exception:  # noqa: BLE001 - an unknown zone name: read the time as local
        tz = None
    start = datetime.datetime.fromtimestamp(time.time() if now is None else now, tz)
    if month:  # the next such date: this year's, or next year's once it has passed
        try:
            at = start.replace(month=MONTHS.index(month.lower()[:3]) + 1, day=int(day), hour=hour, minute=minute,
                               second=0, microsecond=0)
            return (at if at > start else at.replace(year=at.year + 1)).timestamp()
        except ValueError:  # a day the month doesn't have
            return None
    at = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return (at if at > start else at + datetime.timedelta(days=1)).timestamp()


class ClaudeCode:
    name = "claude-code"

    def __init__(self, model=None, timeout=600, tools=""):
        self.model = model
        self.timeout = timeout
        self.tools = tools  # none by default: the agent can only answer; the web search uses "WebSearch"

    @staticmethod
    def available():
        return shutil.which("claude") is not None

    def complete(self, system, prompt, budget, context=None):
        cmd = ["claude", "-p", "--output-format", "json", "--tools", self.tools, "--no-session-persistence",
               "--strict-mcp-config", "--system-prompt", system, "--max-budget-usd", f"{max(budget, 0.01):.2f}"]
        if self.tools:
            cmd += ["--allowedTools", self.tools]
        with tempfile.TemporaryDirectory() as empty:
            return self._run(cmd, prompt, empty, self.timeout, again=True,
                             max_output=self.output_tokens(system + prompt, budget))

    def output_tokens(self, text, budget):
        """Claude Code checks its budget only between turns, and one runaway reply wrote about 128,000 tokens, $1.29
        on a $1.00 cap (12-07, twice): each reply may write only what its budget pays for (reply_tokens)."""
        return reply_tokens(text, budget, *anthropic_prices(self.model)[:2])

    WORK_TOOLS = "Read,Write,Edit,Glob,Grep,Bash"
    WORK_TIMEOUT = 3600

    def work(self, system, task, cwd, budget, context=None):
        """A working session, as a person at a terminal: Claude Code's own coding harness, with the role's brief added
        to its system prompt and file and command tools in `cwd`, stopped at `budget` dollars. Returns its final report
        and its cost."""
        cmd = ["claude", "-p", "--output-format", "json", "--tools", self.WORK_TOOLS, "--allowedTools", self.WORK_TOOLS,
               "--no-session-persistence", "--strict-mcp-config", "--append-system-prompt", system,
               "--max-budget-usd", f"{max(budget, 0.01):.2f}"]
        return self._run(cmd, task, str(cwd), self.WORK_TIMEOUT, again=False,
                         max_output=self.output_tokens(system + task, budget))

    def _run(self, cmd, prompt, cwd, timeout, again, max_output):
        """`again`: a call that hangs is tried again, once (12-07: five calls stalled 375-445 s for $0.02 of output
        each, and one that hung 600 s left its question unanswered); an hour long working session is not started over."""
        if self.model:
            cmd = cmd + ["--model", self.model]
        env = {**os.environ, "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",  # the person's own memory files stay out of the lab
               "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(max_output)}
        try:
            proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
        except subprocess.TimeoutExpired as e:  # what a stopped call spent is unknown (docs/not-yet-tested.md)
            raise ProviderError(f"claude timed out after {timeout}s", again=again, timed_out=True) from e
        if proc.returncode != 0:
            try:  # the message says why (a plan's usage limit, a budget); the subtype alone said "success" (12-05)
                out = json.loads(proc.stdout)
                reason = str(out.get("result") or "").strip() or out.get("subtype")
                cost = float(out.get("total_cost_usd") or 0.0)
            except (ValueError, AttributeError, TypeError):
                reason, cost = None, None
            text = f"Claude Code stopped: {reason}"[:500] if reason else (proc.stderr or proc.stdout).strip()[-500:]
            raise _failure(text, cost)
        out = json.loads(proc.stdout)
        if out.get("is_error"):
            raise _failure(str(out.get("result"))[:500], float(out.get("total_cost_usd") or 0.0))
        self.last_usage = {**(out.get("usage") if isinstance(out.get("usage"), dict) else {}),
                           "duration_ms": out.get("duration_ms")}
        return out.get("result", ""), float(out.get("total_cost_usd") or 0.0)


API_VERSION = "2026-10-21"
# Anthropic re-runs a refused request on another model inside the same call when asked to (fallbacks: "default")
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-1"}
SEARCH_MODEL = "claude-sonnet-5-5"  # runs Anthropic's web search tool for labs that use the Anthropic API


def scrub(text, secret):
    return text.replace(secret, "[key]") if secret else text


def _again(text):
    return bool(AGAIN_TEXT.search(text)) and not USAGE_LIMIT.search(text)


def _failure(text, cost):
    """What a failed Claude Code call raises: a plan's usage limit, or a provider error."""
    return UsageLimit(text, cost) if USAGE_LIMIT.search(text) else ProviderError(text, again=_again(text), cost=cost)


def _request(url, headers, body=None, timeout=600, secret=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={**headers, "Content-Type": "application/json"},
                                 method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read(4000).decode("utf-8", "replace")
        try:
            err = json.loads(detail).get("error")
            detail = (err.get("message") if isinstance(err, dict) else err) or detail
        except (ValueError, AttributeError):
            pass
        raise ProviderError(scrub(f"HTTP {e.code}: {str(detail)[:400]}", secret), again=e.code in AGAIN_STATUS) from None
    except (urllib.error.URLError, OSError, ValueError) as e:  # unreachable, cut off, or a garbled answer
        raise ProviderError(scrub(f"could not reach the provider: {e}", secret), again=True) from None


MAX_REPLY = 16_000   # the most one reply may write


def anthropic_prices(model):
    """(input, output, cache read) dollars a million tokens; an unknown model at the dearest."""
    return ANTHROPIC_PRICES.get(model or "") or max(ANTHROPIC_PRICES.values())


def reply_tokens(text, budget, price_in, price_out):
    """The most tokens a reply may write so its call stays within `budget`: what the budget leaves after the prompt
    (a token counted per 2 bytes of UTF-8, more than any text has, so its cost is never underrated), at the output
    price; at least 1,000 (below what 1,000 tokens cost, a reply can pass its budget by that much), at most
    MAX_REPLY."""
    left = budget - len(text.encode("utf-8")) / 2 * price_in / 1e6
    return max(1000, min(MAX_REPLY, int(left / (price_out / 1e6))))


def anthropic_cost(model, usage):
    """Dollars for one reply, from the tokens it reports and Anthropic's list prices."""
    p_in, p_out, p_cache = anthropic_prices(model)
    tokens = (usage.get("input_tokens", 0) * p_in + usage.get("output_tokens", 0) * p_out
              + usage.get("cache_read_input_tokens", 0) * p_cache
              + usage.get("cache_creation_input_tokens", 0) * p_in * 1.25) / 1e6
    searches = (usage.get("server_tool_use") or {}).get("web_search_requests", 0)
    return tokens + searches * WEB_SEARCH_PRICE


class AnthropicAPI:
    """Anthropic's Messages API over plain HTTP: Autolab is standard-library only and runs on Python 3.9."""

    def __init__(self, model, store, timeout=600):
        self.model, self.store, self.timeout = model, store, timeout

    def _call(self, body):
        s = self.store.settings("anthropic")
        if not s["key"]:
            raise ProviderError("no Anthropic key: add one on the Providers screen")
        headers = {"x-api-key": s["key"], "anthropic-version": API_VERSION}
        if body["model"] in FALLBACK_MODELS:
            body["fallbacks"] = "default"
            headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
        out = _request(f"{s['base_url']}/v1/messages", headers, body, self.timeout, s["key"])
        if out.get("stop_reason") == "refusal":
            category = (out.get("stop_details") or {}).get("category")
            raise ProviderError(f"the model declined this request ({category or 'no category given'})")
        return out, anthropic_cost(out.get("model") or body["model"], out.get("usage") or {})

    def complete(self, system, prompt, budget, context=None):
        out, cost = self._call({"model": self.model, "system": system,
                                "max_tokens": reply_tokens(system + prompt, budget, *anthropic_prices(self.model)[:2]),
                                "messages": [{"role": "user", "content": prompt}]})
        return "".join(b.get("text", "") for b in out.get("content") or [] if b.get("type") == "text"), cost

    def search(self, query):
        """One web search through Anthropic's server-side search tool; returns (hits, cost)."""
        out, cost = self._call({"model": SEARCH_MODEL, "max_tokens": 4000,
                                "tools": [{"type": "web_search_20260209", "name": "web_search", "max_uses": 1}],
                                "messages": [{"role": "user", "content": f"Search the web for: {query}"}]})
        hits = []
        for block in out.get("content") or []:
            if block.get("type") == "web_search_tool_result" and isinstance(block.get("content"), list):
                hits += [{"url": r["url"], "title": r.get("title") or "", "snippet": ""} for r in block["content"]
                         if r.get("type") == "web_search_result" and str(r.get("url", "")).startswith(("http://", "https://"))]
        return hits[:6], cost


class OpenAICompatible:
    """Any OpenAI-compatible chat API: OpenAI, Gemini, OpenRouter, a local Ollama, or a custom endpoint."""

    def __init__(self, pid, model, store, timeout=600):
        self.pid, self.model, self.store, self.timeout = pid, model, store, timeout

    def complete(self, system, prompt, budget, context=None):
        spec, s = CATALOG[self.pid], self.store.settings(self.pid)
        if spec["needs_key"] and not s["key"]:
            raise ProviderError(f"no {spec['label']} key: add one on the Providers screen")
        if not s["base_url"]:
            raise ProviderError(f"{spec['label']} has no address set")
        headers = {"Authorization": f"Bearer {s['key']}"} if s["key"] else {}
        body = {"model": self.model, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        try:  # JSON mode keeps a smaller model's long replies parseable; every Autolab call asks for one JSON object
            out = _request(f"{s['base_url']}/chat/completions", headers, body, self.timeout, s["key"])
        except ProviderError as e:
            if "HTTP 400" not in str(e) or "response_format" not in str(e):
                raise
            body.pop("response_format")  # this endpoint has no JSON mode: ask without it
            out = _request(f"{s['base_url']}/chat/completions", headers, body, self.timeout, s["key"])
        message = ((out.get("choices") or [{}])[0].get("message") or {})
        text = message.get("content") if isinstance(message.get("content"), str) else ""
        usage = out.get("usage") or {}
        cost = (usage.get("prompt_tokens", 0) * (s["price_in"] or 0)
                + usage.get("completion_tokens", 0) * (s["price_out"] or 0)) / 1e6
        return text, cost


def list_models(pid, store, timeout=20):
    """The models a connected provider offers, asked of the provider itself."""
    spec, s = CATALOG[pid], store.settings(pid)
    if spec["kind"] == "cli":
        return list(spec["models"]) if ClaudeCode.available() else []
    if spec["needs_key"] and not s["key"]:
        raise ProviderError(f"no {spec['label']} key yet")
    if spec["kind"] == "anthropic":
        out = _request(f"{s['base_url']}/v1/models?limit=100", {"x-api-key": s["key"], "anthropic-version": API_VERSION},
                       timeout=timeout, secret=s["key"])
    else:
        if not s["base_url"]:
            raise ProviderError("no address set")
        out = _request(f"{s['base_url']}/models", {"Authorization": f"Bearer {s['key']}"} if s["key"] else {},
                       timeout=timeout, secret=s["key"])
    return sorted(str(m["id"]) for m in out.get("data") or [] if isinstance(m, dict) and m.get("id"))


def make_provider(pid, model, store):
    kind = CATALOG[pid]["kind"]
    if kind == "cli":
        return ClaudeCode(model)
    if kind == "anthropic":
        return AnthropicAPI(model, store)
    return OpenAICompatible(pid, model, store)


LAYERS = ["the verification layer", "the workflow layer", "the data layer", "the distribution layer"]
ANGLES = ["a narrow tool for one buyer", "a verification step others depend on", "a data asset that compounds",
          "a service that becomes software", "a marketplace for scarce expertise", "an API other builders embed",
          "a compliance workflow buyers must run", "a pricing and risk engine"]
FILLER = {"find", "startup", "startups", "build", "what", "should", "validate", "tool", "with", "that", "this", "from",
          "small", "into", "team", "would",
          # the New lab screen's quick starts: "Find a startup worth building in ..." made "worth building clinics"
          "worth", "building", "idea", "market", "best", "simulated", "replay", "frontier"}
FIGURE = re.compile(r"[$%]|\d{2,}")


class Mock:
    """Answers each call offline from its context. Same lab, same answers."""

    name = "mock"

    def __init__(self, delay=0.0):
        self.delay = delay  # seconds per call, so a person can watch a dry run; tests run with none

    def complete(self, system, prompt, budget, context=None):
        ctx = context or {}
        if self.delay:
            time.sleep(random.uniform(0.5, 1.5) * self.delay)
        rng = random.Random(hashlib.sha256(json.dumps(
            [ctx.get("seed"), ctx.get("call"), ctx.get("role"), ctx.get("turn"), ctx.get("task_id")]).encode()).hexdigest())
        handler = getattr(self, "_" + ctx.get("call", "unknown"), None)
        if handler is None:
            raise ProviderError(f"mock has no answer for call {ctx.get('call')!r}")
        return json.dumps(handler(ctx, rng)), 0.0

    @staticmethod
    def _topic(ctx):
        words = [w.lower() for w in re.findall(r"[A-Za-z][a-z]{3,}", ctx.get("goal", "")) if w.lower() not in FILLER]
        return " ".join(words[:4]) or "the market"

    @staticmethod
    def _figures(text):
        """Sentences carrying a real figure (a currency, a percentage or a number of two or more digits)."""
        return [s.strip() for s in re.split(r"(?<=\.)\s+", text) if FIGURE.search(s)]

    def _briefing(self, ctx, rng):
        quotes = []
        for src in ctx.get("sources", [])[:3]:
            sentences = self._figures(src["text"])
            if sentences:
                quotes.append({"source_id": src["id"], "quote": rng.choice(sentences)})
        return {"briefing": f"Dry-run briefing for {ctx['label']}: the lab looks at {self._topic(ctx)}. "
                            "Demand signals are mixed, buyers are reachable, and one step in the workflow is still "
                            "done by hand. Capital is available for narrow, measurable wedges.",
                "quotes": quotes}

    @staticmethod
    def _params(rng):
        return {"segment": rng.choice(SEGMENTS), "layer": rng.choice(SIM_LAYERS), "channel": rng.choice(CHANNELS),
                "price": rng.choice([29, 99, 249, 799, 2500])}

    def _proposal(self, ctx, rng, angle):
        topic = self._topic(ctx)
        out = {"title": f"{angle[0].upper()}{angle[1:]} for {topic}",
               "objective": f"Show that {angle} for {topic} has a paying first customer.",
               "test_plan": "Find buyer evidence and one price point; kill if no buyer signal."}
        if ctx.get("world") == "sim":
            out["params"] = self._params(rng)
        return out

    def _contract(self, ctx, rng):
        return {"title": f"{self._topic(ctx).capitalize()} lab",
                "customer": f"Small and mid-sized teams that handle {self._topic(ctx)} by hand, in the US",
                "constraints": "A team under 5 people, under $250k to first revenue, 12 months"}

    def _baseline(self, ctx, rng):
        return self._proposal(ctx, rng, "a general AI assistant")

    def _memo(self, ctx, rng):
        angle = rng.choice(ANGLES)
        return {"view": f"{ctx['title']}: for {self._topic(ctx)}, I would start with {angle}. "
                        "The first test is whether a named buyer pays before we build more.",
                "proposal": self._proposal(ctx, rng, angle),
                "playbook": "Apply: name the payer before the product." if ctx.get("playbook") else ""}

    def _topup(self, ctx, rng):
        parent = ctx.get("parent") or {}
        if ctx.get("kind") == "leap":
            return self._proposal(ctx, rng, rng.choice(ANGLES) + " (a leap)")
        change = rng.choice(["a narrower first buyer", "a lower entry price", "a partner channel"])
        out = {"title": f"{parent.get('title', 'Best bet')}: {change}"[:150],
               "objective": f"Beat {parent.get('label')} by changing one thing: {change}.",
               "test_plan": "Same test as the parent; keep only if the score rises."}
        if ctx.get("world") == "sim":
            base = dict(parent.get("params") or self._params(rng))
            if change == "a lower entry price":
                base["price"] = round(float(base.get("price") or 99) * 0.6)
            elif change == "a partner channel":
                base["channel"] = rng.choice(CHANNELS)
            else:
                base["price"] = round(float(base.get("price") or 99) * 1.5)
            out["params"] = base
        return out

    def _argue(self, ctx, rng):
        ids = ctx.get("claim_ids", [])
        against = [{"text": "No claim shows a buyer paying yet.", "claim_ids": []}]
        if rng.random() < 0.5:
            against.append({"text": "The evidence is pages and prices, not a signed customer.", "claim_ids": ids[:1]})
        return {"for": [{"text": f"Verified evidence {c} supports the bet.", "claim_ids": [c]} for c in ids[:3]],
                "against": against}

    def _critique(self, ctx, rng):
        return {"scores": [{"id": a["id"], "support": rng.randint(3, 6), "directness": rng.randint(2, 6),
                            "independence": rng.randint(2, 5)} if a["side"] == "for" else
                           {"id": a["id"], "support": 4, "directness": 5, "independence": 4}
                           for a in ctx.get("arguments", [])]}

    def _spec(self, ctx, rng):
        cites = " ".join(f"[{c}]" for c in ctx.get("claim_ids", [])[:3])
        return {"spec": f"# Product spec: {ctx.get('pick_title')}\n\nDry-run spec from the offline model.\n\n"
                        f"## User\nThe first customer named in the contract.\n\n## Job\nWork the most valuable open "
                        f"items first {cites}.\n\n## MVP\n- Add an item with its value.\n- List open items ranked by "
                        f"value and age.\n- Close an item.\n\n## Not yet\nIntegrations, accounts, billing."}

    def _build(self, ctx, rng):
        files = []
        for root in SAMPLE:
            for f in sorted(root.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts:
                    text = f.read_text(encoding="utf-8").replace("{{title}}", str(ctx.get("pick_title") or "The product"))
                    files.append({"path": str(f.relative_to(root)), "content": text})
        return {"name": "product", "files": files}

    def work(self, system, task, cwd, budget, context=None):
        """The offline model's working session: it writes the sample product and how to run it, as a dry run."""
        cwd = pathlib.Path(cwd)
        if self.delay:
            time.sleep(self.delay)
        for f in self._build(context or {}, None)["files"]:
            path = cwd / f["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f["content"], encoding="utf-8")
        (cwd / ".autolab").mkdir(exist_ok=True)
        (cwd / ".autolab" / "run.json").write_text(json.dumps(SAMPLE_RUN), encoding="utf-8")
        return ("Dry run: wrote the sample web product (a page, sign-up, the app and a pay link) and its tests; "
                "`.autolab/run.json` says how to test and start it."), 0.0

    def _sim_open(self, ctx, rng):
        return {"price": 200, "motion": "sold", "buyer_accounts": 1400, "tam_annual_usd": 1400 * 2400,
                "sales_cycle_months": 2, "decisions_per_seller": 20, "gross_margin": 0.8,
                "events": [{"month": 4, "text": "Dry-run fixture: a dated rule change", "fact": None}],
                "cites": {"sales_cycle_months": "bench:sales-cycle"}}

    DRY_CRUXES = [{"question": "Dry run: would a funded rival copy this within a year?", "side": "a funded rival",
                   "answer": "unknown", "known": False, "cites": []}]

    def _carried(self, later, settled):
        """The dry run's crux: new at the first decision, carried as C1 after, answered once `settled`."""
        if not later:
            return self.DRY_CRUXES
        return [{**self.DRY_CRUXES[0], "id": "C1", "status": "answered" if settled else "open",
                 "answer": "Dry run: no rival entered." if settled else "unknown"}]

    def _sim_plan(self, ctx, rng):
        q = int(ctx.get("quarter") or 0)
        return {"cruxes": self._carried(q > 0, q >= 2), "price": 200 if q < 3 else 240, "marketing": 1500 + 500 * q,
                "product": 2000,
                "eng_target": 1, "sales_target": 1 if q >= 2 else 0, "why": "Dry-run plan: hire a seller once leads come.",
                "raise": 300000 if q == 2 else 0, "stay_case": f"Dry-run stay case {q + 1}: leads still grow.",
                "applies": "#1" if q else "", "lesson": f"Dry-run lesson {q + 1}: leads follow marketing slowly."}

    def _sim_memo(self, ctx, rng):  # the frontier head revises the first lesson in quarter 3
        q, role = int(ctx.get("quarter") or 0), ctx.get("role")
        return {"recommendation": f"Dry-run memo from {role}: hold the price and add marketing slowly.",
                "applies": "#1" if q else "", "lesson": f"Dry-run {role} lesson {q + 1}: buyers decide slowly.",
                "revises": 1 if q == 2 and role == "frontier_head" else None}

    def _sim_attack(self, ctx, rng):
        return {"attacks": {role: f"Dry-run attack on {role}: waiting also costs cash." for role in ctx.get("roles") or []},
                "lesson": f"Dry-run red team lesson {int(ctx.get('quarter') or 0) + 1}: doing nothing is not safe."}

    # a week of running the startup for real, as a dry run: interviews first, then a build toward what was learned
    def _ops_memo(self, ctx, rng):
        week = int(ctx.get("week") or 1)
        return {"recommendation": f"Dry-run memo from {ctx.get('role')}: interview two named buyers before building more.",
                "intents": [{"name": "pursue_customer", "args": {"kind": "interview", "who": "Dry-run buyer"}}],
                "applies": "#1" if week > 1 else "", "lesson": f"Dry-run {ctx.get('role')} week {week}: ask before building."}

    def _ops_attack(self, ctx, rng):
        return {"attacks": {role: f"Dry-run attack on {role}: interviews cost a week too." for role in ctx.get("roles") or []},
                "lesson": f"Dry-run red team week {ctx.get('week')}: a week without a customer is a week lost."}

    def _ops_plan(self, ctx, rng):
        week = int(ctx.get("week") or 1)
        return {"plan": {"focus": {"build": 0.3, "sell": 0.7}, "build_focus": [{"target": "the blocker buyers named",
                                                                               "share": 1}] if week > 1 else []},
                "decisions": [{"name": "set_offer", "args": {"product": "Dry-run product", "customer": "small clinics",
                                                             "price": 99, "price_basis": "recurring", "motion": "sold"}},
                              {"name": "pursue_customer", "args": {"kind": "interview", "who": f"North Clinic (week {week})",
                                                                   "why_them": "dry run"}},
                              {"name": "pursue_customer", "args": {"kind": "interview", "who": f"South Clinic (week {week})",
                                                                   "why_them": "dry run"}}],
                "why": f"Dry-run week {week}: learn the blocker from two named clinics.", "applies": "#1",
                "stay_case": "Dry-run: no evidence against the idea yet.", "lesson": f"Dry-run CEO week {week}: talk first.",
                "claims": [{"type": "tests_passed", "args": {}}], "cruxes": self._carried(week > 1, week > 2)}

    def _ops_record(self, ctx, rng):
        return {"showed": f"Dry-run reveal for week {ctx.get('week')}: one clinic replied.",
                "learned": {"P1": "Dry run: their blocker is the monthly reconciliation."},
                "lesson": f"Dry-run record week {ctx.get('week')}: a reply beats a guess."}

    def _ops_outreach(self, ctx, rng):
        return {"messages": [{"pursuit": pid, "to": "the clinic's public contact page", "subject": "A question about "
                              "your paperwork", "body": f"Dry-run message for {pid}. You can say no and we won't write "
                              "again."} for pid in ctx.get("pursuits") or []]}

    def _sim_rates(self, ctx, rng):  # a round closes with a fair chance at most of what was asked
        q = int(ctx.get("quarter") or 0)
        out = {name: {"rates": self._sim_side(1 + 0.25 * q if name == "A" else 1)} for name in ctx.get("plans") or ("A", "B")}
        for name in ctx.get("raising") or []:
            out[name]["funding"] = {"chance": 0.8, "amount": 200000, "why": "dry run"}
        return {**out, "lesson": f"Dry-run record lesson {q + 1}: clinics pay for proof."}

    SIM_BRANCHES = (("Dry run: lean, one seller", 240, 1000, 1, 1), ("Dry run: sales-heavy", 240, 2500, 1, 3),
                    ("Dry run: higher price", 400, 1500, 0, 1))  # lean enough to live long enough to pivot

    def _sim_search(self, ctx, rng):  # the last branch pivots to the team's second idea in quarter 5
        ideas, q = ctx.get("ideas") or [], int(ctx.get("quarter") or 0)
        out = {f"C{i + 1}": {"strategy": text, "price": price, "marketing": marketing, "product": 2000,
                             "eng_target": eng, "sales_target": sales}
               for i, (text, price, marketing, eng, sales) in enumerate(self.SIM_BRANCHES)}
        if q >= 4 and len(ideas) > 1:
            out[f"C{len(out)}"]["idea"] = ideas[1]
        return {"branches": out}

    @staticmethod
    def _sim_side(grow):
        return {
            "lead_rate": {"range": [15 * grow, 30 * grow, 55 * grow], "cite": "bench:free-to-paid", "why": "dry run"},
            "referral_rate": {"range": [0, 0.02, 0.05], "cite": "bench:nrr", "why": "dry run"},
            "win_rate": {"range": [0.06, 0.1, 0.16], "cite": "bench:payback", "why": "dry run"},
            "churn_rate": {"range": [0.01, 0.025, 0.06], "cite": "bench:retention-by-price", "why": "dry run"},
            "expansion_rate": {"range": [0, 0.005, 0.01], "why": "dry run: no source given"}}

    def _chat(self, ctx, rng):
        label, score = ctx.get("pick_label"), ctx.get("pick_score")
        return {"reply": f"Dry-run reply from the {ctx.get('title')}: the offline model answers \"{ctx.get('question')}\" "
                         "only with this line; a real model answers from the lab's record.",
                "claims": [{"type": "score", "args": {"bet": label, "value": score}}] if label and score is not None else []}

    def _repair(self, ctx, rng):
        return {"note": "Restored the template's files.", "files": self._build(ctx, rng)["files"]}

    def _report(self, ctx, rng):
        cites = ctx.get("claim_ids", [])
        why = "\n".join(f"- Verified evidence [{c}]." for c in cites[:4]) or "- No verified evidence."
        return {"report": f"# Final report: {ctx.get('pick_title')}\n\nDry-run report from the offline model; the "
                          f"scores and evidence ids are real records of this run.\n\n## The pick\n{ctx.get('pick_title')}, "
                          f"score {ctx.get('pick_score')}.\n\n## Why\n{why}\n\n## Risks\n- The evidence is pages "
                          f"and prices, not payments.\n\n## Next 30 days\n- Put the MVP in front of five named "
                          f"customers and ask for a paid pilot."}

    def _shortlist(self, ctx, rng):
        ids = [p["task_id"] for p in ctx.get("proposals", [])]
        rng.shuffle(ids)
        return {"bets": ids[:4], "why": "These four test different layers and each has a buyer to ask."}

    def _position(self, ctx, rng):
        return {"position": f"{ctx['name']}: back the bet with the strongest buyer evidence; "
                            "keep the kill criteria tight."}

    def _red_team(self, ctx, rng):
        return {"attacks": [{"task_id": t["id"], "risk": "Buyer interest may not survive a price.",
                             "kill_criteria": "Kill if fewer than 3 of 10 named buyers agree to a paid pilot."}
                            for t in ctx.get("tasks", [])],
                "hindsight_flags": []}

    def _decision(self, ctx, rng):
        tasks = ctx.get("tasks", [])
        done = [t for t in tasks if t["status"] == "completed"] or tasks
        best = max(done, key=lambda t: t.get("score") or 0) if done else None
        return {"cruxes": self._carried(str(ctx.get("label") or "Cycle 1") != "Cycle 1", False),
                "plain": f"A tool that helps {self._topic(ctx)} teams finish one manual weekly job faster. They pay a "
                         "monthly fee per team. For example, a five-person team saves an afternoon a week. (Dry-run "
                         "text from the offline model.)",
                "company": f"{self._topic(ctx).title()} Co.", "chosen_bet": best["id"] if best else None,
                "thesis": f"Own {rng.choice(LAYERS)} for {self._topic(ctx)}.",
                "layer": rng.choice(LAYERS), "wedge": best["title"] if best else "none",
                "first_customer": "A mid-sized operations team", "plan": "Pilot, price, then repeat in one segment.",
                "kills": [t["title"] for t in tasks if t["status"] == "failed"],
                "keeps": ["buyer list", "evidence base"],
                "kill_criteria": ["No paid pilot within two quarters"],
                "dissent": [{"who": "Red Team Lead", "why": "The evidence is interviews, not payments."}],
                "predictions": [{"claim": "At least one paid pilot signs", "by": "the next cycle", "probability": 0.6}],
                "claims": [{"type": "score", "args": {"bet": best["id"], "value": best.get("score")}}]
                if best and best.get("score") is not None else []}

    def _judge(self, ctx, rng):
        names = ctx.get("subscores", [])
        return {"reveal": f"Dry-run review of {ctx['label']}: the call is coherent and the evidence is thin.",
                "subscores": {n: rng.randint(4, 8) for n in names},
                "lessons": ["Name the payer before the product.", "Treat interviews as a lead, not proof."]}

    def _idea_turn(self, ctx, rng):
        reply = self._idea_step(ctx, rng)
        return {**reply, "notes": f"Plan: test {ctx.get('task_title', 'the bet')} with buyer evidence, then a finding and "
                                  f"a metric. Last done (turn {ctx.get('turn', 0) + 1}): {reply['say']}"}

    def _question_turn(self, ctx, rng):
        """A question: search, read, cite and count as a bet does, then answer from those claims."""
        turn, last = ctx.get("turn", 0), ctx.get("last_results", [])
        if turn < 3:
            reply = self._idea_step(ctx, rng)
        else:
            cited = [r["result"]["claim_id"] for r in last if r["tool"] in ("cite", "query_data") and r["ok"]]
            counted = [r["result"]["claim_id"] for r in last if r["tool"] == "query_data" and r["ok"]]
            reply = {"say": "Answering from what the sources and the data show.", "actions": [
                {"tool": "answer", "args": {"text": "Dry-run answer: the count in the data, with the quoted sources "
                                                    "beside it.", "claim_ids": cited[:3],
                                            "value_claim": counted[0] if counted else None}}]} if cited else {
                "say": "Nothing verified to answer from.", "actions": [{"tool": "fail", "args": {"reason": "no evidence"}}]}
        return {**reply, "notes": f"Plan: answer from cited sources and counted data. Turn {turn + 1}: {reply['say']}"}

    def _idea_step(self, ctx, rng):
        turn, last = ctx.get("turn", 0), ctx.get("last_results", [])
        if ctx.get("world") == "sim":
            return self._sim_turn(ctx, rng, turn)
        if turn == 0:
            return {"say": "Looking for buyer and market evidence.",
                    "actions": [{"tool": "search", "args": {"query": ctx.get("task_title", "")}}]}
        if turn == 1:
            hits = next((r["result"] for r in last if r["tool"] == "search" and r["ok"]), [])
            urls = [h["url"] for h in hits[:rng.choice([1, 2, 3])]]
            return {"say": f"Reading the {len(urls)} best sources.", "actions": [{"tool": "fetch", "args": {"url": u}} for u in urls]}
        if turn == 2:
            pages = [(r["result"]["source_id"], self._figures(r["result"]["text"])) for r in last if r["tool"] == "fetch" and r["ok"]]
            picks = [(sid, figs[0]) for sid, figs in pages if figs] + [(sid, figs[1]) for sid, figs in pages if len(figs) > 1]
            return {"say": "Citing the passages that carry figures and counting buyers in the data.",
                    "actions": [{"tool": "cite", "args": {"source_id": sid, "quote": q}} for sid, q in picks[:3]] + [
                        {"tool": "query_data", "args": {"url": "dryrun://data/fixture-firms.csv",
                                                        "filter": {"segment": "mid-sized"}}}]}
        claims = [r["result"]["claim_id"] for r in last if r["tool"] == "cite" and r["ok"]]
        counted = [r["result"]["claim_id"] for r in last if r["tool"] == "query_data" and r["ok"]]
        if len(claims) < 2:
            return {"say": "Not enough evidence to support the bet.",
                    "actions": [{"tool": "fail", "args": {"reason": "fewer than two verified quotes"}}]}
        return {"say": "Recording the signal and closing the test.", "actions": [
            {"tool": "record_metric", "args": {"name": "signal", "claim_id": claims[0]}},
            *[{"tool": "record_fact", "args": {"field": "buyers", "claim_id": c}} for c in counted[:1]],
            {"tool": "record_fact", "args": {"field": "comparable", "claim_id": claims[0], "name": "An earlier tool for "
                                             "the same buyers", "outcome": rng.choice(["operating", "shut_down"])}},
            {"tool": "add_finding", "args": {"text": "Buyer evidence and market numbers point the same way.",
                                             "claim_ids": claims[:2]}},
            {"tool": "complete", "args": {"summary": "Evidence supports a narrow first test with one buyer."}}]}

    def _sim_turn(self, ctx, rng, turn):
        params, tests = dict(ctx.get("params") or {}), ctx.get("tests", [])
        if turn == 0:
            return {"say": "Running a first pilot.", "actions": [{"tool": "market_test", "args": params}]}
        if turn == 1:
            price = float(params.get("price") or 99)
            return {"say": "Trying a lower and a higher price.",
                    "actions": [{"tool": "market_test", "args": {**params, "price": round(price * 0.5)}},
                                {"tool": "market_test", "args": {**params, "price": round(price * 2)}}]}
        if len(tests) < 2:
            return {"say": "Too few pilots ran.", "actions": [{"tool": "fail", "args": {"reason": "fewer than two pilots"}}]}
        best = max(tests, key=lambda t: t["score"])
        return {"say": "Standing behind the best pilot.", "actions": [
            {"tool": "add_finding", "args": {"text": "Price moves the score; the best pilot is the one to build on.",
                                             "claim_ids": [t["claim_id"] for t in tests[:2]]}},
            {"tool": "complete", "args": {"claim_id": best["claim_id"], "summary": "Best of three pilots."}}]}
