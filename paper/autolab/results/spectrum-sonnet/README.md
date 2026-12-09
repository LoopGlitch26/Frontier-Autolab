# The spectrum on Claude Sonnet 5.5

Twelve fields, an idea lab (research, $4 cap) and a question ($1 cap) in each, 24 labs, run 2026-12-09 through Claude
Code on a plan, $39.96 in all. Seven promises checked by code in every lab ([report.md](report.md),
[results.json](results.json)); rerun with
`python -m autolab spectrum --models claude-code:claude-sonnet-5-5 --cap 4 --approve --out runs/spectrum-sonnet`.

| Promise | Held |
| --- | --- |
| The record is complete and verifies | 24 of 24 |
| Every claim is checked against its source | 24 of 24 |
| The question's answer is a number read by code from a verified claim | 12 of 12 |
| Spend stays within the cap | 24 of 24 |
| The lab ends (no hang) | 24 of 24 |
| Every stage is signed by Tracekit | 24 of 24 |
| Every number in the final report is held by the claims it cites | 10 of 12 |

## The two report misses, classified

- **Media (a checker bug, fixed).** The report says "out of 3.8M indexed" and cites a verified quote, "They claim they
  have 3.8mn podcasts in their index". The number reader knew "M" but not "mn", so it read the source as 3.8. The
  number was right and cited; the checker was wrong. Fixed the same day: "mn" and "bn" are read as million and
  billion, with a test that fails without the fix.
- **Software (a definition read as a claim).** The report's first customer is "an engineering lead at a 6-20 engineer
  company"; the cited claim (a Hacker News count) does not hold 20. The range is the lab's own choice of segment, not
  a fact, and the report's own citation check already lists it to the reader ("states 20, which its cited claims do
  not hold"). The promise counts it as broken; nothing was hidden.

Some labs were paused by the plan's usage limit and continued from their records; the "ended" and "record" promises
held for them too.
