# Board decision, 2008

**Frontier Mobile Assurance (working name)**: Capability: phones are opening to outside developers (iPhone kit promised for February, Open Handset Alliance, Verizon openness). Extrapolation at about 30% confidence. What breaks: many handset types and carriers make real-world behavior hard for small agencies to verify. Layer we own: independent real-device verification for mobile builders, starting as a service and moving toward a recurring product if repeat demand appears.

- Wedge: One-week fixed-price real-device mobile test report with a ranked fix list, with a re-check option for repeat buyers
- First customer: Small web and mobile agencies with 5-30 staff building client mobile sites and apps in the US and UK; the count is not measured, so the first test samples 40
- Layer: Independent cross-device test and verification for mobile builders
- Plan: Year 1: run the staged quote test with 40 agencies, deliver paid reports by hand on a small device kit, and measure repeat orders and device cost per report. Year 2: if demand holds, productize re-checks and a remote device queue, and widen to the new platforms as their terms become public. Year 3: raise a larger round only if repeat purchase is proven, aiming at a recurring cross-platform test layer. Otherwise stop or pivot to the layer evidence supports.

## Kills (what the company stops)
- bet_dfd96922ee69 and bet_0038a791d53f (CPA reconciliation duplicates, below the kill line)
- bet_2d4a18a3da90 (below the kill line, bundled two theses)
- Parked: AWS bill audit, supplier paper-trail check, upload evidence report, SOX evidence pack (thin services with free substitutes and no spend evidence)

## Keeps (what carries forward)
- Layer-thinking analysis of the mobile opening
- Briefing-based trigger list (February kit, Open Handset Alliance, Verizon)
- Frontier Trust assets: staged-test discipline and kill criteria
- SOX and AWS ideas as parked options with their kill criteria

## Kill criteria
- Fewer than 5 of 40 agencies request a quote
- Fewer than 3 paid reports within 6 weeks
- Device cost per report above 40% of the price
- Apple's February terms cover distribution and billing and fewer than 2 agencies still say they would pay
- Fewer than 2 repeat or re-check orders from the first 3 paid buyers by week 12

## Dissent
- CTO: Wanted the platform layer half of the iPhone bet tested, which is not available because it scored below 40. I chose the highest-scoring mobile bet and will watch for developer demand.
- Chief Strategy Officer: Wanted to drop all thin service wedges, including this one. I keep it only as a cheap staged test with hard kill criteria.
- Red Team: Warned of thin margins from device cost, emulator substitutes and the kit narrowing multi-device pain; these are built into the kill criteria.

