# FRONTIER LAB BOARD DECISION: ERA E9 (January 2040, forecast)

Attendees: Mira Castell (CEO), Dev Anand Rao (CTO), Dr. Lena Okafor (Chief Scientist), Tomas Weil (CSO), Victor Hale (Red Team). Tags: F = FACT, E = EXTRAPOLATION, S = SPECULATION; H/M/L = confidence. Everything about 2040 is E or S. The briefing is a projected base case from 9 Dec 2026. We have not observed 2027-39 and do not know whether Cover survived.

## 1. Transcript Highlights

**Hale on Frontier's Thesis 1 (Interlink Settle):** "Three attacks. One: Harada's own estimate is 50% that agent disputes between firms are frequent enough to need a third party (E-L). That is a coin flip dressed as a layer. Two: the 'why now' is stablecoin plumbing (E-M, 60%), and the briefing says nothing about agents settling between firms. That is a hindsight-flavoured story we wrote because it fits. Three: payment networks and issuers bundle disputes, as card networks did with chargebacks [E2]. A neutral dispute layer that holds no funds is informing-only [E4]."

**Harada:** "Conceded on one and three. Settle must take a fee on settlement or hold escrow, or it dies. I will not defend the frequency claim past 50%."

**Hale on Product's Thesis 1 (Flex) and Market's Thesis 1 (Queue):** "Two departments, one theme: power. It is the best-supported curve in the briefing (F-H for the IEA 2024 figure, E-M 65% for 2040), and we passed on it in E8 on cycle length. Now we pick it because the other layers look worse. That is selection for confidence, not for payoff. Also, both memos admit the join key sits with grid operators (a permission, not an asset), and both name hyperscalers as customers and bundlers. And Priya, your 'why now' cites a 2030 doubling. We have no 2040 observation of it."

**Nair:** "Fair on the hindsight risk. But Flex and Queue differ from Cover in one way: the developer's connection date is a forcing function. Attestation sits on the revenue path, which [E4] says gets paid first."

**Ortiz:** "Name who signs. The developer signs, because the commitment gets them connected sooner. Our buyer feels the cost in months, not in policy terms."

**Hale:** "That is one buyer type with an unobserved regulatory link. And an AI capex correction of 25% (S-M) lands on that buyer's budget directly. Elise says the margin pools with whoever owns queue position and the substation. You are a scheduler with a nicer name."

**Laurent:** "Then we do not sell a scheduler. We sell the filing-and-study service, which has revenue today, plus the attestation record, which compounds. If a grid operator will not read our output within 6 months, the attestation step stops [E7]."

**Weil:** "Hale's real point is that the seventh and eighth measurement identities share a failure. Our only exits from 'informing' were the warranty and a paid service on the critical path. So the lead must be a service the developer already pays for, with attestation layered behind it."

**Hale on Market's Thesis 2 (Ladder):** "A credential with no named payer (S-L) is a counter-thesis funded to satisfy our own [E3] rule. Funding a weak option to prove we are not overfitting is theatre."

**Castell:** "Agreed that Ladder is weak. We fund no Ladder. We keep Settle as the only option, and it has an exercise trigger. The lead is Queue, built as a revenue-path service first."

## 2. DECISION (CEO: Mira Castell)

### Company name and identity
**Interlink Queue.** *"We get stalled power-hungry developers connected sooner: interconnection filings and study response today, verified flexible-load commitments the grid will accept next, with no licences, no generation and no balance-sheet risk."*

### Reinvention thesis (the chain)
- **Capability:** Agents handle interconnection filings, study review and load forecasting cheaply (E-M, 65%). Compute workloads can be shifted or shed at modest cost (E-M, 65%). Real-time verification to settlement-grade standards is less certain (E-L, 40%).
- **Adoption:** Data centres draw 4-6% of global electricity (E-M, 65%, building on FACT-H: 415 TWh in 2024, roughly doubling by 2030). Developers accept conditional or flexible connections to reach power sooner (E-M, 55-60%).
- **Bottleneck:** Grid connections, not chips (E-M, 65%). Utilities will not grant speed on an unmeasured promise of flexibility (E-M, 55%).
- **Layer we own:** The developer-side filing service and the flexibility commitment record. The grid-side obligation sits with a utility or aggregator (S-L). This is a layer downstream of the grid owner. We record that plainly [E7].
- **Data:** Metered curtailment joined to operator dispatch and settlement outcomes. The join key sits with grid operators, so this is a permission, not an asset [E8]. Cross-site queue and curtailment benchmarks, which no single hyperscaler can see (S-L), are our only claim to a data position.
- **Next capability:** Standards-recognised flexibility products, then dispatch-grade forecasts that share avoided upgrade cost (S-L).

