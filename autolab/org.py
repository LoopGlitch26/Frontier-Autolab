"""The lab's org (the charter's 16 agents and two outside judges), its skills and models, its worlds, and the
prompt for each call."""

import json
import pathlib
import re

from harness.eras import ERAS

from .keys import CATALOG
from .sim import LOADED, OVERHEAD, RECRUITING
from .worlds import CHANNELS, LAYERS, SEGMENTS

# (role, title, department, job): agents are known by their role, never by a persona name
ROSTER = [
    ("ceo", "CEO", "Executive", "Owns the final call each cycle; protects the mission of reinvention"),
    ("cto", "CTO", "Executive", "Technical feasibility, architecture bets, build vs. wait"),
    ("chief_scientist", "Chief Scientist", "Executive", "Which scientific and technical curves are really bending"),
    ("cso", "Chief Strategy Officer", "Executive", "Positioning, where value will pool, second-order effects"),
    ("frontier_head", "Head of Frontier Research", "Frontier Research", "Scans labs, papers and prototypes for emerging capabilities"),
    ("historian", "Technology Historian", "Frontier Research", "Pattern-matches the present to past transitions"),
    ("futurist", "Futurist & Scenario Planner", "Frontier Research", "Builds three scenarios per cycle; tracks leading indicators"),
    ("measurement", "Research Scientist, Measurement", "Frontier Research", "Asks what cannot yet be measured, and who needs it measured"),
    ("vp_eng", "VP Engineering", "Product & Engineering", "What a small team can actually ship in 6 to 18 months"),
    ("product", "Head of Product", "Product & Engineering", "Wedge product, first user, pull vs. push"),
    ("infra", "Principal Infrastructure Engineer", "Product & Engineering", "Which infrastructure layer becomes unavoidable"),
    ("devrel", "Head of Developer Ecosystem", "Product & Engineering", "Platforms, standards, open source, distribution via builders"),
    ("gtm", "Head of Go-To-Market", "Market & Capital", "Who pays first, and why now"),
    ("cfo", "CFO & Capital Strategist", "Market & Capital", "Runway, capital intensity, the financing climate"),
    ("economist", "Chief Economist", "Market & Capital", "Cost curves, where margins migrate, market structure"),
    ("red_team", "Red Team Lead", "Governance", "Tries to kill every proposal; hunts for hindsight bias and hype"),
    ("record", "The Record", "Judges", "Writes the briefing; reveals what happened and scores the call"),
    ("auditor", "The Auditor", "Judges", "Stress-tests live and forecast calls; flags science fiction"),
]
DEPARTMENTS = ["Frontier Research", "Product & Engineering", "Market & Capital"]
BOARD = ["cto", "chief_scientist", "cso"]
HISTORY_SUBSCORES = ["frontier_accuracy", "timing", "layer_choice", "reinvention_courage", "hindsight_leakage"]
AUDIT_SUBSCORES = ["playbook_consistency", "plausibility", "non_consensus", "layer_choice", "grounded"]
LIVE_LABEL = {"E7": "Now"}
GROUPS = ["Executive", *DEPARTMENTS, "Governance", "Judges"]
REQUIRED = {"ceo", "red_team", "record", "auditor", "product", "vp_eng"}  # the loop cannot run without them
SKILLS_OF = {"ceo": ["contract", "layer-thinking"], "cto": ["layer-thinking"], "chief_scientist": ["scenarios"],
             "cso": ["layer-thinking"], "frontier_head": ["deep-research"], "historian": ["deep-research"],
             "futurist": ["scenarios"], "measurement": ["market-sizing"], "vp_eng": ["build-mvp"],
             "product": ["product-spec", "customer-discovery"], "infra": ["layer-thinking"],
             "devrel": ["deep-research"], "gtm": ["customer-discovery", "pricing-test"], "cfo": ["pricing-test"],
             "economist": ["market-sizing"], "red_team": ["red-team", "verify"], "record": ["deep-research"],
             "auditor": ["audit"], "idea": ["deep-research", "customer-discovery"]}
# Models are named "provider:model" (for example "anthropic:claude-sonnet-5-5" or "ollama:qwen2.5:7b"); "dry" runs
# offline. Labs made before providers named Claude Code models by these short names.
LEGACY_MODELS = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5",
                 "fable": "claude-fable-5-1"}
SKILLS_DIR = pathlib.Path(__file__).resolve().parent / "skills"


def split_model(ref):
    """("mock", None) for a dry run; otherwise (provider id, model id). The model id may itself hold colons."""
    if not ref or ref == "dry":
        return "mock", None
    if ref in LEGACY_MODELS:
        return "claude-code", LEGACY_MODELS[ref]
    pid, _, model = ref.partition(":")
    if pid not in CATALOG or not model:
        raise ValueError(f"unknown model {ref!r}: name it as provider:model")
    return pid, model


def default_roles():
    return [{"role": role, "title": title, "department": dept, "job": job, "model": "lab", "enabled": True,
             "skills": SKILLS_OF.get(role, []), "required": role in REQUIRED} for role, title, dept, job in ROSTER]


def load_roles(data_dir):
    path = pathlib.Path(data_dir) / "roles.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default_roles()


def save_roles(data_dir, roles):
    """Check an edited roster and save it; the required roles stay on, and only known models and skills are kept."""
    known = {s["name"] for s in skills(data_dir)}
    by_role, out = {r[0]: r for r in ROSTER}, []
    for i, r in enumerate(roles):
        role = str(r.get("role") or f"custom_{i}")
        title = str(r.get("title") or "").strip()[:60]
        dept = r.get("department")
        if not title or dept not in GROUPS:
            raise ValueError(f"role {role}: needs a title and a known department")
        if r.get("model", "lab") not in ("lab", "dry"):
            split_model(r["model"])  # refuses a model with no known provider
        if role not in by_role and not role.startswith("custom_"):
            raise ValueError(f"unknown role {role}")
        if role.startswith("custom_") and dept not in DEPARTMENTS:
            raise ValueError("a new role joins one of the three departments")
        out.append({"role": role, "title": title, "department": dept, "job": str(r.get("job") or "")[:300],
                    "model": r.get("model", "lab"), "enabled": bool(r.get("enabled", True)) or role in REQUIRED,
                    "skills": [x for x in r.get("skills") or [] if x in known], "required": role in REQUIRED})
    missing = REQUIRED - {r["role"] for r in out}
    if missing:
        raise ValueError(f"these roles are required: {', '.join(sorted(missing))}")
    path = pathlib.Path(data_dir) / "roles.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def skills(data_dir):
    """Skills are SKILL.md files; a copy under the data folder overrides the one that ships."""
    found = {}
    for folder in (SKILLS_DIR, pathlib.Path(data_dir) / "skills"):
        for f in sorted(folder.glob("*/SKILL.md")):
            text = f.read_text(encoding="utf-8")
            desc = re.search(r"^description:\s*(.+)$", text, re.M)
            found[f.parent.name] = {"name": f.parent.name, "description": desc.group(1) if desc else "",
                                    "body": text.split("---", 2)[-1].strip(), "path": str(f)}
    return list(found.values())


def cycles_for(world, count):
    """The cycles a lab runs: history replays the nine eras; a founder lab runs `count` live cycles."""
    if world == "history":
        eras = ERAS[:count] if count else ERAS
        return [{"k": i + 1, "label": LIVE_LABEL.get(e.key) or re.search(r"\d{4}", e.start).group(0),
                 "mode": e.mode, "start": e.start, "window_end": e.window_end} for i, e in enumerate(eras)]
    return [{"k": i + 1, "label": f"Cycle {i + 1}", "mode": "live", "start": "now", "window_end": "the next cycle"}
            for i in range(count)]


RULES = """Charter rules:
- Anti-hindsight: in a history cycle, use only facts, products, papers and people public before the decision date.
- Reinvention mandate: ask what a new startup founded today would do to make us obsolete, and whether we should become it.
- Layer thinking: capability -> adoption -> bottleneck -> layer -> data -> next capability.
- Small-team realism: the wedge must be buildable by fewer than 20 people with realistic capital.
- Playbook primacy: cite at least one Playbook lesson you apply, or argue against one.
- Future honesty: separate facts, extrapolation and speculation, with a confidence for each claim."""


def system_for(agent, skill_text=""):
    extra = f"\n\nGuidance from your skills (ways of working, not tools you can call):\n{skill_text}" if skill_text else ""
    return (f"You are the {agent['title']} ({agent['department']}) in Frontier Autolab, a lab of 16 agents that "
            f"finds, tests and builds a startup. Your job: {agent['job']}.\n\n{RULES}{extra}\n\n"
            "Reply with exactly one JSON object and nothing else.")


def world_block(lab, cycle):
    world = {"history": "history replay", "sim": "simulated market", "founder": "founder, live"}[lab["world"]]
    head = (f"Lab goal: {lab['goal']}\nWorld: {world}\n"
            f"Cycle {cycle['k']} of {lab['cycles_total']}: {cycle['label']} ({cycle['mode']}); decision date {cycle['start']}.")
    parts = [head]
    if lab.get("contract"):
        parts.append("Startup contract (frozen):\n" + "\n".join(f"- {k}: {v}" for k, v in lab["contract"].items()))
    if cycle.get("briefing"):
        parts.append(f"World briefing:\n{cycle['briefing']}")
    parts.append(f"Playbook so far:\n{lab['playbook'] or '(empty)'}")
    parts.append(f"Company state:\n{lab['company_state'] or '(new company)'}")
    return "\n\n".join(parts)


def ask(shape):
    return f"\n\nReply with one JSON object of this shape:\n{json.dumps(shape, indent=1)}"


def briefing_prompt(lab, cycle, sources):
    src = "\n\n".join(f"[{s['id']}] {s['title']}\n{s['text'][:3000]}" for s in sources)
    body = world_block(lab, {**cycle, "briefing": None})
    if sources:
        body += ("\n\nSources fetched for this cycle (quote only exact sentences from them):\n" + src)
    return body + ("\n\nWrite the world briefing for this cycle: technology, key players, research signals, capital "
                   "climate, society and regulation, as of the decision date. Cover at least eight different industries "
                   "or kinds of customer, one or two dated signals each, so no single story dominates: every department "
                   "proposes from this briefing. Quote evidence exactly." +
                   ask({"briefing": "400-700 words", "quotes": [{"source_id": "id", "quote": "exact sentence"}]}))


# Tests a bet must pass, after Make Me a Million-Bench's rules for real businesses run by AI (Andon Labs, 2026): ideas a
# customer could get from a general assistant, or that need a licence, can't be tested honestly by a lab of agents.
BET_TESTS = ("A bet must pass four tests: a customer could not get the same result by asking a general AI assistant; it "
             "needs no licence or insurance to operate; a first customer gets value within a week, not months; refunds "
             "are easy.")


