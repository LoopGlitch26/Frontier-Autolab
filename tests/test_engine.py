import hashlib
import itertools
import json
import pathlib
import re
import tempfile
import threading
import time
import unittest
from unittest import mock

from autolab import db as db_mod
from autolab import engine as engine_mod
from autolab import org
from autolab.db import DB, Bus
from autolab.engine import Engine, numbers
from autolab.providers import ClaudeCode, Mock, ProviderError
from autolab.web import DRY_RUN_PAGES, OfflineWeb, page_text
from autolab.worlds import SimulatedMarket


def wait_for(engine, lab_id, statuses, seconds=30):
    deadline = time.time() + seconds
    while time.time() < deadline:
        lab = engine.lab(lab_id)["lab"]
        if lab["status"] in statuses:
            return lab
        time.sleep(0.05)
    raise AssertionError(f"lab stayed {engine.lab(lab_id)['lab']['status']}")


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = Engine(DB(f"{self.tmp.name}/t.db"), Bus(), self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_dry_run_builds_the_whole_lab(self):
        lab_id = self.engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent", cycles=2)
        lab = wait_for(self.engine, lab_id, {"review", "failed"})
        detail = self.engine.lab(lab_id)
        self.assertEqual(lab["status"], "review", self.engine.timeline(lab_id)[-1])
        self.assertEqual([c["status"] for c in detail["cycles"]], ["done", "done"])
        roster = [a for a in detail["agents"] if a["role"] != "idea"]
        self.assertEqual(len(roster), 18)  # the 16 and two judges
        self.assertTrue(all(a["state"] == "closed" for a in detail["agents"]))
        self.assertEqual(len(lab["contract"]), 7)
        bets = [t for t in detail["tasks"] if t["label"]]
        self.assertEqual(bets[0]["kind"], "baseline")
        self.assertTrue(all(t["score"] is not None for t in bets if t["status"] == "completed"))
        self.assertTrue({"quote", "data", "metric", "finding"} <= {c["type"] for c in detail["claims"]})
        self.assertIn(5, [((t.get("facts") or {}).get("buyers") or {}).get("value") for t in detail["tasks"]])
        self.assertTrue(all(c["scores"]["total"] is not None for c in detail["cycles"]))
        self.assertIn("[Cycle 2]", lab["playbook"])
        files = {f["path"] for f in self.engine.files(lab_id)}
        self.assertTrue({"contract.md", "reports/final-report.md", "specs/product-spec.md", "code/app/core.py"} <= files)
        self.assertEqual((lab["build"]["tests"]["ran"], lab["build"]["tests"]["passed"]), (9, True))  # the sample's
        self.assertTrue(lab["build"]["session"])  # built in a working session, checked by the harness
        self.assertEqual({s["pct"] for s in lab["stages"]}, {100})
        report = (pathlib.Path(self.tmp.name) / "labs" / lab_id / "workspace" / "reports" / "final-report.md").read_text()
        self.assertIn("## Citation check (by code)", report)
        self.assertTrue(detail["activity"] and detail["tools"])

    def test_the_decision_report_says_what_the_company_kills_and_keeps(self):
        d = {"company": "Co", "thesis": "t", "kills": ["the backup bet"], "keeps": ["the evidence base"],
             "kill_criteria": ["fewer than 5 of 30 pay"]}
        report = engine_mod.decision_md({"label": "2008"}, d, {})
        self.assertIn("- the backup bet", report.split("## Kills")[1].split("##")[0])
        self.assertIn("- the evidence base", report.split("## Keeps")[1].split("##")[0])

    def test_a_history_lab_uses_the_briefings_it_was_given(self):
        given = [f"Briefing for era {k}: only what was public then." for k in (1, 2)]
        lab_id = self.engine.create_lab("become the era's most important company", world="history", model="dry",
                                        target="validate", independence="independent", cycles=2, briefings=given)
        lab = wait_for(self.engine, lab_id, {"review", "failed"})
        self.assertEqual(lab["status"], "review", self.engine.timeline(lab_id)[-1])
        self.assertEqual([c["briefing"] for c in self.engine.lab(lab_id)["cycles"]], given)
        logged = [e["body"]["data"] for e in self.engine.db.all("SELECT body FROM timeline WHERE lab_id = ? AND kind = "
                                                                "'output' ORDER BY seq", lab_id)
                  if e["body"].get("title") == "World briefing"]
        self.assertEqual([d["fixed"] for d in logged], [True, True])
        with self.assertRaises(ValueError):  # one for each era
            self.engine.create_lab("x", world="history", model="dry", cycles=2, briefings=given[:1])
        with self.assertRaises(ValueError):  # a founder lab researches its own world
            self.engine.create_lab("x", world="founder", model="dry", cycles=2, briefings=given)

    def test_the_same_key_never_starts_a_second_lab(self):
        a = self.engine.create_lab("x market", model="dry", independence="independent", cycles=1, key="k1")
        b = self.engine.create_lab("x market", model="dry", independence="independent", cycles=1, key="k1")
        self.assertEqual(a, b)
        self.assertEqual(len(self.engine.labs()), 1)
        wait_for(self.engine, a, {"review", "failed"})

    def test_ask_first_waits_for_the_contract_and_each_decision(self):
        lab_id = self.engine.create_lab("pet care software", model="dry", independence="ask_first", cycles=1)
        kinds = []
        while True:
            lab = wait_for(self.engine, lab_id, {"needs_input", "review", "failed"})
            if lab["status"] != "needs_input":
                break
            pending = [a for a in self.engine.lab(lab_id)["approvals"] if a["status"] == "pending"]
            self.assertEqual(len(pending), 1)
            kinds.append(pending[0]["kind"])
            self.engine.answer(pending[0]["id"], "Approve")
        self.assertEqual(lab["status"], "review")
        self.assertEqual(kinds, ["contract", "decision"])

    def test_stop_ends_the_lab_while_it_waits(self):
        lab_id = self.engine.create_lab("pet care software", model="dry", independence="ask_first", cycles=2)
        wait_for(self.engine, lab_id, {"needs_input"})
        self.engine.stop(lab_id)
        self.assertEqual(wait_for(self.engine, lab_id, {"stopped", "failed"})["status"], "stopped")

    def test_the_founders_review_is_kept_and_starts_the_next_labs_playbook(self):
        lab_id = self.engine.create_lab("pet care software", model="dry", independence="independent", cycles=1,
                                        target="research")
        wait_for(self.engine, lab_id, {"review", "failed"})
        with self.assertRaises(ValueError):
            self.engine.review(lab_id, "maybe", "yes")
        review = self.engine.review(lab_id, "no", "yes", missed="vet clinic billing", note="too generic")
        self.assertEqual((review["believe"], review["pick"]["label"] is not None), ("no", True))
        self.assertEqual(self.engine.lab(lab_id)["lab"]["review"]["missed"], "vet clinic billing")
        nxt = self.engine.create_lab("bakery software", model="dry", independence="independent", cycles=1, target="research")
        playbook = self.engine.lab(nxt)["lab"]["playbook"]
        self.assertIn("missed: vet clinic billing", playbook)
        self.assertIn("too generic", playbook)
        # which pick the founder believed must not steer the next lab toward the same idea (12-04)
        self.assertNotIn(review["pick"]["title"], playbook)
        self.assertNotIn("Believed it", playbook)
        wait_for(self.engine, nxt, {"review", "failed"})

    def test_an_unknown_model_or_world_is_refused(self):
        with self.assertRaises(ValueError):
            self.engine.create_lab("x", model="gpt")
        with self.assertRaises(ValueError):
            self.engine.create_lab("x", world="mars")
        with self.assertRaises(ValueError):
            self.engine.create_lab("x", model="dry", compute="ssh:me@host;reboot")


class FrontierTests(unittest.TestCase):
    """The simulated market: every score comes from code, and the frontier tops up and stops on its own rules."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = Engine(DB(f"{self.tmp.name}/t.db"), Bus(), self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_sim(self, cycles=1):
        lab_id = self.engine.create_lab("tools for clinics", world="sim", model="dry", target="validate",
                                        independence="independent", cycles=cycles)
        self.assertEqual(wait_for(self.engine, lab_id, {"review", "failed"})["status"], "review")
        return lab_id, self.engine.lab(lab_id)

    def test_a_bet_scores_what_the_market_computes(self):
        lab_id, d = self.run_sim()
        market = SimulatedMarket(lab_id)
        claims = {c["id"]: c for c in d["claims"]}
        done = [t for t in d["tasks"] if t["status"] == "completed"]
        self.assertTrue(done)
        for t in done:
            pilot = claims[t["metric_claim"]]
            params = pilot["basis"][0]["market_test"]
            self.assertEqual(market.score(params)[0], pilot["value"])
            if (t["check_note"] or "").startswith("Did not hold"):  # the Red Team's fresh trial stands instead
                self.assertEqual(t["score"], market.score(params, trial=1)[0])
            else:
                self.assertEqual(t["score"], pilot["value"])

    def test_the_frontier_tops_up_with_refinements_up_to_the_cap(self):
        with mock.patch.object(engine_mod, "SUCCESS", 101.0):  # out of reach, so the frontier tops up to its cap
            _, d = self.run_sim()
        bets = [t for t in d["tasks"] if t["label"] and t["kind"] != "baseline"]
        labels = {t["id"]: t for t in d["tasks"] if t["label"]}
        self.assertEqual(len(bets), engine_mod.MAX_BETS)
        refinements = [t for t in bets if t["kind"] == "refinement"]
        self.assertTrue(refinements)
        self.assertEqual(len([t for t in bets if t["kind"] == "leap"]), 1)
        self.assertTrue(all(t["parent"] in labels for t in refinements))

    def test_the_frontier_stops_topping_up_at_the_goal(self):
        with mock.patch.object(engine_mod, "SUCCESS", 0.0), mock.patch.object(engine_mod, "GOAL_MARGIN", -1000.0):
            lab_id, d = self.run_sim()
        self.assertFalse([t for t in d["tasks"] if t["kind"] in ("refinement", "leap")])
        self.assertTrue(any(e["body"].get("title") == "Goal reached" for e in self.engine.timeline(lab_id, last=500)))

    def test_a_baseline_that_meets_the_bar_does_not_end_the_search(self):
        """In a real run the one-prompt baseline scored 100, the goal counted as reached, and nothing was refined."""
        with mock.patch.object(engine_mod, "SUCCESS", 0.0), mock.patch.object(engine_mod, "GOAL_MARGIN", 101.0):
            lab_id, d = self.run_sim()
        self.assertTrue([t for t in d["tasks"] if t["kind"] == "refinement"])
        self.assertFalse(any(e["body"].get("title") == "Goal reached" for e in self.engine.timeline(lab_id, last=500)))

    def test_a_bet_gets_three_pilots_with_known_choices(self):
        lab_id, d = self.run_sim()
        task = next(t for t in d["tasks"] if t["status"] == "completed")
        cycle = {"k": 1}
        with self.assertRaisesRegex(ValueError, "used its 3 pilots"):
            self.engine._tool(lab_id, cycle, task["id"], "agt_test", None, "market_test",
                              {"segment": "enterprise", "layer": "data", "channel": "direct", "price": 99})
        other = next(t for t in d["tasks"] if not t["label"])  # a proposal that was never tested
        with self.assertRaisesRegex(ValueError, "segment must be one of"):
            self.engine._tool(lab_id, cycle, other["id"], "agt_test", None, "market_test",
                              {"segment": "martians", "layer": "data", "channel": "direct", "price": 99})

    def test_a_market_test_names_every_wrong_field_and_reads_prices_as_written(self):
        """A 7B model found the allowed values one error per turn, and "$5.00" was refused."""
        lab_id, d = self.run_sim()
        other = next(t for t in d["tasks"] if not t["label"])
        with self.assertRaises(ValueError) as ctx:
            self.engine._tool(lab_id, {"k": 1}, other["id"], "agt_test", None, "market_test",
                              {"segment": "dentists", "layer": "customer_success", "channel": "online", "price": "$5.00"})
        self.assertEqual([w in str(ctx.exception) for w in ("segment", "layer", "channel", "price")], [True, True, True, False])
        out = self.engine._tool(lab_id, {"k": 1}, other["id"], "agt_test", None, "market_test",
                                {"segment": "enterprise", "layer": "data", "channel": "direct", "price": "$1,200"})
        self.assertIsNotNone(out["score"])

    def test_the_sim_tools_list_the_allowed_values_and_the_bet_its_parameters(self):
        system = org.idea_system({"title": "Idea", "department": "Ideas", "job": "j"}, "sim")
        for value in ("small businesses", "verification", "self-serve", "a number of dollars a month"):
            self.assertIn(value, system)
        lab = {"goal": "g", "world": "sim", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        task = {"title": "t", "objective": "o", "test_plan": "p", "params": {"segment": "enterprise", "price": 99}}
        self.assertIn('"segment": "enterprise"', org.idea_prompt(lab, cycle, task, ""))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = Engine(DB(f"{self.tmp.name}/t.db"), Bus(), self.tmp.name,
                             providers={"mock": lambda m: Mock()})
        self.lab_id = self.engine.create_lab("audit tools", model="dry", target="research",
                                             independence="independent", cycles=1)
        wait_for(self.engine, self.lab_id, {"review", "failed"})
        self.src = self.engine._save_source(self.lab_id, "test://page", "Test page",
                                            "Teams spend about $1,200 per month on contractors. Adoption grew to 31% of firms.")
        self.task = {"id": self.engine._new_task(self.lab_id, 1, "test", {"title": "A fresh bet"}, "proposal")}
        self.cycle = {"k": 1}

    def tool(self, tool_name, **args):
        return self.engine._tool(self.lab_id, self.cycle, self.task["id"], "agt_test", object(), tool_name, args)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_quote_must_be_in_the_saved_source(self):
        with self.assertRaisesRegex(ValueError, "not in the source"):
            self.tool("cite", source_id=self.src["id"], quote="Teams spend about $9,000 per month on contractors.")
        self.assertTrue(self.tool("cite", source_id=self.src["id"],
                                  quote="Teams spend about $1,200 per month on contractors.")["claim_id"])

    def test_code_reads_the_metric_from_the_quote(self):
        cid = self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")["claim_id"]
        self.assertEqual(self.tool("record_metric", name="adoption", claim_id=cid)["value"], 31.0)
        with self.assertRaisesRegex(ValueError, "out of range"):
            self.tool("record_metric", name="adoption", claim_id=cid, index=3)

    def test_a_finding_needs_two_claims(self):
        cid = self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")["claim_id"]
        with self.assertRaisesRegex(ValueError, "at least two"):
            self.tool("add_finding", text="one source only", claim_ids=[cid, cid])

    def test_a_refused_finding_or_completion_names_the_bets_own_claims(self):
        """A 7B model cited ids that didn't exist and never learned the right ones, so it never closed a bet."""
        cid = self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")["claim_id"]
        with self.assertRaises(ValueError) as ctx:
            self.tool("add_finding", text="x", claim_ids=["clm_made_up", "clm_also_made_up"])
        self.assertIn(cid, str(ctx.exception))
        with self.assertRaises(ValueError) as ctx:
            self.tool("complete", summary="done")
        self.assertIn("a finding", str(ctx.exception))
        self.assertIn(cid, str(ctx.exception))

    def test_every_decision_and_report_explains_the_pick_in_plain_words(self):
        """The founder reviewed a real pick with "i didnt understand the idea": the card showed jargon and bet ids."""
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        decision = org.decision_prompt(lab, cycle, [], {}, [], "", 40)
        self.assertIn('"plain"', decision)
        self.assertIn("knows nothing about this industry", decision)
        report = org.report_prompt(lab, {"title": "t", "score": 1}, [], [], {})
        self.assertIn("In plain words", report)
        lab_id = self.engine.create_lab("audit tools", model="dry", target="validate", independence="independent", cycles=1)
        wait_for(self.engine, lab_id, {"review", "failed"})
        self.assertTrue(self.engine.lab(lab_id)["cycles"][0]["decision"]["plain"])

    def test_skills_are_labelled_as_guidance_not_tools(self):
        self.assertIn("not tools", org.system_for({"title": "CEO", "department": "Executive", "job": "j"}, "skill text"))

    def test_a_finding_that_misstates_its_numbers_is_labelled(self):
        """A 7B model cited pilots that scored 0.8 and wrote that each "achieved an 80% score"."""
        a = self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")["claim_id"]
        b = self.tool("cite", source_id=self.src["id"], quote="Teams spend about $1,200 per month on contractors.")["claim_id"]
        honest = self.tool("add_finding", text="31% adopted it and 3 sources agree teams pay $1,200 a month by 2026",
                           claim_ids=[a, b])
        self.assertNotIn("note", honest)
        wrong = self.tool("add_finding", text="Adoption reached 80% and teams pay $9,000 a month", claim_ids=[a, b])
        self.assertIn("80%", wrong["note"])
        self.assertIn("9,000", wrong["note"])
        stored = self.engine.db.one("SELECT note, status FROM claims WHERE id = ?", wrong["claim_id"])
        self.assertEqual(stored["status"], "verified")  # recorded and shown with its warning, not refused

    def test_numbers_written_in_words_match(self):
        from autolab.engine import stray_numbers, word_numbers
        self.assertEqual(word_numbers("Seventy-one percent named it; one in seven"), [71.0, 1.0, 7.0])
        self.assertEqual(stray_numbers("71% named verification", [{"content": "Seventy-one percent pointed to it.", "value": None}]), [])

    def test_numbers_apply_scale_words(self):
        self.assertEqual(numbers("raised $9 million from 2,000 firms at 78%"), [9e6, 2000.0, 78.0])
        from autolab.engine import stray_numbers
        # 12-09: a source's "3.8mn podcasts" was read as 3.8, and a report's cited "3.8M" flagged as unbacked
        self.assertEqual(numbers("3.8mn podcasts, a $2bn round"), [3.8e6, 2e9])
        self.assertEqual(stray_numbers("out of 3.8M indexed", [{"content": "They have 3.8mn podcasts.", "value": None}]),
                         [])
        # lower case only: "MN" after a number is Minnesota or a count, not millions (review of #7)
        self.assertEqual(numbers("Minneapolis 55401 MN"), [55401.0])
        self.assertEqual(stray_numbers("We will pilot with 3 MN dental clinics", []), [])
        from autolab.engine import arithmetic_errors
        self.assertEqual(arithmetic_errors("30 x 100,000 = 3mn"), (1, []))  # the sum's own reader knows "mn" too

    def test_a_recheck_marks_a_quote_stale_when_its_source_changed(self):
        self.tool("cite", source_id=self.src["id"], quote="Teams spend about $1,200 per month on contractors.")
        self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")
        before = self.engine._score(self.lab_id, self.task["id"])["score"]
        path = pathlib.Path(self.engine.db.one("SELECT path FROM sources WHERE id = ?", self.src["id"])["path"])
        path.write_text("Teams spend about $1,200 per month on contractors.", encoding="utf-8")  # the 31% line is gone
        after = self.engine._verify(self.lab_id, self.cycle, self.task["id"], best=1.0)
        claims = self.engine.db.all("SELECT status, content FROM claims WHERE task_id = ? AND type = 'quote'", self.task["id"])
        self.assertIn(("stale", "Adoption grew to 31% of firms."), [(c["status"], c["content"]) for c in claims])
        self.assertLess(after, before)
        note = self.engine.db.one("SELECT check_note FROM tasks WHERE id = ?", self.task["id"])["check_note"]
        self.assertTrue(note.startswith("Did not hold"), note)


    def test_code_computes_a_number_from_public_data_and_the_red_team_computes_it_again(self):
        """12-04: quotes from web pages left every pick near 60; a number computed from primary data is stronger."""
        firms = b"firm,segment,staff\nA,mid-sized,140\nB,small,12\nC,mid-sized,95\n"
        calls = []

        class Web(OfflineWeb):
            def get_data(self, url):
                calls.append(url)
                return super().get_data(url)
        web = Web({}, {"data://firms.csv": firms, "data://key": b"<html><title>Missing Key</title></html>"})

        def query(**args):
            return self.engine._tool(self.lab_id, self.cycle, self.task["id"], "agt_test", web, "query_data", args)
        counted = query(url="data://firms.csv", filter={"staff": {"gt": 50}})
        self.assertEqual((counted["value"], counted["rows_matched"], counted["rows_total"]), (2, 2, 3))
        self.assertEqual(query(url="data://firms.csv", measure="sum", field="staff")["value"], 247)
        self.assertEqual(calls, ["data://firms.csv"])  # downloaded once, then computed from the saved copy
        claim = self.engine.db.one("SELECT * FROM claims WHERE id = ?", counted["claim_id"])
        self.assertEqual(claim["type"], "data")
        self.assertIn('rows where "staff" gt 50 = 2, computed by code from the public dataset at "data://firms.csv"',
                      claim["content"])
        saved = pathlib.Path(self.engine.db.one("SELECT path FROM sources WHERE id = ?", counted["source_id"])["path"])
        self.assertEqual(saved.read_bytes(), firms)
        title = self.engine.db.one("SELECT title FROM sources WHERE id = ?", counted["source_id"])["title"]
        self.assertEqual(title, 'Dataset "data://firms.csv"')  # shown as "quote from <title>" when a row is quoted
        self.assertEqual(claim["basis"][0]["sha256"], hashlib.sha256(firms).hexdigest())
        self.assertEqual(self.tool("record_fact", field="buyers", claim_id=counted["claim_id"])["value"], 2)
        self.assertEqual(self.tool("record_metric", name="buyers", claim_id=counted["claim_id"])["value"], 2)
        self.assertIn("(primary data, computed by code)", org.evidence_listing([claim], {}))
        with self.assertRaisesRegex(ValueError, "web page"):  # refused, and nothing saved to cite later
            query(url="data://key")
        web.datasets["data://registry?state=TX&limit=2"] = json.dumps({"results": [{"a": 1}, {"a": 2}]}).encode()
        with self.assertRaisesRegex(ValueError, r"page size the address asks for \(limit=2\)"):  # 12-04: "200 clinics"
            query(url="data://registry?state=TX&limit=2")
        self.assertIsNone(self.engine.db.one("SELECT id FROM sources WHERE url = 'data://key'"))
        self.assertTrue(self.engine._data_holds(claim))
        saved.write_bytes(firms + b"D,mid-sized,50\n")  # the saved data no longer matches its fingerprint
        self.engine._verify(self.lab_id, self.cycle, self.task["id"], best=1.0)
        self.assertEqual(self.engine.db.one("SELECT status FROM claims WHERE id = ?", counted["claim_id"])["status"], "stale")
        note = self.engine.db.one("SELECT check_note FROM tasks WHERE id = ?", self.task["id"])["check_note"]
        self.assertIn("recomputed 2 numbers from their saved data: 0 of 2 still hold", note)

    def test_the_report_states_only_numbers_its_cited_evidence_holds(self):
        """A writeup's results that its citations don't hold are flagged; measured on 72 cited sentences in 10 real reports,
        this check flagged 3, all real: two made-up claim ids and a "$5k threshold" found nowhere in the lab."""
        from autolab.engine import citation_problems, stray_numbers
        claims = {"clm_a1": {"status": "verified", "type": "quote", "value": None,
                             "content": "The market was valued at USD 0.99 billion in 2025."},
                  "clm_b2": {"status": "stale", "type": "quote", "value": None, "content": "Clinics pay $300 a month."},
                  "clm_c3": {"status": "verified", "type": "quote", "value": None, "content": "Adoption reached 0.8 of firms."}}
        report = ("The category is roughly $1B [clm_a1]. It is worth $3B [clm_a1].\n"
                  "Clinics pay $300 a month [clm_b2]. A rival exists [clm_zz9].\n"
                  "About 80% adopted it [clm_c3].\n"
                  "We will ask 30 clinics for a $200 pilot by 1 March 2027.")
        checked, problems = citation_problems(report, claims.get)
        self.assertEqual(checked, 5)
        self.assertEqual(len(problems), 4, problems)
        self.assertTrue(any("states 3B" in p for p in problems))
        self.assertTrue(any("clm_b2, which no longer holds (stale)" in p for p in problems))
        self.assertTrue(any("clm_zz9, which is not a claim of this lab" in p for p in problems))
        self.assertTrue(any("states 80%" in p for p in problems))  # rounding never turns 0.8 into 80%
        self.assertEqual(stray_numbers("worth $1B", [claims["clm_a1"]]), ["1B"])  # rounded only when it says so

    def test_a_judge_never_reads_a_quote_that_no_longer_holds(self):
        """Until 12-04 a quote was checked again only after a big score jump."""
        kept = self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")["claim_id"]
        gone = self.tool("cite", source_id=self.src["id"], quote="Teams spend about $1,200 per month on contractors.")["claim_id"]
        path = pathlib.Path(self.engine.db.one("SELECT path FROM sources WHERE id = ?", self.src["id"])["path"])
        path.write_text("Adoption grew to 31% of firms.", encoding="utf-8")
        seen = []
        with mock.patch.object(self.engine, "_judge_bet", lambda lab_id, task, claims: (seen.append([c["id"] for c in claims]) or (50.0, {}))):
            self.engine._score(self.lab_id, self.task["id"])
        self.assertEqual(seen, [[kept]])
        self.assertEqual(self.engine.db.one("SELECT status FROM claims WHERE id = ?", gone)["status"], "stale")

    def test_code_does_the_arithmetic_and_works_it_out_again_before_judging(self):
        """Agents never do arithmetic: combine works it out from two verified numbers, and a judge never reads a
        result whose inputs no longer hold."""
        web = OfflineWeb({}, {"data://staff.csv": b"occupation,employment,wage\nclerk,194720,56790\n"})
        workers = self.engine._tool(self.lab_id, self.cycle, self.task["id"], "agt_test", web, "query_data",
                                    {"url": "data://staff.csv", "measure": "sum", "field": "employment"})["claim_id"]
        wage = self.engine._tool(self.lab_id, self.cycle, self.task["id"], "agt_test", web, "query_data",
                                 {"url": "data://staff.csv", "measure": "max", "field": "wage"})["claim_id"]
        cost = self.tool("combine", name="cost of the manual way, 87% would pay", claim_ids=[workers, wage], op="multiply")
        self.assertEqual(cost["value"], 194720 * 56790)
        claim = self.engine.db.one("SELECT * FROM claims WHERE id = ?", cost["claim_id"])
        self.assertEqual(claim["type"], "derived")
        self.assertIn("= 194,720 × 56,790 = 11,058,148,800, computed by code", claim["content"])
        self.assertIn("(worked out by code from two verified numbers)", org.evidence_listing([claim], {}))
        self.assertEqual(self.tool("record_metric", name="manual cost", claim_id=cost["claim_id"])["value"], 194720 * 56790)
        doubled = self.tool("combine", name="two clerks", claim_ids=[wage, wage], op="add")["claim_id"]
        self.assertEqual(self.tool("record_fact", field="pain_usd_year", claim_id=doubled)["value"], 113580)
        self.engine.db.update("claims", doubled, value=999.0)  # a stored result that no longer matches its inputs
        self.assertNotIn(doubled, [c["id"] for c in self.engine._recheck([self.engine.db.one(
            "SELECT * FROM claims WHERE id = ?", doubled)])])
        quote = self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")["claim_id"]
        for bad, why in (({"op": "power"}, "op is one of"), ({"claim_ids": [workers]}, "exactly two"),
                         ({"claim_ids": [workers, quote]}, "verified data claim, metric or combined number")):
            with self.assertRaisesRegex(ValueError, why):
                self.tool("combine", **{"name": "x", "claim_ids": [workers, wage], "op": "multiply", **bad})
        zero = self.engine._tool(self.lab_id, self.cycle, self.task["id"], "agt_test",
                                 OfflineWeb({}, {"data://z.csv": b"a,b\nx,0\n"}), "query_data",
                                 {"url": "data://z.csv", "measure": "sum", "field": "b"})["claim_id"]
        for op in ("divide", "percent_change", "percent_of"):
            with self.assertRaisesRegex(ValueError, "cannot divide"):
                self.tool("combine", name="x", claim_ids=[workers, zero], op=op)
        # a percentage comes out in percent, and is worked out again like any combined number (12-07)
        rise = self.tool("combine", name="rise", claim_ids=[workers, wage], op="percent_change")
        self.assertAlmostEqual(rise["value"], (194720 - 56790) / 56790 * 100, places=9)
        share = self.tool("combine", name="share", claim_ids=[wage, workers], op="percent_of")
        self.assertAlmostEqual(share["value"], 56790 / 194720 * 100, places=9)
        self.assertIn("= (194,720 − 56,790) ÷ 56,790 × 100 = 242.88", self.engine.db.one(
            "SELECT content FROM claims WHERE id = ?", rise["claim_id"])["content"])
        self.assertIn("= 56,790 ÷ 194,720 × 100 = 29.16", self.engine.db.one(
            "SELECT content FROM claims WHERE id = ?", share["claim_id"])["content"])
        self.assertEqual([c["id"] for c in self.engine._recheck([self.engine.db.one(
            "SELECT * FROM claims WHERE id = ?", rise["claim_id"])])], [rise["claim_id"]])
        # a finding may restate the inputs and the result, never numbers hidden in the result's name
        fine = self.tool("add_finding", text="194,720 clerks at $56,790 a year cost $11.06 billion",
                         claim_ids=[cost["claim_id"], workers])
        self.assertNotIn("note", fine)
        self.assertIn("87%", self.tool("add_finding", text="87% would pay", claim_ids=[cost["claim_id"], workers])["note"])
        # the inputs' saved data changes: the result is left out before the judge reads it
        path = pathlib.Path(self.engine.db.one("SELECT path FROM sources WHERE url = 'data://staff.csv'")["path"])
        path.write_bytes(b"occupation,employment,wage\nclerk,1,56790\n")
        kept = self.engine._recheck(self.engine.db.all("SELECT * FROM claims WHERE task_id = ?", self.task["id"]))
        self.assertNotIn(cost["claim_id"], [c["id"] for c in kept])
        self.assertEqual(self.engine.db.one("SELECT status FROM claims WHERE id = ?", cost["claim_id"])["status"], "stale")

    def test_stated_calculations_are_worked_out_again_by_code(self):
        """A research service's own sample report gave $260-305M where its formula gives $255-295M (12-05)."""
        from autolab.engine import arithmetic_errors
        checked, errors = arithmetic_errors("194,720 x $56,790 = $11.06 billion. 0.75 × $400M = $310M. "
                                            "27% of 120,000 = 32,400 and 30 / 120 = about 25%. 27% of 120,000 is 40,000.")
        self.assertEqual(checked, 5)
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("works out to 300,000,000", errors[0])
        self.assertIn("works out to 32,400", errors[1])
        a = self.tool("cite", source_id=self.src["id"], quote="Adoption grew to 31% of firms.")["claim_id"]
        b = self.tool("cite", source_id=self.src["id"], quote="Teams spend about $1,200 per month on contractors.")["claim_id"]
        note = self.tool("add_finding", text="Teams spend $1,200 x 12 = $15,000 a year; 31% adopted", claim_ids=[a, b])["note"]
        self.assertIn("a calculation does not add up", note)
        with mock.patch.object(self.engine, "_call", lambda *args, **kwargs: {"report": "The manual way costs 2 × $3 = $7."}):
            self.engine._final_report(self.lab_id)
        report = (pathlib.Path(self.tmp.name) / "labs" / self.lab_id / "workspace" / "reports" / "final-report.md").read_text()
        self.assertIn("## Arithmetic check (by code)", report)
        self.assertIn("works out to 6", report)

    def test_each_research_turn_shows_the_fact_sheet_and_what_other_bets_verified(self):
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        task = {"title": "t", "objective": "o", "test_plan": "p", "params": None}
        shared = [{"id": "clm_x1", "type": "data", "content": "rows = 200, computed by code"}]
        prompt = org.idea_prompt(lab, cycle, task, "", facts={"buyers": {"value": 5}}, shared=shared)
        self.assertIn("recorded buyers; still empty, most important first: spend_usd_year", prompt)
        self.assertIn("- [clm_x1] rows = 200, computed by code", prompt)
        self.assertNotIn("Your fact sheet", org.idea_prompt({**lab, "world": "sim"}, cycle, task, ""))
        mine = self.engine._tool(self.lab_id, self.cycle, self.task["id"], "agt_test",
                                 OfflineWeb({}, {"data://m.csv": b"a,b\n1,2\n"}), "query_data", {"url": "data://m.csv"})
        others = self.engine._shared_numbers(self.lab_id, self.task["id"])
        self.assertTrue(others and mine["claim_id"] not in [c["id"] for c in others])  # other bets' numbers, not its own

    def test_a_bet_keeps_to_the_allowance_it_was_started_with(self):
        class Searcher(Mock):
            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "idea_turn":
                    return json.dumps({"say": "searching", "actions": [{"tool": "search", "args": {"query": "buyers"}}]}), 0.2
                return super().complete(system, prompt, budget, context)

        self.engine.providers["mock"] = lambda m: Searcher()
        cycle = org.cycles_for("founder", 1)[0]
        self.engine._idea_agent(self.lab_id, cycle, self.task["id"], allowance=0.3)
        task = self.engine.db.one("SELECT * FROM tasks WHERE id = ?", self.task["id"])
        spent = self.engine.db.one("SELECT spent FROM agents WHERE id = ?", task["agent_id"])["spent"]
        self.assertLessEqual(spent, 0.3 + 2 * 0.2 + 1e-9)  # one turn past the allowance, announced as its last
        self.assertIn("$0.30", task["summary"])

    def test_a_confirmed_bet_shows_the_case_from_the_judging_whose_score_was_kept(self):
        """12-04: the pick's page showed its first judging's case (worth 51.8) beside its score of 52.8."""
        tid = self.task["id"]
        self.engine.db.update("tasks", tid, status="completed", label="B9", score=40.0,
                              judge={"for": 3.0, "against": 4.2, "arguments": ["first"], "evidence": 50, "runs": [40.0]})
        later = iter([(60.0, {"for": 5.2, "against": 4.0, "arguments": ["second"]}),
                      (50.0, {"for": 4.0, "against": 4.0, "arguments": ["third"]})])
        with mock.patch.object(self.engine, "_judge_bet", lambda *a: next(later)), \
                mock.patch.object(self.engine, "_leaderboard",
                                  lambda lab_id: [self.engine.db.one("SELECT * FROM tasks WHERE id = ?", tid)]):
            self.engine._confirm_top(self.lab_id, self.cycle)
        task = self.engine.db.one("SELECT * FROM tasks WHERE id = ?", tid)
        self.assertEqual((task["score"], task["judge"]["runs"]), (50.0, [40.0, 50.0, 60.0]))
        self.assertEqual((task["judge"]["arguments"], task["judge"]["for"], task["judge"]["evidence"]), (["third"], 4.0, 50))

    def test_a_data_claim_vouches_only_for_its_number_and_says_what_it_skipped(self):
        """12-04 review: words around a data claim's number let a finding state 87% and $500 unchecked."""
        web = OfflineWeb({}, {"data://v.csv": b"firm,segment,v\nA,x 87% of owners pay $500,NaN\nB,y,5\nC,z,7\n"})

        def query(**args):
            return self.engine._tool(self.lab_id, self.cycle, self.task["id"], "agt_test", web, "query_data", args)
        total = query(url="data://v.csv", measure="sum", field="v")
        matched = query(url="data://v.csv", filter={"segment": "x 87% of owners pay $500"})
        claim = self.engine.db.one("SELECT content FROM claims WHERE id = ?", total["claim_id"])
        self.assertIn('sum of "v" = 12', claim["content"])
        self.assertIn('3 of 3 rows matched, 2 of them with a number in "v"', claim["content"])
        out = self.tool("add_finding", text="87% of owners would pay $500 a month", claim_ids=[total["claim_id"], matched["claim_id"]])
        self.assertIn("87%", out["note"])
        self.assertIn("500", out["note"])


class IdeaAgentContextTests(unittest.TestCase):
    """A real model only sees its prompt: a fetched page's text must reach the next turn whole, or it cannot quote it."""

    def test_the_next_turn_sees_the_whole_fetched_page(self):
        prompts = []

        class Recorder(Mock):
            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "idea_turn":
                    prompts.append(prompt)
                return super().complete(system, prompt, budget, context)

            def _idea_turn(self, ctx, rng):
                # read every offline page, not a random few: a run that fetched only short pages failed this test
                # about 1 time in 20
                if ctx.get("turn") == 1 and ctx.get("world") != "sim":
                    return {"say": "Reading every page.", "actions": [{"tool": "fetch", "args": {"url": u}} for u in DRY_RUN_PAGES]}
                return super()._idea_turn(ctx, rng)

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Recorder()})
            lab_id = engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
        late = [s for _, text in DRY_RUN_PAGES.values() for s in re.split(r"(?<=\.)\s+", text) if text.find(s) > 320]
        self.assertTrue(late)
        self.assertTrue(any(s in p for p in prompts for s in late), "no prompt carried text past 320 characters")

    def test_later_departments_see_the_bets_already_proposed(self):
        prompts = []

        class Recorder(Mock):
            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "memo":
                    prompts.append(prompt)
                return super().complete(system, prompt, budget, context)

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Recorder()})
            lab_id = engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
            first = engine.db.one("SELECT title FROM tasks WHERE lab_id = ? AND kind = 'proposal' ORDER BY created", lab_id)
        told = [p for p in prompts if "already proposed this cycle" in p]
        self.assertEqual(len(prompts) - len(told), 1)  # only the first department writes blind
        self.assertTrue(all(f"- {first['title']}" in p for p in told))
        self.assertTrue(all(p.count("\n- ") < q.count("\n- ") for p, q in zip(told, told[1:])))  # each sees more

    def test_the_top_bets_are_confirmed_before_the_board_and_the_rest_screened_once(self):
        from autolab.engine import JUDGE_RUNS, JUDGE_TOP, middle
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp)
            lab_id = engine.create_lab("audit tools", model="dry", target="validate", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
            scored = [t for t in engine._leaderboard(lab_id) if t["score"] is not None and t["status"] == "completed"]
            log = [e["body"].get("title") for e in engine.timeline(lab_id, last=500)]
        self.assertTrue(all(len(t["judge"]["runs"]) == JUDGE_RUNS for t in scored[:JUDGE_TOP]))
        self.assertTrue(all(len(t["judge"]["runs"]) == 1 for t in scored[JUDGE_TOP:]))
        self.assertTrue(all(t["score"] == middle(t["judge"]["runs"]) for t in scored))
        for t in scored:  # the case shown is the one that gave the score, not another judging's
            j = t["judge"]
            self.assertEqual(round(max(0.0, min(100.0, 50 + (j["for"] - j["against"]) * 50 / 6)), 1), t["score"], t["label"])
        self.assertIn("Confirmed the top bets", log)
        self.assertLess(log.index("Confirmed the top bets"), log.index("Board decision"))

    def test_the_board_gets_every_bets_fact_sheet_in_a_real_run(self):
        prompts = []

        class Recorder(Mock):
            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "decision":
                    prompts.append(prompt)
                return super().complete(system, prompt, budget, context)

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Recorder()})
            lab_id = engine.create_lab("audit tools", model="dry", target="validate", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
        self.assertEqual(len(prompts), 1)
        self.assertIn("facts:", prompts[0])
        self.assertIn("base rate", prompts[0])

    def test_departments_brainstorm_wide_then_sharpen_one_bet(self):
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        prompt = org.memo_prompt(lab, cycle, {"department": "Product"}, "")
        self.assertIn("brainstorm three bets freely", prompt)
        self.assertIn('"brainstorm"', prompt)
        self.assertLess(prompt.index("brainstorm three bets"), prompt.index("sharpen it into the bet you propose"))
        # the sharpened bet passes the tests a lab of agents can honestly test (after MMM-Bench's rules), and the
        # Red Team names any bet that fails one
        self.assertIn("could not get the same result by asking a general AI assistant", prompt)
        self.assertIn("needs no licence or insurance", org.red_team_prompt(lab, cycle, []))
        self.assertIn("people in a vulnerable moment (grief, illness, debt)", org.red_team_prompt(lab, cycle, []))

        class Wide(Mock):
            def _memo(self, ctx, rng):
                return {**super()._memo(ctx, rng), "brainstorm": ["a", "b", "c", 7]}

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Wide()})
            lab_id = engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
            memos = [e["body"] for e in engine.timeline(lab_id, last=500) if str(e["body"].get("title", "")).endswith(" memo")]
        self.assertTrue(memos and all(m["data"]["brainstorm"] == ["a", "b", "c"] for m in memos))  # kept, shapes checked

    def test_a_proposal_in_a_taken_market_is_asked_for_once_more(self):
        from autolab.engine import same_market
        self.assertTrue(same_market("independent pharmacies", "Pharmacies"))
        self.assertTrue(same_market("small law firms", "law firm"))
        self.assertFalse(same_market("pharmacy buying groups", "dental clinics"))
        self.assertFalse(same_market("", "anything"))
        answers = iter(["independent pharmacies", "pharmacies", "dental clinics"] + ["market %d" % i for i in range(20)])
        prompts = []

        class Markets(Mock):
            def _memo(self, ctx, rng):
                out = super()._memo(ctx, rng)
                return {**out, "proposal": {**out["proposal"], "market": next(answers)}}

            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "memo":
                    prompts.append(prompt)
                return super().complete(system, prompt, budget, context)

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Markets()})
            lab_id = engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
            log = [e["body"] for e in engine.timeline(lab_id, last=500) if e["body"].get("title") == "Markets proposed"]
        # the second department first named "pharmacies", already taken, and was asked once more
        self.assertIn('"pharmacies", is already taken', prompts[2])
        self.assertIn("(market: independent pharmacies)", prompts[2])
        self.assertTrue(log and "different markets" in log[0]["text"])
        self.assertIn("dental clinics", log[0]["text"])
        self.assertNotIn("; pharmacies;", log[0]["text"])

    def test_a_goal_that_names_no_market_keeps_the_customer_open(self):
        for said, kept in (("Open", "Open: each department proposes a different market"),
                           ("Open-source maintainers in Europe", "Open-source maintainers in Europe")):
            class Open(Mock):
                def _contract(self, ctx, rng):
                    return {**super()._contract(ctx, rng), "customer": said}

            with tempfile.TemporaryDirectory() as tmp:
                engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Open()})
                lab_id = engine.create_lab("the best startup for 2027", model="dry", target="research",
                                           independence="independent", cycles=1)
                wait_for(engine, lab_id, {"review", "failed"})
                self.assertTrue(engine._lab(lab_id)["contract"]["Customer"].startswith(kept), said)

    def test_every_bet_is_weighed_against_the_free_workaround(self):
        # the founder's review of 12-04: the lab compared a missed-call service only with paid rivals, never with
        # answering on the owner's own phone
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        task = {"id": "t", "label": "B1", "title": "t", "objective": "o", "status": "completed"}
        for prompt in (org.idea_system({"title": "Idea agent", "department": "Frontier", "job": "test one bet"}),
                       org.argue_prompt(lab, cycle, task, [], {}), org.red_team_prompt(lab, cycle, [task])):
            self.assertIn("free workaround", prompt)

    def test_each_turn_says_how_many_turns_are_left(self):
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        task = {"title": "t", "objective": "o", "test_plan": "p"}
        self.assertIn("Turn 3 of 8", org.idea_prompt(lab, cycle, task, "", turn=2, turns=8))
        self.assertIn("This is your last turn", org.idea_prompt(lab, cycle, task, "", turn=7, turns=8))

    def test_read_pages_through_a_saved_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp)
            lab_id = engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
            src = engine._save_source(lab_id, "test://long", "Long page", "x" * 5000 + "The fact is at the end.")
            out = engine._tool(lab_id, {"k": 1}, None, "agt_test", object(), "read", {"source_id": src["id"], "offset": 5000})
            self.assertEqual(out["text"], "The fact is at the end.")
            with self.assertRaises(KeyError):
                engine._tool(lab_id, {"k": 1}, None, "agt_test", object(), "read", {"source_id": "src_nope"})

    def test_page_menus_are_dropped_before_a_page_is_saved(self):
        raw = ("<html><header><nav>Home Pricing Login</nav></header><main><p>Clinics pay $300 a month.</p></main>"
               "<footer>Categories Healthcare 101</footer></html>")
        self.assertEqual(page_text(raw), "Clinics pay $300 a month.")


