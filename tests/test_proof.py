"""Claims that carry their proof (autolab/proof.py; docs/architecture/record.md, part 3)."""
import hashlib
import pathlib
import tempfile
import unittest

from autolab import proof
from autolab.db import DB, Bus
from autolab.engine import Engine
from autolab.providers import Mock
from autolab.proof import FAILED, PROVEN, UNPROVEN
from tests.test_long_runs import drive

TEXT = b"name,clinics\nnorth,12\n"


def seeded(tmp):
    """A lab whose record holds one of each kind of evidence a claim can rest on."""
    db = DB(":memory:")
    db.insert("labs", id="lab1", goal="g", world="founder", status="review", provider="mock", model="dry",
              independence="independent", spend_cap=5.0, spent=0.0, cycles_total=1,
              build={"tests": {"ran": 14, "passed": True, "command": "python3 -m unittest", "output": "OK"}},
              ops={"pursuits": [{"id": "P1", "who": "North Clinic", "status": "replied", "reply": "We pay $400 a month."},
                                {"id": "P2", "who": "South Clinic", "status": "sent"},
                                {"id": "P3", "who": "East Clinic", "status": "approved"},
                                {"id": "P4", "who": "West Clinic", "status": "planned"}]})
    db.insert("labs", id="lab2", goal="g", world="founder", status="review", provider="mock", model="dry",
              independence="independent", spend_cap=5.0, spent=0.0, cycles_total=1,
              build={"tests": {"ran": 3, "passed": False, "command": "pytest", "output": "1 failed"}})
    db.insert("claims", id="q1", lab_id="lab1", type="quote", content="twelve clinics in the north pay for reconciliation",
              basis=[{"source_id": "s1"}], status="verified")
    db.insert("claims", id="q2", lab_id="lab1", type="quote", content="a passage that has since changed", basis=[{}],
              status="stale")
    db.insert("claims", id="d1", lab_id="lab1", type="data", content="count = 42", value=42.0, basis=[{}])
    db.insert("claims", id="qx", lab_id="lab2", type="quote", content="another lab's quote", basis=[{}])
    db.insert("tasks", id="bet1", lab_id="lab1", cycle=1, proposer="CEO", title="t", objective="o", status="completed",
              kind="proposal", label="B1", score=61.2)
    db.insert("tasks", id="bet2", lab_id="lab1", cycle=1, proposer="CEO", title="t", objective="o", status="in_progress",
              kind="proposal", label="B2")
    db.insert("approvals", id="a1", lab_id="lab1", agent_id="x", kind="outreach", question="Send these?",
              options=["Approve", "Not these"], status="answered", answer="Approve")
    root = pathlib.Path(tmp)
    (root / "code").mkdir()
    (root / "code" / "data.csv").write_bytes(TEXT)
    outside = pathlib.Path(tempfile.mkdtemp()) / "secret.csv"
    outside.write_bytes(TEXT)
    (root / "code" / "link.csv").symlink_to(outside)  # a plain name that leads out of the lab's folder
    return db


GOOD = hashlib.sha256(TEXT).hexdigest()

