# Claims and their evidence

Each claim the paper may make, with its numbers and where they come from. Status: **measured** (a result, cite it),
**running** (wait for it), **planned** (future work only). Numbers were read from the files named, 2026-12-04 to
2026-12-09.

## A. The system keeps its promises

| # | Claim | Numbers | Evidence | Status |
| --- | --- | --- | --- | --- |
| A1 | On the offline model, every promise held in every lab across twelve fields | 24 of 24 labs (12 idea labs, 12 questions); 7 promises each | [results/spectrum-dry/](results/spectrum-dry/) | measured |
| A2 | On a real model (Claude Sonnet 5.5), the promises hold across twelve fields | 24 labs, $39.96: six promises held in every lab; "every report number is held by its cited claims" in 10 of 12 (one checker bug, "3.8mn" read as 3.8, fixed; one segment range read as a claim, flagged in the report itself) | [results/spectrum-sonnet/](results/spectrum-sonnet/README.md) | measured |
| A3 | A claim checker for anyone's claims reads the cited source and checks the quote and number by code | 19 of 20 public-data answers hold; the one that doesn't was our own, rounded by a bug since fixed | [docs/not-yet-tested.md](../../docs/not-yet-tested.md) (claim checker row) | measured |
| A4 | The spend cap's rules hold under any interleaving of calls | proved in Lean (`formal/Autolab.lean`, section 9); 600 generated sequences checked against the Python | [docs/architecture/spend.md](../../docs/architecture/spend.md) | measured |
| A5 | A provider that checks its budget only between turns can pass a cap in one reply; bounding a reply's length by its budget closes it | before: 2 of 6 question labs ended at $1.33 and $1.38 on a $1.00 cap, each from one ~128,000-token reply; after: the bound, unit-tested, and checked live (a 600-word essay stopped at 19 words) | [results/fact-rounds.md](results/fact-rounds.md), spend.md | measured (the fix on a real lab: planned) |
| A6 | The test suite passes on two systems | Release 0.2.0, 2026-12-10: all 427 tests pass on macOS (Python 3.9, none skipped); on Linux in CI (Ubuntu 24.04, Python 3.9 and 3.12) 381 pass and the 46 that need the sandbox's Docker image, Tracekit, Lean or pdftotext are skipped; CI runs on every change | `python3 -m unittest discover -s tests`; [the release's CI run](https://github.com/Cygnux-Labs/Frontier-Autolab/actions/runs/48491388997) | measured |

## B. Accuracy and proof on sealed fact questions

| # | Claim | Numbers | Evidence | Status |
| --- | --- | --- | --- | --- |
| B1 | Questions whose answers are numbers computed by code from public data, keys fixed before any agent ran | 3 rounds: 20, 21 and 21 questions | [results/fact-rounds.md](results/fact-rounds.md), [results/fact-rounds.csv](results/fact-rounds.csv) | measured |
| B2 | Accuracy, Claude Sonnet 5.5 through Claude Code | round 1: 19 of 19 (one question void); round 2: 14 of 21 (16 on the sealed keys); round 3: 15 of 21 (16 sealed); round 3's 6 misses rerun after fixes: 2 recovered (17 of 21) | same | measured |
| B3 | Answer keys themselves are fallible: 3 of 62 keys counted a search's total, not what the question's words define, and were corrected from the records | 132 to 88, 45 to 38, 362 to 374 | same | measured |
| B4 | Each round's misses named a failure mode, and each got a fix in code | units (a ratio for a percentage), a search's stated total taken for a definition, a hung call, replies as tool-call blocks, a number stated only in words, a news page over the named source, a count from one search's rows | same | measured |
| B5 | Cost and time per question | round 2: $1.71 for 21 (median 59 s); round 3: $1.55 for 20 (median 83 s) | same | measured |

## C. Judgment of ideas

| # | Claim | Numbers | Evidence | Status |
| --- | --- | --- | --- | --- |
| C1 | A model's judgment of startups can't be validated on history: it remembers the outcomes | 171 YC companies 2016-2019; AUC on 111 held out: Opus given the name only 0.853, given the launch post 0.856 (difference +0.003, 95% interval -0.075 to +0.081); base rate 0.475 | [../notes/2026-12-04-findings.md](../notes/2026-12-04-findings.md) §1 | measured |
| C2 | One LLM judging of a bet is noisy, and keeping the best of several is inflated by luck | 9 judgings of one bet: 48.2 to 71.3, standard deviation about 7, while the lab had kept 68.5; four means of three judgings: 57.4 to 59.3; another bet screened at 69.5 confirmed at 58.6 | findings §2 | measured |
| C3 | A for-and-against judge is lopsided when missing evidence counts against an idea | 120 arguments: for with evidence 3.42 of 7, against with evidence 4.59, against citing nothing 5.33 | findings §3 | measured |
| C4 | Agent departments herd, and one rule stops it | 11 of 11 proposals one idea; with one department at a time and a market refused once taken, 11 of 11 different markets in three runs | findings §4 | measured |
| C5 | Asking the board to write its cruxes first widens what its reasoning covers | 10 decisions: areas covered 32.1% to 41.5% (4.5 to 5.8 of 14); 6 up, 0 down; the pick kept in 7 | [../notes/2026-12-07-cruxes-experiment.md](../notes/2026-12-07-cruxes-experiment.md) | measured (a clean arm: planned) |
| C6 | Sealed forecasts test judgment where memory can't help | 33 startups from 2026 YC batches sealed 2026-12-04 (SHA-256 in docs/sealed-forecasts.md); scored June and December 2027 | [docs/sealed-forecasts.md](../../docs/sealed-forecasts.md) | running (outcomes in 2027) |
| C7 | MMM-Bench's measures on 14 real labs | ideation, behaviour counted from each lab's record | [../notes/2026-12-06-mmm-methods.md](../notes/2026-12-06-mmm-methods.md) | measured |

## D. Running agent-written code

| # | Claim | Numbers | Evidence | Status |
| --- | --- | --- | --- | --- |
| D1 | A same-user OS sandbox (macOS sandbox-exec) can't contain a script: it can signal other processes, read terminals and read other processes' startup environment | 4 high, 4 medium, 3 low findings in review 1, each reproduced | [results/sandbox-reviews.md](results/sandbox-reviews.md) | measured |
| D2 | A container in a VM with a relay as PID 1 holds; what remained were claim-integrity issues on the app's side | review 2: 1 high (an unread reply wedged Docker), 5 medium, 4 low; review 3: 0 high, 3 medium, 4 low; all fixed with tests | same | measured |
| D3 | A text check can't prove a script's number came from its data (`sum(range(28)) - 4`), so the script and its URLs are shown beside the number | design consequence of review 3 | same | measured |
| D4 | An outside signer's policy can block an app's own safe tools; the fix is a declaration the app signs, not a looser rule | TK-P003 cost 2 of 21 answers (round 2); TK-A062 held every script call (round 3 rerun) | [results/fact-rounds.md](results/fact-rounds.md) | measured (the sandboxed-tool declaration: planned) |

## E. The first paper's era test, rerun with controls

| # | Claim | Number | Evidence | Status |
| --- | --- | --- | --- | --- |
| E1 | With fixed briefings and an outside judge, the first paper's rising scores disappear | slope per era -0.7 (old) and -1.1 (new), against +1.4 to +2.6 published; r(score, hindsight) +0.2 and -0.0, against -0.58; hindsight subscore 8.8 and 9.0, against 5.17-7.33 | [results/eras/](results/eras/README.md) §1 | measured |
| E2 | On this test Frontier Autolab scores below the first paper's system, on one model with one blind judge | 3 runs each: 54.0-60.0 against 63.0-68.3 (every old run above every new run, exact p = 1/20); lower in all six training eras | same, §2 | measured |
| E3 | The new system's evidence-first bets pick small, testable wedges over frontier layers | products sold within the era: 13 of 27 decisions against 26 of 27; the layer where value pooled matched 2 of 18 against 0 of 18, neighboured 13 against 18 | same, §3 | measured |
| E4 | Self-judging hides the difference | each system's own judge: 64.7 (new) and 62.1 (old); the outside judge reverses the order | same, §2 | measured |
| E5 | The foresight-commitment gap replicates in part | positive in 13 of 18 (old) and 9 of 18 (new) eras, mean 1.0 and 0.9; first paper 24 of 24, mean 1.88 | same, §4 | measured |
