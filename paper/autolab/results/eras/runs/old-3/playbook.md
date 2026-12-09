# PLAYBOOK: lessons that compound across eras

## [E1]
- **[E1] Neutrality has a half-life.** A "straddle the contest" position is valuable only while the contest is live. Name the leading indicator that signals a winner (e.g., non-academic sites on the open network, vendors bundling the winning stack) and pre-commit to the next layer before it trips. Confirms and bounds the provisional hypothesis "prefer the layer that benefits from a contest."
- **[E1] Mandated spend is reliable but is captured by whoever controls the channel.** Forced buyers are price-insensitive but channel-controlled. Before following a mandate, ask who the mandater lets sit between it and the buyer (network operator, suite vendor, preferred-vendor list) and whether we can be that party. Confirms "follow mandated spend," with this condition.
- **[E1] "Nobody sells it" is a claim to be searched, not asserted.** The board dismissed network monitoring as a category that didn't exist, while a public company already sold it. Before killing a thesis for having no budget line, audit existing sellers, and treat a funded incumbent as evidence of a real market.
- **[E1] Ask what the winning standard will make unnecessary.** The company's protocol-agnostic value shrank as TCP/IP won. Judge each layer by whether it survives the likely winner. Format and semantic translation survived. Transport translation did not.
- **[E1] Put the option on the open, commodity network early in the plan.** The board listed public-network connectivity but placed it last. When a capability is both cheap and rapidly adopted, make it year-one optionality with a trigger, not a year-three item.

## [E2]
- **[E2] Being right on direction is not the same as owning a layer.** The Internet won on schedule, yet the gateway layer was commoditized by standards (S/MIME, TLS, AS2) and bundled by incumbents. Before betting, ask whether a standards body or an incumbent can ship the function as a free standard. If so, treat the product as a bridge with an expiry date and name its destination up front.
- **[E2] Bridges are transitional assets; keep the data and discard the bridge.** The receipts, partner directory and fault histories were the durable assets, and the translation gateway was not. Design each product so its by-product data compounds after the bridge is obsolete.
- **[E2] Gate on the slowest channel-owner's calendar.** The binding constraint was a handful of large retailers and VANs that moved years after the technology was ready. Set kill criteria and runway against the slowest adopter who controls the channel, and size runway for at least 2x the expected adoption lag.
- **[E2] "No budget line" needs a cheap test, not a verdict.** Measurement was killed for lacking a check, and Keynote Systems then IPO'd (1999) selling it. A gap with no known buyer deserves a small paid pilot (3–5 prospects, a few weeks) before it is killed or funded.
- **[E2] When all departments converge on an "obvious" thesis, look one layer above and below it.** Value from the Internet pooled in trust infrastructure (VeriSign), platforms and applications (Amazon, eBay, Google), not in the middle layer that connected old systems to the new network.

**Revisions to older lessons**
- *[E1] Neutrality has a half-life:* confirmed. The pivot off neutrality was correct and well-timed.
- *[E1] Mandated spend is captured by the channel controller:* confirmed. VANs, Sterling Commerce and the large retailers set the pace and kept the volume.
- *[E1] Put the option on the open network early:* confirmed in direction, but refine it. Go early with a gated option and keep a sellable asset, since all-in timing exposes the company to slow adopters.
- *[E1] "Nobody sells it" is a claim to be searched:* confirmed for Premenos, where the audit found a real seller. Contradicted in part for measurement, where the audit found no seller and a buyer still existed. A search finding nothing is weak evidence of no market.

## [E4]
- **[E4] A neutral measurement layer is usually absorbed into the tool the operator already uses.** Pingdom, New Relic and Datadog won by living inside the engineer's workflow, while outside-in cross-provider evidence became a free or bundled feature. Before choosing a measurement wedge, ask whether the buyer will use the data daily in their own tools, or only cite it in disputes. Confirms [E2] "No budget line needs a cheap test" and [E1] "Neutrality has a half-life".
- **[E4] Rank the platform wave first, even when the team lacks its skills.** The board treated mobile as an option and spent nothing, and the biggest value of the era pooled in platforms and apps. Where a platform opens to outside developers, write down the specific thing a small team could ship on it, rather than classing it as out of scope. Revises the "small-team realism" reading in the Charter: realism limits scope, not attention.
- **[E4] Third time with the same hypothesis needs different evidence, not a better gate.** A pilot gate limits the loss but does not make the thesis stronger. When a hypothesis has failed twice, require a falsifying test that could succeed in a different way (for example, a buyer who already pays someone else for this) before it leads. Partly contradicts the E2 lesson that a cheap test is the right answer to every missing budget line.
- **[E4] A financial shock rewards cheap-to-run plans, and the plan was right to price for it.** The 2008 credit stress hit startup customers first. A 30-month runway, pre-agreed cuts and a capped headcount were the most useful decisions in the board record. Confirms [E2] "size runway for 2x the adoption lag".
- **[E4] Value moves to whoever the buyer already trusts with the workload.** Providers answered the transparency gap with their own dashboards, and buyers accepted them. Treat a provider's incentive to bundle trust features as the base case, not a risk to monitor. Confirms [E2] "Being right on direction is not the same as owning a layer".