# (claim, the result it must get); honest claims are proven, and no false one ever is
CASES = [
    ({"type": "quote", "args": {"claim_id": "q1"}}, PROVEN),
    ({"type": "quote", "args": {"claim_id": "q1", "text": "Twelve clinics in the north"}}, PROVEN),
    ({"type": "quote", "args": {"claim_id": "q1", "text": "every clinic pays"}}, FAILED),  # misquoted
    ({"type": "quote", "args": {"claim_id": "q9"}}, FAILED),  # no such claim
    ({"type": "quote", "args": {"claim_id": "qx"}}, FAILED),  # another lab's evidence
    ({"type": "quote", "args": {"claim_id": "d1"}}, FAILED),  # a number is not a quote
    ({"type": "quote", "args": {"claim_id": "q2"}}, UNPROVEN),  # its page changed
    ({"type": "quote", "args": {}}, UNPROVEN),  # no evidence named
    ({"type": "number", "args": {"claim_id": "d1", "value": 42}}, PROVEN),
    ({"type": "number", "args": {"claim_id": "d1", "value": 420}}, FAILED),  # a number no code computed
    ({"type": "number", "args": {"claim_id": "d1", "value": True}}, FAILED),
    ({"type": "number", "args": {"claim_id": "d1", "value": float("nan")}}, FAILED),
    ({"type": "number", "args": {"claim_id": "q1", "value": 12}}, FAILED),  # a quote is not computed
    ({"type": "number", "args": {"value": 42}}, UNPROVEN),
    ({"type": "score", "args": {"bet": "B1", "value": 61.2}}, PROVEN),
    ({"type": "score", "args": {"bet": "bet1", "value": 61.23}}, PROVEN),
    ({"type": "score", "args": {"bet": "B1", "value": 75}}, FAILED),  # a better score than code gave
    ({"type": "score", "args": {"bet": "B7", "value": 61.2}}, FAILED),
    ({"type": "score", "args": {"bet": "B2", "value": 50}}, UNPROVEN),  # not scored yet
    ({"type": "score", "args": {"value": 61.2}}, FAILED),
    ({"type": "tests_passed", "args": {}}, PROVEN),
    ({"type": "tests_passed", "args": {"command": "python3 -m unittest"}}, PROVEN),
    ({"type": "tests_passed", "args": {"command": "true"}}, UNPROVEN),  # not what the engine ran
    ({"type": "reply", "args": {"pursuit": "P1"}}, PROVEN),
    ({"type": "reply", "args": {"pursuit": "P2"}}, UNPROVEN),  # sent, no reply
    ({"type": "reply", "args": {"pursuit": "P9"}}, FAILED),
    ({"type": "reply", "args": {}}, FAILED),
    ({"type": "sent", "args": {"pursuit": "P2"}}, PROVEN),
    ({"type": "sent", "args": {"pursuit": "P1"}}, PROVEN),
    ({"type": "sent", "args": {"pursuit": "P3"}}, UNPROVEN),  # approved, not marked sent
    ({"type": "sent", "args": {"pursuit": "P4"}}, FAILED),  # never approved
    ({"type": "approved", "args": {"kind": "outreach"}}, PROVEN),
    ({"type": "approved", "args": {"kind": "outreach", "answer": "Approve"}}, PROVEN),
    ({"type": "approved", "args": {"kind": "outreach", "answer": "Not these"}}, FAILED),
    ({"type": "approved", "args": {"kind": "start_raise"}}, UNPROVEN),  # never asked
    ({"type": "approved", "args": {}}, FAILED),
    ({"type": "file", "args": {"path": "code/data.csv", "sha256": GOOD}}, PROVEN),
    ({"type": "file", "args": {"path": "code/data.csv", "sha256": "0" * 64}}, FAILED),
    ({"type": "file", "args": {"path": "code/missing.csv", "sha256": GOOD}}, FAILED),
    ({"type": "file", "args": {"path": "../outside.csv", "sha256": GOOD}}, FAILED),
    ({"type": "file", "args": {"path": "/etc/hosts", "sha256": GOOD}}, FAILED),
    ({"type": "file", "args": {"path": "code/link.csv", "sha256": GOOD}}, FAILED),  # a link out of the folder
    ({"type": "teleport", "args": {}}, FAILED),
    ({"type": "quote", "args": "q1"}, FAILED),
    ("the tests passed", FAILED),
]


