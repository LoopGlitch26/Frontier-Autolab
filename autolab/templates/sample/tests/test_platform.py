"""The platform's own checks, written by the lab's harness: the page, sign-up, the app, the pay link and the event
log work for whatever product the team builds on top."""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

from app import core, platform


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["PRODUCT_DATA"] = self.tmp.name
        os.environ["PAY_URL"] = "https://pay.example.test/link"
        self.server = platform.serve(port=0, host="127.0.0.1")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.open = urllib.request.build_opener(NoRedirect).open

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def call(self, path, form=None, cookie=""):
        data = urllib.parse.urlencode(form).encode() if form is not None else None
        req = urllib.request.Request(self.base + path, data=data, headers={"Cookie": cookie} if cookie else {})
        try:
            with self.open(req, timeout=10) as r:
                return r.status, r.read().decode(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers

    def events(self):
        path = os.path.join(self.tmp.name, "events.jsonl")
        if not os.path.exists(path):
            return []
        with open(path) as f:
            return [json.loads(line)["kind"] for line in f]

    def test_the_product_json_and_core_define_a_usable_product(self):
        p = platform.info()
        for key in ("name", "headline", "for_whom", "price_monthly", "features"):
            self.assertIn(key, p)
        self.assertGreater(float(p["price_monthly"]), 0)
        self.assertTrue(core.FORM and all("name" in f for f in core.FORM))

    def test_a_visitor_signs_up_uses_the_product_and_clicks_pay(self):
        status, body, _ = self.call("/")
        self.assertEqual(status, 200)
        self.assertIn(platform.html.escape(platform.info()["headline"]), body)
        status, _, headers = self.call("/signup", {"email": "Ana@Clinic.test", "org": "North Clinic"})
        self.assertEqual((status, headers["Location"]), (303, "/app"))
        cookie = headers["Set-Cookie"].split(";")[0]
        status, body, _ = self.call("/app", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("North Clinic", body)
        first = core.FORM[0]["name"]
        status, body, _ = self.call("/app", {first: "<b>7</b>"}, cookie=cookie)  # what was typed stays, escaped
        self.assertIn('value="&lt;b&gt;7&lt;/b&gt;"', body)
        status, _, headers = self.call("/pay", cookie=cookie)
        self.assertEqual((status, headers["Location"]), (302, "https://pay.example.test/link"))
        self.assertEqual([e for e in self.events() if e != "use"], ["visit", "signup", "pay_click"])
        with open(os.path.join(self.tmp.name, "events.jsonl")) as f:
            log = f.read()
        self.assertNotIn("clinic.test", log.lower())  # the log counts people without naming them

    def test_the_app_is_only_for_people_who_signed_up_and_bad_input_is_refused(self):
        self.assertEqual(self.call("/app")[0], 303)
        self.assertEqual(self.call("/app", cookie="t=forged")[0], 303)
        self.assertEqual(self.call("/signup", {"email": "nope", "org": ""})[0], 400)
        self.assertEqual(self.call("/signup", {"email": "a@b.test", "org": "x" * 30_000})[0], 413)
        self.assertEqual(self.events(), [])

    def test_everything_a_person_or_the_team_wrote_is_escaped(self):
        status, _, headers = self.call("/signup", {"email": "e@x.test", "org": "<script>alert(1)</script>"})
        status, body, _ = self.call("/app", cookie=headers["Set-Cookie"].split(";")[0])
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)

    def test_without_a_payment_link_pay_still_counts_and_says_so(self):
        os.environ["PAY_URL"] = ""
        status, body, _ = self.call("/pay")
        self.assertEqual(status, 200)
        self.assertIn("Payments open soon", body)
        self.assertEqual(self.events(), ["pay_click"])

    def test_health(self):
        self.assertEqual(self.call("/health")[:2], (200, "ok"))


if __name__ == "__main__":
    unittest.main()
