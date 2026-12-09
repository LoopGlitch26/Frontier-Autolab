"""The spectrum: Autolab run across twelve fields, a founder's goal and a question in each, and every lab checked by
code against each promise Autolab makes. A promise holds or it doesn't; no model's opinion counts here.

    python -m autolab spectrum --models dry --out runs/spectrum-dry
    python -m autolab spectrum --models claude-code:claude-sonnet-5-5 --cap 4 --approve --out runs/spectrum-sonnet

The promises, as each lab is checked against them:
- record: the lab's export checks itself offline (verify.py: the hash-chained record, every file the lab wrote, the
  Tracekit bundles the record names);
- claims: every verified quote, dataset number, worked-out number and script result holds when checked again by code;
- report: every number a sentence of the final report states is in the claims that sentence cites;
- answer: a question's number is read by code from one of its verified claims, or the lab says why there is none;
- spend: the lab spent no more than its cap;
- ended: its stage ended (review, failed or stopped) with no question left waiting;
- signed: every action of every stage was decided and signed by Tracekit, when Tracekit runs.

Correctness against a hidden answer key is a sealed fact set's job; this is whether
Autolab does what it says, whatever the field.
"""
import io
import json
import pathlib
import tempfile
import zipfile

from . import bench, verify_lab
from .db import DB, Bus
from .engine import Engine, citation_problems

# one founder's goal and one question with a public, keyless source per field
FIELDS = {
    "health": ("Find a business that cuts no-shows for small dental and medical clinics in the US.",
               "How many interventional clinical studies of type 2 diabetes were first posted on ClinicalTrials.gov "
               "in 2025?"),
    "finance": ("Find a business that helps US freelancers pay their quarterly estimated taxes on time.",
                "What was India's GDP growth (annual %) in 2024, according to the World Bank?"),
    "energy": ("Find a business that helps small US manufacturers cut their electricity bills.",
               "What share of Germany's electricity came from renewables in 2023, according to Our World in Data?"),
    "education": ("Find a business that helps US community colleges place their graduates in jobs.",
                  "How many people were employed as secondary school teachers (except special and career/technical "
                  "education) in the US in May 2024, according to the BLS Occupational Employment and Wage "
                  "Statistics?"),
    "legal": ("Find a business that prepares the paperwork small restaurants need for health permits in US cities.",
              "How many documents with \"artificial intelligence\" in their title did the Federal Register publish in "
              "2025?"),
    "hardware": ("Find a business that sells replacement parts for out-of-warranty commercial kitchen equipment.",
                 "How many medical device recalls in the FDA's openFDA database were initiated in 2025?"),
    "food": ("Find a business that helps small US farms sell directly to restaurants.",
             "What was India's cereal yield (kg per hectare) in 2022, according to the World Bank?"),
    "logistics": ("Find a business that helps independent truck drivers in the US find loads for their return trips.",
                  "How many Hacker News stories submitted in 2025 (UTC) have the word \"freight\" in their title, "
                  "ignoring capitals?"),
    "media": ("Find a business that helps independent podcasters earn from their back catalogue.",
              "How many views did the English Wikipedia article \"Podcast\" get in 2025, all access, all agents?"),
    "software": ("Find a business that cuts flaky test failures for small software teams.",
                 "How many works published in 2024 does OpenAlex list with \"CRISPR\" in their title?"),
    "science": ("Find a business that helps academic labs share and resell unused equipment.",
                "How many earthquakes of magnitude 6 or more did the USGS record worldwide in 2025?"),
    "public": ("Find a business that helps small US towns apply for federal grants.",
               "How many final rules did the US Environmental Protection Agency publish in the Federal Register in "
               "2025?"),
}
KINDS = ("idea", "question")
CHECKED = ("quote", "data", "derived", "computed")   # the claim types code can check again (Engine._still_holds)


def audit(engine, lab_id):
    """Each promise for one finished lab: {promise: [held, what was found]}; a promise that doesn't apply to the lab
    (a report for a question, an answer for an idea) is left out."""
    lab, out = engine._lab(lab_id), {}
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(io.BytesIO(engine.export(lab_id))).extractall(tmp)
        problems, lines, _ = verify_lab.verify(pathlib.Path(tmp) / lab_id)
    out["record"] = [not problems, "; ".join(problems) or "; ".join(lines)]
    claims = engine.db.all("SELECT * FROM claims WHERE lab_id = ? AND status = 'verified'", lab_id)
    checked = [c for c in claims if c["type"] in CHECKED]
    failed = [c["id"] for c in checked if not engine._still_holds(c)]
    out["claims"] = [not failed, f"{len(checked) - len(failed)} of {len(checked)} hold"
                     + (f"; failed: {', '.join(failed[:5])}" if failed else "")]
    report = engine._workspace(lab_id) / "reports" / "final-report.md"
    if lab["target"] != "question" and report.is_file():
        sentences, wrong = citation_problems(
            report.read_text(encoding="utf-8"), lambda i: engine.db.one("SELECT * FROM claims WHERE id = ? AND lab_id = ?", i, lab_id))
        out["report"] = [not wrong, f"{sentences} cited sentences" + (f"; {'; '.join(wrong[:3])}" if wrong else "")]
    if lab["target"] == "question":
        r = engine.question_result(lab_id)
        number = next((c for c in r["claims"] if c["id"] == r["value_claim"]), None)
        read = r["value"] is not None and number is not None and number["value"] == r["value"]
        out["answer"] = [read or (r["value"] is None and bool(r["why_not"])),
                         f"{r['value']} read from {r['value_claim']} ({number['type']})" if read else
                         f"no number: {r['why_not']}" if r["why_not"] else
                         f"value {r['value']} from claim {r['value_claim']}, not read from a verified claim"]
    out["spend"] = [lab["spent"] <= lab["spend_cap"] + 1e-9, f"${lab['spent']:.2f} of ${lab['spend_cap']:.2f}"]
    waiting = engine.db.all("SELECT id FROM approvals WHERE lab_id = ? AND status = 'pending'", lab_id)
    out["ended"] = [lab["status"] in bench.DONE and not waiting,
                    lab["status"] + (f"; {len(waiting)} questions waiting" if waiting else "")]
    stages = [e["data"] for e in engine.db.all("SELECT data FROM record WHERE lab_id = ? AND kind = 'tracekit'", lab_id)]
    if stages:
        unsigned = sum((s.get("unsigned") or 0) + (s.get("gaps") or 0) for s in stages)
        out["signed"] = [unsigned == 0, f"{len(stages)} stages, {unsigned} steps not signed"]
    return out


