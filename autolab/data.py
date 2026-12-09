"""Numbers computed by code from public datasets. A research agent names a dataset, a filter and a measure; code
counts or sums the matching rows, and the exact bytes are kept with their hash so anyone can compute the number again.
A model never types the number: on 12-04 the strongest evidence a judge saw was a trade group's survey quoted by a
trade paper, and scores stalled near 60.

Everything here reads input an agent chose, from a server anyone can run: each step takes time in proportion to the
input, a field no row has is refused rather than counted as nothing, and the agent's own words reach the judge only
quoted and cut short."""

import csv
import hashlib
import io
import itertools
import json
import math
import re
import urllib.parse

MAX_ROWS = 500_000
MEASURES = ("count", "sum", "mean", "min", "max", "value")
OPS = ("eq", "ne", "gt", "gte", "lt", "lte", "contains", "in")
MISSING = object()  # a field a row does not have


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def _text(raw):
    return raw.decode("utf-8-sig", "replace") if isinstance(raw, bytes) else raw


def _json(text):
    # Python 3.9 reads a long integer in quadratic time while holding the interpreter lock, so a reply of one
    # 800,000-digit number froze every lab for seconds (12-04 review); past 100 digits it is read as a float, which
    # becomes infinity and is not a number. NaN and Infinity tokens become null.
    try:
        return json.loads(text, parse_int=lambda s: int(s) if len(s) <= 100 else float(s),
                          parse_constant=lambda name: None)
    except RecursionError:
        raise ValueError("the JSON is nested too deeply to read") from None


def tidy(value):
    """A computed number without float noise, to 15 significant digits (so a mean of 1e-7 is not rounded to 0, and
    a sum of 0.1 and 0.2 is 0.3). 12-07: at 12 digits, the US debt to the cent came back $32.72 short."""
    return float(f"{value:.15g}")


def same(a, b):
    """Whether a number computed again is the one a claim recorded: equal but for the rounding of an older tidy (12
    significant digits, before 12-07), so a claim saved then still holds."""
    try:
        return math.isclose(float(a), float(b), rel_tol=1e-11, abs_tol=1e-12)
    except (TypeError, ValueError):
        return False


def show(value):
    """A computed number as the judge reads it: whole numbers with thousands commas, others to two places or, below
    one, to four significant digits."""
    if float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.2f}" if abs(value) >= 1 else f"{value:.4g}"


def _walk(data, path):
    """The part of a JSON reply a dotted path names ("results", "meta.count", "1" for a list's second item)."""
    for key in [k for k in (path or "").split(".") if k]:
        try:
            data = data[int(key)] if isinstance(data, list) else data[key]
        except (KeyError, IndexError, ValueError, TypeError):
            raise ValueError(f"the path {quoted(path)} is not in this JSON (stopped at {quoted(key)})") from None
    return data


def load(raw):
    """A downloaded dataset as parsed JSON, or as CSV rows. A web page, a plain-text error or broken JSON is refused,
    so nothing that is not data is saved or counted."""
    text = _text(raw)
    if text.lstrip()[:1] == "<":  # on 12-04 the Census API answered a keyless call with a "Missing Key" web page
        title = re.search(r"(?i)<title[^<>]*>([^<]*)</title>", text)  # linear: neither part can cross a "<"
        raise ValueError("this address returned a web page, not JSON or CSV data"
                         + (f" ({' '.join(title.group(1).split())[:80]})" if title else ""))
    if text.lstrip()[:1] in ("[", "{"):
        return _json(text)
    try:
        reader = csv.DictReader(io.StringIO(text))
        if len(reader.fieldnames or []) < 2:  # a plain-text error message reads as a one-column table
            raise ValueError(f"this is not JSON, and not a CSV table with columns: {quoted(text, 120)}")
        return list(itertools.islice(reader, MAX_ROWS + 1))  # 15 MB of tiny rows took 1.9 GB as a full list
    except csv.Error as e:
        raise ValueError(f"the CSV could not be read: {e}") from None


def parse_rows(raw, path=""):
    """The rows of a JSON or CSV dataset. For JSON, `path` (dotted, e.g. "results" or "data.items") leads to the list;
    without one, the first list of objects found is used. A list of lists whose first row names the columns (the
    Census API's shape) becomes records. Past MAX_ROWS the dataset is refused, never counted in part."""
    return _rows(_walk(load(raw), path))


