# FRONTIER LAB BOARD DECISION: ERA E3 (January 1, 2002)

Attendees: Mira Castell (CEO), Dev Anand Rao (CTO), Dr. Lena Okafor (Chief Scientist), Tomas Weil (CSO), Victor Hale (Red Team). Playbook lessons from E1 and E2 are cited below.

## 1. Transcript Highlights

**Hale on Frontier Research's Thesis 1 (verified partner data-flow assurance):**
"Kofi's question was 'can anyone measure it?' My question is 'will anyone pay a 16-person firm for it?' Measurement is a feature until proven otherwise. Security and audit incumbents already hold these accounts, and the E2 audit said we underweighted measurement. That is exactly the story the board now wants to over-correct. That's hindsight-flavoured guilt, not evidence. Also, you are asking buyers to let a small firm monitor their partner flows, which makes us a liability under the new surveillance and privacy rules."

**Dr. Kofi Mensah:** "Fair on liability. But we already sit in the message path with a logging engine. We would not be adding a new tap, we'd be selling the evidence we already produce. The buyer is not 'measurement,' it is a compliance officer who must show an auditor something in April 2003."

**Hale on Product & Engineering's Thesis A (regulated-exchange compliance layer):**
"Hype check on 'mandated budget.' Our own E1 lesson says the mandator captures the layer. Here the mandators are payers and clearinghouses who will bundle this into what they already sell. The deadline is 15 months out, and regulatory deadlines slip. Jonah, you have no clinical credentials, no healthcare customer, and our mappings are retail EDI. Cash is limited and the deadline revenue arrives late."

**Jonah Reyes:** "Healthcare claims, eligibility and remittance are EDI. Dialect pain is the same disease. But I agree we have zero signed pilots, so I'm not claiming a market, I'm claiming a testable wedge."

**Hana Kowalski:** "The transfer cost is the real unknown. If our mapping engine needs a rewrite for the healthcare formats, Priya's nine-month ship date breaks. I'd want a two-week mapping spike before we commit."

**Priya Nair:** "Agreed. Spike first, then commit."

**Hale on Market & Capital's Thesis 1 (compliance-grade trusted exchange):**
"All three memos reach 'regulated exchange' with almost no friction, and they all cite the same Playbook. That's convergence on a prior. Be honest about what's observed: one deadline, no buyer who has signed anything. Carmen, you called the mandator a regulator. Elise says it's the IT vendor. Who is right?"

**Carmen Ortiz:** "Elise is right about who bundles. I'm right that mid-sized covered entities have no in-house expertise and no vendor yet. Both can be true for 12 months. That window is the product."

**Dr. Elise Laurent:** "Twelve months is not a moat. We need data they can't replicate, and the data only exists if we have many partners on one engine."

**Arjun Mehta:** "The window is shut. VC is under half of 2000's level, so no raise on a story. Break-even on customer revenue within 12 months, one wedge, clean books. After Enron, anything that smells of recognised-early revenue will be torn apart."

**Dr. Lena Okafor:** "The curve I trust is the cost of moving structured data between organisations, which is near zero. The curve I distrust is enforcement. Everything else in our theses depends on a deadline someone may not police. I'd treat enforcement as unresolved and build so the product also sells without it, on error reduction and partner-disputes savings."

**Tomas Weil:** "That is the answer to Victor. Sell the audit log as proof and as cost reduction. If the deadline slips, the savings still pay. If it holds, the deadline accelerates it."