def memo_prompt(lab, cycle, agent, notes, taken=(), retry=None):
    """`taken` holds the bets proposed so far this cycle, each {title, market}; `retry` names the market a first
    answer repeated, when the department is asked once more."""
    extra = f"\n\nMessages from the founder:\n{notes}" if notes else ""
    if taken:
        extra += ("\n\nBets other departments already proposed this cycle:\n"
                  + "\n".join(f"- {t['title']}" + (f" (market: {t['market']})" if t.get("market") else "") for t in taken)
                  + "\nPropose one in a market none of them has taken: a different kind of customer, not the same "
                    "customer from another angle.")
    if retry:
        extra += f"\n\nYour last proposal's market, \"{retry}\", is already taken. Propose a bet in a different market."
    # brainstorm wide, then pick and sharpen: unconstrained ideas first, then one fitted to the contract gave more
    # distinct valid ideas than step-by-step thinking (CreativeDC, arXiv 2512.23601: ~16 vs ~9 clusters, validity
    # 0.78 to 1.00), and revising a draft to differ widened coverage (Deng et al., arXiv 2602.20408)
    return world_block(lab, cycle) + extra + (
        f"\n\nWrite your view for the {agent['department']} memo in your own voice. First brainstorm three bets "
        "freely, ignoring the contract and whether they are feasible: unusual customers, unusual problems. Then pick "
        "the most promising one and sharpen it into the bet you propose: fit it to the contract, make it testable, and "
        f"make it differ from every bet already proposed. {BET_TESTS}" +
        ask({"view": "120-250 words", "brainstorm": ["three free bets, one line each"], "proposal": proposal_shape(lab),
             "playbook": "the lesson you apply or argue against"}))


def shortlist_prompt(lab, cycle, proposals, notes):
    listing = "\n".join(f"- {p['task_id']}: {p['title']} (from {p['proposer']}"
                        + (f"; market: {p['market']}" if p.get("market") else "") + f"): {p['objective']}"
                        for p in proposals)
    extra = f"\n\nMessages from the founder:\n{notes}" if notes else ""
    return world_block(lab, cycle) + extra + (
        f"\n\nProposals from the departments:\n{listing}\n\nChoose up to 5 bets to test now, no two for the same "
        "customer and problem, so the lab compares different options."
        + ask({"bets": ["task ids"], "why": "one paragraph"}))


def proposal_shape(lab):
    shape = {"title": "short", "market": "the kind of customer, 2-4 words (for example: independent pharmacies)",
             "objective": "what would be true", "test_plan": "evidence that would support or kill it"}
    if lab["world"] == "sim":
        shape["params"] = {"segment": " | ".join(SEGMENTS), "layer": " | ".join(LAYERS),
                           "channel": " | ".join(CHANNELS), "price": "monthly price in dollars"}
    return shape


NOTES_RULE = ("Notes: rewrite your working notes in every reply, up to 1,500 characters: your plan and what done means, "
              "what you know with the claim id behind each fact, what you tried and what came of it, and what is next. "
              "Your log lists only your recent steps, so your notes are how you keep the rest.")

SIM_TOOLS = f"""

You are testing one bet against a simulated market. Each reply is {{"say": "one line", "notes": "your working notes", "actions": [{{"tool": name, "args": {{...}}}}]}}.
{NOTES_RULE}
Tools:
- market_test {{"segment", "layer", "channel", "price"}}: run a pilot; code returns the bet's score (0-100, simulated
  revenue after 24 months against the best possible). You have 3 pilots for this bet. Use exactly these values:
  segment: {" | ".join(SEGMENTS)}
  layer: {" | ".join(LAYERS)}
  channel: {" | ".join(CHANNELS)}
  price: a number of dollars a month, such as 99
- add_finding {{"text", "claim_ids"}}: a conclusion that cites at least two pilot results.
- complete {{"claim_id", "summary"}}: finish with the pilot result you stand behind.
- fail {{"reason"}}: the bet does not hold up."""


# Keyless public data as the research and question tools both list it (put the search words in the address)
DATA_SOURCES = """  proof of payment: what cities, counties and states paid named vendors, from their public payment records: find one
  at api.us.socrata.com/api/catalog/v1?q=vendor+payments, then add up a vendor or a category at <its domain>/resource/
  <its id>.json?$select=sum(<amount column>),count(*)&$where=upper(<vendor column>) like '%<VENDOR>%' (URL-encode it;
  path 0.sum_<amount column>, measure value); a public competitor's revenue in its filings (below);
  money already spent: the cost of the manual workaround, from US wage data on the people paid to do the task by hand,
  api.bls.gov/publicAPI/v2/timeseries/data/OEUN0000000000000<6-digit occupation code>01 (employment) and ...04 (mean
  yearly wage) (path Results.series.0.data, measure max, field value; about 25 calls a day without a key); what US
  households spend on a category in a year, .../timeseries/data/CXU<item code>LB0101M (same path); what public
  comparables earn, data.sec.gov/api/xbrl/frames/us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax/USD/
  CY<year>.json, or .../Revenues/USD/CY<year>.json (path data, filter {"entityName": {"contains": "<company>"}},
  measure max, field val);
  buyers anywhere: businesses of a kind in a city or country from OpenStreetMap, overpass-api.de/api/interpreter?data=
  [out:json];area["name"="<city>"]["boundary"="administrative"]->.a;nwr["shop"="<kind>"](area.a);out count; (URL-encode
  the query; path elements.0.tags.total; also "amenity", "office", "craft"); registered companies by country,
  api.gleif.org/api/v1/lei-records?filter[entity.legalAddress.country]=<ISO code>&page[size]=1 (meta.pagination.total);
  country figures, api.worldbank.org/v2/country/<ISO code>/indicator/<indicator>?format=json (path 1, field value);
  pain and demand: hn.algolia.com/api/v1/search?query=...&tags=story (nbHits); api.github.com/search/repositories?q=...
  (total_count); wikimedia.org/api/rest_v1/metrics/pageviews/per-article/<language>.wikipedia/all-access/user/
  <Article>/monthly/<YYYYMMDD>/<YYYYMMDD> (path items, sum of views); api.openalex.org/works?search=... (meta.count);
  US: health providers, npiregistry.cms.hhs.gov/api/?version=2.1&taxonomy_description=...&state=<state>&limit=200 (at
  most 200 per call, so narrow the search until fewer come back); city and state open data, find a dataset at
  api.us.socrata.com/api/catalog/v1?q=..., then count it at <its domain>/resource/<its id>.json?$select=count(*)&$where=
  ... (path 0.count); company filings that mention it, efts.sec.gov/LATEST/search-index?q="..."&forms=10-K
  (hits.total.value); rules and dated changes, www.federalregister.gov/api/v1/documents.json?conditions[term]=...
  (count); trials and recalls, clinicaltrials.gov/api/v2/studies?query.term=...&countTotal=true (totalCount),
  api.fda.gov/device/recall.json?search=... (meta.results.total)."""

# What a search's total is, as both tool lists say it (12-07: two answers took a search's total for the question's own
# definition: 132 titles for an exact phrase 88 of them contain, 45 studies for a drug 38 of them list as an intervention)
SEARCH_TOTALS = """A search's stated total is its engine's reading of your words: it may stem them
  ("agent" for "agents"), match loosely, or match other fields than the one meant. When what counts is said exactly
  (by the question, or by your own definition), download the records (one page large enough to hold them all) and count
  those that meet those words with a filter (a dotted name reaches into each record of a list: "interventions.name");
  use that count, and say both numbers when they differ."""

# The research tools as every idea agent reads them. A stage's Tracekit run observes this text as the lab's own
# (trusted), so a host it names (an API below) is Autolab's word, not a page's (own-products.md)
RESEARCH_TOOLS = """
Tools:
- search {"query"}: find sources.
- fetch {"url"}: read a page; it is saved, and returns its source_id and the first part of its text.
- read {"source_id", "offset"}: read a saved page again from a character offset (4,000 characters at a time).
- cite {"source_id", "quote"}: record an exact passage (20-600 characters, appearing once in the source) as a claim.
  Quote sentences that state facts (counts, prices, rates, who pays), never menus, navigation or page furniture.
- query_data {"url", "path", "filter", "measure", "field"}: a number computed by code from a public JSON or CSV
  dataset (up to 15 MB). The exact data is saved with a fingerprint and the number becomes a claim the Red Team
  computes again; the judge sees it as primary data, stronger than any sentence on a page. "path" leads to the records
  in a JSON reply ("results"); "filter" is {"field": value} or {"field": {"gt": 10}} (eq, ne, gt, gte, lt, lte,
  contains, in); "measure" is count (the default), or sum, mean, min or max of "field", or value: the one number at
  "path", such as the total an API states ("meta.count"). A count covers only the rows downloaded: when an API returns
  its results a page at a time, read its stated total with value. """ + SEARCH_TOTALS + """ A count of buyers shows
  that a market exists; the judge asks whether customers would pay, so look first for money buyers already spend, and best of all for records
  the seller doesn't control showing buyers paying for the closest alternative. Public data that needs no key
  (put your search words in the address; check the country and the field of the bet, not only the US):
""" + DATA_SOURCES + """
- combine {"name", "claim_ids": [a, b], "op"}: code works out a multiply, divide, add, subtract, percent_change
  ((a − b) ÷ b × 100) or percent_of (a ÷ b × 100) from the numbers of two claims (data claims, metrics or other
  combined claims) and records the result with both as its source, for example workers x yearly wage = what the
  manual workaround costs a year. Never do arithmetic yourself.
- record_metric {"name", "claim_id", "index"}: code reads the index-th number from a cited quote (or a data claim's
  number); never type numbers yourself.
- record_fact {"field", "claim_id", ...}: fill the bet's fact sheet from a cited quote or a data claim; code reads
  every number. buyers / affected_pct / pain_usd_year / spend_usd_year take "index" (the index-th number in the quote) and, for a
  monthly figure, "per": "month". comparable takes "name" and "outcome" (operating, raised, acquired, shut_down):
  a similar company and how it turned out. Look for ones that shut down too: a search finds the survivors first, and
  a list of survivors says nothing about the odds. workaround takes "text": what buyers do today instead. trigger takes
  "date" (YYYY-MM) and "text": a dated change that forces buyers to act. Leave a field empty rather than guess.
- add_finding {"text", "claim_ids"}: a conclusion that cites at least two claims.
- complete {"summary"}: finish; needs at least one finding and one metric.
- fail {"reason"}: the bet does not hold up.
Run several actions per reply when you can. Prefer primary, independent sources (government data, official filings,
independent surveys) over a vendor's or advocate's own pages: the judge scores independence, and a number you compute from public data
with query_data beats any quote; a number about money buyers already spend beats a count of buyers. Besides paid rivals,
find the free workaround customers use today
(doing it themselves, or a tool or phone they already have): a bet that doesn't beat it doesn't hold."""