## Red Team
- bet_471551683b77: Fails on buyer existence and timing. In Jan 2008 AWS is beta; few startups spend $1,000+/month, so the savings pool is tiny and a one-week audit fee is a large share of it. The free workaround is reading your own bill, and AWS billing is simple at this scale. Needs usage-report access (security/trust friction) and a savings list is not verifiable within a week. All 7 claims come from one briefing with no spend data. Fails test 1 partly: a general assistant or a forum post can list savings tips (note: in 2008 no such assistant exists, but a blog or docs would substitute). Passes licence and refund tests. Hindsight risk: choosing cloud cost because we know AWS later became huge (FinOps). Kill if: Kill if fewer than 3 paid audits from 8 sales conversations in 6 weeks, or median buyer AWS spend under $1,000/month, or under 10% of 60 contacted startups confirm they spend over $1,000/month on AWS.
- bet_cc7d8755eb92: The trigger (2007 recalls) hits large retailers and brands, not small importers who cannot be assessed from paper in a week. A paper-trail check does not verify real supplier quality, so value in week one is unprovable, and liability/reputation exposure if a checked supplier later fails. Free retailer and trade-association checklists and existing inspectors (SGS, Intertek, QIMA-style) are substitutes. No spend evidence; single source. Refunds are messy if the buyer claims the check missed a defect. Borderline on the licence/insurance test: errors-and-omissions exposure is real. Kill if: Kill if fewer than 4 discovery calls from 60 contacts, or zero paid checks by week 6, or over 50% of prospects say a retailer-supplied checklist or existing inspection firm already covers it.
- bet_551ac6ed97fa: Willingness to pay unproven; emulators and in-house handsets are the workaround, and agencies already buy a few phones. The iPhone SDK (Feb 2008) will shift work toward one platform, shrinking the multi-device fragmentation pain, and device labs are capital-intensive, which fights seed scale. Value in week one is plausible, and refund is easy, so it passes those tests; it likely fails on margin and defensibility. Test-report gap is also hit by carriers and OEM programs. Kill if: Kill if fewer than 5 of 40 agencies give a quote request, fewer than 3 paid reports in 6 weeks, or device cost per report exceeds 40% of the price.
- bet_aa20b4616741: Price and buyer assumptions ($300-$1,000, 20-200 titles) are invented and not in the cited claims. Large rights holders already have BayTSP, Audible Magic, MarkMonitor; YouTube takedown forms are free, and small producers can file DMCA notices themselves. Evidence reports may need legal-grade chain of custody, drifting toward legal services (possible licence/liability issue). Value in a week is questionable since takedowns, not reports, are the value. Hype: Viacom v. YouTube is a mega-case that does not transfer to small producers. Ethical note: pitching fear to small creators is mildly exploitative if reports do not lead to removal. Kill if: Kill if fewer than 3 of 30 small producers confirm any current spend on enforcement, fewer than 2 paid reports in 6 weeks, or takedown success after report is under 50%.
- bet_c2aa815840ce: Soft enforcement (auditor attestation not required for small companies yet), and Big-4/consultancy fees already bundle ITGC work, plus free templates from COSO and auditors. A compliance 'evidence pack' that the external auditor rejects is worthless; buyer needs auditor sign-off, which we cannot control. Credit stress may cut IT budgets. Implies compliance advice with possible liability; borderline on licence/insurance. Week-one value is hard since controls evidence takes months to gather. Playbook 2002 applies directly. Kill if: Kill if fewer than 2 paid pilots in 8 weeks, fewer than 2 of 5 external auditors accept the format, or over 50% of prospects say fees are bundled with their auditor/consultant.
- bet_dfd96922ee69: Free QuickBooks reconcile screen plus Excel is the incumbent; no verified firm count, pain or spend; the fact sheet is empty. CPAs hold client financial data, so a third-party tool needs trust and security review, and a $-per-client price needs savings of 3x. Small firms are a weak recurring buyer per Playbook [2002]. Plug-in must keep up with QuickBooks versions and Intuit can add the feature. Value in a week is doubtful. Kill if: Kill if the verified count of target firms is under 25,000, or fewer than 10 of 50 firms say they lose over 3 hours/week to reconciliation exceptions, or fewer than 5 pre-orders by week 6.
- bet_0038a791d53f: Already failed its evidence gate. The DOS-era one-time-license framing is outdated for 2008, QuickBooks reconciliation is free, and it duplicates bet_dfd96922ee69, so it is double-counting the same weak idea. Dropped; should not be revived. Kill if: Already below the kill threshold (below 40): drop. Revive only if the Census count shows 25,000+ firms and 5 or more pre-orders arrive within 4 weeks.
- bet_2d4a18a3da90: No reasoning or evidence is recorded and it bundles two unlike bets (local-business apps vs a platform billing desk), so it is not testable as stated. Local service businesses rarely pay for apps, and the SDK is announced but not released (Feb 2008), with App Store terms unknown; the desk layer depends on Apple's undisclosed distribution and billing rules, which Apple will likely own itself. Strong hindsight risk: the App Store's later success makes this look obvious, but pre-decision facts do not show it. A dev shop with day-one apps is a services business that fails test 3 if SDK access is not yet public. Single source, 3 claims. Kill if: Kill if fewer than 5 of 30 local businesses commit to a paid app before SDK release, or if Apple's published terms (Feb 2008) cover distribution and billing itself, or no paid pilot in 8 weeks.

## Predictions
- Apple ships the promised iPhone developer kit by 2008-03-31 (by 2008-03-31): 0.9
- At least 5 of 40 contacted agencies request a quote (by 2008-03-15): 0.4
- At least 3 paid reports in the first 6 weeks (by 2008-03-01): 0.3
- Device cost per report stays under 40% of price (by 2008-04-15): 0.4

## Claims (checked by code)
- proven: score {"bet": "bet_551ac6ed97fa", "value": 57.4} (bet_551ac6ed97fa scores 57.4, computed by code)
- proven: score {"bet": "bet_2d4a18a3da90", "value": 38.9} (bet_2d4a18a3da90 scores 38.9, computed by code)