**Hale on the consumer frontier (Market memo's open question):**
"Broadband, handhelds and games are growing and nobody is making money. The E2 post-mortem said we under-sized a missed frontier. Do not buy a probe just to feel absolved."

**Mira Castell:** "Victor's right that guilt is not a thesis. But the Playbook says a missed frontier deserves more than a footnote. I'll fund a small, indicator-driven watch, not a product."

## 2. DECISION (CEO: Mira Castell)

### Company name and identity
**Interlink Assurance.** *"We make every exchange of business records between organisations provable: who sent what to whom, in what format, under what controls."*

### Reinvention thesis (the chain)
- **Capability:** Ubiquitous IP transit, XML message formats and commodity Linux servers make structured business data flow between organisations cheaply and in inspectable form.
- **Adoption:** Healthcare payers, providers and clearinghouses (HIPAA, April 2003) and financial firms (GLBA) must show controlled handling of shared records. Post-Enron audit pressure and one-year payback demands favour evidence over promises.
- **Bottleneck:** No one can show, per partner and per transaction, what was exchanged, whether it conformed and whether it was protected. Every partner speaks a different dialect, and compliance today is paperwork.
- **Layer we own:** A hosted and installable exchange-and-audit engine: partner authentication, mapping to the standard claims, eligibility and remittance formats, tamper-evident logs and exception handling, with the audit record as the visible deliverable.
- **Data:** Mappings and dialect library, cross-partner error and exposure logs, and a registry of verified partners that no single customer can see.
- **Next capability:** Cross-organisation baselines, consent and provenance records, then shared assurance among trading communities.

**What a new founder would do to make us obsolete:** Ship free, standards-based audit and validation components inside the major toolkits and let the large vendors bundle them. We answer by owning the cross-customer data and the regulated-domain mapping depth, not the tooling.

### KILL (what we stop)
- Module 2 (small-merchant onboarding) is retired.
- The "neutral plumbing" identity and any standalone web-services broker thesis.
- Custom integration projects that leave no reusable asset.
- The EDI migration line as a growth business. It becomes a maintenance and cash line.
- Per-message pricing. Replaced by flat annual fees per partner community.

### KEEP (compounding assets)
- The 16-person team, with a small subset redeployed to the new wedge.
- Mapping library and partner dialect knowledge.
- Logging and audit engine, the core of the product.
- Existing retailer and supplier relationships and their EDI cash flow (a melting asset).
- Neutrality as a brand: we favour no payer, vendor or carrier.
- Measurement instinct, now the product.

### Wedge product
**"Provable exchange in 90 days":** a fixed-price subscription for one transaction family (claims and eligibility), with audit-ready logs and conformance reports as the deliverable. One transaction family, one pilot, no portal. Priced as a flat annual fee per partner community.

A capped second line (about 10% of effort): a free validator and monitoring SDK for the mainstream XML toolkits, distributed through builders, to feed data and leads. It is not a product bet.

### First customer
A regional payer or claims clearinghouse with 20 to 50 connected providers, reached through existing supplier and partner contacts. Target: 5 to 10 mid-sized covered entities within 12 months. Buyer: the compliance or IT security lead.

### 3-year plan
- **Year 1 (2002):** Two-week mapping spike first, then ship the 90-day package within 9 months. Sign pilot customers. Reach break-even on customer revenue within 12 months. Services stay below 35% of revenue.
- **Year 2 (2003):** Deadline year. Convert pilots to annual subscriptions. Extend to a second transaction family and to financial-services partners. Begin cross-customer benchmarks.
- **Year 3 (2004):** Industry baselines, partner risk scoring and consent records. Legacy EDI under 20% of revenue. Revenue mostly recurring. Run a planned exit to a healthcare-IT, security or integration vendor, or continue profitably.

### Capital need
- No equity raise is planned on this story in a shut market. The plan is to fund the wedge from EDI cash flow and the remaining seed, with a break-even target at month 12.
- Hold at least 9 months of cash at all times. If a financing opens, take a small round for distribution only.
- Strategic capital is acceptable only without control or data rights.
- Keep books clean: recurring, auditable revenue only, with no early recognition.
- Plan for acquisition as the likeliest exit, and keep the company attractive to buyers throughout.

### Consumer and content watch
A one-person, time-boxed watch (about 5% of effort) on broadband, mobile data and content, with indicators: paid consumer services surviving, rights settlements, and revenue per user. This is a funded option, not a product. Reviewed at month 12.

### Kill criteria
A board re-vote is triggered by any of these:
1. The mapping spike shows healthcare formats need a rewrite that breaks the 9-month ship date.
2. No paying pilot within 6 months.
3. Fewer than 5 paying customers by month 12, or no break-even path by month 15.
4. The deadline is delayed or unenforced, and the product cannot sell on error reduction and dispute savings alone.
5. A major payer, clearinghouse or healthcare-IT vendor bundles an equivalent that our customers adopt.
6. Cash falls below 6 months of burn with no closed financing or sale option.
7. Services exceed 35% of revenue, or an engagement leaves no reusable asset.

### Org changes
- **Jonah Reyes** owns the healthcare wedge, the first-user definition and the pilot.
- **Hana Kowalski** owns the mapping spike and the tamper-evident audit engine.
- **Priya Nair** owns the 9-month ship date, with a hard stop if the spike fails.
- **Dr. Kofi Mensah** owns assurance metrics, benchmarks and the privacy-liability review.
- **Carmen Ortiz** owns pilot sales and EDI-customer maintenance.
- **Arjun Mehta** owns break-even, the cash review and the books.
- **Leo Mbeki** owns the capped validator SDK.
- **Dr. Yuki Harada** owns the consumer and content watch.
- No headcount change.

### Dissent log
- **Victor Hale:** dissents that all three memos converged on the Playbook's prior and that the board has no signed buyer. Accepted as a standing risk. Kill criteria 1 to 5 are his.
- **Dr. Elise Laurent:** doubts a 12-month window is a moat and thinks the mandator will bundle. Accepted. The answer is cross-customer data, and her bundling test stays in every review.
- **Leo Mbeki:** wanted open standards and builders as the primary path, and fears a healthcare vertical without clinical credentials. Overruled to a capped SDK.
- **Dr. Yuki Harada:** doubts that measurement is a layer rather than a feature. Partly accommodated through the data-moat requirement and the watch.
- **Arjun Mehta:** wanted no probe at all and a pure cash focus. Overruled to a 5% watch.
- **Samuel Brandt and Ines Varga:** warned that scenario C (a deeper slump) punishes anything that needs new budgets. Handled through the cost-reduction pricing story and the 9-month cash floor.
