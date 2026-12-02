# 03 · Data-quality framework

## Dimensions

| Dimension | Question it answers | How measured (per profile) |
|---|---|---|
| **Completeness** | Is everything planning needs present? | Mandatory fields populated ÷ mandatory fields |
| **Validity** | Is each value well-formed and plausible on its own? | Format, check digits, ranges, allowed lists |
| **Consistency** | Do values agree with each other and with the structure? | Cross-field and structure rules passed ÷ rules |
| **Accuracy** | Does the profile match the ship's documents and the ship as operated? | Fields matching documentation ÷ fields compared; bay-plan reconciliation |
| **Uniqueness** | Is each hull represented once? | Duplicate IMO / MMSI / call sign |
| **Timeliness** | Has it been verified recently, and after the last change? | Days since verification; change-after-verification |

The role description asks for accuracy, completeness and consistency explicitly; validity and uniqueness feed
consistency, and timeliness drives the re-verification schedule.

## Rules

32 rules, each with logic, planning impact and default root cause: [generated/rule_catalogue.md](generated/rule_catalogue.md).

| Prefix | Dimension | Rules |
|---|---|---|
| C | Completeness | C01 |
| V | Validity | V01 IMO check digit · V02 MMSI · V03 call sign · V04 ranges · V05 allowed values |
| K | Consistency (particulars) | K01 MMSI country vs flag · K02 LBP < LOA · K03 L/B ratio · K04 rows fit beam · K05 hold ≤ deck rows · K06 tiers fit depth · K07 TEU vs structure · K08 reefers vs structure · K09 stack-limit order · K10 DWT/GT · K11 NT < GT · K12 draft < depth · K13 bays fit LOA |
| S | Consistency (structure) | S01 bay numbering · S02 tier numbering · S03 centreline row · S04 bay gaps · S05 header vs structure |
| U | Uniqueness | U01 IMO · U02 MMSI · U03 call sign |
| T | Timeliness | T01 verified ≤ 24 months · T02 dates plausible / changed after verification |
| X | Accuracy (documents) | X00 document found · X01 field matches document (with "change not propagated" detection) |
| B | Accuracy (operations) | B01 positions in latest arrival bay plan exist in the profile |

### Design principles

* **Explainable:** every rule is a sentence a planner can check by hand. No black-box scores.
* **Low noise:** thresholds are plausibility bounds, not "typical" values. On 30 random clean fleets the rules raise
  **zero** findings. A rule that cries wolf gets ignored.
* **Located:** findings say *where* (field, bay/section) and *what was expected*, so the fix is quick.
* **Stable IDs:** a finding's ID is a hash of vessel + rule + field + location, so the same issue keeps its ID
  between audits. That is what makes recurrence measurable.
* **Independent evidence:** internal rules catch impossible values; only documents (X rules) and operational
  data (B01) catch *plausible but wrong* values. Measured: internal rules alone reach 82% recall, the full set 95%.

## Severity and planning readiness

| Severity | Meaning | Examples | Due (SLA) |
|---|---|---|---|
| **Critical** | Could produce an unsafe or unworkable plan | Stack limits swapped, structure numbering wrong, duplicate hull, invalid IMO, bay-plan positions missing | 2 days |
| **Major** | Wrong planning or identification information | Dimension/capacity mismatch, missing mandatory field, reflag not propagated | 7 days |
| **Minor** | Housekeeping, low planning impact | Overdue re-verification, bay gaps, call-sign format | 30 days |

**Planning readiness (RAG):** Red if any Critical finding is open, Amber if any Major, otherwise Green.
Red profiles should not be used for planning without a planner being warned.

SLAs are proposals to agree with the team.

## Scores

* Dimension pass rates (0–100%) as defined above.
* **DQ score** = 100 − penalty per *distinct* failed rule (Critical 25, Major 10, Minor 3), floored at 0.

Why not average the pass rates? With ~30 fields, one swapped stack limit leaves the averaged score at ~97, which
reads as "fine" while the profile is unsafe to plan on. The first version used averaging. It was replaced after
the validation run showed a 97 average alongside a 40% not-ready rate (flaw 10 in [08](08_validation_and_flaw_log.md)).

## Controls this framework supports

| Control type | Where | Rules used |
|---|---|---|
| Preventive | At coding, before release (maker-checker + automated check) | All C, V, K, S, U; X when a document extract exists |
| Detective | Scheduled full-population run; bay-plan reconciliation on each arrival | All, incl. B01, T01 |
| Detective (manual) | Static Audit sample against original documents | Covers what no extract holds (e.g. stack limits) |
| Corrective | Findings register with SLA, root cause and audit trail | n/a |
