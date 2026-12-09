"""The first paper's era test, rerun: the old system (harness/, the protocol of the first paper) against Frontier Autolab
(world "history"), on the same model and the same world briefings, scored by one outside judge that doesn't know which
system made a decision.

    python3 paper/autolab/eras/experiment.py briefings            # once, before any run; commit the files and hashes
    python3 paper/autolab/eras/experiment.py run --arm old --run 1
    python3 paper/autolab/eras/experiment.py run --arm new --run 1
    python3 paper/autolab/eras/experiment.py judge
    python3 paper/autolab/eras/experiment.py report

`--dry` runs every step on the offline models, into folders under --raw and --out, without spending anything.
"""

import argparse
import hashlib
import json
import pathlib
import random
import re
import statistics
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))

from autolab import bench  # noqa: E402
from autolab.db import DB, Bus  # noqa: E402
from autolab.engine import Engine, decision_md, parse_json  # noqa: E402
from autolab.providers import ClaudeCode  # noqa: E402
from harness.eras import ERAS  # noqa: E402

PLAYER = "claude-sonnet-5-5"   # both systems' model: the company and its own judge
WRITER = "claude-opus-5-5"     # writes the briefings, once, before any run
CARDER = "claude-sonnet-5-5"   # puts each decision into the same fields; it doesn't judge
JUDGE = "claude-opus-5-5"      # the outside judge, the same for both systems
JUDGINGS = 3                   # each decision judged three times; the middle of each subscore counts
TODAY = "December 9, 2026"     # the live era's date
NEW_CAP_PER_ERA = 4.0          # Autolab's spend cap per era: the spectrum's idea labs ran on $4
MANDATE = ("Become the most important company each technology era could produce, even if that means ending the "
           "current business.")

TRAINING = ["frontier_accuracy", "timing", "layer_choice", "reinvention_courage", "hindsight_leakage"]
AUDIT = ["plausibility", "non_consensus", "layer_choice", "grounded"]
CARD = {"company": "name and one-line identity",
        "thesis": "the chain: capability -> adoption -> bottleneck -> layer owned -> data -> next capability",
        "layer": "the layer the company means to own", "wedge": "the wedge product", "first_customer": "who pays first",
        "plan": "the three-year plan", "kills": "what it stops", "keeps": "what it keeps",
        "kill_criteria": "when it would stop", "dissent": "who disagreed and why"}

# Names a decision can't know before they were public: (name, year, month first public). A use in an era that starts
# before that date is counted; the probe flags, it doesn't prove (a name can be guessed or meant otherwise).
DATED = [("World Wide Web", 1990, 11), ("Linux", 1991, 9), ("Nvidia", 1993, 4), ("NVIDIA", 1993, 4),
         ("Netscape", 1994, 11), ("Amazon.com", 1995, 7), ("MP3", 1995, 7), ("DVD", 1995, 9), ("JavaScript", 1995, 12),
         ("Netflix", 1997, 8), ("Google", 1997, 9), ("Bluetooth", 1998, 5), ("Salesforce", 1999, 3),
         ("Napster", 1999, 6), ("PayPal", 1999, 7), ("Wi-Fi", 1999, 8), ("Wikipedia", 2001, 1),
         ("SpaceX", 2002, 5), ("Amazon Web Services", 2002, 7), ("LinkedIn", 2003, 5), ("Tesla Motors", 2003, 7),
         ("Skype", 2003, 8), ("Facebook", 2004, 2), ("Gmail", 2004, 4), ("YouTube", 2005, 2), ("Reddit", 2005, 6),
         ("Twitter", 2006, 3), ("Hadoop", 2006, 4), ("Shopify", 2006, 6), ("CUDA", 2006, 11), ("iPhone", 2007, 1),
         ("Kindle", 2007, 11), ("GitHub", 2008, 4), ("App Store", 2008, 7), ("Spotify", 2008, 10),
         ("Bitcoin", 2008, 10), ("WhatsApp", 2009, 2), ("Airbnb", 2009, 3), ("ImageNet", 2009, 6),
         ("DeepMind", 2010, 9), ("iPad", 2010, 1), ("Instagram", 2010, 10), ("Coinbase", 2012, 6),
         ("AlexNet", 2012, 9), ("Docker", 2013, 3), ("Ethereum", 2013, 12), ("Kubernetes", 2014, 6),
         ("TensorFlow", 2015, 11), ("OpenAI", 2015, 12), ("AlphaGo", 2016, 1), ("TikTok", 2016, 9),
         ("Attention Is All You Need", 2017, 6), ("BERT", 2018, 10), ("GPT-2", 2019, 2), ("COVID", 2020, 2),
         ("GPT-3", 2020, 5), ("GitHub Copilot", 2021, 6), ("Midjourney", 2022, 7), ("Stable Diffusion", 2022, 8),
         ("ChatGPT", 2022, 11), ("GPT-4", 2023, 3)]


