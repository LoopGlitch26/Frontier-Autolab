# BOARD DECISION: ERA E4 (January 1, 2008)

## 1. Transcript highlights

**Victor Hale (Red Team), on Frontier Research's Thesis 1 (hosted sync and mapping API for phone developers):** Three attacks. First, the wedge has no customer and no developer relationship. "200 signups by month four" is a hope, not a pipeline. Second, hype check: the iPhone kit is a promise for February, not a shipped product, and "standard back end for apps that touch business data" is a vision row. Third, the defensibility line is honest but fatal: Apple, Google or Amazon can add sync inside the 12-24 months our own playbook predicts. We would be building a feature for the platform owner.

**Dr. Yuki Harada:** All fair. My answer is that the tooling is empty today and the cost of testing is low. But I accept it cannot be the whole company.

**Leo Mbeki:** The cross-platform position is the defense. A developer on two phones does not want two vendors' sync. I would add that last era I overstated "developers decide." This time the evidence is a dated SDK and a stated alliance, not a slogan.

**Hale:** A stated alliance is not shipped devices. And you are still the hosted layer beside the app, not the interface.

**Hale, on Product's Thesis 1 (hosted signed-receipt and audit API):** This is the 1996 receipt and the 2002 audit log again, third time renamed. Nobody has paid for proof as a product in two eras. Hindsight check: Hana's "who touched what, provably moves to the hosted layer" reads as a generalization with no support in the briefing. And "10-20 outside developers recruited by Leo" is a number with no named person behind it.

**Hana Kowalski:** The claim is mine and it is a hypothesis. The only evidence in the briefing is two data-loss incidents, which show fear, not budget.

**Dr. Kofi Mensah:** Which is why I keep the test: someone pays for the measurement itself, in writing. Last time the buyer was a regulator who did not enforce. Now it is the customer's own risk officer after a loss.

**Ines Varga:** A breach fear is a mood, not a budget, and in my scenario B the money disappears.

**Hale, on Market & Capital's Thesis 1 (hosted supplier evidence locker):** This is the only thesis with a first customer, and that is exactly why I distrust it. Mandated demand is rented, and here the mandator is a retailer, not a regulator. Nothing in the briefing says retailers will require anything from suppliers, only that recalls happened. Second, Carmen said suppliers buy "pass the audit," but no audit requirement is cited. Third, the named bundlers are the retailers' own portals and the large EDI vendors, who bolted on Internet delivery in 12-24 months last time. Fourth, Arjun admits we have no cash number. We are about to run a service with uptime obligations for a firm that cannot see its own runway.

**Carmen Ortiz:** I will not claim a pipeline. I can name candidates and I can get a written yes or no. A small monthly fee from five suppliers inside 90 days is a test I can run.

**Arjun Mehta:** And I will not sign off on hosting we operate until I have the numbers. Renting capacity by the hour is the first time we can avoid buying servers, which is what makes this affordable at all.

**Dr. Elise Laurent:** I'd add that recurring revenue is what an acquirer pays for in a credit squeeze. That is an argument, not a fact, and I tag it moderate.

**Hale (hindsight sweep):** Three sentences flagged. Elise's "the delivery model is where margin moves" reads as a retrospective generalization, so test it, do not assume it. Samuel's "value goes to whoever stands between the cheap resource and the user" is the same family. And Leo's "builders need back-end services they don't want to run" is stated as settled. Tag all three as hypotheses.

**Samuel Brandt:** Accepted. I would add one thing: the pattern fooled us twice because we named the interface and then sold beside it. The test this time is whether any of our revenue sits in the customer's own workflow.

**Tomas Weil:** The twelve-month revisit was supposed to answer that. My honest answer is that the supplier's daily workflow is the nearest thing we have to an interface we can reach. The phone and the hosted platforms are owned by companies with billions, and we have no relationship with any developer. So we take the supplier workflow as the wedge and spend a bounded slice on the developer side to learn whether it pulls.

**Priya Nair:** Operations is the real risk. I would not ship before a third of the team is on security and uptime.

