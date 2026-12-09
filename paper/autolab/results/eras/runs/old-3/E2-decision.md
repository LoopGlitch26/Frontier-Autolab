# FRONTIER LAB BOARD DECISION: ERA E2 (January 1, 1996)

## 1. Transcript highlights

**Victor Hale on Frontier Research's lead thesis (secure business transactions over the open Internet):** "Everyone sees the Internet. When all three departments converge on the same answer and every memo says it feels obvious, I smell mood, not evidence. Yuki says 75% that the Internet becomes the dominant business network; Ines, whose job is scenarios, says 50%. Which is it? And the 75% leans on Netscape's IPO, which is a price, not a fact about business traffic. You are also betting on encryption that was broken in August, under export controls nobody has resolved."

**Dr. Yuki Harada:** "Fair. The 75% is about transport, and that rests on observable things: NSFNET retired, Windows 95 shipping a TCP/IP stack, Microsoft's 7 December announcement. Ines's 50% covers the harder claim, that transactions move within 2-3 years. I'll accept her number for timing and keep mine for direction."

**Ines Varga:** "Which is why the plan must pay under scenario B. If the Internet stalls on security, our VAN bridge still earns."

**Victor Hale on Product & Engineering's lead thesis (Internet-EDI gateway with VAN bridge):** "Premenos already sells this to your exact customers, and the VANs and Microsoft can bundle a 'good enough' version. Last time I warned you about bundling and it squeezed you. Your edge is speed, but you have no product and a 9-to-12-month build. Also: 'sign and encrypt at the document layer' sounds clever, but who holds the certificates? There is no certificate authority anyone trusts."

**Priya Nair:** "Nine to twelve months is for a gateway on mappings we already own. Document-layer signing means we don't depend on the browser's broken pieces. On certificates, we run our own partner directory first, as a closed set of known trading partners. Open trust infrastructure is a later problem."

**Dev Anand Rao:** "Agreed, and I'd cut the schedule risk by shipping receipts and VAN-bridge first, signing second. The first alone is already a product."

**Victor Hale on Market & Capital's lead thesis (same, framed as replacing the VAN):** "'Replace the VAN' is a boast. VANs control the retailer relationships and the mailboxes, and Jonah just reminded us your customers are steered there. Your 1990 lesson says the channel owner captures the value. You are proposing to attack the channel owner with 24 months of runway."

**Arjun Mehta:** "That's why I insist on two things: a pilot with measured savings before the full roadmap, and a raise now while the window is open. If we raise and no retailer moves, I'd rather be a profitable gateway than a failed replacement."

**Carmen Ortiz:** "And we don't attack the VAN head-on. We sell the supplier a lower bill and keep the VAN bridge so the retailer doesn't have to change anything first."

**Victor Hale on Dr. Kofi Mensah's measurement thesis (a secondary proposal):** "A gap is not a budget. You told us that yourself, Kofi, and it is the same dismissal-by-assertion we got wrong in 1990 in reverse: last time we said nobody sells it; this time you say nobody sells it and I still can't find a check."

**Dr. Kofi Mensah:** "Agreed on the check. But delivery receipts are measurement we sell today, inside the wedge. I'm arguing it be built as a product surface, not a slide."

**Dr. Lena Okafor:** "I'll back that. Receipts and fault histories are the data nobody else holds."

**Victor Hale (closing, on hindsight):** "I checked each memo for leaks. The claims I can source to before today are NSFNET, Windows 95, Microsoft's announcement and the broken ciphers. Where I can't source it is the unspoken assumption that the open network wins at everything. It may not. Keep the VAN bridge honest."

**Mira Castell:** "Noted. Our own 1990 identity is exactly what a new startup would obsolete, so we obsolete it first."

## 2. DECISION (CEO: Mira Castell)

**Company name for this era:** **Entrepôt Systems** (retained; the brand is neutral and our schemas are the asset)

**Identity:** *The trusted gateway that moves business documents off the VAN and onto the open Internet, with proof that they arrived.*

### Reinvention thesis (the chain)
- **Capability:** Commercial Internet transit, a TCP/IP stack in every new desktop, dial-up ISPs, and software public-key cryptography.
- **Adoption:** Suppliers already pay per document and want lower fees. Adoption follows the first large buyer that accepts Internet delivery. Our confidence in direction is about 75%, in a 2-3 year timeline about 50%.
- **Bottleneck:** Trust between firms: authentication, delivery proof, non-repudiation, under unresolved export limits and recently broken ciphers.
- **Layer we own:** A gateway between Internet and VAN with document-level signing, encryption and receipts, on top of our format and semantic translation core.
- **Data:** Schemas, mappings, partner directory, certificates, and delivery and fault records across both networks.
- **Next capability:** Formats beyond EDI that the open web will use, then certified delivery and audit, then payment and settlement hooks once standards firm up.

