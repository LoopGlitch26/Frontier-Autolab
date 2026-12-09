# BOARD DECISION: ERA E5 (January 1, 2014)

## 1. Transcript highlights

**Victor Hale (Red Team), on Frontier Research's Thesis 1 (developer API for moving and verifying business documents):** Three attacks. First, zero customers, zero developer relationships and no confirmed cash. "Ten named developers" is a target, not a pipeline. Second, hype check: Twilio and Stripe are real, but they solve problems every developer has. Not every developer has an EDI problem. This may be a niche among suppliers, which is where SPS-type vendors already sit. Third, Parse going to a platform owner is evidence that this layer gets bought or bundled, not that a small firm keeps it.

**Samuel Brandt:** Fair on the niche. My defense of the pattern is narrower. Our E4 loss was putting 25% on the layer and 65% on the customer we knew. Both API firms were public before this date, so naming them is not leakage. But I accept that they prove the model, not our market.

**Dr. Yuki Harada:** The market is unmeasured. A free tier is the cheapest way to measure it.

**Hale, on Product's Thesis 1 (developer data API for messy business and health records):** Two flags. "Hosting trust has largely resolved" and "developers adopt services in minutes" read as settled generalizations. Tag them hypotheses. And pairing the API with health data brings back the 2003 healthcare kit, which failed on a slipping date.

**Hana Kowalski:** The difference is a rule I have read: the HIPAA omnibus rule makes hosts directly liable from September 23. That is a dated, enforced provision. But I concede that cloud vendors may add compliance offerings, and a horizontal mapping API shrinks as formats converge.

**Jonah Reyes:** Then we do not build both. One endpoint, one format family, 90 days.

**Priya Nair:** I accept one product at a majority share. The 25% split shipped nothing.

**Hale, on Market & Capital's Thesis 1 (card-bought ingestion API):** This is the same product as the other two, and the plan has no one who has ever sold to a developer. Elise's "margin migrates to the developer-facing API" is a retrospective generalization. Arjun cannot tell us cash. We could ship a free tier and have no runway to learn from it.

**Dr. Elise Laurent:** Tagged as a hypothesis. The evidence cuts both ways, and I said so.

**Arjun Mehta:** My condition is unchanged. No hosting spend beyond the free-tier minimum until I report cash, and the first paid usage must appear in 90 days or we open a sale conversation.

**Hale, on Thesis 2 alternatives (sovereign verification, regulated hosting, one-retailer compliance):** Sovereign verification is the proof primitive for a fourth time, with a fear and not a budget. The one-retailer service is mandated demand again, rented to the mandator's vendors four times now. I will not oppose it as a capped bridge, but not as a strategy.

**Dr. Kofi Mensah:** I withdraw the proof test as a product. I keep one measurement question for the API: what share of developer failures are format errors we could have caught.

**Ines Varga:** Scenario B (seed money tightens) is 30%. If it lands, the free tier is a cost with no revenue. The 90-day paid gate protects us.

**Tomas Weil:** Last two eras we named the interface and sold beside it. This time the developer is our direct user. The risk is no longer the layer but distribution. We have none.

**Dr. Lena Okafor:** Neural methods are a moderate-confidence curve and low-confidence business. Watch item with a dated check, not a wedge.

**Mira Castell:** We become a developer tools company. One product, majority share, dated gates.

## 2. DECISION (CEO)

**Company name:** Meridian Exchange (unchanged; the name is kept as a brand with some recognition among integrators and suppliers, and is reviewed if the developer pitch needs a new one)

**Identity (one line):** We sell a self-serve API that turns messy partner business files into clean structured data for developers building commerce and marketplace software.

### Reinvention thesis (the chain)
- **Capability:** Rented cloud is cheap and standard, and mobile apps and app stores let small teams ship to large audiences. API firms selling by card with a free tier are public. (Established, high confidence for infrastructure; moderate for the API pattern.)
- **Adoption:** Developers building commerce and marketplace apps adopt whatever integrates in an afternoon, and need to ingest partner formats such as EDI, spreadsheets and supplier feeds. (Extrapolation, moderate to low confidence. Hypothesis: that this pain is wide enough to pay. Our largest unknown.)
- **Bottleneck:** Parsing and normalizing third-party business formats is slow work developers dislike and mis-estimate.
- **Layer we own:** The developer-facing ingestion API: file in, validated JSON out, for one format family first, with signing and receipts as optional features and not the pitch.
- **Surplus row (E2 lesson):** The API releases developer time. We capture a usage fee and keep most of the savings with the developer through a free tier and low metered pricing.
- **Data:** Format variants, error cases and mapping corrections across developers. Compounds only if captured from day one. Hypothesis until usage is real.
- **Next capability:** Learned mapping, where statistical models trained on our own accumulated corrections propose conversions. Speculation, low confidence, unfunded. Dated tripwire: quarterly check whether pretrained models or open tooling are released outside the large labs (Victor tags this claim).
- **Bundler list (E3 lesson):** SPS, GXS, IBM, the retailers' own portals, and the cloud platform vendors. Estimated bolt-on time 12-24 months. Our defense is neutrality across platforms and speed, both unproven.

