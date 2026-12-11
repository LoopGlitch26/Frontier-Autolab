<div align="center">

# Frontier Autolab

**A team of AI agents that turns a goal into a researched, judged and built startup, and proves every claim it makes.**

[![Version](https://img.shields.io/badge/version-0.2.1-2ea043)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab)](docs/install.md)
[![Dependencies](https://img.shields.io/badge/dependencies-none-6e7781)](setup.cfg)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Install](#install-by-hand) · [Proof you can check](#proof-you-can-check) · [How it works](#how-it-works) · [Docs](docs/install.md) · [Changelog](CHANGELOG.md) · [The research](#the-research)

</div>

Paste this into Claude Code, Codex, Cursor or any coding agent:

```text
Install Frontier Autolab for me and start it: follow https://raw.githubusercontent.com/Cygnux-Labs/Frontier-Autolab/main/docs/agent-install.md
```

<div align="center">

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
<tr>
<td valign="top"><img src="docs/images/roles.png" alt="The Roles screen"><br><b>Shape the team.</b> Sixteen roles and two judges: edit a role's job or model, turn one off, or add your own.</td>
<td valign="top"><img src="docs/images/providers.png" alt="The Providers screen"><br><b>Bring your own model.</b> Claude Code on your own login, an Anthropic, OpenAI, Gemini or OpenRouter key, or a local model. Keys stay on this computer.</td>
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

`autolab spectrum` runs an idea lab and a question in each of twelve fields and checks every one of these by code. On
Claude Sonnet 5.5, all 504 claims across 24 labs held at their sources ([results](paper/autolab/results/spectrum-sonnet/README.md)).

## Install by hand

Python 3.9 or later. Nothing else is required.

```sh
python3 -m venv ~/.autolab-env
~/.autolab-env/bin/pip install frontier-autolab
~/.autolab-env/bin/autolab serve      # then open http://127.0.0.1:7341
```

The newest code from GitHub instead (needs git):
`~/.autolab-env/bin/pip install "git+https://github.com/Cygnux-Labs/Frontier-Autolab"`.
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
| `autolab ask "..." --model ... --budget 2` | One question, answered with the claims it rests on (`--model dry` is free) |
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
through the lab's record and files. How it is built, what must always hold and how each is checked:
[docs/architecture](docs/architecture/README.md).

## Status

0.2.0 is the first release of the app. Everything above runs and is tested (448 tests on macOS; on Linux in CI on
every change, without the 46 that need Docker, Tracekit, Lean or pdftotext). Not proven yet: whether the board's picks
are good businesses (sealed forecasts are scored in 2027), real weeks with real customers, and Windows. What has not
been run for real, and how to test it: [docs/not-yet-tested.md](docs/not-yet-tested.md).

## The research

**This version.** The paper is [arXiv:2609.36739](https://arxiv.org/abs/2609.36739) (version 2). Every claim in it,
with its evidence and the command that reruns it, is in [paper/autolab/](paper/autolab/README.md). In short:

- Across twelve fields on Claude Sonnet 5.5, every record verified and all 504 claims held at their sources.
- On sealed fact questions whose answers were computed before any agent ran, the lab was right on 19 of 19, 14 of 21
  and 15 of 21 (17 of 21 after the fixes the misses named), for under $0.10 a question.
- A model's judgment of startups can't be tested on history, because the model remembers the outcomes; forecasts are
  sealed instead ([docs/sealed-forecasts.md](docs/sealed-forecasts.md)).
- Rerunning the pilot's fifty-year test with fixed briefings and a blind outside judge, its apparent learning
  disappeared, and an evidence-first organization picked smaller, testable bets ([results](paper/autolab/results/eras/README.md)).

**The pilot.** *Frontier Autolab: Organizational Memory, Adversarial Dissent and Temporal Leakage in Multi-Agent LLM
Firms Across Fifty Years of Technological Change* ([arXiv:2609.36739v1](https://arxiv.org/abs/2609.36739v1)) put one simulated company through nine
technology eras from 1990 to 2040. Its source is [paper/main.tex](paper/main.tex), its protocol
[docs/methodology.md](docs/methodology.md), its runs [runs/run-001..004](runs/) with [score exports](results/), the
operator's notes [docs/run-001-notes.md](docs/run-001-notes.md), and its harness [harness/](harness/) with the
charter in [prompts/](prompts/).

## Repository layout

```
autolab/            the app: engine, roles and prompts, model providers, sandbox, interface (autolab/ui)
tests/              the app's tests (python3 -m unittest discover -s tests)
docs/               install guides (by hand and for agents), architecture, what is not yet tested for real
formal/             Lean proofs of the simulation's rules and the spend cap, checked against the Python
paper/autolab/      this version's paper: claims with evidence, experiments, results
paper/, runs/, results/, harness/, prompts/   the pilot study: paper source, run records, scores, harness, charter
CHANGELOG.md        what each release changed
CITATION.cff        how to cite it
```

## License

MIT. See [LICENSE](LICENSE).
