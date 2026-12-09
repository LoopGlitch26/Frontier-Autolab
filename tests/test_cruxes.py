"""Cruxes (org.CRUXES_RULE): at the board's pick and at each stay-or-pivot, the decider first writes the questions that
would change its call, from the side of whoever outside the company could make it fail. Judgment that writes its own
checklist, not a checklist to match; the published one that grades it stays out of every prompt."""
import json
import tempfile
import unittest

from autolab import org
from autolab.db import DB, Bus
from autolab.engine import Engine, cruxes_of
from autolab.providers import Mock
from tests.test_long_runs import drive

# words of the checklist that grades the cruxes (Mauboussin and Callahan, Measuring the Moat, Counterpoint Global):
# a prompt that said them would make the grade measure the prompt, not the judgment
HELD_OUT = ("switching cost", "network effect", "barrier", "moat", "five forces", "bargaining power",
            "economies of scale", "minimum efficient scale", "lock-in", "willingness to pay", "willingness to sell",
            "value chain", "roic", "colonel blotto", "learning curve", "substitute product")


class CruxTests(unittest.TestCase):
    def test_the_grader_s_checklist_never_reaches_a_prompt(self):
        for path in [org.SKILLS_DIR.parent / "org.py"] + sorted(org.SKILLS_DIR.glob("*/SKILL.md")):
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8").lower()
                self.assertEqual([w for w in HELD_OUT if w in text], [])

    def test_the_board_each_quarter_and_each_week_write_their_cruxes(self):
        asked = {}

        class Seen(Mock):
            def complete(self, system, prompt, budget, context=None):
                asked.setdefault((context or {}).get("call"), prompt)
                return super().complete(system, prompt, budget, context)

            def _decision(self, ctx, rng):  # a board that writes too many, too long
                return {**super()._decision(ctx, rng), "cruxes": Mock.DRY_CRUXES + [{"question": "x" * 900}] * 10}
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Seen()})
            lab = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                    cycles=1, target="validate")
            drive(engine, lab, [])
            engine.operate(lab, 5.0)
            drive(engine, lab, [])
            engine.run_week(lab, 5.0)
            drive(engine, lab, [])
            decision = engine.db.one("SELECT decision FROM cycles WHERE lab_id = ?", lab)["decision"]
            after = engine._lab(lab)
        for call in ("decision", "sim_plan", "ops_plan"):
            with self.subTest(call=call):
                self.assertIn("the questions whose answers would change this call", asked[call])
                self.assertIn("each party outside the company who could make it fail", asked[call])
        self.assertEqual(decision["cruxes"], Mock.DRY_CRUXES + [{"question": "x" * 300, "side": "", "answer": "",
                                                                 "known": False, "cites": []}] * 7)
        question = Mock.DRY_CRUXES[0]["question"]
        self.assertIn(question, json.dumps(after["sim"]))  # each simulated quarter's meeting keeps them
        self.assertIn(question, json.dumps(after["ops"]))  # and each real week's

    def test_a_model_s_cruxes_are_kept_as_short_text_whatever_it_sends(self):
        out = {"cruxes": [{"question": "Q" * 900, "side": {"x": 1}, "answer": None, "cites": ["B1", 7, {"a": 1}] * 5},
                          {"question": "  "}, "not a crux", {"question": "Second?", "cites": "B2"}] + [{"question": "q"}] * 9}
        kept = cruxes_of(out)
        self.assertEqual(len(kept), 8)
        self.assertEqual((len(kept[0]["question"]), kept[0]["answer"], kept[0]["cites"]),
                         (300, "", ["B1", "7", "B1", "7", "B1", "7"]))
        self.assertEqual(kept[1], {"question": "Second?", "side": "", "answer": "", "known": False, "cites": []})
        self.assertEqual(cruxes_of({"cruxes": "none"}), [])
        self.assertEqual(cruxes_of({}), [])

    def test_a_crux_is_answered_only_when_the_decider_says_so(self):
        """12-06, the first real board with cruxes: "Probably not ... Treat as unknown." showed as answered, and the
        person read "2 of 5 still open" where 3 were."""
        known = [c["known"] for c in cruxes_of({"cruxes": [
            {"question": "a", "answer": "Yes: three buyers paid.", "known": True},
            {"question": "b", "answer": "Probably not. No retention data exists. Treat as unknown."},
            {"question": "c", "answer": "Sellerboard charges $19 a month."},
            {"question": "d", "answer": "Sellerboard charges $19 a month.", "known": False},
            {"question": "e", "answer": "unknown", "known": "true"}]})]
        self.assertEqual(known, [True, False, True, False, False])


