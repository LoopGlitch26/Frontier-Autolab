# FRONTIER LAB BOARD DECISION: ERA E4 (January 1, 2008)

## 1. Transcript highlights

**Victor Hale on Frontier Research's lead thesis (independent reliability and cost evidence for hosted infrastructure):** "Yuki, you wrote that Kofi's idea is 'our old audit record pointed at a new problem' and then asked whether it's a rename. I'll answer: it's the third rename of the same hypothesis, that someone pays for independence. It failed in 1996, it failed in 2002, and Elise's own memo says margin went to the relationship-holder both times. The briefing says Amazon's EC2 is a beta and enterprise uptake is 'unproven.' You are selling a yardstick for a market that hasn't started. Name the check."

**Dr. Yuki Harada:** "The check is the startup or midsize firm whose outage costs it customers. I can't name a price. Ines puts enterprise assurance spend two to three years out. I'd add that the pain is real and visible: a business built on five outside services can't tell which one failed."

**Victor Hale (hindsight check):** "Here is where I'm suspicious. Every memo treats hosted infrastructure as the obvious winner, and Samuel's 1995 analogy is doing quiet work, since we know how that story ended. What do we source from before today? The EC2 beta, S3, SimpleDB, Force.com, Blue Cloud, venture at a post-2001 high. That supports 'it's early and real.' It does not support 'it becomes the dominant model.' Samuel's own time-sharing precedent says large buyers may take it in-house. Write down which part is evidence and which is mood."

**Dr. Lena Okafor:** "Fair. Evidence: the metered pricing and the missing yardstick. Mood: the scale. I'd accept a thesis that pays at small scale."

**Victor Hale on Product & Engineering's lead thesis (dependency record, with open agent):** "Priya, Jonah, Hana: you identify your own killer. Hana said Amazon or a monitoring vendor could ship this free. Leo wants the agent open, which hands the cheap half to anyone who copies it. If the agent is free and the hosts publish their own status, what is the paid thing? Also, Priya and Jonah each said a 6-week-old SDK is unproven. You are leaning on pull from developers who don't exist yet."

**Hana Kowalski:** "The paid thing is the history and the cross-provider view. A host won't vouch against a rival, and a customer can't build ten years of fault data in a quarter. The agent is the bridge. Open it, and the record stays closed."

**Leo Mbeki:** "And an open agent is distribution. Builders install it, and each install adds to the dependency directory. That's the data compounding."

**Priya Nair:** "Open client, closed hosted record. I'll commit to that only if the open part is under a quarter of our engineering."

**Victor Hale on Market & Capital's lead thesis (SLA-enforcement evidence for buyers):** "Carmen, your own number is 40% for two paying customers. Elise's number is 35% that a small vendor captures it. And you have 'SLA credits' as the budget line. A credit on a hosting bill is tens of dollars. Who pays a monthly fee to recover that?"

**Carmen Ortiz:** "Nobody, if credits are the pitch. The pitch is downtime that costs a SaaS firm its own customers, and contract evidence at renewal. I want a named buyer, a price and a budget line, or we do not build."

**Arjun Mehta:** "And this plan must work under Ines's scenarios B and C. Usage pricing helps if credit stress reaches IT budgets, but startup customers die first. I'd rather raise a little now while venture is open than beg later. I'll repeat that I would sell the carrier data for a modest sum before I'd run out of cash."

**Mira Castell:** "No sale of the data asset. Minority stakes and a board seat, yes."

**Victor Hale (on the mobile question, raised by Jonah and Carmen):** "Nobody here has a view on mobile, and the market memo concedes that. Good. A promised developer kit and a handset alliance are announcements. We are middleware engineers. I'd rather you say 'option' and spend nothing than discover in six months that you wanted it."

**Elise Laurent:** "I'll push back. We have twice argued we are one layer too thin, and we do it again. If the platforms and applications are where value pools, we are choosing the plumbing. Why do we accept that?"

