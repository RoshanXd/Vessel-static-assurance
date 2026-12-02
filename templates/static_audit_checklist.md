# Static Audit checklist (one per profile)

| Item | Value |
|---|---|
| Audit cycle / date | |
| Vessel ID / IMO / name | |
| Sample type | Targeted (risk) / Random |
| Auditor | |
| Documents used (type + date) | |

## A. Identity (Certificate of Registry, Ship Station Licence)
- [ ] IMO number matches; check digit valid
- [ ] Name matches the latest document (rename?)
- [ ] Flag, MMSI (country code matches flag), call sign all consistent (reflag?)
- [ ] No other profile carries the same IMO / MMSI / call sign

## B. Dimensions and tonnages (GA plan, ITC 69, Load Line Certificate, loading manual)
- [ ] LOA, LBP (LBP < LOA), beam, depth within tolerance
- [ ] Summer draft (< depth)
- [ ] DWT, GT, NT (NT < GT)

## C. Capacity and structure (bay plan / capacity plan)
- [ ] TEU capacity equals the sum of slots in the structure
- [ ] Every 20 ft bay odd-numbered; no duplicate or missing bays (gaps explained)
- [ ] Per bay and section: rows, row 00 present only when rows are odd, tiers
- [ ] Hold tiers numbered 02… (< 80); deck tiers 80/82…
- [ ] Hold rows never exceed deck rows in the same bay
- [ ] Reefer plugs = reefer slots; positions match the electrical/bay plan
- [ ] Latest arrival bay plan: all used positions exist in the profile

## D. Limits (Cargo Securing Manual / loading manual): no automated rule covers plausible keying errors here
- [ ] Deck stack limits 20 ft / 40 ft
- [ ] Hold stack limits 20 ft / 40 ft
- [ ] Max tiers, visibility and lashing restrictions (if coded)

## E. Record
- [ ] Every discrepancy logged in the Findings sheet: field, location, coded, document value, document ref + date, severity, suggested root cause
- [ ] If no discrepancies: "No discrepancy found" recorded with the documents used
- [ ] Rule gaps noted: discrepancies no rule flagged → propose rule / extract field
- [ ] Time spent (minutes): ____
