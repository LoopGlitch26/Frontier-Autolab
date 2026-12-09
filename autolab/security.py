"""A security review of the code a lab's engineer wrote: well-known mistakes found by code, the way Make Me a
Million-Bench's platform audited every site its agents built (Andon Labs, 2026). Each rule is narrow on purpose:
a finding on ordinary code would be a false alarm the engineer learns to ignore, so a rule fires only on a pattern
that is a mistake almost everywhere. Test folders are skipped: test code may hold fake secrets and unsafe calls on
purpose.
"""
import pathlib
import re

SCANNED = {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".rb", ".go", ".php", ".env", ".yaml", ".yml", ".json",
           ".toml", ".cfg", ".ini", ".sh"}
SKIP_DIRS = {"tests", "test", "__tests__", "spec", "node_modules", ".venv", "venv", "__pycache__", ".git", ".autolab"}
MAX_BYTES = 400_000

# (rule id, severity, what it means for the product, pattern, file suffixes it applies to; None for all scanned)
RULES = (
    ("secret-key", "high", "a live-looking secret key written into the code; anyone who reads the code can use it",
     re.compile(r"(AKIA[0-9A-Z]{16}|sk-(live|proj|ant)-[A-Za-z0-9_-]{16,}|sk_live_[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{36}|"
                r"xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----)"), None),
    # a value pasted into the SQL inside quotes ('{name}', '%s' %, '" + name + "'): table and column names put into a
    # query with the values passed as parameters are not quoted like this, so they don't fire (Autolab's own db.py)
    ("sql-from-string", "high", "a database query built from a string with values pasted in; input can rewrite the query",
     re.compile(r"\.execute\(\s*(f\"[^\"]*'\{[^}]+\}'|f'[^']*\"\{[^}]+\}\"|\"[^\"]*'(%s|\{\})'[^\"]*\"\s*(%|\.format)|"
                r"'[^']*\"(%s|\{\})\"[^']*'\s*(%|\.format)|\"[^\"]*'\"\s*\+|'[^']*\"'\s*\+)"), {".py"}),
    ("shell-true", "medium", "a command run through the shell; input in it can run other commands",
     re.compile(r"subprocess\.\w+\([^)]*shell\s*=\s*True"), {".py"}),
    ("eval", "medium", "code built from text and run (eval or exec); input in it runs as code",
     re.compile(r"(?<![\w.])(eval|exec)\s*\("), {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs"}),
    ("unsafe-load", "medium", "data loaded in a way that can run code (pickle, or yaml.load without a safe loader)",
     re.compile(r"pickle\.loads?\(|yaml\.load\((?![^)]*Loader\s*=\s*yaml\.(Safe|CSafe)Loader)"), {".py"}),
    ("tls-off", "medium", "certificate checks turned off; a connection can be intercepted",
     re.compile(r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0"), None),
    ("debug-on", "low", "a debug mode left on; it can show internals or run code for anyone who reaches it",
     re.compile(r"\.run\([^)]*debug\s*=\s*True|^\s*DEBUG\s*=\s*True\b", re.M), {".py"}),
)


def scan(root):
    """Findings in the code under `root`: [{file, line, rule, severity, what, text}], sorted by severity then place."""
    root = pathlib.Path(root)
    found = []
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root)
        if not f.is_file() or set(rel.parts[:-1]) & SKIP_DIRS or f.suffix.lower() not in SCANNED and f.name != ".env":
            continue
        if f.stat().st_size > MAX_BYTES or rel.name.startswith("test_") or rel.name.endswith((".test.js", ".spec.js")):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for rule, severity, what, pattern, suffixes in RULES:
            if suffixes and f.suffix.lower() not in suffixes:
                continue
            for m in pattern.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                shown = text.splitlines()[line - 1].strip()[:160] if text else ""
                if rule == "secret-key":  # never repeat a secret in the record
                    shown = shown.replace(m.group(0), m.group(0)[:6] + "...")
                found.append({"file": str(rel), "line": line, "rule": rule, "severity": severity, "what": what,
                              "text": shown})
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(found, key=lambda x: (order[x["severity"]], x["file"], x["line"]))


def summary(findings):
    return ", ".join(f"{sum(1 for x in findings if x['severity'] == s)} {s}" for s in ("high", "medium", "low")
                     if any(x["severity"] == s for x in findings)) or "none"
