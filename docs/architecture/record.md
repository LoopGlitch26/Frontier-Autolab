# The record: resume, memory and proof from one log

Part of the [architecture](README.md). Three needs share one mechanism:

1. **Resume.** After a crash or restart, a lab carries on where it stopped and pays nothing twice.
2. **Notes.** Roles keep their bearings over hundreds of turns instead of silently forgetting.
3. **Proof.** When one role tells another (or the person) that something happened, the claim carries its evidence, so
   no role passes on a false claim as fact.

All three rest on **the record**: one append-only log per lab, written only by the engine. Roles never write it.

## The record

Each entry has a sequence number, the run it belongs to, a key, a kind, its data and its cost, and a hash over the
previous entry's hash and its own content, so a changed or missing entry shows. Kinds:

| Kind | Written when | Holds |
| --- | --- | --- |
| `answer` | a model call returns | the reply and what it cost |
| `session` | a working session ends | its report, what it cost, the hash of each file it left |
| `approval` | the person answers | the question and the answer |
| `tool` | the engine runs a tool for a role | what ran and what came back: a search's results, a page's hash, a number computed from data, a test run's command and outcome |
| `step` | a stage finishes a step | the step's name |

The engine is the only writer, as an attesting party is in the proof-carrying message protocol (PCM, arXiv
2610.39109): it runs every search, fetch, computation, test and approval itself, so its entries say what happened, not
what a role says happened.

## 1. Resume without paying twice

The established way to make long work survive failures is deterministic replay: record the result of every step that
touches the outside world, and after a failure run the same code again, feeding it the recorded results.

- A stage (a research cycle, deepening, the simulation, a real week) runs as a **run**. The lab keeps which stage is
  running, with its arguments and run id.
- Every model reply, session report, approval answer and tool result is recorded under a key made from the run, who
  asked, what was asked (the exact prompt) and how many times the same request came before in the run.
- After a crash or restart, the daemon starts the same stage again with the same run id. A request whose key is in
  the record gets the recorded result: no model call, no cost, no second question to the person. The first request
  not in the record is where new work starts.
- Rows a run writes (bets, claims, sources, timeline entries) are keyed the same way, so the replay finds the row it
  wrote before instead of adding a copy. This extends the idempotency journal labs already use (`DB.journal`).
- Spending is never replayed or rolled back: it was charged when it happened.
- The person sees one line: "Resumed after a restart: 41 steps came from the record at no cost."
- Checked by fault injection: stop the run after each record entry in turn, resume, and compare with a run that was
  never stopped: same result, same spending, no duplicate rows. A Lean proof that a key is charged at most once.

## 2. Notes: memory that doesn't drop

What works elsewhere: coding agents keep memory files loaded at every start, a task list they update, and compaction
that replaces old turns with a summary while recent turns stay whole. Research systems have the lead save its plan
before its context fills, have workers write findings to files and hand over references instead of copies, and let a
fresh agent continue from a handoff note.

- Each role keeps notes in the lab's workspace: its plan (each item with what "done" means), what it knows (each fact
  with the record entry it rests on), what it tried and what happened, and what comes next.
- Any reply may update the notes. The engine records them and puts them at the top of the role's next prompt.
- A prompt holds the brief, numbers computed by code, the notes, the recent turns in full, and, once the history
  passes a set size, a summary of the older turns that the role writes itself. Nothing is cut without a summary in
  its place.
- Large results stay in the record and are referred to by id; a role reads one again when it needs it.
- A resumed run reads the notes back from the record.

## 3. Claims that carry their proof

From PCM: a claim is **proven** only by a record that a party other than the claiming agent wrote. Here that party is
the engine.

