"""Measure the rule engine against the planted defects (ground truth).

* Recall: share of planted defects caught by at least one of their expected rules.
* False positives: findings on vessels that carry no planted defect (must be 0 on clean data).
* Secondary detections: extra findings on defective vessels raised by other rules
  (true signals, just not the primary rule).
"""

from __future__ import annotations

import pandas as pd


def defective_ids(truth: pd.DataFrame) -> set[str]:
    ids = set(truth["vessel_id"])
    if "linked_id" in truth:
        ids |= {x for x in truth["linked_id"] if isinstance(x, str) and x}
    return ids


def evaluate(findings: pd.DataFrame, truth: pd.DataFrame) -> dict[str, pd.DataFrame | float | int]:
    by_vessel = findings.groupby("vessel_id")["rule_id"].agg(set).to_dict() if len(findings) else {}
    rows = []
    for t in truth.to_dict("records"):
        expected = set(t["expected_rules"].split(","))
        fired = set(by_vessel.get(t["vessel_id"], set()))
        if t.get("linked_id"):
            fired |= by_vessel.get(t["linked_id"], set())
        hit = sorted(expected & fired)
        rows.append({**t, "detected": bool(hit), "detected_by": ",".join(hit)})
    per_defect = pd.DataFrame(rows)

    recall = (per_defect.groupby("defect_type")
              .agg(planted=("detected", "size"), detected=("detected", "sum"))
              .assign(recall=lambda d: d["detected"] / d["planted"])
              .sort_values(["recall", "planted"], ascending=[True, False]))

    bad_ids = defective_ids(truth)
    fp = findings[~findings["vessel_id"].isin(bad_ids)] if len(findings) else findings
    expected_by_vessel: dict[str, set] = {}
    for t in truth.to_dict("records"):
        for vid in (t["vessel_id"], t.get("linked_id")):
            if vid:
                expected_by_vessel.setdefault(vid, set()).update(t["expected_rules"].split(","))
    secondary = findings[findings.apply(
        lambda r: r["vessel_id"] in bad_ids and r["rule_id"] not in expected_by_vessel.get(r["vessel_id"], set()),
        axis=1)] if len(findings) else findings

    return {
        "per_defect": per_defect,
        "recall_by_type": recall,
        "overall_recall": float(per_defect["detected"].mean()) if len(per_defect) else float("nan"),
        "false_positives": fp,
        "secondary": secondary,
        "n_findings": int(len(findings)),
    }
