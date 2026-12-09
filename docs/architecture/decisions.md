# Decisions

Architecture choices that had real alternatives, newest first. Each says what was chosen, why, what was not, and the
evidence. Add an entry in the commit that makes the change.

## 2026-12-06: Claims carry their proof, checked against records the claiming role could not write

- **Chosen:** the semantics of the proof-carrying message protocol (arXiv 2610.39109) inside one app: the engine is the
  attesting party, since it runs every tool, test and approval and records the result; a claim names its evidence and
  gets proven, unproven or failed. Eight claim types to start (quote, number, score, tests_passed, reply, sent,
  approved, file).
- **Why:** a role that says "the tests passed" or "the customer wants this" is the party in doubt; only a record it
  could not write settles it. First used where a false claim reaches the founder about real people.
- **Not chosen yet:** signatures and Merkle inclusion proofs. Inside one process the engine's own database is the
  record and the hash chain shows any edit; signing matters once messages leave the machine or several parties
  verify, as with Tracekit.

## 2026-12-06: Research resumes from what it saved, not by replay

- **Chosen:** every research step made safe to run again, so a resumed lab runs `_run_lab` from the top and each
  step finds what it already did (see [the record](record.md), part 2). Model calls still come back from the record
  when they ask the same thing.
- **Why:** research bets run side by side and each sees what the others verified so far, and they finish in any
  order, so a replay from the start would not ask the same things and would pay again for most of them.
- **Cost:** a bet that was running starts again. It keeps every quote and number it had verified, so its later turns
  are new work, not repeats; the money spent before the restart bought evidence that is kept.
- **Found on the way:** a claim made twice for the same bet counted twice as evidence; claims are now made once per
  bet. A bet cut off between finishing and being scored was left unscored; it is scored on resume.

## 2026-12-06: Resume by replaying the run from the record

- **Chosen:** deterministic replay. Every model reply, answer from the person and working session in a run is
  recorded under a key made from what was asked; after a restart the same stage runs again from the lab as it was when
  it began, and recorded requests come back at no cost. Rows the run writes (timeline lines so far) are keyed the
  same way. Charging and recording happen in one transaction.
- **Why:** it needs no change to the stages themselves, works for any stage that asks the same things given the same
  answers, and one log also serves notes and proof later ([the record](record.md)).
- **Not chosen:** saving each stage's state at fixed points (every stage would need its own resume code, and work
  between two points would be paid for again); a workflow engine as a separate server (a new dependency and service
  for an app that runs on one machine).
- **Condition it relies on:** a stage asks the same things in the same order given the same answers. Parallel calls
  are collected in submission order (`pool.map`) and randomness is seeded by the lab. Research bets finish in any
  order (`FIRST_COMPLETED`), so research needs keyed writes before it can resume.
- **Not replayed:** questions about money ("spend" approvals) are always asked again.

## 2026-12-07: A call that hung gets one new try

- **Chosen:** a model call that ran out its whole timeout (600 s) is tried once more, never the busy-service ladder;
  a working session that hangs is still not started over. Changes the 12-06 entry below, which stopped a timeout at
  once.
- **Why:** in a sealed fact-set round five calls stalled 375-445 s and wrote about 1,000 characters for $0.02
  each (a normal call takes 5-10 s), and one that hung 600 s left its question unanswered. Those were stalls, which a
  new try gets past. The 12-04 case the old rule guarded against (a 578 s turn that wrote 61,000 tokens) would hang
  as long again, so one try bounds it.
- **Not done:** what a stopped call spent is unknown and is not charged (its `--max-budget-usd` bounds it); charging
  the whole hold would book up to $2 for a stall that cost $0.02 and leave no room for its new try.

## 2026-12-06: Retry a busy service; stop on a failure that would repeat

- **Chosen:** every provider failure says whether another try could succeed. HTTP 408, 409, 425, 429, 5xx and 529,
  unreachable or cut-off connections, and Claude Code's "overloaded" or connection errors are tried again after 10 s,
  60 s and 300 s, with a line on the timeline each time. Budgets, sign-ins, bad requests, a plan's usage limit and a
  call that ran out its whole timeout stop at once with the reason. A busy try does not use up the one retry for an
  unusable reply.
- **Why:** a lab runs for hours with hundreds of calls; one failure ended the whole simulation as "Simulation
  failed", and everything paid for was lost.
- **Not chosen:** retrying everything (a budget or a sign-in fails the same way each time, and a timed-out call would
  likely run as long again); switching to another provider on failure (not yet: it needs the person to have set up
  more than one).
- **Found on the way:** a failed Claude Code call reports what it cost, and nothing was charged for it. Failed calls,
  sessions and searches are now charged.

## 2026-12-06: Hold a call's budget while it runs

- **Chosen:** each call holds its budget (at most $2 for a model call) out of the room left until it settles; a call
  with no room waits for calls in flight before the person is asked. See [spend](spend.md).
- **Why:** three calls at once on a $1.00 cap were each given $1.00 ($3.00 spent, no approval); a real run went $0.10
  past a $0.50 cap.
- **Not chosen:** giving each call all the room left (the cause); a third of the room each (would cut real calls
  that cost up to $1.71); making calls take turns always (three times slower); asking the person as soon as room runs
  out (asks for money a call in flight may be about to free).

## 2026-12-05: Prove the fixed rules in Lean

- **Chosen:** the simulation's deterministic rules and the spend gate written in Lean 4 (core only, no downloads at
  build time), proved, and checked against the Python on generated cases.
- **Why:** a test covers the inputs it tries; a proof covers all of them. The proofs found two spend bugs the tests
  had missed.
- **Not chosen:** proving the model's judgments (they are inputs) or the Monte Carlo statistics (sampled, not exact).
