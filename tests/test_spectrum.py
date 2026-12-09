"""The spectrum (autolab/spectrum.py): labs across fields, each checked by code against every promise, and a promise
that breaks shows as broken."""
import json
import pathlib
import tempfile
import unittest

from autolab import spectrum


class SpectrumTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = pathlib.Path(tmp.name) / "out"
        self.results = spectrum.run(["dry"], self.out, self.out / "data", fields=("health", "logistics"),
                                    seconds=120)

    def test_each_field_runs_an_idea_and_a_question_and_every_promise_is_checked(self):
        r = self.results
        self.assertTrue(r["complete"])
        self.assertEqual([(x["field"], x["kind"]) for x in r["labs"]],
                         [("health", "idea"), ("health", "question"), ("logistics", "idea"), ("logistics", "question")])
        for lab in r["labs"]:
            with self.subTest(lab=(lab["field"], lab["kind"])):
                self.assertTrue(all(held for held, _ in lab["promises"].values()), lab["promises"])
                self.assertTrue({"record", "claims", "spend", "ended"} <= set(lab["promises"]))
                self.assertIn("answer" if lab["kind"] == "question" else "report", lab["promises"])
        self.assertEqual(json.loads((self.out / "results.json").read_text())["labs"], json.loads(json.dumps(r["labs"])))
        self.assertIn("| record | 4 | 4 |", (self.out / "report.md").read_text())

    def test_a_broken_promise_shows_as_broken(self):
        from autolab.db import DB, Bus
        from autolab.engine import Engine
        engine = Engine(DB(str(self.out / "data" / "autolab.db")), Bus(), str(self.out / "data"))
        idea, question = self.results["labs"][0]["lab"], self.results["labs"][1]["lab"]
        written = sorted(engine._recorded_files(idea))[0]
        (engine._workspace(idea) / written).write_text("changed after the fact")
        engine.db.update("labs", question, spent=engine._lab(question)["spend_cap"] + 0.5)
        quote = engine.db.one("SELECT * FROM claims WHERE lab_id = ? AND type = 'quote' AND status = 'verified'", idea)
        engine.db.update("claims", quote["id"], content=quote["content"] + " (and a word it never said)")
        broken = spectrum.audit(engine, idea)
        self.assertFalse(broken["record"][0])
        self.assertIn(f"{written}: changed since the lab wrote it", broken["record"][1])
        self.assertFalse(broken["claims"][0])
        self.assertIn(quote["id"], broken["claims"][1])
        self.assertFalse(spectrum.audit(engine, question)["spend"][0])
        report = engine._workspace(idea) / "reports" / "final-report.md"
        report.write_text(f"Buyers pay $987,654 a year for it [{quote['id']}].\n")
        self.assertFalse(spectrum.audit(engine, idea)["report"][0])
        engine.db.update("labs", question, status="running")
        self.assertFalse(spectrum.audit(engine, question)["ended"][0])
        text = spectrum.report({**self.results, "labs": [{**self.results["labs"][0], "promises": broken}]})
        self.assertIn("**broken**", text)
        self.assertIn("changed since the lab wrote it", text)


if __name__ == "__main__":
    unittest.main()