- When a role states a fact to another role or to the person (a memo, a decision, a report, a handoff, its notes,
  the write-up, an answer to the founder's question in its chat), each claim names its evidence: a record entry.
  Chat answers are checked before the founder reads them, and the page shows each claim's result under the answer
  (done 12-06).
- Before the message is delivered, the engine checks each claim against the record:
  - **proven**: an engine entry says exactly what the claim says;
  - **unproven**: no evidence, or the evidence shows less (only the role's word, an attempt rather than a result);
  - **failed**: malformed, or contradicted by the record.
- Claim types to start: `quote` (in a saved page), `number` (computed by code from data), `tests_passed` (the engine
  ran that exact command and it passed), `file` (a workspace file with that hash), `approved` (the person's answer),
  `reply` (a reply the person pasted in), `sent` (the person marked an email sent), `revealed` (The Record's reveal of
  an outcome).
- The receiver sees each claim's status. A failed claim goes back to its author to fix and never reaches anyone as
  fact. An unproven one is shown as "said, not shown". A role's own account of its work never proves anything.
- Checked by a set of false claims modelled on the paper's benchmark: forged quotes, "tests passed" when they failed
  or never ran, "the founder approved" with no approval, numbers no code computed, a claim about another run. Each
  must come out failed or unproven, and honest claims proven.

The research evidence layer already does part of this for bets: a quote must be in its saved page, numbers come from
code, a judge never reads a quote that no longer holds. This extends it to every message between roles.

Files carry their provenance the same way. Every file the lab writes goes into the record with its sha256
(`Engine._record_file`, outside any run, so never replayed). The chat line about a document names that file
(`body.file`, or `body.files` for code). `Engine.files` lists each file with the line that last named it (which agent,
when), the sha256 on disk now, and `matches`: true when that is exactly what the lab last wrote, false when it changed
since, none when the lab never wrote it. The interface shows this in the file's right-click menu, and the terminal's
`/verify <path>` says it in a line (`tests/test_proof.py` `ChatFileTests`, `tests/test_terminal.py`).

The terminal is the person's own hand in the lab, and it is recorded like everything else: each command, its exit
code and what it printed go into the record (kind `terminal`), so a file that changed after the lab wrote it can be
traced to the command that changed it. Lines that start with `/` are lab commands answered from the record
(`/status`, `/record`, `/verify`, `/claims`, `/files`, `/ask`, `/stop`).

## Order of work

1. **Done 12-06** for the simulation and real weeks: the record (`DB.append`, `check_record`), replay of model
   replies, the person's answers (never a question about money) and working sessions; timeline lines written once
   per run; resume at startup (`Engine._resume`); charge and record in one transaction (`_settle`'s `then`). Checked
   by crashing both stages at every point, up to three times in a run (`tests/test_long_runs.py`), and by the Lean
   proof `resumes_pay_once`.
2. **Done 12-06**: research resumes too, but from what it saved rather than by replay, because its bets run side by
   side and each sees what the others verified so far, so a replay would not ask the same things. Every step is safe
   to run again: finished cycles are kept; a saved briefing is reused; the baseline and each department's proposal
   are found again, not made again; bets keep their labels; finished bets are counted, a bet cut off before its score
   is scored, and bets that were running start again with the evidence they verified; refinements made before the
   restart are queued again; a cycle's lessons enter the Playbook once; the same claim for the same bet is made once.
   Model calls still come back from the record when they ask the same thing. Checked by crashing a two-cycle research
   lab with a build at nine points and twice in one run: each ends with the same bets, scores, picks, lessons and
   evidence as an uninterrupted run.
3. **Done 12-06 for research bets**, where the forgetting was: each bet's agent rewrites its notes in every reply
   (plan, what it knows with the claim behind each fact, what it tried, what is next; at most 1,500 characters),
   sees them at the top of every turn, and its log says how many older steps are no longer listed instead of cutting
   them silently (`Engine._log_window`). Notes are kept with the bet (`tasks.notes`), shown in the lab's files
   (`research/notes/<label>.md`), and a bet started again after a restart goes on from them. Checked in
   `tests/test_long_runs.py` (`NotesTests`, 8 deliberate breaks caught) and on a scratch app, where a dry lab left
   notes for every bet. The other roles answer once per quarter or week from the Playbook, so their memory is the
   curated Playbook (long runs, C1), next.
4. Claims that carry their proof. **First part done 12-06**: the checker (`autolab/proof.py`) for the eight claim
   types, each proven only by a record the engine or the founder wrote, checked against a set of 45 honest and false
   claims (`tests/test_proof.py`: misquotes, numbers no code computed, better scores than code gave, tests that failed
   or never ran, a reply or approval that never came, another lab's evidence, a file link out of the folder; 16
   deliberate breaks of the checker caught). First use, where a false claim would mislead the founder about real
   people: what The Record says a customer taught us is kept only when that customer's reply is on record
   (`Engine._keep_learned`); anything else stays in the week's entry as not kept, with the reason, and on the
   timeline. **Second part done 12-06**: the departments' memos in the simulation and in real weeks carry up to six
   claims (`Engine._meet`, `_checked_claims`); the Red Team and the CEO see each with its result and are told to
   weigh proven claims, take unproven ones as opinion and failed ones as wrong; a failed claim goes on the timeline
   (`tests/test_proof.py`, `MeetingClaimTests`, 6 deliberate breaks caught). **Third part done 12-06**: what reaches
   the founder carries its claims too: the board's decision (in `reports/decision-cycle-N.md`), the CEO's plan in the
   simulation and in real weeks (with a line on the week's timeline: so many proven, unproven, failed), and the final
   report (`## Claims (checked by code)`, beside the citation and arithmetic checks). A document with no claims says
   so: nothing in it is more than its author's word (4 deliberate breaks caught).
