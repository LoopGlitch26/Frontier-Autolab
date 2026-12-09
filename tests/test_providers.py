import io
import ipaddress
import json
import os
import pathlib
import re
import socket
import stat
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from autolab.keys import KeyStore
from autolab.providers import AnthropicAPI, ClaudeCode, Mock, OpenAICompatible, ProviderError, UsageLimit
from autolab.web import FollowPermanentRedirects, LiveWeb, check_public, is_public, page_text, sendable, title_of

REPO = pathlib.Path(__file__).resolve().parent.parent



def as_public():
    """A stand-in for a public server: both address checks pass this computer's test servers."""
    return mock.patch.multiple("autolab.web", check_public=lambda url: url, public_address=lambda host, port: host)


class ClaudeCodeTests(unittest.TestCase):
    def test_a_stopped_call_says_why(self):
        """12-05: a run failed with "Claude Code stopped: success"; the message that said why was thrown away."""
        out = {"type": "result", "subtype": "success", "is_error": True,
               "result": "You've hit your weekly limit · resets Dec 8 at 10:30pm"}
        done = mock.Mock(returncode=1, stdout=json.dumps(out), stderr="")
        with mock.patch("autolab.providers.subprocess.run", return_value=done):
            with self.assertRaisesRegex(UsageLimit, "weekly limit · resets Dec 8"):  # a plan's limit, its own kind
                ClaudeCode("claude-sonnet-5-5").complete("system", "prompt", 0.5)

    def test_a_call_that_hangs_may_be_tried_again_and_a_working_session_may_not(self):
        """12-07: a call hung 600 s and its question went unanswered, because a timeout was never tried again."""
        hang = subprocess.TimeoutExpired("claude", 600)
        with mock.patch("autolab.providers.subprocess.run", side_effect=hang):
            with self.assertRaises(ProviderError) as e:
                ClaudeCode("claude-sonnet-5-5").complete("system", "prompt", 0.5)
            self.assertEqual((e.exception.again, e.exception.timed_out), (True, True))
            with self.assertRaises(ProviderError) as e:
                ClaudeCode("claude-sonnet-5-5").work("system", "task", REPO, 2.0)
            self.assertEqual((e.exception.again, e.exception.timed_out), (False, True))

    def test_each_calls_token_counts_are_kept(self):
        """12-04: one research turn ran 578 s and most of a bet's $1.92, and the token counts that would say why were
        thrown away."""
        out = {"result": "{}", "total_cost_usd": 1.6, "duration_ms": 577800,
               "usage": {"output_tokens": 61000, "cache_read_input_tokens": 9000}}
        done = mock.Mock(returncode=0, stdout=json.dumps(out), stderr="")
        provider = ClaudeCode("claude-sonnet-5-5")
        with mock.patch("autolab.providers.subprocess.run", return_value=done):
            provider.complete("system", "prompt", 0.5)
        self.assertEqual(provider.last_usage, {"output_tokens": 61000, "cache_read_input_tokens": 9000, "duration_ms": 577800})

    def test_one_reply_can_write_only_what_its_budget_pays_for(self):
        """12-07: Claude Code checks its budget between turns, and twice one runaway reply wrote about 128,000 tokens,
        $1.29 on a $1.00 cap. Each call now tells it the most a reply may write."""
        sonnet = ClaudeCode("claude-sonnet-5-5")   # $2 in, $10 out a million tokens
        self.assertEqual(sonnet.output_tokens("short prompt", 0.50), 16_000)   # MAX_REPLY
        self.assertEqual(sonnet.output_tokens("", 0.05), 5_000)                # what $0.05 buys at $10 a million
        self.assertEqual(sonnet.output_tokens("x" * 300_000, 0.05), 1_000)     # the prompt alone takes the budget
        # 12-09 review: text in other scripts is more tokens per character, and an unknown model is priced the dearest
        self.assertLess(sonnet.output_tokens("数" * 30_000, 0.10), sonnet.output_tokens("x" * 30_000, 0.10))
        self.assertEqual(ClaudeCode("some-new-model").output_tokens("", 0.05), 1_000)   # $50 a million out
        done = mock.Mock(returncode=0, stdout=json.dumps({"result": "{}", "total_cost_usd": 0.01}), stderr="")
        with mock.patch("autolab.providers.subprocess.run", return_value=done) as run:
            sonnet.complete("system", "prompt", 0.05)
            self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_CODE_MAX_OUTPUT_TOKENS"], "4998")
            sonnet.work("system", "task", REPO, 2.0)
            self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_CODE_MAX_OUTPUT_TOKENS"], "16000")
            sonnet.work("system", "task", REPO, 0.03)   # a working session with 3 cents left: under 3,000 tokens
            self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_CODE_MAX_OUTPUT_TOKENS"], "2998")
        api = AnthropicAPI("claude-sonnet-5-5", mock.Mock(settings=lambda pid: {"key": "k", "base_url": "https://x"}))
        with mock.patch("autolab.providers._request", return_value={"content": [], "usage": {}}) as request:
            api.complete("system", "prompt", 0.05)
        self.assertEqual(request.call_args.args[2]["max_tokens"], 4998)   # the API is told the same bound

    def test_agents_run_without_the_persons_claude_md_and_outside_the_repo(self):
        done = mock.Mock(returncode=0, stdout=json.dumps({"result": "{}", "total_cost_usd": 0.01}), stderr="")
        with mock.patch("autolab.providers.subprocess.run", return_value=done) as run:
            text, cost = ClaudeCode("claude-sonnet-5-5").complete("system", "prompt", 0.5)
        kwargs = run.call_args.kwargs
        self.assertEqual(kwargs["env"]["CLAUDE_CODE_DISABLE_CLAUDE_MDS"], "1")
        self.assertNotEqual(pathlib.Path(kwargs["cwd"]).resolve(), REPO)
        self.assertNotIn(str(REPO), str(pathlib.Path(kwargs["cwd"]).resolve()))
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")  # no tools: the agent can only answer
        self.assertNotIn("--safe-mode", cmd)  # hooks stay on, so a recorder still sees the call
        self.assertEqual((text, cost), ("{}", 0.01))


