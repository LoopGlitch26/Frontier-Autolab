"""Does writing cruxes widen a board's reasoning? Each board decision of a finished bench is asked again with today's
board prompt (cruxes first, then the pick) on the inputs it decided with, by the model that decided it, on a copy of
the bench's data so its record stays as it was. The original decision and the new one are then graded by
cruxes_grade.py's checklist, which no prompt contains, by a grader that is never the model that decided.

Confound, said here so no result hides it: today's prompt differs from the bench's in more than the cruxes rule (what
a pick rests on, the survivors-only base-rate wording, looking for dead comparables). A clean arm would ask again with
the cruxes rule taken out.

    python3 paper/notes/cruxes_experiment.py runs/mmm-2026-12-06b <scratch copy dir> --budget 1.5
"""
import argparse
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import cruxes_grade  # noqa: E402
from autolab import org  # noqa: E402
from autolab.db import DB, Bus  # noqa: E402
from autolab.engine import KILL, Engine, open_cruxes, parse_json  # noqa: E402
from autolab.keys import KeyStore  # noqa: E402
from autolab.providers import make_provider  # noqa: E402
from autolab.store import data_home  # noqa: E402

GRADER = {"claude-code:claude-sonnet-5-5": "claude-code:claude-haiku-5-5",
          "claude-code:claude-haiku-5-5": "claude-code:claude-sonnet-5-5"}
DECISION_ROOM = 0.30  # the bench's own decisions cost $0.004 (Haiku) to $0.065 (Sonnet)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("bench")
    p.add_argument("copy")
    p.add_argument("--budget", type=float, required=True, help="dollars for the whole experiment")
    a = p.parse_args()
    copy, out = pathlib.Path(a.copy), pathlib.Path(a.copy) / "results.jsonl"
    if not copy.exists():
        shutil.copytree(pathlib.Path(a.bench) / "data", copy)
    engine = Engine(DB(str(copy / "autolab.db")), Bus(), str(copy))
    done = {json.loads(x)["lab"] for x in out.read_text().splitlines()} if out.exists() else set()
    cycles = engine.db.all("SELECT * FROM cycles WHERE decision IS NOT NULL ORDER BY lab_id, k")
    spent = 0.0
    for cyc in cycles:
        lab = engine._lab(cyc["lab_id"])
        if lab["id"] in done:
            continue
        if spent + DECISION_ROOM + 2 * 0.25 > a.budget:
            raise SystemExit(f"stopped before the budget: ${spent:.2f} spent")
        engine._set_lab(lab["id"], spend_cap=lab["spent"] + DECISION_ROOM)
        _, tasks, critique, positions, notes, _ = engine._why_variants(lab, cyc)[0]  # the same inputs, asked again
        cycle = {**org.cycles_for(lab["world"], lab["cycles_total"])[cyc["k"] - 1], "id": cyc["id"],
                 "briefing": cyc.get("briefing")}
        before = engine._lab(lab["id"])["spent"]
        new = engine._call(lab["id"], "ceo", "decision",
                           org.decision_prompt(lab, cycle, tasks, critique, positions, notes, KILL,
                                               base_rate=engine.base_rate,
                                               carried=open_cruxes(engine._crux_ledger_before(lab["id"], cyc["k"]))),
                           {"label": cycle["label"], "tasks": tasks, "why": "cruxes experiment"})
        decided = engine._lab(lab["id"])["spent"] - before
        grader = make_provider(*org.split_model(GRADER[lab["model"]]), KeyStore(data_home()))
        row = {"lab": lab["id"], "model": lab["model"], "grader": GRADER[lab["model"]], "decided_cost": decided,
               "original_pick": cyc["decision"].get("chosen_bet"), "new_pick": new.get("chosen_bet"),
               "cruxes": len(new.get("cruxes") or []), "new_decision": new}
        for name, decision in (("original", cyc["decision"]), ("with_cruxes", new)):
            text, cost = grader.complete("Reply with exactly one JSON object and nothing else.",
                                         cruxes_grade.grader_prompt(decision), 0.25, {})
            share, hit = cruxes_grade.coverage(parse_json(text))
            row[name] = {"coverage": round(share, 3), "addressed": hit, "cost": cost}
            spent += cost
        spent += decided
        with out.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"{lab['id']} {lab['model'].split(':')[-1]}: coverage {row['original']['coverage']} -> "
              f"{row['with_cruxes']['coverage']}, {row['cruxes']} cruxes, pick kept "
              f"{row['original_pick'] == row['new_pick']}, ${spent:.2f} so far", flush=True)


if __name__ == "__main__":
    main()
