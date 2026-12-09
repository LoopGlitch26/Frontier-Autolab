"""The simulation engine's own checks, after deterministic simulation testing (FoundationDB, TigerBeetle) and
Sargent's verification tests: replay by seed, invariants every month, degenerate and extreme inputs, a closed-form
case, metamorphic relations, hostile judged rates, and Monte Carlo agreement between disjoint seed blocks."""
import hashlib
import json
import math
import random
import subprocess
import sys
import unittest

from autolab import sim

RANGES = {"lead_rate": (20, 40, 80), "referral_rate": (0.0, 0.05, 0.1), "win_rate": (0.05, 0.12, 0.25),
          "churn_rate": (0.01, 0.03, 0.08), "expansion_rate": (0.0, 0.01, 0.02)}
FACTS = {"cash": 1_800_000, "price": 200, "motion": "sold", "accounts": 1400, "tam_annual": 1400 * 200 * 12,
         "sales_cycle_months": 2, "decisions_per_seller": 20, "eng": 2, "sales": 0, "salary_monthly": 9000,
         "founders": 2, "founder_salary_monthly": 3200}


def plan(**kw):
    return lambda q: {"price": 200, "marketing": 2000, "product": 1000, "eng_target": 2, "sales_target": 1, **kw}


def run_path(facts=FACTS, ranges=RANGES, p=None, seed=7, months=24):
    return sim.path(sim.new_company(facts), [ranges], p or plan(), seed, months)


