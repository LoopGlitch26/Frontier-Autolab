# The Frontier Autolab paper: brief for the writer

Everything needed to write the paper on Frontier Autolab (the app, release 0.2.0) is in this folder or linked from it.
Write only what the evidence here supports; where a result is still running or planned, say so, or leave it out.

## The paper in one paragraph

Frontier Autolab is an organization of AI agents that turns a goal into a researched, judged and built startup, or a
checked answer to one question, and proves what it claims: quotes are found word for word in saved copies of their
sources, numbers are computed by code, the record is hash-chained and verifiable offline, a spend cap holds, and every
action of each stage can be signed by an outside signer. The paper's argument: agent organizations become usable when
their claims are checked by code rather than trusted, and the checks are cheap enough to run on every claim. It reports
what the checks catch on real runs, what they cost, where agents still fail, and what a model's judgment of startups
is worth once memory of the outcomes is ruled out.

## Contributions (each must stay tied to its evidence in claims.md)

1. A system design: roles, research cycles, a board, a build, a simulation and real weeks, over a proof layer
   (saved sources, numbers by code, a hash-chained record, a spend book proved in Lean, outside signatures).
2. Promises checked by code across twelve fields, on a real model (the spectrum).
3. Accuracy and proof on sealed fact questions, and the failure modes they exposed and the fixes that followed.
4. A negative result with a remedy: a model's judgment of startups can't be validated on history it remembers; sealed
   forecasts can.
5. Measurements of agent-organization failure modes: noisy judging and the optimizer's curse, lopsided arguments,
   herding departments, runaway replies past a budget, and what each fix did.
6. Running agent-written code safely: three adversarial reviews of a container sandbox and what each found.

## Where the evidence is

| File | What it holds |
| --- | --- |
| [claims.md](claims.md) | Every claim the paper may make, its numbers, its evidence and its status |
| [experiments.md](experiments.md) | Each experiment: question, method, measures, status, cost, how to rerun |
| [results/](results/) | Result files the claims cite |
| [../notes/2026-12-04-findings.md](../notes/2026-12-04-findings.md) | Eight findings from the first real runs and a 171-company backtest |
| [../notes/2026-12-06-mmm-methods.md](../notes/2026-12-06-mmm-methods.md) | MMM-Bench's measures applied to 14 real labs |
| [../notes/2026-12-07-cruxes-experiment.md](../notes/2026-12-07-cruxes-experiment.md) | Does writing cruxes first widen a board's reasoning |
| [../../docs/sealed-forecasts.md](../../docs/sealed-forecasts.md) | Forecasts sealed before outcomes exist |
| [../../docs/architecture/](../../docs/architecture/) | The design, what must always hold and how each is checked |
| [../../docs/not-yet-tested.md](../../docs/not-yet-tested.md) | What has not been run for real |
| [related-work.md](related-work.md) | Prior work to cite, each marked checked or to check |

The earlier pilot (runs 001 to 004, one model playing sixteen roles across 1990 to 2040, scored by a judge) is a
separate, simpler system: [../main.tex](../main.tex), [../../docs/paper-outline.md](../../docs/paper-outline.md).
Mention it in one paragraph as the pilot that led here; none of its scores are evidence for this paper.

## Rules for writing it

- Every number comes from a file listed in claims.md. Say measured or estimated; give n, and an interval where
  claims.md has one.
- A claim marked running or planned is not a result. Leave it out, or describe it as future work.
- Name no commercial product as a comparison; compare with published research systems and benchmarks only, cited.
- Plain words, short sentences, no selling adjectives. Say what failed as clearly as what worked.
- Name models as the runs did (Claude Sonnet 5.5, Opus 5.5, Haiku 5.5, through Claude Code or the Anthropic API).
- Figures from result files only; the scripts that make them go in this folder beside them.
