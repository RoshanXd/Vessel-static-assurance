# 00 · Project charter

## Purpose

Vessel Static profiles (a vessel's particulars plus its bay / row / tier structure, stack limits and reefer
capability) are master data that every ship plan is built on. An error in them does not stay in a database. It
becomes a wrong crane split, an unplannable slot, an overloaded stack or a re-stow at the quay.

This project aims to make Vessel Static information **demonstrably accurate, complete and consistent**, and to make
keeping it that way **cheaper and more repeatable**, through:

1. disciplined coding and cross-referencing against vessel documentation,
2. Static Audits with a documented method and audit trail,
3. analytics that show where errors come from and whether they recur,
4. process improvements and, where feasible, automation.

## Objectives and success measures

| # | Objective | Measure of success (agree baselines in Phase 2, week 2) |
|---|---|---|
| O1 | Code and update Vessel Static profiles accurately under guidance | Coded profiles pass peer check first time; cross-reference mismatches on own coding trend down |
| O2 | Establish the current data-quality baseline | Audited share of profiles with ≥1 error, with a 95% confidence interval; error rate by dimension and root cause |
| O3 | Run Static Audits with a defensible method | Written audit method, sample design, findings register with audit trail, two audit cycles completed |
| O4 | Make data quality visible | Dashboard in use by the team; recurring discrepancies identified with owners |
| O5 | Reduce manual effort and repeat errors | Process map signed off; improvement register prioritised; at least one prototype/PoC demonstrated with measured effect |

## Scope

**In:** Vessel Static particulars and structure; coding, validation, audit and maintenance workflow; documentation
cross-referencing; reporting; recommendations and prototype.

**Out:** Live system changes (the prototype runs alongside, read-only); stowage or stability calculations; commercial
data. Anything needing production access goes through the team's normal change process.

## Deliverables (role description → this kit)

| Expected Phase 2 deliverable | Artefact |
|---|---|
| Static audit and validation findings | Findings register (Excel workbook / `findings_cycle*.csv`), audit report built on [04](04_static_audit_methodology.md) |
| Analysis of recurring discrepancies and data-quality issues | Pareto, root-cause and cycle-over-cycle recurrence analysis ([`vsa/analytics.py`](../vsa/analytics.py), dashboard "Audit & recurrence") |
| Process mapping and improvement opportunities | [05_process_map.md](05_process_map.md), [06_improvement_opportunities.md](06_improvement_opportunities.md) |
| Dashboard or reporting concepts | Streamlit prototype + Power BI spec [07_dashboard_spec.md](07_dashboard_spec.md) |
| Recommendations: standardisation, controls, automation, digitalisation | [06_improvement_opportunities.md](06_improvement_opportunities.md) |
| Prototype / proof-of-concept | Rule engine, bay-plan reconciliation (B01), upload checker, audit workbook |

## Timeline (7 Dec 2026 – 30 Jun 2027, ~29 weeks)

| Period | Phase | Focus | Output |
|---|---|---|---|
| 7 Dec – 31 Jan (8 wks) | **Phase 1** | Terminal operations, ship planning, vessel documents, shift exposure | Learning log, document-to-field map validated, question bank answered, as-is notes |
| 1 – 28 Feb (4 wks) | Phase 2 · Assure | Coding under guidance; validate the data dictionary and rules against real records; agree severity and thresholds | Calibrated rule catalogue v1; baseline extract |
| 1 – 31 Mar (4 wks) | Phase 2 · Audit 1 | Baseline Static Audit (risk-targeted + random sample) | Audit report 1, findings register, baseline error rate with CI |
| 1 – 30 Apr (4 wks) | Phase 2 · See | Analytics and dashboard v1; as-is process mapping workshops | Dashboard v1; as-is map; recurring-issue analysis |
| 1 – 31 May (4 wks) | Phase 2 · Improve | To-be design; prototype in shadow mode; Audit 2 | PoC results; Audit report 2 with cycle comparison |
| 1 – 30 Jun (4 wks) | Phase 2 · Hand over | Recommendations, business case, documentation, handover | Final presentation; handover pack; maintained rule catalogue |

## Stakeholders (roles)

| Role | Interest | Engagement |
|---|---|---|
| Vessel Static team (coders, leads) | Workload, accuracy, ownership of the data | Daily; co-design rules and process |
| Ship planners | Correct structure and limits at planning time | Interviews during Phase 1; feedback on severity |
| Operations (quay / yard control) | Fewer surprises at the quay | Shift exposure; incident examples |
| Shipping line / agent contacts | Source documents | Through the team's existing channels only |
| IT / systems owner | Data access, change control | Read-only extract; PoC review |
| Supervisor / mentor | Direction and sign-off | Weekly check-in; phase-gate reviews |

## Ways of working

* Weekly written update: done / next / blocked / numbers.
* Every rule, threshold and severity change is logged in the rule catalogue with a reason.
* No finding is called an "error" until a team member has confirmed it against the source document.
* Company data stays on approved systems. This repository holds code and synthetic data only.

## Key risks

| Risk | Mitigation |
|---|---|
| Real data access takes time | Prototype already runs on synthetic data and a CSV template; start with an extract |
| Rules flag genuine vessel features as errors | Calibration month (Feb); "Accepted as-is" status with documented exception |
| Documentation itself is outdated | Record document date; treat a newer document as the source; flag conflicts |
| Shift schedule limits workshop time | Book process workshops early; use shift time for observation notes |
| Prototype not adopted after handover | Build on tools the team already uses (Excel, Power BI); write a runbook; keep rules readable |
