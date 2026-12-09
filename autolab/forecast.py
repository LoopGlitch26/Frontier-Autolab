"""Turning judgements into one probability, and checking any estimator against real outcomes.

The decision engine's rule (decision engine research, 2026-12-04): an estimator earns its place only by ranking real
outcomes better than the base rate alone, on cases it has not seen. This module holds the arithmetic for that test:
  combine()   several probabilities -> one, by a trimmed mean in log-odds (best of five methods in Halawi et al. 2024),
              optionally pushed away from 50% (averaging pulls forecasts toward the middle)
  auc()       the chance a real success is ranked above a real failure (0.5 = chance)
  brier()     the mean squared gap between probability and outcome (lower is better)
  auc_gap()   a paired bootstrap of the AUC difference between two estimators, so noise shows as an interval
and the backtest: models forecast anonymised cases in batches, and every estimator is scored on the same outcomes.
"""

import json
import math
import random
import re

from .providers import ProviderError

CHUNK = 20  # cases per model call: one call ranks twenty at once, which keeps a test to a few dollars


def logit(p):
    p = min(max(float(p), 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def expit(x):
    return 1 / (1 + math.exp(-x))


def combine(probs, trim=0.2, stretch=1.0):
    """One probability from several: drop the most extreme `trim` share at each end, average the rest in log-odds,
    then scale by `stretch` (1 = as averaged)."""
    xs = sorted(logit(p) for p in probs)
    if not xs:
        raise ValueError("no probabilities to combine")
    k = int(len(xs) * trim)
    kept = xs[k:len(xs) - k] or xs
    return expit(stretch * sum(kept) / len(kept))


def auc(scores, labels):
    """The chance a random success outranks a random failure; ties count half."""
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        raise ValueError("needs at least one success and one failure")
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def brier(probs, labels):
    return sum((p - y) ** 2 for p, y in zip(probs, labels)) / len(probs)


def auc_gap(a, b, labels, rounds=2000, seed=7):
    """AUC(a) - AUC(b) with a 95% interval from resampling the same cases for both (paired bootstrap)."""
    rng, n, gaps = random.Random(seed), len(labels), []
    for _ in range(rounds):
        idx = [rng.randrange(n) for _ in range(n)]
        ys = [labels[i] for i in idx]
        if 0 < sum(ys) < n:
            gaps.append(auc([a[i] for i in idx], ys) - auc([b[i] for i in idx], ys))
    gaps.sort()
    return auc(a, labels) - auc(b, labels), gaps[int(0.025 * len(gaps))], gaps[int(0.975 * len(gaps)) - 1]


def redact(text, names):
    """Remove the company's own names and any web address, so a model judges the idea, not a brand it remembers."""
    out = re.sub(r"(https?://\S+|\b[\w-]+\.(com|io|ai|co|app|org|net)\b)", "[link]", text, flags=re.I)
    for name in sorted({n for n in names if n and len(n) > 1}, key=len, reverse=True):
        out = re.sub(rf"\b{re.escape(name)}\b", "[the company]", out, flags=re.I)
    return out


def leave_one_out_rate(cases, key="industry", label="label"):
    """Each case's base rate: the success share among the OTHER cases in its group, shrunk toward the overall share."""
    total, wins = len(cases), sum(c[label] for c in cases)
    groups = {}
    for c in cases:
        g = groups.setdefault(c.get(key) or "", [0, 0])
        g[0] += 1
        g[1] += c[label]
    prior, k = wins / total, 5.0  # k cases' worth of the overall share, so a small group can't swing to 0 or 1
    out = []
    for c in cases:
        n, w = groups[c.get(key) or ""]
        n, w = n - 1, w - c[label]
        out.append((w + k * prior) / (n + k))
    return out


SYSTEM = ("You forecast how startups turn out. Reply with exactly one JSON object and nothing else. Give your honest "
          "probability for every case, using the full range from 0.01 to 0.99 when the evidence supports it.")


def correlation(xs, ys):
    """Pearson correlation; 0 when either side does not vary."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return 0.0 if not sx or not sy else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def group_calibration(probs, cases, key, label="label", least=20):
    """Per group with at least `least` cases: (mean forecast, real success share, count). A group the estimator
    rates far above or below its real share is a bias toward or against that kind of business."""
    groups = {}
    for p, c in zip(probs, cases):
        g = groups.setdefault(c.get(key) or "unknown", [])
        g.append((p, c[label]))
    return {k: (sum(p for p, _ in v) / len(v), sum(y for _, y in v) / len(v), len(v))
            for k, v in sorted(groups.items()) if len(v) >= least}


STRETCHES = (1.0, 1.3, 1.6)  # how far to push combined forecasts from 50%: chosen on earlier cases, never guessed
BLENDS = (0.0, 0.5, 1.0)  # weight on the base rate when it is averaged with the models (log-odds)


def blend(base, models, w):
    return expit(w * logit(base) + (1 - w) * logit(models))


RECOGNISE = ("Each case is a startup's launch post with its name removed. If you know which company it is, give its "
             "name; otherwise give \"unknown\". Reply with " + json.dumps({"names": [{"id": "case id", "name": "unknown"}]}))


def recognised(provider, cases, budget):
    """Ids of the cases a model can name from the redacted text: there it may be remembering, not judging."""
    found, spent = set(), 0.0
    for i in range(0, len(cases), CHUNK):
        part = cases[i:i + CHUNK]
        text, cost = provider.complete(SYSTEM, RECOGNISE + "\n\nCases:\n\n" + "\n\n".join(
            f"[{c['id']}] {c['text']}" for c in part), budget - spent, {"call": "recognise"})
        spent += cost
        match = re.search(r"\{.*\}", text, re.S)
        rows = json.loads(match.group(0)).get("names", []) if match else []
        truth = {c["id"]: re.sub(r"[^a-z0-9]", "", c["name_text"].rsplit(" (YC", 1)[0].lower()) for c in part}
        for r in rows if isinstance(rows, list) else []:
            guess = re.sub(r"[^a-z0-9]", "", str((r or {}).get("name", "")).lower())
            cid = str((r or {}).get("id"))
            if cid in truth and len(guess) > 2 and (guess in truth[cid] or truth[cid] in guess):
                found.add(cid)
        if spent >= budget:
            break
    return found, spent


def run_backtest(cases, models, name_model, budget, question, name_question, seed=11, split_year=2019,
                 recogniser=None):
    """Score every estimator on the same real outcomes. Settings are chosen on cases before `split_year` and
    judged only on the rest (walk-forward). With a recogniser, scores are repeated on the cases it could not name.
    Returns a report dict; nothing here decides by a person's taste."""
    rng = random.Random(seed)
    spent, notes, preds = 0.0, [], {}
    known = set()
    if recogniser is not None:
        try:
            known, cost = recognised(recogniser, cases, budget)
            spent += cost
            notes.append(f"recognition check: the model named {len(known)} of {len(cases)} companies from the text")
        except ProviderError as e:
            notes.append(f"recognition check skipped: {e}")
    base = dict(zip([c["id"] for c in cases], leave_one_out_rate(cases)))
    preds["base rate (industry)"] = base
    preds["text length only"] = {c["id"]: len(c["text"]) for c in cases}
    for label, provider, q, field in [("name only (memory check)", name_model, name_question, "name_text")] + [
            (name, p, question, "text") for name, p in models.items()]:
        order = cases[:]
        rng.shuffle(order)  # each model sees its own order, so no case always sits first
        try:
            got, cost = ask_model(provider, order, q, field, budget - spent)
        except ProviderError as e:
            notes.append(f"{label}: {e}")
            continue
        spent += cost
        preds[label] = got
    model_labels = [m for m in models if m in preds]
    test = [c for c in cases if c["year"] >= split_year]
    tune = [c for c in cases if c["year"] < split_year]
    if model_labels:
        def combined(c, s):
            return combine([preds[m][c["id"]] for m in model_labels if c["id"] in preds[m]], stretch=s)
        usable = [c for c in cases if any(c["id"] in preds[m] for m in model_labels)]
        s_best = min(STRETCHES, key=lambda s: brier([combined(c, s) for c in usable if c in tune],
                                                    [c["label"] for c in usable if c in tune]) if tune else 0)
        preds["models combined"] = {c["id"]: combined(c, s_best) for c in usable}
        w_best = min(BLENDS, key=lambda w: brier([blend(base[c["id"]], preds["models combined"][c["id"]], w)
                                                  for c in usable if c in tune],
                                                 [c["label"] for c in usable if c in tune]) if tune else 0)
        preds["base rate + models"] = {c["id"]: blend(base[c["id"]], preds["models combined"][c["id"]], w_best)
                                       for c in usable}
        notes.append(f"chosen on {len(tune)} earlier cases: stretch {s_best}, base-rate weight {w_best}")
        first = model_labels[0]  # position check: the first model again, the test cases in reverse order
        try:
            again, cost = ask_model(models[first], list(reversed(test)), question, "text", budget - spent)
            spent += cost
            both = [c["id"] for c in test if c["id"] in again and c["id"] in preds[first]]
            if both:
                notes.append(f"position check ({first}, same cases reversed): mean change "
                             f"{sum(abs(again[i] - preds[first][i]) for i in both) / len(both):.3f} on {len(both)} cases")
        except ProviderError as e:
            notes.append(f"position check skipped: {e}")
    rows = []
    for subset, pool in [("all", test)] + ([("not recognised", [c for c in test if c["id"] not in known])] if known else []):
        for label, got in preds.items():
            ids = [c for c in pool if c["id"] in got]
            ys = [c["label"] for c in ids]
            if not ids or not 0 < sum(ys) < len(ys):
                continue
            scores = [got[c["id"]] for c in ids]
            row = {"estimator": label, "cases": subset, "n": len(ids), "failures": len(ys) - sum(ys),
                   "auc": round(auc(scores, ys), 3)}
            if label != "text length only":
                row["brier"] = round(brier(scores, ys), 4)
                row["length_corr"] = round(correlation([len(c["text"]) for c in ids], scores), 3)
            if label != "base rate (industry)":
                gap, lo, hi = auc_gap(scores, [base[c["id"]] for c in ids], ys)
                row["auc_vs_base"] = [round(gap, 3), round(lo, 3), round(hi, 3)]
            rows.append(row)
    best = preds.get("base rate + models") or preds.get("models combined")
    calib = {}
    if best:
        ids = [c for c in test if c["id"] in best]
        calib = {k: group_calibration([best[c["id"]] for c in ids], ids, k) for k in ("industry", "region")}
    return {"spent": round(spent, 4), "test_cases": len(test), "tune_cases": len(tune), "rows": rows,
            "notes": notes, "calibration_by_group": calib, "predictions": preds, "recognised": sorted(known)}


def forecast_prompt(cases, question, field, keys=("p",)):
    listing = "\n\n".join(f"[{c['id']}] {c[field]}" for c in cases)
    return (f"{question}\n\nCases:\n\n{listing}\n\nReply with "
            + json.dumps({"forecasts": [{"id": "case id", **{k: 0.5 for k in keys}}]}))


def ask_model(provider, cases, question, field, budget, keys=("p",)):
    """Probabilities for every case, CHUNK at a time; returns ({id: p}, dollars spent), or ({id: {key: p}}, dollars)
    when asked for several probabilities per case. A case missing any key, or out of range, is left out."""
    out, spent = {}, 0.0
    for i in range(0, len(cases), CHUNK):
        part = cases[i:i + CHUNK]
        if spent >= budget:
            raise ProviderError(f"budget of ${budget:.2f} reached after {len(out)} cases")
        text, cost = provider.complete(SYSTEM, forecast_prompt(part, question, field, keys), budget - spent,
                                       {"call": "forecast"})
        spent += cost
        match = re.search(r"\{.*\}", text, re.S)
        rows = json.loads(match.group(0)).get("forecasts", []) if match else []
        for r in rows if isinstance(rows, list) else []:
            cid = str((r or {}).get("id")) if isinstance(r, dict) else None
            try:
                ps = {k: float(r[k]) for k in keys}
            except (KeyError, TypeError, ValueError):
                continue
            if cid in {str(c["id"]) for c in part} and all(0 <= p <= 1 for p in ps.values()):
                out[cid] = ps["p"] if keys == ("p",) else ps
    return out, spent


def seal(cases, models, question, keys, budget, recogniser=None):
    """Forecasts for cases whose outcomes nobody knows yet, to be scored when they resolve. The caller writes the
    result to disk and records its hash where it can't be changed quietly."""
    spent, notes, forecasts, known = 0.0, [], {}, set()
    if recogniser is not None:
        try:
            known, cost = recognised(recogniser, cases, budget)
            spent += cost
            notes.append(f"recognition check: the model named {len(known)} of {len(cases)} companies from the text")
        except ProviderError as e:
            notes.append(f"recognition check skipped: {e}")
    for name, provider in models.items():
        try:
            forecasts[name], cost = ask_model(provider, cases, question, "text", budget - spent, keys)
            spent += cost
        except ProviderError as e:
            notes.append(f"{name}: {e}")
    combined = {}
    for c in cases:
        got = [forecasts[m][c["id"]] for m in forecasts if c["id"] in forecasts[m]]
        if got:
            combined[c["id"]] = {k: round(combine([g[k] for g in got]), 4) for k in keys}
    return {"question": question, "keys": list(keys), "cases": [{k: c.get(k) for k in ("id", "name_text", "launched")}
                                                                for c in cases],
            "forecasts": forecasts, "combined": combined, "notes": notes, "spent": round(spent, 4),
            "recognised": sorted(known)}  # scored apart later: there the model may be remembering