def run(models, out, data, fields=tuple(FIELDS), cap=4.0, approve=False, seconds=3600, providers=None):
    """Runs one idea lab (research) and one question per field and model, audits each, and writes `out`/report.md and
    `out`/results.json after every lab, so a stop loses nothing. -> the results."""
    out, data = pathlib.Path(out), pathlib.Path(data)
    out.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    engine = Engine(DB(str(data / "autolab.db")), Bus(), str(data), providers=providers)
    rows, waited = [], 0.0
    for model in models:
        if model != "dry" and not approve:
            raise ValueError("a real-model spectrum spends up to --cap on each idea lab and $1 on each question; pass "
                             "--approve to answer its labs' questions in advance, after reading what it spends")
        for field in fields:
            for kind, text in zip(KINDS, FIELDS[field]):
                lab_id = engine.create_lab(text, world="founder", model=model,
                                           target="research" if kind == "idea" else "question",
                                           independence="independent", spend_cap=cap if kind == "idea" else 1.0,
                                           cycles=1, key=f"spectrum-{model}-{field}-{kind}")
                bench.continue_if_paused(engine, lab_id)
                bench.wait(engine, lab_id, True, seconds)
                waited = bench.through_limits(engine, lab_id, True, seconds, waited)
                if waited is None:
                    return save(out, models, fields, rows, paused=lab_id)
                lab = engine._lab(lab_id)
                rows.append({"model": model, "field": field, "kind": kind, "lab": lab_id, "status": lab["status"],
                             "spent": round(lab["spent"], 4), "promises": audit(engine, lab_id)})
                save(out, models, fields, rows)
    return save(out, models, fields, rows)


def save(out, models, fields, rows, paused=None):
    results = {"models": list(models), "fields": list(fields), "dry": all(m == "dry" for m in models), "labs": rows,
               "complete": not paused and len(rows) == len(models) * len(fields) * len(KINDS), "paused": paused}
    (out / "results.json").write_text(json.dumps(results, indent=1, default=str))
    (out / "report.md").write_text(report(results))
    return results


def report(results):
    rows = results["labs"]
    promises = [p for p in ("record", "claims", "report", "answer", "spend", "ended", "signed")
                if any(p in r["promises"] for r in rows)]
    lines = ["# The spectrum: every promise, checked by code, in every field", ""]
    if results["dry"]:
        lines += ["**Dry run:** the offline model gives fixed answers, so this shows that each promise is checked and "
                  "holds in the machinery, not how any model does in a field.", ""]
    if results.get("paused"):
        lines += [f"**Paused at the plan's usage limit** in {results['paused']}; run the same command again to carry "
                  "on.", ""]
    lines += ["## Each promise", "", "| Promise | Held | Labs it applies to |", "| --- | --- | --- |"]
    for p in promises:
        applies = [r for r in rows if p in r["promises"]]
        lines.append(f"| {p} | {sum(r['promises'][p][0] for r in applies)} | {len(applies)} |")
    lines += ["", "## Each lab", "", "| Model | Field | Kind | Status | Spent | " + " | ".join(promises) + " |",
              "| --- | --- | --- | --- | --- | " + " | ".join("---" for _ in promises) + " |"]
    for r in rows:
        cells = ["-" if p not in r["promises"] else "held" if r["promises"][p][0] else "**broken**" for p in promises]
        lines.append(f"| {r['model']} | {r['field']} | {r['kind']} | {r['status']} | ${r['spent']:.2f} | "
                     + " | ".join(cells) + " |")
    broken = [(r, p, r["promises"][p][1]) for r in rows for p in promises if p in r["promises"]
              and not r["promises"][p][0]]
    lines += ["", "## What broke", ""] + ([f"- {r['field']} {r['kind']} ({r['lab']}), {p}: {why}"
                                          for r, p, why in broken] or ["Nothing."])
    return "\n".join(lines) + "\n"