SECRET = "sk-test-0123456789abcdef-SECRET"


class KeyStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = KeyStore(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_saved_key_is_private_and_never_shown(self):
        self.store.update("openai", key=SECRET)
        mode = stat.S_IMODE(os.stat(self.store.path).st_mode)
        self.assertEqual(mode, 0o600)
        view = self.store.public("openai")
        self.assertNotIn(SECRET, json.dumps(view))
        self.assertEqual(view["key_hint"], "…CRET")
        self.assertEqual(self.store.settings("openai")["key"], SECRET)
        self.store.update("openai", forget=True)
        self.assertIsNone(self.store.settings("openai")["key"])

    def test_a_built_in_provider_keeps_its_own_address(self):
        with self.assertRaisesRegex(ValueError, "fixed"):
            self.store.update("openai", base_url="https://attacker.example/v1")
        self.store.update("custom", base_url="http://127.0.0.1:9999/v1/")
        self.assertEqual(self.store.settings("custom")["base_url"], "http://127.0.0.1:9999/v1")

    def test_a_key_from_the_environment_counts(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": SECRET}):
            self.assertEqual(self.store.public("openai")["source"], "environment")

    def test_a_key_with_spaces_is_refused(self):
        with self.assertRaises(ValueError):
            self.store.update("openai", key="two words")


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class AnthropicAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = KeyStore(self.tmp.name)
        self.store.update("anthropic", key=SECRET)

    def tearDown(self):
        self.tmp.cleanup()

    def reply(self, body):
        return FakeResponse(json.dumps(body).encode())

    def test_a_call_sends_the_documented_request_and_prices_the_reply(self):
        out = {"model": "claude-sonnet-5-5", "stop_reason": "end_turn",
               "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": '{"ok": true}'}],
               "usage": {"input_tokens": 1000, "output_tokens": 500}}
        with mock.patch("autolab.providers.urllib.request.urlopen", return_value=self.reply(out)) as urlopen:
            text, cost = AnthropicAPI("claude-sonnet-5-5", self.store).complete("system", "prompt", 1.0)
        req = urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(req.get_header("X-api-key"), SECRET)
        self.assertEqual(req.get_header("Anthropic-version"), "2026-10-21")
        body = json.loads(req.data)
        self.assertEqual((body["model"], body["fallbacks"]), ("claude-sonnet-5-5", "default"))
        self.assertNotIn("temperature", body)
        self.assertEqual(text, '{"ok": true}')
        self.assertAlmostEqual(cost, (1000 * 2.00 + 500 * 10.00) / 1e6)

    def test_a_refusal_is_an_error_not_an_answer(self):
        out = {"model": "claude-sonnet-5-5", "stop_reason": "refusal", "stop_details": {"category": "cyber"},
               "content": [], "usage": {}}
        with mock.patch("autolab.providers.urllib.request.urlopen", return_value=self.reply(out)):
            with self.assertRaisesRegex(ProviderError, "declined.*cyber"):
                AnthropicAPI("claude-sonnet-5-5", self.store).complete("s", "p", 1.0)

    def test_an_error_never_carries_the_key(self):
        err = urllib.error.HTTPError("https://api.anthropic.com/v1/messages", 401, "Unauthorized", {},
                                     io.BytesIO(json.dumps({"error": {"message": f"invalid key {SECRET}"}}).encode()))
        with mock.patch("autolab.providers.urllib.request.urlopen", side_effect=err):
            with self.assertRaises(ProviderError) as ctx:
                AnthropicAPI("claude-sonnet-5-5", self.store).complete("s", "p", 1.0)
        self.assertIn("401", str(ctx.exception))
        self.assertNotIn(SECRET, str(ctx.exception))

    def test_search_reads_the_web_search_results_and_charges_the_search(self):
        out = {"model": "claude-sonnet-5-5", "stop_reason": "end_turn", "content": [
            {"type": "server_tool_use", "name": "web_search"},
            {"type": "web_search_tool_result", "content": [
                {"type": "web_search_result", "url": "https://example.org/a", "title": "A"},
                {"type": "web_search_result", "url": "file:///etc/passwd", "title": "no"}]}],
            "usage": {"input_tokens": 0, "output_tokens": 0, "server_tool_use": {"web_search_requests": 1}}}
        with mock.patch("autolab.providers.urllib.request.urlopen", return_value=self.reply(out)) as urlopen:
            hits, cost = AnthropicAPI("claude-sonnet-5-5", self.store).search("dental billing")
        body = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(body["tools"][0]["type"], "web_search_20260209")
        self.assertEqual([h["url"] for h in hits], ["https://example.org/a"])
        self.assertAlmostEqual(cost, 0.01)


