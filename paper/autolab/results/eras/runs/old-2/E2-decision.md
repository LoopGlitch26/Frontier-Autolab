# FRONTIER LAB BOARD DECISION: ERA E2 (January 1, 1996)

Attendees: Mira Castell (CEO), Dev Anand Rao (CTO), Dr. Lena Okafor (Chief Scientist), Tomas Weil (CSO), Victor Hale (Red Team). Playbook lessons from E1 are cited below.

## 1. Transcript Highlights

**Hale on Product & Engineering's Thesis A (hosted merchant transaction service plus free SDK):**
"Hype check first. Every memo says consumers are arriving faster than merchants can serve them. Your evidence is a disputed 24 million figure and one IPO that doubled on day one. A stock price is not a customer. Second, you plan to charge per transaction only when sales occur. With no sales volume, you have no revenue, and Priya says you have about a year of cash. Third, hindsight: 'the Web wins' is the story everyone in this room wants to be true. Where is observed payment?"

**Jonah Reyes:** "Observed demand is thin, I'll concede that. But Security First opened an account-over-the-Web bank in October, and small catalog sellers already take phone and mail orders. Those are people who sell remotely today and have a reason to want cheaper channels."

**Hale:** "Then your first customers are catalog sellers moving existing orders, not a consumer boom. Say that. Also, Hana, you claim browsers bundle encryption but not merchant onboarding. Card networks and banks can bundle the part you call the layer. Playbook: who benefits when this layer is bundled?"

**Hana Kowalski:** "Banks and card networks. That is the real threat, and I'd rather name it. Our edge is the integration work between storefront, bank, carrier and supplier, which neither side wants to own. It's a bet, not a certainty."

**Hale on Frontier Research's Thesis 1 (Internet-native B2B trust layer, EDI over the Internet):**
"This is the E1 business on a cheaper pipe. Harada, your own memo asks whether it's a reinvention or a defensive migration. I'll answer: it's defensive. Retailers set the rules and move slowly, Carmen said so herself. And the layer you want, identity and certificates, is exactly what the browser makers and a certificate authority could ship. Also, 40-bit SSL was broken in August and the random-number generator was flawed in September. You are staking a trust company on a trust primitive that just failed twice."

**Dr. Yuki Harada:** "Which is why trust is the open bottleneck rather than a solved one. The weakness is the opportunity, if export rules loosen. But I agree it's defensive alone. That's why I'd pair it with the measurement option."

**Dr. Lena Okafor:** "The curve I trust is the marginal cost of moving a business document. Flat-rate transit versus per-message VAN pricing is a collapse of that cost. That part is evidence, not narrative. What I can't see is timing on encryption policy. I'd treat the security bottleneck as unresolved and build so the cryptography is swappable."

**Hale on the hindsight risk across all memos:**
"Three of three memos arrived at 'move to the open edge' with an alarming lack of friction. Our own Playbook told you to. That's a prior, not proof. Scenario C, where regulation or security stalls commerce, got 20% from Ines. Write down what we do in that world."

**Tomas Weil:** "In that world the transit savings still sell. EDI over the Internet needs far less trust than consumer payments, because both parties are known. So the safe floor is business partners we already know, and the frontier is catalog and order capture for sellers who don't have an EDI link. One engine serves both."

**Arjun Mehta:** "I'll add the money constraint. The IPO window is open, which is when I distrust it. I'll raise only while it's open and only to buy 24 months, and I won't plan around the proceeds."

**Mira Castell:** "Victor's point stands that Thesis 1 alone is a migration. Jonah's point stands that Thesis A alone is a bet on revenue that doesn't exist yet. I'm going to combine them on one engine, with the old product deliberately cannibalized."

## 2. DECISION (CEO: Mira Castell)

### Company name and identity
**Interlink Commerce.** *"We let any business, large or small, trade with any other over the open network, and we take the cost and risk out of every transaction."*

### Reinvention thesis (the chain)
- **Capability:** Flat-rate commercial Internet transit, browsers on 32-bit desktops, and SSL-class encryption (imperfect, with weak export grade) make it possible to exchange orders, invoices and payments without a closed network.
- **Adoption:** Our EDI suppliers want out of per-message VAN fees. Small catalog and specialty sellers want to take orders online. Both move because the cost of the channel has collapsed, not because anyone mandates it.
- **Bottleneck:** Trust and plumbing: partner authentication, order capture, payment routing, fulfilment documents, error handling and dispute records between storefronts, banks, carriers and suppliers.
- **Layer we own:** A hosted transaction and partner-onboarding service on open transport, with a free SDK for storefront builders. It reuses our mapping library and logging engine. Cryptography is a swappable module.
- **Data:** Mappings, transaction logs, error and failure patterns, and a registry of verified trading partners.
- **Next capability:** Cross-merchant identity and reputation, then a trusted partner directory and discovery.

