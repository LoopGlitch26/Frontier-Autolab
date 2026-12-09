# Long runs: keeping Frontier Autolab working for weeks

Part of the [architecture](README.md). Each row's status is kept current as the work lands.

A lab runs research, then a simulation of 16 roles over 8 quarters, then real weeks with outreach and working
sessions. That is hours to weeks of work and hundreds of model calls. Over that horizon, problems that never show in a
short test decide whether the run is worth anything. This page lists each problem, what the research found, what the
engine does today, the fix and how the fix is checked. Order of work is at the end.

Sources: research on long-horizon agents (a benchmark of 2 to 12 hour engineering runs, arXiv 2606.05080), on why
multi-agent systems fail (Cemri et al., arXiv 2503.13657), our own paper on fifty-year organizational runs (`paper/`),
and established practice for durable execution, sandboxing and resource accounting in distributed systems.

## A. The run survives failures

| Problem | Today | Fix | Checked by |
| --- | --- | --- | --- |
| A1. A blip kills the run. Rate limits, an overloaded service and dropped connections are normal over hours | **Done 12-06.** Before: no retry anywhere; one `ProviderError` ended `operate` as "Simulation failed" | Each failure says whether another try could fix it (`ProviderError.again`). A busy or unreachable service is tried again after 10, 60 and 300 s; a budget, sign-in or bad request stops at once with its reason; a call that hung for its whole timeout gets one new try (12-07: hangs were stalls). **A plan's usage limit is its own kind (12-06)**: `UsageLimit`, a BaseException, so no handler inside a stage takes it for a failed call, search or bet (the second bench lab's bets were marked failed one by one); the stage pauses where it is and carries on by itself once the limit resets: at the time the message names (a weekly limit's date included) and two minutes after, else half an hour later, checked once a minute by the app (`Engine._limit_due`; the state is in the database, so a restart loses no pause). After 3 pauses in a row with nothing paid for in between it waits for the person's `/continue`. A failed call is charged what it cost. Not yet: moving to another configured provider | `tests/test_long_runs.py`: each kind of failure from each provider, bounded tries, a stop during the wait, failed calls charged, the 12-06 limit messages and reset times, research paused by a limit ending with the same bets; 10 deliberate breaks each caught, and 7 for the usage limit and continue |
| A2. A crash or restart loses everything paid for | **Done 12-06 for research, the simulation and real weeks; deepening next.** Before: a daemon restart marked every running lab "stopped"; the simulation saved its result only at the end. **Done 12-06: a stage that ends early continues.** Before, a stage stopped at its cap, by the person, by a plan's limit or by a failure dropped its run, so starting it again paid for everything again (a bench simulation stopped after 53 paid calls). Now it keeps its run, and `Engine.continue_stage` (`/continue [dollars]` in the terminal) starts it again under that run: what it paid for comes back from the record at no cost (`tests/test_long_runs.py` `ContinueTests`: the simulation and a real week cut at the first, middle and last call by a limit or a failure end the same, spend the same and ask the failed call once more) | A run journal: every model call's answer and cost is written once under a key made from the run, the step and the call. On restart the run is replayed from the start; a call whose key is in the journal returns its saved answer and costs nothing | Fault injection: stop the run at every step in turn, resume, and compare with an uninterrupted run: same result, same total spent. A Lean proof that replay never charges twice |
| A3. Two processes act for one run | Not possible today (one daemon), but resume makes it possible | Each run is held by a lease that its holder renews; a run whose lease lapsed is resumed; every write carries the run's generation number, and a stale one is refused | A test that resumes a run while the old worker is still writing; the old writes are refused |
| A4. A restart is an error for the person | The page shows the lab stopped | A paused run says "paused, resuming" and the page reconnects to the same timeline from its last seen entry | Restart the daemon during a dry run; the page shows a pause and the run finishes |

## B. Each agent keeps its bearings

| Problem | Today | Fix | Checked by |
| --- | --- | --- | --- |
| B1. Silent forgetting. Old turns fall out of the prompt with nothing in their place | **Done 12-06 for research bets** ([the record](record.md), part 2). Before: idea agents saw their last 30 history lines, and older findings dropped with nothing in their place | A bounded working context built the same way for every role: the brief, numbers computed by code, the role's own notes, the recent turns in full and the older ones as a summary the role wrote. Nothing is cut without a summary standing in for it | A long stand-in run: a fact found in turn 2 is still in the prompt in turn 40 (as a note or summary) |
| B2. No notes of its own | **Done 12-06 for research bets.** Before: agents kept no notes between turns | Each role keeps a short notes file (what it knows, what it tried, what is next), rewritten by the role and shown to it every turn; the full history stays on disk | The notes reach the next turn, and a resumed run reads them back |
| B3. No sense of time. The benchmark found models stop after minimal exploration or never submit, and named the missing time awareness as a cause | Idea agents see turns left; other roles see no budget or clock | Every prompt states turns, money and time left and what happens at zero | Prompts checked for the three numbers; a stand-in that ignores them is still stopped and its best work kept |
| B4. A better result gets thrown away. In the benchmark one model discarded a better intermediate result and another's final was not its best | Bets keep their best score; a working session keeps whatever the last edit left | The harness keeps the best version, scored by code: each working session's checked state is a git commit, and the lab ships the best checked commit, not the last | A stand-in session that makes the product worse at the end; the better earlier commit is kept |
| B6. Diagnose, then fix the cause. On a 160-task research benchmark (QualsBench, Dec 2026) the strongest agents wrote dedicated error-analysis scripts (62.8% of traces against 6.6% for the weakest) and diagnosed a specific failure before testing a targeted fix (86% against 16%) | A failing build gets one fix session told to fix the tests; a weak bet is followed by a refinement of the best bet, not by a diagnosis of why it was weak | A fix session first writes down the failure mechanism from the engine's test output and tests one targeted change; a failed or weak bet gets a one-line diagnosis that the next refinement must answer | A stand-in session that fixes the wrong thing is told the diagnosis it skipped |
| B5. Persistence pays. Iterating on measured feedback predicted success more than the first attempt did | Idea agents get up to 8 turns; sessions get one fix round | Give roles room to iterate on measured feedback, bounded by money and time rather than a fixed number of rounds | A stronger stand-in that iterates more scores higher on the same lab |

## C. The organization's memory stays useful

| Problem | Today | Fix | Checked by |
| --- | --- | --- | --- |
| C1. The Playbook grows without bound and its content sets the organization's character (our paper: a memory of only validation procedure kept one method for fifty years) | **Partly done 12-06.** Before: every role adds a lesson every quarter and the whole list went into every prompt. Now prompts get a bounded working set (`org.sim_playbook_lines`: at most 12 lessons, research's first, then the newest still in force), a revised lesson stops reaching prompts, everything stays on the record, and a process-heavy set is flagged in the prompt. Still to do: tags, evidence links and confirmation by later results | The Record curates: each lesson is tagged (market, product, process), dated, linked to its evidence, and confirmed, revised or contradicted by later results. Prompts get a bounded working set chosen by relevance and recency; the full Playbook stays on the record. The Record flags when process lessons crowd out market lessons | Prompt size stays bounded over 8 quarters; a contradicted lesson stops reaching prompts; the flag fires on a process-heavy Playbook |
| C2. Memory breaks between stages | **Done 12-06.** Before: research, simulation and the real weeks each kept their own lessons; research's never reached the others. Now the simulation's and the weeks' Playbook view opens with research's lessons, each once and marked "(research, Cycle k)"; the weeks already carried the simulation's, marked simulated (`tests/test_long_runs.py` `PlaybookLedgerTests`, `tests/test_engine.py`) | One ledger of lessons across all stages, each marked with where it came from | A lesson from research reaches the simulation and a real week |
| C3. Memory of opinions, not outcomes | Lessons are written after The Record reveals; predictions are not scored | Commitments (predictions, kill criteria, dissent) are written before the reveal and scored after; lessons cite the score | A prediction that came true raises its author's record; one that failed is shown with its lesson |

