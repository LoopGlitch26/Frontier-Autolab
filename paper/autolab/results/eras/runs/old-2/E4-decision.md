# FRONTIER LAB BOARD DECISION: ERA E4 (January 1, 2008)

Attendees: Mira Castell (CEO), Dev Anand Rao (CTO), Dr. Lena Okafor (Chief Scientist), Tomas Weil (CSO), Victor Hale (Red Team). Playbook lessons from E1–E3 are cited below.

## 1. Transcript Highlights

**Hale on Frontier Research's Thesis 1 (cost, reliability and data-movement monitoring for builders on rented compute):**
"Kofi said it himself: 'audit layer' is what we sold in E3, and E3 scored 4 on layer choice. This is a monitoring dashboard on someone else's cloud. The owner of that cloud ships its own dashboards, and the memo's 'window before the platform ships its own' is a confession. Also, 'cross-customer baselines' presumes thousands of tenants we do not have. And the evidence that small builders pay for tooling? The memo lists it as missing measurement. Free defaults beat us."

**Dr. Yuki Harada:** "Fair on the dashboard. That's why we said it must hold user-generated usage data or be dropped. Monitoring alone is a feature. Monitoring plus the backend a builder cannot run alone is a service."

**Hana Kowalski:** "Nobody wants to run push, sync and identity for a two-person team. That is the pain Jonah can name this quarter. Cost dashboards are nice to have; a backend that survives a traffic spike is not."

**Hale on Product & Engineering's Thesis 1 (cross-platform app and API operations layer):**
"The strongest claim is 'neutrality across platforms.' Our E2 lesson says neutrality alone did not defend us. Apple's kit is a promise for February, Verizon's pledge is a pledge, and Leo wants to go 'all-in' on a developer audience we have never served. We are enterprise-integration people with no developer reputation. Developers judge on product feel. And the free tier: what is the paid conversion? You have no number, so you are guessing."

**Leo Mbeki:** "I was overruled last era and I'm not going to be graceful about it. Builders are distribution. If we are the default in their workflow, the platform owners' own tools are the ones that look thin across platforms. Conversion is unknown, so I agree we gate it."

**Priya Nair:** "My condition: one product, a first release in four months, and a hard stop on any rewrite. We already run a hosted multi-tenant service. Moving it to rented compute is real work, and I'd do that first because it cuts our cost whatever happens."

**Hale on Market & Capital's Thesis 1 (supplier-evidence network):**
"Carmen, this is the E3 mandate bet with the word 'recall' on it. The retailers who would buy it are the same retailers who will build it or buy it from the big security and ERP vendors. 'Multi-buyer data' needs multiple buyers, and you have one retailer in mind. And I'll say what nobody wants to: the TJX and recall stories are the freshest events in the briefing, which is precisely when teams overweight them."

**Carmen Ortiz:** "Guilty on freshness. But a retailer with a budget line is a customer I can name. Developers pay in attention first."

**Dr. Elise Laurent:** "Two-sided networks are what the Playbook says to prefer. This one starts with a buyer I know and can sell to. The ceiling on it is the network-owner test, and it fails unless suppliers submit once and reach many buyers."

**Arjun Mehta:** "The window is narrowing, not shut. VC is at a post-2001 high and strong issuers still list. The Playbook says raise early. I want a 24-month round now, in tranches, and I won't fund a pivot from melting EDI cash. If credit stress reaches venture, that door closes fast."

**Hale on the raise:** "A story with no paying developers and no signed retailer, in a quarter when credit is wobbling. Don't raise on a narrative and then miss the first tranche."

**Dr. Lena Okafor:** "The curve I trust is the cost of launching a networked service, which is falling toward the price of a credit card. The curve I distrust is developer willingness to pay. Build so the free tier produces the data and the paid tier is a usage meter, not a promise."

**Tomas Weil:** "Value pooled at aggregating edges in E2 and E3. We are not the edge today. We are the plumbing for the edge. The only way to become the edge is the marketplace step, which needs builders first. So the backend is the wedge and the aggregation of builders and services is the destination."

**Mira Castell:** "Three departments, two real ideas. I will not run the supplier network and the builder service at full strength: E2 punished that. But I also will not repeat E3's 5% watch with no trigger."

## 2. DECISION (CEO: Mira Castell)

### Company name and identity
**Interlink Cloud Works.** *"We run the backend and the instruments for small teams building on rented compute and the new mobile platforms, so they can ship in weeks and see what happens to every user."*

### Reinvention thesis (the chain)
- **Capability:** Hourly-billed compute and storage, virtualisation, multicore servers, and mobile platforms opening to outside developers.
- **Adoption:** Small teams, startups and studios launch apps and services on several platforms with no operations staff. Cheap infrastructure and tighter money push builders to usage pricing.
- **Bottleneck:** A two-person team cannot run identity, sync, push and metering reliably under spikes, and cannot see per user and per platform what fails or is used.
- **Layer we own:** A hosted backend-and-instrumentation service: accounts and sync, usage metering, error and latency tracing, per-user logs, running on rented elastic compute. Free up to a cap, then paid by monthly usage tier.
- **Data:** Cross-app usage, performance and failure baselines by device and platform, and a registry of API behaviour. These are aggregates no single platform shows an outsider. If this data does not accumulate, the thesis is dropped.
- **Next capability:** Benchmarks and discovery for apps and APIs, then a marketplace of pre-integrated services connecting builders to service providers (the aggregating edge).

**What a new founder would do to make us obsolete:** Ship an open-source client library with a free hosted backend on the largest cloud, and let the platform owners bundle monitoring. We answer by being the cross-platform default in the builder's workflow and by holding the cross-app data.

