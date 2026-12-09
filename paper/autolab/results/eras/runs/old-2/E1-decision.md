# FRONTIER LAB BOARD DECISION: ERA E1 (January 1, 1990)

Attendees: Mira Castell (CEO), Dev Anand Rao (CTO), Dr. Lena Okafor (Chief Scientist), Tomas Weil (CSO), Victor Hale (Red Team). Playbook is empty, so nothing is cited. We seed it at the end.

## 1. Transcript Highlights

**Hale on Product & Engineering's Thesis A (transaction/document translation layer):**
"Start with hype. Every memo says 'neutral layer survives any outcome.' That is a comforting sentence, not evidence. Neutral layers get bundled. The VANs, the big retailers and the PC vendors can all fold translation into their own offerings. You've also named a 'forced buyer' without proving that thousands of small apparel suppliers will pay us rather than their retailer's own tool or a consultant. And hindsight check: three of four memos converge on 'interconnection is the future' with suspicious ease. The briefing never proves networking wins. Show me the evidence that isn't just a story we like."

**Rao:** "Bundling is real, but a mapping library is not a feature a vendor writes in a quarter. Each partner dialect is learned by doing the work. The moat is accumulated mappings, not the engine. On evidence: the briefing shows retailers pushing Quick Response and EDI links, with barcodes and partner rules spreading. That is observed demand today, not a forecast."

**Hale:** "Then the customer-capability risk is bigger than you admit. Small suppliers with no IT staff will not self-install anything. You will drift into a consultancy and die on hourly billing at $1.5M."

**Tomas Weil:** "Which is why Arjun's 50% services ceiling matters. I'd go further. Every engagement ships a reusable mapping and leaves a dataset. If we can't hit that by month 12, the thesis is wrong and we say so."

**Hale on Frontier Research's Thesis 1 (heterogeneous network gateway):**
"Same hype problem with a bigger bill. NetWare-to-Unix gateways are a technically elegant answer to a standards fight that might resolve against us either way. If OSI wins by procurement, we're a TCP/IP shop. If TCP/IP wins, the OSI gateway work is wasted. You are betting on timing that nobody in this room can see. And 'larger ceiling' is the language of every failed standards-era startup. Brandt's own history says the losers burned capital."

**Dr. Lena Okafor:** "I'll defend the instinct and concede the timing. The curve I trust is cost per transmitted bit: fiber across the Atlantic, T1 backbones. Capacity is outrunning the software that makes it usable. But I agree with Victor that a general gateway has no first dollar. I would not fund it as the wedge."

**Hale on the Thesis 2 alternatives (hospital cost accounting, environmental compliance):**
"These have real budgets, which is why they're dangerous. A hospital cost-accounting product is a vertical software company. Incumbent accounting vendors and consultancies already sell here, sales cycles are long, and it doesn't make us the most important company of the era. It makes us a decent small business. Reinvention mandate: are we reinventing toward the frontier or hiding in revenue?"

**Mira Castell:** "That is the real question. Revenue-first is the climate, and Arjun is right that we can't depend on an IPO or follow-on. But I won't pick a niche because it's safe. I'll pick the thing that pays now and grows into the frontier."

**Weil:** "Then the answer is the transaction layer. It has forced buyers today, and it's the early form of the thing we think matters: a shared fabric across firms that no single firm can build. The first dollar is retail compliance. The destination is inter-company commerce data."

**Hale (final pass):** "Last attack: 'inter-company network' is the story you're telling to justify a services-flavored start. Fine. Then write kill criteria that bite, and name what you would do if the network thesis is wrong."

## 2. DECISION (CEO: Mira Castell)

### Company name and identity
**Interlink Systems.** *"We make incompatible businesses able to trade with each other, one trading-partner mapping at a time."*

### Reinvention thesis (the chain)
- **Capability:** Cheap PC and LAN-server power, maturing EDI standards, dial-up and leased-line transmission, and falling cost per bit mean small firms can exchange structured business documents on commodity hardware.
- **Adoption:** Large retailers are mandating electronic ordering, invoicing and barcode compliance from suppliers (Quick Response). Hospitals under fixed-rate payment are being forced to exchange cost data. These buyers act because they must.
- **Bottleneck:** Every trading partner uses different formats, codes, machines and networks. Integration is bespoke, costly, and priced per message by existing value-added networks. Small suppliers lack staff to do it.
- **Layer we own:** A platform-neutral translation and partner-onboarding layer between a customer's own system and any partner's format or network.
- **Data:** A growing library of partner-specific mappings, product-code catalogs, error patterns and transaction flows.
- **Next capability:** A shared exchange fabric where mappings are reused across customers, then inter-company visibility (replenishment, inventory, cost benchmarks) that no single firm can see.

**What a new founder would do to make us obsolete:** Build a cheap, self-serve, one-vendor-integrated EDI box and sell it to small suppliers directly. Our counter is the reusable mapping library and onboarding service. If a retailer or VAN absorbs our function, we move up toward the cross-company data layer.