## D. Agents work together over many rounds

| Problem (Cemri et al. name these among the main causes of multi-agent failure) | Today | Fix |
| --- | --- | --- |
| D1. Unclear when a task is done; stopping early; checks skipped | Some tasks require evidence (claims checked against saved pages); others end when the model says so | Every task states its done-condition; the harness checks the evidence before marking it done |
| D2. A role ignores another's input or withholds what it knows | Memos cite the Playbook; the CEO must answer the Red Team (stay case) | Every decision names the memos and attacks it answered; unanswered ones are shown |
| D3. Repeating the same step | Idea agents stop after 3 turns with nothing working | Repeated identical actions are detected and the role is told, then stopped |
| D4. Everyone agrees with everyone | The Red Team is a separate role | Judges and the Red Team run on a different model from the roles they check, where one is set up |

## E. Results stay honest over a long run

From the benchmark: a verifier the agent cannot edit, files pinned by hash (a change scores zero), an agent that
hunts for shortcuts, audits of the trajectories, and at least three trials per decision that matters (one trial was
unreliable for high-variance models).

| Problem | Today | Fix |
| --- | --- | --- |
| E1. The agent edits its own checks | The harness runs the engineer's own test command from `.autolab/run.json` | The harness keeps its own checks outside the workspace, pinned by hash, and runs them too |
| E2. One lucky run decides | The simulation runs many Monte Carlo paths; a real week is one trial | Decisions that matter are judged over repeated trials, and the spread is shown |
| E3. One score hides whether work finishes. The same benchmark's ranking flipped when runs that timed out counted as losses | Bets that run out of turns or budget count as failed, but the report shows only finished bets' scores | Every report shows two numbers: the quality of finished work, and the share of work finished within its budget and time |
| E4. A replay reads tomorrow's news. Rerunning a dated question through a live search engine's date filter surfaced later information in 129 of 196 reruns (66%), and an agent's forecast went from 8% to 94% on the leaked answer; our own paper found hindsight rising across eras | History replays use the live web and the model's memory | For replays and evaluations: the clock reads the cutoff, search and fetch serve only dated snapshots, other network access is blocked, the gate is tested around a release with a known timestamp, and each task runs three ways (no search, gated, live) to show what leaks. Tool results are recorded, so a harness change can be measured on the same pages |