def _rows(data):
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict)), None)
        if data is None:
            raise ValueError("no list of records in this JSON; give a path to it")
    if not isinstance(data, list):
        raise ValueError("the path does not lead to a list of records")
    if len(data) > MAX_ROWS + 1:  # counted before anything is dropped (+1: a header row)
        raise ValueError(f"the dataset has more than {MAX_ROWS:,} rows; filter it in the address and try again")
    if data and isinstance(data[0], list):
        rows = [dict(zip(map(str, data[0]), r)) for r in data[1:] if isinstance(r, list)]
    else:
        rows = [r for r in data if isinstance(r, dict)]
    if not rows:
        raise ValueError("the dataset has no rows; if the reply states a total, read it with measure value")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"the dataset has more than {MAX_ROWS:,} rows; filter it in the address and try again")
    return rows


def field_value(row, field):
    """A field's value: the column of exactly that name, else a dotted name reaches into nested records
    ("address.state"), and through a list of records takes the field from each ("interventions.name" -> every
    intervention's name); MISSING when the row has neither."""
    field = str(field)
    if field in row:
        return row[field]
    value = row
    for key in field.split("."):
        if isinstance(value, list):
            value = [v[key] for v in value if isinstance(v, dict) and key in v]
            if not value:
                return MISSING
            continue
        if not isinstance(value, dict) or key not in value:
            return MISSING
        value = value[key]
    return value


def _number(value):
    """A number as data writes it ("1,200", "$1,200", "(1,200)" for an accounting negative); never NaN or infinity."""
    if value is MISSING or value is None:
        return None
    text = str(value).replace(",", "").replace("$", "").strip()
    if text[:1] == "(" and text[-1:] == ")":
        text = "-" + text[1:-1]
    try:
        n = float(text)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _matches(value, op, target):
    if value is MISSING or value is None:  # an empty field equals nothing, so it only passes "ne"
        return op == "ne"
    if op == "in":
        return str(value).strip().lower() in {str(t).strip().lower() for t in (target if isinstance(target, list) else [target])}
    if op == "contains":
        return str(target).lower() in str(value).lower()
    a, b = _number(value), _number(target)
    if op in ("gt", "gte", "lt", "lte"):
        if a is None or b is None:
            return False
        return {"gt": a > b, "gte": a >= b, "lt": a < b, "lte": a <= b}[op]
    same = a == b if a is not None and b is not None else str(value).strip().lower() == str(target).strip().lower()
    return same if op == "eq" else not same


def _known(rows, field):
    """Refuse a field no row has: a misspelled name would otherwise count nothing, or everything with "ne"."""
    if not any(field_value(r, field) is not MISSING for r in rows):
        names = ", ".join(quoted(k, 40) for k in list(rows[0])[:30])
        raise ValueError(f"no row has a field named {quoted(field)}; the first row's fields are: {names}")


def _conditions(filters):
    if not isinstance(filters or {}, dict):
        raise ValueError('filter is an object: {"field": value} or {"field": {"gt": 10}}')
    conds = []
    for field, cond in (filters or {}).items():
        for op, target in (cond.items() if isinstance(cond, dict) else [("eq", cond)]):
            if op not in OPS:
                raise ValueError(f"unknown filter {quoted(op)}; use one of: {', '.join(OPS)}")
            conds.append((field, op, target))
    return conds


def select(rows, filters):
    """Rows matching every filter: {field: value} for equality, or {field: {op: value}} with op in OPS."""
    conds = _conditions(filters)
    for field, _, _ in conds:
        _known(rows, field)
    return [r for r in rows if all(_matches(field_value(r, f), op, t) for f, op, t in conds)]


def measure(rows, how="count", field=None):
    """(value, rows used): the count of rows, or the sum/mean/min/max of a numeric field over the rows that have a
    number in it."""
    if how not in MEASURES:
        raise ValueError(f"measure is one of: {', '.join(MEASURES)}")
    if how == "count":
        return float(len(rows)), len(rows)
    if not field:
        raise ValueError(f"{how} needs the field to compute it over")
    nums = [n for n in (_number(field_value(r, field)) for r in rows) if n is not None]
    if not nums:
        raise ValueError(f"no numbers in field {quoted(field)} among the {len(rows)} matching rows")
    value = {"sum": sum(nums), "mean": sum(nums) / len(nums), "min": min(nums), "max": max(nums)}[how]
    if not math.isfinite(value):  # 1e308 + 1e308 (12-04 review, round 2)
        raise ValueError(f"the {how} of {quoted(field)} is too large to be a number")
    return float(value), len(nums)