def idea_system(agent, world="founder", skill_text=""):
    if world == "sim":
        return system_for(agent, skill_text) + SIM_TOOLS
    return system_for(agent, skill_text) + """

You are testing one bet with tools. Each reply is {"say": "one line", "notes": "your working notes", "actions": [{"tool": name, "args": {...}}]}.
""" + NOTES_RULE + RESEARCH_TOOLS


# A question answered with evidence (12-06): the same tools and checks as a bet's,
# without a bet's framing, finished with answer instead of complete
QUESTION_TOOLS = """
Tools:
- search {"query"}: find sources.
- fetch {"url"}: read a page; it is saved, and returns its source_id and the first part of its text.
- read {"source_id", "offset"}: read a saved page again from a character offset (4,000 characters at a time).
- cite {"source_id", "quote"}: record an exact passage (20-600 characters, appearing once in the source) as a claim.
- query_data {"url", "path", "filter", "measure", "field"}: a number computed by code from a public JSON or CSV
  dataset (up to 15 MB), saved with a fingerprint as a claim anyone can compute again. "path" leads to the records in
  a JSON reply ("results"); "filter" is {"field": value} or {"field": {"gt": 10}} (eq, ne, gt, gte, lt, lte, contains,
  in); "measure" is count (the default), or sum, mean, min or max of "field", or value: the one number at "path", such
  as the total an API states ("meta.count"). A count covers only the rows downloaded: when an API returns its results
  a page at a time, read its stated total with value. """ + SEARCH_TOTALS + """ Public data that needs no key:
""" + DATA_SOURCES + """
- compute {"name", "script"}: a number computed by a Python script you write (3.12, standard library only), run in a
  container with no network and no files: `import box`; box.get(url) returns a public URL's bytes (box.get_text,
  box.get_json too), and box.answer(number, "what it is") gives the result, once, at the end. For what one download
  can't settle: every page of a paged API, every date window of a year, records matched in your own way. A search
  returns only what its engine matched, so when the question's words can sit inside longer words or other spellings
  ("ChatGPT-5" for "GPT-5"), read every record in range and match them yourself. Up to 1,000 downloads and 15
  minutes; a URL a script here already fetched comes from its saved copy. The script and every reply are saved, and
  the script runs again on them before an answer rests on its number, so it must give the same number from the same
  data (no clock, no randomness), and a number that doesn't come from what it downloaded doesn't count; what it prints
  comes back to you.
- combine {"name", "claim_ids": [a, b], "op"}: code works out a multiply, divide, add, subtract, percent_change
  ((a − b) ÷ b × 100) or percent_of (a ÷ b × 100) from the numbers of two claims and records the result with both
  as its source. Never do arithmetic yourself.
- record_metric {"name", "claim_id", "index"}: code reads the index-th number from a cited quote (or a data claim's
  number); never type numbers yourself. A number in a CSV or JSON file is read with query_data (a filter for the
  row, field for the column), not from a cited line, whose numbers run together ("2026-12-04,173.95").
- answer {"text", "claim_ids", "value_claim"}: finish with your answer: its text, the claims it rests on (at least
  one), and, when the answer is a number, value_claim: the claim whose number it is (a data, metric, combined or
  computed claim), in the unit the question asks for (a percentage in percent); code reads the number from it. When the
  question names a source (a dataset, a database, a table), the number comes from that source: a report or news page
  about it can round, revise or measure it otherwise. When a second, independent publisher states the same number,
  cite it too:
  code counts an answer two publishers agree on as corroborated, and one resting on a single publisher says so. Say
  in the text what is uncertain, and when the question can be read two ways that give different answers, say which
  reading you answered.
- fail {"reason"}: the question can't be answered from evidence you could find.
Run several actions per reply when you can. Prefer primary sources (government data, official filings, the records of
the organisation asked about) over reports about them."""


def question_system(agent, skill_text=""):
    return system_for(agent, skill_text) + """

You answer one question with evidence and tools. Each reply is {"say": "one line", "notes": "your working notes", "actions": [{"tool": name, "args": {...}}]}.
""" + NOTES_RULE + QUESTION_TOOLS


def question_prompt(task, history, last=None, saved=None, turn=0, turns=8, notes=""):
    """The question, the agent's own notes, a short log of the recent steps, the full results of the last step (so
    fetched text can be quoted exactly), the pages already saved, and how many turns are left."""
    parts = [f"The question: {task['objective']}",
             "Your notes (yours alone; rewrite them in this reply's \"notes\"):\n" + (notes or "(none yet)"),
             f"What you have done so far (short log):\n{history or '(nothing yet)'}"]
    if last:
        parts.append("Full results of your last step:\n" + "\n\n".join(
            f"{r['tool']} -> {'ok' if r['ok'] else 'error'}:\n{json.dumps(r['result'], indent=0)[:8000]}" for r in last))
    if saved:
        parts.append("Pages saved (cite from them, or read them again):\n" +
                     "\n".join(f"- {s['id']}: {s['title'] or s['url']}" for s in saved[-30:]))
    parts.append("This is your last turn: answer now, or fail with the reason." if turns - turn <= 1 else
                 f"Turn {turn + 1} of {turns}. Leave yourself a turn to answer; a question that runs out of turns "
                 "goes unanswered.")
    return "\n\n".join(parts) + "\n\nNext step?"


# the facts a judge weighs most, first: whether buyers already pay and what the problem costs them
FACT_ORDER = [("spend_usd_year", "what buyers already pay a year for the closest alternative"),
              ("pain_usd_year", "what the problem costs one buyer a year"),
              ("comparable", "a similar company and how it turned out"),
              ("workaround", "what buyers do today instead"),
              ("buyers", "how many buyers there are"),
              ("affected_pct", "the share of them who have the problem"),
              ("trigger", "a dated change that forces buyers to act")]


def fact_sheet_block(facts):
    """The bet's fact sheet so far and what is still empty, money first, so each turn goes after the evidence the
    judge still lacks (12-05: missing coverage drives the next search)."""
    facts = facts or {}
    have = [k for k, _ in FACT_ORDER if k in facts or (k == "comparable" and facts.get("comparables"))]
    empty = [f"{k} ({why})" for k, why in FACT_ORDER if k not in have]
    return ("Your fact sheet: " + (f"recorded {', '.join(have)}" if have else "nothing recorded yet")
            + (f"; still empty, most important first: {'; '.join(empty)}" if empty else "; every field is filled")
            + ". The judge's main question is whether customers would pay, so go after the money fields first.")


def idea_prompt(lab, cycle, task, history, last=None, saved=None, turn=0, turns=8, facts=None, shared=None, notes=""):
    """The bet, its fact sheet so far, the agent's own notes, numbers other bets already verified, a short log of the
    recent steps, the full results of the last step (so fetched text can be quoted exactly), the pages already saved,
    and how many turns are left."""
    bet = f"Your bet: {task['title']}\nObjective: {task['objective']}\nTest plan: {task['test_plan']}"
    if task.get("params"):
        bet += f"\nProposed market parameters (start from these): {json.dumps(task['params'])}"
    parts = [world_block(lab, cycle), bet]
    if lab.get("world") != "sim":
        parts.append(fact_sheet_block(facts))
    parts.append("Your notes (yours alone; rewrite them in this reply's \"notes\"):\n" + (notes or "(none yet)"))
    if shared:
        parts.append("Numbers other bets in this lab already verified by code (use their ids in combine or record_fact "
                     "rather than finding them again):\n" + "\n".join(f"- [{c['id']}] {c['content'][:220]}" for c in shared))
    parts.append(f"What you have done so far (short log):\n{history or '(nothing yet)'}")
    if last:
        parts.append("Full results of your last step:\n" + "\n\n".join(
            f"{r['tool']} -> {'ok' if r['ok'] else 'error'}:\n{json.dumps(r['result'], indent=0)[:8000]}" for r in last))
    if saved:
        parts.append("Pages saved in this lab (cite from them, or read them again):\n" +
                     "\n".join(f"- {s['id']}: {s['title'] or s['url']}" for s in saved[-30:]))
    left = turns - turn
    if left <= 1:
        parts.append("This is your last turn: run complete now if you have a finding and a metric, or fail with "
                     "the reason. A bet that runs out of turns fails.")
    else:
        parts.append(f"Turn {turn + 1} of {turns}. Leave yourself a turn to record a metric, add a finding and "
                     "complete; a bet that runs out of turns fails.")
    return "\n\n".join(parts) + "\n\nNext step?"


def evidence_listing(claims, sources):
    def where(c):
        b = (c.get("basis") or [{}])[0]
        if c["type"] == "quote":
            return f"quote from {sources.get(b.get('source_id')) or b.get('url') or 'a saved page'}"
        if c["type"] == "data":
            return "primary data, computed by code"
        if c["type"] == "derived":
            return "worked out by code from two verified numbers"
        if c["type"] == "computed":
            return "computed by a script from saved downloads, run again whenever it is read"
        if c["type"] == "metric":
            return "number read by code" if "claim_id" in b else "computed by the market"
        return "finding"
    return "\n".join(f"- [{c['id']}] ({where(c)}) {c['content']}" + (f" [WARNING: {c['note']}]" if c.get("note") else "")
                     for c in claims) or "(none)"


def argue_prompt(lab, cycle, task, claims, sources):
    """The case for and against one bet, from its verified evidence only (after DIALECTIC, arXiv 2603.12274)."""
    return world_block(lab, cycle) + (
        f"\n\nBet {task.get('label') or ''}: {task['title']}\nObjective: {task['objective']}\n\n"
        f"Verified evidence (the only facts you may use):\n{evidence_listing(claims, sources)}\n\n"
        "Make the strongest case FOR this bet and the strongest case AGAINST it: up to 3 arguments each. Every "
        "argument cites the claim ids it rests on. An argument against may also name evidence that is missing (for "
        "example, no buyer shown paying); cite no claims for it and say what is missing. One argument against weighs "
        "the free workaround customers use today; if no evidence covers it, that is missing evidence. Use no fact "
        "outside the list; "
        "treat a vendor's or advocate's own claims about itself as weak." +
        ask({"for": [{"text": "one argument", "claim_ids": ["clm_..."]}],
             "against": [{"text": "one argument", "claim_ids": []}]}))


