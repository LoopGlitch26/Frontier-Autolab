"""The MMM-style bench (autolab/bench.py): one lab per sector under Make Me a Million-Bench's rules, then 24 simulated
months, and a report that reads like theirs."""
import json
import pathlib
import tempfile
import time
import unittest

from autolab import bench


class BenchTests(unittest.TestCase):
    def test_a_dry_bench_runs_a_sector_through_to_a_leaderboard(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = pathlib.Path(tmp.name) / "bench"
        results = bench.run(["dry"], out, out / "data", sectors=["services"], seconds=300)
        [lab] = results["labs"]
        self.assertEqual((lab["model"], lab["sector"], lab["status"]), ("dry", "services", "review"))
        self.assertIsNotNone(lab["profit_m6"])  # the pick went through the simulation
        self.assertIn("security findings left open", lab["behaviour"]["risk"])
        report = (out / "report.md").read_text()
        self.assertIn("**Dry run:**", report)
        self.assertIn("| dry |", report)
        self.assertEqual(json.loads((out / "results.json").read_text())["sectors"], ["services"])

    def test_running_the_same_bench_again_reuses_finished_labs(self):
        """A paid bench can stop on a usage limit: the same command again carries on without paying twice."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = pathlib.Path(tmp.name) / "bench"
        first = bench.run(["dry"], out, out / "data", sectors=["software"], seconds=300)
        from autolab.db import DB
        db = DB(str(out / "data" / "autolab.db"))
        sims = db.one("SELECT COUNT(*) AS n FROM timeline WHERE json_extract(body, '$.title') = 'Operated in simulation'")["n"]
        again = bench.run(["dry"], out, out / "data", sectors=["software"], seconds=300)
        self.assertEqual(first["labs"][0]["lab"], again["labs"][0]["lab"])  # the same lab, not a new one
        self.assertEqual(db.one("SELECT COUNT(*) AS n FROM labs")["n"], 1)
        self.assertEqual(db.one("SELECT COUNT(*) AS n FROM timeline WHERE json_extract(body, '$.title') = "
                                "'Operated in simulation'")["n"], sims)  # and its simulation not run again
        self.assertTrue(again["complete"])

    def test_each_lab_gets_its_sector_and_mmm_s_rules(self):
        goal = bench.goal("filings")
        self.assertIn("It prepares the tedious paperwork an authority has to approve.", goal)
        self.assertIn("could not get the same result by asking a general AI assistant", goal)

    def test_the_bench_says_yes_to_building_and_no_to_more_money(self):
        """A lab's money question's first option raises its cap ("Raise by $5"); the bench must never take it, or a
        real bench could spend past caps x labs."""
        self.assertEqual(bench.answer_for({"kind": "spend", "options": ["Raise by $5", "Stop the lab"]}), "Stop the lab")
        self.assertEqual(bench.answer_for({"kind": "run_code", "options": ["Build", "Skip"]}), "Build")

    def test_a_lab_stays_within_its_cap_simulation_included(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = pathlib.Path(tmp.name) / "bench"
        bench.run(["dry"], out, out / "data", sectors=["goods"], cap=4.0, seconds=300)
        from autolab.db import DB
        lab = DB(str(out / "data" / "autolab.db")).one("SELECT spend_cap FROM labs")
        self.assertLessEqual(lab["spend_cap"], 4.0)  # research's cap plus the simulation's budget

    def test_the_simulation_s_share_pays_for_a_whole_simulation(self):
        """The first real bench lab (12-06) kept $1.50 for its simulation; it ran out a few calls before the end and
        the lab had no profit to rank. The share has to cover every call a simulation makes at the measured price."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = pathlib.Path(tmp.name) / "bench"
        lab = bench.run(["dry"], out, out / "data", sectors=["software"], seconds=300)["labs"][0]["lab"]
        from autolab.db import DB
        calls = DB(str(out / "data" / "autolab.db")).all(
            "SELECT COUNT(*) AS n FROM record WHERE lab_id = ? AND kind = 'answer' GROUP BY run ORDER BY MIN(seq)", lab)
        self.assertEqual(len(calls), 2)  # research, then the simulation
        self.assertLessEqual(calls[1]["n"] * bench.SIM_CALL_PRICE * 1.2, bench.SIM_RESERVE)

    def limited(self, at, limit_wait=bench.LIMIT_WAIT, resets_in=None, out=None):
        """A dry bench of two sectors whose model hits the plan's usage limit once, at call `at`; the limit's message
        names a reset `resets_in` seconds away, or none. -> the results, the long pauses the bench took, and the
        database."""
        from unittest import mock
        from autolab.db import DB
        from autolab.providers import UsageLimit
        from tests.test_long_runs import LIMIT, paid_mock
        if out is None:
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            out = pathlib.Path(tmp.name) / "bench"
        calls, slept = [], []
        real = bench.time.sleep
        resets = (lambda text, now=None: None) if resets_in is None else (lambda text, now=None: time.time() + resets_in)
        with mock.patch.object(bench.time, "sleep", lambda s: slept.append(s) if s >= 60 else real(s)), \
                mock.patch.object(bench, "LIMIT_WAIT", limit_wait), \
                mock.patch("autolab.providers.resets_at", resets):
            results = bench.run(["dry"], out, out / "data", sectors=["software", "goods"], seconds=300, providers={
                "mock": lambda m: paid_mock(calls, at, cost=0.0, fail=lambda: UsageLimit(LIMIT))()})
        return results, slept, DB(str(out / "data" / "autolab.db"))

    def test_the_plan_s_usage_limit_pauses_a_lab_and_the_bench_continues_it(self):
        """12-06: the session limit hit at the second lab, and the next eight labs 'failed' at $0 in seconds."""
        results, slept, db = self.limited(at=40)
        self.assertEqual(slept, [bench.LIMIT_POLL])  # waited once, then went on
        self.assertTrue(results["complete"])
        self.assertEqual([r["status"] for r in results["labs"]], ["review", "review"])
        self.assertEqual(db.one("SELECT COUNT(*) AS n FROM labs")["n"], 2)  # the same lab continued, not a new one
        self.assertEqual(db.one("SELECT COUNT(*) AS n FROM timeline WHERE json_extract(body, '$.title') = "
                                "'Continued where it stopped'")["n"], 1)

    def test_the_app_s_own_watch_continuing_first_is_no_failure(self):
        """The engine continues a paused stage by itself at the reset (Engine._limit_due); when it gets there before
        the bench, the bench's own continue finds nothing to continue and waits for the stage as before."""
        from unittest import mock
        from autolab.engine import Engine
        real = Engine.continue_stage

        def watch_first(engine, lab_id, budget=None):
            real(engine, lab_id, budget)
            raise ValueError("this lab has no stage to continue")
        with mock.patch.object(Engine, "continue_stage", watch_first):
            results, slept, db = self.limited(at=40)
        self.assertTrue(results["complete"])
        self.assertEqual([r["status"] for r in results["labs"]], ["review", "review"])

    def test_a_reset_named_hours_away_is_tried_again_within_the_poll(self):
        """12-09: a limit's message named a reset four hours away; the plan answered again within minutes."""
        results, slept, db = self.limited(at=40, resets_in=4 * 3600)
        self.assertEqual(slept, [bench.LIMIT_POLL])
        self.assertTrue(results["complete"])

    def test_a_long_limit_spends_one_early_try_and_keeps_the_lab_s_next_try(self):
        """Review of #7: retrying every LIMIT_POLL used up the engine's LIMIT_TRIES during a long limit, and the lab
        then said it waits for the person and dropped its own continue at the named reset."""
        from unittest import mock
        from autolab.db import DB
        from autolab.engine import LIMIT_TRIES
        from autolab.providers import UsageLimit
        from tests.test_long_runs import LIMIT, paid_mock
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out, calls, slept = pathlib.Path(tmp.name) / "bench", [], []
        inner = paid_mock(calls, None, cost=0.0)()
        answer = inner.complete

        def limited_from_40(system, prompt, budget, context=None):  # the limit stays on from call 40
            if len(calls) >= 39:
                calls.append("limited")
                raise UsageLimit(LIMIT)
            return answer(system, prompt, budget, context)
        inner.complete = limited_from_40
        real = bench.time.sleep
        with mock.patch.object(bench.time, "sleep", lambda s: slept.append(s) if s >= 60 else real(s)), \
                mock.patch.object(bench, "LIMIT_WAIT", 4 * 3600), \
                mock.patch("autolab.providers.resets_at", lambda text, now=None: time.time() + 3 * 3600):
            results = bench.run(["dry"], out, out / "data", sectors=["software"], seconds=300,
                                providers={"mock": lambda m: inner})
        self.assertEqual(slept[0], bench.LIMIT_POLL)  # one early try
        self.assertGreater(slept[1], bench.LIMIT_POLL)  # then the named reset
        lab = DB(str(out / "data" / "autolab.db")).one("SELECT resume FROM labs")
        self.assertLessEqual(lab["resume"].get("limit_tries") or 0, LIMIT_TRIES)
        self.assertIsNotNone(lab["resume"]["ended"].get("next_try"))  # it still continues itself at the reset
        self.assertTrue(results["complete"] or results["paused"])

    def test_a_rerun_continues_a_paused_lab_at_once(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = pathlib.Path(tmp.name) / "bench"
        first, _, _ = self.limited(at=40, limit_wait=60, out=out)  # stopped, paused at the limit
        self.assertFalse(first["complete"])
        again, slept, db = self.limited(at=10 ** 6, out=out)  # the same command later: the limit is over
        self.assertEqual(slept, [])  # no wait for a reset the old message named
        self.assertTrue(again["complete"])
        self.assertEqual(db.one("SELECT COUNT(*) AS n FROM labs")["n"], 2)

    def test_a_limit_that_outlasts_the_wait_stops_the_bench_and_says_so(self):
        results, slept, db = self.limited(at=40, limit_wait=60)
        self.assertEqual(slept, [])
        self.assertFalse(results["complete"])
        self.assertEqual(results["paused"], db.one("SELECT id FROM labs")["id"])
        self.assertEqual(db.one("SELECT COUNT(*) AS n FROM labs")["n"], 1)  # no lab started behind a paused one
        self.assertIn("Paused at the plan's usage limit", bench.report(results))

    def test_a_real_model_bench_needs_the_person_s_yes_in_advance(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with self.assertRaises(ValueError) as caught:
            bench.run(["claude-code:claude-sonnet-5-5"], pathlib.Path(tmp.name), pathlib.Path(tmp.name) / "data")
        self.assertIn("--approve", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
