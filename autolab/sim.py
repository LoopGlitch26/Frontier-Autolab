"""Operate in simulation: the picked startup run month by month, so the founder sees what has to be true.

The method is LLM-as-Environment (Choi et al., Stanford, arXiv 2612.02437; code MIT, github.com/cchoi1/fuzzy-decision-bench):
a referee model judges the RATES that need judgment (leads, referrals, win, churn, expansion) and code compounds them
into customers, revenue and cash. In their replays of real startups, judged rates compounded by code put 43 of 57
revenue figures within 2x of the real value; judging the customer counts directly managed 14. This module is the code
half. It never calls a model: the referee gives each quarter a low, likely and high value for every rate, and many
seeded paths sample within those ranges, so "what has to be true" comes from code, not from a model's say-so.

Verification follows deterministic simulation testing (FoundationDB, TigerBeetle): one seed replays any path exactly,
money is kept in whole cents, and every month is checked against invariants (cash and customer flows add up, nothing
negative, nobody beyond the market) before the next month starts.
"""

import math
import random

MONTHS = 24
QUARTER = 3
RATES = ("lead_rate", "referral_rate", "win_rate", "churn_rate", "expansion_rate")
# hard bounds on any judged rate; a value outside is clamped, never trusted (a malformed judgment must not corrupt
# the books). Monthly rates; lead_rate is prospects a month.
RATE_BOUNDS = {"lead_rate": (0.0, 1e6), "referral_rate": (0.0, 2.0), "win_rate": (0.0, 1.0),
               "churn_rate": (0.0, 1.0), "expansion_rate": (-0.2, 0.5)}
# a missing or broken judged rate falls back to a neutral value, never to a bound: churn's bound is 0, which would
# make a referee's silence the most flattering answer (12-05 test)
NEUTRAL = {"lead_rate": 0.0, "referral_rate": 0.0, "win_rate": 0.0, "churn_rate": 0.03, "expansion_rate": 0.0}
WIN_STEP = 0.05  # with nothing visible changed, the win rate moves at most this much a quarter (their limit is monthly)
# lead inflow left as a group is worked through, by the share of its buyer accounts already reached (their bands)
SATURATION_BANDS = ((0.05, 1.0), (0.2, 0.45), (0.5, 0.15), (1.0, 0.05))
ONBOARD = 2  # people a function can hire in a month
# costs as LLM-as-Environment's startup engine books them (updates/common.py, finance.py): payroll is salary times
# LOADED for taxes and benefits, founders included; each employee adds OVERHEAD a month (software, office, travel); a
# hire costs RECRUITING of a year's salary once; a layoff costs SEVERANCE months of loaded pay. 12-05: we charged a
# flat $9,000 a hire and nothing for founders, 58-78% of their cost, and a cheaper company survives more easily.
LOADED = 1.2
OVERHEAD = 1_500.0
RECRUITING = 0.15
SEVERANCE = 1.0
# the paper's line for a company that ran out of money: three months of cash or less at its last month
RUNWAY_FLOOR = 3
# a pivot is not free: the new idea's product takes a quarter to build, and until then no prospect can decide
# (12-05: with free pivots, a search branch switched ideas four quarters running; the paper fixes its world until the
# search finds no exploit)
PIVOT_BUILD = 3
RAISE_MAX = 20_000_000  # the largest round a plan may ask for


class Broken(AssertionError):
    """An invariant failed: the message names the seed, the month and what broke, so the path can be replayed."""


def cents(dollars):
    return int(round(dollars * 100))


def clamp_rate(name, value):
    lo, hi = RATE_BOUNDS[name]
    try:
        v = float(value)
    except (TypeError, ValueError):
        return NEUTRAL[name]
    return NEUTRAL[name] if not math.isfinite(v) else min(hi, max(lo, v))


def clean_range(name, judged):
    """A judged (low, likely, high) as three clamped numbers in order. A missing or broken value falls back to the
    other values, so one bad field cannot crash or corrupt a run."""
    vals = [clamp_rate(name, v) for v in (judged if isinstance(judged, (list, tuple)) else [judged] * 3)][:3]
    while len(vals) < 3:
        vals.append(vals[-1] if vals else NEUTRAL[name])
    low, mid, high = sorted(vals)
    return low, mid, high


