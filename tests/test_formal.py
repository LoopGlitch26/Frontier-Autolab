"""The Lean proofs in formal/ checked against the Python they model.

formal/Autolab.lean models the simulation's deterministic rules (autolab/sim.py) and the spend gate
(autolab/engine.py) in exact integers and proves them. Its `main` runs the proved functions on the cases this test
sends; this test runs the Python on the same cases and compares, so a proof about the model is a claim about the code
only as far as these comparisons hold. Cases come from one seed, so any failure replays. See formal/README.md.
"""
import inspect
import pathlib
import random
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from fractions import Fraction

from autolab import engine as engine_mod
from autolab import sim
from autolab.db import DB, Bus
from autolab.engine import Engine, Stopped

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = ROOT / "formal" / "Autolab.lean"
LEAN = shutil.which("lean")
SEED = 20261205
RESERVE, RAISE, HOLD = 5, 500, 200  # cents: CALL_RESERVE, the $5 an approval adds to the cap, CALL_HOLD
OPS = ("fund", "pivot", "score", "grade", "book", "gate", "hold")


def lean_source_without_comments():
    text = MODEL.read_text(encoding="utf-8")
    text = re.sub(r"/-.*?-/", " ", text, flags=re.S)
    return re.sub(r"--[^\n]*", " ", text)


def grade_expression():
    """The grade exactly as Engine._operate computes it, so the test runs the engine's own line."""
    found = re.search(r"^\s*grade = (.+?)\s*$", inspect.getsource(Engine._operate), re.M)
    return compile(found.group(1), "Engine._operate", "eval")


# ---------- cases: each has the line the Lean checker reads and what the Python needs ----------

def fund_cases(rng, n=1000):
    base = sim.new_company({})
    out = []
    for _ in range(n):
        alive, month = rng.random() < 0.8, rng.randint(0, 26)
        horizon = rng.choice([sim.MONTHS, sim.MONTHS, 12, 30])
        cash, raised = rng.randint(-10 ** 9, 10 ** 9), rng.randint(0, 10 ** 9)
        has = rng.random() < 0.9
        amount = rng.choice([rng.randint(1, 2 * 10 ** 9), rng.randint(1, 100), 0, -rng.randint(1, 10 ** 6)])
        out.append({"line": f"fund {int(alive)} {month} {horizon} {cash} {raised} {int(has)} {amount}",
                    "state": {**base, "alive": alive, "month": month, "cash": cash, "raised": raised / 100},
                    "offer": (rng.random(), amount / 100) if has else None, "months": horizon})
    return out


def pivot_cases(rng, n=500):
    out = []
    for _ in range(n):
        month, cash, alive = rng.randint(0, 24), rng.randint(-10 ** 8, 10 ** 9), rng.random() < 0.9
        eng, sales = rng.randint(0, 50), rng.randint(0, 50)
        cust, pipe = rng.randint(0, 10 ** 7), rng.randint(0, 10 ** 7)
        mrr, legacy, lc = rng.randint(0, 10 ** 9), rng.choice([0, rng.randint(0, 10 ** 8)]), rng.randint(0, 1000)
        building, raised = rng.randint(0, 3), rng.randint(0, 10 ** 9)
        price, accounts, tam, gm = rng.randint(0, 10 ** 7), rng.randint(1, 10 ** 8), rng.randint(0, 10 ** 11), rng.randint(0, 1000)
        idea, churn = rng.randint(1, 9), rng.randint(-300, 1300)
        state = {**sim.new_company({}), "month": month, "cash": cash, "alive": alive, "idea": "idea0",
                 "staff": {"eng": eng, "sales": sales}, "customers": cust / 1000, "pipeline": pipe / 1000,
                 "mrr": mrr / 100, "legacy_mrr": legacy / 100, "legacy_churn": lc / 1000, "building": building,
                 "raised": raised / 100}
        facts = {"price": price / 100, "accounts": accounts, "tam_annual": tam * 12 / 100, "gross_margin": gm / 1000,
                 "motion": rng.choice(["sold", "self_serve"]), "sales_cycle_months": rng.uniform(0, 24),
                 "decisions_per_seller": rng.uniform(1, 500)}
        out.append({"line": f"pivot {month} {cash} {int(alive)} {eng} {sales} {cust} {pipe} {mrr} {legacy} {lc} "
                            f"{building} {raised} {price} {accounts} {tam} {gm} {idea} {churn}",
                    "state": state, "facts": facts, "idea": f"idea{idea}", "churn": churn / 1000})
    return out