class JudgeTests(unittest.TestCase):
    """A live-market bet is scored by arguing it both ways from its verified evidence, not by counting the evidence."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.replies = {}
        replies = self.replies

        class Scripted(Mock):
            def complete(self, system, prompt, budget, context=None):
                call = (context or {}).get("call")
                if call in replies:
                    return json.dumps(replies[call](context)), 0.0
                return super().complete(system, prompt, budget, context)

        self.engine = Engine(DB(f"{self.tmp.name}/t.db"), Bus(), self.tmp.name, providers={"mock": lambda m: Scripted()})
        self.lab_id = self.engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
        wait_for(self.engine, self.lab_id, {"review", "failed"})
        self.task_id = self.engine._new_task(self.lab_id, 1, "test", {"title": "A bet"}, "proposal")
        self.claims = []
        for page in range(3):  # three sources, two facts each
            facts = [f"Fact number {page * 2 + i} says clinics spend {(page * 2 + i) * 100} dollars a month on this." for i in (1, 2)]
            src = self.engine._save_source(self.lab_id, f"test://page{page}", f"Survey {page}", " ".join(facts))
            self.claims += [self.tool("cite", source_id=src["id"], quote=f)["claim_id"] for f in facts]

    def tool(self, tool_name, **args):
        return self.engine._tool(self.lab_id, {"k": 1}, self.task_id, "agt_t", object(), tool_name, args)

    def tearDown(self):
        self.tmp.cleanup()

    def argued(self, pros, cons, marks):
        self.replies["argue"] = lambda ctx: {"for": pros, "against": cons}
        self.replies["critique"] = lambda ctx: {"scores": [{"id": a["id"], **dict(zip(("support", "directness", "independence"), marks[a["side"]]))}
                                                           for a in ctx["arguments"]]}
        return self.engine._score(self.lab_id, self.task_id)

    def test_a_strong_grounded_case_scores_high(self):
        task = self.argued([{"text": "pays", "claim_ids": [c]} for c in self.claims[:3]], [], {"for": (7, 7, 7)})
        self.assertEqual(task["score"], 100.0)

    def test_a_case_for_that_cites_nothing_real_counts_as_weakest(self):
        task = self.argued([{"text": "trust me", "claim_ids": ["clm_invented"]}] * 3, [], {"for": (7, 7, 7)})
        self.assertEqual(task["score"], 50.0)  # for and against both at the floor: an even case

    def test_lots_of_evidence_with_a_strong_case_against_scores_low(self):
        """The failure from the first real run: every bet's evidence count maxed at 100 though the agents wrote
        "thin evidence, sources are advocacy"."""
        self.tool("record_metric", name="spend", claim_id=self.claims[0])
        for pair in (self.claims[:2], self.claims[2:4]):
            self.tool("add_finding", text="clinics pay for this", claim_ids=pair)
        task = self.argued([{"text": "some pain", "claim_ids": [self.claims[0]]}],
                           [{"text": "sources are advocacy", "claim_ids": self.claims[1:3]},
                            {"text": "buyers already get this free", "claim_ids": [self.claims[3]]}],
                           {"for": (3, 3, 2), "against": (6, 6, 6)})
        self.assertEqual(task["judge"]["evidence"], 100.0)  # the old count was maxed out
        self.assertLess(task["score"], 40)

    def test_a_case_against_that_cites_nothing_counts_as_weakest_and_becomes_an_open_question(self):
        """12-04: "no buyer shown paying", citing nothing, scored 5.3 of 7, the highest of all, and sank every bet;
        missing evidence is not evidence against a bet too young to have it."""
        task = self.argued([{"text": "pays", "claim_ids": [self.claims[0]]}],
                           [{"text": "No buyer is shown paying", "claim_ids": []}], {"for": (4, 4, 4), "against": (7, 7, 7)})
        self.assertEqual(task["score"], round(50 + (2.0 - 1.0) * 50 / 6, 1))  # for (4+1+1)/3 = 2; the gap counts 1
        self.assertEqual(task["judge"]["unknowns"], ["No buyer is shown paying"])

    def test_the_fact_sheet_reads_numbers_from_quotes_and_refuses_impossible_ones(self):
        """12-04: a year was recorded as "2025%" and a dollar figure in the wrong unit; nothing caught either."""
        src = self.engine._save_source(self.lab_id, "test://facts", "Survey", "In 2025, 67% of 20224 pharmacies waited. "
                                       "An answering service costs $135 a month.")
        share = self.tool("cite", source_id=src["id"], quote="In 2025, 67% of 20224 pharmacies waited.")["claim_id"]
        price = self.tool("cite", source_id=src["id"], quote="An answering service costs $135 a month.")["claim_id"]
        with self.assertRaisesRegex(ValueError, "between 0 and 100; 2025 is outside it"):
            self.tool("record_fact", field="affected_pct", claim_id=share, index=0)
        self.assertEqual(self.tool("record_fact", field="affected_pct", claim_id=share, index=1)["value"], 67)
        self.assertEqual(self.tool("record_fact", field="buyers", claim_id=share, index=2)["value"], 20224)
        self.assertEqual(self.tool("record_fact", field="spend_usd_year", claim_id=price, index=0, per="month")["value"], 1620)
        with self.assertRaisesRegex(ValueError, "outcome, one of"):
            self.tool("record_fact", field="comparable", claim_id=share, name="Acme", outcome="great")
        self.tool("record_fact", field="comparable", claim_id=share, name="Acme", outcome="shut_down")
        self.tool("record_fact", field="comparable", claim_id=share, name="acme", outcome="raised")  # same company: replaced
        with self.assertRaisesRegex(ValueError, "field must be one of"):
            self.tool("record_fact", field="vibes", claim_id=share)
        facts = self.engine.db.one("SELECT facts FROM tasks WHERE id = ?", self.task_id)["facts"]
        self.assertEqual(sorted(facts), ["affected_pct", "buyers", "comparables", "spend_usd_year"])
        self.assertEqual([c["outcome"] for c in facts["comparables"]], ["raised"])

    def test_the_board_sees_each_bets_facts_gaps_and_base_rate(self):
        from autolab.engine import Engine as E
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        task = {"id": "b1", "title": "refunds", "status": "completed", "score": 52.0,
                "facts": {"buyers": {"value": 20224}, "comparables": [{"name": "A", "outcome": "raised"},
                                                                      {"name": "B", "outcome": "shut_down"}]},
                "judge": {"unknowns": ["No pharmacy is shown paying"]}}
        prompt = org.decision_prompt(lab, cycle, [task], {}, [], "", 40, base_rate=E.base_rate)
        self.assertIn("buyers=20224", prompt)
        self.assertIn("not measured: affected_pct, pain_usd_year, spend_usd_year, workaround, trigger", prompt)
        self.assertIn("from 2 comparables", prompt)
        survivors = {**task, "facts": {"comparables": [{"name": "A", "outcome": "raised"}]}}
        self.assertIn("the 1 comparables found are all still operating, and a search finds survivors",
                      org.decision_prompt(lab, cycle, [survivors], {}, [], "", 40, base_rate=E.base_rate))
        self.assertIn("open questions: No pharmacy is shown paying", prompt)
        self.assertIn("real test, run with real buyers", prompt)

    def test_the_base_rate_starts_at_the_prior_and_moves_with_comparables(self):
        from autolab.engine import BASE_PRIOR, PRIOR_WEIGHT, Engine as E
        self.assertEqual(E.base_rate({})["p"], BASE_PRIOR)
        dead = {"comparables": [{"name": str(i), "outcome": "shut_down"} for i in range(6)]}
        mixed = {"comparables": [{"name": str(i), "outcome": "operating" if i else "shut_down"} for i in range(6)]}
        self.assertAlmostEqual(E.base_rate(dead)["p"], round(PRIOR_WEIGHT * BASE_PRIOR / (6 + PRIOR_WEIGHT), 3))
        self.assertAlmostEqual(E.base_rate(mixed)["p"], round((5 + PRIOR_WEIGHT * BASE_PRIOR) / (6 + PRIOR_WEIGHT), 3))

    def test_comparables_that_all_survived_leave_the_odds_at_the_prior(self):
        """12-06: of the 28 comparables recorded on this machine, 26 were operating and none had shut down, since a
        search finds the survivors; three of them lifted a bet's odds from 38% to 65%."""
        from autolab.engine import BASE_PRIOR, Engine as E
        for outcomes in (["operating"] * 3, ["operating", "raised", "acquired"], ["operating"] * 12):
            with self.subTest(outcomes=outcomes):
                base = E.base_rate({"comparables": [{"name": str(i), "outcome": o} for i, o in enumerate(outcomes)]})
                self.assertEqual((base["p"], base["survivors_only"]), (BASE_PRIOR, True))
        self.assertFalse(E.base_rate({})["survivors_only"])  # no comparables: the prior, for its own reason

    def test_each_bet_is_judged_three_times_and_averaged(self):
        """12-04: the same bet on the same evidence scored 71.3, 68.5 and 57.4 in single judgings."""
        from autolab.engine import JUDGE_RUNS
        marks = iter([7, 4, 1])
        self.replies["argue"] = lambda ctx: {"for": [{"text": "pays", "claim_ids": self.claims[:1]}] * 3, "against": []}
        self.replies["critique"] = lambda ctx, m=marks: (lambda q: {"scores": [
            {"id": a["id"], "support": q, "directness": q, "independence": q} for a in ctx["arguments"]]})(next(m))
        task = self.engine._score(self.lab_id, self.task_id, runs=JUDGE_RUNS)
        runs = task["judge"]["runs"]
        self.assertEqual(len(runs), JUDGE_RUNS)
        self.assertEqual(runs, sorted(runs))
        self.assertEqual((runs[0], runs[-1]), (50.0, 100.0))  # marks of 1 and of 7
        self.assertEqual(task["score"], runs[1])  # the middle judging, not the mean the 50 would drag down

    def test_one_outlying_judging_does_not_move_the_score(self):
        """12-04: Refundly was judged 43.6, 63.0 and 63.9 and scored 56.8 by the mean; the run before, 63.3."""
        from autolab.engine import middle
        self.assertEqual(middle([43.6, 63.0, 63.9]), 63.0)
        self.assertEqual(middle([69.5, 50.9, 55.5]), 55.5)  # a lucky high one is ignored too
        self.assertEqual(middle([40.0, 60.0]), 50.0)
        self.assertEqual(middle([58.6]), 58.6)

    def test_a_bet_is_screened_with_one_judging(self):
        self.replies["argue"] = lambda ctx: {"for": [{"text": "pays", "claim_ids": self.claims[:1]}], "against": []}
        self.assertEqual(len(self.engine._score(self.lab_id, self.task_id)["judge"]["runs"]), 1)

    def test_rejudging_measures_the_wobble_and_changes_nothing(self):
        self.engine._assign_label(self.task_id)
        self.engine.db.update("tasks", self.task_id, score=61.0, status="completed")
        self.engine.rejudge(self.lab_id, self.task_id, times=2)
        deadline = time.time() + 30
        while self.engine._lab(self.lab_id)["status"] == "running" and time.time() < deadline:
            time.sleep(0.05)
        entry = [e["body"] for e in self.engine.timeline(self.lab_id, last=500) if e["body"].get("title") == "Judged again for noise"]
        self.assertEqual(len(entry), 1)
        self.assertEqual(len(entry[0]["data"]["singles"]), 6)  # two averaged judgings of three runs each
        self.assertEqual(self.engine.db.one("SELECT score FROM tasks WHERE id = ?", self.task_id)["score"], 61.0)
        self.assertEqual(self.engine._lab(self.lab_id)["status"], "review")
        with self.assertRaises(ValueError):
            self.engine.rejudge(self.lab_id, self.task_id, times=7)

    def test_a_refinement_is_aimed_at_the_judges_weak_points(self):
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        parent = {"label": "B6", "title": "refunds", "judge": {"unknowns": ["No source gives the dollars owed"], "arguments": [
            {"side": "for", "text": "A trade group says owners wait", "quality": 2.3, "marks": [3, 2, 2], "claim_ids": ["c1"]},
            {"side": "against", "text": "Existing software tracks it", "quality": 5.0, "marks": [5, 5, 5], "claim_ids": ["c2"]}]}}
        prompt = org.topup_prompt(lab, cycle, "refinement", parent, [])
        for words in ("No source gives the dollars owed", "A trade group says owners wait", "Existing software tracks it",
                      "primary, independent evidence"):
            self.assertIn(words, prompt)
        self.assertNotIn("weak points", org.topup_prompt(lab, cycle, "leap", parent, []))
        tried = [{"title": "Narrow to proven-unpaid refunds", "score": 47.8, "why": "the evidence shows delay, not loss"}]
        again = org.topup_prompt(lab, cycle, "refinement", parent, [], tried)
        self.assertIn("the evidence shows delay, not loss", again)
        self.assertIn("Try a different direction", again)

    def test_deepening_keeps_the_best_and_tries_a_new_direction_after_a_miss(self):
        for t in self.engine.db.all("SELECT id FROM tasks WHERE lab_id = ?", self.lab_id):
            self.engine.db.update("tasks", t["id"], score=None)
        with self.assertRaisesRegex(ValueError, "no finished, scored bet"):
            self.engine.deepen(self.lab_id)
        self.engine._assign_label(self.task_id)
        # stored at a lucky 95, above anything round 1 reaches (91.7); judged again it is 75, and the rounds are
        # measured against that fresh score, so round 1 counts as a rise
        self.engine.db.update("tasks", self.task_id, score=95.0, status="completed")
        # three judgings per score: judged again, round 1 higher, rounds 2 and 3 lower: it keeps going, keeps round 1
        marks = iter([4] * 3 + [6] * 3 + [2] * 6)
        self.replies["critique"] = lambda ctx, m=marks: (lambda q: {"scores": [
            {"id": a["id"], "support": q if a["side"] == "for" else 1, "directness": q if a["side"] == "for" else 1,
             "independence": q if a["side"] == "for" else 1} for a in ctx["arguments"]]})(next(m))
        self.engine.deepen(self.lab_id, rounds=3, budget=1.0)
        deadline = time.time() + 30
        while self.engine._lab(self.lab_id)["status"] == "running" and time.time() < deadline:
            time.sleep(0.05)
        titles = [e["body"].get("title") for e in self.engine.timeline(self.lab_id, last=500)]
        self.assertEqual(self.engine._lab(self.lab_id)["status"], "review")
        self.assertEqual(titles.count("Judged again, unchanged"), 1)
        self.assertEqual(titles.count("Deepened the best bet"), 1)
        self.assertEqual(titles.count("A direction that didn't pay"), 2)
        self.assertEqual(titles.count("Deepening finished"), 1)
        refinements = self.engine.db.all("SELECT id, parent, score FROM tasks WHERE lab_id = ? AND kind = 'refinement' "
                                         "AND created > (SELECT created FROM tasks WHERE id = ?) ORDER BY created",
                                         self.lab_id, self.task_id)
        self.assertEqual(len(refinements), 3)
        # rounds 2 and 3 refine round 1's bet, the best so far, not the bet with the highest stored score
        self.assertEqual({r["parent"] for r in refinements[1:]}, {refinements[0]["id"]})
        with self.assertRaises(ValueError):
            self.engine.deepen(self.lab_id, rounds=9)

    def test_a_bet_with_no_evidence_scores_zero_without_judge_calls(self):
        calls = []
        self.replies["argue"] = lambda ctx: calls.append(1) or {"for": [], "against": []}
        empty = self.engine._new_task(self.lab_id, 1, "test", {"title": "Empty"}, "proposal")
        task = self.engine._score(self.lab_id, empty)
        self.assertEqual((task["score"], calls), (0.0, []))


