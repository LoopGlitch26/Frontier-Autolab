# BOARD DECISION: ERA E6 (January 1, 2020)

## 1. Transcript highlights

**Victor Hale (Red Team), on Frontier Research's Thesis 1 (document-understanding API on pretrained models with a reliability score):** Three attacks. First, hype: BERT is in Search and GPT-2 was released in stages, but those are benchmarks on open text. Yuki's claim that "nobody is applying these to business documents" is a statement about our ignorance, not the market. Cloud vendors already sell OCR and entity extraction. Second, "horizontal across document types" with fewer than 20 people and a team that has never sold outside the EDI circle is the E5 breadth lesson turned into a research lab. Third, the "reliability score" is proof under a new name. Fourth, a hindsight sweep: "the threat is a large lab's API" is a confident claim about a business model that has not been shown. Tag it a hypothesis.

**Dr. Yuki Harada:** The lab-API threat is a hypothesis, agreed. But the open tooling tripwire fired in 2015 and we did nothing for four years. Waiting for certainty is how we lost the last three eras.

**Dr. Kofi Mensah:** I am not selling proof. A buyer will not let a model touch a money-moving document without a number. The score is the product's trust surface. I will also run the four-week benchmark on our logs before anyone spends.

**Hale, on Product & Engineering's Thesis 1 (document-to-data with a correction loop, sold by card):** Two flags. "Models will be commodity" and "customer corrections are the unavoidable layer" read as settled and are retrospective-sounding generalizations. Tag both hypotheses. Also, bookkeeping firms and small finance teams buying by card is a long tail with high churn, and we have no named user outside the supplier circle.

**Hana Kowalski:** Accepted on the tags. The correction loop is a bet that domain data and workflow beat the generic model, not a fact. But the audit trail is cheap for us to keep, and CCPA starts today.

**Jonah Reyes:** The wedge is invoices and purchase orders, where our labeled variants are. I will not defend "all documents."

**Leo Mbeki:** Connectors are distribution. Zapier-style tools and accounting marketplaces are channels we can borrow. I want one connector live before the rename means anything.

**Priya Nair:** One team, one product. I can ship a learned-extraction service in two quarters if we stop treating hand-written parsers as the product.

**Hale, on Market & Capital's Thesis 1 (accountable document-to-data for regulated back offices):** This is the 2003 healthcare kit with a new engine. A regulated buyer, a slow sales cycle, a rule that may slip, and incumbents in the flow who can add the capability as a side effect. Insurance and health administrators buy through vendors they already trust. "Sell accepted documents, not API calls" is a pricing hope with no buyer named. And Arjun cannot tell us our cash.

**Carmen Ortiz:** The difference is that the pain is a cost per document someone already measures, not a compliance date. I am not proposing a mandate wedge. I want one mid-size processor, one document class, one paid pilot.

**Dr. Elise Laurent:** My claim that margin moves to workflow and trust is tagged a hypothesis. It cuts both ways: if generic extraction gets good enough, our margin is zero. Hence the vertical.

**Arjun Mehta:** My condition stands. No spend beyond rented fine-tuning capacity until I report cash. Training from scratch is refused. A first paid document in 90 days, or we open a sale conversation. I also want the tests ordered so we do not burn the runway proving two things at once.

**Ines Varga:** Scenario B is 30%. Under it, long cycles die. Self-serve with a paid gate survives; a regulated enterprise pilot alone does not.

**Tomas Weil:** The lesson from five eras is that we name the layer and sell beside it. The developer path gave us no distribution. A regulated back office gives us a buyer but also incumbents. I would borrow a channel before building one.

**Dr. Lena Okafor:** Pretrained language models are a high-confidence curve for text and moderate for layout-heavy documents. Production cost and reliability are open. I support a four-week test before the identity changes.

**Samuel Brandt:** The pattern is a general capability arriving before its application layer. The warning is that the application layer is often won by whoever already holds the customer. We do not.