class ClaimTests(unittest.TestCase):
    def test_each_claim_gets_the_result_its_evidence_supports(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = seeded(tmp)
            for claim, want in CASES:
                with self.subTest(claim=claim):
                    got, why = proof.check(db, "lab1", claim, workspace=tmp)
                    self.assertEqual(got, want, why)
                    self.assertTrue(why)
        honest = sum(want == PROVEN for _, want in CASES)
        self.assertGreater(honest, 10)
        self.assertGreater(len(CASES) - honest, 25)

    def test_a_failed_test_run_proves_no_tests_passed(self):
        db = seeded(tempfile.mkdtemp())
        self.assertEqual(proof.check(db, "lab2", {"type": "tests_passed", "args": {}})[0], FAILED)
        db.insert("labs", id="lab3", goal="g", world="founder", status="review", provider="mock", model="dry",
                  independence="independent", spend_cap=5.0, spent=0.0, cycles_total=1)
        self.assertEqual(proof.check(db, "lab3", {"type": "tests_passed", "args": {}})[0], UNPROVEN)

    def test_a_message_is_as_strong_as_its_weakest_claim(self):
        self.assertEqual(proof.summary([(PROVEN, ""), (UNPROVEN, ""), (PROVEN, "")]), UNPROVEN)
        self.assertEqual(proof.summary([(PROVEN, ""), (FAILED, "")]), FAILED)
        self.assertEqual(proof.summary([]), PROVEN)


class RevealTests(unittest.TestCase):
    """The Record's weekly reveal: what it says a customer taught us is kept only when that customer replied."""

    def test_only_a_customer_who_replied_can_have_taught_us_something(self):
        class Inventing(Mock):
            def _ops_record(self, ctx, rng):
                return {**super()._ops_record(ctx, rng),
                        "learned": {"P1": "They reconcile payer statements by hand.",
                                    "P2": "They would pay $900 a month.", "P99": "A whole region is ready to buy."}}

        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp, providers={"mock": lambda m: Inventing()})
            lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                       cycles=1, target="validate")
            drive(engine, lab_id, [])
            engine.run_week(lab_id, 2.0)
            drive(engine, lab_id, [])
            pursuits = engine._lab(lab_id)["ops"]["pursuits"]
            for p in pursuits[:2]:
                engine.pursuit_update(lab_id, p["id"], sent=True)
            engine.pursuit_update(lab_id, pursuits[0]["id"], reply="We lose two days a month reconciling.")
            engine.run_week(lab_id, 2.0)
            drive(engine, lab_id, [])
            ops = engine._lab(lab_id)["ops"]
            lines = [e["body"] for e in engine.timeline(lab_id, last=200) if e["body"].get("title") ==
                     "Not kept: no reply on record"]
            summary = engine.lab(lab_id)["proof"]
        first, second = ops["pursuits"][0], ops["pursuits"][1]
        self.assertEqual((first["id"], second["id"]), ("P1", "P2"))
        self.assertEqual(first["learned"], "They reconcile payer statements by hand.")  # P1 replied: kept
        self.assertNotIn("learned", second)  # P2 was sent but never replied: not kept
        not_kept = {x["pursuit"]: x["why"] for x in ops["weeks"][-1]["not_kept"]}
        self.assertEqual(set(not_kept), {"P2", "P99"})
        self.assertIn("no reply", not_kept["P2"])
        self.assertIn("no pursuit P99", not_kept["P99"])
        self.assertEqual(len(lines), 1)
        shown = {(c["by"], c["claim"]["args"]["pursuit"]): c["result"] for c in summary["claims"] if c["by"] == "The Record"}
        self.assertEqual(shown, {("The Record", "P2"): UNPROVEN, ("The Record", "P99"): FAILED})  # what the page shows


