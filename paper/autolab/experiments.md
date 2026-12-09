# Experiments

Done and running experiments, and the ones the paper still needs, each with its question, method, measures, cost and
the command that reruns it. Costs are model spend on Claude Sonnet 5.5 unless stated, from the measured cost per lab
(about $3.70 an idea lab with research only, $0.05 to $0.35 a question).

## Done

| Experiment | Question | Result | Rerun |
| --- | --- | --- | --- |
| Spectrum, offline model | Is every promise checked, and does it hold, across twelve fields? | 24 of 24 labs, every promise | `python -m autolab spectrum --models dry --out runs/spectrum-dry` |
| Spectrum, Claude Sonnet 5.5 (2026-12-09) | The same on a real model | [results/spectrum-sonnet/](results/spectrum-sonnet/README.md): 24 labs, $39.96; six promises in every lab, the report promise in 10 of 12 (a checker bug, fixed; a segment range) | `python -m autolab spectrum --models claude-code:claude-sonnet-5-5 --cap 4 --approve --out runs/spectrum-sonnet` |
| Sealed fact-set rounds 1-3 | How accurate are answers, and what fails? | [results/fact-rounds.md](results/fact-rounds.md) | the question files are private until published; then `python -m autolab ask` per question |
| History backtest (171 companies) | Can history validate a model's judgment of startups? | no: the models remember (findings §1) | `python -m autolab backtest` |
| Judging noise, argument balance, herding, founder steering, plateau | How do agent organizations fail? | findings §2-6 | real labs, 12-04 |
| Cruxes | Does writing cruxes first widen a board's reasoning? | 32.1% to 41.5% of areas, 6 up 0 down | `python paper/notes/cruxes_experiment.py` |
| MMM-Bench's measures | Ideation and behaviour on 14 real labs | [../notes/2026-12-06-mmm-methods.md](../notes/2026-12-06-mmm-methods.md) | `python paper/notes/mmm_methods.py` |
| Sandbox reviews 1-3 | Can a script escape, stall the app or forge a number? | [results/sandbox-reviews.md](results/sandbox-reviews.md) | `python -m unittest tests.test_sandbox` |
| The era test, rerun (2026-12-09) | Does Frontier Autolab fix the first paper's four failures? | [results/eras/](results/eras/README.md): the first paper's rising scores vanish under the controls; Autolab scores lower (54-60 against 63-68), with smaller wedges; about $113 in all | [eras/README.md](eras/README.md) |

## Running

| Experiment | Status | Cost |
| --- | --- | --- |
| Sealed forecasts, set 1 (33 startups from 2026) | sealed 2026-12-04; outcomes June and December 2027 | already spent |

## Planned

| # | Experiment | Question | Design | Measures | Cost |
| --- | --- | --- | --- | --- | --- |
| P1 | Sealed fact-set round 4 | Do the fixes hold on new questions? | 30 new questions, keys from records, the file's hash committed to the public repo before the run | accuracy on sealed and corrected keys; claims found at their source | about $5 |
| P2 | Eras the models can't remember | Is the era test's difference judgment or recall? | a made-up technology history with its answer key written first, and a period after the models' training | the era test's measures | to be costed |

The era test replaced the earlier plans for ablations, model scaling and repeated trials: old against new on one model
is the comparison the paper needs, and three runs of each measure the noise. A second sealed forecast set was dropped
for now (no result before 2027).
