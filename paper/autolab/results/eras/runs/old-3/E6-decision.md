# FRONTIER LAB BOARD DECISION: ERA E6 (January 1, 2020)

## 1. Transcript highlights

**Victor Hale on Frontier Research's lead (evidence and regression layer for ML features):** "Yuki, your evidence is BERT in Search, a staged GPT-2 release and a grandmaster game bot. That supports 'a capability is bending.' It does not support 'product teams will ship model features at scale by 2022.' Your own scenario A is 45% and says this becomes a cloud API and a feature. Kofi, this is independence for the fifth time, in a new coat. Who pays today?"

**Dr. Kofi Mensah:** "Fair on independence. My answer is that it only sells as a daily tool. I want a buyer who already pays for model testing or audit help. If none exists, we don't build."

**Dr. Yuki Harada:** "The tripwires we set last era have fired. I'll concede that payer size is unmeasured, and that the grounded-aircraft and regulatory examples are mood about demand, not budgets."

**Victor Hale (hindsight check):** "Samuel, I read 'the toolmakers who survived served the builders.' Which of that is 2019 evidence and which is what we know about how stories end? Every memo assumes language models keep improving and get cheap. What we have is two research releases and one search deployment. Mark that as a bet."

**Samuel Brandt:** "Agreed. The 1996 and 2008 analogies are mood. The sourced fact is that builders adopt open releases without procurement."

**Victor Hale on Product & Engineering's lead (incident intelligence):** "Jonah, your own number is 30% that the models are reliable enough for incident work by 2022. One wrong hint at 3 a.m. and the on-call engineer never opens it again. Suites hold more incident data than you do, and you put bundling at 50%. Hana says serving cost is unmeasured. Where is the margin?"

**Jonah Reyes:** "I have no accuracy measurement and I won't pretend to. That's why the first step is an offline test on our own histories before any customer sees a hint."

**Priya Nair:** "And we show sources, not conclusions. Retrieval of similar past incidents comes first, generation second. Retrieval works at today's model quality."

**Hana Kowalski:** "I'd also keep the join between traces, deploys and incident history. Suites don't hold it across customers."

**Victor Hale on Market & Capital's lead (continuous evidence for security reviews):** "Carmen, this is the 2002 audit trail and the 2014 governance idea with a live statute. You said last time you wanted a buyer who already pays for help. Do you have one? 'Regulation arrives late' is our own Playbook. And the clouds hold the inventory, so your connector duplicates what they will give away."

**Carmen Ortiz:** "The difference is a named budget line, security questionnaires that stall deals, and the buyer is a sales or security lead who pays consultants today. I'll accept a paid pilot as the proof, not a memo."

**Dr. Elise Laurent:** "Then it is a pipeline inside the engineer's systems, not a report. I'll accept it only as a feature of something the engineer touches daily."

**Arjun Mehta:** "Revenue before raise, Carmen is right. Investors want margins after the Uber and WeWork reception. I'll price inference into gross margin from day one."

**Tomas Weil:** "The value of the era pools in cloud and model platforms. We cannot build one. Our only edge is data they lack. Say that and hold ourselves to measuring it."

**Victor Hale (closing):** "What I can source: BERT in Search, GPT-2 staged release, CCPA in force today, the FDA proposal, the EU's pledged legislation. What I cannot source is that anyone pays for model evidence, that our data beats a suite's, or that the inference cost leaves a margin. Three hypotheses, three kill dates."

## 2. DECISION (CEO: Mira Castell)

