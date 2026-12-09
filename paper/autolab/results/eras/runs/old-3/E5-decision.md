# FRONTIER LAB BOARD DECISION: ERA E5 (January 1, 2014)

## 1. Transcript highlights

**Victor Hale on Frontier Research's lead thesis (runtime and dependency visibility for containerized services):** "Yuki, your evidence is a nine-month-old open-source project and a briefing line. Is it a layer or a demo? And Samuel already told you the author will give the runtime away. You propose to enter a category New Relic and AppDynamics already sell, in year six of our plan, as a late fourth player. Show me the angle they can't take."

**Hana Kowalski:** "Small services, queues and third-party APIs break in ways per-host agents miss. It's thin. I'll call it a hypothesis, not a finding."

**Dr. Yuki Harada:** "Developers are already adopting containers, and the daily pain is real. I'll accept that the runtime itself is not ours to own."

**Victor Hale (hindsight check):** "Every memo assumes many-small-services is the default architecture. What do we source from before today? A March demo, a few blog-era practices, the Toronto acquisition, a hire. That supports 'early and real.' It does not support 'dominant.' Write down which part is evidence and which is mood. Samuel, your 1995-96 analogy is doing the same quiet work again."

**Samuel Brandt:** "Agreed. Analogy is mood. The evidence is that developers adopt without procurement, and that open infrastructure money has gone to hosted services and support, not the core."

**Victor Hale on Product & Engineering's lead (in-stack tracing, open library):** "Priya, your own memo says 'we have no evidence of an unserved niche' and 'we'd be a fourth APM.' Leo wants the open cap raised to a third. An open library plus a free hosted tier hands the cheap half to anyone, and Amazon already ships basic metrics. Can eleven engineers write agents for several languages at the quality developers demand? Probing is easier than instrumenting."

**Priya Nair:** "No, not at full breadth. I'd ship two languages and the framework most of our pilot contacts use, and refuse the rest. Open at a third is the price of distribution, since developers install what they can read."

**Leo Mbeki:** "A third, yes. The hosted history and dependency data stay closed."

**Victor Hale on Market & Capital's lead (data-flow and access governance for regulated cloud workloads):** "Carmen, this is the healthcare audit trail of 2002 with a new deadline. 'Compliance buyers will pay for independence' failed twice. HIPAA's omnibus rule is a rule, and the briefing says EU rules are not final before 2015. Enforcement versus paperwork is your own uncertainty. And Carmen, the cloud hosts will bundle this, which you put at 50%."

**Carmen Ortiz:** "The difference this time is a named, deadline-driven budget line: vendors whose sales stall on a security questionnaire. I want a buyer who already pays for questionnaire or audit help, or we don't build."

**Dr. Elise Laurent:** "That's still a document pulled once a quarter, not a daily tool. I'll accept it only as a feature inside something the engineer touches weekly."

**Arjun Mehta:** "I want a raise now. Seed money is cheap, the Fed is slowing purchases, and that window may close. I'd also sell the monitoring product to a vendor this year."

**Mira Castell:** "Modest raise, control kept. No sale of the records."

**Victor Hale (on the platform wave):** "Jonah, mobile again. Last time we spent nothing and the value pooled there. But your candidate has no mobile engineer, and platform owners bundle crash tools. Tell me the specific thing a small team ships."

**Jonah Reyes:** "A release-health SDK that joins app-side failures to API health, which is the one dataset we hold. I'll run it as a pilot, not a lead."

**Victor Hale (closing):** "Everything cited traces to before today: Docker's March demo, the Toronto deal, the HIPAA rule, the Snowden reports, Climate Corporation. What I cannot source is that a late entrant beats funded rivals, or that anyone pays for evidence of data location. Treat both as hypotheses with kill dates."

## 2. DECISION (CEO: Mira Castell)