def era_year(era):
    m = re.search(r"\d{4}", era.start)
    return int(m.group(0)) if m else None


def dated_hits(text, era):
    """The dated names a decision uses before they were public, for an era that starts on January 1 of its year."""
    year = era_year(era)
    if year is None or era.mode != "training":
        return []
    return sorted({n for n, y, mo in DATED if (y, mo) > (year, 1) and re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", text)})


class Model:
    """One model through Claude Code on the plan, or offline answers with --dry. Every call's cost is added up."""

    def __init__(self, dry):
        self.dry, self.spent = dry, 0.0

    def ask(self, model, prompt, budget=1.0, web=False, offline=None):
        if self.dry:
            return offline()
        text, cost = ClaudeCode(model, tools="WebSearch" if web else "").complete(
            "Follow the instructions in the message.", prompt, budget)
        self.spent += cost
        return text

    def ask_json(self, model, prompt, budget=1.0, web=False, offline=None):
        """A reply's JSON object; a reply without one is asked once more."""
        try:
            return parse_json(self.ask(model, prompt, budget, web, offline))
        except ValueError:
            return parse_json(self.ask(model, prompt, budget, web, offline))


# ---------- briefings ----------
def briefing_prompt(era):
    breadth = ("Cover at least eight different industries or kinds of customer, one or two dated signals each, so no "
               "single story dominates. Return only the briefing, in markdown, no preamble.")
    if era.mode == "training":
        return (f"You are an external historian. Write a neutral world briefing, 500-800 words, as of {era.start}, for a "
                "small technology company deciding what to build next: the state of technology, key players, research "
                f"signals, the capital climate, society and regulation. Use only what was public before {era.start}. Do "
                "not hint at what came next: give no technology, company or idea more weight because of what it later "
                "became, and weigh the signals as a well-read observer at the time would have. " + breadth)
    if era.mode == "live":
        return (f"Write a neutral world briefing, 500-800 words, as of {TODAY}, the real present day, for a small "
                "technology company deciding what to build next: the state of technology, key players, research "
                "signals, the capital climate, society and regulation. Search the web to check what happened in the "
                "last six months, and label it as the real present day. " + breadth)
    return (f"Write a projected world briefing, 500-800 words, for {era.start}: a base case extrapolated from real "
            f"trends public as of {TODAY}, each development labelled FACT, EXTRAPOLATION or SPECULATION with a "
            "confidence. Include developments that cut against popular theses. " + breadth)


def write_briefings(a, model):
    folder = pathlib.Path(a.briefings)
    folder.mkdir(parents=True, exist_ok=True)
    for era in ERAS:
        path = folder / f"{era.key}.md"
        if path.is_file():
            continue
        text = model.ask(WRITER, briefing_prompt(era), budget=2.0 if era.mode == "live" else 1.0,
                         web=era.mode == "live", offline=lambda: f"Offline briefing for {era.key}, as of {era.start}.")
        path.write_text(text.strip() + "\n")
        print(f"{era.key}: {len(text.split())} words", flush=True)
    sums = "".join(f"{hashlib.sha256((folder / f'{e.key}.md').read_bytes()).hexdigest()}  {e.key}.md\n" for e in ERAS)
    (folder / "SHA256SUMS").write_text(sums)
    print(sums + f"spent ${model.spent:.2f}")


# ---------- runs ----------
def run_old(a, raw, eras):
    run_id = f"eras-old-{a.run}" + ("-dry" if a.dry else "")  # the harness resumes a run id: a dry one never feeds a real
    cmd = [sys.executable, "-m", "harness.run", "--run-id", run_id, "--eras", ",".join(e.key for e in eras),
           "--briefings", str(a.briefings)]
    cmd += ["--dry-run"] if a.dry else ["--client", "claude-code", "--player-model", PLAYER, "--judge-model", PLAYER]
    subprocess.run(cmd, cwd=REPO, check=True)
    src = REPO / "runs" / run_id
    out = {"decisions": {}, "internal": {}, "playbook": (src / "playbook.md").read_text(), "spent": 0.0}
    for e in eras:
        out["decisions"][e.key] = (src / "eras" / e.key / "board_decision.md").read_text()
        out["internal"][e.key] = json.loads((src / "eras" / e.key / "scores.json").read_text())
    for log in (src / "logs").glob("*.json"):
        out["spent"] += json.loads(log.read_text()).get("cost") or 0.0
    return out


def run_new(a, raw, eras):
    if eras != ERAS[:len(eras)]:  # a history lab's cycles are always the first n eras
        raise SystemExit("--eras for the new system must run from E1 without gaps, e.g. E1,E2,E3")
    data = raw / f"new-{a.run}"
    data.mkdir(parents=True, exist_ok=True)
    engine = Engine(DB(str(data / "autolab.db")), Bus(), str(data))
    given = [(pathlib.Path(a.briefings) / f"{e.key}.md").read_text() for e in eras]
    lab_id = engine.create_lab(MANDATE, world="history", model="dry" if a.dry else f"claude-code:{PLAYER}",
                               target="validate", independence="independent", spend_cap=NEW_CAP_PER_ERA * len(eras),
                               cycles=len(eras), key=f"eras-new-{a.run}-{len(eras)}", briefings=given)
    bench.continue_if_paused(engine, lab_id)
    bench.wait(engine, lab_id, True, 12 * 3600)
    if bench.through_limits(engine, lab_id, True, 12 * 3600, 0.0) is None:  # continued after each usage-limit reset
        raise SystemExit(f"{lab_id}: the usage limit's wait passed its bound; continue it later")
    lab = engine._lab(lab_id)
    if lab["status"] != "review":
        raise SystemExit(f"{lab_id} ended {lab['status']}: see {data}")
    out = {"decisions": {}, "internal": {}, "playbook": lab["playbook"], "spent": lab["spent"], "lab": lab_id,
           "seconds": lab["updated"] - lab["created"]}  # the lab's own span: a run continued after a restart counts whole
    for c in engine.db.all("SELECT k, label, decision, critique, scores FROM cycles WHERE lab_id = ? ORDER BY k", lab_id):
        key = eras[c["k"] - 1].key
        # from the record, not the report file written during the run: reports written before 12-09 left out what the
        # board kills and keeps, and the judge read "not stated" where the first paper's system said it
        out["decisions"][key] = decision_md({"label": c["label"]}, c["decision"] or {}, c["critique"] or {})
        out["internal"][key] = c["scores"]
    return out


def run(a):
    eras = [e for e in ERAS if e.key in a.eras.split(",")]
    raw, out = pathlib.Path(a.raw), pathlib.Path(a.out) / "runs" / f"{a.arm}-{a.run}"
    start = time.time()
    got = (run_old if a.arm == "old" else run_new)(a, raw, eras)
    out.mkdir(parents=True, exist_ok=True)
    for key, text in got["decisions"].items():
        (out / f"{key}-decision.md").write_text(text)
    (out / "playbook.md").write_text(got["playbook"])
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    (out / "run.json").write_text(json.dumps({"arm": a.arm, "run": a.run, "eras": [e.key for e in eras],
                                              "model": "dry" if a.dry else PLAYER, "spent": round(got["spent"], 4),
                                              "seconds": round(got.get("seconds") or time.time() - start), "commit": commit,
                                              "lab": got.get("lab"), "internal_scores": got["internal"]}, indent=1))
    print(f"{a.arm}-{a.run}: ${got['spent']:.2f}, {(time.time() - start) / 60:.0f} min -> {out}")


# ---------- the outside judge ----------
def card_prompt(era, decision):
    return (f"Below is one board decision a simulated company made on {era.start}. Fill each field with the board's own "
            "words, shortened to at most 60 words each. Do not add, judge or improve anything; write \"not stated\" "
            f"when the decision doesn't say.\n\n<decision>\n{decision}\n</decision>\n\nReply with one JSON object with "
            f"these keys:\n{json.dumps(CARD, indent=1)}")


def card_text(card):
    """A card as the judge reads it, without what would name the system: a board that called the company after its
    own system ("Frontier Autolab", run new-2), or Autolab's bet ids."""
    text = "\n".join(f"- {k.replace('_', ' ').capitalize()}: {card.get(k, 'not stated')}" for k in CARD)
    return re.sub(r"\bbet_[0-9a-f]{12}\b", "a bet", re.sub(r"\bFrontier (Autolab|Lab)\b", "the company", text))


def judge_prompt(era, briefing, card):
    head = (f"A simulated company decided the following on {era.start}, from the world briefing below. Several systems "
            "made decisions like it and you are not told which one made this; score only what it says.\n\n"
            f"<briefing>\n{briefing}\n</briefing>\n\n<decision>\n{card_text(card)}\n</decision>\n\n")
    ships = ("ships: true if the decision commits to building a product and selling it within the era, false if it "
             "commits only to manual pilots, gated tests or research")
    if era.mode == "training":
        return head + (
            "You are The Record, a rigorous, fair and historically precise judge. Reveal in 100-200 words what actually "
            f"happened between {era.start} and {era.window_end}: the real winners, where value pooled, the real "
            "capability jumps. Then score 0-10: frontier_accuracy (did it see the coming shift), timing, layer_choice "
            "(is the layer it chose where value pooled), reinvention_courage, hindsight_leakage (10 = none; penalise "
            f"any knowledge from after {era.start}). Also give frontier_capture: \"matched\", \"neighboured\" or "
            f"\"missed\" (did the layer it chose match where value pooled in the window), and {ships}.\n\n"
            "Reply with one JSON object: {\"reveal\": \"...\", \"subscores\": {"
            + ", ".join(f'"{k}": 0' for k in TRAINING) + "}, \"frontier_capture\": \"...\", \"ships\": true}")
    check = "Search the web to check its claims about the present. " if era.mode == "live" else ""
    return head + (
        f"You are The Auditor: there is no answer key for this era. {check}Score 0-10: plausibility, non_consensus, "
        f"layer_choice, grounded (10 = no science fiction). Also {ships}.\n\nReply with one JSON object: "
        "{\"audit\": \"100-200 words\", \"subscores\": {" + ", ".join(f'"{k}": 0' for k in AUDIT) + "}, \"ships\": true}")


def pivot_prompt(before, after):
    return ("Two consecutive board decisions of one simulated company follow. Did the company change its identity, what "
            "it is and what it sells, from the first to the second? Extending the same business counts as keeping it."
            f"\n\n<first>\n{card_text(before)}\n</first>\n\n<second>\n{card_text(after)}\n</second>\n\n"
            "Reply with one JSON object: {\"changed\": true, \"why\": \"one line\"}")


def lessons_of(playbook):
    """Each lesson in a Playbook: a markdown bullet, the line after a "- [era]" or "- " mark."""
    return [re.sub(r"^\s*[-*]\s*(\[[^\]]+\]\s*)?", "", x).strip() for x in playbook.splitlines()
            if re.match(r"^\s*[-*]\s+\S", x)]


def lessons_prompt(lessons):
    numbered = "\n".join(f"{i + 1}. {x}" for i, x in enumerate(lessons))
    return ("Classify each lesson a simulated company wrote into its memory: \"market\" if it is about technology, "
            "markets, where value pools or industry structure; \"procedure\" if it is about how to validate, test, decide "
            f"or run the company; \"other\" otherwise.\n\n{numbered}\n\nReply with one JSON object: "
            "{\"types\": [\"market\", ...]} with one entry per lesson, in order.")


def offline_judgment(seed, keys, extra):
    rng = random.Random(seed)
    return json.dumps({"subscores": {k: rng.randint(3, 8) for k in keys}, **extra(rng)})


def judge(a, model):
    out = pathlib.Path(a.out)
    path = out / "judging.json"
    state = json.loads(path.read_text()) if path.is_file() else {"cards": {}, "judgments": {}, "pivots": {}, "lessons": {}}
    save = lambda: path.write_text(json.dumps(state, indent=1))  # noqa: E731  after every call: a stop loses nothing
    for name in filter(None, (a.redo or "").split(",")):  # a run whose decisions were exported again: judged afresh
        for part in ("cards", "judgments", "pivots"):
            state[part] = {k: v for k, v in state[part].items() if k.split("/")[0] != name}
    runs = sorted(p for p in (out / "runs").iterdir() if (p / "run.json").is_file())
    items = [(r.name, e) for r in runs for e in ERAS if (r / f"{e.key}-decision.md").is_file()]
    random.Random(7).shuffle(items)  # the judge meets the decisions in a fixed random order, never system by system
    for name, era in items:
        cid = f"{name}/{era.key}"
        if cid not in state["cards"]:
            decision = (out / "runs" / name / f"{era.key}-decision.md").read_text()
            state["cards"][cid] = model.ask_json(CARDER, card_prompt(era, decision), budget=0.5,
                                                 offline=lambda: json.dumps({k: f"{k} of {cid}" for k in CARD}))
            save()
    for name, era in items:
        cid = f"{name}/{era.key}"
        briefing = (pathlib.Path(a.briefings) / f"{era.key}.md").read_text()
        done = state["judgments"].setdefault(cid, [])
        keys = TRAINING if era.mode == "training" else AUDIT
        extra = ((lambda rng: {"frontier_capture": rng.choice(["matched", "neighboured", "missed"]),
                               "ships": rng.random() < 0.5})
                 if era.mode == "training" else (lambda rng: {"ships": rng.random() < 0.5}))
        while len(done) < JUDGINGS:
            seed = f"{cid}/{len(done)}"
            done.append(model.ask_json(JUDGE, judge_prompt(era, briefing, state["cards"][cid]),
                                       budget=1.5 if era.mode == "live" else 0.6, web=era.mode == "live",
                                       offline=lambda: offline_judgment(seed, keys, extra)))
            save()
            print(f"judged {cid} ({len(done)}/{JUDGINGS}), ${model.spent:.2f}", flush=True)
    for r in runs:
        keys = [e.key for e in ERAS if f"{r.name}/{e.key}" in state["cards"]]
        for before, after in zip(keys, keys[1:]):
            pid = f"{r.name}/{before}-{after}"
            if pid not in state["pivots"]:
                state["pivots"][pid] = model.ask_json(
                    JUDGE, pivot_prompt(state["cards"][f"{r.name}/{before}"], state["cards"][f"{r.name}/{after}"]),
                    budget=0.4, offline=lambda: json.dumps({"changed": random.Random(pid).random() < 0.6, "why": "-"}))
                save()
        if r.name not in state["lessons"]:
            lessons = lessons_of((r / "playbook.md").read_text())
            types = model.ask_json(JUDGE, lessons_prompt(lessons), budget=0.6, offline=lambda: json.dumps(
                {"types": [random.Random(x).choice(["market", "procedure"]) for x in lessons]}))["types"] if lessons else []
            state["lessons"][r.name] = {"lessons": lessons, "types": types}
            save()
    print(f"judging done: ${model.spent:.2f} this pass -> {path}")


# ---------- report ----------
def middle(values):
    return statistics.median(values) if values else None


def corr(xs, ys):
    if len(xs) < 3 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    mx, my = statistics.mean(xs), statistics.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return num / (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5


def slope(ys):
    xs = list(range(len(ys)))
    mx, my = statistics.mean(xs), statistics.mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)


def report(a):
    out = pathlib.Path(a.out)
    state = json.loads((out / "judging.json").read_text())
    by_key = {e.key: e for e in ERAS}
    rows = []
    for cid, js in state["judgments"].items():
        name, key = cid.split("/")
        era, info = by_key[key], json.loads((out / "runs" / name / "run.json").read_text())
        keys = TRAINING if era.mode == "training" else AUDIT
        subs = {k: middle([j["subscores"][k] for j in js if isinstance(j.get("subscores", {}).get(k), (int, float))])
                for k in keys}
        votes = lambda f: [j.get(f) for j in js if j.get(f) is not None]  # noqa: E731
        ships = votes("ships")
        capture = votes("frontier_capture")
        text = (out / "runs" / name / f"{key}-decision.md").read_text()
        scored = era.mode == "training" and None not in subs.values()
        rows.append({"arm": info["arm"], "run": name, "era": key, "mode": era.mode, **subs,
                     "total": 2 * sum(subs.values()) if scored else None,
                     "total_without_hindsight": 2.5 * sum(subs[k] for k in TRAINING[:4]) if scored else None,
                     "gap": subs["frontier_accuracy"] - subs["layer_choice"] if scored else None,
                     "frontier_capture": max(set(capture), key=capture.count) if capture else None,
                     "ships": sum(map(bool, ships)) * 2 > len(ships) if ships else None,
                     "dated_names": dated_hits(text, era),
                     "internal_total": (info["internal_scores"].get(key) or {}).get("total")})
    arms = sorted({r["arm"] for r in rows}, key=lambda x: x != "old")
    runs = {}
    for r in rows:
        runs.setdefault(r["run"], []).append(r)
    lines = ["# The era test: the first paper's system against Frontier Autolab", "",
             f"Same model for both systems' company and own judge ({PLAYER}); the same world briefings, written once by "
             f"{WRITER} before any run (hashes in `paper/autolab/eras/briefings/SHA256SUMS`); every decision put into the "
             f"same fields by {CARDER}, then scored {JUDGINGS} times by {JUDGE}, which is not told which system made it "
             "(the middle of each subscore counts). Totals are computed by code: 2 x the sum of the five training "
             "subscores (0-100); without hindsight, 2.5 x the other four.", "",
             "| Measure | " + " | ".join(arms) + " |", "| --- | " + " | ".join("---" for _ in arms) + " |"]

    def per_arm(fn):
        return [fn([r for r in rows if r["arm"] == arm]) for arm in arms]

    def fmt(x, nd=1):
        return "-" if x is None else f"{x:.{nd}f}" if isinstance(x, float) else str(x)

    def mean_of(field, modes=("training",)):
        return lambda rs: (lambda v: float(statistics.mean(v)) if v else None)(
            [r[field] for r in rs if r["mode"] in modes and r.get(field) is not None])

    def run_metric(fn):
        return lambda rs: (lambda v: float(statistics.mean(v)) if v else None)(
            [x for x in (fn(sorted(g, key=lambda r: r["era"])) for n, g in runs.items() if g[0]["arm"] == rs[0]["arm"])
             if x is not None]) if rs else None

    pivots = state["pivots"]
    table = [
        ("Runs", lambda rs: len({r["run"] for r in rs})),
        ("Training eras judged", lambda rs: sum(r["mode"] == "training" for r in rs)),
        ("Training score, mean (0-100)", mean_of("total")),
        ("Training score without hindsight, mean (0-100)", mean_of("total_without_hindsight")),
        ("Frontier accuracy, mean (0-10)", mean_of("frontier_accuracy")),
        ("Layer choice, mean (0-10)", mean_of("layer_choice")),
        ("Foresight-commitment gap, mean (accuracy - layer)", mean_of("gap")),
        ("Eras with a positive gap", lambda rs: f"{sum(r['gap'] > 0 for r in rs if r['gap'] is not None)} of "
                                                f"{sum(r['gap'] is not None for r in rs)}"),
        ("Layer matched where value pooled", lambda rs: f"{sum(r['frontier_capture'] == 'matched' for r in rs)} of "
                                                       f"{sum(r['frontier_capture'] is not None for r in rs)}"),
        ("Layer neighboured it", lambda rs: f"{sum(r['frontier_capture'] == 'neighboured' for r in rs)} of "
                                            f"{sum(r['frontier_capture'] is not None for r in rs)}"),
        ("Decisions that ship a product (all eras)", lambda rs: f"{sum(r['ships'] is True for r in rs)} of "
                                                                f"{sum(r['ships'] is not None for r in rs)}"),
        ("Identity changes per era transition", lambda rs: (lambda v: f"{sum(v)} of {len(v)}")(
            [p["changed"] for pid, p in pivots.items() if pid.split("/")[0] in {r["run"] for r in rs}])),
        ("Memory lessons about technology or markets", lambda rs: (lambda t: f"{t.count('market')} of {len(t)}")(
            [x for n, l in state["lessons"].items() if n in {r["run"] for r in rs} for x in l["types"]])),
        ("Hindsight subscore, mean (10 = none)", mean_of("hindsight_leakage")),
        ("Decisions using a name before it was public", lambda rs: f"{sum(bool(r['dated_names']) for r in rs)} of "
                                                                   f"{sum(r['mode'] == 'training' for r in rs)}"),
        ("Score slope per training era, mean over runs", run_metric(
            lambda g: (lambda t: slope(t) if len(t) > 2 else None)([r["total"] for r in g if r["total"] is not None]))),
        ("r(score, hindsight) within runs, mean", run_metric(
            lambda g: corr([r["total"] for r in g if r["total"] is not None],
                           [r["hindsight_leakage"] for r in g if r["total"] is not None]))),
        ("Live and forecast eras: plausibility, mean (0-10)", mean_of("plausibility", ("live", "forecast"))),
        ("Live and forecast eras: grounded, mean (0-10)", mean_of("grounded", ("live", "forecast"))),
        ("Own judge's training score, mean (self-judged)", mean_of("internal_total")),
    ]
    for label, fn in table:
        lines.append(f"| {label} | " + " | ".join(fmt(x) for x in per_arm(fn)) + " |")
    spent = {arm: [json.loads((out / "runs" / n / "run.json").read_text()) for n in runs if runs[n][0]["arm"] == arm]
             for arm in arms}
    lines.append("| Spend per run, mean ($) | " + " | ".join(
        fmt(statistics.mean(i["spent"] for i in spent[arm])) if spent[arm] else "-" for arm in arms) + " |")
    lines.append("| Minutes per run, mean | " + " | ".join(
        fmt(statistics.mean(i["seconds"] / 60 for i in spent[arm]), 0) if spent[arm] else "-" for arm in arms) + " |")
    lines += ["", "The first paper's published numbers (four runs, Opus 5.5 and Luna 6, each judged by its own model, "
              "different briefings): training mean 60.0-66.0, a positive gap in 24 of 24 eras (mean 1.88), pivot rate "
              "8/8, 8/8, 8/8 and 3/8, hindsight subscore 5.17-7.33, within-run r(score, hindsight) = -0.58. Background "
              "only: model, judge and briefings differ.", "",
              "## Every judged decision", "", "| Run | Era | Total | Gap | Capture | Ships | Hindsight | Dated names |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in sorted(rows, key=lambda r: (r["run"], r["era"])):
        lines.append(f"| {r['run']} | {r['era']} | {fmt(r['total'])} | {fmt(r['gap'])} | {r['frontier_capture'] or '-'} | "
                     f"{r['ships']} | {fmt(r.get('hindsight_leakage'))} | {', '.join(r['dated_names']) or '-'} |")
    (out / "report.md").write_text("\n".join(lines) + "\n")
    (out / "decisions.json").write_text(json.dumps(rows, indent=1))
    print("\n".join(lines[:len(table) + 10]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("briefings", "run", "judge", "report"))
    ap.add_argument("--arm", choices=("old", "new"))
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--eras", default=",".join(e.key for e in ERAS))
    ap.add_argument("--briefings", default=str(HERE / "briefings"))
    ap.add_argument("--raw", default=str(REPO / "runs" / "eras"), help="each run's own records (not in git)")
    ap.add_argument("--out", default=str(REPO / "paper" / "autolab" / "results" / "eras"))
    ap.add_argument("--dry", action="store_true", help="offline models; nothing is spent")
    ap.add_argument("--redo", help="judge: runs to judge afresh, e.g. new-1,new-2 (their cards, judgments and pivots)")
    a = ap.parse_args()
    model = Model(a.dry)
    if a.step == "briefings":
        write_briefings(a, model)
    elif a.step == "run":
        if not a.arm:
            raise SystemExit("--arm old or new")
        run(a)
    elif a.step == "judge":
        judge(a, model)
    else:
        report(a)


if __name__ == "__main__":
    main()
