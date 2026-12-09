import unittest

from autolab.store import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()

    def test_lists_the_four_recorded_runs(self):
        ids = {w["id"] for w in self.store.list() if w["kind"] == "record"}
        self.assertTrue({"run-001", "run-002", "run-003", "run-004"} <= ids)

    def test_both_score_layouts_recompute_the_total_in_code(self):
        e1 = self.store.scores("run-001")["E1"]  # name/value pairs
        self.assertEqual(e1["subscores"]["frontier_accuracy"], 7)
        self.assertEqual(e1["total"], 55)  # what the judge typed
        self.assertEqual(e1["computed_total"], 58)  # (7 + 5 + 4 + 6 + 7) x 2
        self.assertEqual(self.store.scores("run-002")["E1"]["computed_total"], 62)  # wide columns

    def test_era_documents_come_in_reading_order(self):
        stems = [d["stem"] for d in self.store.era("run-004", "E2")["documents"]]
        self.assertEqual(stems, ["world_briefing", "memo_frontier", "memo_product", "memo_market",
                                 "red_team", "board_decision", "reveal"])

    def test_rejects_ids_outside_the_runs_folder(self):
        for bad in ("../harness", "..", "", "run-001/../../x", "no-such-run"):
            with self.assertRaises(KeyError):
                self.store.workspace(bad)
        with self.assertRaises(KeyError):
            self.store.era("run-001", "E99")


if __name__ == "__main__":
    unittest.main()
