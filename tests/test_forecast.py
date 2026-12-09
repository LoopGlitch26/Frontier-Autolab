import json
import math
import unittest

from autolab import forecast
from autolab.providers import ProviderError


class ArithmeticTests(unittest.TestCase):
    def test_auc_counts_how_often_a_success_outranks_a_failure(self):
        self.assertEqual(forecast.auc([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0]), 1.0)
        self.assertEqual(forecast.auc([0.1, 0.2, 0.8, 0.9], [1, 1, 0, 0]), 0.0)
        self.assertEqual(forecast.auc([0.5, 0.5], [1, 0]), 0.5)  # a tie counts half
        with self.assertRaises(ValueError):
            forecast.auc([0.3, 0.4], [1, 1])

    def test_brier_is_the_mean_squared_gap(self):
        self.assertAlmostEqual(forecast.brier([1.0, 0.0, 0.5], [1, 0, 1]), 0.25 / 3)

    def test_combine_trims_extremes_in_log_odds(self):
        self.assertAlmostEqual(forecast.combine([0.2, 0.2, 0.2]), 0.2)
        # one wild forecast among five is trimmed away entirely
        self.assertAlmostEqual(forecast.combine([0.3, 0.3, 0.3, 0.3, 0.99]), 0.3)
        # stretching pushes the combined forecast away from 50%
        self.assertGreater(forecast.combine([0.7, 0.7], stretch=1.5), 0.7)

    def test_auc_gap_interval_contains_the_gap_and_shows_noise(self):
        labels = [1, 0] * 30
        good = [0.8 if y else 0.2 for y in labels]
        coin = [0.5] * len(labels)
        gap, lo, hi = forecast.auc_gap(good, coin, labels)
        self.assertAlmostEqual(gap, 0.5)
        self.assertLessEqual(lo, gap)
        self.assertGreaterEqual(hi, gap)

    def test_redact_removes_names_and_links(self):
        text = "Acme (acme.io) helps teams. See https://acme.io/launch. ACME is fast."
        out = forecast.redact(text, ["Acme"])
        self.assertNotIn("acme", out.lower())
        self.assertIn("[the company]", out)

    def test_leave_one_out_rate_never_uses_the_case_itself(self):
        cases = [{"industry": "a", "label": 1}, {"industry": "a", "label": 0}, {"industry": "b", "label": 0}]
        rates = forecast.leave_one_out_rate(cases)
        # the first case's rate comes from its group-mate's failure, so it sits below the overall share of 1/3
        self.assertLess(rates[0], 1 / 3)
        self.assertGreater(rates[1], rates[0])


class BiasCheckTests(unittest.TestCase):
    def test_correlation_finds_a_length_bias(self):
        lengths = [100, 200, 300, 400]
        self.assertAlmostEqual(forecast.correlation(lengths, [0.1, 0.2, 0.3, 0.4]), 1.0)
        self.assertEqual(forecast.correlation(lengths, [0.5] * 4), 0.0)

    def test_group_calibration_shows_a_group_rated_above_its_real_share(self):
        cases = [{"industry": "ai", "label": 0}] * 20 + [{"industry": "food", "label": 1}] * 20
        probs = [0.9] * 20 + [0.9] * 20
        cal = forecast.group_calibration(probs, cases, "industry")
        self.assertEqual(cal["ai"], (0.9, 0.0, 20))  # rated 90%, none survived: a bias toward this kind
        self.assertEqual(cal["food"][1], 1.0)
        self.assertEqual(forecast.group_calibration(probs[:5], cases[:5], "industry"), {})  # too few to judge


class BacktestTests(unittest.TestCase):
    def cases(self):
        out = []
        for i in range(80):
            good = i % 2 == 0
            out.append({"id": str(i), "year": 2017 + (i % 3), "label": int(good), "industry": "b2b" if i % 4 else "consumer",
                        "region": "us", "text": ("solid plan " if good else "vague ") * (1 + i % 5),
                        "name_text": f"Co{i}"})
        return out

    def test_an_informed_model_beats_the_base_rate_and_the_memory_check_does_not(self):
        cases = self.cases()
        truth = {c["id"]: c["label"] for c in cases}

        class Informed:
            def complete(self, system, prompt, budget, context=None):
                ids = [line[1:line.index("]")] for line in prompt.splitlines() if line.startswith("[")]
                return json.dumps({"forecasts": [{"id": i, "p": 0.8 if truth[i] else 0.3} for i in ids]}), 0.001

        class Blank:
            def complete(self, system, prompt, budget, context=None):
                ids = [line[1:line.index("]")] for line in prompt.splitlines() if line.startswith("[")]
                return json.dumps({"forecasts": [{"id": i, "p": 0.5} for i in ids]}), 0.001

        report = forecast.run_backtest(cases, {"m1": Informed(), "m2": Informed()}, Blank(), budget=1.0,
                                       question="q", name_question="nq")
        rows = {r["estimator"]: r for r in report["rows"] if r["cases"] == "all"}
        self.assertEqual(rows["models combined"]["auc"], 1.0)
        self.assertEqual(rows["name only (memory check)"]["auc"], 0.5)
        self.assertGreater(rows["models combined"]["auc_vs_base"][1], 0)  # the whole interval is above the base rate
        # settings are chosen on 2017-2018 and every score is computed on 2019 alone
        self.assertEqual((report["tune_cases"], report["test_cases"]),
                         (sum(c["year"] < 2019 for c in cases), sum(c["year"] >= 2019 for c in cases)))
        self.assertTrue(all(r["n"] <= report["test_cases"] for r in report["rows"]))
        self.assertTrue(any(n.startswith("chosen on") for n in report["notes"]))
        self.assertTrue(any(n.startswith("position check") for n in report["notes"]))

    def test_scores_are_repeated_on_the_companies_a_model_could_not_name(self):
        cases = self.cases()

        class Namer:  # knows every company whose id is a multiple of 4
            def complete(self, system, prompt, budget, context=None):
                ids = [line[1:line.index("]")] for line in prompt.splitlines() if line.startswith("[")]
                if "names" in prompt:
                    return json.dumps({"names": [{"id": i, "name": f"Co{i}" if int(i) % 4 == 0 else "unknown"}
                                                 for i in ids]}), 0.001
                return json.dumps({"forecasts": [{"id": i, "p": 0.6} for i in ids]}), 0.001

        report = forecast.run_backtest(cases, {"m1": Namer()}, Namer(), budget=1.0, question="q", name_question="nq",
                                       recogniser=Namer())
        unknown = [r for r in report["rows"] if r["cases"] == "not recognised"]
        self.assertTrue(unknown)
        expected = sum(1 for c in cases if c["year"] >= 2019 and int(c["id"]) % 4)
        self.assertTrue(all(r["n"] == expected for r in unknown))
        self.assertTrue(any(n.startswith("recognition check: the model named 20 of 80") for n in report["notes"]))
        self.assertEqual(len(report["recognised"]), 20)  # kept, so a later analysis can split the same way

    def test_running_out_of_budget_is_reported_not_hidden(self):
        class Dear:
            def complete(self, system, prompt, budget, context=None):
                return json.dumps({"forecasts": []}), 5.0

        report = forecast.run_backtest(self.cases(), {"m1": Dear()}, Dear(), budget=1.0, question="q", name_question="nq")
        self.assertTrue(any("budget" in n for n in report["notes"]))


