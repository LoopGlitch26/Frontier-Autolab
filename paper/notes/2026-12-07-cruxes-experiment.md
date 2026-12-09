# Cruxes experiment, 2026-12-07

**Question:** does asking the board to write its cruxes first (the questions that would change the call, from the side
of each party outside the company) widen what its reasoning covers?

**Method** (`paper/notes/cruxes_experiment.py`): the 10 board decisions of the bench `runs/mmm-2026-12-06b` (5 on
Sonnet 5.5, 5 on Haiku 5.5, one per sector) were asked again with today's board prompt, on the inputs each decided
with, by the model that decided it, on a copy of the bench's data. The original and the new decision were graded by
`cruxes_grade.py` against 14 areas of a moat checklist that no prompt contains, by a model that did not decide (Haiku
graded Sonnet's decisions, Sonnet graded Haiku's; each pair had the same grader). Spent: $0.55.

**Result:**

| | Decisions | Areas covered, before | After | Up | Down | Pick kept |
| --- | --- | --- | --- | --- | --- | --- |
| Sonnet 5.5 | 5 | 30.0% | 44.3% | 4 | 0 | 3 |
| Haiku 5.5 | 5 | 34.3% | 38.6% | 2 | 0 | 4 |
| All | 10 | 32.1% (4.5 of 14) | 41.5% (5.8 of 14) | 6 | 0 | 7 |

Areas gained: buyers' leverage (5 decisions), what would stop an entrant (3), and one each of regulation, rivals'
reactions, rivals' behaviour, suppliers, where the edge sits, industry returns and substitutes. Lost: one each of
rivals' reactions and suppliers.

**What it does not show:**

- Today's prompt differs from the bench's in more than the cruxes rule: what a pick rests on, the survivors-only
  wording of base rates, and the advice to look for dead comparables also arrived since. The gain is the current
  prompt's, not the cruxes rule's alone. A clean arm asks again with the cruxes rule taken out.
- One new decision per lab: no measure of how much coverage moves when the same prompt is asked twice. 6 up and 0 down
  would happen by chance about 3% of the time if each change were a coin flip, but the wobble is not measured.
- 3 of 10 picks changed. Whether the new picks are better is not graded here.
- Coverage counts areas addressed, not whether they were answered well.
