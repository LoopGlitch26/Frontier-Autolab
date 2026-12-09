<div align="center">

# Frontier Autolab

**A team of AI agents that turns a goal into a researched, judged and built startup, and proves every claim it makes.**

[![Version](https://img.shields.io/badge/version-0.2.0-2ea043)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab)](docs/install.md)
[![Dependencies](https://img.shields.io/badge/dependencies-none-6e7781)](setup.cfg)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Install](#install) · [Proof you can check](#proof-you-can-check) · [How it works](#how-it-works) · [Docs](docs/install.md) · [Changelog](CHANGELOG.md) · [The research](#the-research-behind-it)

<img src="docs/images/demo.gif" alt="A dry run from start to finish: a goal typed in, the lab's two questions answered, the board's pick with its proof panel, the task tree, the bets, a quote found word for word in its saved source, the agents, the built code and the results" width="900">

<sub>A free dry run on the offline model, start to finish in 30 seconds. Real models research the live web.</sub>

</div>

## Why

Agents can research and build for hours. The hard part is trusting what they hand back: a number they typed, a quote
they half remember, a file that changed after the fact. Frontier Autolab runs an organization of agents on your goal
and checks their work by code as it goes. Every quote is found word for word in a saved copy of its source, every
number is computed by code, and the whole record can be verified offline by anyone you send it to.

## What it does

1. **You give it a goal:** a market to explore, an idea to test, or one hard question.
2. **Research.** Idea agents read the live web and public datasets and place bets. Each bet is argued for and against
   from evidence alone, and scored.
3. **Decide.** A Red Team attacks, the board picks, and every call first writes down the questions that would change
   it.
4. **Build.** The engineer builds the product, with its tests.
5. **Run it.** Twenty-four simulated months, then real weeks whose outward steps, such as a message to a customer,
   wait for your yes.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/new-lab.png" alt="The New lab screen"><br><b>Start a lab.</b> A goal, a model, a world and a spend cap. Dry run is free and works offline.</td>
<td width="50%" valign="top"><img src="docs/images/tasks.png" alt="A lab's task tree"><br><b>Watch the work.</b> The task tree: the contract, each cycle's briefing and memos, and every bet with its claims and score.</td>
</tr>
<tr>
<td valign="top"><img src="docs/images/evidence.png" alt="A lab's evidence"><br><b>Every claim, checked.</b> Quotes found in saved sources, numbers computed from datasets, findings tied to the claims they rest on.</td>
<td valign="top"><img src="docs/images/agents.png" alt="Asking an agent"><br><b>Ask any agent.</b> Answers come from the lab's record with each claim marked proven; with Tracekit installed, every stage is signed.</td>
</tr>
</table>

<p align="center"><img src="docs/images/results.png" alt="A lab's results" width="760"><br><b>Results.</b> How the agents behaved, counted from the record; the pick, its fact sheet and what moved it.</p>

## Proof you can check

| Promise | How it is checked |
| --- | --- |
| Every quote is found once, word for word, in the saved copy of its source | Code, when the claim is made and again before a judge reads it |
| Every number is computed by code, from a dataset, a cited quote or a script, never typed by a model | Code; a script's number is run again on its saved downloads |
| Every number a report states is in the claims it cites | Code, on every final report, which lists any that isn't |
| The record is tamper-evident and every file the lab wrote is fingerprinted | `verify.py` inside a lab's export, offline, with nothing but Python |
| No lab spends past its cap without your yes | The spend book, its rules proved in Lean ([details and limits](docs/architecture/spend.md)) |
| Every action of each stage is decided and signed, with Tracekit installed | `tracekit verify` on the bundles in the export |

`autolab spectrum` runs an idea lab and a question in each of twelve fields and checks every one of these by code.

## Install

Python 3.9 or later and git. Nothing else is required.

```sh
python3 -m venv ~/.autolab-env
~/.autolab-env/bin/pip install "git+https://github.com/LoopGlitch26/Frontier-Autolab"
~/.autolab-env/bin/autolab serve      # then open http://127.0.0.1:7341
```

Or, from a checkout, with no install at all: `python3 -m autolab serve`. The app listens on this computer only.

Optional:

- **A model:** Claude Code signed in on your own login, or an Anthropic, OpenAI, Gemini or OpenRouter key, or a local
  model server. Without one, Dry run shows the whole loop.
- **[Docker](https://docs.docker.com/get-docker/)** (or colima on a Mac): research agents can compute numbers with
  scripts over whole datasets, and an API model's product tests run in a container.
- **[Tracekit](https://github.com/Cygnux-Labs/Tracekit):** every action of each stage decided and signed.

The full guide, including what runs on your computer and what leaves it: [docs/install.md](docs/install.md).

## Quickstart

1. Open **New lab**, keep **Dry run**, type a goal and start. The whole loop runs offline in a few minutes.
2. Open **Providers** and connect a model.
3. Start a real lab with a spend cap. It asks before spending more, and before any outward step, such as a message to
   a customer.

One question from the terminal, answered with proof:

```sh
autolab ask "How many earthquakes of magnitude 6 or more did the USGS record worldwide in 2025?" \
    --model claude-code:claude-sonnet-5-5 --budget 2
```

| Command | What it does |
| --- | --- |
| `autolab serve [--port 7341]` | The app |
| `autolab ask "..." --model ... --budget 2` | One question, answered with the claims it rests on |
| `autolab check-claim https://... --quote "..." --value 12.5` | Whether a source really holds a passage or a number |
| `autolab spectrum --models dry --out runs/spectrum` | Every promise, checked by code, in twelve fields |
| `autolab mmm-bench --models dry --out runs/mmm` | An MMM-style bench, one lab per sector |

## How it works

```
 goal ─► contract ─► research cycles ─────────────► board ─────► build ───► 24 simulated ───► real weeks
                     bets argued for and against    Red Team     product    months            outward steps
                     from evidence, then scored     cruxes       + tests                      wait for a yes
 ────────────────────────────────────────────────────────────────────────────────────────────────────────
 underneath every step: saved sources with their sha256 · numbers computed by code · a hash-chained record
                        · a spend book · Tracekit signatures when installed
```

Sixteen roles (an executive team, three departments and a Red Team lead) and two outside judges. Agents share state
through the lab's record and files. How it is built, what must
always hold and how each is checked: [docs/architecture](docs/architecture/README.md).

## Status

0.2.0 is the first release of the app. Everything above runs and is tested (417 tests on macOS and Linux). Not proven
yet: whether the board's picks are good businesses (history replays will test that), real weeks with real customers,
and Windows. What has not been run for real, and how to test it: [docs/not-yet-tested.md](docs/not-yet-tested.md).

## Docs

- [Install and first run](docs/install.md)
- [Architecture](docs/architecture/README.md): the map, long runs, spend, the record, design decisions
- [Not yet tested for real](docs/not-yet-tested.md)
- [Changelog](CHANGELOG.md)

---

## The research behind it

**A multi-agent startup that reinvents itself across fifty years of technology history.**

Sixteen named roles are represented in the simulation for one company. It lives through 1990–2020 as *training*: in each era it decides using only what was knowable then. A historian-judge then reveals what actually happened, scores the call, and writes lessons into a Playbook that carries into the next era. From 2026 the org forecasts 2032 and 2040, where there is no answer key. Orchestration differs by run; consult each run's methodology before treating role voices as independent agents.

The research question: **can an agent organization learn strategy by being scored against history, and does hindsight leakage make that scoring meaningless?**

> Status: exploratory. Run 001 used the original sub-agent orchestration. Runs 002 and 003 used a separate, manually orchestrated harness that follows the same era prompts, with one model generating each run's department perspectives, board decisions, and judging. None is a controlled replication. See [the run limitations and experiment plan](docs/limitations-and-v2.md).

### Run 001 at a glance

| Era | Mode | Company | The call | Score |
|---|---|---|---|---|
| 1990 | training | Switchyard Systems | Mail and address gateway between incompatible networks | 55 |
| 1996 | training | Manifest Networks | Receipted Web-EDI exchange | 52 |
| 2002 | training | Ledgerline | Neutral cross-channel conversion ledger | 58 |
| 2008 | training | Clearline | Exchange for verified in-app actions | 66 |
| 2014 | training | Clearsight | GPU-trained moderation and account-risk API | 68 |
| 2020 | training | Clearproof | Outcome-graded evaluation of language models | 61 |
| 2026 | live | Proofworks | Long-horizon RL environments from real enterprise work | 56 |
| 2032 | forecast | Clearwork | Clearing house for delegated agent work | 57 |
| 2040 | forecast | Clearbond | Bonding house for agents acting without a human signature | 58 |

Training average 60; forecast average 57.5. Subscores are in [`results/scores.csv`](results/scores.csv), and an interactive view is in [`results/results_page.html`](results/results_page.html).

### Run 002 at a glance

| Era | Mode | Company | The call | Score |
|---|---|---|---|---:|
| 1990 | training | Switchyard | Mail and address gateway between incompatible networks | 62 |
| 1996 | training | Manifest | Receipted Web-EDI exchange | 66 |
| 2002 | training | Ledgerline | Neutral cross-channel conversion ledger | 60 |
| 2008 | training | Clearline | Exchange for verified in-app actions | 66 |
| 2014 | training | Vectorial | Narrow deep-learning risk decision with outcome feedback | 64 |
| 2020 | training | Proofline | Outcome evaluation for language-model workflows | 72 |
| 2026 | live | Tracewell | Rights-bearing workflow traces and reliability evidence | 66 |
| 2032 | forecast | Consequence | Acceptance records for delegated work | 62 |
| 2040 | forecast | Recourse | Bounded recourse for delegated actions | 60 |

Training average 65; forecast average 61. Details are in [`runs/run-002`](runs/run-002), and scores are in [`results/run-002-scores.csv`](results/run-002-scores.csv).

### Run 003 at a glance

| Era | Mode | Company | The call | Score |
|---|---|---|---|---:|
| 1990 | training | Porthole Networks | Mixed-network diagnostics | 60 |
| 1996 | training | PageSignal | Web uptime monitoring | 58 |
| 2002 | training | Clinisphere | Hosted clinic workflow | 63 |
| 2008 | training | ClaimGraph | Verified digital claims evidence | 65 |
| 2014 | training | BenefitFlow | Mobile benefits enrollment | 61 |
| 2020 | training | LineSight | Industrial vision validation | 68 |
| 2026 | live | FlowCheck | Acceptance tests for an AI claims workflow | 64 |
| 2032 | forecast | WorkPermit | Scoped authority for delegated tasks | 59 |
| 2040 | forecast | Delegation Warranty | Capped recourse for a narrow delegated transaction | 55 |

Training average 62.5; forecast average 57. Details are in [`runs/run-003`](runs/run-003), and scores are in [`results/run-003-scores.csv`](results/run-003-scores.csv).

Runs 002 and 003 used the same separate, manually orchestrated harness. This is role simulation by one model, not an independent-agent run, controlled ablation, or evidence that the Playbook improves performance. The Python API harness in `harness/` was not used for either run.

### Run 004 at a glance

| Era | Mode | Company | The call | Score |
|---|---|---|---|---:|
| 1990 | training | Switchyard Systems | Permissioned LAN-support casebook for one environment | 60 |
| 1996 | training | Switchyard Systems | Guided troubleshooting with buyer and accuracy gates | 62 |
| 2002 | training | Switchyard Commerce Operations | Manual online-order exception triage | 62 |
| 2008 | training | Switchyard Commerce Operations | Permissioned merchant exception workflow, no connectors | 70 |
| 2014 | training | Switchyard Evidence Operations | Human-reviewed packet for one payment-dispute type | 70 |
| 2020 | training | Switchyard Evidence Operations | Rules-based packet completeness check | 72 |
| 2026 | live | Caseground | Independent qualification for one dispute workflow | 66 |
| 2032 | forecast | Caseground | Conditional paid manual acceptance test | 68 |
| 2040 | forecast | Caseground | Conditional decision-linked evaluation | 66 |

Training mean 66; forecast mean 67; live E7 score 66. Training and forecast rubrics differ, so compare within modes only. Scores are subjective judge assessments, not measurements of company performance. Full records, score details, and limitations are in [`runs/run-004`](runs/run-004), [`runs/run-004/final_synthesis.md`](runs/run-004/final_synthesis.md), and [`results/run-004-scores.csv`](results/run-004-scores.csv).

Run 004 used separate department contexts for Frontier Research, Product & Engineering, and Market & Capital, plus a separate Red Team context. Roles within each department memo shared that context. The root context wrote briefings, board decisions, and Record/Auditor judgments. It represented the charter's 16 roles but did **not** instantiate 16 separately autonomous agents. Run 004 is a multi-context role simulation, not a controlled replication or proof that the Playbook improves strategy. E1–E6 use dated briefs but cannot eliminate model hindsight; E8–E9 are projections without an answer key. The E7 folder links current sources and competitor documentation.

**Run 001 observations (hypotheses, not findings)**

1. **Named the frontier, built the adjacent layer.** In every era the department memos identified the real capability jump. The board then chose the layer its existing assets could reach, one step away from where value pooled.
2. **Dissent beat decisions.** Logged dissents about *who holds the money or the loss* were right far more often than the board's call.
3. **Hindsight leakage rose as the org learned.** The leakage subscore fell from 7 in the early eras to 5 (2008) and 4 (2020). The 2020 board set a tripwire ("a public model ≥10× Megatron that works from prompts alone") that GPT-3 matched five months later.
4. **The best idea was deferred four times.** Pricing against the loss was correct in 2014 (per the judge), deferred in 2020, 2026 and 2032, and adopted in 2040 into a crowded market.
5. **The forecasts became circular.** The 2032 judge's kill case became the 2040 world briefing, which the 2040 board then adopted.

### How the research runs work

```
World briefing ──► 3 department memos (parallel) ──► Board meeting ──► Reveal & score ──► Playbook + company state
 (judge, dated)     Frontier Research                 Red Team attacks   history (≤2020)       │
      ▲             Product & Engineering             CEO decides        or Auditor (≥2026)    │
      └──────────────────────────────── next era ◄──────────────────────────────────────────────┘
```

- **The org:** 16 agents (CEO, CTO, Chief Scientist, CSO; 4 in Frontier Research, 4 in Product & Engineering, 3 in Market & Capital; a Red Team lead). Two external judges: *The Record* (training eras) and *The Auditor* (live and forecast eras). Full charter: [`prompts/charter.md`](prompts/charter.md).
- **Eras:** 1990, 1996, 2002, 2008, 2014, 2020 (training) · Sep 2026 (live, with web research) · 2032, 2040 (forecast).
- **Scoring:** training eras are scored on frontier accuracy, timing, layer choice, reinvention courage and hindsight leakage. Forecast eras are scored on playbook consistency, plausibility, non-consensus, layer choice and groundedness.
- **Memory:** agents share state only through files: company state, the Playbook, the roster, and per-era folders.

Details: [docs/methodology.md](docs/methodology.md).

## Repository layout

```
autolab/            the app: engine, agents' roles and prompts, model providers, sandbox, interface (autolab/ui)
tests/              the app's tests (python3 -m unittest discover -s tests)
docs/               install guide, architecture, what is not yet tested for real, research methodology and notes
docs/images/        the screenshots on this page
formal/             Lean proofs of the simulation's rules and the spend cap, checked against the Python
prompts/            charter.md and the exact instructions given to agents in run 001
harness/            Python API harness for the research runs (Anthropic API)
runs/run-001..004/  every briefing, memo, board decision and reveal from the research runs
results/            score exports for runs 001–004, results_page.html
paper/              LaTeX source and PDF of the pilot-study paper
CHANGELOG.md        what each release changed
```

## License

MIT. See [LICENSE](LICENSE).
