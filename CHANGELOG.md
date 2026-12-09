# Changelog

## Unreleased

- **Fixed:** a dry run started from a New lab quick start named its lab and bets after the quick start's own words
  ("a tool for worth building bookkeeping clinics"); they now name the goal.
- The README opens on a GIF of a dry run, start to finish.

## Unreleased

- **Install in one line:** paste one sentence into a coding agent and it installs Frontier Autolab, checks it on the
  free offline model and starts it, following [docs/agent-install.md](docs/agent-install.md).
- The repository is now github.com/Cygnux-Labs/Frontier-Autolab, and `CITATION.cff` sits at its root.
- Removed what the papers replaced: the pilot's old README, paper outline and v2 plan, and a `requirements.txt` that
  only the pilot's API harness needed (the app has no dependencies; `harness/` asks for `anthropic` when it needs it).

## 0.2.0, the first release of the app

Frontier Autolab as an app you install and run: a team of AI agents that turns a goal into a researched, judged and
built startup, or a checked answer to one question, and proves what it claims.

- **Labs.** Sixteen roles and two outside judges: research cycles of bets argued for and against from evidence, a
  Red Team, a board that picks, a built product with its tests, 24 simulated months, and real weeks whose outward
  steps wait for your yes. Cruxes (what would change each call) and a ledger of them across cycles.
- **Questions** (`autolab ask`, or a lab with one question): an answer whose number is read by code from a verified
  claim, a percentage never given as a ratio, a search's stated total questioned, a number stated only in words sent
  back for its claim, and the source the question names preferred.
- **Proof.** Quotes found word for word in saved copies of their sources; numbers computed by code from public
  datasets, from two verified numbers, or by a script; every file the lab writes fingerprinted in a hash-chained
  record; a lab's export checks itself offline (`verify.py`); `autolab check-claim` checks anyone's claim.
- **Scripts in a container.** A research agent can compute a number with a Python script over whole datasets, run in
  a Docker container with no network and nothing of this computer, its downloads fetched and saved by Autolab, run
  again on them before an answer rests on its number, and shown beside it. Three adversarial reviews.
- **Product tests in a container** when Docker is here and an API model wrote the code. With Claude Code, the
  engineer works in a Claude Code session on this computer, as you, after you say yes.
- **Spend.** A cap per lab that nothing passes without your yes; with Claude Code and the Anthropic API, a reply can
  write only what the budget left pays for.
- **Tracekit**, when installed, decides and signs every action of each stage; each stage is proved into a bundle in
  the export.
- **Benches.** `autolab spectrum` checks every promise by code in twelve fields; `autolab mmm-bench` runs an
  MMM-style bench.
- **Interface.** Overview, agents' chats, files as tabs, a terminal in the lab's folder, ask the record, what moved
  a pick, every screen fitting a laptop window.

Known limits, and what has not been run for real: [docs/not-yet-tested.md](docs/not-yet-tested.md).
