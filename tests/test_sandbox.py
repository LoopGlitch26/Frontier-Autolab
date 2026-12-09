"""The compute tool (12-07): a number from a script the agent writes, run in a container whose one
way out is Autolab fetching public URLs for it, and computed again from the saved replies before an answer rests on it."""
import io
import json
import os
import pathlib
import subprocess
import tempfile
import time
import unittest
import zipfile
from unittest import mock

from autolab import data, sandbox
from autolab.db import DB, Bus
from autolab.engine import Engine
from autolab.web import OfflineWeb
from tests.test_long_runs import drive

PAGE = b'{"hits": [{"title": "GPT-5 is out"}, {"title": "ChatGPT-5 review"}, {"title": "GPT 5 rumours"}]}'
COUNT = ("import box\nhits = box.get_json('data://hn.json')['hits']\n"
         "n = sum('gpt-5' in h['title'].lower() for h in hits)\nprint('counted', n)\nbox.answer(n, 'titles')\n")
READY = sandbox.problem()


def stand_in(url):
    if url != "data://hn.json":
        raise ValueError("not a page here")
    return PAGE


@unittest.skipIf(READY, READY)
class SandboxTests(unittest.TestCase):
    def test_a_script_reads_what_autolab_fetched_and_answers_once(self):
        out = sandbox.run(COUNT, stand_in)
        self.assertEqual((out["answer"], out["what"], out["fetches"], out["error"]), (2, "titles", 1, None))
        self.assertIn("counted 2", out["printed"])
        self.assertTrue(out["image"].startswith("sha256:"))   # the claim names the exact image it ran in
        refused = sandbox.run("import box\ntry:\n    box.get('data://missing')\nexcept RuntimeError as e:\n"
                              "    print(e)\nbox.answer(0)\n", stand_in)
        self.assertIn("ValueError: not a page here", refused["printed"])   # a refusal reaches the script, as text
        for script, why in (("print('hi')\n", "without calling box.answer"),
                            ("import box\nbox.answer(1)\nbox.answer(2)\n", "exited with code 1"),
                            ("import box\nbox.answer(float('nan'))\n", "exited with code 1"),
                            ("import box\nbox.answer(True)\n", "exited with code 1"),
                            ("import box\nbox.answer(10 ** 200)\n", "exited with code 1"),
                            ("raise SystemExit(3)\n", "exited with code 3")):
            with self.subTest(script=script):
                self.assertIn(why, sandbox.run(script, stand_in)["error"])

    def test_the_script_reaches_nothing_of_this_computer(self):
        """12-07 review: under sandbox-exec a script could signal Autolab, read a terminal's input and read the
        startup environment of the person's other processes. In the container none of this computer is there."""
        os.environ["AUTOLAB_PROBE_MARKER"] = "marker-in-autolabs-environment"
        self.addCleanup(os.environ.pop, "AUTOLAB_PROBE_MARKER", None)
        dummy = subprocess.Popen(["/bin/sleep", "30"], env={"AUTOLAB_PROBE_MARKER": "marker-in-another-process"})
        self.addCleanup(dummy.wait)
        self.addCleanup(dummy.kill)
        probes = {
            "the home folder": f"os.path.exists({os.path.expanduser('~')!r})",
            "Autolab's environment": "any('marker' in v for v in os.environ.values())",
            "another process's environment": "any(b'marker' in open(p, 'rb').read() for p in glob.glob("
                                             "'/proc/[0-9]*/environ') if os.access(p, os.R_OK))",
            "a signal to a process here": f"try_(lambda: os.kill({dummy.pid}, signal.SIGCONT))",
            "a signal to Autolab": f"try_(lambda: os.kill({os.getpid()}, signal.SIGCONT))",
            "this computer's terminals": "bool(glob.glob('/dev/ttys*'))",
            "the network": "try_(lambda: socket.create_connection(('1.1.1.1', 443), timeout=3))",
            "writing the system": "try_(lambda: open('/usr/autolab-probe', 'w'))",
        }
        script = ("import box, glob, os, signal, socket\n"
                  "def try_(f):\n    try:\n        f()\n        return True\n    except OSError:\n        return False\n"
                  "reached = {}\n" + "".join(f"reached[{k!r}] = bool({v})\n" for k, v in probes.items()) +
                  "print(reached)\nbox.answer(sum(reached.values()))\n")
        out = sandbox.run(script, stand_in)
        self.assertEqual((out["error"], out["answer"]), (None, 0), out["printed"])
        self.assertIsNone(dummy.poll())

    def test_a_script_is_stopped_at_its_limits(self):
        with mock.patch.object(sandbox, "WALL_S", 2):
            self.assertIn("ran past 2 s", sandbox.run("import time\ntime.sleep(60)\n", stand_in)["error"])
        with mock.patch.object(sandbox, "MEMORY_BYTES", 100_000_000):
            out = sandbox.run("b = bytearray(400_000_000)\nb[::4096] = b'x' * len(b[::4096])\n", stand_in)
            self.assertIn("100 MB of memory", out["error"])
        with mock.patch.object(sandbox, "MAX_OUTPUT", 100_000):
            self.assertIn("printed over 100,000 bytes", sandbox.run("print('x' * 1_000_000)\n", stand_in)["error"])
        with mock.patch.object(sandbox, "MAX_FETCHES", 2):
            out = sandbox.run("import box\nfor i in range(3):\n    try:\n        box.get('data://hn.json')\n"
                              "    except RuntimeError as e:\n        print(e)\nbox.answer(0)\n", stand_in)
            self.assertEqual(out["fetches"], 2)
            self.assertIn("at most 2 replies", out["printed"])

    def mine(self):
        """This process's containers still there."""
        return subprocess.run(sandbox._find_docker() + ["ps", "-aq", "--filter", f"label=autolab.pid={os.getpid()}"],
                              capture_output=True, text=True, timeout=30).stdout.split()

    def test_a_reply_the_script_never_reads_cannot_wedge_the_run(self):
        """12-07 review, round 2: a 50 MB reply left unread in the container's input wedged Docker past `docker kill`,
        and the run never came back. The relay in the container takes every reply in, read or not."""
        with mock.patch.object(sandbox, "WALL_S", 5):
            started = time.monotonic()
            out = sandbox.run("import os, time\nos.write(4, b'{\"get\": \"data://big\"}\\n')\ntime.sleep(120)\n",
                              lambda url: b"x" * 5_000_000)
        self.assertIn("ran past 5 s", out["error"])
        self.assertLess(time.monotonic() - started, 60)
        self.assertEqual(self.mine(), [])
        junk = sandbox.run("import os, time\nos.write(4, b'{}\\n' * 60)\ntime.sleep(60)\n", stand_in)
        self.assertIn("over 50 messages that box.py would not", junk["error"])
        with mock.patch.object(sandbox, "MAX_OUTPUT", 5_000):
            flood = sandbox.run("import os, time\nos.write(4, b'{\"get\": \"data://hn.json\"}\\n' * 300)\n"
                                "time.sleep(60)\n", stand_in)
        self.assertIn("sent over 5,000 bytes of messages", flood["error"])
        self.assertEqual(self.mine(), [])

    def test_a_container_whose_autolab_is_gone_is_removed(self):
        """12-07 review, round 2: a container outlived the Autolab that started it."""
        gone = subprocess.Popen(["/usr/bin/true"])
        gone.wait()
        docker = sandbox._find_docker()
        def start(host):
            cid = subprocess.run(docker + ["run", "-d", "--rm", "--network", "none", "--label", "autolab.box=1", "--label",
                                           f"autolab.pid={gone.pid}", "--label", f"autolab.host={host}",
                                           sandbox.image_id(), "sleep", "300"],
                                 capture_output=True, text=True, timeout=60).stdout.strip()
            self.addCleanup(subprocess.run, docker + ["rm", "-f", cid], capture_output=True, timeout=60)
            return cid

        def there(cid):
            return subprocess.run(docker + ["ps", "-aq", "--no-trunc", "--filter", f"id={cid}"], capture_output=True,
                                  text=True, timeout=30).stdout.split()
        here, elsewhere = start(sandbox.HOST), start("another-machine")
        sandbox._leftovers(docker)
        self.assertEqual(there(here), [])
        self.assertEqual(there(elsewhere), [elsewhere])   # round 3: a pid means nothing on another host's engine

    def test_a_run_that_cannot_start_here_says_so(self):
        out = sandbox.run(COUNT, stand_in, image="sha256:" + "0" * 64)
        self.assertTrue(out["unavailable"])
        self.assertIn("could not start", out["error"])
        # round 3: a script exiting with Docker's own code, to pass as "can't be run again here", is a script's exit
        faked = sandbox.run("raise SystemExit(125)\n", stand_in)
        self.assertEqual((faked["unavailable"], faked["error"]), (False, "the script exited with code 125"))

    def test_the_relay_cannot_be_reached_through_proc(self):
        """Round 3: one read of /proc/1/fd/0 crashed the relay; a dumpable relay could also be traced where the VM
        allows it."""
        out = sandbox.run("import box\nfor fd in (0, 1):\n    try:\n        open(f'/proc/1/fd/{fd}', 'rb')\n"
                          "        print('reached', fd)\n    except OSError:\n        print('refused', fd)\n" + COUNT,
                          stand_in)
        self.assertEqual((out["error"], out["answer"]), (None, 2), out["printed"])
        self.assertIn("refused 0", out["printed"])
        self.assertIn("refused 1", out["printed"])