class AskModelTests(unittest.TestCase):
    def test_cases_are_asked_in_chunks_and_bad_rows_are_skipped(self):
        calls = []

        class Stub:
            def complete(self, system, prompt, budget, context=None):
                calls.append(prompt)
                ids = [line[1:line.index("]")] for line in prompt.splitlines() if line.startswith("[")]
                rows = [{"id": i, "p": 0.25} for i in ids[:-1]] + [{"id": ids[-1], "p": 7}]  # last one is out of range
                return json.dumps({"forecasts": rows}), 0.01

        cases = [{"id": str(i), "text": f"idea {i}"} for i in range(45)]
        got, spent = forecast.ask_model(Stub(), cases, "Will it survive?", "text", budget=1.0)
        self.assertEqual(len(calls), math.ceil(45 / forecast.CHUNK))
        self.assertEqual(len(got), 45 - len(calls))
        self.assertAlmostEqual(spent, 0.01 * len(calls))

    def test_several_probabilities_per_case_and_incomplete_rows_are_dropped(self):
        class Two:
            def complete(self, system, prompt, budget, context=None):
                ids = [line[1:line.index("]")] for line in prompt.splitlines() if line.startswith("[")]
                rows = [{"id": i, "p_raise": 0.6, "p_alive": 0.9} for i in ids[1:]] + [{"id": ids[0], "p_raise": 0.6}]
                return json.dumps({"forecasts": rows}), 0.01

        cases = [{"id": str(i), "text": "idea"} for i in range(5)]
        got, _ = forecast.ask_model(Two(), cases, "q", "text", 1.0, keys=("p_raise", "p_alive"))
        self.assertEqual(sorted(got), ["1", "2", "3", "4"])  # case 0 lacked p_alive
        self.assertEqual(got["1"], {"p_raise": 0.6, "p_alive": 0.9})

    def test_seal_combines_models_and_records_what_was_asked(self):
        class Fixed:
            def __init__(self, p):
                self.p = p

            def complete(self, system, prompt, budget, context=None):
                ids = [line[1:line.index("]")] for line in prompt.splitlines() if line.startswith("[")]
                if "names" in prompt:
                    return json.dumps({"names": [{"id": i, "name": "unknown"} for i in ids]}), 0.001
                return json.dumps({"forecasts": [{"id": i, "p_raise": self.p, "p_alive": self.p} for i in ids]}), 0.01

        cases = [{"id": str(i), "text": "idea", "name_text": f"Co{i} (YC Fall 2026)", "launched": "2026-11-20"}
                 for i in range(3)]
        out = forecast.seal(cases, {"a": Fixed(0.2), "b": Fixed(0.2)}, "q", ("p_raise", "p_alive"), 1.0,
                            recogniser=Fixed(0))
        self.assertEqual(out["combined"]["0"], {"p_raise": 0.2, "p_alive": 0.2})
        self.assertEqual(out["keys"], ["p_raise", "p_alive"])
        self.assertTrue(out["notes"][0].startswith("recognition check: the model named 0 of 3"))
        self.assertNotIn("text", out["cases"][0])  # the sealed file names cases; texts stay in the cohort file
        self.assertEqual(out["recognised"], [])

    def test_the_budget_stops_further_calls(self):
        class Dear:
            def complete(self, system, prompt, budget, context=None):
                return json.dumps({"forecasts": []}), 0.6

        cases = [{"id": str(i), "text": "x"} for i in range(60)]
        with self.assertRaisesRegex(ProviderError, "budget"):
            forecast.ask_model(Dear(), cases, "q", "text", budget=1.0)


if __name__ == "__main__":
    unittest.main()