def widen(name, judged):
    """An unsupported range made twice as wide on each side of its likely value (half its likely value when it is a
    single point), so a rate nobody can source shows up as a deciding uncertainty instead of a quiet assumption."""
    low, mid, high = judged
    below, above = (mid - low, high - mid) if high > low else (abs(mid) / 2, abs(mid) / 2)
    return clamp_rate(name, mid - 2 * below), mid, clamp_rate(name, mid + 2 * above)


def guard_win(previous, judged, visible_change):
    """The win rate changes gradually unless something the engine can see changed (price, product, a market event)."""
    if previous is None or visible_change:
        return judged
    low, mid, high = judged
    pm = previous[1]
    mid = min(pm + WIN_STEP, max(pm - WIN_STEP, mid))
    return (min(low, mid), mid, max(high, mid))


def saturation(reached, accounts):
    if accounts <= 0:
        return 0.0
    share = min(1.0, reached / accounts)
    start, top = 0.0, 1.0
    for edge, factor in SATURATION_BANDS:
        if share <= edge:
            return top + (factor - top) * (share - start) / (edge - start)
        start, top = edge, factor
    return SATURATION_BANDS[-1][1]


OFFER = ("price", "motion", "gross_margin", "accounts", "tam_monthly", "sales_cycle", "per_seller")  # what a pivot replaces


def new_company(facts, idea=None):
    """The starting state from the pick's facts: cash, the offer, the buyer group, the team."""
    return {
        "month": 0, "cash": cents(facts.get("cash", 500_000)), "alive": True, "idea": idea,
        "price": float(facts.get("price", 200)), "motion": facts.get("motion", "sold"),
        "gross_margin": float(facts.get("gross_margin", 0.8)),
        "accounts": int(facts.get("accounts", 1000)), "tam_monthly": float(facts.get("tam_annual", 0)) / 12,
        "sales_cycle": float(facts.get("sales_cycle_months", 2)), "per_seller": float(facts.get("decisions_per_seller", 20)),
        "customers": 0.0, "pipeline": 0.0, "mrr": 0.0, "legacy_mrr": 0.0, "legacy_churn": 0.0, "building": 0,
        "raised": 0.0,
        "staff": {"eng": int(facts.get("eng", 0)), "sales": int(facts.get("sales", 0))},
        "salary": float(facts.get("salary_monthly", 9000)), "founder_selling": float(facts.get("founder_selling", 0.5)),
        "founders": int(facts.get("founders", 2)), "founder_salary": float(facts.get("founder_salary_monthly", 3_200)),
    }


def revenue(state):
    """The company's monthly revenue: the current idea's plus what customers of earlier ideas still pay."""
    return state["mrr"] + state["legacy_mrr"]


def pivot(state, facts, idea, churn):
    """The team moves to a new idea and keeps what it has: its people, its cash, and the customers it already serves,
    whose revenue carries on as legacy revenue shrinking at `churn` a month (their last churn rate). The new idea
    starts with no customers and no prospects, on its own buyers, price and way of buying, and sells nothing until its
    product is built (PIVOT_BUILD months). The Frontier Autolab paper's firm re-founds itself each era and carries its
    Playbook: a startup is the team, not one idea."""
    fresh = new_company(facts)
    s = {**state, "staff": dict(state["staff"]), **{k: fresh[k] for k in OFFER}}
    s.update(idea=idea, legacy_mrr=revenue(state), legacy_churn=clamp_rate("churn_rate", churn),
             customers=0.0, pipeline=0.0, mrr=0.0, building=PIVOT_BUILD)
    return s


def fund(state, offer, months=MONTHS):
    """Money from a round that closed at the end of a quarter; none after the horizon or for a dead company."""
    if not offer or not state["alive"] or state["month"] >= months or offer[1] <= 0:
        return state
    return {**state, "cash": state["cash"] + cents(offer[1]), "raised": state["raised"] + offer[1]}


def enter(state, plan, openings, churn):
    """The state a quarter starts from: pivoted when the plan names another idea with a known opening."""
    idea = plan.get("idea")
    if idea is None or idea == state.get("idea") or not openings or idea not in openings:
        return state
    return pivot(state, openings[idea], idea, churn)