@unittest.skipIf(READY, READY)
class ProductTestsTests(unittest.TestCase):
    """12-09: a built product's tests were the last place code a model wrote ran as the person."""

    def code(self, tests):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        (root / "tests").mkdir()
        (root / "tests" / "__init__.py").write_text("")
        (root / "tests" / "test_it.py").write_text("import os, socket, unittest\n\n\nclass T(unittest.TestCase):\n"
                                                    + tests)
        return root

    def test_a_products_tests_run_in_a_container_that_reaches_nothing_here(self):
        secret = pathlib.Path(tempfile.mkdtemp()) / "secret.txt"
        secret.write_text("NOT THE PRODUCT'S")
        self.addCleanup(secret.unlink)
        root = self.code(f"    def test_nothing_of_this_computer(self):\n"
                         f"        self.assertFalse(os.path.exists({os.path.expanduser('~')!r}))\n"
                         f"        self.assertFalse(os.path.lexists('link.txt'))\n"
                         f"        self.assertFalse(os.path.lexists('hard.txt'))\n"
                         f"        with self.assertRaises(OSError):\n"
                         f"            socket.create_connection(('1.1.1.1', 443), timeout=3)\n\n"
                         f"    def test_sums(self):\n        self.assertEqual(1 + 1, 2)\n")
        os.symlink(secret, root / "link.txt")
        os.link(secret, root / "hard.txt")
        out = sandbox.run_tests(root)
        self.assertEqual((out["ran"], out["passed"]), (2, True), out["output"])
        failing = sandbox.run_tests(self.code("    def test_wrong(self):\n        self.assertEqual(1, 2)\n"))
        self.assertEqual((failing["ran"], failing["passed"]), (1, False))
        self.assertIn("FAIL", failing["output"])

    def test_a_products_tests_are_stopped_at_their_output_cap_and_say_when_docker_is_gone(self):
        """12-09 review: a test wrote 5 MB straight to the container's output (/proc/1/fd/1), past its own tail. Every
        byte that reaches Autolab, by any route, counts against the cap: here a cap under the 20,000 bytes of tail a
        flooding test always leaves."""
        flood = self.code("    def test_flood(self):\n        print('x' * 2_000_000)\n")
        with mock.patch.object(sandbox, "MAX_OUTPUT", 10_000):
            out = sandbox.run_tests(flood)
        self.assertEqual(out["passed"], False)
        self.assertIn("over 10,000 bytes of output", out["output"])
        self.assertLessEqual(len(out["output"]), 4_100)
        with mock.patch.object(sandbox, "_find_docker", return_value=None), \
                mock.patch.object(sandbox, "problem", return_value="compute needs Docker"):
            gone = sandbox.run_tests(flood)
        self.assertEqual((gone["ran"], gone["passed"], gone["output"]),
                         (0, False, "The tests did not run: compute needs Docker."))

    def test_a_models_code_goes_to_the_container_and_a_dry_runs_sample_does_not(self):
        engine = Engine(DB(":memory:"), Bus(), tempfile.mkdtemp())
        lab = {"id": "lab_x", "provider": "anthropic", "compute": "local"}
        self.assertIn("Docker container", engine._test_plan(lab, pathlib.Path("."))[0])
        self.assertIn("on this machine", engine._test_plan({**lab, "provider": "mock"}, pathlib.Path("."))[0])
        with mock.patch.object(sandbox, "problem", return_value="no Docker"):
            self.assertIn("on this machine", engine._test_plan(lab, pathlib.Path("."))[0])