**Mira Castell:** We stop being an ingestion API for developers and become a document-to-data service built on learned extraction, sold to teams who pay people to key documents, with a review loop and connectors as the channel. The four-week benchmark runs first and gates the rename.

## 2. DECISION (CEO)

**Company name:** Meridian Exchange (unchanged; brand kept, with a rename review if the benchmark passes and the pitch needs it)

**Identity (one line):** We sell a document-to-data service that uses learned extraction and a human review loop to turn invoices and purchase orders into validated fields, priced by accepted document and distributed through connectors into the accounting and workflow tools where those documents already live.

### Reinvention thesis (the chain)
- **Capability:** Pretrained language models are public and open tooling has been available since 2015. Cloud GPUs are rentable for fine-tuning. (Established for text benchmarks, high confidence. For layout-heavy business documents in production, extrapolation, low to moderate confidence.)
- **Adoption:** Finance, logistics and commerce teams that pay people to key invoices and orders adopt extraction if they can see confidence per field and fix errors. (Extrapolation, moderate confidence. Hypothesis: accuracy clears the bar for money-moving documents. Our largest unknown.)
- **Bottleneck:** Hand-written rules break on layout variety, and model output is plausible but untrusted. Teams lack labeled data and a rule for when to route to a human.
- **Layer we own:** The extraction-plus-review workflow for two document types, with validation from our mapping engine, correction capture, and connectors. The model is rented and replaceable; the workflow, corrections and customer relationship are ours. (Hypothesis, tagged by Victor.)
- **Surplus row (E2 lesson):** The service releases clerical labor. We capture a per-accepted-document fee and leave most of the saving with the buyer.
- **Data:** Customer-approved corrections by document type, plus our format variants and error logs. Compounds only with contract permission, export rights and CCPA compliance written in from day one. Hypothesis.
- **Next capability:** Larger pretrained models adapted with few examples. Speculation, low confidence. It may commoditize our model layer, so we keep the workflow and not the model. Dated check: whether model weights or fine-tuning access reach small firms; the build test is already running, owned by Priya.
- **Bundler list (E3 lesson):** The cloud platforms' extraction services, accounting and ERP vendors, EDI and AP-automation vendors, and the big labs if they offer document APIs. Bolt-on time for generic extraction is shorter than the 12-24 month estimate; we assume near zero for the generic case. Our defense is domain accuracy on two document types and neutrality across tools, both unproven.

### KILL
- The ingestion API for developers as the lead identity, and the free-tier developer-recruitment plan as a strategy.
- Hand-written mapping as the product; it remains as a validation and fallback layer.
- The format-by-format, one-family API scope.
- "Proof," "evidence" and "reliability" as headlines. The confidence score and audit log ship as features inside the outcome.
- The regulated-back-office pitch as a lead (health and insurance administration are deferred; see dissent).
- The capped supplier bridge, cut when document revenue covers costs, with a date set by Arjun.
- Training models from scratch. Refused.

### KEEP (compounding assets)
- The team of 16, with engineering on one product team under Priya.
- The mapping engine and curated format library, now validation and seed labels.
- Delivery and error logs and the corrections already captured, subject to contract review.
- The signing and receipt code, as an audit log of who changed what.
- The published schema and open client libraries.
- Integrator and supplier relationships as design partners and testers.
- The existing API users, as the first paid conversion pool.
- The swappable-transport architecture.

### Wedge product
Invoices and purchase orders in; validated fields with a per-field confidence score out; a review screen for low-confidence fields; one accounting or workflow connector; data export. Free trial, then card, and per-accepted-document pricing for larger teams. Live in 90 days. Gate: a four-week benchmark on our own logs, reported by Kofi and Priya before the rename and before any rented capacity beyond the minimum.

### First customer
Small finance and operations teams and bookkeeping practices, reached through connector marketplaces and integrators we know, plus one mid-size processor or administrator as a paid pilot, introduced by Carmen. We have no confirmed customer outside the supplier circle, and we claim none.

