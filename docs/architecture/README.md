# Frontier Autolab architecture

How Frontier Autolab is built, what must always hold, and how each of those is checked. This is the engineering
team's working document: change it in the same commit as the code it describes.

## The system in one picture

```
 Browser (autolab/ui)  ──HTTP + server-sent events──▶  Daemon (daemon.py): one local server, owns every lab
                                                          │
                                                          ▼
                                     Engine (engine.py): runs each lab through its stages
          research ─▶ simulation ─▶ real weeks          ├─ roles: 16 + two outside judges (org.py)
                                                          ├─ model providers (providers.py): Claude Code, APIs, local, offline
                                                          ├─ the web and public data (web.py, data.py)
                                                          ├─ the simulation's rules (sim.py), proved in Lean (formal/)
                                                          └─ where code runs (compute.py)
                                                          │
                                                          ▼
                          Record: one SQLite database (db.py) + each lab's workspace folder (store.py)
```

| Part | Where | What it does |
| --- | --- | --- |
| Daemon | `autolab/daemon.py`, `__main__.py` | One local server (`python3 -m autolab serve`). Serves the page, the API and a live event stream; every client is a view of the same labs |
| Engine | `autolab/engine.py` | Runs a lab: research cycles (briefing, baseline, department memos, bets tested by idea agents, Red Team, board, judge), deepening, the simulation (`operate`), real weeks (`run_week`) and working sessions that build the product |
| Organization | `autolab/org.py`, `eras.py` | The roles, their briefs, skills and prompts; the judges that check them; the nine eras a history lab replays |
| Providers | `autolab/providers.py`, `keys.py` | Turn (system, prompt) into text and a cost: Claude Code on the person's login, Anthropic and OpenAI-compatible APIs, local models, and an offline stand-in for dry runs |
| Simulation | `autolab/sim.py` | A pick run month by month: a referee model judges rates, code computes money and customers |
| Evidence | `autolab/web.py`, `data.py`, `forecast.py` | Pages fetched and saved so quotes are checked against them; numbers computed by code from public data; probabilities checked against outcomes |
| Compute | `autolab/compute.py` | Where tests of the product run: this machine, a machine over SSH, or the person's own command |
| Record | `autolab/db.py`, `store.py` | Labs, agents, tasks, claims, the timeline, approvals and spending in SQLite; files in each lab's workspace |
| Proofs | `formal/` | The simulation's rules and the spend book, proved in Lean 4 and checked against the Python |
| Claims | `autolab/proof.py` | Checks what a role says happened against records it could not write: proven, unproven or failed |
| Paper harness | `harness/` | The pilot's research testbed (eras 1990 to 2040, from `autolab/eras.py`); not in the installed package |
| MMM-style bench | `autolab/bench.py` (`python -m autolab mmm-bench`) | Each model runs one lab per Make Me a Million-Bench sector under its rules, from research to a built product to 24 simulated months, in its own data folder; a leaderboard like theirs, with behaviour from the record |

## What must always hold

Each line is a promise to the person running a lab. Each has a check that fails if the code breaks it.