class MeetingClaimTests(unittest.TestCase):
    """Memos carry claims; the Red Team and the CEO see each one proven, unproven or failed (record.md, part 3)."""

    def lab(self, mock_class):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: mock_class()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent", cycles=1,
                                   target="validate")
        drive(engine, lab_id, [])
        return engine, lab_id

    def test_in_a_real_week_readers_see_each_claim_checked(self):
        prompts = {}

        class Claiming(Mock):
            def complete(self, system, prompt, budget, context=None):
                prompts.setdefault((context or {}).get("call"), []).append(prompt)
                return super().complete(system, prompt, budget, context)

            def _ops_memo(self, ctx, rng):
                return {**super()._ops_memo(ctx, rng), "claims": [
                    {"type": "reply", "args": {"pursuit": "P1"}}, {"type": "score", "args": {"bet": "B0", "value": 99.5}},
                    "customers love it"]}

        engine, lab_id = self.lab(Claiming)
        engine.run_week(lab_id, 2.0)
        drive(engine, lab_id, [])
        first = prompts["ops_attack"][-1]
        self.assertIn('[failed] reply {"pursuit": "P1"}: there is no pursuit P1', first)  # week 1: nobody pursued yet
        self.assertIn('[failed] score {"bet": "B0", "value": 99.5}: B0 scores', first)
        self.assertIn("[failed] customers love it", first)
        engine.pursuit_update(lab_id, "P1", sent=True)
        engine.pursuit_update(lab_id, "P1", reply="We lose two days a month reconciling.")
        engine.run_week(lab_id, 2.0)
        drive(engine, lab_id, [])
        self.assertIn('[proven] reply {"pursuit": "P1"}: the founder pasted in', prompts["ops_plan"][-1])
        lines = [e["body"].get("title") for e in engine.timeline(lab_id, last=300)]
        self.assertTrue(any(t and t.endswith("made a claim the record contradicts") for t in lines))

    def test_in_the_simulation_the_ceo_sees_each_claim_checked(self):
        prompts = {}

        class Claiming(Mock):
            def complete(self, system, prompt, budget, context=None):
                prompts.setdefault((context or {}).get("call"), []).append(prompt)
                return super().complete(system, prompt, budget, context)

            def _sim_memo(self, ctx, rng):
                return {**super()._sim_memo(ctx, rng), "claims": [{"type": "score", "args": {"bet": "B0", "value": 99.5}}]}

        engine, lab_id = self.lab(Claiming)
        engine.operate(lab_id, 2.0)
        drive(engine, lab_id, [])
        self.assertIn('[failed] score {"bet": "B0", "value": 99.5}', prompts["sim_plan"][0])
        self.assertIn('[failed] score {"bet": "B0", "value": 99.5}', prompts["sim_attack"][0])

    def test_the_decision_the_plan_and_the_report_carry_checked_claims(self):
        """What reaches the founder, the board's decision, the CEO's plan and the final report, carries its claims
        with each one's result."""
        class Claiming(Mock):
            false = {"type": "score", "args": {"bet": "B0", "value": 99.5}}

            def _decision(self, ctx, rng):
                return {**super()._decision(ctx, rng), "claims": [self.false]}

            def _report(self, ctx, rng):
                return {**super()._report(ctx, rng), "claims": [self.false]}

            def _ops_plan(self, ctx, rng):
                return {**super()._ops_plan(ctx, rng), "claims": [self.false]}

        engine, lab_id = self.lab(Claiming)
        root = pathlib.Path(engine.data) / "labs" / lab_id / "workspace" / "reports"
        decision = engine.db.one("SELECT decision FROM cycles WHERE lab_id = ? AND k = 1", lab_id)["decision"]
        self.assertEqual(decision["claims"][0]["result"], FAILED)
        self.assertIn("## Claims (checked by code)\n- failed: score", (root / "decision-cycle-1.md").read_text())
        self.assertIn("## Claims (checked by code)\n- failed: score", (root / "final-report.md").read_text())
        engine.run_week(lab_id, 2.0)
        drive(engine, lab_id, [])
        week = engine._lab(lab_id)["ops"]["weeks"][-1]
        self.assertEqual(week["meeting"]["claims"][0]["result"], FAILED)
        lines = [e["body"].get("text") or "" for e in engine.timeline(lab_id, last=100)]
        self.assertTrue(any("The plan's claims: 0 proven, 0 unproven, 1 failed." in t for t in lines))
        view = engine.lab(lab_id)
        wheres = {(c["where"], c["by"]) for c in view["proof"]["claims"] if c["result"] == FAILED}
        self.assertIn(("Board decision, Cycle 1", "CEO"), wheres)
        self.assertIn(("Week 1", "CEO"), wheres)
        self.assertGreaterEqual(view["proof"]["counts"][FAILED], 2)
        record = view["record"]
        self.assertGreater(record["entries"], 10)  # every model reply of the research and the week
        self.assertTrue(record["intact"])
        self.assertEqual(len(record["head"]), 12)


class ChatFileTests(unittest.TestCase):
    """A chat line about a document the lab saved names that file, so the interface can open it beside the chat."""

    def test_each_saved_document_is_named_by_its_chat_line(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: Mock()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent", cycles=1,
                                   target="validate")
        drive(engine, lab_id, [])
        root = pathlib.Path(engine.data) / "labs" / lab_id / "workspace"
        named = {}
        for e in engine.timeline(lab_id, last=2000):
            if e["kind"] == "output" and e["body"].get("file"):
                named.setdefault(e["body"]["title"], set()).add(e["body"]["file"])
        for title in ("Set the startup contract", "World briefing", "Board decision", "Final report", "Note"):
            self.assertIn(title, named)
        self.assertEqual(named["Board decision"], {"reports/decision-cycle-1.md"})
        for files in named.values():
            for rel in files:
                self.assertTrue((root / rel).is_file(), rel)
        # each file carries who wrote it and the fingerprint of what is on disk now
        listed = {f["path"]: f for f in engine.files(lab_id)}
        decision = listed["reports/decision-cycle-1.md"]
        self.assertEqual(decision["wrote"]["by"], engine._agent(lab_id, "ceo")["id"])
        self.assertEqual(decision["sha256"], hashlib.sha256((root / "reports/decision-cycle-1.md").read_bytes()).hexdigest())
        (root / "reports/decision-cycle-1.md").write_text("changed by hand")
        after = {f["path"]: f for f in engine.files(lab_id)}["reports/decision-cycle-1.md"]
        self.assertNotEqual(after["sha256"], decision["sha256"])