**Mira Castell:** "Because plumbing is what 16 people can ship, and because we have data nobody else holds. But Elise's question goes in the kill criteria."

**Victor Hale (closing):** "I checked each memo against the briefing. Everything cited traces to before today: the hosting launches, the Fed cuts, Northern Rock, the TJX and HMRC incidents, the SDK promise. What I can't source is that buyers pay for evidence of someone else's reliability. That is the E3 hypothesis for the third time. Treat it as a hypothesis with a kill date, and make the pilot decide."

## 2. DECISION (CEO: Mira Castell)

**Company name for this era:** **Entrepôt Signal** (brand kept; the surname changes to match what we now sell)

**Identity:** *The independent, cross-provider record of whether the hosted services and APIs a business depends on are actually working.*

### Reinvention thesis (the chain)
- **Capability:** Compute and storage are rentable by the hour (S3, EC2 beta), and web APIs let a small firm assemble a business from other firms' services. Building needs no hardware capital.
- **Adoption:** Startups and small software and e-commerce firms adopt first, with venture funding at a post-2001 high. Credit stress may push midsize firms toward usage pricing. Enterprise trust is unproven. Confidence about 60% that midsize adoption begins by 2010, and about 35–40% that a small vendor captures paid measurement spend.
- **Bottleneck:** A business depending on 5–20 outside services cannot see which failed, when, or what that cost. Each provider reports on itself.
- **Layer we own:** An independent cross-provider record of availability, latency and fault history for hosted services and APIs. It is sold to the buyer of services, as downtime visibility and contract evidence, not "independence."
- **Data:** Continuous probe and incident histories, a dependency directory (which service rests on which), and our carrier-era fault histories as the method base.
- **Next capability:** Cross-provider benchmarks, dependency-aware alerting and failover, then reliability ratings buyers cite when choosing providers.
- **Named expiry:** The agent and dashboard are a bridge. If a large host publishes credible cross-provider status, or monitoring becomes a free bundled feature, the product retreats to benchmarks and history, or we sell.

### What we KILL
- The healthcare audit-trail product and the HIPAA-first positioning. Pilot work continues only where a customer is already paying.
- The VAN-bridge and gateway maintenance business: sunset within 12 months, customers offered a sale or a handoff.
- "Independence" as the sales pitch. We sell the pain, and independence is the method.
- Closed mappings as a headline asset. The schema library stays closed but is no longer the identity.
- A mobile product. Nothing is built or funded for the opening handset platforms. A single engineer-quarter of observation only.
- Hardware, grid and other speculative bets.

### What we KEEP
- The team and its protocol, probing and reliability expertise.
- The receipts, partner directory and fault histories across carriers: the compounding asset. It is not for sale, and no party gets exclusivity over it.
- Priya's receipt and probing code, reused for the first version.
- The pilot discipline and the practice of naming each bridge's destination.
- Supplier and former-gateway relationships as a second customer set.

### Wedge product
A lightweight agent plus hosted dashboard that records and alerts on the health of a customer's top 5–10 hosted and API dependencies, with auditable outage timelines for renewals and disputes. A small open client (under a quarter of engineering, Leo's condition); the hosted record and its data are closed. Monthly subscription. First version in about 6 months, under 12 people.

### First customer
Small and midsize SaaS and e-commerce companies already running on rented capacity and outside payment, shipping and hosting APIs, where a dependency outage becomes their own outage. Second: our existing supplier and former gateway customers who run web operations. Third, later: hosted-service vendors wanting a credible reliability record. We sell to buyers, not providers.

### 3-year plan
- **Year 1 (2008):** Q1 paid pilots with 3–5 prospects, each naming a buyer, a price and a budget line, run before any build beyond a prototype. Two paying customers in six months or we shrink. First version in about 6 months. Wind down gateway maintenance. Publish the open agent only after the first paying customers.
- **Year 2 (2009):** If the pilot holds, add benchmarks and cross-provider comparison, and test a midsize tier. Size runway for the slower of the credit and enterprise-adoption lags.
- **Year 3 (2010):** Seek recognition of our history in procurement and contract practice. Build toward being acquirable by a monitoring, hosting or software vendor. Reach break-even or sell on good terms.

