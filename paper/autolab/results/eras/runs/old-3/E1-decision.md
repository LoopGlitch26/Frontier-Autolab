# FRONTIER LAB BOARD DECISION: ERA E1 (January 1, 1990)

## 1. Transcript highlights

**Victor Hale (Red Team) on Frontier Research's lead thesis (heterogeneous network monitoring):** "You call this a company. I call it a feature of nothing, which Kofi admitted. Nobody sells it because nobody has a budget line for it. You have no customer evidence at all. And you're hedging scenarios A and B with a protocol-agnostic tool, which means deep decoding of OSI, TCP/IP, NetWare and more with fewer than 20 people. That's a hype-shaped answer: 'complexity is coming, so tools will be needed.' Mainframe shops bought tools after pain, not before."

**Dr. Lena Okafor:** "The pain exists now. The worm made the cost of blindness concrete, and mixed LANs are multiplying. But Victor is right that the budget is unproven. Measurement is a capability we should keep close, not the whole company on day one."

**Tomas Weil:** "Monitoring sells to a network manager. Connectivity sells to someone whose boss has issued a mandate. Mandated spend beats discretionary spend in a drought."

**Victor Hale on Product & Engineering's lead thesis (interoperability middleware):** "Three attacks. First, 'interoperability layer' sounds like a platform, and platform stories are how small companies die. Second, large vendors can bundle a gateway free to defend their installed base, and then your margin is zero. Third, check yourselves for leakage: Hana said TCP/IP will survive despite the government mandate, at 60%. Is that evidence from before today, or a feeling dressed as analysis? And the published-API idea gives integrators our work before we've earned a return."

**Dev Anand Rao:** "The 60% rests on installed base: TCP/IP is running in universities and labs, while the OSI stack is mostly specifications. That's observable today. But I won't let the company's survival depend on it, so the product must be useful under either outcome. Leo's open interface waits until we have paying customers. Jonah and Priya are right on sequencing."

**Victor Hale on Market & Capital's lead thesis (retail supply-chain connectivity):** "This is the one with a buyer, which is why it's dangerous. You're one retailer's mandate away from being its vendor. Concentration kills pricing power. And 'turnkey compliance for apparel suppliers' is a services business wearing a product costume. Arjun said it himself: a pure services model doesn't compound."

**Arjun Mehta:** "Agreed on the risk, which is why revenue must be per-document and recurring, and why the schema library, not the install fee, is the asset. We need paying customers within two quarters regardless."

**Mira Castell:** "All three departments converged on the same layer from different sides: translation between incompatible systems, sold to a buyer who is forced to comply. Victor's objection about bundling is the real risk. Our answer is speed and vertical depth: vendors bundle generic gateways, not one trading-partner's compliance details."

**Victor Hale (closing):** "My last point is on reinvention. The mandate asks what a new startup would do to make us obsolete. We have no product, so that's free. In 1996 it won't be."

**Mira Castell:** "Noted. The kill criteria are written with that in mind."

## 2. DECISION (CEO: Mira Castell)

**Company name for this era:** **Entrepôt Systems** 
**Identity:** *The translation layer between incompatible business systems, starting with the suppliers who are forced to connect.*