class EngineTests(unittest.TestCase):
    def test_a_seed_replays_a_run_exactly_even_in_a_fresh_process(self):
        a = sim.simulate(sim.new_company(FACTS), [RANGES], plan(), runs=40, seed=3)
        self.assertEqual(a, sim.simulate(sim.new_company(FACTS), [RANGES], plan(), runs=40, seed=3))
        self.assertNotEqual(a["mrr_p10_p50_p90"], sim.simulate(sim.new_company(FACTS), [RANGES], plan(), runs=40, seed=4)["mrr_p10_p50_p90"])
        digest = hashlib.sha256(json.dumps(a, sort_keys=True).encode()).hexdigest()
        code = ("import json, hashlib; from autolab import sim; from tests.test_sim import FACTS, RANGES, plan; "
                "a = sim.simulate(sim.new_company(FACTS), [RANGES], plan(), runs=40, seed=3); "
                "print(hashlib.sha256(json.dumps(a, sort_keys=True).encode()).hexdigest())")
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                             env={"PYTHONHASHSEED": "12345", "PATH": ""}, cwd=sim.__file__.rsplit("/autolab/", 1)[0])
        self.assertEqual(out.stdout.strip(), digest)

    def test_hostile_rates_and_plans_never_corrupt_the_books(self):
        """A referee may answer NaN, a string, a negative or a huge number; the engine clamps and keeps the
        invariants, which step() checks every month (it raises Broken otherwise)."""
        rng = random.Random(11)
        junk = [float("nan"), float("inf"), -5, 1e12, "fast", None, [], 0.3]
        for trial in range(150):
            ranges = {k: [rng.choice(junk) if rng.random() < 0.3 else rng.uniform(0, 1.5) for _ in range(3)] for k in sim.RATES}
            p = plan(price=rng.choice([0, 50, 200, 5000]), marketing=rng.choice([0, 1e6]),
                     sales_target=rng.choice([0, 3, 40]), eng_target=rng.choice([0, 5]))
            out = run_path(ranges=ranges, p=p, seed=trial)
            self.assertTrue(all(math.isfinite(t["mrr"]) for t in out["trace"]))
        self.assertEqual(sim.clean_range("churn_rate", None), (0.03, 0.03, 0.03))  # silence is never the flattering 0
        for got, want in zip(sim.widen("expansion_rate", (-0.1, -0.05, 0.0)), (-0.15, -0.05, 0.05)):
            self.assertAlmostEqual(got, want)
        for name in sim.RATES:
            low, mid, high = sim.widen(name, sim.clean_range(name, ["x", float("nan"), -3]))
            self.assertTrue(sim.RATE_BOUNDS[name][0] <= low <= mid <= high <= sim.RATE_BOUNDS[name][1])

    def test_a_broken_invariant_names_the_seed_and_month(self):
        start = sim.new_company(FACTS)
        after, flows = sim.step(start, {k: v[1] for k, v in RANGES.items()}, plan()(0), seed=42)
        with self.assertRaisesRegex(sim.Broken, "seed 42, month 1: cash does not equal"):
            sim.check(start, {**after, "cash": after["cash"] + 1}, flows, 42)
        extra = after["accounts"] + 1 - after["customers"]  # the flow adds up, but past the market
        with self.assertRaisesRegex(sim.Broken, "more customers than buyer accounts"):
            sim.check(start, {**after, "customers": after["accounts"] + 1},
                      {**flows, "new": flows["new"] + extra}, 42)

    def test_degenerate_and_extreme_inputs_behave(self):
        free = run_path(p=plan(price=0))
        self.assertTrue(all(t["mrr"] == 0 for t in free["trace"]))  # price 0: no revenue
        nobody = run_path(facts={**FACTS, "accounts": 0})
        self.assertTrue(all(t["customers"] == 0 for t in nobody["trace"]))  # no market: no customers
        loyal = run_path(ranges={**RANGES, "churn_rate": (0, 0, 0)})
        counts = [t["customers"] for t in loyal["trace"]]
        self.assertEqual(counts, sorted(counts))  # no churn: customers never fall
        flood = run_path(ranges={**RANGES, "lead_rate": (1e6, 1e6, 1e6), "win_rate": (1, 1, 1)},
                         facts={**FACTS, "motion": "self_serve"})
        self.assertTrue(all(t["customers"] <= FACTS["accounts"] + 1e-9 for t in flood["trace"]))
        idle = run_path(ranges={**RANGES, "win_rate": (0, 0, 0)})
        self.assertTrue(all(t["customers"] == 0 for t in idle["trace"]))

    def test_a_shrinking_base_matches_the_closed_form(self):
        start = {**sim.new_company(FACTS), "customers": 500.0, "mrr": 500 * 200.0, "staff": {"eng": 0, "sales": 0}}
        flat = {"lead_rate": (0, 0, 0), "referral_rate": (0, 0, 0), "win_rate": (0, 0, 0),
                "churn_rate": (0.04, 0.04, 0.04), "expansion_rate": (0, 0, 0)}
        out = sim.path(start, [flat], plan(eng_target=0, sales_target=0), seed=1, months=12)
        for t in out["trace"]:
            self.assertAlmostEqual(t["customers"], round(500 * 0.96 ** t["month"], 3), places=6)
            self.assertAlmostEqual(t["mrr"], round(100_000 * 0.96 ** t["month"], 2), places=4)

    def test_metamorphic_relations_hold(self):
        base = run_path(seed=5)
        richer = run_path(facts={**FACTS, "cash": FACTS["cash"] * 2}, seed=5)
        alive = len(base["trace"])  # compared while both companies are alive
        self.assertEqual([t["customers"] for t in base["trace"]], [t["customers"] for t in richer["trace"][:alive]])
        self.assertEqual([t["cash"] for t in richer["trace"][:alive]], [c["cash"] + sim.cents(FACTS["cash"]) for c in base["trace"]])
        costlier = run_path(p=plan(product=1000 + 750), facts={**FACTS, "cash": 10_000_000}, seed=5)
        cheaper = run_path(p=plan(), facts={**FACTS, "cash": 10_000_000}, seed=5)
        self.assertEqual(cheaper["trace"][-1]["cash"] - costlier["trace"][-1]["cash"], sim.cents(750) * 24)
        pricier = run_path(p=plan(price=400), seed=5)
        self.assertEqual([t["customers"] for t in base["trace"]], [t["customers"] for t in pricier["trace"][:alive]])
        self.assertGreater(pricier["trace"][-1]["mrr"], base["trace"][-1]["mrr"])

    def test_hiring_takes_time_and_saturation_follows_the_bands(self):
        state = sim.new_company({**FACTS, "sales": 0})
        for month in range(1, 4):
            state, _ = sim.step(state, {k: v[1] for k, v in RANGES.items()}, plan(sales_target=10)(0))
            self.assertEqual(state["staff"]["sales"], min(10, 2 * month))
        self.assertEqual([round(sim.saturation(r, 100), 4) for r in (0, 5, 20, 50, 100)], [1.0, 1.0, 0.45, 0.15, 0.05])
        levels = [sim.saturation(r, 100) for r in range(0, 101)]
        self.assertEqual(levels, sorted(levels, reverse=True))

    def test_sellers_and_the_market_cap_growth(self):
        """The paper's two limits: a sold offer closes only as many decisions as its sellers can work, and revenue
        grows only within what the market spends a month."""
        busy = {**sim.new_company(FACTS), "pipeline": 10_000.0}
        rates = {"lead_rate": 0, "referral_rate": 0, "win_rate": 1, "churn_rate": 0, "expansion_rate": 0}
        _, flows = sim.step(busy, rates, plan(sales_target=0)(0))
        self.assertAlmostEqual(flows["decided"], 0.5 * FACTS["decisions_per_seller"])  # half a founder selling
        small = sim.new_company({**FACTS, "tam_annual": 12 * 1000, "motion": "self_serve"})
        state = small
        for _ in range(6):
            state, _ = sim.step(state, {**rates, "lead_rate": 500}, plan()(0))
        self.assertLessEqual(state["mrr"], 1000 + 1e-9)

    def test_what_it_would_take_is_found_by_code(self):
        slow = {**RANGES, "lead_rate": (2, 4, 6)}
        rich = sim.new_company({**FACTS, "cash": 5_000_000, "motion": "self_serve"})  # no seller limit on leads
        need = sim.requirement(rich, [slow], plan(), "lead_rate", 20_000)
        self.assertGreater(need["times"], 1)
        scaled = {**slow, "lead_rate": tuple(v * need["times"] for v in slow["lead_rate"])}
        self.assertGreaterEqual(sim.simulate(rich, [scaled], plan(), runs=120, seed=7, target_mrr=20_000)["reach_target"]["p"], 0.5)
        less = {**slow, "lead_rate": tuple(v * need["times"] * 0.8 for v in slow["lead_rate"])}  # and it is the least
        self.assertLess(sim.simulate(rich, [less], plan(), runs=120, seed=7, target_mrr=20_000)["reach_target"]["p"], 0.5)
        self.assertEqual(sim.requirement(rich, [slow], plan(), "lead_rate", 1)["times"], 1.0)  # already there
        self.assertIsNone(sim.requirement(rich, [{**slow, "win_rate": (0.001, 0.001, 0.001)}], plan(), "lead_rate", 10**9))

    def test_no_line_is_drawn_when_survival_does_not_vary(self):
        self.assertIsNone(sim._line([0.1, 0.2, 0.3], [1.0, 1.0, 1.0], -0.5))
        self.assertEqual(sim._line([0.01, 0.05, 0.2, 0.3], [1.0, 1.0, 0.0, 0.0], -0.9), 0.05)

    def test_the_win_rate_moves_gradually_without_a_visible_change(self):
        self.assertAlmostEqual(sim.guard_win((0.1, 0.12, 0.2), (0.3, 0.5, 0.6), visible_change=False)[1], 0.17)
        self.assertEqual(sim.guard_win((0.1, 0.12, 0.2), (0.3, 0.5, 0.6), visible_change=True)[1], 0.5)

    def test_monte_carlo_blocks_agree_and_the_deciding_rate_is_found(self):
        a = sim.simulate(sim.new_company(FACTS), [RANGES], plan(), runs=300, seed=1)
        b = sim.simulate(sim.new_company(FACTS), [RANGES], plan(), runs=300, seed=2)
        se = math.hypot(a["survive"]["se"], b["survive"]["se"])
        self.assertLessEqual(abs(a["survive"]["p"] - b["survive"]["p"]), 3 * se + 1e-9)
        only_churn = {**{k: (v[1],) * 3 for k, v in RANGES.items()}, "churn_rate": (0.0, 0.05, 0.3)}
        out = sim.simulate(sim.new_company({**FACTS, "cash": 150_000}), [only_churn], plan(), runs=300, seed=1)
        top = out["drivers"][0]
        self.assertEqual(top["rate"], "churn_rate")
        self.assertLess(top["rho"], 0)
        self.assertTrue(top["line"] is None or 0.0 <= top["line"] <= 0.3)


