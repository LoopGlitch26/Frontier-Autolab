"""Tracekit inside Frontier Autolab: each action the lab takes decided by Tracekit's signer before it runs and signed
after, when the person has Tracekit (docs/architecture/own-products.md). Without it, `available()` is False and the
lab runs as before, its record hash-chained by the lab alone.

The lab never runs `tracekit init` or touches hooks: setup is the person's. The dev signer starts on first use.
"""
import functools
import itertools
import json
import os
import pathlib
import shutil
import subprocess
import threading
import time

BRIDGE = pathlib.Path(__file__).with_name("tracekit_bridge.py")
PROOF_TIMEOUT = 120  # seconds `tracekit proof` may take to verify and export one run
PROOF_WAIT = 90  # seconds to wait for a signer checkpoint to cover a run just closed
PROOF_POLL = 3


@functools.lru_cache(maxsize=1)
def python():
    """The Python that has Tracekit: $TRACEKIT_PYTHON, else the interpreter of the `tracekit` command on PATH, if it
    imports Tracekit's client. None when there is none."""
    candidates = [os.environ.get("TRACEKIT_PYTHON")]
    cli = shutil.which("tracekit")
    if cli:
        try:
            first = pathlib.Path(cli).resolve().read_text(errors="replace").splitlines()[0]
            candidates.append(first[2:].strip() if first.startswith("#!") else None)
        except (OSError, IndexError):
            pass
    for py in filter(None, candidates):
        try:
            if subprocess.run([py, "-I", "-c", "import tracekit.sdk.client"], capture_output=True, timeout=30).returncode == 0:
                return py
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None


def available():
    return python() is not None and shutil.which("tracekit") is not None


class TracekitError(Exception):
    pass


class Run:
    """One Tracekit run, held by one bridge process. Calls from several threads take turns."""

    def __init__(self, agent="frontier-autolab", public_tools=None):
        """`public_tools`: the stage's own tools, when nothing private enters it (Tracekit then lets their queries to a
        site found by search through while only they run); `public` says whether the signer took them."""
        py = python()
        if not py:
            raise TracekitError("Tracekit is not installed here")
        self.proc = subprocess.Popen([py, "-I", str(BRIDGE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True)
        self.lock, self.ids = threading.Lock(), itertools.count(1)
        opened = self._ask({"op": "open", "agent": agent, **({"public_tools": public_tools} if public_tools else {})})
        self.run_id, self.public = opened["run_id"], bool(opened.get("public"))
        self.closed = False

    def _ask(self, req):
        with self.lock:
            if self.proc.poll() is not None:
                raise TracekitError("the Tracekit bridge stopped")
            self.proc.stdin.write(json.dumps(req) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        if not line:
            raise TracekitError("the Tracekit bridge stopped")
        out = json.loads(line)
        if isinstance(out, dict) and out.get("error"):
            raise TracekitError(out["error"])
        return out

    def decide(self, tool, args):
        """(call id, the signer's decision: allow, deny or ask, with its rule ids and reason)."""
        call_id = f"autolab-{next(self.ids)}"
        return call_id, self._ask({"op": "decide", "id": call_id, "tool": tool, "args": args})

    def complete(self, call_id, status="ok", result=None):
        self._ask({"op": "complete", "id": call_id, "status": status, **({"result": result} if result is not None else {})})

    def observe(self, value, source, trust="untrusted"):
        """Content that reached the lab's agents other than as a web tool's result, for Tracekit's provenance index:
        Autolab's own text and the person's words as trusted, a saved page read again as untrusted. The signer keeps
        a commitment, never the text."""
        self._ask({"op": "observe", "value": value, "source": source, "trust": trust})

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                self._ask({"op": "close"})
            finally:
                self.proc.stdin.close()
                self.proc.wait(timeout=30)
                self.proc.stdout.close()
        return self.run_id


def write_trust(path):
    """Writes the signer's trust file (`tracekit signer trust`), which `tracekit verify` needs to check a bundle: it
    pins the log key. -> the pinned key line, or None if Tracekit could not write it."""
    path = pathlib.Path(path)
    try:
        done = subprocess.run(["tracekit", "signer", "trust", "-o", str(path)], capture_output=True, text=True, timeout=60)
        if done.returncode != 0:
            return None
        return (json.loads(path.read_text()).get("logs") or [None])[0]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def prove(run_id, out_path, wait=PROOF_WAIT):
    """Verifies a finished run and exports its bundle to `out_path` (`tracekit proof`), waiting up to `wait` seconds
    for a signer checkpoint to cover the whole run, its close included (until then Tracekit says "pending", or
    "VERIFIED TO HEAD n (open)"). -> {"verified", "verdict" ("open" if no checkpoint covered the close in time), "run":
    Tracekit's summary of the run}; verified only for a final run Tracekit verified. Raises TracekitError when it could
    not check at all."""
    out_path = pathlib.Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait
    while True:
        try:
            done = subprocess.run(["tracekit", "proof", "--run", run_id, "--out", str(out_path), "--json"],
                                  capture_output=True, text=True, timeout=PROOF_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise TracekitError(f"tracekit proof: {e}") from e
        try:
            run = json.loads(done.stdout)["runs"][0]
        except (ValueError, KeyError, IndexError, TypeError):
            raise TracekitError((done.stderr or done.stdout).strip()[-500:] or f"tracekit proof exited {done.returncode}")
        # a checkpoint can come before the run's close is in the log: "VERIFIED TO HEAD n (open)" proves only part of it
        if (run.get("verdict") != "pending" and run.get("state") == "final") or time.monotonic() > deadline:
            break
        time.sleep(PROOF_POLL)
    verified = (done.returncode == 0 and run.get("verdict") == "verified" and run.get("state") == "final"
                and out_path.is_file())
    return {"verified": verified, "verdict": run.get("verdict") if run.get("state") == "final" else "open", "run": run}
