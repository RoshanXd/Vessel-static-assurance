# 07 · Dashboard and reporting specification

Two implementations of one design:

* **Streamlit prototype** (`app.py`): runs now on synthetic or uploaded data. Used to agree content with the team.
* **Power BI report**: the production target, using the star schema written to `data/output/powerbi/` and the
  measures in [`powerbi/measures.dax`](../powerbi/measures.dax).

An **Excel workbook** (`vessel_static_audit_workbook.xlsx`) is the working register for auditors. Its Summary sheet
uses COUNTIFS over the Findings sheet, so it updates as statuses change.

## Audiences and questions

| Audience | Question | Page |
|---|---|---|
| Team lead / management | How good is the data, and is it improving? | Overview |
| Vessel Static team | What do I fix today, and by when? | Findings |
| Ship planner | Can I trust this vessel's profile for this call? | Vessel drill-down |
| Auditor / project | Where do errors come from, and do they come back? | Audit & recurrence |

## Pages

1. **Overview:** KPI cards (fit-for-planning count, Red, Amber, DQ score, accuracy, consistency, completeness);
   Pareto of findings by rule with cumulative line; readiness by size class (100% stacked); root causes; not-ready
   rate by source channel.
2. **Findings:** filterable register (severity, dimension, rule, status), with overdue highlighting and CSV export.
3. **Vessel drill-down:** readiness badge, scores, coded vs documented particulars side by side, bay-structure
   profile (deck up / hold down, red where a finding is located), row-numbering view of any bay section,
   findings list.
4. **Audit & recurrence:** risk ranking and sample, estimated error rate with CI, cycle-over-cycle persistent /
   recurring / new, recurring rules, rule-engine recall (with vs without documents).
5. **Check your file:** CSV templates, upload, instant findings (prototype only).
6. **Rules & dictionary:** rule catalogue, data dictionary, scoring explanation.

Design rules (shared with the Voyage Emissions Estimator): one navy/teal palette; status shown with **label + colour**,
never colour alone; every number has its unit and denominator; formulas are visible on the page.

## Power BI data model (star schema)

```mermaid
erDiagram
    dim_vessel ||--o{ fact_finding : vessel_id
    dim_vessel ||--|| fact_vessel_score : vessel_id
    dim_rule ||--o{ fact_finding : rule_id
    dim_date ||--o{ fact_finding : detected_date
    fact_finding ||--o{ fact_audit_trail : finding_id
```

| Table | Grain | Key columns |
|---|---|---|
| `dim_vessel` | one row per profile | vessel_id, imo_no, vessel_name, flag, operator, size_class, source_channel |
| `dim_rule` | one row per rule | rule_id, Name, Dimension, Severity, Logic, Planning impact |
| `dim_date` | one row per day | date, year, month, week |
| `fact_finding` | one row per finding per audit cycle | finding_id, audit_cycle, vessel_id, rule_id, severity, status, detected/due/closed dates, root causes |
| `fact_vessel_score` | one row per profile per run | accuracy, completeness, consistency, dq_score, critical/major/minor, planning_readiness |
| `fact_audit_trail` | one row per event | seq, timestamp, actor, action, finding_id, before, after, hash |

Relationships: single direction from dimensions to facts. Mark `dim_date` as the date table; use
`USERELATIONSHIP` for due and closed dates (inactive relationships).

## Refresh

Prototype: run `python scripts/run_pipeline.py` and refresh the Power BI dataset from the CSV folder.
Production: scheduled extract → rule run → write to a shared location or database → scheduled Power BI refresh.
