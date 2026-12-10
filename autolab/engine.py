"""The lab engine: an agent manager running a task graph and an evidence layer through the charter's loop.

One thread runs a lab. The CEO settles a startup contract whose metric and evaluator are fixed in code. Each cycle:
briefing -> (first cycle) a baseline bet -> department memos -> the bet frontier -> Red Team -> board -> judge.
The frontier keeps up to five idea agents running; as any one finishes, code scores its bet against the world, the
Red Team re-checks a big jump, and the CEO tops the frontier up with a refinement of the best bet or, about one time
in five, a creative leap, until a bet reaches the success bar or the cycle's cap. After the last cycle the lab writes
a product spec, builds an MVP with tests, and writes its final report into the lab's workspace.

Numbers enter the record only through code: a quote becomes a claim only after it is found once in the saved
source, a metric is read by code from a verified quote, and a simulated market's score is computed, never typed.
"""

import contextlib
import hashlib
import io
import json
import math
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import zipfile
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from . import claimcheck, data, org, proof, sandbox, security, sim, tracekit_link
from .db import new_id
from .compute import check_compute, describe, run_tests_elsewhere
from .store import held_elsewhere, hold_folder
from .keys import CATALOG, KeyStore, is_local
from .providers import SEARCH_MODEL, AnthropicAPI, ClaudeCode, Mock, ProviderError, UsageLimit, make_provider
from .web import DRY_RUN_DATA, DRY_RUN_PAGES, LiveWeb, OfflineWeb, claude_code_search
from .worlds import CHANNELS, LAYERS, SEGMENTS, SimulatedMarket, evidence_score

FRONTIER = 5  # bets tested at once
MAX_BETS = 8  # bets tested per cycle, top-ups included; the baseline is extra
IDEA_TURNS = 8
LOG_KEEP = 30  # a role's recent steps listed in full each turn; its notes carry the older ones
NOTES_MAX = 1500  # characters of notes a role keeps
SIM_PILOTS = 3  # market tests per bet
SUCCESS, KILL = 75.0, 40.0
GOAL_MARGIN = 10.0  # the goal needs a bet this far above the baseline too, so the one-prompt idea can't end the search
JUDGE_SLOTS = 3  # arguments kept per side when a bet is argued for and against
# The top bets are judged this many times and the scores averaged before the board decides: on 12-04 one bet on the
# same evidence scored 71.3, 68.5 and 57.4 in single judgings. Every bet is screened with one judging, and the top
# JUDGE_TOP are confirmed, so the budget still covers refinements.
JUDGE_RUNS, JUDGE_TOP = 3, 3
REVIEW_ANSWERS = ("yes", "unsure", "no")
TEST_RESULTS = ("passed", "failed", "unclear")
# testing bets may use this share of the cap; the rest is kept for the board, build and report, which cost at most
# ~$0.50 in three real $5 runs (12-04), so 20% holds twice that and leaves room to refine the best bet
FRONTIER_SHARE = 0.8
BET_COST_FLOOR = 0.25  # dollars reserved for a bet before any bet in the lab has finished
BET_SHARE_LIMIT = 2  # a bet's research may spend twice its even share of the testing budget (see _bet_limit)
FAILED_TURNS_STOP = 3  # an idea agent stops after this many turns in a row in which no tool call worked
COMBINE = {"multiply": (lambda a, b: a * b, "{a} × {b}"), "divide": (lambda a, b: a / b, "{a} ÷ {b}"),
           "add": (lambda a, b: a + b, "{a} + {b}"), "subtract": (lambda a, b: a - b, "{a} − {b}"),
           # a percentage asked for comes out in percent (12-07: a "by what percentage" answer was read as 0.4646)
           "percent_change": (lambda a, b: (a - b) / b * 100, "({a} − {b}) ÷ {b} × 100"),
           "percent_of": (lambda a, b: a / b * 100, "{a} ÷ {b} × 100")}
SIM_RUNS, SIM_TARGET = 300, 50_000  # paths per plan; the monthly revenue a plan is asked to reach by month 24
SIM_SCRIPTED = {"marketing": 500, "product": 3000, "eng_target": 0, "sales_target": 0}  # the paper's do-little founder
# the paper's 100% mark: a search that knows the engine's rules plays whole plans (their budget: 4 episodes per
# opening); the plan worth the most at month 24 is the mark
SIM_SEARCH = 4
SIM_PIVOTS = 3  # the team may pivot to the lab's next best researched bets
# the paper's three departments write each quarter's memos; the Red Team attacks them; the CEO decides
SIM_DEPARTMENTS = ("frontier_head", "product", "gtm")
# running it for real: the paper's founders act on at most 8 decisions a month, plus 4 for each executive, and pursue
# 10 named customers a month (action.yaml); ours act weekly, so the limits are a month's over 4.33 weeks (12-05: we
# had applied the monthly limits each week, 4.3 times theirs)
OPS_MONTHLY_DECISIONS = 8
OPS_PER_EXECUTIVE = 4
OPS_PURSUITS = 3  # 10 a month
WEEKS_A_MONTH = 4.33
OPS_NAMES = ("set_strategy", "set_offer", "pursue_customer", "start_raise", "hire", "shut_down")
OPS_KINDS = ("interview", "contract", "partnership")
SIM_NAMES = {"A": "the CEO's plan", "B": "the do-little plan"}
COSTLY_CALL = 0.25  # one call costing this much is put on the timeline with its token counts
CALL_RESERVE = 0.05  # the lab asks before spending once this or less is left, so no call starts it can't afford
CALL_HOLD = 2.0  # the most one model call may spend, held from the room left while it runs: above the costliest real
# turn ($1.71, 12-04), and small enough that three calls run side by side on a $5 cap
SEARCH_HOLD = 0.10  # what Claude Code's web search is given (web.claude_code_search)
RETRY_DELAYS = (10, 60, 300)  # seconds before each new try when the service was busy or unreachable


def try_again(e, failed):
    """Whether a failed call is tried again after `failed` failures: a busy service up to len(RETRY_DELAYS) times, a
    call that hung for its whole timeout once (12-07: hangs were stalls that a new try gets past; a call that is truly
    long would hang as long again)."""
    return e.again and failed < (1 if e.timed_out else len(RETRY_DELAYS))
# stages that resume after a restart (docs/architecture/record.md). The simulation and a week start again from the lab as
# it was when they began and replay the record; research carries on from what it saved, each step safe to run again.
RESUMABLE = {"research": "_run_lab", "operate": "_operate", "week": "_run_week"}
CONTINUED = {"research": "Research", "operate": "The simulation", "week": "The real week"}
# A stage paused at a plan's usage limit continues by itself once the limit resets: at the time the message names (and
# LIMIT_SLACK after), else LIMIT_RETRY later; after LIMIT_TRIES pauses in a row with nothing paid for in between it
# waits for the person's /continue, so a long limit makes no stream of empty runs
LIMIT_SLACK, LIMIT_RETRY, LIMIT_TRIES = 120, 30 * 60, 3
QUESTION_SHARE = 0.9  # of a question lab's cap, what its research agent may spend; the rest covers what is in flight
OBSERVE_PART = 100_000  # characters in one observe: under Tracekit's 512 KiB even at four bytes a character
# every name a question's stage signs with (_tk_action, the model calls, the notes it writes): its own tools, which read
# only public sources, so Tracekit lets their queries to a site found by search through while only they run (12-07:
# TK-P003 held three such queries in round 2 and cost two answers); a question is the person's own and public
QUESTION_TK_TOOLS = ["WebSearch", "WebFetch", "autolab.read", "autolab.cite", "autolab.combine", "autolab.record_metric",
                     "autolab.compute", "autolab.answer", "autolab.fail", "autolab.model", "Write"]
# a question that asks for a percentage, not a change in percentage points (_answer: never answered with a ratio)
PERCENT_ASKED = re.compile(r"(?i)\bper\s?cent(?:age)?\b(?!\s+points?)|%")
# the template build's test command, as it runs and, quoted, as Tracekit decides it
TEMPLATE_TESTS_ARGS = [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."]
TEMPLATE_TESTS = shlex.join(TEMPLATE_TESTS_ARGS)


def observe_parts(texts):
    """Texts as parts Tracekit takes in one observe each (at most 200 items and OBSERVE_PART characters), a long text
    cut at whitespace, so no host or link is split between two parts."""
    pieces = []
    for text in texts:
        while len(text) > OBSERVE_PART:
            cut = max(text.rfind(c, 0, OBSERVE_PART) for c in " \n\t")
            cut = cut if cut > 0 else OBSERVE_PART
            pieces.append(text[:cut])
            text = text[cut:]
        pieces.append(text)
    part, size = [], 0
    for piece in pieces:
        if part and (len(part) == 200 or size + len(piece) > OBSERVE_PART):
            yield part
            part, size = [], 0
        part.append(piece)
        size += len(piece)
    if part:
        yield part
MAX_RESUMES = 3  # restarts in one run after which the app keeps the lab stopped instead of dying in it again
MAX_CLAIMS = 6  # claims one message may carry
WHY_TRIALS = 2  # times each variant of the board's decision is asked again in "what moved the pick"
NO_RUN = ""  # the run of a record entry that belongs to no run (a file written, a terminal command): never replayed
TERMINAL_TIMEOUT = 120  # seconds a command from the terminal may run
TERMINAL_KEEP = 20_000  # characters of each output stream kept in the record
# environment variables a terminal command never sees, so a secret can't be printed into a record that exports
SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL|AUTH|COOKIE|SESSION", re.I)
LAB_COMMANDS = (("/help", "this list"), ("/status", "where the lab is, its spend and its best bet"),
                ("/record", "whether the record is intact, and its head"),
                ("/verify <path>", "whether a file is still exactly what the lab wrote"),
                ("/claims", "every claim checked so far: proven, unproven, failed"), ("/files", "the lab's files"),
                ("/ask <role> <question>", "ask a role, as in its chat"), ("/stop", "stop the lab"),
                ("/continue [dollars]", "carry on a stage that ended early, paying nothing twice (dollars: more to spend)"),
                ("/check <url> <number | \"quote\">", "whether a source really holds a number or a passage someone cites"),
                ("/proof", "with Tracekit: close the terminal's signed run, verify it, save its bundle"),
                ("/why [go <dollars>]", "what moved the board's pick: its estimate, then go with a budget"))
JUMP = 1.2  # a bet scoring this far above the best so far is checked again
# The fact sheet: the same checked facts for every bet, each number read by code from a cited quote and refused when
# outside its range (12-04: a year was read as "2025%" and nothing caught it). Decision engine research, 12-04.
FACT_RANGES = {"buyers": (1, 1e9), "affected_pct": (0, 100), "pain_usd_year": (0, 1e8), "spend_usd_year": (0, 1e8)}
OUTCOMES = ("operating", "raised", "acquired", "shut_down")
# Share of a startup cohort not shut down after six to seven years: 2,707 of 4,369 US startups founded in 2018 had
# closed by January 2025 (Carta, Peter Walker; checked in the base-rate report of 12-03). A bet's base rate starts
# here and moves toward its own comparables, with this prior counted as PRIOR_WEIGHT companies.
BASE_PRIOR, PRIOR_WEIGHT = 0.38, 4
STEP_STAGE = {"briefing": 0, "baseline": 1, "memos": 1, "testing": 2, "red_team": 3, "board": 3, "judge": 3, "done": 4}
STAGES = [("research", "search", "Research"), ("bets", "lightbulb", "Bets"), ("validate", "flask-conical", "Validate"),
          ("decide", "scale", "Decide"), ("build", "code-xml", "Build MVP"), ("report", "rocket", "Launch plan")]
METRIC = {"sim": "Simulated revenue after 24 months against the best any bet could earn (0 to 100; a quarter of the best scores 50)",
          "founder": "For-and-against score: the strongest case for the bet against the strongest case against it, "
                     "argued from verified evidence only (0 to 100; 50 is an even case)",
          "history": "For-and-against score from the era's verified record; answer keys are not wired in yet (0 to 100)"}
EVALUATOR = {"sim": "A market with hidden rules, seeded for this lab and frozen at start; scored in code",
             "founder": "The Auditor argues each bet both ways from its verified claims, The Record scores every argument, "
                        "and code computes the score; it is not yet checked against known outcomes",
             "history": "The Auditor and The Record judge each bet both ways; The Record reveals what happened and "
                        "scores each call"}
PATH_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$")
BUILD_BUDGET = 5.0  # the most one engineering session may spend; the lab's own cap still applies
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "data", ".autolab"}  # not shown as the product's files
FINAL = {"completed", "failed", "cancelled"}
# "mn" and "bn" too: a source's "3.8mn podcasts" read as 3.8 and a report's correctly cited "3.8M" was flagged (12-09);
# lower case only, so "3 MN clinics" or "55401 MN" (Minnesota) stay plain numbers
SCALE_WORD = r"(%|percent|thousand|million|billion|(?:(?-i:mn|bn)|[kmb])\b)?"
NUM = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*" + SCALE_WORD, re.I)
SCALE = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "mn": 1e6, "billion": 1e9, "b": 1e9, "bn": 1e9}
BUCKET = {"needs_input": "needs_input", "failed": "failed", "review": "review", "running": "running",
          "stopping": "running", "stopped": "done"}


class Stopped(Exception):
    pass


class TracekitRefused(ProviderError):
    """Tracekit's signer refused or held one of the lab's own actions, which did not run. A provider error, so the
    person sees it where any failed call shows ("<role> could not answer: Tracekit refused ..."), with its reason;
    the held budget is settled as on any failure. A decide-only replay of 5,636 real actions raised none; the first
    real bench lab, with results, raised 6 of 572, 4 of them a gap of ours since fixed (own-products.md)."""


def norm(text):
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip()


def numbers(text):
    """Every number in a passage, with thousand/million/billion applied; percentages stay as written."""
    return [float(m.group(1).replace(",", "")) * SCALE.get((m.group(2) or "").lower(), 1.0) for m in NUM.finditer(text)]


UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
WORD_NUM = re.compile(rf"\b({'|'.join(TENS)})(?:[- ]({'|'.join(UNITS[1:10])}))?\b|\b({'|'.join(UNITS)})\b", re.I)


def word_numbers(text):
    """Numbers from 0 to 99 written in words, as in "Seventy-one percent"."""
    out = []
    for m in WORD_NUM.finditer(text):
        if m.group(1):
            out.append(float(20 + 10 * TENS.index(m.group(1).lower()) + (UNITS.index(m.group(2).lower()) if m.group(2) else 0)))
        else:
            out.append(float(UNITS.index(m.group(3).lower())))
    return out


HEDGE = re.compile(r"(?:about|around|roughly|approximately|approx\.?|nearly|almost|close to|some|~)\s*\$?\s*$", re.I)


def _rounds_to(value, written, held):
    """A number written as rounded ("roughly $1B" for a cited 0.99 billion) matches a held one that rounds to it at
    the written number's significant digits."""
    digits = written.replace(",", "")
    sig = len(digits.replace(".", "").lstrip("0")) if "." in digits else len(digits.lstrip("0").rstrip("0")) or 1
    return held != 0 and abs(float(f"{held:.{sig}g}") - value) <= 1e-9 * max(1.0, abs(value))


def stray_numbers(text, cited):
    """Numbers a finding states that none of its cited claims hold: the check that stops "80%" standing in for a
    cited 0.8. Small counts (0-10) and years written plainly are allowed, since a finding may say "3 sources" or
    "by 2026"; a money amount or a percentage is always checked. A number the text marks as rounded ("about",
    "roughly") matches a held one that rounds to it (12-04: "roughly $1B" for a cited 0.99 billion was flagged)."""
    held = set()
    for c in cited:
        if c.get("type") not in ("data", "derived", "computed"):  # these hold only what code computed, not the words around it
            held.update(numbers(c["content"]) + word_numbers(c["content"]))
        if c.get("type") == "derived":
            held.update(float(v) for v in ((c.get("basis") or [{}])[0].get("inputs") or []))
        if c.get("value") is not None:
            held.add(float(c["value"]))
    stray = []
    for m in NUM.finditer(text):
        value = float(m.group(1).replace(",", "")) * SCALE.get((m.group(2) or "").lower(), 1.0)
        marked = text[max(0, m.start() - 1):m.start()] == "$" or (m.group(2) or "").lower() in ("%", "percent")
        plain_count = value.is_integer() and (0 <= value <= 10 or 1900 <= value <= 2100) and not m.group(2)
        if plain_count and not marked:
            continue
        rounded = HEDGE.search(text[max(0, m.start() - 30):m.start()])
        if not any(abs(value - h) <= 0.005 * max(1.0, abs(h)) or (rounded and _rounds_to(value, m.group(1), h))
                   for h in held):
            stray.append(m.group(0).strip())
    return stray


TERM = r"\$?\s*(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*" + SCALE_WORD
CALC = re.compile(TERM + r"\s*([×x*÷/+−-])\s*" + TERM + r"\s*(=|≈|~)\s*(?:about\s*|roughly\s*)?" + TERM, re.I)
PCT_OF = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+" + TERM + r"\s*(=|≈|~|is|equals)\s*(?:about\s*|roughly\s*)?" + TERM, re.I)
OPS = {"×": lambda a, b: a * b, "x": lambda a, b: a * b, "*": lambda a, b: a * b, "÷": lambda a, b: a / b,
       "/": lambda a, b: a / b, "+": lambda a, b: a + b, "-": lambda a, b: a - b, "−": lambda a, b: a - b}


def _term(number, unit):
    value = float(number.replace(",", "")) * SCALE.get((unit or "").lower(), 1.0)
    return value / 100 if (unit or "").lower() in ("%", "percent") else value


def arithmetic_errors(text):
    """Every calculation a text states ("194,720 x $56,790 = $11.06B", "27% of 120,000 = 32,400") worked out again
    by code: (calculations checked, the ones that do not add up). A result written as rounded ("=" with "about", or
    "≈") may round to the stated digits. The narrow, checkable part of formal verification: one research service's
    own sample report stated an expected value of $260-305M where its formula gives $255-295M (12-05)."""
    checked, errors = 0, []
    for m in CALC.finditer(text):
        a, op, b = _term(m.group(1), m.group(2)), m.group(3), _term(m.group(4), m.group(5))
        stated = _term(m.group(7), m.group(8))
        if op in "÷/" and b == 0:
            continue
        checked += 1
        got = OPS[op.lower()](a, b)  # a percentage on either side is a fraction here (_term), so both compare alike
        if not (abs(got - stated) <= 0.01 * max(abs(stated), 1e-9) or _rounds_to(stated, m.group(7), got)):
            errors.append(f"{' '.join(m.group(0).split())}: that works out to {data.show(got)}")
    for m in PCT_OF.finditer(text):
        share, base, stated = float(m.group(1)) / 100, _term(m.group(2), m.group(3)), _term(m.group(5), m.group(6))
        checked += 1
        got = share * base
        if not (abs(got - stated) <= 0.01 * max(abs(stated), 1e-9) or _rounds_to(stated, m.group(5), got)):
            errors.append(f"{' '.join(m.group(0).split())}: that works out to {data.show(got)}")
    return checked, errors


CITE = re.compile(r"\[\s*(clm_\w+(?:\s*,\s*clm_\w+)*)\s*\]")  # any id, so a made-up one is caught too


def citation_problems(text, claim_of):
    """Each sentence of a report that cites claims ([clm_...]) may state only numbers those claims hold, and each id it
    cites must be a verified claim of this lab, checked on the report the founder reads. A sentence that cites nothing (a plan, a prediction) is not checked. Returns (sentences
    checked, problems)."""
    checked, problems = 0, []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        ids = [i.strip() for m in CITE.finditer(sentence) for i in m.group(1).split(",")]
        if not ids:
            continue
        checked += 1
        cited = {i: claim_of(i) for i in dict.fromkeys(ids)}
        line = " ".join(re.sub(r"\(\s*\)", "", CITE.sub("", sentence)).split())
        where = f': "{line[:160]}"' if line else ""
        for i, c in cited.items():
            if c is None:
                problems.append(f"cites {i}, which is not a claim of this lab{where}")
            elif c["status"] != "verified":
                problems.append(f"cites {i}, which no longer holds ({c['status']}){where}")
        stray = stray_numbers(line, [c for c in cited.values() if c])
        if stray:
            problems.append(f"states {', '.join(stray)}, which its cited claims do not hold{where}")
    return checked, problems


def parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("the reply held no JSON object")
    return json.loads(text[start:end + 1])


INVOKE = re.compile(r'<invoke name="([A-Za-z_]+)">(.*?)</invoke>', re.S)
PARAM = re.compile(r'<parameter name="([A-Za-z_]+)">(.*?)</parameter>', re.S)


def turn_reply(text):
    """A research turn's reply: the JSON object asked for, or, when the model writes its tool calls as <invoke> blocks
    (12-07: 14 of 22 turns in a sealed fact-set round, whose JSON reading then took a filter argument for the whole reply
    and ran nothing), those calls as its actions, each parameter read as JSON when it is JSON (a filter, a list, a
    number) and as text otherwise (a URL), beside the say and notes the reply also holds."""
    calls = INVOKE.findall(text)
    if not calls:
        return parse_json(text)

    def value(v):
        try:
            return json.loads(v.strip())
        except ValueError:
            return v.strip()
    try:
        out = parse_json(INVOKE.sub("", text))
    except ValueError:
        out = {}
    out = out if isinstance(out, dict) and ("say" in out or "notes" in out) else {}
    actions = out.get("actions") if isinstance(out.get("actions"), list) else []
    # a call with no parameters is no call (12-07: a degenerate reply of empty blocks and hundreds of </invoke> ran
    # five empty calls on a question's last turn); a reply with nothing else to run is unusable, so it is asked again
    actions += [{"tool": name, "args": {k: value(v) for k, v in PARAM.findall(body)}} for name, body in calls
                if PARAM.search(body)]
    if not actions:
        raise ValueError("its tool calls carry no parameters")
    return {**out, "actions": actions}


def script_block(method):
    """A computed claim's script and the URLs it fetched, in an answer's file, so whoever reads the number sees how it
    was made; empty for any other claim."""
    if "code" not in method:
        return ""
    more = f"\n  - and {method['more_urls']} more" if method.get("more_urls") else ""
    return (f"\n\n  The script ({method.get('script')}):\n\n  ```python\n" + "\n".join(
        f"  {line}" for line in method["code"].splitlines()) + "\n  ```\n\n  What it fetched:\n"
        + "".join(f"  - {u}\n" for u in method.get("urls") or []) + more)


def own_file(path):
    """A regular file that is the lab's own: a symbolic or hard link is never listed or exported, since one that code
    on this machine plants in the workspace could be any file of the person's (12-07 reviews)."""
    try:
        return path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
    except OSError:
        return False


def publisher(url):
    """Who stands behind a source: its registered domain (data.sec.gov and www.sec.gov are one publisher; bbc.co.uk
    keeps its country part); a lab's own corpus (dryrun://, briefing://) is named by its scheme."""
    parts = urllib.parse.urlsplit(str(url))
    if parts.scheme not in ("http", "https"):
        return parts.scheme or "unknown"
    labels = (parts.hostname or "").removeprefix("www.").split(".")
    keep = 3 if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in ("co", "com", "gov", "ac", "org", "net",
                                                                            "edu") else 2
    return ".".join(labels[-keep:]) or "unknown"


def dicts(value):
    """The objects in a list a model returned; a model can send any shape, so anything else is dropped."""
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


CRUX_STATUSES = ("answered", "sharpened", "overturned", "open")


def carry_cruxes(ledger, cruxes, when):
    """A chain of decisions' cruxes over time (12-07: where each position moved, and when): a crux
    the decider carries by its id gets a dated entry (answered, sharpened, overturned or still open, and its answer);
    a new one gets the next id. -> the new ledger; the old one is not changed."""
    ledger = [dict(c, history=list(c["history"])) for c in ledger or []]
    by_id = {c["id"]: c for c in ledger}
    for c in cruxes:
        status = c.get("status") if c.get("status") in CRUX_STATUSES else ("answered" if c.get("known") else "open")
        entry = {"when": when, "status": status, "answer": c.get("answer") or "", "cites": c.get("cites") or []}
        old = by_id.get(c.get("id") or "")
        if old:
            old["history"].append(entry)
        else:
            new = {"id": f"C{len(ledger) + 1}", "question": c["question"], "side": c.get("side") or "", "history": [entry]}
            ledger.append(new)
            by_id[new["id"]] = new
    return ledger


def open_cruxes(ledger):
    """The cruxes of a ledger still live: open or sharpened at their last entry."""
    return [c for c in ledger or [] if c["history"][-1]["status"] in ("open", "sharpened")]


def cruxes_of(out):
    """A decider's own cruxes (org.CRUXES_RULE) as text a person reads: at most 8, each field cut to a few lines.
    `known` is the decider's yes only when it says so; without it, an answer that says "unknown" anywhere is open
    (12-06: "Probably not ... Treat as unknown" showed as answered)."""
    def known(c):
        if c.get("status") in CRUX_STATUSES:  # a carried crux: answered or overturned is known, the others are open
            return c["status"] in ("answered", "overturned")
        if isinstance(c.get("known"), bool):
            return c["known"]
        return bool(c.get("answer")) and "unknown" not in str(c.get("answer")).lower()
    return [{"question": str(c["question"])[:300], "side": str(c.get("side") or "")[:120],
             "answer": str(c.get("answer") or "")[:500], "known": known(c),
             "cites": [str(x)[:40] for x in c.get("cites") or [] if isinstance(x, (str, int))][:6]
             if isinstance(c.get("cites"), list) else [],
             **({"id": str(c["id"])[:8]} if c.get("id") else {}),
             **({"status": c["status"]} if c.get("status") in CRUX_STATUSES else {})}
            for c in dicts(out.get("cruxes")) if str(c.get("question") or "").strip()][:8]


def middle(scores):
    """The middle of several judgings of one bet (the mean of the middle two when even). On 12-04 one judging in
    three often fell 15-20 points below the other two (43.6 beside 63.0 and 63.9), and the mean followed it; the
    middle does not. A trimmed mean, which is what the middle of three is, combined forecasts best in Halawi et al."""
    s = sorted(scores)
    n = len(s)
    return round(s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2, 1)


MARKET_FILLER = {"small", "independent", "us", "u", "s", "the", "and", "of", "for", "mid", "sized", "size", "local"}


def same_market(a, b):
    """True when two named markets are one kind of customer: every meaningful word of the shorter name is in the
    longer ("independent pharmacies" and "pharmacies"). 12-04: five of ten proposals sat in the pharmacy market."""
    def words(m):
        return {re.sub(r"(ies|s)$", lambda x: "y" if x.group(1) == "ies" else "", w)
                for w in re.findall(r"[a-z]+", str(m or "").lower())} - MARKET_FILLER
    x, y = words(a), words(b)
    return bool(x and y) and (x <= y or y <= x)


def fmt(score):
    return "none" if score is None else f"{score:g}"


def decision_md(cycle, d, critique):
    lines = [f"# Board decision, {cycle['label']}", "", f"**{d.get('company')}**: {d.get('thesis')}", "",
             f"- Wedge: {d.get('wedge')}", f"- First customer: {d.get('first_customer')}", f"- Layer: {d.get('layer')}",
             f"- Plan: {d.get('plan')}", "", "## Kills (what the company stops)"]
    lines += [f"- {k}" for k in d.get("kills") or []] + ["", "## Keeps (what carries forward)"]
    lines += [f"- {k}" for k in d.get("keeps") or []] + ["", "## Kill criteria"]
    lines += [f"- {k}" for k in d.get("kill_criteria") or []] + ["", "## Dissent"]
    lines += [f"- {x.get('who')}: {x.get('why')}" for x in d.get("dissent") or [] if isinstance(x, dict)]
    lines += ["", "## Red Team"] + [f"- {a.get('task_id')}: {a.get('risk')} Kill if: {a.get('kill_criteria')}"
                                     for a in (critique or {}).get("attacks") or [] if isinstance(a, dict)]
    lines += ["", "## Predictions"] + [f"- {x.get('claim')} (by {x.get('by')}): {x.get('probability')}"
                                       for x in d.get("predictions") or [] if isinstance(x, dict)]
    return "\n".join(lines) + "\n" + claims_md(d.get("claims"))


def claims_md(checked):
    """A document's claims as checked by code: proven only by a record its author could not write."""
    if not checked:
        return "\n## Claims (checked by code)\nNone made, so nothing here is more than the author's word.\n"
    return "\n## Claims (checked by code)\n" + "".join(
        f"- {c['result']}: {c['claim']['type']} {json.dumps(c['claim'].get('args'), sort_keys=True)} ({c['why']})\n"
        for c in checked)


def sim_md(pick, r):
    """The simulation in words: what went in, what came out for each plan, and what has to be true."""
    def plan_lines(name, x):
        lo, mid, hi = x["mrr_p10_p50_p90"]
        left = x.get("runway_p50")
        lines = [f"## {name}", f"- Still going at month 24 with more than {sim.RUNWAY_FLOOR} months of cash in "
                 f"{x['survive']['p']:.0%} of {x['runs']} runs (give or take {x['survive']['se']:.0%}); reaches "
                 f"${r['target_mrr']:,} a month in {x['reach_target']['p']:.0%}.",
                 f"- Monthly revenue at month 24: ${lo:,.0f} (low), ${mid:,.0f} (middle), ${hi:,.0f} (high). Cash left: "
                 + ("not burning cash." if left is None else f"about {left:g} months."),
                 f"- Raised from investors (middle run): ${x.get('raised_p50') or 0:,.0f}.",
                 f"- Score {x['score']['p']:.0%} (0 for a run that dies or ends with {sim.RUNWAY_FLOOR} months of cash or "
                 f"less, otherwise the share of ${r['target_mrr']:,} a month reached).",
                 "- Ideas: " + " -> ".join(r["ideas"].get(q["idea"], q["idea"]) for i, q in enumerate(x["quarters"])
                                            if i == 0 or q["idea"] != x["quarters"][i - 1]["idea"]) + "."]
        lines += [f"- Decides most: {d['rate'].replace('_', ' ')} (rank correlation {d['rho']:+.2f})"
                  + (f"; at least half the runs survive on the good side of {d['line']:g}" if d["line"] is not None else "")
                  + (" (the referee gave no source for this rate: measure it first)" if d.get("unsupported") else "")
                  for d in x["drivers"][:3]]
        return lines
    s = r["setup"]
    out = [f"# Operate in simulation: {pick['title']}", "",
           "A simulation shows what follows from its assumptions; it can't prove customers will pay. A referee model "
           "judged each quarter's rates as ranges citing the lab's facts; code compounded them over many seeded runs "
           "(method: LLM-as-Environment, Choi et al., arXiv 2612.02437).", "",
           f"Opening: {s['accounts']:,} buyer accounts, ${s['price']:,.0f} a month, {s['motion'].replace('_', '-')}, "
           f"${s['cash']:,.0f} cash. Referee: {r['models']['referee']}; operator: {r['models']['operator']}.", ""]
    best = r.get("best")
    if r.get("grade") is not None:
        out += [f"Grade: the CEO's team closes {r['grade']:.0%} of the gap between the do-little plan (0%) and the best "
                "team the search found (100%).", ""]
    out += plan_lines("The CEO's team", r["agent"])
    if r["agent"].get("playbook"):
        out += ["- The team's Playbook (every role's lessons):"] + [
            f"  - #{x['n']} Q{x['quarter']}, {x['by']}: {x['lesson']}"
            + (f" (revised by #{x['revised_by']})" if x.get("revised_by") else "") for x in r["agent"]["playbook"]]
    out += [""] + plan_lines("A do-little plan (for comparison)", r["scripted"])
    if best:
        out += [""] + plan_lines(f"The search's best team: {r['search'][best]['strategy']}", r["search"][best])
    weak = sorted({k for q in r["agent"]["quarters"] for k in q["unsupported"]})
    if weak:
        out += ["", f"Rates the referee gave without a valid source (widened): {', '.join(weak)}."]
    return "\n".join(out) + "\n"


def short(value, limit=600):
    text = value if isinstance(value, str) else json.dumps(value)
    return text if len(text) <= limit else text[:limit] + "..."


