# The era test, rerun: findings

The first paper's fifty-year test, run again with three controls it lacked (fixed briefings, one model for both
systems, one outside judge that doesn't know which system made a decision), on the first paper's system ("old") and
Frontier Autolab 0.2.0 ("new"), three runs of nine eras each. Design: [../../eras/README.md](../../eras/README.md).
Every number below is in [report.md](report.md) and [decisions.json](decisions.json); every decision, card and
judgment is in [runs/](runs/) and [judging.json](judging.json).

## 1. With the controls, the first paper's "learning" disappears

The first paper found scores rising across eras in every run (+1.4 to +2.6 points an era) while the judge's own
hindsight subscore fell (within-run r = -0.58), and suspected recall, not learning. With the briefings fixed before
any run and an outside judge:

| | First paper (published) | Old system, controlled | New system, controlled |
| --- | --- | --- | --- |
| Score slope per training era | +1.4 to +2.6 | -0.7 | -1.1 |
| r(score, hindsight) within runs | -0.58 | +0.2 | -0.0 |
| Hindsight subscore (10 = none) | 5.17 to 7.33 | 8.8 | 9.0 |

The rise does not survive the controls, for either system, and hindsight leakage falls sharply once the judge no
longer chooses the next era's facts. This supports the first paper's suspicion with a measurement: its rising scores
came from the protocol (the judge writing the briefings and judging its own model's work), not from the firm learning.

## 2. Frontier Autolab scores lower than the first paper's system on this test

| Run | Training score (blind judge, 0-100) |
| --- | --- |
| old-1, old-2, old-3 | 63.0, 68.3, 64.7 |
| new-1, new-2, new-3 | 54.0, 56.3, 60.0 |

Every old run scores above every new run: the strongest separation three runs against three can give (exact one-sided
p = 1/20). The old system also has the higher mean in each of the six training eras (by 1.4 to 12.7 points). Without
the hindsight subscore the gap is wider: 59.7 against 48.5. Both systems' own judges scored them alike (62.1 and 64.7,
the new one higher); only the outside judge separates them, in the other direction.

| Measure (training eras unless stated) | Old | New |
| --- | --- | --- |
| Frontier accuracy (did it see the shift), 0-10 | 6.2 | 5.3 |
| Layer choice (did it build where value pooled), 0-10 | 5.2 | 4.3 |
| The chosen layer matched where value pooled | 0 of 18 | 2 of 18 |
| ... neighboured it | 18 of 18 | 13 of 18 |
| Decisions that commit to a product sold within the era (all eras) | 26 of 27 | 13 of 27 |
| Identity changes per era transition | 21 of 24 | 20 of 24 |
| Spend per nine-era run | $5.20 | $26.20 |

## 3. Why: an evidence-first system picks small, testable wedges

The new system's decisions say what happened. From 1996 on it funded a wedge in most eras, but nearly always a small
fixed-price service that a test could check within weeks: an Internet starter package (1996), a Year-2000 code scan
(1996), a HIPAA privacy kit or check for medical practices (2002, all three runs), a fixed-price AWS bill audit
(2008), an EU data-flow dossier (2014). In 1990 two of the three runs funded nothing. In one, eight bets were tested
against the briefing, none reached the bar of 75 (its scored claims: 57.4 to 59.2), and the board named the right
layer (connectivity between incompatible PCs and networks) but set a 20-reseller test for the next era instead. The
outside judge on the 2008 audit is typical: the board saw the shift to rented computing (frontier accuracy 6) and built
a cost audit beside the platforms where value pooled (layer 4).

The mechanism is the design. A bet is scored only from verified evidence, and in a history lab the only source is the
era's briefing; it must name a buyer, a price and a dated trigger; it must clear kill criteria written before it runs.
Wedges that a briefing documents best (dated regulation, a named buyer, a price) win; platform bets that rest on
extrapolation lose. The first paper's protocol asks each department directly for "reinvention toward the frontier"
and lets the board commit on argument.

The new system did reach the layer where value pooled twice, both in one run (a dial-up TCP/IP and email service in
1990, an Internet exposure review in 1996), which the old system never did; and one run in 2008 picked a hosted backend
for iPhone and Android app teams, years before that market formed. Its best decisions were bolder than the old
system's; its typical one was smaller.

## 4. What else held

- The foresight-commitment gap replicates in part: positive in 13 of 18 old eras and 9 of 18 new (mean 1.0 and 0.9),
  against 24 of 24 in the first paper. Neither system ever built on the layer it saw.
- The critic did not freeze either firm into fifty years without a product: identity changed in 21 and 20 of 24
  transitions. The new system's form of caution is smaller wedges, not none.
- One new-system decision used a name before it was public ("App Store" on January 1, 2008; announced March 2008);
  none of the old system's did.

## Limits

- One model (Claude Sonnet 5.5) for both companies; the judge (Claude Opus 5.5) is from the same family.
- The models know 1990-2020. The comparison is fair (same model, same briefings), but both scores mix judgment with
  recall; eras the models can't remember are the next test.
- The rubric is the first paper's: it rewards seeing the frontier and building on it, and does not reward evidence,
  verified claims or a wedge a small team can sell this quarter, which is what the new system is built for. The
  result measures that trade-off; it does not say the new system is worse at finding a startup to build now.
- Three runs per system; a decision judged three times, the middle of each subscore counted. Each decision went
  through a field-extraction step (Claude Sonnet 5.5) before judging; the new system's report left out what the board
  kills and keeps until 2026-12-09, so its decisions were rendered again from their records and judged afresh.
- Run durations include waits at the plan's usage limit.
