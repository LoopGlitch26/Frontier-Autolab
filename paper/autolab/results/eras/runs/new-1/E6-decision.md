# Board decision, 2020

**Bridgeworks**: Capability: pretrained language models (BERT in Search Oct 2019, GPT-2 staged release) make reading documents cheap, but cost, robustness and domain data are debated. Bottleneck: trusted, accurate extraction from messy contracts plus labeled domain data. Layer we aim for: a model-plus-data layer for document extraction. The Lease Reader is a small priced test of it. Value pooling there is speculation at about 25%, resting on one publisher.

- Wedge: Lease Reader: per-lease abstraction (term, rent, escalations) with a human check, sold to CPA firms ahead of ASC 842, built on a reusable fine-tuned extraction pipeline.
- First customer: Small and mid-size US CPA firms that prepare lease accounting for private-company clients; start with 40 named firms.
- Layer: Document-extraction model and labeled domain-data layer, tested first through per-lease transactions
- Plan: Year 1 (first 90 days): confirm the ASC 842 private-company date, then pre-sell to 40 CPA firms at $60-150 per lease and measure accuracy on 50 test leases. Deliver paid batches in under 7 days, with one engineer building a reusable fine-tuned extraction pipeline as a bounded option on the platform shift (the 2014 lesson). Year 2: if the test passes, add other repeating-document verticals and keep every corrected field as proprietary labeled data, because a document alone will be bundled (the 1996 lesson). Year 3: sell the data and model layer, a tuned extractor with an accuracy record, to software vendors and larger firms. If the test fails, drop the bet and keep the pipeline.

## Kills (what the company stops)
- Both NetWare backup bets (replay artifacts of 1990)
- Fine-Tune Ready Corpus
- Archive Label Pilot
- Model Drift Check
- Contractor ABC Evidence File (legal-advice licence risk)
- SKU Tariff Landed-Cost Sheet (no funding until paid orders)

## Keeps (what carries forward)
- Rule to score evidence, not plausibility
- Red-team kill criteria for each bet
- Dated-trigger durability test from the playbook
- Fixed-price, refundable priced-test discipline
- EU data-flow dossier idea as a dormant option
- Field-photo labeled-data idea as a watch item

## Kill criteria
- Kill if fewer than 6 of 40 CPA firms buy 10 or more leases at the target price within 30 days.
- Kill if accuracy on 50 test leases is under 95% on term, rent and escalation fields.
- Kill if the private-company ASC 842 effective date is confirmed deferred by more than 12 months before the first sale.
- Kill if more than 50% of decliners say lease software or a general assistant already does it for free or bundled.
- Kill if median delivery time per batch exceeds 7 days.

## Dissent
- Red Team: Bundling risk is high and the ASC 842 trigger is soft, so a priced test should not be read as validation.
- Chief Strategy Officer: All of this cycle's bets are bridges with no named destination, so confidence in the plan is only about 30% and the model-adaptation layer needs its own funded test.
- CTO: The bet should be a reusable model-plus-data layer, not a report, so the bounded engineering option must be funded in parallel.

