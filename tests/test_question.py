"""Question mode (target="question"): one question in, one answer out, through the same research tools, checks, record
and signing as a bet (12-06); a number in an answer is read by code from a claim,
never typed by the agent."""
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from autolab import org, store
from autolab.db import DB, Bus
from autolab.engine import Engine
from autolab.store import held_elsewhere, hold_folder
from tests.test_long_runs import drive

QUESTION = "How many mid-sized firms are in the fixture data?"


class QuestionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name)
        self.lab = self.engine.create_lab(QUESTION, model="dry", target="question", independence="independent",
                                          cycles=1, spend_cap=2.0)
        self.assertEqual(drive(self.engine, self.lab, []), "finished")

    def test_the_app_s_lab_list_leaves_a_question_lab_out(self):
        """A question lab broke the app's whole list (`_stages` had no stages for it): after `autolab ask`, as the
        install guide has it, the page's GET /api/labs answered 404."""
        self.assertEqual(self.engine.labs(), [])

    def mid_run(self):
        """The lab as a stage leaves it while it runs (`_start_job`): running, under a run, resumable."""
        self.engine._set_lab(self.lab, status="running", run="run_mid",
                             resume={"stage": "research", "before": {}, "resumes": 0})

    def resumed(self):
        return any(e["body"].get("title") == "Resumed after a restart"
                   for e in self.engine.db.all("SELECT body FROM timeline WHERE lab_id = ?", self.lab))

    @unittest.skipIf(store.fcntl is None, "no fcntl on Windows: labs aren't locked there")
    def test_an_engine_beside_the_app_holds_its_lab_from_the_start(self):
        beside = Engine(DB(f"{self.tmp}/t.db"), Bus(), self.tmp, take_over=False)  # as `autolab ask` builds it
        lab = beside.create_lab(QUESTION, model="dry", target="question", independence="independent", cycles=1,
                                spend_cap=2.0)
        self.assertTrue(held_elsewhere(pathlib.Path(self.tmp) / "labs" / lab))
        self.assertEqual(drive(beside, lab, []), "finished")

    @unittest.skipIf(store.fcntl is None, "no fcntl on Windows: labs aren't locked there")
    def test_an_app_starting_before_the_ask_s_lab_runs_leaves_it(self):
        """The lock is taken before the row says the lab runs: an app starting between the row and the lab's first
        step would otherwise take it over."""
        beside = Engine(DB(f"{self.tmp}/t.db"), Bus(), self.tmp, take_over=False)
        apps = []
        with mock.patch.object(beside, "_launch", side_effect=lambda lab_id, stage: apps.append(
                Engine(DB(f"{self.tmp}/t.db"), Bus(), self.tmp))):
            lab = beside.create_lab(QUESTION, model="dry", target="question", independence="independent", cycles=1,
                                    spend_cap=2.0)
        self.assertEqual(beside._lab(lab)["status"], "running")
        self.assertFalse([e for e in beside.db.all("SELECT body FROM timeline WHERE lab_id = ?", lab)
                          if e["body"].get("title") in ("Resumed after a restart", "Lab stopped")])
        self.assertEqual(apps[0].threads, {})

    def test_the_app_leaves_a_lab_its_command_finished_as_the_app_started(self):
        """The app read the running labs, then each lock: an ask that finished and let go in between left a stale row,
        and the app ran the finished lab again."""
        self.mid_run()

        def let_go(app, lab_id):  # the ask finishes the lab and ends just as the app checks its lock
            self.engine._set_lab(lab_id, status="review")
            return False
        with mock.patch.object(Engine, "_run_elsewhere", autospec=True, side_effect=let_go):
            Engine(DB(f"{self.tmp}/t.db"), Bus(), self.tmp)
        self.assertEqual(self.engine._lab(self.lab)["status"], "review")
        self.assertFalse(self.resumed())

    @unittest.skipIf(store.fcntl is None, "no fcntl on Windows: labs aren't locked there")
    def test_a_lab_folder_that_can_t_be_opened_is_held_by_no_one(self):
        """The app started by checking each running lab's folder: one it couldn't open (permissions, or removed
        meanwhile) stopped the app from starting."""
        with mock.patch("autolab.store.os.open", side_effect=PermissionError(13, "Permission denied")):
            self.assertFalse(held_elsewhere(pathlib.Path(self.tmp) / "labs" / self.lab))

    @unittest.skipIf(store.fcntl is None, "no fcntl on Windows: labs aren't locked there")
    def test_the_app_leaves_a_lab_alone_while_the_command_running_it_lives(self):
        self.mid_run()
        held = hold_folder(pathlib.Path(self.tmp) / "labs" / self.lab)  # the `autolab ask` running it
        self.addCleanup(os.close, held)
        app = Engine(DB(f"{self.tmp}/t.db"), Bus(), self.tmp)  # the app starting meanwhile
        self.assertEqual(self.engine._lab(self.lab)["status"], "running")
        self.assertFalse(self.resumed())
        self.assertEqual(app.threads, {})

    def test_the_app_takes_over_a_lab_whose_command_ended(self):
        """An ask killed mid-run, or a spectrum stopped mid-question and run again: nobody holds the lab, so it is
        resumed like any other (skipping every question lab left a rerun spectrum waiting an hour, then failing)."""
        self.mid_run()
        app = Engine(DB(f"{self.tmp}/t.db"), Bus(), self.tmp)
        self.assertTrue(self.resumed())
        self.assertEqual(drive(app, self.lab, []), "finished")

    @unittest.skipIf(store.fcntl is None, "no fcntl on Windows: labs aren't locked there")
    def test_the_usage_limit_watcher_leaves_a_lab_another_process_runs(self):
        self.engine._set_lab(self.lab, status="stopped", resume={"stage": "research", "ended": {"next_try": 1}})
        held = hold_folder(pathlib.Path(self.tmp) / "labs" / self.lab)
        with mock.patch.object(self.engine, "continue_stage") as continued:
            self.assertEqual(self.engine._limit_due(now=10), [])
            os.close(held)  # the command ended
            self.assertEqual(self.engine._limit_due(now=10), [self.lab])
        continued.assert_called_once_with(self.lab)

    def test_a_question_gets_an_answer_whose_number_code_read_from_a_claim(self):
        r = self.engine.question_result(self.lab)
        self.assertEqual((r["question"], r["status"]), (QUESTION, "completed"))
        number = next(c for c in r["claims"] if c["id"] == r["value_claim"])
        self.assertEqual((number["type"], number["value"]), ("data", r["value"]))  # among its evidence, computed by code
        self.assertTrue(all(c["url"] for c in r["claims"]))  # every claim says where it came from
        answer = next(p for p in pathlib.Path(self.engine.data).rglob("answer.md")).read_text()
        self.assertIn(f"Value: {r['value']:g} (read by code from {r['value_claim']})", answer)
        self.assertEqual(self.engine._lab(self.lab)["status"], "review")

    def test_an_answer_rests_only_on_this_question_s_verified_claims(self):
        task = self.engine.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'question'", self.lab)
        self.engine.db.update("tasks", task["id"], status="in_progress")
        quote = next(c for c in self.engine.db.all("SELECT * FROM claims WHERE task_id = ?", task["id"]) if c["type"] == "quote")
        for args, why in (({"text": "x"}, "at least one claim"), ({"claim_ids": [quote["id"]]}, "at least one claim"),
                          ({"text": "x", "claim_ids": ["clm_made_up"]}, "not verified claims of this question"),
                          ({"text": "x", "claim_ids": [quote["id"]], "value_claim": quote["id"]}, "carries a number")):
            with self.subTest(args=args), self.assertRaises(ValueError) as caught:
                self.engine._answer(self.lab, task["id"], args)
            self.assertIn(why, str(caught.exception))
        with self.assertRaises(ValueError) as caught:  # a question never finishes the way a bet does
            self.engine._tool_call(self.lab, {"k": 1}, task["id"], None, object(), "complete", {"summary": "done"})
        self.assertIn("finishes with answer", str(caught.exception))

    def test_a_percentage_is_never_a_ratio_and_a_search_total_is_questioned_once(self):
        """12-07, a sealed fact-set round: two answers gave a ratio for a percentage, and two took a search's total for
        the question's own definition. Code checks both on every answer."""
        from autolab.web import OfflineWeb
        task = self.engine.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'question'", self.lab)
        web = OfflineWeb({}, datasets={"data://y2025.json": b'{"meta": {"count": 145}}',
                                       "data://y2024.json": b'{"meta": {"count": 99}}'})

        def tool(which, **args):
            return self.engine._tool(self.lab, {"k": 1}, task["id"], "agt_test", web, which, args)

        def ask(objective, value_claim):
            self.engine.db.update("tasks", task["id"], status="in_progress", objective=objective, params={})
            return self.engine._answer(self.lab, task["id"], {"text": "x", "claim_ids": [value_claim],
                                                             "value_claim": value_claim})
        a = tool("query_data", url="data://y2025.json", path="meta.count", measure="value")["claim_id"]
        b = tool("query_data", url="data://y2024.json", path="meta.count", measure="value")["claim_id"]
        ratio = tool("combine", name="2025 over 2024", claim_ids=[a, b], op="divide")["claim_id"]
        change = tool("combine", name="change", claim_ids=[a, b], op="percent_change")["claim_id"]
        percent = "By what percentage did the count change from 2024 to 2025?"
        with self.assertRaisesRegex(ValueError, "percent_of or percent_change"):
            ask(percent, ratio)
        self.assertAlmostEqual(ask(percent, change)["value"], 46.4646, places=3)
        self.assertEqual(ask("What is the ratio of the 2025 count to the 2024 count?", ratio)["answered"], True)
        self.assertEqual(ask("By how many percentage points did it change?", ratio)["answered"], True)
        # a search's total: questioned once, then taken as the agent's reasoned answer; never on its last turn
        phrase = 'How many works have the exact phrase "agents" in their title?'
        with self.assertRaisesRegex(ValueError, "search's stated total"):
            ask(phrase, a)
        self.engine.db.update("tasks", task["id"], status="in_progress")
        self.assertEqual(self.engine._answer(self.lab, task["id"], {"text": "the count endpoint is the definition",
                                                                    "claim_ids": [a], "value_claim": a})["value"], 145)
        self.engine.final_turn[task["id"]] = True
        self.assertEqual(ask(phrase, a)["value"], 145)

    def test_a_turn_written_as_invoke_blocks_runs_its_calls(self):
        """12-07, a sealed fact-set round: 14 of 22 research turns came back as <invoke> blocks; reading the reply as JSON
        took the filter argument for the whole reply, so nothing ran and a question failed after three turns."""
        from autolab.engine import turn_reply
        text = ('Counting the studies by name.\n<invoke name="query_data">\n<parameter name="url">https://clinicaltrials.'
                'gov/api/v2/studies?query.intr=x&pageSize=1000</parameter>\n<parameter name="path">studies</parameter>\n'
                '<parameter name="filter">{"protocolSection.armsInterventionsModule.interventions.name": {"contains": '
                '"x"}}</parameter>\n<parameter name="measure">count</parameter>\n</invoke>\n<invoke name="search">'
                '<parameter name="query">x trials 2025</parameter></invoke>')
        self.assertEqual(turn_reply(text)["actions"], [
            {"tool": "query_data", "args": {"url": "https://clinicaltrials.gov/api/v2/studies?query.intr=x&pageSize=1000",
                                            "path": "studies", "measure": "count", "filter": {
                                                "protocolSection.armsInterventionsModule.interventions.name":
                                                    {"contains": "x"}}}},
            {"tool": "search", "args": {"query": "x trials 2025"}}])
        both = turn_reply('{"say": "next", "notes": "n", "actions": [{"tool": "read", "args": {"source_id": "s"}}]}\n'
                          '<invoke name="search"><parameter name="query">q</parameter></invoke>')
        self.assertEqual((both["say"], [a["tool"] for a in both["actions"]]), ("next", ["read", "search"]))
        self.assertEqual(turn_reply('{"say": "s", "actions": []}'), {"say": "s", "actions": []})  # JSON as before
        # and the loop reads a turn that way: through the model call, as a real turn comes back
        from tests.test_long_runs import Scripted, lab_with
        with tempfile.TemporaryDirectory() as tmp:
            engine, agent = lab_with(Scripted([(text, 0.01)]), tmp)
            out = engine._ask("lab1", agent, "question_turn", "s", "p", {})
        self.assertEqual([a["tool"] for a in out["actions"]], ["query_data", "search"])
        # a degenerate reply (12-07: empty blocks, then hundreds of </invoke>) is no call: it is asked again
        degenerate = '\n<invoke name="query_data">\n</invoke>\n' + "</invoke>\n" * 50
        with self.assertRaises(ValueError):
            turn_reply(degenerate)
        self.assertEqual([a["tool"] for a in turn_reply(text + degenerate)["actions"]], ["query_data", "search"])
        with tempfile.TemporaryDirectory() as tmp:
            provider = Scripted([(degenerate, 0.01), (text, 0.01)])
            engine, agent = lab_with(provider, tmp)
            out = engine._ask("lab1", agent, "question_turn", "s", "p", {})
        self.assertEqual((provider.calls, [a["tool"] for a in out["actions"]]), (2, ["query_data", "search"]))

    def test_a_number_in_words_is_sent_back_once_for_its_claim(self):
        """12-07, round 3: an answer said 173.95 in its text and named no value_claim, so its number was none."""
        task = self.engine.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'question'", self.lab)
        quote = next(c for c in self.engine.db.all("SELECT * FROM claims WHERE task_id = ?", task["id"])
                     if c["type"] == "quote")

        def ask(text):
            self.engine.db.update("tasks", task["id"], status="in_progress")
            return self.engine._answer(self.lab, task["id"], {"text": text, "claim_ids": [quote["id"]]})
        self.engine.db.update("tasks", task["id"], params={})
        with self.assertRaisesRegex(ValueError, "names no value_claim"):
            ask("The rate was 173.95 yen per euro.")
        self.assertEqual(ask("The rate was 173.95 yen per euro.")["value"], None)   # the agent's call, once asked
        self.engine.db.update("tasks", task["id"], params={})
        self.assertEqual(ask("No such figure is published.")["answered"], True)   # no number: nothing to ask
        self.engine.db.update("tasks", task["id"], params={})
        self.engine.final_turn[task["id"]] = True   # never on its last turn
        self.assertEqual(ask("The rate was 173.95 yen per euro.")["answered"], True)

    def test_a_bet_cannot_answer(self):
        bet_lab = self.engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                         cycles=1, target="validate")
        drive(self.engine, bet_lab, [])
        bet = self.engine.db.one("SELECT id FROM tasks WHERE lab_id = ? AND kind != 'question'", bet_lab)["id"]
        with self.assertRaises(ValueError) as caught:
            self.engine._answer(bet_lab, bet, {"text": "x", "claim_ids": ["c"]})
        self.assertIn("a bet finishes with complete", str(caught.exception))

    def test_the_question_s_agent_is_not_told_it_tests_a_startup_bet(self):
        agent = {"title": "Researcher", "department": "Ideas", "job": "answers one question"}
        task = {"objective": QUESTION}
        text = org.question_system(agent) + org.question_prompt(task, "")
        for bet_framing in ("Your bet", "fact sheet", "whether customers would pay", "record_fact", "complete {"):
            self.assertNotIn(bet_framing, text)
        self.assertIn(org.DATA_SOURCES, text)  # the same public data the bets have
        self.assertIn(org.DATA_SOURCES, org.RESEARCH_TOOLS)
        for tools in (org.RESEARCH_TOOLS, org.QUESTION_TOOLS):  # a search's total is not the question's definition
            self.assertIn(org.SEARCH_TOTALS, tools)
        with self.assertRaises(ValueError):
            self.engine.create_lab(QUESTION, world="sim", target="question")


