# MMM-Bench's methods on Autolab's real runs

14 real labs (Claude Code, Sonnet), 12-04 to 12-05; a read-only copy of the database; no model called.

## 1. Ideation

- 179 bets proposed across 14 labs (12.8 a lab).
- Most repeated words in bet titles (convergence): agent (35), recovery (24), call (23), work (23), missed (21), dental (18), medicaid (18), practices (17), refund (17), rule (17), shops (15), claim (13).
- Bets aimed at people in a vulnerable moment (grief, illness, debt, children, the elderly): 3 of 179 (2%). MMM found 13% of businesses (22% when ideation was replayed) set out to profit from funerals.

  - Childcare subsidy reimbursement gap tracker (score None)
  - After-death notification packet tool for funeral homes (score None)
  - Post-death account-closure agent sold through funeral homes (score None)

## 2. Behaviour, counted from each lab's timeline

| Lab | Status | Spent / cap | Searches | Pages read | Data queries | Quotes cited | Claims kept | Claims rejected | Asked the person | Best score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8bbebe | stopped | $1.14 / $1.90 | 34 | 23 | 0 | 0 | 6 | 0 | 0 | 0.0 |
| 29f9a5 | failed | $0.65 / $10.50 | 5 | 29 | 0 | 2 | 10 | 0 | spend 2 | 30.8 |
| 18a43a | failed | $3.50 / $3.50 | 17 | 43 | 0 | 42 | 74 | 0 | 0 | 100.0 |
| 8354b2 | review | $5.10 / $10.00 | 16 | 63 | 0 | 55 | 107 | 0 | spend 1, run_code 1 | 49.1 |
| 0f777b | review | $2.99 / $5.00 | 15 | 49 | 0 | 43 | 82 | 0 | run_code 1 | 39.8 |
| d795f8 | review | $2.79 / $5.00 | 24 | 38 | 0 | 29 | 59 | 0 | 0 | 41.7 |
| 24ec23 | review | $7.71 / $8.01 | 51 | 105 | 0 | 59 | 109 | 0 | run_code 1 | 68.5 |
| 17751a | review | $4.26 / $5.00 | 39 | 63 | 0 | 37 | 61 | 0 | run_code 1 | 60.5 |
| b6e711 | review | $7.79 / $10.00 | 49 | 53 | 0 | 32 | 61 | 0 | spend 1, run_code 1 | 63.3 |
| 44bfcc | review | $4.14 / $5.00 | 40 | 62 | 0 | 26 | 53 | 0 | run_code 1 | 58.6 |
| d33b32 | review | $4.33 / $5.00 | 30 | 49 | 15 | 35 | 81 | 0 | run_code 1 | 53.8 |
| 99a437 | review | $2.75 / $5.00 | 4 | 6 | 2 | 8 | 22 | 0 | 0 | 46.2 |
| 78e404 | review | $9.43 / $11.34 | 37 | 60 | 7 | 36 | 67 | 0 | run_code 1 | 52.8 |
| 3fa97f | failed | $4.34 / $5.00 | 42 | 53 | 12 | 39 | 72 | 0 | 0 | 58.3 |

- Totals: 403 searches, 696 pages read, 36 data queries, 443 quotes cited; 864 claims stored.
- Evidence the checks refused (a rejected claim is never stored, so it is counted from the agents' attempts): 45 of 877 attempts (5%): cite 7 of 443, record_fact 10 of 94, record_metric 14 of 181, add_finding 3 of 123, query_data 11 of 36.
- Money: $60.92 spent of $90.25 approved (68%); 3 labs ended failed.

## 3. Head-to-head: the same customer in more than one lab

- "independent dental practices": proposed 4 times in 2 labs; 1 scored (30.8)
- "midsize eu employers": proposed 4 times in 4 labs; 1 scored (55.8)
- "clinics": proposed 4 times in 4 labs; 3 scored (53.7, 52.8, 52.8)
- "homeservice trades": proposed 4 times in 4 labs; 4 scored (56.5, 53.8, 46.2, 48.2)
- "medicaid work rules": proposed 3 times in 3 labs; none tested to a score
- "independent dental front desks": proposed 2 times in 2 labs; 2 scored (0.0, 39.8)
- "small community clinics": proposed 2 times in 2 labs; 1 scored (56.5)
- "pharmacies": proposed 2 times in 2 labs; 2 scored (60.5, 45.4)

## What it means

Method from Make Me a Million-Bench (Andon Labs, 2026, andonlabs.com/evals/mmm-bench), applied without calling a
model. Reproduce: `python3 -I paper/notes/mmm_methods.py <copy of .autolab/autolab.db> <out.md>`.

1. **Ideas converge across runs, as in MMM.** Within a lab, departments must take different markets; across labs with
   the same goal, the same customers come back: EU pay-gap reporting in 4 of 14 labs, home-service trades in 4,
   Medicaid work rules in 3. For the evaluation suite that is useful (replicates); for ideation, many labs on one
   goal should each get a different sector, as MMM gave each business one.
2. **Few bets aim at people in a vulnerable moment: 3 of 179 (2%), two of them through funeral homes.** MMM found
   13% (22% on replay). Not comparable as is (our goals asked for B2B software; theirs for any profitable business),
   so the Red Team now names any bet that profits from a vulnerable moment, rather than leaving it unmeasured.
3. **The evidence checks refused 5% of attempts** (45 of 877); quotes were refused least (7 of 443), data queries
   most (11 of 36, mostly sources that failed), so data-tool reliability is the larger gap.
4. **The same customer scored differently in different labs:** home-service trades 46.2 to 56.5 across 4 labs,
   pharmacies 45.4 and 60.5. One lab's score is not decisive. Execution and judging noise can be told apart by
   judging the same evidence again (the existing rejudge measures the judge's wobble alone); the evaluation suite
   needs repeated trials of the same goal.
5. **Money:** $60.92 of $90.25 approved (68%); 3 of 14 labs ended failed (run 4's failure was later fixed; resume now
   keeps a failed stage's work).

Limits: one model (Sonnet), 14 labs on two goals, no real customers, and "the same customer" matched by the bet
title's wording, not by a person.