# a reply that holds one page of a longer list says so in its address or beside its records
PAGE_PARAMS = {"limit", "per_page", "perpage", "page_size", "pagesize", "page[size]", "rows", "size", "max",
               "maxresults", "max_results", "$limit", "$top", "top", "hitsperpage"}
TOTAL_NAMES = {"count", "total", "totalcount", "totalresults", "totalhits", "nbhits", "resultcount", "resultsetsize",
               "numfound", "recordstotal", "totalrecords", "totalitems", "totalelements", "total_count"}


def _stated_total(top, depth=3, prefix=""):
    """The largest total a JSON reply states beside its records (count, total, nbHits, meta.pagination.total...), as
    (path, value), looking three levels down."""
    found = []
    for key, value in (top.items() if isinstance(top, dict) else []):
        name = str(key).lower().replace("_", "").replace("-", "")
        if isinstance(value, dict) and isinstance(value.get("value"), (int, float)) and name in TOTAL_NAMES:
            value, key = value["value"], f"{key}.value"  # {"total": {"value": 7426}}, as search engines write it
        if isinstance(value, (int, float)) and not isinstance(value, bool) and name in TOTAL_NAMES:
            found.append((prefix + str(key), value))
        elif isinstance(value, dict) and depth > 1:
            found += [t for t in [_stated_total(value, depth - 1, f"{prefix}{key}.")] if t]
    return max(found, key=lambda t: t[1], default=None)


def _whole_list(top, rows, url):
    """Refuse to compute over one page of a longer list: on 12-04 an agent recorded "200 clinics in Texas", the 200 rows
    a registry returns per call."""
    for key, value in urllib.parse.parse_qsl(urllib.parse.urlsplit(url or "").query):
        if key.lower() in PAGE_PARAMS and value.isdigit() and int(value) == len(rows):
            raise ValueError(f"the reply holds exactly {len(rows):,} rows, the page size the address asks for "
                             f"({key}={value}), so it is one page, not the whole list: read a total the reply states "
                             "with measure value, or narrow the request until it fits in one page")
    total = _stated_total(top)
    if total and total[1] > len(rows):
        raise ValueError(f"the reply states {quoted(total[0])} = {show(total[1])} but holds {len(rows):,} rows, so it is "
                         f"one page of a longer list: read that total with measure value and path {quoted(total[0])}")


def compute(raw, path="", filters=None, how="count", field=None, url=""):
    """Everything a data claim records about one computation. "value" reads the single number at `path`, such as the
    total an API reports for a search; the others compute over the rows, refused when the rows are one page of a
    longer list (`url` is checked for a page size)."""
    if how == "value":
        value = _number(_walk(load(raw), path)) if path else None
        if value is None:
            raise ValueError("value needs a path to a single number in a JSON reply (for example meta.count)")
        return {"value": value, "rows_total": None, "rows_matched": None, "values_used": 1}  # read, not computed
    top = load(raw)
    rows = _rows(_walk(top, path))
    _whole_list(top, rows, url)
    if how != "count" and field:
        _known(rows, field)
    matched = select(rows, filters)
    value, used = measure(matched, how, field)
    return {"value": tidy(value), "rows_total": len(rows), "rows_matched": len(matched), "values_used": used}


def quoted(text, limit=60):
    """An agent's own words in a claim or an error: on one line, cut short and in quotes, so a field name cannot add a
    line that reads like evidence (12-04 review: a filter key planted a fake "computed by code" claim)."""
    return json.dumps(" ".join(str(text).split())[:limit], ensure_ascii=False)


def _target(t):
    if isinstance(t, list):
        return "[" + ", ".join(_target(x) for x in t[:10]) + (", ..." if len(t) > 10 else "") + "]"
    return show(t) if isinstance(t, (int, float)) and not isinstance(t, bool) and math.isfinite(t) else quoted(t, 40)


def describe(filters, how="count", field=None, path=""):
    """The computation in words, for the claim the judge reads."""
    if how == "value":
        return f"the number the dataset states at {quoted(path)}"
    conds = [f"{quoted(f, 40)} {'=' if op == 'eq' else op} {_target(t)}" for f, op, t in _conditions(filters)]
    what = "rows" if how == "count" else f"{how} of {quoted(field, 40)}"
    return what + (f" where {' and '.join(conds)}" if conds else "")