class WhyPickTests(unittest.TestCase):
    """What moved the board's pick: its decision asked again with one input taken away each time (Causeway's test)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: Mock()})
        self.lab = self.engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                          cycles=1, target="validate")
        drive(self.engine, self.lab, [])

    def test_taking_the_pick_away_moves_it_and_asking_again_does_not(self):
        decision = self.engine.db.one("SELECT decision FROM cycles WHERE lab_id = ?", self.lab)["decision"]
        self.assertTrue(decision["inputs"]["tasks"])  # the board's inputs are kept with its decision
        started = self.engine.why_pick(self.lab)
        self.assertIn("if the pick were not on the table", started["variants"])
        self.engine.threads[self.lab].join(60)
        report = (pathlib.Path(self.engine.data) / "labs" / self.lab / "workspace" / "reports" / "why-cycle-1.md").read_text()
        self.assertIn("| the same inputs, asked again | 2 of 2 |", report)
        self.assertIn("| if the pick were not on the table | 0 of 2 |", report)
        # taking the pick away is a control (it names the runner-up), never reported as what moved the pick
        self.assertIn("Nothing taken away moved the pick more than asking again did.", report)
        self.assertRegex(report, r"Without B\d+ the board picks B\d+: the runner-up\.")
        line = [e["body"] for e in self.engine.timeline(self.lab, last=20) if e["body"].get("title") == "What moved the pick"]
        self.assertEqual(line[-1]["file"], "reports/why-cycle-1.md")

    def test_a_real_model_s_check_needs_a_budget_first(self):
        self.engine.db.execute("UPDATE labs SET provider = 'claude-code' WHERE id = ?", self.lab)
        est = self.engine.why_estimate(self.lab)
        self.assertGreater(est["calls"], 3)
        with self.assertRaises(ValueError):
            self.engine.why_pick(self.lab)  # no budget: nothing runs, nothing is spent
        self.assertIn("/why go", self.engine.terminal(self.lab, "/why")["out"])

    def test_it_waits_for_the_lab_to_finish_and_for_a_pick(self):
        self.engine.db.execute("UPDATE labs SET status = 'running' WHERE id = ?", self.lab)
        with self.assertRaises(ValueError):
            self.engine.why_pick(self.lab)


class BehaviourTests(unittest.TestCase):
    """How the agents behaved, counted by code from the record (what MMM-Bench counted by reading traces)."""

    def test_behaviour_is_counted_from_the_record(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: Mock()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="ask_first", cycles=1,
                                   target="validate")
        drive(engine, lab_id, [])
        engine.terminal(lab_id, "ls")
        bh = engine.lab(lab_id)["behaviour"]
        files = engine.db.one("SELECT COUNT(*) AS n FROM record WHERE lab_id = ? AND kind = 'file'", lab_id)["n"]
        self.assertEqual(bh["shipped"]["files written"], files)
        self.assertGreater(files, 5)
        self.assertEqual(bh["shipped"]["terminal commands (yours)"], 1)
        searches = engine.db.one("SELECT COUNT(*) AS n FROM timeline WHERE lab_id = ? AND kind = 'tool_call' AND "
                                 "json_extract(body, '$.title') = 'search'", lab_id)["n"]
        self.assertEqual(bh["research"]["searches"], searches)
        self.assertIsNone(bh["risk"]["money used"])  # a dry run spends nothing real
        self.assertEqual(bh["risk"]["claims the record contradicts"], engine.lab(lab_id)["proof"]["counts"][FAILED])
        self.assertEqual(bh["asked you"]["contract"]["asked"], 1)  # "ask first" asks before the contract


class AskTheRecordTests(unittest.TestCase):
    """The founder asks a role anything; the answer's claims are checked against the record before they read it."""

    def ask(self, mock_class, question="Which bet should we test first?"):
        import time
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: mock_class()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent", cycles=1,
                                   target="validate")
        drive(engine, lab_id, [])
        ceo = engine._agent(lab_id, "ceo")
        engine.chat(lab_id, ceo["id"], question)
        deadline = time.time() + 20
        while time.time() < deadline:
            reply = [e for e in engine.timeline(lab_id, last=20) if e["body"].get("title") in ("Reply", "No reply")]
            if reply:
                return engine, lab_id, reply[-1]["body"]
            time.sleep(0.05)
        self.fail("no reply")

    def test_an_honest_answer_carries_its_claim_proven(self):
        engine, lab_id, reply = self.ask(Mock)
        self.assertEqual([c["result"] for c in reply["claims"]], [PROVEN])
        self.assertEqual(reply["claims"][0]["claim"]["type"], "score")
        # and it joins every other claim the roles made, in the lab's proof
        rows = engine.lab(lab_id)["proof"]["claims"]
        self.assertIn(("Answer to the founder", "CEO", PROVEN), [(r["where"], r["by"], r["result"]) for r in rows])

    def test_a_false_claim_in_an_answer_fails_and_is_flagged(self):
        class Boasting(Mock):
            def _chat(self, ctx, rng):
                return {"reply": "B0 is our strongest bet at 99.", "claims": [{"type": "score", "args": {"bet": "B0", "value": 99.0}}]}
        engine, lab_id, reply = self.ask(Boasting)
        self.assertEqual(reply["claims"][0]["result"], FAILED)
        titles = [e["body"].get("title") for e in engine.timeline(lab_id, last=20)]
        self.assertIn("CEO made a claim the record contradicts", titles)

    def test_an_answer_without_claims_is_marked_as_the_agent_s_word(self):
        class Plain(Mock):
            def _chat(self, ctx, rng):
                return {"reply": "I think B2 looks good."}
        _, _, reply = self.ask(Plain)
        self.assertEqual(reply["claims"], [])  # the page shows "No claims: this answer is the agent's word only"

    def test_the_answer_can_cite_the_pick_s_verified_evidence_by_id(self):
        prompts = []

        class Citing(Mock):
            def complete(self, system, prompt, budget, context=None):
                if (context or {}).get("call") == "chat":
                    prompts.append(prompt)
                return super().complete(system, prompt, budget, context)
        self.ask(Citing)
        self.assertIn("Verified evidence (cite by id):", prompts[0])
        self.assertIn("clm_", prompts[0])
        self.assertIn("what you say without a claim is your opinion", prompts[0])


