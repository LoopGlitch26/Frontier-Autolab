"""python -m autolab serve [--port 7341]
python -m autolab backtest --cohort cases.json --models provider:model,... --name-model provider:model --budget 5
python -m autolab seal --cases fresh.json --models provider:model,... --question "..." --budget 1 --name launches
python -m autolab mmm-bench --models dry --out runs/mmm-dry"""

import argparse
import json

from .daemon import serve


def backtest(a):
    from . import forecast, org
    from .keys import KeyStore
    from .providers import make_provider
    from .store import data_home

    store = KeyStore(data_home())
    provider = lambda ref: make_provider(*org.split_model(ref), store)  # noqa: E731
    cases = json.load(open(a.cohort, encoding="utf-8"))
    report = forecast.run_backtest(cases, {ref: provider(ref) for ref in a.models.split(",")}, provider(a.name_model),
                                   a.budget, a.question, a.name_question, split_year=a.split_year,
                                   recogniser=provider(a.recogniser) if a.recogniser else None)
    json.dump(report, open(a.out, "w", encoding="utf-8"), indent=1)
    for row in report["rows"]:
        print(json.dumps({k: v for k, v in row.items()}))
    for note in report["notes"]:
        print("-", note)
    print(f"spent ${report['spent']:.2f}; tuned on {report['tune_cases']}, judged on {report['test_cases']}; report: {a.out}")