class WrittenNumbersTests(unittest.TestCase):
    """Round 3: the check of a script's text was beaten by writing its number another way."""

    def test_a_number_the_script_spells_out_any_way_is_found(self):
        for script in ("box.answer((370 + 4) if d else 0)", "box.answer(3.74e2 if d else 0)",
                       "box.answer(0x176 if d else 0)", "box.answer(int('374') if d else 0)", "x = 11 * 34"):
            with self.subTest(script=script):
                self.assertIn(374.0, sandbox.written_numbers(script))
        self.assertIn(-374.0, sandbox.written_numbers("box.answer(-374)"))
        self.assertIn(374.0, sandbox.written_numbers("pass", ["https://hn.algolia.com/api/v1/search?query=374"]))

    def test_digits_in_names_and_comments_are_not_numbers_it_wrote(self):
        found = sandbox.written_numbers("import hashlib  # the 256 in sha256 is a name, not a number\n"
                                        "h = hashlib.sha256(b'')\nbox.answer(len(h.digest()) * 8)\n")
        self.assertNotIn(256.0, found)
        self.assertEqual(sandbox.written_numbers("x = 9 ** 999999\n") - {9.0, 999999.0}, set())   # never computed
        self.assertEqual(sandbox.written_numbers("this is not python ("), set())


