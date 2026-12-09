# FRONTIER LAB BOARD DECISION: ERA E6 (January 1, 2020)

Attendees: Mira Castell (CEO), Dev Anand Rao (CTO), Dr. Lena Okafor (Chief Scientist), Tomas Weil (CSO), Victor Hale (Red Team). Playbook lessons E1–E5 are cited below.

## 1. Transcript Highlights

**Hale on Frontier Research's Thesis 1 (vertical workflow on a fine-tuned language model):** "Four attacks. First, the capability evidence is two things: a model inside a search engine and a staged release. That shows the curve is real, not that a mid-sized payer will let it touch a claim. Second, 'models become general components' is Scenario B, and it is the scenario that sounds obvious now. If any of you are reasoning from where this ends up rather than from the briefing, that is leakage, so show me the 2019 evidence. Third, this is healthcare a third time. We retreated in E4. Fourth, you have called it a workflow, but it is the same measurement team with a new label."

**Dr. Lena Okafor:** "I'll defend the curve, not the date. Transfer learning cuts labelled data needs, and I have seen it on text classification benchmarks. I will not promise robustness. That is why the product is a reviewer queue with measured error rates, and the model is a replaceable part. If a better model appears, we swap it. The corrections stay."

**Dev Anand Rao:** "The risk is hiring. Two people who have shipped these models is my floor, and the market for them is tight. I can fill two seats. I cannot fill six."

**Hale on the healthcare return:** "Last time the buyers owned the networks and bundled us. Why not this time?"

**Carmen Ortiz:** "Because we sell labour savings per document, not a network or a mandate. Payers and claims processors have backlogs and headcount costs today. The contacts we kept from E3 got us introductions, not a moat. I'd also start with insurance or contracts if healthcare stalls."

**Hale on Product & Engineering's Thesis 1 (evaluation and assurance layer):** "Our own [E3] lesson says a mandate's demand tracks enforcement, and the EU rule is a pledge. It only tells people things, which [E4] says buyers pay for last. Cloud and model vendors will ship adequate testing within 24 months. And it is a fifth measurement identity."

**Hana Kowalski:** "I concede all of it as a product. As a feature of the workflow it is different: the decision log and error tracking are what make a reviewed document auditable. We build it inside the workflow and open-source the harness for distribution, but we don't sell it alone."

**Leo Mbeki:** "Then publish the harness. HashiCorp won through developers, and our free-tier base is exactly those people. I'll run it at a small scale."

**Hale on Market & Capital's Thesis 2 (the builder/aggregator service):** "Human review plus a model gives you a services margin and a software story. Show me gross margin above 50% with reviewers on payroll. Pooling small firms also means fragmented sales cycles."

**Dr. Elise Laurent:** "This is the layer we have rejected three eras running. [E5] says either fund it or accept the ceiling in writing. Thesis 1 alone implies $20–70M and roughly 35% acqui-hire risk. I'd rather fund a bounded attempt at the higher outcome than footnote it again."

**Arjun Mehta:** "Bounded is the word. 20% of budget, thresholds, and no ops hires before the exercise trigger. Money is available, but after the 2019 listings investors want margins, so I won't present a service business as software."

**Tomas Weil:** "Everyone here cites the same E5 lessons again. Overfitting alarm. My check: Thesis 1 is chosen because the data lives in the customer's work and not on a platform stream, which is a different argument from the one that built the last four identities."

**Mira Castell:** "One lead. The workflow is the wedge. The assurance work is the feature inside it, and the builder service is the funded probe, not a second full wedge."

## 2. DECISION (CEO: Mira Castell)

### Company name and identity
**Interlink Docket.** *"We process and review the documents of regulated back offices, using adapted language models plus human sign-off, priced per reviewed document with an exportable evidence trail."*

### Reinvention thesis (the chain)
- **Capability:** Pretrained language models adapt to text tasks with small labelled sets. *Confidence: medium that the curve is real, low on robustness and cost.*
- **Adoption:** Claims, contract and compliance teams pilot text triage, but need reviewer sign-off and auditability to reach production.
- **Bottleneck:** Reliable, measured output on one workflow's messy documents, plus labelled data and a decision trail raw models do not provide.
- **Layer we own:** The workflow (intake, extraction, reviewer queue, sign-off, evidence log), sold as an outcome.
- **Data:** Reviewer corrections and outcomes, held per tenant. Cross-tenant learning is metadata only, with consent.
- **Next capability:** Models tuned on accumulated reviews that need less human checking, then adjacent workflows in the same vertical.

**What a new founder would do to make us obsolete:** Build an end-to-end claims-review product on the cloud owners' models with funded reviewers. We answer by owning the correction data and the buyer's process, and by treating any model as swappable.