def step(state, rates, plan, seed=0):
    """One month: hire toward the plan, run the funnel on this month's rates, book revenue and costs. Returns the new
    state and the month's flows; raises Broken if any invariant fails."""
    s = {**state, "staff": dict(state["staff"])}
    month = s["month"] + 1
    for fn in ("eng", "sales"):  # hiring takes time: at most ONBOARD a month toward the target, layoffs at once
        target = max(0, int(plan.get(f"{fn}_target", s["staff"][fn])))
        s["staff"][fn] = min(target, s["staff"][fn] + ONBOARD) if target > s["staff"][fn] else target
    s["price"] = max(0.0, float(plan.get("price", s["price"])))
    r = {k: clamp_rate(k, rates.get(k)) for k in RATES}

    reach = saturation(s["customers"] + s["pipeline"], s["accounts"])
    leads = (r["lead_rate"] + r["referral_rate"] * s["customers"]) * reach
    sellers = s["staff"]["sales"] + s["founder_selling"]
    capacity = math.inf if s["motion"] == "self_serve" else sellers * s["per_seller"]
    decided = min((s["pipeline"] + leads) * min(1.0, 1.0 / max(1.0, s["sales_cycle"])), capacity)
    if s["building"] > 0:  # after a pivot, prospects wait until the new product exists
        decided = 0.0
    room = max(0.0, s["accounts"] - s["customers"])
    new = min(decided * r["win_rate"], room)
    if s["tam_monthly"] > 0 and s["price"] > 0:  # new customers only within what the market still spends (12-05: the cap
        new = min(new, max(0.0, s["tam_monthly"] - s["mrr"]) / s["price"])  # held revenue, not customers)
    churned = s["customers"] * r["churn_rate"]
    per_customer = s["mrr"] / s["customers"] if s["customers"] > 0 else 0.0
    mrr = max(0.0, (s["mrr"] - churned * per_customer) * (1 + r["expansion_rate"])) + new * s["price"]
    if s["tam_monthly"] > 0:  # growth stays within what the market spends; what customers already pay is never cut
        mrr = min(mrr, max(s["tam_monthly"], s["mrr"]))

    legacy = s["legacy_mrr"] * (1 - s["legacy_churn"])  # earlier ideas' customers keep paying, fewer each month
    income = cents(mrr + legacy)
    staff = s["staff"]["eng"] + s["staff"]["sales"]
    hired = sum(max(0, s["staff"][fn] - state["staff"][fn]) for fn in ("eng", "sales"))
    let_go = sum(max(0, state["staff"][fn] - s["staff"][fn]) for fn in ("eng", "sales"))
    payroll = cents((s["founders"] * s["founder_salary"] + staff * s["salary"]) * LOADED)
    one_time = cents(hired * RECRUITING * 12 * s["salary"] + let_go * SEVERANCE * s["salary"] * LOADED)
    costs = (payroll + cents(OVERHEAD * staff) + cents(plan.get("marketing", 0)) + cents(plan.get("product", 0))
             + cents((mrr + legacy) * (1 - s["gross_margin"])) + one_time)
    cash = s["cash"] + income - costs
    flows = {"month": month, "leads": leads, "decided": decided, "new": new, "churned": churned,
             "revenue": income, "costs": costs, "payroll": payroll, "one_time": one_time}
    s.update(month=month, customers=state["customers"] + new - churned, pipeline=state["pipeline"] + leads - decided,
             mrr=mrr, legacy_mrr=legacy, cash=cash, alive=cash >= 0, building=max(0, s["building"] - 1))
    check(state, s, flows, seed)
    return s, flows


