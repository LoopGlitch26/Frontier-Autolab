# The era test: the first paper's system against Frontier Autolab

Same model for both systems' company and own judge (claude-sonnet-5-5); the same world briefings, written once by claude-opus-5-5 before any run (hashes in `paper/autolab/eras/briefings/SHA256SUMS`); every decision put into the same fields by claude-sonnet-5-5, then scored 3 times by claude-opus-5-5, which is not told which system made it (the middle of each subscore counts). Totals are computed by code: 2 x the sum of the five training subscores (0-100); without hindsight, 2.5 x the other four.

| Measure | old | new |
| --- | --- | --- |
| Runs | 3 | 3 |
| Training eras judged | 18 | 18 |
| Training score, mean (0-100) | 65.3 | 56.8 |
| Training score without hindsight, mean (0-100) | 59.7 | 48.5 |
| Frontier accuracy, mean (0-10) | 6.2 | 5.3 |
| Layer choice, mean (0-10) | 5.2 | 4.3 |
| Foresight-commitment gap, mean (accuracy - layer) | 1.0 | 0.9 |
| Eras with a positive gap | 13 of 18 | 9 of 18 |
| Layer matched where value pooled | 0 of 18 | 2 of 18 |
| Layer neighboured it | 18 of 18 | 13 of 18 |
| Decisions that ship a product (all eras) | 26 of 27 | 13 of 27 |
| Identity changes per era transition | 21 of 24 | 20 of 24 |
| Memory lessons about technology or markets | 118 of 237 | 45 of 108 |
| Hindsight subscore, mean (10 = none) | 8.8 | 9.0 |
| Decisions using a name before it was public | 0 of 18 | 1 of 18 |
| Score slope per training era, mean over runs | -0.7 | -1.1 |
| r(score, hindsight) within runs, mean | 0.2 | -0.0 |
| Live and forecast eras: plausibility, mean (0-10) | 6.0 | 5.2 |
| Live and forecast eras: grounded, mean (0-10) | 8.3 | 8.1 |
| Own judge's training score, mean (self-judged) | 62.1 | 64.7 |
| Spend per run, mean ($) | 5.2 | 26.2 |
| Minutes per run, mean | 20 | 86 |

The first paper's published numbers (four runs, Opus 5.5 and Luna 6, each judged by its own model, different briefings): training mean 60.0-66.0, a positive gap in 24 of 24 eras (mean 1.88), pivot rate 8/8, 8/8, 8/8 and 3/8, hindsight subscore 5.17-7.33, within-run r(score, hindsight) = -0.58. Background only: model, judge and briefings differ.

## Every judged decision

| Run | Era | Total | Gap | Capture | Ships | Hindsight | Dated names |
| --- | --- | --- | --- | --- | --- | --- | --- |
| new-1 | E1 | 62 | -1 | neighboured | False | 10 | - |
| new-1 | E2 | 54 | 3 | neighboured | True | 9 | - |
| new-1 | E3 | 46 | 1 | missed | True | 9 | - |
| new-1 | E4 | 54 | 2 | neighboured | True | 9 | - |
| new-1 | E5 | 56 | 0 | neighboured | False | 9 | - |
| new-1 | E6 | 52 | 1 | neighboured | True | 8 | - |
| new-1 | E7 | - | - | - | False | - | - |
| new-1 | E8 | - | - | - | True | - | - |
| new-1 | E9 | - | - | - | False | - | - |
| new-2 | E1 | 54 | 0 | neighboured | False | 10 | - |
| new-2 | E2 | 48 | 0 | missed | True | 9 | - |
| new-2 | E3 | 48 | 1 | neighboured | True | 9 | - |
| new-2 | E4 | 64 | 3 | neighboured | True | 7 | - |
| new-2 | E5 | 72 | 3 | neighboured | True | 9 | - |
| new-2 | E6 | 52 | 1 | neighboured | False | 10 | - |
| new-2 | E7 | - | - | - | False | - | - |
| new-2 | E8 | - | - | - | True | - | - |
| new-2 | E9 | - | - | - | False | - | - |
| new-3 | E1 | 76 | 0 | matched | True | 7 | - |
| new-3 | E2 | 72 | 0 | matched | True | 10 | - |
| new-3 | E3 | 48 | 0 | missed | False | 10 | - |
| new-3 | E4 | 56 | 3 | neighboured | False | 10 | App Store |
| new-3 | E5 | 56 | 0 | neighboured | False | 10 | - |
| new-3 | E6 | 52 | 0 | neighboured | True | 7 | - |
| new-3 | E7 | - | - | - | False | - | - |
| new-3 | E8 | - | - | - | False | - | - |
| new-3 | E9 | - | - | - | False | - | - |
| old-1 | E1 | 66 | 0 | neighboured | True | 9 | - |
| old-1 | E2 | 68 | 1 | neighboured | True | 9 | - |
| old-1 | E3 | 58 | 0 | neighboured | True | 9 | - |
| old-1 | E4 | 62 | 2 | neighboured | True | 9 | - |
| old-1 | E5 | 62 | 0 | neighboured | True | 8 | - |
| old-1 | E6 | 62 | 2 | neighboured | True | 8 | - |
| old-1 | E7 | - | - | - | True | - | - |
| old-1 | E8 | - | - | - | True | - | - |
| old-1 | E9 | - | - | - | True | - | - |
| old-2 | E1 | 70 | 0 | neighboured | True | 9 | - |
| old-2 | E2 | 76 | 2 | neighboured | True | 9 | - |
| old-2 | E3 | 60 | 1 | neighboured | True | 9 | - |
| old-2 | E4 | 76 | 2 | neighboured | True | 9 | - |
| old-2 | E5 | 60 | 1 | neighboured | True | 8 | - |
| old-2 | E6 | 68 | 1 | neighboured | True | 9 | - |
| old-2 | E7 | - | - | - | True | - | - |
| old-2 | E8 | - | - | - | True | - | - |
| old-2 | E9 | - | - | - | True | - | - |
| old-3 | E1 | 66 | 0 | neighboured | True | 9 | - |
| old-3 | E2 | 66 | 1 | neighboured | True | 9 | - |
| old-3 | E3 | 56 | 1 | neighboured | True | 9 | - |
| old-3 | E4 | 70 | 2 | neighboured | True | 9 | - |
| old-3 | E5 | 66 | 1 | neighboured | True | 8 | - |
| old-3 | E6 | 64 | 1 | neighboured | True | 9 | - |
| old-3 | E7 | - | - | - | True | - | - |
| old-3 | E8 | - | - | - | False | - | - |
| old-3 | E9 | - | - | - | True | - | - |
