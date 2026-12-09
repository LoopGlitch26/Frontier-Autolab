"""Long runs survive the failures that only show over hours (docs/architecture/long-runs.md)."""
import datetime
import hashlib
import io
import json
import pathlib
import random
import shutil
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest import mock

from autolab import engine as engine_mod
from autolab import providers, sim
from autolab.db import DB, Bus
from autolab.engine import Engine, Stopped
from autolab.providers import ClaudeCode, Mock, ProviderError, UsageLimit

NO_WAIT = (0, 0, 0)


class Scripted:
    """A provider that plays a list of outcomes: an exception to raise, or (text, cost) to return."""

    def __init__(self, outcomes):
        self.outcomes, self.calls = list(outcomes), 0

    def _next(self):
        self.calls += 1
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out

    def complete(self, system, prompt, budget, context=None):
        return self._next()

    def work(self, system, task, cwd, budget, context=None):
        return self._next()


def lab_with(provider, tmp, cap=5.0):
    engine = Engine(DB(":memory:"), Bus(), tmp, providers={"claude-code": lambda m: provider})
    engine.db.insert("labs", id="lab1", goal="g", world="founder", status="running", provider="claude-code",
                     model="claude-code:claude-sonnet-5-5", independence="independent", spend_cap=cap, spent=0.0,
                     cycles_total=1)
    engine.db.insert("agents", id="lab1-ceo", lab_id="lab1", role="ceo", name="CEO", title="CEO", department="exec",
                     job="j", state="idle")
    return engine, engine.db.one("SELECT * FROM agents WHERE id = 'lab1-ceo'")


def titles(engine):
    return [e["body"].get("title") for e in engine.timeline("lab1", last=100)]


BUSY = ProviderError("HTTP 529: overloaded", again=True)


@mock.patch.object(engine_mod, "RETRY_DELAYS", NO_WAIT)
class BusyServiceTests(unittest.TestCase):
    """A1: a failure another try could fix is tried again; one that would repeat stops at once."""

    def ask(self, outcomes):
        provider = Scripted(outcomes)
        with tempfile.TemporaryDirectory() as tmp:
            engine, agent = lab_with(provider, tmp)
            try:
                return engine._ask("lab1", agent, "probe", "s", "p", {}), provider, engine
            except Exception as e:  # the caller checks what was raised
                return e, provider, engine

    def test_a_busy_service_is_tried_again(self):
        out, provider, engine = self.ask([BUSY, BUSY, ("{}", 0.02)])
        self.assertEqual((out, provider.calls, sim.cents(engine._lab("lab1")["spent"])), ({}, 3, 2))
        self.assertEqual(titles(engine).count("CEO's call failed; trying again"), 2)
        self.assertEqual(engine.db.one("SELECT state FROM agents WHERE id = 'lab1-ceo'")["state"], "idle")

    def test_a_failure_that_would_repeat_stops_at_once(self):
        out, provider, _ = self.ask([ProviderError("HTTP 400: bad request"), ("{}", 0.0)])
        self.assertEqual((type(out), provider.calls), (ProviderError, 1))

    def test_tries_are_bounded(self):
        out, provider, engine = self.ask([BUSY] * 10)
        self.assertEqual((type(out), provider.calls), (ProviderError, len(NO_WAIT) + 1))
        self.assertEqual(engine.db.one("SELECT state FROM agents WHERE id = 'lab1-ceo'")["state"], "error")

    def test_a_call_that_hung_gets_one_new_try(self):
        """12-07: a call hung 600 s and its question went unanswered."""
        hung = ProviderError("claude timed out after 600s", again=True, timed_out=True)
        out, provider, _ = self.ask([hung, ("{}", 0.02)])
        self.assertEqual((out, provider.calls), ({}, 2))
        out, provider, _ = self.ask([hung] * 5)
        self.assertEqual((type(out), provider.calls), (ProviderError, 2))

    def test_busy_tries_do_not_use_up_the_retry_for_an_unusable_reply(self):
        out, provider, _ = self.ask([BUSY, ("not json", 0.01), BUSY, ("{}", 0.01)])
        self.assertEqual((out, provider.calls), ({}, 4))

    def test_a_failed_call_is_charged_what_it_cost(self):
        """A failed Claude Code call reports what it cost; it was charged nothing, so spending was under-recorded."""
        out, _, engine = self.ask([ProviderError("HTTP 529", again=True, cost=0.10), ProviderError("budget", cost=0.30)])
        self.assertEqual((type(out), sim.cents(engine._lab("lab1")["spent"])), (ProviderError, 40))

    def test_a_working_session_starts_again_with_its_files_and_is_charged_for_both(self):
        provider = Scripted([ProviderError("Claude Code stopped: API Error: 529 Overloaded", again=True, cost=0.50),
                             ("built it", 0.30)])
        with tempfile.TemporaryDirectory() as tmp:
            engine, agent = lab_with(provider, tmp)
            report = engine._work("lab1", agent, provider, "s", "task", tmp)
            spent = engine._lab("lab1")["spent"]
            log = titles(engine)
        self.assertEqual((report, sim.cents(spent), provider.calls), ("built it", 80, 2))
        self.assertIn("CEO's working session stopped; starting it again", log)

    def test_a_failed_search_is_charged_what_it_cost(self):
        class Web:
            def search(self, query, charge=None):
                raise ProviderError("Claude Code stopped: error_max_budget_usd", cost=0.07)

        with tempfile.TemporaryDirectory() as tmp:
            engine, agent = lab_with(Scripted([]), tmp)
            with self.assertRaises(ProviderError):
                engine._search("lab1", agent["id"], Web(), "q")
            self.assertEqual((sim.cents(engine._lab("lab1")["spent"]), engine.held["lab1"]), (7, 0))

    def test_a_stop_during_the_wait_ends_the_call(self):
        provider = Scripted([BUSY, ("{}", 0.0)])
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(engine_mod, "RETRY_DELAYS", (30,)):
            engine, agent = lab_with(provider, tmp)
            threading.Timer(0.3, lambda: engine._set_lab("lab1", status="stopping")).start()
            began = time.time()
            with self.assertRaises(Stopped):
                engine._ask("lab1", agent, "probe", "s", "p", {})
            took = time.time() - began
            state = engine.db.one("SELECT state FROM agents WHERE id = 'lab1-ceo'")["state"]
        self.assertLess(took, 3)
        self.assertEqual((provider.calls, state), (1, "idle"))