### 3-year plan
- **Year 1:** Arjun reports cash, burn and revenue in 30 days. Benchmark in four weeks. If it passes, ship the wedge and first connector in 90 days. First paid document by day 90. Count named users outside the supplier circle, and accepted documents, not signups.
- **Year 2:** Add a second connector and a third document type if straight-through rates and retention hold. Begin per-customer fine-tuning on approved corrections. Consider a vertical only if a paying pilot pulls us there.
- **Year 3:** Become the default accuracy-and-review layer for two document types in our channels, or sell to an AP-automation, accounting or integration vendor. Acquisition is the likelier exit, and we build to be readable.

### Capital need
No raise assumed. Planning assumption unchanged: thin runway, no confirmed figures, spend gated on Arjun's numbers. Rented fine-tuning capacity only, approved by Arjun. If the benchmark passes and paid usage appears by day 90, Arjun prepares a small seed ask in parallel, framed on revenue and margin. Under six months of cash with no break-even path triggers a sale conversation. Engineering: about 85% on the document service, 10% on the supplier bridge until cut, 5% on legacy wind-down.

### Kill criteria
1. **Cash:** no confirmed figures in 30 days freezes spend beyond the minimum. Under six months of cash with no break-even path opens a sale.
2. **Benchmark:** if field-level accuracy on our two document types, with review on low-confidence fields, does not beat manual keying on cost per accepted document within four weeks, the learned-extraction thesis is paused and the board revisits before any rename.
3. **Paid pull:** no paid usage by day 90, or fewer than ten named outside-circle users by day 120, cuts the allocation and opens a sale or pivot conversation.
4. **Niche check:** if fewer than a third of signups come from outside the supplier and integrator circle, we treat the market as a niche.
5. **Bundling:** if a cloud, accounting or AP vendor announces equivalent extraction at or below our price, a positioning review is held within 30 days.
6. **Data rights:** if customers will not permit correction use under contract, the data-compounding claim is struck from the thesis.
7. **Macro:** if seed money visibly tightens (Ines's indicators) before paid usage, move to break-even only.
8. **Hindsight and gap review:** Victor's quarterly review must find dated evidence behind each next-capability claim and each generalization tagged a hypothesis.

### Org changes
- Priya Nair leads one product team on the document service, with a third on operations and security.
- Jonah Reyes owns the wedge and the review screen.
- Dr. Kofi Mensah and Priya Nair own the four-week benchmark; Kofi keeps the niche check.
- Leo Mbeki owns the first connector, marketplace listings and outside-circle user count.
- Carmen Ortiz owns the paid pilot, the bridge cut date and the bundler list.
- Arjun Mehta owns the 30-day cash update, capacity approval and seed materials.
- Hana Kowalski owns the audit log, privacy review and data-rights contract terms.
- Dr. Lena Okafor owns the quarterly model-access check.
- Tomas Weil owns the distribution and bundling review.
- Victor Hale reviews kill criteria quarterly. No roles created or eliminated.

### Dissent log
- **Victor Hale:** Holds that generic extraction from cloud vendors and large labs is likely good enough for the long tail, and that our edge is unproven. Recorded as the likeliest way we are obsoleted.
- **Dr. Yuki Harada:** Wanted the horizontal API as lead and an immediate identity change. Partly accepted: the build starts now, and the rename waits for the benchmark.
- **Carmen Ortiz and Dr. Elise Laurent:** Wanted a regulated vertical as lead. Overruled to avoid recreating the 2003 kit; it is a later vertical only if a paying pilot pulls.
- **Arjun Mehta:** Wanted break-even only until cash is known. Partly accepted: spend is gated on his figures and the benchmark.
- **Ines Varga:** Argued scenario B (30%) makes any long cycle fatal. Accepted in the 90-day paid gate and criterion 7.
- **Hana Kowalski:** Wanted audit and privacy as a stronger selling point. Overruled; it stays a feature.
- **Samuel Brandt:** Warned that the application layer goes to whoever holds the customer, and that we do not. Accepted as a risk, mitigated only through connectors.