**Dr. Lena Okafor:** The curve I trust is metered infrastructure cost, high confidence. Whether business buyers trust hosted services is low. Whether credit stress reaches IT budgets is moderate and unresolved.

**Mira Castell:** Then we become a hosted service, but we pick the customer we can actually reach. We start with suppliers, put a real slice on the developer interface, and tie every dollar to a date.

## 2. DECISION (CEO)

**Company name:** Meridian Exchange (unchanged; the name now describes a hosted service for records that move between firms)

**Identity (one line):** We run a hosted evidence service that turns a supplier's documents into signed, receipted, buyer-ready records, and we test whether the same records can serve developers on the newly opening platforms.

### Reinvention thesis (the chain)
- **Capability:** Rentable, metered storage and compute (S3 and the EC2 beta, with SimpleDB added in December) remove the need to buy servers. Phone platforms are opening to outside developers, with the iPhone kit promised for February. (Established fact for the infrastructure, high confidence. Business trust in hosted services is unproven, low confidence.)
- **Adoption:** Small suppliers with no IT staff buy monthly services they can start without installation, after the card-data loss at a large retailer and the pet-food and toy recalls. (Extrapolation, moderate to low confidence. No audit rule has been read and no buyer demand is in writing.)
- **Bottleneck:** Suppliers cannot assemble records of origin, test results and data handling that buyers will accept, and have no staff to try.
- **Layer we own:** The supplier-side hosted record, sitting in the supplier's own workflow. It ingests existing documents with our mapping engine, signs and receipts them, and shares them with any buyer the supplier names. A bounded slice of engineering builds the same record as an API for developers.
- **Surplus row (E2 lesson):** Cheaper hosting releases savings to suppliers and, through lower cost of audit, to buyers. We price at a low monthly fee so the supplier keeps most of it.
- **Data:** Buyer requirement variants, document histories and receipts across tenants. Compounds only if captured from day one. Hypothesis until someone pays.
- **Next capability:** A permissioned record that buyers query across many suppliers, and a developer API for signed records. Speculation, low confidence, not funded beyond the slice below. Victor tags these as next-capability claims.
- **Bundler list (E3 lesson):** retailers' own supplier portals, the large EDI vendors, and the hosted platform vendors. Estimated bolt-on time 12-24 months. The wedge must hold after that, and our defense is neutrality across buyers, which a single retailer's portal cannot offer.

### KILL
- The healthcare conversion kit and its pilots, as funded work.
- Per-vendor component licensing as the core revenue model.
- The 15% horizontal-engine hedge as a standalone product.
- The legacy client in support-only mode: a wind-down date is set, with migration offered to the hosted service.
- Any plan to run hosted operations before Arjun's cash numbers are in.
- Funded work on a developer-community or reputation product beyond the slice below.

### KEEP (compounding assets)
- The team of 16, with engineers moving to one hosted-service team.
- The mapping engine and curated format library, now the ingestion layer.
- The signing and receipt code and audit core, treated as a licensing window and not a moat.
- The published schema and integrator contacts.
- Retailer and supplier relationships, now the first customers and not only introductions.
- The delivery and error logs, kept and cleaned as seed data.

### Wedge product
A hosted supplier "evidence locker": a subscription service that turns existing EDI records and spreadsheets into a signed, receipted package a buyer will accept, at a low monthly fee, with no installation.

### First customer
Five to ten small apparel and consumer-goods suppliers from our existing base, introduced by Carmen through retailer-side contacts. No signed customer exists today, and we do not claim one. The developer slice has no customer and no relationship at all, and we say so.

### 3-year plan
- **Year 1:** Arjun delivers cash, burn and revenue before hiring or buying capacity. Ship a prototype in 90 days, run it on rented capacity, and sign the first paying suppliers. Read the actual card-security and traceability requirements before any claim about them. Put a third of the team on operations and security. Spend about 25% of engineering on a developer API prototype, gated by the SDK terms and by real signups.
- **Year 2:** If suppliers pay, widen to the buyers they name and add a second document class. If developers pull, raise that share. If neither, sell.
- **Year 3:** Either become the neutral evidence record between suppliers and buyers, or sell the service, data and team to an EDI vendor, a hosted platform or a retailer-side provider. Acquisition is the likelier exit. We build to be readable: clean accounts, recurring revenue, documented systems.