def score_cases(rng, n=1500):
    months_total, out = sim.MONTHS, []
    for _ in range(n):
        alive = rng.random() < 0.85
        months = rng.choice([months_total] * 8 + [months_total - 1, 12, 0])
        start = rng.randint(0, 10 ** 8)
        cash, trace = start, []
        for _ in range(rng.choice([0, 1, 2, 3, 4, 5, 12, 24, 24, 24])):
            cash += rng.randint(-5 * 10 ** 6, 3 * 10 ** 6)
            trace.append(cash)
        if trace and rng.random() < 0.35:  # at, just above or just below RUNWAY_FLOOR months of cash
            span, t = min(sim.QUARTER, len(trace)), rng.randint(1, 10 ** 6)
            last = sim.RUNWAY_FLOOR * t + rng.choice([-1, 0, 0, 1])
            trace[-1] = last
            if len(trace) > span:
                trace[-span - 1] = last + span * t
            else:
                start = last + span * t
        target = rng.choice([sim.cents(50_000), 0, 50, 100, 150, rng.randint(0, 10 ** 8)])
        rev = max(0, rng.choice([0, target, target - 1, target + 1, rng.randint(0, 2 * max(target, 100)),
                                 rng.randint(0, 10 ** 9)]))
        out.append({"line": f"score {int(alive)} {months} {months_total} {start} {target} {rev} "
                            + " ".join(str(c) for c in trace),
                    "p": {"alive": alive, "months": months, "runway": sim.runway(start, [{"cash": c} for c in trace]),
                          "final": {"mrr": rev / 100, "legacy_mrr": 0.0}},
                    "target": target / 100, "months": months_total})
    return out


def grade_cases(rng, n=1000):
    out = []
    for _ in range(n):
        ub = rng.randint(0, 10000)
        up = rng.choice([rng.randint(0, 10000), ub, min(10000, ub + rng.randint(1, 10))])
        ua = rng.choice([rng.randint(0, 10000), ub, up, ub + 1, up - 1])
        has_best = rng.random() < 0.9
        out.append({"line": f"grade {ua} {ub} {up} {int(has_best)}", "ua": ua, "ub": ub, "up": up, "best": has_best})
    return out


def step_cases(rng, n=800):
    out = []
    for i in range(n):
        accounts = rng.randint(1, 100_000)
        state = sim.new_company({
            "cash": rng.uniform(-1e5, 2e6), "price": rng.uniform(0, 5000), "gross_margin": rng.uniform(0, 1),
            "motion": rng.choice(["sold", "self_serve"]), "accounts": accounts,
            "tam_annual": rng.choice([0, rng.uniform(1e4, 1e9)]), "sales_cycle_months": rng.uniform(0, 24),
            "decisions_per_seller": rng.uniform(1, 500), "eng": rng.randint(0, 10), "sales": rng.randint(0, 10),
            "salary_monthly": rng.uniform(0, 20_000), "founder_selling": rng.uniform(0, 1)})
        state.update(customers=rng.uniform(0, accounts), pipeline=rng.uniform(0, 5 * accounts),
                     mrr=rng.uniform(0, 1e6), legacy_mrr=rng.choice([0.0, rng.uniform(0, 1e5)]),
                     legacy_churn=rng.uniform(0, 1), building=rng.randint(0, 3), month=rng.randint(0, 23))
        rates = {"lead_rate": rng.uniform(0, 2000), "referral_rate": rng.uniform(-0.1, 2.2),
                 "win_rate": rng.uniform(-0.1, 1.1), "churn_rate": rng.uniform(-0.1, 1.1),
                 "expansion_rate": rng.uniform(-0.3, 0.6)}
        plan = {"eng_target": rng.randint(-2, 20), "sales_target": rng.randint(-2, 20), "price": rng.uniform(-10, 5000),
                "marketing": rng.uniform(0, 50_000), "product": rng.uniform(0, 50_000)}
        after, flows = sim.step(state, rates, plan, seed=i)
        out.append({"line": f"book {state['cash']} {flows['revenue']} {flows['costs']} {state['building']}",
                    "before": state, "after": after, "flows": flows})
    return out


