# 01 · Phase 1 learning plan: terminal operations & ship planning (7 Dec 2026 – 31 Jan 2027)

Goal: understand how vessel particulars and structure become **planning requirements**, well enough to judge which
Vessel Static errors matter, and how much. Everything below is general industry knowledge to arrive prepared; the
terminal's own practice overrides it, and differences go in the learning log.

## Week-by-week

| Week | Theme | Do | Leave with |
|---|---|---|---|
| 1 | Orientation, safety, systems overview | Induction; shadow a ship planner; map which screens use Vessel Static | List of systems and where vessel data appears |
| 2 | Vessel call life-cycle | Follow one vessel from schedule/berth window to departure | Swim-lane sketch of a call; who touches vessel data when |
| 3 | Vessel documents | Read a real particulars sheet, bay plan, Cargo Securing Manual extract | Validated document-to-field map (table below) |
| 4 | Stowage & ship planning | Observe discharge/load sequencing, crane split, stack-weight and reefer checks | Examples of each planning check and the static field it relies on |
| 5 | Shift exposure: operations | Quay/yard control on shift; note exceptions caused by vessel data | Incident/exception examples (anonymised) |
| 6 | Vessel Static coding walkthrough | Watch a profile being created/updated end to end | As-is steps, time per step, hand-offs, checks |
| 7 | Data and EDI | Look at BAPLIE/MOVINS flows and how positions map to bay/row/tier | Understanding of reconciliation opportunities |
| 8 | Consolidate | Answer the question bank; agree Phase 2 baseline and data extract | Phase 1 summary (2 pages) + Phase 2 plan sign-off |

Shift weeks: use [`templates/phase1_shift_log.md`](../templates/phase1_shift_log.md) every shift.

## Core concepts to master

**Bay / row / tier (ISO 9711 style, as used in BAPLIE)**
* *Bay*: position along the ship, bow to stern. Odd numbers = 20 ft positions (01, 03 …); even = a 40 ft position
  spanning two 20 ft bays (02 = 01 + 03).
* *Row*: position across the ship. 00 = centreline (only when the number of rows is odd); odd numbers to starboard
  (01, 03 …), even to port (02, 04 …), counting outwards.
* *Tier*: vertical position. Hold tiers 02, 04, 06 … from the bottom; deck tiers usually 80 or 82 upwards.
* A slot is written BBRRTT, e.g. `140682` = bay 14 (40 ft), row 06 (port), tier 82 (first deck tier).

**Planning checks that depend on static data**

| Planning check | Static data it relies on | Failure if wrong |
|---|---|---|
| Slot availability | Bays, rows per bay, tiers, tier numbering, row 00 | Containers planned to non-existent slots, or real slots left empty |
| Stack weight | 20/40 ft stack limits, deck vs hold | Overloaded stacks: lashing and structural risk |
| Stack height | Max tiers, visibility line (SOLAS), lashing bridge | Over-height stacks, visibility breach |
| Reefers | Reefer plug positions/count | Reefer planned without power, or plugs unused |
| Dangerous goods | Restricted zones (near accommodation, engine room, heated tanks) | Segregation breach |
| Crane split & outreach | Beam, rows, hatch cover arrangement | Wrong crane allocation, cranes can't reach outer rows |
| Berth & under-keel clearance | LOA, draft, air draft | Berth conflict, draft/air-draft breach |
| Hatch covers | Cover type and layout (pontoon/folding/hatchless) | Wrong lid move sequence, extra moves |

## Vessel documents to learn (and what to take from each)

| Document | What it gives Vessel Static |
|---|---|
| Certificate of Registry | IMO number, name, call sign, flag (changes on reflag/rename) |
| Ship Station (Radio) Licence | MMSI, call sign |
| International Tonnage Certificate (ITC 69) | GT, NT |
| International Load Line Certificate | Summer draft / freeboard |
| General Arrangement plan | LOA, beam, depth, accommodation and engine-room position, hatch layout |
| Bay plan / capacity plan | Bay/row/tier structure, TEU capacity, reefer positions, 40/45 ft capability |
| Cargo Securing Manual (SOLAS VI/5, VII/5) | Stack weight limits, lashing patterns, tier limits |
| Loading manual / stability booklet | Deadweight, LBP, tank-top (hold) stack limits |
| Line vessel profile / EDI (BAPLIE, MOVINS) | Actual positions used, stowage instructions: evidence for reconciliation |

## Question bank (answer by end of Phase 1)

1. Which fields are mandatory before a profile is released to planning? Who decides?
2. Where does each field come from in practice (document, line template, copied from a sister vessel)?
3. How is a sister vessel handled: copy and adjust, or full re-code? What gets missed?
4. What triggers an update: first call, reflag, rename, modification/retrofit, line request?
5. What checks exist today (peer check, system validation, planner feedback)? Which are manual?
6. How are errors found today, and by whom? What does it cost when one reaches the quay?
7. Which errors are most common? Which are the most dangerous?
8. How are changes recorded (who/when/why)? Can we reconstruct the history of a profile?
9. How often are profiles re-verified? Is there a schedule?
10. Which outputs (reports, extracts) would the team actually use weekly?

## How this connects to Phase 2

The answers calibrate the prototype: mandatory fields and severities in `vsa/schema.py` / `vsa/rules.py`, risk
weights in `vsa/audit.py`, and the as-is map in [05_process_map.md](05_process_map.md).