def check(before, after, f, seed):
    def broken(what):
        raise Broken(f"seed {seed}, month {f['month']}: {what}")
    nums = [after["customers"], after["pipeline"], after["mrr"], after["legacy_mrr"], f["leads"], f["decided"], f["new"],
            f["churned"]]
    if not all(math.isfinite(x) for x in nums):
        broken("a number is not finite")
    if min(nums) < -1e-9:
        broken(f"a count went negative: {nums}")
    if after["cash"] != before["cash"] + f["revenue"] - f["costs"]:
        broken("cash does not equal last month's cash plus revenue minus costs")
    if abs(after["customers"] - (before["customers"] + f["new"] - f["churned"])) > 1e-9:
        broken("customers do not equal last month's plus new minus churned")
    if abs(after["pipeline"] - (before["pipeline"] + f["leads"] - f["decided"])) > 1e-6:
        broken("pipeline does not equal last month's plus leads minus decided")
    if after["customers"] > after["accounts"] + 1e-9:
        broken("more customers than buyer accounts")
    if f["new"] > f["decided"] + 1e-9:
        broken("more new customers than decisions")
    for fn in ("eng", "sales"):
        if after["staff"][fn] - before["staff"][fn] > ONBOARD:
            broken(f"{fn} grew faster than people can be hired")


def sample(rng, judged):
    """One draw from a judged (low, likely, high): a triangular distribution, the usual choice for three-point
    estimates."""
    low, mid, high = judged
    return low if high <= low else rng.triangular(low, high, mid)


def path(start, quarters, plan_for, seed, months=MONTHS, openings=None, funding=None):
    """One seeded run. `quarters` holds each quarter's judged rate ranges (the last one repeats); `plan_for(q)` is
    the plan for quarter q, which may pivot to an idea in `openings`; `funding[q]`, when given, is a round's judged
    (chance, amount), closing at the quarter's end with that chance. Every random draw comes from this path's own
    stream, so the seed replays it exactly."""
    rng = random.Random(f"sim:{seed}")
    state, trace, drawn = dict(start, staff=dict(start["staff"])), [], []
    for q in range(math.ceil(months / QUARTER)):
        judged = quarters[min(q, len(quarters) - 1)]
        if state["alive"]:
            state = enter(state, plan_for(q), openings, drawn[-1]["churn_rate"] if drawn else NEUTRAL["churn_rate"])
        rates = {k: sample(rng, clean_range(k, judged.get(k, 0))) for k in RATES}
        drawn.append(rates)
        for _ in range(QUARTER):
            if state["month"] >= months or not state["alive"]:
                break
            state, flows = step(state, rates, plan_for(q), seed)
            trace.append({"month": state["month"], "cash": state["cash"], "mrr": round(revenue(state), 2),
                          "customers": round(state["customers"], 3), "idea": state["idea"]})
        offer = funding[q] if funding and q < len(funding) else None
        if offer and state["alive"] and state["month"] < months and rng.random() < offer[0]:
            state = fund(state, offer, months)
    return {"seed": seed, "alive": state["alive"], "months": state["month"], "final": state, "trace": trace,
            "runway": runway(start["cash"], trace), "rates": {k: sum(d[k] for d in drawn) / len(drawn) for k in RATES}}


def runway(start_cash, trace):
    """Months of cash left at the end: cash over the mean net burn of the last three months, as the paper measures it
    for companies that shut down. None when the company is not burning cash."""
    if not trace:
        return None
    span = min(QUARTER, len(trace))
    before = trace[-span - 1]["cash"] if len(trace) > span else start_cash
    burn = (before - trace[-1]["cash"]) / span
    return max(0, trace[-1]["cash"]) / burn if burn > 0 else None


def keeps_going(p, months=MONTHS):
    """Alive at the end with more than RUNWAY_FLOOR months of cash, or not burning cash at all."""
    return p["alive"] and p["months"] >= months and (p["runway"] is None or p["runway"] > RUNWAY_FLOOR)


def percentile(sorted_values, p):
    if not sorted_values:
        return None
    i = (len(sorted_values) - 1) * p
    lo, hi = math.floor(i), math.ceil(i)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (i - lo)


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out, i = [0.0] * len(xs), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    va = math.sqrt(sum((x - ma) ** 2 for x in ra))
    vb = math.sqrt(sum((y - mb) ** 2 for y in rb))
    return 0.0 if va == 0 or vb == 0 else sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / (va * vb)


def score(p, target_mrr, months=MONTHS):
    """The owner's score for one run, where only success and never dying count: 0 if the company died or is about to
    (RUNWAY_FLOOR months of cash or less), otherwise how close its monthly revenue came to the target, capped at 1."""
    return min(1.0, revenue(p["final"]) / max(target_mrr, 1)) if keeps_going(p, months) else 0.0