def gate_cases(rng, n=200):
    out = []
    for _ in range(n):
        cap = rng.randint(1, 1000)
        spent = min(cap, max(0, rng.choice([0, cap, cap - RESERVE, cap - RESERVE - 1, cap - RESERVE + 1,
                                            rng.randint(0, cap)])))
        calls = [(0 if rng.random() < 0.85 else 1, rng.choice([1000, 1000, 0, rng.randint(0, 1000)]))
                 for _ in range(rng.randint(1, 8))]
        out.append({"line": f"gate {RESERVE} {RAISE} {HOLD} {spent} {cap} " + " ".join(f"{a} {k}" for a, k in calls),
                    "spent": spent, "cap": cap, "calls": calls})
    return out


def hold_cases(rng, n=400):
    """Interleavings of calls starting, calls settling and the person answering. The bookkeeping here only picks
    steps that won't block (a start that would wait for calls in flight); the Lean and the engine decide the results.
    A step is ("start", most), ("settle", i, per-mille charged) or ("ask", answer, most): no room and nothing in
    flight, so the person is asked, then the call starts."""
    out = []
    for _ in range(n):
        cap = rng.randint(1, 1500)
        spent = min(cap, max(0, rng.choice([0, cap, cap - RESERVE, cap - RESERVE - 1, cap - RESERVE + 1,
                                            rng.randint(0, cap)])))
        s, c, holds, stopped, steps, events = spent, cap, [], False, [], []
        for _ in range(rng.randint(1, 14)):
            most = rng.choice([HOLD, HOLD, 10, 500, rng.randint(1, 1000)])
            left = c - s - sum(holds)
            if holds and (stopped or left <= RESERVE or rng.random() < 0.45):
                i, k = rng.randrange(len(holds)), rng.choice([1000, 1000, 0, rng.randint(0, 1000)])
                s += holds.pop(i) * k // 1000
                steps.append(("settle", i, k))
                events.append(f"1 {i} {k}")
            elif not stopped and left <= RESERVE:
                a = 0 if rng.random() < 0.8 else 1
                if a == 0:
                    c += RAISE
                    holds.insert(0, min(c - s - sum(holds), most))
                stopped = a == 1
                steps.append(("ask", a, most))
                events += [f"2 {a} 0", f"0 {most} 0"]
            else:
                if not stopped:
                    holds.insert(0, min(left, most))
                steps.append(("start", most))
                events.append(f"0 {most} 0")
        out.append({"line": f"hold {RESERVE} {RAISE} {spent} {cap} " + " ".join(events), "spent": spent, "cap": cap,
                    "steps": steps})
    return out


