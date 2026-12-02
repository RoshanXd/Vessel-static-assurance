# 08 · Validation and flaw log

How the prototype was checked, and every flaw found and fixed while building it. The build was iterative:
build → run → measure against ground truth → inspect anything surprising → fix → re-run.

## How correctness is measured

The synthetic generator plants defects with a ground-truth log, so the rule engine can be scored:

* **Recall:** share of planted defects caught by at least one of their expected rules.
* **False positives:** findings on profiles with no planted defect.
* **Clean-fleet test:** the same rules run on the defect-free fleet must raise **zero** findings.
* **Estimator check:** does the audit's 95% interval contain the true error rate ~95% of the time?
* **Robustness:** all of the above repeated over 30 random fleets (`scripts/robustness_check.py`), and the estimator
  over 100.

## Final results

| Check | Result |
|---|---|
| Recall, full rule set (seed 7) | 94.9% |
| Recall, 30 fleets | mean 93.8%, min 90.8%, max 99.0% |
| Recall, internal rules only (seed 7) | 82.1% |
| False positives, 30 fleets | **0** |
| Findings on clean fleets, 30 fleets | **0** |
| Defect types with 100% pooled recall over 30 fleets | 17 of 19 |
| Stack-weight keying (designed control gap) | 0%: no rule can see a plausible error in a field no extract holds → recommendation OP4 |
| One tier short in one bay | 45–50%: caught by bay-plan reconciliation only when the vessel has a recent bay plan; TEU check tolerance (±1%) is too wide for one section |
| Audit estimator, 100 fleets | bias +0.2 pts (SE 0.7), 95% CI coverage 97% |
| Tests | 32 passing (`python -m pytest -q`) |
| Excel formulas | Recalculated in LibreOffice; every Summary cell reconciles with the Python results |
| Dashboard | Headless run of all tabs + interactions: 0 exceptions; browser check: 0 page errors |
| Runtime | Rules on 163 profiles / ~10,500 bay sections / ~300,000 bay-plan positions: ~2 s; full pipeline ~9 s |

## Flaw log

| # | Area | Flaw found | How it was found | Fix |
|---|---|---|---|---|
| 1 | Generator | Variable `new_rows` reused: an integer overwrote the duplicate-record list → crash | First run | Renamed variables |
| 2 | Generator | Clean data produced 39 range findings: ULCVs with 20 m draft, 288k DWT, 308k GT (unrealistic) | Clean-fleet test | Class-specific DWT/TEU, DWT/GT and draft/depth ratios. *The rules were right; the test data was wrong* |
| 3 | Performance | Bay rules iterated ~10,000 rows with per-row lookups: 31 s per run | Timing | Vectorised masks; iterate flagged rows only: 0.7 s (~47× faster) |
| 4 | Evaluation | 100% recall on seed 7: suspicious, because the rules and defects were designed together | Critical review | Added two realistic hard defects (plausible stack-weight keying; one tier short) to expose blind spots honestly |
| 5 | Engine | A bulk signature edit also rewrote the engine call to `bp=None`, so bay-plan reconciliation never ran | Rule produced 0 findings while a direct call worked | Corrected the call; test added |
| 6 | Audit | pandas 3 rejects a plain date in a datetime column (`closed_date`) | Pipeline crash | Object column of dates |
| 7 | Simulation | Cycle-2 rectification tried to restore duplicate records that have no clean original | Pipeline crash | Duplicates are rectified by deletion; only real IDs restored |
| 8 | Export | pandas 3 string dtype keeps NaN; `len()` failed when sizing Excel columns | Pipeline crash | Measure `len(str(x))` |
| 9 | Statistics | Error-rate estimate used only the random part of the sample → biased low (23% vs true 42%; CI missed the truth) | Compared estimate with ground truth | Stratified estimator (targeted census + scaled random stratum); verified unbiased over 100 fleets |
| 10 | Metric design | Averaged DQ score was 97 while 40% of profiles were not fit for planning: one critical error barely moves an average over ~30 fields | Sense check of KPIs | Severity-weighted headline score; dimension pass rates reported separately |
| 11 | Audit design | Targeted sample's 100% hit rate was circular (risk included the rule findings themselves) | Critical review | Open-findings weight cut to 10%; new metric: rule-missed defects covered by the audit sample |
| 12 | Generator | Defects on the same vessel collided (blank field then edited → crash; or edit then blank → defect masked, recall understated) | Multi-seed run crash | "Missing field" applied last, only to untouched fields |
| 13 | Generator | 37 clean-fleet findings over 30 seeds: NT > 120k (real ULCV NT ≈ 0.40–0.48 × GT), reefer plugs > 2,500, feeders too long for their beam | Multi-seed clean-fleet test | Class-specific NT/GT and hull-end lengths; reefer cap |
| 14 | Generator | Rename/reflag not actually planted when an IMO typo was planted first (documents looked up by the corrupted IMO) | Inspected each missed defect | Documents located by the true IMO |
| 15 | Ground truth | Duplicate whose IMO was later mistyped is caught by MMSI/call-sign uniqueness, but those rules weren't counted as valid detections | Inspected each missed defect | Expected rules for duplicates = U01, U02, U03 |
| 16 | Dashboard | Pareto axis labels overlapped; only 2 of 25 readable | Browser screenshot | Rule IDs on the axis, names in tooltip and caption |
| 17 | Dashboard | Readiness chart showed 2 of 4 size classes; stack order Red-Green-Amber | Screenshot + offline render of the spec | Streamlit's fit sizing counts the legend in the height: legend on top, taller chart, explicit order |
| 18 | Dashboard | Root-cause labels crowded | Screenshot | Height scales with category count |
| 19 | Catalogue | Rule IDs skipped K09 | Review of the catalogue | Renumbered K09–K13 everywhere (code, tests, docs) |
| 20 | Metric design | DQ score floored at 0 too easily (2 critical + 2 major = 0), hiding differences between bad profiles | Drill-down review | Penalties 25 / 10 / 3 |
| 21 | Power BI | DAX defines cycle-over-cycle measures but the export held only cycle 1 → always blank | Cross-check of DAX against exported tables | Export both cycles with `audit_cycle`; test added |
| 22 | Accuracy rules | With several document versions per IMO, the cross-reference took the first row, not the latest | Code review | Latest `doc_date` wins; test added |
| 23 | Dashboard | Cycle chart cramped and colours assigned alphabetically ("New" shown in alarm red) | Screenshot | Explicit colour domain, taller chart |
| 24 | Docs drift | Hand-written rule tables would go stale (as the renumbering in #19 showed) | Review | `scripts/build_doc_tables.py` generates catalogue and dictionary from code |

## Insights the validation produced (beyond "it works")

1. **Cross-referencing earns its keep.** Internal rules alone miss every rename, reflag and plausible keying error:
   82% vs 95% recall. This is the quantitative case for a structured documentation extract (OP3).
2. **Sampling cannot close a control gap.** A 50-profile audit sample reached 1 of 6 rule-missed defects. Errors no
   rule can see need a new cross-reference (OP4), not a bigger sample.
3. **Operational data is an independent witness.** Bay-plan reconciliation (B01) confirmed structural errors found by
   other rules and was the only detector for a missing tier. Its coverage is limited to vessels with a recent call.
4. **Staleness accumulates.** Overdue verifications rose from 5 to 14 in three months, while other findings fell.
   A rolling re-verification schedule is needed (OP7).
5. **Score design changes the message.** The same data reads as "97/100, fine" or "38 profiles unsafe to plan"
   depending on the metric. Headline metrics must reflect planning risk.
