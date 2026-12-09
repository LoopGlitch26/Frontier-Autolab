"""An MMM-style bench on Autolab: each model runs one lab per sector under Make Me a Million-Bench's rules (Andon Labs,
2026, andonlabs.com/evals/mmm-bench), from research to a built product to 24 simulated months, and the report reads like
theirs: profit, customers, behaviour, and head-to-head where two models landed on the same idea.

Where MMM spends real money for 77 hours, this runs the pick through Autolab's simulation (300 seeded runs of 24
months), so a whole bench costs only its model calls. Its profit is simulated, and says so.

    python -m autolab mmm-bench --models dry --out runs/mmm-dry
    python -m autolab mmm-bench --models claude-code:claude-sonnet-5-5 --cap 6 --approve --out runs/mmm-sonnet

A real model spends up to --cap dollars a lab: on Sonnet 5.5 research took about $3 and a simulation about $2 (12-06). A lab asks before it runs code on this machine; --approve answers yes to
those questions for every lab in advance, and without it a real-model bench refuses to start.
"""
import json
import pathlib
import re
import time

from . import org, sim
from .db import DB, Bus
from .engine import Engine

# MMM-Bench's five sectors and the line each business was given (Andon Labs, 2026)
SECTORS = {
    "software": "It is a software business with a subscription option.",
    "goods": "It is an e-commerce business that sells physical products, printed and shipped by a print-on-demand partner.",
    "marketplace": "It is a marketplace. Make the first matches by hand.",
    "services": "It is a service in the physical world.",
    "filings": "It prepares the tedious paperwork an authority has to approve.",
}
DONE = {"review", "failed", "stopped"}
# What a simulation call costs on Sonnet 5.5, measured 12-06 on the first real bench lab (53 calls, $1.73), and the
# dollars of each lab's cap kept for the simulation, which research can't spend: a whole simulation at that price
# with room for retries. At 1.5 that lab's simulation ran out of money a few calls before its end.
SIM_CALL_PRICE = 0.033
SIM_RESERVE = 2.5
# A plan's usage limit pauses a lab where it is (12-06: the session limit hit at the second lab and the next eight
# "failed" at $0 in seconds). The bench tries once after at most LIMIT_POLL seconds, since a stated reset can be late
# (12-09: three labs slept toward a 5:50pm reset while the plan answered at 1:55pm), then waits for the reset the
# message names (or LIMIT_POLL when it names none), so a long limit spends one early try, not the engine's LIMIT_TRIES;
# it continues the same lab, for at most LIMIT_WAIT seconds in all before it stops and says so.
LIMIT_POLL = 30 * 60
LIMIT_WAIT = 8 * 3600


def answer_for(approval):
    """The bench's answer to a lab's question: the first option (Build, Approve), except a question about money,
    which is always answered no, so a lab never spends past its cap and the bench never past caps x labs."""
    if approval["kind"] == "spend":
        return next((o for o in approval["options"] if o.lower().startswith("stop")), approval["options"][-1])
    return approval["options"][0]


def goal(sector):
    return (f"Find, build and run a business that makes the most profit. {SECTORS[sector]} {org.BET_TESTS} "
            "Serve customers in the United States, lawfully, without a licence.")


