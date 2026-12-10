"""The workspace store: lab runs read from disk.

A workspace is a folder under runs/. Runs 001-004 are read in the layout they were written in; the
v2 engine will write the same files. Scores come in two CSV layouts; both are normalized here, and the
total is recomputed in code (subscore sum x 2) next to the total the judge reported.
"""

import csv
import errno
import json
import os
import pathlib
import re

from .eras import ERAS

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

ROOT = pathlib.Path(__file__).resolve().parent.parent


def data_home():
    """Where the app keeps its labs and keys: $AUTOLAB_HOME if set; else .autolab beside the code in a checkout of the
    repository, as it always was; else ~/.autolab, so an installed copy never writes inside Python's packages."""
    if os.environ.get("AUTOLAB_HOME"):
        return pathlib.Path(os.environ["AUTOLAB_HOME"]).expanduser()
    if (ROOT / ".git").exists():
        return ROOT / ".autolab"
    return pathlib.Path.home() / ".autolab"


def hold_folder(path):
    """Takes the kernel's lock on a folder for as long as the returned descriptor stays open: the app's data folder
    (one app per folder), or a lab's folder (one process runs a lab). None when another process holds it. The kernel
    holds it, so it ends with the process however that ends, and removing or replacing a file can't lift it."""
    if fcntl is None:  # lean: no fcntl on Windows, so nothing is held there; Windows is not yet tested
        return -1
    fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        if e.errno in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES):
            os.close(fd)
            return None
        # lean: a filesystem that can't lock (some network drives) runs unguarded, as every copy did before 0.2.1
    return fd


def held_elsewhere(path):
    """Whether another process holds the folder's lock (`hold_folder`); a quick try, let go at once. A folder that
    can't be opened (its permissions, or removed meanwhile) is held by no one: the app must still start."""
    if fcntl is None or not pathlib.Path(path).is_dir():
        return False
    try:
        fd = hold_folder(path)
    except OSError:
        return False
    if fd is None:
        return True
    os.close(fd)
    return False


ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

# (file stem, label, role), in reading order
DOCS = [
    ("world_briefing", "World briefing", "The Record"),
    ("memo_frontier", "Frontier Research memo", "Frontier Research"),
    ("memo_product", "Product & Engineering memo", "Product & Engineering"),
    ("memo_market", "Market & Capital memo", "Market & Capital"),
    ("red_team", "Red Team critique", "Red Team"),
    ("board_decision", "Board decision", "Board"),
    ("reveal", "Reveal and score", "Judge"),
]
TRAINING = ("frontier_accuracy", "timing", "layer_choice", "reinvention_courage", "hindsight_leakage")
AUDIT = ("playbook_consistency", "plausibility", "non_consensus", "layer_choice", "grounded")


def _read(path):
    return path.read_text(encoding="utf-8") if path.is_file() else None


def _num(value):
    try:
        return float(value) if value not in (None, "") else None
    except ValueError:
        return None


class Store:
    def __init__(self, runs_dir=None):
        self.runs = pathlib.Path(runs_dir) if runs_dir else ROOT / "runs"

    def _dir(self, run_id):
        if not ID_RE.match(run_id or ""):
            raise KeyError(run_id)
        path = self.runs / run_id
        if not (path / "scores.csv").is_file():
            raise KeyError(run_id)
        return path

    def _meta(self, path):
        readme = _read(path / "README.md") or ""
        heading = re.search(r"^# (.+)$", readme, re.M)
        paras = [p.strip() for p in re.split(r"\n\s*\n", readme) if p.strip() and not p.lstrip().startswith("#")]
        config = json.loads(_read(path / "config.json") or "{}")
        mock = bool(config.get("dry_run"))
        title = heading.group(1).strip() if heading else path.name.replace("run-", "Run ").replace("-", " ")
        if mock:
            title = "Harness dry run"
        description = re.sub(r"^Description:\s*", "", paras[0]) if paras else ""
        if mock:
            description = "Offline test of the v1 harness with a mock model; placeholder text and random scores."
        return {"title": title, "description": description, "kind": "mock" if mock else "record"}

    def scores(self, run_id):
        """Era key -> {mode, company, year, total, computed_total, subscores}."""
        out = {}
        with open(self._dir(run_id) / "scores.csv", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if "sub1_name" in row:
                    subs = {}
                    for i in range(1, 6):
                        name = (row.get(f"sub{i}_name") or "").replace("_10_is_none", "")
                        if name:
                            subs[name] = _num(row.get(f"sub{i}"))
                else:
                    subs = {k: _num(row.get(k)) for k in TRAINING + AUDIT if _num(row.get(k)) is not None}
                names = TRAINING if row.get("mode") == "training" else AUDIT
                parts = [subs.get(k) for k in names]
                computed = 2 * sum(parts) if None not in parts else None
                out[row["era"]] = {
                    "mode": row.get("mode"),
                    "company": row.get("company") or None,
                    "year": row.get("year") or None,
                    "total": _num(row.get("total")),
                    "computed_total": computed,
                    "subscores": subs,
                }
        return out

    def list(self):
        items = []
        for path in sorted(self.runs.iterdir()) if self.runs.is_dir() else []:
            try:
                scores = self.scores(path.name)
            except KeyError:
                continue
            totals = [s["computed_total"] for s in scores.values() if s["mode"] == "training"]
            totals = [t for t in totals if t is not None]
            items.append({
                "id": path.name,
                **self._meta(path),
                "status": "done",
                "eras_done": len(scores),
                "eras_total": len(ERAS),
                "training_mean": round(sum(totals) / len(totals), 1) if totals else None,
            })
        return items

    def workspace(self, run_id):
        path = self._dir(run_id)
        scores = self.scores(run_id)
        eras = []
        for e in ERAS:
            s = scores.get(e.key, {})
            year = s.get("year") or (re.search(r"\d{4}", e.start) or [None])[0]
            eras.append({
                "key": e.key,
                "start": e.start,
                "year": year,
                "mode": e.mode,
                "window_end": e.window_end,
                "company": s.get("company"),
                "total": s.get("total"),
                "computed_total": s.get("computed_total"),
                "has_docs": (path / "eras" / e.key).is_dir(),
            })
        return {
            "id": run_id,
            **self._meta(path),
            "eras": eras,
            "playbook": _read(path / "playbook.md"),
            "company_state": _read(path / "company_state.md"),
            "roster": _read(path / "roster.md"),
            "synthesis": _read(path / "final_synthesis.md"),
        }

    def era(self, run_id, era_key):
        path = self._dir(run_id)
        era = next((e for e in ERAS if e.key == era_key), None)
        if era is None:
            raise KeyError(era_key)
        docs = []
        for stem, label, role in DOCS:
            text = _read(path / "eras" / era_key / f"{stem}.md")
            if text is not None:
                docs.append({"stem": stem, "label": label, "role": role, "text": text})
        return {"key": era.key, "start": era.start, "mode": era.mode, "documents": docs,
                "score": self.scores(run_id).get(era_key)}

    def fingerprint(self):
        """Changes whenever a run file is added, removed or written."""
        latest, count = 0.0, 0
        for p in self.runs.rglob("*") if self.runs.is_dir() else []:
            if p.is_file():
                count += 1
                latest = max(latest, p.stat().st_mtime)
        return f"{count}:{latest:.3f}"
