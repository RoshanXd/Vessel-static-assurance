# 09 · Limitations and next steps

## Limitations: read before quoting any number

1. **All results are on synthetic data.** Recall, error rates, segment differences and cycle trends describe a
   simulated fleet whose defects were designed by the same person who wrote the rules. They demonstrate the method.
   They say nothing about any real fleet.
2. **Segment findings are planted.** Copied and scanned sources were given higher defect propensities on purpose.
   The "62% vs 14% not-ready" contrast shows how the analysis would reveal such a pattern; it is not evidence that one
   exists.
3. **Circularity.** Rules and defects were designed together. The two hard defects and the multi-seed tests reduce,
   but do not remove, this bias. The real test is the false-positive and "missed by rules" rate in the first real audit.
4. **Simplified structure model.** Vessel-level stack limits (not per bay), no 45 ft positions, no lashing bridges,
   visibility line, IMDG zones or hatch-cover geometry. Bays are modelled as continuous; real ships have gaps (e.g.
   accommodation) that S04 would flag as Minor and that need an "accepted as-is" exception.
5. **Plausibility bounds are generic.** Ranges suit container ships in general. Calibrate with real data (February).
6. **MID table is a subset** of ITU allocations (13 flags). K01 is skipped for flags outside it; extend from the ITU
   MARS database.
7. **Bay-plan reconciliation uses a simplified position file** (IMO + BBRRTT). Real BAPLIE parsing, 45 ft and
   special positions, and EDI quality issues are not handled.
8. **Workflow statuses are simulated** in the demo register.
9. **Audit-trail hashing is a demonstration** of the tamper-evidence requirement. In production the system of
   record should provide it.

## Next steps

| When | Step |
|---|---|
| Phase 1 | Validate the document-to-field map, mandatory list and severities; answer the question bank |
| Feb wk 1–2 | Map real field names to `vsa/schema.py`; load an extract; run in shadow mode; review every finding with the team |
| Feb wk 3–4 | Tune thresholds and severities; log every change; target false positives < 5% of findings |
| Mar | Audit 1 with the stratified design; record rule-missed discrepancies → new rules/fields |
| Apr | Power BI on the star schema; process workshops; re-score the improvement register with real evidence |
| May | Pilot pre-release validation and bay-plan reconciliation for 4 weeks; Audit 2; measure recurrence |
| Jun | Business case, runbook, handover of rule catalogue ownership |