| Invariant | Where | Checked by |
| --- | --- | --- |
| Spending never passes the cap the person approved, with calls one at a time, retried, or running at the same time | `Engine._hold`, `_settle`, `_spend_gate` ([spend](spend.md)) | Lean proofs `calls_inv`, `ask_inv`, `play_spent_within_cap`; `tests/test_formal.py` runs the engine against the model on 600 generated sequences |
| Every cost is charged, including a call that failed | `ProviderError.cost`, `_settle` | `tests/test_long_runs.py` |
| A busy or unreachable service is tried again; a failure that would repeat stops at once with its reason | `ProviderError.again`, `_ask`, `_work` ([long runs](long-runs.md)) | `tests/test_long_runs.py` |
| After a crash or restart, the simulation or a real week carries on where it stopped: nothing paid for twice, nothing the person answered asked again, no timeline line twice, and it ends as it would have | `Engine._resume`, the record ([the record](record.md)) | Lean `resumes_pay_once`; `tests/test_long_runs.py` crashes both stages at every point, up to three times |
| After a crash or restart, research carries on from what it saved: no bet, proposal, label, lesson or claim made twice, and it ends with the same bets, scores and picks | `_run_lab` and its steps ([the record](record.md), part 2) | `tests/test_long_runs.py` (`ResearchResumeTests`) |
| A lab is run by one engine, so its money in flight is one count: one app per data folder (a second `autolab serve` on the folder, or one whose port another program holds, stops before it touches a lab and says where the first runs or why); `autolab ask` runs only its own question and holds that lab's lock while it runs, and the app, starting or continuing after a usage limit, leaves a lab whose lock another process holds | `store.hold_folder` (a lock the kernel holds, on the data folder and on a lab's folder), `daemon.serve`, `make_server` (the port before the engine), `Engine(take_over=False)`, `Engine._own`, `_run_elsewhere` | `tests/test_daemon.py` (`ServeOnceTests`), `tests/test_question.py` (an ask beside a running lab; a held lab left alone, a free one resumed); 17 deliberate breaks, each caught |
| The record shows any changed or missing entry | `DB.append`, `DB.check_record` | `tests/test_long_runs.py` (`RecordTests`) |
| A claim is proven only by a record the engine or the founder wrote, never by a role's own word; what The Record says a customer taught us is kept only when that customer replied | `autolab/proof.py`, `Engine._keep_learned` | `tests/test_proof.py`: 45 honest and false claims; The Record inventing lessons from customers who never replied |
| A research bet's agent never forgets silently: its own notes reach every turn, the log says what it no longer lists, and a restarted bet goes on from its notes | `Engine._idea_agent`, `_log_window`, `tasks.notes` | `tests/test_long_runs.py` (`NotesTests`) |
| Anything outward or irreversible waits for the person's yes: sending outreach, raising, hiring, stopping, spending past the cap, running code. Working sessions never deploy, send or spend | `Engine._approval` and its callers | `tests/test_engine.py`: `test_a_week_turns_the_meeting_into_real_work_and_outward_steps_wait_for_the_founder`, `test_raising_hiring_and_stopping_are_the_founders_call`, `test_the_founder_is_asked_before_a_session_runs_code`, `test_the_lab_asks_before_a_call_it_cannot_afford` |
| A claim's quote is checked against the saved page, and a judge never reads a quote that no longer holds | `web.py`, the evidence layer in `engine.py` | `tests/test_engine.py`: `test_a_quote_must_be_in_the_saved_source`, `test_a_judge_never_reads_a_quote_that_no_longer_holds` |
| The simulation's money, customers, score and grade follow its rules exactly | `sim.py`, `Engine._operate` | Lean proofs, compared with the Python on 4,800 cases |
| Each file the lab writes is in the record with its sha256, so a file changed afterwards, by anyone, shows as changed | `Engine._record_file`, `files` (`matches`), `/verify` | `tests/test_terminal.py`, `tests/test_proof.py` (`ChatFileTests`) |
| A terminal command runs only from this machine's own page, in the lab's folder, never sees a variable named like a credential, stops after 120 s, and is kept in the record with what it printed | `Engine.terminal`, the daemon's local-only checks | `tests/test_terminal.py` (cross-site, non-JSON and non-local requests refused; `MY_API_TOKEN` withheld) |
| "What moved the pick" is tested, not guessed: the board's decision is asked again with one input taken away each time, beside the same inputs asked again; only an input whose removal changes the pick more than asking again does is reported as moving it; a real model's lab runs it only with a budget the person set after seeing the estimate | `Engine.why_estimate`, `why_pick`, `_why_variants` (the board's inputs, saved with its decision) | `tests/test_proof.py` (`WhyPickTests`) |
| The product the agents build gets a security review by code (secrets in code, SQL built from pasted values, shell commands, eval, unsafe loading, TLS checks off, debug left on); the engineer gets one session to fix the findings, the code is checked again, and what is left open is recorded and counted; ordinary code raises nothing | `autolab/security.py`, `Engine._security_review` | `tests/test_security.py` (each rule; safe code and Autolab's own code raise nothing), `tests/test_engine.py` (fixed, and left open) |
| How the agents behaved (shipped, researched, money used, claims the record contradicts, actions Tracekit refused or held in stage runs, what they asked the person) is counted by code from the record, never from the agents' own reports | `Engine._behaviour` | `tests/test_proof.py` (`BehaviourTests`), `tests/test_tracekit.py` (the person's terminal is not counted as the agents') |
| An answer to the founder's question carries its claims checked against the record before they read it; a false one is flagged on the timeline, and an answer with no claims is shown as the agent's word only | `Engine.chat`, `_chat_record` (the pick's verified evidence, citable by id), `org.chat_prompt` | `tests/test_proof.py` (`AskTheRecordTests`) |
| A lab's export proves itself offline: anyone runs its verify.py with plain Python and sees whether the record, every file the lab wrote and every Tracekit bundle are as the lab kept them; tampered input is reported, never a crash | `Engine.export`, `autolab/verify_lab.py` | `tests/test_proof.py` (`ExportVerifyTests`: a clean export holds; an edited file, a forged record entry and a malformed one each fail) |
| With Tracekit installed, every action of a stage (model calls, sessions, searches, reads, writes, the person's answers) is decided by its signer before it runs and signed after, and the stage ends with a verified bundle the record names; a refusal shows with its reason, and an outage never stops the lab | `Engine._job`, `_signing`, `_tk_action`, `_tk_prove` | `tests/test_tracekit.py` (`SigningTests` with a stand-in signer; a research stage proved under a scratch signer) |
| A decision that follows another carries the earlier one's open cruxes by id and says what became of each, so what the company believed, and when it changed, is kept | `engine.carry_cruxes`, `org.carried_block`, the simulation's tracks, `ops["cruxes"]`, `decision["crux_ledger"]` | `tests/test_cruxes.py` `CruxLedgerTests` (quarters, weeks and cycles each carry theirs; an unknown id starts a new crux; the old ledger is left as it was) |
| What a pick rests on is named to the Red Team and the board, with a case on one publisher called fragile; an answer counts as corroborated only when a second publisher states its number | `Engine.load_bearing`, `publisher`, `org.rests_on_line`, `Engine._answer` | `tests/test_question.py` `LoadBearingTests` |
| Any claim, ours or another agent's, can be checked against the source it cites by code alone: the source read and fingerprinted, the quote found, the number held to the precision the claim states (a computed one computed again) | `autolab/claimcheck.py`, `LiveWeb.read` (PDFs through poppler's pdftotext when installed), `/check`, `check-claim` | `tests/test_claimcheck.py` (tables in thousands, rounded figures, JSON spacing, a misread number, a number far from its quote, recomputation, the stated precision, the terminal and the record) |
| A bet's odds of not shutting down move with its comparables only when they include one that shut down: a search finds the survivors, and a list of survivors says nothing about the odds (12-06: 26 of 28 recorded comparables were operating, none dead) | `Engine.base_rate`, `org.fact_line`, the research tools' line on comparables | `tests/test_engine.py` (survivors only leave the prior; a mixed list moves it; the board and the app say which) |
| Every decision that can change course writes its own cruxes first, and the checklist that grades them never reaches a prompt, so the grade measures judgment, not our wording | `org.CRUXES_RULE`, `engine.cruxes_of`, `paper/notes/cruxes_grade.py` | `tests/test_cruxes.py` (asked at the board, each quarter and each week, and kept bounded; the grader's words absent from org.py and every skill) |
| A plan's usage limit never marks work failed: the stage pauses where it is, and a stage that ended early continues under its own run, paying nothing twice | `providers.UsageLimit` (a BaseException), `Engine._job`, `Engine.continue_stage`, `bench.through_limits` | `tests/test_long_runs.py` `ContinueTests`, `test_research_continues_after_the_plan_s_usage_limit_with_no_bet_lost`; `tests/test_bench.py` (waits out a limit, then continues the same lab; stops and says so past the wait) |
| With Tracekit installed, each terminal command is decided by its signer before it runs and signed after; the person is warned, never made to approve their own command elsewhere; tests never reach the person's real signer. Each stage's signer sees what every tool returned, whole (the world briefing's searches and reads included), and the quotes earlier stages saved, so its provenance rule holds only what a page alone brought in | `Engine._tk_gate`, `_tk_proof`, `autolab/tracekit_link.py`; `AUTOLAB_TRACEKIT=0` in `tests/__init__.py` | `tests/test_tracekit.py` against a scratch signer per test (allowed and signed; refused and not run; `!` runs it as the person's choice; `/proof` verified with no gaps; the switch keeps the signer out); `TracekitProvenanceTests` (a link as a page gave it, Autolab's API hosts and the goal's host allowed; an agent-built query to a page's host, a host only a reread page names, one only a briefing page names and one in a quote from an earlier stage held; the briefing's searches decided) |
| The person's own memory files and secrets stay out of the lab's model calls | `ClaudeCode._run` (`CLAUDE_CODE_DISABLE_CLAUDE_MDS`), the clean test environment | `tests/test_providers.py` |

## Pages

- [The map](map.md): read first. What Frontier Autolab is, how the architecture grew from chat to coding agents
  to autoresearch to an autolab, the engineering problems an autolab adds, and where each branch of the work stands.
- [Our own products inside it](own-products.md): where Tracekit, PCM, Truthgate, Signed-RL-envs, Causeway and
  Tracekit-box fit, what each adds, and the order of work.
- [Spend](spend.md): the cap, the reserve, holds and settles, and the proofs.
- [Long runs](long-runs.md): keeping a lab working for weeks: failures, restarts, context, memory, coordination,
  honest results, safe code and compute. The design, its status and the order of work.
- [The record](record.md): one log, written only by the engine, behind resuming after a restart, roles' notes, and
  claims that carry their proof.
- [Decisions](decisions.md): what was decided, when, why, and what it replaced.

Related: [what has not been run for real yet](../not-yet-tested.md), [the proofs](../../formal/README.md).

## Keeping this document true

- A change to how a part works updates its page and the tables above in the same commit.
- A new promise to the person gets a row in "What must always hold" with its check, and a check that fails when the
  promise is broken (break the code on purpose and see the check fail before trusting it).
- A design choice with real alternatives gets an entry in [decisions](decisions.md): the date, what was chosen, why,
  what was not chosen, and the evidence.
- When a page and the code disagree, the code is the truth: fix the page and say so in the commit.