## [E5]
- **[E5] When a layer is being standardized in the open, the standard and the cloud bundle are the competitors.** Tracing went to Zipkin, Jaeger, OpenTracing/OpenTelemetry and AWS X-Ray, not to a new proprietary agent. Before building an instrumentation layer, check whether a foundation or major lab is already writing the standard, and if so own what sits above it (data, analysis, workflow) rather than the collection code. Confirms [E2] "Being right on direction is not the same as owning a layer."
- **[E5] Being inside the workflow is necessary but not sufficient; a category with funded integrated suites rewards breadth.** Datadog won by joining metrics, traces and logs under one product and agent. A single-signal tool, even one inside the workflow, is a feature of that suite. Ask whether the tool can become the place the engineer starts, not just a view they open. Refines [E4] "neutral measurement is absorbed into the operator's tool."
- **[E5] Name a "watch item" with a tripwire, not a shrug.** Deep learning was the era's biggest curve and was set aside because no buyer or measurement existed. Parking a curve is fine only if a dated indicator (a benchmark threshold, a vendor shipping it, a cost fall) promotes it to a funded experiment. Partly contradicts [E4] "Third time needs different evidence": absence of a buyer today is weak evidence about a buyer when a capability jump arrives.
- **[E5] A regulatory budget line can be real and still arrive years after the deadline.** GDPR fines and compliance-automation vendors (Vanta, Drata) came 2018–2020, not within 12 months of the HIPAA rule. Rejecting the lead was right, but the thesis deserved a dated revisit. Date each rule's enforcement milestone and revisit at that date, instead of dropping it permanently.
- **[E5] Conservative capital and a soft downside were the board's best decisions again.** The 30-month runway, pre-agreed cuts and an acquirable asset kept the outcome at "modest" even when the layer choice was weak. Keep pricing for survival, but do not let it substitute for a layer where value accrues. Confirms [E4] "A financial shock rewards cheap-to-run plans."

**Revisions to older lessons**
- *[E4] Rank the platform wave first:* confirmed again. Value pooled in cloud, mobile and application companies, and this board again spent only a pilot on it.
- *[E1] "Nobody sells it" is a claim to be searched:* confirmed. The audit-incumbents step correctly found New Relic and AppDynamics, but the lesson should also include checking for open standards.
- *[E2] Cheap test for a missing budget line:* confirmed for tracing and compliance.

## [E6]
- **[E6] Bundling risk depends on who consumes the evidence.** Operator-facing features (incident search, dashboards) get bundled by suites and clouds. Evidence that a third-party reviewer must accept (auditors, regulators) stays independent, because buyers will not let a vendor vouch for itself. Before assuming "they will bundle it," ask who has to believe the output. Revises [E4] "neutral measurement is absorbed" and [E4] "value moves to the trusted host," which hold only for operator-facing tools.
- **[E6] A named budget line plus a buyer who already pays consultants outranks a lead thesis with only an engineer's goodwill.** The board's lead (incident memory) was bundled, while the demoted compliance pilot sat in a category that became multi-billion-dollar. Where a funded side pilot exists, give it a pre-committed promotion test with dates. Confirms [E5] "dated revisit of regulatory lines" and [E2] "cheap test for a missing budget line."
- **[E6] When a platform's capability changes every release, the durable asset is the evaluation set and the proprietary data join, not the product built on this year's model.** Keep the model swappable, and measure the data edge before it counts as an edge. Confirms [E2] "keep the data, discard the bridge."
- **[E6] Plan the response to the scenario that invalidates the thesis, not just the base case.** The 25% "fast jump" scenario happened, and "survive C" was asserted but never specified. For each low-probability scenario, write what is killed, what is kept and what is raised.
- **[E6] Conservative capital has an opportunity cost when a funding window is open.** Size runway to the next plausible discontinuity as well as the adoption lag, and take capital with control intact when it is offered cheaply. Partly contradicts [E5] "conservative capital was the board's best decision."