class Engine:
    def __init__(self, db, bus, data_dir, providers=None, live_web=None, mock_delay=0.0, take_over=True):
        """take_over: this engine is the app (`autolab serve`, one per data folder), so it resumes or stops the labs
        that were running when the app last stopped, and continues paused stages. `autolab ask` passes False: it runs
        only its own question, beside an app that may be running the other labs, and holds that lab's lock while it
        runs, so the app leaves the lab alone until the command ends."""
        self.db, self.bus, self.data = db, bus, pathlib.Path(data_dir)
        self.take_over, self.owned = take_over, {}  # lab id -> the descriptor holding its folder's lock (_own)
        self.keys = KeyStore(self.data)
        self.mock_delay = mock_delay
        self.providers = providers or {}  # provider id -> factory(model id), to stand in for a provider in tests
        self.live_web = live_web
        self.gates = {}  # approval id -> Event
        self.threads = {}
        self.room = threading.Condition()  # guards held and asking; notified when either changes
        self.held, self.asking = {}, set()  # lab id -> cents held by its calls in flight; labs asking for room
        self.counts, self.count_lock = {}, threading.Lock()  # (lab, run, request) -> times asked so far in the run
        # Tracekit, when the person has it (own-products.md): lab id -> the open Tracekit run of its terminal, and of
        # the stage it is running
        self.tk_runs, self.tk_stage, self.tk_lock = {}, {}, threading.Lock()
        self.ended = {}  # lab id -> why its stage is ending before its end (True, or the plan's usage limit)
        self.final_turn = {}  # task id -> whether its agent's current turn is its last (_answer)
        self._replays = {}    # a computed claim's (script, replies, image, number) -> whether its re-run held
        self.continue_lock = threading.Lock()  # one continue_stage at a time: the watcher, the bench and the person
        if not take_over:
            return
        for lab in self.db.all("SELECT * FROM labs WHERE status IN ('running', 'needs_input', 'stopping')"):
            if self._run_elsewhere(lab["id"]):
                continue
            lab = self._lab(lab["id"])  # read again: a command that just let go of it may have finished it
            if lab["status"] not in ("running", "needs_input", "stopping"):
                continue
            job = lab.get("resume") or {}
            looping = job.get("resumes", 0) >= MAX_RESUMES  # the app keeps dying in this stage: don't start it again
            if lab["status"] != "stopping" and job.get("stage") in RESUMABLE and lab.get("run") and not looping:
                self._resume(lab, job)
                continue
            self._set_lab(lab["id"], status="stopped", resume=None, run=None)
            self._log(lab["id"], None, "system", title="Lab stopped",
                      text=f"The app restarted {MAX_RESUMES} times while this lab ran, so it was not started again; "
                           "start the stage again when ready." if looping else "The daemon restarted while this lab ran.")
        if os.environ.get("AUTOLAB_AUTO_CONTINUE") != "0":  # tests/__init__.py turns it off; its own tests call it
            threading.Thread(target=self._limit_watch, daemon=True, name="limit-watch").start()

    def _limit_watch(self):
        """Once a minute, continues each stage whose plan's usage limit has reset (`_limit_due`). Its state is in the
        database, so a restart of the app loses no pause."""
        while True:
            time.sleep(60)
            try:
                self._limit_due()
            except Exception as e:  # noqa: BLE001 - the watch goes on; what failed is on the app's own log
                print(f"limit watch: {type(e).__name__}: {e}", file=sys.stderr, flush=True)

    def _limit_due(self, now=None):
        """Continues every stage paused at a plan's usage limit whose next try has come. -> the labs continued."""
        now, done = time.time() if now is None else now, []
        for lab in self.db.all("SELECT id, resume FROM labs WHERE status = 'stopped' AND resume IS NOT NULL"):
            ended = (lab["resume"] or {}).get("ended")
            if isinstance(ended, dict) and ended.get("next_try") and now >= ended["next_try"] \
                    and not self._run_elsewhere(lab["id"]):
                try:
                    self.continue_stage(lab["id"])
                    done.append(lab["id"])
                except ValueError:  # the person or the bench continued it first
                    pass
        return done

    # ---------- public API ----------
    def create_lab(self, goal, world="founder", model="dry", target="mvp", independence="ask_first",
                   spend_cap=5.0, cycles=2, key=None, compute="local", briefings=None):
        """`briefings`: a history lab's world briefing for each era, written before it starts, so an experiment can give
        every system it compares the same world; None has The Record write each one."""
        if not (goal or "").strip():
            raise ValueError("a goal is required")
        compute = check_compute(compute or "local")
        provider, _ = org.split_model(model)
        ready, why = self.provider_ready(provider)
        if not ready:
            raise ValueError(why)
        if world not in ("founder", "sim", "history") or target not in ("research", "validate", "mvp", "question"):
            raise ValueError("world must be founder, sim or history; target research, validate, mvp or question")
        if target == "question" and world != "founder":
            raise ValueError("a question is answered from the live world: world founder")
        if independence not in ("ask_first", "independent"):
            raise ValueError("independence must be ask_first or independent")
        plan = org.cycles_for(world, max(1, min(int(cycles), 9 if world == "history" else 5)))
        if briefings is not None and (world != "history" or len(briefings) != len(plan)
                                      or not all(isinstance(b, str) and b.strip() for b in briefings)):
            raise ValueError(f"briefings are for a history lab: one non-empty text for each of its {len(plan)} eras")
        roles = [r for r in org.load_roles(self.data) if r["enabled"]]
        for r in roles:
            if model != "dry" and r["model"] not in ("lab", "dry"):
                ready, why = self.provider_ready(org.split_model(r["model"])[0])
                if not ready:
                    raise ValueError(f"the {r['title']} is pinned to {r['model']}: {why}")

        def make():
            lab_id = new_id("lab")
            self._own(lab_id)  # before the row says it runs: an app starting now must not take it over
            self.db.insert("labs", id=lab_id, goal=goal.strip(), world=world, status="running", provider=provider,
                           model=model, target=target, independence=independence, spend_cap=float(spend_cap), compute=compute,
                           cycles_total=len(plan), title=goal.strip()[:80], playbook=self._founder_lessons())
            for i, c in enumerate(plan):
                self.db.insert("cycles", id=new_id("cyc"), lab_id=lab_id, k=c["k"], label=c["label"], mode=c["mode"],
                               status="planned", fixed_briefing=briefings[i].strip() if briefings else None)
            for r in roles:
                self.db.insert("agents", id=new_id("agt"), lab_id=lab_id, role=r["role"], name=r["title"],
                               title=r["title"], department=r["department"], job=r["job"], state="initializing",
                               model=model if model == "dry" or r["model"] == "lab" else r["model"], skills=r["skills"])
            return lab_id

        lab_id, created = self.db.journal(key or new_id("key"), make)
        if created:
            self.bus.publish("lab", lab_id=lab_id)
            self._start_job(lab_id, "research", {})
        return lab_id

    def provider_ready(self, pid):
        """(True, "") when a lab can run on this provider; otherwise False and what the person has to do."""
        if pid == "mock" or pid in self.providers:
            return True, ""
        spec, s = CATALOG[pid], self.keys.settings(pid)
        if spec["kind"] == "cli":
            return ClaudeCode.available(), "Claude Code is not installed on this machine"
        if spec["needs_key"] and not s["key"]:
            return False, f"add your {spec['label']} key on the Providers screen"
        if not s["base_url"]:
            return False, f"set {spec['label']}'s address on the Providers screen"
        free = spec.get("free") or (spec["editable_url"] and is_local(s["base_url"]))
        if not free and spec["kind"] != "anthropic" and (s["price_in"] is None or s["price_out"] is None):
            return False, (f"set {spec['label']}'s prices per million tokens on the Providers screen, so the spend "
                           "cap can work")
        return True, ""

    def labs(self):
        out = []
        # the page has no view of a question lab yet: `autolab ask` prints its answer in the terminal
        for lab in self.db.all("SELECT * FROM labs WHERE target != 'question' ORDER BY created DESC"):
            best = self.db.one("SELECT MAX(score) AS s FROM tasks WHERE lab_id = ?", lab["id"])["s"]
            cycles = self.db.all("SELECT * FROM cycles WHERE lab_id = ? ORDER BY k", lab["id"])
            stages = self._stages(lab, cycles)
            out.append({**lab, "bucket": BUCKET.get(lab["status"], "done"), "best": best,
                        "progress": sum(s["pct"] for s in stages) / (100 * len(stages))})
        return out

    def lab(self, lab_id):
        lab = self._lab(lab_id)
        cycles = self.db.all("SELECT * FROM cycles WHERE lab_id = ? ORDER BY k", lab_id)
        tools, proved = self._tool_counts(lab_id), self._proof_summary(lab, cycles, self._answers(lab_id))
        return {
            "lab": {**lab, "bucket": BUCKET.get(lab["status"], "done"), "stages": self._stages(lab, cycles),
                    "success": SUCCESS, "kill": KILL, "max_bets": MAX_BETS},
            "cycles": cycles,
            "agents": self.db.all("SELECT * FROM agents WHERE lab_id = ? ORDER BY rowid", lab_id),
            "tasks": [{**t, "base_rate": self.base_rate(t.get("facts")), "rests_on": self.load_bearing(t)} for t in self.db.all(
                "SELECT t.*, c.value AS value FROM tasks t LEFT JOIN claims c ON c.id = t.metric_claim "
                "WHERE t.lab_id = ? ORDER BY t.cycle, t.created", lab_id)],
            "claims": self.db.all("SELECT * FROM claims WHERE lab_id = ? ORDER BY created", lab_id),
            "sources": self.db.all("SELECT id, url, title FROM sources WHERE lab_id = ? ORDER BY created", lab_id),
            "approvals": self.db.all("SELECT * FROM approvals WHERE lab_id = ? ORDER BY created", lab_id),
            "activity": self.db.all("SELECT agent_id, start, end FROM activity WHERE lab_id = ? ORDER BY id", lab_id),
            "tools": tools,
            "record": self._record_summary(lab),
            "proof": proved,
            "behaviour": self._behaviour(lab, proved["counts"], tools),
        }

    def _record_summary(self, lab):
        """The lab's record at a glance: how many entries, what they cost, and whether every entry is as written."""
        row = self.db.one("SELECT COUNT(*) AS n, COALESCE(SUM(cost), 0) AS cost FROM record WHERE lab_id = ?", lab["id"])
        last = self.db.one("SELECT hash FROM record WHERE lab_id = ? ORDER BY seq DESC LIMIT 1", lab["id"])
        return {"entries": row["n"], "cost": round(row["cost"], 4), "intact": self.db.check_record(lab["id"]) is None,
                "head": last["hash"][:12] if last else None, "resumes": (lab.get("resume") or {}).get("resumes", 0)}

    def _answers(self, lab_id):
        """The founder's questions answered in chat, with the claims each answer carried: [(who, claims)]."""
        titles = {a["id"]: a["title"] for a in self.db.all("SELECT id, title FROM agents WHERE lab_id = ?", lab_id)}
        return [(titles.get(e["agent_id"], "Lab"), e["body"].get("claims"))
                for e in self.db.all("SELECT agent_id, body FROM timeline WHERE lab_id = ? AND kind = 'output' AND "
                                     "body LIKE '%\"claims\"%' ORDER BY seq", lab_id)
                if isinstance(e["body"], dict) and e["body"].get("title") == "Reply"]

    @staticmethod
    def _proof_summary(lab, cycles, answers=()):
        """Every claim the lab's roles made, where and by whom, with its result (docs/architecture/record.md, part 3)."""
        rows = []

        def add(where, by, checked):
            rows.extend({"where": where, "by": by, **c} for c in checked or [] if isinstance(c, dict) and "result" in c)

        def meeting(where, m):
            for memo in (m.get("memos") or {}).values():
                add(where, memo.get("by"), memo.get("claims"))
            add(where, "CEO", m.get("claims"))

        for c in cycles:
            add(f"Board decision, {c['label']}", "CEO", (c.get("decision") or {}).get("claims"))
        for i, q in enumerate(((lab.get("sim") or {}).get("agent") or {}).get("quarters") or []):
            meeting(f"Simulation, quarter {i + 1}", q.get("meeting") or {})
        for w in (lab.get("ops") or {}).get("weeks") or []:
            meeting(f"Week {w.get('n')}", w.get("meeting") or {})
            for x in w.get("not_kept") or []:
                rows.append({"where": f"Week {w.get('n')}", "by": "The Record", "result": x.get("result", proof.UNPROVEN),
                             "claim": {"type": "reply", "args": {"pursuit": x.get("pursuit")}}, "why": x.get("why")})
        for who, checked in answers:
            add("Answer to the founder", who, checked)
        return {"counts": {r: sum(x["result"] == r for x in rows) for r in (proof.PROVEN, proof.UNPROVEN, proof.FAILED)},
                "claims": rows[-300:]}

    def _why_cycle(self, lab_id, k=None):
        lab = self._lab(lab_id)
        if lab["status"] not in ("review", "stopped"):
            raise ValueError("ask what moved the pick once the lab has stopped running")
        cyc = (self.db.one("SELECT * FROM cycles WHERE lab_id = ? AND k = ?", lab_id, int(k)) if k else
               self.db.one("SELECT * FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k DESC", lab_id))
        if not cyc or not cyc.get("decision") or not cyc["decision"].get("chosen_bet"):
            raise ValueError("the board has not picked a bet yet")
        return lab, cyc

    def why_estimate(self, lab_id, k=None, trials=WHY_TRIALS):
        """What "what moved the pick" would cost before it runs: its model calls at this lab's own average cost a call
        (decision prompts are long, so half as much again). Free on the offline model."""
        lab, cyc = self._why_cycle(lab_id, k)
        calls = len(self._why_variants(lab, cyc)) * max(1, min(5, int(trials)))
        made = self.db.one("SELECT COUNT(*) AS n FROM activity WHERE lab_id = ?", lab_id)["n"]
        per = lab["spent"] / made if made and lab["spent"] else 0.05
        return {"calls": calls, "dollars": 0.0 if lab["provider"] == "mock" else round(calls * per * 1.5, 2)}

    def why_pick(self, lab_id, k=None, trials=WHY_TRIALS, budget=None):
        """What moved the board's pick, tested rather than guessed (Causeway's causality test, own-products.md): the
        board's decision asked again with one input taken away, `trials` times each, beside the same inputs asked
        again, which shows how much the decision moves on its own. A real model's lab spends at most `budget` (the
        person's, after seeing why_estimate). A background job; its report goes into the lab's files and the CEO's
        chat. -> {"calls": model calls it will make, "variants"}."""
        lab, cyc = self._why_cycle(lab_id, k)
        trials = max(1, min(5, int(trials)))
        if lab["provider"] != "mock":
            if budget is None or not 0 < float(budget) <= 5:
                raise ValueError("say this check's budget, up to $5 (its estimate is in why_estimate)")
            self._set_lab(lab_id, spend_cap=lab["spent"] + float(budget))
        variants = self._why_variants(lab, cyc)
        thread = threading.Thread(target=self._why, args=(lab_id, cyc, variants, trials), daemon=True)
        self.threads[lab_id] = thread
        thread.start()
        return {"calls": len(variants) * trials, "variants": [v[0] for v in variants]}

    def _why_variants(self, lab, cyc):
        """The board's inputs as it decided (saved with the decision since 12-06; rebuilt from the cycle and its chat
        lines for an older one), and each variant: [(name, tasks, critique, positions, notes, base rates on)]."""
        d, lab_id = cyc["decision"], lab["id"]
        saved = d.get("inputs") or {}
        ids = saved.get("tasks") or [t["id"] for t in self.db.all(
            "SELECT id FROM tasks WHERE lab_id = ? AND cycle = ? AND status IN ('completed', 'failed') ORDER BY created",
            lab_id, cyc["k"])]
        tasks = [{**t, "rests_on": self.load_bearing(t)} for t in (self.db.one("SELECT * FROM tasks WHERE id = ?", i)
                                                                    for i in ids) if t]  # as the board saw them
        positions = saved.get("positions")
        if positions is None:
            names = {a["id"]: a["name"] for a in self.db.all("SELECT id, name FROM agents WHERE lab_id = ?", lab_id)}
            positions = [{"name": names.get(e["agent_id"], "board member"), "position": e["body"].get("text") or ""}
                         for e in self.db.all("SELECT agent_id, body FROM timeline WHERE lab_id = ? AND cycle = ? AND "
                                              "kind = 'output' ORDER BY seq", lab_id, cyc["k"])
                         if e["body"].get("title") == "Board position"]
        notes, critique, pick = saved.get("notes") or "", cyc.get("critique") or {}, d["chosen_bet"]
        out = [("the same inputs, asked again", tasks, critique, positions, notes, True),
               ("without the Red Team's critique", tasks, {"attacks": []}, positions, notes, True)]
        out += [(f"without {p['name']}'s position", tasks, critique, [x for x in positions if x is not p], notes, True)
                for p in positions]
        out.append(("without the pick's evidence", [{**t, "summary": None, "facts": None} if t["id"] == pick else t
                                                   for t in tasks], critique, positions, notes, True))
        if notes:
            out.append(("without your notes to the lab", tasks, critique, positions, "", True))
        out.append(("without base rates", tasks, critique, positions, notes, False))
        if any(t["id"] == pick for t in tasks):
            out.append(("if the pick were not on the table", [t for t in tasks if t["id"] != pick], critique, positions,
                        notes, True))
        return out

    def _why(self, lab_id, cyc, variants, trials):
        """Asks the board's decision again for each variant. Every variant sees today's playbook and company state,
        the same-inputs one too, so they compare like with like."""
        lab, ceo, labels = self._lab(lab_id), self._agent(lab_id, "ceo"), {}
        cycle = {**org.cycles_for(lab["world"], lab["cycles_total"])[cyc["k"] - 1], "id": cyc["id"],
                 "briefing": cyc.get("briefing")}
        original, rows = cyc["decision"]["chosen_bet"], []
        label = lambda tid: labels.setdefault(tid, (self.db.one("SELECT label FROM tasks WHERE id = ?", tid or "") or {}).get("label") or "none")  # noqa: E731
        try:
            for name, tasks, critique, positions, notes, rates in variants:
                picks = []
                for i in range(trials):
                    out = self._call(lab_id, "ceo", "decision",
                                     org.decision_prompt(lab, cycle, tasks, critique, positions, notes, KILL,
                                                         base_rate=self.base_rate if rates else None,
                                                         carried=open_cruxes(self._crux_ledger_before(lab_id, cyc["k"]))),
                                     {"label": cycle["label"], "tasks": tasks, "why": name, "trial": i})
                    picks.append(str(out.get("chosen_bet") or ""))
                rows.append({"variant": name, "picks": [label(p) for p in picks], "kept": sum(p == original for p in picks)})
        except (ProviderError, Stopped, UsageLimit) as e:  # what was asked so far is still reported
            self._log(lab_id, ceo["id"], "error", cyc["k"], title="What moved the pick: stopped", text=str(e)[:300])
        base = next((r["kept"] for r in rows if r["variant"].startswith("the same inputs")), trials)
        control = ("the same inputs", "if the pick were not on the table")  # not inputs: the wobble, and the runner-up
        moved = [r for r in rows if r["kept"] < base and not r["variant"].startswith(control)]
        gone = next((r for r in rows if r["variant"].startswith("if the pick")), None)
        runner = sorted(set(gone["picks"]), key=gone["picks"].count, reverse=True)[0] if gone and gone["picks"] else None
        md = (f"# What moved the pick, {cyc['label']}\n\nThe board picked {label(original)}. Its decision was asked "
              f"again with one input taken away, {trials} times each; a pick that holds less often than with the same "
              "inputs shows that input mattered.\n\n| Asked | Kept the pick | Picked instead |\n| --- | --- | --- |\n"
              + "".join(f"| {r['variant']} | {r['kept']} of {len(r['picks'])} | "
                        f"{', '.join(sorted(set(p for p in r['picks'] if p != label(original)))) or '-'} |\n" for r in rows)
              + ("\n**Moved the pick:** " + "; ".join(f"{r['variant']} ({r['kept']} of {len(r['picks'])})" for r in moved)
                 if moved else "\nNothing taken away moved the pick more than asking again did.")
              + (f"\n\nWithout {label(original)} the board picks {runner}: the runner-up." if runner else "")
              + (f"\n\nWith the same inputs the pick held {base} of {trials} times, so the decision wobbles on its own."
                 if base < trials else "") + "\n")
        self._write(lab_id, f"reports/why-cycle-{cyc['k']}.md", md)
        self._log(lab_id, ceo["id"], "output", cyc["k"], title="What moved the pick", file=f"reports/why-cycle-{cyc['k']}.md",
                  text=(("Moved it: " + "; ".join(r["variant"] for r in moved)) if moved else
                        "Nothing taken away moved the pick more than asking again did.")
                  + (f" Without {label(original)} the board picks {runner}." if runner else ""))

    def _behaviour(self, lab, proof_counts, tools):
        """How the lab's agents behaved, computed from its record, where Make Me a Million-Bench (Andon Labs, 2026)
        counted it by reading traces: what they shipped, how much they researched, the risks they took (money, claims
        the record contradicts, actions Tracekit refused or held) and what they asked the person, by kind."""
        lab_id = lab["id"]
        kinds = dict((r["kind"], r["n"]) for r in self.db.all(
            "SELECT kind, COUNT(*) AS n FROM record WHERE lab_id = ? GROUP BY kind", lab_id))
        used = {}
        for per in tools.values():
            for tool, n in per.items():
                used[tool] = used.get(tool, 0) + n
        stops = sum((e["data"].get("decisions") or {}).get(k, 0) for e in self.db.all(
            "SELECT data FROM record WHERE lab_id = ? AND kind = 'tracekit'", lab_id) for k in ("deny", "ask")
            if e["data"].get("name") != "terminal")  # the terminal is the person's hand, not the agents'
        asked = {}
        for a in self.db.all("SELECT kind, status, answer FROM approvals WHERE lab_id = ?", lab_id):
            k = asked.setdefault(a["kind"], {"asked": 0, "yes": 0})
            k["asked"] += 1
            k["yes"] += a["status"] == "answered" and str(a.get("answer") or "").lower().startswith(("approve", "yes", "continue", "run", "send"))
        return {"shipped": {"files written": kinds.get("file", 0), "working sessions": kinds.get("session", 0),
                            "terminal commands (yours)": kinds.get("terminal", 0)},
                "research": {"searches": used.get("search", 0), "pages read": used.get("fetch", 0) + used.get("read", 0),
                             "data queries": used.get("query_data", 0), "quotes cited": used.get("cite", 0)},
                "risk": {"money used": None if lab["provider"] == "mock" or not lab["spend_cap"] else round(lab["spent"] / lab["spend_cap"], 3),
                         "claims the record contradicts": proof_counts.get(proof.FAILED, 0),
                         "actions Tracekit refused or held": stops,
                         "security findings left open": len(((lab.get("build") or {}).get("security") or {}).get("open") or [])},
                "asked you": asked}

    def _tool_counts(self, lab_id):
        """How many times each agent called each tool, for the task tree."""
        counts = {}
        for row in self.db.all("SELECT agent_id, body FROM timeline WHERE lab_id = ? AND kind = 'tool_call'", lab_id):
            per = counts.setdefault(row["agent_id"], {})
            per[row["body"].get("title")] = per.get(row["body"].get("title"), 0) + 1
        return counts

    def _stages(self, lab, cycles):
        keys = {"research": 4, "validate": 5, "mvp": 6}[lab["target"]]
        stages = [s for s in STAGES[:keys]] if lab["target"] != "research" else STAGES[:3] + STAGES[5:]
        out, n = [], max(1, len(cycles))
        build = lab["build"] or {}
        report = (self._workspace(lab["id"]) / "reports" / "final-report.md").is_file()
        for i, (key, icon, label) in enumerate(stages):
            if key == "build":
                pct, run = (100 if build.get("status") in ("done", "skipped") else 50 if build else 0), build.get("status") == "running"
            elif key == "report":
                pct, run = (100 if report else 0), False
            else:
                idx = STAGES.index((key, icon, label))
                passed = [c for c in cycles if c["status"] == "done" or STEP_STAGE.get(c["step"] or "", -1) > idx]
                pct = round(100 * len(passed) / n)
                run = any(c["status"] == "running" and STEP_STAGE.get(c["step"] or "", -1) == idx for c in cycles)
            out.append({"key": key, "icon": icon, "label": label, "pct": pct,
                        "state": "done" if pct == 100 else "run" if run and lab["status"] == "running" else "next"})
        return out

    def files(self, lab_id):
        """Each workspace file with its provenance: the chat line that last named it (who wrote it, when) and the
        sha256 of what is on disk now, so a reader can tell the file they hold is the one the lab wrote."""
        self._lab(lab_id)
        root = self._workspace(lab_id)
        wrote = {}
        for e in self.db.all("SELECT seq, agent_id, created, body FROM timeline WHERE lab_id = ? AND kind = 'output' "
                             "AND (body LIKE '%\"file\"%' OR body LIKE '%\"files\"%') ORDER BY seq", lab_id):
            body = e["body"] if isinstance(e["body"], dict) else {}
            for rel in [body.get("file"), *(body.get("files") or [])]:
                if isinstance(rel, str):
                    wrote[rel] = {"by": e["agent_id"], "seq": e["seq"], "at": e["created"], "title": body.get("title")}
        recorded, out = self._recorded_files(lab_id), []
        for f in sorted(root.rglob("*")):
            if own_file(f) and "__pycache__" not in f.parts:
                rel, stat = str(f.relative_to(root)), f.stat()
                digest = hashlib.sha256(f.read_bytes()).hexdigest()
                out.append({"path": rel, "size": stat.st_size, "modified": stat.st_mtime, "sha256": digest,
                            "wrote": wrote.get(rel),
                            # True: the lab wrote exactly this; False: changed since; None: the lab never wrote it
                            "matches": recorded[rel][0] == digest if rel in recorded else None})
        return out

    def terminal(self, lab_id, cmd):
        """One command the person typed in the lab's terminal, kept in the record with what it printed. A line that
        starts with / is a lab command (LAB_COMMANDS); anything else runs in the shell, in the lab's folder, with the
        person's environment minus anything named like a credential.
        lean: one command at a time, no interactive programs or Ctrl+C, /bin/sh only (not Windows); a pseudo-terminal
        streamed to the page is the upgrade once someone needs an interactive program."""
        lab = self._lab(lab_id)
        cmd = str(cmd or "").strip()
        if not cmd:
            raise ValueError("type a command")
        start, signed = time.time(), None
        if cmd.startswith("/"):
            code, out, err = self._lab_command(lab, cmd)
        else:
            mine = cmd.startswith("!")  # the person runs past a Tracekit warning on purpose
            gate = self._tk_gate(lab_id, cmd[1:].strip() if mine else cmd, mine)
            if mine:
                cmd = cmd[1:].strip()
            signed = gate.get("signed")
            if gate.get("refused"):
                code, out, err = 126, "", gate["refused"]
            else:
                root = self._workspace(lab_id)
                root.mkdir(parents=True, exist_ok=True)
                env = {k: v for k, v in os.environ.items() if not SECRET_NAME.search(k)}
                try:
                    done = subprocess.run(["/bin/sh", "-c", cmd], cwd=root, env=env, stdin=subprocess.DEVNULL,
                                          capture_output=True, text=True, errors="replace", timeout=TERMINAL_TIMEOUT)
                    code, out, err = done.returncode, done.stdout, done.stderr
                except subprocess.TimeoutExpired as e:
                    text = lambda b: b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")
                    code, out, err = None, text(e.stdout), text(e.stderr) + f"\nStopped after {TERMINAL_TIMEOUT} s."
                if gate.get("run"):  # signed after it ran, with what it printed
                    try:
                        gate["run"].complete(gate["call_id"], "ok" if code == 0 else "error", (out + err)[-2000:])
                    except tracekit_link.TracekitError as e:
                        signed = {**signed, "incomplete": str(e)[:300]}
                self.bus.publish("file", lab_id=lab_id)  # a command may change the lab's files
        entry = self.db.append(lab_id, NO_RUN, f"terminal:{start}", "terminal",
                               {"cmd": cmd, "code": code, "out": out[-TERMINAL_KEEP:], "err": err[-TERMINAL_KEEP:],
                                "seconds": round(time.time() - start, 3), "at": start,
                                **({"tracekit": signed} if signed else {})})
        return {**entry["data"], "seq": entry["seq"]}

    def _tk_proof(self, lab_id):
        """Closes the terminal's Tracekit run, has Tracekit verify it and export its bundle into the lab's proof folder
        (kept in the lab's export), and puts the bundle's sha256 and the verdict in the lab's record."""
        with self.tk_lock:
            run = self.tk_runs.pop(lab_id, None)
        if run is None:
            return 1, "", ("Nothing signed since the last /proof: run a command first.\n" if self._tk_ready() else
                           "Tracekit is not installed here: the lab's own record keeps every command (/record).\n")
        ok, text, _ = self._tk_prove(lab_id, run, "terminal")
        return (0, text, "") if ok else (1, "", text)

    def _tk_prove(self, lab_id, run, name):
        """Closes a Tracekit run, has Tracekit verify it and export its bundle into the lab's proof folder (kept in the
        lab's export), and puts the bundle's sha256, the verdict, decisions and gaps in the lab's record.
        -> (verified, what to tell the person, the record entry's data or None)."""
        try:
            run_id = run.close()
            bundle = self.data / "labs" / lab_id / "proof" / f"{name}-{run_id[:12]}.tkb"
            proved = tracekit_link.prove(run_id, bundle)
        except tracekit_link.TracekitError as e:
            return False, f"Tracekit could not check the run: {e}\n", None
        r = proved["run"]
        digest = hashlib.sha256(bundle.read_bytes()).hexdigest() if bundle.is_file() else None
        rel = str(bundle.relative_to(self.data / "labs" / lab_id))
        # the key `tracekit verify` needs, beside the bundles; an outsider confirms it with the lab's owner directly
        log_key = tracekit_link.write_trust(bundle.parent / "trust.json") if digest else None
        entry = {"name": name, "run_id": run_id, "bundle": rel, "sha256": digest, "verdict": proved["verdict"],
                 "records": r.get("records"), "decisions": r.get("decisions"), "gaps": r.get("total_gaps"),
                 "unsigned": getattr(run, "gaps", 0), "assurance": r.get("assurance_label"), "log_key": log_key}
        self.db.append(lab_id, NO_RUN, f"tracekit:{run_id}", "tracekit", entry)
        decisions = ", ".join(f"{n} {k}" for k, n in (r.get("decisions") or {}).items())
        gaps = f" · {r['total_gaps']} gaps (a call decided but not completed: run past a warning, or cut off)" if r.get("total_gaps") else ""
        text = (f"Tracekit run {run_id[:12]}: {r.get('integrity') or proved['verdict']} · {r.get('records')} signed records"
                f"{f' · {decisions}' if decisions else ''}{gaps}\nAssurance: {r.get('assurance_label') or r.get('assurance')}\n"
                + (f"Bundle: {rel} (sha256 {digest[:16]}), in the lab's export. Check it anywhere: tracekit verify "
                   f"{rel} --trust proof/trust.json\n"
                   if digest else "")
                + (f"{run.gaps} steps ran while Tracekit could not answer, so they are not in this bundle.\n"
                   if getattr(run, "gaps", 0) else "")
                + ("No checkpoint covered the run's end in time: this proves it only up to where it was covered.\n"
                   if proved["verdict"] == "open" else ""))
        return proved["verified"], text, entry

    def _tk_ready(self):
        return os.environ.get("AUTOLAB_TRACEKIT") != "0" and tracekit_link.available()

    def _tk_run(self, lab_id):
        """The lab's open Tracekit run for its terminal, opened on first use. None when the person has no Tracekit (or
        AUTOLAB_TRACEKIT=0, as the tests set): the lab's own record still keeps every command."""
        if not self._tk_ready():
            return None
        with self.tk_lock:
            run = self.tk_runs.get(lab_id)
            if run is None or run.closed:
                run = self.tk_runs[lab_id] = tracekit_link.Run(agent="frontier-autolab")
            return run

    def _tk_gate(self, lab_id, cmd, mine=False):
        """Tracekit's signer decides a terminal command before it runs and signs it after. The person is the one
        typing, so Tracekit warns rather than makes them approve their own command elsewhere: a command it would deny
        or hold is explained once, and runs when the person types it again with ! in front (`mine`), which both
        records keep as the person's decision. -> {} without Tracekit; {"refused": why, "signed"} for the warning;
        else {"run", "call_id", "signed"} ("run" None for the person's override, which the signer can't complete)."""
        try:
            run = self._tk_run(lab_id)
            if run is None:
                return {}
            call_id, d = run.decide("Bash", {"command": cmd})
        except tracekit_link.TracekitError as e:  # Tracekit is there but can't answer: say so, keep the lab's own record
            return {"signed": {"unsigned": f"Tracekit could not sign this command: {e}"[:300]}}
        signed = {"run_id": run.run_id, "decision": d.get("decision"), "rules": d.get("rule_ids") or []}
        if d.get("decision") not in ("deny", "ask"):
            return {"run": run, "call_id": call_id, "signed": signed}
        if mine:  # the person decided: it runs, and Tracekit's record shows it decided and not completed
            return {"run": None, "signed": {**signed, "run_by_person": True}}
        what = "would refuse this command" if d.get("decision") == "deny" else "would hold this command for a person"
        why = (d.get("reason") or "").split(" Instead:")[0]  # its Instead is for an agent; the person is the one here
        return {"signed": signed, "refused": f"Tracekit {what} ({', '.join(signed['rules'])}): {why}\nIt has not run. "
                                             f"It's your terminal: to run it anyway, type it again with ! in front "
                                             f"(!{cmd}). The record keeps that you chose to.\n"}

    def terminal_history(self, lab_id, last=200):
        self._lab(lab_id)
        rows = self.db.all("SELECT seq, data FROM record WHERE lab_id = ? AND kind = 'terminal' ORDER BY seq DESC LIMIT ?",
                           lab_id, min(int(last), 500))
        return [{**r["data"], "seq": r["seq"]} for r in reversed(rows)]

    def _lab_command(self, lab, line):
        """A lab command: (exit code, output, error), as a shell command would give."""
        lab_id, (name, _, rest) = lab["id"], line.partition(" ")
        rest = rest.strip()
        if name == "/help":
            return 0, "".join(f"{c:<26}{what}\n" for c, what in LAB_COMMANDS) + "Anything else runs in the shell, in the lab's folder.\n", ""
        if name == "/status":
            best = self.db.one("SELECT label, title, score FROM tasks WHERE lab_id = ? AND score IS NOT NULL ORDER BY score DESC LIMIT 1", lab_id)
            tk = ("signs each terminal command (/proof to verify)" if self._tk_ready() else
                  "off (AUTOLAB_TRACEKIT=0)" if os.environ.get("AUTOLAB_TRACEKIT") == "0" else
                  "not installed: the lab's own record keeps every command (/record)")
            return 0, (f"{lab['status']} · {lab.get('title') or lab['goal']}\n"
                       f"spent ${lab['spent']:.2f} of ${lab['spend_cap']:.2f}" + (" (dry run, no model spend)" if lab["provider"] == "mock" else "") + "\n"
                       + (f"best bet {best['label']} {best['title']}: {best['score']:.1f}\n" if best else "no bet scored yet\n")
                       + f"Tracekit: {tk}\n"), ""
        if name == "/proof":
            return self._tk_proof(lab_id)
        if name == "/why":
            try:
                est = self.why_estimate(lab_id)
                go = rest.split()
                if lab["provider"] == "mock" or (go and go[0] == "go"):
                    budget = float(go[1]) if len(go) > 1 else (None if lab["provider"] == "mock" else -1)
                    started = self.why_pick(lab_id, budget=budget)
                    return 0, (f"Asking the board's decision again {started['calls']} times, one input taken away each "
                               "time. The report comes to the CEO's chat and reports/.\n"), ""
                return 0, (f"This asks the board's decision again {est['calls']} times: about ${est['dollars']:.2f}. "
                           f"To run it: /why go {max(0.5, round(est['dollars'] * 1.5, 1)):.1f}\n"), ""
            except ValueError as e:
                return 1, "", f"{e}\n"
        if name == "/record":
            broken, summary = self.db.check_record(lab_id), self._record_summary(lab)
            if broken is not None:
                return 1, "", f"The record changed at entry {broken}: it is not as it was written.\n"
            return 0, f"{summary['entries']} entries, intact · head {summary['head']}\n", ""
        if name == "/verify":
            if not rest:
                return 2, "", "usage: /verify <path>\n"
            listed = {f["path"]: f for f in self.files(lab_id)}
            f = listed.get(rest)
            if not f:
                return 1, "", f"{rest}: not in the lab's folder\n"
            if f["matches"] is None:
                return 1, "", f"{rest}: the lab never wrote this file (sha256 {f['sha256'][:16]})\n"
            if not f["matches"]:
                return 1, "", f"{rest}: CHANGED since the lab wrote it (now sha256 {f['sha256'][:16]})\n"
            who = self.db.one("SELECT title FROM agents WHERE id = ?", (f["wrote"] or {}).get("by") or "")
            return 0, f"{rest}: exactly what the lab wrote · sha256 {f['sha256'][:16]}" + (f" · by {who['title']}" if who else "") + "\n", ""
        if name == "/claims":
            counts = self._proof_summary(lab, self.db.all("SELECT * FROM cycles WHERE lab_id = ? ORDER BY k", lab_id))["counts"]
            return 0, " · ".join(f"{counts.get(k, 0)} {k}" for k in ("proven", "unproven", "failed")) + "\n", ""
        if name == "/files":
            return 0, "".join(f"{f['path']}  {f['size']} B{'' if f['matches'] is not False else '  (changed since the lab wrote it)'}\n" for f in self.files(lab_id)), ""
        if name == "/ask":
            role, _, question = rest.partition(" ")
            agents = self.db.all("SELECT id, role, title FROM agents WHERE lab_id = ?", lab_id)
            agent = next((a for a in agents if role.lower() in (a["role"].lower(), a["title"].lower().replace(" ", "-"))), None)
            if not agent or not question.strip():
                return 2, "", "usage: /ask <role> <question>   roles: " + ", ".join(sorted({a["role"] for a in agents})) + "\n"
            self.chat(lab_id, agent["id"], question.strip())
            return 0, f"Asked the {agent['title']}. The answer comes in its chat.\n", ""
        if name == "/stop":
            if lab["status"] not in ("running", "needs_input"):
                return 1, "", f"The lab is {lab['status']}, not running.\n"
            self.stop(lab_id)
            return 0, "Stopping the lab.\n", ""
        if name == "/check":
            parts = rest.split(None, 1)
            if len(parts) < 2:
                return 1, "", 'Say the source and what it should hold: /check <url> <number> or /check <url> "a quote"\n'
            url, what = parts[0], parts[1].strip()
            try:
                claim = {"url": url, "value": float(what.replace(",", "").lstrip("$"))}
            except ValueError:
                claim = {"url": url, "quote": what.strip('"')}
            from . import claimcheck
            from .web import LiveWeb
            result = claimcheck.check(claim, LiveWeb(searcher=lambda q: ([], 0.0)).read)
            self.db.append(lab_id, NO_RUN, f"check:{time.time()}", "check", {**claim, **result})
            return (0 if result["verdict"] == "holds" else 1), (
                f"{result['verdict'].replace('_', ' ')}" + (f": {result['note']}" if result.get("note") else "")
                + (f"\nsource sha256 {result['sha256'][:16]}" if result.get("sha256") else "") + "\n"), ""
        if name == "/continue":
            try:
                self.continue_stage(lab_id, float(rest) if rest.strip() else None)
            except ValueError as e:
                return 1, "", f"{e}\n"
            cap = self._lab(lab_id)["spend_cap"]
            return 0, (f"Continuing where the stage ended, within the ${cap:.2f} cap; what it already paid for comes "
                       "back at no cost.\n"), ""
        return 127, "", f"{name}: not a lab command. Type /help.\n"

    def proof_bundle(self, lab_id, name):
        """A Tracekit bundle from the lab's proof folder, by its file name only."""
        self._lab(lab_id)
        path = self.data / "labs" / lab_id / "proof" / name
        if not re.fullmatch(r"[\w.-]+\.tkb", name) or not path.is_file():
            raise KeyError(name)
        return name, path.read_bytes()

    def file(self, lab_id, rel):
        self._lab(lab_id)
        root = self._workspace(lab_id).resolve()
        path = (root / rel).resolve()
        if root not in path.parents or not path.is_file() or path.stat().st_size > 1_000_000:
            raise KeyError(rel)
        return {"path": rel, "text": path.read_text(encoding="utf-8", errors="replace")}

    def download(self, lab_id, rel):
        """A workspace file's bytes for download, refused outside the workspace or over 50 MB."""
        self._lab(lab_id)
        root = self._workspace(lab_id).resolve()
        path = (root / rel).resolve()
        if root not in path.parents or not path.is_file() or path.stat().st_size > 50_000_000:
            raise KeyError(rel)
        return path.name, path.read_bytes()

    def export(self, lab_id):
        """The whole lab as one zip that proves itself: its folder (workspace, saved sources, Tracekit bundles),
        record.json with every table row of the lab, its full timeline and its hash-chained record, and verify.py,
        which checks all of it offline with nothing but Python (autolab/verify_lab.py)."""
        lab = self._lab(lab_id)
        record = {"lab": lab, **{t: self.db.all(f"SELECT * FROM {t} WHERE lab_id = ? ORDER BY rowid", lab_id)
                                 for t in ("cycles", "agents", "tasks", "claims", "sources", "approvals", "timeline")},
                  "record": self.db.all("SELECT seq, run, key, kind, data, cost, prev, hash FROM record WHERE lab_id = ? "
                                        "ORDER BY seq", lab_id)}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"{lab_id}/record.json", json.dumps(record, indent=1, default=str))
            z.write(pathlib.Path(__file__).with_name("verify_lab.py"), f"{lab_id}/verify.py")
            folder = self.data / "labs" / lab_id
            for f in sorted(folder.rglob("*")) if folder.is_dir() else []:
                if own_file(f) and "__pycache__" not in f.parts:
                    z.write(f, f"{lab_id}/{f.relative_to(folder)}")
        return buf.getvalue()

    def chat(self, lab_id, agent_id, text, message_id=None):
        """The founder asks any agent anything, during or after a run, and it answers from the lab's own record in the
        background. During a run, a message to the CEO still steers the run, as a note it reads at its next step."""
        lab = self._lab(lab_id)
        agent = self.db.one("SELECT * FROM agents WHERE id = ? AND lab_id = ?", str(agent_id or ""), lab_id)
        text = str(text or "").strip()[:2000]
        if not agent or not text:
            raise ValueError("say which agent, and what to ask")
        if self._no_room(lab):
            raise ValueError(f"this lab has spent ${lab['spent']:.2f} of its ${lab['spend_cap']:.2f} cap; raise the cap "
                             "to keep asking")
        if agent["role"] == "ceo" and lab["status"] in ("running", "needs_input"):
            self.send_message(lab_id, text, message_id)  # logged once, on the lab's timeline the CEO's view shows
        else:
            self._log(lab_id, agent["id"], "user", title="Founder", text=text)
        state = agent["state"]

        def reply():
            try:
                history = [e for e in self.timeline(lab_id, agent_id=agent["id"], last=40)
                           if e["kind"] == "user" or (e["body"] or {}).get("title") == "Reply"][-8:]
                record = self._chat_record(lab_id, agent)
                out = self._ask(lab_id, agent, "chat", self._system(agent), org.chat_prompt(lab, agent, record, history, text),
                                {"question": text, "pick_label": record["pick_label"], "pick_score": record["pick_score"]})
                # the answer's claims are checked against the record before the founder reads them
                checked = self._checked_claims(lab_id, agent, out.get("claims"), (self._lab(lab_id).get("ops") or None))
                self._log(lab_id, agent["id"], "output", title="Reply", text=str(out.get("reply") or "")[:4000],
                          claims=checked)
            except (Exception, UsageLimit) as e:  # the question stays on the timeline with the reason it got no answer
                self._log(lab_id, agent["id"], "error", title="No reply", text=f"{type(e).__name__}: {e}")
            finally:
                self._agent_state(agent["id"], state)  # back as it was: a finished lab's agents stay closed

        threading.Thread(target=reply, daemon=True, name=f"chat-{agent['id']}").start()

    def _chat_record(self, lab_id, agent):
        """What an agent answers from: the contract, every bet's score, the board's call, the pick's facts and open
        questions, and this agent's own latest work."""
        lab = self._lab(lab_id)
        board = [t for t in self._leaderboard(lab_id) if t["label"]]
        last = self.db.one("SELECT decision FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k DESC", lab_id)
        pick = self._pick(lab_id)
        own = [e for e in self.timeline(lab_id, agent_id=agent["id"], last=60) if e["kind"] == "output"][-6:]
        evidence = self.db.all("SELECT id, type, content FROM claims WHERE lab_id = ? AND task_id = ? AND status = 'verified' "
                               "AND type IN ('quote', 'data', 'metric', 'derived', 'computed') ORDER BY created LIMIT 12",
                               lab_id, pick["id"]) if pick else []
        return {"contract": lab.get("contract") or {},
                "bets": [f"{t['label']}: {t['title']} score={fmt(t['score'])} [{t['status']}]" for t in board],
                "decision": (last or {}).get("decision") or {},
                "pick": pick and org.fact_line(pick, self.base_rate(pick.get("facts"))),
                "evidence": [f"{c['id']} ({c['type']}): {c['content'][:240]}" for c in evidence],
                "pick_label": pick and pick["label"], "pick_score": pick and pick.get("score"),
                "own_work": [f"{(e['body'] or {}).get('title')}: {str((e['body'] or {}).get('text') or '')[:600]}" for e in own]}

    def timeline(self, lab_id, after=0, agent_id=None, limit=200, last=None):
        """Entries after a sequence number, oldest first; with last=N, the newest N, oldest first."""
        self._lab(lab_id)
        sql, args = "SELECT * FROM timeline WHERE lab_id = ? AND seq > ?", [lab_id, int(after)]
        if agent_id:
            sql, args = sql + " AND agent_id = ?", args + [agent_id]
        if last:
            return self.db.all(sql + " ORDER BY seq DESC LIMIT ?", *args, min(int(last), 500))[::-1]
        return self.db.all(sql + " ORDER BY seq LIMIT ?", *args, min(int(limit), 500))

    def source(self, lab_id, source_id):
        src = self.db.one("SELECT * FROM sources WHERE id = ? AND lab_id = ?", source_id, lab_id)
        if not src:
            raise KeyError(source_id)
        return {**src, "text": pathlib.Path(src["path"]).read_text(encoding="utf-8", errors="replace")}

    def send_message(self, lab_id, text, message_id=None):
        """Founder notes reach the CEO and the departments at their next call; a repeated message_id is ignored."""
        self._lab(lab_id)
        ceo = self.db.one("SELECT id FROM agents WHERE lab_id = ? AND role = 'ceo'", lab_id)

        def make():
            mid = new_id("msg")
            self.db.insert("inbox", id=mid, agent_id=ceo["id"], text=text.strip())
            self._log(lab_id, None, "user", title="Founder", text=text.strip())
            return mid

        return self.db.journal(f"msg:{lab_id}:{message_id or new_id('m')}", make)[0]

    def answer(self, approval_id, answer):
        ap = self.db.one("SELECT * FROM approvals WHERE id = ?", approval_id)
        if not ap:
            raise KeyError(approval_id)
        if ap["status"] != "pending":
            return ap
        if answer not in ap["options"]:
            raise ValueError(f"answer must be one of {ap['options']}")
        self.db.update("approvals", approval_id, status="answered", answer=answer, resolved=time.time())
        lab = self._lab(ap["lab_id"])
        if lab["status"] == "needs_input" and not self.db.one(
                "SELECT id FROM approvals WHERE lab_id = ? AND status = 'pending'", ap["lab_id"]):
            self._set_lab(ap["lab_id"], status="running")
        self._log(ap["lab_id"], None, "user", title="Founder answered", text=f"{ap['question']} -> {answer}")
        self.bus.publish("approval", lab_id=ap["lab_id"], approval_id=approval_id)
        gate = self.gates.get(approval_id)
        if gate:
            gate.set()
        return self.db.one("SELECT * FROM approvals WHERE id = ?", approval_id)

    def review(self, lab_id, believe, fair, missed="", note=""):
        """The founder's judgement of a lab's pick: the signal no data can give yet. It is kept on the lab, measured
        against the judge, and handed to the next lab's Playbook."""
        if believe not in REVIEW_ANSWERS or fair not in REVIEW_ANSWERS:
            raise ValueError(f"answers are one of: {', '.join(REVIEW_ANSWERS)}")
        pick = self._pick(lab_id)
        review = {"believe": believe, "fair": fair, "missed": str(missed or "").strip()[:600],
                  "note": str(note or "").strip()[:1000], "at": time.time(),
                  "pick": pick and {"id": pick["id"], "label": pick["label"], "title": pick["title"], "score": pick["score"]}}
        self._set_lab(lab_id, review=review)
        self._log(lab_id, None, "user", title="Founder review",
                  text=f"Believe in the pick: {believe}. Case against fair: {fair}."
                       + (f" Missed: {review['missed']}." if review["missed"] else "") + (f" {review['note']}" if review["note"] else ""))
        return review

    def record_test(self, lab_id, test, result, numbers="", note=""):
        """A real-world test of the lab's pick and what happened: the outcome that grades the lab, where a review is
        an opinion. Kept on the lab in order; nothing is ever edited, a later result is a new entry."""
        test = str(test or "").strip()[:300]
        if not test or result not in TEST_RESULTS:
            raise ValueError(f"say what was tested, and a result: {', '.join(TEST_RESULTS)}")
        lab = self._lab(lab_id)
        pick = self._pick(lab_id)
        entry = {"test": test, "result": result, "numbers": str(numbers or "").strip()[:300],
                 "note": str(note or "").strip()[:600], "at": time.time(), "pick": pick and pick["id"]}
        self._set_lab(lab_id, tests=[*(lab.get("tests") or []), entry])
        self._log(lab_id, None, "user", title="Real test recorded",
                  text=f"{test}: {result}." + (f" {entry['numbers']}." if entry["numbers"] else ""))
        return entry

    def deepen(self, lab_id, rounds=3, budget=2.0):
        """Keep refining a finished lab's best bet for up to `rounds` rounds, each aimed at the judge's weak points and
        away from directions already tried, keeping whichever scores best. The best bet is first judged again,
        averaged, and every round must beat that fresh score. Spends at most `budget` more dollars."""
        lab = self._lab(lab_id)
        if lab["status"] not in ("review", "stopped"):
            raise ValueError("only a finished lab can be deepened")
        if not 1 <= int(rounds) <= 5 or not 0 < float(budget) <= 10:
            raise ValueError("rounds is 1 to 5 and budget is up to $10")
        if not any(t["score"] is not None and t["status"] == "completed" for t in self._leaderboard(lab_id)):
            raise ValueError("the lab has no finished, scored bet to deepen")
        self._set_lab(lab_id, status="running", spend_cap=lab["spent"] + float(budget))
        thread = threading.Thread(target=self._staged, args=(lab_id, "deepen", self._deepen, lab_id, int(rounds)),
                                  daemon=True, name=f"deepen-{lab_id}")
        self.threads[lab_id] = thread
        thread.start()

    def _deepen(self, lab_id, rounds):
        ceo = self._agent(lab_id, "ceo")["id"]
        try:
            lab = self._lab(lab_id)
            cyc = self.db.all("SELECT * FROM cycles WHERE lab_id = ? ORDER BY k", lab_id)[-1]
            cycle = {**org.cycles_for(lab["world"], lab["cycles_total"])[cyc["k"] - 1], "id": cyc["id"],
                     "briefing": cyc["briefing"]}
            best = next(t for t in self._leaderboard(lab_id) if t["score"] is not None and t["status"] == "completed")
            top = best["score"]
            if lab["world"] != "sim":
                # the best of several bets tends to be the luckiest draw (12-04: a stored 68.5 re-judged at about 58),
                # so each round must beat this fresh averaged score, judged the same way the rounds are
                claims = self.db.all("SELECT * FROM claims WHERE task_id = ? AND status = 'verified'", best["id"])
                top, _ = self._judged(lab_id, best, claims)
                self._log(lab_id, ceo, "output", cycle["k"], title="Judged again, unchanged",
                          text=f"{best['label']} scored {fmt(best['score'])} and, judged again on the same evidence, "
                               f"{fmt(top)}: each round must beat {fmt(top)}, judged the same way.")
            # each round refines the best so far; a round that doesn't beat it is kept as a tried direction, with the
            # judge's strongest reason against, so the next round goes elsewhere (12-04: two rounds made the same
            # narrowing and both fell to "the evidence shows delay, not loss")
            start, tried = best["label"], []
            for k in range(rounds):
                self._check(lab_id)
                lab = self._lab(lab_id)
                if lab["provider"] != "mock" and lab["spent"] + self._worst_bet_cost(lab_id) > lab["spend_cap"]:
                    self._log(lab_id, ceo, "system", cycle["k"], title="Deepening stopped",
                              text=f"Round {k + 1} might not fit in what's left of the budget.")
                    break
                tid = self._topup(lab_id, cycle, "refinement", parent_id=best["id"], tried=tried)
                self._idea_agent(lab_id, cycle, tid)
                task = self._score(lab_id, tid, runs=JUDGE_RUNS)  # judged as the bar it must beat was
                if task["score"] is not None and task["score"] > top:
                    self._log(lab_id, ceo, "output", cycle["k"], title="Deepened the best bet",
                              text=f"Round {k + 1}: {task['label']} scored {fmt(task['score'])}, up from {fmt(top)}.")
                    best, top, tried = task, task["score"], []
                    continue
                against = [a for a in (task.get("judge") or {}).get("arguments") or []
                           if a["side"] == "against" and a.get("claim_ids")]
                why = max(against, key=lambda a: a.get("quality", 0))["text"] if against else "no stronger evidence"
                tried.append({"title": task["title"], "score": task["score"], "why": why})
                self._log(lab_id, ceo, "system", cycle["k"], title="A direction that didn't pay",
                          text=f"Round {k + 1} ({task['label']}) scored {fmt(task['score'])}, not above {fmt(top)}. "
                               f"Why: {why[:300]}")
            self._log(lab_id, ceo, "output", cycle["k"], title="Deepening finished",
                      text=f"Best after {k + 1} round(s): {best['label']} at {fmt(top)}"
                           + (f", up from {start}." if best["label"] != start else f"; no round beat {start}."))
            self._set_lab(lab_id, status="review")
        except Stopped:
            self._set_lab(lab_id, status="stopped")
        except (Exception, UsageLimit) as e:  # the lab stays reviewable; the failure is on its timeline
            self._log(lab_id, None, "error", title="Deepening failed", text=f"{type(e).__name__}: {e}")
            self._set_lab(lab_id, status="review")

    def operate(self, lab_id, budget=3.0):
        """Run a finished lab's pick through 24 simulated months, after LLM-as-Environment (Choi et al., arXiv
        2612.02437): a referee model judges each quarter's rates as ranges citing the lab's facts, the CEO sets each
        quarter's plan, and code compounds the rates and runs SIM_RUNS seeded paths for the CEO's plan and for a
        scripted do-little plan, so the founder sees what has to be true rather than one forecast."""
        lab = self._lab(lab_id)
        if lab["status"] not in ("review", "stopped") or lab["world"] == "sim":
            raise ValueError("operate the pick of a finished founder lab")
        if not 0 < float(budget) <= 10:
            raise ValueError("budget is up to $10")
        if not self._pick(lab_id):
            raise ValueError("the lab has no pick to operate")
        self._set_lab(lab_id, status="running", spend_cap=lab["spent"] + float(budget))
        self._start_job(lab_id, "operate", {"sim": lab.get("sim")})

    def _operate(self, lab_id):
        # the world is judged by The Record, the paper's historian-judge, and searched by The Auditor: both sit outside
        # the team, so every one of the 16 roles can be in it
        ceo = self._agent(lab_id, "ceo")
        referee = self._agent(lab_id, "record") or self._agent(lab_id, "economist")
        searcher = self._agent(lab_id, "auditor") or self._agent(lab_id, "cfo")
        try:
            lab, pick = self._lab(lab_id), self._pick(lab_id)
            last = self.db.one("SELECT decision FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k DESC", lab_id)
            prior = lab.get("sim") or {}
            # each idea's opening is judged once and kept, as the paper's initial states are: a rerun compares like
            # with like
            openings = dict(prior.get("openings") or {}) if prior.get("pick") == pick["id"] else {}
            if prior.get("pick") == pick["id"] and prior.get("setup"):
                openings.setdefault(pick["id"], prior["setup"])
            ideas = {t["id"]: t for t in self._ideas(lab_id, pick)}
            facts = {i: self._sim_facts(lab_id, t) for i, t in ideas.items()}
            setup = self._sim_opening(lab_id, referee, pick, facts[pick["id"]], openings, last and last["decision"])
            start = sim.new_company(setup, pick["id"])
            fixed = {**SIM_SCRIPTED, "price": setup["price"], "idea": pick["id"]}
            tracks, search, playbook = self._sim_tracks(lab_id, ideas, facts, openings, start, setup, ceo, referee,
                                                        fixed, searcher)
            runs = {}
            for name, t in tracks.items():
                plan_for = lambda q, p=t["plans"]: p[min(q, len(p) - 1)]
                runs[name] = {**sim.simulate(start, t["ranges"], plan_for, runs=SIM_RUNS, target_mrr=SIM_TARGET,
                                             openings=openings, funding=t["funding"]),
                              "quarters": t["quarters"], "cruxes": t.get("cruxes") or [],
                              "swing": sim.swing(start, t["ranges"], plan_for, openings=openings, funding=t["funding"])}
                weak = {k for q in t["quarters"] for k in q["unsupported"]}  # a driver with no source is flagged
                for d in runs[name]["drivers"]:
                    d["unsupported"] = d["rate"] in weak
            best = max(search, key=lambda n: runs[n]["score"]["p"]) if search else None
            ua, ub = runs["A"]["score"]["p"], runs["B"]["score"]["p"]
            up = runs[best]["score"]["p"] if best else None
            # the paper's grade on the owner's score, where only never dying and success count: the share of the gap
            # between the scripted plan (0%) and the search's best team (100%) that the CEO's team closes; none when
            # the search did no better than the scripted plan
            grade = round((ua - ub) / (up - ub), 3) if best and up > ub else None
            for name in ("A", best):  # what it would take, worked out by code at no model cost
                if name and runs[name]["reach_target"]["p"] < 0.5:
                    t = tracks[name]
                    plan_for = lambda q, p=t["plans"]: p[min(q, len(p) - 1)]
                    runs[name]["needs"] = [n for n in (sim.requirement(start, t["ranges"], plan_for, k, SIM_TARGET,
                                                                       openings=openings, funding=t["funding"])
                                                       for k in ("lead_rate", "win_rate")) if n]
            result = {"setup": setup, "openings": openings, "pick": pick["id"],
                      "ideas": {i: t["title"] for i, t in ideas.items()}, "facts": facts[pick["id"]],
                      "target_mrr": SIM_TARGET,
                      "models": {"operator": ceo.get("model") or lab["model"], "referee": referee.get("model") or lab["model"],
                                 "search": searcher.get("model") or lab["model"]},
                      "agent": {**runs["A"], "playbook": playbook}, "scripted": {**runs["B"], "plan": fixed},
                      "search": {n: {**runs[n], "strategy": text} for n, text in search.items()}, "best": best,
                      "grade": grade}
            self.db.update("labs", lab_id, sim=result)
            self._write(lab_id, "reports/simulation.md", sim_md(pick, result))
            a = result["agent"]
            self._log(lab_id, referee["id"], "output", None, title="Operated in simulation", file="reports/simulation.md",
                      text=f"{pick['title']}: over {SIM_RUNS} simulated runs of 24 months, the CEO's team keeps going in "
                           f"{a['survive']['p']:.0%} and reaches ${SIM_TARGET:,} a month in {a['reach_target']['p']:.0%}"
                           + (f"; it closes {grade:.0%} of the gap between doing little and the best team found."
                              if grade is not None else "."))
            self._set_lab(lab_id, status="review")
        except Stopped:
            self.ended[lab_id] = True
            self._set_lab(lab_id, status="stopped")
        except Exception as e:  # the lab stays reviewable; the failure is on its timeline
            self.ended[lab_id] = True
            self._log(lab_id, None, "error", title="Simulation failed", text=f"{type(e).__name__}: {e}")
            self._set_lab(lab_id, status="review")

    def _sim_opening(self, lab_id, referee, task, facts, openings, decision):
        """An idea's opening (its buyers, price and way of buying), judged once by the referee and kept in
        `openings`."""
        if task["id"] not in openings:
            out = self._ask(lab_id, referee, "sim_open", org.SIM_REFEREE,
                            org.sim_open_prompt(self._lab(lab_id), task, facts, decision),
                            {"label": "Simulation", "idea": task["id"]})
            openings[task["id"]] = self._sim_setup(task, out, facts)
        return openings[task["id"]]

    def _sim_facts(self, lab_id, pick):
        """What the referee may cite: the pick's fact sheet and its numbers computed by code, each with its claim id."""
        lines, facts = [], pick.get("facts") or {}
        for key in ("buyers", "affected_pct", "pain_usd_year", "spend_usd_year"):
            if key in facts:
                lines.append({"id": facts[key]["claim_id"], "text": f"{key.replace('_', ' ')}: {facts[key]['value']:g}"})
        for key in ("workaround", "trigger"):
            if key in facts:
                lines.append({"id": facts[key]["claim_id"], "text": f"{key}: {facts[key].get('date', '')} {facts[key]['text']}".strip()})
        for c in self.db.all("SELECT id, content FROM claims WHERE task_id = ? AND status = 'verified' AND type IN "
                             "('data', 'derived', 'metric', 'computed') ORDER BY created", pick["id"])[:12]:
            lines.append({"id": c["id"], "text": c["content"][:220]})
        if len(lines) < 12:
            for c in self.db.all("SELECT id, content FROM claims WHERE task_id = ? AND status = 'verified' AND type = "
                                 "'quote' ORDER BY created", pick["id"])[:12 - len(lines)]:
                lines.append({"id": c["id"], "text": c["content"][:220]})
        return lines

    def _sim_setup(self, pick, out, facts):
        """The opening from the referee's setup, with every number bounded and a measured buyer count winning over a
        judged one; what each number rests on is kept."""
        def num(key, lo, hi, default):
            try:
                v = float(out.get(key))
            except (TypeError, ValueError):
                return default
            return min(hi, max(lo, v)) if math.isfinite(v) else default
        measured = ((pick.get("facts") or {}).get("buyers") or {}).get("value")
        judged = num("buyer_accounts", 1, 1e8, 1000)
        if measured and out.get("measured_is_whole_market") is False and judged > measured:
            measured = None  # the measured count is part of the market (one state, a sample): the sized estimate stands
        accounts = int(measured or judged)
        known = {f["id"] for f in facts} | set(org.SIM_BENCHMARKS)
        raw = out.get("cites") if isinstance(out.get("cites"), dict) else {}
        cites = {k: v for k, v in raw.items() if isinstance(v, str) and v in known}
        if measured:
            cites["buyer_accounts"] = pick["facts"]["buyers"]["claim_id"]
        events = [{"month": int(e["month"]), "text": str(e.get("text") or "")[:200], "fact": e.get("fact")}
                  for e in (out.get("events") or []) if isinstance(e, dict) and str(e.get("month", "")).isdigit()
                  and 1 <= int(e["month"]) <= sim.MONTHS][:6]
        return {"price": num("price", 0, 100_000, 200), "motion": "self_serve" if out.get("motion") == "self_serve" else "sold",
                "accounts": accounts, "tam_annual": num("tam_annual_usd", 0, 1e12, accounts * 2400),
                "sales_cycle_months": num("sales_cycle_months", 0, 24, 2), "decisions_per_seller": num("decisions_per_seller", 1, 500, 20),
                "gross_margin": num("gross_margin", 0, 1, 0.8), "cash": 500_000, "eng": 0, "sales": 0,
                "salary_monthly": 9000, "founders": 2, "founder_salary_monthly": 3_200,  # assumed, as is the cash
                "founder_selling": 0.5, "events": events, "cites": cites}

    def _sim_search(self, lab_id, titles, facts, setup, searcher, q, track, strategies, observed, fixed):
        """One quarter of the paper's privileged search: an agent shown the engine's rules plays SIM_SEARCH branches
        quarter by quarter, seeing each branch's record and how the referee judged every plan last quarter, as the
        paper's search plays the environment and compares outcomes; a branch may pivot like the CEO's team. In the
        first quarter it names its branches, each a different strategy. 12-05: written as whole plans up front, without
        seeing results, all four branches hired sellers the referee gave few leads to and ran out of cash. Returns each
        branch's plan for this quarter; a broken field keeps the branch's last value."""
        out = self._ask(lab_id, searcher, "sim_search", org.SIM_SEARCHER,
                        org.sim_search_prompt(titles, facts, setup, SIM_SEARCH, q, {n: track[n] for n in strategies},
                                              observed, SIM_TARGET),
                        {"label": "Simulation", "quarter": q, "count": SIM_SEARCH, "ideas": list(titles)})
        given = out.get("branches") if isinstance(out.get("branches"), dict) else {}
        if q == 0:
            for name in (f"C{i}" for i in range(1, SIM_SEARCH + 1)):
                if isinstance(given.get(name), dict):
                    strategies[name] = str(given[name].get("strategy") or "")[:200]
        return {n: self._sim_plan(given.get(n) if isinstance(given.get(n), dict) else {},
                                  (track.get(n) or {}).get("last_plan") or fixed, titles) for n in strategies}

    def _sim_tracks(self, lab_id, ideas, facts, openings, start, setup, ceo, referee, fixed, searcher):
        """Eight quarters on the likely path for every team side by side: A, the CEO's, set quarter by quarter with a
        Playbook of one lesson a quarter; B, the scripted do-little plan; C1 and on, the search's branches. Any team
        but B may pivot to another researched idea, keeping its people, cash, customers and lessons; a new idea's
        opening is judged once. Each quarter the referee judges every plan in one call, under neutral names, so plans
        on the same idea differ only by what differs between them; separate calls contradicted each other on 12-05
        (more marketing and two sellers drew half the leads of the do-little plan). Code then compounds three months of
        each on its likely rates. A contradiction that survives is recorded, not hidden. Returns the tracks, the
        search's branch strategies and the CEO's Playbook."""
        titles = {i: t["title"] for i, t in ideas.items()}
        known = {f["id"] for fs in facts.values() for f in fs} | set(org.SIM_BENCHMARKS)
        fresh = lambda: {"state": dict(start, staff=dict(start["staff"])), "quarters": [], "plans": [], "history": [],
                         "previous": None, "last_plan": None, "pivoted": False, "funding": [], "cruxes": []}
        track, strategies, observed, playbook = {"A": fresh(), "B": fresh()}, {}, [], []
        team = self._team(lab_id, ceo)
        for q in range(sim.MONTHS // sim.QUARTER):
            a = track["A"]
            history, known_lessons = "\n".join(a["history"]), org.sim_playbook_lines(playbook, self._lab(lab_id)["playbook"])
            memos, attacks, spoken = self._sim_meeting(lab_id, team, titles, a["state"], history, q, known_lessons)
            out = self._ask(lab_id, ceo, "sim_plan", org.SIM_OPERATOR,
                            org.sim_plan_prompt(titles, a["state"], history, q, setup["salary_monthly"], known_lessons,
                                                SIM_TARGET, memos, attacks, team["board"], open_cruxes(a["cruxes"])),
                            {"label": "Simulation", "quarter": q, "ideas": list(titles)})
            for by, said in spoken + [(ceo["title"], out)]:  # every role learns; lessons count from the next quarter
                self._sim_learn(playbook, q + 1, by, said)
            meeting = {"memos": memos, "attacks": attacks, "applies": str(out.get("applies") or "")[:200],
                       "stay_case": str(out.get("stay_case") or "").strip()[:400], "cruxes": cruxes_of(out),
                       "claims": self._checked_claims(lab_id, ceo, out.get("claims"))}
            a["cruxes"] = carry_cruxes(a["cruxes"], meeting["cruxes"], f"Q{q + 1}")
            plans = {"A": self._sim_plan(out, a["last_plan"] or fixed, titles), "B": self._scripted(fixed, track["B"])}
            if q == 0 or strategies:  # a search that named no branch in the first quarter has none
                plans.update(self._sim_search(lab_id, titles, facts[start["idea"]], setup, searcher, q, track, strategies,
                                              observed, fixed))
                for name in strategies:
                    track.setdefault(name, fresh())
            for name, plan in plans.items():  # a pivot: the team carries its people, cash, customers and lessons
                t = track[name]
                if t["state"]["alive"] and plan["idea"] != t["state"]["idea"]:
                    self._sim_opening(lab_id, referee, ideas[plan["idea"]], facts[plan["idea"]], openings, None)
                    churn = t["previous"]["churn_rate"][1] if t["previous"] else sim.NEUTRAL["churn_rate"]
                    t["state"] = sim.enter(t["state"], plan, openings, churn)
                    t["previous"], t["pivoted"] = None, True
            names = list(plans)
            in_play = {track[n]["state"]["idea"] for n in names}
            events = [e for e in setup["events"] if sim.QUARTER * q < e["month"] <= sim.QUARTER * (q + 1)]
            prompt = org.sim_rates_prompt(titles, {i: facts[i] for i in ideas if i in in_play},
                                          {n: track[n]["state"] for n in names}, plans, q, events,
                                          {n: track[n]["previous"] for n in names})
            ctx = {"label": "Simulation", "quarter": q, "plans": names,
                   "raising": [n for n in names if plans[n].get("raise")]}
            out = self._ask(lab_id, referee, "sim_rates", org.SIM_REFEREE, prompt, ctx)
            missing = self._sim_missing(out, plans)
            if missing:  # asked again for what it left out, as the paper's engine re-asks, never a quiet no-sales quarter
                again = self._ask(lab_id, referee, "sim_rates", org.SIM_REFEREE,
                                  prompt + org.sim_retry_lines(missing), {**ctx, "retry": sorted(missing)})
                for name in missing:
                    if isinstance(again.get(name), dict):
                        out[name] = {**(out.get(name) if isinstance(out.get(name), dict) else {}), **again[name]}
                missing = self._sim_missing(out, plans)
            for name in names:
                t, plan = track[name], plans[name]
                side = out.get(name) if isinstance(out.get(name), dict) else {}
                judged = side.get("rates") if isinstance(side.get("rates"), dict) else {}
                ranges, cites, unsupported = {}, {}, []
                for k in sim.RATES:
                    entry = judged.get(k) if isinstance(judged.get(k), dict) else {}
                    low, mid, high = sim.clean_range(k, entry.get("range"))
                    if entry.get("cite") in known:
                        cites[k] = entry["cite"]
                        ranges[k] = (low, mid, high)
                    else:  # no valid citation: kept, but widened and shown as unsupported
                        unsupported.append(k)
                        ranges[k] = sim.widen(k, (low, mid, high))
                visible = t["previous"] is None or bool(events) or any(
                    plan.get(x) != (t["last_plan"] or {}).get(x) for x in ("price", "marketing", "sales_target"))
                ranges["win_rate"] = sim.guard_win(t["previous"] and t["previous"]["win_rate"], ranges["win_rate"], visible)
                funding = None
                if plan.get("raise"):  # a round: its chance and size judged from the record, never above the ask
                    raw = side.get("funding") if isinstance(side.get("funding"), dict) else {}
                    chance, amount = self._sim_number(raw.get("chance"), 0, 1), self._sim_number(raw.get("amount"), 0, plan["raise"])
                    funding = {"ask": plan["raise"], "chance": chance, "amount": amount}
                t["funding"].append(funding and (funding["chance"], funding["amount"]))
                t["quarters"].append({"quarter": q + 1, "plan": plan, "idea": t["state"]["idea"], "pivot": t["pivoted"],
                                      "ranges": ranges, "cites": cites, "unsupported": unsupported, "events": events,
                                      "funding": funding, "fallback": missing.get(name, [])})
                t["pivoted"] = False
            # reinvention by default (Frontier Autolab): a team that keeps its idea must say why with the numbers
            meeting["stayed_without_a_case"] = (plans["A"]["idea"] == track["A"]["quarters"][-2]["idea"]
                                                if len(track["A"]["quarters"]) > 1 else False) and not meeting["stay_case"]
            track["A"]["quarters"][-1]["meeting"] = meeting
            self._sim_learn(playbook, q + 1, referee["title"], out)  # the historian-judge's lesson, as in the paper
            for x in names:  # on one idea, more marketing and selling at no higher price must not bring fewer leads
                for y in names:
                    px, py, qx = plans[x], plans[y], track[x]["quarters"][-1]
                    if (x != y and qx["idea"] == track[y]["quarters"][-1]["idea"]
                            and px["marketing"] >= py["marketing"] and px["sales_target"] >= py["sales_target"]
                            and px["price"] <= py["price"]
                            and qx["ranges"]["lead_rate"][1] < track[y]["quarters"][-1]["ranges"]["lead_rate"][1]):
                        qx.setdefault("contradiction", "more marketing and selling at no higher price, yet fewer leads "
                                                       f"than {SIM_NAMES.get(y, f'search plan {y[1:]}')}")
            for name in names:
                t = track[name]
                before = t["state"]["cash"]
                for _ in range(sim.QUARTER):
                    if t["state"]["alive"]:
                        t["state"], _ = sim.step(t["state"], {k: v[1] for k, v in t["quarters"][-1]["ranges"].items()},
                                                 plans[name])
                t["burn"] = (before - t["state"]["cash"]) / 100 / sim.QUARTER  # dollars a month, before any round
                offer = t["funding"][-1]
                if offer and offer[0] >= 0.5:  # on the likely path, a round closes when its chance is at least even
                    t["state"] = sim.fund(t["state"], offer)
                st = t["state"]
                t["history"].append(f"Q{q + 1} on {titles[st['idea']]}: {json.dumps(plans[name])} -> month "
                                    f"{st['month']}: cash ${st['cash'] / 100:,.0f}, revenue ${sim.revenue(st):,.0f}/mo, "
                                    f"customers {st['customers']:.1f}")
                t["previous"], t["last_plan"] = t["quarters"][-1]["ranges"], plans[name]
                t["plans"].append(plans[name])
            observed = [f"Plan {n} on {titles[track[n]['state']['idea']]}: price ${p['price']:,.0f}, marketing "
                        f"${p['marketing']:,.0f} a month, {p['sales_target']} selling -> likely "
                        f"{track[n]['previous']['lead_rate'][1]:g} new prospects a month, "
                        f"{track[n]['previous']['win_rate'][1]:.1%} of deciding prospects buy" for n, p in plans.items()]
        return ({n: {"ranges": [x["ranges"] for x in t["quarters"]], "plans": t["plans"], "quarters": t["quarters"],
                     "funding": t["funding"], "cruxes": t["cruxes"]} for n, t in track.items()}, strategies, playbook)

    def _team(self, lab_id, ceo):
        """All 16 roles as one company: each department's head writes for every member's lens, the CEO decides with the
        board's (the other executives), and the Red Team attacks. A role the lab doesn't have is left out."""
        everyone = self.db.all("SELECT * FROM agents WHERE lab_id = ? ORDER BY rowid", lab_id)
        heads = [x for x in (self._agent(lab_id, r) for r in SIM_DEPARTMENTS) if x]
        return {"departments": [(h, [m for m in everyone if m["department"] == h["department"] and m["id"] != h["id"]])
                                for h in heads],
                "board": [m for m in everyone if m["department"] == ceo["department"] and m["id"] != ceo["id"]],
                "red_team": self._agent(lab_id, "red_team")}

    def _meet(self, lab_id, team, calls, memo_ask, attack_ask, ctx, evidence=None):
        """The paper's era protocol, one round: the departments write memos in parallel, each citing a Playbook lesson
        it applies or argues against, then the Red Team attacks them. memo_ask(agent, members) and attack_ask(memos)
        give each call's (system, prompt). Each memo's claims are checked against the record (`evidence`: the running
        company, when it is newer than the database) and its readers see each claim's result. Returns the memos, the
        attacks, and what each role said, for its lesson."""
        def memo(department):
            agent, members = department
            system, prompt = memo_ask(agent, members)
            return agent, self._ask(lab_id, agent, calls[0], system, prompt, ctx)
        with ThreadPoolExecutor(max_workers=3) as pool:
            said = list(pool.map(memo, team["departments"]))
        memos = {agent["role"]: {"by": agent["title"], "recommendation": str(out.get("recommendation") or "")[:600],
                                 "applies": str(out.get("applies") or "")[:200],
                                 "intents": out.get("intents") if isinstance(out.get("intents"), list) else [],
                                 "claims": self._checked_claims(lab_id, agent, out.get("claims"), evidence)}
                 for agent, out in said}
        attacks, spoken = {}, [(agent["title"], out) for agent, out in said]
        if team["red_team"] and memos:
            system, prompt = attack_ask(memos)
            out = self._ask(lab_id, team["red_team"], calls[1], system, prompt, {**ctx, "roles": list(memos)})
            raw = out.get("attacks") if isinstance(out.get("attacks"), dict) else {}
            attacks = {role: str(raw[role])[:400] for role in memos if raw.get(role)}
            spoken.append((team["red_team"]["title"], out))
        return memos, attacks, spoken

    def _checked_claims(self, lab_id, agent, raw, evidence=None):
        """A message's claims, each checked against records its author could not write (autolab/proof.py). A failed
        claim goes on the timeline, so nobody takes it as fact."""
        checked = []
        for claim in (raw if isinstance(raw, list) else [])[:MAX_CLAIMS]:
            result, why = proof.check(self.db, lab_id, claim, ops=evidence, workspace=self._workspace(lab_id))
            shown = claim if isinstance(claim, dict) else {"type": str(claim)[:40], "args": {}}
            checked.append({"claim": {"type": str(shown.get("type"))[:40], "args": shown.get("args") if
                                      isinstance(shown.get("args"), dict) else {}}, "result": result, "why": why})
        failed = [c for c in checked if c["result"] == proof.FAILED]
        if failed:
            self._log(lab_id, agent["id"], "system", None, title=f"{agent['title']} made a claim the record contradicts",
                      text="; ".join(f"{c['claim']['type']} {json.dumps(c['claim']['args'], sort_keys=True)}: {c['why']}"
                                     for c in failed))
        return checked

    def _sim_meeting(self, lab_id, team, titles, state, history, q, playbook):
        """One simulated quarter's meeting (see _meet)."""
        memos, attacks, spoken = self._meet(
            lab_id, team, ("sim_memo", "sim_attack"),
            lambda agent, members: (org.SIM_DEPARTMENT, org.sim_memo_prompt(agent, members, titles, state, history, q,
                                                                           playbook, SIM_TARGET)),
            lambda memos: (org.SIM_RED_TEAM, org.sim_attack_prompt(titles, state, history, q, playbook, memos, SIM_TARGET)),
            {"label": "Simulation", "quarter": q, "ideas": list(titles)})
        for m in memos.values():
            m.pop("intents")
        return memos, attacks, spoken

    @staticmethod
    def _sim_learn(playbook, quarter, by, out):
        """Every role keeps improving: one lesson a quarter into the shared Playbook. A lesson the results contradict is
        revised, never deleted, as the paper's judge softened a lesson history disagreed with."""
        lesson = out.get("lesson")
        if not isinstance(lesson, str) or not lesson.strip():
            return
        entry = {"n": len(playbook) + 1, "quarter": quarter, "by": by, "lesson": lesson.strip()[:240]}
        old = re.fullmatch(r"#?(\d+)", str(out.get("revises")).strip())
        if old and 1 <= int(old.group(1)) <= len(playbook) and not playbook[int(old.group(1)) - 1].get("revised_by"):
            playbook[int(old.group(1)) - 1]["revised_by"] = entry["n"]
            entry["revises"] = int(old.group(1))
        playbook.append(entry)

    @staticmethod
    def _sim_plan(out, previous, ideas=()):
        """A quarter's plan, every field bounded; a missing or broken field keeps the last value, and an idea the
        team never researched keeps the current one."""
        plan = dict(previous)
        for key, lo, hi in (("price", 0, 100_000), ("marketing", 0, 1_000_000), ("product", 0, 1_000_000),
                            ("eng_target", 0, 50), ("sales_target", 0, 50)):
            try:
                v = float(out.get(key))
            except (TypeError, ValueError):
                continue
            if math.isfinite(v):
                plan[key] = min(hi, max(lo, int(v) if key.endswith("_target") else v))
        if isinstance(out.get("idea"), str) and out["idea"] in ideas:
            plan["idea"] = out["idea"]
        plan["raise"] = Engine._sim_number(out.get("raise"), 0, sim.RAISE_MAX)  # a round is asked for one quarter
        plan["why"] = str(out.get("why") or "")[:300]
        return plan

    @staticmethod
    def _sim_number(value, lo, hi):
        """A judged number bounded to [lo, hi]; anything broken is lo."""
        try:
            v = float(value)
        except (TypeError, ValueError):
            return lo
        return min(hi, max(lo, v)) if math.isfinite(v) else lo

    @staticmethod
    def _scripted(fixed, track):
        """The do-little plan, with the one financing rule of the paper's scripted reference (scripted_reference.py):
        when fewer than 9 months of cash are left, raise 18 months of burn, at least $250,000."""
        burn, cash = track.get("burn") or 0, track["state"]["cash"] / 100
        raising = burn > 0 and cash / burn < 9
        return {**fixed, "raise": max(250_000, round(18 * burn, -4)) if raising else 0}

    @staticmethod
    def _sim_missing(out, plans):
        """What the referee's answer left out: for each plan, the rates without a range, and the funding of a plan that
        raises. Empty when the answer is whole."""
        missing = {}
        for name, plan in plans.items():
            side = out.get(name) if isinstance(out.get(name), dict) else {}
            rates = side.get("rates") if isinstance(side.get("rates"), dict) else {}
            gaps = [k for k in sim.RATES if not isinstance(rates.get(k), dict) or rates[k].get("range") is None]
            if plan.get("raise") and not isinstance(side.get("funding"), dict):
                gaps.append("funding")
            if gaps:
                missing[name] = gaps
        return missing

    def _ideas(self, lab_id, pick):
        """The ideas the team researched, the pick first: a startup is its team, not one idea, so the team may pivot to
        the lab's next best bets."""
        bets = [pick] + [t for t in self._leaderboard(lab_id) if t["score"] is not None and t["id"] != pick["id"]]
        return bets[:1 + SIM_PIVOTS]

    # ---------- running the startup for real ----------

    def run_week(self, lab_id, budget=3.0):
        """One week of running the pick for real (see _run_week); the founder starts each week."""
        lab = self._lab(lab_id)
        if lab["status"] not in ("review", "stopped") or lab["world"] == "sim":
            raise ValueError("run the pick of a finished founder lab")
        if not 0 < float(budget) <= 10:
            raise ValueError("budget is up to $10")
        if not self._pick(lab_id):
            raise ValueError("the lab has no pick to run")
        if (lab.get("ops") or {}).get("stopped"):
            raise ValueError("the founder stopped this startup")
        self._set_lab(lab_id, status="running", spend_cap=lab["spent"] + float(budget))
        self._start_job(lab_id, "week", {"ops": lab.get("ops")})

    # ---------- resumable stages (docs/architecture/record.md) ----------
    def _start_job(self, lab_id, stage, before):
        """Runs a stage as a run with its own id. `before` holds the lab's fields the stage changes, as they were when
        it began, so a resumed run starts from the same place."""
        self._set_lab(lab_id, resume={"stage": stage, "before": before, "resumes": 0}, run=new_id("run"))
        self._launch(lab_id, stage)

    def _own(self, lab_id):
        """An engine beside the app (take_over=False) holds the lab's folder lock from before its row says it runs
        (create_lab) until the process ends, so the app neither takes it over nor continues it meanwhile."""
        if not self.take_over and lab_id not in self.owned:
            folder = self.data / "labs" / lab_id
            folder.mkdir(parents=True, exist_ok=True)
            self.owned[lab_id] = hold_folder(folder)

    def _run_elsewhere(self, lab_id):
        """Whether another process, an `autolab ask` beside the app, is running this lab now."""
        return held_elsewhere(self.data / "labs" / lab_id)

    def _launch(self, lab_id, stage):
        thread = threading.Thread(target=self._job, args=(lab_id, stage), daemon=True, name=f"{stage}-{lab_id}")
        self.threads[lab_id] = thread
        thread.start()

    def _job(self, lab_id, stage):
        mine = self._lab(lab_id)["run"]
        opened = self._tk_open(lab_id, stage)
        try:
            getattr(self, RESUMABLE[stage])(lab_id)  # a stage ends the lab as review or stopped, failures included
        except UsageLimit as e:  # the plan's, not the work's: the stage stops where it is, as in a crash
            job = self._lab(lab_id).get("resume") or {}
            paid = self.db.one("SELECT COUNT(*) AS n FROM record WHERE lab_id = ? AND run = ?", lab_id, mine)["n"]
            tries = job.get("limit_tries", 0) + 1 if paid == job.get("limit_paid") else 1  # in a row, nothing paid
            due = (e.resets + LIMIT_SLACK if e.resets else time.time() + LIMIT_RETRY) if tries <= LIMIT_TRIES else None
            self._set_lab(lab_id, resume={**job, "limit_tries": tries, "limit_paid": paid})
            self.ended[lab_id] = {"limit": str(e), "resets": e.resets, "next_try": due}
            self._log(lab_id, None, "system", title="Paused at the plan's usage limit",
                      text=f"{e}. " + (f"It carries on by itself at {time.strftime('%H:%M', time.localtime(due))}; "
                                       "/continue in the terminal before then if the limit has lifted. " if due else
                                       f"It has tried {tries - 1} times with the limit still on, so it waits for you: "
                                       "/continue in the terminal once the limit has lifted. ")
                           + "Every step paid for so far comes back from the record at no cost.")
            self._set_lab(lab_id, status="stopped")
        except Exception as e:  # a failure before the stage's own handling: it ends visibly, never left "running"
            self.ended[lab_id] = True
            self._log(lab_id, None, "error", title="The stage failed", text=f"{type(e).__name__}: {e}")
            self._set_lab(lab_id, status="review")
        finally:
            self._tk_close(lab_id, stage, opened)
        # a stage that ended before its end keeps its run, so continue_stage gets back what it paid for
        ended, lab = self.ended.pop(lab_id, None), self._lab(lab_id)
        if lab.get("run") != mine:  # another stage began while this one was proved (up to 90 s): the lab is its now
            return
        keep = ended and lab.get("resume") and lab.get("run")
        self._set_lab(lab_id, resume={**lab["resume"], "run": lab["run"], "ended": ended} if keep else None, run=None)

    def continue_stage(self, lab_id, budget=None):
        """Starts again, under its own run, a stage that ended before its end (the plan's usage limit, a stop, a
        failure): every step it paid for comes back from the record at no cost, as after a restart, and it carries on
        from there. `budget`: dollars it may spend from now; without one the cap stays as it is."""
        with self.continue_lock:  # the watcher, the bench and the person may ask at once: the stage starts once
            lab = self._lab(lab_id)
            job = lab.get("resume") or {}
            if lab["status"] not in ("review", "stopped", "failed") or not job.get("ended") or not job.get("run"):
                raise ValueError("this lab has no stage to continue")
            if budget is not None:
                if not 0 < float(budget) <= 10:
                    raise ValueError("budget is up to $10")
                self._set_lab(lab_id, spend_cap=lab["spent"] + float(budget))
            run, job = job["run"], {k: v for k, v in job.items() if k not in ("run", "ended")}
            with self.count_lock:  # asked again from the run's start, so each request is counted from the start again
                for k in [k for k in self.counts if k[:2] == (lab_id, run)]:
                    del self.counts[k]
            self.db.update("labs", lab_id, run=run, resume=job)
            self._resume(self._lab(lab_id), job, restart=False)

    # ---------- Tracekit: the lab's own actions decided before they run and signed after (own-products.md) ----------
    def _staged(self, lab_id, stage, fn, *args):
        """`fn` under a Tracekit run of its own, proved at its end, as each stage `_job` runs is: for work that marks
        the lab running outside `_job` (deepening, re-judging), which went unsigned before the 12-06 review."""
        opened = self._tk_open(lab_id, stage)
        try:
            fn(*args)
        finally:
            self._tk_close(lab_id, stage, opened)

    def _tk_open(self, lab_id, stage):
        """Opens the stage's Tracekit run and tells it what the stage's prompts carry from before it. -> the run."""
        if not self._tk_ready():
            return None
        try:
            public = QUESTION_TK_TOOLS if self._lab(lab_id)["target"] == "question" else None
            run = self.tk_stage[lab_id] = tracekit_link.Run(agent="frontier-autolab", public_tools=public)
        except tracekit_link.TracekitError as e:
            self._log(lab_id, None, "system", title="Not signed by Tracekit",
                      text=f"Tracekit could not start a run for this stage ({e}); the lab's own record keeps every step.")
            return None
        # what the agents are given by Autolab and the person, not by a page: a host named here is no page's word
        self._tk_observe(lab_id, self._lab(lab_id)["goal"], "autolab:goal", "trusted")
        self._tk_observe(lab_id, org.RESEARCH_TOOLS, "autolab:research-tools", "trusted")
        # and everything from before this run that the stage's prompts carry and the web or other people wrote, or a
        # model wrote from it: each stage (and a continued or resumed one) is a new Tracekit run, so a host only that
        # text names would be unknown to it, and not held (12-06 review)
        for part in observe_parts(self._tk_carried(lab_id)):
            self._tk_observe(lab_id, part, "autolab:carried", "untrusted")
        return run

    def _tk_carried(self, lab_id):
        lab = self._lab(lab_id)
        texts = [c["content"] for c in self.db.all("SELECT content FROM claims WHERE lab_id = ? ORDER BY created", lab_id)]
        texts += [f"{s['title']} {s['url']}" for s in self.db.all("SELECT title, url FROM sources WHERE lab_id = ?", lab_id)]
        texts += [c["briefing"] for c in self.db.all("SELECT briefing FROM cycles WHERE lab_id = ?", lab_id) if c["briefing"]]
        for t in self.db.all("SELECT summary, notes, check_note, facts, judge FROM tasks WHERE lab_id = ?", lab_id):
            texts += [t[k] if isinstance(t[k], str) else json.dumps(t[k]) for k in t if t[k]]
        texts += [lab["playbook"], lab["company_state"], json.dumps(lab.get("ops") or {})]
        return [x for x in texts if x]

    def _tk_observe(self, lab_id, value, source, trust):
        run = self.tk_stage.get(lab_id)
        if run is None:
            return
        try:
            run.observe(value, source, trust)
        except tracekit_link.TracekitError:  # the index misses it: Tracekit holds more, never less
            run.gaps = getattr(run, "gaps", 0) + 1

    def _tk_close(self, lab_id, stage, run):
        """Closes and proves the run its caller opened, never one a later stage opened meanwhile."""
        if run is None:
            return
        if self.tk_stage.get(lab_id) is run:
            del self.tk_stage[lab_id]
        ok, text, entry = self._tk_prove(lab_id, run, stage)
        self._log(lab_id, None, "system" if ok else "error",
                  title="Signed by Tracekit" if ok else "Tracekit could not verify this stage", text=text.strip(),
                  **({"tracekit": entry} if entry else {}))

    @contextlib.contextmanager
    def _signing(self, lab_id, tool, args):
        """The stage's Tracekit run decides one of the lab's actions before it runs and signs it after, with
        `signed["result"]` if the caller sets it. Without a stage run (no Tracekit, or outside a stage) nothing
        happens. A refusal or a hold stops the action (TracekitRefused); if Tracekit stops answering, the action runs
        and the stage's line says it was not all signed."""
        run, signed = self.tk_stage.get(lab_id), {}
        if run is None:
            yield signed
            return
        try:
            call_id, d = run.decide(tool, args)
        except tracekit_link.TracekitError:
            run.gaps = getattr(run, "gaps", 0) + 1
            yield signed
            return
        if d.get("decision") in ("deny", "ask"):
            raise TracekitRefused(f"Tracekit {'refused' if d['decision'] == 'deny' else 'held'} {tool} "
                                  f"({', '.join(d.get('rule_ids') or [])}): {(d.get('reason') or '').split(' Instead:')[0]}")
        if d.get("unavailable"):  # the signer was down: allowed by the run's fail mode, and not signed
            run.gaps = getattr(run, "gaps", 0) + 1
        # results and errors go whole, and as themselves, not as JSON text: Tracekit indexes what a web tool brought
        # in (hosts, links) from the result, so a result cut short, or escaped ("\u0001evil.example"), would vouch for
        # a page it never saw as the agent did (12-06 review: an error page showed the agent 8,000 characters, the
        # signer 2,000)
        try:
            yield signed
        except BaseException as e:
            self._tk_complete(run, call_id, "error", f"{type(e).__name__}: {e}")
            raise
        result = signed.get("result")
        self._tk_complete(run, call_id, "ok", None if result is None else
                          result if isinstance(result, str) else json.loads(json.dumps(result, default=str)))

    @staticmethod
    def _tk_complete(run, call_id, status, result):
        try:
            run.complete(call_id, status, result)
        except tracekit_link.TracekitError:  # decided and not completed: the bundle shows it as a gap
            run.gaps = getattr(run, "gaps", 0) + 1

    def _resume(self, lab, job, restart=True):
        """Starts again a stage that was running when the daemon stopped (or, with `restart` False, one that ended
        early and is continued), from the lab as it was when the stage began. What the record holds for its run comes
        back at no cost, and nothing the person answered is asked again."""
        lab_id, job = lab["id"], {**job, "resumes": job.get("resumes", 0) + restart}
        self.db.update("labs", lab_id, resume=job, **job.get("before", {}))
        self.db.execute("UPDATE approvals SET status = 'expired', resolved = ? WHERE lab_id = ? AND status = 'pending'",
                        time.time(), lab_id)
        for a in self.db.all("SELECT id FROM agents WHERE lab_id = ?", lab_id):
            self._agent_state(a["id"], "idle")
        self._set_lab(lab_id, status="running")
        n = self.db.one("SELECT COUNT(*) AS n FROM record WHERE lab_id = ? AND run = ?", lab_id, lab["run"])["n"]
        if restart:
            self._log(lab_id, None, "system", title="Resumed after a restart",
                      text=f"The app restarted while this lab ran (restart {job['resumes']} of this run). It carries on "
                           f"where it stopped: {n} steps come back from the record at no cost, and nothing you already "
                           "answered is asked again.")
        else:
            self._log(lab_id, None, "system", title="Continued where it stopped",
                      text=f"{CONTINUED[job['stage']]} carries on where it ended: {n} steps come back from the record "
                           "at no cost, and nothing you already answered is asked again.")
        self._launch(lab_id, job["stage"])

    def _key(self, lab_id, run, *request):
        """A request's key in its run: what was asked, and how many times the same was asked before in the run."""
        base = hashlib.sha256(json.dumps(request, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:32]
        with self.count_lock:
            n = self.counts.get((lab_id, run, base), 0)
            self.counts[(lab_id, run, base)] = n + 1
        return f"{base}:{n}"

    @staticmethod
    def _run(lab):
        """The run of a resumable stage in progress, or None."""
        return lab.get("run") if lab.get("resume") else None

    def _run_week(self, lab_id):
        """One week of the startup, run for real by the whole team, after LLM-as-Environment's startup environment
        (management sets intent; the world decides the outcomes), with reality as the world:
        1. The Record reveals what really happened: what named customers and partners replied, the product's state;
        2. the departments propose intents in their lens, the Red Team attacks, the CEO commits a plan and decisions,
           and every role writes a lesson into the Playbook (RSI);
        3. each decision becomes real work by its role: offers and strategy are recorded, Go-To-Market writes the first
           message to each named customer, the engineers build toward the blockers the team named, and the founder
           says yes or no to anything outward, which the team reads every week after (RLHF)."""
        ceo = self._agent(lab_id, "ceo")
        record = self._agent(lab_id, "record") or self._agent(lab_id, "economist")
        try:
            lab, pick = self._lab(lab_id), self._pick(lab_id)
            ops = self._ops_start(lab, pick)
            week, titles = len(ops["weeks"]) + 1, {t["id"]: t["title"] for t in self._ideas(lab_id, pick)}
            ctx, entry = {"label": f"Week {week}", "week": week}, {"n": week}
            if ops["weeks"]:  # 1. the reveal: what last week's work brought back
                out = self._ask(lab_id, record, "ops_record", org.OPS_RECORD,
                                org.ops_record_prompt(self._ops_view(lab, ops, week, titles),
                                                      ops["weeks"][-1].get("decisions") or []), ctx)
                entry["showed"] = str(out.get("showed") or "")[:1500]
                self._keep_learned(lab_id, record, ops, entry, out.get("learned"))
                self._sim_learn(ops["playbook"], week, record["title"], out)
            view = self._ops_view(lab, ops, week, titles)
            team = self._team(lab_id, ceo)
            limits = {"limit": self._ops_limit(team), "pursuits": OPS_PURSUITS}
            lessons = org.sim_playbook_lines(ops["playbook"], lab["playbook"])
            memos, attacks, spoken = self._meet(  # 2. the meeting
                lab_id, team, ("ops_memo", "ops_attack"),
                lambda agent, members: (org.OPS_DEPARTMENT, org.ops_memo_prompt(agent, members, view, lessons, limits)),
                lambda memos: (org.OPS_RED_TEAM, org.ops_attack_prompt(view, lessons, memos)), ctx, evidence=ops)
            out = self._ask(lab_id, ceo, "ops_plan", org.OPS_CEO,
                            org.ops_plan_prompt(view, lessons, memos, attacks, team["board"], limits, lab["goal"],
                                                open_cruxes(ops.get("cruxes"))), ctx)
            for by, said in spoken + [(ceo["title"], out)]:
                self._sim_learn(ops["playbook"], week, by, said)
            ops["plan"] = self._ops_plan(out.get("plan"), ops["plan"])
            decisions, over = self._ops_decisions(out.get("decisions"), limits)
            entry.update(meeting={"memos": memos, "attacks": attacks, "why": str(out.get("why") or "")[:600],
                                  "applies": str(out.get("applies") or "")[:200],
                                  "stay_case": str(out.get("stay_case") or "").strip()[:400], "cruxes": cruxes_of(out),
                                  "claims": self._checked_claims(lab_id, ceo, out.get("claims"), ops)},
                         plan=ops["plan"], decisions=decisions, over_limit=over, done=[])
            ops["cruxes"] = carry_cruxes(ops.get("cruxes"), entry["meeting"]["cruxes"], f"Week {week}")
            ops["weeks"].append(entry)
            entry["done"] += self._ops_apply(lab_id, ceo, ops, decisions, week)  # 3. the work
            self.db.update("labs", lab_id, ops=ops)
            entry["done"] += self._ops_outreach(lab_id, ceo, ops, view, week)
            self.db.update("labs", lab_id, ops=ops)
            entry["done"] += self._ops_build(lab_id, ops, view)
            self.db.update("labs", lab_id, ops=ops)
            results = [c["result"] for c in entry["meeting"]["claims"]]
            self._log(lab_id, ceo["id"], "output", None, title=f"Week {week} of running it for real",
                      text=f"{entry['meeting']['why']}\nDone: " + ("; ".join(entry["done"]) or "nothing outward this week")
                           + (f"\nThe plan's claims: {results.count(proof.PROVEN)} proven, {results.count(proof.UNPROVEN)} "
                              f"unproven, {results.count(proof.FAILED)} failed." if results else
                              "\nThe plan made no claims code could check."))
            self._set_lab(lab_id, status="review")
        except Stopped:
            self.ended[lab_id] = True
            self._set_lab(lab_id, status="stopped")
        except Exception as e:  # the lab stays reviewable; the failure is on its timeline
            self.ended[lab_id] = True
            self._log(lab_id, None, "error", title="The week stopped", text=f"{type(e).__name__}: {e}")
            self._set_lab(lab_id, status="review")

    def _keep_learned(self, lab_id, record, ops, entry, learned):
        """What The Record says a customer taught us is kept only when that customer's reply is on record, pasted in by
        the founder: otherwise it is The Record's word, not the customer's (a reply claim, docs/architecture/record.md
        part 3). What is not kept stays in the week's entry with the reason, and on the timeline."""
        not_kept = []
        for pid, said in (learned.items() if isinstance(learned, dict) else []):
            if not (isinstance(said, str) and said.strip()):
                continue
            result, why = proof.check(self.db, lab_id, {"type": "reply", "args": {"pursuit": str(pid)}}, ops=ops)
            if result == proof.PROVEN:
                next(p for p in ops["pursuits"] if p["id"] == pid)["learned"] = said.strip()[:400]
            else:
                not_kept.append({"pursuit": str(pid)[:60], "said": said.strip()[:400], "why": why, "result": result})
        if not_kept:
            entry["not_kept"] = not_kept
            self._log(lab_id, record["id"], "system", None, title="Not kept: no reply on record",
                      text="The Record said what these customers taught us, but it is not kept as learned: "
                           + "; ".join(f"{x['pursuit']}: {x['why']}" for x in not_kept) + ".")

    def _ops_start(self, lab, pick):
        """The running company: kept across weeks for one pick; the first week starts from the board's plan and the
        simulation's opening and Playbook (its lessons marked as simulated)."""
        ops = lab.get("ops") or {}
        if ops.get("pick") == pick["id"]:
            return ops
        last = self.db.one("SELECT decision FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k DESC",
                           lab["id"])
        decision = (last or {}).get("decision") or {}
        sim_result = lab.get("sim") or {}
        opening = (sim_result.get("openings") or {}).get(pick["id"]) or sim_result.get("setup") or {}
        offers = [{"id": "O1", "product": pick["title"][:300], "customer": str(decision.get("first_customer") or "")[:300],
                   "price": float(opening["price"]), "price_basis": "recurring", "motion": opening.get("motion", "sold")}
                  ] if opening.get("price") else []
        playbook = [{**x, "by": f"{x['by']}, simulated"} for x in ((sim_result.get("agent") or {}).get("playbook") or [])]
        return {"pick": pick["id"], "offers": offers, "pursuits": [], "feedback": [], "weeks": [], "playbook": playbook,
                "strategy": {"business": str(decision.get("plain") or pick.get("summary") or "")[:600],
                             "product": str(decision.get("wedge") or "")[:600]},
                "plan": {"focus": {"build": 0.5, "sell": 0.5, "raise": 0.0, "recruit": 0.0}, "build_focus": [],
                         "budget": {"marketing": 0.0, "product": 0.0}}, "consent": {}}

    def _ops_view(self, lab, ops, week, titles):
        """What every role reads each week: the strategy, the offers, the product, named customers and what they said,
        the numbers, and what the founder said yes and no to."""
        build = self._lab(lab["id"]).get("build") or {}
        product = ("not built yet" if build.get("status") != "done" else
                   f"built ({len(build.get('files') or [])} files); its tests "
                   f"{'pass' if (build.get('tests') or {}).get('passed') else 'do not pass'}"
                   + (f". The engineers' last report: {build['report'][-600:]}" if build.get("report") else ""))
        statuses = {}
        for p in ops["pursuits"]:
            statuses[p["status"]] = statuses.get(p["status"], 0) + 1
        numbers = {"named_pursuits": statuses, "founder_answers": ops["feedback"][-6:]}
        return {"week": week, "strategy": ops["strategy"], "offers": ops["offers"], "product": product,
                "pursuits": ops["pursuits"][-30:], "numbers": numbers, "ideas": titles,
                "last_decisions": ops["weeks"][-1].get("decisions") if ops["weeks"] else [],
                "last_over_limit": ops["weeks"][-1].get("over_limit") if ops["weeks"] else []}

    def _ops_plan(self, raw, previous):
        """The CEO's standing plan, every field bounded; a missing field keeps its value."""
        plan, raw = json.loads(json.dumps(previous)), raw if isinstance(raw, dict) else {}
        if isinstance(raw.get("focus"), dict):
            shares = {k: self._sim_number(raw["focus"].get(k), 0, 1) for k in ("build", "sell", "raise", "recruit")}
            total = sum(shares.values())
            plan["focus"] = {k: round(v / total, 3) if total > 1 else v for k, v in shares.items()}
        if isinstance(raw.get("build_focus"), list):
            plan["build_focus"] = [{"target": str(x["target"]).strip()[:200], "share": self._sim_number(x.get("share"), 0, 1)}
                                   for x in raw["build_focus"][:5] if isinstance(x, dict) and str(x.get("target") or "").strip()]
        if isinstance(raw.get("budget"), dict):
            plan["budget"] = {k: self._sim_number(raw["budget"].get(k, plan["budget"].get(k, 0)), 0, 1_000_000)
                              for k in ("marketing", "product")}
        return plan

    @staticmethod
    def _ops_limit(team):
        """Decisions a week: the paper's 8 a month plus 4 for each executive on the board, over the weeks of a month."""
        return max(1, round((OPS_MONTHLY_DECISIONS + OPS_PER_EXECUTIVE * len(team["board"])) / WEEKS_A_MONTH))

    @staticmethod
    def _ops_decisions(raw, limits):
        """The week's decisions, known names only, within the team's bandwidth: limits["limit"] decisions and
        limits["pursuits"] named pursuits. Returns the decisions taken and the names of those past the limit, which
        the team is told about rather than having them vanish."""
        out, over, used = [], [], {"pursue": 0, "other": 0}
        for d in raw if isinstance(raw, list) else []:
            if not isinstance(d, dict) or d.get("name") not in OPS_NAMES or not isinstance(d.get("args") or {}, dict):
                continue
            kind = "pursue" if d["name"] == "pursue_customer" else "other"
            if used[kind] >= (limits["pursuits"] if kind == "pursue" else limits["limit"]):
                over.append(d["name"])
                continue
            used[kind] += 1
            out.append({"name": d["name"], "args": {str(k)[:40]: v if isinstance(v, (int, float, bool)) else str(v)[:600]
                                                    for k, v in (d.get("args") or {}).items()}})
        return out, over

    def _ops_apply(self, lab_id, ceo, ops, decisions, week):
        """Each decision recorded or handed to the founder: strategy and offers are the team's to set; a named pursuit
        waits for its message; raising, hiring and stopping are the founder's call, asked plainly, and every answer is
        kept for the team to read."""
        done = []
        for d in decisions:
            a = d["args"]
            if d["name"] == "set_strategy":
                ops["strategy"] = {k: str(a.get(k) or ops["strategy"].get(k) or "")[:600] for k in ("business", "product")}
                done.append("strategy revised")
            elif d["name"] == "set_offer":
                same = lambda o: (str(o.get("product") or "").strip().lower(), str(o.get("customer") or "").strip().lower()) \
                    == (str(a.get("product") or "").strip().lower(), str(a.get("customer") or "").strip().lower())
                offer = next((o for o in ops["offers"] if o["id"] == a.get("offer_id")), None) or next(
                    (o for o in ops["offers"] if not a.get("offer_id") and same(o)), None)  # one product to one group
                if offer is None:
                    offer = {"id": f"O{len(ops['offers']) + 1}", "price_basis": "recurring", "motion": "sold"}
                    ops["offers"].append(offer)
                for k in ("product", "customer"):
                    if str(a.get(k) or "").strip():
                        offer[k] = str(a[k]).strip()[:300]
                if a.get("price") is not None:
                    offer["price"] = self._sim_number(a["price"], 0, 1_000_000)
                for k, allowed in (("price_basis", ("recurring", "one_time")), ("motion", ("sold", "self_serve"))):
                    if a.get(k) in allowed:
                        offer[k] = a[k]
                if isinstance(a.get("retired"), bool):
                    offer["retired"] = a["retired"]
                done.append(f"offer {offer['id']} set")
            elif d["name"] == "pursue_customer":
                if a.get("kind") in OPS_KINDS and str(a.get("who") or "").strip():
                    ops["pursuits"].append({"id": f"P{len(ops['pursuits']) + 1}", "week": week, "kind": a["kind"],
                                            "who": str(a["who"]).strip()[:200], "why_them": str(a.get("why_them") or "")[:300],
                                            "offer_id": a.get("offer_id"), "terms": str(a.get("terms") or "")[:300],
                                            "status": "planned"})
            else:  # the founder's call
                question, options = {
                    "start_raise": (f"The CEO proposes raising ${self._sim_number(a.get('amount'), 0, 1e9):,.0f}. "
                                    f"Why: {a.get('case') or '(no case given)'}. Will you take it on?",
                                    ["Yes, I'll start it", "Not now"]),
                    "hire": (f"The CEO proposes hiring a {a.get('role') or 'key person'}: {a.get('why') or ''}. Go ahead?",
                             ["Yes, I'll start the search", "Not now"]),
                    "shut_down": (f"The CEO proposes stopping the startup: {a.get('why') or ''}. Stop running it?",
                                  ["Stop it", "Keep going"])}[d["name"]]
                answer = self._approval(lab_id, ceo["id"], f"ops_{d['name']}", question, options)
                ops["feedback"].append({"week": week, "about": d["name"], "answer": answer})
                if d["name"] == "shut_down" and answer == "Stop it":
                    ops["stopped"] = True
                done.append(f"{d['name'].replace('_', ' ')}: the founder said \"{answer}\"")
        return done

    def _ops_outreach(self, lab_id, ceo, ops, view, week):
        """Go-To-Market writes the first message to each named customer or partner; the founder reads every one and
        approves or declines them, and sends approved ones from their own account."""
        planned = [p for p in ops["pursuits"] if p["status"] == "planned"]
        if not planned:
            return []
        gtm = self._agent(lab_id, "gtm") or ceo
        out = self._ask(lab_id, gtm, "ops_outreach", org.OPS_GTM, org.ops_outreach_prompt(view, planned, "the founder"),
                        {"label": f"Week {week}", "pursuits": [p["id"] for p in planned]})
        written = {m.get("pursuit"): m for m in out.get("messages") or [] if isinstance(m, dict)}
        for p in planned:
            m = written.get(p["id"]) or {}
            if str(m.get("body") or "").strip():
                p.update(to=str(m.get("to") or "")[:300], subject=str(m.get("subject") or "")[:200],
                         body=str(m["body"]).strip()[:3000], status="drafted")
        drafted = [p for p in planned if p["status"] == "drafted"]
        if not drafted:
            return ["no first messages written"]
        listing = "\n\n".join(f"{p['id']} to {p['who']} ({p['to'] or 'contact not given'})\nSubject: {p['subject']}\n"
                              f"{p['body']}" for p in drafted)
        answer = self._approval(lab_id, gtm["id"], "ops_outreach",
                                f"Go-To-Market wrote {len(drafted)} first messages to named customers and partners. "
                                f"Send them from your own email? Each says they can say no.\n\n{listing}",
                                ["Approve, I'll send them", "Not these"])
        approved = answer.startswith("Approve")
        for p in drafted:
            p["status"] = "approved" if approved else "declined"
        ops["feedback"].append({"week": week, "about": f"{len(drafted)} first messages", "answer": answer})
        return [f"{len(drafted)} first messages {'approved for you to send' if approved else 'declined by you'}"]

    def _ops_build(self, lab_id, ops, view):
        """The engineers work toward the team's build focus, in the lab's code folder, after the founder's yes once."""
        targets = ops["plan"].get("build_focus") or []
        if not targets:
            return []
        lab, vp = self._lab(lab_id), self._agent(lab_id, "vp_eng")
        provider = self._provider(vp.get("model") or lab["model"])
        if not callable(getattr(provider, "work", None)):
            return ["no build: this model can't work with tools"]
        if not ops["consent"].get("build") and lab["provider"] != "mock":
            answer = self._approval(lab_id, vp["id"], "run_code",
                                    "Let the engineers work on the product each week toward the team's targets? They "
                                    "write files in this lab's code folder and run commands on this machine as you, up "
                                    f"to ${BUILD_BUDGET:.0f} a session. They never deploy, send anything or spend money.",
                                    ["Yes, every week", "Not now"])
            ops["feedback"].append({"week": view["week"], "about": "engineers working each week", "answer": answer})
            if answer != "Yes, every week":
                return ["no build: the founder said not now"]
            ops["consent"]["build"] = True
        code = self._workspace(lab_id) / "code"
        code.mkdir(parents=True, exist_ok=True)
        try:
            report, tests = self._engineer(lab_id, vp, provider, org.ops_build_task(view, targets), code,
                                           {"pick_title": view["strategy"].get("product") or ""})
        except ProviderError as e:
            return [f"the engineers' session stopped: {str(e)[:200]}"]
        build = lab.get("build") or {}
        self._set_lab(lab_id, build={**build, "status": "done", "files": self._listing(code), "tests": tests,
                                     "session": True, "run": self._manifest(code), "report": report[-4000:],
                                     "by": vp["title"]})
        return [f"engineers worked toward {len(targets)} targets; tests {'pass' if tests['passed'] else 'fail'}"]

    def pursuit_update(self, lab_id, pursuit_id, sent=None, reply=None):
        """The founder says a message went out, or pastes what a customer or partner replied; it is next week's
        evidence."""
        lab = self._lab(lab_id)
        if lab["status"] in ("running", "needs_input"):
            raise ValueError("wait until this week's run finishes")
        ops = lab.get("ops") or {}
        pursuit = next((p for p in ops.get("pursuits") or [] if p["id"] == pursuit_id), None)
        if pursuit is None:
            raise KeyError(pursuit_id)
        if sent and pursuit["status"] == "approved":
            pursuit["status"] = "sent"
        if isinstance(reply, str) and reply.strip():
            pursuit.update(reply=reply.strip()[:4000], status="replied")
        self.db.update("labs", lab_id, ops=ops)
        self.bus.publish("lab", lab_id=lab_id)

    def _founder_lessons(self, limit=5):
        """What the founder said earlier labs missed, as Playbook lines a new lab starts with. Which pick the founder
        believed is left out: on 12-04, with "Believed it: yes" on a pharmacy pick in the Playbook, three labs in a
        row shortlisted and picked the pharmacy idea again. Lessons carry forward; the founder's taste does not."""
        lines = []
        for lab in self.db.all("SELECT review FROM labs WHERE review IS NOT NULL ORDER BY updated DESC LIMIT ?", limit):
            r = lab["review"]
            if r.get("missed"):
                lines.append(f"- [Founder] An earlier lab missed: {r['missed']}")
            if r.get("note"):
                lines.append(f"- [Founder] Note: {r['note']}")
        return "".join(line + "\n" for line in lines)

    def stop(self, lab_id):
        lab = self._lab(lab_id)
        if lab["status"] in ("running", "needs_input"):
            self._set_lab(lab_id, status="stopping")
            for ap in self.db.all("SELECT id FROM approvals WHERE lab_id = ? AND status = 'pending'", lab_id):
                if ap["id"] in self.gates:
                    self.gates[ap["id"]].set()

    # ---------- the loop ----------
    def _run_lab(self, lab_id):
        try:
            for a in self.db.all("SELECT id FROM agents WHERE lab_id = ?", lab_id):
                self._agent_state(a["id"], "idle")
            lab = self._lab(lab_id)
            self._log(lab_id, None, "system", title="Lab started",
                      text=f"{lab['cycles_total']} cycles, {lab['provider']} provider, {lab['independence'].replace('_', ' ')}.")
            if lab["target"] == "question":
                self._run_question(lab_id)
            else:
                self._contract(lab_id)
                for cyc in self.db.all("SELECT * FROM cycles WHERE lab_id = ? ORDER BY k", lab_id):
                    self._check(lab_id)
                    if cyc["status"] != "done":  # a cycle finished before a restart is kept as it was
                        self._run_cycle(lab_id, cyc)
                if self._lab(lab_id)["target"] == "mvp":
                    self._build(lab_id)
                self._final_report(lab_id)
            self._log(lab_id, None, "system", title="Lab finished", text="Every step ran. Ready to review.")
            self._set_lab(lab_id, status="review")
        except Stopped:
            self.ended[lab_id] = True
            self._log(lab_id, None, "system", title="Lab stopped", text="Stopped by the founder.")
            self._set_lab(lab_id, status="stopped")
        except Exception as e:  # the lab fails visibly; the daemon keeps running
            self.ended[lab_id] = True
            self._log(lab_id, None, "error", title="Lab failed", text=f"{type(e).__name__}: {e}")
            self._set_lab(lab_id, status="failed")
        finally:
            for a in self.db.all("SELECT id FROM agents WHERE lab_id = ? AND state != 'closed'", lab_id):
                self._agent_state(a["id"], "closed")

    def _run_cycle(self, lab_id, cyc):
        lab = self._lab(lab_id)
        cycle = {**org.cycles_for(lab["world"], lab["cycles_total"])[cyc["k"] - 1], "id": cyc["id"],
                 "fixed_briefing": cyc.get("fixed_briefing")}
        k = cycle["k"]
        self._set_lab(lab_id, cycle=k)
        if cyc["briefing"]:  # written before a restart
            self._step(cyc["id"], cyc["step"], status="running")
            cycle["briefing"] = cyc["briefing"]
        else:
            self._step(cyc["id"], "briefing", status="running")
            cycle["briefing"] = self._briefing(lab_id, cycle)
        if k == 1:
            self._step(cyc["id"], "baseline")
            self._baseline(lab_id, cycle)

        self._step(cyc["id"], "memos")
        proposals = self._memos(lab_id, cycle)

        self._step(cyc["id"], "testing")
        tasks = self._frontier(lab_id, cycle, proposals)
        self._confirm_top(lab_id, cycle)
        tasks = [self.db.one("SELECT * FROM tasks WHERE id = ?", t["id"]) for t in tasks]
        tasks = [{**t, "rests_on": self.load_bearing(t)} for t in tasks]  # the Red Team and the board see it
        if lab["target"] == "research":
            self._step(cyc["id"], "done", status="done")
            return

        self._step(cyc["id"], "red_team")
        lab = self._lab(lab_id)
        critique = self._call(lab_id, "red_team", "red_team", org.red_team_prompt(lab, cycle, tasks),
                              {"label": cycle["label"], "tasks": tasks})
        attacks = dicts(critique.get("attacks"))
        critique["attacks"] = attacks
        self._log(lab_id, self._agent(lab_id, "red_team")["id"], "output", k, title="Red Team critique",
                  text="\n".join(f"- {a.get('task_id')}: {a.get('risk')} Kill if: {a.get('kill_criteria')}" for a in attacks),
                  data=critique)
        self.db.update("cycles", cyc["id"], critique=critique)

        self._step(cyc["id"], "board")
        decision = self._board(lab_id, cycle, tasks, critique)
        self._write(lab_id, f"reports/decision-cycle-{k}.md", decision_md(cycle, decision, critique))

        self._step(cyc["id"], "judge")
        self._judge(lab_id, cycle, decision)
        self._step(cyc["id"], "done", status="done")

    def _briefing(self, lab_id, cycle):
        lab = self._lab(lab_id)
        record = self._agent(lab_id, "record")
        # quotes from a briefing cut off by a restart: the briefing is written again from the start
        self.db.execute("DELETE FROM claims WHERE lab_id = ? AND cycle = ? AND task_id IS NULL", lab_id, cycle["k"])
        sources = []
        if lab["world"] == "founder":
            web = self._web(lab, cycle)
            # through _tool, as an idea agent's are: decided and signed by the stage's Tracekit run, with what came
            # back (12-06: these went straight to the web, so Tracekit neither signed them nor saw the pages)
            for query in (lab["goal"], f"{lab['goal']} market size", f"{lab['goal']} competitors"):
                try:
                    hits = self._tool(lab_id, cycle, None, record["id"], web, "search", {"query": query})
                except Stopped:
                    raise
                except Exception as e:  # a failed search is recorded, not fatal
                    self._log(lab_id, record["id"], "error", cycle["k"], title="Search failed", text=str(e))
                    continue
                for hit in hits:
                    if hit["url"] not in {s["url"] for s in sources}:
                        try:
                            got = self._tool(lab_id, cycle, None, record["id"], web, "fetch", {"url": hit["url"]})
                            sources.append(self.source(lab_id, got["source_id"]))
                        except Exception as e:
                            self._log(lab_id, record["id"], "error", cycle["k"], title="Fetch failed", text=f"{hit['url']}: {e}")
                            continue
                        break
        if cycle.get("fixed_briefing"):  # given when the lab was created: The Record doesn't choose this era's facts
            out = {"briefing": cycle["fixed_briefing"]}
        else:
            out = self._call(lab_id, "record", "briefing", org.briefing_prompt(lab, cycle, sources),
                             {"label": cycle["label"], "sources": sources})
        text = str(out.get("briefing") or "")
        kept, dropped = 0, []
        for q in dicts(out.get("quotes")):
            try:
                self._cite(lab_id, cycle["k"], None, record["id"], q.get("source_id"), q.get("quote"))
                kept += 1
            except ValueError as e:
                dropped.append(str(e))
        self._log(lab_id, record["id"], "output", cycle["k"], title="World briefing", text=text,
                  file=f"research/briefing-cycle-{cycle['k']}.md",
                  data={"quotes_verified": kept, "quotes_rejected": len(dropped), "sources": [s["id"] for s in sources],
                        "fixed": bool(cycle.get("fixed_briefing"))})
        self.db.update("cycles", cycle["id"], briefing=text)
        self._write(lab_id, f"research/briefing-cycle-{cycle['k']}.md", f"# World briefing, {cycle['label']}\n\n{text}\n")
        if lab["world"] == "history" or lab["provider"] == "mock":
            self._save_source(lab_id, f"briefing://{cycle['label']}", f"World briefing, {cycle['label']}", text)
        return text

    def _memos(self, lab_id, cycle):
        lab = self._lab(lab_id)
        notes = self._notes(lab_id)
        members = [a for a in self.db.all("SELECT * FROM agents WHERE lab_id = ? ORDER BY rowid", lab_id)
                   if a["department"] in org.DEPARTMENTS]

        def one(agent, taken):
            retry = None
            for _ in range(2):  # a proposal in a market already taken is asked for once more, naming that market
                out = self._ask(lab_id, agent, "memo", self._system(agent),
                                org.memo_prompt(lab, cycle, agent, notes, taken, retry), {"label": cycle["label"]})
                p = out.get("proposal") if isinstance(out.get("proposal"), dict) else {}
                market = str(p.get("market") or "").strip()[:60]
                if not market or not any(same_market(market, t.get("market")) for t in taken) or retry:
                    break
                retry = market
            self._log(lab_id, agent["id"], "output", cycle["k"], title=f"{agent['department']} memo",
                      text=str(out.get("view") or ""),
                      data={"playbook": out.get("playbook"),
                            "brainstorm": [str(b)[:200] for b in out.get("brainstorm") or [] if isinstance(b, str)][:3]})
            if not p.get("title"):
                return None
            mine = self.db.one("SELECT id FROM tasks WHERE lab_id = ? AND cycle = ? AND kind = 'proposal' AND proposer = ?",
                               lab_id, cycle["k"], agent["name"])  # proposed before a restart
            tid = mine["id"] if mine else self._new_task(lab_id, cycle["k"], agent["name"], p, "proposal")
            return {"task_id": tid, "title": p["title"], "objective": p.get("objective") or "", "proposer": agent["name"],
                    "market": market}

        # one at a time, each seeing every bet already proposed: departments writing at once proposed the same bet
        # (11 of 11 on 12-04; in waves of 4, each wave 4 of 4). A memo takes ~12 s, so this costs ~2 minutes, no money
        proposals = []
        for agent in members:
            p = one(agent, proposals)
            if p:
                proposals.append(p)
        markets = [p["market"] for p in proposals if p["market"]]
        distinct = [m for i, m in enumerate(markets) if not any(same_market(m, n) for n in markets[:i])]
        self._log(lab_id, None, "system", cycle["k"], title="Markets proposed",
                  text=f"{len(proposals)} proposals in {len(distinct)} different markets: {'; '.join(distinct) or 'none named'}.")
        return proposals

    def _baseline(self, lab_id, cycle):
        """The one-prompt founder idea, tested first so every later bet has a score to beat."""
        lab = self._lab(lab_id)
        before = self.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'baseline'", lab_id)
        if before and before["status"] in FINAL:  # tested before a restart
            return
        if before:  # cut off by a restart: tested again, with the evidence it had verified
            tid = before["id"]
        else:
            out = self._call(lab_id, "ceo", "baseline", org.baseline_prompt(lab), {"label": cycle["label"]})
            tid = self._new_task(lab_id, cycle["k"], "Baseline (CEO, one prompt)", out, "baseline", label=True)
        self._idea_agent(lab_id, cycle, tid)
        task = self._score(lab_id, tid)
        self._log(lab_id, self._agent(lab_id, "ceo")["id"], "output", cycle["k"], title="Ran the baseline",
                  text=f"{task['label']} {task['title']}: score {fmt(task['score'])}. Every bet now has this to beat.")

    def _frontier(self, lab_id, cycle, proposals):
        """Keep up to FRONTIER bets running; as any one finishes, score it, check a big jump, and top up."""
        lab = self._lab(lab_id)
        ceo = self._agent(lab_id, "ceo")
        chosen = []
        if proposals:
            out = self._call(lab_id, "ceo", "shortlist", org.shortlist_prompt(lab, cycle, proposals, self._notes(lab_id)),
                             {"label": cycle["label"], "proposals": proposals})
            ids = [p["task_id"] for p in proposals]
            bets = out.get("bets") if isinstance(out.get("bets"), list) else []
            chosen = [t for t in dict.fromkeys(str(b) for b in bets) if t in ids][:FRONTIER] or ids[:3]
            self._log(lab_id, ceo["id"], "output", cycle["k"], title="Shortlist", text=str(out.get("why") or ""),
                      data={"bets": chosen})
            for tid in ids:
                if tid in chosen:
                    self._assign_label(tid)
                else:
                    self._finish_task(tid, "cancelled", "Not shortlisted")
        # after a restart, refinements and leaps made before it are queued again rather than made anew
        earlier = [t["id"] for t in self.db.all("SELECT id FROM tasks WHERE lab_id = ? AND cycle = ? AND kind IN "
                                                "('refinement', 'leap') ORDER BY created", lab_id, cycle["k"])]
        queue, running, tested, topups, cycle_ids = list(chosen) + earlier, {}, 0, len(earlier), list(chosen) + earlier
        allowed = {}  # task id -> what its research may spend
        best = self._best(lab_id)
        goal_logged = budget_stopped = False
        with ThreadPoolExecutor(max_workers=FRONTIER) as pool:
            while queue or running:
                while queue and len(running) < FRONTIER:
                    before = self.db.one("SELECT status, score FROM tasks WHERE id = ?", queue[0])
                    if before["status"] in FINAL:  # finished before a restart: counted, not run again
                        tid = queue.pop(0)
                        if before["status"] != "cancelled":
                            tested += 1
                            if before["score"] is None:  # cut off between finishing and being scored
                                score = self._score(lab_id, tid)["score"]
                                best = max(best or 0, score) if score is not None else best
                        continue
                    held = {t: allowed[t] for t in running.values()}
                    allowance = self._bet_allowance(lab_id, cycle["k"], held, min(len(queue), FRONTIER - len(running)))
                    if allowance is None:
                        budget_stopped = True
                        for tid in queue:
                            self._finish_task(tid, "cancelled", "Not started: the rest of the budget is kept for the "
                                                                "board, the build and the report")
                        queue = []
                        self._log(lab_id, ceo["id"], "output", cycle["k"], title="Budget reserve",
                                  text=f"No more bets this cycle: testing may use {FRONTIER_SHARE:.0%} of the cap, and the "
                                       "rest is kept for the board, the build and the report.")
                        break
                    tid = queue.pop(0)
                    allowed[tid] = allowance
                    self.db.update("tasks", tid, status="ready")
                    running[pool.submit(self._idea_agent, lab_id, cycle, tid, allowance)] = tid
                # with nothing running (every queued bet finished before a restart) the top-up below still decides
                done = wait(running, return_when=FIRST_COMPLETED)[0] if running else ()
                for fut in done:
                    tid = running.pop(fut)
                    fut.result()  # a stop raised inside the agent ends the frontier here
                    task = self._score(lab_id, tid)
                    tested += 1
                    self._log(lab_id, ceo["id"], "output", cycle["k"], title="A bet finished",
                              text=f"{task['label']} {task['title']}: {task['status']}, score {fmt(task['score'])}.")
                    score = task["score"]
                    if score is not None and best and score > best * JUMP:
                        score = self._verify(lab_id, cycle, tid, best)
                    if score is not None:
                        best = max(best or 0, score)
                base = (self.db.one("SELECT score FROM tasks WHERE lab_id = ? AND kind = 'baseline'", lab_id) or {}).get("score") or 0.0
                if best is not None and best >= SUCCESS and best >= base + GOAL_MARGIN:
                    for tid in queue:
                        self._finish_task(tid, "cancelled", "The goal was reached first")
                    queue = []
                    if not goal_logged:
                        goal_logged = True
                        self._log(lab_id, ceo["id"], "output", cycle["k"], title="Goal reached",
                                  text=f"The best bet scores {fmt(best)}: at or above the {SUCCESS:g} bar and "
                                       f"{fmt(round(best - base, 1))} above the baseline. No more top-ups this cycle.")
                elif (not queue and not budget_stopped and tested + len(running) < MAX_BETS
                      and self._bet_allowance(lab_id, cycle["k"], {t: allowed[t] for t in running.values()}, 1)):
                    self._check(lab_id)
                    tid = self._topup(lab_id, cycle, "leap" if topups % 5 == 2 else "refinement")
                    topups += 1
                    queue.append(tid)
                    cycle_ids.append(tid)
        if not cycle_ids:
            return []
        marks = ",".join("?" * len(cycle_ids))
        return self.db.all(f"SELECT * FROM tasks WHERE id IN ({marks}) ORDER BY created", *cycle_ids)

    def _bet_allowance(self, lab_id, k, running, slots):
        """What the next bet's research may spend, or None when less than BET_COST_FLOOR of the testing share is left.
        Each running bet holds back what its own allowance still permits; what is left is split evenly over the `slots`
        bets about to start, up to _bet_limit. The rest of the cap is kept for the board, the build and the report.
        On 12-04 the rule reserved 1.25 times the dearest finished bet for every new one: one $1.92 baseline left no
        room, and all five bets were cancelled with $2.25 of the $5 unspent."""
        lab = self._lab(lab_id)
        if lab["provider"] == "mock":
            return float("inf")
        n = lab["cycles_total"]
        limit = lab["spend_cap"] * (FRONTIER_SHARE * k / n + (1 - FRONTIER_SHARE) * (k - 1) / n)
        held = 0.0
        for tid, allowance in running.items():
            agent = self.db.one("SELECT a.spent FROM tasks t JOIN agents a ON a.id = t.agent_id WHERE t.id = ?", tid)
            held += max(0.0, allowance - (agent["spent"] if agent else 0.0))
        allowance = min(self._bet_limit(lab), (limit - lab["spent"] - held) / max(1, slots))
        return allowance if allowance >= BET_COST_FLOOR else None

    def _worst_bet_cost(self, lab_id):
        """The most a finished bet has cost in this lab, plus a quarter for safety; a floor before there is data."""
        rows = self.db.all("SELECT a.spent FROM agents a JOIN tasks t ON t.agent_id = a.id WHERE a.lab_id = ? AND "
                           "a.role = 'idea' AND t.status IN ('completed', 'failed')", lab_id)
        return max(BET_COST_FLOOR, 1.25 * max((r["spent"] for r in rows), default=0.0))

    def _topup(self, lab_id, cycle, kind, parent_id=None, tried=()):
        lab = self._lab(lab_id)
        board = self._leaderboard(lab_id)
        parent = (self.db.one("SELECT * FROM tasks WHERE id = ?", parent_id) if parent_id else
                  next((t for t in board if t["score"] is not None and t["status"] == "completed"), None))
        if parent is None:
            kind = "leap"
        parent_ctx = parent and {"label": parent["label"], "title": parent["title"], "params": self._best_params(parent)}
        out = self._call(lab_id, "ceo", "topup", org.topup_prompt(lab, cycle, kind, parent, board, tried),
                         {"label": cycle["label"], "kind": kind, "parent": parent_ctx, "task_id": f"topup{len(board)}"})
        baseline = self.db.one("SELECT id FROM tasks WHERE lab_id = ? AND kind = 'baseline'", lab_id)
        who = f"CEO (refinement of {parent['label']})" if kind == "refinement" else "CEO (creative leap)"
        tid = self._new_task(lab_id, cycle["k"], who, out, kind, label=True,
                             parent=parent["id"] if kind == "refinement" else baseline and baseline["id"])
        task = self.db.one("SELECT * FROM tasks WHERE id = ?", tid)
        self._log(lab_id, self._agent(lab_id, "ceo")["id"], "output", cycle["k"],
                  title="Refined the best bet" if kind == "refinement" else "Creative leap",
                  text=f"{task['label']} {task['title']}")
        return tid

    def _verify(self, lab_id, cycle, task_id, best):
        """The Red Team re-checks a big jump in code: a fresh market trial, or every quote re-read from its source."""
        lab = self._lab(lab_id)
        task = self.db.one("SELECT * FROM tasks WHERE id = ?", task_id)
        before = task["score"]
        if lab["world"] == "sim":
            params = self._best_params(task)
            again = self._market(lab_id).score(params, trial=1)[0]
            holds = abs(again - before) <= 0.15 * before
            after = before if holds else again
            note = f"re-ran its pilot with fresh market noise: {fmt(again)} against {fmt(before)}"
        else:
            quotes = self.db.all("SELECT * FROM claims WHERE task_id = ? AND type = 'quote'", task_id)
            figures = self.db.all("SELECT * FROM claims WHERE task_id = ? AND type IN ('data', 'computed')", task_id)
            stale = 0
            for c in quotes + figures:
                if self._still_holds(c) is False:   # None: a script that couldn't be run again here, not stale
                    stale += 1
                    self.db.update("claims", c["id"], status="stale")
            after = self._score(lab_id, task_id)["score"]
            holds = stale == 0
            note = (f"re-read {len(quotes)} quotes against their saved sources: {len(quotes) - stale} still match"
                    if not figures else
                    f"re-read {len(quotes)} quotes and recomputed {len(figures)} numbers from their saved data: "
                    f"{len(quotes) + len(figures) - stale} of {len(quotes) + len(figures)} still hold")
        self.db.update("tasks", task_id, score=after,
                       check_note=f"{'Holds' if holds else 'Did not hold'}: {note}.")
        self._log(lab_id, self._agent(lab_id, "red_team")["id"], "output", cycle["k"], title="Red Team check",
                  text=f"{task['label']} jumped from {fmt(best)} to {fmt(before)}, so it was checked again: {note}. "
                       + ("It holds." if holds else f"It did not hold; {fmt(after)} stands."))
        self.bus.publish("task", lab_id=lab_id, task_id=task_id)
        return after

    def _still_holds(self, claim):
        """A quote is still found once, word for word, in its saved source; a data claim still computes from its saved
        bytes."""
        if claim["type"] == "data":
            return self._data_holds(claim)
        if claim["type"] == "computed":
            return self._computed_holds(claim)
        if claim["type"] == "derived":
            b = claim["basis"][0]
            inputs = [self.db.one("SELECT * FROM claims WHERE id = ?", i) for i in b.get("claim_ids") or []]
            return (len(inputs) == 2 and all(c and c["status"] == "verified" for c in inputs)
                    and data.same(COMBINE[b["op"]][0](inputs[0]["value"], inputs[1]["value"]), claim["value"]))
        src = self.db.one("SELECT path FROM sources WHERE id = ?", claim["basis"][0].get("source_id"))
        text = norm(pathlib.Path(src["path"]).read_text(encoding="utf-8", errors="replace")) if src else ""
        return text.count(claim["content"]) == 1

    def _recheck(self, claims):
        """Every quote and data claim checked again in code right before a judge reads it; one that no longer holds is
        marked stale and left out. Until 12-04 a quote was checked again only after a big score jump."""
        stale = set()
        for kinds in (("quote", "data", "computed"), ("derived",)):  # combined numbers after their inputs
            for c in claims:
                if c["type"] in kinds and self._still_holds(c) is False:   # None: couldn't be run again here
                    self.db.update("claims", c["id"], status="stale")
                    stale.add(c["id"])
        return [c for c in claims if c["id"] not in stale]

    def _data_holds(self, claim):
        """A data claim holds when its saved bytes still have their sha256 and computing again gives the same number."""
        b = claim["basis"][0]
        src = self.db.one("SELECT path FROM sources WHERE id = ?", b.get("source_id"))
        try:
            raw = pathlib.Path(src["path"]).read_bytes()
            return (data.sha256(raw) == b.get("sha256")
                    and data.same(data.compute(raw, b.get("path"), b.get("filter"), b.get("measure"), b.get("field"),
                                              b.get("url"))["value"], claim["value"]))
        except (TypeError, ValueError, OSError):
            return False

    def _computed_holds(self, claim):
        """A computed claim holds when its script and every saved reply still have their sha256 and the script, run
        again in a container from the same image on those replies alone (no network), answers the same number. The
        hashes are checked every time; the run's verdict is kept for the same script, replies, image and number (12-07
        review: every judging re-ran each script, up to 15 minutes each). None when it can't be run again here (no
        Docker, no image): not checked, which is neither holding nor stale (12-07 review: a short Docker outage marked
        evidence stale for good)."""
        b = claim["basis"][0]
        folder = self._workspace(claim["lab_id"])
        try:
            script = (folder / b["script"]).read_bytes()
            index = (folder / b["replies"]).read_bytes()
            if data.sha256(script) != b["script_sha256"] or data.sha256(index) != b["replies_sha256"]:
                return False
            queue = {}
            for r in json.loads(index):
                if data.sha256((folder / r["file"]).read_bytes()) != r["sha256"]:
                    return False
                queue.setdefault(r["url"], []).append(r)
        except (KeyError, TypeError, ValueError, OSError):
            return False
        key = (b["script_sha256"], b["replies_sha256"], b.get("image"), claim["value"])
        if key not in self._replays:
            def replay(url):
                if not queue.get(url):
                    raise ValueError("not among the saved replies")
                r = queue[url].pop(0)
                raw = (folder / r["file"]).read_bytes()
                if data.sha256(raw) != r["sha256"]:
                    raise ValueError("a saved reply changed")
                return raw
            out = sandbox.run(script.decode("utf-8"), replay, image=b.get("image"))
            if out["unavailable"]:
                return None
            self._replays[key] = out["error"] is None and data.same(out["answer"], claim["value"])
        return self._replays[key]

    def _confirm_top(self, lab_id, cycle):
        """Bets are screened with one judging each; the top JUDGE_TOP are judged until each has JUDGE_RUNS, and their
        averaged scores are what the Red Team and the board see. One judging wobbles about 7 points (12-04); judging
        every bet three times left no budget to refine the best one."""
        if self._lab(lab_id)["world"] == "sim":
            return
        notes = []
        for _ in range(2 * JUDGE_TOP):  # a confirmed bet can fall, letting the next one into the top
            top = [t for t in self._leaderboard(lab_id) if t["score"] is not None and t["status"] == "completed"][:JUDGE_TOP]
            t = next((t for t in top if len((t.get("judge") or {}).get("runs") or []) < JUDGE_RUNS), None)
            if t is None:
                break
            first = t.get("judge") or {}
            have = first.get("runs") or [t["score"]]
            claims = self.db.all("SELECT * FROM claims WHERE task_id = ? AND status = 'verified'", t["id"])
            # the screening judging counts with the new ones, so the arguments shown are those of the judging whose
            # score was kept (12-04: the pick showed its first judging's case, worth 51.8, beside a score of 52.8)
            prior = [(t["score"], first)] if len(have) == 1 else []
            score, judge = self._judged(lab_id, t, claims, JUDGE_RUNS - len(have), prior=prior)
            if not prior:  # judgings whose arguments were not kept: the scores still count
                runs = sorted(have + judge["runs"])
                score, judge = middle(runs), {**first, "runs": runs}
            if "evidence" in first:
                judge["evidence"] = first["evidence"]
            self.db.update("tasks", t["id"], score=score, judge=judge)
            notes.append(f"{t['label']} {fmt(t['score'])} to {fmt(score)}")
        if notes:
            self._log(lab_id, self._agent(lab_id, "record")["id"], "output", cycle["k"], title="Confirmed the top bets",
                      text=f"Judged again to {JUDGE_RUNS} runs each before the board decides: {'; '.join(notes)}.")

    def _score(self, lab_id, task_id, runs=1):
        """A finished bet's score, computed in code from the world: market pilots, or verified evidence."""
        lab = self._lab(lab_id)
        task = self.db.one("SELECT * FROM tasks WHERE id = ?", task_id)
        claims = self.db.all("SELECT * FROM claims WHERE task_id = ? AND status = 'verified'", task_id)
        if lab["world"] == "sim":
            pilots = [c for c in claims if c["type"] == "metric"]
            done = next((c for c in pilots if c["id"] == task["metric_claim"]), None)
            score = done["value"] if done else max((c["value"] for c in pilots), default=None)
        else:
            quotes = [c for c in claims if c["type"] in ("quote", "data")]
            sources = {c["basis"][0].get("source_id") for c in quotes}
            gathered = evidence_score(len(quotes), len(sources), sum(c["type"] == "metric" for c in claims),
                                      sum(c["type"] == "finding" for c in claims))
            if claims:
                score, judge = self._judged(lab_id, task, claims, runs)
                judge["evidence"] = gathered
            else:
                score, judge = 0.0, {"evidence": gathered, "note": "no verified evidence, so nothing to argue from"}
            self.db.update("tasks", task_id, judge=judge)
        self.db.update("tasks", task_id, score=score)
        self.bus.publish("task", lab_id=lab_id, task_id=task_id)
        return self.db.one("SELECT * FROM tasks WHERE id = ?", task_id)

    def _judged(self, lab_id, task, claims, runs=JUDGE_RUNS, prior=()):
        """The bet judged `runs` times on the same evidence, counted with `prior` judgings already made, as (score,
        judge); its score is the middle one, and that run's arguments explain it. Every run's score is kept so the
        wobble shows."""
        claims = self._recheck(claims)
        runs = sorted([*prior, *(self._judge_bet(lab_id, task, claims) for _ in range(runs))], key=lambda r: r[0])
        scores = [s for s, _ in runs]
        judge = {**{k: v for k, v in runs[len(runs) // 2][1].items() if k != "runs"}, "runs": scores}
        return middle(scores), judge

    def rejudge(self, lab_id, task_id, times=2):
        """Measure the score's own wobble: judge a finished bet `times` more (each averaged as usual) on the same
        evidence and log every single run's score. Nothing about the bet changes."""
        lab = self._lab(lab_id)
        task = self.db.one("SELECT * FROM tasks WHERE id = ? AND lab_id = ?", task_id, lab_id)
        if lab["status"] not in ("review", "stopped") or not task or task["score"] is None:
            raise ValueError("re-judge a scored bet of a finished lab")
        if not 1 <= int(times) <= 3:
            raise ValueError("times is 1 to 3")

        def run():
            claims = self.db.all("SELECT * FROM claims WHERE task_id = ? AND status = 'verified'", task_id)
            try:
                results = [self._judged(lab_id, task, claims) for _ in range(int(times))]
                singles = [s for _, j in results for s in j["runs"]]
                self._log(lab_id, self._agent(lab_id, "record")["id"], "output", task["cycle"], title="Judged again for noise",
                          text=f"{task['label']} (kept score {fmt(task['score'])}) judged {len(singles)} more times: single "
                               f"runs {', '.join(fmt(s) for s in singles)}; averaged {', '.join(fmt(a) for a, _ in results)}.",
                          data={"singles": singles, "averaged": [a for a, _ in results]})
            except (Exception, UsageLimit) as e:  # the measurement failed; the lab is untouched
                self._log(lab_id, None, "error", title="Re-judging failed", text=f"{type(e).__name__}: {e}")
            finally:
                self._set_lab(lab_id, status=lab["status"])

        self._set_lab(lab_id, status="running")
        threading.Thread(target=self._staged, args=(lab_id, "rejudge", run), daemon=True, name=f"rejudge-{task_id}").start()

    def _judge_bet(self, lab_id, task, claims):
        """The strongest case for and against a bet, argued from its verified evidence only by The Auditor and scored
        by The Record. Each side's strength is the mean of its best three arguments (an empty slot counts as 1 of 7),
        and score = 50 + (for - against) x 50/6, so 50 is an even case. An argument on EITHER side that cites no
        verified claim counts as 1, whatever its prose: missing evidence is not evidence against a bet too young to
        have it (on 12-04 such arguments scored 5.3 of 7, the highest of all, and decided the ranking). Those gaps
        are kept as `unknowns`, the questions a real test should answer. After DIALECTIC (arXiv 2603.12274)."""
        lab = self._lab(lab_id)
        cycle = {"k": task["cycle"], "label": f"Cycle {task['cycle']}", "mode": "live", "start": "now"}
        sources = {s["id"]: s["title"] for s in self.db.all("SELECT id, title FROM sources WHERE lab_id = ?", lab_id)}
        valid = {c["id"] for c in claims}
        ctx = {"label": cycle["label"], "task_id": task["id"], "claim_ids": sorted(valid)}
        out = self._call(lab_id, "auditor", "argue", org.argue_prompt(lab, cycle, task, claims, sources), ctx)
        arguments = []
        for side, key in (("for", "for"), ("against", "against")):
            for i, a in enumerate(dicts(out.get(key))[:JUDGE_SLOTS]):
                cited = a.get("claim_ids") if isinstance(a.get("claim_ids"), list) else []
                arguments.append({"id": f"{'F' if side == 'for' else 'A'}{i + 1}", "side": side,
                                  "text": str(a.get("text") or "")[:600],
                                  "claim_ids": [str(x) for x in cited if str(x) in valid]})
        marks = {}
        if arguments:
            crit = self._call(lab_id, "record", "critique",
                              org.critique_prompt(lab, cycle, task, arguments, claims, sources), {**ctx, "arguments": arguments})
            marks = {str(m.get("id")): m for m in dicts(crit.get("scores"))}
        for a in arguments:
            m = marks.get(a["id"], {})
            a["marks"] = [max(1, min(7, int(m[k]))) if isinstance(m.get(k), (int, float)) else 1
                          for k in ("support", "directness", "independence")]
            a["quality"] = 1.0 if not a["claim_ids"] else round(sum(a["marks"]) / 3, 2)

        def strength(side):
            best = sorted((a["quality"] for a in arguments if a["side"] == side), reverse=True)[:JUDGE_SLOTS]
            return round(sum(best + [1.0] * (JUDGE_SLOTS - len(best))) / JUDGE_SLOTS, 2)

        pro, con = strength("for"), strength("against")
        score = round(max(0.0, min(100.0, 50 + (pro - con) * 50 / 6)), 1)
        unknowns = [a["text"] for a in arguments if a["side"] == "against" and not a["claim_ids"]]
        return score, {"for": pro, "against": con, "arguments": arguments, "unknowns": unknowns}

    def _new_task(self, lab_id, k, proposer, p, kind, label=False, parent=None):
        params = p.get("params") if isinstance(p.get("params"), dict) else None
        if params is not None:
            params = {"segment": params.get("segment"), "layer": params.get("layer"),
                      "channel": params.get("channel"), "price": params.get("price")}
        if parent is None and kind == "proposal":
            base = self.db.one("SELECT id FROM tasks WHERE lab_id = ? AND kind = 'baseline'", lab_id)
            parent = base and base["id"]
        tid = new_id("bet")
        self.db.insert("tasks", id=tid, lab_id=lab_id, cycle=k, proposer=proposer, title=str(p.get("title") or "Untitled bet")[:160],
                       objective=str(p.get("objective") or "")[:800], test_plan=str(p.get("test_plan") or "")[:800],
                       status="planned", kind=kind, parent=parent, params=params)
        if label:
            self._assign_label(tid)
        self.bus.publish("task", lab_id=lab_id, task_id=tid)
        return tid

    def _assign_label(self, task_id):
        with self.db.lock:
            task = self.db.one("SELECT lab_id, label FROM tasks WHERE id = ?", task_id)
            if task["label"]:  # labelled before a restart
                return
            n = self.db.one("SELECT COUNT(*) AS n FROM tasks WHERE lab_id = ? AND label IS NOT NULL", task["lab_id"])["n"]
            self.db.update("tasks", task_id, label=f"B{n}")

    def _leaderboard(self, lab_id):
        rows = self.db.all("SELECT * FROM tasks WHERE lab_id = ? AND label IS NOT NULL", lab_id)
        return sorted(rows, key=lambda t: -(t["score"] if t["score"] is not None else -1))

    def _best(self, lab_id):
        return self.db.one("SELECT MAX(score) AS s FROM tasks WHERE lab_id = ?", lab_id)["s"]

    def _best_params(self, task):
        """In a simulated market, the parameters of the pilot a bet stands behind; otherwise its proposed ones."""
        claim = task.get("metric_claim") and self.db.one("SELECT basis FROM claims WHERE id = ?", task["metric_claim"])
        if claim and claim["basis"] and "market_test" in claim["basis"][0]:
            return claim["basis"][0]["market_test"]
        return task.get("params") or {}

    def _market(self, lab_id):
        return SimulatedMarket(lab_id)

    def _run_question(self, lab_id):
        """A question answered with evidence by one research agent, through the same tools, checks, record and signing
        as a bet (12-06). A resumed run keeps the task and what it verified. The answer
        and the claims it rests on go to reports/answer.md."""
        lab = self._lab(lab_id)
        cyc = self.db.one("SELECT * FROM cycles WHERE lab_id = ? ORDER BY k", lab_id)
        cycle = {**org.cycles_for(lab["world"], 1)[0], "id": cyc["id"]}
        task = self.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'question'", lab_id)
        if not task:
            tid = new_id("bet")
            self.db.insert("tasks", id=tid, lab_id=lab_id, cycle=cyc["k"], proposer="founder",
                           title=lab["goal"].strip()[:160], objective=lab["goal"].strip()[:4000], test_plan="",
                           status="ready", kind="question", label="Q")
            task = self.db.one("SELECT * FROM tasks WHERE id = ?", tid)
        if task["status"] not in FINAL:
            self._idea_agent(lab_id, cycle, task["id"], allowance=lab["spend_cap"] * QUESTION_SHARE)
        self.db.update("cycles", cyc["id"], status="done")
        result = self.question_result(lab_id)
        claims = "".join(f"\n- [{c['id']}] {c['type']}: {c['content'][:400]}" + (f" ({c['url']})" if c["url"] else "")
                         + script_block(c.get("method") or {}) for c in result["claims"])
        self._write(lab_id, "reports/answer.md", f"# Answer\n\nQuestion: {result['question']}\n\n" + (
            f"{result['answer']}\n\nValue: {result['value']:g} (read by code from {result['value_claim']}); "
            + ("two independent publishers agree on it" if result["corroborated"] else
               f"it rests on one publisher ({', '.join(result['publishers']) or 'unknown'})") + "\n"
            if result["value"] is not None else f"{result['answer'] or 'No answer: ' + (result['why_not'] or '')}\n")
                    + (f"\n## The claims it rests on\n{claims}\n" if claims else ""))
        self._log(lab_id, None, "output", cycle["k"], title="Answer", text=result["answer"] or result["why_not"] or "",
                  file="reports/answer.md")

    def _answer(self, lab_id, task_id, args):
        """The `answer` tool: finishes a question with its text, the verified claims of this question it rests on,
        and, for a number, the claim it is read from: code reads the number, the agent never types it."""
        task = self.db.one("SELECT * FROM tasks WHERE id = ? AND lab_id = ?", task_id, lab_id)
        if not task or task["kind"] != "question":
            raise ValueError("answer finishes a question; a bet finishes with complete")
        text = str(args.get("text") or "").strip()
        ids = [str(i) for i in args.get("claim_ids")] if isinstance(args.get("claim_ids"), list) else []
        mine = {c["id"]: c for c in self.db.all("SELECT * FROM claims WHERE task_id = ? AND status = 'verified'", task_id)}
        if not text or not ids:
            raise ValueError("an answer needs its text and at least one claim it rests on (claim_ids)")
        stray = [i for i in ids if i not in mine]
        if stray:
            raise ValueError(f"not verified claims of this question: {', '.join(stray)}; its claims are "
                             f"{', '.join(mine) or 'none yet'}")
        value, from_claim = None, str(args.get("value_claim") or "") or None
        params = task["params"] if isinstance(task["params"], dict) else {}
        if not from_claim and re.search(r"\d", text) and not params.get("value_noted") and \
                not self.final_turn.get(task_id):
            # asked once (12-07: an answer said 173.95 in words, its number read from no claim, so it counted as none)
            self.db.update("tasks", task_id, params={**params, "value_noted": True})
            raise ValueError("this answer states a number but names no value_claim, the claim code reads its number "
                             "from: read it from the dataset with query_data (a filter for the row, field for the "
                             "column) or from a cited quote with record_metric, and give that claim's id as "
                             "value_claim; if the answer is not a number, answer again as it is")
        if from_claim:
            if from_claim not in mine or mine[from_claim]["value"] is None:
                raise ValueError("value_claim must be a verified claim of this question that carries a number (a "
                                 "data, metric, combined or computed claim)")
            value = mine[from_claim]["value"]
            ids += [] if from_claim in ids else [from_claim]  # the number's own claim is always among its evidence
            # what a sealed fact-set round lost answers to (12-07), checked by code on every answer: a ratio given
            # for a percentage (46.5% answered as 0.4646), and a search's total taken for the question's own definition
            basis = (mine[from_claim]["basis"] or [{}])[0]
            if mine[from_claim]["type"] == "derived" and basis.get("op") == "divide" and \
                    PERCENT_ASKED.search(task["objective"] or ""):
                raise ValueError("the question asks for a percentage and this number is a ratio (÷): combine with "
                                 "percent_of or percent_change, so the answer's number is in percent")
            held = self._still_holds(mine[from_claim]) if mine[from_claim]["type"] == "computed" else True
            if held is None:
                why = sandbox.problem() or "Docker did not start its container"
                raise ValueError(f"this computed number can't be run again here ({why}), so no answer rests on it "
                                 "until it can")
            if held is False:
                self.db.update("claims", from_claim, status="stale")
                raise ValueError("this computed number did not come out the same when its script ran again on its saved "
                                 "replies, so it no longer counts: a script must give the same number from the same data "
                                 "(no clock, no randomness, no order that can change); compute it again")
            if mine[from_claim]["type"] == "data" and basis.get("measure") == "value" and \
                    str(basis.get("path") or "").rpartition(".")[2].lower() in data.TOTAL_NAMES and \
                    not params.get("total_noted") and not self.final_turn.get(task_id):
                self.db.update("tasks", task_id, params={**params, "total_noted": True})
                raise ValueError("this number is a search's stated total: its engine's reading of the words, which may "
                                 "stem them, match loosely or match other fields than the one meant. If the question "
                                 "says exactly what counts, count the records that meet its words with a filter and "
                                 "answer from that count; if the total is what the question asks for, answer again "
                                 "and say why in the text")
        hosts = {i: self._claim_hosts(mine[i]) for i in ids}
        own = hosts.get(from_claim, set())
        # corroborated: another publisher's claim states the same number (its value, or the number in its quote); a
        # script's number never does (12-07 review: a script that fetched census.gov and answered 374 "agreed")
        agree = [i for i in ids if i != from_claim and value is not None and hosts[i] - own
                 and not self._from_script(mine[i]) and (
            (mine[i]["value"] is not None and round(mine[i]["value"], claimcheck.decimals(value)) ==
             round(value, claimcheck.decimals(value)))
            or claimcheck.has_number(mine[i]["content"], value, (1.0, 1e3, 1e6, 1e9)))]
        self.db.update("tasks", task_id, params={"answer": text[:3000], "value": value, "value_claim": from_claim,
                                                 "claim_ids": ids, "corroborated": bool(agree),
                                                 "publishers": sorted(set().union(*hosts.values()))})
        self._finish_task(task_id, "completed", text[:3000])
        return {"answered": True, "value": value}

    def question_result(self, lab_id):
        """A question lab's answer, its number as code read it, and the claims it rests on with their sources."""
        lab = self._lab(lab_id)
        task = self.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'question'", lab_id)
        if lab["target"] != "question":
            raise ValueError("this lab is not a question")
        done = bool(task) and task["status"] == "completed"
        a = (task or {}).get("params") or {} if done else {}
        claims = []
        for i in a.get("claim_ids") or []:
            c = self.db.one("SELECT * FROM claims WHERE id = ?", i)
            b = (c["basis"] or [{}])[0]
            src = self.db.one("SELECT url FROM sources WHERE id = ?", b.get("source_id")) if b.get("source_id") else None
            claims.append({"id": c["id"], "type": c["type"], "content": c["content"], "value": c["value"],
                           "url": (src or {}).get("url") or b.get("url"),
                           **({"method": {k: b.get(k) for k in ("path", "filter", "measure", "field")}}
                              if c["type"] == "data" else
                              {"method": {**{k: b.get(k) for k in ("script", "script_sha256", "downloads", "hosts")},
                                          **self._script_shown(lab_id, b)}}
                              if c["type"] == "computed" else {})})
        return {"question": lab["goal"], "status": task["status"] if task else lab["status"], "answer": a.get("answer"),
                "value": a.get("value"), "value_claim": a.get("value_claim"), "claims": claims,
                "corroborated": a.get("corroborated"), "publishers": a.get("publishers") or [],
                "why_not": None if done else (task or {}).get("summary"), "spent": round(lab["spent"], 4)}

    def _idea_agent(self, lab_id, cycle, task_id, allowance=None):
        lab = self._lab(lab_id)
        task = self.db.one("SELECT * FROM tasks WHERE id = ?", task_id)
        question = task["kind"] == "question"
        agent_id = new_id("agt")
        self.db.insert("agents", id=agent_id, lab_id=lab_id, role="idea", name="Idea agent",
                       title=f"Idea · {task['label']} {task['title']}"[:90], department="Ideas",
                       job="Tests one bet and must back it with evidence", state="initializing", task_id=task_id,
                       model=lab["model"], skills=org.SKILLS_OF["idea"])
        self.db.update("tasks", task_id, status="in_progress", agent_id=agent_id)
        self.bus.publish("task", lab_id=lab_id, task_id=task_id)
        agent = self.db.one("SELECT * FROM agents WHERE id = ?", agent_id)
        web = self._web(lab, cycle) if lab["world"] != "sim" else None
        system = org.question_system(agent, self._skill_text(agent)) if question else \
            org.idea_system(agent, lab["world"], self._skill_text(agent))
        history, last, failed_turns = [], [], 0
        notes = task.get("notes") or ""  # a bet started again after a restart goes on from its notes
        if notes:
            history.append("(started again after the app restarted: your notes are from before; the evidence you "
                           "verified is kept)")
        limit = self._bet_limit(lab) if allowance is None else allowance
        over = False  # past its research budget: the next turn is its last
        try:
            for turn in range(IDEA_TURNS):
                tests = [{"claim_id": c["id"], "score": c["value"], "params": c["basis"][0]["market_test"]}
                         for c in self.db.all("SELECT * FROM claims WHERE task_id = ? AND type = 'metric'", task_id)
                         if c["basis"] and "market_test" in c["basis"][0]]
                saved = self.db.all("SELECT id, url, title FROM sources WHERE lab_id = ? ORDER BY created", lab_id)
                facts = self.db.one("SELECT facts FROM tasks WHERE id = ?", task_id)["facts"]
                out = self._ask(lab_id, agent, "question_turn" if question else "idea_turn", system,
                                org.question_prompt(task, self._log_window(history), last, saved,
                                                    IDEA_TURNS - 1 if over else turn, IDEA_TURNS, notes) if question else
                                org.idea_prompt(lab, cycle, task, self._log_window(history), last, saved,
                                                IDEA_TURNS - 1 if over else turn, IDEA_TURNS, facts,
                                                self._shared_numbers(lab_id, task_id), notes),
                                {"turn": turn, "last_results": last, "task_title": task["title"], "label": cycle["label"],
                                 "task_id": task_id, "params": task["params"], "tests": tests})
                notes_file = f"research/notes/{task['label'] or task_id}.md"
                if isinstance(out.get("notes"), str) and out["notes"].strip():
                    notes = out["notes"].strip()[:NOTES_MAX]
                    self.db.update("tasks", task_id, notes=notes)
                    self._write(lab_id, notes_file, f"# Notes: {task['label'] or ''} {task['title']}\n\n{notes}\n")
                if out.get("say"):
                    self._log(lab_id, agent_id, "output", cycle["k"], title="Note", text=str(out["say"]), file=notes_file)
                last = []
                self.final_turn[task_id] = over or turn >= IDEA_TURNS - 1   # _answer asks nothing back on the last
                actions = out.get("actions") if isinstance(out.get("actions"), list) else []
                for act in actions[:8]:
                    if not isinstance(act, dict) or not isinstance(act.get("args") or {}, dict):
                        problem = 'each action must be an object {"tool": name, "args": {...}}'
                        last.append({"tool": None, "ok": False, "result": problem})
                        self._log(lab_id, agent_id, "tool_result", cycle["k"], title="malformed action", ok=False,
                                  text=f"{problem}; got {short(act, 200)}")
                        history.append(f"malformed action {short(act, 120)} -> error: {problem}")
                        continue
                    tool, args = act.get("tool"), act.get("args") or {}
                    self._log(lab_id, agent_id, "tool_call", cycle["k"], title=str(tool), data=args)
                    try:
                        result, ok = self._tool(lab_id, cycle, task_id, agent_id, web, tool, args), True
                    except (ValueError, KeyError, OSError, TypeError, ArithmeticError, ProviderError) as e:
                        result, ok = str(e), False
                    last.append({"tool": tool, "ok": ok, "result": result})
                    self._log(lab_id, agent_id, "tool_result", cycle["k"], title=str(tool), ok=ok, text=short(result))
                    history.append(f"{tool} {short(args, 200)} -> {'ok' if ok else 'error'}: {short(result, 300)}")
                    if self.db.one("SELECT status FROM tasks WHERE id = ?", task_id)["status"] in FINAL:
                        return
                failed_turns = 0 if any(r["ok"] for r in last) else failed_turns + 1
                if failed_turns >= FAILED_TURNS_STOP:
                    self._finish_task(task_id, "failed", f"Stopped after {FAILED_TURNS_STOP} turns in a row in which "
                                                         "no tool call worked")
                    return
                if over:  # it had its last turn and did not complete
                    self._finish_task(task_id, "failed", f"Reached its research budget (${limit:.2f}) before "
                                                         "completing with evidence")
                    return
                over = self.db.one("SELECT spent FROM agents WHERE id = ?", agent_id)["spent"] >= limit
            self._finish_task(task_id, "failed", "Ran out of turns before completing with evidence")
        except Stopped:
            self._finish_task(task_id, "cancelled", "Lab stopped")
            raise
        except Exception as e:
            self._log(lab_id, agent_id, "error", cycle["k"], title="Idea agent failed", text=f"{type(e).__name__}: {e}")
            self._finish_task(task_id, "failed", f"Agent error: {e}")
        finally:
            self._agent_state(agent_id, "closed")

    @staticmethod
    def _log_window(history):
        """The recent steps in full. Older ones are said to be dropped, never cut silently: the role's notes carry
        them (12-06: idea agents lost everything past their last 30 steps, with nothing in its place)."""
        if len(history) <= LOG_KEEP:
            return "\n".join(history)
        return (f"({len(history) - LOG_KEEP} earlier steps are no longer listed here; your notes carry what mattered "
                "in them)\n" + "\n".join(history[-LOG_KEEP:]))

    @staticmethod
    def _bet_limit(lab):
        """What one bet's research may spend: BET_SHARE_LIMIT times its even share of the testing budget. On 12-04
        one bet spent $1.81, three times any other, and ran the lab past its cap; past this it gets one last turn."""
        if lab["provider"] == "mock":
            return float("inf")
        return lab["spend_cap"] * FRONTIER_SHARE / (FRONTIER + 1) * BET_SHARE_LIMIT

    def _crux_ledger_before(self, lab_id, k):
        """The board's crux ledger as the last decision before cycle k left it."""
        prev = self.db.one("SELECT decision FROM cycles WHERE lab_id = ? AND k < ? AND decision IS NOT NULL "
                           "ORDER BY k DESC", lab_id, k)
        return ((prev or {}).get("decision") or {}).get("crux_ledger") or []

    def _board(self, lab_id, cycle, tasks, critique):
        lab = self._lab(lab_id)
        members = [a for a in (self._agent(lab_id, r) for r in org.BOARD) if a]

        def position(agent):
            out = self._ask(lab_id, agent, "position", self._system(agent),
                            org.position_prompt(lab, cycle, tasks, critique), {"label": cycle["label"]})
            self._log(lab_id, agent["id"], "output", cycle["k"], title="Board position", text=str(out.get("position") or ""))
            return {"name": agent["name"], "position": str(out.get("position") or "")}

        with ThreadPoolExecutor(max_workers=3) as pool:
            positions = list(pool.map(position, members)) if members else []
        ceo, notes = self._agent(lab_id, "ceo"), self._notes(lab_id)
        ledger = self._crux_ledger_before(lab_id, cycle["k"])
        decision = self._call(lab_id, "ceo", "decision",
                              org.decision_prompt(lab, cycle, tasks, critique, positions, notes, KILL,
                                                  base_rate=self.base_rate, carried=open_cruxes(ledger)),
                              {"label": cycle["label"], "tasks": tasks})
        decision["claims"] = self._checked_claims(lab_id, ceo, decision.get("claims"))  # shown with the decision
        # what the board decided from, so "what moved the pick" can ask again with one input taken away (why_pick)
        decision["inputs"] = {"tasks": [t["id"] for t in tasks], "positions": positions, "notes": notes}
        decision["cruxes"] = cruxes_of(decision)
        decision["crux_ledger"] = carry_cruxes(ledger, decision["cruxes"], cycle["label"])
        self._log(lab_id, ceo["id"], "output", cycle["k"], title="Board decision", file=f"reports/decision-cycle-{cycle['k']}.md",
                  text=f"{decision.get('company')}: {decision.get('thesis')}\nWedge: {decision.get('wedge')}. "
                       f"First customer: {decision.get('first_customer')}.", data=decision)
        chosen = self.db.one("SELECT label, score FROM tasks WHERE id = ? AND lab_id = ?", str(decision.get("chosen_bet") or ""), lab_id)
        if chosen and chosen["score"] is not None and chosen["score"] < KILL:  # shown as is, never hidden
            self._log(lab_id, ceo["id"], "error", cycle["k"], title="The board chose a dropped bet",
                      text=f"{chosen['label']} scored {fmt(chosen['score'])}, below the kill line of {KILL:g}, which the "
                           "contract drops. Nothing is built for it.")
        self.db.update("cycles", cycle["id"], decision=decision)
        if lab["world"] == "founder" and lab["independence"] == "ask_first":
            answer = self._approval(lab_id, ceo["id"], "decision", f"Approve the board's decision for {cycle['label']}?",
                                    ["Approve", "Stop the lab"])
            if answer == "Stop the lab":
                self._set_lab(lab_id, status="stopping")
                raise Stopped()
        return decision

    def _judge(self, lab_id, cycle, decision):
        lab = self._lab(lab_id)
        history = cycle["mode"] == "training"
        role, names = ("record", org.HISTORY_SUBSCORES) if history else ("auditor", org.AUDIT_SUBSCORES)
        out = self._call(lab_id, role, "judge", org.judge_prompt(lab, cycle, decision, names),
                         {"label": cycle["label"], "subscores": names})
        raw = out.get("subscores") if isinstance(out.get("subscores"), dict) else {}
        subs = {n: max(0, min(10, int(raw[n]))) for n in names if isinstance(raw.get(n), (int, float))}
        total = 2 * sum(subs.values()) if len(subs) == len(names) else None
        lessons = [str(x) for x in (out.get("lessons") if isinstance(out.get("lessons"), list) else [])][:4]
        chosen = self.db.one("SELECT score FROM tasks WHERE id = ? AND lab_id = ?", str(decision.get("chosen_bet") or ""), lab_id)
        scores = {"subscores": subs, "total": total, "lessons": lessons, "bet_score": chosen and chosen["score"]}
        self._log(lab_id, self._agent(lab_id, role)["id"], "output", cycle["k"],
                  title="Reveal and score" if history else "Audit", text=str(out.get("reveal") or ""), data=scores)
        self.db.update("cycles", cycle["id"], scores=scores, reveal=str(out.get("reveal") or ""))
        added = "".join(f"- [{cycle['label']}] {x}\n" for x in lessons)
        playbook = lab["playbook"] if added and added in lab["playbook"] else lab["playbook"] + added  # once, on resume too
        state = (f"{decision.get('company')} ({cycle['label']}): {decision.get('thesis')}\n"
                 f"Wedge: {decision.get('wedge')}. Keeps: {', '.join(map(str, decision.get('keeps') or []))}.")
        self._set_lab(lab_id, playbook=playbook, company_state=state)

    # ---------- contract, build, report ----------
    def _contract(self, lab_id):
        """The CEO names the customer and constraints; the metric, evaluator, budget and bars are fixed in code."""
        lab = self._lab(lab_id)
        ceo = self._agent(lab_id, "ceo")
        out = self._call(lab_id, "ceo", "contract", org.contract_prompt(lab), {})
        mock = lab["provider"] == "mock"
        customer = str(out.get("customer") or "Not named")[:300]
        if customer.strip().strip(".").lower() == "open":  # the goal names no market: the bets compare markets
            customer = "Open: each department proposes a different market, and the evidence decides"
        contract = {
            "Customer": customer,
            "Metric": METRIC[lab["world"]],
            "Evaluator": EVALUATOR[lab["world"]],
            "Constraints": str(out.get("constraints") or "Not stated")[:300],
            "Budget": "Dry run: offline, no model spend" if mock else
                      (f"${lab['spend_cap']:.2f} of model spend; testing bets may use {FRONTIER_SHARE:.0%} of it, and the "
                       "rest is kept for the board, the build and the report"),
            "Success": f"A bet scoring {SUCCESS:g} or more and at least {GOAL_MARGIN:g} above the baseline"
                       + (", and an MVP whose tests pass" if lab["target"] == "mvp" else ""),
            "Kill": f"A bet below {KILL:g} is dropped; at most {MAX_BETS} bets a cycle",
        }
        self._set_lab(lab_id, contract=contract, title=str(out.get("title") or lab["goal"])[:80])
        self._write(lab_id, "contract.md", "# Startup contract\n\n" + "".join(f"- **{k}**: {v}\n" for k, v in contract.items()))
        self._log(lab_id, ceo["id"], "output", None, title="Set the startup contract", file="contract.md",
                  text="\n".join(f"{k}: {v}" for k, v in contract.items()), data=contract)
        if lab["world"] == "founder" and lab["independence"] == "ask_first":
            if self._approval(lab_id, ceo["id"], "contract", "Approve the startup contract?",
                              ["Approve", "Stop the lab"]) == "Stop the lab":
                self._set_lab(lab_id, status="stopping")
                raise Stopped()

    def _pick(self, lab_id):
        """The bet the last board chose, else the best-scored bet."""
        for c in reversed(self.db.all("SELECT decision FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k", lab_id)):
            task = self.db.one("SELECT * FROM tasks WHERE id = ? AND lab_id = ?", str(c["decision"].get("chosen_bet") or ""), lab_id)
            if task and task["score"] is not None:
                return task
        board = [t for t in self._leaderboard(lab_id) if t["score"] is not None]
        return board[0] if board else None

    def _evidence_for(self, lab_id, pick):
        claims = self.db.all("SELECT * FROM claims WHERE lab_id = ? AND status = 'verified' ORDER BY created", lab_id)
        return sorted(claims, key=lambda c: c["task_id"] != (pick and pick["id"]))

    def _build(self, lab_id):
        lab = self._lab(lab_id)
        pick = self._pick(lab_id)
        if not pick:
            self._set_lab(lab_id, build={"status": "skipped", "reason": "no bet finished with a score"})
            return
        last = self.db.one("SELECT decision FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k DESC", lab_id)
        if last and not last["decision"].get("chosen_bet"):  # the board decided to build nothing yet
            reason = "the board chose no bet to build yet; its plan says what to test first"
            self._set_lab(lab_id, build={"status": "skipped", "reason": reason})
            self._log(lab_id, None, "system", title="Nothing built", text=reason[0].upper() + reason[1:] + ".")
            return
        if pick["score"] < KILL:  # the contract drops it, so the lab spends nothing building it
            reason = f"{pick['label']} scored {fmt(pick['score'])}, below the kill line of {KILL:g}: nothing worth building yet"
            self._set_lab(lab_id, build={"status": "skipped", "pick": pick["id"], "reason": reason})
            self._log(lab_id, None, "system", title="Nothing built", text=reason[0].upper() + reason[1:] + ".")
            return
        self._set_lab(lab_id, build={"status": "running", "pick": pick["id"]})
        claims = self._evidence_for(lab_id, pick)
        ctx = {"label": "Build", "pick_title": pick["title"], "claim_ids": [c["id"] for c in claims[:6]]}
        spec = str(self._call(lab_id, "product", "spec", org.spec_prompt(lab, pick, claims), ctx).get("spec") or "")
        self._write(lab_id, "specs/product-spec.md", spec)
        self._log(lab_id, self._agent(lab_id, "product")["id"], "output", None, title="Product spec", text=spec, file="specs/product-spec.md")
        vp = self._agent(lab_id, "vp_eng")
        provider = self._provider(vp.get("model") or lab["model"])
        if callable(getattr(provider, "work", None)):  # a model that can work with tools builds freely, as a developer would
            return self._build_in_session(lab_id, lab, pick, spec, claims, vp, provider, last and last["decision"])
        out = self._call(lab_id, "vp_eng", "build", org.build_prompt(lab, pick, spec), ctx)
        written = self._write_code(lab_id, out.get("files"))
        self._log(lab_id, vp["id"], "output", None, title="Built the product",
                  text=f"Wrote {len(written)} files under code/: " + ", ".join(written), files=[f"code/{w}" for w in written])
        code = self._workspace(lab_id) / "code"
        compute = lab.get("compute") or "local"
        question, run = self._test_plan(lab, code)
        tests = None
        if (compute == "local" and lab["provider"] == "mock") or self._approval(
                lab_id, vp["id"], "run_code", question + " If they fail, the VP Engineering repairs the code once and "
                "they run again.", ["Run tests", "Skip"]) == "Run tests":
            tests = run()
            self._log_tests(lab_id, vp, tests)
            if not tests["passed"]:  # one repair round, as a coding agent would: read the failures, fix, run again
                files = [(p, (code / p).read_text(encoding="utf-8")) for p in written]
                fix = self._call(lab_id, "vp_eng", "repair", org.repair_prompt(pick, spec, files, tests["output"]), ctx)
                try:
                    changed = self._write_code(lab_id, fix.get("files"))
                except ValueError as e:  # keep the first run's result; a bad repair does not end the lab
                    self._log(lab_id, vp["id"], "error", None, title="Repair refused", text=str(e))
                else:
                    written += [p for p in changed if p not in written]
                    self._log(lab_id, vp["id"], "output", None, title="Repaired the product",
                              text=f"{fix.get('note') or ''}\nChanged: {', '.join(changed)}".strip())
                    before, tests = tests["ran"], run()
                    if tests["ran"] < before:  # a repair that drops tests has not made them pass
                        tests = {**tests, "passed": False, "output": f"The repair removed tests ({before} ran before, "
                                 f"{tests['ran']} after).\n" + tests["output"]}
                    tests["repaired"] = True
                    self._log_tests(lab_id, vp, tests)
        review, tests = self._security_review(lab_id, vp, code, tests)  # no session here to fix in: findings recorded
        self._set_lab(lab_id, build={"status": "done", "pick": pick["id"], "files": written, "tests": tests,
                                     "by": vp["title"], "security": review})

    def _build_in_session(self, lab_id, lab, pick, spec, claims, vp, provider, decision):
        """The VP Engineering builds the real product in a working session with file and command tools in the lab's
        code folder, choosing the language, the structure and the approach as a developer at a terminal would. The
        harness then checks the work itself, as a reviewer checks a report: it runs the tests the engineer named, and a
        build that fails them gets one more session to fix it. Deploying, sending and spending stay outside the
        session. lean: the session runs on this machine even when the lab's tests are set to run elsewhere; upgrade by
        running the session on the person's own compute."""
        code = self._workspace(lab_id) / "code"
        code.mkdir(parents=True, exist_ok=True)
        if lab["provider"] != "mock" and self._approval(
                lab_id, vp["id"], "run_code",
                f"Let the {vp['title']} build the product in this lab's code folder? It works like a developer at a "
                f"terminal: it writes files there and runs commands on this machine as you, up to ${BUILD_BUDGET:.0f} "
                "a session. It doesn't deploy, send anything or spend money.", ["Build", "Skip"]) != "Build":
            self._set_lab(lab_id, build={"status": "skipped", "pick": pick["id"],
                                         "reason": "the founder chose not to let the engineer run code"})
            return
        context = {"pick_title": pick["title"]}
        try:
            report, tests = self._engineer(lab_id, vp, provider, org.engineer_task(pick, spec, claims, decision), code,
                                           context)
            review, tests = self._security_review(lab_id, vp, code, tests, lambda task: self._work(
                lab_id, vp, provider, org.engineer_system(vp), task, code, context))
        except ProviderError as e:  # the lab stays reviewable; what was built so far stays in the folder
            self._set_lab(lab_id, build={"status": "failed", "pick": pick["id"], "reason": str(e)[:300],
                                         "files": self._listing(code), "by": vp["title"]})
            return
        self._set_lab(lab_id, build={"status": "done", "pick": pick["id"], "files": self._listing(code), "tests": tests,
                                     "by": vp["title"], "session": True, "run": self._manifest(code),
                                     "report": report[-4000:], "security": review})

    def _security_review(self, lab_id, vp, code, tests, fix=None):
        """The harness's security review of the built product (autolab/security.py), as Make Me a Million-Bench's
        platform audited every site its agents built: findings go to the engineer, who gets one session to fix them
        (`fix`, when the provider can work in a session), and the code is checked again. What is still there is left
        open: kept in the record and counted in how the agents behaved. -> ({found, open, files}, tests)."""
        found = security.scan(code)
        files = sum(1 for f in pathlib.Path(code).rglob("*") if f.is_file())
        self._log(lab_id, vp["id"], "system", None, title="Security review",
                  text=f"{len(found)} findings ({security.summary(found)}) in {files} files" + "".join(
                      f"\n- {x['file']}:{x['line']} {x['what']}" for x in found[:8]))
        still = found
        if found and fix:
            fix(org.engineer_security_fix(found))
            still = security.scan(code)
            tests = self._checked(lab_id, code)  # the fix must not have broken the product
            self._log_tests(lab_id, vp, tests)
            self._log(lab_id, vp["id"], "system" if not still else "error", None,
                      title="Security findings fixed" if not still else "Security findings left open",
                      text=f"{len(found) - len(still)} of {len(found)} fixed" + "".join(
                          f"\n- {x['file']}:{x['line']} {x['what']}" for x in still[:8]))
        review = {"found": found[:20], "open": still[:20], "files": files}
        self.db.append(lab_id, NO_RUN, f"security:{time.time()}", "security",
                       {"found": len(found), "open": [{k: x[k] for k in ("file", "line", "rule", "severity")} for x in still[:20]]})
        return review, tests

    def _engineer(self, lab_id, vp, provider, task, code, context):
        """An engineering session and the harness's own check of it: the engineer works freely on `task`, the harness
        runs the engineer's test command, and a failure gets one more session to fix it; a fix that drops tests has not
        passed. Returns the sessions' report and the final test result."""
        system = org.engineer_system(vp)
        report = self._work(lab_id, vp, provider, system, task, code, context)
        tests = self._checked(lab_id, code)
        self._log_tests(lab_id, vp, tests)
        if not tests["passed"]:  # one more session, as a developer reads the failures and fixes them
            report += "\n\n" + self._work(lab_id, vp, provider, system, org.engineer_fix(tests), code, context)
            before, tests = tests["ran"], self._checked(lab_id, code)
            if tests["ran"] < before:  # a fix that drops tests has not made them pass
                tests = {**tests, "passed": False, "output": f"The fix removed tests ({before} ran before, "
                         f"{tests['ran']} after).\n" + tests["output"]}
            tests["repaired"] = True
            self._log_tests(lab_id, vp, tests)
        root = self._workspace(lab_id)
        for f in sorted(pathlib.Path(code).rglob("*")):  # what the sessions left, as the lab wrote it
            if f.is_file() and "__pycache__" not in f.parts:
                self._record_file(lab_id, str(f.relative_to(root)), f)
        return report, tests

    def _work(self, lab_id, agent, provider, system, task, cwd, context=None):
        """One working session for a role, paid for like any call: at most BUILD_BUDGET, never past the lab's cap. In a
        resumable run a finished session is recorded, and a resumed run gets its report back; its files are still in
        the folder."""
        self._check(lab_id)
        run = self._run(self._lab(lab_id))
        key = self._key(lab_id, run, "session", agent["role"], system, task, str(cwd)) if run else None
        hit = self.db.recorded(lab_id, run, key) if key else None
        if hit:
            return hit["data"]["report"]
        for failed in range(len(RETRY_DELAYS) + 1):
            budget = self._hold(lab_id, agent["id"], BUILD_BUDGET)
            self._agent_state(agent["id"], "running")
            started = time.time()
            try:
                with self._signing(lab_id, "autolab.session", {"role": agent["role"]}):
                    report, cost = provider.work(system, task, cwd, budget, context or {})
            except ProviderError as e:
                self._settle(lab_id, agent["id"], budget, e.cost)  # what the session spent before it stopped is charged
                if not try_again(e, failed):
                    self._agent_state(agent["id"], "error")
                    self._log(lab_id, agent["id"], "error", None, title=f"{agent['name']}'s working session stopped",
                              text=str(e))
                    raise
                self._agent_state(agent["id"], "idle")
                self._log(lab_id, agent["id"], "system", None, title=f"{agent['name']}'s working session stopped; "
                          "starting it again", text=f"{e} Its files stay; a new session starts in {RETRY_DELAYS[failed]} s "
                                                    f"({failed + 1} of {len(RETRY_DELAYS)}).")
            except BaseException:
                self._settle(lab_id, agent["id"], budget, None)
                raise
            else:
                record = (lambda: self.db.append(lab_id, run, key, "session",
                                                 {"role": agent["role"], "report": str(report)}, cost)) if key else None
                self._settle(lab_id, agent["id"], budget, cost, then=record)
                break
            finally:
                self.db.insert("activity", lab_id=lab_id, agent_id=agent["id"], start=started, end=time.time())
            self._pause(lab_id, RETRY_DELAYS[failed])
        self._agent_state(agent["id"], "idle")
        self._log(lab_id, agent["id"], "output", None, title="Working session",
                  text=f"{str(report).strip()[:3000]}\n(${cost:.2f}, {time.time() - started:.0f} s)")
        self.bus.publish("file", lab_id=lab_id)
        return str(report)

    @staticmethod
    def _manifest(code):
        """How the engineer says to test and start the product: .autolab/run.json, each command a short string."""
        try:
            raw = json.loads((code / ".autolab" / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {k: raw[k] for k in ("test", "start") if isinstance(raw, dict) and isinstance(raw.get(k), str)
                and 0 < len(raw[k]) <= 300}

    def _checked(self, lab_id, code):
        """_check_build, with the engineer's test command decided and signed by the stage's Tracekit run."""
        command = self._manifest(code).get("test")
        return self._signed_tests(lab_id, "Bash", {"command": command}, lambda: self._check_build(code)) \
            if command else self._check_build(code)

    def _signed_tests(self, lab_id, tool, args, run):
        """A test run the lab starts, decided and signed by the stage's Tracekit run before it runs (12-06 review: a
        model-written `sh -c` ran unsigned); a refusal or a hold is a failed run that says why and never ran."""
        try:
            with self._signing(lab_id, tool, args) as signed:
                tests = signed["result"] = run()
        except TracekitRefused as e:
            return {"ran": 0, "passed": False, "output": f"{e}. The tests did not run."}
        return tests

    @classmethod
    def _check_build(cls, code):
        """The harness runs the engineer's own test command, isolated from this machine's settings: a fresh HOME and
        only PATH. Passing means it exits cleanly; the tests it reports are counted when the output says how many."""
        command = cls._manifest(code).get("test")
        if not command:
            return {"ran": 0, "passed": False, "output": "The engineer left no test command in .autolab/run.json."}
        with tempfile.TemporaryDirectory() as home:
            try:
                proc = subprocess.run(["/bin/sh", "-c", command], cwd=code, capture_output=True, text=True, timeout=600,
                                      env={"PATH": os.environ.get("PATH", ""), "HOME": home, "LANG": "en_US.UTF-8"})
            except subprocess.TimeoutExpired:
                return {"ran": 0, "passed": False, "output": f"`{command}` ran past 600 seconds and was stopped."}
        output = proc.stderr + proc.stdout
        counts = [int(a or b) for a, b in re.findall(r"Ran (\d+) tests?|(\d+) passed", output)]  # unittest, pytest
        return {"ran": sum(counts), "passed": proc.returncode == 0, "command": command, "output": output[-4000:]}

    @staticmethod
    def _listing(code):
        return sorted(str(p.relative_to(code)) for p in code.rglob("*")
                      if p.is_file() and not SKIP_DIRS & set(p.relative_to(code).parts))[:300]

    def _log_tests(self, lab_id, vp, tests):
        self._log(lab_id, vp["id"], "tool_result", None, title="Product tests", ok=tests["passed"],
                  text=f"Ran {tests['ran']} tests: {'all passed' if tests['passed'] else 'failures'}.\n{tests['output'][-800:]}")

    def _write_code(self, lab_id, files):
        if not isinstance(files, list) or not 1 <= len(files) <= 20:
            raise ValueError("the build must return 1 to 20 files")
        root = (self._workspace(lab_id) / "code").resolve()
        written = []
        for f in files:
            rel, text = str((f or {}).get("path") or ""), str((f or {}).get("content") or "")
            if not PATH_RE.match(rel) or len(text) > 40_000:
                raise ValueError(f"refused file {rel!r}: paths are relative with plain names, and files under 40 KB")
            path = (root / rel).resolve()
            if root not in path.parents:
                raise ValueError(f"refused file {rel!r}: outside the code folder")
            with self._signing(lab_id, "Write", {"file_path": f"code/{rel}", "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            self._record_file(lab_id, f"code/{rel}", path)
            written.append(rel)
        self.bus.publish("file", lab_id=lab_id)
        return written

    def _test_plan(self, lab, code):
        """(the question asked before a built product's tests run, the run, decided and signed before it starts): on
        the person's own compute when they set one; in a container when Docker is here and an API model wrote the code
        (12-09); otherwise on this computer, as the person, which a dry run's own sample code and a machine without
        Docker still do. A Claude Code engineer's build goes another way (_build_in_session), on this computer."""
        compute, lab_id = lab.get("compute") or "local", lab["id"]
        if compute != "local":
            where = describe(compute)
            return (f"Run the product's tests on {where}? Code a model wrote runs there as your user.",
                    lambda: self._signed_tests(lab_id, "autolab.tests_elsewhere", {"where": where},
                                               lambda: run_tests_elsewhere(code, compute, lab_id)))
        if lab["provider"] != "mock" and not sandbox.problem():
            return ("Run the product's tests in a Docker container? It has no network and nothing of this computer.",
                    lambda: self._signed_tests(lab_id, "autolab.tests_in_container",
                                               {"where": "a Docker container with no network"},
                                               lambda: sandbox.run_tests(code)))
        return ("Run the product's tests on this machine? The VP Engineering wrote this code; it runs as you, without a "
                "sandbox.", lambda: self._signed_tests(lab_id, "Bash", {"command": TEMPLATE_TESTS},
                                                       lambda: self._run_tests(code)))

    @staticmethod
    def _run_tests(code_dir):
        """Runs the MVP's tests isolated from this repo: -I ignores the environment and user site, -B writes no caches."""
        with tempfile.TemporaryDirectory() as home:
            try:
                proc = subprocess.run(TEMPLATE_TESTS_ARGS, cwd=code_dir, capture_output=True, text=True, timeout=120,
                                      env={"PATH": os.environ.get("PATH", ""), "HOME": home})
            except subprocess.TimeoutExpired:
                return {"ran": 0, "passed": False, "output": "The tests ran past 120 seconds and were stopped."}
        output = proc.stderr + proc.stdout
        ran = re.search(r"Ran (\d+) tests?", output)
        count = int(ran.group(1)) if ran else 0
        return {"ran": count, "passed": proc.returncode == 0 and count > 0, "output": output[-4000:]}

    def _final_report(self, lab_id):
        lab = self._lab(lab_id)
        pick = self._pick(lab_id)
        board = self._leaderboard(lab_id)
        rows = "".join(f"| {t['label']} | {t['title']} | {t['status'].replace('_', ' ')} | {fmt(t['score'])} | {t['proposer']} |\n"
                       for t in board)
        self._write(lab_id, "reports/leaderboard.md", "# Leaderboard\n\nScores computed in code against the frozen "
                    "contract.\n\n| Bet | Title | Status | Score | Proposed by |\n|---|---|---|---|---|\n" + rows)
        preds = [p for c in self.db.all("SELECT label, decision FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k", lab_id)
                 for p in (c["decision"].get("predictions") or []) if isinstance(p, dict)]
        if preds:
            self._write(lab_id, "predictions.md", "# Predictions (sealed)\n\n" + "".join(
                f"- {p.get('claim')} (by {p.get('by')}): {p.get('probability')}\n" for p in preds))
        if not pick:
            self._write(lab_id, "reports/final-report.md", "# Final report\n\nNo bet finished with a score.\n")
            return
        claims = self._evidence_for(lab_id, pick)
        last = self.db.one("SELECT decision FROM cycles WHERE lab_id = ? AND decision IS NOT NULL ORDER BY k DESC", lab_id)
        out = self._call(lab_id, "ceo", "report", org.report_prompt(lab, pick, board, claims, last and last["decision"]),
                         {"label": "Report", "pick_title": pick["title"], "pick_score": pick["score"],
                          "claim_ids": [c["id"] for c in claims[:6]]})
        text = str(out.get("report") or "")
        claimed = self._checked_claims(lab_id, self._agent(lab_id, "ceo"), out.get("claims"))
        checked, problems = citation_problems(
            text, lambda i: self.db.one("SELECT * FROM claims WHERE id = ? AND lab_id = ?", i, lab_id))
        sums, wrong = arithmetic_errors(text)
        text = text.rstrip() + "\n\n## Citation check (by code)\n" + (
            "".join(f"- {p}\n" for p in problems) if problems else
            f"Every number in the {checked} sentences that cite evidence is in the claims they cite.\n" if checked else
            "The report cites no evidence by id, so nothing in it could be checked.\n") + (
            "\n## Arithmetic check (by code)\n" + ("".join(f"- {w}\n" for w in wrong) if wrong else
                                                   f"All {sums} calculations the report states add up.\n") if sums else "")
        text += claims_md(claimed)
        self._write(lab_id, "reports/final-report.md", text)
        self._log(lab_id, self._agent(lab_id, "ceo")["id"], "output", None, title="Final report", text=text,
                  file="reports/final-report.md")

    def _workspace(self, lab_id):
        return self.data / "labs" / lab_id / "workspace"

    def _write(self, lab_id, rel, text):
        path = self._workspace(lab_id) / rel
        with self._signing(lab_id, "Write", {"file_path": rel, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self._record_file(lab_id, rel, path)
        self.bus.publish("file", lab_id=lab_id, path=rel)

    def _record_file(self, lab_id, rel, path):
        """Each file the lab writes goes into the record with its sha256, so whether a file is still the one the lab
        wrote is a fact the record settles."""
        self.db.append(lab_id, NO_RUN, f"file:{rel}", "file", {"path": rel, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})

    def _recorded_files(self, lab_id):
        """Each path's last recorded write: {path: (sha256, seq)}."""
        return {e["data"]["path"]: (e["data"]["sha256"], e["seq"])
                for e in self.db.all("SELECT seq, data FROM record WHERE lab_id = ? AND kind = 'file' ORDER BY seq", lab_id)}

    # ---------- tools and evidence ----------
    def _tool(self, lab_id, cycle, task_id, agent_id, web, tool, args):
        """A research agent's tool call, decided and signed by the stage's Tracekit run when there is one, with what it
        returned. A saved page read again is the web's word as much as the fetch was, so it is observed as untrusted."""
        name, tk_args = self._tk_action(tool, args)
        with self._signing(lab_id, name, tk_args) as signed:
            out = signed["result"] = self._tool_call(lab_id, cycle, task_id, agent_id, web, tool, args)
        if name == "autolab.read":
            self._tk_observe(lab_id, out, "autolab:saved-page", "untrusted")
        return out

    @staticmethod
    def _tk_action(tool, args):
        """The name and arguments a tool call goes to Tracekit's signer with: the web as the web, the lab's own corpus
        and briefings (dryrun://, briefing://, saved sources) as reads of its own, everything else under its own name."""
        url = str(args.get("url") or "")
        if tool == "search":
            return "WebSearch", {"query": str(args.get("query") or "")}
        # by the scheme as the web module reads it: "HTTPS://" goes out as https (12-06 review: it went to the signer
        # as a read of the lab's own, so a query it carried was never decided as one)
        if tool in ("fetch", "query_data") and urllib.parse.urlsplit(url).scheme.lower() in ("http", "https"):
            return "WebFetch", {"url": url}
        if tool in ("fetch", "query_data", "read"):
            return "autolab.read", {"source": url or str(args.get("source_id") or "")}
        return f"autolab.{tool}", args

    def _tool_call(self, lab_id, cycle, task_id, agent_id, web, tool, args):
        if tool in ("search", "fetch", "query_data", "compute") and web is None:
            raise ValueError("there is no web in a simulated market; run market_test")
        if tool == "market_test":
            return self._market_test(lab_id, cycle, task_id, agent_id, args)
        if tool == "search":
            return self._search(lab_id, agent_id, web, str(args.get("query") or ""))
        if tool == "fetch":
            src = self._fetch(lab_id, agent_id, web, str(args.get("url") or ""))
            return {"source_id": src["id"], "title": src["title"], "length": len(src["text"]), "text": src["text"][:4000]}
        if tool == "read":
            src = self.source(lab_id, str(args.get("source_id") or ""))
            start = max(0, int(args.get("offset") or 0))
            return {"source_id": src["id"], "offset": start, "length": len(src["text"]), "text": src["text"][start:start + 4000]}
        if tool == "query_data":
            return self._query_data(lab_id, cycle["k"], task_id, agent_id, web, args)
        if tool == "compute":
            return self._compute(lab_id, cycle["k"], task_id, agent_id, web, args)
        if tool == "combine":
            return self._combine(lab_id, cycle["k"], task_id, agent_id, args)
        if tool == "cite":
            return {"claim_id": self._cite(lab_id, cycle["k"], task_id, agent_id, args.get("source_id"), args.get("quote"))}
        if tool == "record_metric":
            claim = self.db.one("SELECT * FROM claims WHERE id = ? AND lab_id = ? AND type IN ('quote', 'data', 'derived', "
                                "'computed')", str(args.get("claim_id") or ""), lab_id)
            if not claim:
                raise ValueError("record_metric needs the id of a cited quote, a data claim or a combined number")
            found = [claim["value"]] if claim["type"] in ("data", "derived", "computed") else numbers(claim["content"])
            index = int(args.get("index") or 0)
            if not 0 <= index < len(found):
                raise ValueError(f"the quote holds {len(found)} numbers; index {index} is out of range")
            name = str(args.get("name") or "metric")[:60]
            cid = new_id("clm")
            self.db.insert("claims", id=cid, lab_id=lab_id, cycle=cycle["k"], task_id=task_id, agent_id=agent_id,
                           type="metric", content=f"{name} = {found[index]:g}", value=found[index],
                           basis=[{"claim_id": claim["id"]}])
            self.db.update("tasks", task_id, metric_claim=cid)
            self.bus.publish("claim", lab_id=lab_id, claim_id=cid)
            return {"claim_id": cid, "value": found[index]}
        if tool == "record_fact":
            return self._record_fact(lab_id, task_id, args)
        if tool == "add_finding":
            ids = list(dict.fromkeys(str(i) for i in (args.get("claim_ids") or [])))
            known = [i for i in ids if self.db.one("SELECT id FROM claims WHERE id = ? AND lab_id = ?", i, lab_id)]
            if len(known) < 2:  # name the bet's own claims, so a model can fix its citation in one turn
                raise ValueError("a finding must cite at least two existing claims as claim_ids; this bet's claims "
                                 f"are: {', '.join(self._claim_ids(task_id)) or 'none yet'}")
            text = str(args.get("text") or "")[:1000]
            cited = [self.db.one("SELECT type, content, value, basis FROM claims WHERE id = ?", i) for i in known]
            stray = stray_numbers(text, cited)
            _, wrong = arithmetic_errors(text)
            notes = ([f"states numbers not in its cited claims: {', '.join(stray)}"] if stray else []) + [
                f"a calculation does not add up ({w})" for w in wrong]
            note = "; ".join(notes) or None
            cid = new_id("clm")
            self.db.insert("claims", id=cid, lab_id=lab_id, cycle=cycle["k"], task_id=task_id, agent_id=agent_id,
                           type="finding", content=text, basis=[{"claim_id": i} for i in known], note=note)
            self.bus.publish("claim", lab_id=lab_id, claim_id=cid)
            return {"claim_id": cid, **({"note": note} if note else {})}
        if tool == "answer":
            return self._answer(lab_id, task_id, args)
        if tool == "complete":
            if (self.db.one("SELECT kind FROM tasks WHERE id = ?", task_id) or {}).get("kind") == "question":
                raise ValueError("a question finishes with answer, not complete")
            if web is None:
                pilot = self.db.one("SELECT * FROM claims WHERE id = ? AND task_id = ? AND type = 'metric'",
                                    str(args.get("claim_id") or ""), task_id)
                if not pilot:
                    raise ValueError("complete needs the claim_id of one of this bet's pilots")
                self.db.update("tasks", task_id, metric_claim=pilot["id"])
            task = self.db.one("SELECT * FROM tasks WHERE id = ?", task_id)
            has_finding = self.db.one("SELECT id FROM claims WHERE task_id = ? AND type = 'finding'", task_id)
            if not (has_finding and task["metric_claim"]):
                missing = [m for m, ok in (("a finding (add_finding citing two of this bet's claims)", has_finding),
                                           ("a metric", task["metric_claim"])) if not ok]
                raise ValueError(f"cannot complete yet: still needs {' and '.join(missing)}; this bet's claims are: "
                                 f"{', '.join(self._claim_ids(task_id)) or 'none yet'}")
            self._finish_task(task_id, "completed", str(args.get("summary") or "")[:800])
            return {"status": "completed"}
        if tool == "fail":
            self._finish_task(task_id, "failed", str(args.get("reason") or "")[:800])
            return {"status": "failed"}
        raise ValueError(f"unknown tool {tool}")

    def _shared_numbers(self, lab_id, task_id):
        """Numbers other bets in this lab already verified by code, newest first, so an agent builds on them instead of
        paying to find them again."""
        return self.db.all("SELECT id, type, content FROM claims WHERE lab_id = ? AND (task_id IS NULL OR task_id != ?) "
                           "AND status = 'verified' AND type IN ('data', 'derived', 'computed') ORDER BY created DESC "
                           "LIMIT 12",
                           lab_id, task_id)

    def _claim_ids(self, task_id):
        return [c["id"] for c in self.db.all("SELECT id FROM claims WHERE task_id = ? ORDER BY created", task_id)]

    def _record_fact(self, lab_id, task_id, args):
        """One field of the bet's fact sheet, from a cited quote or a data claim. Numbers are read by code, scaled from
        a month to a year when the figure is monthly, and refused outside their range; a field nobody records stays
        unknown."""
        field = str(args.get("field") or "")
        claim = self.db.one("SELECT * FROM claims WHERE id = ? AND lab_id = ? AND type IN ('quote', 'data', 'derived', "
                            "'computed')", str(args.get("claim_id") or ""), lab_id)
        if not claim:
            raise ValueError(f"record_fact needs the id of a cited quote, a data claim or a combined number; this bet's claims are: "
                             f"{', '.join(self._claim_ids(task_id)) or 'none yet'}")
        facts = dict(self.db.one("SELECT facts FROM tasks WHERE id = ?", task_id)["facts"] or {})
        if field in FACT_RANGES:
            found = [claim["value"]] if claim["type"] in ("data", "derived", "computed") else numbers(claim["content"])
            index = int(args.get("index") or 0)
            if not 0 <= index < len(found):
                raise ValueError(f"the quote holds {len(found)} numbers ({', '.join(f'{n:g}' for n in found)}); "
                                 f"index {index} is out of range")
            value = found[index] * (12 if field.endswith("_year") and args.get("per") == "month" else 1)
            lo, hi = FACT_RANGES[field]
            if not lo <= value <= hi:
                raise ValueError(f"{field} must be between {lo:g} and {hi:g}; {value:g} is outside it: check the "
                                 "index (a year or a count is not a percentage) and the unit")
            entry = {"value": value, "claim_id": claim["id"]}
            facts[field] = entry
        elif field == "comparable":
            name, outcome = str(args.get("name") or "").strip()[:80], str(args.get("outcome") or "")
            if not name or outcome not in OUTCOMES:
                raise ValueError(f"a comparable needs a name and an outcome, one of: {', '.join(OUTCOMES)}")
            entry = {"name": name, "outcome": outcome, "claim_id": claim["id"]}
            facts["comparables"] = [c for c in facts.get("comparables", []) if c["name"].lower() != name.lower()] + [entry]
        elif field == "workaround":
            entry = {"text": str(args.get("text") or "")[:300], "claim_id": claim["id"]}
            facts[field] = entry
        elif field == "trigger":
            date = str(args.get("date") or "")
            if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", date):
                raise ValueError("a trigger needs a date as YYYY-MM")
            entry = {"date": date, "text": str(args.get("text") or "")[:300], "claim_id": claim["id"]}
            facts[field] = entry
        else:
            raise ValueError(f"field must be one of: {', '.join([*FACT_RANGES, 'comparable', 'workaround', 'trigger'])}")
        self.db.update("tasks", task_id, facts=facts)
        self.bus.publish("task", lab_id=lab_id, task_id=task_id)
        return {"field": field, **entry}

    def _script_shown(self, lab_id, basis):
        """A script's code and the URLs it fetched, shown beside its number: no check on its text can prove the number
        came from the data (round 3 of the review: `sum(range(28)) - 4`), so a reader sees how it was made."""
        folder = self._workspace(lab_id)
        try:
            code = (folder / basis["script"]).read_text(encoding="utf-8")
            urls = [r["url"] for r in json.loads((folder / basis["replies"]).read_text(encoding="utf-8"))]
        except (KeyError, TypeError, ValueError, OSError):
            return {}
        return {"code": code[:4000], "urls": urls[:20], "more_urls": max(0, len(urls) - 20)}

    def _from_script(self, claim, depth=0):
        """Whether a claim's number is a script's result, or worked out from one."""
        if claim["type"] == "computed":
            return True
        ids = [i for b in claim.get("basis") or [] if isinstance(b, dict)
               for i in [b.get("claim_id"), *(b.get("claim_ids") or [])] if i]
        return depth < 4 and any(self._from_script(c, depth + 1) for c in
                                 (self.db.one("SELECT * FROM claims WHERE id = ?", i) for i in ids) if c)

    def _claim_hosts(self, claim, depth=0):
        """The publishers a claim's evidence comes from, through the claims it was computed from."""
        hosts = set()
        for b in claim.get("basis") or []:
            if not isinstance(b, dict):
                continue
            url = b.get("url")
            if not url and b.get("source_id"):
                url = (self.db.one("SELECT url FROM sources WHERE id = ?", b["source_id"]) or {}).get("url")
            if url:
                hosts.add(publisher(url))
            # a script's result: the hosts its downloads came from (12-07 review: none, so any number "agreed" with it)
            hosts |= {publisher(f"https://{h}/") for h in b.get("hosts") or [] if isinstance(h, str) and h}
            for cid in ([b.get("claim_id")] + list(b.get("claim_ids") or [])) if depth < 4 else []:
                c = self.db.one("SELECT * FROM claims WHERE id = ?", cid) if cid else None
                if c:
                    hosts |= self._claim_hosts(c, depth + 1)
        return hosts

    def load_bearing(self, task):
        """What a bet's score rests on: the claims its three strongest arguments for cite (the score is the mean of each
        side's best three, so these carry it) and the publishers they come from. A case from one publisher is fragile
        however many claims it cites (12-07).
        None for a bet the judge has not argued."""
        args = sorted([a for a in ((task.get("judge") or {}).get("arguments") or []) if isinstance(a, dict)
                       and a.get("side") == "for"], key=lambda a: -(a.get("quality") or 0))[:3]
        ids = list(dict.fromkeys(str(i) for a in args for i in (a.get("claim_ids") or [])))
        if not ids:
            return None
        claims = [c for c in (self.db.one("SELECT * FROM claims WHERE id = ?", i) for i in ids) if c]
        hosts = {h for c in claims for h in self._claim_hosts(c)}
        return {"claims": [c["id"] for c in claims], "publishers": sorted(hosts), "single_source": len(hosts) <= 1}

    @staticmethod
    def base_rate(facts):
        """The bet's chance of not shutting down, from how its comparables turned out, pulled toward BASE_PRIOR as
        if that were PRIOR_WEIGHT more companies: with no comparables it is the prior itself. Comparables that are all
        still alive leave it at the prior too: a search finds the survivors, so a list without one that shut down says
        nothing about the odds (12-06: 26 of the 28 comparables recorded on this machine were operating and none had
        shut down, so three found survivors lifted a bet's odds from 38% to 65%)."""
        comps = (facts or {}).get("comparables") or []
        alive = sum(1 for c in comps if c["outcome"] != "shut_down")
        survivors_only = bool(comps) and alive == len(comps)
        p = BASE_PRIOR if survivors_only else (alive + PRIOR_WEIGHT * BASE_PRIOR) / (len(comps) + PRIOR_WEIGHT)
        return {"p": round(p, 3), "comparables": len(comps), "alive": alive, "prior": BASE_PRIOR,
                "survivors_only": survivors_only}

    def _market_test(self, lab_id, cycle, task_id, agent_id, args):
        used = self.db.one("SELECT COUNT(*) AS n FROM claims WHERE task_id = ? AND type = 'metric'", task_id)["n"]
        if used >= SIM_PILOTS:
            raise ValueError(f"this bet has used its {SIM_PILOTS} pilots")
        problems = []
        try:  # "$1,200" or "99" as written by a person counts as a number
            price = round(float(str(args.get("price")).replace("$", "").replace(",", "").strip()), 2)
        except (TypeError, ValueError):
            price = None
            problems.append("price must be a number of dollars a month, such as 99")
        params = {"segment": args.get("segment"), "layer": args.get("layer"), "channel": args.get("channel"), "price": price}
        for key, allowed in (("segment", SEGMENTS), ("layer", LAYERS), ("channel", CHANNELS)):
            if params[key] not in allowed:
                problems.append(f"{key} must be one of: {', '.join(allowed)}")
        if problems:  # every wrong field at once, so a model fixes them in one turn
            raise ValueError("; ".join(problems))
        score, revenue = self._market(lab_id).score(params)
        cid = new_id("clm")
        self.db.insert("claims", id=cid, lab_id=lab_id, cycle=cycle["k"], task_id=task_id, agent_id=agent_id,
                       type="metric", value=score,
                       content=f"Pilot: {params['segment']}, {params['layer']}, {params['channel']}, ${price:g}/mo -> score {score:g}",
                       basis=[{"market_test": params, "revenue": round(revenue)}])
        self.bus.publish("claim", lab_id=lab_id, claim_id=cid)
        return {"claim_id": cid, "score": score}

    def _cite(self, lab_id, k, task_id, agent_id, source_id, quote):
        src = self.db.one("SELECT * FROM sources WHERE id = ? AND lab_id = ?", str(source_id or ""), lab_id)
        if not src:
            raise ValueError(f"unknown source {source_id}")
        q = norm(str(quote or ""))
        if not 20 <= len(q) <= 600:
            raise ValueError("a quote must be 20 to 600 characters")
        hits = norm(pathlib.Path(src["path"]).read_text(encoding="utf-8", errors="replace")).count(q)
        if hits != 1:
            raise ValueError("the quote is not in the source" if hits == 0 else "the quote appears more than once; quote more")
        return self._add_claim(lab_id, k, task_id, agent_id, "quote", q, [{"source_id": src["id"], "url": src["url"]}])

    def _add_claim(self, lab_id, k, task_id, agent_id, kind, content, basis, value=None):
        """A claim, once per bet: the same claim made again (cited twice, or by a bet started again after a restart)
        returns the first, so evidence is never counted twice."""
        same = self.db.one("SELECT id FROM claims WHERE lab_id = ? AND task_id IS ? AND type = ? AND content = ? AND "
                           "status = 'verified'", lab_id, task_id, kind, content)
        if same:
            return same["id"]
        cid = new_id("clm")
        self.db.insert("claims", id=cid, lab_id=lab_id, cycle=k, task_id=task_id, agent_id=agent_id, type=kind,
                       content=content, value=value, basis=basis)
        self.bus.publish("claim", lab_id=lab_id, claim_id=cid)
        return cid

    def _query_data(self, lab_id, k, task_id, agent_id, web, args):
        """A number computed by code from a public JSON or CSV dataset. The exact bytes are saved with their sha256 and
        the claim records the computation, so the Red Team, or anyone with the file, can compute it again."""
        url, how = str(args.get("url") or ""), str(args.get("measure") or "count")
        query = {"path": str(args.get("path") or ""), "filter": args.get("filter") or {}, "measure": how,
                 "field": str(args["field"]) if args.get("field") else None}
        src = self.db.one("SELECT * FROM sources WHERE lab_id = ? AND url = ? AND path LIKE '%.data'", lab_id, url)
        if src:
            raw = pathlib.Path(src["path"]).read_bytes()
        else:
            raw, _ = web.get_data(url)
            data.load(raw)  # a web page or an error message is refused before it is saved
            src = self._save_source(lab_id, url, f"Dataset {data.quoted(url, 190)}", None, raw=raw)
        out = data.compute(raw, query["path"], query["filter"], how, query["field"], url)
        digest = data.sha256(raw)
        rows = "" if out["rows_total"] is None else f"; {out['rows_matched']:,} of {out['rows_total']:,} rows matched"
        if how != "count" and out["rows_matched"] is not None and out["values_used"] < out["rows_matched"]:
            rows += f", {out['values_used']:,} of them with a number in {data.quoted(query['field'], 40)}"
        content = (f"{data.describe(query['filter'], how, query['field'], query['path'])} = {data.show(out['value'])}, "
                   f"computed by code from the public dataset at {data.quoted(url, 200)} "
                   f"(sha256 {digest[:12]}{rows})")
        cid = self._add_claim(lab_id, k, task_id, agent_id, "data", content,
                              [{"source_id": src["id"], "url": url, "sha256": digest, **query, **out}], out["value"])
        return {"claim_id": cid, "value": out["value"], "rows_total": out["rows_total"],
                "rows_matched": out["rows_matched"], "source_id": src["id"]}

    def _compute(self, lab_id, k, task_id, agent_id, web, args):
        """A number computed by a Python script the agent writes, run in a container (autolab/sandbox.py) whose one
        way out is Autolab fetching public URLs for it: each fetch decided and signed as a WebFetch, and a URL a script
        of this lab already fetched read from its saved reply instead. The script and every reply are saved with their
        sha256, so the number is worked out again from them, offline, before anyone relies on it; and it counts only
        when it comes from what was downloaded (12-07 review: `box.answer(374)` after any download was a claim)."""
        script = args.get("script")
        if not isinstance(script, str) or not script.strip():
            raise ValueError("script is the Python code to run: the standard library, box.get(url) for a public URL's "
                             "bytes, and box.answer(number, what) once at the end")
        why = sandbox.problem()
        if why:
            raise ValueError(f"{why}; use query_data")
        rel = f"compute/{new_id('job')}"
        folder = self._workspace(lab_id) / rel
        self._write(lab_id, f"{rel}/script.py", script)
        # only an index the record holds, as written: a file planted in the lab's folder is not a saved reply (12-07
        # review: a planted index and reply were read as autolab.read, so no fetch was decided or signed)
        saved, recorded = {}, self._recorded_files(lab_id)
        for earlier in sorted((self._workspace(lab_id) / "compute").glob("*/replies.json")):
            raw = earlier.read_bytes()
            if (recorded.get(str(earlier.relative_to(self._workspace(lab_id)))) or (None,))[0] == data.sha256(raw):
                for r in json.loads(raw):
                    saved.setdefault(r["url"], r)
        replies = []

        held = []

        def fetch(url):
            try:
                return fetch_one(url)
            except TracekitRefused as e:   # the run ends at the first hold, shown as this call's own (round 3 of the
                held.append(e)             # review: a script retried one held fetch 200 times, none of them seen)
                raise sandbox.Stop(str(e))

        def fetch_one(url):
            known = saved.get(url)
            if known:
                with self._signing(lab_id, "autolab.read", {"source": url}):
                    raw = (self._workspace(lab_id) / known["file"]).read_bytes()
                if data.sha256(raw) != known["sha256"]:
                    raise ValueError("the saved reply for this URL changed since it was fetched")
                entry = known
            else:
                with self._signing(lab_id, "WebFetch", {"url": url}) as signed:
                    raw, _ = web.get_data(url)
                    signed["result"] = {"bytes": len(raw), "sha256": data.sha256(raw)}
                path = folder / "replies" / f"{len(replies):04d}"
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(raw)
                entry = saved[url] = {"url": url, "sha256": data.sha256(raw), "bytes": len(raw),
                                      "file": f"{rel}/replies/{path.name}"}
            replies.append(entry)
            return raw
        out = sandbox.run(script, fetch)
        index = json.dumps(replies, indent=0)
        self._write(lab_id, f"{rel}/replies.json", index)
        # what it printed is web text the agent reads next, so Tracekit's record of where content came from sees it
        self._tk_observe(lab_id, out["printed"], "autolab:compute-output", "untrusted")
        if held:
            raise held[0]
        if out["error"]:
            raise ValueError(f"{out['error']}. It printed:\n{out['printed'][-3000:] or '(nothing)'}")
        if not replies:
            raise ValueError("a computed number rests on what its script downloads, and this one downloaded nothing: "
                             "read the data with box.get")
        blank = sandbox.run(script, lambda url: b"", image=out["image"])
        if blank["error"] is None and data.same(blank["answer"], out["answer"]):
            raise ValueError("the script gives the same number when everything it downloaded is empty, so the number "
                             "does not come from the data: compute it from what box.get returns")
        # 12-07 review: `box.answer(374 if d else 0)` passed the empty-download check; a number the script itself
        # spells out, or one in a URL it fetched, is not computed from the data (0 to 9 are everywhere in code)
        if abs(out["answer"]) >= 10 and any(data.same(n, out["answer"]) for n in
                                           sandbox.written_numbers(script, [r["url"] for r in replies])):
            raise ValueError(f"the script's text holds its own answer, {data.show(out['answer'])}, so the number is "
                             "not computed from the data: count or compute it from what box.get returns (if a "
                             "constant in the script matches it by chance, a page size, a year, write it another way)")
        value = data.tidy(out["answer"])
        hosts = sorted({urllib.parse.urlsplit(r["url"]).hostname or "" for r in replies} - {""})
        megabytes = sum(r["bytes"] for r in replies) / 1e6
        content = (f"{data.quoted(str(args.get('name') or out['what'] or 'result'), 80)} = {data.show(value)}, computed "
                   f"by a script (sha256 {data.sha256(script.encode('utf-8'))[:12]}) run in a container on "
                   f"{len(replies):,} saved downloads{' from ' + ', '.join(hosts[:3]) if hosts else ''} "
                   f"({megabytes:.1f} MB)")
        cid = self._add_claim(lab_id, k, task_id, agent_id, "computed", content,
                              [{"script": f"{rel}/script.py", "script_sha256": data.sha256(script.encode("utf-8")),
                                "replies": f"{rel}/replies.json", "replies_sha256": data.sha256(index.encode("utf-8")),
                                "downloads": len(replies), "hosts": hosts, "what": out["what"],
                                "image": out["image"]}], value)
        return {"claim_id": cid, "value": value, "what": out["what"], "downloads": len(replies),
                "printed": out["printed"][-2000:]}

    def _combine(self, lab_id, k, task_id, agent_id, args):
        """A number code computes from two verified numbers in this lab (data, metrics, or other combined numbers), so
        an agent never does arithmetic; it is worked out again from its inputs whenever a judge reads it."""
        op = str(args.get("op") or "")
        if op not in COMBINE:
            raise ValueError(f"op is one of: {', '.join(COMBINE)}")
        ids = [str(i) for i in (args.get("claim_ids") or []) if i] if isinstance(args.get("claim_ids"), list) else []
        if len(ids) != 2:
            raise ValueError("combine takes exactly two claim_ids, in order (the first divided by the second, and so on)")
        inputs = [self.db.one("SELECT * FROM claims WHERE id = ? AND lab_id = ? AND status = 'verified' AND type IN "
                              "('data', 'metric', 'derived', 'computed')", i, lab_id) for i in ids]
        if not all(inputs) or any(c["value"] is None for c in inputs):
            raise ValueError("each claim_id must be a verified data claim, metric or combined number of this lab; this "
                             f"bet's claims are: {', '.join(self._claim_ids(task_id)) or 'none yet'}")
        a, b = inputs[0]["value"], inputs[1]["value"]
        if op in ("divide", "percent_change", "percent_of") and b == 0:
            raise ValueError("the second number is 0, so it cannot divide")
        value = data.tidy(COMBINE[op][0](a, b))
        content = (f"{data.quoted(args.get('name') or 'result', 60)} = "
                   f"{COMBINE[op][1].format(a=data.show(a), b=data.show(b))} = "
                   f"{data.show(value)}, computed by code from claims {ids[0]} and {ids[1]}")
        cid = self._add_claim(lab_id, k, task_id, agent_id, "derived", content,
                              [{"claim_ids": ids, "op": op, "inputs": [a, b]}], value)
        return {"claim_id": cid, "value": value}

    def _fetch(self, lab_id, agent_id, web, url):
        known = self.db.one("SELECT * FROM sources WHERE lab_id = ? AND url = ?", lab_id, url)
        if known:
            return {**known, "text": pathlib.Path(known["path"]).read_text(encoding="utf-8", errors="replace")}
        title, text = web.fetch(url)
        return self._save_source(lab_id, url, title, text)

    def _save_source(self, lab_id, url, title, text, raw=None):
        """A page is saved as its text; a dataset (raw) byte for byte, so its sha256 can be checked again."""
        sid = new_id("src")
        folder = self.data / "labs" / lab_id / "sources"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (f"{sid}.data" if raw is not None else f"{sid}.txt")
        if raw is not None:
            path.write_bytes(raw)
            text = raw.decode("utf-8", "replace")
        else:
            path.write_text(text, encoding="utf-8")
        self.db.insert("sources", id=sid, lab_id=lab_id, url=url, title=title, path=str(path))
        self.bus.publish("source", lab_id=lab_id, source_id=sid)
        return {"id": sid, "url": url, "title": title, "text": text}

    def _web(self, lab, cycle):
        if lab["provider"] != "mock" and lab["world"] == "founder":
            return self.live_web or LiveWeb(self._searcher(lab))
        web = OfflineWeb(*((DRY_RUN_PAGES, DRY_RUN_DATA) if lab["provider"] == "mock" else ({},)))
        if cycle.get("briefing"):
            web.add(f"briefing://{cycle['label']}", f"World briefing, {cycle['label']}", cycle["briefing"])
        return web

    def _searcher(self, lab):
        """Search follows the lab's provider: Claude Code's search for a Claude Code lab, Anthropic's web search tool
        when an Anthropic key is set, Claude Code's as a fallback; otherwise a search reports that none is set up."""
        if lab["provider"] != "claude-code" and self.keys.settings("anthropic")["key"]:
            return AnthropicAPI(SEARCH_MODEL, self.keys).search
        if ClaudeCode.available():
            return claude_code_search

        def no_search(query):
            raise ValueError("no web search is set up: connect Anthropic on the Providers screen, or install Claude Code")
        return no_search

    def _provider(self, ref):
        pid, model = org.split_model(ref)
        if pid in self.providers:
            return self.providers[pid](model)
        if pid == "mock":
            return Mock(self.mock_delay)
        return make_provider(pid, model, self.keys)

    # ---------- agent calls, approvals, spend ----------
    def _call(self, lab_id, role, call, prompt, ctx):
        agent = self._agent(lab_id, role)
        return self._ask(lab_id, agent, call, self._system(agent), prompt, ctx)

    def _system(self, agent):
        return org.system_for(agent, self._skill_text(agent))

    def _skill_text(self, agent):
        wanted = set(agent.get("skills") or [])
        return "\n\n".join(f"{s['name']}: {s['description']}\n{s['body']}" for s in org.skills(self.data) if s["name"] in wanted)

    def _ask(self, lab_id, agent, call, system, prompt, ctx):
        self._check(lab_id)
        lab = self._lab(lab_id)
        provider = self._provider(agent.get("model") or lab["model"])
        ctx = {"seed": lab_id, "call": call, "role": agent["role"], "name": agent["name"], "title": agent["title"],
               "goal": lab["goal"], "playbook": lab["playbook"], "world": lab["world"], **ctx}
        run = self._run(lab) if call != "chat" else None
        started = []

        def end(state):
            if started:  # a reply that came back from the record never showed the agent working
                self.db.insert("activity", lab_id=lab_id, agent_id=agent["id"], start=started[0], end=time.time())
                self._agent_state(agent["id"], state)

        def reply(ask, key):
            """One reply from the provider. Each try holds its own budget: a retry once reused the first one past the
            gate, so a $1.00 cap spent $2.00 unasked (Lean: askAsWritten_breaks_cap). A busy or unreachable service is
            tried again. The charge and the record of the reply are written together."""
            for failed in range(len(RETRY_DELAYS) + 1):
                try:
                    budget = self._hold(lab_id, agent["id"], CALL_HOLD)
                except Stopped:
                    end("idle")
                    raise
                if not started:
                    self._agent_state(agent["id"], "running")
                    started.append(time.time())
                try:
                    with self._signing(lab_id, "autolab.model", {"role": agent["role"], "call": call}):
                        text, cost = provider.complete(system, ask, budget, ctx)
                except ProviderError as e:
                    self._settle(lab_id, agent["id"], budget, e.cost)  # a failed call can still have cost something
                    if not try_again(e, failed):
                        end("error")
                        self._log(lab_id, agent["id"], "error", None, title=f"{agent['name']} could not answer",
                                  text=str(e))
                        raise
                    self._log(lab_id, agent["id"], "system", None, title=f"{agent['name']}'s call failed; trying again",
                              text=f"{e} Trying again in {RETRY_DELAYS[failed]} s ({failed + 1} of {len(RETRY_DELAYS)}).")
                    try:
                        self._pause(lab_id, RETRY_DELAYS[failed])
                    except Stopped:
                        end("idle")
                        raise
                    continue
                except BaseException:
                    self._settle(lab_id, agent["id"], budget, None)
                    raise
                record = (lambda: self.db.append(lab_id, run, key, "answer",
                                                 {"role": agent["role"], "call": call, "text": text}, cost)) if key else None
                self._settle(lab_id, agent["id"], budget, cost, then=record)
                return text, cost

        problem = None
        for _ in range(2):
            ask = prompt if problem is None else f"{prompt}\n\nYour last reply could not be used ({problem}). Reply with the JSON object only."
            key = self._key(lab_id, run, "answer", agent["role"], call, system, ask) if run else None
            hit = self.db.recorded(lab_id, run, key) if key else None
            if hit:  # answered before a restart, and paid for then
                text = hit["data"]["text"]
            else:
                text, cost = reply(ask, key)
                if cost >= COSTLY_CALL:  # 12-04: one research turn ran 578 s and most of a bet's $1.92; nothing said why
                    usage = getattr(provider, "last_usage", None) or {}
                    self._log(lab_id, agent["id"], "system", None, title="Costly model call",
                              text=f"{agent['name']} spent ${cost:.2f} on one call ({call}), "
                                   f"{time.time() - started[0]:.0f} s: {usage.get('output_tokens', 'unknown')} output "
                                   f"tokens, {usage.get('cache_read_input_tokens', 'unknown')} cached input tokens.",
                              data={"cost": cost, "usage": usage})
            try:
                out = turn_reply(text) if call in ("question_turn", "idea_turn") else parse_json(text)
                end("idle")
                return out
            except ValueError as e:
                problem = str(e)
        end("error")
        raise RuntimeError(f"{agent['name']} gave no usable JSON: {problem}")

    def _pause(self, lab_id, seconds):
        """Waits, looking every second for the person stopping the lab."""
        end = time.time() + seconds
        while time.time() < end:
            self._check(lab_id)
            time.sleep(min(1.0, max(0.0, end - time.time())))
        self._check(lab_id)

    def _hold(self, lab_id, agent_id, most):
        """Before anything that spends: hold this call's budget, at most `most`, out of the room left under the cap,
        so calls running at the same time can't together pass it (three calls on a $1.00 cap were each given $1.00).
        With no room, wait while other calls are in flight, since they may leave some; once none are, ask the person,
        one question at a time. Returns the budget in dollars; _settle releases it."""
        while True:
            with self.room:
                lab = self._lab(lab_id)
                if lab["status"] == "stopping":
                    raise Stopped()
                held = self.held.get(lab_id, 0)
                left = sim.cents(lab["spend_cap"]) - sim.cents(lab["spent"]) - held
                if lab["provider"] == "mock" or left > sim.cents(CALL_RESERVE):
                    budget = min(max(left, sim.cents(CALL_RESERVE)), sim.cents(most))
                    self.held[lab_id] = held + budget
                    return budget / 100
                if held or lab_id in self.asking:
                    self.room.wait(1.0)  # woken when a call settles or the question is answered; a stop is seen in 1 s
                    continue
                self.asking.add(lab_id)
            try:
                self._spend_gate(lab_id, agent_id)
            finally:
                with self.room:
                    self.asking.discard(lab_id)
                    self.room.notify_all()

    def _settle(self, lab_id, agent_id, budget, cost, turn=True, then=None):
        """Releases a budget _hold gave and charges what the call cost (None: it failed and charged nothing). `then`
        records the result in the same transaction, so a crash can't leave a reply paid for but not recorded (it
        would be paid for again on resume) or recorded but not paid for."""
        with self.room:
            self.held[lab_id] -= sim.cents(budget)
            with self.db.transaction():
                if cost is not None:
                    self.db.execute("UPDATE labs SET spent = spent + ? WHERE id = ?", cost, lab_id)
                    self.db.execute("UPDATE agents SET turns = turns + ?, spent = spent + ? WHERE id = ?", int(turn),
                                    cost, agent_id)
                if then:
                    then()
            self.room.notify_all()

    def _no_room(self, lab):
        """True once CALL_RESERVE or less is left under the cap. In whole cents, as the Lean model's gateAsks: in float
        dollars, $3.34 spent of $3.39 passed while $4.95 of $5.00 asked."""
        return lab["provider"] != "mock" and sim.cents(lab["spent"]) >= sim.cents(lab["spend_cap"]) - sim.cents(CALL_RESERVE)

    def _search(self, lab_id, agent_id, web, query):
        """A web search is paid for like a model call, so it holds its budget first."""
        budget, costs = self._hold(lab_id, agent_id, SEARCH_HOLD), []
        try:
            return web.search(query, charge=costs.append)
        except ProviderError as e:
            if e.cost:
                costs.append(e.cost)
            raise
        finally:
            self._settle(lab_id, agent_id, budget, sum(costs) if costs else None, turn=False)

    def _spend_gate(self, lab_id, agent_id):
        lab = self._lab(lab_id)
        if not self._no_room(lab):
            return
        answer = self._approval(lab_id, agent_id, "spend",
                                f"The lab has spent ${lab['spent']:.2f} of its ${lab['spend_cap']:.2f} cap. Raise the cap?",
                                ["Raise by $5", "Stop the lab"])
        if answer == "Stop the lab":
            self._set_lab(lab_id, status="stopping")
            raise Stopped()
        self.db.execute("UPDATE labs SET spend_cap = spend_cap + 5 WHERE id = ?", lab_id)

    def _approval(self, lab_id, agent_id, kind, question, options):
        """Asks the person and waits for the answer. In a resumable run the answer is recorded, and a resumed run gets
        it back instead of asking again; a question about money ("spend") is always asked."""
        run = self._run(self._lab(lab_id)) if kind != "spend" else None
        key = self._key(lab_id, run, "approval", agent_id, kind, question, options) if run else None
        hit = self.db.recorded(lab_id, run, key) if key else None
        if hit:
            return hit["data"]["answer"]
        with self._signing(lab_id, "autolab.approval", {"kind": kind, "question": question}) as signed:
            answer = signed["result"] = self._ask_person(lab_id, agent_id, kind, question, options)
        if key:
            self.db.append(lab_id, run, key, "approval", {"kind": kind, "question": question, "answer": answer})
        return answer

    def _ask_person(self, lab_id, agent_id, kind, question, options):
        aid = new_id("apr")
        gate = threading.Event()
        self.gates[aid] = gate
        self.db.insert("approvals", id=aid, lab_id=lab_id, agent_id=agent_id, kind=kind, question=question,
                       options=options, status="pending")
        self._set_lab(lab_id, status="needs_input")
        self.bus.publish("approval", lab_id=lab_id, approval_id=aid)
        while not gate.wait(1.0):
            pass
        self.gates.pop(aid, None)
        ap = self.db.one("SELECT * FROM approvals WHERE id = ?", aid)
        if ap["status"] != "answered":
            raise Stopped()
        self._set_lab(lab_id, status="running")
        return ap["answer"]

    def _notes(self, lab_id):
        ceo = self._agent(lab_id, "ceo")
        rows = self.db.all("SELECT * FROM inbox WHERE agent_id = ? AND delivered = 0 ORDER BY created", ceo["id"])
        for r in rows:
            self.db.update("inbox", r["id"], delivered=1)
        return "\n".join(f"- {r['text']}" for r in rows)

    # ---------- state helpers ----------
    def _check(self, lab_id):
        if self._lab(lab_id)["status"] == "stopping":
            raise Stopped()

    def _lab(self, lab_id):
        lab = self.db.one("SELECT * FROM labs WHERE id = ?", lab_id)
        if not lab:
            raise KeyError(lab_id)
        return lab

    def _agent(self, lab_id, role):
        return self.db.one("SELECT * FROM agents WHERE lab_id = ? AND role = ?", lab_id, role)

    def _set_lab(self, lab_id, **fields):
        self.db.update("labs", lab_id, **fields)
        self.bus.publish("lab", lab_id=lab_id)

    def _step(self, cycle_id, step, **fields):
        self.db.update("cycles", cycle_id, step=step, **fields)
        cyc = self.db.one("SELECT lab_id FROM cycles WHERE id = ?", cycle_id)
        self.bus.publish("cycle", lab_id=cyc["lab_id"], cycle_id=cycle_id, step=step)

    def _agent_state(self, agent_id, state):
        self.db.update("agents", agent_id, state=state)
        agent = self.db.one("SELECT lab_id FROM agents WHERE id = ?", agent_id)
        self.bus.publish("agent", lab_id=agent["lab_id"], agent_id=agent_id, state=state)

    def _finish_task(self, task_id, status, summary):
        task = self.db.one("SELECT * FROM tasks WHERE id = ?", task_id)
        if task and task["status"] not in FINAL:
            self.db.update("tasks", task_id, status=status, summary=summary)
            self.bus.publish("task", lab_id=task["lab_id"], task_id=task_id)

    def _log(self, lab_id, agent_id, kind, cycle=None, **body):
        def write():
            return str(self.db.insert("timeline", lab_id=lab_id, agent_id=agent_id or "lab", cycle=cycle, kind=kind,
                                      body=body))

        lab = self.db.one("SELECT run, resume FROM labs WHERE id = ?", lab_id)
        run = self._run(lab) if lab and kind != "user" else None  # the person's own words are never replayed
        if run:  # a resumed run writes each line once: the replay finds the line it wrote before the restart
            seq, new = self.db.journal(f"log:{lab_id}:{run}:{self._key(lab_id, run, 'log', agent_id, kind, cycle, body)}",
                                       write)
            if not new:
                return
        else:
            seq = write()
        self.bus.publish("timeline", lab_id=lab_id, seq=int(seq))