**New-founder test:** A founder in 2040 starts with an interconnection-study service and a utility relationship, not a verifier (E-M, 55%). We become that founder.

**Survival branch (Mehta's 30% that Cover's team and data survived, S-L):**
- *Survived:* reuse the tracing and attestation engine as metering. Insurance customers do not transfer.
- *Did not survive (E-M, ~70%):* rebuild from the open harness and published schema, with a lean founding team hired from the acquirer's alumni. The Playbook is the main carried asset.

**Bundling date and ceiling:** Hyperscalers and developers can bundle flexibility contracting by about 2043 (E-M, 55%). What remains is the filing service, cross-developer benchmarks and the operator's first reading. Recorded ceiling: about $20-60M, acquired by a grid-software or interconnection firm, aggregator or developer (E-L), with roughly 40% acqui-hire or wind-down risk. We do not claim a larger one.

### KILL
- Cover as an identity: the benchmark, the warranty line and carrier search.
- Any measurement-only or dashboard-only offering [E4].
- The Load watch as a separate item, absorbed into Queue.
- Ladder: unfunded, noted as a watch of zero spend.
- Licences, generation and risk held on our balance sheet.

### KEEP
- Tracing engine, evidence record, decision log and reviewer workflow, repurposed as metering and attestation.
- The open harness and published schema, with benchmark data closed.
- Team (cap 18), the Playbook, and any outcome data from Cover if it survived.

### Wedge product
A filing and study-response service for one grid region, plus metered flexibility attestation for developers with stalled projects. Revenue is priced on months saved. About 10 people build it in 9 months (E-M, 55%). We state year-3 sampling and review share at half of today's and price on delay cost, not hours [E7].

### First customer
An interconnection or energy lead at a mid-sized developer with a stalled project (S-M on willingness to pay). One named grid operator or aggregator first reading by month 6 (S-L).

### 3-year plan
- **Year 1:** Ship the filing service. 3 paying developers by month 9. Operator first reading by month 6.
- **Year 2:** First attested flexibility commitment accepted by one operator, with the join to its settlement data.
- **Year 3:** Operator or standards recognition, or a sale into the 2040-42 window while developer budgets are healthy.

**Funded option (capped, about 10%):** Interlink Settle, merged with the counterparty ledger. Settle must hold escrow or take a settlement fee. Trigger by month 12: two outside adopters of the schema and one paid cross-firm dispute pilot. Otherwise it is closed.

### Capital need
$6-8M for 24 months, with a 12-month cash floor, sized to survive without a second tranche. Prefer strategic money from a developer, infrastructure fund or grid-software firm (E-M). The briefing's 25% capex correction (S-M) must be survivable. If no operator first reading or financing closes by month 6, cut to 8 people on the filing service only.

### Kill criteria (board re-vote)
1. No grid operator or aggregator first reading by month 6: stay a filing service and drop attestation.
2. Fewer than 3 paying developers by month 9.
3. The operator refuses to share settlement data (a join key we cannot get) by day 90: treat the data as a feature.
4. A hyperscaler or large developer ships equivalent flexibility contracting and pilots move.
5. Filing service gross margin below 50%, or agents commoditising filings so price per filing collapses.
6. A 25% capex correction cuts developer budgets with less than 12 months of cash.
7. The Settle option misses its month-12 trigger.

### Org changes
- **Rao** owns architecture and the grid-data security work.
- **Reyes** owns the wedge and the first developers.
- **Ortiz** owns developer and operator sales.
- **Nair** owns the 9-month ship date.
- **Kowalski** owns the metering and attestation stack and the Settle extension.
- **Okafor** owns forecast and curtailment verification quality.
- **Mensah** owns the 90-day operator-join test.
- **Laurent** owns pricing against delay cost and the filing margin.
- **Mehta** owns the raise, the cash floor and the sale window; the carrier search closes.
- **Mbeki** owns the Settle schema-adoption trigger.
- **Harada** continues the capability scan.

### Dissent log
- **Victor Hale:** dissents. An eighth identity chosen because power is the best-supported curve, and attestation depends on an operator not yet in the room. Accepted as standing risks, and criteria 1, 3 and 4 are his.
- **Dr. Yuki Harada:** wanted Settle as the lead. Overruled: 50% frequency and bundling risk (E-L).
- **Dr. Elise Laurent:** wanted a funded Ladder or a flexibility-settlement product without the filing service. Overruled: the filing service is the revenue-path first step.
- **Jonah Reyes:** doubted any bet on the "uneven diffusion" briefing. Accommodated by selling to developers, not utilities.
- **Samuel Brandt:** warned that measurers get bundled. Accepted, which is why filings come first.
- **Priya Nair:** doubts the 9-month ship date for operator-grade metering. Accommodated by gate 1.