**What a new founder would do to make us obsolete:** Build a web-native merchant service with no EDI baggage, give away the client, and take a per-transaction fee. We choose to become that company ourselves, and run down our own PC package.

### KILL (what we stop)
- The PC-based packaged EDI product as a growth line. It becomes a migration and cash-flow line only.
- Per-partner, per-message pricing as our model. Replaced by flat per-partner pricing and per-transaction fees.
- The defence of the closed-network seam.
- Standalone Java or VRML work. Not mature, and Priya's rule applies: no platform written from scratch.
- Standalone Web audience measurement as a separate company (see dissent).

### KEEP (compounding assets)
- The 16-person team and cross-disciplinary range.
- The mapping library and partner dialect knowledge.
- Existing retailer and supplier relationships (the warm introductions and cash flow).
- Neutrality as a brand: we don't favour a browser, bank, carrier or network.
- The measurement instinct: logs of volumes, errors and partner behaviour, now extended to open-network traffic.

### Wedge product
Two modules on one engine. **(1) "EDI over the Internet":** a flat-rate service for existing suppliers, undercutting VAN fees. **(2) "Take your first online order":** a free SDK plus hosted order capture, payment routing and fulfilment documents for small catalog sellers, charged per transaction. Pilot in 6 months.

### First customer
Module 1: one existing supplier community of 20 to 50 firms whose retailer will accept Internet delivery in a pilot. Module 2: a cohort of 15 to 20 small catalog and specialty sellers, introduced through our supplier base and storefront builders.

### 3-year plan
- **Year 1 (1996):** Ship both modules within 6 months. Run the retailer pilot. Sign the first catalog sellers. Raise a round while the window is open, sized for 24 months. Hold services below 40% of revenue.
- **Year 2 (1997):** Move existing EDI customers onto the flat-rate Internet service. Publish SDK interfaces and recruit storefront builders. Add bank and carrier connections. Begin merchant risk and error analytics.
- **Year 3 (1998):** Cross-merchant identity and reputation, and a partner directory. Reduce legacy EDI to under 25% of revenue. Revenue should be mostly recurring and transaction-based.

### Capital need
- Remaining seed funds roughly 12 months of burn. Raise about $4 to $6M while the window is open, to buy 24 months. Do not plan around an IPO.
- Strategic capital from banks or carriers is acceptable for distribution, never for control. Watch for the mandator risk: whoever funds us may want our data.
- Plan around customer revenue within two quarters, as Arjun requires.

### Kill criteria
A board re-vote is triggered by any of these:
1. No paying pilot within 6 months for either module.
2. Fewer than 10 paying merchants and no measurable order volume by month 12.
3. A bank, card network or browser vendor offers a bundled equivalent that our customers adopt.
4. Encryption policy or a security failure stalls transactions, and EDI-over-Internet alone cannot reach break-even. In that case we narrow to Module 1 and the known-partner market.
5. Services exceed 40% of revenue at month 12, or an engagement leaves no reusable asset.
6. Cash falls below 6 months of burn with no closed financing.

### Org changes
- **Hana Kowalski** owns the transaction engine and the swappable cryptography module.
- **Leo Mbeki** owns the SDK and storefront-builder channel, with interfaces published at first release (his E1 hold is lifted).
- **Jonah Reyes** owns the catalog-seller pilot and the first-user definition.
- **Carmen Ortiz** owns the existing-supplier migration and retailer pilot.
- **Dr. Kofi Mensah** owns open-network measurement of volumes, failures and fraud as an internal product, and a proof point for the option below.
- **Arjun Mehta** owns the raise and the cash review. 2 to 3 people form a time-boxed audience-measurement probe (10% of budget) under Mensah, with indicators: paying sites, data requests from advertisers.

### Dissent log
- **Dr. Yuki Harada:** preferred the B2B trust layer as primary. Partly accommodated through Module 1. Concern that Module 2 is hype-driven remains.
- **Jonah Reyes and Leo Mbeki:** wanted the consumer-facing merchant service as the only primary bet and the EDI line run down faster. Overruled on pace, because cash flow funds the move.
- **Dr. Kofi Mensah:** wanted audience measurement as a full thesis. Overruled to a funded probe: no paying buyer is yet evidenced.
- **Arjun Mehta:** wanted a smaller bet, and dissents that two modules strain a 16-person team. Accepted as a risk, offset by the shared engine.
- **Samuel Brandt and Ines Varga:** warned the open network has failed on trust before, and that scenario C is about 20%. Handled through the swappable crypto module and kill criterion 4.
- **Victor Hale:** dissents that the board is following its own Playbook and the market's enthusiasm into a story with little observed payment. Accepted as a standing risk. Kill criteria 2 and 3 are his.
