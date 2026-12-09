# Spend

The person sets a cap on what a lab may spend. Every model call, working session and web search is paid from it,
and nothing spends past it without the person's yes.

## How it works

All of it is in `autolab/engine.py`.

- **Hold, then settle.** Before anything that spends, `_hold` takes its budget out of the room left under the cap
  and records it as held: at most `CALL_HOLD` ($2) for a model call, `BUILD_BUDGET` ($5) for a working session and
  `SEARCH_HOLD` ($0.10) for a web search. The provider is told that budget (Claude Code's `--max-budget-usd`). When
  the call ends, `_settle` releases the hold and charges what the call cost, also when it failed. Only `_settle`
  adds to the lab's spending.
- **Room left** = cap − spent − what calls in flight hold, in whole cents.
- **The reserve.** A call starts only with more than `CALL_RESERVE` ($0.05) of room, so none starts that it can't
  afford (a real run once stopped at $3.497 of $3.50).
- **No room.** While other calls are in flight, a call waits: they may free room when they settle. Once none are in
  flight, the person is asked "Raise by $5" or "Stop the lab", one question at a time for the lab; every waiting call
  goes on from the answer.
- **Stop.** A stopped lab starts nothing; calls already in flight finish and are charged.
- **Retries.** Each attempt of a call holds its own budget, so a retry is paid like a new call.

The page refuses a question to an agent with no room left (`Engine.chat`), by the same rule in whole cents.

## Why this shape

Calls run side by side (three board positions at once, up to five bets researched at once; department memos one at a
time since they stopped herding). Each used to check the cap against the same spending, so three calls on a $1.00 cap
were each given $1.00. Holding the budget makes what is in flight count before the next call starts. The $2 limit is
above the costliest real call (an idea turn that cost $1.71 on 12-04), so it cuts nothing real; on a $5 cap several
calls still run side by side. Near the cap, calls take turns instead of asking the person early.

## Proofs and checks

`formal/Autolab.lean`, section 9, proves with a provider that keeps to its budget:

- one call at a time, retries included: spent never exceeds the cap, the cap moves only by approvals, a stopped lab
  spends nothing more (`calls_inv`, `spent_within_approved`, `calls_stopped`, `ask_inv`);
- any interleaving of starts, settles and answers: spent plus what is held never exceeds the cap
  (`play_spent_within_cap`), and the person is asked only with nothing in flight (`answer_waits_for_calls`).

`tests/test_formal.py` runs `_ask`, `_hold` and `_settle` against the model on 600 generated sequences, and checks
by reading the source that every function that settles holds first. Real threads are tested in
`SpendGateRegressions`.

## Limits

- A provider is trusted to keep to its budget. The Anthropic and OpenAI-compatible APIs are not told a budget.
  Claude Code checks its budget only between turns, so one reply could run past it: twice on 12-07 a runaway reply
  wrote about 128,000 tokens, $1.29 on a $1.00 cap. Each Claude Code call and working session, and each Anthropic
  API call, is now told the most tokens a reply may write (`CLAUDE_CODE_MAX_OUTPUT_TOKENS`, or `max_tokens`): what
  its budget pays for after the prompt (counted as a token per 2 bytes, more than any text has), at the model's
  output price (an unknown model's at the dearest), at least 1,000 and at most 16,000. Below what 1,000 tokens cost
  ($0.01 on Sonnet, $0.02 on Opus, $0.05 on Fable 5.1) a reply can still pass its budget by that much. An
  OpenAI-compatible provider is told no limit, since endpoints name it differently; none has been tested for real.
- A web search is held at $0.10, but the search itself is not told that, so with less than $0.10 left one search can
  end a few cents past the cap.
- That a waiting call is eventually served is tested, not proved.

## History

- 12-04: the reserve, after a run stopped at $3.497 of $3.50.
- 12-05: the Lean model found a retry that skipped the gate ($1.00 cap, $2.00 spent) and a float rounding at exactly
  $0.05 left; both fixed. Searches made to pass the gate.
- 12-06: holds and settles for calls at the same time; failed calls charged what they cost.
- 12-07: a Claude Code reply's length bounded by its budget, after two runaway replies passed a $1.00 cap; 12-09,
  working sessions and the Anthropic API too.