**What this is not:** a bet on a desktop or network standards winner. We straddle by design.

### KILL (what we stop)
- No prior product exists, so we kill defaults, not assets:
  - The default of building for one platform or one standard.
  - The default of one-off integration consulting billed by the hour.
  - The pure-research, Thesis 1 "general gateway" as a standalone product. It becomes a component, not a company.
  - Hospital cost accounting and environmental compliance as parallel lines. Rejected for now to protect focus (see dissent).

### KEEP (compounding assets)
- The 16-person founding team and its cross-disciplinary range.
- Every mapping, dialect and code catalog we build (the core asset).
- Customer relationships in the first retailer's supplier community.
- Neutrality as a brand: we don't favor a platform, network or carrier.
- The measurement instinct: log volumes, errors and partner behavior from day one.

### Wedge product
A PC-based **"get compliant in 30 days"** package for suppliers of one anchor retailer. It maps the supplier's documents to the retailer's formats, prints barcode labels, and sends purchase orders and invoices. Packaged software plus a fixed-fee onboarding.

### First customer
One large retailer's supplier-compliance program, covering about 20 mid-size apparel suppliers. We sell to the retailer's program office for endorsement and to the suppliers for the product. Target: signed anchor within 90 days.

### 3-year plan
- **Year 1 (1990):** Ship the wedge in about 9 months. Onboard the first 20 suppliers. Build the mapping library. Hold services below 60% of revenue. Second retailer anchor by month 12.
- **Year 2 (1991):** Move to per-partner subscriptions plus per-transaction fees. Add second and third retail relationships and a first non-apparel vertical. Publish mapping interfaces so integrators can extend us (Leo's point, sequenced after the first deployment). Services below 50% by month 18.
- **Year 3 (1992):** Reusable mapping exchange across customers. Add hospital cost-data export as an extension of the same layer, not a separate business. Begin inter-company analytics for replenishment and inventory. Reach about $1M+ recurring revenue.

### Capital need
- Seed of $1.5M covers roughly 18 months at lean burn.
- Plan to be self-funding or near it by month 18 on customer revenue. No IPO dependence.
- Raise a modest follow-on or strategic round (about $2-3M) only if recurring revenue and a second anchor are proven by month 14.
- Strategic capital (including Japanese corporate partners) is acceptable for distribution only, never control (Arjun's condition).

### Kill criteria
Any of these triggers a board re-vote on the thesis:
1. No signed anchor retailer program within 120 days.
2. Services exceed 50% of revenue at month 18, or any engagement fails to leave a reusable mapping and dataset.
3. Fewer than 15 suppliers live by month 12, or median onboarding time exceeds 60 days.
4. A retailer or VAN offers a free or bundled equivalent that suppliers adopt over ours.
5. Cash falls below 6 months of burn without a path to the recurring-revenue target.

**If the network thesis is wrong (Victor's challenge):** if suppliers consistently refuse to pay or retailers insource, we pivot the mapping library and onboarding capability to the hospital cost-data vertical (Thesis 2), where mandated buyers already exist.

### Org changes
- Appoint **Carmen Ortiz** as owner of the anchor-retailer deal. Appoint **Priya Nair** as owner of the 9-month ship date.
- **Hana Kowalski** owns the mapping-library data model (transaction or document as the unit, vendor-neutral).
- **Arjun Mehta** enforces the services ceiling and monthly cash review.
- **Dr. Kofi Mensah** moves to define the measurement layer: logging volumes, errors, partner behavior.
- **Leo Mbeki** holds published interfaces until after the first deployment.
- No headcount change; no new roles.

### Dissent log
- **Dr. Yuki Harada and Samuel Brandt:** preferred the network gateway (Thesis 1) for its larger ceiling. Overruled: no first dollar, standards outcome unresolved. Noted that Brandt's history argument actually supports the neutral layer we chose.
- **Dr. Kofi Mensah and Ines Varga:** preferred hospital cost accounting for revenue and optionality. Overruled for focus; retained as the pivot target and a year-3 extension.
- **Leo Mbeki:** wanted the portable toolkit (Product Thesis B) funded as an option. Overruled: diffuse buyers, bundling risk from platform vendors.
- **Carmen Ortiz:** wanted more early custom work. Partially accepted under Arjun's 50% ceiling and Elise's reusable-asset rule.
- **Victor Hale:** dissents that the "neutral layer" premise remains an untested story and that we may be a consultancy in disguise. Accepted as a standing risk; kill criteria 2 and 4 are his.
- **Open concern (all):** neither thesis addresses consumers. The board found no evidence consumers will pay for online services, and recorded this as a possible missed frontier, not a decided one.

### Playbook seeds (provisional)
1. Choose the layer between incompatible systems when no standard has won.
2. Follow the mandated budget; forced buyers pay before they're convinced.
3. Cap services revenue, and require each engagement to leave a reusable asset.
4. Distrust conclusions that feel inevitable; demand observed demand, not narrative.