### KILL
- The supplier evidence locker as a lead product (kept only as a capped bridge, below).
- The 10% legacy client; wind-down on its set date.
- "Proof" and "evidence" as a headline or a standalone product, retired after four eras without a paying buyer.
- The 25% hedge model. No split team.
- Sovereign-hosting verification and the broader regulated-hosting thesis as funded work.
- Any hosted capacity spend before Arjun's numbers.

### KEEP (compounding assets)
- The team of 16, with about 70% of engineering on the API and about a third of that on operations and security.
- The mapping engine and curated format library, now the product core.
- The signing and receipt code, as an optional feature.
- The published schema and integrator contacts.
- Delivery and error logs, as seed data for format variants.
- The existing hosted service, which becomes our first internal customer of the API.
- Supplier relationships, as a first pool of testers and design partners.

### Wedge product
One endpoint: a spreadsheet or one retailer-format file in, validated structured JSON out, for a single format family. Free tier, usage pricing by card, public docs, open client libraries and a sample app. No sales calls. Thin version live in 90 days.

### First customer
Developers at small commerce and marketplace startups, recruited personally by Leo, plus integrators and suppliers we already know. No developer relationship exists today and no signed customer. We claim none.

### 3-year plan
- **Year 1:** Arjun delivers cash, burn and revenue within 30 days. Ship the thin endpoint in 90 days on minimal rented capacity. Count named developers with shipped integrations, not signups. Run a capped supplier bridge (below) for cash.
- **Year 2:** If paid usage grows, add outbound documents and a second format family. If format convergence erodes pull, move to connectors and learned mapping if the tripwire has fired.
- **Year 3:** Either become the default ingestion API for commerce developers, or sell to a platform or EDI vendor. Acquisition is the likelier exit, and we build to be readable.

### Capital need
No raise is assumed. Planning assumption: under a year of runway and a thin bridge, with no confirmed figures. If paid usage appears by day 90, a small seed is a reasonable ask, and Arjun prepares materials in parallel, but we do not plan on it. Engineering: about 70% on the API, 20% on the capped supplier bridge and existing customers, 10% on legacy wind-down until its date. Under six months of cash with no break-even path triggers a sale conversation.

**Capped bridge:** Carmen keeps a narrow supplier-compliance offer to existing suppliers only, with no new build, as cash while the API proves out. It is not a strategy, and it is cut when the API covers costs.

### Kill criteria
1. **Cash:** no confirmed figures in 30 days freezes spend beyond the free-tier minimum. Under six months of cash with no break-even path opens a sale.
2. **Pull:** fewer than ten named developers with shipped integrations by day 120, or no paid conversion by day 90, cuts the API allocation and opens a sale or pivot conversation.
3. **Niche check:** if fewer than a third of developer signups come from outside the supplier and integrator circle, we treat the market as a niche served by incumbents.
4. **Bundling:** if a platform, EDI vendor or retailer portal announces equivalent ingestion at or below our price, a positioning review is held within 30 days.
5. **Macro:** if seed money visibly tightens (Ines's indicators: yields, seed round counts) before paid usage, move to break-even only.
6. **Neural tripwire:** if pretrained models or open tooling appear outside the large labs, convert 10% of engineering to a learned-mapping test.
7. **Hindsight and gap review:** Victor's quarterly review must find dated evidence behind every next-capability claim and every "settled" generalization tagged as a hypothesis, or the board revisits.

### Org changes
- Priya Nair leads one API team, with a third on operations and security.
- Jonah Reyes owns the endpoint and the free-tier funnel.
- Leo Mbeki owns developer recruitment and the named-integration count.
- Carmen Ortiz owns the capped supplier bridge and the bundler list.
- Arjun Mehta owns the 30-day cash update, seed materials and approval of capacity.
- Hana Kowalski owns security, the signing feature, and the HIPAA omnibus reading, as a possible later vertical only.
- Dr. Kofi Mensah owns the format-error measurement and the niche check.
- Tomas Weil owns the distribution review and a twelve-month check on bundling.
- Victor Hale reviews kill criteria quarterly. No roles created or eliminated.

### Dissent log
- **Victor Hale:** Holds that this layer is likely bought or bundled before we build references, and that the problem may be a supplier niche. Recorded as the likeliest way we are obsoleted.
- **Arjun Mehta:** Wanted break-even only until cash is known. Partly accepted: spend is gated on his numbers.
- **Hana Kowalski and Jonah Reyes:** Hana wanted the regulated-health pairing for a reason to pay. Overruled for now to avoid recreating the healthcare kit; it is a possible vertical if pull appears there.
- **Ines Varga:** Argued scenario B (30%) makes a free tier a cost with no revenue. Accepted in the 90-day paid gate and kill criterion 5.
- **Dr. Yuki Harada:** Wanted neural methods as a wedge. Overruled; watch item with a tripwire.
- **Carmen Ortiz:** Wanted to keep the supplier service as a larger cash source. Partly accepted as a capped bridge.
- **Dr. Elise Laurent and Samuel Brandt:** Noted that their generalizations are hypotheses and that platform-owner purchases cut both ways. Accepted.
