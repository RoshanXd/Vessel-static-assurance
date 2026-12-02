import openpyxl

from vsa import audit, evaluate, pipeline, rules, synth


def test_recall_and_no_false_positives(fleet):
    f = rules.run_rules(fleet.vessels, fleet.bays, fleet.reference, synth.AS_OF, bayplan=fleet.bayplan)
    ev = evaluate.evaluate(f, fleet.truth)
    assert len(ev["false_positives"]) == 0
    designed_gaps = {"stack_weight_keying", "tier_count_short"}
    detectable = ev["per_defect"][~ev["per_defect"]["defect_type"].isin(designed_gaps)]
    assert detectable["detected"].all(), detectable[~detectable["detected"]].to_string()


def test_audit_trail_is_tamper_evident():
    t = audit.AuditTrail()
    t.append("a", "DETECTED", "F-1", "", "K07")
    t.append("b", "STATUS_CHANGE", "F-1", "Open", "Rectified")
    assert t.verify() == (True, None)
    t2 = audit.AuditTrail.from_frame(t.to_frame())
    assert t2.verify() == (True, None)
    t.events[0]["after"] = "K08"          # edit history
    assert t.verify() == (False, 1)


def test_wilson_and_sample_size():
    lo, hi = audit.wilson_interval(10, 30)
    assert 0 < lo < 10 / 30 < hi < 1
    assert audit.required_sample_size(0.5, 0.1) == 97
    assert audit.required_sample_size(0.5, 0.1, population=160) < 97


def test_stratified_estimate_is_exact_on_census(fleet):
    risk = audit.risk_scores(fleet.vessels, fleet.vessels.iloc[0:0].assign(vessel_id=[]), synth.AS_OF)
    sample = audit.audit_sample(risk, n_targeted=10, n_random=len(risk), seed=1)   # census
    bad = evaluate.defective_ids(fleet.truth)
    est = audit.estimate_error_rate(sample, bad, len(fleet.vessels))
    assert abs(est["rate"] - fleet.vessels["vessel_id"].isin(bad).mean()) < 1e-9


def test_scores_rag(fleet):
    f = rules.run_rules(fleet.vessels, fleet.bays, fleet.reference, synth.AS_OF)
    s = audit.vessel_scores(fleet.vessels, f)
    red = s[s["planning_readiness"] == "Red"]
    assert (red["critical"] > 0).all()
    assert (s.loc[s["findings"] == 0, "dq_score"] == 100).all()


def test_pipeline_end_to_end(tmp_path):
    res = pipeline.run(n=40, seed=3, out_dir=tmp_path)
    for name in ("findings_cycle1.csv", "vessel_scores.csv", "vessel_static_audit_workbook.xlsx",
                 "run_summary.md", "powerbi/fact_finding.csv", "powerbi/dim_rule.csv", "inputs/vessel_static.csv"):
        assert (tmp_path / name).exists(), name
    wb = openpyxl.load_workbook(tmp_path / "vessel_static_audit_workbook.xlsx")
    assert {"Summary", "Findings", "Vessel scores", "Rule catalogue", "Audit trail"} <= set(wb.sheetnames)
    assert str(wb["Summary"]["B5"].value).startswith("=COUNTIFS(")
    assert wb["Findings"].data_validations.dataValidation
    assert res["trail"].verify()[0]
    import pandas as pd
    ff = pd.read_csv(tmp_path / "powerbi" / "fact_finding.csv")
    assert set(ff["audit_cycle"]) == {"C1", "C2"}          # cycle measures in measures.dax need both
    assert pd.read_csv(tmp_path / "powerbi" / "dim_vessel.csv")["vessel_id"].is_unique