def simulate(start, quarters, plan_for, runs=300, seed=1, target_mrr=50_000, months=MONTHS, openings=None,
             funding=None):
    """Many seeded paths: the score (mean of each run's score), the share that keep going (alive with more than three
    months of cash) and reach the target, the revenue band, monthly bands of revenue and cash, and which judged rates
    decide the outcome, each with the line that has to hold. Every share carries its standard error."""
    paths = [path(start, quarters, plan_for, seed * 100_000 + i, months, openings, funding) for i in range(runs)]
    alive = [1.0 if p["alive"] and p["months"] >= months else 0.0 for p in paths]
    survive = [1.0 if keeps_going(p, months) else 0.0 for p in paths]
    reach = [1.0 if a and revenue(p["final"]) >= target_mrr else 0.0 for a, p in zip(alive, paths)]
    mrr = sorted(revenue(p["final"]) if a else 0.0 for a, p in zip(alive, paths))
    scores = [score(p, target_mrr, months) for p in paths]
    bands = []
    for m in range(months):  # a company that died has no revenue and no cash from then on
        at = [p["trace"][m] if len(p["trace"]) > m and p["trace"][m]["cash"] >= 0 else None for p in paths]
        bands.append({"month": m + 1, **{key: [round(percentile(sorted(t[key] / div if t else 0.0 for t in at), q), 2)
                                                  for q in (0.1, 0.5, 0.9)] for key, div in (("mrr", 1), ("cash", 100))}})
    lefts = sorted(p["runway"] if p["runway"] is not None else math.inf for a, p in zip(alive, paths) if a)
    left = lefts[len(lefts) // 2] if lefts else 0.0  # no interpolation: between two infinities it would give NaN

    def share(xs):
        m = sum(xs) / len(xs)
        return {"p": round(m, 4), "se": round(math.sqrt(m * (1 - m) / len(xs)), 4)}

    outcome = [s + r + (revenue(p["final"]) / max(target_mrr, 1)) * 1e-3 for s, r, p in zip(survive, reach, paths)]
    drivers = []
    for k in RATES:
        xs = [p["rates"][k] for p in paths]
        if max(xs) - min(xs) < 1e-12:
            continue
        rho = spearman(xs, outcome)
        drivers.append({"rate": k, "rho": round(rho, 3), "line": _line(xs, survive, rho)})
    drivers.sort(key=lambda d: -abs(d["rho"]))
    typical = paths[sorted(range(runs), key=lambda i: outcome[i])[runs // 2]]
    f = typical["final"]
    mean = sum(scores) / runs
    return {"runs": runs, "seed": seed, "score": {"p": round(mean, 4), "se": round(math.sqrt(
                sum((x - mean) ** 2 for x in scores) / max(1, runs - 1) / runs), 4)},
            "alive": share(alive), "survive": share(survive), "reach_target": share(reach),
            "target_mrr": target_mrr, "mrr_p10_p50_p90": [round(percentile(mrr, q), 2) for q in (0.1, 0.5, 0.9)],
            "runway_p50": None if math.isinf(left) else round(left, 1), "drivers": drivers, "bands": bands,
            # every run counts, those that raised and later died too: counting survivors only hid real rounds (12-05)
            "raised_p50": round(percentile(sorted(p["final"]["raised"] for p in paths), 0.5) or 0.0, 2),
            "median_path": typical["trace"],
            "typical": {"alive": f["alive"], "cash": f["cash"] / 100, "mrr": round(revenue(f), 2), "price": f["price"],
                        "customers": round(f["customers"], 2), "staff": dict(f["staff"]), "raised": f["raised"],
                        "runway": None if typical["runway"] is None else round(typical["runway"], 1)}}


def pinned(start, quarters, plan_for, choose, months=MONTHS, openings=None, funding=None):
    """One run with no sampling: every rate set by choose(rate, (low, likely, high)), and a round closes when its
    judged chance is at least even. Returns the final state and the funnel's totals over the run."""
    state, totals = dict(start, staff=dict(start["staff"])), {"leads": 0.0, "decided": 0.0, "new": 0.0, "churned": 0.0}
    rates = None
    for q in range(math.ceil(months / QUARTER)):
        judged = quarters[min(q, len(quarters) - 1)]
        if state["alive"]:
            state = enter(state, plan_for(q), openings, rates["churn_rate"] if rates else NEUTRAL["churn_rate"])
        rates = {k: choose(k, clean_range(k, judged.get(k, 0))) for k in RATES}
        for _ in range(QUARTER):
            if state["month"] >= months or not state["alive"]:
                break
            state, flows = step(state, rates, plan_for(q))
            for k in totals:
                totals[k] += flows[k]
        offer = funding[q] if funding and q < len(funding) else None
        if offer and offer[0] >= 0.5:
            state = fund(state, offer, months)
    return state, totals


def swing(start, quarters, plan_for, months=MONTHS, openings=None, funding=None):
    """What moves the result most, in dollars: monthly revenue at the end with one rate at the low or the high end of
    its judged range and every other at its likely value (a company that died ends at 0), largest swing first; and the
    funnel's totals on the likely run."""
    def end(choose):
        s = pinned(start, quarters, plan_for, choose, months, openings, funding)[0]
        return round(revenue(s) if s["alive"] else 0.0, 2)
    likely, funnel = pinned(start, quarters, plan_for, lambda k, r: r[1], months, openings, funding)
    rows = []
    for rate in RATES:
        spans = [clean_range(rate, q.get(rate)) for q in quarters]
        rows.append({"rate": rate, "low_end": end(lambda k, r, rate=rate: r[0] if k == rate else r[1]),
                     "high_end": end(lambda k, r, rate=rate: r[2] if k == rate else r[1]),
                     "range": [round(sum(s[0] for s in spans) / len(spans), 4), round(sum(s[2] for s in spans) / len(spans), 4)]})
    rows.sort(key=lambda x: -abs(x["high_end"] - x["low_end"]))
    return {"likely_mrr": round(revenue(likely) if likely["alive"] else 0.0, 2), "rates": rows,
            "funnel": {k: round(v, 2) for k, v in funnel.items()}}


def _line(xs, survive, rho):
    """The value of a rate that best splits the paths into a side where at least half survive and a side where fewer
    than half do: "churn at or below 2.4%". None when no such split exists or survival doesn't vary."""
    pairs = sorted(zip(xs, survive), reverse=rho > 0)  # best values first
    total, n = sum(s for _, s in pairs), len(pairs)
    best, line, good = 0.0, None, 0.0
    for i in range(1, n):
        good += pairs[i - 1][1]
        if pairs[i][0] == pairs[i - 1][0]:
            continue  # a cut must fall between different values
        good_share, bad_share = good / i, (total - good) / (n - i)
        if good_share >= 0.5 > bad_share and good_share - bad_share > best:
            best, line = good_share - bad_share, pairs[i - 1][0]
    return None if line is None else round(line, 4)


def requirement(start, quarters, plan_for, rate, target_mrr, runs=120, seed=7, months=MONTHS, openings=None,
                funding=None):
    """What it would take: the factor on every judged value of `rate` at which at least half the runs reach the
    target, found by bisection in code (no model calls). None when even the rate's ceiling (100 times, or a win rate
    of 1) doesn't get there."""
    mids = [clean_range(rate, q.get(rate))[1] for q in quarters]
    likely = sum(mids) / len(mids)
    top = 100.0 if rate != "win_rate" else 1.0 / max(likely, 1e-6)

    def reach(m):
        scaled = [{**q, rate: tuple(clamp_rate(rate, v * m) for v in clean_range(rate, q.get(rate)))} for q in quarters]
        return simulate(start, scaled, plan_for, runs=runs, seed=seed, target_mrr=target_mrr, months=months,
                        openings=openings, funding=funding)["reach_target"]["p"]
    if likely <= 0 or reach(top) < 0.5:
        return None
    lo, hi = 1.0, top
    if reach(lo) >= 0.5:
        return {"rate": rate, "times": 1.0, "likely": round(likely, 4), "needed": round(likely, 4)}
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if reach(mid) >= 0.5 else (mid, hi)
    return {"rate": rate, "times": round(hi, 2), "likely": round(likely, 4), "needed": round(likely * hi, 4)}