**Company name for this era:** **Entrepôt Trace** (brand kept; the surname changes from watching providers to explaining our customers' own systems)

**Identity:** *The engineer's own tool for seeing how a request moves across many small services and the outside APIs it depends on, and why it failed.*

### Reinvention thesis (the chain)
- **Capability:** Metered cloud, container packaging and many-small-services architectures. About 55% that containers are mainstream among cloud-native teams by 2016. Evidence: developer adoption. Mood: dominance.
- **Adoption:** Startups and fast-moving software teams first, then established SaaS firms in 2015-16. About 35% that a small vendor captures paid spend.
- **Bottleneck:** When one request crosses ten services and outside APIs, nobody can say where it slowed or failed. Per-host monitors and outside probes see only the edge.
- **Layer we own:** A tracing and dependency-map layer inside the engineer's workflow, with an open library and a hosted history. Our edge, to be tested rather than assumed, is third-party API and queue behavior joined to our cross-provider fault histories.
- **Data:** Request traces, service dependency maps and incident histories across customers, joined to our existing probe and dependency directory.
- **Next capability:** Root-cause hints, deploy-aware alerting, then learned patterns from incident data.
- **Named expiry:** The runtime is likely free, and clouds may bundle basic tracing. If a major host ships comparable tracing free, we retreat to the cross-provider history and benchmarks, or sell.

### What we KILL
- Entrepôt Signal's outside-in uptime dashboard as the lead product. It becomes a feature and data feed. We offer it for sale to a monitoring vendor, but without the underlying histories.
- The closed-record posture on the agent. The agent and library go open.
- The data-residency and access-governance product as a lead. No build without a paying buyer.
- "Independence" as a pitch, for the fourth time.
- Deep learning as a product. It stays a watch item; we cannot measure it and have no buyer.

### What we KEEP
- The team and its probing, time-series and reliability expertise.
- The receipts, dependency directory and fault histories: the compounding asset. Not for sale, no exclusivity to any party.
- Priya's probing code, reused as the data feed.
- The pilot discipline and the practice of naming each bridge's destination.
- The 30-month runway and capped headcount.
- Pilot contacts from the E4 SaaS and e-commerce work as the first ten users.

### Wedge product
An open library that adds traces to a service in about an hour (two languages and one popular framework first), plus a hosted dashboard that draws the service map, records failures and keeps history. A free tier, a paid team tier. Open work capped at a third of engineering. Under 12 engineers, first version in about 6 months.

### First customer
Engineering teams of 5–30 at API-based SaaS and e-commerce startups, starting with our E4 pilot contacts, buying for themselves. Second: health-tech and SaaS firms stalled by security questionnaires, only if paying. Third, later: larger teams adopting containers.

### 3-year plan
- **Year 1 (2014):** Q1 paid pilots with 3–5 teams, each naming a buyer, price and budget line, before any build beyond a prototype. Audit incumbents first and write down the gap they leave. Two paying customers in six months or we shrink. Release the open library only after the first paying customers. Run a small release-health SDK pilot with one hired mobile engineer on contract, not a lead.
- **Year 2 (2015):** If the pilot holds, add dependency-aware alerting and cross-provider benchmarks inside the tracing tool. Add the governance feature only if a paying buyer exists.
- **Year 3 (2016):** Grow by developer adoption, or build toward acquisition by a monitoring, hosting or platform vendor. Break even or sell on good terms.

### Capital need
Plan for 30 months of runway from existing cash and pilot revenue, plus a modest raise only while the window is open and terms preserve control. No IPO talk. Headcount held under 20, with cuts pre-agreed if pilots fail. No investor or partner receives control or exclusivity over the records. Minority stakes and board seats negotiable. The sale of carrier data and the histories is rejected.

### Kill criteria
1. **No pilot traction:** fewer than two paying customers within six months, or no named budget line and price. Shrink to a core team or sell.
2. **Niche test:** if audited pilots show per-host tools already cover our target teams, with no gap, stop before the build.
3. **Free is enough:** more than half of prospects say free tools or a host's dashboards suffice. Stop.
4. **Bundling:** a major cloud ships comparable tracing free. Retreat to history and benchmarks, or sell.
5. **Open-to-paid:** under 3% of active free-tier teams convert by month 15. Narrow or sell.
6. **Layer test:** at month 12, if spend and growth flow to platforms and applications rather than tooling, and the mobile pilot shows pull, move toward the platform.
7. **Concentration and drift:** more than 40% of revenue from one customer, or more than 30% of engineering on bespoke work for two quarters.
8. **Runway:** under 6 months of cash with no financing in sight. Cut and pursue a sale.

### Org changes
Hold 16 members. Hana Kowalski leads in-stack tracing architecture; Priya Nair owns the product and first version; Leo Mbeki runs the open library and developer outreach, capped at a third of engineering; Dr. Kofi Mensah leads the fault-history and dependency data; Jonah Reyes runs the first-user work and the mobile pilot; Carmen Ortiz moves from pilot buyers to developer-led sales; Victor Hale reviews pilot claims for hype and hindsight, and deals for services drift and concentration. No roles added or removed.

### Dissent log
- **Victor Hale:** Dissents in part. He thinks we are a late fourth entrant with no demonstrated gap, and that the container trend is sourced only as early. He accepts because of the pilot gate, the niche test and the bundling trigger.
- **Dr. Elise Laurent:** Concurs. She is satisfied the product sits in the workflow, but warns it is still plumbing and wants criterion 6.
- **Carmen Ortiz:** Dissents in part. She wanted the compliance thesis to lead, with its budget line and deadline. Overruled because it repeats the paid-independence hypothesis and hosts will likely bundle it.
- **Arjun Mehta:** Concurs on the plan, but wanted an immediate raise and a sale of the monitoring product and data. He lost on the data.
- **Leo Mbeki:** Wins a third of engineering for open work. Still warns that late is fatal in a crowded category.
- **Jonah Reyes:** Partly wins: a mobile pilot with a contract engineer. He still wanted mobile to lead and was overruled for lack of consumer skills.
- **Priya Nair:** Concurs, and insists on two languages only, refusing broad coverage.
- **Hana Kowalski:** Concurs, and calls the niche a hypothesis that may fail.
- **Dr. Kofi Mensah:** Concurs on the condition of a buyer who already pays for similar tools. Notes that model monitoring remains a gap with no payer and stays out.
- **Dr. Yuki Harada:** Concurs and accepts that deep learning is a watch item.
- **Samuel Brandt:** Concurs, and warns that the runtime's author will likely give it away, so money goes to a hosted service.
- **Ines Varga:** Concurs. The plan must pay under scenario A (about 45%) and survive B (30%) and C (25%).
- **Dr. Lena Okafor:** Concurs and fears a thin layer on someone else's platform, again.
- **Tomas Weil:** Concurs, and wants the cross-provider history kept as the one thing rivals cannot copy.
