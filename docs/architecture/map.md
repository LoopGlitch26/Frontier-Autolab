# The map: what Frontier Autolab is, and where each piece stands

Read this first, and again whenever work starts to drift. Every change should move one branch of the map below. A
change that moves none of them waits.

## The mission in one line

Each step in this line kept everything before it and added a bigger unit of work: chat answers a question, a coding
agent finishes a task, an autoresearch loop runs experiments overnight. **Frontier Autolab is the next step: agents
run a whole organization toward a goal over weeks and months, in the real world, and everything they claim comes
with proof.** It is not a startup-idea generator and not a SaaS builder (both dropped 12-05).

## How the architecture grew, and what each step had to solve

Each step kept the one before and added a bigger unit of work, a longer loop, and new engineering problems. The
right-hand column is what Frontier Autolab takes from it.

| Step | Unit of work | The loop | What it added | Engineering it had to solve | What Autolab builds on |
| --- | --- | --- | --- | --- | --- |
| **Chat** (a model) | One answer | The person reads every reply and asks again | Language, reasoning, knowledge | Nothing persists, nothing is done, nothing is checked | The model as the thinker inside each role, never the source of a fact |
| **Coding agent** (a harness) | One task in a codebase | Model, tool call, result, model, until done | Tools (read, edit, shell, search), permissions, project memory files, a todo list, context compaction, subagents with their own context, hooks, skills, connectors, checkpoints | Acting safely (permission prompts, sandboxes); staying on track (todo lists); the context limit (compaction, subagents, notes outside the context); memory across sessions (project files); work across many context windows (a setup agent, a progress file, a feature list in JSON the model can't rewrite, git as the checkpoint ¹); self-grading, which rates its own mediocre work highly (a separate, skeptical evaluator ²) | Tools per role; the person's approval for anything outward; notes per role; a separate judge; work checkpointed in the record |
| **Autoresearch** (a research loop) | One experiment or research question | Propose, run, measure against a fixed metric, keep or revert, repeat overnight ³ | A metric as the ratchet; parallel subagents with clear briefs and a lead that combines them ⁴; a world model shared by hundreds of agent runs, each claim traced to code or a citation ⁵; ideas each worked by their own agent; a store of claims tied to evidence that agents recall by priority; numbers captured from code that ran, so an agent can't type them | Exploration at scale (parallel agents); memory shared across agents (the world model, the claim store); evidence that can't be faked (verified quotes, captured values); cost (multi-agent runs used about 15 times the tokens of chat ⁴); coordination failures: unclear specs, agents misaligned with each other, missing verification ⁶ | Bets as ideas with their own agents; the evidence layer (quotes checked against saved pages, numbers computed by code); claims that carry their proof; the spend book |
| **Autolab** (an organization) | An organization pursuing a goal over weeks and months | Research, decide, build, simulate, then operate week by week in the real world, learn from what reality says, change the organization itself | Roles in departments with governance (CEO, Red Team, board, outside judges); a contract fixed in code; a tamper-evident record; claims checked between roles; a simulation of the pick; real weeks with the person's yes on every outward step; a Playbook of lessons | The problems in the next section | This is what we build |

¹ Anthropic, "Effective harnesses for long-running agents" (Nov 2025). ² Anthropic, "Harness design for
long-running application development" (Mar 2026). ³ Karpathy, autoresearch (2026): one file the agent edits, fixed
five-minute runs, one metric, a results log, and `program.md`, the instructions the person writes. ⁴ Anthropic, "How
we built our multi-agent research system" (Jun 2025). ⁵ Kosmos, arXiv 2511.02824. ⁶ "Why do multi-agent LLM systems
fail?" (MAST), arXiv 2503.13657.

## The engineering problems an autolab adds

Each one is new at this scale, or much harder than before. Each names where it is handled and its status.

| # | Problem | Why it is new | Our answer | Status |
| --- | --- | --- | --- | --- |
| 1 | **No single metric.** Reality is the metric, and it is slow and noisy | Autoresearch ratchets on a number that comes back in minutes; a customer's answer takes weeks | The simulation of the pick; history replays where only dated evidence is visible; predictions and kill criteria scored when the outcome is revealed; calibration | Simulation done; replays and scoring at reveal next ([long runs](long-runs.md) C3, E4) |
| 2 | **Weeks and months, not hours** | Crashes, restarts, rate limits and context limits all happen many times in one run | The record, resume without paying twice, retries by kind of failure, notes per role | Done for research, simulation and weeks ([the record](record.md)); leases and deepening next |
| 3 | **Memory that grows without bound and shapes character** | One organization's lessons steer every later decision | One ledger of lessons across stages, curated, with outcomes rather than opinions | Next ([long runs](long-runs.md) C1 to C3) |
| 4 | **Actions in the real world that can't be undone** | Outreach, money, hiring and code reach other people | The person's yes on every outward step; honest outreach; working sessions never send, deploy or spend | Done; proof of each action to come from our own record product (branch F) |
| 5 | **Many roles that must not fool each other** | Unclear handoffs, ignored input and false claims compound across a team | Claims checked against records the speaker couldn't write; the CEO must answer the Red Team; judges on a different model; repeated steps detected | Claims done ([the record](record.md) part 3); the rest next ([long runs](long-runs.md) D1 to D4) |
| 6 | **Money** | Parallel agents spend at once | The spend book: holds before calls, settles after, proved in Lean | Done ([spend](spend.md)) |
| 7 | **An organization that improves itself without rigging its checks** | A system that learns can learn to pass its own tests | Checks kept outside the workspace; a separate evaluator; ablations that turn each part off | Partly done ([long runs](long-runs.md) E1); ablations in the evaluation suite |
| 8 | **People who must trust it from outside** | Investors, customers and the person need to know what the agents did | A record anyone can check: hashes, provenance of every file, a full export | Record and provenance done; signed record from branch F |
| 9 | **The person at the right moments, not every turn** | Approving every turn kills a long run; approving nothing is unsafe | Independence levels, approvals only for outward steps and money, notices where the person already is | Done; terminal and notices in the interface next (branch E) |
| 10 | **Agent code on the person's machine** | Sessions write and run code for hours | A sandbox that sees only the workspace, capped resources, no secrets | A research agent's scripts (12-07) and an API model's product tests (12-09) run in a container when Docker is here; a Claude Code engineer's session runs on this computer, after a yes ([long runs](long-runs.md) F1, F2) |

## The map of what we are building

Status: **done**, **now**, **next**. Each branch says where its detail lives.

```
Frontier Autolab
├── A. The organization (the harness)
│   ├── done: 16 roles + 2 outside judges, departments, research cycles, bets, Red Team, board, contract in code;
│   │        bets tested against MMM-Bench's rules; a security review of the built product, fixed or counted
│   ├── done: the simulation of the pick (24 months, Monte Carlo); real weeks with outward steps waiting for a yes
│   ├── done: cruxes: the board's pick and each stay-or-pivot (simulated quarter, real week) first write the
│   │        questions that would change the call, from the side of each party outside the company, answered from
│   │        evidence or unknown; graded against a checklist no prompt contains (paper/notes/cruxes_grade.py)
│   ├── done: a ledger of each chain's cruxes (quarters, weeks, cycles): open ones carried by id and marked
│   │        answered, sharpened, overturned or still open with what showed it; dated, shown in the app
│   ├── done: what a pick or an answer rests on: the claims its strongest arguments cite and their publishers;
│   │        a case on one publisher named to the Red Team and the board; an answer two publishers agree on
│   └── next: bring your own agent into any role; Autolab as an MCP server for other agents
├── B. Proof
│   ├── done: tamper-evident record; claims proven/unproven/failed; quotes checked against saved pages;
│   │        numbers computed by code; every file write in the record, so a changed file shows; Lean proofs of
│   │        money and simulation rules
│   ├── done: a claim checker for anyone's claims (autolab/claimcheck.py; /check, python -m autolab
│   │        check-claim): the cited source read and fingerprinted, the quote found, the number looked for as
│   │        sources print it, or computed again from the claim's method; code's verdict, no model's
│   ├── done: an answer's number checked by code (12-07, from a sealed fact-set round's misses): a percentage
│   │        is never a ratio (combine has percent_change and percent_of), and a number that is a search's
│   │        stated total is questioned once, so the agent counts the records the question defines; from
│   │        round 3, a number in the answer's words with no claim behind it is sent back once for its claim
│   ├── done: numbers from a script the agent writes (compute, 12-07): run in a container (a VM on macOS)
│   │        whose one way out is Autolab fetching public URLs for it, each signed; the script and every reply
│   │        saved with their sha256, the script run again on them, offline, before an answer or a judge relies
│   │        on it, and a number that stays the same with the downloads emptied refused
│   └── next: commitments scored at reveal; tripwires; a signed record (branch F)
├── C. Long runs                                         → long-runs.md
│   ├── done: retries by failure kind; resume without paying twice; notes per role; spend book; a plan's
│   │        usage limit pauses a stage, which carries on by itself at the reset; /continue carries on any stage
│   │        that ended early, paying nothing twice
│   └── next: leases; one curated lessons ledger; keep the best result; diagnose before fixing; a sandbox
│            without Docker (scripts and product tests have a container since 12-07 and 12-09)
├── D. Learning (RSI and the person's judgment)
│   ├── done: Playbook lessons per cycle; the person judges each run's pick (three questions)
│   └── next: lessons scored by outcomes; harness changes tested against the old harness
├── E. The instrument (the interface)
│   ├── done: overview (answer, proof, how it got here, bets, outlook); agents' chats; files as tabs beside the
│   │        chat, resizable; right-click inspector with provenance; a terminal in the lab's folder (shell and
│   │        /lab commands), every command kept in the record
│   ├── done: ask the record: the founder's questions to any role answered from the record, each claim in
│   │        the answer checked before they read it and shown proven, unproven or failed
│   ├── done: dry-run scores marked as the offline model's, not a real judgment, wherever a score shows;
│   │        Evidence → "Claims roles made": every claim from memos, decisions, plans and answers, by result;
│   │        Results → "How the agents behaved": shipped, researched, risks taken, asked you, counted from
│   │        the record (what Make Me a Million-Bench counted by reading traces)
│   ├── done: "What moved this pick?": the board's decision asked again with one input taken away each time
│   │        (the critique, each member's position, the pick's evidence, base rates, your notes), beside the
│   │        same inputs asked again, cost shown first; a report with the runner-up
│   └── next: search; an interactive terminal
├── F. Our own products inside it (we use what we build)            → own-products.md
│   ├── done: Truthgate's and Signed-RL-envs' measured sentences in every working session; Tracekit
│   │        decides and signs the terminal and every action of each stage (on the first real bench lab, 6 of
│   │        572 held, 4 of them our gap, fixed 12-06: the signer now sees each tool's result),
│   │        each stage proved into a bundle the record names; one file proves a whole lab offline
│   │        (the export's verify.py and the bundles' trust file)
│   └── next: PCM messages between roles; Causeway investigation;
│            Tracekit-box as a sandbox on Linux; signed grading of roles
├── G. Research of the century                           → ../../paper/autolab/README.md
│   ├── done: an MMM-style bench (`python -m autolab mmm-bench`): one lab per sector under Make Me a
│   │        Million-Bench's rules, research to product to 24 simulated months, a leaderboard like theirs;
│   │        MMM's measures applied to our 14 real runs (paper/notes/2026-12-06-mmm-methods.md)
│   ├── done: the spectrum (`python -m autolab spectrum`): an idea lab and a question in each of twelve
│   │        fields, every lab checked by code against each promise (record, claims, report, answer, spend,
│   │        ended, signed), a broken one shown as broken
│   └── next: evaluation suite: history replays without leakage, model scaling, ablations, repeated trials,
│            two scores (finished work, finished in budget), head-to-head on a fixed idea (execution apart
│            from ideation, as Make Me a Million-Bench compared models on the same idea), behaviour metrics
│            from the record; results into the paper
└── H. Ready for an outside founder                       → ../install.md
    ├── done: `pip install` gives an `autolab` command (setup.cfg, no dependencies); data in ~/.autolab or
    │        $AUTOLAB_HOME, never inside Python's packages; a test that every file the app loads ships
    └── next: first-run setup screen, API-key providers tested for real, Linux and Windows checks
```

## Staying on course

- **Every change names its branch.** If it fits none, ask whether the map is missing something or the change is not
  needed.
- **Weigh a change by one question:** does it make the lab more real, or its work more provable? Polish that does
  neither waits.
- **Dropped, don't re-raise:** landing pages and sign-up tests (12-05); an idea generator for buyers (12-03).
- **The model proposes and argues; it is never the source of a fact or the judge of success.** Reality decides,
  through tests the person approves, and code records what happened.
- **Keep this page true.** When a branch moves, change its line in the same commit.
