"""Checks a Frontier Autolab lab export offline, with nothing but Python 3. Every export carries a copy of this file as
verify.py: unzip the export and run `python3 verify.py` in the lab's folder (or `python3 verify.py <folder>`).

It checks what the lab itself kept, without trusting the app that made it:
1. the record: each entry's hash covers the one before, so an entry changed, removed or added after it was written
   shows;
2. the files: each file the lab wrote matches the sha256 the record holds for its last write;
3. the Tracekit bundles: each matches the sha256 the record holds. Their signatures, made by a process outside the
   lab, are checked with Tracekit itself: the commands are printed at the end.

Exit 0 when everything holds, 1 when something does not, 2 when the folder is not a lab export.
"""
import hashlib
import json
import pathlib
import sys


def entry_hash(prev, entry):
    """As the lab computed it (autolab/db.py, DB._entry_hash)."""
    body = json.dumps({k: entry[k] for k in ("seq", "run", "key", "kind", "data", "cost")}, sort_keys=True,
                      separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((prev + body).encode("utf-8")).hexdigest()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(folder):
    """-> (problems, lines to print, tracekit commands)."""
    record = json.loads((folder / "record.json").read_text(encoding="utf-8"))
    rows, problems, lines, commands = record.get("record") or [], [], [], []
    prev = ""
    for i, e in enumerate(rows):
        try:
            intact = e["seq"] == i and e["prev"] == prev and e["hash"] == entry_hash(prev, e)
        except (KeyError, TypeError):
            intact = False
        if not intact:
            problems.append(f"record entry {i} is not as it was written: the record was changed after the fact")
            break
        prev = e["hash"]
    else:
        lines.append(f"record: {len(rows)} entries, each as it was written (head {prev[:12] or 'none'})")
    # the entries are read as data that may have been tampered with: anything malformed is a problem, never a crash
    entries = [e for e in rows if isinstance(e, dict) and isinstance(e.get("data"), dict)]
    if len(entries) < len(rows):
        problems.append(f"{len(rows) - len(entries)} record entries are malformed")
    written = {e["data"]["path"]: e["data"].get("sha256") for e in entries
               if e.get("kind") == "file" and isinstance(e["data"].get("path"), str)}
    for path, digest in sorted(written.items()):
        f = folder / "workspace" / path
        if not f.is_file():
            problems.append(f"{path}: the lab wrote it, and it is missing here")
        elif sha256(f) != digest:
            problems.append(f"{path}: changed since the lab wrote it")
    if written:
        lines.append(f"files: {len(written)} the lab wrote, checked against the record")
    workspace = folder / "workspace"
    others = sorted(str(f.relative_to(workspace)) for f in workspace.rglob("*")
                    if f.is_file() and "__pycache__" not in f.parts and str(f.relative_to(workspace)) not in written) \
        if workspace.is_dir() else []
    if others:
        lines.append(f"also here, not written by the lab (yours, or from before files were recorded): {len(others)}")
    for e in entries:
        if e.get("kind") != "tracekit" or not isinstance(e["data"].get("bundle"), str):
            continue
        b, d = folder / e["data"]["bundle"], e["data"]
        if not b.is_file():
            problems.append(f"{d['bundle']}: Tracekit's bundle for {d.get('name')} is missing here")
        elif d.get("sha256") and sha256(b) != d["sha256"]:
            problems.append(f"{d['bundle']}: not the bundle the record names")
        else:
            stage = STAGES.get(d.get("name"), d.get("name"))
            lines.append(f"tracekit: {d['bundle']} ({stage}, {d.get('records')} signed records, {d.get('verdict')})")
            trust = " --trust proof/trust.json" if (folder / "proof" / "trust.json").is_file() else ""
            commands.append(f"tracekit verify {d['bundle']}{trust}")
    return problems, lines, commands


STAGES = {"research": "research", "operate": "the simulation", "week": "a real week", "terminal": "the terminal",
          "deepen": "deepening", "rejudge": "a re-judging"}


def trust_note(folder):
    """The key a bundle's signatures are checked against comes in the export for convenience; someone checking a lab
    they were sent confirms its fingerprint with the lab's owner by another channel, since whoever could change the
    bundles could change this file too (Tracekit's own advice)."""
    trust = folder / "proof" / "trust.json"
    try:
        key = json.loads(trust.read_text())["logs"][0]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return ""
    fingerprint = key.split("/k", 1)[-1].split("+", 1)[0]
    return (f"\nThe signer's key, from proof/trust.json: {fingerprint}\nIf someone sent you this lab, confirm that "
            "fingerprint with them directly, not from this export: whoever could change the bundles could change "
            "this file too.")


def main(argv):
    folder = pathlib.Path(argv[1] if len(argv) > 1 else pathlib.Path(__file__).parent)
    if not (folder / "record.json").is_file():
        print(f"{folder}: no record.json here, so this is not a lab export's folder")
        return 2
    problems, lines, commands = verify(folder)
    for line in lines:
        print("ok   " + line)
    for p in problems:
        print("FAIL " + p)
    if commands:
        print("\nTracekit's signatures (made outside the lab), checked with Tracekit:\n  " + "\n  ".join(commands)
              + trust_note(folder))
    print("\n" + ("Everything the lab kept holds." if not problems else f"{len(problems)} problems."))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
