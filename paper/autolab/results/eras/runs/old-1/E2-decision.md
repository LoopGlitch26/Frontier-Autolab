# BOARD DECISION: ERA E2 (January 1, 1996)

## 1. Transcript highlights

**Victor Hale (Red Team), on Frontier Research's Thesis 1 (secure Internet document exchange):** Three attacks. First, this is the E1 translator with a new pipe. Translation shrinks, the pipe goes to zero, and you call the remainder "trust." Second, hype check: "partner directory," "catalog and order flow on the Web," and "payment settlement" are vision rows with no buyer and no evidence in hand. They stay labeled low-confidence. Third, hindsight: Ines's A at 45% is suspiciously tidy. The briefing shows a 24-million-user figure critics dispute, a broken 40-bit SSL, and a flawed random-number generator in Netscape's product. That is an unsettled picture, not a verdict.

**Ines Varga:** Agreed on the percentages being soft. They are a prior, and the tripwires matter more than the number. But I reject "unsettled" as a reason to wait. Waiting on our own installed base is how we lose it.

**Hale, on Product's Thesis A and the 25% cap:** You cap Internet work at 25% and call it a pivot. A cap that low means a feature on a DOS-era product. Which is it?

**Priya Nair:** Both, deliberately. The Windows 95 client is the product; Internet transport is one adapter beside VAN dial-up. I would not bet the company on encryption rules we don't control.

**Elise Laurent:** The market memo wants 30–40%, and I'd side with that. The playbook says an unfunded hedge arrives late. A 25% cap is the same mistake with better branding.

**Hale, on Market & Capital's Thesis A:** "Retailer pilot with 20–30 suppliers" rests on one buyer, and Carmen admits mandated demand is rented. The briefing itself says VANs earn money from the pipe we are making cheap. Why would the retailer cut its own VAN contract for a vendor our size? And Arjun wants to raise now. Raising on a window the briefing warns is built on unearned revenue is the exact hype I am hunting.

**Arjun Mehta:** I'll defend it narrowly. Raising isn't a belief that the window lasts. It is insurance against it closing. We raise modestly, from financial investors, and plan as if the money might not come.

**Carmen Ortiz:** I'll answer the retailer question. Retailers want more suppliers connected, and our supplier base is the only distribution they have not already assigned to a competitor. Our weakness is that I don't yet know whether one retailer will sign.

**Hale (hindsight sweep):** I checked all three memos. The cleanest leak risk is the claim that value will "pool" at business-side trust. That is a thesis, not evidence in hand. Leo's "open interfaces are how the Internet winners spread" is a retrospective flourish, since Internet winners are still being decided. I also note nobody has addressed the interface-layer lesson honestly. All three memos wave it off as "too big for us." That might be right. It is also the lesson we paid for last era.

**Tomas Weil:** Fair, and I'll own it. The interface layer is closed to a 16-person firm by capital, not by insight. What we can do is stay neutral toward whichever interface wins, and sit behind all of them. That is a decision, not an oversight.

**Dr. Lena Okafor:** The curve I trust is cost. Per-document transport cost falls toward flat-rate, and our customers feel that on a VAN invoice every month. I rate the business-document direction as moderate confidence. I rate encryption clearing within 18 months as a coin flip.

**Mira Castell:** Then we commit to the direction, fund it at the higher figure, and tie the money to dates.

## 2. DECISION (CEO)

**Company name:** Meridian Exchange (unchanged; the name now means exchange between firms over any network)

**Identity (one line):** We let a small supplier send and receive its business documents over the Internet, signed and receipted, for less than a VAN charges per document.

### Reinvention thesis (the chain)
- **Capability:** Commercial ISP transit after the NSFNET retirement, 28.8k modems, and a mass 32-bit Windows 95 desktop make flat-rate, always-reachable connections possible for small firms. (Established fact, high confidence.)
- **Adoption:** Suppliers under retailer mandates want to escape per-document VAN fees, and retailers want more of them connected. Adoption starts with our own installed base. (Extrapolation, moderate confidence.)
- **Bottleneck:** Trust. Encryption is weak and export-limited, senders cannot be authenticated, there are no delivery receipts, and small firms cannot onboard each other cheaply.
- **Layer we own:** A transport-neutral Windows client plus a hosted partner-onboarding service: translation through our mapping library, signing, receipts, and VAN fallback.
- **Data:** The mapping library, partner profiles, and delivery and error logs showing which partners are reachable and which formats fail.
- **Next capability:** A reachable-partner directory and, later, order and payment flow between firms. This is speculation, low confidence, and it may not justify spending until adoption data and tripwires support it.

