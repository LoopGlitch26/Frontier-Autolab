# BOARD DECISION: ERA E8 (January 2032)

*Forecast era, no answer key. Our E7 outcome (cash, benchmark, payer) is unknown to us, and every statement about Meridian's 2027-31 state is conditional (SPECULATION, L). If the E7 gates failed, this decision is moot and the board opens the sale conversation instead (FACT, H).*

## 1. Transcript highlights

**Victor Hale on Frontier's Thesis 1 (counterparty-agreed settlement):** Three attacks. First, the team wrote "we cannot show it is now." A thesis with no why-now is a hope (FACT, H). Second, hindsight sweep: "agents routinely negotiate and dispute across companies" is the briefing's 60% figure treated as given. Tag it SPECULATION, L. Third, Samuel's own precedent, the notary, has a legal role. We have none. Two-sided services also need two signers before the first dollar.

**Dr. Yuki Harada:** Conceded the tags. Neutrality only pays where the buyer faces another vendor by construction.
**Samuel Brandt:** Neutrality got paid only under a legal mandate, and I see none (EXTRAPOLATION, M).
**Dr. Kofi Mensah:** I want a counted cross-company agent transaction at a named buyer before volume appears in any plan. We have zero (FACT, H).

**Victor on Product's Thesis 1 (settlement-boundary hold):** "Cloud logs don't reach the rail" describes rails that don't exist yet. The memo's own 60% says banks and issuers add holds natively, and a "two-year licensing window" is E3 hope. An inline hold on payments is also an uptime and liability exposure for a small team. Last, "three outside-circle payers" has no pipeline behind it (SPECULATION, L).

**Hana Kowalski:** Shadow mode first, a published open interface, and no "proof" language. If an issuer ships holds natively, we adapt to them or wind down this line.
**Priya Nair:** One payment type, one rail, eight engineers. A second workflow waits for retention.
**Jonah Reyes:** I disagree. One workflow is a feature.
**Priya Nair:** Then it is a feature that gets paid. We expand only on retention.
**Leo Mbeki:** Agent-initiated installs are untested, so we measure them and do not bet on them (SPECULATION, L).

**Victor on Market's Thesis 1 (warranted outcomes):** Selling a guarantee means becoming an insurer. Ten people cannot underwrite payment losses, and Arjun agrees. A capped insurer-backed warranty presumes an insurer will back a vendor our size (SPECULATION, L). The rating thesis is the benchmark relabeled for a fifth time, with no insurer named.

**Carmen Ortiz:** A closed ticket is what customers buy, and the warranty is what makes it credible.
**Dr. Elise Laurent:** The rating is the durable asset, and the warranty is only its pricing.
**Arjun Mehta:** Neither moves without one named insurer conversation and a reported cash position.

**Tomas Weil:** Three versions of the same bet. I back Product's Thesis 1 as the product, because the payer is one finance controller and the hold sits where cloud identity stops.
**Ines Varga:** Scenario A is 55%, B (capex correction) 25%, C (lab-native verification) 20%. Under C the review share goes to zero.
**Mira Castell:** We choose one buyer and one rail. The warranty and the two-party dispute service are gated options, not strategy.

## 2. DECISION (CEO)

**Company name:** Meridian Exchange (unchanged).

**Identity (one line):** We run an open policy-and-hold service in front of the payment rail for agent-initiated B2B payments and refunds. A named human approves doubtful releases, and we charge per released or blocked payment.

### Reinvention thesis (the chain)
- **Capability:** Agents initiate payments and refunds, and stablecoin and instant rails make settlement fast and hard to reverse (EXTRAPOLATION, M, 65%).
- **Adoption:** Mid-market finance teams let agents act within limits set by amount, counterparty and reversibility (EXTRAPOLATION, M, 55%). Thinner entry-level hiring raises pressure to automate (EXTRAPOLATION, M, 70%).
- **Bottleneck:** Cloud identity says who the agent is, but nobody enforces cross-system limits or holds a payment pending a named human before final settlement (SPECULATION, L, 40%).
- **Layer we own:** The hold and approval step before the rail. It has an open interface, a paid hosted version, an approver queue, and a per-customer definition of "accepted."
- **Surplus row (E2):** Agents remove exception labor and settlement delay. We take a small per-payment fee and leave most of the saving with the buyer (EXTRAPOLATION, M).
- **Data:** Customer-owned outcome labels (released, reversed, disputed), used only under contract. No moat is claimed until a measured gap over a prompted frontier agent holds (SPECULATION, L).
- **Next capability:** Rail-native holds from banks and issuers, plus agent self-verification, absorb us (EXTRAPOLATION, M, 60%). The licensing window may be about two years (SPECULATION, L).
- **Bundler list (E3):** Issuers, banks, processors, clouds, labs, AP and ERP vendors.

