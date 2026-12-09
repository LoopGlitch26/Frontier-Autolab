"""Checks a claim against the source it cites, by code.

The source is read and kept with its sha256; the quoted passage, when the claim gives one, is found in it; a number the
claim states is looked for in that passage (or, without a quote, anywhere in the source), read the way sources print
numbers: "$ 4,960" in a table "in millions" is 4,960,000,000, "$748.0 million" stands for anything that rounds to it,
"11.4%" is 11.4. Each verdict says what was found and where; none of it is a model's opinion. It checks any agent's
claims the same way, ours included.

    check({"url": ..., "quote": ... or None, "value": number or None}, read) -> {"verdict", ...}
    read(url) -> (text, raw bytes)
"""
import hashlib
import re

from . import data

VERDICTS = ("holds", "quote_not_found", "number_not_found", "unreachable", "nothing_to_check")
WINDOW = 400  # characters either side of a found quote in which its number must appear
WORD_SCALE = {"thousand": 1e3, "k": 1e3, "million": 1e6, "mn": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9, "b": 1e9,
              "trillion": 1e12, "tn": 1e12}
TABLE_SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9}
NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?:\s*(thousand|million|billion|trillion|mn|bn|tn|"
                    r"[kmb])\b)?", re.I)
IN_UNITS = re.compile(r"in (thousands|millions|billions)\b", re.I)


def squash(text):
    """Case, spacing, quotes and soft hyphens as no difference."""
    text = str(text).replace("­", "").replace("’", "'").replace("‘", "'")
    text = text.replace("“", '"').replace("”", '"').replace("−", "-")
    return " ".join(text.split()).casefold()


def numbers(text, scales=(1.0,)):
    """Every number in `text` as (low, high) bounds of what it can stand for, its scale word applied, and each of the
    table scales the source states; a printed number stands for anything that rounds to it."""
    out = []
    for m in NUMBER.finditer(text):
        whole, frac, word = m.group(1).replace(",", ""), m.group(2) or "", (m.group(3) or "").lower()
        value = float(f"{whole}.{frac}" if frac else whole)
        half = 0.5 * 10 ** -len(frac)
        for s in ([WORD_SCALE[word]] if word else scales):
            out.append(((value - half) * s, (value + half) * s))
    return out


def decimals(value):
    """How many decimals a claimed number states: 1942.59 states 2, 748024000.0 states none."""
    text = repr(float(value))
    return 0 if "e" in text or text.endswith(".0") else len(text.split(".")[1])


def has_number(text, value, scales=(1.0,)):
    """Whether the source prints the claimed number: the claim is within what the printed number stands for, or the
    printed number, rounded to the decimals the claim states, is the claim (a claim of 1942.59 holds against a source's
    1942.58802756191)."""
    v, d = float(value), decimals(value)
    return any(lo <= v <= hi or round(lo + (hi - lo) / 2, d) == round(v, d) for lo, hi in numbers(text, scales))


def check(claim, read):
    """A claim checked against its cited source. -> {verdict, sha256, found_at, number_where, note}."""
    url, quote, value = claim.get("url"), claim.get("quote"), claim.get("value")
    if not url or (not quote and value is None):
        return {"verdict": "nothing_to_check", "note": "a claim needs its source and a quote or a number"}
    try:
        text, raw = read(url)
    except Exception as e:  # noqa: BLE001 - any failure to read is the verdict, said as it happened
        return {"verdict": "unreachable", "note": f"{type(e).__name__}: {e}"[:300]}
    out = {"sha256": hashlib.sha256(raw).hexdigest()}
    method = claim.get("method")
    if method and value is not None:  # a number computed from the data: computed again from what the source holds now
        try:
            got = data.compute(raw, method.get("path") or "", method.get("filter") or {},
                               method.get("measure") or "count", method.get("field"), url)["value"]
        except ValueError as e:
            out.update(verdict="number_not_found", note=f"computing it again failed: {e}"[:300])
            return out
        # held to the precision the claim states, not to the engine's tolerance for its own older rounding: a claim
        # of 38514009184200 does not hold against 38514009184232.72
        same = round(got, decimals(value)) == round(float(value), decimals(value))
        out.update(verdict="holds" if same else "number_not_found", recomputed=got,
                   note="computed again from the source" + ("" if same else f": {got:g}, not {float(value):g}"))
        return out
    body = squash(text)
    scales = (1.0, *[TABLE_SCALE[u.lower()[:-1]] for u in {m.group(1) for m in IN_UNITS.finditer(text)}])
    where = body
    if quote:
        q = squash(quote)
        at = body.find(q)
        if at < 0:  # a JSON excerpt is the same data whatever its spacing
            tight_body, tight_q = re.sub(r"\s+", "", body), re.sub(r"\s+", "", q)
            at = tight_body.find(tight_q)
            body, q = (tight_body, tight_q) if at >= 0 else (body, q)
        if at < 0:
            out.update(verdict="quote_not_found", note="the quoted passage is not in the source",
                       number_elsewhere=value is not None and has_number(body, value, scales))
            return out
        out["found_at"] = at
        where = body[max(0, at - WINDOW): at + len(q) + WINDOW]
    if value is not None and not has_number(where, value, scales):
        out.update(verdict="number_not_found",
                   note="the number is not " + ("near the quoted passage" if quote else "in the source"),
                   number_elsewhere=bool(quote) and has_number(body, value, scales))
        return out
    out["verdict"] = "holds"
    return out