### Capital need
No raise is assumed. Planning assumption: under a year of runway and a thin bridge, with no confirmed figures. Engineering allocation: 65% on the supplier evidence service, 25% on the developer API prototype, 10% on sustaining the legacy client until its wind-down date. About a third of total engineering effort is ops and security work inside these shares. Capacity is rented by usage and approved only after Arjun's numbers. Under six months of cash with no path to break-even triggers a sale conversation.

### Kill criteria
1. **Cash:** no confirmed runway and revenue figure within 30 days freezes all hosting spend. Under six months of cash with no break-even path opens a sale or wind-down.
2. **Suppliers pay:** fewer than three suppliers paying monthly, in writing, by day 90 cuts the supplier allocation and moves the bet to the developer slice or a sale.
3. **Proof pays:** if no buyer pays for the evidence itself by month nine, we treat it as a feature and sell.
4. **Developer pull:** if the SDK terms do not permit our model by March, or fewer than 200 developer signups by month four, the developer slice is cut and its engineers move to the supplier service.
5. **Bundling:** if a retailer portal, a large EDI vendor or a platform vendor announces equivalent evidence features at or below our price, a positioning review is held within 30 days.
6. **Credit:** if two or more paying suppliers cancel citing budget, we treat scenario B as live and move to cost-cutting only.
7. **Hindsight and gap review:** Victor's quarterly review must find that some revenue sits in the customer's own workflow and that every next-capability claim has dated evidence, or the board revisits the thesis.

### Org changes
- Priya Nair leads one hosted-service team, with a third of its engineers on operations and security.
- Jonah Reyes owns the supplier evidence locker and its first paying customers.
- Carmen Ortiz owns the 90-day supplier test and the named-bundler list.
- Arjun Mehta owns the cash, burn and revenue update, due within 30 days, and approval of rented capacity.
- Hana Kowalski owns the signing and audit core on the hosted platform, the security review, and reading the card-data and traceability requirements.
- Leo Mbeki owns the developer API prototype and the signup count.
- Dr. Kofi Mensah owns the "buyer pays for the proof" test with dated thresholds.
- Tomas Weil owns the check that revenue sits in the customer's workflow, and the twelve-month interface revisit.
- Victor Hale reviews kill criteria quarterly and tags hypotheses and next-capability claims. No roles created or eliminated.

### Dissent log
- **Victor Hale:** Does not accept that a trust or evidence layer is durable for a firm our size, and holds this is the third renaming of one primitive. He recorded that platform owners and retailer portals will bundle it faster than we build references, and that this is the likeliest way we are obsoleted.
- **Arjun Mehta:** Wanted no hosted operations until the numbers exist and a break-even-only plan. Partly accepted: capacity is approved only after his update, and the plan is revenue-based.
- **Ines Varga:** Argued a breach fear is a mood, not a budget, and that scenario B makes both theses fail. Overruled on direction, accepted in kill criterion 6.
- **Dr. Elise Laurent:** Wanted hosted delivery as the whole bet for recurring revenue. Partly accepted: it is the main bet, with a bounded developer slice.
- **Dr. Yuki Harada and Leo Mbeki:** Wanted the developer API as the primary thesis. Overruled: no developer relationship exists. Partly accepted with the 25% slice and a March gate.
- **Carmen Ortiz and Jonah Reyes:** Carmen wanted to sell the outcome ("pass the audit") and not the platform. Accepted in the wedge framing. Jonah wanted a user who pulls before the healthcare work is killed. Accepted: the 90-day gate applies.
- **Samuel Brandt:** Warned that we again sell next to the value. Accepted: the test is whether revenue sits in the customer's workflow.
- **Tomas Weil:** Recorded that the phone and the hosted platforms are still not ours. Accepted, with the supplier-workflow position and the developer slice as the exposure plan.