**Bundling date, stated in advance:** We expect cloud vendors to bundle generic document extraction within 12–24 months. What remains valuable is the vertical workflow, the correction data and the buyer relationship.

### KILL
- Churn and fraud scoring as an identity. Existing paying accounts are honoured for 6 months, then sold or sunset. The drift monitor survives as a feature.
- The regulated managed-backend line. It folds into the evidence trail.
- Free-tier-only distribution and any model-neutral "ML for firms without a lab" pitch.
- The standalone evaluation product and the cross-cloud serving proxy.

### KEEP
- The team, with ML hires inside the 18 cap.
- Metering and tracing engine (now the decision log), mapping and dialect adapters (document intake), drift and quality measurement.
- Healthcare contacts, multi-tenant hosting experience, the open client library and the free-tier developer base.

### Wedge product
**One workflow for one buyer: claims-notes or prior-authorisation triage, with contract-clause review as the fallback.** It has a reviewer queue, per-document pricing, a guarantee on measured accuracy and an exportable decision log. First release in 6 months from about 9 people.

### First customer
A mid-sized payer or claims administrator reached through our healthcare contacts. Design partners come first: 3 by day 90, with a paid pilot by month 6.

### Funded probe (20% of budget, with exercise trigger)
**Builder service:** a tech-enabled review service for small firms that cannot staff their own review, selling the finished outcome. **Trigger:** 15 paying firms and gross margin above 50% by month 9, after human review cost. No operations hires before then. Otherwise it is closed.

**Open harness (small):** the evaluation harness is open-sourced as a developer channel, with about 1 person.

**Recorded ceiling:** Thesis 1 alone implies a likely acquisition of $20–70M, with roughly 35% acqui-hire risk. The probe is the board's attempt at a higher outcome, and we accept the lower ceiling if it fails.

### 3-year plan
- **Year 1 (2020):** Hire two ML engineers. Run the 90-day moat test, ship in 6 months, reach 3 paid production customers, and decide the probe at month 9.
- **Year 2 (2021):** Reviewer-trained domain models that cut review time. Add a second workflow in the same vertical.
- **Year 3 (2022):** Scale the vertical, or the probe if it cleared. Otherwise plan a sale to an insurance-tech, claims-processing or data vendor.

### Capital need
- Raise about $10M, sized for 24 months, while investors still fund growth. The plan must survive without a second tranche.
- Hold 12 months of cash. Legacy scoring revenue is the bridge.
- If no financing closes by month 6, cut to 8 people on the wedge only. Headcount cap is 18.
- Price per document so that unit economics appear early. Avoid a large GPU bill by using rented, adapted models.

### Kill criteria (board re-vote)
1. By day 90: fewer than 3 design partners or 5,000 labelled reviews, so treat the product as a feature.
2. No financing closed by month 6, or cash under 6 months.
3. Model-assisted review does not cut reviewer time by 30% at equal or better accuracy in 3 of 5 pilots.
4. Fewer than 3 paying production customers by month 12.
5. We cannot hire two ML engineers by month 4.
6. A cloud or platform owner ships equivalent document review and our pilots move to it.
7. Probe misses its trigger by month 9 (15 firms, margin above 50%).

### Org changes
- **Dr. Lena Okafor** owns model quality and adaptation.
- **Dev Anand Rao** owns the ML hires and architecture.
- **Priya Nair** owns the 6-month ship date and the no-rewrite rule.
- **Jonah Reyes** owns the wedge and design partners.
- **Hana Kowalski** owns the decision log and evidence trail.
- **Dr. Kofi Mensah** owns the 90-day moat test and error-rate measurement.
- **Carmen Ortiz** owns design-partner sales and the legacy scoring sale.
- **Arjun Mehta** owns the raise and cash floor.
- **Dr. Elise Laurent** owns the probe's unit economics.
- **Leo Mbeki** owns the open harness and developer channel.
- **Yuki Harada** continues the capability scan.

### Dissent log
- **Victor Hale:** dissents that this is a third return to healthcare, a fifth measurement-flavoured identity, and that robustness is unproven. Accepted as standing risks. Kill criteria 1, 3 and 7 are his.
- **Dr. Elise Laurent:** wanted the builder service as the lead. Overruled on margin and working-capital risk, but the probe is funded.
- **Hana Kowalski:** believes serving and runtime is the unavoidable layer. Overruled as a likely cloud feature.
- **Leo Mbeki:** wanted open-source distribution to lead. Accommodated as a capped channel.
- **Carmen Ortiz:** wanted to sell on privacy and audit mandates. Overruled: the wedge must pay on labour savings alone.
- **Samuel Brandt:** warned that cloud owners hold the models and will bundle. Accepted. Kill criterion 6 is his.
- **Arjun Mehta:** uneasy about services margins. Accommodated through the 20% cap and the cash floor.