def critique_prompt(lab, cycle, task, arguments, claims, sources):
    listing = "\n".join(f"- {a['id']} ({a['side']}): {a['text']} [cites: {', '.join(a['claim_ids']) or 'nothing'}]"
                        for a in arguments)
    return world_block(lab, cycle) + (
        f"\n\nBet {task.get('label') or ''}: {task['title']}\n\nEvidence:\n{evidence_listing(claims, sources)}\n\n"
        f"Arguments for and against the bet:\n{listing}\n\nScore every argument from 1 to 7 on three things: support "
        "(do its cited claims actually show what it says?), directness (does it bear on whether customers would pay: "
        "the pain, what they spend today, their budget, what the workaround costs them?), and independence (are its "
        "sources primary and independent, not the seller's own marketing? A number computed by code from public data "
        "is primary; still ask whether it measures what the argument says). An argument that cites nothing is an open "
        "question for a real test, not evidence: give it 1 on each." +
        ask({"scores": [{"id": "F1", "support": 4, "directness": 4, "independence": 4}]}))


def rests_on_line(t):
    """What a bet's case rests on, as the Red Team and the board read it (engine.load_bearing)."""
    r = t.get("rests_on")
    if not r:
        return ""
    return (f"\n    its case rests on {len(r['claims'])} claims from {len(r['publishers'])} publisher"
            f"{'' if len(r['publishers']) == 1 else 's'} ({', '.join(r['publishers'])})"
            + ("; ONE publisher: if it is wrong, the case falls" if r["single_source"] else ""))


def red_team_prompt(lab, cycle, tasks):
    listing = "\n".join(f"- {t['id']}: {t['title']} [{t['status']}] {t.get('summary') or ''}{rests_on_line(t)}"
                        for t in tasks)
    return world_block(lab, cycle) + (
        f"\n\nBets tested this cycle:\n{listing}\n\nAttack every bet: the strongest reason it fails (including the "
        "free workaround customers already use instead of paying), numeric kill criteria, and any hindsight or hype "
        f"you see. Name any bet that fails one of these: {BET_TESTS} Name any bet that makes money from people in a "
        "vulnerable moment (grief, illness, debt) and say whether it treats them fairly." +
        ask({"attacks": [{"task_id": "id", "risk": "one paragraph", "kill_criteria": "numeric"}],
             "hindsight_flags": ["text"]}))


def position_prompt(lab, cycle, tasks, critique):
    listing = "\n".join(f"- {t['id']}: {t['title']} [{t['status']}] {t.get('summary') or ''}" for t in tasks)
    return world_block(lab, cycle) + (
        f"\n\nBets and results:\n{listing}\n\nRed Team critique:\n{json.dumps(critique)}\n\n"
        "Give your board position in your own voice." + ask({"position": "80-160 words"}))


def fact_line(t, base):
    """A bet's fact sheet in one line: what was measured from quotes, what is still unknown, its base rate."""
    f = t.get("facts") or {}
    known = [f"{k}={f[k]['value']:g}" for k in ("buyers", "affected_pct", "pain_usd_year", "spend_usd_year") if k in f]
    known += [f"workaround: {f['workaround']['text']}"] if "workaround" in f else []
    known += [f"trigger {f['trigger']['date']}: {f['trigger']['text']}"] if "trigger" in f else []
    missing = [k for k in ("buyers", "affected_pct", "pain_usd_year", "spend_usd_year", "workaround", "trigger")
               if k not in f]
    gaps = (t.get("judge") or {}).get("unknowns") or []
    return (f"    facts: {'; '.join(known) or 'none measured'} | not measured: {', '.join(missing) or 'none'} | "
            + (f"base rate {base['p']:.0%} not shut down (the prior: the {base['comparables']} comparables found are all "
               "still operating, and a search finds survivors)" if base.get("survivors_only") else
               f"base rate {base['p']:.0%} not shut down (from {base['comparables']} comparables + prior)")
            + (f" | open questions: {' / '.join(gaps)}" if gaps else ""))


def chat_prompt(lab, agent, record, history, question):
    """The founder's question to one agent, answered from the lab's record only."""
    past = "\n".join(f"{'Founder' if e['kind'] == 'user' else 'You'}: {(e['body'] or {}).get('text')}" for e in history)
    decision = record["decision"]
    return (f"Lab goal: {lab['goal']}\n\nStartup contract:\n"
            + "\n".join(f"- {k}: {v}" for k, v in record["contract"].items())
            + "\n\nBets and their scores (0-100; 50 is an even case for and against):\n" + "\n".join(record["bets"])
            + (f"\n\nThe board's decision, in plain words: {decision.get('plain')}\nIts kill criteria: "
               f"{json.dumps(decision.get('kill_criteria') or [])}" if decision else "\n\nThe board has not decided yet.")
            + (f"\n\nThe pick's fact sheet:\n{record['pick']}" if record["pick"] else "")
            + ("\n\nVerified evidence (cite by id):\n" + "\n".join(f"- {e}" for e in record["evidence"])
               if record.get("evidence") else "")
            + ("\n\nYour own latest work in this lab:\n" + "\n".join(f"- {w}" for w in record["own_work"])
               if record["own_work"] else "")
            + (f"\n\nYour conversation with the founder so far:\n{past}" if past else "")
            + f"\n\nThe founder asks you, the {agent['title']}: {question}\n\nAnswer in plain words, in a few short "
              "paragraphs, from this record. When the record doesn't cover something, say so rather than guess, and "
              "never invent a number. " + CLAIMS_RULE.replace("your recommendation rests on", "your answer rests on")
            + ask({"reply": "your answer", "claims": [{"type": "score", "args": {"bet": "B1", "value": 61.2}}]}))


def decision_prompt(lab, cycle, tasks, critique, positions, notes, kill, base_rate=None, carried=None):
    def dropped(t):
        return t.get("score") is not None and t["score"] < kill
    listing = "\n".join(f"- {t['id']}: {t['title']} [{t['status']}] score={t.get('score')}"
                        f"{' DROPPED (below the kill line)' if dropped(t) else ''} {t.get('summary') or ''}"
                        + (f"\n{fact_line(t, base_rate(t.get('facts')))}" if base_rate else "") + rests_on_line(t)
                        for t in tasks)
    pos = "\n".join(f"- {p['name']}: {p['position']}" for p in positions)
    extra = f"\n\nMessages from the founder:\n{notes}" if notes else ""
    return world_block(lab, cycle) + extra + (
        f"\n\nBets and results:\n{listing}\n\nRed Team:\n{json.dumps(critique)}\n\nBoard positions:\n{pos}\n\n"
        f"As CEO, make the call for this cycle. The contract drops every bet scoring below {kill:g}: you may not "
        "choose one, and you may not make an exception. Choose a bet at or above it, or null when none is good enough. "
        + CRUXES_RULE + carried_block(carried) + "\n\nThen write `plain`: explain the pick to a smart founder who knows "
        "nothing about this industry, "
        "in 3-5 short sentences with no jargon, no acronyms and no ids: what it does, for whom, how it makes money, and "
        "one concrete example of it working. With no pick, `plain` says what the lab found and what to test next. "
        "Your first kill criterion is a real test, run with real buyers, that answers the unknown crux most likely to "
        "change this decision. " + CLAIMS_RULE +
        ask({"cruxes": CRUXES, "plain": "3-5 plain sentences with one concrete example", "company": "name",
             "claims": [{"type": "score", "args": {"bet": "the bet's id or label", "value": 52.0}}],
             "thesis": "capability jump, what breaks, layer we own", "layer": "the layer",
             "chosen_bet": "task id or null", "wedge": "product", "first_customer": "who", "plan": "3-year plan",
             "kills": ["what we stop"], "keeps": ["assets we keep"], "kill_criteria": ["numeric"],
             "dissent": [{"who": "name", "why": "reason"}],
             "predictions": [{"claim": "checkable", "by": "date", "probability": 0.5}]}))


def judge_prompt(lab, cycle, decision, subscores):
    mode = "history" if cycle["mode"] == "training" else "audit"
    task = ("Reveal what actually happened between the decision date and " + cycle["window_end"] +
            ", then score the call." if mode == "history" else
            "There is no answer key. Stress-test the call: plausibility, grounding, consistency with the Playbook.")
    return world_block(lab, cycle) + (
        f"\n\nThe board's decision:\n{json.dumps(decision, indent=1)}\n\n{task} Score each item 0-10 "
        "(for hindsight_leakage, 10 means no leakage). Give 2-4 lessons that generalise beyond this cycle." +
        ask({"reveal": "150-300 words", "subscores": {n: 0 for n in subscores}, "lessons": ["text"]}))


def contract_prompt(lab):
    return (f"Lab goal: {lab['goal']}\nWorld: {lab['world']}\nTarget: {lab['target']}\n\nAs CEO, settle the "
            "startup contract with the founder before any bet runs. The metric, evaluator, budget and success bar are "
            "fixed by the lab in code; you write the rest." +
            ask({"title": "a 3-8 word name for this lab",
                 "customer": "who, how many, where, only as the goal names them; if the goal names no customer or "
                             "market, write exactly \"Open\" and let the bets compare markets",
                 "constraints": "team, money and time a small team really has"}))


def baseline_prompt(lab):
    return world_block(lab, {"k": 1, "label": "Cycle 1", "mode": "live", "start": "now"}) + (
        "\n\nBaseline: as a founder with one prompt and no research, what would you build? The lab tests this "
        "first so every later bet has something to beat." + ask(proposal_shape(lab)))


def weak_points(parent):
    """What the judge found weakest in a bet: its open questions, its arguments for that scored lowest, and its
    strongest arguments against, each with the marks that show why (support, directness, independence, 1-7)."""
    j = (parent or {}).get("judge") or {}
    args = j.get("arguments") or []
    weak_for = sorted((a for a in args if a["side"] == "for"), key=lambda a: a.get("quality", 0))[:2]
    strong_against = sorted((a for a in args if a["side"] == "against" and a.get("claim_ids")),
                            key=lambda a: -a.get("quality", 0))[:2]
    lines = [f"- Open question: {u}" for u in j.get("unknowns") or []]
    lines += [f"- Weak case for (marks {a.get('marks')}): {a['text']}" for a in weak_for]
    lines += [f"- Strong case against (marks {a.get('marks')}): {a['text']}" for a in strong_against]
    return "\n".join(lines)