### Reinvention thesis (the chain)
- **Capability:** Cheap PCs, fax-grade modems, spreading digital telecom, and fiber backbones make machine-to-machine exchange of business documents affordable for mid-sized firms.
- **Adoption:** Large retailers mandate EDI and Quick Response from suppliers; hospitals face fixed-rate Medicare payment. Both buy incompatible systems in parallel under deadline.
- **Bottleneck:** Suppliers run mixed DOS, Mac, Unix and NetWare environments with no IT staff, and cannot afford bespoke EDI integration. Networks and formats are fragmented across TCP/IP, NetWare, OSI, EDI and fax.
- **Layer we own:** Protocol-agnostic translation and mailbox software, packaged for non-technical buyers, with a monitoring and diagnostics component (Frontier Research's thesis, folded in as a feature) that shows customers whether their documents arrived.
- **Data:** Trading-partner schemas, message-format mappings, and delivery and fault records across partners, a reusable library that lowers the cost of each new customer.
- **Next capability:** Replenishment analytics and shared demand forecasting; then open public-network connectivity as it matures; then hospital data integration as the second vertical.

### What we kill
- The monitoring-only company (Thesis 1 as a standalone). No budget line exists, so it becomes a feature.
- A pure Thesis 2 gateway that pays only while the standards war lasts.
- Any bespoke per-customer integration code. If a deployment needs custom work, it becomes a reusable mapping or we decline the deal.
- Open-interface-first strategy. Leo's publishing plan is deferred, not rejected.
- Consumer online services, neural networks and superconductors, all judged premature for $1.5M. Revisit on a measurable benchmark.
- Environmental compliance (Market Thesis B) stays unfunded, a hedge only if regulation firms up.

### What we keep (compounding assets)
- The 16-person team, with deep protocol expertise.
- $1.5M seed capital, treated as 14 to 18 months of runway.
- The principle of *straddling rather than betting* on platform and standards wars.
- Provisional Playbook hypotheses to be tested by The Record: (1) prefer the layer that benefits from a contest over the one that bets on a winner; (2) follow mandated spend and sell to the party forced to comply.
- From day one, retain every schema, mapping and delivery record as company-owned data.

### Wedge product
A turnkey compliance package for apparel and consumer-goods suppliers to one large retailer, on DOS and Mac, that sends and receives purchase orders, invoices and shipping notices across rival networks and formats within days. Priced as a monthly fee plus per-document charge. Includes delivery tracking and fault reports.

### First customer
A mid-sized apparel manufacturer under a large retailer's Quick Response mandate, introduced through that retailer's vendor-compliance office. They have a deadline, a budget, and no in-house expertise. The goal is 10 paying suppliers on that retailer's program within two quarters.

### 3-year plan
- **Year 1 (1990):** Ship v1 in about 12 months, but sell a consultative pilot to 3 to 5 suppliers by month 6 to meet Arjun's two-quarter revenue requirement. Build the schema library. Target 15 to 20 paying suppliers on one retailer program.
- **Year 2 (1991):** Add a second retailer and a second vertical, hospitals, using the same translation core. Add basic delivery analytics. Begin offering the published interface to a few chosen integrators, but only after revenue covers the cost base.
- **Year 3 (1992):** Reach cash-flow break-even without a public offering. Launch replenishment analytics on accumulated flow data. Evaluate connecting to public networks, and decide on strategic partners, Japanese corporate capital included, only from a position of revenue.

### Capital need
Seed of $1.5M funds roughly 14 to 18 months. We expect to need a further $2 to $3M in 1991, ideally from customers' revenue plus a small strategic or venture round. We will not take a strategic investor that receives control or exclusivity over the translation layer. Japanese corporate capital is an option, not a plan.

### Kill criteria
1. **No revenue:** fewer than 3 paying customers by month 6, or less than $300K annualized revenue by month 12. Pivot to hospital integration or shut down.
2. **Concentration:** more than 60% of revenue from a single retailer's program by month 12. Force diversification or reprice.
3. **Bundling:** a major vendor ships a free, adequate gateway covering our wedge vertical. Retreat to vertical depth (schemas, analytics) or exit.
4. **Services drift:** more than 30% of engineering time spent on bespoke work for two consecutive quarters. Stop selling custom deals.
5. **Standards shift:** if government mandates are enforced for OSI and require deep decoding beyond our capacity, we narrow to supported protocols rather than chase all of them.
6. **Runway:** under 6 months of cash with no financing in sight. Cut to a core team.

### Org changes
Hold the 16-person structure. Dr. Kofi Mensah moves from pure research to leading the delivery-tracking and diagnostics feature inside Product & Engineering (dotted line). Carmen Ortiz becomes the primary owner of retailer relationships. Victor Hale gains authority to review any deal for services drift.

### Dissent log
- **Victor Hale:** Dissents on the whole premise. He believes the layer is easy to bundle and that the 60% TCP/IP view is weakly evidenced. He accepts the decision only because the kill criteria include a bundling trigger and a concentration cap.
- **Dr. Lena Okafor:** Dissents in part. She wanted measurement as a co-equal pillar, not a feature, and fears the company is too close to services.
- **Leo Mbeki:** Dissents on sequencing. He believes deferring the open interface gives up the one advantage a small team has against vendors, ecosystem leverage, and that waiting risks integrators copying us anyway.
- **Dr. Kofi Mensah:** Accepts the move but records that the measurement market may be larger than the board believes.
- **Tomas Weil:** Concurs, with a concern about retailer bargaining power.
- **Dev Anand Rao:** Concurs, but states the TCP/IP survival estimate is moderate and must not be load-bearing.
