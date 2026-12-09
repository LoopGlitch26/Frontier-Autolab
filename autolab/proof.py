"""Claims that carry their proof (docs/architecture/record.md, part 3), after the proof-carrying message protocol
(arXiv 2610.39109).

When a role tells another role, or the person, that something happened, the claim names its evidence, and code checks
it against records the claiming role could not write: what the engine ran, fetched, computed or recorded, and what the
person answered, pasted in or marked. A role's own account of its work never proves anything.

Each claim gets one of three results, in this order of checks: failed when it is malformed; unproven when it names no
evidence; failed when its evidence does not exist or contradicts it; then proven only when the record says exactly what
the claim says, else unproven (the record shows less, or no longer holds).
"""
import hashlib
import math
import pathlib
import re

PROVEN, UNPROVEN, FAILED = "proven", "unproven", "failed"
RANK = {FAILED: 0, UNPROVEN: 1, PROVEN: 2}
TYPES = ("quote", "number", "score", "tests_passed", "reply", "sent", "approved", "file")
PLAIN_PATH = re.compile(r"^(?!/)(?!.*(?:^|/)\.\.(?:/|$))[\w.\- /]{1,200}$")


def check(db, lab_id, claim, ops=None, workspace=None):
    """(result, why) for one claim {"type", "args"}. `ops` is the running company (pursuits) when it is newer than the
    database; `workspace` is the lab's folder, for file claims."""
    if not isinstance(claim, dict) or claim.get("type") not in TYPES or not isinstance(claim.get("args"), dict):
        return FAILED, f"a claim is {{\"type\": one of {', '.join(TYPES)}, \"args\": {{...}}}}"
    args = claim["args"]
    return globals()["_" + claim["type"]](db, lab_id, args, ops, workspace)


def summary(results):
    """The weakest result of several claims: what a message carrying them can be treated as."""
    return min((r for r, _ in results), key=RANK.get, default=PROVEN)


def _text(value):
    return value if isinstance(value, str) and value.strip() else None


def _norm(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def _claim(db, lab_id, args, kinds):
    cid = _text(args.get("claim_id"))
    if cid is None:
        return None, (UNPROVEN, "it names no claim_id as evidence")
    row = db.one("SELECT * FROM claims WHERE id = ? AND lab_id = ?", cid, lab_id)
    if row is None or row["type"] not in kinds:
        return None, (FAILED, f"there is no {' or '.join(kinds)} claim {cid} in this lab")
    if row["status"] != "verified":
        return None, (UNPROVEN, f"claim {cid} no longer holds on its saved page")
    return row, None


def _quote(db, lab_id, args, ops, workspace):
    row, bad = _claim(db, lab_id, args, ("quote",))
    if bad:
        return bad
    said = args.get("text")
    if said is not None and _norm(said) not in _norm(row["content"]):
        return FAILED, f"claim {row['id']} does not say that"
    return PROVEN, f"quote {row['id']} is on its saved page"


def _number(db, lab_id, args, ops, workspace):
    value = args.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return FAILED, "a number claim needs a finite value"
    row, bad = _claim(db, lab_id, args, ("data", "derived", "metric", "computed"))
    if bad:
        return bad
    if row["value"] is None or not math.isclose(row["value"], value, rel_tol=1e-9, abs_tol=1e-9):
        return FAILED, f"claim {row['id']} is {row['value']}, not {value}"
    return PROVEN, f"code computed {row['value']} ({row['id']})"


def _score(db, lab_id, args, ops, workspace):
    bet, value = _text(args.get("bet")), args.get("value")
    if bet is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return FAILED, "a score claim needs a bet (its label or id) and a value"
    task = db.one("SELECT * FROM tasks WHERE lab_id = ? AND (id = ? OR label = ?)", lab_id, bet, bet)
    if task is None:
        return FAILED, f"there is no bet {bet} in this lab"
    if task["score"] is None:
        return UNPROVEN, f"{bet} has no score yet"
    if abs(task["score"] - value) > 0.05:
        return FAILED, f"{bet} scores {task['score']}, not {value}"
    return PROVEN, f"{bet} scores {task['score']}, computed by code"


def _tests_passed(db, lab_id, args, ops, workspace):
    tests = ((db.one("SELECT build FROM labs WHERE id = ?", lab_id) or {}).get("build") or {}).get("tests")
    if not tests:
        return UNPROVEN, "the engine has not run the product's tests"
    command = args.get("command")
    if command is not None and command != tests.get("command"):
        return UNPROVEN, f"the engine ran {tests.get('command')!r}, not {command!r}"
    if not tests.get("passed"):
        return FAILED, f"the engine ran {tests.get('command')!r} and it failed"
    return PROVEN, f"the engine ran {tests.get('command')!r}: {tests.get('ran', 0)} tests passed"


def _pursuit(db, lab_id, args, ops):
    pid = _text(args.get("pursuit"))
    if pid is None:
        return None, (FAILED, "it names no pursuit")
    ops = ops if ops is not None else (db.one("SELECT ops FROM labs WHERE id = ?", lab_id) or {}).get("ops") or {}
    found = next((p for p in ops.get("pursuits") or [] if p.get("id") == pid), None)
    if found is None:
        return None, (FAILED, f"there is no pursuit {pid}")
    return found, None


def _reply(db, lab_id, args, ops, workspace):
    p, bad = _pursuit(db, lab_id, args, ops)
    if bad:
        return bad
    if not _text(p.get("reply")):
        return UNPROVEN, f"no reply from {p.get('who') or p['id']} is on record"
    return PROVEN, f"the founder pasted in {p.get('who') or p['id']}'s reply"


def _sent(db, lab_id, args, ops, workspace):
    p, bad = _pursuit(db, lab_id, args, ops)
    if bad:
        return bad
    if p.get("status") in ("sent", "replied"):
        return PROVEN, f"the founder marked the message to {p.get('who') or p['id']} sent"
    if p.get("status") == "approved":
        return UNPROVEN, f"the message to {p.get('who') or p['id']} was approved but not marked sent"
    return FAILED, f"the message to {p.get('who') or p['id']} was not approved"


def _approved(db, lab_id, args, ops, workspace):
    kind = _text(args.get("kind"))
    if kind is None:
        return FAILED, "an approved claim names the kind of question"
    rows = db.all("SELECT answer FROM approvals WHERE lab_id = ? AND kind = ? AND status = 'answered'", lab_id, kind)
    if not rows:
        return UNPROVEN, f"the founder has answered no {kind} question"
    answer = args.get("answer")
    if answer is not None and all(r["answer"] != answer for r in rows):
        return FAILED, f"the founder never answered {answer!r} to a {kind} question"
    return PROVEN, f"the founder answered a {kind} question" + (f" {answer!r}" if answer is not None else "")


def _file(db, lab_id, args, ops, workspace):
    path, digest = _text(args.get("path")), _text(args.get("sha256"))
    if path is None or digest is None or not PLAIN_PATH.match(path):
        return FAILED, "a file claim needs a plain relative path and its sha256"
    if workspace is None:
        return UNPROVEN, "the lab's folder is not at hand to check"
    root = pathlib.Path(workspace).resolve()
    target = (root / path).resolve()
    if root not in target.parents or not target.is_file():
        return FAILED, f"there is no file {path} in the lab's folder"
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != digest.lower():
        return FAILED, f"{path} has sha256 {actual[:12]}..., not {digest[:12]}..."
    return PROVEN, f"{path} is in the lab's folder with that sha256"