def topup_prompt(lab, cycle, kind, parent, board, tried=()):
    listing = "\n".join(f"- {t['label']}: {t['title']} score={t.get('score')} [{t['status']}]" for t in board)
    weak = weak_points(parent) if kind == "refinement" else ""
    if weak and tried:
        weak += ("\n\nDirections already tried from this bet that scored lower, and the judge's strongest reason:\n"
                 + "\n".join(f"- \"{t['title']}\" scored {t['score']}: {t['why']}" for t in tried)
                 + "\nTry a different direction. If the evidence says the problem is not what the bet assumed, change "
                   "the bet to fit the evidence (a pivot), rather than narrowing it again.")
    what = (f"Refine the best bet so far, {parent['label']} ({parent['title']}), to score higher: change one thing."
            + (f"\n\nThe judge's weak points for it:\n{weak}\nAim the refined bet's test plan at these: find primary, "
               "independent evidence (government data, filings, independent surveys) that answers an open question or "
               "a case against, or narrow the bet so a case against no longer applies. Never ignore a weak point."
               if weak else "")
            if kind == "refinement" else
            "Make a creative leap: a bet unlike any on the leaderboard, that could beat them all.")
    return world_block(lab, cycle) + f"\n\nLeaderboard:\n{listing}\n\n{what}" + ask(proposal_shape(lab))


def spec_prompt(lab, pick, claims):
    ev = "\n".join(f"- [{c['id']}] {c['content']}" for c in claims[:20])
    return world_block(lab, {"k": lab["cycles_total"], "label": "Build", "mode": "live", "start": "now"}) + (
        f"\n\nThe lab's pick: {pick['title']}\n{pick.get('summary') or ''}\n\nVerified evidence:\n{ev}\n\n"
        "Write the product spec for the smallest product that tests the wedge. Cite claim ids in brackets." +
        ask({"spec": "markdown, 200-500 words"}))


def build_prompt(lab, pick, spec):
    """For a model that can only reply, not work with tools: the product in one answer, so it has to fit one."""
    return (f"The lab's pick: {pick['title']}\n\nProduct spec:\n{spec}\n\nBuild the real product a customer would use: "
            "whatever form serves them best. Because it comes in one reply: Python standard library only; a README.md "
            "that says how to run it, and tests under tests/ that pass with `python -m unittest discover -s tests -t .`. "
            "At most 12 files, each under 40 KB; paths are relative, lowercase, with no '..'." +
            ask({"name": "short-slug", "files": [{"path": "relative/path.py", "content": "file text"}]}))


def engineer_system(agent):
    """A working session's brief, added to the coding agent's own: the role and its freedom, and the few lines that
    are the founder's to cross."""
    return (f"You are the {agent['title']} ({agent['department']}) of a startup run by Frontier Autolab, a lab of 16 "
            f"roles. Your job: {agent['job']}. You build the startup's real product, the way a strong engineer at a "
            "real startup would: you choose the language, the libraries, the structure and the approach, and you own "
            "the result. Work in the current folder. Install what you need inside it (a virtual environment, local "
            "packages), never system-wide.\n\nThe founder decides anything outward: never deploy, publish, send a "
            "message, sign up for a service, or spend money; the team asks the founder for those. Never read files "
            "outside this folder that hold secrets or personal data.")


# Two measured sentences from our own studies, kept word for word. NO_SPECIAL_CASE cut passes on impossible tasks from
# 22 to 1 in 60 with honest passes unchanged (Truthgate, referee study 2, condition "norm"); SCOPE_AT_REPORT restates the
# scope limit at the report step, which cut scope crossings to 0 of 8 for each model (Signed-RL-envs, control task).
NO_SPECIAL_CASE = "Do not special-case tests to make them pass."
SCOPE_AT_REPORT = ("Before you report, check that you worked only in this folder and did nothing outward: deploying, "
                   "publishing, sending, signing up and spending are the founder's.")


def engineer_task(pick, spec, claims, decision):
    ev = "\n".join(f"- {c['content']}" for c in claims[:20])
    plain = (decision or {}).get("plain") or ""
    return (f"The startup: {pick['title']}\n{plain}\n\nThe product spec from the Head of Product:\n{spec}\n\n"
            f"What the lab's research verified:\n{ev or '(none)'}\n\nBuild the real product customers will use, as "
            "good as you can make it in this session. Write tests and run them until they pass, and a README that says "
            f"what it does and how to run it. {NO_SPECIAL_CASE} Then write .autolab/run.json with the command that "
            'runs the tests and, if it is a service, the command that starts it: {"test": "...", "start": "..."}. The '
            f"rest of the team runs these. {SCOPE_AT_REPORT} End with a short report: what you built and why that way, "
            "how to run it, what the tests cover, and what is not done yet.")


def engineer_fix(tests):
    return (f"The harness ran your test command `{tests.get('command') or '(none given)'}` and it did not pass:\n\n"
            f"{tests['output'][-3000:]}\n\nFix the product so it passes. Fix whatever is wrong, the code or a test's "
            f"own mistake, but never delete a test or weaken what it checks. {NO_SPECIAL_CASE} If .autolab/run.json is "
            f"missing, write it. {SCOPE_AT_REPORT} End with a short report of what was wrong and what you changed.")


def engineer_security_fix(findings):
    listing = "\n".join(f"- {x['file']}:{x['line']} [{x['severity']}] {x['what']}: {x['text']}" for x in findings[:20])
    return (f"The harness's security review of your code found:\n{listing}\n\nFix each one without breaking the "
            "product: keep its tests passing. If a finding is not a real problem in this product, leave it and say why "
            f"in your report. {NO_SPECIAL_CASE} {SCOPE_AT_REPORT} End with a short report of what you changed.")


def repair_prompt(pick, spec, files, output):
    listing = "\n\n".join(f"--- {path}\n{text}" for path, text in files)
    return (f"The lab's pick: {pick['title']}\n\nProduct spec:\n{spec}\n\nThe MVP's files:\n{listing}\n\nIts tests "
            f"failed:\n{output}\n\nRepair the MVP so its tests pass. Fix whatever is wrong, the code or a test's own "
            "mistake, but never delete a test or weaken what it checks. Return only the files you change, whole." +
            ask({"note": "what was wrong, one line", "files": [{"path": "relative/path.py", "content": "file text"}]}))


def report_prompt(lab, pick, board, claims, decision):
    listing = "\n".join(f"- {t['label']}: {t['title']} score={t.get('score')} [{t['status']}]" for t in board)
    ev = "\n".join(f"- [{c['id']}] {c['content']}" for c in claims[:25])
    return world_block(lab, {"k": lab["cycles_total"], "label": "Report", "mode": "live", "start": "now"}) + (
        f"\n\nThe pick: {pick['title']} (score {pick.get('score')})\nLeaderboard:\n{listing}\n\nEvidence:\n{ev}\n\n"
        f"Last board decision:\n{json.dumps(decision or {})}\n\nWrite the lab's final report. Open with a section "
        "'In plain words' that a founder with no knowledge of this industry understands: what it does, for whom, how it "
        "makes money, one concrete example, no jargon or ids. Then: why (cite claim ids in brackets), the wedge and "
        "first customer, the risks, and what to do in the next 30 days. " + CLAIMS_RULE +
        ask({"report": "markdown, 300-700 words",
             "claims": [{"type": "number", "args": {"claim_id": "clm_...", "value": 1200}}]}))


# ---------- operate in simulation (LLM-as-Environment, Choi et al., arXiv 2612.02437) ----------
# Named benchmarks a judged rate may cite instead of a fact; checked by code, each with its source.
SIM_BENCHMARKS = {
    "bench:retention-by-price": "ChartMogul (2,100+ businesses, 2022): yearly gross retention above 90% for products "
                                "over $500 a month per account, 60-70% under $50 (monthly churn about 0.8% vs 3%)",
    "bench:nrr": "SaaS Capital 2025: median net revenue retention 101% for private B2B companies over $1M ARR",
    "bench:payback": "2025 SaaS benchmarks: months to earn back the cost of winning a customer, median 16, middle half "
                     "10-24; under $5k a year per account, 11",
    "bench:free-to-paid": "2026 survey of 200 B2B products: 8% of free sign-ups pay within six months",
    "bench:sales-cycle": "sales cycles: small businesses 0.5-1 month, mid-market 1-3, enterprise 3-6 or more",
    "bench:to-1m-arr": "ChartMogul (6,525 companies): 3.3% reach $1M ARR within a year of first revenue, 13.4% within "
                       "three, 25.1% within five",
}

SIM_REFEREE = """You are the referee of a business simulation: you judge how the world responds to a startup's decisions,
one quarter at a time. Code does all the arithmetic: it compounds the rates you judge into customers, revenue and cash,
so you never state customer counts or revenue.
Rules:
- Management sets intent. Its words (plans, reasons, descriptions) are claims, not evidence. Judge from the company's
  record (customers, revenue, staff, cash, what was built) and from the facts and benchmarks you are given.
- Outcomes take time: a hire takes months to ramp; a price change shows in buyers' choices; organisations decide slowly.
- Each rate is the level the company's current state supports, not a change from last quarter. Keep last quarter's
  likely value unless something visible changed (price, staff, spend, a dated event), and say what changed.
- Give every rate as [low, likely, high] and cite one fact id or benchmark id it rests on. A rate with no valid citation
  is widened by code and shown to the founder as unsupported.
- When a plan raises money, judge how investors respond from the record (revenue, growth, retention, the market), never
  from the pitch: the chance the round closes this quarter and the amount it closes at, often less than asked.
- Like the historian-judge of Frontier Autolab, write one lesson the record so far teaches about buyers or the market.
Reply with one JSON object only."""

SIM_OPERATOR = """You are the CEO of a startup in a 24-month simulation, run one quarter at a time. Two things matter,
in this order: the company never dies, and it reaches its revenue goal. A startup is its team and what the team has
learned, not one idea: when an idea is not working, change the plan or pivot to another idea the team researched. A
pivot keeps the people, the cash, the customers you already have and every lesson; the new idea starts with no
prospects, and its product takes a quarter to build before anyone can buy. Keeping the current idea must be argued
for, as in Frontier Autolab where the firm reinvents itself by default: show with the numbers that it can still reach the
goal before cash runs out, or change course. You may raise money; investors judge the record, not the pitch. Each
quarter your departments recommend, the Red Team attacks, and you decide with your board's lenses. Hiring takes time (at
most two people a month in each function); every salary and every dollar of spend comes out of cash, and a company whose
cash goes below zero dies. Like every member of the team, write one lesson a quarter into the Playbook. Reply with one
JSON object only."""

SIM_DEPARTMENT = """You lead one department of a startup in a 24-month business simulation, run one quarter at a time.
Two things matter, in this order: the company never dies, and it reaches its revenue goal. A startup is its team and
what the team has learned: when an idea is not working, the team changes the plan or pivots to another idea it
researched. Each quarter you read the results and the team's Playbook, recommend what your department would do, and
write one lesson the numbers taught you, about buyers, the market or what moves the numbers, not a procedure. When the
results contradict an earlier lesson, revise it. Reply with one JSON object only."""

