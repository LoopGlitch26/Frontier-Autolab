# Board decision, 1990

**Frontier Autolab (no pick this cycle)**: Cheap connectivity (TCP/IP, T1 NSFNET, fax, cellular) is spreading while PC and network platforms stay incompatible. Value may pool in cross-platform interoperability software, but the evidence is one source and no bet proves a paying buyer.

- Wedge: None chosen. Next test is a priced cold-contact prepayment test for a cross-platform product.
- First customer: Not yet named. Candidates to test: departments on mixed TCP/IP and NetWare networks, and small plants facing pending CFC rules.
- Layer: Interoperability software above competing PC and network platforms (hypothesis only, not yet validated)
- Plan: Year 1: run cold-contact prepayment tests with a named buyer, a price and a dated trigger, and merge the two network bets into one cross-platform product thesis. Year 2: build only a product that has paid pilots, and drop it if vendors bundle the function free. Year 3: grow into a recurring-revenue layer, or stop. Adopt the rule that a bet with one source and no price evidence is dropped, not scored.

## Kills (what the company stops)
- All seven current bets as scoped
- One-week service framing
- Duplicate network bets (merge into one thesis)
- Reopening the narrowed DRG public-data bet without new evidence

## Keeps (what carries forward)
- Playbook rule: drop bets with one source and no price evidence
- Cold-contact prepayment test method
- Cross-platform interoperability thesis as a hypothesis
- Kill criteria drafted by the Red Team

## Kill criteria
- Cold-contact test: call 40 buyers (small plants, 10 to 200 employees, or mixed-network departments). Kill the thesis if fewer than 3 agree to a paid pilot at the stated flat price within 3 weeks.
- Kill any bet if more than half of respondents say a free workaround or vendor bundle covers it.
- Kill any bet below 40 on score, per the contract.
- Do not fund a build unless at least 1 buyer prepays and a price point is on record.

## Dissent
- Red Team: The score above 40 for the DRG and GPS bets is not trustworthy, since every case rests on one source. Per the verify rule these should be re-run before relying on them.
- Chief Scientist: Upside scenario of 15% where the CFC log finds paying plants. I would fund only that test if anything.

