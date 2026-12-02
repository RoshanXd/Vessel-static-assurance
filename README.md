# Vessel Static Data Assurance & Process Digitalisation

A ready-to-adapt project kit for the **Vessel Static internship (7 Dec 2026 – 30 Jun 2027)**: the plan, method, and a
working prototype for coding assurance, Static Audits, data-quality analytics and process digitalisation of vessel
profiles used in ship planning.

> All data in this repository is **synthetic**. No company or terminal data is used. Identification rules follow public
> standards (IMO number check digit, ITU MMSI country codes, ISO 9711 bay/row/tier numbering). Thresholds are generic
> engineering plausibility bounds, to be calibrated with the Vessel Static team.

---

## What is in the box

| Need (from the role description) | Where it is delivered |
|---|---|
| **Phase 1:** terminal operations, ship planning, vessel documentation, how particulars become planning requirements | [`docs/01_phase1_learning_plan.md`](docs/01_phase1_learning_plan.md), [`docs/02_vessel_static_primer.md`](docs/02_vessel_static_primer.md), [`templates/phase1_shift_log.md`](templates/phase1_shift_log.md) |
| **1. Coding & data assurance:** code, cross-reference against documents, find discrepancies | Data contract [`vsa/schema.py`](vsa/schema.py) (source-of-truth matrix), 32-rule engine [`vsa/rules.py`](vsa/rules.py), cross-reference rules X00/X01, upload checker in the app |
| **2. Static Audit:** accuracy, completeness, consistency, findings, audit trail | [`docs/04_static_audit_methodology.md`](docs/04_static_audit_methodology.md), [`vsa/audit.py`](vsa/audit.py) (risk-based sampling, stratified error-rate estimate, scorecards, findings register, hash-chained audit trail), [`templates/static_audit_checklist.md`](templates/static_audit_checklist.md) |
| **3. Analytics & visibility:** trends, recurring discrepancies, dashboards | [`vsa/analytics.py`](vsa/analytics.py) (Pareto, segment rates, cycle-over-cycle recurrence), Streamlit dashboard [`app.py`](app.py), Power BI model + DAX [`powerbi/`](powerbi/), Excel workbook with live formulas, [`docs/07_dashboard_spec.md`](docs/07_dashboard_spec.md) |
| **4. Process streamlining & digitalisation:** map workflow, find manual touchpoints, recommend, prototype | [`docs/05_process_map.md`](docs/05_process_map.md) (as-is / to-be), [`docs/06_improvement_opportunities.md`](docs/06_improvement_opportunities.md) (scored register, controls, roadmap), prototype = rule engine + bay-plan reconciliation + dashboard |
| **Deliverables:** findings, recurring issues, process map, dashboard concept, recommendations, PoC | All of the above, plus [`docs/08_validation_and_flaw_log.md`](docs/08_validation_and_flaw_log.md) (evidence the prototype works) |
| Excel / Power BI skills | `data/output/vessel_static_audit_workbook.xlsx` (dropdowns, conditional formats, COUNTIFS summary), `data/output/powerbi/` star schema, [`powerbi/measures.dax`](powerbi/measures.dax) |

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_pipeline.py        # generate data, validate, audit, export -> data/output/
streamlit run app.py                  # dashboard at http://localhost:8501
python -m pytest -q                   # 32 tests
python scripts/robustness_check.py    # recall / false-positive / CI-coverage check over 30 random fleets
```

Start Streamlit from this folder so it picks up the theme in `.streamlit/config.toml`, the same theme as the
Voyage Emissions Estimator.

## Results on the synthetic fleet (seed 7, 163 profiles)

| Measure | Result |
|---|---|
| Recall vs planted defects, full rule set | **94.9%** (30-seed mean 93.8%, range 90.8–99.0%) |
| Recall with internal rules only (no documents, no bay plan) | 82.1%: renames, reflags and beam keying errors are invisible without cross-referencing |
| False positives / findings on clean fleets | **0 / 0** across 30 random fleets |
| Defect types caught 100% | 17 of 19 |
| Known control gaps | Stack-weight keying error (0%: stack weights are in no extract); one tier short in one bay (50%: caught only when a recent bay plan exists) |
| Audit error-rate estimate | 38.4% (95% CI 26.1–54.1%) vs true 44.2%; unbiased over 100 fleets, 97% CI coverage |
| Cycle 1 → 2 | Findings 223 → 169, Red profiles 38 → 26, 18 recurring findings, overdue verifications 5 → 14 |

Full numbers: `data/output/run_summary.md`. How they were checked, and the 24 flaws found and fixed on the way:
[`docs/08_validation_and_flaw_log.md`](docs/08_validation_and_flaw_log.md).

## Project structure

```
vessel-static-assurance/
├── README.md
├── requirements.txt
├── app.py                         Streamlit dashboard (6 tabs, incl. "Check your file" upload)
├── .streamlit/config.toml         theme shared with the Voyage Emissions Estimator
├── vsa/                           Python package
│   ├── schema.py                  data dictionary + source-of-truth matrix (data contract)
│   ├── reference.py               IMO check digit, MMSI MID table, ISO slot conventions, size classes
│   ├── positions.py               bay/row/tier slot expansion (00 centre, odd starboard, even port)
│   ├── rules.py                   32 validation rules in 6 dimensions + engine
│   ├── synth.py                   synthetic fleet, documents, bay plans, planted defects (ground truth)
│   ├── evaluate.py                recall / false positives against ground truth
│   ├── audit.py                   risk sampling, stratified estimate, scorecards, register, audit trail
│   ├── analytics.py               KPIs, Pareto, segments, recurrence, risk calibration
│   ├── export.py                  Excel workbook + Power BI star schema
│   └── pipeline.py                end-to-end orchestration
├── scripts/
│   ├── run_pipeline.py            CLI: full run, writes data/output/
│   ├── robustness_check.py        multi-seed validation
│   └── build_doc_tables.py        regenerates docs/generated/* from code
├── tests/                         pytest suite (rules, standards, audit trail, pipeline, Excel)
├── docs/                          charter, Phase 1 plan, primer, DQ framework, audit method,
│                                  process maps, improvements, dashboard spec, validation log,
│                                  limitations, knowledge carried over from the voyage app
├── powerbi/measures.dax           DAX measures for the Power BI report
├── templates/                     audit checklist, Phase 1 shift log, CSV input templates
└── data/output/                   generated outputs (CSV, XLSX, Power BI tables, run summary)
```

## Using it with real data (Phase 2, week 1)

1. Export vessel particulars, bay structure and (if available) a documentation extract in the column layout of
   `templates/*.csv`. Map field names with the Vessel Static team; extend `vsa/schema.py` for fields the terminal
   uses that are not modelled here.
2. Upload in the **Check your file** tab, or run `rules.run_rules(...)` in a notebook.
3. Review every finding with the team before treating it as an error. Tune thresholds and severities, and record each
   change in the rule catalogue.
4. Replace the synthetic `simulate_workflow` statuses with real statuses from the findings register.

Read [`docs/09_limitations_and_next_steps.md`](docs/09_limitations_and_next_steps.md) before relying on any number.
