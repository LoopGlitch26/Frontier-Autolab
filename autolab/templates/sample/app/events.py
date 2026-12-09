"""What real people do with the product: one JSON line per event, only ever appended. The log holds no email: a
person is a short hash, enough to count different people without knowing who they are."""

import hashlib
import json
import pathlib
import threading
import time

KINDS = ("visit", "signup", "use", "pay_click")
_lock = threading.Lock()


def who(text):
    """A stable, anonymous id for a person."""
    return hashlib.sha256(text.strip().lower().encode()).hexdigest()[:12] if text else ""


def log(path, kind, person=""):
    if kind not in KINDS:
        raise ValueError(f"unknown event {kind!r}")
    line = json.dumps({"t": int(time.time()), "kind": kind, "who": who(person)})
    path = pathlib.Path(path)
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