def seal(a):
    import datetime
    import hashlib

    from . import forecast, org
    from .keys import KeyStore
    from .providers import make_provider
    from .store import data_home

    store = KeyStore(data_home())
    provider = lambda ref: make_provider(*org.split_model(ref), store)  # noqa: E731
    cases = json.load(open(a.cases, encoding="utf-8"))
    out = forecast.seal(cases, {ref: provider(ref) for ref in a.models.split(",")}, a.question, tuple(a.keys.split(",")),
                        a.budget, recogniser=provider(a.recogniser) if a.recogniser else None)
    out["sealed_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    folder = data_home() / "sealed"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{out['sealed_at'][:10]}-{a.name}.json"
    if path.exists():
        raise SystemExit(f"{path} exists: a sealed file is never overwritten")
    data = json.dumps(out, indent=1, sort_keys=True).encode("utf-8")
    path.write_bytes(data)
    for note in out["notes"]:
        print("-", note)
    print(f"sealed {len(out['combined'])} of {len(cases)} cases at {out['sealed_at']}, spent ${out['spent']:.2f}")
    print(f"{path}\nsha256 {hashlib.sha256(data).hexdigest()}")


def main():
    ap = argparse.ArgumentParser(prog="autolab", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="start the daemon and the web interface")
    s.add_argument("--port", type=int, default=7341)
    b = sub.add_parser("backtest", help="score estimators against real outcomes (spends model money up to --budget)")
    b.add_argument("--cohort", required=True, help="JSON list of cases: id, year, label, text, name_text, industry, region")
    b.add_argument("--models", required=True, help="comma-separated provider:model references")
    b.add_argument("--name-model", required=True, help="the model for the memory check (names only)")
    b.add_argument("--budget", type=float, required=True, help="dollars; the run stops before passing it")
    b.add_argument("--question", required=True)
    b.add_argument("--name-question", required=True)
    b.add_argument("--split-year", type=int, default=2019, help="settings are chosen before this year, judged from it")
    b.add_argument("--recogniser", help="a model asked to name each company; scores are repeated without those")
    b.add_argument("--out", default="backtest-report.json")
    z = sub.add_parser("seal", help="forecast cases nobody can know yet; the file is written once, with its hash")
    z.add_argument("--cases", required=True, help="JSON list of cases: id, text, name_text, launched")
    z.add_argument("--models", required=True)
    z.add_argument("--question", required=True)
    z.add_argument("--keys", default="p", help="comma-separated probabilities asked per case")
    z.add_argument("--budget", type=float, required=True)
    z.add_argument("--recogniser")
    z.add_argument("--name", required=True, help="a short name for this sealed set")
    m = sub.add_parser("mmm-bench", help="each model runs one lab per Make Me a Million-Bench sector, then 24 simulated "
                                         "months; writes a leaderboard (a real model spends up to --cap a lab)")
    m.add_argument("--models", required=True, help="comma-separated: dry, or provider:model references")
    m.add_argument("--out", required=True, help="folder for report.md, results.json and the bench's own labs")
    m.add_argument("--sectors", default=",".join(["software", "goods", "marketplace", "services", "filings"]))
    m.add_argument("--cap", type=float, default=6.0, help="dollars of model spend a lab may use (Sonnet 5.5, "
                   "12-06: research about $3, the simulation about $2)")
    m.add_argument("--approve", action="store_true",
                   help="answer yes in advance to each lab's question before it runs code on this machine")
    p = sub.add_parser("spectrum", help="an idea lab and a question in each of twelve fields, each lab checked by "
                                        "code against every promise Autolab makes (a real model spends up to --cap "
                                        "an idea lab and $1 a question)")
    p.add_argument("--models", required=True, help="comma-separated: dry, or provider:model references")
    p.add_argument("--out", required=True, help="folder for report.md, results.json and the spectrum's own labs")
    p.add_argument("--fields", default="all", help="comma-separated fields (default: all twelve)")
    p.add_argument("--cap", type=float, default=4.0, help="dollars of model spend an idea lab may use")
    p.add_argument("--approve", action="store_true",
                   help="answer each lab's questions in advance (code runs on this machine only in its sandbox)")
    q = sub.add_parser("ask", help="answer one question with evidence: every claim checked against its source, a "
                                   "number read by code from one; prints the answer as JSON")
    q.add_argument("question")
    q.add_argument("--model", default="dry", help="dry, or a provider:model reference")
    q.add_argument("--budget", type=float, default=2.0, help="dollars of model spend it may use; it never asks for more")
    q.add_argument("--data", help="the folder its lab is kept in (default: the app's own; the app's page doesn't list "
                                  "questions yet)")
    q.add_argument("--seconds", type=int, default=3600, help="how long to wait for the answer")
    c = sub.add_parser("check-claim", help="whether a source really holds a number or a passage someone cites; prints "
                                           "the verdict as JSON (no model is asked)")
    c.add_argument("url")
    c.add_argument("--quote", help="the passage the claim quotes")
    c.add_argument("--value", type=float, help="the number the claim states")
    a = ap.parse_args()
    if a.cmd == "check-claim":
        from . import claimcheck
        from .web import LiveWeb
        result = claimcheck.check({"url": a.url, "quote": a.quote, "value": a.value},
                                  LiveWeb(searcher=lambda q: ([], 0.0)).read)
        print(json.dumps(result, indent=1))
        raise SystemExit(0 if result["verdict"] == "holds" else 1)
    if a.cmd == "ask":
        import pathlib

        from . import bench
        from .db import DB, Bus
        from .engine import Engine
        from .store import data_home
        data = pathlib.Path(a.data) if a.data else data_home()
        data.mkdir(parents=True, exist_ok=True)
        engine = Engine(DB(str(data / "autolab.db")), Bus(), str(data), take_over=False)  # the app may be running
        lab = engine.create_lab(a.question, model=a.model, target="question", independence="independent", cycles=1,
                                spend_cap=a.budget)
        bench.wait(engine, lab, True, a.seconds)  # answers "raise the cap?" with no, as the bench does
        print(json.dumps({"lab": lab, **engine.question_result(lab)}, indent=1))
        return
    if a.cmd == "mmm-bench":
        import pathlib

        from . import bench
        out = pathlib.Path(a.out)
        results = bench.run(a.models.split(","), out, out / "data", sectors=a.sectors.split(","), cap=a.cap,
                            approve=a.approve)
        print((out / "report.md").read_text())
        print(f"{len(results['labs'])} labs; {out / 'results.json'}")
        return
    if a.cmd == "spectrum":
        import pathlib

        from . import spectrum
        out = pathlib.Path(a.out)
        fields = list(spectrum.FIELDS) if a.fields == "all" else a.fields.split(",")
        results = spectrum.run(a.models.split(","), out, out / "data", fields=fields, cap=a.cap, approve=a.approve)
        print((out / "report.md").read_text())
        print(f"{len(results['labs'])} labs; {out / 'results.json'}")
        return
    if a.cmd == "serve":
        serve(a.port)
    elif a.cmd == "backtest":
        backtest(a)
    elif a.cmd == "seal":
        seal(a)


if __name__ == "__main__":
    main()
