import unittest

from app import core


class CoreTests(unittest.TestCase):
    def test_interest_is_simple_interest_for_the_days_late(self):
        self.assertEqual(core.interest(10_000, 365, 12), 1200.0)
        self.assertEqual(core.interest(10_000, 0, 12), 0.0)

    def test_bad_input_is_refused(self):
        with self.assertRaises(ValueError):
            core.interest(-1, 10, 5)

    def test_run_states_the_total_due(self):
        out = core.run({"amount": "12000", "days_late": "73", "rate": "10", "payer": "Riverside"})
        self.assertEqual(out["title"], "Riverside owes $12,240.00")
        self.assertIn("73 days past due", out["text"])


if __name__ == "__main__":
    unittest.main()