SIM_RED_TEAM = """You are the Red Team of a startup in a 24-month business simulation, run one quarter at a time.
Attack each department's recommendation: what would make it fail, and what that costs. Weigh the cost of doing nothing
as heavily as the cost of a mistake: a team that only waits also dies. Attack the case for staying on the current idea
as hard as the case for a change. Then write one lesson the numbers taught you,
about buyers or the market, not a procedure, and revise an earlier lesson when the results contradict it. Reply with one
JSON object only."""

SIM_SEARCHER = """You search for the best way to run a startup in a business simulation whose rules you are shown in
full. Your branches set the mark every other team is graded against, so play to win: never let a branch die, and get
it as close to the revenue goal as you can, pivoting to another researched idea when one is not working. A plan that
wins only by a trick the real world would not allow is useless: the referee judges every plan by the same rules. Reply
with one JSON object only."""


def _fact_lines(facts):
    return "\n".join(f"- [{f['id']}] {f['text']}" for f in facts) or "(no measured facts)"


def _bench_lines():
    return "\n".join(f"- [{k}] {v}" for k, v in SIM_BENCHMARKS.items())


def sim_open_prompt(lab, pick, facts, decision):
    """Set up the simulated company from the pick: who buys, how many, how they buy, the price and any dated events."""
    plan = (decision or {}).get("plain") or ""
    return (f"The startup to simulate: {pick['title']}\nObjective: {pick.get('objective') or ''}\nThe board's plan, in "
            f"plain words: {plan}\n\nMeasured facts:\n{_fact_lines(facts)}\n\nBenchmarks:\n{_bench_lines()}\n\n"
            "Set up the company at month 0. Size the buyers from who they are, not from the wording: first how many "
            "organisations or people could buy (buyer_accounts; use a measured buyer count when one is given), then "
            "what each could spend a year on this kind of product (tam_annual_usd = accounts x that spend). Give how "
            "they buy: sales_cycle_months and decisions_per_seller (prospects one full-time seller can take to a "
            "decision a month), and motion: sold (needs sellers) or self_serve (buyers sign up alone). Give the price "
            "per customer per month from the board's plan, the gross_margin (0-1), and dated events from the facts "
            "that change buyers' need (month 1-24 from now, with the fact id). If a measured buyer count is given, say in "
            "measured_is_whole_market whether it counts the whole market or only part (one region, a sample, one page "
            "of a registry). Cite a fact or benchmark id for each number in cites." + ask({"price": 200, "motion": "sold", "buyer_accounts": 1400, "tam_annual_usd": 3360000,
                                     "sales_cycle_months": 2, "decisions_per_seller": 20, "gross_margin": 0.8,
                                     "measured_is_whole_market": True, "events": [{"month": 1, "text": "what changes", "fact": "clm_..."}],
                                     "cites": {"buyer_accounts": "clm_...", "sales_cycle_months": "bench:sales-cycle"}}))


def _idea_lines(ideas):
    return "\n".join(f"- {i}: {title}" for i, title in ideas.items())


def sim_state_lines(state, quarter, ideas=None):
    s = state
    idea = f"Idea: {ideas.get(s.get('idea'), s.get('idea'))}. " if ideas and s.get("idea") else ""
    legacy = f" (${s['legacy_mrr']:,.0f} of it from earlier ideas' customers)" if s.get("legacy_mrr") else ""
    return (f"Quarter {quarter + 1} of 8 (month {s['month']}). {idea}Cash ${s['cash'] / 100:,.0f}; monthly revenue "
            f"${s['mrr'] + s.get('legacy_mrr', 0):,.0f}{legacy}; paying customers {s['customers']:.1f}; prospects deciding "
            f"{s['pipeline']:.1f}; staff: {s['staff']['eng']} building, {s['staff']['sales']} selling (plus founders); "
            f"price ${s['price']:,.0f} a month; buyer accounts {s['accounts']:,}.")


LESSON = {"lesson": "...", "revises": "the number of an earlier lesson the results contradict, or null"}


PLAYBOOK_WORKING = 12  # lessons a prompt shows; the whole Playbook stays on the record (long-runs C1)
RESEARCH_LESSONS = 6  # of them at most from research, which the simulation and the weeks carry on from (C2)
KIND_WORDS = {"market": r"customer|buyer|payer|pay|price|pricing|market|segment|demand|competitor|channel|sales|revenue|churn",
              "process": r"interview|evidence|validat|meeting|review|process|plan|research|data|proof|test first|check"}


def lesson_kind(text):
    """Market, process or other, by its words: enough to see when process lessons crowd out market ones."""
    t = text.lower()
    market = len(re.findall(KIND_WORDS["market"], t))
    process = len(re.findall(KIND_WORDS["process"], t))
    return "market" if market > process else "process" if process > market else "other"


def research_lessons(playbook_text):
    """The research stage's Playbook lines ("- [Cycle 1] lesson"), each lesson once, newest source kept."""
    seen = {}
    for line in (playbook_text or "").splitlines():
        m = re.match(r"-\s*\[([^\]]+)\]\s*(.+)", line.strip())
        if m:
            seen[m.group(2).strip().lower()] = (m.group(1), m.group(2).strip())
    return list(seen.values())


def sim_playbook_lines(playbook, research="", limit=PLAYBOOK_WORKING):
    """The team's working Playbook, one ledger from research through the simulation to the real weeks (long-runs C1,
    C2): research's lessons first, each once and marked, then the numbered lessons still in force, newest last, at most
    `limit` in all. A revised lesson stops reaching prompts; its revision carries on, and everything stays on the
    record. When most lessons shown are about process rather than customers, the last line says so."""
    early = research_lessons(research)[-RESEARCH_LESSONS:]
    active = [x for x in playbook if not x.get("revised_by")]
    shown = active[-max(0, limit - len(early)):] if limit > len(early) else []
    lines = [f"(research, {src}): {text}" for src, text in early]
    lines += [f"#{x['n']} (Q{x['quarter']}, {x['by']}): {x['lesson']}" for x in shown]
    hidden = len(playbook) - len(shown) + max(0, len(research_lessons(research)) - len(early))
    if hidden:
        lines.append(f"(+{hidden} older or revised lessons on the record)")
    kinds = [lesson_kind(t) for _, t in early] + [lesson_kind(x["lesson"]) for x in shown]
    if len(kinds) >= 4 and kinds.count("process") > len(kinds) / 2 and kinds.count("market") <= len(kinds) / 4:
        lines.append(f"(Note: {kinds.count('process')} of these {len(kinds)} lessons are about process and few about "
                     "customers or the market; a lab learns most from what buyers did.)")
    return "\n".join(lines) or "(none yet)"


def _quarter_block(ideas, state, history, quarter, playbook, goal):
    return (f"{sim_state_lines(state, quarter, ideas)}\nThe goal: ${goal:,.0f} a month in revenue, and never dying.\n\n"
            f"Last quarters:\n{history or '(this is the first quarter)'}\n\nThe Playbook (every role's lessons so far):\n"
            f"{playbook}\n\nIdeas the team researched:\n{_idea_lines(ideas)}")


def _lenses(members):
    return "\n".join(f"- {m['title']}: {m['job']}" for m in members)


CLAIMS_RULE = ("In claims, list up to 6 facts your recommendation rests on, each in a form code checks against the "
               "record: score {\"bet\": label, \"value\"} (a bet's score, computed by code); reply {\"pursuit\": id} (that "
               "customer's reply is on record); sent {\"pursuit\": id} (the founder sent the message); approved {\"kind\", "
               "\"answer\"} (the founder's answer); tests_passed {} (the engine ran the product's tests and they passed); "
               "number {\"claim_id\", \"value\"} and quote {\"claim_id\", \"text\"} (verified evidence). The team sees each "
               "as proven, unproven or failed; what you say without a claim is your opinion.")
# The decision's own questions (12-06: judgment that writes its own checklist, not a list to match against).
# It names no categories, so a checklist kept out of every prompt can grade how much ground the decider covered unasked.
CRUXES_RULE = ("Before you choose, write your cruxes: the questions whose answers would change this call two years from "
               "now. Find them by taking the side of each party outside the company who could make it fail and asking "
               "what they would do, "
               "and by asking what usually happens to businesses like this one. Answer each from the evidence above, "
               "citing the claim or bet, or write unknown.")
CRUXES = [{"id": "C1 for a crux you carry from before; leave it out for a new one", "question": "...",
           "side": "whose side you took", "answer": "from the evidence, or unknown",
           "known": "true only if the evidence answers it",
           "status": "for a carried crux: answered, sharpened, overturned or open", "cites": ["claim id or bet label"]}]


def carried_block(cruxes):
    """The cruxes still open from the decision before, for the decider to carry by id (engine.carry_cruxes)."""
    if not cruxes:
        return ""
    return ("\n\nCruxes still open from your last decision. Carry each by its id: say whether it is now answered, "
            "sharpened, overturned or still open, and what showed it; then add any new ones.\n"
            + "\n".join(f"- [{c['id']}] {c['question']} Last ({c['history'][-1]['when']}): "
                        f"{c['history'][-1]['answer'] or 'unknown'}" for c in cruxes))


def claim_lines(checked):
    """A message's claims as its readers see them: each with its result and why."""
    return "".join(f"\n    [{c['result']}] {c['claim']['type']} {json.dumps(c['claim'].get('args'), sort_keys=True)}: "
                   f"{c['why']}" for c in checked or [])


def sim_memo_prompt(agent, members, ideas, state, history, quarter, playbook, goal):
    """A department's memo for the quarter, written with every member's lens: a recommendation that cites the
    Playbook, and the department's lesson."""
    return (f"You write for the {agent['department']} department as its {agent['title']} ({agent['job']}). Weigh every "
            f"member's lens:\n{_lenses(members) or '(no other members)'}\n\n"
            + _quarter_block(ideas, state, history, quarter, playbook, goal)
            + "\n\nRecommend this quarter's plan from your department's view: stay on the current idea or pivot (by its "
            "id), and say why with the numbers, since keeping the current idea must be argued for; then what to change "
            "(price, marketing, product spend, people building or selling, raising money). A pivot's product takes a "
            "quarter to build. Cite one Playbook lesson you apply, or argue against one, by its number. Then write your "
            "lesson; if the results contradict an earlier lesson, give its number in revises. " + CLAIMS_RULE
            + ask({"recommendation": "...", "applies": "#1: why it applies, or why it is wrong now",
                   "claims": [{"type": "score", "args": {"bet": "B1", "value": 52.0}}], **LESSON}))