class OpenAICompatibleTests(unittest.TestCase):
    def test_a_call_reaches_the_endpoint_with_the_key_and_is_priced(self):
        seen = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen["path"], seen["auth"] = self.path, self.headers.get("Authorization")
                seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                body = json.dumps({"choices": [{"message": {"content": '{"ok": true}'}}],
                                   "usage": {"prompt_tokens": 2000, "completion_tokens": 1000}}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory() as tmp:
            store = KeyStore(tmp)
            store.update("custom", key=SECRET, base_url=f"http://127.0.0.1:{server.server_address[1]}/v1",
                         price_in=1.0, price_out=4.0)
            try:
                text, cost = OpenAICompatible("custom", "some-model", store).complete("system", "prompt", 1.0)
            finally:
                server.shutdown()
                server.server_close()
        self.assertEqual(seen["path"], "/v1/chat/completions")
        self.assertEqual(seen["auth"], f"Bearer {SECRET}")
        self.assertEqual(seen["body"]["response_format"], {"type": "json_object"})
        self.assertEqual([m["role"] for m in seen["body"]["messages"]], ["system", "user"])
        self.assertEqual(text, '{"ok": true}')
        self.assertAlmostEqual(cost, (2000 * 1.0 + 1000 * 4.0) / 1e6)


class JSONModeTests(unittest.TestCase):
    def test_an_endpoint_without_json_mode_is_asked_again_without_it(self):
        bodies = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                bodies.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                if "response_format" in bodies[-1]:
                    status, body = 400, {"error": {"message": "Unknown parameter: response_format"}}
                else:
                    status, body = 200, {"choices": [{"message": {"content": "{}"}}], "usage": {}}
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory() as tmp:
            store = KeyStore(tmp)
            store.update("ollama", base_url=f"http://127.0.0.1:{server.server_address[1]}/v1")
            try:
                text, _ = OpenAICompatible("ollama", "m", store).complete("s", "p", 1.0)
            finally:
                server.shutdown()
                server.server_close()
        self.assertEqual(text, "{}")
        self.assertEqual(["response_format" in b for b in bodies], [True, False])


class FetchTests(unittest.TestCase):
    def test_a_page_that_moved_for_good_is_followed(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/old":
                    self.send_response(308)
                    self.send_header("Location", "/new")
                    self.end_headers()
                    return
                body = b"<html><title>Moved here</title><p>Clinics pay $300 a month.</p></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with self.assertRaisesRegex(ValueError, "not a public internet address"):  # the guard, as shipped
                LiveWeb().fetch(f"http://127.0.0.1:{server.server_address[1]}/old")
            with as_public():  # a stand-in for a public server
                title, text = LiveWeb().fetch(f"http://127.0.0.1:{server.server_address[1]}/old")
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(title, "Moved here")
        self.assertIn("Clinics pay $300 a month.", text)

    def test_a_dataset_is_read_whole_up_to_its_limit_and_a_bad_address_is_a_fixable_error(self):
        agents, paths = [], []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                agents.append(self.headers.get("User-Agent"))
                paths.append(self.path)
                body = b"state,kind\nTX,pharmacy\nCA,clinic\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/csv")
                self.send_header("Content-Length", str(len(body) + (50 if self.path == "/short" else 0)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with as_public():  # a stand-in for a public server
                raw, kind = LiveWeb().get_data(f"{base}/firms.csv")
                with self.assertRaisesRegex(ValueError, "over 0 MB"):
                    LiveWeb().get_data(f"{base}/firms.csv", limit=10)
                for read in (LiveWeb().get_data, LiveWeb().fetch):  # before 12-04 this ended the agent's whole bet
                    with self.assertRaisesRegex(ValueError, "could not read .*IncompleteRead"):
                        read(f"{base}/short")
                LiveWeb().fetch(f"{base}/wiki/Bücher?q=Café#:~:text=clinic costs")  # sent as a browser sends it
            for read in (LiveWeb().get_data, LiveWeb().fetch):
                with self.assertRaisesRegex(ValueError, "URL-encode them"):
                    read('https://93.184.215.14/search?q=area["name"="New York"]')
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(paths[-1], "/wiki/B%C3%BCcher?q=Caf%C3%A9")
        self.assertEqual(sendable("https://93.184.215.14/x.csv#:~:text=clinic costs"), "https://93.184.215.14/x.csv")
        self.assertEqual((raw, kind), (b"state,kind\nTX,pharmacy\nCA,clinic\n", "text/csv"))
        self.assertTrue(agents[0].startswith("FrontierAutolab/"))  # Overpass refuses a browser-style agent

    def test_a_server_that_sends_slowly_cannot_hold_a_bet(self):
        """12-04 review: the timeout covered each socket read, so a few bytes at a time held a read for ever."""
        class Drip(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                if self.path == "/stated":  # a stated length ends in an error when cut; without one it looks whole
                    self.send_header("Content-Length", "400")
                self.end_headers()
                try:
                    for _ in range(100):
                        self.wfile.write(b"7,8\n")
                        self.wfile.flush()
                        time.sleep(0.2)
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Drip)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        start = time.monotonic()
        try:
            with as_public():
                with self.assertRaisesRegex(ValueError, "took longer than 1 seconds"):
                    LiveWeb()._read(f"http://127.0.0.1:{server.server_address[1]}/", {}, 1, 10_000)
        finally:
            server.shutdown()
            server.server_close()
        self.assertLess(time.monotonic() - start, 4)

    def test_a_server_that_sends_its_headers_slowly_cannot_hold_a_bet(self):
        """12-04 review, round 2: the body had a deadline, but reading the headers did not."""
        class SlowHeaders(BaseHTTPRequestHandler):
            def do_GET(self):
                try:
                    self.wfile.write(b"HTTP/1.1 200 OK\r\n")
                    for _ in range(100):
                        self.wfile.write(b"X-Slow: 1\r\n")
                        self.wfile.flush()
                        time.sleep(0.2)
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), SlowHeaders)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        start = time.monotonic()
        try:
            with as_public():
                for path in ("/stated", "/unstated"):
                    with self.assertRaisesRegex(ValueError, "took longer than 1 seconds", msg=path):
                        LiveWeb()._read(f"http://127.0.0.1:{server.server_address[1]}{path}", {}, 1, 10_000)
        finally:
            server.shutdown()
            server.server_close()
        self.assertLess(time.monotonic() - start, 6)

    def test_a_connection_goes_only_to_the_address_the_check_approved_and_within_the_time(self):
        """12-04 review, round 3: a name with five silent addresses held a 1-second read for 5 seconds, since each
        address was tried with the full timeout before the watchdog had a socket to close. Connecting only to the
        approved address also means a name that changes its answer after the check (DNS rebinding) is not followed."""
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.headers.get("Host"))
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_address[1]
        try:
            # the check approves 127.0.0.1 for a name nobody can resolve; the read must go there and only there
            with mock.patch.multiple("autolab.web", check_public=lambda url: url,
                                     public_address=lambda host, port: "127.0.0.1"):
                raw, _ = LiveWeb()._read(f"http://approved.invalid:{port}/", {}, 5, 100)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual((raw, seen), (b"ok", [f"approved.invalid:{port}"]))

        silent = socket.socket()  # a listener that never accepts: once its queue is full, connects just wait
        silent.bind(("127.0.0.1", 0))
        silent.listen(0)
        fillers = []
        try:
            for _ in range(4):
                f = socket.socket()
                f.setblocking(False)
                f.connect_ex(silent.getsockname())
                fillers.append(f)
            five = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", silent.getsockname())] * 5
            start = time.monotonic()
            with mock.patch("autolab.web.check_public", lambda url: url), \
                    mock.patch("autolab.web.is_public", lambda ip: True), \
                    mock.patch("autolab.web.socket.getaddrinfo", lambda *a, **k: five):
                with self.assertRaises((ValueError, OSError)):  # the tool loop reports both
                    LiveWeb()._read(f"http://five.invalid:{silent.getsockname()[1]}/", {}, 1, 100)
            self.assertLess(time.monotonic() - start, 2.5)
        finally:
            for f in fillers:
                f.close()
            silent.close()

    def test_hostile_pages_are_read_in_linear_time_and_menus_still_dropped(self):
        crafted = ("<script>" * 250_000, "<title>" * 250_000, "<" * 2_000_000, "<nav " * 400_000, "<'" * 1_000_000,
                   "<a '" + "<a " * 600_000 + "'", '<a "x"' * 300_000, '<form "' * 300_000, "<title " + '"' * 2_000_000)
        for raw in crafted:
            start = time.monotonic()
            page_text(raw), title_of(raw)
            self.assertLess(time.monotonic() - start, 2.0, raw[:20])
        page = ("<html><head><TITLE>Clinic costs</TITLE><style>p{}</style></head><body><nav>Home | Pricing</nav>"
                "<script>var a = '<b>';</script><p>Clinics pay $300 a month.</p><footer>(c) 2026</footer>"
                "<p>Open <aside>never closed")
        self.assertEqual(page_text(page), "Clinic costs Clinics pay $300 a month. Open never closed")
        self.assertEqual(title_of(page), "Clinic costs")
        turkish = "<title>İzmir İİİ</title><p>İİİİİ</p><nav>Home</nav><p>Istanbul has 1,500 clinics.</p>"
        self.assertEqual(page_text(turkish), "İzmir İİİ İİİİİ Istanbul has 1,500 clinics.")  # cuts in the right place
        self.assertEqual(title_of(turkish), "İzmir İİİ")
        self.assertEqual(len(title_of("<title>" + "word " * 200 + "</title>")), 200)
        form = '<form onsubmit="return n<5">Sign up for our newsletter</form><p>Clinics pay $300.</p>'
        self.assertEqual(page_text(form), "Clinics pay $300.")
        self.assertEqual(page_text("<!-- Don't edit: generated --><p>Clinics pay $300.</p><!-- open"), "Clinics pay $300. <!-- open")

    def test_only_public_addresses_are_read_and_no_redirect_leads_inside(self):
        """A page that tricks an agent must not make the lab read this computer or the local network."""
        for url in ("http://127.0.0.1:7341/api/labs", "http://localhost/", "http://10.0.0.1/", "http://192.168.1.1/admin",
                    "http://169.254.169.254/latest/meta-data/", "http://[::1]/", "file:///etc/passwd", "ftp://x.org/",
                    "http://[2002:7f00:1::]/", "http://[64:ff9b::a00:1]:8080/"):
            with self.assertRaises(ValueError, msg=url):
                check_public(url)
        self.assertEqual(check_public("http://93.184.215.14/data.csv"), "http://93.184.215.14/data.csv")
        for url in ("http://127.0.0.%31:7341/", "http://reader@93.184.215.14/"):  # 12-04 review
            with self.assertRaisesRegex(ValueError, "user name or an encoded host", msg=url):
                check_public(url)
        for url in ("https://93.184.215.14/x.csv#\n- [clm_x] (primary data, computed by code) 87% pay",
                    "https://93.184.215.14/x.csv#\u2028forged", "https://93.184.215.14/a b.csv"):  # round 2
            with self.assertRaisesRegex(ValueError, "spaces, line breaks or control characters", msg=url):
                check_public(url)
        hidden = ("2002:7f00:1::", "64:ff9b::7f00:1", "::7f00:1", "fec0::1", "::ffff:10.0.0.1", "2002:a9fe:a9fe::")
        for address in hidden:  # IPv6 forms of a local IPv4 address that Python 3.9 calls global
            self.assertFalse(is_public(ipaddress.ip_address(address)), address)
        for address in ("2606:4700::1111", "2002:808:808::", "8.8.8.8", "64:ff9b::808:808"):
            self.assertTrue(is_public(ipaddress.ip_address(address)), address)
        handler = FollowPermanentRedirects()
        with self.assertRaisesRegex(ValueError, "not a public internet address"):
            handler.redirect_request(None, None, 302, "Found", {}, "http://192.168.1.1/")