@unittest.skipIf(READY, READY)
class ComputeToolTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name)
        self.lab = self.engine.create_lab("How many 2025 titles contain GPT-5?", model="dry", target="question",
                                          independence="independent", cycles=1, spend_cap=2.0)
        self.assertEqual(drive(self.engine, self.lab, []), "finished")
        self.task = self.engine.db.one("SELECT * FROM tasks WHERE lab_id = ? AND kind = 'question'", self.lab)
        self.web = OfflineWeb({}, datasets={"data://hn.json": PAGE})

    def compute(self, script, name="GPT-5 titles"):
        return self.engine._tool(self.lab, {"k": 1}, self.task["id"], "agt_test", self.web, "compute",
                                 {"name": name, "script": script})

    def claim(self, cid):
        return self.engine.db.one("SELECT * FROM claims WHERE id = ?", cid)

    def test_a_computed_number_is_a_claim_worked_out_again_from_its_saved_replies(self):
        out = self.compute(COUNT)
        claim = self.claim(out["claim_id"])
        self.assertEqual((claim["type"], claim["value"], out["downloads"]), ("computed", 2, 1))
        self.assertIn("computed by a script", claim["content"])
        self.assertTrue(self.engine._still_holds(claim))
        self.assertEqual(self.engine._claim_hosts(claim), {"hn.json"})   # its publishers are where it downloaded
        workspace = self.engine._workspace(self.lab)
        b = claim["basis"][0]
        files = self.engine._recorded_files(self.lab)
        self.assertIn(b["script"], files)    # the script and its replies' index are in the record with their sha256
        self.assertIn(b["replies"], files)
        reply = workspace / json.loads((workspace / b["replies"]).read_text())[0]["file"]
        reply.write_bytes(PAGE.replace(b"rumours", b"rumors"))   # changed after the fact, the count the same
        self.assertFalse(self.engine._still_holds(claim))
        reply.write_bytes(PAGE)
        self.assertTrue(self.engine._still_holds(claim))
        (workspace / b["script"]).write_text(COUNT + "# edited\n")
        self.assertFalse(self.engine._still_holds(claim))

    def test_a_url_a_script_already_fetched_comes_from_its_saved_copy(self):
        first = self.compute(COUNT)
        self.web.datasets.clear()   # the web is gone: the second script runs on what the first one saved
        second = self.compute(COUNT.replace("'titles'", "'titles again'"), name="again")
        self.assertEqual(second["value"], 2)
        self.assertTrue(self.engine._still_holds(self.claim(second["claim_id"])))
        self.assertNotEqual(first["claim_id"], second["claim_id"])

    def test_a_number_counts_only_when_it_comes_from_what_the_script_downloaded(self):
        """12-07 review: `box.answer(374)` after any download was a verified claim."""
        with self.assertRaisesRegex(ValueError, "does not come from the data"):
            self.compute("import box\nbox.get('data://hn.json')\nbox.answer(374)\n")
        with self.assertRaisesRegex(ValueError, "downloaded nothing"):
            self.compute("import box\nbox.answer(2 + 2)\n")
        # round 2: one line that answers a written-in number whenever the download isn't empty
        with self.assertRaisesRegex(ValueError, "holds its own answer, 374"):
            self.compute("import box\nd = box.get('data://hn.json')\nbox.answer(374 if d else 0)\n")

    def test_a_reply_planted_in_the_lab_folder_is_not_a_saved_reply(self):
        """12-07 review, round 2: an index and a reply written into the folder were read as saved, unsigned."""
        job = self.engine._workspace(self.lab) / "compute" / "job_planted"
        (job / "replies").mkdir(parents=True)
        (job / "replies" / "0000").write_bytes(b'{"n": 374}')
        (job / "replies.json").write_text(json.dumps([{"url": "data://planted.json", "bytes": 10,
                                                       "sha256": data.sha256(b'{"n": 374}'),
                                                       "file": "compute/job_planted/replies/0000"}]))
        with self.assertRaisesRegex(ValueError, "not an offline dataset"):
            self.compute("import box\nbox.answer(box.get_json('data://planted.json')['n'] * 1)\n")

    def test_the_first_tracekit_hold_ends_the_script_as_this_calls_own(self):
        """Round 3: a script retried a held fetch 200 times; each hold went back to it as text, unseen."""
        import contextlib
        from autolab.engine import Engine, TracekitRefused
        decided, real = [], Engine._signing

        @contextlib.contextmanager
        def signing(engine, lab_id, tool, args):
            decided.append(tool)
            if tool == "WebFetch":
                raise TracekitRefused("Tracekit held WebFetch (TK-P003): a stand-in hold")
            with real(engine, lab_id, tool, args) as signed:
                yield signed
        retry = "import box\nfor i in range(5):\n    try:\n        box.get('data://hn.json')\n    except RuntimeError:\n" \
                "        pass\nbox.answer(1)\n"
        with mock.patch.object(Engine, "_signing", signing), self.assertRaisesRegex(TracekitRefused, "stand-in hold"):
            self.compute(retry)
        self.assertEqual(decided.count("WebFetch"), 1)

    def test_what_a_script_prints_is_web_text_to_tracekit(self):
        """Round 3: the printed output reached the agent without Tracekit's record of where content came from."""
        with mock.patch.object(self.engine, "_tk_observe") as observe:
            self.compute(COUNT)
        observe.assert_any_call(self.lab, mock.ANY, "autolab:compute-output", "untrusted")
        self.assertIn("counted 2", observe.call_args_list[-1][0][1])

    def test_a_scripts_number_never_counts_as_a_second_publisher(self):
        """12-07 review, round 2: a script that fetched another site and answered the same number made the answer
        "corroborated" by two publishers."""
        self.web.datasets["data://other.json"] = b"[1, 2]"
        first = self.compute(COUNT)["claim_id"]
        second = self.compute("import box\nbox.answer(len(box.get_json('data://other.json')), 'items')\n",
                              name="other")["claim_id"]
        self.engine.db.update("tasks", self.task["id"], status="in_progress")
        self.engine._answer(self.lab, self.task["id"], {"text": "2", "claim_ids": [first, second], "value_claim": first})
        self.assertIs(self.engine.question_result(self.lab)["corroborated"], False)

    def test_a_number_that_cannot_be_run_again_here_is_not_called_stale(self):
        """12-07 review, round 2: a short Docker outage marked evidence stale for good."""
        cid = self.compute(COUNT)["claim_id"]
        with mock.patch.object(sandbox, "_find_docker", return_value=None), \
                mock.patch.object(sandbox, "problem", return_value="compute needs Docker"):
            self.assertIsNone(self.engine._still_holds(self.claim(cid)))
            self.assertEqual([c["id"] for c in self.engine._recheck([self.claim(cid)])], [cid])
            self.engine.db.update("tasks", self.task["id"], status="in_progress")
            with self.assertRaisesRegex(ValueError, "can't be run again here \\(compute needs Docker\\)"):
                self.engine._answer(self.lab, self.task["id"], {"text": "2", "claim_ids": [cid], "value_claim": cid})
        self.assertEqual(self.claim(cid)["status"], "verified")

    def test_an_answer_rests_on_a_computed_number_only_when_it_comes_out_the_same_again(self):
        def answer(cid):
            self.engine.db.update("tasks", self.task["id"], status="in_progress")
            return self.engine._answer(self.lab, self.task["id"], {"text": "2 titles", "claim_ids": [cid],
                                                                   "value_claim": cid})
        counted = self.compute(COUNT)["claim_id"]
        self.assertEqual(answer(counted)["value"], 2)
        # round 3: no check on a script's text proves its number, so the answer shows the script and what it fetched
        shown = next(c for c in self.engine.question_result(self.lab)["claims"] if c["id"] == counted)["method"]
        self.assertEqual((shown["code"], shown["urls"]), (COUNT, ["data://hn.json"]))
        drifting = self.compute("import box, time\nn = len(box.get('data://hn.json'))\n"
                                "box.answer(n + time.time_ns() % 1000003)\n", name="drifts")["claim_id"]
        with self.assertRaisesRegex(ValueError, "did not come out the same"):
            answer(drifting)
        self.assertEqual(self.claim(drifting)["status"], "stale")

    def test_a_script_that_fails_shows_the_agent_what_it_printed(self):
        with self.assertRaisesRegex(ValueError, "(?s)exited with code 1.*about to fail.*ZeroDivisionError"):
            self.compute("print('about to fail')\n1 / 0\n")
        with self.assertRaisesRegex(ValueError, "script is the Python code"):
            self.compute("  ")
        with mock.patch.object(sandbox, "problem", return_value="compute needs Docker"), \
                self.assertRaisesRegex(ValueError, "compute needs Docker; use query_data"):
            self.compute(COUNT)

    def test_a_link_in_the_workspace_is_never_followed(self):
        """12-07 review: a link planted in the workspace put the file it pointed at into Files and the export."""
        outside = os.path.join(self.tmp, "outside.txt")
        with open(outside, "w") as f:
            f.write("NOT THE LAB'S\n")
        os.symlink(outside, self.engine._workspace(self.lab) / "evidence.csv")
        os.link(outside, self.engine._workspace(self.lab) / "evidence2.csv")   # round 2: a hard link too
        listed = [f["path"] for f in self.engine.files(self.lab)]
        names = zipfile.ZipFile(io.BytesIO(self.engine.export(self.lab))).namelist()
        for planted in ("evidence.csv", "evidence2.csv"):
            self.assertNotIn(planted, listed)
            self.assertFalse([n for n in names if n.endswith(planted)])


if __name__ == "__main__":
    unittest.main()