class SloppyModelTests(unittest.TestCase):
    def test_a_model_that_sends_the_wrong_shapes_does_not_crash_the_lab(self):
        """A 7B local model sent tool actions as plain text, and the idea agent crashed on act.get."""

        class Sloppy(Mock):
            def complete(self, system, prompt, budget, context=None):
                call = (context or {}).get("call")
                if call == "idea_turn":
                    return json.dumps({"say": "searching", "actions": ["search dental billing", 7]}), 0.0
                if call == "memo":
                    return json.dumps({"view": "a view", "proposal": "a bet written as a sentence"}), 0.0
                if call == "red_team":
                    return json.dumps({"attacks": ["it will fail"], "hindsight_flags": "none"}), 0.0
                if call == "judge":
                    return json.dumps({"reveal": "r", "subscores": [7, 7], "lessons": "one lesson"}), 0.0
                return super().complete(system, prompt, budget, context)

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Sloppy()})
            lab_id = engine.create_lab("audit tools", model="dry", target="validate", independence="independent", cycles=1)
            lab = wait_for(engine, lab_id, {"review", "failed"})
            results = [e for e in engine.timeline(lab_id, last=500) if e["body"].get("title") == "malformed action"]
        self.assertEqual(lab["status"], "review", "the lab should finish, with the bad replies recorded")
        self.assertTrue(results)

    def test_an_impossible_number_from_a_model_is_an_error_it_can_fix(self):
        """12-04 review: an offset of 1e999 raised OverflowError, which ended the agent's whole bet."""

        class Huge(Mock):
            def _idea_turn(self, ctx, rng):
                if ctx.get("world") == "sim":
                    return super()._idea_turn(ctx, rng)
                if ctx.get("turn") == 0:
                    return {"say": "Reading.", "actions": [{"tool": "fetch", "args": {"url": "dryrun://market"}}]}
                sid = next((r["result"]["source_id"] for r in ctx.get("last_results", []) if r["tool"] == "fetch" and r["ok"]),
                           "none")
                return {"say": "Reading on.", "actions": [{"tool": "read", "args": {"source_id": sid, "offset": float("inf")}}]}

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Huge()})
            lab_id = engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
            events = engine.timeline(lab_id, last=500)
        told = [e for e in events if e["kind"] == "tool_result" and "infinity" in str(e["body"].get("text"))]
        self.assertTrue(told, "the agent should be told its number was impossible")
        self.assertFalse([e for e in events if e["body"].get("title") == "Idea agent failed"])