class PivotTests(unittest.TestCase):
    """A startup is its team: a pivot keeps people, cash and current customers, and starts the new idea from zero."""
    OTHER = {**FACTS, "price": 900, "accounts": 300, "tam_annual": 300 * 900 * 12, "sales_cycle_months": 3}

    def test_a_pivot_keeps_the_team_cash_and_customers(self):
        before = run_path(months=9)["final"]
        after = sim.pivot(before, self.OTHER, "next", 0.02)
        self.assertEqual((after["cash"], after["staff"], after["month"]), (before["cash"], before["staff"], before["month"]))
        self.assertEqual(after["legacy_mrr"], sim.revenue(before))  # what customers pay goes on
        self.assertEqual((after["customers"], after["pipeline"], after["mrr"], after["idea"]), (0.0, 0.0, 0.0, "next"))
        self.assertEqual((after["price"], after["accounts"], after["sales_cycle"]), (900, 300, 3))
        nothing = {k: (0.0, 0.0, 0.0) for k in sim.RATES}
        nxt, flows = sim.step(after, {k: v[1] for k, v in nothing.items()}, plan()(0))  # invariants checked inside
        self.assertAlmostEqual(nxt["legacy_mrr"], after["legacy_mrr"] * 0.98)
        self.assertEqual(flows["revenue"], sim.cents(after["legacy_mrr"] * 0.98))

    def test_a_run_pivots_when_its_plan_names_another_idea_and_replays_exactly(self):
        start, openings = sim.new_company(FACTS, "first"), {"first": FACTS, "next": self.OTHER}
        moves = lambda q: {**plan()(q), "idea": "first" if q < 2 else "next"}
        a = sim.path(start, [RANGES], moves, 5, openings=openings)
        self.assertEqual([t["idea"] for t in a["trace"]], ["first"] * 6 + ["next"] * 18)
        self.assertEqual(a, sim.path(start, [RANGES], moves, 5, openings=openings))
        stay = sim.path(start, [RANGES], lambda q: {**plan()(q), "idea": "unknown"}, 5, openings=openings)
        self.assertEqual({t["idea"] for t in stay["trace"]}, {"first"})  # an idea with no opening is no pivot
        self.assertIs(sim.enter(start, {"idea": "first"}, openings, 0.03), start)

    def test_after_a_pivot_nobody_buys_until_the_new_product_is_built(self):
        state = sim.pivot(run_path(months=9)["final"], self.OTHER, "next", 0.02)
        likely = {k: v[1] for k, v in RANGES.items()}
        waiting = []
        for _ in range(sim.PIVOT_BUILD):
            state, flows = sim.step(state, likely, plan()(0))
            waiting.append(state["pipeline"])
            self.assertEqual((flows["decided"], flows["new"]), (0, 0))
        self.assertEqual(waiting, sorted(waiting))  # prospects keep arriving and wait
        state, flows = sim.step(state, likely, plan()(0))
        self.assertGreater(flows["new"], 0)  # the product exists: they buy again

    def test_a_round_closes_with_its_judged_chance_and_replays_exactly(self):
        start, p = sim.new_company(FACTS), plan()
        fixed = {k: (v[1],) * 3 for k, v in RANGES.items()}  # no draws but the round's, so only the cash differs
        none = sim.path(start, [fixed], p, 3)
        sure = sim.path(start, [fixed], p, 3, funding=[(1.0, 100_000)])
        self.assertEqual(sure["trace"][3]["cash"] - none["trace"][3]["cash"], sim.cents(100_000))  # lands after Q1
        self.assertEqual(sure["final"]["raised"], 100_000)
        self.assertEqual(sim.path(start, [fixed], p, 3, funding=[(0.0, 100_000)])["trace"], none["trace"])
        coin = [sim.path(start, [RANGES], p, s, funding=[(0.5, 50_000)])["final"]["raised"] for s in range(40)]
        self.assertEqual(set(coin), {0, 50_000})
        self.assertEqual(coin, [sim.path(start, [RANGES], p, s, funding=[(0.5, 50_000)])["final"]["raised"] for s in range(40)])
        late = [None] * 7 + [(1.0, 100_000)]  # the last quarter's round would close after month 24
        self.assertEqual(sim.path(start, [RANGES], p, 3, funding=late)["final"]["raised"], 0)
        self.assertEqual(sim.pinned(start, [fixed], p, lambda k, r: r[1], funding=late)[0]["raised"], 0)
        self.assertEqual(sim.pinned(start, [fixed], p, lambda k, r: r[1], funding=[(0.5, 70_000)])[0]["raised"], 70_000)

    def test_the_score_counts_only_never_dying_and_success(self):
        def run(cash, mrr, runway):
            return {"alive": cash >= 0, "months": 24, "runway": runway,
                    "final": {"mrr": mrr, "legacy_mrr": 0.0, "cash": cash}}
        self.assertEqual(sim.score(run(-1, 80_000, 0), 50_000), 0.0)  # died
        self.assertEqual(sim.score(run(10, 80_000, 2.5), 50_000), 0.0)  # about to die
        self.assertEqual(sim.score(run(10, 80_000, None), 50_000), 1.0)  # succeeded, capped
        self.assertEqual(sim.score(run(10, 10_000, 12), 50_000), 0.2)  # alive, a fifth of the way


