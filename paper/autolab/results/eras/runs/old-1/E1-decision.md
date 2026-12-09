# BOARD DECISION: ERA E1 (January 1, 1990)

## 1. Transcript highlights

**Victor Hale (Red Team):** Start with Frontier Research's lead, the vendor-neutral gateway across DOS, Windows, Mac, Unix, TCP/IP and OSI. It is a hedge dressed as a thesis. You say it "survives either outcome, but its margins don't." Then why build it? Translation layers are what a standard kills. Also check your own memo for hype: "directory and search across networks" and "a neutral interface for non-technical users" are vision statements with no buyer. Ines's open-network bet is a story, not evidence.

**Dr. Lena Okafor:** The curve is real: fiber is in the ground, 486-class silicon is announced, and fax shows that cheap endpoints plus a simple shared standard spread fast. But Victor is right that the gateway as pitched is too abstract. Narrow it to one vertical where a mandate creates the buyer.

**Hale (to Product):** Your preferred thesis is an EDI starter kit for small apparel suppliers. You claim the mapping library becomes "a library no new entrant can reproduce quickly." Is that evidence or hope? Every EDI mapping is a customer-specific project. You will become a project shop, which Carmen's own memo says we must not be. And you say open networks will carry the same documents later. That is a prediction from nowhere in today's data.

**Dev Anand Rao:** Fair on the margin risk, not on feasibility. A DOS PC translator with fixed-price install is buildable by ten engineers in nine months. The defense against the services trap is architectural: mappings as data, not code, so a new trading partner is configuration, and the mapping library is the product. Hana's requirement that the transport be swappable stays.

**Tomas Weil:** The open-network claim is a bet on timing, not on direction, and I'd keep it as an option, not a plan. The mandate is the reason to start here. Large partners force spending in 1990 and 1991 regardless of who wins the standards fight.

**Hale (to Market & Capital):** Your primary is cross-network translation, essentially the same thing with a sales deck. Two attacks. First, concentration: if the one big retailer builds or buys its own supplier solution, your channel is gone. Second, Arjun's 18 months with no second round assumes sales cycles we have no evidence for. Where is the count of suppliers under mandate? Your memo admits you don't have it.

**Mira Castell:** That missing number is a gating item. We find it in the first 90 days, by calling retailers' supplier programs and trade associations, before we spend past a third of the capital.

**Arjun Mehta:** I'll take the discipline. Revenue by month nine, no equity from anyone who wants a say in the roadmap. Japanese corporate capital only as customer or distribution partner.

**Hale (hindsight sweep):** I checked all three memos for leakage. The Research memo's strong confidence in open TCP/IP over OSI reads a little like knowing the ending. The evidence today is that government procurement favors OSI and the installed base favors TCP/IP, and that is a coin flip. I also flag "neutral interface for non-technical users" and "routing and trust layer for commerce" as suspiciously prescient. They stay as options and are not allowed to justify spending now.

**Lena Okafor:** I'll accept that. Our confidence in open networks is moderate and rests on cost, openness and graduate-level skills, not on certainty.

**Mira Castell:** Heard. I am choosing the narrow, mandated wedge, and holding the open-network bet as a funded option, not a plan.

## 2. DECISION (CEO)

**Company name:** Meridian Exchange

**Identity (one line):** We make business data from any machine speak the format a big trading partner demands, so the small supplier can comply on Monday.

### Reinvention thesis (the chain)
- **Capability:** Cheap commodity PCs, dial-up modems, LANs and fast long-haul links make machine-to-machine business documents feasible for small firms.
- **Adoption:** Large retailers and apparel makers are mandating electronic ordering from suppliers (Quick Response, EDI). Their suppliers must comply or lose the account.
- **Bottleneck:** Every firm runs different systems and format variants. Mid-size suppliers can't afford custom mainframe integration, so they rekey orders by hand.
- **Layer we own:** A PC-based translation and mailbox layer that maps a supplier's own records into each partner's required format, over whatever transport exists. We stay neutral in the platform and protocol fights.
- **Data:** A library of partner format mappings, partner profiles and error cases. It grows with each implementation, and it is the asset, but only if mappings are stored as data and not rewritten as code for each customer.
- **Next capability:** If open networks reach commercial users, the same library becomes a routing and trust layer for documents between firms. This is an option, not the plan.

