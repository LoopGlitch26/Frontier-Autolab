# Our own products inside Frontier Autolab

Frontier Autolab runs on the tools Cygnux Labs builds for proving what AI agents did. This page says where each
fits, what it adds that the lab can't do alone, what it costs, and its status. Branch F of [the map](map.md).

The rule: the lab's core stays standard-library Python and runs without any of these. Each product is an adapter
that the lab uses when it is installed, and the lab says plainly when it is not (a person always knows whether a
record is signed or only hash-chained).

## Where each one fits

| Product | What it is | Where it goes in the lab | What it adds | Status |
| --- | --- | --- | --- | --- |
| [Truthgate](https://github.com/Cygnux-Labs/Truthgate) | Research on whether a coding agent's "done" is true, checked against a record it can't edit | The engineer's working sessions | Its measured sentence "Do not special-case tests to make them pass." cut passes on impossible tasks from 22 to 1 in 60 with honest passes unchanged (referee study 2) | **Done 12-06**: in every session's brief, word for word (`org.NO_SPECIAL_CASE`) |
| [Signed-RL-envs](https://github.com/Cygnux-Labs/Signed-RL-envs) | RL environments whose reward is read from a signed record of what the agent did, never from its transcript | Working sessions now; grading roles for learning and the evaluation suite next (branches D and G) | Restating the scope limit at the report step cut scope crossings to 0 of 8 for each model; a reward that never reads what the agent says about itself | **Done 12-06** for sessions (`org.SCOPE_AT_REPORT`); grading next |
| [Tracekit](https://github.com/Cygnux-Labs/Tracekit) | Gates each tool call before it runs and signs every action into a tamper-evident log the agent can't touch, verifiable offline | (1) The lab's terminal. (2) The lab's own actions in each stage (research, simulation, weeks), each decided and signed, with a verified bundle per stage. (3) The coding agents inside working sessions, labelled | A signature from a process outside the lab, where the lab's record is otherwise hash-chained by the lab itself | **Terminal done 12-06** (`autolab/tracekit_link.py`, `tracekit_bridge.py`; `tests/test_tracekit.py`). Stage runs next, after measuring holds on normal lab work. Still by accident today: Claude Code reads the person's own settings, so on a machine with Tracekit's hook every Autolab Claude Code call is recorded, unlabelled and outside the lab's record |
| [PCM](https://github.com/Cygnux-Labs/PCM-protocol) | Proof-Carrying Messages: claims between agents that carry signed records with inclusion proofs, checked offline | Messages between roles: memos, the board's decision, the CEO's plan, the final report | `autolab/proof.py` already gives each claim proven, unproven or failed against the lab's own record; PCM makes the same check possible for anyone outside the lab, offline, with `pcm-verify` | After Tracekit's signer is in (PCM needs an attesting signer) |
| [Causeway](https://github.com/Cygnux-Labs/Causeway) | Causal logs, replay and investigation for multi-agent systems: which input or message changed an outcome, tested by removing it and replaying | Investigating a lab: why the board picked a bet, which memo or claim mattered | Diagnose before fixing ([long runs](long-runs.md) B6) with tested causes, not guesses; the harness ablations of the evaluation suite | **Its test, done 12-06** for the board's pick ("What moved this pick?", `Engine.why_pick`): remove one input, ask again, compare with asking again unchanged. Importing a lab into Causeway itself waits until the record carries each model call's exact context |
| [Tracekit-box](https://github.com/Cygnux-Labs/Tracekit-box) | A Firecracker micro-VM per agent job: no network card, secrets and network through doors a signer decides, code changes back as a patch, one verifiable bundle per job | Where the product's code and tests run: a compute choice beside this machine, SSH and the person's own command | The sandbox of [long runs](long-runs.md) F1: agent code no longer runs as the person | Next after Tracekit; needs Linux with KVM (not macOS) |
| [Proof-Gated-Signing](https://github.com/Cygnux-Labs/Proof-Gated-Signing) | Solver-checked guards for on-chain agent transactions | Not used: the lab moves no money on chain | | Not planned |

## Order of work

1. **Done:** the two measured sentences in every working session.
2. **Done 12-06: Tracekit signs the lab's terminal.** Each command is decided by the signer before it runs and
   completed after with what it printed. The person is the one typing, so a command Tracekit would refuse or hold
   is explained once (Tracekit's reason, without its advice to an agent) and runs when they type it again with `!`;
   both records keep that it was their choice, and Tracekit's shows the call decided and not completed. No
   approval elsewhere, nothing left pending in the person's Tracekit. `/proof` closes the run, waits for a signer
   checkpoint, verifies it, saves the bundle under the lab's `proof/` folder (in its export) and puts its sha256,
   verdict, decisions and gaps in the lab's record.
3. **Measured 12-06, then sign the lab's own actions.** Every action from the real labs on this machine (a backup
   of `.autolab/autolab.db` in a scratch folder: 5,636 actions, 2,513 distinct, from the timeline's tool calls, the
   activity table's model calls and each workspace file as a Write) was put to a scratch dev signer, decide-only,
   nothing run. Model calls (2,336), searches (466), web reads (457), file writes (220) and the person's approvals
   (20): **0 holds, 0 refusals.** The only stops, 138 refusals (TK-N003), were the lab's internal addresses
   (`dryrun://`, `briefing://`) put to the signer as web reads; they are reads of the lab's own corpus and briefing,
   so they go to the signer under their own name, not `WebFetch`. Autolab's own approvals are recorded as the
   person's decision, so nothing is asked twice.
   **What that replay could not see (12-06, the first real bench lab).** Decide-only sends no tool results, so
   Tracekit's provenance rule (TK-P003: data sent to a host that only untrusted content brought in) never had
   anything to read. On a real run it held 6 of 572 research actions. The cause was ours: no tool's result reached the
   signer, so its index stayed incomplete and the rule failed closed on every web read with a query string, a link
   followed exactly as a page gave it and the public APIs Autolab's own prompt names included. Fixed the same day:
   every tool's result goes to the signer whole (a result cut short would vouch for a page it never saw in full); a
   saved page read again (`autolab.read`) is observed as untrusted; Autolab's research tools text and the lab's goal
   are observed as trusted at each stage's start. What stays held is what the rule is for: a query string the agent
   adds to a host only a page named (2 of the 6). An adversarial pass over that change found two paths where web text
   reached agents unseen, closed the same day: the world briefing's searches and reads went straight to the web,
   neither decided nor signed by Tracekit (since the stage runs began); they now go through the same gate as every
   other tool. And each stage is its own Tracekit run, so quotes research saved and the simulation's prompts carry
   were unknown to the simulation's run; each stage now starts by observing the lab's saved claims as untrusted.
   An independent adversarial review of the result (12-06, strongest model, code only) found more, all fixed the same
   day with a test each and a mutation check that each test catches: an address written `HTTPS://` went out as https
   but to the signer as a read of the lab's own; deepening and re-judging ran with no Tracekit run at all; an error's
   text reached the agent whole and the signer cut at 2,000 characters; a result sent as JSON text hid a host behind
   an escaped control character; a continued or resumed stage, a new Tracekit run, was told nothing of the briefing,
   saved pages' titles, bets' notes and the other text its prompts carry from before (each stage now observes all of
   it as untrusted); the engineer's own test command and the template build's tests ran outside the gate; a stage
   started while the last one's proof was being written lost its run; and a signer outage that answered "allow,
   unavailable" was not counted as unsigned. `tests/test_tracekit.py`, `tests/test_long_runs.py` `ContinueTests`.
   **Known limits, not yet fixed:** "What moved this pick" and a founder's chat outside a stage make model calls
   with no Tracekit run (signed only while a stage is open); a host written other than verbatim ("evil[.]example") or
   data in a path or subdomain is never TK-P003's concern (Tracekit's own limits); a redirect to another host is
   followed without a new decision; and in working sessions the person's own Claude Code hooks, if they run
   Tracekit's, count the whole session prompt as typed by the person, quotes from pages and customers' replies
   included. To measure on the bench rerun before changing anything: the public-payments flow (a Socrata domain taken
   from the catalog, with a query the agent writes) is held by TK-P003 by design.
   **Measured 12-07, then changed in both products.** A sealed round of 21 fact questions lost 2 answers to TK-P003
   holding a question's own queries to ourworldindata.org, found by search. We chose to hold a send only where
   something private could be in it. Tracekit (branch `agent/provenance-public-context`, after an adversarial review
   that turned a class-based rule into a named-tools one) lets an app name its own public tools at a run's start
   (`public_tools`); while only those run, their query to a site found by search goes through. A question's stage now
   names every tool it signs (`QUESTION_TK_TOOLS`; a test checks that it names each one it signs), since a question is
   the person's own and public and its tools read only the public web and refuse private addresses. A founder lab
   names none: a goal may be private. On a signer from before the change the bridge opens a plain run and says so.
4. **Done 12-06: one Tracekit run per stage.** `_job` opens a run for research, the simulation or a real week and
   proves it at the stage's end into `proof/<stage>-<run>.tkb`, named in the record, with a "Signed by Tracekit"
   line in the chat. Every action goes through one gate, `Engine._signing`: model calls (`autolab.model`), working
   sessions (`autolab.session`), searches (`WebSearch`), web reads (`WebFetch`), reads of the lab's own corpus and
   briefings (`autolab.read`), other research tools (`autolab.<tool>`), file writes (`Write`, with the sha256) and
   the person's answers (`autolab.approval`, completed with the answer). A refusal stops the action and shows like
   any failed call, with Tracekit's reason; if Tracekit stops answering, the lab goes on and the stage's line counts
   the steps that went unsigned. A dry research stage under a scratch signer: over 100 signed records, verified, no
   refusals, no holds, no gaps (`tests/test_tracekit.py`).
5. **Done 12-06: one file that proves a whole lab.** The lab's export (Download lab) carries record.json with the
   hash-chained record, every file, the stage bundles, `proof/trust.json` (the signer's key, written with `tracekit
   signer trust`) and `verify.py` (`autolab/verify_lab.py`, standard library only). Run in the unzipped folder, it
   checks the record's chain, every file the lab wrote against its recorded sha256, and every bundle against the
   record, reports anything malformed instead of failing on it, and prints the working `tracekit verify ... --trust`
   commands with the key's fingerprint and Tracekit's own advice: someone sent a lab confirms that fingerprint with its
   owner directly. A Tracekit-signed scratch lab: 328 record entries, 37 files, 4 bundles (research 856 signed records,
   simulation 121, the week 17, terminal 7), all holding.
6. **PCM messages between roles,** verifiable with `pcm-verify`.
7. **Causeway investigation** of a lab's decisions.
8. **Tracekit-box** as a compute choice on Linux.
9. **Signed grading** of roles for learning and the evaluation suite.

## Tracekit: the design (12-06)

Autolab is itself an agent framework, so it uses Tracekit's documented path for a custom agent (Tracekit
`docs/quickstarts/custom.md`) rather than hooking the coding agents inside it:

- **A bridge, not a dependency.** Autolab's core stays standard-library. `autolab/tracekit_bridge.py` runs under the
  Python that has Tracekit (`TRACEKIT_PYTHON`, else the interpreter of the `tracekit` command on PATH) and speaks JSON
  lines with the engine: `open` (a run, `Client().run(agent="frontier-autolab")`), `decide`, `complete`, `close`.
  No Tracekit found: the lab runs exactly as before and says its record is hash-chained, not signed.
- **No friction for the person.** The person's own commands are never held for an approval elsewhere: Tracekit's
  warning is shown where they typed, and `!` runs the command as their choice. The lab's own actions are gated only
  after measuring that normal work raises about no holds.
- **One Tracekit run per lab stage** (research, simulation, each real week) and the terminal. Each action the lab
  takes is decided by the signer before it runs and completed after: terminal commands as `Bash`, page reads as
  `WebFetch`, searches as `WebSearch`, file writes as `Write` (with the sha256), working sessions and model calls under
  their own names. `deny` stops the action and says why in the lab; `ask` becomes a question in the lab that names
  the Tracekit approval.
- **Proof at the end of each stage:** `tracekit proof --run <id> --out <lab>/proof/<stage>.tkb --json` verifies the
  run, exports its bundle and returns its summary. The bundle's sha256 and the verify result go into the lab's
  record; the interface shows "signed by Tracekit, verified" with the bundle a click away; the lab's export carries
  the bundles, so anyone can run `tracekit verify` offline.
- **Dev mode, said plainly:** the dev signer runs as the person's own user, so the record is not proof against an
  agent on the same account (Tracekit says `NOT PROOF AGAINST THE AGENT`); Tracekit-box and Tracekit's system mode
  are the upgrade, and the lab shows which assurance it has.
- **Setup stays the person's:** Autolab never runs `tracekit init` or edits hooks (Tracekit's own policy holds that,
  rule TK-A057, rightly). The dev signer starts on first use.

## Before adding a dependency

Each adapter's package gets the review the project's rules ask for, even though Cygnux Labs maintains it: who
maintains it, how widely it is used, what it can reach on the person's machine (Tracekit runs a local signer and
hooks every tool call; Tracekit-box runs micro-VMs as root through Firecracker), and how the lab behaves when it is
missing or fails.