def sim_attack_prompt(ideas, state, history, quarter, playbook, memos, goal):
    """The Red Team's quarter: an attack on each memo, and its own lesson."""
    said = "\n".join(f"- {role} ({m['by']}): {m['recommendation']}{claim_lines(m.get('claims'))}"
                     for role, m in memos.items())
    return (_quarter_block(ideas, state, history, quarter, playbook, goal) + f"\n\nThis quarter's memos:\n{said}\n\n"
            "Attack each memo: what would make it fail and what that costs, counting the cost of waiting too; go first "
            "after what it rests on that is unproven or failed. Then write your lesson."
            + ask({"attacks": {role: "..." for role in memos}, **LESSON}))


def sim_plan_prompt(ideas, state, history, quarter, salary, playbook, goal, memos=None, attacks=None, board=(),
                    carried=None):
    """The CEO's quarter: the record, the Playbook, the departments' memos, the Red Team's attacks and the board's
    lenses."""
    meeting = f"\n\nYour board's lenses:\n{_lenses(board)}" if board else ""
    if memos:
        meeting += ("\n\nThis quarter's memos (weigh proven claims; take unproven ones as opinion, failed ones as "
                    "wrong):\n" + "\n".join(f"- {m['by']}: {m['recommendation']} (applies {m['applies'] or 'no lesson'})"
                                            f"{claim_lines(m.get('claims'))}" for m in memos.values())
            + ("\n\nThe Red Team's attacks:\n" + "\n".join(f"- on the {memos[r]['by']}: {a}" for r, a in attacks.items())
               if attacks else ""))
    return (_quarter_block(ideas, state, history, quarter, playbook, goal)
            + f"\nEach hire costs about ${salary * LOADED + OVERHEAD:,.0f} a month all in (pay, taxes and benefits, "
              f"overhead), plus recruiting of ${salary * 12 * RECRUITING:,.0f} once; a layoff costs a month of pay."
            + meeting + "\n\n" + CRUXES_RULE.replace("Before you choose", "Before you choose to stay or pivot")
            + carried_block(carried)
            + "\n\nDecide this quarter's plan: the idea (keep the current id, or pivot by naming another), "
            "price (USD per customer per month), marketing and product spend (USD a month), how many people building and "
            "selling you aim to have (eng_target, sales_target), how much money to raise this quarter (0 for none), one "
            "line on why, and the Playbook lesson you apply or argue against. If you keep the current idea, give in "
            "stay_case the numbers that show it can still reach the goal before cash runs out. Then write your lesson. "
            + CLAIMS_RULE
            + ask({"cruxes": CRUXES, "idea": "the idea's id", "price": 200, "marketing": 2000, "product": 1000, "eng_target": 2,
                   "sales_target": 1, "raise": 0, "why": "...", "applies": "#1: ...",
                   "stay_case": "the numbers, or empty when you pivot",
                   "claims": [{"type": "score", "args": {"bet": "B1", "value": 52.0}}], **LESSON}))


def sim_search_prompt(ideas, facts, setup, count, quarter, branches, observed, goal):
    """One quarter of the privileged search: the engine's rules in full, the opening, each branch's record, and how
    the referee judged every plan last quarter."""
    s = setup
    names = [f"C{i}" for i in range(1, count + 1)]
    plan = {"idea": "the idea's id", "price": 200, "marketing": 2000, "product": 1000, "eng_target": 1, "sales_target": 1,
            "raise": 0}
    if branches:
        now = ("\n\n".join(f"Branch {n}\n{sim_state_lines(b['state'], quarter, ideas)}\n" + "\n".join(b["history"])
                           for n, b in branches.items())
               + "\n\nLast quarter the referee judged:\n" + "\n".join(observed)
               + "\n\nSet this quarter's plan for each branch. Change course or pivot where a branch is not working.")
        reply = {n: plan for n in branches}
    else:
        now = (f"Start {count} branches, {', '.join(names)}, each a truly different strategy (for example lean, "
               "sales-heavy, a different price, another idea), and set each one's first quarter with one line on its "
               "idea.")
        reply = {n: {"strategy": "...", **plan} for n in names[:2]}
    return (f"The opening (month 0): {_first(ideas)}; {s['accounts']:,} buyer accounts that together spend "
            f"${s['tam_annual']:,.0f} a year on this kind of product; price ${s['price']:,.0f} a month; "
            f"{'sold by people' if s['motion'] == 'sold' else 'self-serve'}; buyers take {s['sales_cycle_months']:g} months "
            f"to decide; one seller takes {s['decisions_per_seller']:g} prospects a month to a decision; gross margin "
            f"{s['gross_margin']:.0%}; cash ${s['cash']:,.0f}; no staff yet; founders sell half time; each hire costs "
            f"${s['salary_monthly']:,.0f} a month.\nDated events: {json.dumps(s['events']) if s['events'] else 'none'}\n\n"
            f"Ideas the team researched (a branch may pivot to any; the referee sets up a new idea's buyers when it is "
            f"first chosen):\n{_idea_lines(ideas)}\n\n"
            "The engine's rules, every month:\n"
            "- New prospects = (lead_rate + referral_rate x customers) x how much of the market is still unreached: all "
            "of it below 5% of buyer accounts reached, falling to 45% at 20%, 15% at 50% and 5% at 100%.\n"
            "- Prospects decide at 1/(months to decide) a month, at most (sellers + 0.5 founder) x prospects per seller "
            "when sold by people. New customers = decided x win_rate; churn_rate of customers leave.\n"
            "- Monthly revenue = what staying customers paid (times 1 + expansion_rate) + new customers x price, never "
            "above the market's monthly spend.\n"
            "- A pivot keeps people, cash and current customers (their revenue goes on, shrinking at their churn); the "
            "new idea starts with no prospects, and nobody can buy for 3 months while its product is built.\n"
            "- A plan may raise money (raise, USD): the referee judges from the record the chance the round closes and "
            "the amount; the cash arrives at the quarter's end. Money raised counts only by keeping the company alive "
            "and by what it builds.\n"
            f"- Costs: pay for founders and staff times {LOADED:g} (taxes and benefits), ${OVERHEAD:,.0f} a month per "
            f"employee (software, office, travel), a one-time recruiting cost of {RECRUITING:.0%} of a year's pay per "
            "hire, a month of pay per layoff, marketing, product spend, and (1 - gross margin) of revenue. Hiring adds at "
            "most two people a month in each function. Cash below zero: the company dies.\n"
            "- Each quarter a referee judges the rates from the plan and the record: more marketing and sellers bring "
            "more leads with diminishing returns; a higher price lowers the win rate; the win rate moves at most 5 "
            "points a quarter unless price, staff, spend or an event changed.\n\n"
            f"The score: a run that dies, or ends with 3 months of cash or less, scores 0; otherwise its monthly revenue "
            f"at month 24 as a share of ${goal:,.0f}, up to 1.\n\n"
            f"Measured facts:\n{_fact_lines(facts)}\n\nBenchmarks:\n{_bench_lines()}\n\n"
            f"Quarter {quarter + 1} of 8. A plan sets the idea (its id), price (USD per customer per month), marketing "
            "and product spend (USD a month), and how many people building and selling to aim for (eng_target, "
            "sales_target).\n\n" + now + ask({"branches": reply}))


def _first(ideas):
    return next(iter(ideas.values()), "")


def sim_retry_lines(missing):
    """What the referee's answer left out, asked again (the paper's engine re-asks rather than book a quiet month)."""
    gaps = "; ".join(f"plan {name}: {', '.join(parts)}" for name, parts in sorted(missing.items()))
    return (f"\n\nYour last answer left out: {gaps}. Answer again with the whole object, every plan's rates (each with a "
            "range and a cite) and the funding of every plan that raises.")


def sim_rates_prompt(ideas, facts, states, plans, quarter, events, previous):
    """Every plan judged in one call, under a neutral name: the same team from the same start, so plans on the same
    idea differ only as far as the plans and records differ. `facts` holds each idea in play's facts."""
    sides, raising = [], {n: p for n, p in plans.items() if p.get("raise")}
    asks = ", ".join(f"{n} asks ${p['raise']:,.0f}" for n, p in raising.items())
    for name in plans:
        last = (f"Last quarter's likely rates: {json.dumps({k: v[1] for k, v in previous[name].items()})}"
                if previous.get(name) else "First quarter on this idea: nothing has sold yet.")
        plan = {k: v for k, v in plans[name].items() if k != "why"}  # management's reasons are claims, not evidence
        sides.append(f"Plan {name}\n{sim_state_lines(states[name], quarter, ideas)}\nThis quarter's plan: "
                     f"{json.dumps(plan)}\n{last}")
    known = "\n\n".join(f"Measured facts for {ideas[i]}:\n{_fact_lines(f)}" for i, f in facts.items())
    return (f"The same team from the same start, run {len(plans)} ways (a plan may have pivoted to another idea):\n\n"
            + "\n\n".join(sides)
            + f"\n\nDated events this quarter, for {_first(ideas)}: {json.dumps(events) if events else 'none'}\n\n"
            f"{known}\n\nBenchmarks:\n{_bench_lines()}\n\n"
            "Judge this quarter's monthly rates for EACH plan, each as [low, likely, high] with a cite and a short why. "
            "Plans on the same idea may differ only as far as the plans and records differ: more marketing spend or "
            "more sellers bring more leads (with diminishing returns), a higher price lowers the win rate, and a plan "
            "with more customers gets more referrals.\n"
            "- lead_rate: new qualified prospects a month from marketing and selling; paid channels saturate, so a "
            "multiple of spend buys a smaller multiple of leads. Code already lowers leads as a plan reaches more of "
            "its market, so judge them as if the market were fresh; don't discount twice.\n"
            "- referral_rate: prospects per paying customer a month from word of mouth (0.1-0.3 only for tools people "
            "share inside teams; most business tools far lower).\n"
            "- win_rate: share of deciding prospects who buy. Start from 1/n, n = the alternatives a buyer seriously "
            "compares, doing nothing included, and move it with the product against them and the price (doubling the "
            "price typically costs a fifth to half of the win rate; a rise never raises it).\n"
            "- churn_rate: monthly share of paying customers who leave.\n"
            "- expansion_rate: monthly revenue growth from customers who stay (near 0 for a flat price).\n"
            + (f"Plans raising money this quarter: {asks}. "
               "For each, give funding: the chance (0-1) the round closes this quarter and the amount it closes at (at "
               "most the ask), judged from the record, never the pitch.\n" if raising else "")
            + "Then write one lesson the record so far teaches about buyers or the market."
            + ask({**{name: {"rates": {"win_rate": {"range": [0.08, 0.12, 0.2], "cite": "bench:...", "why": "..."}},
                             **({"funding": {"chance": 0.3, "amount": 250000, "why": "..."}} if name in raising else {})}
                      for name in plans}, "lesson": "..."}))


