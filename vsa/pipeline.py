"""End-to-end run: generate -> validate -> evaluate -> audit -> second cycle -> analytics -> export."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd


from . import analytics, audit, evaluate, export, rules, synth
from .schema import data_dictionary

CYCLE2_AS_OF = dt.date(2027, 3, 1)


def run(n: int = 160, seed: int = 7, as_of: dt.date = synth.AS_OF, out_dir: Path | None = None) -> dict:
    r = synth.generate(n=n, seed=seed, as_of=as_of)

    # Cycle 1: full rule set (internal + documentation + bay plan) and internal-only for comparison.
    f1 = rules.run_rules(r.vessels, r.bays, r.reference, as_of, bayplan=r.bayplan)
    f_internal = rules.run_rules(r.vessels, r.bays, None, as_of)
    ev = evaluate.evaluate(f1, r.truth)
    ev_internal = evaluate.evaluate(f_internal, r.truth)
    clean_check = rules.run_rules(r.clean, r.clean_bays, synth.reference_from(
        r.clean, __import__("numpy").random.default_rng(seed)), as_of, bayplan=r.bayplan)

    scores = audit.vessel_scores(r.vessels, f1)
    risk = audit.risk_scores(r.vessels, f1, as_of)
    sample = audit.audit_sample(risk, n_targeted=20, n_random=30, seed=seed)
    bad_ids = evaluate.defective_ids(r.truth)
    estimate = audit.estimate_error_rate(sample, bad_ids, len(r.vessels))
    true_rate = r.vessels["vessel_id"].isin(bad_ids).mean()
    targeted_hit = sample.loc[sample["sample_type"] != "Random", "vessel_id"].isin(bad_ids).mean()
    # Value of the manual audit: defects the rules missed that sit on sampled profiles.
    missed = ev["per_defect"][~ev["per_defect"]["detected"]]
    missed_in_sample = int(missed["vessel_id"].isin(set(sample["vessel_id"])).sum())

    trail = audit.AuditTrail()
    register = audit.findings_register(f1, as_of, "C1")
    register = audit.simulate_workflow(register, trail, as_of, seed=seed)

    # Cycle 2: rectification + new update batch, re-run the same rules.
    r2 = synth.simulate_next_cycle(r, set(f1["vessel_id"]), seed=seed + 4, as_of=CYCLE2_AS_OF)
    f2 = rules.run_rules(r2.vessels, r2.bays, r2.reference, CYCLE2_AS_OF, bayplan=r2.bayplan)
    f2, cycle = analytics.cycle_comparison(f1, f2)
    scores2 = audit.vessel_scores(r2.vessels, f2)

    res = dict(
        synth=r, synth2=r2, findings=f1, findings_internal=f_internal, findings2=f2,
        eval=ev, eval_internal=ev_internal, clean_check=clean_check,
        scores=scores, scores2=scores2, risk=risk, sample=sample,
        estimate=estimate | {"true_rate": float(true_rate), "targeted_hit_rate": float(targeted_hit),
                            "missed_by_rules": int(len(missed)), "missed_in_sample": missed_in_sample,
                            "sample_size": int(len(sample))},
        register=register, trail=trail, cycle=cycle,
        kpis=analytics.kpis(r.vessels, f1, scores), kpis2=analytics.kpis(r2.vessels, f2, scores2),
        pareto_rule=analytics.pareto(f1, "rule_id", "rule_name"),
        pareto_field=analytics.pareto(f1, "field"),
        root_causes=analytics.root_cause_summary(f1),
        by_channel=analytics.segment_rates(scores, "source_channel"),
        by_size=analytics.segment_rates(scores, "size_class"),
        calibration=analytics.calibrate_risk(scores),
        catalogue=rules.rule_catalogue(), dictionary=data_dictionary(), as_of=as_of,
    )
    if out_dir:
        write_outputs(res, Path(out_dir))
    return res


def write_outputs(res: dict, out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    r = res["synth"]
    inputs = out / "inputs"
    inputs.mkdir(exist_ok=True)
    files = {
        inputs / "vessel_static.csv": r.vessels, inputs / "bay_structure.csv": r.bays,
        inputs / "documentation_extract.csv": r.reference, inputs / "ground_truth_planted_defects.csv": r.truth,
        out / "findings_cycle1.csv": res["findings"], out / "findings_cycle2.csv": res["findings2"],
        out / "vessel_scores.csv": res["scores"], out / "audit_risk_ranking.csv": res["risk"],
        out / "audit_sample.csv": res["sample"], out / "rule_recall.csv": res["eval"]["recall_by_type"].reset_index(),
        out / "rule_recall_internal_only.csv": res["eval_internal"]["recall_by_type"].reset_index(),
        out / "recurring_by_rule.csv": res["cycle"]["by_rule"], out / "root_causes.csv": res["root_causes"],
    }
    for p, df in files.items():
        df.to_csv(p, index=False)
    r.bayplan.to_csv(inputs / "bayplan_positions.csv.gz", index=False, compression="gzip")
    paths = list(files) + [inputs / "bayplan_positions.csv.gz"]
    trail_df = res["trail"].to_frame()
    paths.append(export.excel_workbook(out / "vessel_static_audit_workbook.xlsx", res["register"], res["scores"],
                                       res["catalogue"], res["dictionary"], res["sample"], trail_df, res["as_of"]))
    # Power BI gets both audit cycles so cycle-over-cycle measures work.
    reg2 = audit.findings_register(res["findings2"].drop(columns=["cycle_status"], errors="ignore"), CYCLE2_AS_OF, "C2")
    vessels_all = pd.concat([r.vessels, res["synth2"].vessels]).drop_duplicates("vessel_id", keep="last")
    scores_all = pd.concat([res["scores"].assign(audit_cycle="C1"), res["scores2"].assign(audit_cycle="C2")])
    paths += export.powerbi_star(out / "powerbi", vessels_all, scores_all, pd.concat([res["register"], reg2]),
                                 res["catalogue"], trail_df)
    (out / "run_summary.md").write_text(summary_markdown(res))
    paths.append(out / "run_summary.md")
    return paths


def summary_markdown(res: dict) -> str:
    k, k2, ev, evi, est, cyc = res["kpis"], res["kpis2"], res["eval"], res["eval_internal"], res["estimate"], res["cycle"]
    rec = ev["recall_by_type"]
    lines = [
        "# Pipeline run summary (synthetic data)", "",
        f"Audit date (cycle 1): {res['as_of']}  |  cycle 2: {CYCLE2_AS_OF}", "",
        "## Cycle 1 data quality",
        f"- Profiles: {k['profiles']}  |  findings: {k['findings']}  |  critical: {k['critical']}",
        f"- Planning readiness: Red {k['red']}, Amber {k['amber']}, Green {k['green']}  "
        f"({k['clean_profiles_pct']:.1f}% of profiles have no findings)",
        f"- Average DQ score (severity-weighted) {k['avg_dq_score']:.1f}; dimension pass rates: accuracy "
        f"{k['avg_accuracy']:.1f}%, completeness {k['avg_completeness']:.1f}%, consistency {k['avg_consistency']:.1f}%", "",
        "## Rule engine vs planted defects",
        f"- Overall recall, full rule set: {ev['overall_recall']:.1%}  |  internal rules only: {evi['overall_recall']:.1%}",
        f"- False positives on profiles without planted defects: {len(ev['false_positives'])}",
        f"- Findings on the clean fleet (must be 0): {len(res['clean_check'])}",
        f"- Secondary detections (true signals from non-primary rules): {len(ev['secondary'])}", "",
        "| Defect type | Planted | Detected | Recall |", "|---|---:|---:|---:|",
        *[f"| {t} | {int(r.planted)} | {int(r.detected)} | {r.recall:.0%} |" for t, r in rec.iterrows()], "",
        "## Audit sampling",
        f"- True share of profiles with ≥1 planted defect: {est['true_rate']:.1%}",
        f"- Stratified estimate from the audit sample: {est['rate']:.1%} "
        f"(95% CI {est['ci_low']:.1%}–{est['ci_high']:.1%}; {est['targeted_n']} targeted + {est['n']} random)",
        f"- Share of the risk-targeted stratum with a defect: {est['targeted_hit_rate']:.1%}",
        f"- Defects missed by all rules: {est['missed_by_rules']}, of which on audit-sampled profiles: "
        f"{est['missed_in_sample']} (sample = {est['sample_size']} of {k['profiles']} profiles)", "",
        "## Cycle 2 (after rectification + new update batch)",
        f"- Findings: {cyc['cycle1']} → {cyc['cycle2']}  |  resolved from cycle 1: {cyc['resolved_from_cycle1']}",
        f"- Cycle-2 findings: persistent {cyc['persistent']}, recurring {cyc['recurring']}, new {cyc['new']}",
        f"- Average DQ score {k['avg_dq_score']:.1f} → {k2['avg_dq_score']:.1f}; Red profiles {k['red']} → {k2['red']}",
        "",
    ]
    return "\n".join(lines)