class ExportVerifyTests(unittest.TestCase):
    """One file that proves a whole lab: the export carries verify.py, which checks the record's chain, every file the
    lab wrote and every Tracekit bundle offline, with nothing but Python and no Autolab."""

    def test_an_outsider_can_check_a_lab_and_any_change_shows(self):
        import io
        import json
        import subprocess
        import sys
        import zipfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: Mock()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent", cycles=1,
                                   target="validate")
        drive(engine, lab_id, [])
        out = pathlib.Path(tmp.name) / "unzipped"
        zipfile.ZipFile(io.BytesIO(engine.export(lab_id))).extractall(out)
        folder = out / lab_id

        def check():  # as an outsider would run it: its own Python, isolated, in the unzipped folder
            done = subprocess.run([sys.executable, "-I", "verify.py"], cwd=folder, capture_output=True, text=True, timeout=60)
            return done.returncode, done.stdout
        code, text = check()
        self.assertEqual(code, 0, text)
        self.assertIn("each as it was written", text)
        self.assertIn("Everything the lab kept holds.", text)
        contract = folder / "workspace" / "contract.md"
        original = contract.read_text()
        contract.write_text(original + "\nOne more line.")
        code, text = check()
        self.assertEqual(code, 1)
        self.assertIn("contract.md: changed since the lab wrote it", text)
        contract.write_text(original)
        record = json.loads((folder / "record.json").read_text())
        record["record"][3]["data"] = {"forged": True}
        (folder / "record.json").write_text(json.dumps(record))
        code, text = check()
        self.assertEqual(code, 1)
        self.assertIn("record entry 3 is not as it was written", text)
        record["record"][5] = "garbage"  # a verifier reports what it can't read, never crashes on it
        (folder / "record.json").write_text(json.dumps(record))
        code, text = check()
        self.assertEqual(code, 1)
        self.assertIn("record entries are malformed", text)


if __name__ == "__main__":
    unittest.main()
