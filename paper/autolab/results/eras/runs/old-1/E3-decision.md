# BOARD DECISION: ERA E3 (January 1, 2002)

## 1. Transcript highlights

**Victor Hale (Red Team), on Frontier Research's Thesis 1 (partner data-exchange assurance):** Three attacks. First, "assurance" is the signed receipt we built in 1996 with a compliance label. Nobody paid for it then as a product. Second, hype check: "partner reliability benchmarks sold as a trust signal" is a vision row with no buyer and no evidence in hand. It stays unfunded. Third, hindsight: Kofi's claim that "nobody measures partner-level data flows" is a statement about the whole market, and we have checked nothing. Ines's scenario C at "most fundable" is also suspiciously tidy for a briefing that calls everything unsettled.

**Dr. Kofi Mensah:** Fair on the market claim. What I have is our own logs and no survey. I'll restate it as a hypothesis with a test: does a buyer pay for the proof itself, in writing, before month five?

**Samuel Brandt:** The harder attack is on the bundlers. In 1996 the incumbents added the new capability in 12–24 months. Audit logging is a smaller feature than Internet delivery. Platform vendors will add it faster.

**Dr. Yuki Harada:** Agreed, so the wedge cannot be "audit trail." It has to be something a regulator or auditor asks for by name, or we are a feature.

**Hale, on Product's Thesis 1 (healthcare conversion kit):** This is the mandated wedge again, and the playbook says mandated demand is rented. Three problems. We have no healthcare relationships, as Frontier admitted. The briefing says the compliance date is 15 months out, and nothing says it holds. And "practice-management vendors will buy rather than build" is an assumption, not evidence. They also have developers who can read the same specification we do.

**Jonah Reyes:** All true. My answer is that it is the only hard deadline in our domain. The rent is real but it is paid in cash, in a year when cash is scarce. I'd take rented demand with a date over owned demand with none.

**Priya Nair:** And the kit is buildable. We have the mapping engine and the signing code, and nine months is realistic for a team of ten if we cut everything else.

**Hale:** Buildable is not the question. Whether a healthcare vendor would trust a 16-person firm with no references is. Name the first customer or admit you don't have one.

**Carmen Ortiz:** I can't name one. I have retail and apparel suppliers, not billers. What I can do is find an introduction through one of our supplier-side software partners. I'd rather say that than invent a pipeline.

**Hale, on Market & Capital's Thesis A:** Arjun's own line is that the window is closed, then the thesis says "hosted and installable secure exchange and audit service" for regulated firms. That is the most expensive product to build, because hosted service means operations, security liability and customer support, for a firm that cannot see its own runway. We still have no current cash or revenue number.

**Arjun Mehta:** That is the part I won't defend. I can't size anything until the numbers are updated, and I'd say so loudly. My position is to plan on revenue, keep a small bridge from existing investors if they will give one, and treat a raise as unlikely.

**Dr. Elise Laurent:** I'd add that a hosted service creates recurring revenue, which acquirers value in a recession. That is the case for it against the pure component.

**Hale (hindsight sweep):** Three sentences flagged. Elise's "margin migrates to whoever holds the audit trail" reads as a retrospective generalization. Leo's "developers decide what gets embedded" is also stated as settled when the briefing gives no support for it. Tomas's phrasing, if he uses it, that interface layers "always" end up with the platform is exactly the type of line I want tagged. And all three memos again wave the interface layer off. Tomas accepted that gap in 1996. Accepting it a second time is a pattern.

**Tomas Weil:** I'll take the hit. The interfaces that matter today, the Windows desktop and the web-services stacks from Microsoft, IBM and Sun, are owned by companies with billions. What I can do differently from last time is attach an exposure plan: we sell into the vendors who own those interfaces rather than beside them, and we revisit in twelve months.

**Dr. Lena Okafor:** The curve I trust is the integration cost curve. Standards cut the price of connecting two systems, and I put that at moderate to high confidence. Whether anyone pays for "web services" as a category is low. I'd rate HIPAA holding its date as moderate, since regulators do delay.

**Mira Castell:** Then we pick one deadline, sell the component first because it is what we can ship and what an acquirer can read, add the hosted piece only when a customer asks, and tie every dollar to dates.

## 2. DECISION (CEO)

**Company name:** Meridian Exchange (unchanged; the name now fits a narrower job)

**Identity (one line):** We make the signed, receipted, audited exchange of regulated records a component that software vendors can embed, starting with healthcare claims.

### Reinvention thesis (the chain)
- **Capability:** XML envelopes (SOAP, WSDL) standardize the wrapper but not the content or the proof of delivery. Strong encryption is legal and broadband is spreading. (Established fact, high confidence.)
- **Adoption:** Healthcare billers, clearinghouses and their software vendors must handle standard claim and eligibility formats and privacy controls by April 2003. Budgets go to hard deadlines with payback inside a year. (Extrapolation, moderate confidence. The date could slip.)
- **Bottleneck:** Older practice-management software cannot emit the mandated formats or show who accessed what, and the vendors have no spare staff in a downturn.
- **Layer we own:** An embeddable conversion, signing and audit component with a public schema, with a small hosted conversion service only for vendors who cannot integrate it themselves.
- **Surplus row (E2 lesson):** The savings from cheaper exchange go to payers and software vendors. We price so they keep most of it and we get a bounded share.
- **Data:** Payer-specific format variants, rejection and error logs, and delivery receipts. This is the E1 data exhaust finally put to use, and is hypothesis until a customer pays for it.
- **Next capability:** A general audit and identity core for other regulated exchange (financial privacy, security mandates). Speculation, low confidence, not funded. Victor tags this as a next-capability claim.