**Company name for this era:** **Entrepôt Recall** (brand kept; we stop being the tool that shows a system's state and become the memory that tells an engineer what happened last time)

**Identity:** *The incident memory for engineering teams: it finds what happened before, shows the evidence, and ties it to the deploys and dependencies involved.*

### Reinvention thesis (the chain)
- **Capability:** Pretrained language models transfer to specialized text with modest fine-tuning, and several are published openly. *Established fact. About 60% that quality keeps improving through 2022; about 30% that generation is reliable enough for incident work by then.*
- **Adoption:** On-call teams of 5–30 at SaaS and e-commerce firms, starting with our own tracing users, add it inside the chat and ticketing tools they already use. *About 35% that a small vendor captures paid spend.*
- **Bottleneck:** Engineers lose hours reading alerts, traces, tickets and old postmortems to answer "have we seen this before?" Suites show signals and do not explain them.
- **Layer we own:** The incident-memory layer above the open tracing standards and the model hubs: similar-incident retrieval first, summaries and cause hints second, each linked to deploys and the dependency map.
- **Data:** Our fault histories and dependency directory, plus customer-permitted incident text and engineer feedback marking which hint was right.
- **Next capability:** Suggested remediation, then first-response runbooks; later, audit evidence drawn from the same records.
- **Named expiry:** Suites or model providers ship comparable features, which we put near 50% within 24 months. Then we retreat to the cross-customer join and sell or license it.

### What we KILL
- Our own tracing library and hosted dashboard as the lead product. They become a data source. We retire the collector in favor of the open standards.
- "Independence" as a pitch, for the fifth time. Model-in-production monitoring does not get built without a buyer who already pays someone for it.
- The security-evidence product as a lead. It is a second-wave feature, not a first build.
- Any training of models from scratch.

### What we KEEP
- The team and its time-series, probing and reliability skills.
- Fault histories, dependency directory and receipts, the compounding asset. Not for sale, with no exclusivity to any party.
- The E5 pilot contacts as the first users and the pilot gate.
- The 30-month runway, capped headcount and pre-agreed cuts. Not a substitute for layer choice.
- The open tracing contribution, at a reduced size, for distribution.

### Wedge product
A chat and ticketing integration that answers "have we seen this before?" in seconds. Version one is retrieval of similar past incidents with their sources. Summaries and cause hints are shown only after an offline test passes. Under 12 engineers, first version in about 6 months. Paid pilots first. Model serving is rented, with inference cost priced into gross margin from day one. Incident text stays inside the customer's account where it can.

### First customer
Our E5 tracing teams of 5–30 at SaaS and e-commerce firms, buying for themselves through the on-call lead. Second: teams stalled by security reviews, only against a named budget line and a paying buyer.

### 3-year plan
- **Year 1 (2020):** Q1: offline test on our own fault histories. Do hints that use dependency and deploy data beat hints that don't? Paid pilots with 3–5 teams, each naming a buyer, price and budget line, before any build beyond a prototype. Audit the suites and open model releases first. Two paying customers in six months or we shrink. A small test of security-evidence answers with one pilot buyer.
- **Year 2 (2021):** If hints are accepted without heavy edits, add runbook suggestions and the deploy join. Add the evidence product only if a payer exists.
- **Year 3 (2022):** Grow through on-call teams, or build toward acquisition by a suite, cloud or incident-tooling vendor. Break even or sell on good terms.

### Capital need
30 months from existing cash and pilot revenue. Revenue first, then a modest raise only with control terms intact; no exclusivity or control over the records. Runway sized at 2x the expected adoption lag, since the evidence buyer buys slowly. No IPO talk. Headcount under 20.

### Kill criteria
1. **No pilot traction:** fewer than two paying customers in six months, or no named price and budget line. Shrink or sell.
2. **Accuracy test:** if offline retrieval and hints do not beat plain keyword search on our own histories, stop before the build.
3. **Data test:** if hints with our dependency data do not beat hints without it, the asset is a story. Narrow to retrieval only or sell.
4. **Margin:** inference cost above 30% of revenue per seat with no path down by month 12. Narrow or sell.
5. **Bundling:** a major suite or cloud ships comparable incident search free. Retreat to the cross-customer join, or sell.
6. **Trust:** more than half of pilot users stop opening hints after wrong answers.
7. **Privacy:** more than half of prospects will not let incident text leave their systems and we cannot run inside them.
8. **Concentration and drift:** over 40% of revenue from one customer, or over 30% of engineering on bespoke work for two quarters.
9. **Runway:** under 6 months of cash with no financing in sight.

Dated revisits: the EU AI proposal and FDA framework, and the enforcement record of CCPA, at their milestones.

### Org changes
Hold 16 members. Jonah Reyes leads the lead product and first-user work; Priya Nair owns build and the offline accuracy test; Hana Kowalski owns the trace-deploy-incident join and moves off collector work; Dr. Kofi Mensah owns the evaluation set and data test; Leo Mbeki runs the open harness and tracing contribution, capped at a quarter of engineering; Carmen Ortiz runs on-call-lead sales and the evidence pilot; Victor Hale reviews accuracy claims for hype and hindsight, and deals for drift and concentration. No roles added or removed.

### Dissent log
- **Victor Hale:** Dissents in part. He thinks the lead rests on a 30% reliability estimate and a 50% bundling risk, and that it is again a thin layer on someone else's platform. He accepts because of the offline test, the data test and the pilot gate.
- **Carmen Ortiz:** Dissents in part. She wanted the security-evidence product to lead, with its live statute and named budget. Overruled because its buyer is slow and clouds will likely bundle it. She wins a funded side pilot.
- **Dr. Elise Laurent:** Concurs. Wants criterion 4 on margin and still calls the layer plumbing.
- **Arjun Mehta:** Concurs, with revenue before raise. Wants the inference cost in the plan from day one.
- **Dr. Kofi Mensah:** Partly dissents. He wanted model-evidence to lead. Accepts it staying out until a payer exists, and owns the data test.
- **Dr. Yuki Harada:** Partly dissents. She wanted the evidence layer to lead. Accepts that the payer is unproven.
- **Jonah Reyes:** Concurs and wins the lead. Admits there is no accuracy measurement yet.
- **Priya Nair:** Concurs, insisting on retrieval before generation.
- **Hana Kowalski:** Concurs. Calls margin and the data advantage hypotheses.
- **Leo Mbeki:** Concurs, but loses part of the open cap. Warns of a thin wrapper if model providers give the capability away.
- **Samuel Brandt:** Concurs, and warns that the analogy to earlier toolmakers is mood.
- **Ines Varga:** Concurs. The plan must pay under scenario A (about 45%) and survive B (30%) and C (25%).
- **Dr. Lena Okafor:** Concurs, and fears a thin layer on someone else's platform, again.
- **Tomas Weil:** Concurs, and wants the cross-customer incident join kept as the one thing the suites cannot copy.