### KILL
- The fallback of being a general technology consultancy or custom integration shop.
- Any commitment to a single OS or network standard.
- Hand-built, one-off integrations that don't add to the mapping library.
- Vision-first work (directory, search, consumer interface) until revenue funds it.

### KEEP (compounding assets)
- The 16-person founding team, with ten engineers dedicated to the product.
- The mapping library, from the first installation onward.
- Relationships with retailers' supplier programs, ideally an endorsement letter.
- The swappable-transport architecture, so a standards shift doesn't strand us.

### Wedge product
A boxed DOS PC translator for small and mid-size apparel and general-merchandise suppliers, covering the retail partners' EDI formats, fixed-price installation and a mailbox service over dial-up or leased line. Mappings are configuration data, not code.

### First customer
A mid-size apparel manufacturer supplying a large retail chain that has mandated electronic orders, reached through that retailer's supplier program. Target: three paying installations by month nine, with one retailer endorsement.

### 3-year plan
- **Year 1:** Ship the apparel starter kit by month six. Size the mandated-supplier market in the first 90 days. Reach three to five paid installations and positive unit economics on the fifth.
- **Year 2:** Add general-merchandise and a second large-retail partner format set. Convert installation fees into recurring mailbox and update revenue. Test the same engine in one hospital cost-accounting pilot only if the market count and a funded buyer support it.
- **Year 3:** If open networks show commercial pull (non-academic firms buying TCP/IP without government pressure), carry documents over them using the swappable transport. Otherwise deepen the supplier library and analytics from transaction volumes.

### Capital need
The $1.5M seed is the plan. Burn target is roughly 18 months of runway at 16 people, but the goal is cash-flow break-even by month 15 from installation and subscription revenue. No second round is assumed. Strategic corporate money is acceptable only as a customer or distribution partner, not as equity with roadmap control. Spend past $500K requires the supplier-count finding.

### Kill criteria
1. **Market size:** if the 90-day count finds fewer than roughly 1,000 mid-size suppliers under live mandate in our target segment, we shift to the hospital cost-accounting thesis or a different vertical.
2. **Services trap:** if after five installations more than 40 percent of effort per customer is custom code rather than mapping configuration, we stop selling projects and redesign the product.
3. **Channel risk:** if the anchor retailer builds or buys its own supplier solution and declines to endorse us by month nine, we pivot to a second retailer's program or to direct sales.
4. **Cash:** no paying customer by month nine, or under six months of cash without break-even in sight, triggers a wind-down or acquisition conversation.
5. **Standards:** if government mandate makes a protocol or format change that our mappings can't absorb within one release, we reassess neutrality.

### Org changes
- Two engineers move from research support to the mapping engine team, and one becomes the dedicated installation and support lead.
- Dr. Kofi Mensah is assigned the supplier-count and mandate-tracking task for the first 90 days.
- Carmen Ortiz owns the retailer supplier-program relationship and the endorsement.
- Victor Hale gets a standing quarterly review of the kill criteria and a hindsight check on every roadmap claim.
- No roles created or eliminated in the roster.

### Dissent log
- **Ines Varga:** Wanted a bolder bet on open TCP/IP networks now. She holds that translation is a stopgap and the compliance niche is a distraction. Overruled for lack of a paying buyer, but her scenario is kept as a Year 3 option with explicit leading indicators.
- **Leo Mbeki:** Argued that closed translation gets squeezed and we should sell integration on open, documented interfaces. Partly accepted: the product uses documented formats and swappable transport. Not accepted as a services business.
- **Dr. Elise Laurent:** Warned that consultancies don't compound and that margin is in the reusable layer. Not a dissent from the decision, but she insists the product-first discipline be enforced through kill criterion 2.
- **Carmen Ortiz:** Disagreed that this is a standards play. The decision follows her view: we sell what works on a customer's installed base.
- **Victor Hale:** Does not accept that the mapping library will be a durable moat. He recorded that the claim is unproven until the fifth installation, and that the open-network scenario is the likeliest way the company is obsoleted.
- **Dr. Yuki Harada and Samuel Brandt:** Preferred funded niches over openness bets. Aligned with the decision.
