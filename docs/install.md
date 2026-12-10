# Frontier Autolab

A team of AI agents that turns a goal into a researched, judged and built startup, or a checked answer to one
question, and proves what it claims: every quote is found word for word in a saved copy of its source, every number is
computed by code, and the whole record can be checked offline by anyone.

## Install

Python 3.9 or later; nothing else is required. Install it in a virtual environment, which works everywhere (Debian
and Ubuntu refuse a system-wide `pip install`, and macOS's own Python has no `pip` on the path):

```sh
python3 -m venv ~/.autolab-env
~/.autolab-env/bin/pip install frontier-autolab
~/.autolab-env/bin/autolab serve      # then open http://127.0.0.1:7341
```

The newest code from GitHub instead (needs git):
`~/.autolab-env/bin/pip install "git+https://github.com/Cygnux-Labs/Frontier-Autolab"`.
Or, from a checkout, with no install at all: `python3 -m autolab serve`. The app listens on this computer only and
refuses requests from anywhere else.

## First run

1. Start with **Dry run**: an offline model that shows the whole loop for free. Its scores are marked as not real.
2. Connect a model on the **Providers** screen: Claude Code on your own login (installed and signed in, so `claude`
   works in a terminal), an Anthropic, OpenAI, Gemini or OpenRouter key, or a local model server. A key is saved on this computer only, in a file only your user can read.
3. Set a spend cap when you start a lab. The lab asks you before it spends more.

## What it promises, and how to check

| Promise | Checked by |
| --- | --- |
| Every quote is found once, word for word, in the saved copy of its source | code, when the claim is made and again before a judge reads it |
| Every number is computed by code from a dataset, a cited quote or a script, never typed by a model | code; a script's number is run again on its saved downloads |
| Every number a report states is in the claims it cites | code, on every final report, which lists any that isn't |
| The record is tamper-evident and every file the lab wrote is fingerprinted | `verify.py` inside a lab's export, offline, with nothing but Python |
| No lab spends past its cap without your yes | the spend book (`docs/architecture/spend.md`), its rules proved in Lean; with Claude Code and the Anthropic API a reply can write only what the budget left pays for, while an OpenAI-compatible provider isn't told a budget, so its last reply can pass the cap by what that reply costs |
| Every action of each stage is decided and signed (with Tracekit installed) | `tracekit verify` on the bundles in the export; a chat with an agent outside a stage isn't signed |

`autolab spectrum` runs an idea lab and a question in each of twelve fields and checks each of these by code.
`autolab check-claim` checks anyone's claim against its source.

## What runs on your computer, and what leaves it

- **Model calls** go to the provider you chose. **Web reads** go to public addresses only.
- **A research agent's scripts** (the compute tool) run only in a Docker container: no network, nothing of this
  computer mounted, capped time and memory; their only way out is Autolab fetching public pages for them. Without
  Docker and the `python:3.12-slim-bookworm` image (`docker pull python:3.12-slim-bookworm` once), that tool says so.
- **A built product** with Claude Code is written in a Claude Code session in the lab's code folder: the engineer
  runs commands on this computer as you, up to $5 a build, after you say yes, and its test command runs here too.
- **A built product's tests** with an API model run only after you say yes: with Docker, in a container like a
  script's (no network, nothing of this computer, links never copied in); without it, on this computer as your user
  in a fresh home folder; or on your own machine over SSH, or with your own command (Providers, "Your own compute").
- **Outward steps** in real weeks (a message to a customer) wait for your yes.
- Your data lives in `~/.autolab` (a checkout run in place keeps it in `.autolab` beside the code; set
  `AUTOLAB_HOME` to move it). Nothing else leaves this computer.

## Optional: Docker and Tracekit

- **Docker** (Docker Desktop, or colima on a Mac) lets research agents compute numbers with scripts over whole
  datasets. Everything else works without it.
- **[Tracekit](https://github.com/Cygnux-Labs/Tracekit)** decides and signs each lab's actions, and the export carries
  its signed bundles. Tracekit 1.8 holds a research agent's script (an unmapped tool given a script to run), so with
  it on, scripts wait for a release that knows sandboxed tools.

## Commands

```sh
autolab serve [--port 7341]                                   # the app
autolab ask "How many ..." --model claude-code:claude-sonnet-5-5 --budget 2   # one question, answered with proof
autolab check-claim https://... --quote "..." --value 12.5    # whether a source holds a passage or a number
autolab spectrum --models dry --out runs/spectrum             # every promise, checked by code, in twelve fields
autolab mmm-bench --models dry --out runs/mmm                 # an MMM-style bench
```

A real model in `spectrum` or `mmm-bench` needs `--approve` and spends up to `--cap` a lab.

## Known limits

What has not been run for real yet, and how to test it, is listed in
[docs/not-yet-tested.md](https://github.com/Cygnux-Labs/Frontier-Autolab/blob/main/docs/not-yet-tested.md).