## Red Team
- bet_4baf21dcfe76: Fails the general-assistant test: a customer can ask an LLM or use free CBP/HTS lookup tools and customs-broker quotes to get tariff classification and duty estimates; accuracy of HTS codes carries liability and brokers (licensed) own that work, so we either need a licence or must disclaim, which kills value. Phase One lowered some tariffs and deal terms could shift rates within weeks, making a static sheet stale. Whole case rests on one publisher (the briefing) with zero data on buyer spend or comparables. Value in a week is plausible, refunds easy, but the free workaround (broker, free lookup) is the real competitor. Kill if: Kill if fewer than 8 of 50 importers contacted agree to a paid order at $200+ within 21 days, or if a broker spot-check of 20 SKUs shows our duty figure differs from the broker's on more than 2 (10%), or if a free CBP/HTS lookup reproduces 80%+ of the sheet's content.
- bet_62618387e57a: Weakest on moat: model drift/robustness checks are what open-source libraries, cloud ML platforms and a general AI assistant plus a notebook can do; most 2020 buyers have few production models, so the buyer pool is tiny and the 2020 ML market is early. Fixed-price reports are consulting-style and get bundled (Playbook 1996: 70-80% bundling odds should lower priority). Delivering a trustworthy report in a week needs access to customers' models and data, which is a security and sales-cycle blocker. Single-source evidence, no buyer data. Kill if: Kill if fewer than 6 paid pilots from 60 contacts within 30 days, or if more than 50% of decliners say an open-source tool or their cloud vendor already covers it, or if median time to first delivered report exceeds 7 days.
- bet_371b46449c2b: Fails licence and general-AI tests: an ABC-test evidence file for worker classification edges into legal advice (unauthorised practice of law risk), and the free workaround is state guidance, employment lawyers, payroll vendors and an assistant drafting the same checklist. AB5 is a dated trigger, but Playbook 2002/2008 warn that deadlines give dates, not demand; AB5 already faces exemption carve-outs and lawsuits (Uber/Postmates), so enforcement is uncertain. Customers are anxious small businesses facing penalties, a mildly vulnerable moment; a fixed-price file that gives no legal protection could oversell comfort. Fairness needs clear no-guarantee labelling and easy refunds. Kill if: Kill if fewer than 10 of 60 California contractor-using firms pay within 21 days, or if counsel review says the product needs a licence or must be framed as legal advice, or if more than 30% of refunds are requested, or if 2 or more AB5 exemptions/injunctions cover over 40% of the target segment.
- bet_30deda0f4a78: Archive labeling for publishers: buyers (small publishers/archives) have thin budgets, and a general model or free tools (and 2020 pretrained BERT) do labeling cheaply; pilot value in a week is doubtful because labeling quality needs iteration. Hindsight risk: assuming pretrained models make labeling easy and a business. Bundling by labeling-tool vendors (Labelbox, Prodigy, AWS Ground Truth). Single publisher, 5 claims, no spend data. Kill if: Kill if fewer than 4 of 40 publishers pay for a pilot, or if a general pretrained model on the 50-document side test hits within 5 points of our labeled accuracy, or if first delivery takes over 7 days.
- bet_c43469d4dbc0: Fails the free-alternative test: EDGAR exhibits, open clause datasets and in-house paralegal labeling already supply this, and a $1,500 one-off dataset is consulting-like and bundleable by contract-review vendors (Kira, Luminance) per Playbook 1996/2014. Legal data carries confidentiality and licensing problems, so building a corpus from real contracts could breach rights. Customers (legal teams) rarely buy labeled datasets; they buy tools. Recommend kill. Kill if: Kill if fewer than 5 of 40 legal-tech/legal teams pre-pay $1,500 within 30 days, or if 3 or more of 10 interviewed buyers name a free dataset as sufficient, or if licensing review finds over 20% of source documents lack clear reuse rights.
- bet_265151868a24: Anachronistic: NetWare was legacy by 2020 (extrapolation from background knowledge, ~80% confidence), and cloud is the default per the briefing; buyer pool near zero. Verified restore is a feature incumbents bundle (Playbook 1990). Already failed; it is a replay artifact contaminating the cycle, and it looks like a leftover from the 1990 cycle rather than a 2020 idea. Kill if: Already dropped. Kill if NetWare share among 5-25 PC offices is under 30% (almost certain, likely below 2%) or if fewer than 3 deposits come from 50 contacts.
- bet_84205ad6362e: Same legacy-platform problem as the prior NetWare bet with a rebranded evidence gate; it failed all three gate points. Ransomware pain is real but points to modern cloud/SaaS backup, where Veeam, Backblaze and Datto are strong. Keeping two near-duplicate bets wastes the 8-bet cap and hints at anchoring on the 1990 Playbook rather than the 2020 evidence. Kill if: Already dropped. Kill if identifiable NetWare offices number under 500 nationwide or fewer than 3 of 50 contacts pay a deposit.
- bet_1daa40535013: Strongest of the set but still unproven. The ASC 842 trigger is soft: the FASB deferred private-company effective dates (a delay was under discussion by late 2019, and the FASB did propose and then finalise a deferral to 2021 around mid 2020), so the dated trigger may not create demand in the window (Playbook 2008: test trigger durability). A general assistant or lease-accounting software (LeaseQuery, CoStar, Visual Lease) can abstract leases, and CPA firms are conservative about accuracy and liability. Bundling risk is high. Value within a week is possible per lease. Caution: the knowledge that the deadline slipped is hindsight; at the 1 Jan 2020 decision date only the proposed deferral was public. Kill if: Kill if fewer than 6 of 40 CPA firms buy 10+ leases at the target price within 30 days, or if abstraction accuracy on 50 test leases is under 95% on key fields (term, rent, escalation), or if the private-company effective date is confirmed deferred beyond 12 months before the first sale.

## Predictions
- Fewer than 6 of 40 CPA firms contacted will buy 10 or more leases at $60-150 within 30 days of the pitch. (by 2020-06-30): 0.6
- The FASB will confirm a deferral of the private-company lease-standard effective date beyond 12 months. (by 2020-12-31): 0.55
- At least one lease-accounting software vendor will ship or announce automated lease abstraction using pretrained language models. (by 2021-12-31): 0.6

## Claims (checked by code)
- proven: score {"bet": "bet_1daa40535013", "value": 54.7} (bet_1daa40535013 scores 54.7, computed by code)
- proven: score {"bet": "bet_371b46449c2b", "value": 49.1} (bet_371b46449c2b scores 49.1, computed by code)
- proven: score {"bet": "bet_4baf21dcfe76", "value": 47.2} (bet_4baf21dcfe76 scores 47.2, computed by code)
