"""Analytics for visibility: KPIs, Pareto of recurring discrepancies, segment comparisons,
cycle-over-cycle recurrence and risk-weight calibration."""

from __future__ import annotations

import pandas as pd


def kpis(vessels: pd.DataFrame, findings: pd.DataFrame, scores: pd.DataFrame) -> dict:
    n = len(vessels)
    clean = int((scores["findings"] == 0).sum()) if n else 0
    return {
        "profiles": n,
        "findings": int(len(findings)),
        "clean_profiles_pct": 100 * clean / n if n else 0.0,
        "red": int((scores["planning_readiness"] == "Red").sum()),
        "amber": int((scores["planning_readiness"] == "Amber").sum()),
        "green": int((scores["planning_readiness"] == "Green").sum()),
        "avg_dq_score": float(scores["dq_score"].mean()) if n else 0.0,
        "avg_accuracy": float(scores["accuracy"].mean()) if n else 0.0,
        "avg_completeness": float(scores["completeness"].mean()) if n else 0.0,
        "avg_consistency": float(scores["consistency"].mean()) if n else 0.0,
        "critical": int((findings["severity"] == "Critical").sum()) if len(findings) else 0,
    }


def pareto(findings: pd.DataFrame, by: str = "rule_id", label: str | None = None) -> pd.DataFrame:
    if findings.empty:
        return pd.DataFrame(columns=[by, "findings", "share", "cum_share"])
    g = findings.groupby(by).size().sort_values(ascending=False).rename("findings").reset_index()
    if label and label in findings:
        names = findings.drop_duplicates(by).set_index(by)[label]
        g[label] = g[by].map(names)
    g["share"] = g["findings"] / g["findings"].sum()
    g["cum_share"] = g["share"].cumsum()
    return g


def segment_rates(scores: pd.DataFrame, by: str) -> pd.DataFrame:
    """Share of profiles not fit for planning (Red/Amber), by segment, with counts so small groups are visible."""
    g = scores.groupby(by).agg(
        profiles=("vessel_id", "size"),
        red=("planning_readiness", lambda s: (s == "Red").sum()),
        amber=("planning_readiness", lambda s: (s == "Amber").sum()),
        avg_dq_score=("dq_score", "mean"),
        findings_per_profile=("findings", "mean"),
    )
    g["not_ready_pct"] = 100 * (g["red"] + g["amber"]) / g["profiles"]
    return g.sort_values("not_ready_pct", ascending=False).reset_index()


def dimension_by_segment(findings: pd.DataFrame, scores: pd.DataFrame, by: str = "size_class") -> pd.DataFrame:
    """Findings per 100 profiles, by dimension and segment (normalised so segment size does not distort)."""
    if findings.empty:
        return pd.DataFrame(columns=[by, "dimension", "per_100"])
    f = findings.merge(scores[["vessel_id", by]], on="vessel_id", how="left")
    counts = f.groupby([by, "dimension"]).size().rename("findings").reset_index()
    sizes = scores.groupby(by).size().rename("profiles")
    counts = counts.merge(sizes, left_on=by, right_index=True)
    counts["per_100"] = 100 * counts["findings"] / counts["profiles"]
    return counts


def root_cause_summary(findings: pd.DataFrame) -> pd.DataFrame:
    if findings.empty:
        return pd.DataFrame(columns=["suggested_root_cause", "findings", "vessels", "critical"])
    return (findings.groupby("suggested_root_cause")
            .agg(findings=("finding_id", "size"), vessels=("vessel_id", "nunique"),
                 critical=("severity", lambda s: (s == "Critical").sum()))
            .sort_values("findings", ascending=False).reset_index())


def cycle_comparison(f1: pd.DataFrame, f2: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Classify cycle-2 findings as persistent, recurring or new, and summarise by rule.

    persistent: same finding ID in both cycles (not rectified)
    recurring:  same vessel and rule, but a different field/location (the problem came back)
    new:        vessel/rule pair not seen in cycle 1
    """
    ids1 = set(f1["finding_id"])
    pairs1 = set(zip(f1["vessel_id"], f1["rule_id"]))
    f2 = f2.copy()
    f2["cycle_status"] = [
        "Persistent" if fid in ids1 else "Recurring" if (v, r) in pairs1 else "New"
        for fid, v, r in zip(f2["finding_id"], f2["vessel_id"], f2["rule_id"])
    ]
    by_rule = (pd.concat([f1.assign(cycle="Cycle 1"), f2.assign(cycle="Cycle 2")])
               .groupby(["rule_id", "rule_name", "cycle"]).size().unstack(fill_value=0).reset_index())
    for c in ("Cycle 1", "Cycle 2"):
        if c not in by_rule:
            by_rule[c] = 0
    by_rule["change"] = by_rule["Cycle 2"] - by_rule["Cycle 1"]
    resolved = len(ids1 - set(f2["finding_id"]))
    summary = {
        "cycle1": len(f1), "cycle2": len(f2), "resolved_from_cycle1": resolved,
        "persistent": int((f2["cycle_status"] == "Persistent").sum()),
        "recurring": int((f2["cycle_status"] == "Recurring").sum()),
        "new": int((f2["cycle_status"] == "New").sum()),
    }
    # Rules that keep reappearing across vessels in both cycles are the recurring discrepancies to fix at source.
    rules1, rules2 = f1.groupby("rule_id")["vessel_id"].nunique(), f2.groupby("rule_id")["vessel_id"].nunique()
    by_rule["vessels_c1"] = by_rule["rule_id"].map(rules1).fillna(0).astype(int)
    by_rule["vessels_c2"] = by_rule["rule_id"].map(rules2).fillna(0).astype(int)
    by_rule["recurring_rule"] = (by_rule["vessels_c1"] > 0) & (by_rule["vessels_c2"] > 0)
    return f2, summary | {"by_rule": by_rule.sort_values("Cycle 2", ascending=False)}


def calibrate_risk(scores: pd.DataFrame) -> pd.DataFrame:
    """Observed not-ready rate per risk factor level: evidence to re-weight the audit risk model."""
    out = []
    for factor in ("source_channel", "size_class"):
        seg = segment_rates(scores, factor)
        for r in seg.to_dict("records"):
            out.append({"factor": factor, "level": r[factor], "profiles": r["profiles"],
                        "not_ready_pct": round(r["not_ready_pct"], 1)})
    return pd.DataFrame(out)