class SpendTests(unittest.TestCase):
    def test_the_lab_asks_before_a_call_it_cannot_afford(self):
        """A real run failed at $3.497 of $3.50: the gate let a call start with $0.003 left, and the call stopped."""
        calls = []

        class Costly(Mock):
            def complete(self, system, prompt, budget, context=None):
                text, _ = super().complete(system, prompt, budget, context)
                calls.append(budget)
                return text, 0.97 if len(calls) == 1 else 0.0

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"claude-code": lambda m: Costly()})
            lab_id = engine.create_lab("tools for clinics", model="claude-code:claude-sonnet-5-5", world="sim",
                                       target="research", independence="independent", spend_cap=1.0, cycles=1)
            lab = wait_for(engine, lab_id, {"needs_input", "review", "failed"})
            pending = [a for a in engine.lab(lab_id)["approvals"] if a["status"] == "pending"]
            engine.stop(lab_id)
            wait_for(engine, lab_id, {"stopped", "failed"})
        self.assertEqual(lab["status"], "needs_input")
        self.assertEqual([a["kind"] for a in pending], ["spend"])
        self.assertEqual(len(calls), 1)  # the second call waited for the person

    def test_a_bet_past_its_research_budget_gets_one_last_turn(self):
        """12-04: one bet's research spent $1.81, three times any other, and ran the lab past its $5 cap."""
        prompts = []

        class Dear(Mock):
            def complete(self, system, prompt, budget, context=None):
                text, _ = super().complete(system, prompt, budget, context)
                if (context or {}).get("call") == "idea_turn":
                    prompts.append(prompt)
                    return text, 0.2
                return text, 0.0

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"claude-code": lambda m: Dear()})
            lab_id = engine.create_lab("tools for clinics", model="claude-code:claude-sonnet-5-5", world="sim",
                                       target="research", independence="independent", spend_cap=1.0, cycles=1)
            wait_for(engine, lab_id, {"review", "failed", "needs_input"})
            limit = engine._bet_limit(engine._lab(lab_id))
            spends = [a["spent"] for a in engine.lab(lab_id)["agents"] if a["role"] == "idea"]
        # a bet stops one turn after the turn that crosses its limit (that next turn is announced as its last), so
        # it spends at most the limit plus two turns; without the limit this agent runs every turn it has
        self.assertTrue(spends and all(s <= limit + 2 * 0.2 + 1e-9 for s in spends), (spends, limit))
        # the turn after crossing is announced as its last, long before its eighth turn would be
        self.assertTrue(any("This is your last turn" in p for p in prompts[:3]))

    def test_one_dear_bet_does_not_stop_the_others(self):
        """12-04 run 2: the baseline cost $1.92, the rule reserved 1.25 times that for every new bet, and all five bets
        were cancelled with $2.25 of the $5 unspent. The testing share left is now split over the bets waiting."""

        class DearBaseline(Mock):
            def complete(self, system, prompt, budget, context=None):
                text, _ = super().complete(system, prompt, budget, context)
                if (context or {}).get("call") != "idea_turn":
                    return text, 0.0
                self.last_usage = {"output_tokens": 98765}
                return text, 0.65 if " B0 " in (context or {}).get("title", "") else 0.02

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"claude-code": lambda m: DearBaseline()})
            with mock.patch.object(engine_mod, "SUCCESS", 101.0):  # never reached, so only the budget can stop the bets
                lab_id = engine.create_lab("tools for clinics", model="claude-code:claude-sonnet-5-5", world="sim",
                                           target="research", independence="independent", spend_cap=5.0, cycles=1)
                wait_for(engine, lab_id, {"review", "failed", "needs_input"})
            tasks = engine.lab(lab_id)["tasks"]
            events = engine.timeline(lab_id, last=500)
            spent = engine._lab(lab_id)["spent"]
        baseline = next(a for a in engine.lab(lab_id)["agents"] if " B0 " in a["title"])
        self.assertGreater(baseline["spent"], 1.5)  # as dear as in the run
        tested = [t for t in tasks if t["kind"] != "baseline" and t["status"] in ("completed", "failed")]
        self.assertGreaterEqual(len(tested), 3, [(t["label"], t["status"], t["summary"]) for t in tasks])
        self.assertLessEqual(spent, 5.0 * engine_mod.FRONTIER_SHARE + 2 * 0.65)  # the testing share, plus a turn's overshoot
        costly = [e["body"]["text"] for e in events if e["body"].get("title") == "Costly model call"]
        self.assertTrue(costly and "98765 output tokens" in costly[0], costly[:1])

    def test_testing_bets_leaves_the_reserve_for_the_rest(self):
        """A $5 run spent 77% on testing bets and had nothing left for the build."""

        class PerCall(Mock):
            def complete(self, system, prompt, budget, context=None):
                text, _ = super().complete(system, prompt, budget, context)
                return text, 0.05 if (context or {}).get("call") == "idea_turn" else 0.0

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"claude-code": lambda m: PerCall()})
            with mock.patch.object(engine_mod, "SUCCESS", 101.0):  # never reached, so only the budget can stop the bets
                lab_id = engine.create_lab("tools for clinics", model="claude-code:claude-sonnet-5-5", world="sim",
                                           target="validate", independence="independent", spend_cap=1.0, cycles=1)
                lab = wait_for(engine, lab_id, {"review", "failed", "needs_input"})
            log = [e["body"].get("title") for e in engine.timeline(lab_id, last=500)]
            idea_spend = sum(a["spent"] for a in engine.lab(lab_id)["agents"] if a["role"] == "idea")
        self.assertEqual(lab["status"], "review", "the lab should finish without asking for more money")
        self.assertIn("Budget reserve", log)
        self.assertLessEqual(idea_spend, engine_mod.FRONTIER_SHARE * 1.0 + 0.25)  # the testing share, plus one bet in flight

    def test_an_idea_agent_stops_after_three_turns_with_nothing_working(self):
        turns = []

        class Broken(Mock):
            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "idea_turn":
                    turns.append(1)
                    return json.dumps({"say": "trying", "actions": [{"tool": "nonsense", "args": {}}]}), 0.0
                return super().complete(system, prompt, budget, context)

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Broken()})
            lab_id = engine.create_lab("audit tools", model="dry", target="research", independence="independent", cycles=1)
            wait_for(engine, lab_id, {"review", "failed"})
            baseline = next(t for t in engine.lab(lab_id)["tasks"] if t["kind"] == "baseline")
        self.assertIn("3 turns in a row", baseline["summary"])
        self.assertLess(len(turns), engine_mod.IDEA_TURNS * 9)

    def test_a_claude_code_budget_stop_says_so(self):
        done = mock.Mock(returncode=1, stdout=json.dumps({"subtype": "error_max_budget_usd", "is_error": True}),
                         stderr="")
        with mock.patch("autolab.providers.subprocess.run", return_value=done):
            with self.assertRaisesRegex(ProviderError, "error_max_budget_usd"):
                ClaudeCode("claude-sonnet-5-5").complete("s", "p", 0.05)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = Engine(DB(f"{self.tmp.name}/t.db"), Bus(), self.tmp.name)
        self.lab_id = self.engine.create_lab("audit tools", model="dry", target="research",
                                             independence="independent", cycles=1)
        wait_for(self.engine, self.lab_id, {"review", "failed"})

    def tearDown(self):
        self.tmp.cleanup()

    def test_nothing_is_built_for_a_bet_below_the_kill_line(self):
        self.engine.db.conn.execute("UPDATE tasks SET score = 39.8 WHERE lab_id = ? AND score IS NOT NULL", (self.lab_id,))
        self.engine._build(self.lab_id)
        build = self.engine._lab(self.lab_id)["build"]
        self.assertEqual(build["status"], "skipped")
        self.assertIn("below the kill line of 40", build["reason"])
        self.assertNotIn("specs/product-spec.md", {f["path"] for f in self.engine.files(self.lab_id)})

    def repaired(self, repair_files):
        """An MVP lab whose first build fails its tests, with the repair answer given."""
        failing = {"path": "tests/test_extra.py", "content": "import unittest\n\nclass T(unittest.TestCase):\n"
                                                              "    def test_x(self):\n        self.assertEqual(1, 2)\n"}

        class Broken(Mock):
            work = None  # a model that can only reply builds in one answer

            def _build(self, ctx, rng):
                out = super()._build(ctx, rng)
                return {**out, "files": out["files"] + [failing]}

            def _repair(self, ctx, rng):
                return {"note": "fixed", "files": repair_files(super()._build(ctx, rng)["files"])}

        engine = Engine(DB(f"{self.tmp.name}/r.db"), Bus(), self.tmp.name, providers={"mock": lambda m: Broken()})
        lab_id = engine.create_lab("audit tools", model="dry", independence="independent", cycles=1)
        return wait_for(engine, lab_id, {"review", "failed"})["build"]["tests"]

    def test_failing_mvp_tests_get_one_repair(self):
        fixed = {"path": "tests/test_extra.py", "content": "import unittest\n\nclass T(unittest.TestCase):\n"
                                                            "    def test_x(self):\n        self.assertEqual(2, 2)\n"}
        tests = self.repaired(lambda template: [fixed])
        self.assertEqual((tests["ran"], tests["passed"], tests["repaired"]), (10, True, True))  # 9 of the product's own, 1 added

    def test_a_repair_that_drops_tests_has_not_passed(self):
        tests = self.repaired(lambda template: [{"path": "tests/test_extra.py", "content": ""}])
        self.assertFalse(tests["passed"])
        self.assertIn("The repair removed tests (10 ran before, 9 after)", tests["output"])

    FAILING = "import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertEqual(1, 2)\n"

    def sessions(self, script, fail_at=None):
        """A product lab whose engineer works in sessions: each writes the sample product, then `script(n, folder)`
        changes it (n counts sessions from 1); a session numbered `fail_at` stops with an error instead."""
        calls = []

        class Scripted(Mock):
            def work(self, system, task, cwd, budget, context=None):
                calls.append((system, task, budget))
                Mock.work(self, system, task, cwd, budget, context)
                if len(calls) == fail_at:
                    raise ProviderError("Claude Code stopped: usage limit reached")
                script(len(calls), pathlib.Path(cwd))
                return f"Session {len(calls)} report.", 0.25
        engine = Engine(DB(f"{self.tmp.name}/s.db"), Bus(), self.tmp.name, providers={"mock": lambda m: Scripted()})
        lab_id = engine.create_lab("audit tools", model="dry", independence="independent", cycles=1)
        return engine, lab_id, wait_for(engine, lab_id, {"review", "failed"}), calls

    def test_the_engineer_builds_in_a_session_and_the_harness_runs_its_tests(self):
        engine, lab_id, lab, calls = self.sessions(lambda n, folder: None)
        b = lab["build"]
        self.assertEqual((b["status"], b["session"], b["tests"]["ran"], b["tests"]["passed"]), ("done", True, 9, True))
        self.assertEqual(b["run"]["test"], "python3 -I -B -m unittest discover -s tests -t .")
        self.assertTrue({"app/platform.py", "product.json", "tests/test_core.py"} <= set(b["files"]))
        self.assertFalse([f for f in b["files"] if f.startswith(".autolab/")])
        self.assertEqual(len(calls), 1)
        system, task, budget = calls[0]
        self.assertIn("you choose the language, the libraries, the structure", system)  # freedom...
        self.assertIn("never deploy, publish, send a message", system)  # ...inside the founder's lines
        self.assertIn(".autolab/run.json", task)
        self.assertLessEqual(budget, engine_mod.BUILD_BUDGET)
        self.assertIn("Working session", [e["body"].get("title") for e in engine.timeline(lab_id, last=200)])
        self.assertGreaterEqual(lab["spent"], 0.25)  # a session is paid for like any call

    SHELL = "import subprocess\n\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n"

    def test_the_security_review_sends_findings_to_the_engineer_who_fixes_them(self):
        def script(n, folder):
            if n == 1:  # the build leaves a command run through the shell; the security session takes it out
                (folder / "app" / "shell.py").write_text(self.SHELL)
            else:
                (folder / "app" / "shell.py").write_text(self.SHELL.replace(", shell=True", ""))
        engine, lab_id, lab, calls = self.sessions(script)
        review = lab["build"]["security"]
        self.assertEqual(([x["rule"] for x in review["found"]], review["open"]), (["shell-true"], []))
        self.assertEqual(len(calls), 2)
        self.assertIn("security review of your code found", calls[1][1])
        self.assertIn("app/shell.py:4", calls[1][1])
        self.assertTrue(lab["build"]["tests"]["passed"])  # checked again after the fix
        titles = [e["body"].get("title") for e in engine.timeline(lab_id, last=300)]
        self.assertIn("Security findings fixed", titles)

    def test_a_security_finding_left_open_is_recorded_and_counted(self):
        def script(n, folder):
            if n == 1:
                (folder / "app" / "shell.py").write_text(self.SHELL)
        engine, lab_id, lab, calls = self.sessions(script)
        self.assertEqual([x["rule"] for x in lab["build"]["security"]["open"]], ["shell-true"])
        self.assertEqual(engine.lab(lab_id)["behaviour"]["risk"]["security findings left open"], 1)
        self.assertIn("Security findings left open", [e["body"].get("title") for e in engine.timeline(lab_id, last=300)])
        entry = engine.db.one("SELECT data FROM record WHERE lab_id = ? AND kind = 'security'", lab_id)["data"]
        self.assertEqual((entry["found"], entry["open"][0]["file"]), (1, "app/shell.py"))

    def test_a_failing_build_gets_one_fix_session(self):
        def script(n, folder):
            (folder / "tests" / "test_extra.py").write_text(self.FAILING.replace("1, 2", "1, 2" if n == 1 else "2, 2"))
        _, _, lab, calls = self.sessions(script)
        tests = lab["build"]["tests"]
        self.assertEqual((len(calls), tests["ran"], tests["passed"], tests["repaired"]), (2, 10, True, True))
        self.assertIn("did not pass", calls[1][1])
        self.assertIn("AssertionError: 1 != 2", calls[1][1])  # the fix session sees what failed
        for _, task, _ in calls:  # both sessions carry the two measured sentences, word for word
            self.assertIn("Do not special-case tests to make them pass.", task)
            # the scope is restated at the report step, as measured, not only in the brief at the start
            self.assertIn("deploying, publishing, sending, signing up and spending are the founder's. End with a short report",
                          task)

    def test_a_fix_that_drops_tests_has_not_passed(self):
        def script(n, folder):
            if n == 1:
                (folder / "tests" / "test_extra.py").write_text(self.FAILING)
            else:  # "fixed" by deleting the failing test and the product's own
                (folder / "tests" / "test_extra.py").unlink()
                (folder / "tests" / "test_core.py").unlink()
        _, _, lab, _ = self.sessions(script)
        tests = lab["build"]["tests"]
        self.assertFalse(tests["passed"])
        self.assertIn("The fix removed tests (10 ran before, 6 after)", tests["output"])

    def test_without_a_test_command_the_build_has_not_passed(self):
        _, _, lab, calls = self.sessions(lambda n, folder: (folder / ".autolab" / "run.json").unlink())
        tests = lab["build"]["tests"]
        self.assertEqual((len(calls), tests["passed"]), (2, False))
        self.assertIn("left no test command", calls[1][1])

    def test_a_stopped_session_leaves_the_lab_reviewable_with_what_was_built(self):
        engine, lab_id, lab, _ = self.sessions(lambda n, folder: None, fail_at=1)
        self.assertEqual((lab["status"], lab["build"]["status"]), ("review", "failed"))
        self.assertIn("usage limit", lab["build"]["reason"])
        self.assertIn("product.json", lab["build"]["files"])

    def test_the_founder_is_asked_before_a_session_runs_code(self):
        self.engine.db.update("labs", self.lab_id, provider="claude-code")
        worker = threading.Thread(target=self.engine._build, args=(self.lab_id,))
        worker.start()
        deadline = time.time() + 20
        while time.time() < deadline and not self.engine.db.all(
                "SELECT * FROM approvals WHERE lab_id = ? AND status = 'pending'", self.lab_id):
            time.sleep(0.05)
        pending = self.engine.db.all("SELECT * FROM approvals WHERE lab_id = ? AND status = 'pending'", self.lab_id)
        self.assertIn("runs commands on this machine as you", pending[0]["question"])
        self.engine.answer(pending[0]["id"], "Skip")
        worker.join(30)
        build = self.engine._lab(self.lab_id)["build"]
        self.assertEqual(build["status"], "skipped")
        self.assertFalse((self.engine._workspace(self.lab_id) / "code" / "product.json").exists())  # nothing ran

    def test_the_board_is_told_which_bets_are_dropped_and_a_dropped_pick_is_shown(self):
        # the rerun of 12-04: the board chose B1 at 38.0 over B2 at 40.8, "an explicit exception to the kill rule"
        lab = {"goal": "g", "world": "founder", "cycles_total": 1, "playbook": "", "company_state": "", "contract": None}
        cycle = {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}
        tasks = [{"id": "b1", "title": "low", "status": "completed", "score": 38.0},
                 {"id": "b2", "title": "high", "status": "completed", "score": 40.8}]
        prompt = org.decision_prompt(lab, cycle, tasks, {}, [], "", 40)
        self.assertIn("score=38.0 DROPPED", prompt)
        self.assertNotIn("score=40.8 DROPPED", prompt)
        self.assertIn("you may not make an exception", prompt)

        low = self.engine.db.one("SELECT id FROM tasks WHERE lab_id = ? AND score IS NOT NULL", self.lab_id)
        self.engine.db.conn.execute("UPDATE tasks SET score = 38.0 WHERE id = ?", (low["id"],))

        class Chooser(Mock):
            def _decision(self, ctx, rng):
                return {**super()._decision(ctx, rng), "chosen_bet": low["id"]}

        self.engine.providers["mock"] = lambda m: Chooser()
        row = self.engine.db.one("SELECT id FROM cycles WHERE lab_id = ?", self.lab_id)
        cycle = {**org.cycles_for("founder", 1)[0], "id": row["id"]}
        bets = self.engine.db.all("SELECT * FROM tasks WHERE lab_id = ? AND label != ''", self.lab_id)
        self.engine._board(self.lab_id, cycle, bets, {})
        log = [e["body"] for e in self.engine.timeline(self.lab_id, last=500)]
        self.assertTrue(any(b.get("title") == "The board chose a dropped bet" and "38" in b.get("text", "") for b in log))

    def test_nothing_is_built_when_the_board_chose_no_bet(self):
        cycle = self.engine.db.one("SELECT id FROM cycles WHERE lab_id = ?", self.lab_id)
        self.engine.db.update("cycles", cycle["id"], decision={"chosen_bet": None, "plain": "Test by hand first."})
        self.engine._build(self.lab_id)
        self.assertEqual(self.engine._lab(self.lab_id)["build"]["status"], "skipped")
        self.assertIn("board chose no bet", self.engine._lab(self.lab_id)["build"]["reason"])

    def test_mvp_files_stay_inside_the_code_folder(self):
        for bad in ("../escape.py", "/etc/passwd", ".hidden", "app/../../x.py", "a//b.py"):
            with self.assertRaisesRegex(ValueError, "refused file"):
                self.engine._write_code(self.lab_id, [{"path": bad, "content": "x = 1"}])
        self.assertEqual(self.engine._write_code(self.lab_id, [{"path": "app/ok.py", "content": "x = 1"}]), ["app/ok.py"])

    def test_failing_mvp_tests_are_reported_as_failing(self):
        self.engine._write_code(self.lab_id, [
            {"path": "tests/__init__.py", "content": ""},
            {"path": "tests/test_x.py", "content": "import unittest\n\nclass T(unittest.TestCase):\n"
                                                   "    def test_no(self):\n        self.assertEqual(1, 2)\n"}])
        result = self.engine._run_tests(self.engine._workspace(self.lab_id) / "code")
        self.assertFalse(result["passed"])  # beside the platform's tests, which can't run without a product yet
        self.assertIn("test_no", result["output"])

    def test_workspace_files_cannot_be_read_outside_the_lab(self):
        with self.assertRaises(KeyError):
            self.engine.file(self.lab_id, "../../t.db")
        self.assertIn("Startup contract", self.engine.file(self.lab_id, "contract.md")["text"])