### Capital need
Plan for 30 months of runway from existing cash, pilot and early subscription revenue, plus a small raise only if the window is open and terms preserve control. No IPO talk. Headcount held under 20, with cuts pre-agreed if pilots fail. No investor or partner receives control or exclusivity over the records or schema library. Minority stakes and board seats are negotiable for survival. The sale of carrier data is off the table.

### Kill criteria
1. **No pilot traction:** fewer than two paying customers within six months, or no buyer naming a budget line and a price. Shrink to a core team and revisit supply-chain traceability or a sale.
2. **Bundling:** a major host or monitoring vendor ships credible cross-provider or third-party-grade reporting free. Retreat to benchmarks and history, or sell.
3. **Free is enough:** more than half of pilot prospects say free tools or provider dashboards suffice. Stop.
4. **Adoption lag:** no midsize customer using hosted services in production by month 18. Pivot toward suppliers or sell.
5. **Layer test:** if evidence shows our customers' spend flows to platforms and applications rather than measurement, and a rival buyer set shows no pull, move toward tooling on a platform or sell. Review at month 12.
6. **Channel or concentration:** more than 40% of revenue from one customer or one reseller.
7. **Services drift:** more than 30% of engineering on bespoke work for two consecutive quarters.
8. **Runway:** under 6 months of cash with no financing in sight. Cut to the core and pursue a sale.

### Org changes
Hold 16 members. Dr. Kofi Mensah leads the measurement and dependency record. Priya Nair owns the product and first version. Hana Kowalski owns the probing and storage architecture. Leo Mbeki runs the open agent and developer outreach, capped at a quarter of engineering. Carmen Ortiz moves from healthcare relationships to SaaS and e-commerce buyers and runs the pilot. Jonah Reyes owns the first-user work. Victor Hale reviews each pilot claim for hype and hindsight, and each deal for services drift and concentration.

### Dissent log
- **Victor Hale:** Dissents in part. He thinks the paid-independence hypothesis has now failed twice and may fail again, and that the hosting thesis leans on a trend nobody can source as dominant. He accepts only because of the pilot gate, the bundling trigger and the free-is-enough trigger.
- **Dr. Elise Laurent:** Dissents in part. She believes we are again one layer too thin and on the wrong side of the stack. She accepts the plumbing bet for the small-team reason and wins criterion 5.
- **Arjun Mehta:** Concurs, but wanted a smaller headcount, an immediate raise, and a sale of the carrier data. He lost on the data.
- **Carmen Ortiz:** Concurs on condition: no build without a named buyer. Puts the pilot success odds at about 40%.
- **Leo Mbeki:** Partly wins: an open agent. Still wants the mappings opened, and loses that.
- **Jonah Reyes:** Dissents. He wanted the lead to be builders on the new handset platforms. Overruled because the kit has not shipped and the team has no consumer skills. Mobile remains an observed option.
- **Dr. Yuki Harada:** Concurs, and worries about being drawn here because the last bet failed. Victor's check stands.
- **Hana Kowalski:** Concurs, and holds that mappings stay closed and the history is the asset.
- **Dr. Lena Okafor:** Concurs, and fears a thin layer on someone else's platform, again.
- **Samuel Brandt:** Concurs, and warns that time-sharing bureaus were absorbed by in-house machines. Large buyers may bring this in-house.
- **Ines Varga:** Concurs. The plan must pay under scenario A (about 45%) and survive B and C, so it is cheap to run, with shrink triggers set for that case.
- **Dr. Kofi Mensah:** Accepts, and records that this is the reliability pilot he has requested since 1996, finally leading. He wants it judged on buyers' actions.
