"""The lab's terminal: shell commands run in the lab's folder and are kept in the record; lab commands answer from the
record; a secret never reaches a command; a page elsewhere can't run one."""
import json
import os
import pathlib
import tempfile
import threading
import unittest
from unittest import mock

from autolab import engine as engine_mod
from autolab.daemon import make_server
from autolab.db import DB, Bus
from autolab.engine import Engine
from autolab.providers import Mock
from tests import test_daemon  # the module, so its test class isn't collected and run twice from here
from tests.test_long_runs import drive


class TerminalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = Engine(DB(f"{tmp.name}/t.db"), Bus(), tmp.name, providers={"mock": lambda m: Mock()})
        self.lab = self.engine.create_lab("bookkeeping for small clinics", model="dry", independence="independent",
                                          cycles=1, target="validate")
        drive(self.engine, self.lab, [])
        self.root = pathlib.Path(self.engine.data) / "labs" / self.lab / "workspace"

    def test_a_command_runs_in_the_lab_folder_and_is_kept_in_the_record(self):
        out = self.engine.terminal(self.lab, "pwd && ls")
        self.assertEqual(out["code"], 0)
        self.assertEqual(pathlib.Path(out["out"].splitlines()[0]).resolve(), self.root.resolve())
        self.assertIn("contract.md", out["out"])
        history = self.engine.terminal_history(self.lab)
        self.assertEqual(history[-1]["cmd"], "pwd && ls")
        self.assertIsNone(self.engine.db.check_record(self.lab))  # kept in the chain, which still holds

    def test_a_failing_command_reports_its_exit_code_and_error(self):
        out = self.engine.terminal(self.lab, "ls no-such-file")
        self.assertNotEqual(out["code"], 0)
        self.assertIn("no-such-file", out["err"])

    def test_a_command_never_sees_a_secret(self):
        with mock.patch.dict(os.environ, {"MY_API_TOKEN": "tok-123", "STRIPE_SECRET_KEY": "sk-9", "PLAIN_SETTING": "seen"}):
            out = self.engine.terminal(self.lab, "env")["out"]
        self.assertNotIn("tok-123", out)
        self.assertNotIn("sk-9", out)
        self.assertIn("PLAIN_SETTING=seen", out)

    def test_a_command_that_runs_too_long_is_stopped(self):
        with mock.patch.object(engine_mod, "TERMINAL_TIMEOUT", 1):
            out = self.engine.terminal(self.lab, "sleep 5")
        self.assertIsNone(out["code"])
        self.assertIn("Stopped after 1 s", out["err"])

    def test_verify_tells_a_file_the_lab_wrote_from_one_changed_since(self):
        ok = self.engine.terminal(self.lab, "/verify contract.md")
        self.assertEqual(ok["code"], 0)
        self.assertIn("exactly what the lab wrote", ok["out"])
        self.engine.terminal(self.lab, "echo edited >> contract.md")
        changed = self.engine.terminal(self.lab, "/verify contract.md")
        self.assertEqual(changed["code"], 1)
        self.assertIn("CHANGED since the lab wrote it", changed["err"])
        self.assertIn("echo edited >> contract.md", [h["cmd"] for h in self.engine.terminal_history(self.lab)])
        self.engine.terminal(self.lab, "echo mine > mine.txt")
        self.assertIn("never wrote this file", self.engine.terminal(self.lab, "/verify mine.txt")["err"])
        self.assertIn("not in the lab's folder", self.engine.terminal(self.lab, "/verify nothing.md")["err"])

    def test_lab_commands_answer_from_the_lab(self):
        self.assertIn("/verify <path>", self.engine.terminal(self.lab, "/help")["out"])
        self.assertIn("best bet", self.engine.terminal(self.lab, "/status")["out"])
        self.assertIn("entries, intact", self.engine.terminal(self.lab, "/record")["out"])
        self.assertIn("proven", self.engine.terminal(self.lab, "/claims")["out"])
        self.assertIn("contract.md", self.engine.terminal(self.lab, "/files")["out"])
        self.assertEqual(self.engine.terminal(self.lab, "/nonsense")["code"], 127)
        self.assertIn("not running", self.engine.terminal(self.lab, "/stop")["err"])

    def test_ask_goes_to_the_role_as_its_chat_would(self):
        with mock.patch.object(self.engine, "chat") as chat:
            out = self.engine.terminal(self.lab, "/ask ceo what is the riskiest assumption?")
        ceo = self.engine._agent(self.lab, "ceo")
        chat.assert_called_once_with(self.lab, ceo["id"], "what is the riskiest assumption?")
        self.assertIn("Asked the CEO", out["out"])
        self.assertIn("roles:", self.engine.terminal(self.lab, "/ask nobody hi")["err"])

    def test_record_changed_by_hand_is_reported(self):
        self.engine.db.execute("UPDATE record SET data = ? WHERE lab_id = ? AND seq = 0", json.dumps({"forged": 1}), self.lab)
        out = self.engine.terminal(self.lab, "/record")
        self.assertEqual(out["code"], 1)
        self.assertIn("not as it was written", out["err"])


class TerminalOverHttpTests(unittest.TestCase):
    request = test_daemon.DaemonTests.request

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.server = make_server(port=0, data_dir=tmp.name)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def test_only_this_machine_s_own_page_can_run_a_command(self):
        status, body = self.request("POST", "/api/labs", {"goal": "tools for dentists", "model": "dry",
                                                          "independence": "independent", "cycles": 1, "key": "term"})
        lab_id = json.loads(body)["id"]
        path = f"/api/labs/{lab_id}/terminal"
        status, body = self.request("POST", path, {"cmd": "echo hello"})
        self.assertEqual((status, json.loads(body)["out"]), (200, "hello\n"))
        self.assertEqual(self.request("POST", path, {"cmd": "echo evil"}, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request("POST", path, {"cmd": "echo evil"}, {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("POST", path, {"cmd": "echo evil"}, {"Host": "evil.example"})[0], 403)
        status, body = self.request("GET", path)
        self.assertEqual([h["cmd"] for h in json.loads(body)], ["echo hello"])


if __name__ == "__main__":
    unittest.main()