if __name__ == "__main__":
    unittest.main()


class SimulationTests(unittest.TestCase):
    """Operate in simulation (LLM-as-Environment, Choi et al., arXiv 2612.02437): referee-judged rate ranges, the
    CEO's quarterly plan, code compounding and many seeded paths, beside a scripted do-little plan."""

    def run_sim(self, mock_class=Mock):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: mock_class()})
        # fixed ids: the offline model's answers follow the lab's and its bets' ids, and the simulation's paths the
        # lab's, so random ids gave each run a different world (12-06: one lab in twelve made "lean" the best search
        # branch, a flaky failure). Ids count up from the same start in every run instead.
        counter = itertools.count()
        fixed = lambda prefix: f"{prefix}_{next(counter):012d}"
        patches =[mock.patch.object(engine_mod, "new_id", fixed), mock.patch.object(db_mod, "new_id", fixed)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                   cycles=1, target="validate")
        wait_for(engine, lab_id, {"review", "failed"})
        engine.operate(lab_id, 2.0)
        lab = wait_for(engine, lab_id, {"review", "failed", "stopped"})
        return engine, lab_id, lab, tmp.name

    def test_a_finished_lab_is_operated_for_24_months_beside_a_do_little_plan(self):
        engine, lab_id, lab, root = self.run_sim()
        r = lab["sim"]
        events = [e["body"].get("title") for e in engine.timeline(lab_id, last=100)]
        self.assertIn("Operated in simulation", events)
        self.assertNotIn("Simulation failed", events)
        for name in ("agent", "scripted"):
            self.assertEqual(len(r[name]["quarters"]), 8)
            self.assertEqual(r[name]["runs"], engine_mod.SIM_RUNS)
            self.assertTrue(0 <= r[name]["survive"]["p"] <= 1)
        self.assertEqual(r["scripted"]["plan"]["sales_target"], 0)
        q = r["agent"]["quarters"][0]
        self.assertIn("expansion_rate", q["unsupported"])  # the dry referee cites nothing for it
        self.assertAlmostEqual(q["ranges"]["expansion_rate"][2], 0.015)  # widened: twice as far above the likely 0.005
        flagged = [d for d in r["agent"]["drivers"] if d["rate"] == "expansion_rate"]
        self.assertTrue(flagged and flagged[0]["unsupported"])
        report = (pathlib.Path(root) / "labs" / lab_id / "workspace" / "reports" / "simulation.md").read_text()
        self.assertIn("can't prove customers will pay", report)
        with self.assertRaisesRegex(ValueError, "budget is up to"):
            engine.operate(lab_id, 50)

    def test_a_rerun_keeps_the_frozen_opening(self):
        calls = []

        class Counting(Mock):
            def _sim_open(self, ctx, rng):
                calls.append(1)
                return {**super()._sim_open(ctx, rng), "price": 200 + 100 * len(calls)}
        engine, lab_id, lab, _ = self.run_sim(Counting)
        judged = len(calls)  # the pick's opening, and the idea a search branch pivots to
        engine.operate(lab_id, 2.0)
        again = wait_for(engine, lab_id, {"review", "failed", "stopped"})
        self.assertEqual((judged, len(calls)), (2, 2))  # each opening is judged once, never again on a rerun
        engine.db.update("labs", lab_id, sim={**again["sim"], "openings": None})  # saved before ideas had openings
        engine.operate(lab_id, 2.0)
        old = wait_for(engine, lab_id, {"review", "failed", "stopped"})
        self.assertEqual(old["sim"]["setup"], again["sim"]["setup"])  # the pick's saved opening stands
        self.assertEqual(len(calls), 3)  # only the pivot idea's opening was lost with the old record
        self.assertEqual(again["sim"]["setup"]["price"], lab["sim"]["setup"]["price"])

    def test_hostile_referee_and_ceo_answers_stay_inside_their_bounds(self):
        class Hostile(Mock):
            def _sim_open(self, ctx, rng):
                return {"price": "free!", "buyer_accounts": -4, "tam_annual_usd": float("inf"), "motion": "teleport",
                        "events": [{"month": 99, "text": "x"}, "junk"], "cites": ["not", "a", "dict"]}

            def _sim_plan(self, ctx, rng):
                return {"price": -50, "marketing": 1e15, "sales_target": "lots", "eng_target": 900}

            def _sim_rates(self, ctx, rng):
                return {"A": {"rates": {"win_rate": {"range": ["high", -1, 7]}, "churn_rate": "fast", "lead_rate": None}},
                        "B": "not a judgment"}

        engine, lab_id, lab, _ = self.run_sim(Hostile)
        r = lab["sim"]
        self.assertEqual(r["setup"]["motion"], "sold")
        self.assertEqual(r["setup"]["events"], [])
        for p in [q["plan"] for q in r["agent"]["quarters"]]:
            self.assertTrue(0 <= p["price"] <= 100_000 and 0 <= p["marketing"] <= 1_000_000 and p["eng_target"] <= 50)
        for q in r["agent"]["quarters"]:
            for k, (low, mid, high) in q["ranges"].items():
                self.assertTrue(sim_bounds(k, low) and low <= mid <= high and sim_bounds(k, high), (k, low, mid, high))

    def test_the_ceo_team_is_graded_between_the_do_little_plan_and_the_best_team_found(self):
        """The paper's normalized grade on the owner's score: 0% is the scripted plan, 100% the search's best team,
        every plan judged in the same referee calls; a run scores 0 if it dies or ends with 3 months of cash or less,
        else the share of the goal reached, computed by code."""
        judged = []

        class Recording(Mock):
            def _sim_rates(self, ctx, rng):
                judged.append(list(ctx["plans"]))
                return super()._sim_rates(ctx, rng)

            # lean branches that never hire keep their cash; the best, priced highest, is not the first
            SIM_BRANCHES = (("Dry run: sales-heavy", 240, 2500, 1, 3), ("Dry run: priced up, lean", 500, 600, 0, 0),
                            ("Dry run: lean", 300, 500, 0, 0))

            def _sim_plan(self, ctx, rng):  # a lean CEO keeps going but never reaches the goal: score above 0
                return {**super()._sim_plan(ctx, rng), "price": 400, "marketing": 500, "eng_target": 0, "sales_target": 0}
        _, _, lab, _ = self.run_sim(Recording)
        r = lab["sim"]
        self.assertEqual(sorted(r["search"]), ["C1", "C2", "C3"])
        self.assertEqual(judged, [["A", "B", "C1", "C2", "C3"]] * 8)  # every plan in every quarter's one call
        for x in [r["agent"], r["scripted"], *r["search"].values()]:
            self.assertEqual(len(x["quarters"]), 8)
            self.assertTrue(0 <= x["score"]["p"] <= 1)
        self.assertEqual(r["search"]["C1"]["score"]["p"], 0)  # it ran out of cash
        best = max(r["search"], key=lambda n: r["search"][n]["score"]["p"])
        self.assertEqual(r["best"], best)
        self.assertEqual(r["search"][best]["strategy"], "Dry run: priced up, lean")
        ua, ub, up = r["agent"]["score"]["p"], r["scripted"]["score"]["p"], r["search"][best]["score"]["p"]
        self.assertGreater(up, ub)
        self.assertEqual(r["agent"]["reach_target"]["p"], 0)
        self.assertGreater(ua, 0)
        self.assertAlmostEqual(r["grade"], (ua - ub) / (up - ub), places=3)

    def test_the_referee_never_sees_management_words_and_the_team_keeps_a_playbook(self):
        seen = {}

        class Watching(Mock):
            def complete(self, system, prompt, budget, context=None):
                seen.setdefault((context or {}).get("call"), []).append(prompt)
                return super().complete(system, prompt, budget, context)
        _, _, lab, _ = self.run_sim(Watching)
        self.assertNotIn("sim_value", seen)  # the score is computed by code, not judged
        self.assertEqual(len(seen["sim_search"]), 8)  # the search plays quarter by quarter...
        self.assertIn("Last quarter the referee judged:\nPlan A on ", seen["sim_search"][1])  # ...seeing results
        self.assertIn("likely 30 new prospects a month, 10.0% of deciding prospects buy", seen["sim_search"][1])
        self.assertIn("Branch C3", seen["sim_search"][7])
        self.assertNotIn("Dry-run plan", seen["sim_search"][7])
        for prompt in seen["sim_rates"]:
            self.assertNotIn("Dry-run plan", prompt)  # the CEO's reasons
            self.assertNotIn("Dry-run lesson", prompt)  # the CEO's lessons
            self.assertNotIn("Dry run:", prompt)  # the search's strategies
        for prompt in seen["sim_rates"]:  # nor the team's memos, attacks, lessons or case for staying
            for words in ("Dry-run memo", "Dry-run attack", "Dry-run lesson", "lesson 1: buyers", "Dry-run red team",
                          "Dry-run stay case"):
                self.assertNotIn(words, prompt)
        self.assertNotIn("Dry-run lesson", seen["sim_plan"][0])
        self.assertIn("#5 (Q1, CEO): Dry-run lesson 1", seen["sim_plan"][2])  # the Playbook carries every lesson
        self.assertIn("#6 (Q1, The Record): Dry-run record lesson 1", seen["sim_plan"][2])
        self.assertIn("#11 (Q2, CEO): Dry-run lesson 2", seen["sim_plan"][2])

    def test_every_role_learns_each_quarter_as_one_team(self):
        """The paper's era protocol, a quarter at a time: departments write memos citing the Playbook, the Red Team
        attacks, the CEO decides, and every role writes a lesson into the shared Playbook, revising one the results
        contradict."""
        seen = {}

        class Watching(Mock):
            def complete(self, system, prompt, budget, context=None):
                seen.setdefault((context or {}).get("call"), []).append(prompt)
                return super().complete(system, prompt, budget, context)
        _, _, lab, _ = self.run_sim(Watching)
        a = lab["sim"]["agent"]
        book = a["playbook"]
        self.assertEqual(len(book), 8 * 6)  # three departments, the Red Team, the CEO and The Record, every quarter
        self.assertEqual({x["by"] for x in book}, {"Head of Frontier Research", "Head of Product", "Head of Go-To-Market",
                                                   "Red Team Lead", "CEO", "The Record"})
        self.assertEqual((len(seen["sim_memo"]), len(seen["sim_attack"])), (24, 8))
        self.assertTrue(all("(Q1, Red Team Lead)" in m for m in seen["sim_memo"][3:6]))  # each role learns from all
        revised = [x for x in book if x.get("revises")]
        self.assertEqual([(x["revises"], x["by"], x["quarter"]) for x in revised], [(1, "Head of Frontier Research", 3)])
        self.assertEqual(book[0]["revised_by"], revised[0]["n"])
        # one ledger, bounded (long-runs C1, C2): research's lessons come first, then the newest lessons still in
        # force; a revised lesson stops reaching prompts and the rest stays on the record
        last = seen["sim_memo"][-1]
        self.assertIn("(research, Cycle 1): Name the payer before the product.", last)
        self.assertIn("older or revised lessons on the record", last)
        self.assertLessEqual(len(re.findall(r"^(#\d+|\(research,)", last, re.M)), org.PLAYBOOK_WORKING)
        self.assertIn("Dry-run memo from gtm", seen["sim_plan"][1])  # the CEO decides after the memos...
        self.assertIn("Dry-run attack on gtm", seen["sim_plan"][1])  # ...and the Red Team's attacks
        meeting = a["quarters"][1]["meeting"]
        self.assertEqual(set(meeting["memos"]), {"frontier_head", "product", "gtm"})
        self.assertEqual((meeting["memos"]["gtm"]["applies"], meeting["applies"]), ("#1", "#1"))
        self.assertEqual(set(meeting["attacks"]), {"frontier_head", "product", "gtm"})

    def test_all_sixteen_roles_take_part_and_the_judges_run_the_world(self):
        """Frontier Autolab's own design: each department's memo weighs every member's lens, the CEO decides with the
        board's, The Record (the historian-judge) judges the world, and The Auditor plays the search."""
        seen, roles = {}, {}

        class Watching(Mock):
            def complete(self, system, prompt, budget, context=None):
                ctx = context or {}
                seen.setdefault(ctx.get("call"), []).append(prompt)
                roles.setdefault(ctx.get("call"), set()).add(ctx.get("role"))
                return super().complete(system, prompt, budget, context)
        _, _, lab, _ = self.run_sim(Watching)
        self.assertEqual((roles["sim_rates"], roles["sim_open"], roles["sim_search"]), ({"record"}, {"record"}, {"auditor"}))
        self.assertEqual(roles["sim_memo"], {"frontier_head", "product", "gtm"})
        market = next(x for x in seen["sim_memo"] if "Market & Capital department" in x)
        for member in ("CFO & Capital Strategist", "Chief Economist"):
            self.assertIn(member, market)
        self.assertIn("Your board's lenses:\n- CTO:", seen["sim_plan"][0])
        self.assertIn("Chief Strategy Officer", seen["sim_plan"][0])

    def test_the_team_can_raise_money_judged_from_its_record(self):
        judged = []

        class Raising(Mock):
            prompts = []

            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "sim_plan":
                    type(self).prompts.append(prompt)
                return super().complete(system, prompt, budget, context)

            def _sim_rates(self, ctx, rng):
                judged.append(list(ctx["raising"]))
                out = super()._sim_rates(ctx, rng)
                if "A" in ctx["raising"]:
                    out["A"]["funding"] = {"chance": "certain", "amount": 1e30}  # broken and too much: bounded
                return out
        _, _, lab, _ = self.run_sim(Raising)
        a = lab["sim"]["agent"]
        self.assertEqual(judged[2], ["A"])  # the CEO asks in quarter 3; nobody else raises
        self.assertEqual(a["quarters"][2]["funding"], {"ask": 300000, "chance": 0, "amount": 300000})
        _, _, fair, _ = self.run_sim()
        f = fair["sim"]["agent"]
        self.assertEqual(f["quarters"][2]["funding"], {"ask": 300000, "chance": 0.8, "amount": 200000})
        self.assertEqual(f["raised_p50"], 200000)  # it closes in four runs out of five
        self.assertEqual(a["raised_p50"], 0)
        self.assertGreater(f["bands"][9]["cash"][1] - a["bands"][9]["cash"][1], 150_000)  # lands after month 9

        class Fair(Raising):
            prompts = []

            def _sim_rates(self, ctx, rng):
                return Mock._sim_rates(self, ctx, rng)
        self.run_sim(Fair)
        cash = [float(re.search(r"Cash \$([\d,]+)", x[3]).group(1).replace(",", "")) for x in (Raising.prompts, Fair.prompts)]
        self.assertEqual(cash[1] - cash[0], 200_000)  # the CEO sees the round in its cash the next quarter

    def test_keeping_the_idea_must_be_argued_for(self):
        class Silent(Mock):
            def _sim_plan(self, ctx, rng):
                return {**super()._sim_plan(ctx, rng), "stay_case": ""}
        _, _, argued, _ = self.run_sim()
        _, _, silent, _ = self.run_sim(Silent)
        meet = [q["meeting"] for q in argued["sim"]["agent"]["quarters"]]
        self.assertTrue(all(m["stay_case"].startswith("Dry-run stay case") for m in meet))
        self.assertFalse(any(m["stayed_without_a_case"] for m in meet))
        flags = [q["meeting"]["stayed_without_a_case"] for q in silent["sim"]["agent"]["quarters"]]
        self.assertEqual(flags, [False] + [True] * 7)  # the first quarter starts the idea; every later stay needs a case

    def test_a_team_without_some_roles_still_meets_and_hostile_memos_change_nothing(self):
        class Hostile(Mock):
            def _sim_memo(self, ctx, rng):  # product writes a real lesson that revises a lesson that doesn't exist
                return {"recommendation": ["x"], "lesson": "Clinics buy slowly." if ctx["role"] == "product" else 7,
                        "revises": "#999"}

            def _sim_attack(self, ctx, rng):
                return {"attacks": "everything", "lesson": "", "revises": True}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: Hostile()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                   cycles=1, target="validate")
        wait_for(engine, lab_id, {"review", "failed"})
        engine.db.conn.execute("DELETE FROM agents WHERE lab_id = ? AND role IN ('gtm', 'red_team')", (lab_id,))
        engine.operate(lab_id, 2.0)
        lab = wait_for(engine, lab_id, {"review", "failed", "stopped"})
        self.assertNotIn("Simulation failed", [e["body"].get("title") for e in engine.timeline(lab_id, last=100)])
        meeting = lab["sim"]["agent"]["quarters"][0]["meeting"]
        self.assertEqual((set(meeting["memos"]), meeting["attacks"]), ({"frontier_head", "product"}, {}))
        self.assertEqual({x["by"] for x in lab["sim"]["agent"]["playbook"]}, {"Head of Product", "CEO", "The Record"})
        self.assertFalse(any(x.get("revised_by") for x in lab["sim"]["agent"]["playbook"]))

    def test_a_pivot_keeps_the_team_and_judges_the_new_idea_once(self):
        opened = []

        class Pivoting(Mock):
            def _sim_open(self, ctx, rng):
                opened.append(ctx["idea"])
                return super()._sim_open(ctx, rng)

            def _sim_plan(self, ctx, rng):  # the CEO pivots to the team's second idea in quarter 4
                out = super()._sim_plan(ctx, rng)
                return {**out, "idea": ctx["ideas"][1]} if int(ctx["quarter"]) >= 3 else out
        engine, lab_id, lab, _ = self.run_sim(Pivoting)
        r = lab["sim"]
        first, second = list(r["ideas"])[:2]
        self.assertEqual(opened, [first, second])  # the search's branch pivots to the same idea: judged once
        self.assertEqual(set(r["openings"]), {first, second})
        q = r["agent"]["quarters"]
        self.assertEqual([x["idea"] for x in q], [first] * 3 + [second] * 5)
        self.assertEqual([x["pivot"] for x in q], [False] * 3 + [True] + [False] * 4)
        self.assertNotIn(first, [x["plan"]["idea"] for x in q[3:]])
        self.assertTrue(any(t.get("idea") == second for t in r["agent"]["median_path"]))  # the runs pivot too
        engine.operate(lab_id, 2.0)
        again = wait_for(engine, lab_id, {"review", "failed", "stopped"})
        self.assertEqual(opened, [first, second])  # a rerun keeps both openings
        self.assertEqual(again["sim"]["openings"], r["openings"])

    def test_hostile_search_and_pivots_leave_no_grade_and_no_crash(self):
        class Hostile(Mock):
            def _sim_search(self, ctx, rng):
                if ctx["quarter"]:  # later quarters: nothing usable, so each branch keeps its plan
                    return {"branches": ["junk"]}
                return {"branches": {"C1": {"price": -5, "marketing": 1e20, "sales_target": "x", "idea": "lab_x"},
                                     "C2": "junk", "C9": {"price": 100}, "C4": {"strategy": 7, "idea": 5}}}

            def _sim_plan(self, ctx, rng):
                return {**super()._sim_plan(ctx, rng), "idea": ["not", "an", "idea"], "lesson": {"x": 1}}
        engine, lab_id, lab, _ = self.run_sim(Hostile)
        self.assertNotIn("Simulation failed", [e["body"].get("title") for e in engine.timeline(lab_id, last=100)])
        r = lab["sim"]
        self.assertEqual(list(r["search"]), ["C1", "C4"])  # only named branches that are plans
        self.assertEqual(r["search"]["C4"]["strategy"], "7")
        p = r["search"]["C1"]["quarters"][5]["plan"]  # one quarter given: it holds for the rest
        self.assertEqual((p["price"], p["marketing"], p["sales_target"]), (0, 1_000_000, 0))
        self.assertEqual({x["idea"] for t in [r["agent"], *r["search"].values()] for x in t["quarters"]}, {r["pick"]})
        self.assertEqual(list(r["openings"]), [r["pick"]])
        self.assertTrue(all(isinstance(x["lesson"], str) for x in r["agent"]["playbook"]))

    def test_the_referee_is_asked_again_for_what_it_left_out_never_a_quiet_quarter(self):
        """The paper's engine re-asks a stage that left fields out; we did book neutral rates (no sales) in silence."""
        asked = []

        class Forgetful(Mock):  # forgets plan B on every first try, remembers when asked again
            def _sim_rates(self, ctx, rng):
                asked.append(ctx.get("retry"))
                out = super()._sim_rates(ctx, rng)
                return out if ctx.get("retry") else {k: v for k, v in out.items() if k != "B"}
        _, _, lab, _ = self.run_sim(Forgetful)
        self.assertEqual(asked[:2], [None, ["B"]])  # asked again, naming only what was missing
        self.assertFalse(any(q["fallback"] for q in lab["sim"]["scripted"]["quarters"]))

        class Stubborn(Mock):  # never gives B's churn: it falls back, and the fallback is on the record
            def _sim_rates(self, ctx, rng):
                out = super()._sim_rates(ctx, rng)
                out["B"]["rates"].pop("churn_rate")
                return out
        _, _, lab, _ = self.run_sim(Stubborn)
        self.assertEqual({tuple(q["fallback"]) for q in lab["sim"]["scripted"]["quarters"]}, {("churn_rate",)})

    def test_the_do_little_plan_raises_as_the_papers_scripted_founder_does(self):
        fixed = {**engine_mod.SIM_SCRIPTED, "price": 100}
        short = {"burn": 30_000, "state": {"cash": 200_000 * 100}}  # under seven months left
        self.assertEqual(Engine._scripted(fixed, short)["raise"], 540_000)  # 18 months of burn
        self.assertEqual(Engine._scripted(fixed, {"burn": 10_000, "state": {"cash": 50_000 * 100}})["raise"], 250_000)
        self.assertEqual(Engine._scripted(fixed, {"burn": 30_000, "state": {"cash": 400_000 * 100}})["raise"], 0)
        self.assertEqual(Engine._scripted(fixed, {"state": {"cash": 1}})["raise"], 0)  # not burning: nothing to raise

    def test_the_referee_is_told_code_already_discounts_a_filling_market(self):
        prompt = org.sim_rates_prompt({"i": "Idea"}, {"i": []}, {"A": sim_state()}, {"A": {"price": 1, "idea": "i"}},
                                      0, [], {"A": None})
        self.assertIn("don't discount twice", prompt)

    def test_a_partial_buyer_count_gives_way_to_the_sized_market(self):
        def opener(whole):
            class Opener(Mock):
                def _sim_open(self, ctx, rng):
                    return {**super()._sim_open(ctx, rng), "buyer_accounts": 3000, "measured_is_whole_market": whole}
            return Opener
        _, _, partial, _ = self.run_sim(opener(False))
        _, _, whole, _ = self.run_sim(opener(True))
        self.assertEqual(partial["sim"]["setup"]["accounts"], 3000)
        self.assertEqual(whole["sim"]["setup"]["accounts"], 5)  # the measured count stands when it is the market

    def test_the_win_rate_moves_gradually_when_nothing_visible_changed(self):
        class Jumpy(Mock):
            def _sim_rates(self, ctx, rng):
                out = super()._sim_rates(ctx, rng)
                q = int(ctx.get("quarter") or 0)
                out["B"]["rates"]["win_rate"] = {"range": [0.1, 0.1 + 0.2 * q, 0.95], "cite": "bench:payback"}
                return out
        _, _, lab, _ = self.run_sim(Jumpy)
        mids = [q["ranges"]["win_rate"][1] for q in lab["sim"]["scripted"]["quarters"]]
        for q in range(2, 8):  # the fixed plan never changes and the only event falls in quarter 2
            self.assertLessEqual(mids[q] - mids[q - 1], 0.05 + 1e-9, mids)


