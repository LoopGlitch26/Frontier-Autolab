import errno
import http.client
import http.server
import io
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from unittest import mock

from autolab import daemon
from autolab.daemon import make_server
from autolab.providers import ProviderError

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None


class DaemonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.server = make_server(port=0, data_dir=cls.tmp.name)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"localhost:{self.port}"}
        if body is not None:
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        conn.request(method, path, body=None if body is None else json.dumps(body), headers=h)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, data

    def test_lists_recorded_runs(self):
        status, body = self.request("GET", "/api/workspaces")
        self.assertEqual(status, 200)
        self.assertTrue(any(w["id"] == "run-004" for w in json.loads(body)))

    def test_serves_the_interface(self):
        status, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Frontier Autolab", body)

    def test_unknown_and_traversal_paths_are_not_found(self):
        for path in ("/api/workspaces/..%2Fharness", "/api/workspaces/run-001/eras/E99", "/ui/../daemon.py",
                     "/api/nothing", "/api/labs/lab_nope"):
            self.assertEqual(self.request("GET", path)[0], 404, path)

    def test_refuses_a_non_local_host(self):
        self.assertEqual(self.request("GET", "/api/labs", headers={"Host": "evil.example"})[0], 403)

    def test_refuses_a_cross_site_post_and_a_non_json_post(self):
        goal = {"goal": "x", "model": "dry"}
        self.assertEqual(self.request("POST", "/api/labs", goal, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/api/labs", goal, {"Content-Type": "text/plain"})[0], 415)

    def test_starts_a_dry_run_lab_and_streams_it(self):
        status, body = self.request("POST", "/api/labs", {"goal": "tools for dentists", "model": "dry",
                                                          "independence": "independent", "cycles": 1, "key": "t1"})
        self.assertEqual(status, 201)
        lab_id = json.loads(body)["id"]
        deadline = time.time() + 30
        while time.time() < deadline:
            lab = json.loads(self.request("GET", f"/api/labs/{lab_id}")[1])["lab"]
            if lab["status"] in ("review", "failed"):
                break
            time.sleep(0.05)
        self.assertEqual(lab["status"], "review")
        items = json.loads(self.request("GET", f"/api/labs/{lab_id}/timeline?last=500")[1])
        self.assertTrue(any(i["body"].get("title") == "Board decision" for i in items))
        files = [f["path"] for f in json.loads(self.request("GET", f"/api/labs/{lab_id}/files")[1])]
        self.assertIn("reports/final-report.md", files)
        status, body = self.request("GET", f"/api/labs/{lab_id}/files/reports/final-report.md")
        self.assertEqual(status, 200)
        self.assertIn("Final report", json.loads(body)["text"])
        for path in (f"/api/labs/{lab_id}/files/..%2F..%2Fautolab.db", f"/api/labs/{lab_id}/files/../sources"):
            self.assertEqual(self.request("GET", path)[0], 404, path)
        # a real test of the pick is recorded and only ever added to; a result outside the three is refused
        test = {"test": "Offer to 20 clinic owners", "result": "failed", "numbers": "2 of 20 replied"}
        self.assertEqual(self.request("POST", f"/api/labs/{lab_id}/tests", test)[0], 201)
        self.assertEqual(self.request("POST", f"/api/labs/{lab_id}/tests", {**test, "result": "great"})[0], 400)
        self.request("POST", f"/api/labs/{lab_id}/tests", {**test, "result": "passed", "numbers": "6 of 20 paid"})
        tests = json.loads(self.request("GET", f"/api/labs/{lab_id}")[1])["lab"]["tests"]
        self.assertEqual([(t["result"], t["numbers"]) for t in tests], [("failed", "2 of 20 replied"), ("passed", "6 of 20 paid")])
        # a file downloads as itself; nothing outside the workspace does
        status, data = self.request("GET", f"/api/labs/{lab_id}/download/reports/final-report.md")
        self.assertEqual(status, 200)
        self.assertIn(b"Final report", data)
        self.assertEqual(self.request("GET", f"/api/labs/{lab_id}/download/..%2F..%2Fautolab.db")[0], 404)
        # the whole lab exports as one zip: its files and the record of every row
        status, data = self.request("GET", f"/api/labs/{lab_id}/export")
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            record = json.loads(z.read(f"{lab_id}/record.json"))
        self.assertIn(f"{lab_id}/workspace/reports/final-report.md", names)
        self.assertEqual(record["lab"]["id"], lab_id)
        self.assertTrue(record["timeline"] and record["tasks"])
        # any agent answers a question after the run, on its own timeline
        agents = json.loads(self.request("GET", f"/api/labs/{lab_id}")[1])["agents"]
        cto = next(a for a in agents if a["role"] == "cto")
        self.assertEqual(self.request("POST", f"/api/labs/{lab_id}/chat", {"agent": cto["id"], "text": "Why this pick?"})[0], 202)
        self.assertEqual(self.request("POST", f"/api/labs/{lab_id}/chat", {"agent": "agt_nobody", "text": "hi"})[0], 400)
        deadline, reply = time.time() + 15, None
        while reply is None and time.time() < deadline:
            items = json.loads(self.request("GET", f"/api/labs/{lab_id}/timeline?agent={cto['id']}&last=50")[1])
            reply = next((i for i in items if i["body"].get("title") == "Reply"), None)
            time.sleep(0.05)
        self.assertIsNotNone(reply)
        self.assertIn("Why this pick?", reply["body"]["text"])
        self.assertEqual(next(a for a in json.loads(self.request("GET", f"/api/labs/{lab_id}")[1])["agents"]
                              if a["id"] == cto["id"])["state"], "closed")  # a finished lab's agent stays closed

    def test_a_saved_key_is_never_sent_back(self):
        secret = "sk-test-daemon-0123456789-SECRET"
        with mock.patch("autolab.daemon.list_models", side_effect=ProviderError("HTTP 401: invalid key")):
            status, body = self.request("POST", "/api/providers/openai", {"key": secret})
        self.assertEqual(status, 200)
        view = json.loads(body)
        self.assertEqual((view["key_hint"], view["check"]["ok"]), ("…CRET", False))
        for path in ("/api/providers", "/api/labs", "/api/roles"):
            self.assertNotIn(secret, self.request("GET", path)[1].decode(), path)
        self.assertNotIn(secret.encode(), body)

    def test_a_paid_provider_needs_prices_before_a_lab_can_spend(self):
        with mock.patch("autolab.daemon.list_models", return_value=["gpt-test"]):
            self.request("POST", "/api/providers/gemini", {"key": "gm-test-key"})
        status, body = self.request("POST", "/api/labs", {"goal": "x", "model": "gemini:gpt-test", "key": "p1"})
        self.assertEqual(status, 400)
        self.assertIn("prices", json.loads(body)["error"])
        status, _ = self.request("POST", "/api/providers/openai", {"base_url": "https://attacker.example/v1"})
        self.assertEqual(status, 400)

    def test_a_ready_providers_models_show_after_a_restart(self):
        """After a restart the daemon had no model list for Ollama until someone pressed Check connection."""
        with tempfile.TemporaryDirectory() as tmp:
            server = make_server(port=0, data_dir=tmp)  # a fresh daemon, as after a restart
            threading.Thread(target=server.serve_forever, daemon=True).start()
            port, self.port = self.port, server.server_address[1]
            try:
                with mock.patch("autolab.daemon.list_models", return_value=["qwen2.5:7b"]) as listing:
                    providers = {p["id"]: p for p in json.loads(self.request("GET", "/api/providers")[1])}
                    self.request("GET", "/api/providers")
            finally:
                self.port = port
                server.shutdown()
                server.server_close()
        self.assertEqual(providers["ollama"]["models"], ["qwen2.5:7b"])
        self.assertEqual([c.args[0] for c in listing.call_args_list].count("ollama"), 1)  # asked once, then cached

    def test_a_server_on_this_computer_needs_no_prices(self):
        """The custom endpoint asked for prices even for a model running locally, which looked like a paid service."""
        with mock.patch("autolab.daemon.list_models", return_value=["local-model"]):
            status, body = self.request("POST", "/api/providers/custom", {"base_url": "http://localhost:1234/v1"})
        view = json.loads(body)
        self.assertEqual((status, view["local"], view["ready"]), (200, True, True))
        with mock.patch("autolab.daemon.list_models", return_value=["hosted-model"]):
            view = json.loads(self.request("POST", "/api/providers/custom", {"base_url": "https://api.example.com/v1"})[1])
        self.assertFalse(view["local"])
        self.assertIn("prices", view["why"])

    def test_lists_every_provider_with_why_it_is_not_ready(self):
        providers = {p["id"]: p for p in json.loads(self.request("GET", "/api/providers")[1])}
        self.assertTrue({"anthropic", "openai", "gemini", "openrouter", "ollama", "custom", "claude-code"} <= set(providers))
        self.assertIn("claude-sonnet-5-5", providers["anthropic"]["models"])
        self.assertFalse(providers["anthropic"]["ready"])
        self.assertIn("Anthropic key", providers["anthropic"]["why"])

    def test_roles_can_be_edited_but_required_roles_stay_on(self):
        roles = json.loads(self.request("GET", "/api/roles")[1])
        for r in roles:
            if r["role"] in ("devrel", "ceo"):
                r["enabled"] = False
            if r["role"] == "cto":
                r["model"] = "opus"
        status, body = self.request("POST", "/api/roles", {"roles": roles})
        self.assertEqual(status, 200)
        saved = {r["role"]: r for r in json.loads(body)}
        self.assertFalse(saved["devrel"]["enabled"])
        self.assertTrue(saved["ceo"]["enabled"])
        self.assertEqual(saved["cto"]["model"], "opus")
        status, _ = self.request("POST", "/api/roles", {"roles": [r for r in roles if r["role"] != "red_team"]})
        self.assertEqual(status, 400)
        reset = {r["role"]: r for r in json.loads(self.request("POST", "/api/roles/reset", {})[1])}
        self.assertTrue(reset["devrel"]["enabled"])


@unittest.skipIf(fcntl is None, "no fcntl on Windows: one copy per folder isn't enforced there")
class ServeOnceTests(unittest.TestCase):
    """`autolab serve`: one copy per data folder, the port taken before any lab is touched, and a first line that says
    where it runs. An agent following docs/agent-install.md read 200 from another program on the port while its own
    server had died there, and the fallback it was given would have started a second copy on the same labs."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = pathlib.Path(tmp.name)
        env = mock.patch.dict(os.environ, {"AUTOLAB_HOME": tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def refused(self, port=0):
        """serve() stopped before it built a server; its message."""
        with mock.patch("autolab.daemon.make_server", side_effect=AssertionError("started a second copy")) as made, \
                self.assertRaises(SystemExit) as stop:
            daemon.serve(port=port)
        made.assert_not_called()
        return str(stop.exception)

    def test_a_second_copy_on_the_same_data_stops_before_the_labs(self):
        folder = os.open(self.data, os.O_RDONLY)
        self.addCleanup(os.close, folder)
        fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)  # the first copy
        (self.data / "serving.txt").write_text("http://127.0.0.1:7341 (pid 4242)\n")
        said = self.refused()
        self.assertIn("already running", said)
        self.assertIn("http://127.0.0.1:7341 (pid 4242)", said)
        (self.data / "serving.txt").unlink()  # removing the note lifts nothing: the lock is on the folder
        self.assertIn("already running", self.refused())

    def test_a_copy_that_ended_leaves_no_address_for_the_next(self):
        (self.data / "serving.txt").write_text("http://127.0.0.1:7341 (pid 4242)\n")  # left by a copy that ended
        seen = []

        def starting(*args, **kwargs):  # what a second copy would read while this one starts
            seen.append((self.data / "serving.txt").read_text())
            raise KeyboardInterrupt
        with mock.patch("autolab.daemon.make_server", side_effect=starting), self.assertRaises(KeyboardInterrupt):
            daemon.serve(port=0)
        self.assertEqual(seen, [""])

    def test_a_folder_that_can_t_be_locked_still_starts(self):
        """Only "another copy holds it" refuses; a filesystem without locks (ENOTSUP) runs as before."""
        with mock.patch("autolab.store.fcntl.flock", side_effect=OSError(errno.ENOTSUP, "not supported")), \
                mock.patch("autolab.daemon.make_server", side_effect=KeyboardInterrupt) as made:
            with self.assertRaises(KeyboardInterrupt):
                daemon.serve(port=0)
        made.assert_called_once()

    def test_an_older_copy_on_the_port_is_named_not_joined(self):
        """Frontier Autolab before 0.2.1 took no lock: told "another program", an agent would start a second copy on
        the next port, on the same labs."""
        page = b"<!doctype html><html><head><title>Frontier Autolab</title></head></html>"

        class Old(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(page)

            def log_message(self, *args):
                pass
        old = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Old)
        threading.Thread(target=old.serve_forever, daemon=True).start()
        self.addCleanup(old.server_close)
        self.addCleanup(old.shutdown)
        port = old.server_address[1]
        with mock.patch("autolab.daemon.Engine") as engine, self.assertRaises(SystemExit) as stop:
            daemon.serve(port=port)
        engine.assert_not_called()
        self.assertIn(f"Frontier Autolab is already running at http://127.0.0.1:{port}", str(stop.exception))

    def test_a_program_that_doesn_t_speak_http_on_the_port_is_another_program(self):
        """An SSH banner on the port crashed serve (BadStatusLine) instead of naming the port."""
        other = socket.socket()
        self.addCleanup(other.close)
        other.bind(("127.0.0.1", 0))
        other.listen()
        port = other.getsockname()[1]

        def banner():
            conn, _ = other.accept()
            conn.sendall(b"SSH-2.0-OpenSSH_9.6\r\n")
            conn.close()
        threading.Thread(target=banner, daemon=True).start()
        with mock.patch("autolab.daemon.Engine") as engine, self.assertRaises(SystemExit) as stop:
            daemon.serve(port=port)
        engine.assert_not_called()
        self.assertIn(f"Port {port} is in use by another program", str(stop.exception))

    def test_a_port_another_program_holds_stops_before_the_labs(self):
        other = socket.socket()
        self.addCleanup(other.close)
        other.bind(("127.0.0.1", 0))
        other.listen()
        port = other.getsockname()[1]
        with mock.patch("autolab.daemon.Engine") as engine, self.assertRaises(SystemExit) as stop:
            daemon.serve(port=port)
        engine.assert_not_called()
        self.assertIn(f"Port {port} is in use", str(stop.exception))

    def test_its_first_line_reaches_a_log_file_and_a_second_copy_is_told_where_it_runs(self):
        argv = [sys.executable, "-m", "autolab", "serve", "--port", "0"]
        env = {**os.environ, "HOME": str(self.data), "TRACEKIT_NOTIFY": "0", "TRACEKIT_VIEW_LINKS": "0"}
        root = pathlib.Path(__file__).resolve().parent.parent
        log = self.data / "serve.log"
        with open(log, "w") as out:
            first = subprocess.Popen(argv, stdout=out, stderr=subprocess.STDOUT, env=env, cwd=root)
        self.addCleanup(first.wait, 10)
        self.addCleanup(first.terminate)
        deadline = time.time() + 30
        while "Frontier Autolab on" not in log.read_text() and time.time() < deadline:
            time.sleep(0.1)
        line = log.read_text()
        self.assertRegex(line, rf"^Frontier Autolab on http://127\.0\.0\.1:\d+ \(pid {first.pid}\); Ctrl\+C to stop")
        second = subprocess.run(argv, capture_output=True, text=True, env=env, cwd=root, timeout=30)
        self.assertEqual(second.returncode, 1)
        self.assertIn(line.split(" on ", 1)[1].split(";")[0], second.stderr)


if __name__ == "__main__":
    unittest.main()