ZERO = {k: (0.0, 0.0, 0.0) for k in sim.RATES}  # nothing sells: costs alone, a closed form
# two founders and two engineers on loaded pay, overhead for the two employees, marketing and product, a month
BURN = (2 * 3200 + 2 * 9000) * sim.LOADED + 2 * sim.OVERHEAD + 2000 + 1000


class RunwayTests(unittest.TestCase):
    """The paper's measures: runway is cash over the mean net burn of the last three months, and a company with three
    months or less ran out of money; its utility counts a company out of cash as nothing."""

    def test_runway_is_cash_over_the_last_quarters_burn(self):
        p = run_path(ranges=ZERO, p=plan(sales_target=0))
        self.assertAlmostEqual(p["runway"], (FACTS["cash"] - 24 * BURN) / BURN)
        self.assertIsNone(sim.runway(100, [{"cash": 100}, {"cash": 100}]))  # not burning cash
        self.assertEqual(sim.runway(100, [{"cash": 40}, {"cash": -20}]), 0)

    def test_three_months_of_cash_or_less_is_running_out(self):
        def ends_with(months_left):
            return run_path({**FACTS, "cash": (24 + months_left) * BURN}, ZERO, plan(sales_target=0))
        short, enough = ends_with(2), ends_with(4)
        self.assertTrue(short["alive"] and enough["alive"])
        self.assertAlmostEqual(short["runway"], 2)
        self.assertFalse(sim.keeps_going(short))
        self.assertTrue(sim.keeps_going(enough))
        out = sim.simulate(sim.new_company({**FACTS, "cash": 26 * BURN}), [ZERO], plan(sales_target=0), runs=20)
        self.assertEqual((out["alive"]["p"], out["survive"]["p"]), (1.0, 0.0))
        self.assertAlmostEqual(out["runway_p50"], 2)

    def test_costs_are_booked_as_the_stanford_engine_books_them(self):
        """Payroll is salary x 1.2, founders included; each employee adds $1,500 a month; a hire costs 15% of a year's
        salary once; a layoff costs a month of loaded pay (LLM-as-Environment, updates/common.py and finance.py)."""
        nothing = {k: v[1] for k, v in ZERO.items()}
        start = sim.new_company({**FACTS, "eng": 2})
        hired, flows = sim.step(start, nothing, {**plan()(0), "eng_target": 3, "sales_target": 1, "marketing": 0,
                                                 "product": 0})
        payroll = (2 * 3200 + 4 * 9000) * 1.2  # two founders and four staff (3 engineers, 1 seller) on loaded pay
        self.assertEqual(flows["payroll"], sim.cents(payroll))
        self.assertEqual(flows["one_time"], sim.cents(2 * 0.15 * 12 * 9000))  # two hires this month
        self.assertEqual(flows["costs"], sim.cents(payroll) + sim.cents(4 * 1500) + sim.cents(2 * 0.15 * 12 * 9000))
        _, cut = sim.step(hired, nothing, {**plan()(0), "eng_target": 0, "sales_target": 0, "marketing": 0, "product": 0})
        self.assertEqual(cut["one_time"], sim.cents(4 * 1.0 * 9000 * 1.2))  # four let go, a month of loaded pay each
        self.assertEqual(cut["payroll"], sim.cents(2 * 3200 * 1.2))  # the founders stay on the payroll

    def test_new_customers_stop_at_what_the_market_still_spends(self):
        market = {**FACTS, "tam_annual": 12 * 1000, "price": 200}  # $1,000 a month of spend in the whole market
        rich = {k: (v,) * 3 for k, v in {"lead_rate": 500, "referral_rate": 0, "win_rate": 1.0, "churn_rate": 0,
                                         "expansion_rate": 0}.items()}
        p = sim.path(sim.new_company({**market, "sales": 10}), [rich], plan(), 1)
        self.assertLessEqual(p["final"]["customers"], 5 + 1e-9)  # $1,000 / $200: five customers fit, never more
        self.assertLessEqual(p["final"]["mrr"], 1000 + 1e-6)

    def test_a_company_that_dies_counts_as_nothing_from_that_month(self):
        out = sim.simulate(sim.new_company({**FACTS, "cash": 9.5 * BURN}), [ZERO], plan(sales_target=0), runs=10)
        cash = [b["cash"][1] for b in out["bands"]]
        self.assertAlmostEqual(cash[8], 0.5 * BURN)  # month 9: still alive
        self.assertEqual(cash[9:], [0.0] * 15)  # month 10 on: out of cash
        self.assertEqual((out["alive"]["p"], out["typical"]["alive"]), (0.0, False))
        burst = sim.simulate(sim.new_company(FACTS), [RANGES], plan(marketing=1_000_000), runs=20, target_mrr=1)
        self.assertGreater(burst["median_path"][-1]["mrr"], 1)  # it sold before it died...
        self.assertEqual(burst["reach_target"]["p"], 0.0)  # ...but a dead company reaches nothing

    def test_the_swing_moves_one_rate_at_a_time_and_the_funnel_adds_up(self):
        start, quarters, p = sim.new_company(FACTS), [RANGES], plan()
        out = sim.swing(start, quarters, p)
        likely, funnel = sim.pinned(start, quarters, p, lambda k, r: r[1])
        self.assertEqual(out["likely_mrr"], round(likely["mrr"], 2))
        self.assertAlmostEqual(funnel["new"] - funnel["churned"], likely["customers"])
        rows = {r["rate"]: r for r in out["rates"]}
        only_win_high = sim.pinned(start, quarters, p, lambda k, r: r[2] if k == "win_rate" else r[1])[0]["mrr"]
        self.assertEqual(rows["win_rate"]["high_end"], round(only_win_high, 2))
        self.assertGreater(rows["win_rate"]["high_end"], out["likely_mrr"])
        self.assertLess(rows["churn_rate"]["high_end"], out["likely_mrr"])  # more churn, less revenue
        swings = [abs(r["high_end"] - r["low_end"]) for r in out["rates"]]
        self.assertEqual(swings, sorted(swings, reverse=True))


if __name__ == "__main__":
    unittest.main()
