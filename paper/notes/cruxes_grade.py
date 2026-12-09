"""Grades how much ground a decision's own reasoning covered, against a checklist no decider ever sees.

The checklist is the appendix of Mauboussin and Callahan, "Measuring the Moat" (Counterpoint Global, Morgan Stanley
Investment Management, 2025 edition), cut to the areas that apply to a company before it has years of results: its
return-on-capital history, market-share trends and stock price are left out. It lives here, outside the harness, and
tests/test_cruxes.py checks its words never reach a prompt, so a grade measures the decider's judgment, not our
wording (12-06: judgment that writes its own checklist).

A separate model reads the whole decision (cruxes, plain account, thesis, kill criteria, dissent, predictions) and says,
area by area, whether the reasoning addressed it and where. Coverage is the share of areas reached. The same grader
reads decisions made with and without cruxes, so the two can be compared on the same inputs.

    python3 paper/notes/cruxes_grade.py --decision path/to/decision.json            # prints the grader's prompt
    python3 paper/notes/cruxes_grade.py --decision path/to/decision.json --model claude-code:claude-haiku-5-5
"""
import argparse
import json
import pathlib
import sys

AREAS = {
    "industry_returns": "What companies in this industry usually earn, how much that varies between them, and the trend",
    "rivals_now": "How the existing competitors behave toward each other: price wars or restraint, how stable shares are",
    "suppliers": "How much leverage suppliers or platforms the business depends on have, and whether it can pass on "
                 "their price rises",
    "buyers": "How much leverage and information buyers have over price",
    "substitutes": "Products or workarounds buyers could use instead, including doing nothing or doing it themselves",
    "switching": "What it costs a customer to leave, and the kind of lock-in, if any",
    "entry": "What would stop a new or well-funded entrant, from the entrant's point of view: the history of entry "
             "and exit, scale needed against the size of the market, licences, patents, incumbents' likely response",
    "network": "Whether the product gets better or cheaper for each customer as more customers use it",
    "learning_scale": "Cost advantages that grow with volume or experience (scale, scope, the learning curve)",
    "disruption": "Whether a cheaper or different technology could make the business obsolete, or whether it is "
                  "itself the disruptor incumbents will flee or ignore",
    "differentiation": "Where in the value chain the edge sits: raising what customers will pay, or lowering what it "
                       "costs to serve them",
    "government": "Regulation, tariffs, antitrust, tax, labour or IP rules that could change the economics",
    "game_theory": "How rivals would react to its moves on price and capacity, and where to put limited resources",
    "brand": "Whether a brand would raise what customers pay or lower what it costs, and the job customers hire it for",
}
FIELDS = ("cruxes", "plain", "thesis", "wedge", "first_customer", "kill_criteria", "dissent", "predictions", "why",
          "stay_case")


def reasoning(decision):
    """The decision's own words, field by field, as the grader reads them."""
    return "\n\n".join(f"{k}:\n{json.dumps(decision[k], indent=1) if not isinstance(decision[k], str) else decision[k]}"
                       for k in FIELDS if decision.get(k))


def grader_prompt(decision):
    areas = "\n".join(f"- {k}: {v}" for k, v in AREAS.items())
    return ("You grade a startup decision's reasoning. For each area below, say whether the reasoning itself addressed "
            "it: asked a question about it, answered one, or tested it. Mentioning a word is not addressing it. Quote "
            "the shortest phrase that shows it, or leave the quote empty.\n\nAreas:\n" + areas
            + "\n\nThe decision's reasoning:\n" + reasoning(decision)
            + "\n\nReply with exactly one JSON object: {\"areas\": {\"<area>\": {\"addressed\": true, \"quote\": "
              "\"...\"}}} with every area listed.")


def coverage(reply):
    """-> (share of areas addressed, the areas addressed). An area the grader left out counts as not addressed."""
    got = (reply or {}).get("areas") or {}
    hit = sorted(k for k in AREAS if isinstance(got.get(k), dict) and got[k].get("addressed") is True)
    return len(hit) / len(AREAS), hit


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--decision", required=True, help="a decision as JSON (a board's, or a quarter's plan)")
    p.add_argument("--model", help="the grader, never the model that decided (provider:model); without it, the "
                                   "prompt is printed and nothing is spent")
    a = p.parse_args()
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from autolab.engine import parse_json
    decision = parse_json(pathlib.Path(a.decision).read_text(encoding="utf-8"))
    prompt = grader_prompt(decision)
    if not a.model:
        print(prompt)
        return
    from autolab import org
    from autolab.keys import KeyStore
    from autolab.providers import make_provider
    from autolab.store import data_home
    provider = make_provider(*org.split_model(a.model), KeyStore(data_home()))
    text, cost = provider.complete("Reply with exactly one JSON object and nothing else.", prompt, 0.25, {})
    share, hit = coverage(parse_json(text))
    print(json.dumps({"coverage": round(share, 3), "addressed": hit, "cost": cost, "reply": parse_json(text)}, indent=1))


if __name__ == "__main__":
    main()