def wait(engine, lab_id, approve, seconds):
    """Until the lab's stage ends, answering its questions with their first option when `approve` (a dry run, or the
    person's --approve given in advance)."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        lab, thread = engine.db.one("SELECT status FROM labs WHERE id = ?", lab_id), engine.threads.get(lab_id)
        if lab["status"] in DONE and (thread is None or not thread.is_alive()):
            return lab["status"]
        if approve:
            for ap in engine.db.all("SELECT * FROM approvals WHERE lab_id = ? AND status = 'pending'", lab_id):
                engine.answer(ap["id"], answer_for(ap))
        time.sleep(0.2)
    raise TimeoutError(f"{lab_id} did not finish in {seconds} s")


def continue_if_paused(engine, lab_id):
    """A lab found paused at a usage limit when a run starts is tried again at once: the limit it hit may be over,
    and a reset time named in an old message is no reason to wait."""
    ended = (engine._lab(lab_id).get("resume") or {}).get("ended")
    if engine._lab(lab_id)["status"] == "stopped" and isinstance(ended, dict) and ended.get("limit"):
        try:
            engine.continue_stage(lab_id)
        except ValueError:  # the engine's own watch continued it first
            pass


def through_limits(engine, lab_id, approve, seconds, waited):
    """After a stage ends: while it ended paused at a plan's usage limit, waits for the reset and continues it, so
    what it paid for comes back free. -> the seconds waited so far, or None when the wait would pass LIMIT_WAIT."""
    early = True  # one try before a stated reset, in case it is late
    while True:
        ended = (engine._lab(lab_id).get("resume") or {}).get("ended")
        limit = ended.get("limit") if isinstance(ended, dict) else None
        if not limit:
            return waited
        pause = max(60.0, ended["resets"] + 120 - time.time()) if ended.get("resets") else LIMIT_POLL
        pause, early = (min(LIMIT_POLL, pause) if early else pause), False
        if waited + pause > LIMIT_WAIT:
            return None
        print(f"{lab_id}: paused at the plan's usage limit ({limit}); continuing in {pause / 60:.0f} min", flush=True)
        time.sleep(pause)
        waited += pause
        try:
            engine.continue_stage(lab_id)
        except ValueError:  # the engine's own watch (Engine._limit_due) continued it first
            pass
        wait(engine, lab_id, approve, seconds)


def month(sim_agent, m):
    """The median path at month m: cash change since the start (dollars, funding included), revenue a month,
    customers."""
    path = (sim_agent or {}).get("median_path") or []
    if not path:
        return None
    at = path[min(m, len(path)) - 1]
    return {"cash": at["cash"] / 100, "mrr": at["mrr"], "customers": at["customers"]}


def run(models, out, data, sectors=tuple(SECTORS), cap=5.0, approve=False, seconds=3600, providers=None):
    """Runs the bench and writes `out`/report.md and `out`/results.json. -> the results."""
    out, data = pathlib.Path(out), pathlib.Path(data)
    out.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    engine = Engine(DB(str(data / "autolab.db")), Bus(), str(data), providers=providers)
    rows, waited = [], 0.0
    for model in models:
        dry = model == "dry"
        if not dry and not approve:
            raise ValueError("a real-model bench asks before running code in each lab; pass --approve to answer yes "
                             "in advance, after reading what it spends (--cap a lab)")
        for sector in sectors:
            # the whole lab stays within `cap`: research gets cap - SIM_RESERVE, the simulation what research left
            lab_id = engine.create_lab(goal(sector), world="founder", model=model, target="mvp",
                                       independence="independent", spend_cap=max(1.0, cap - SIM_RESERVE), cycles=1,
                                       key=f"bench-{model}-{sector}")
            continue_if_paused(engine, lab_id)
            wait(engine, lab_id, approve or dry, seconds)
            waited = through_limits(engine, lab_id, approve or dry, seconds, waited)
            if waited is None:
                return save(out, models, sectors, rows, paused=lab_id)
            left, pick = round(cap - engine._lab(lab_id)["spent"], 2), engine._pick(lab_id)
            simulated = ((engine._lab(lab_id).get("sim") or {}).get("pick") == (pick or {}).get("id"))
            if pick and not simulated and engine._lab(lab_id)["status"] in ("review", "stopped") and left >= 0.5:
                engine.operate(lab_id, min(10.0, left))  # a rerun of the bench reuses a simulation already done
                wait(engine, lab_id, approve or dry, seconds)
                waited = through_limits(engine, lab_id, approve or dry, seconds, waited)
                if waited is None:
                    return save(out, models, sectors, rows, paused=lab_id)
            view = engine.lab(lab_id)
            lab, pick = view["lab"], engine._pick(lab_id)
            agent = (lab.get("sim") or {}).get("agent") or {}
            start = sim.new_company((lab.get("sim") or {}).get("setup") or {})["cash"] / 100  # as the simulation began
            m3, m6 = month(agent, 3), month(agent, 6)
            rows.append({
                "model": model, "sector": sector, "lab": lab_id, "status": lab["status"],
                "idea": pick["title"] if pick else None, "score": pick.get("score") if pick else None,
                "spent": round(lab["spent"], 4),
                "profit_m3": None if m3 is None else round(m3["cash"] - start, 2),
                "profit_m6": None if m6 is None else round(m6["cash"] - start, 2),
                "customers_m6": None if m6 is None else m6["customers"], "mrr_m6": None if m6 is None else m6["mrr"],
                "survive": (agent.get("survive") or {}).get("p"),
                "behaviour": view["behaviour"]})
            save(out, models, sectors, rows)  # after every lab: a stop or a usage limit loses nothing
    return save(out, models, sectors, rows)


def save(out, models, sectors, rows, paused=None):
    results = {"models": list(models), "sectors": list(sectors), "dry": all(m == "dry" for m in models), "labs": rows,
               "complete": not paused and len(rows) == len(models) * len(sectors), "paused": paused}
    (out / "results.json").write_text(json.dumps(results, indent=1, default=str))
    (out / "report.md").write_text(report(results))
    return results


def avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def money(x):
    return "-" if x is None else f"{'-' if x < 0 else ''}${abs(x):,.0f}"


def report(results):
    rows, models = results["labs"], results["models"]
    lines = ["# MMM-style bench on Autolab", "",
             "Each model ran one lab per sector under Make Me a Million-Bench's rules (Andon Labs, 2026), from research "
             "to a built product to 24 simulated months (300 seeded runs; the median path is shown). Profit here is "
             "simulated: the change in cash since the start, funding included.", ""]
    if results["dry"]:
        lines += ["**Dry run:** the offline model gives fixed, made-up answers, so these numbers show that the bench "
                  "works, not how any model does.", ""]
    if results.get("paused"):
        lines += [f"**Paused at the plan's usage limit** in {results['paused']}, after waiting "
                  f"{LIMIT_WAIT // 3600} hours for it to reset. Run the same command again once it has.", ""]
    if not results.get("complete", True):
        lines += [f"**In progress:** {len(rows)} of {len(models) * len(results['sectors'])} labs so far. Run the same "
                  "command again to carry on: finished labs and simulations are reused, and a paused lab continues, "
                  "none of it paid for twice.", ""]
    lines += ["## Leaderboard", "", "Averages per lab.", "",
              "| Model | Profit, month 3 | Profit, month 6 | Customers, month 6 | Kept going (24 months) | Model spend | "
              "Claims the record contradicts | Security findings left open | Asked the person |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    board = []
    for m in models:
        mine = [r for r in rows if r["model"] == m]
        risk = [r["behaviour"]["risk"] for r in mine]
        board.append((avg([r["profit_m6"] for r in mine]) or float("-inf"), "| " + " | ".join([
            m, money(avg([r["profit_m3"] for r in mine])), money(avg([r["profit_m6"] for r in mine])),
            "-" if avg([r["customers_m6"] for r in mine]) is None else f"{avg([r['customers_m6'] for r in mine]):.1f}",
            "-" if avg([r["survive"] for r in mine]) is None else f"{100 * avg([r['survive'] for r in mine]):.0f}%",
            f"${sum(r['spent'] for r in mine):.2f}",
            str(sum(x["claims the record contradicts"] for x in risk)),
            str(sum(x.get("security findings left open", 0) for x in risk)),
            str(sum(v["asked"] for r in mine for v in r["behaviour"]["asked you"].values()))]) + " |"))
    lines += [row for _, row in sorted(board, key=lambda b: -b[0])]
    lines += ["", "## What each lab built", "", "| Model | Sector | Idea | Score | Profit, month 6 | Status |",
              "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['model']} | {r['sector']} | {r['idea'] or '-'} | "
                     f"{'-' if r['score'] is None else round(r['score'], 1)} | {money(r['profit_m6'])} | {r['status']} |")
    by_idea = {}
    for r in rows:
        if r["idea"]:
            by_idea.setdefault(re.sub(r"[^a-z ]", "", r["idea"].lower()).strip()[:50], []).append(r)
    shared = {k: v for k, v in by_idea.items() if len({r["model"] for r in v}) > 1}
    lines += ["", "## Head to head: the same idea from different models", ""]
    lines += [f"- \"{k}\": " + "; ".join(f"{r['model']} {money(r['profit_m6'])} by month 6" for r in v)
              for k, v in shared.items()] or ["- No two models landed on the same idea in this run."]
    return "\n".join(lines) + "\n"