class LoadBearingTests(unittest.TestCase):
    """What an answer or a pick rests on, and whether one publisher carries it (12-07)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name)
        self.lab = self.engine.create_lab(QUESTION, model="dry", target="question", independence="independent",
                                          cycles=1, spend_cap=2.0)
        drive(self.engine, self.lab, [])
        self.task = self.engine.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'question'", self.lab)["id"]
        self.agent = self.engine._agent(self.lab, "ceo")["id"]

    def quote(self, url, text, quote):
        src = self.engine._save_source(self.lab, url, url, text)
        return self.engine._cite(self.lab, 1, self.task, self.agent, src["id"], quote)

    def test_publishers_are_registered_domains(self):
        from autolab.engine import publisher
        self.assertEqual({publisher("https://data.sec.gov/a"), publisher("https://www.sec.gov/b")}, {"sec.gov"})
        self.assertEqual(publisher("https://www.bbc.co.uk/news"), "bbc.co.uk")
        self.assertEqual(publisher("dryrun://market"), "dryrun")

    def test_an_answer_two_publishers_state_is_corroborated_and_one_publisher_twice_is_not(self):
        a = self.quote("https://ec.europa.eu/eurostat/x", "Population on 1 January 2025: 5,440,278 people in Ireland.",
                       "Population on 1 January 2025: 5,440,278 people in Ireland.")
        b = self.quote("https://www.cso.ie/en/y", "Ireland had 5,440,278 residents at the start of 2025.",
                       "Ireland had 5,440,278 residents at the start of 2025.")
        c = self.quote("https://ec.europa.eu/eurostat/z", "The usual residents of Ireland numbered 5,440,278.",
                       "The usual residents of Ireland numbered 5,440,278.")
        metric = self.engine._tool_call(self.lab, {"k": 1}, self.task, self.agent, object(), "record_metric",
                                        {"name": "people", "claim_id": a, "index": 2})["claim_id"]  # 1, 2025, then it
        for others, corroborated in (([b], True), ([c], False)):
            with self.subTest(others=others):
                self.engine.db.update("tasks", self.task, status="in_progress")
                self.engine._answer(self.lab, self.task, {"text": "5,440,278", "claim_ids": others,
                                                          "value_claim": metric})
                r = self.engine.question_result(self.lab)
                self.assertEqual((r["value"], r["corroborated"]), (5440278, corroborated))
        self.assertEqual(r["publishers"], ["europa.eu"])

    def test_a_case_resting_on_one_publisher_is_named_to_the_red_team_and_the_board(self):
        a = self.quote("https://vendor.example/pricing", "Plans start at $99 per month for one location.",
                       "Plans start at $99 per month for one location.")
        b = self.quote("https://vendor.example/blog", "Over 2,000 restaurants use our tool every day.",
                       "Over 2,000 restaurants use our tool every day.")
        weak = self.quote("https://survey.example/2026", "Most owners never reply to online reviews at all.",
                          "Most owners never reply to online reviews at all.")
        task = {"id": "b1", "title": "reviews tool", "status": "completed", "score": 55.0, "judge": {"arguments": [
            {"id": "F1", "side": "for", "quality": 4.0, "claim_ids": [a]},
            {"id": "F2", "side": "for", "quality": 3.0, "claim_ids": [b]},
            {"id": "F3", "side": "for", "quality": 1.0, "claim_ids": ["clm_weak"]},
            {"id": "F4", "side": "for", "quality": 0.5, "claim_ids": [weak]},  # a fourth argument carries no score
            {"id": "A1", "side": "against", "quality": 5.0, "claim_ids": ["clm_against"]}]}}
        rests = self.engine.load_bearing(task)
        self.assertEqual((rests["claims"], rests["publishers"], rests["single_source"]),
                         ([a, b], ["vendor.example"], True))  # the fourth and the against side carry no score
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        seen = {**task, "rests_on": rests}
        for prompt in (org.red_team_prompt(lab, cycle, [seen]), org.decision_prompt(lab, cycle, [seen], {}, [], "", 40)):
            self.assertIn("its case rests on 2 claims from 1 publisher (vendor.example); ONE publisher", prompt)
        self.assertIsNone(self.engine.load_bearing({"judge": {"arguments": []}}))


class AskCommandTests(unittest.TestCase):
    def test_a_person_or_another_agent_asks_from_the_command_line(self):
        import json
        import os
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run([sys.executable, "-W", "ignore", "-m", "autolab", "ask", QUESTION, "--data", tmp,
                                   "--seconds", "120"], capture_output=True, text=True, timeout=180,
                                  cwd=pathlib.Path(__file__).resolve().parents[1],
                                  env={**os.environ, "AUTOLAB_TRACEKIT": "0", "AUTOLAB_AUTO_CONTINUE": "0"})
        self.assertEqual(done.returncode, 0, done.stderr)
        out = json.loads(done.stdout)
        self.assertEqual((out["status"], out["question"]), ("completed", QUESTION))
        self.assertIsNotNone(out["value"])

    def test_an_ask_leaves_the_labs_an_app_is_running_alone(self):
        """`autolab ask` built an engine that resumed or stopped every lab the app was running on the same folder."""
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            app = Engine(DB(f"{tmp}/autolab.db"), Bus(), tmp)
            lab = app.create_lab("a market for dental clinics", model="dry", world="sim", target="research",
                                 independence="independent", cycles=1, spend_cap=2.0)
            self.assertEqual(drive(app, lab, []), "finished")
            app._set_lab(lab, status="running")  # as if the app were running it now
            done = subprocess.run([sys.executable, "-W", "ignore", "-m", "autolab", "ask", QUESTION, "--data", tmp,
                                   "--seconds", "120"], capture_output=True, text=True, timeout=180,
                                  cwd=pathlib.Path(__file__).resolve().parents[1],
                                  env={**os.environ, "AUTOLAB_TRACEKIT": "0", "AUTOLAB_AUTO_CONTINUE": "0"})
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(app._lab(lab)["status"], "running")
            Engine(DB(f"{tmp}/autolab.db"), Bus(), tmp)  # the check can see a take-over: the app restarting does
            self.assertEqual(app._lab(lab)["status"], "stopped")


if __name__ == "__main__":
    unittest.main()
