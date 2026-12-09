# Related work

**Cited in our notes and docs** means the source was read when the note was written; check each citation's exact
details before submission all the same. **To check** means the work is relevant but its details haven't been
verified here yet. The pilot paper's references are in [../refs.bib](../refs.bib).

## Agent harnesses and research agents

| Work | Why it matters here | Status |
| --- | --- | --- |
| Anthropic, "Effective harnesses for long-running agents" (Nov 2025) | long-running agent harnesses; state across sessions | cited in our docs (architecture/map.md) |
| Anthropic, "Harness design for long-running application development" (Mar 2026) | building software with agents over long runs | cited in our docs |
| Anthropic, "How we built our multi-agent research system" (Jun 2025) | an orchestrator and parallel research subagents | cited in our docs |
| Karpathy, autoresearch (2026) | a research loop with a fixed metric as the ratchet | cited in our docs |
| Kosmos, arXiv 2511.02824 | an AI scientist running long research campaigns | cited in our docs |
| "Why do multi-agent LLM systems fail?" (MAST), arXiv 2503.13657 | a taxonomy of multi-agent failures; compare with our findings §2-4 | cited in our docs |
| Lu et al., The AI Scientist (2024); Schmidgall et al., Agent Laboratory (2025) | end-to-end research agents | to check |
| Park et al., Generative Agents (2023); MetaGPT; ChatDev | agent societies and role-based software organizations | to check |

## Benchmarks for agents running businesses and judging startups

| Work | Why it matters here | Status |
| --- | --- | --- |
| Andon Labs, Make Me a Million-Bench (2026) | agents running real businesses; our `mmm-bench` follows its rules and measures | cited in our docs and code |
| CEO-Bench, VCBench, SimVC-CAS | agents deciding as executives and investors | cited in our project notes; to check before citing |
| ForecastBench | forecasting with questions resolved later; the logic behind sealed forecasts | cited in our project notes; to check |

## Judging, idea generation and selection

| Work | Why it matters here | Status |
| --- | --- | --- |
| Smith and Winkler (2006), the optimizer's curse | why the best of several noisy judgings is inflated (findings §2) | cited in findings |
| Meincke et al. | shared context lowers idea diversity (findings §4) | cited in findings |
| Si et al. | 4,000 generated ideas gave about 200 unique ones (findings §4) | cited in findings |
| CreativeDC, arXiv 2512.23601 | brainstorm wide, then sharpen (findings §6) | cited in findings |
| Zheng et al. (2023), LLM-as-a-judge | judge reliability and bias, beside our measured noise and lopsidedness | to check |

## Verifiable records and sandboxes

| Work | Why it matters here | Status |
| --- | --- | --- |
| Tracekit (Cygnux Labs, open source) | the outside signer whose bundles prove each stage | our own; cite the repository |
| Hash-chained logs and transparency logs (Certificate Transparency, RFC 6962) | the record's design | to check |
| Firecracker, gVisor and container sandboxing | where a sandbox's boundary has to sit (results/sandbox-reviews.md) | to check |
