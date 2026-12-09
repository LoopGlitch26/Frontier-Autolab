# Formal proofs of the simulation's rules

`Autolab.lean` writes the simulation's fixed rules (`autolab/sim.py`) and the lab's spend gate
(`Engine._spend_gate` and `Engine._ask` in `autolab/engine.py`) as a small program in Lean 4. Lean then checks a proof
for each rule below, step by step, by machine. A proof here covers every possible input, where a test covers only the
inputs it tries.

A proof is about the Lean copy of the rules, not the Python itself. `tests/test_formal.py` links the two: it runs
both on the same 5,400 generated cases and checks that they give the same answers.

## Check it yourself

You need Lean 4 (installed with [elan](https://github.com/leanprover/elan)); the proofs use core Lean only, no
Mathlib and no downloads.

```
lean formal/Autolab.lean                      # checks every proof; prints nothing when all hold
python3 -m unittest tests.test_formal         # runs the Lean and the Python on the same cases and compares them
```

Each takes seconds (the comparison about 10 on a laptop). Without `lean` on the PATH the comparison is skipped and
says why. The proofs rely only on Lean's three standard axioms (`propext`, `Classical.choice`,
`Quot.sound`); the file has no `sorry`, `admit`, `axiom` or `native_decide`, and the test checks that too.

## Units

Money is whole cents, as the Python keeps cash. Customers and prospects are thousandths of a customer. Rates (win,
churn, gross margin) are per-mille, 0 to 1000, and a quantity times a rate is rounded down. A score is per-mille of
the target. Grades work on scores in units of 1/10,000, as the engine rounds scores to 4 decimals.

## What is proved

Each name is a theorem in `Autolab.lean`.

**1. Cash adds up.**
- `step_cash`: after a month, cash is last month's cash plus the month's income minus its costs.
- `step_income_is_revenue`: the month's income is exactly the revenue the company ends the month with.
- `steps_cash`: over any number of months, final cash is the starting cash plus all income minus all costs.
- `run_cash`: the same over a whole run with pivots and funding rounds: final cash is the starting cash plus
  everything that came in minus everything that went out.

**2. Death is final.**
- `step_dies`: a month that ends with cash below zero ends the company.
- `run_dead`: once a company is dead, nothing changes again: no month runs, no pivot, no round, no money in or out.
- `run_inv`: throughout a run, a company is alive exactly when its cash is not negative.
- `run_horizon`: a run never steps past its last month.

**3. A pivot keeps the team and its money.**
- `pivot_keeps`: a pivot leaves cash, the month, both teams' head counts, life and money raised unchanged.
- `pivot_legacy`: after a pivot, legacy revenue is all the revenue there was before (current plus earlier legacy).
- `pivot_fresh`: after a pivot there are no customers, no prospects, no current revenue, and the product takes 3
  months to build.
- `pivot_revenue`: a pivot neither adds nor loses revenue on the day it happens.
- `pivot_legacy_churn`: the legacy churn a pivot sets is a rate between 0 and 1, whatever was passed in.

**4. A new product sells nothing until it is built.**
- `building_no_sales`: while the product is being built, nobody decides and nobody buys.
- `steps_building`: each month takes one month off the build, and the count stops at zero.
- `pivot_quiet`: in each of the first 3 months after a pivot, nobody decides and nobody buys.
- `pivot_built`: after 3 months the new product is built.

**5. Funding only ever adds the round.**
- `fund_adds`: a round for a live company, before the last month, with a positive amount, adds exactly that amount
  to cash and to money raised.
- `fund_refused`: any other round (a dead company, too late, nothing to add) changes nothing.
- `fund_none`: no round, no change.
- `fund_never_lowers`: funding never lowers cash.
- `fund_shape`: funding either changes nothing or adds a positive amount to cash and money raised and nothing else.
- `apply_fund`: the round inside a run is exactly this rule.

**6. Customers stay within the market.**
- `flows_bounds`: in a month, decisions are between 0 and the prospects there were; new customers are between 0 and
  the decisions and fit in the accounts still free; churned customers are between 0 and the customers there were.
- `step_custInv`: so customers stay between 0 and the market's buyer accounts, and prospects never go negative.
- `step_revInv`: revenue and legacy revenue are never negative.
- `run_good`: both hold throughout any run.
- `hire_bounds`: a team never grows by more than 2 people in a month, and is never negative.

**7. The score is between 0 and 1 and rewards only survival and revenue.**
- `score_zero`, `score_dead`: a run that does not keep going, or a dead company, scores 0.
- `score_short_runway`: a company whose last cash covers 3 months of its burn or less scores 0.
- `score_bounds`: with revenue not negative, the score is between 0 and 1.
- `run_score_bounds`: so on every run the final score is between 0 and 1.
- `score_mono`: when the run keeps going, more revenue never scores less.
- `score_full`: when the run keeps going, the score is 1 exactly when revenue reaches the target.
- `score_is_exact_floor`: the per-mille score is the exact score times 1000, rounded down.

**8. The grade measures the share of the gap closed.**
- `grade_at_best`: matching the best team found grades 1.
- `grade_at_scripted`: matching the do-little scripted plan grades 0.
- `grade_mono`: a better score for the CEO's team never grades lower.
- `grade_exact`: the same three facts for the exact fraction, written without division.
- `grade_floor`: the per-mille grade without division: `grade × (up − ub) ≤ (ua − ub) × 1000 < (grade + 1) × (up − ub)`.

**9. The spend gate keeps the lab within its cap.** Proved with a provider that keeps to the budget it is given (see
below for what that leaves out). One call at a time:
- `gate_room` and `budget_after_gate`: after the gate lets a call through, more than the reserve is left, and the
  call's budget (what is left, at most $2) is not negative and fits under the cap.
- `call_inv`: one call through the gate keeps spent within the cap.
- `calls_inv`: over any sequence of calls and approvals, spent never exceeds the cap.
- `calls_raises`: the cap only moves by approvals: it is the starting cap plus $5 per approved raise.
- `spent_within_approved`: so spent never exceeds the starting cap plus $5 per approval the person gave.
- `calls_stopped`: after "Stop the lab", nothing more is spent.
- `askAsWritten_breaks_cap`: `_ask` as first written, retried, broke the cap with no approval (see "What the proofs
  found").
- `ask_inv`: `_ask` as fixed, retried or not, keeps spent within the cap: a retry is a second gated call.
- `ask_fixes_the_counterexample`: on the case that broke it, the retry now asks and spends within the raised cap.

Calls at the same time (`Engine._hold`, `Engine._settle`): each call holds its budget out of the room left until it
settles, so a book records what is spent and what calls in flight still hold, and starts, settles and the person's
answers can come in any order.
- `happen_within`: every start, settle and answer keeps spent plus what is held within the cap.
- `play_within` and `play_spent_within_cap`: so over any interleaving of calls, spent never exceeds the cap.
- `start_when_stopped`: a stopped lab starts no call; calls already in flight still settle and are charged.
- `answer_waits_for_calls`: the person is asked only when no call is in flight, since a call in flight may still
  free room.

**10. A lab resumed after a crash pays for nothing twice.** A request whose key is in the record comes back from it
at no cost; any other is paid for and recorded in one transaction; a crash keeps the record and the app, started
again, asks from the start of the run ([the record](../docs/architecture/record.md)).
- `replay_pays_once`: within one start of the app, each key is paid for at most once.
- `replay_records_all`: every key a start asked is in the record after it.
- `resumes_pay_once`: over any number of crashes and restarts, each key is paid for at most once.
- `replay_keeps`, `replay_paid_kept`, `replay_paid_new`: the record only grows, a key paid for is recorded, and a key
  is paid for only if the record did not have it.

The model is about keys. That the engine gives each request the key the model assumes, and charges and records in
one transaction, is checked by `tests/test_long_runs.py`: the simulation and a real week are crashed at every point
in turn, once, twice and three times in a run, and each resumed run ends as an uninterrupted one did, with the same
spending, one call more per crash (the one cut off), no question asked twice and no timeline line twice.

## How the Lean is tied to the Python

The end of `Autolab.lean` is a checker (`main`) that runs the proved functions on cases sent one per line.
`tests/test_formal.py` makes the cases from one seed (so any failure replays), runs the checker once, runs the Python
on the same cases and compares:

| Rule | Cases | Python compared |
| --- | --- | --- |
| funding | 1,000 | `sim.fund` |
| pivot | 500 | `sim.pivot`, every field the model has |
| score | 1,500, a third of them at, just above or just below 3 months of cash | `sim.runway`, `sim.keeps_going`, `sim.score` |
| grade | 1,000 | the grade line of `Engine._operate`, read from the engine's own source |
| a month's books | 800 random months | `sim.step`: cash, alive, the build countdown, no sales while building, and the bounds of theorems 6 and 7 on the Python's own numbers |
| spend gate | 200 sequences of up to 8 calls, about a third of neighbouring pairs run as one `_ask` whose first reply is unusable | `Engine._ask` and `Engine._spend_gate`, with a stand-in provider and a stand-in person answering |
| calls in flight | 400 interleavings of up to 14 starts, settles and answers | `Engine._hold` and `Engine._settle`, step by step, with a stand-in person answering |
| cents | 5,007 amounts | `sim.cents` turns dollars into exactly the model's cents |

The test also fails if the proofs print anything (an error, a warning, a `sorry`). Changing a rule on either side
makes it fail: 7 deliberate changes to the Python and 2 to the Lean were each caught, and so was undoing each of the 5
parts of the spend-gate fix below and each of 11 deliberate breaks of the book of calls in flight.

## What the proofs found

Two gaps in the spend gate in `autolab/engine.py`, both now fixed, each with a test in `SpendGateRegressions`
(`tests/test_formal.py`) that failed before its fix:

1. **A retried call was not gated again.** `Engine._ask` read the lab once, before its first attempt. When the reply
   was not usable JSON, the second attempt got the same budget and the gate did not run between them. With a $1.00
   cap, nothing spent and a provider that keeps to each budget it is given, the lab spent $2.00 with no approval
   (`askAsWritten_breaks_cap`). Fixed: a retry goes through the gate again and gets a budget on what is left
   (`ask_inv`; `test_a_retried_call_stays_within_the_cap`). Since the retry's gate now runs while the agent is shown
   working, "Stop the lab" there also ends the agent's turn cleanly (`test_a_stop_at_the_retry_ends_the_call_cleanly`).
2. **At exactly $0.05 left the gate decided by float rounding.** `spent < spend_cap - CALL_RESERVE` in float dollars
   let $3.34 spent of a $3.39 cap through with no approval (3.39 − 0.05 is 3.3400000000000003), while $4.95 of $5.00
   asked. Over caps up to $1,000, 22% of the cases with exactly $0.05 left disagreed with the rule in whole cents. The
   cap still held, since such a call's budget is $0.05. Fixed: the gate compares whole cents, as the model does
   (`test_the_gate_decides_alike_at_exactly_the_reserve`), and the conformance test no longer stops at that line.
3. **Calls at the same time passed the cap together.** The engine runs memos, board positions and bets three at a
   time, and each call passed the gate on the same `spent`: three calls on a $1.00 cap with nothing spent were each
   given $1.00 and spent $3.00 with no approval (a real run went $0.10 past a $0.50 cap this way on 12-04). Fixed:
   each call holds its budget, at most $2 (`CALL_HOLD`, above the costliest real call, $1.71), until it settles; a
   call with no room waits while others are in flight and the person is asked once none are, one question at a time
   (`play_spent_within_cap`; `test_calls_at_the_same_time_stay_within_the_cap`, which now spends $5.00 of a cap raised
   to $6.00 with one question).

## What is not proved

- **The AI roles' judgments.** The referee's rates, the CEO's and the search's plans, and every other model answer are
  inputs here. The proofs say what the code does with any judgment, not whether a judgment is right.
- **The Monte Carlo statistics.** Sampling (`sample`, `path`'s draws), means, standard errors, percentiles, bands,
  the drivers' rank correlations, `requirement`'s bisection and `swing` are not modelled.
- **Float rounding.** The Python keeps customers, prospects, rates and revenue as floats; the model uses whole units
  and rounds down. The proofs about customers and revenue hold for the model; the Python is only checked to meet the
  same bounds on 800 random months. The score and grade are compared to within float error, and "more than 3 months
  of cash" is decided exactly in the model but by float division in the Python (no disagreement found in 1,500
  cases, 222 of them exactly on the line and 483 within a cent of it, but not proved).
- **The funnel's numbers.** Leads, saturation, seller capacity and the share of prospects deciding each month are
  inputs to the model, not computed by it. `clean_range`, `widen`, `guard_win`, `saturation` and the fallback of
  `clamp_rate` for values that are not numbers are not modelled.
- **What the engine is trusted to do before the simulation runs.** The proofs assume bounded inputs: rates between 0
  and 1, buyer accounts not negative, prices not negative. `Engine._sim_setup` and `Engine._sim_plan` enforce these;
  `sim.step` itself does not.
- **Rounds under half a cent.** `sim.fund` adds `cents(amount)`, which is 0 for amounts under half a cent, while money
  raised still grows by the amount; the model counts whole cents only.
- **The provider keeping to its budget.** The spend proofs assume a provider never charges more than the budget it is
  given. In the code, the Anthropic API and OpenAI-compatible providers do not use the budget at all; Claude Code gets
  it as `--max-budget-usd`, rounded to the nearest cent (so up to half a cent over), and whether Claude Code treats it
  as a hard ceiling is not checked here.
- **That a waiting call is ever served.** The proofs are about what is spent, not about progress: that a call waiting
  for room is woken when a call settles is tested on the engine, not proved.
- **Web searches.** A search holds $0.10 like a call holds its budget (`Engine._search`; every function that adds to
  the lab's spending is checked to hold first), but the search is not told that budget: Claude Code's search is given
  $0.10 whatever is left, and the Anthropic API's search is given none. With less than $0.10 left, one search can end
  a few cents past the cap.
- **Anything else.** The rest of `Engine._operate`, the other engine code, the web, the data sources and the UI.