class CruxLedgerTests(unittest.TestCase):
    """What each chain of decisions believed and when it changed (12-07): the simulation's quarters, the real weeks and
    the board's cycles carry their open cruxes by id."""

    def test_a_carried_crux_gains_a_dated_entry_and_a_new_one_the_next_id(self):
        from autolab.engine import carry_cruxes, open_cruxes
        q1 = carry_cruxes([], [{"question": "Will a rival copy it?", "answer": "unknown", "known": False}], "Q1")
        q2 = carry_cruxes(q1, [{"id": "C1", "question": "Will a rival copy it?", "status": "sharpened",
                                "answer": "only one with a sales team"},
                               {"question": "Will buyers renew?", "answer": "yes, 9 of 10", "known": True},
                               {"id": "C9", "question": "An id never given", "status": "open"}], "Q2")
        self.assertEqual([c["id"] for c in q2], ["C1", "C2", "C3"])  # an unknown id starts a new crux
        self.assertEqual([(h["when"], h["status"]) for h in q2[0]["history"]], [("Q1", "open"), ("Q2", "sharpened")])
        self.assertEqual(q2[1]["history"][0]["status"], "answered")
        self.assertEqual([c["id"] for c in open_cruxes(q2)], ["C1", "C3"])
        self.assertEqual(len(q1[0]["history"]), 1)  # the ledger before is left as it was

    def test_the_quarters_the_weeks_and_the_cycles_each_carry_theirs(self):
        asked = {}

        class Seen(Mock):
            def complete(self, system, prompt, budget, context=None):
                ctx = context or {}
                asked[(ctx.get("call"), ctx.get("quarter"), ctx.get("week"), ctx.get("label"))] = prompt
                return super().complete(system, prompt, budget, context)
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Seen()})
            lab = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                    cycles=2, target="validate")
            drive(engine, lab, [])
            engine.operate(lab, 5.0)
            drive(engine, lab, [])
            for _ in range(3):
                engine.run_week(lab, 5.0)
                drive(engine, lab, [])
            after = engine._lab(lab)
            decisions = [c["decision"] for c in engine.db.all("SELECT decision FROM cycles WHERE lab_id = ? ORDER BY k",
                                                              lab)]
        carried = "[C1] Dry run: would a funded rival copy this within a year?"
        quarters = after["sim"]["agent"]["cruxes"]
        self.assertEqual([(h["when"], h["status"]) for h in quarters[0]["history"]][:4],
                         [("Q1", "open"), ("Q2", "open"), ("Q3", "answered"), ("Q4", "answered")])
        self.assertEqual(len(quarters), 1)  # carried, not asked anew every quarter
        self.assertIn(carried, next(p for (call, q, _, _), p in asked.items() if call == "sim_plan" and q == 1))
        self.assertNotIn(carried, next(p for (call, q, _, _), p in asked.items() if call == "sim_plan" and q == 3))
        weeks = after["ops"]["cruxes"][0]["history"]
        self.assertEqual([(h["when"], h["status"]) for h in weeks], [("Week 1", "open"), ("Week 2", "open"),
                                                                     ("Week 3", "answered")])
        self.assertEqual([(h["when"], h["status"]) for h in decisions[1]["crux_ledger"][0]["history"]],
                         [("Cycle 1", "open"), ("Cycle 2", "open")])
        self.assertIn(carried, next(p for (call, _, _, label), p in asked.items()
                                    if call == "decision" and label == "Cycle 2"))


if __name__ == "__main__":
    unittest.main()
