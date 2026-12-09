# Sealed forecasts

A model's judgement of a startup can only be tested on startups it can't already know about. On older startups the
models remember the outcome: on 171 Y Combinator companies from 2016 to 2019, Claude Opus ranked survival as well
from the company's name alone as from its whole launch post. So each new set of forecasts is sealed on the day it is
made and scored only when the outcomes are known.

Each sealed file stays private, because its forecasts are about real, named companies. Its SHA-256 hash is recorded
here and committed the same day, so the file can't be changed later without the hash showing it. Files are written
by `python -m autolab seal`, which refuses to overwrite one.

| Sealed | Set | Cases | Asked | Models | Recognised | SHA-256 of the file | Score on |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-04 06:56 UTC | `yc-2026-launches`: Launch HN posts from 2026 YC batches, 9 Jul to 24 Nov 2026, names and founders removed | 33 | `p_raise`: announces a round of $1M+ beyond YC's standard investment within 12 months of the post; `p_alive`: still operating 12 months after the post | Claude Sonnet 5.5, Opus 5.5, Haiku 5.5, combined by trimmed mean | Opus named 4 of 33 (ids not recorded in this file; found again at scoring) | `b5f4d0edda746f685d49c882684ff56ed9f2771a22ca5876fcf46a4035a30458` | 6 months (Jun 2027) and 12 months (Dec 2027) |

## How a set is scored

- **Outcomes:** `p_alive` from each company's status in the YC directory and its website; `p_raise` from public
  funding announcements, each with a source link.
- **Measures:** ranking (AUC: the chance a company that did it is ranked above one that didn't) and the Brier score,
  against the base rate alone, on all cases and again without the ones a model could name.
- **The rule:** model judgement earns a place in the decision engine only if it beats the base rate on sealed sets,
  by more than the noise interval.