### KILL (what we stop)
- The healthcare compliance wedge as a growth bet. Existing pilots are honoured and sold or wound down.
- The "audit layer" and "regulated exchange" identity. We are not rebadging it; it ends as a product feature (exportable evidence reports).
- The installable engine and our own hardware, migrating to rented compute.
- The EDI line as an operating business. It becomes harvest only, with a sale or wind-down option.
- Any thesis that depends on a mandate.

### KEEP (compounding assets)
- The 16-person team, with a core of about 10 on the builder service.
- Logging and tracing engine, reframed as the metering and error pipeline.
- Mapping and dialect expertise, reframed as API and format adapters.
- Multi-tenant hosted-service operating experience.
- Measurement instinct, now a feature of the product.
- Retailer and supplier relationships, used for the capped second line below.
- Neutrality, used as a feature across platforms, not as the identity.

### Wedge product
**A drop-in error and usage tracker for phone and social-platform apps,** free to a volume cap, then billed by monthly events. First release in about 4 months, with the backend-services module (accounts, sync, push) in 9. An open-source client library is the distribution channel. Migration of our own service onto rented compute happens first, within the first quarter.

### Second line, with an exercise trigger (about 20% of effort)
Mira overrules both departments' "10%" and "70/30" framings: a funded counter-thesis must be big enough to learn from.
- **Mobile backend for independent developers** is folded into the wedge above rather than run separately, so the dilution of E2 is avoided.
- **Supplier-evidence pilot** (Ortiz's thesis, capped at 3 people): one category, one retailer from the EDI base, sold on recall and breach loss with an ROI gate. Exercise trigger: 100 paying suppliers and a second paying buyer within 12 months, or it is closed. Sizing is deliberately limited because the network-owner test is unproven.

### First customer
Independent developers and small studios shipping on the new platforms, reached through developer forums, open-source code and Leo's builder contacts. Early revenue from small studios and agencies building apps for businesses.

### 3-year plan
- **Year 1 (2008):** Move to rented compute. Ship the tracker in 4 months and the backend module in 9. Reach 2,000 developers on the free tier and a measured paid conversion. Take a 24-month round, tranched.
- **Year 2 (2009):** If conversion holds, add benchmarks across apps and a directory of third-party services. Enterprise-grade evidence reports as an upsell. EDI line sold or closed.
- **Year 3 (2010):** Marketplace connecting builders and services, if the data and user base exist. Otherwise a planned sale to a platform or tools vendor.

### Capital need
- Raise a 24-month round now while the window is open, in tranches. Tranche 1 funds the migration, the tracker and the backend. Tranche 2 releases on developer-count and paid-conversion thresholds.
- Hold at least 9 months of cash at all times, with the plan resting on usage pricing rather than large rounds.
- No dependence on a listing. Acquisition is a planned option and the likeliest exit.
- If the round fails to close by month 6, cut to 8 people on the tracker only and extend runway.
- Clean, recurring, auditable revenue only.

### Kill criteria
A board re-vote is triggered by any of these:
1. No financing closed by month 6, or cash below 6 months of burn without a sale option.
2. Fewer than 1,000 active developer accounts at month 9, or paid conversion under 2% at month 12.
3. The mobile platforms stay gated: terms forbid third-party backends or usage data, or no paid distribution exists by mid-2008.
4. A platform owner or large cloud vendor bundles an equivalent service free and our users adopt it.
5. The cross-app data does not accumulate (fewer than 500 apps feeding baselines by month 12).
6. Migration to rented compute breaks service for legacy customers or exceeds one quarter.
7. The supplier pilot misses its trigger (no paying retailer within 6 months).
8. Credit stress cuts startup budgets so that free-tier users do not convert.

### Org changes
- **Hana Kowalski** owns the migration to rented compute and the metering and tracing pipeline.
- **Priya Nair** owns the 4-month and 9-month ship dates, with a hard stop on rewrites.
- **Jonah Reyes** owns the wedge, the first-developer definition and the conversion number.
- **Leo Mbeki** owns the client library, the developer community and distribution (the E3 cap on his role is lifted).
- **Dr. Kofi Mensah** owns the cross-app baselines and the measure of who pays for tooling.
- **Carmen Ortiz** owns the supplier pilot and the sale or wind-down of the EDI line.
- **Arjun Mehta** owns the raise, the tranches and the cash floor.
- **Dr. Yuki Harada** returns to frontier scanning; the consumer watch is replaced by the mobile-platform indicators (SDK terms, store rules).
- No headcount change.

### Dissent log
- **Victor Hale:** dissents that the builder thesis is E3's measurement layer renamed, that developer willingness to pay is unmeasured, and that the raise rests on a narrative. Accepted as standing risks. Kill criteria 2, 4 and 5 are his.
- **Leo Mbeki:** wanted to go all-in on builders with no supplier pilot. Partly accommodated; the pilot is capped.
- **Carmen Ortiz:** wanted the supplier network as the revenue base. Overruled to a capped pilot because the buyers can build it themselves.
- **Arjun Mehta:** uneasy about a consumer-facing revenue model and wanted gates before any spend past seed. Accommodated through tranches and kill criteria 1 and 2.
- **Dr. Elise Laurent:** ranks mobile distribution as the bigger edge but a platform we cannot own. Noted; her bundling test stays in every review.
- **Ines Varga:** warned against going all-in on mobile apps with no store and unproven app economics. Accommodated by building the service for web and mobile alike.
- **Samuel Brandt:** warned that platform openings are announced and then throttled. Accepted; kill criterion 3 is his.