class Crash(BaseException):
    """The process dying: nothing in the engine catches it, as nothing survives a power cut."""


def paid_mock(calls, crash_at=None, cost=0.01, fail=Crash):
    """The offline model, charging `cost` a call, listing every call in `calls`, and dying at call number
    `crash_at` before it answers (or raising `fail()` there instead). Its answers follow what a call is (who, which
    call, which turn, which bet by title), never an id, so two runs of the same lab see the same world though their
    ids differ."""

    class Paid(Mock):
        def complete(self, system, prompt, budget, context=None):
            calls.append((context or {}).get("call"))
            if len(calls) == crash_at:
                raise fail()
            ctx = context or {}
            task = str(ctx.get("task_id") or "")
            stable = [ctx.get("call"), ctx.get("role"), ctx.get("turn"), ctx.get("task_title"), ctx.get("label"),
                      None if task.startswith("bet_") else task]
            rng = random.Random(hashlib.sha256(json.dumps(stable, default=str).encode("utf-8")).hexdigest())
            return json.dumps(getattr(self, "_" + ctx["call"])(ctx, rng)), cost

        def work(self, system, task, cwd, budget, context=None):
            calls.append("working session")
            if len(calls) == crash_at:
                raise fail()
            return super().work(system, task, cwd, budget, context)[0], cost

    return Paid


