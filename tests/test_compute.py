import subprocess
import tempfile
import unittest
from pathlib import Path

from autolab import compute


class StandIn:
    """Plays ssh and scp: records each command and answers like a remote machine would."""

    def __init__(self, fail_on=None, test_output="Ran 3 tests in 0.01s\n\nOK\n"):
        self.calls, self.fail_on, self.test_output = [], fail_on, test_output

    def __call__(self, cmd, capture_output, text, timeout, **kw):
        self.calls.append(cmd)
        if cmd[0] == self.fail_on:
            return subprocess.CompletedProcess(cmd, 1, "", f"{cmd[0]} failed")
        if cmd[0] == "ssh" and "unittest" in cmd[-1]:
            return subprocess.CompletedProcess(cmd, 0 if "OK" in self.test_output else 1, "", self.test_output)
        return subprocess.CompletedProcess(cmd, 0, "", "")


class ComputeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        tests = Path(self.tmp.name) / "code" / "tests"
        tests.mkdir(parents=True)
        (tests / "__init__.py").write_text("")
        (tests / "test_x.py").write_text("import unittest\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n")
        self.code = Path(self.tmp.name) / "code"

    def tearDown(self):
        self.tmp.cleanup()

    def test_ssh_copies_runs_and_always_removes_its_copy(self):
        ssh = StandIn()
        out = compute.run_tests_elsewhere(self.code, "ssh:me@gpu-box:2222", "lab_ABC1", runner=ssh)
        self.assertEqual([c[0] for c in ssh.calls], ["scp", "ssh", "ssh"])
        self.assertIn("BatchMode=yes", ssh.calls[0])  # never prompts for a password
        self.assertIn("2222", ssh.calls[0])
        self.assertEqual(ssh.calls[-1][-1], "rm -rf autolab-lab-abc1 autolab-lab-abc1.tar")
        self.assertEqual((out["ran"], out["passed"], out["where"]), (3, True, "me@gpu-box:2222 over SSH"))

    def test_ssh_removes_its_copy_even_when_a_step_fails(self):
        ssh = StandIn(fail_on="scp")
        out = compute.run_tests_elsewhere(self.code, "ssh:me@gpu-box", "lab_1", runner=ssh)
        self.assertFalse(out["passed"])
        self.assertIn("rm -rf", ssh.calls[-1][-1])

    def test_your_own_command_runs_with_the_code_folder_filled_in(self):
        out = compute.run_tests_elsewhere(self.code, "command:python3 -B -m unittest discover -s {dir}/tests -t {dir}", "lab_1")
        self.assertEqual((out["ran"], out["passed"], out["where"]), (1, True, "your own command"))

    def test_a_folder_name_cannot_add_words_to_your_command(self):
        seen = []
        compute.run_tests_elsewhere(Path("/tmp/a b; rm -rf ~"), "command:echo {dir}", "lab_1",
                                    runner=lambda cmd, **kw: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""))
        self.assertEqual(seen[0], ["echo", "/tmp/a b; rm -rf ~"])

    def test_only_well_formed_targets_are_accepted(self):
        for bad in ("ssh:not a host", "ssh:me@host;reboot", "command:echo hi", "aws:anything", "sfcompute:cpu-2"):
            with self.assertRaises(ValueError, msg=bad):
                compute.check_compute(bad)
        self.assertEqual(compute.check_compute("ssh:me@10.0.0.5"), "ssh:me@10.0.0.5")

    def test_settings_offer_your_own_machine_and_command(self):
        compute.save_settings(self.tmp.name, ssh="me@gpu-box", command="docker run --rm -v {dir}:/app img test")
        ids = [c["id"] for c in compute.choices(self.tmp.name)]
        self.assertEqual(ids, ["local", "ssh:me@gpu-box", "command:docker run --rm -v {dir}:/app img test"])
        with self.assertRaisesRegex(ValueError, "should look like you@your-machine"):
            compute.save_settings(self.tmp.name, ssh="me@host && reboot")
        with self.assertRaisesRegex(ValueError, "needs {dir}"):
            compute.save_settings(self.tmp.name, command="make test")
        self.assertEqual(compute.load_settings(self.tmp.name)["ssh"], "me@gpu-box")  # a refused save keeps the last one


if __name__ == "__main__":
    unittest.main()