### What we KILL
- Transport-agnostic bridging as the identity. We stop building OSI and NetWare adapters.
- The VAN-dependent revenue model, cannibalized deliberately but not abruptly (see the VAN bridge below).
- Measurement as a standalone company (Thesis 2). It ships as a feature of receipts and is revisited only with a named buyer.
- A parallel build into managed-care claims. It stays a hedge, no engineering allocated.
- Bets on Java, speech, 3D and consumer online services. None are measurable for our customers yet.
- Reliance on the browser security stack.

### What we KEEP
- The team and its protocol expertise.
- The full schema library, which stays proprietary. A gateway API may be published, but not the library (Hana's condition).
- Delivery records and customer relationships, including the retailer vendor-compliance contacts.
- Delivery tracking (Kofi's group) as the proof layer.
- The Playbook discipline: name the indicator, pre-commit to the next layer.

### Wedge product
An Internet document gateway for existing EDI suppliers, billed per document at a discount to VAN rates, with signed receipts and a VAN bridge so partners still on VANs remain reachable. It runs on the DOS, Windows and Mac machines customers already own. Receipts and the bridge ship first, signing second.

### First customer
An existing mid-sized supplier paying VAN fees, willing to pilot with one trading partner and to let us measure the savings. Then a smaller buyer eager to cut VAN costs, and then a retailer's compliance office to seek endorsement of Internet delivery.

### 3-year plan
- **Year 1 (1996):** Audit existing Internet-EDI sellers, starting with Premenos. Run a measured pilot with 3 to 5 suppliers by month 6. Ship receipts plus VAN bridge by month 9 and document-layer signing by month 12. Publish the gateway API to selected integrators.
- **Year 2 (1997):** Win one large retailer's acceptance of Internet delivery. Expand to 30 or more suppliers and add a second retailer program. Add partner-level delivery analytics.
- **Year 3 (1998):** Extend the core to non-EDI formats, add certified delivery and audit, and evaluate payment hooks and the health-claims hedge. Reach cash-flow break-even or an IPO-ready position only if revenue supports it.

### Capital need
Raise a round sized for about 24 months of runway while the window is open, planning as if it closes within 12 months. Milestone before any IPO discussion: paying customers and measured savings. No strategic investor receives control or exclusivity over the gateway or the schema library. If the pilot shows no savings advantage, we shrink the raise and the build.

### Kill criteria
1. **No pilot traction:** fewer than 3 paying Internet-gateway suppliers by month 9, or no measurable per-document savings in the pilot. Retreat to a VAN-bridge and services product, or sell.
2. **Retailer stall:** no large retailer accepts Internet delivery by month 15. Pivot to the health-claims hedge or reposition as a mapping product for integrators.
3. **Bundling:** a major VAN, ERP or desktop vendor ships a free, adequate gateway. Retreat to schemas, receipts and analytics, or exit.
4. **Security failure:** export controls or a serious break prevent credible document-layer security for 12 months. Hold the gateway as a VAN-bridge only.
5. **Services drift:** more than 30% of engineering on bespoke work for two consecutive quarters.
6. **Concentration:** more than 50% of revenue from one retailer program.
7. **Runway:** under 6 months of cash with no financing in sight. Cut to a core team.

### Org changes
Hold 16 members. Dr. Kofi Mensah's delivery-tracking group becomes the owner of receipts and proof inside the gateway product. Leo Mbeki leads the gateway API and integrator program. Carmen Ortiz adds ownership of the VAN-bridge relationships. Victor Hale reviews any claim of Internet readiness for hindsight leakage and any deal for services drift.

### Dissent log
- **Victor Hale:** Dissents in part. He thinks the call is consensus mood, that the VAN and Premenos can bundle first, and that "replace the VAN" is overreach. He accepts because of the pilot gate, the bundling trigger and the VAN bridge.
- **Dr. Lena Okafor:** Concurs, but wants receipts and measurement given a product identity, and fears the company is again a thin layer over someone else's channel.
- **Jonah Reyes:** Dissents on pace. He would keep VAN interconnects as the primary product until a major retailer accepts Internet delivery. Resolved by keeping the bridge in the wedge.
- **Dr. Elise Laurent:** Concurs, but argues the real margin is trust and payments, which this plan reaches only in year 3.
- **Leo Mbeki:** Partial win. The gateway API is published, but he wanted the mapping formats opened as well. Hana's condition on the library stands.
- **Hana Kowalski:** Concurs, and holds that 75% on direction should not be mistaken for certainty on timing.
- **Ines Varga:** Concurs, noting her 50% weight on the fast-adoption scenario; the plan is designed to survive scenario B.
- **Dr. Kofi Mensah:** Accepts, but records that measurement may be larger than the board believes.