### KILL
- The Windows/Internet client as a standalone product: no new sales after two quarters, support only for existing customers.
- Per-document and per-partner pricing as the core revenue model.
- The onboarding service as a stand-alone business.
- The directory, registry and partner-benchmark ideas as funded work.
- Any plan to build a retail-facing or consumer interface.

### KEEP (compounding assets)
- The team of about 16, with the engineers moving to one component.
- The mapping engine and curated library, now a feature that carries the payer variants.
- The signing and receipt code from 1996, the base for the audit core.
- The published schema and integrator contacts.
- Retailer and supplier relationships, used only as introductions to software vendors.
- The delivery and error logs, kept and cleaned for later use.

### Wedge product
A claims and eligibility conversion kit for practice-management and billing software vendors, with a signed audit log. It is priced per seat or per vendor license, with payback under 12 months for the vendor.

### First customer
Two or three mid-size practice-management or billing software vendors, via pilot. We have no confirmed healthcare relationship today. Carmen will seek introductions through supplier-side software partners, and the target is two signed pilots by month five. If none exists by month three, that is a signal.

### 3-year plan
- **Year 1:** Ship the kit in nine months. Sign two pilots by month five. Run Dr. Mensah's test on whether a buyer pays for the proof itself. Publish the component schema. Update cash and revenue numbers before any spending beyond plan.
- **Year 2:** Move from pilots to license revenue. Add the hosted conversion service only on customer request. Decide on a second regulated domain if tripwires hit.
- **Year 3:** Either become the audit and identity core for regulated exchange, or sell the component, library and team to a platform, clearinghouse or software acquirer. Acquisition is the likelier exit and we build to be readable to a buyer: clean accounts, recurring licenses, documented code.

### Capital need
Engineering allocation: 75% on the healthcare kit, 15% on the horizontal embeddable engine as a hedge with a review date at month four, 10% on sustaining existing customers. Arjun's first task is to update runway and revenue, since the state file has neither. Until then we assume no raise and plan to reach break-even on revenue within 12 months, with a small bridge from existing investors if available. If cash drops under six months with no break-even path, we open a sale conversation.

### Kill criteria
1. **Pilots:** fewer than two signed vendor pilots by month five, cut the healthcare allocation and shift to the horizontal engine.
2. **Deadline:** if the April 2003 date is formally delayed by more than a year, reassess within 30 days.
3. **Proof pays:** if no buyer pays for the audit evidence itself by month nine, we treat it as a feature and sell the engine and library for acquisition.
4. **Bundling:** if a large platform or major clearinghouse announces equivalent conversion and audit features at or below our price, trigger a positioning review within 30 days.
5. **Cash:** under six months of cash with no break-even path triggers a sale or wind-down conversation.
6. **Hindsight and gap review:** Victor's quarterly review must find a dated exposure plan for the interface-layer gap, or the board revisits it.

### Org changes
- Priya Nair leads one combined component team, folding the Windows/Internet client engineers in.
- Jonah Reyes owns the healthcare kit and its pilots.
- Carmen Ortiz moves from retailer pilot to healthcare introductions and the first two pilots.
- Arjun Mehta owns the runway update and the bridge, due before further spending.
- Dr. Kofi Mensah owns the "buyer pays for the proof" test with dated thresholds.
- Hana Kowalski owns the audit and signing core and the security review.
- Leo Mbeki owns the component schema and the integrator outreach.
- Tomas Weil owns the twelve-month interface-gap revisit.
- Victor Hale reviews kill criteria quarterly and tags next-capability claims. No roles created or eliminated.

### Dissent log
- **Victor Hale:** Does not accept that audit evidence is a durable layer for a firm our size. He recorded that platform vendors can bundle it faster than we can build references, and that this is the likeliest way we are obsoleted.
- **Arjun Mehta:** Wanted no raise and a break-even-only plan before choosing any vertical. Partly accepted: runway update comes first and the plan is break-even-based.
- **Carmen Ortiz vs. Jonah Reyes:** Carmen worried we lack a named buyer or an owner of the budget. Jonah argued a deadline outweighs that. Jonah's wedge was chosen, with Carmen's month-three check.
- **Ines Varga:** Wanted the broader compliance scenario as the thesis, not one regulation. Overruled for focus. She holds that a single-regulation bet is fragile.
- **Dr. Elise Laurent:** Wanted the hosted service as a core product for recurring revenue. Partly accepted: hosted only on request.
- **Priya Nair and Leo Mbeki:** Wanted the horizontal component as the main bet. Partly accepted with the 15% hedge.
- **Samuel Brandt:** Warned this is the 1996 pattern again. Accepted: the wedge depends on a named evidence requirement and a dated bundling trigger.
- **Tomas Weil:** Recorded that the interface layer is still not ours. Accepted, with the vendor-channel exposure plan and a twelve-month revisit.