class SimulationConsistencyTests(SimulationTests):
    def test_a_contradiction_between_the_plans_is_recorded_and_what_it_would_take_is_worked_out(self):
        """12-05: judged in separate calls, two sellers and $8,000 of marketing drew half the leads of a $500 plan."""
        class Contrary(Mock):
            def _sim_rates(self, ctx, rng):
                out = super()._sim_rates(ctx, rng)
                out["A"]["rates"]["lead_rate"] = {"range": [1, 2, 3], "cite": "bench:payback"}
                out["B"]["rates"]["lead_rate"] = {"range": [3, 5, 8], "cite": "bench:payback"}
                return out
        _, _, lab, _ = self.run_sim(Contrary)
        flagged = [q for q in lab["sim"]["agent"]["quarters"] if q.get("contradiction")]
        self.assertTrue(flagged)
        class Wider(Mock):  # the measured 5 buyers are a sample; the market is 3,000 clinics
            def _sim_open(self, ctx, rng):
                return {**super()._sim_open(ctx, rng), "buyer_accounts": 3000, "measured_is_whole_market": False}
        _, _, fine, _ = self.run_sim(Wider)
        self.assertFalse([q for q in fine["sim"]["agent"]["quarters"] if q.get("contradiction")])
        class SearchContrary(Mock):  # three sellers and $2,500 of marketing drawing fewer leads than one and $1,000
            def _sim_rates(self, ctx, rng):
                out = super()._sim_rates(ctx, rng)
                out["C2"]["rates"]["lead_rate"] = {"range": [1, 2, 3], "cite": "bench:payback"}
                return out
        _, _, heavy, _ = self.run_sim(SearchContrary)
        flags = [q["contradiction"] for q in heavy["sim"]["search"]["C2"]["quarters"] if q.get("contradiction")]
        self.assertEqual(len(flags), 8)
        self.assertIn("search plan 1", flags[0])
        needs = {n["rate"]: n for n in fine["sim"]["agent"]["needs"]}
        # sold through one or two sellers, more leads alone can't reach $50k a month (the sellers are full); a higher
        # win rate can
        self.assertNotIn("lead_rate", needs)
        self.assertGreater(needs["win_rate"]["times"], 1)


