# The era test, rerun

The first paper put one simulated company through nine technology eras, from 1990 to 2040: departments write memos, a
Red Team attacks them, a board decides what the company becomes, and a judge reveals what happened and writes lessons
into a Playbook. Its four findings were about failure: the firm saw the coming shift but built beside it (the
foresight-commitment gap), a strong critic froze one firm for fifty years, what the memory stored set the firm's
character, and rising scores couldn't be told apart from the model remembering history.

This experiment runs the same test on the first paper's system and on Frontier Autolab, side by side, and asks whether
the new system fixes those failures.

## Design

| Choice | Why |
| --- | --- |
| Both systems on one model (Claude Sonnet 5.5) for the company and its own judge | otherwise a difference could be the model's, not the system's |
| The same nine world briefings for both, written once by Claude Opus 5.5 before any run, hashes in `briefings/SHA256SUMS` | in the first paper the judge wrote each next briefing after seeing the era's outcome, a channel for leakage |
| One outside judge (Claude Opus 5.5) for every decision, not told which system made it, the decisions met in a fixed random order | in the first paper each run's own model judged itself |
| Each decision first put into the same ten fields by a separate model, in the board's own words | the two systems write decisions in different formats and lengths |
| Each decision judged three times; the middle of each subscore counts; totals computed by code | the first paper's totals followed different rules in different runs |
| A probe counts names used in an era before they were public (`DATED` in the script) | a measure of hindsight by code, beside the judge's own |
| Three runs of each system | to see how much of a difference is run-to-run noise |

The first paper's harness (`harness/`) runs unchanged except for two options added for this test: `--client
claude-code` (the same prompts through Claude Code on a plan, no API key) and `--briefings` (fixed briefings in place
of the judge's). Its era list has since moved to `autolab/eras.py`, unchanged. Autolab runs as a `history` lab with `target="validate"` (no product build) and a spend cap of $4 an
era, the cap of the spectrum's idea labs.

## Measures

The first paper's: training score (2 x the sum of five subscores), the foresight-commitment gap (frontier accuracy minus
layer choice), pivot rate, what the memory stores, the hindsight subscore and its correlation with the score. Its
benchmark section's: frontier capture (the chosen layer matched, neighboured or missed where value pooled), the score
without hindsight. And whether a decision ships a product, the measure of the critic freezing the firm.

## Limits

- The judge is from the same model family as the players; the first paper asked for a different family.
- Every model here knows the history of 1990 to 2020. The comparison between the systems is fair (same model, same
  briefings), but each system's absolute score still mixes judgment with recall. Eras the models can't remember (a
  made-up world, a period after training) are the next step.
- Autolab spends more per era than the first paper's protocol: spend is reported beside every score.
- Putting a decision into ten fields can shorten it; both systems' decisions go through the same step.

## Rerun

```
python3 paper/autolab/eras/experiment.py briefings   # skips briefings already written
python3 paper/autolab/eras/experiment.py run --arm old --run 1
python3 paper/autolab/eras/experiment.py run --arm new --run 1
python3 paper/autolab/eras/experiment.py judge
python3 paper/autolab/eras/experiment.py report
```

Add `--dry` to run every step on offline models, with `--raw`, `--out` and `--briefings` pointing at a scratch
folder. Results land in [../results/eras/](../results/eras/).