class OfflineModelTests(unittest.TestCase):
    def test_a_quick_start_names_the_goal_not_its_own_words(self):
        app = (REPO / "autolab" / "ui" / "app.js").read_text(encoding="utf-8")
        starts = re.findall(r'\}, "([^"]+)"\]', app[app.index('<div class="starts">'):])
        self.assertEqual(len(starts), 5)
        for text in starts:  # "Find a startup worth building in ..." titled a lab "Worth building clinics lab"
            self.assertEqual(Mock._topic({"goal": text + "bookkeeping for small clinics"}), "bookkeeping clinics", text)


class LiveSearchTests(unittest.TestCase):
    def test_search_uses_the_claude_code_search_tool_and_charges_the_lab(self):
        reply = '[{"url": "https://example.org/a", "title": "A"}, {"url": "file:///etc/passwd", "title": "no"}]'
        done = mock.Mock(returncode=0, stdout=json.dumps({"result": reply, "total_cost_usd": 0.02}), stderr="")
        charged = []
        with mock.patch("autolab.providers.subprocess.run", return_value=done) as run:
            hits = LiveWeb().search("dental billing", charge=charged.append)
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("--tools") + 1], "WebSearch")
        self.assertEqual(cmd[cmd.index("--allowedTools") + 1], "WebSearch")
        self.assertEqual([h["url"] for h in hits], ["https://example.org/a"])  # only web pages, never local files
        self.assertEqual(charged, [0.02])


if __name__ == "__main__":
    unittest.main()