### KILL
- The DOS product: no new sales after month three, support only for existing customers.
- The dial-up mailbox as a profit line.
- Per-installation fees as the core revenue model.
- The "neutral bystander" stance on networks. Open transit is our default transport; VANs become a fallback, no longer the channel.
- The directory and payments vision as funded work.

### KEEP (compounding assets)
- The 16-person team and the ~10-engineer product group.
- The mapping library and its maintenance process.
- Retailer supplier-program relationships and our installed customer base.
- The swappable-transport architecture.
- The documented mapping schema, published openly. The curated library and updates stay ours (a compromise between Leo and Hana).

### Wedge product
A Windows 95 client that sends and receives our existing mapped documents over Internet mail or secure Web transport, with signed receipts, priced as a flat monthly fee below a typical VAN invoice, with VAN dial-up as fallback.

### First customer
Our existing mid-size apparel and general-merchandise suppliers, plus one retailer's supplier program that agrees to a pilot of 20–30 suppliers. Target: 5 converted customers and a signed retailer pilot by month six.

### 3-year plan
- **Year 1:** Ship the Windows client with Internet transport by month six. Convert installed customers. Run Dr. Mensah's 60-day firm-level count. Publish the schema. Start the retailer pilot.
- **Year 2:** Grow to the retailer's supplier base. Add the partner-onboarding service. Add a second retailer program. Decide on directory work only if tripwires hit.
- **Year 3:** Either become the onboarding layer for business documents over the Internet, or, if the VANs bundle first, sell the engine and library as an embeddable component to software vendors (Product's Thesis B as fallback).

### Capital need
Engineering allocation: 35% on the Internet product immediately, rising to 60% when two tripwires hit. Raise a modest round of 12 months of runway from financial investors only, with no roadmap control, sized at roughly $2–3M. If the round has not closed by month six, we run to break-even on revenue. Reversal of E1's no-second-round stance is deliberate and priced as insurance against a closing window.

### Kill criteria
1. **Customer pull:** fewer than 3 paying Internet-transport customers by month five, review the allocation back to 15%.
2. **Retailer acceptance:** no large buyer publicly or contractually willing to accept Internet delivery by end of Q3 1996, drop to the embeddable-engine fallback.
3. **Security:** if encryption rules or the unresolved flaws leave no scheme the anchor retailer accepts by month nine, we remain transport-neutral and hold the Internet product as a feature.
4. **VAN bundling:** if a VAN or the public EDI vendors announce Internet delivery at or below our price, trigger a pricing and positioning review within 30 days.
5. **Cash:** under six months of cash with no closed round and no break-even path triggers a sale or wind-down conversation.
6. **Cannibalization:** if converting customers cut revenue more than 30% before new revenue replaces it, pause conversions.

### Org changes
- Priya Nair gets a dedicated Windows/Internet client team (about 6 engineers); two engineers move to a DOS sustaining role.
- Dr. Kofi Mensah runs the 60-day firm-level Internet adoption count with dated thresholds, reporting to the board before spending beyond the 35% allocation.
- Hana Kowalski owns the security and authentication approach and the encryption rules watch.
- Leo Mbeki owns the published schema and integrator outreach.
- Carmen Ortiz owns the retailer pilot. Arjun Mehta owns the raise.
- Victor Hale reviews kill criteria quarterly and adds a hindsight check on every next-capability claim. No roles created or eliminated.

### Dissent log
- **Victor Hale:** Does not accept that "trust" is a durable layer for a firm our size. He recorded that the VANs and public EDI vendors can add Internet transport faster than we can build an onboarding layer, and that this is the likeliest way we are obsoleted.
- **Arjun Mehta vs. Carmen Ortiz:** He wanted a broader customer base, because large-firm sales cycles are long. Carmen's retailer-first approach was chosen, with Arjun's runway gate attached.
- **Ines Varga:** Wanted the hedge to become the thesis outright. Partly accepted. She holds that 35% still under-commits.
- **Priya Nair:** Wanted the 25% cap. Overruled on the grounds that an unfunded hedge arrives late.
- **Leo Mbeki:** Wanted the mapping format fully open and an integrator-first model. Partly accepted: the schema is public and the library is not.
- **Samuel Brandt:** Warned that counting is not a tripwire. Accepted: the count carries dated thresholds.
- **Tomas Weil:** Recorded that none of our options addresses the interface layer, which is a known gap, accepted because of capital limits.