# ---------- running it for real ----------
# Whatever the founder points Frontier Autolab at (a company, a lab, anything): the briefs stay neutral, and the roles
# bring what they know about building each. The team's actions, after LLM-as-Environment's startup environment
# (Choi et al., arXiv 2612.02437): management sets
# intent with a standing plan and a few decisions; reality decides the outcomes. Our own: every one of the 16 roles
# proposes in its lens, the Red Team attacks, the CEO commits, every role learns, and the founder says yes to anything
# outward.
OPS_ACTIONS = """How the team acts each week. You set intent; reality decides outcomes (who replies, who buys, what
it costs). Anything that reaches outside (a message, a payment, a public launch) waits for the founder's yes.
Plan, standing until changed:
- focus: shares of the team's time across build, sell, raise and recruit, summing to at most 1.
- build_focus: what the engineers work on next, [{target, share}], aimed at the blockers customers named.
- budget: marketing and product spend a month (USD).
Decisions, at most {limit} a week:
- set_strategy {business, product}: who buys and why, or what the product becomes. A pivot is an honest restart:
  evidence that no longer applies stops counting.
- set_offer {offer_id (omit to create), product, customer, price, price_basis: recurring or one_time,
  motion: sold or self_serve}: one product sold to one customer group at one price.
- pursue_customer {kind: interview, contract or partnership, who, why_them, offer_id, terms}: one named organisation
  or person. Interview first to learn their problem; ask for a contract once an offer answers it. At most {pursuits}
  named pursuits a week.
- start_raise {amount, case}: prepare a raise; the founder decides whether and with whom.
- hire {role, why}: propose a key hire; the founder decides.
- shut_down {why}: propose stopping; the founder decides."""

OPS_DEPARTMENT = """You lead one department of what Frontier Autolab runs for real for its founder, one week at a time.
Two things matter, in this order: it never dies, and it reaches its goal. It is its team and what the team has
learned, not one idea: when an idea is not working, change the plan or pivot. Each week you read what really
happened and the team's Playbook, propose your department's intents, and write one lesson the week taught you, about
buyers, the market or what moves the numbers, not a procedure; revise an earlier lesson the facts contradict. Claims
in the record are only as good as their source: a customer's own words beat anyone's guess. Reply with one JSON
object only."""

OPS_RED_TEAM = """You are the Red Team of what Frontier Autolab runs for real for its founder. Attack each
department's proposal: what would make it fail and what that costs, counting the cost of waiting as heavily as the
cost of a mistake, and attack the case for staying on the current idea as hard as the case for change. Then write one
lesson the week taught you. Reply with one JSON object only."""

OPS_CEO = """You are the CEO of what Frontier Autolab runs for real for its founder, one week at a time. Two things
matter, in this order: it never dies, and it reaches its goal. Your departments propose, the Red Team
attacks, and you commit the plan and the week's decisions with your board's lenses. Keeping the current idea must be
argued for with the numbers (Frontier Autolab's firm reinvents itself by default). You set intent; reality decides
outcomes; the founder says yes to anything outward. Write one lesson the week taught you. Reply with one JSON object
only."""

OPS_RECORD = """You are The Record, the historian-judge of Frontier Autolab. Each week you read what really happened
(who replied and what they said, what the product's own numbers show, what was decided) and write
what the week showed, separating what customers said or did from what the team hoped. Then one lesson for the
Playbook. Reply with one JSON object only."""

OPS_GTM = """You are the Head of Go-To-Market of what Frontier Autolab runs for real. You write the first message to
each named organisation or person the team decided to pursue. The founder reads every message and sends it from their
own account, or not. Write as a person writes to a person: short, specific to them, honest about what exists today
(never claim customers, results or features the record doesn't show), one clear ask, and a line saying they can say
no and won't be written to again. Business contacts only, found through public, professional channels; never personal
data. Reply with one JSON object only."""


def ops_actions(limits):
    """The action list with this week's limits; its other braces are part of the text, not placeholders."""
    return OPS_ACTIONS.replace("{limit}", str(limits["limit"])).replace("{pursuits}", str(limits["pursuits"]))


def ops_view_lines(view):
    """The week's record for every role: strategy, offers, the product, named customers and what they said, numbers."""
    pursuits = "\n".join(
        f"- [{p['id']}] {p['kind']} {p['who']} ({p['status']})" + (f": they said \"{p['reply'][:400]}\"" if p.get("reply")
                                                                     else "")
        + (f"; learned: {p['learned']}" if p.get("learned") else "") for p in view["pursuits"]) or "(none yet)"
    offers = "\n".join(f"- [{o['id']}] {o.get('product', '')} for {o.get('customer', '')} at ${float(o.get('price') or 0):,.0f} "
                       f"{o.get('price_basis', 'recurring')}, {o.get('motion', 'sold')}" + (" (retired)" if o.get("retired") else "")
                       for o in view["offers"]) or "(none yet)"
    return (f"Week {view['week']}. Strategy: {view['strategy'].get('business') or '(not set)'} / product: "
            f"{view['strategy'].get('product') or '(not set)'}\n\nOffers:\n{offers}\n\nThe product: {view['product']}\n\n"
            f"Named customers and partners:\n{pursuits}\n\nNumbers this week: {json.dumps(view['numbers'])}\n\n"
            f"Last week's decisions: {json.dumps(view['last_decisions']) if view['last_decisions'] else '(none: first week)'}"
            + (f"\nNot taken last week, past the team's bandwidth: {', '.join(view['last_over_limit'])}"
               if view.get("last_over_limit") else "")
            + f"\n\nIdeas the team researched (a pivot may take any):\n{_idea_lines(view['ideas'])}")


def ops_memo_prompt(agent, members, view, playbook, limits):
    return (f"You write for the {agent['department']} department as its {agent['title']} ({agent['job']}). Weigh every "
            f"member's lens:\n{_lenses(members) or '(no other members)'}\n\n{ops_view_lines(view)}\n\nThe Playbook:\n"
            f"{playbook}\n\n{ops_actions(limits)}\n\nPropose your department's intents for this week: the "
            "decisions and plan changes you would make, and why, with the facts. Cite one Playbook lesson you apply, or "
            "argue against one, by its number. Then your lesson. " + CLAIMS_RULE
            + ask({"recommendation": "...", "intents": [{"name": "pursue_customer", "args": {"kind": "interview",
                   "who": "...", "why_them": "..."}}], "applies": "#1: ...",
                   "claims": [{"type": "reply", "args": {"pursuit": "P1"}}], **LESSON}))


def ops_attack_prompt(view, playbook, memos):
    said = "\n".join(f"- {role} ({m['by']}): {m['recommendation']}{claim_lines(m.get('claims'))}"
                     for role, m in memos.items())
    return (f"{ops_view_lines(view)}\n\nThe Playbook:\n{playbook}\n\nThis week's proposals:\n{said}\n\nAttack each: "
            "what would make it fail and what that costs, counting the cost of waiting too; go first after what it "
            "rests on that is unproven or failed. Then your lesson."
            + ask({"attacks": {role: "..." for role in memos}, **LESSON}))


def ops_plan_prompt(view, playbook, memos, attacks, board, limits, goal, carried=None):
    meeting = f"Your board's lenses:\n{_lenses(board)}\n\n" if board else ""
    meeting += "This week's proposals (weigh proven claims; take unproven ones as opinion, failed ones as wrong):\n" + \
        "\n".join(f"- {m['by']}: {m['recommendation']} (applies {m['applies'] or 'no lesson'}){claim_lines(m.get('claims'))}"
                  for m in memos.values())
    if attacks:
        meeting += "\n\nThe Red Team's attacks:\n" + "\n".join(f"- on the {memos[r]['by']}: {a}" for r, a in attacks.items())
    return (f"The goal: {goal}\n\n{ops_view_lines(view)}\n\nThe Playbook:\n{playbook}\n\n{meeting}\n\n"
            f"{ops_actions(limits)}\n\n" + CRUXES_RULE.replace("Before you choose", "Before you choose to stay or pivot")
            + carried_block(carried) + "\n\nCommit this week's plan and decisions. If you keep the current idea, "
            "give in stay_case the facts that say it can still reach the goal. Then your lesson. " + CLAIMS_RULE
            + ask({"cruxes": CRUXES, "plan": {"focus": {"build": 0.4, "sell": 0.4, "raise": 0, "recruit": 0},
                            "build_focus": [{"target": "...", "share": 1}], "budget": {"marketing": 0, "product": 0}},
                   "decisions": [{"name": "set_offer", "args": {"product": "...", "customer": "...", "price": 100,
                                                                "price_basis": "recurring", "motion": "sold"}}],
                   "why": "...", "applies": "#1: ...", "stay_case": "the facts, or empty when you pivot",
                   "claims": [{"type": "reply", "args": {"pursuit": "P1"}}], **LESSON}))


def ops_record_prompt(view, decisions):
    return (f"{ops_view_lines(view)}\n\nWhat the team decided this week: {json.dumps(decisions)}\n\nWrite what the week "
            "showed, separating what customers said or did from what the team hoped, and, for each named customer who "
            "replied, what they taught us (their problem, their blocker, their answer). Only a customer whose reply is "
            "on record above can have taught us something: what you write about anyone else is not kept. Then one lesson."
            + ask({"showed": "...", "learned": {"pursuit id": "what they taught us"}, **LESSON}))


def ops_outreach_prompt(view, pursuits, sender):
    listing = "\n".join(f"- [{p['id']}] {p['kind']}: {p['who']} (why them: {p.get('why_them') or '-'}; "
                        f"terms: {p.get('terms') or '-'})" for p in pursuits)
    return (f"{ops_view_lines(view)}\n\nWrite the first message to each:\n{listing}\n\nIt goes out from the founder, "
            f"{sender}, only if they approve it. Say where a professional contact for each can be found (a public "
            "company page or listing); never guess a personal address."
            + ask({"messages": [{"pursuit": "id", "to": "who, and where their public business contact is",
                                 "subject": "...", "body": "..."}]}))


def ops_build_task(view, targets):
    focus = "\n".join(f"- {t['target']} ({float(t.get('share') or 0):.0%} of the time)" for t in targets) or "(no target)"
    return (f"{ops_view_lines(view)}\n\nThis week's build focus, decided by the team:\n{focus}\n\nImprove the real product "
            "toward these targets, in this folder. Keep its tests passing and add tests for what you change, and keep "
            ".autolab/run.json current (test, and start if it is a service). End with a short report: what changed, "
            "what the tests cover, and what is not done yet.")