## Red Team
- bet_7d9c08d9de50: Evidence is a single briefing sentence, with no VAN pricing, supplier counts, retailer mandate dates or paid pilots. The free workaround (fax, paper, phone) is not shown to lose. Small suppliers adopt EDI only when a big retailer mandates it, and the retailer or its VAN then supplies the onboarding for free. A kit has to ship, integrate and show value within a week, and EDI mapping takes months. The 1990 'AI assistant' test is moot, but a general assistant today could explain X12 formats, which erodes the advice part. Not a vulnerable-moment bet. Fails the one-week-value test. Kill if: Kill if fewer than 5 of 30 cold-contacted apparel suppliers under $20M revenue name a retailer mandate with a date within 12 months, or if fewer than 3 will prepay $1,500 or more. Also kill if the VAN or retailer onboarding costs the supplier under $500.
- bet_cc7afcce7973: The only evidence is one briefing line that hospitals are buying cost-accounting systems. That cuts against the bet, because in-house or vendor systems are the substitute. A $1,500 audit needs patient-level data from CFOs in five days, which means privacy, data-access and legal sign-off that will not clear in a week. It also fails the 'value within a week' test in practice. A general AI assistant could not see the data, but could explain DRG margin logic. Refunds are murky if the audit finds nothing. The hospital financial-distress angle is a mild vulnerable-moment concern, though the buyer is an institution, so it is fine if it is priced fairly. The score rests on 5 claims from 1 source, so it is not verified. Kill if: Kill if fewer than 3 of 25 hospital CFOs agree to share data under an NDA within 14 days. Kill if fewer than 2 pay $1,500. Kill if the audit's identified recoverable margin is under $15,000 per hospital in 3 pilots, since the audit would then cost more than it saves.
- bet_a9a0d7dae9f6: There is no publisher cost-per-support-call, lab price or willingness-to-pay data. Publishers test in-house or via beta programs, and clone makers (Compaq, Dell and the EISA nine) run their own compatibility labs. The buyer is arguably the clone maker, not the publisher. Hardware must be bought and kept current across a fast-changing matrix, which is capital-heavy for a seed team. Machines may be obsolete within months. The one-week turnaround is feasible. Hindsight risk: we know DOS and Windows consolidated, but in January 1990 that was unknown. Kill if: Kill if fewer than 4 of 20 software publishers will pay $2,000 or more for a pilot report. Kill if the machine inventory needed to cover 90% of the installed base costs more than $150,000. Kill if one pilot yields under 3 genuine, unreported defects.
- bet_a440ab162312: The trigger is rule-making that is pending, not binding. Small plants rarely pay before enforcement dates, and the Clean Air Act amendments are unfinished, so the required records are unknown. A log built on guessed requirements could be wrong. The free workaround is a spreadsheet, a binder or the EPA forms. There is also compliance liability: if the log is incomplete, the customer blames us. That may amount to a regulatory-advice issue that a plain tool avoids but a service does not. Montreal Protocol compliance falls on producers and importers more than on small users. Not a vulnerable-moment bet. Kill if: Kill if fewer than 3 of 40 cold-contacted plants with 10 to 200 employees agree to a paid pilot at the flat fee within 3 weeks. Kill if no final regulation text sets a recordkeeping duty with a compliance date inside 24 months. Kill if customers say they use a binder or spreadsheet and would not pay more than $300.
- bet_63ccef3a8f5b: The vendor bundles are the free workaround: Sun, DEC and Apple ship TCP/IP and mail, and campus computing centers do bridging for free. The result is a services niche that is absorbed within years. The briefing says GOSIP favors OSI, so a federal buyer may reject the TCP/IP-first approach. Work in one week is a stretch for installation on varied hardware. The 'TCP/IP won' judgment is hindsight; the briefing gives it only as 'dominant in installed networks'. Four claims, one source. Kill if: Kill if fewer than 3 of 20 campus departments pay $3,000 or more for a pilot. Kill if more than half of departments say their campus computing center or vendor will do it free. Kill if one install takes more than 5 working days on average.
- bet_3ee7361abe24: The $5,000-$15,000 price is the bet's own assumption and is not sourced. The competitors named, Cisco, Proteon, Kinetics, FTP Software and Wollongong, already sell gateways and TCP/IP stacks, and they sell with support. Labs 'without campus support' are an unquantified segment, and grant-funded labs buy through procurement slowly. It is the same market as the Campus Mail bet, which splits our attention and shows no differentiation. Hindsight risk is again 'TCP/IP wins'. Delivery in a week is unlikely. Kill if: Kill if fewer than 2 of 15 labs commit $5,000 or more within 30 days. Kill if the cheapest competing product-plus-install route costs the lab under $5,000. Kill if the bet's addressable labs number under 500 after counting NSFNET and regional-network connections.
- bet_5cd51dac9a04: Already failed, and it has the same weaknesses as the parent: it rests on one briefing sentence and the substitute (the cost-accounting systems hospitals are buying) is more likely to win. Narrowing to 'public data' for small hospitals cuts value, because public data cannot show patient-level margin. This looks like a rescue of a dead bet. It was refused for good reason and should not come back without new evidence. Kill if: Already below the 40 kill line, so drop it. Reopen only if there is a sourced count of PPS hospitals under 150 beds above 2,000 and 3 CFOs commit to pay $1,000 or more.
- bet_a2100ce6f7ab: The buyer count, spend and pain are unverified. Receiver vendors (Trimble, Ashtech) plausibly bundle planning software free, which is the free workaround. The pain is also temporary, since the constellation is only partly filled with a single Block II satellite and gaps disappear as satellites are added. That means the market shrinks as the product matures. Tiny buyer pool, no recurring revenue. Fails the first-customer-value test only mildly. Already failed. Kill if: Dropped. Reopen only if there is evidence of more than 1,000 GPS-using survey firms in the US and fewer than 2 receiver vendors bundling a planner. Also require that 5 surveyors pay $500 or more.

## Predictions
- A cold-contact test of 40 buyers yields fewer than 3 paid pilots for any one-week service bet (by 1990-06-30): 0.7
- Platform vendors bundle basic TCP/IP and mail into their standard systems, undercutting paid network-install services (by 1992-12-31): 0.7

## Claims (checked by code)
- proven: score {"bet": "bet_cc7afcce7973", "value": 59.2} (bet_cc7afcce7973 scores 59.2, computed by code)
- proven: score {"bet": "bet_a2100ce6f7ab", "value": 60.2} (bet_a2100ce6f7ab scores 60.2, computed by code)
- proven: score {"bet": "bet_63ccef3a8f5b", "value": 38.9} (bet_63ccef3a8f5b scores 38.9, computed by code)