def drive(engine, lab_id, asked, seconds=120):
    """Plays the person: answers each question with its first option, until the stage ends or its thread dies."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        for ap in engine.db.all("SELECT * FROM approvals WHERE lab_id = ? AND status = 'pending'", lab_id):
            asked.append((ap["kind"], ap["question"]))
            engine.answer(ap["id"], ap["options"][0])
        lab = engine._lab(lab_id)
        thread = engine.threads.get(lab_id)
        if lab["status"] in ("review", "stopped", "failed"):
            if thread is not None:
                thread.join(10)  # the stage clears its job just after it ends the lab
            return "finished"
        if thread is not None and not thread.is_alive() and lab["status"] in ("running", "needs_input"):
            return "crashed"
        time.sleep(0.02)
    raise AssertionError("the stage did not end")


class FinishedLab:
    """A finished dry lab made once per class, and fresh copies of it as separate apps' data folders."""

    @classmethod
    def setUpClass(cls):
        cls.template = tempfile.TemporaryDirectory()
        root = cls.template.name
        engine = Engine(DB(f"{root}/t.db"), Bus(), root, providers={"mock": lambda m: Mock()})
        cls.lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                       cycles=1, target="validate")
        drive(engine, cls.lab_id, [])
        cls.template_engine = engine

    @classmethod
    def tearDownClass(cls):
        cls.template.cleanup()

    def fresh(self):
        """A copy of the finished lab, as a separate app's data folder."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        dest = sqlite3.connect(f"{tmp.name}/t.db")
        with self.template_engine.db.lock:
            self.template_engine.db.conn.backup(dest)
        dest.close()
        shutil.copytree(f"{self.template.name}/labs", f"{tmp.name}/labs")
        return tmp.name


class ResumeTests(FinishedLab, unittest.TestCase):
    """A2 (docs/architecture/record.md): after a crash, a stage resumes where it stopped, paying nothing twice and
    asking the person nothing twice, and ends as it would have without the crash."""

    def stage(self, start, crashes=()):
        """Runs a stage on a fresh copy, crashing at call number crashes[i] of the i-th start of the app (counted
        from that start: calls running beside the one that crashed may have finished meanwhile) and restarting the
        app after each. Returns the final engine, every model call made, every question asked and the new lines."""
        root, calls, asked = self.fresh(), [], []
        before = DB(f"{root}/t.db").one("SELECT MAX(seq) AS s FROM timeline")["s"]
        old_hook = threading.excepthook
        threading.excepthook = lambda args: None if args.exc_type is Crash else old_hook(args)
        self.addCleanup(setattr, threading, "excepthook", old_hook)
        engine = Engine(DB(f"{root}/t.db"), Bus(), root,
                        providers={"mock": lambda m: paid_mock(calls, crashes[0] if crashes else None)()})
        start(engine, self.lab_id)
        for i in range(len(crashes) + 1):
            ended = drive(engine, self.lab_id, asked)
            self.assertEqual(ended, "crashed" if i < len(crashes) else "finished", (crashes, i, len(calls)))
            if i < len(crashes):  # the app starts again on the same data
                after = len(calls) + crashes[i + 1] if i + 1 < len(crashes) else None
                engine = Engine(DB(f"{root}/t.db"), Bus(), root, providers={"mock": lambda m: paid_mock(calls, after)()})
        lines = [e["body"].get("title") for e in engine.db.all(
            "SELECT body FROM timeline WHERE lab_id = ? AND seq > ? ORDER BY seq", self.lab_id, before)]
        return engine, calls, asked, lines

    def check_resumes(self, start, field):
        whole, calls, asked, lines = self.stage(start)
        lab = whole._lab(self.lab_id)
        n = len(calls)
        self.assertGreaterEqual(n, 5)  # a dry week makes 6 calls, the simulation over a hundred
        points = sorted({1, 2, 3, 4, 5, n // 4, n // 2, 3 * n // 4, n - 1, n})
        for crashes in [(k,) for k in points] + [(2, n // 2), (n // 3, 1), (1, 1, 1)]:
            with self.subTest(crashes=crashes):
                engine, c_calls, c_asked, c_lines = self.stage(start, crashes)
                again = engine._lab(self.lab_id)
                self.assertEqual(again[field], lab[field])  # ends as if it had never stopped
                self.assertEqual(sim.cents(again["spent"]), sim.cents(lab["spent"]))  # nothing paid twice
                self.assertEqual(len(c_calls), n + len(crashes))  # only the calls cut off are asked again
                self.assertEqual(sorted(c_asked), sorted(asked))  # nothing the person answered is asked again
                self.assertEqual([t for t in c_lines if t != "Resumed after a restart"], lines)  # no line twice
                self.assertEqual(c_lines.count("Resumed after a restart"), len(crashes))
                self.assertIsNone(engine.db.check_record(self.lab_id))
                self.assertEqual((again["status"], again["resume"], again["run"]), ("review", None, None))

    def test_the_simulation_resumes_after_a_crash(self):
        self.check_resumes(lambda engine, lab_id: engine.operate(lab_id, 5.0), "sim")

    def test_a_real_week_resumes_after_a_crash(self):
        self.check_resumes(lambda engine, lab_id: engine.run_week(lab_id, 5.0), "ops")


LIMIT = "Claude Code stopped: You've hit your session limit · resets 4pm (Europe/Lisbon)"


class ContinueTests(FinishedLab, unittest.TestCase):
    """A stage that ended before its end (the plan's usage limit, a failure) continues under its own run in the same
    app: what it paid for comes back free, and it ends as if it had never stopped. 12-06: a bench simulation stopped
    after 53 paid calls, and starting it again would have paid for all 53 again."""

    def run_stage(self, start, at=None, fail=None):
        """`start` on a fresh copy, with the call numbered `at` raising `fail()`; when it does, the stage is continued
        in the same app. -> the engine, every model call, every question asked, and the lab as it ended first."""
        root, calls, asked = self.fresh(), [], []
        engine = Engine(DB(f"{root}/t.db"), Bus(), root,
                        providers={"mock": lambda m: paid_mock(calls, at, fail=fail or Crash)()})
        start(engine, self.lab_id)
        drive(engine, self.lab_id, asked)
        first = engine._lab(self.lab_id)
        if at is not None:
            engine.continue_stage(self.lab_id)
            drive(engine, self.lab_id, asked)
        return engine, calls, asked, first

    def check_continues(self, start, field):
        whole, calls, asked, _ = self.run_stage(start)
        lab, n = whole._lab(self.lab_id), len(calls)
        ends = {"usage limit": (lambda: UsageLimit(LIMIT), "stopped"),
                "failure": (lambda: ProviderError("Claude Code stopped: bad request"), "review")}
        for kind, (fail, status) in ends.items():
            for at in sorted({1, n // 2, n}):
                with self.subTest(kind=kind, at=at):
                    engine, c_calls, c_asked, first = self.run_stage(start, at, fail)
                    self.assertEqual((first["status"], first["run"]), (status, None))
                    self.assertTrue(first["resume"]["ended"])
                    again = engine._lab(self.lab_id)
                    self.assertEqual(again[field], lab[field])  # ends as if it had never stopped
                    self.assertEqual(sim.cents(again["spent"]), sim.cents(lab["spent"]))  # nothing paid twice
                    self.assertEqual(len(c_calls), n + 1)  # only the call that failed is asked again
                    self.assertEqual(sorted(c_asked), sorted(asked))  # nothing the person answered is asked again
                    self.assertEqual((again["status"], again["resume"], again["run"]), ("review", None, None))
                    self.assertIsNone(engine.db.check_record(self.lab_id))
                    titles = [e["body"].get("title") for e in engine.timeline(self.lab_id, last=1000)]
                    self.assertEqual(titles.count("Continued where it stopped"), 1)
                    if kind == "usage limit":
                        self.assertIn("Paused at the plan's usage limit", titles)

    def test_the_simulation_continues_after_the_plan_s_usage_limit_or_a_failure(self):
        self.check_continues(lambda engine, lab_id: engine.operate(lab_id, 5.0), "sim")

    def test_a_real_week_continues_after_the_plan_s_usage_limit_or_a_failure(self):
        self.check_continues(lambda engine, lab_id: engine.run_week(lab_id, 5.0), "ops")

    def limited(self, calls, free):
        """The offline model on a plan whose usage limit is on for every call after the first `free`."""
        class Limited(paid_mock(calls)):
            def complete(self, system, prompt, budget, context=None):
                if len(calls) >= free:
                    calls.append("limited")
                    raise UsageLimit(LIMIT)
                return super().complete(system, prompt, budget, context)
        return Limited

    def test_a_stage_paused_at_the_plan_s_limit_carries_on_by_itself_once_it_resets(self):
        """A run meant to last weeks doesn't wait for the person every time the plan's limit resets."""
        root, calls = self.fresh(), []
        engine = Engine(DB(f"{root}/t.db"), Bus(), root,
                        providers={"mock": lambda m: paid_mock(calls, 5, fail=lambda: UsageLimit(LIMIT))()})
        engine.operate(self.lab_id, 5.0)
        drive(engine, self.lab_id, [])
        ended = engine._lab(self.lab_id)["resume"]["ended"]
        self.assertEqual(ended["next_try"], ended["resets"] + engine_mod.LIMIT_SLACK)  # 4pm and two minutes
        self.assertIn("It carries on by itself at", engine.timeline(self.lab_id, last=3)[-1]["body"]["text"])
        self.assertEqual(engine._limit_due(now=ended["next_try"] - 1), [])  # not before
        self.assertEqual(engine._limit_due(now=ended["next_try"]), [self.lab_id])
        self.assertEqual(drive(engine, self.lab_id, []), "finished")
        lab = engine._lab(self.lab_id)
        self.assertEqual((lab["status"], lab["resume"], lab["run"]), ("review", None, None))

    def test_a_limit_that_stays_on_stops_the_tries_and_waits_for_the_person(self):
        root, calls = self.fresh(), []
        engine = Engine(DB(f"{root}/t.db"), Bus(), root, providers={"mock": lambda m: self.limited(calls, 4)()})
        engine.operate(self.lab_id, 5.0)
        drive(engine, self.lab_id, [])
        later = time.time() + 10 * 86400
        for _ in range(engine_mod.LIMIT_TRIES):  # each try replays what was paid and meets the limit again
            self.assertEqual(engine._limit_due(now=later), [self.lab_id])
            drive(engine, self.lab_id, [])
        lab = engine._lab(self.lab_id)
        self.assertEqual((lab["status"], lab["resume"]["ended"]["next_try"]), ("stopped", None))
        self.assertEqual(engine._limit_due(now=later), [])  # no stream of empty runs
        self.assertIn("so it waits for you", engine.timeline(self.lab_id, last=3)[-1]["body"]["text"])
        self.assertEqual(calls.count("limited"), engine_mod.LIMIT_TRIES + 1)  # one call each time, nothing paid twice
        engine.providers["mock"] = lambda m: paid_mock(calls)()  # the limit lifts; the person continues it
        self.assertEqual(engine.terminal(self.lab_id, "/continue")["code"], 0)
        self.assertEqual(drive(engine, self.lab_id, []), "finished")
        self.assertEqual(engine._lab(self.lab_id)["status"], "review")

    def test_a_stage_started_while_the_last_one_is_proved_keeps_its_run(self):
        """12-06 review: a stage's proof can take 90 s after the lab shows it finished; a stage started in that window
        had its run cleared by the old one's end, so its journal stopped and it could not resume."""
        root = self.fresh()
        engine = Engine(DB(f"{root}/t.db"), Bus(), root, providers={"mock": lambda m: paid_mock([])()})
        gates = {"operate": threading.Event(), "week": threading.Event()}
        engine._tk_close = lambda lab_id, stage, run: gates[stage].wait(30)
        engine.operate(self.lab_id, 5.0)
        first = engine.threads[self.lab_id]
        while engine._lab(self.lab_id)["status"] == "running":
            time.sleep(0.02)
        engine.run_week(self.lab_id, 5.0)  # the simulation's proof is still being written
        week, second = engine._lab(self.lab_id)["run"], engine.threads[self.lab_id]
        gates["operate"].set()
        first.join(10)
        self.assertEqual(engine._lab(self.lab_id)["run"], week)  # the simulation's end left the week's run alone
        gates["week"].set()
        self.assertEqual(drive(engine, self.lab_id, []), "finished")
        second.join(30)
        self.assertEqual((engine._lab(self.lab_id)["status"], engine._lab(self.lab_id)["run"]), ("review", None))

    def test_the_terminal_continues_a_paused_stage_and_says_when_there_is_none(self):
        engine, _, _, first = self.run_stage(lambda e, lab_id: e.operate(lab_id, 5.0))
        out = engine.terminal(self.lab_id, "/continue")  # the simulation finished: nothing to continue
        self.assertEqual((out["code"], out["err"]), (1, "this lab has no stage to continue\n"))
        calls = []
        engine = Engine(engine.db, Bus(), str(engine.data),
                        providers={"mock": lambda m: paid_mock(calls, 3, fail=lambda: UsageLimit(LIMIT))()})
        engine.operate(self.lab_id, 5.0)
        drive(engine, self.lab_id, [])
        out = engine.terminal(self.lab_id, "/continue 2")
        self.assertEqual(out["code"], 0, out["err"])
        self.assertIn("Continuing where the stage ended", out["out"])
        self.assertEqual(drive(engine, self.lab_id, []), "finished")
        self.assertEqual(engine._lab(self.lab_id)["status"], "review")


class ResearchResumeTests(unittest.TestCase):
    """Research carries on from what it saved: finished cycles and bets are kept, the step in progress runs again, and
    nothing is written twice. Bets that were running start again with the evidence they had verified, so their later
    turns are new work: what is compared is that nothing is duplicated, not every call."""

    def research(self, crashes=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root, calls, asked = tmp.name, [], []
        old_hook = threading.excepthook
        threading.excepthook = lambda args: None if args.exc_type is Crash else old_hook(args)
        self.addCleanup(setattr, threading, "excepthook", old_hook)
        engine = Engine(DB(f"{root}/t.db"), Bus(), root,
                        providers={"mock": lambda m: paid_mock(calls, crashes[0] if crashes else None)()})
        lab_id = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                   cycles=2, target="mvp")
        for i in range(len(crashes) + 1):
            ended = drive(engine, lab_id, asked)
            self.assertEqual(ended, "crashed" if i < len(crashes) else "finished", (crashes, i, len(calls)))
            if i < len(crashes):
                after = len(calls) + crashes[i + 1] if i + 1 < len(crashes) else None
                engine = Engine(DB(f"{root}/t.db"), Bus(), root, providers={"mock": lambda m: paid_mock(calls, after)()})
        return engine, lab_id, calls

    def check(self, engine, lab_id):
        db = engine.db
        lab = engine._lab(lab_id)
        self.assertEqual((lab["status"], lab["resume"], lab["run"]), ("review", None, None))
        cycles = db.all("SELECT * FROM cycles WHERE lab_id = ? ORDER BY k", lab_id)
        self.assertEqual([c["status"] for c in cycles], ["done"] * len(cycles))
        self.assertTrue(all(c["decision"] for c in cycles))
        tasks = db.all("SELECT * FROM tasks WHERE lab_id = ?", lab_id)
        self.assertEqual(sum(t["kind"] == "baseline" for t in tasks), 1)
        proposals = [(t["cycle"], t["proposer"]) for t in tasks if t["kind"] == "proposal"]
        self.assertEqual(len(proposals), len(set(proposals)))  # one proposal per department per cycle
        labels = sorted((t["label"] for t in tasks if t["label"]), key=lambda x: int(x[1:]))
        self.assertEqual(labels, [f"B{i}" for i in range(len(labels))])  # each bet labelled once, in order
        self.assertTrue(all(t["status"] in engine_mod.FINAL for t in tasks))
        lessons = [line for line in lab["playbook"].splitlines() if line.strip()]
        self.assertEqual(len(lessons), len(set(lessons)))
        self.assertIsNone(db.check_record(lab_id))
        self.assertTrue(lab["build"])
        title = {t["id"]: t["title"] for t in tasks}
        return {"bets": sorted((t["kind"], t["title"], t["status"], -1 if t["score"] is None else t["score"]) for t in tasks),
                "chosen": [title.get(c["decision"].get("chosen_bet")) for c in cycles], "playbook": lab["playbook"],
                "claims": db.one("SELECT COUNT(*) AS n FROM claims WHERE lab_id = ?", lab_id)["n"]}

    def test_research_continues_after_the_plan_s_usage_limit_with_no_bet_lost(self):
        """12-06, the second bench lab: the session limit hit mid-research and each running bet was marked failed
        ("Idea agent failed"), so no later start could get them back. A limit says nothing about a bet: research pauses
        where it is and continues to the same bets, scores and picks."""
        whole, lab_id, calls = self.research()
        n, base = len(calls), self.check(whole, lab_id)
        for at in (n // 3, 2 * n // 3):
            with self.subTest(at=at):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                c_calls = []
                engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={
                    "mock": lambda m: paid_mock(c_calls, at, fail=lambda: UsageLimit(LIMIT))()})
                lab2 = engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                         cycles=2, target="mvp")
                drive(engine, lab2, [])
                self.assertEqual(engine._lab(lab2)["status"], "stopped")
                why = [t["summary"] or "" for t in engine.db.all("SELECT summary FROM tasks WHERE lab_id = ?", lab2)]
                self.assertFalse([x for x in why if "limit" in x])  # no bet failed or ended for the plan's limit
                engine.continue_stage(lab2)
                drive(engine, lab2, [])
                self.assertEqual(self.check(engine, lab2), base)

    def test_research_resumes_after_a_crash(self):
        whole, lab_id, calls = self.research()
        n, base = len(calls), self.check(whole, lab_id)
        self.assertEqual(self.check(*self.research()[:2]), base)  # the same lab ends the same way: what is compared
        # not n itself: bets run side by side, so a lab's call count can come out one lower and a crash at n never fires
        for crashes in sorted({1, 2, n // 6, n // 3, n // 2, 2 * n // 3, 5 * n // 6, n - 1}) + [(n // 4, n // 4)]:
            crashes = crashes if isinstance(crashes, tuple) else (crashes,)
            with self.subTest(crashes=crashes):
                engine, lab2, c_calls = self.research(crashes)
                self.assertEqual(self.check(engine, lab2), base)  # the same bets, scores, picks, lessons and evidence
                # only the turns of bets that were running are asked again
                self.assertLessEqual(len(c_calls), n + len(crashes) * (engine_mod.IDEA_TURNS * engine_mod.FRONTIER + 1))


    def test_a_cycles_lessons_enter_the_playbook_once_when_its_judging_runs_again(self):
        """The app can die between the judging writing the Playbook and the cycle being marked done; the cycle's
        judging then runs again on resume."""
        engine, lab_id, _ = self.research()
        cycle = {**engine_mod.org.cycles_for("founder", 2)[0],
                 "id": engine.db.one("SELECT id FROM cycles WHERE lab_id = ? AND k = 1", lab_id)["id"]}
        decision = engine.db.one("SELECT decision FROM cycles WHERE id = ?", cycle["id"])["decision"]
        engine.db.update("labs", lab_id, playbook="")
        engine.counts.clear()
        engine._judge(lab_id, cycle, decision)
        once = engine._lab(lab_id)["playbook"]
        engine._judge(lab_id, cycle, decision)
        self.assertTrue(once.strip())
        self.assertEqual(engine._lab(lab_id)["playbook"], once)


    def test_a_finished_cycle_and_a_saved_briefing_are_kept(self):
        """With the live web a briefing written again could see different pages than the bets of its cycle were
        built on; a finished cycle run again would at best repeat itself."""
        engine, lab_id, _ = self.research()
        first = engine.db.one("SELECT * FROM cycles WHERE lab_id = ? AND k = 1", lab_id)
        engine._briefing = lambda *a: self.fail("a saved briefing was written again")
        ran = []
        engine._run_cycle = lambda *a: ran.append(a)  # _run_lab catches failures, so calls are counted instead
        engine.counts.clear()
        engine._run_lab(lab_id)
        self.assertEqual(ran, [])  # every cycle is done: none runs
        del engine._run_cycle
        engine.db.update("cycles", first["id"], status="running", step="memos")  # cut off after its briefing
        engine._run_cycle(lab_id, engine.db.one("SELECT * FROM cycles WHERE id = ?", first["id"]))
        self.assertEqual(engine.db.one("SELECT briefing FROM cycles WHERE id = ?", first["id"])["briefing"],
                         first["briefing"])

    def test_the_same_claim_for_the_same_bet_is_made_once(self):
        engine, lab_id, _ = self.research()
        claim = engine.db.one("SELECT * FROM claims WHERE lab_id = ? AND type = 'quote' AND task_id IS NOT NULL", lab_id)
        source = claim["basis"][0]["source_id"]
        other = engine.db.one("SELECT id FROM tasks WHERE lab_id = ? AND id != ?", lab_id, claim["task_id"])["id"]
        again = engine._cite(lab_id, claim["cycle"], claim["task_id"], claim["agent_id"], source, claim["content"])
        elsewhere = engine._cite(lab_id, claim["cycle"], other, claim["agent_id"], source, claim["content"])
        self.assertEqual(again, claim["id"])  # cited again by the same bet: the first claim
        self.assertNotEqual(elsewhere, claim["id"])  # another bet's evidence is its own


class Turns:
    """A model that plays a list of replies, one per call (the last one again once they run out), and keeps every
    prompt it was given."""

    def __init__(self, replies):
        self.replies, self.prompts = replies, []

    def complete(self, system, prompt, budget, context=None):
        self.prompts.append(prompt)
        return json.dumps(self.replies[min(len(self.prompts), len(self.replies)) - 1]), 0.0


class PlaybookLedgerTests(unittest.TestCase):
    """One ledger of lessons from research through the simulation to the real weeks, bounded in every prompt
    (docs/architecture/long-runs.md C1, C2)."""

    def book(self, n, revised=()):
        return [{"n": i, "quarter": 1 + (i - 1) // 6, "by": "CEO", "lesson": f"lesson {i}: buyers pay for speed",
                 **({"revised_by": n} if i in revised else {})} for i in range(1, n + 1)]

    def test_a_revised_lesson_stops_reaching_prompts_and_the_rest_stays_on_the_record(self):
        from autolab import org
        text = org.sim_playbook_lines(self.book(5, revised={4}))
        self.assertNotIn("#4 ", text)  # inside the window, and still left out
        self.assertIn("#5 (Q1, CEO)", text)
        self.assertIn("(+1 older or revised lessons on the record)", text)

    def test_the_working_set_is_bounded_however_long_the_run(self):
        from autolab import org
        text = org.sim_playbook_lines(self.book(48), "- [Cycle 1] Name the payer.\n- [Cycle 2] Name the payer.\n")
        lessons = [line for line in text.splitlines() if line.startswith(("#", "(research"))]
        self.assertEqual(len(lessons), org.PLAYBOOK_WORKING)
        self.assertEqual(text.count("Name the payer."), 1)  # a lesson research repeated is shown once
        self.assertIn("#48 ", text)  # the newest stays

    def test_research_lessons_reach_the_simulation_and_the_weeks(self):
        from autolab import org
        text = org.sim_playbook_lines([], "- [Cycle 1] Treat interviews as a lead, not proof.\n")
        self.assertEqual(text, "(research, Cycle 1): Treat interviews as a lead, not proof.")

    def test_a_process_heavy_playbook_is_flagged(self):
        from autolab import org
        process = [{"n": i, "quarter": 1, "by": "CEO", "lesson": "review the evidence and plan the process"} for i in range(1, 7)]
        self.assertIn("are about process and few about customers", org.sim_playbook_lines(process))
        market = [{"n": i, "quarter": 1, "by": "CEO", "lesson": "buyers pay when the price is per seat"} for i in range(1, 7)]
        self.assertNotIn("about process", org.sim_playbook_lines(market))


class NotesTests(unittest.TestCase):
    """B1, B2 (docs/architecture/record.md, part 2): a bet's agent keeps notes that reach every later turn; old steps
    are said to be dropped, never cut silently; a bet started again after a restart goes on from its notes."""

    CYCLE = {"k": 1, "label": "2026", "mode": "live", "start": "2026-01-01"}

    def bet(self, replies, notes=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        model = Turns(replies)
        engine = Engine(DB(":memory:"), Bus(), tmp.name, providers={"mock": lambda m: model})
        engine.db.insert("labs", id="lab1", goal="g", world="founder", status="running", provider="mock", model="dry",
                         independence="independent", spend_cap=5.0, spent=0.0, cycles_total=1)
        engine.db.insert("tasks", id="bet1", lab_id="lab1", cycle=1, proposer="CEO", title="A bet", objective="o",
                         test_plan="t", status="planned", kind="proposal", label="B1", notes=notes)
        engine._idea_agent("lab1", self.CYCLE, "bet1")
        return engine, model.prompts, tmp.name

    @staticmethod
    def searches(n, notes=None):
        reply = {"say": "searching", "actions": [{"tool": "search", "args": {"query": f"buyers {i}"}} for i in range(n)]}
        return {**reply, "notes": notes} if notes is not None else reply

    def test_notes_reach_every_later_turn(self):
        _, prompts, root = self.bet([self.searches(1, "Found: 12 clinics pay $400 a month [clm_7]"), self.searches(1)])
        self.assertEqual(len(prompts), engine_mod.IDEA_TURNS)
        self.assertNotIn("12 clinics pay", prompts[0])
        self.assertTrue(all("12 clinics pay $400 a month [clm_7]" in p for p in prompts[1:]))
        self.assertIn("12 clinics pay", (pathlib.Path(root) / "labs" / "lab1" / "workspace" / "research" / "notes" /
                                         "B1.md").read_text())

    def test_old_steps_are_said_to_be_dropped_never_cut_silently(self):
        _, prompts, _ = self.bet([self.searches(8)])  # 8 steps a turn: past 30 after the fourth turn
        self.assertTrue(all("no longer listed" not in p for p in prompts[:4]))
        self.assertIn("(2 earlier steps are no longer listed here", prompts[4])
        self.assertIn("(10 earlier steps are no longer listed here", prompts[5])

    def test_a_bet_started_again_goes_on_from_its_notes(self):
        _, prompts, _ = self.bet([self.searches(1)], notes="Plan: count clinics, then price")
        self.assertIn("Plan: count clinics, then price", prompts[0])
        self.assertIn("started again after the app restarted", prompts[0])

    def test_notes_are_bounded_and_only_text_counts(self):
        engine, prompts, _ = self.bet([self.searches(1, "x" * 5000), self.searches(1, {"plan": "not text"}),
                                       self.searches(1, "   ")])
        notes = engine.db.one("SELECT notes FROM tasks WHERE id = 'bet1'")["notes"]
        self.assertEqual(notes, "x" * engine_mod.NOTES_MAX)
        self.assertIn("x" * engine_mod.NOTES_MAX, prompts[-1])


class ReplayTests(unittest.TestCase):
    def test_a_finished_working_session_is_not_run_again(self):
        """Dry runs make no working session, so this replays one directly: after a restart (the request counts start
        again) the same session in the same run returns its recorded report, runs nothing and costs nothing."""
        provider = Scripted([("built it", 0.30)])
        with tempfile.TemporaryDirectory() as tmp:
            engine, agent = lab_with(provider, tmp)
            engine.db.update("labs", "lab1", resume={"stage": "week", "before": {}, "resumes": 0}, run="run1")
            first = engine._work("lab1", agent, provider, "s", "task", tmp)
            engine.counts.clear()  # what a new process starts with
            again = engine._work("lab1", agent, provider, "s", "task", tmp)
            spent = engine._lab("lab1")["spent"]
        self.assertEqual((first, again, provider.calls, sim.cents(spent)), ("built it", "built it", 1, 30))

    def test_the_same_request_twice_in_a_run_gets_both_replies_back_in_order(self):
        provider = Scripted([('{"n": 1}', 0.01), ('{"n": 2}', 0.01)])
        with tempfile.TemporaryDirectory() as tmp:
            engine, agent = lab_with(provider, tmp)
            engine.db.update("labs", "lab1", resume={"stage": "week", "before": {}, "resumes": 0}, run="run1")
            first = [engine._ask("lab1", agent, "probe", "s", "same prompt", {})["n"] for _ in range(2)]
            engine.counts.clear()  # a restart
            again = [engine._ask("lab1", agent, "probe", "s", "same prompt", {})["n"] for _ in range(2)]
            engine._log("lab1", agent["id"], "system", title="Same line")
            engine._log("lab1", agent["id"], "system", title="Same line")
            engine._log("lab1", agent["id"], "user", title="Founder", text="same question")
            engine.counts.clear()  # a restart, then the person asks the same thing again
            engine._log("lab1", agent["id"], "user", title="Founder", text="same question")
            lines = titles(engine)
        self.assertEqual((first, again, provider.calls), ([1, 2], [1, 2], 2))
        self.assertEqual((lines.count("Same line"), lines.count("Founder")), (2, 2))

    def test_a_question_about_money_is_always_asked(self):
        asked = []
        with tempfile.TemporaryDirectory() as tmp:
            engine, agent = lab_with(Scripted([]), tmp)
            engine.db.update("labs", "lab1", resume={"stage": "week", "before": {}, "resumes": 0}, run="run1")
            engine._ask_person = lambda *a: (asked.append(a[2]), "Raise by $5")[1]
            for _ in range(2):
                engine.counts.clear()
                engine._approval("lab1", agent["id"], "spend", "Raise the cap?", ["Raise by $5", "Stop the lab"])
                engine._approval("lab1", agent["id"], "outreach", "Send these?", ["Approve", "Not these"])
        self.assertEqual(asked, ["spend", "outreach", "spend"])


class SafeStartTests(unittest.TestCase):
    """Starting the app on a database an earlier version made, and on a lab whose stage keeps failing."""

    def test_a_database_made_before_reads_its_agents(self):
        """12-06, found by the real-model check: a labs.job column decoded as JSON broke reading every agent's
        plain-text job in a database made before it, so the simulation died before it started."""
        with tempfile.TemporaryDirectory() as tmp:
            db = DB(f"{tmp}/old.db")
            db.execute("INSERT INTO agents (id, lab_id, role, name, title, department, job, state, created, updated) "
                       "VALUES ('a1', 'lab1', 'ceo', 'CEO', 'CEO', 'exec', 'Owns the final call each cycle', 'idle', 0, 0)")
            agent = DB(f"{tmp}/old.db").one("SELECT * FROM agents WHERE id = 'a1'")
        self.assertEqual(agent["job"], "Owns the final call each cycle")

    def test_every_json_column_is_json_in_every_table_that_has_it(self):
        from autolab import db as db_mod
        conn = DB(":memory:").conn
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        having = {}
        for table in tables:
            for column in (r[1] for r in conn.execute(f"PRAGMA table_info({table})")):
                if column in db_mod.JSON_FIELDS:
                    having.setdefault(column, []).append(table)
        self.assertEqual({c: t for c, t in having.items() if len(t) > 1}, {})  # one table each: no plain-text twin

    def test_a_stage_that_fails_before_its_own_handling_ends_visibly(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine, _ = lab_with(Scripted([]), tmp)
            engine._operate = lambda lab_id: 1 / 0
            engine._start_job("lab1", "operate", {})
            engine.threads["lab1"].join(5)
            lab = engine._lab("lab1")
            lines = titles(engine)
        self.assertEqual((lab["status"], lab["run"]), ("review", None))  # ended, not left running
        self.assertTrue(lab["resume"]["ended"])  # and /continue can start it again from its record
        self.assertIn("The stage failed", lines)

    def test_a_lab_the_app_keeps_dying_in_is_not_started_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine, _ = lab_with(Scripted([]), tmp)
            engine.db.update("labs", "lab1", status="running", run="run1",
                             resume={"stage": "operate", "before": {}, "resumes": engine_mod.MAX_RESUMES})
            again = Engine(engine.db, Bus(), tmp, providers={"claude-code": lambda m: Scripted([])})
            lab = again._lab("lab1")
            lines = titles(again)
        self.assertEqual((lab["status"], lab["resume"]), ("stopped", None))
        self.assertIn("Lab stopped", lines)


class RecordTests(unittest.TestCase):
    def test_a_changed_or_missing_entry_shows(self):
        db = DB(":memory:")
        for i in range(5):
            db.append("lab1", "run1", f"k{i}", "answer", {"text": f"reply {i}", "n": {1: 2}}, 0.01 * i)
        self.assertIsNone(db.check_record("lab1"))
        db.execute("UPDATE record SET data = ? WHERE lab_id = 'lab1' AND seq = 2", json.dumps({"text": "forged"}))
        self.assertEqual(db.check_record("lab1"), 2)
        db.execute("DELETE FROM record WHERE lab_id = 'lab1' AND seq IN (2, 3)")
        self.assertEqual(db.check_record("lab1"), 2)

    def test_an_entry_rewritten_with_a_matching_hash_still_shows_at_the_next(self):
        """Someone who edits an entry and writes its hash to match breaks the chain at the entry after it."""
        db = DB(":memory:")
        for i in range(5):
            db.append("lab1", "run1", f"k{i}", "answer", {"text": f"reply {i}"}, 0.01)
        entry = db.one("SELECT * FROM record WHERE lab_id = 'lab1' AND seq = 2")
        forged = {**entry, "data": {"text": "the tests passed"}}
        db.execute("UPDATE record SET data = ?, hash = ? WHERE lab_id = 'lab1' AND seq = 2",
                   json.dumps(forged["data"]), DB._entry_hash(entry["prev"], forged))
        self.assertEqual(db.check_record("lab1"), 3)


class FailureKindTests(unittest.TestCase):
    """Which failures another try could fix, as each provider reports them."""

    def http(self, error):
        with mock.patch("autolab.providers.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(ProviderError) as caught:
                providers._request("https://api.example.test/v1", {}, {"x": 1})
        return caught.exception.again

    def test_http_failures(self):
        def status(code):
            return urllib.error.HTTPError("https://api.example.test", code, "x", {}, io.BytesIO(b"{}"))

        self.assertEqual([self.http(status(c)) for c in (429, 500, 503, 529)], [True] * 4)
        self.assertEqual([self.http(status(c)) for c in (400, 401, 403, 404)], [False] * 4)
        self.assertTrue(self.http(urllib.error.URLError("connection refused")))

    def claude(self, stdout, returncode=1):
        done = mock.Mock(returncode=returncode, stdout=json.dumps(stdout), stderr="")
        with mock.patch("autolab.providers.subprocess.run", return_value=done):
            with self.assertRaises(ProviderError) as caught:
                ClaudeCode("claude-sonnet-5-5").complete("s", "p", 0.5)
        return caught.exception.again, caught.exception.cost

    def test_claude_code_failures(self):
        self.assertEqual(self.claude({"result": "API Error: 529 Overloaded", "total_cost_usd": 0.12}), (True, 0.12))
        self.assertEqual(self.claude({"result": "API Error: Connection error.", "total_cost_usd": 0}), (True, 0.0))
        self.assertEqual(self.claude({"subtype": "error_max_budget_usd", "total_cost_usd": 1.0}), (False, 1.0))
        self.assertEqual(self.claude({"is_error": True, "result": "API Error: 500 Internal server error",
                                      "total_cost_usd": 0.05}, returncode=0), (True, 0.05))

    def test_a_plan_s_usage_limit_is_its_own_kind_with_its_reset_time(self):
        """Claude Code's words on 12-06 ("session limit", "resets 4pm") were read as an ordinary failure."""
        for result in (LIMIT.removeprefix("Claude Code stopped: "), "You've hit your usage limit · resets 5pm (429)",
                       "Claude AI usage limit reached|1765000000", "You've hit your weekly limit · resets Dec 9, 9am"):
            done = mock.Mock(returncode=1, stdout=json.dumps({"result": result}), stderr="")
            with self.subTest(result=result), mock.patch("autolab.providers.subprocess.run", return_value=done):
                with self.assertRaises(UsageLimit):
                    ClaudeCode("claude-sonnet-5-5").complete("s", "p", 0.5)
        from zoneinfo import ZoneInfo
        zone = ZoneInfo("Europe/Lisbon")
        hit = datetime.datetime(2026, 12, 6, 14, 49, tzinfo=zone).timestamp()
        self.assertEqual(providers.resets_at("resets 4pm (Europe/Lisbon)", now=hit),
                         datetime.datetime(2026, 12, 6, 16, 0, tzinfo=zone).timestamp())
        self.assertEqual(providers.resets_at("resets 1pm (Europe/Lisbon)", now=hit),
                         datetime.datetime(2026, 12, 7, 13, 0, tzinfo=zone).timestamp())  # already past: tomorrow
        local = providers.resets_at("resets at 3:30am", now=hit)  # no zone named: the machine's own time
        self.assertTrue(0 < local - hit <= 86400)
        self.assertEqual(time.strftime("%H:%M", time.localtime(local)), "03:30")
        # a weekly limit names its date (Claude Code, 12-05: "resets Dec 8 at 10:30pm")
        self.assertEqual(providers.resets_at("You've hit your weekly limit · resets Dec 8 at 10:30pm (Europe/Lisbon)",
                                             now=hit), datetime.datetime(2026, 12, 8, 22, 30, tzinfo=zone).timestamp())
        self.assertEqual(providers.resets_at("resets Jan 2, 9am (Europe/Lisbon)", now=hit),
                         datetime.datetime(2027, 1, 2, 9, 0, tzinfo=zone).timestamp())  # past this year: next year's
        self.assertIsNone(providers.resets_at("resets Feb 30, 9am"))  # no such day: the bench looks again
        self.assertIsNone(providers.resets_at("resets soon"))
        self.assertFalse(issubclass(UsageLimit, Exception))  # no handler inside a stage can take it for a failure

    def test_a_timed_out_call_is_tried_again_once(self):
        """A call that ran for its whole timeout could run as long again (12-04: a 578 s turn wrote 61,000 tokens), but
        most hangs are stalls (12-07: five calls of 375-445 s each wrote about 1,000 characters for $0.02), so one
        new try, never the busy-service ladder."""
        with mock.patch("autolab.providers.subprocess.run",
                        side_effect=providers.subprocess.TimeoutExpired(["claude"], 600)):
            with self.assertRaises(ProviderError) as caught:
                ClaudeCode("claude-sonnet-5-5").complete("s", "p", 0.5)
        self.assertTrue(caught.exception.timed_out)
        self.assertEqual([engine_mod.try_again(caught.exception, n) for n in range(3)], [True, False, False])
        self.assertEqual([engine_mod.try_again(BUSY, n) for n in range(4)], [True, True, True, False])


if __name__ == "__main__":
    unittest.main()