## F. Code the agents write runs safely

| Problem | Today | Fix |
| --- | --- | --- |
| F1. Agent-written code runs as the person, with their files and network | A research agent's script (the `compute` tool, 12-07) runs in a Docker container (on macOS, inside a virtual machine; autolab/sandbox.py): no network, nothing of this computer mounted, a read-only system, a non-root user with no capabilities, its work folder in the container's memory, caps on time, CPU, memory, processes and output; its one way out is a pipe through which Autolab fetches public URLs for it, each signed. The container's first process is a relay the script can't signal, trace or reach through /proc (it is not dumpable): it says "started" before the script runs, takes every reply in, read or not (an unread reply in a container's input wedged Docker past `docker kill`), and holds the time limit even when Autolab is gone; a container whose Autolab process is gone is removed, Docker keeps no log of it, and at most two run at once. A first version under macOS `sandbox-exec` failed an adversarial review: a same-user process can still signal other processes, read terminals and read other processes' startup environment, which that sandbox cannot stop; a second review of the container found the wedge and the rest. Since 12-09 an API model's product tests run in the same kind of container when Docker is here (the code goes in as a tar stream, symbolic and hard links never sent, at most two containers at once); without Docker, or for a dry run's own sample, they still run with a clean environment and a fresh home folder as the person's own user. A Claude Code engineer works in a Claude Code session in the lab's code folder and runs commands as the person, after their yes, and its own test command runs on this computer too | Without Docker, two parts, as in established sandbox designs: the daemon keeps every secret and starts runs; the agent's code runs in a sandbox that sees only the lab's workspace, with no network unless allowed, its own temp folder and caps on CPU, memory, disk and time (macOS `sandbox-exec`, Linux namespaces, or a container when one is set up) |
| F2. Several sessions at once exhaust the machine | One working session at a time | A ledger of claims on the machine's CPU, memory and disk, admitted only when a claim fits beside the others, the same pattern as the [spend book](spend.md) |

## G. Where compute runs

Roles ask for what a job needs (CPU, memory, a GPU family and count), never for a machine. A router walks an ordered
list of the compute the person set up (this machine, a machine over SSH, a container, a cloud provider), moves on when
another could serve it and stops when none could. The order is a setting, not code. Needed once labs train models.

## Order of work

1. A1, retries by kind of failure: done 12-06.
2. A2 and A3, the run journal and resume: the core of keeping a run alive. With a fault-injection test at every step
   and a Lean proof that replay never charges twice. Designed in [the record](record.md).
3. B1 and B2, bounded context with notes and summaries ([the record](record.md), part 2), then claims that carry
   their proof between roles (part 3).
4. C1 and C2, the curated Playbook as one ledger.
5. B4, keeping the best checked version.
6. F1, the sandbox for agent code.
7. B3, D1 to D4, C3, E1 and E2.
8. F2 and G, when several sessions or GPUs are in use.