class Charging:
    """A provider that keeps to its budget: attempt i charges shares[i] per mille of its budget, in whole cents, and
    replies replies[i] ("not json" makes _ask try again)."""

    def __init__(self, shares=(0,), replies=("{}",)):
        self.shares, self.replies, self.budgets = list(shares), list(replies), []

    def complete(self, system, prompt, budget, context=None):
        i = len(self.budgets)
        self.budgets.append(budget)
        return self.replies[i], (round(budget * 100) * self.shares[i] // 1000) / 100


def engine_with(provider, tmp):
    return Engine(DB(":memory:"), Bus(), tmp, providers={"claude-code": lambda m: provider})


def add_lab(engine, lab_id, spent, cap):
    engine.db.insert("labs", id=lab_id, goal="g", world="founder", status="running", provider="claude-code",
                     model="claude-code:claude-sonnet-5-5", independence="independent", spend_cap=cap, spent=spent,
                     cycles_total=1)
    engine.db.insert("agents", id=f"{lab_id}-ceo", lab_id=lab_id, role="ceo", name="CEO", title="CEO",
                     department="exec", job="j", state="idle")
    return engine.db.one("SELECT * FROM agents WHERE id = ?", f"{lab_id}-ceo")


@unittest.skipIf(LEAN is None, "lean is not on PATH: install Lean 4 (elan) to check the proofs against the Python")
class ProofsMatchThePython(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = random.Random(SEED)
        makers = {"fund": fund_cases, "pivot": pivot_cases, "score": score_cases, "grade": grade_cases,
                  "book": step_cases, "gate": gate_cases, "hold": hold_cases}
        cls.cases = {op: makers[op](rng) for op in OPS}
        lines = [c["line"] for op in OPS for c in cls.cases[op]]
        cls.proc = subprocess.run([LEAN, "--run", str(MODEL)], input="\n".join(lines) + "\n", capture_output=True,
                                  text=True, timeout=600, cwd=str(ROOT))
        answers = [line for line in cls.proc.stdout.splitlines() if line.startswith("= ")]
        cls.answers, i = {}, 0
        if cls.proc.returncode == 0 and len(answers) == len(lines):
            for op in OPS:
                cls.answers[op] = [[int(x) for x in a[2:].split()] for a in answers[i:i + len(cls.cases[op])]]
                i += len(cls.cases[op])

    def results(self, op):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout[-3000:] + self.proc.stderr[-3000:])
        self.assertIn(op, self.answers, "the Lean checker did not answer every case")
        return zip(self.cases[op], self.answers[op])

    def test_the_proofs_check_with_no_other_output(self):
        """`lean --run` elaborates every proof before it runs the checker: an error stops it, and a `sorry` or any
        other warning would print a line that is not an answer."""
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout[-3000:] + self.proc.stderr[-3000:])
        noise = [line for line in self.proc.stdout.splitlines() if line.strip() and not line.startswith("= ")]
        self.assertEqual(noise, [])
        self.assertEqual(self.proc.stderr.strip(), "")

    def test_funding_matches_the_model(self):
        for case, (cash, raised) in self.results("fund"):
            got = sim.fund(case["state"], case["offer"], case["months"])
            self.assertEqual(got["cash"], cash, case["line"])
            self.assertEqual(sim.cents(got["raised"]), raised, case["line"])

    def test_pivot_matches_the_model(self):
        for case, want in self.results("pivot"):
            got = sim.pivot(case["state"], case["facts"], case["idea"], case["churn"])
            seen = [got["month"], got["cash"], int(got["alive"]), got["staff"]["eng"], got["staff"]["sales"],
                    round(got["customers"] * 1000), round(got["pipeline"] * 1000), sim.cents(got["mrr"]),
                    sim.cents(got["legacy_mrr"]), round(got["legacy_churn"] * 1000), got["building"],
                    sim.cents(got["raised"]), sim.cents(got["price"]), got["accounts"], sim.cents(got["tam_monthly"]),
                    round(got["gross_margin"] * 1000)]
            self.assertEqual(seen, want[:16], case["line"])
            self.assertEqual(got["idea"], f"idea{want[16]}", case["line"])

    def test_score_matches_the_model(self):
        for case, (keeps, per_mille, num, den) in self.results("score"):
            p = case["p"]
            self.assertEqual(sim.keeps_going(p, case["months"]), bool(keeps), case["line"])
            got = sim.score(p, case["target"], case["months"])
            self.assertEqual(per_mille, num * 1000 // den, case["line"])  # theorem score_is_exact_floor
            if not keeps:
                self.assertEqual(got, 0.0, case["line"])
            elif num == den:
                self.assertEqual(got, 1.0, case["line"])
            else:
                self.assertLess(got, 1.0, case["line"])
                self.assertAlmostEqual(got, num / den, delta=1e-12, msg=case["line"])
                self.assertTrue(per_mille <= got * 1000 + 1e-6 < per_mille + 1 + 2e-6, case["line"])

    def test_grade_matches_the_model(self):
        expr, by_gap = grade_expression(), {}
        for case, (defined, per_mille, num, den) in self.results("grade"):
            ua, ub, up = case["ua"], case["ub"], case["up"]
            got = eval(expr, {}, {"ua": ua / 10000, "ub": ub / 10000, "best": "C1" if case["best"] else None,
                                  "up": up / 10000 if case["best"] else None})
            self.assertEqual(got is not None, bool(defined), case["line"])
            if got is None:
                continue
            self.assertEqual((num, den), (ua - ub, up - ub), case["line"])
            self.assertEqual(per_mille, (ua - ub) * 1000 // (up - ub), case["line"])
            if ua == ub:
                self.assertEqual(got, 0.0, case["line"])  # theorem grade_at_scripted
            if ua == up:
                self.assertEqual(got, 1.0, case["line"])  # theorem grade_at_best
            self.assertLessEqual(abs(Fraction(got) - Fraction(num, den)), Fraction(1, 2000) + Fraction(1, 10 ** 9),
                                 case["line"])
            by_gap.setdefault((ub, up), []).append((ua, got))
        for gap, grades in by_gap.items():  # theorem grade_mono
            ordered = [g for _, g in sorted(grades)]
            self.assertEqual(ordered, sorted(ordered), gap)

    def test_a_month_keeps_the_books_the_model_proves(self):
        for case, (cash, alive, building, quiet) in self.results("book"):
            before, after, flows = case["before"], case["after"], case["flows"]
            self.assertEqual(after["cash"], cash, case["line"])  # theorem step_cash
            self.assertEqual(after["alive"], bool(alive), case["line"])  # theorems step_dies, step_inv
            self.assertEqual(after["building"], building, case["line"])  # theorem steps_building
            if quiet:  # theorem building_no_sales
                self.assertEqual((flows["decided"], flows["new"]), (0.0, 0.0), case["line"])
            # the conclusions of step_income_is_revenue, flows_bounds, step_custInv, step_revInv and hire_bounds, on
            # the Python's own floats
            self.assertEqual(flows["revenue"], sim.cents(sim.revenue(after)), case["line"])
            self.assertTrue(0 <= flows["new"] <= flows["decided"] + 1e-9, case["line"])
            self.assertLessEqual(flows["new"], before["accounts"] - before["customers"] + 1e-6, case["line"])
            self.assertTrue(0 <= flows["churned"] <= before["customers"] + 1e-9, case["line"])
            self.assertTrue(0 <= after["customers"] <= after["accounts"] + 1e-9, case["line"])
            self.assertTrue(after["mrr"] >= 0 and after["legacy_mrr"] >= 0, case["line"])
            for fn in ("eng", "sales"):
                self.assertTrue(0 <= after["staff"][fn] <= before["staff"][fn] + sim.ONBOARD, case["line"])

    def test_the_spend_gate_matches_the_model(self):
        """Every call runs through the engine's own _ask and _spend_gate; only the provider and the person answering
        the approval are stand-ins. About a third of the time two calls in a row are one _ask whose first reply is
        not usable, so its retry is the second call (the model's `ask`, theorem ask_inv)."""
        self.assertEqual((round(engine_mod.CALL_RESERVE * 100), round(engine_mod.CALL_HOLD * 100)), (RESERVE, HOLD))
        self.assertIn("spend_cap = spend_cap + 5 ", inspect.getsource(Engine._spend_gate))
        rng, compared, retried = random.Random(SEED), 0, 0
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(None, tmp)
            for n, (case, want) in enumerate(self.results("gate")):
                lab_id, calls, j = f"lab{n}", case["calls"], 0
                agent = add_lab(engine, lab_id, case["spent"] / 100, case["cap"] / 100)
                while j < len(calls):
                    group = calls[j:j + (2 if j + 1 < len(calls) and rng.random() < 0.35 else 1)]
                    provider = Charging([k for _, k in group], ["not json"] * (len(group) - 1) + ["{}"])
                    engine.providers["claude-code"] = lambda m, p=provider: p
                    answers, asked = ["Raise by $5" if a == 0 else "Stop the lab" for a, _ in group], []
                    engine._approval = lambda *_, p=provider: (asked.append(len(p.budgets)), answers[len(p.budgets)])[1]
                    try:
                        engine._ask(lab_id, agent, "probe", "system", "prompt", {})
                    except Stopped:
                        pass
                    lab = engine._lab(lab_id)
                    ran = 0
                    for i in range(len(group)):  # attempt i of this _ask is the model's call j + i
                        w_asked, w_stopped, w_cap, w_spent, w_budget = want[5 * (j + i):5 * (j + i) + 5]
                        where = f"{case['line']} (call {j + i + 1} of a group of {len(group)})"
                        self.assertEqual(i in asked, bool(w_asked), where)
                        if not w_stopped:  # the model charged this call, so the engine made this attempt
                            self.assertEqual(sim.cents(provider.budgets[i]), w_budget, where)
                            ran += 1
                    self.assertEqual(len(provider.budgets), ran, where)
                    state = engine.db.one("SELECT state FROM agents WHERE id = ?", agent["id"])["state"]
                    self.assertEqual(state, "idle", where)  # a stop at a retry's gate does not leave it running
                    self.assertEqual(lab["status"] == "stopping", bool(w_stopped), where)
                    self.assertEqual(sim.cents(lab["spend_cap"]), w_cap, where)
                    self.assertEqual(sim.cents(lab["spent"]), w_spent, where)
                    self.assertLessEqual(sim.cents(lab["spent"]), sim.cents(lab["spend_cap"]), where)  # ask_inv
                    compared, retried, j = compared + len(group), retried + (len(group) == 2), j + len(group)
        self.assertGreater(compared, 500)
        self.assertGreater(retried, 100)

    def test_calls_in_flight_match_the_model(self):
        """Engine._hold and Engine._settle, the way calls running at the same time use them, step by step against
        the model's `happen` (theorem play_spent_within_cap). Only the person answering is a stand-in."""
        seen = {"settle": 0, "ask": 0, "start": 0, "past a stop": 0}
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(None, tmp)
            for n, (case, want) in enumerate(self.results("hold")):
                lab_id, inflight, e = f"lab{n}", [], 0  # inflight: the engine's budgets, newest first, as the model's
                agent = add_lab(engine, lab_id, case["spent"] / 100, case["cap"] / 100)
                for step in case["steps"]:
                    lab = engine._lab(lab_id)
                    stopped, held = lab["status"] == "stopping", engine.held.get(lab_id, 0)
                    left = sim.cents(lab["spend_cap"]) - sim.cents(lab["spent"]) - held
                    where, given = f"{case['line']} (step {e + 1}: {step})", -1
                    if step[0] == "settle":
                        budget = inflight.pop(step[1])
                        engine._settle(lab_id, agent["id"], budget, (sim.cents(budget) * step[2] // 1000) / 100)
                    else:
                        self.assertFalse(not stopped and left <= RESERVE and held, where)  # it would wait, not ask
                        asked = []
                        answer = "Raise by $5" if step[0] != "ask" or step[1] == 0 else "Stop the lab"
                        engine._approval = lambda *_: (asked.append("spend"), answer)[1]
                        try:
                            inflight.insert(0, engine._hold(lab_id, agent["id"], step[-1] / 100))
                            given = sim.cents(inflight[0])
                        except Stopped:
                            pass
                        self.assertEqual(asked, ["spend"] if step[0] == "ask" else [], where)
                        e += step[0] == "ask"  # the answer was the model's event before this start
                    seen["past a stop" if stopped else step[0]] += 1
                    lab = engine._lab(lab_id)
                    w_spent, w_cap, w_held, w_stopped, w_given = want[5 * e:5 * e + 5]
                    self.assertEqual(sim.cents(lab["spent"]), w_spent, where)
                    self.assertEqual(sim.cents(lab["spend_cap"]), w_cap, where)
                    self.assertEqual(engine.held.get(lab_id, 0), w_held, where)
                    self.assertEqual(lab["status"] == "stopping", bool(w_stopped), where)
                    if step[0] != "settle":
                        self.assertEqual(given, w_given, where)
                    self.assertLessEqual(sim.cents(lab["spent"]) + engine.held.get(lab_id, 0),
                                         sim.cents(lab["spend_cap"]), where)  # play_within
                    e += 1
                self.assertEqual(e * 5, len(want), case["line"])
        self.assertTrue(all(v > 50 for v in seen.values()), seen)


class ModelUnits(unittest.TestCase):
    def test_cents_are_the_model_unit(self):
        """The model counts money in whole cents; sim.cents turns a dollar amount into exactly those cents."""
        rng = random.Random(SEED)
        for c in [0, 1, -1, 5, 99, 100, 101] + [rng.randint(-10 ** 11, 10 ** 11) for _ in range(5000)]:
            self.assertEqual(sim.cents(c / 100), c)

    def test_the_model_has_no_unproved_steps(self):
        """An axiom or native_decide compiles without a warning, so the source is read for them too."""
        words = set(re.findall(r"[A-Za-z_]+", lean_source_without_comments()))
        self.assertEqual(words & {"sorry", "admit", "axiom", "native_decide"}, set())


class SpendGateRegressions(unittest.TestCase):
    """Two bugs the Lean model found in the engine as first written; each test failed before its fix."""

    def test_a_retried_call_stays_within_the_cap(self):
        """Lean's askAsWritten_breaks_cap: Engine._ask read the lab once, before its first attempt, so a retry after
        an unusable reply was given the same budget again and the gate did not run between them. With a $1.00 cap,
        nothing spent and a provider that keeps to each budget it is given, the lab spent $2.00 with no approval."""
        provider, asked = Charging([1000, 1000], ["not json", "{}"]), []
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(provider, tmp)
            engine._approval = lambda *_: (asked.append("spend"), "Raise by $5")[1]
            agent = add_lab(engine, "lab1", 0.0, 1.0)
            engine._ask("lab1", agent, "probe", "system", "prompt", {})
            lab = engine._lab("lab1")
        self.assertEqual(asked, ["spend"], provider.budgets)  # the retry found nothing left and asked
        self.assertLessEqual(lab["spent"], lab["spend_cap"], provider.budgets)

    def test_a_stop_at_the_retry_ends_the_call_cleanly(self):
        """The retry's gate runs after the agent is shown working: "Stop the lab" there stops the lab with nothing
        more spent, and the agent is idle with its time on the record."""
        provider = Charging([1000, 1000], ["not json", "{}"])
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(provider, tmp)
            engine._approval = lambda *_: "Stop the lab"
            agent = add_lab(engine, "lab1", 0.0, 1.0)
            with self.assertRaises(Stopped):
                engine._ask("lab1", agent, "probe", "system", "prompt", {})
            lab = engine._lab("lab1")
            state = engine.db.one("SELECT state FROM agents WHERE id = ?", agent["id"])["state"]
            activity = engine.db.all("SELECT * FROM activity WHERE agent_id = ?", agent["id"])
        self.assertEqual((lab["status"], sim.cents(lab["spent"]), len(provider.budgets)), ("stopping", 100, 1))
        self.assertEqual((state, len(activity)), ("idle", 1))

    def test_the_gate_decides_alike_at_exactly_the_reserve(self):
        """With exactly CALL_RESERVE ($0.05) left, `spent < spend_cap - CALL_RESERVE` on float dollars asked for some
        caps and let others through: $3.34 spent of $3.39 passed with no approval (3.39 - 0.05 is
        3.3400000000000003), $4.95 of $5.00 asked. In whole cents (the Lean model's gateAsks) every one asks."""
        asked = []
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(Charging(), tmp)
            engine._approval = lambda lab_id, agent_id, kind, question, options: (asked.append(kind), "Raise by $5")[1]
            agent = add_lab(engine, "lab1", 0.0, 1.0)
            decisions = {}
            for cap in range(RESERVE + 1, 2001):
                engine.db.update("labs", "lab1", spent=(cap - RESERVE) / 100, spend_cap=cap / 100)
                with self.assertRaises(ValueError, msg=cap):  # asking an agent a question uses the same rule
                    engine.chat("lab1", agent["id"], "a question")
                asked.clear()
                engine._spend_gate("lab1", agent["id"])
                decisions.setdefault(bool(asked), []).append(cap)
        self.assertEqual(set(decisions), {True}, {k: v[:5] for k, v in decisions.items()})

    def test_a_search_with_no_room_asks_first(self):
        """Web searches were charged after they ran and never passed the gate, so a lab with $0.01 left could run its
        three briefing searches, up to $0.10 each, with no approval. "Stop the lab" now stops before any search."""
        searched = []

        class Web:
            def search(self, query, charge=None):
                searched.append(query)
                charge(0.10)
                return []

        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(Charging(), tmp)
            engine._approval = lambda *_: "Stop the lab"
            engine.live_web = Web()
            agent = add_lab(engine, "lab1", 0.99, 1.0)
            engine.db.insert("agents", id="lab1-record", lab_id="lab1", role="record", name="The Record",
                             title="The Record", department="exec", job="j", state="idle")
            with self.assertRaises(Stopped):
                engine._tool("lab1", {"k": 1}, None, agent["id"], Web(), "search", {"query": "q"})
            with self.assertRaises(Stopped):  # the briefing records a failed search and goes on, but not a stop
                engine._briefing("lab1", {"k": 1})
            lab = engine._lab("lab1")
        self.assertEqual((searched, sim.cents(lab["spent"])), ([], 99))

    def test_every_way_the_lab_spends_holds_first(self):
        """The lab spends in model calls, working sessions and web searches. Only _settle adds to its spending, and
        every function that settles holds its budget first."""
        def using(text):
            return {name for name, fn in inspect.getmembers(Engine, inspect.isfunction) if text in inspect.getsource(fn)}

        self.assertEqual(using("UPDATE labs SET spent = spent +"), {"_settle"})
        self.assertEqual(using("self._settle("), {"_ask", "_work", "_search"})
        for name in ("_ask", "_work", "_search"):
            self.assertIn("self._hold(", inspect.getsource(getattr(Engine, name)), name)

    def test_with_no_room_a_call_waits_for_calls_in_flight_before_asking(self):
        """A call in flight may leave room when it settles, so the next call waits for it instead of asking the
        person (Lean: answer_waits_for_calls)."""
        asked, got = [], []
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(Charging(), tmp)
            engine._approval = lambda *_: (asked.append("spend"), "Raise by $5")[1]
            agent = add_lab(engine, "lab1", 0.0, 1.0)
            first = engine._hold("lab1", agent["id"], engine_mod.CALL_HOLD)  # all of the $1.00
            second = threading.Thread(target=lambda: got.append(engine._hold("lab1", agent["id"], engine_mod.CALL_HOLD)))
            second.start()
            second.join(0.5)
            waiting = second.is_alive()
            engine._settle("lab1", agent["id"], first, 0.10)
            second.join(5)
        self.assertEqual((first, waiting, got, asked), (1.0, True, [0.9], []))

    def test_with_spending_at_the_line_a_call_still_waits_for_calls_in_flight(self):
        """$0.95 spent of $1.00 and a $0.05 call in flight: the next call has no room, yet the person is asked only
        after the call in flight settles, since asking earlier could ask for room that call was about to free."""
        asked, got = [], []
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(Charging(), tmp)
            engine._approval = lambda *_: (asked.append("spend"), "Raise by $5")[1]
            agent = add_lab(engine, "lab1", 0.0, 1.0)
            small = engine._hold("lab1", agent["id"], 0.05)
            engine._settle("lab1", agent["id"], engine._hold("lab1", agent["id"], 0.95), 0.95)
            later = threading.Thread(target=lambda: got.append(engine._hold("lab1", agent["id"], engine_mod.CALL_HOLD)))
            later.start()
            later.join(0.5)
            before = (later.is_alive(), list(asked))
            engine._settle("lab1", agent["id"], small, 0.0)
            later.join(5)
        self.assertEqual((small, before, asked, got), (0.05, (True, []), ["spend"], [2.0]))

    def test_calls_at_the_same_time_stay_within_the_cap(self):
        """Calls running at the same time each passed the gate on the same `spent`: three on a $1.00 cap with nothing
        spent were each given $1.00 and spent $3.00 with no approval. Now the first holds the $1.00, the others wait
        for it, the person is asked once, and the two left share the raised cap."""
        provider, asked, lock = Charging([1000] * 3, ["{}"] * 3), [], threading.Lock()
        complete = provider.complete

        def slow(*args):
            with lock:
                out = complete(*args)
            time.sleep(0.2)  # the calls overlap
            return out

        provider.complete = slow
        with tempfile.TemporaryDirectory() as tmp:
            engine = engine_with(provider, tmp)
            engine._approval = lambda *_: (asked.append("spend"), time.sleep(0.3), "Raise by $5")[2]  # a person
            agent = add_lab(engine, "lab1", 0.0, 1.0)
            calls = [threading.Thread(target=engine._ask, args=("lab1", agent, "probe", "s", "p", {})) for _ in range(3)]
            for t in calls:
                t.start()
            for t in calls:
                t.join(30)
            lab = engine._lab("lab1")
        self.assertEqual((sorted(provider.budgets), asked), ([1.0, 2.0, 2.0], ["spend"]))
        self.assertEqual((sim.cents(lab["spent"]), sim.cents(lab["spend_cap"]), engine.held["lab1"]), (500, 600, 0))


if __name__ == "__main__":
    unittest.main()