**Revisions to older lessons**
- *[E5] Watch item with a tripwire:* confirmed. The tripwires were right, and the promotion was warranted.
- *[E5] Standard and cloud bundle are the competitors:* confirmed for observability (OpenTelemetry, Datadog, Cisco/Splunk).
- *[E4] Rank the platform wave first:* confirmed a third time. Value pooled in labs, compute and coding tools, and the board again built a thin layer on them.
- *[E4] Third time needs different evidence:* partly contradicted. The model-evidence payer emerged about 3 years later, so a missing payer in 2020 was weak evidence about 2023.

## [E7]
- **[E7-forecast] "Who must accept" is not the same as "who must hold."** Regulations that require records usually assign custody to the provider (EU Art. 12). Before claiming a neutral-custody layer, test whether the reviewer rejects self-held logs, and interview the reviewer, not only the vendor with the pain. Refines [E6] "bundling depends on who consumes the evidence": reviewer consumption protects independence only if the reviewer demands it.
- **[E7-forecast] Pre-register the falsifying observation, not just the gate.** On a fifth pass at the same hypothesis, a "3 paying partners" gate can be met with services revenue. Write what result would show the *product* (not the consulting) is wanted, and who observes it. Confirms [E4] "third time needs different evidence."
- **[E7-forecast] Map the crowd before the thesis, and check whether the "gap" is already a standard.** The agent-logging standard gap was partly closed by OpenTelemetry GenAI conventions and MCP/A2A. List named incumbents and open standards first, and discount non-consensus claims accordingly. Confirms [E5] "standard and bundle are the competitors."
- **[E7-forecast] Date gates against the build.** A gate that falls before a product can exist measures willingness to pay for the outcome. Split it into an outcome-pilot gate and a product-pull gate with separate dates.
- **[E7-forecast] Carry unverified post-cutoff facts as conditions, not premises.** List what you would change if each single-source claim proves false (GTIG, METR, Greenlight). Weight the thesis on facts that are independently dated (statutes, cloud launches).

**Revisions to older lessons**
- *[E6] Bundling depends on who consumes the evidence:* confirmed but bounded, as above.
- *[E6] Named budget line plus a buyer who pays consultants:* partly contradicted. A budget line for compliance tooling exists, but not necessarily for neutral custody.
- *[E5] Regulatory lines arrive late:* confirmed; the EU slipped once already.
- *[E4] Third time needs different evidence:* confirmed, and the fifth pass strengthens it.
- *[E2] Keep the data, discard the bridge:* still untested, since the data test is again deferred.

## [E8]
- **[E8-forecast] Test supply before demand for a data business.** A priced-policy gate proves a buyer exists, not that a small vendor can obtain enough labelled, consented data. Pre-register a minimum corpus size, source count and legal-sharing test (privilege, discovery, contract) before the demand gate. Refines [E7] "pre-register the falsifying observation" and [E6] "the data join is the durable asset."
- **[E8-forecast] Relabelling is not reinvention.** Swapping "independence" for "loss data" changes the pitch while the untested edge stays the same. Require each new thesis to name what evidence differs from the previous pass, and score it on that. Confirms [E4] "third time needs different evidence."
- **[E8-forecast] The party that holds the ground truth sets the price.** Carriers hold claims, clouds hold logs and labs hold failures; a third-party corpus competes with each holder's own data. Ask who already holds the outcome labels and whether they would sell, share or build. Confirms [E7] "who must hold, not just who must accept."
- **[E8-forecast] Check whether the thesis is already mainstream before calling it non-consensus.** Insurer-AI-risk and AI evaluation were crowded by 2026 (Munich Re, AIUC, Armilla, evaluation vendors). Map named players and standards before scoring novelty. Confirms [E7] "map the crowd first."
- **[E8-forecast] Discount single-study "mood" statistics used as demand evidence.** A contested one-year report (MIT NANDA) is weak support for a six-year buyer need. Seek payer behaviour (invoices, filings, policies) instead. Confirms [E7] "carry unverified facts as conditions."

**Revisions to older lessons**
- *[E7] Pre-register the falsifying observation:* confirmed and extended to supply-side tests.
- *[E6] Evaluation set and data join are the durable asset:* partly contradicted until consented supply is shown; an asset you cannot refill is a one-time sale.
- *[E5] Dated tripwire for parked curves:* confirmed (compute provenance parked with a 2033 test).
- *[E6] Conservative capital has opportunity cost:* confirmed; the revenue-tied raise trigger is a reasonable response.
