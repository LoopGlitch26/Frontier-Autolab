"""The claim checker (autolab/claimcheck.py): a claim checked against its cited source by code, the same way for any
agent's claims, ours included."""
import hashlib
import shutil
import unittest

from autolab import claimcheck, web

TEN_K = ("CONSOLIDATED STATEMENTS OF OPERATIONS (In thousands, except per share amounts) Year Ended December 31, "
         "2024 2023 Revenues $ 748,024 $ 531,109 Cost of revenues 206,520")
LETTER = "In FY 2024, revenues were $748.0 million, 41% higher year over year."
API = '{"version":"2.0","value":{"0":11.4},"status":{"0":"d"},"label":"Unemployment by sex and age"}'


def reader(pages):
    def read(url):
        if url not in pages:
            raise ValueError(f"could not read {url}")
        return pages[url], pages[url].encode()
    return read


READ = reader({"https://sec.example/10k": TEN_K, "https://ir.example/letter": LETTER, "https://api.example/u": API})


class ClaimCheckTests(unittest.TestCase):
    def check(self, url, quote=None, value=None):
        return claimcheck.check({"url": url, "quote": quote, "value": value}, READ)

    def test_a_table_in_thousands_holds_the_full_number(self):
        r = self.check("https://sec.example/10k", "Revenues $ 748,024", 748_024_000)
        self.assertEqual(r["verdict"], "holds")
        self.assertEqual(r["sha256"], hashlib.sha256(TEN_K.encode()).hexdigest())

    def test_a_rounded_figure_holds_what_rounds_to_it_and_nothing_else(self):
        self.assertEqual(self.check("https://ir.example/letter", value=748_024_000)["verdict"], "holds")
        self.assertEqual(self.check("https://ir.example/letter", value=748_049_999)["verdict"], "holds")
        self.assertEqual(self.check("https://ir.example/letter", value=749_000_000)["verdict"], "number_not_found")

    def test_a_json_excerpt_is_found_whatever_its_spacing(self):
        self.assertEqual(self.check("https://api.example/u", '"value": {"0": 11.4}', 11.4)["verdict"], "holds")

    def test_a_misread_number_is_caught(self):
        r = self.check("https://api.example/u", '"value":{"0":11.4}', 12.4)
        self.assertEqual((r["verdict"], r["number_elsewhere"]), ("number_not_found", False))

    def test_a_quote_the_source_does_not_contain_is_said_so(self):
        r = self.check("https://sec.example/10k", "Revenues were $ 750 million", 748_024_000)
        self.assertEqual((r["verdict"], r["number_elsewhere"]), ("quote_not_found", True))

    def test_the_number_must_be_near_its_quote(self):
        far = "Revenues rose. " + "Filler text. " * 100 + "Unrelated total 748,024 (in thousands)."
        r = claimcheck.check({"url": "u", "quote": "Revenues rose.", "value": 748_024_000}, reader({"u": far}))
        self.assertEqual((r["verdict"], r["number_elsewhere"]), ("number_not_found", True))

    def test_a_claim_stated_to_fewer_decimals_holds_when_the_source_rounds_to_it(self):
        read = reader({"u": '{"value":1942.58802756191}'})
        for claimed, verdict in ((1942.59, "holds"), (1942.58802756, "holds"), (1942.6, "holds"),
                                 (1942.57, "number_not_found"), (38514009184200.0, "number_not_found")):
            with self.subTest(claimed=claimed):
                self.assertEqual(claimcheck.check({"url": "u", "value": claimed}, read)["verdict"], verdict)

    def test_a_computed_number_is_computed_again_from_the_source(self):
        """12-07: an answer counted over 260 rows printed no 260 anywhere; checking it means counting again."""
        rows = '[{"pl_name": "a"}, {"pl_name": "b"}, {"pl_name": "c"}]'
        read = reader({"u": rows})
        method = {"path": "", "filter": {}, "measure": "count", "field": None}
        self.assertEqual(claimcheck.check({"url": "u", "value": 3, "method": method}, read)["verdict"], "holds")
        r = claimcheck.check({"url": "u", "value": 4, "method": method}, read)
        self.assertEqual((r["verdict"], r["recomputed"]), ("number_not_found", 3))
        debt = reader({"d": '{"data": [{"amt": "38514009184232.72"}]}'})
        stated = {"path": "data.0.amt", "filter": {}, "measure": "value", "field": None}
        self.assertEqual(claimcheck.check({"url": "d", "value": 38514009184232.72, "method": stated}, debt)["verdict"],
                         "holds")
        self.assertEqual(claimcheck.check({"url": "d", "value": 38514009184200.0, "method": stated}, debt)["verdict"],
                         "number_not_found")  # $32.72 short is not the source's number, whatever the engine tolerates

    def test_an_unreadable_source_or_an_empty_claim_is_named(self):
        self.assertEqual(self.check("https://gone.example/x", value=1)["verdict"], "unreachable")
        self.assertEqual(self.check("https://sec.example/10k")["verdict"], "nothing_to_check")

    def test_the_person_checks_a_claim_from_the_lab_s_terminal_and_the_record_keeps_it(self):
        import tempfile
        from unittest import mock
        from autolab.db import DB, Bus
        from autolab.engine import Engine
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(web.LiveWeb, "read", lambda self, url: READ(url)):
            engine = Engine(DB(f"{tmp}/t.db"), Bus(), tmp)
            lab = engine.create_lab("x", model="dry", independence="independent", cycles=1, target="validate")
            held = engine.terminal(lab, "/check https://ir.example/letter 748,024,000")
            wrong = engine.terminal(lab, '/check https://sec.example/10k "Revenues were $ 750 million"')
            usage = engine.terminal(lab, "/check https://sec.example/10k")
            kept = engine.db.all("SELECT data FROM record WHERE lab_id = ? AND kind = 'check'", lab)
        self.assertEqual((held["code"], held["out"].split("\n")[0]), (0, "holds"))
        self.assertEqual((wrong["code"], wrong["out"].split(":")[0]), (1, "quote not found"))
        self.assertIn("Say the source and what it should hold", usage["err"])
        self.assertEqual([k["data"]["verdict"] for k in kept], ["holds", "quote_not_found"])
        self.assertTrue(all(len(k["data"]["sha256"]) == 64 for k in kept))

    @unittest.skipUnless(shutil.which("pdftotext"), "pdftotext is not installed here")
    def test_a_pdf_is_read_through_pdftotext(self):
        stream = b"BT /F1 12 Tf 72 720 Td (Revenues 748,024) Tj ET"
        objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
                b"/Resources << /Font << /F1 5 0 R >> >> >>",
                b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
        pdf, offsets = b"%PDF-1.4\n", []
        for i, body in enumerate(objs, 1):
            offsets.append(len(pdf))
            pdf += b"%d 0 obj\n" % i + body + b"\nendobj\n"
        xref = len(pdf)
        pdf += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
        pdf += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref
        self.assertIn("Revenues 748,024", web.pdf_text(pdf))


if __name__ == "__main__":
    unittest.main()