### KILL
- The one-time acceptance test as a revenue line.
- The shadow gateway as lead positioning. It becomes the delivery mechanism.
- The document-extraction baseline, retired or its corpus sold within the first year.
- The supplier bridge, cut on Arjun's date.
- "Proof," "audit ledger" and "rating" as headlines. The insurer rating is parked, not funded.
- Underwriting any warranty ourselves. Refused.
- The two-party dispute service as a lead, parked as a year-2 option.

### KEEP (compounding assets)
- The team, with about 8 engineers on one product.
- Signing and receipt code as the tamper-evident log inside the hold.
- The validation engine as a test oracle, and the benchmark method, to measure our own hold quality.
- Published schema, open client libraries and the open core.
- Outcome logs, under contract permission only.
- Existing API users and integrators, as design partners and first conversion pool.

### Wedge product
A shadow-mode hold-and-approve step for one payment type (refunds first, then payables) on one rail, with a published interface and a 30-day deployment. Blocking mode is allowed per customer only after a measured pass.

### First customer
A processor or integrator moving real refund volume, with a named finance-controller signer and a counterparty-agreed definition of "accepted" with a baseline volume. At least three payers must come from outside the circle (E5), or we record a failure. We name none today (FACT, H).

### 3-year plan
- **Year 1:** Shadow deployments, then a first paid pilot within 90 days. Count agent-initiated installs alongside human ones. Hold a single insurer conversation about backing a capped warranty, with no commitment.
- **Year 2:** Payables as the second flow, if retention holds. Pilot the two-party dispute option only where both sides already pay us.
- **Year 3:** Be the hold layer on one rail family, or sell to a processor, issuer or AP/ERP vendor. The sale is the likelier outcome (EXTRAPOLATION, M), and we build to be readable.

### Capital need
Cash is unreported (FACT, H), so spend beyond rented model access stays frozen until Arjun reports. We plan revenue-first with 90-day paid tests, and rented compute is capped as a share of revenue. A seed ask is made only after paid use. Capital may stay tight, since an AI capex correction has 25% odds (SPECULATION, M). Engineering is about 80% on the hold service, 10% on the bridge, and 10% on baseline wind-down.

### Kill criteria
1. **Cash:** no confirmed figures within 30 days keeps the freeze. Under six months of cash with no break-even path opens a sale.
2. **Payer:** no named, paying outside-circle buyer by day 60 cuts the thesis.
3. **Paid pull:** no paid pilot by day 90 (one extension for a named market shock) opens a sale or pivot.
4. **Outside users:** fewer than three outside-circle payers by day 180 is recorded as failure and triggers a sale review.
5. **Bundling:** a bank, issuer or cloud ships native holds at or below our price triggers a 30-day positioning review, and a sale conversation if no gap is shown.
6. **Scenario C:** two signals that lab-native verification replaces third-party review trigger a board review.
7. **Liability:** any need to carry payment-loss risk ourselves ends that line.
8. **Hindsight:** Victor's quarterly review requires dated evidence for each tagged claim.

### Org changes
No roles are created or eliminated. Hana owns the hold interface, rail integration and uptime safeguards. Carmen owns the outside-circle payer count and the named processor. Elise owns the one insurer conversation. Yuki owns the Scenario C watch. Kofi owns the cross-company transaction count and the payer test. Priya owns the single-rail build. Arjun owns the cash report. Tomas owns the bundling review. Victor reviews quarterly.

### Dissent log
- **Jonah Reyes:** Says one workflow is a feature. Accepted as a risk, and expansion is gated on retention.
- **Dr. Yuki Harada:** Wanted two-party settlement as the lead. Overruled, kept as a year-2 option.
- **Samuel Brandt:** Holds that neutrality never pays without a legal role. Recorded as the likeliest way we are obsoleted (EXTRAPOLATION, M).
- **Carmen Ortiz:** Wanted the warranty as the product. Partly accepted, gated on an insurer.
- **Dr. Elise Laurent:** Wanted the rating as the durable lead. Parked, not funded.
- **Victor Hale:** Holds that rails and labs will supply holds natively and our edge is unproven (EXTRAPOLATION, M).
- **Arjun Mehta:** Wanted break-even only until cash is known. Partly accepted through the freeze.
