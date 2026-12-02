# 06 · Improvement opportunities and recommendations

Scoring: **Impact** and **Effort** on 1–5, **Confidence** = how sure we are of the impact (Low/Med/High) given the
evidence so far. Priority = Impact ÷ Effort, read together with confidence. Evidence below is from the synthetic
prototype: it shows the *method*. Re-score with real audit data in May.

## Opportunity register

| ID | Opportunity | Type | Evidence (prototype) | Impact | Effort | Conf. | Priority |
|---|---|---|---|---|---|---|---|
| OP1 | **Automated pre-release validation** (rule engine at coding) | Control · automation | 32 rules, 0 false positives on 30 clean fleets; catch impossible values before release | 5 | 2 | High | **2.5** |
| OP2 | **Bay-plan reconciliation on arrival** (B01) | Digitalisation · detective control | Only rule that catches a missing tier; also confirms row/tier numbering errors independently; zero false positives | 5 | 3 | Med | **1.7** |
| OP3 | **Documentation extract with document dates** (structured) | Standardisation | Internal rules alone: 82% recall; with documents: 95%. Renames, reflags, plausible keying errors are only caught by cross-reference | 4 | 3 | High | **1.3** |
| OP4 | **Add stack-weight limits to the documentation extract** (from the Cargo Securing Manual) | Control gap | Stack-weight keying errors: 0% recall, and the 50-profile audit sample reached 1 of 6 rule-missed defects. Sampling cannot close this gap; cross-reference can | 5 | 2 | Med | **2.5** |
| OP5 | **Sister-vessel "diff checklist"** instead of free copying | Standardisation | Synthetic data planted higher error rates for copied profiles; analysis shows ~62% not-ready vs 14% for structured templates. *Test this hypothesis on real data first* | 4 | 1 | Low | 4.0 (pending evidence) |
| OP6 | **Structured intake template** for lines/agents | Standardisation | Same segment analysis as OP5 | 4 | 3 | Low | 1.3 |
| OP7 | **Rolling re-verification schedule** (oldest first, ~1/8 of fleet per quarter) | Process | Overdue verifications grew 5 → 14 between cycles: staleness accumulates continuously | 3 | 1 | High | **3.0** |
| OP8 | **Reflag/rename trigger**: when one identifier changes, force review of flag, MMSI, call sign, name together | Control | K01 + X01 catch partial updates; prevention is cheaper | 3 | 1 | Med | **3.0** |
| OP9 | **Findings register with SLA and audit trail** (Excel now, system later) | Governance | Workbook with live COUNTIFS summary, status dropdowns, overdue highlighting; hash-chained trail | 3 | 1 | High | **3.0** |
| OP10 | **Data-quality dashboard** (Power BI) | Visibility | Prototype in Streamlit; Power BI star schema + DAX ready | 3 | 2 | High | 1.5 |
| OP11 | **Risk-based maker-checker**: full second check only for Red/Amber or high-risk profiles | Efficiency | Shifts checker time to where errors are (risk-targeted stratum: 75% of profiles had a defect vs 44% overall) | 3 | 2 | Med | 1.5 |
| OP12 | **Stable finding IDs + recurrence tracking** | Analytics | 18 recurring findings identified between cycles; recurring rules show where to fix at source | 2 | 1 | High | 2.0 |

## Recommendations

### Standardisation
1. **Adopt the data dictionary as the data contract** (OP3): one definition, unit, mandatory flag and authoritative
   document per field. Use it in coding guides, templates and rules.
2. **Diff checklist for sister vessels** (OP5): list the fields that commonly differ between sisters (reefer
   positions, hatch covers, tonnages, identifiers) and require each to be confirmed.
3. **Structured intake** (OP6): request vessel data in a standard template with document dates. Keep PDFs as evidence,
   not as the input.

### Controls
4. **Preventive:** run the rule engine before release; block release on Critical findings (OP1).
5. **Preventive:** reflag/rename trigger (OP8).
6. **Detective:** nightly full-population run and bay-plan reconciliation on each arrival (OP2).
7. **Detective (manual):** quarterly Static Audit with stratified sampling; prioritise what rules cannot check
   (OP4 until closed).
8. **Corrective:** findings register with SLA, root cause and audit trail (OP9). Monthly review of recurring rules (OP12).

### Automation and digitalisation
9. **Phase A (this internship):** the prototype runs in *shadow mode* on extracts. It produces findings and a
   dashboard, with no system changes.
10. **Phase B (after handover):** schedule the rule run on a read-only feed; publish findings to the register; Power BI on
    the star schema (OP10).
11. **Phase C (with IT):** embed Critical/Major checks at the point of entry in the planning system; reconcile
    arrival bay plans automatically (OP2).

## Roadmap

| When | Do | Evidence of success |
|---|---|---|
| Feb | Calibrate rules on real extract; OP9 register live | False positives < 5% of findings after calibration |
| Mar | Audit 1; OP7 schedule; OP8 trigger agreed | Baseline error rate with CI |
| Apr | OP10 dashboard v1; process workshops; test OP5/OP6 hypotheses on audit data | Segment analysis with real counts |
| May | OP1 + OP2 in shadow mode for 4 weeks; Audit 2 | Findings caught before planning that would otherwise have reached it; recurrence trend |
| Jun | Business case for Phase B/C; handover | Signed-off recommendations; runbook; owner for the rule catalogue |

## Business case template (fill with real numbers; none are assumed here)

| Item | How to measure |
|---|---|
| Time per profile coded / checked, before vs after | Time study in Feb vs May (shadow mode) |
| Errors reaching planning or quay per month | Incident log; B01 alerts |
| Cost per late-found error | Re-plan time, extra crane moves, delay: agree a method with operations |
| Audit effort per quarter | Profiles audited × minutes per profile |
| Benefit | (errors prevented × cost per error) + (time saved × cost per hour) − run cost |