class WeekTests(unittest.TestCase):
    """Running the startup for real, a week at a time: management sets intent, reality decides the outcomes, every
    role learns, and the founder says yes or no to anything outward."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.seen = {}

    def start(self, mock_class=Mock):
        seen = self.seen

        class Watching(mock_class):
            def complete(self, system, prompt, budget, context=None):
                seen.setdefault((context or {}).get("call"), []).append(prompt)
                return super().complete(system, prompt, budget, context)
        engine = Engine(DB(f"{self.tmp.name}/w.db"), Bus(), self.tmp.name, providers={"mock": lambda m: Watching()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                   cycles=1, target="validate")
        wait_for(engine, lab_id, {"review", "failed"})
        return engine, lab_id

    def week(self, engine, lab_id, answers=None):
        """Runs a week, answering each question by its kind from `answers` (the first option otherwise)."""
        asked = []
        engine.run_week(lab_id, 2.0)
        deadline = time.time() + 60
        while time.time() < deadline:
            for ap in engine.db.all("SELECT * FROM approvals WHERE lab_id = ? AND status = 'pending'", lab_id):
                asked.append(ap)
                engine.answer(ap["id"], (answers or {}).get(ap["kind"], ap["options"][0]))
            lab = engine.lab(lab_id)["lab"]
            if lab["status"] in ("review", "stopped", "failed"):
                return lab, asked
            time.sleep(0.05)
        raise AssertionError("the week did not finish")

    def test_a_week_turns_the_meeting_into_real_work_and_outward_steps_wait_for_the_founder(self):
        engine, lab_id = self.start()
        lab, asked = self.week(engine, lab_id)
        ops = lab["ops"]
        self.assertEqual(len(ops["weeks"]), 1)
        w = ops["weeks"][0]
        self.assertEqual(set(w["meeting"]["memos"]), {"frontier_head", "product", "gtm"})
        self.assertEqual(set(w["meeting"]["attacks"]), {"frontier_head", "product", "gtm"})
        self.assertEqual([o["id"] for o in ops["offers"]], ["O1"])
        self.assertEqual(ops["offers"][0]["price"], 99)
        self.assertEqual([(p["id"], p["status"]) for p in ops["pursuits"]], [("P1", "approved"), ("P2", "approved")])
        self.assertIn("You can say no", ops["pursuits"][0]["body"])
        self.assertEqual([a["kind"] for a in asked], ["ops_outreach"])  # the messages waited for the founder's yes
        self.assertIn("North Clinic (week 1)", asked[0]["question"])
        self.assertEqual({x["by"] for x in ops["playbook"]}, {"Head of Frontier Research", "Head of Product",
                                                              "Head of Go-To-Market", "Red Team Lead", "CEO"})
        self.assertEqual(ops["feedback"][-1]["answer"], "Approve, I'll send them")
        self.assertIn("Week 1 of running it for real", [e["body"].get("title") for e in engine.timeline(lab_id, last=100)])
        self.assertNotIn("ops_record", self.seen)  # nothing to reveal before the first week

    def test_week_two_reads_what_customers_said_and_builds_toward_it(self):
        engine, lab_id = self.start()
        self.week(engine, lab_id)
        engine.pursuit_update(lab_id, "P1", sent=True)
        engine.pursuit_update(lab_id, "P1", reply="We lose two days a month reconciling payer statements.")
        lab, _ = self.week(engine, lab_id)
        ops = lab["ops"]
        self.assertIn("We lose two days a month", self.seen["ops_record"][0])  # The Record reads the real reply
        self.assertIn("We lose two days a month", self.seen["ops_memo"][-1])  # and so does every department
        self.assertIn("Approve, I'll send them", self.seen["ops_memo"][-1])  # and the founder's answers (RLHF)
        self.assertEqual(ops["pursuits"][0]["status"], "replied")
        self.assertIn("monthly reconciliation", ops["pursuits"][0]["learned"])
        self.assertEqual([o["id"] for o in ops["offers"]], ["O1"])  # the same product to the same group is one offer
        self.assertIn("The Record", {x["by"] for x in ops["playbook"]})
        self.assertEqual(lab["build"]["status"], "done")  # the engineers built toward the blocker
        self.assertTrue(lab["build"]["tests"]["passed"], lab["build"]["tests"]["output"])
        self.assertTrue(any(d.startswith("engineers worked toward 1 targets") for d in ops["weeks"][1]["done"]))
        self.assertEqual(ops["plan"]["build_focus"], [{"target": "the blocker buyers named", "share": 1}])

    def test_the_engineers_weekly_work_waits_for_the_founders_yes_with_a_real_model(self):
        engine, lab_id = self.start()
        self.week(engine, lab_id)
        engine.db.update("labs", lab_id, provider="claude-code")  # the offline model answers; the lab says real
        lab, asked = self.week(engine, lab_id, {"run_code": "Not now"})
        self.assertIn("run_code", [a["kind"] for a in asked])
        self.assertIn("no build: the founder said not now", lab["ops"]["weeks"][1]["done"])
        self.assertNotEqual((lab.get("build") or {}).get("session"), True)

    def test_raising_hiring_and_stopping_are_the_founders_call(self):
        class Bold(Mock):
            def _ops_plan(self, ctx, rng):
                return {**super()._ops_plan(ctx, rng), "decisions": [
                    {"name": "start_raise", "args": {"amount": 500000, "case": "two clinics asked for it"}},
                    {"name": "hire", "args": {"role": "Head of Sales", "why": "the founders can't sell to 40 clinics"}},
                    {"name": "shut_down", "args": {"why": "dry run"}}]}
        engine, lab_id = self.start(Bold)
        lab, asked = self.week(engine, lab_id, {"ops_start_raise": "Not now", "ops_shut_down": "Stop it"})
        self.assertEqual([a["kind"] for a in asked], ["ops_start_raise", "ops_hire", "ops_shut_down"])
        self.assertIn("$500,000", asked[0]["question"])
        answers = [f["answer"] for f in lab["ops"]["feedback"]]
        self.assertEqual(answers, ["Not now", "Yes, I'll start the search", "Stop it"])
        self.assertTrue(lab["ops"]["stopped"])
        with self.assertRaisesRegex(ValueError, "stopped this startup"):
            engine.run_week(lab_id, 2.0)

    def test_declined_messages_stay_declined_and_are_kept_as_feedback(self):
        engine, lab_id = self.start()
        lab, _ = self.week(engine, lab_id, {"ops_outreach": "Not these"})
        engine.pursuit_update(lab_id, "P1", sent=True)  # a declined message can't be marked sent
        ops = engine.lab(lab_id)["lab"]["ops"]
        self.assertEqual([p["status"] for p in ops["pursuits"]], ["declined", "declined"])
        self.assertEqual(ops["feedback"][-1]["answer"], "Not these")
        with self.assertRaises(KeyError):
            engine.pursuit_update(lab_id, "P99", reply="x")

    def test_the_week_stays_within_the_teams_bandwidth_and_hostile_answers_are_bounded(self):
        class Greedy(Mock):
            def _ops_plan(self, ctx, rng):
                pursuits = [{"name": "pursue_customer", "args": {"kind": "interview", "who": f"Buyer {i}"}} for i in range(15)]
                offers = [{"name": "set_offer", "args": {"product": f"P{i}", "price": -5}} for i in range(12)]
                return {"plan": {"focus": {"build": 3, "sell": 1, "raise": "x"}, "build_focus": ["junk", {"target": ""}],
                                 "budget": {"marketing": 1e12}},
                        "decisions": pursuits + offers + [{"name": "delete_everything"}, "junk", {"name": "hire", "args": 7}]}
        engine, lab_id = self.start(Greedy)
        lab, asked = self.week(engine, lab_id)
        ops = lab["ops"]
        self.assertEqual(len(ops["pursuits"]), engine_mod.OPS_PURSUITS)
        self.assertEqual(len(ops["offers"]), 5)  # (8 + 4 x 3 executives) a month over 4.33 weeks
        self.assertIn("set_offer", ops["weeks"][0]["over_limit"])  # what was past the limit is kept, not dropped
        self.assertEqual(ops["offers"][0]["price"], 0)
        self.assertEqual(ops["plan"]["focus"], {"build": 0.5, "sell": 0.5, "raise": 0.0, "recruit": 0.0})
        self.assertEqual(ops["plan"]["build_focus"], [])
        self.assertEqual(ops["plan"]["budget"]["marketing"], 1_000_000)
        self.assertEqual([a["kind"] for a in asked], ["ops_outreach"])  # nothing unknown ran

    def test_the_founders_updates_wait_for_the_week_to_finish(self):
        engine, lab_id = self.start()
        engine.db.update("labs", lab_id, status="running")
        with self.assertRaisesRegex(ValueError, "wait until"):
            engine.pursuit_update(lab_id, "P1", reply="x")


def sim_state():
    from autolab import sim
    return sim.new_company({"cash": 500_000}, "i")


class OpsViewTests(unittest.TestCase):
    def test_decisions_past_the_limit_reach_next_weeks_meeting(self):
        view = {"week": 2, "strategy": {}, "offers": [], "product": "-", "pursuits": [], "numbers": {}, "ideas": {},
                "last_decisions": [{"name": "set_offer"}], "last_over_limit": ["hire", "start_raise"]}
        self.assertIn("Not taken last week, past the team's bandwidth: hire, start_raise", org.ops_view_lines(view))
        self.assertNotIn("Not taken", org.ops_view_lines({**view, "last_over_limit": []}))


def sim_bounds(name, value):
    from autolab import sim
    lo, hi = sim.RATE_BOUNDS[name]
    return lo <= value <= hi
