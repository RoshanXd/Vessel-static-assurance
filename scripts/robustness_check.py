"""Robustness check across many random fleets.

For each seed: generate a fleet, run all rules, and record
  * recall per defect type and false positives,
  * findings on the clean fleet (must be 0),
  * whether the stratified audit-sample 95% CI contains the true error rate.

Usage:  python scripts/robustness_check.py --seeds 30
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vsa import audit, evaluate, rules, synth  # noqa: E402


def one(seed: int, n: int) -> tuple[dict, pd.DataFrame]:
    r = synth.generate(n=n, seed=seed)
    f = rules.run_rules(r.vessels, r.bays, r.reference, synth.AS_OF, bayplan=r.bayplan)
    clean_ref = synth.reference_from(r.clean, np.random.default_rng(seed))
    clean_f = rules.run_rules(r.clean, r.clean_bays, clean_ref, synth.AS_OF, bayplan=r.bayplan)
    ev = evaluate.evaluate(f, r.truth)
    bad = evaluate.defective_ids(r.truth)
    sample = audit.audit_sample(audit.risk_scores(r.vessels, f, synth.AS_OF), 20, 30, seed)
    est = audit.estimate_error_rate(sample, bad, len(r.vessels))
    true = r.vessels["vessel_id"].isin(bad).mean()
    row = {"seed": seed, "profiles": len(r.vessels), "planted": len(r.truth), "findings": len(f),
           "recall": ev["overall_recall"], "false_positives": len(ev["false_positives"]),
           "clean_fleet_findings": len(clean_f), "true_rate": true, "est_rate": est["rate"],
           "ci_covers": est["ci_low"] <= true <= est["ci_high"]}
    return row, ev["recall_by_type"].reset_index().assign(seed=seed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--n", type=int, default=160)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "output")
    a = ap.parse_args()
    t0 = time.time()
    rows, recalls = [], []
    for s in range(1, a.seeds + 1):
        row, rec = one(s, a.n)
        rows.append(row)
        recalls.append(rec)
    runs = pd.DataFrame(rows)
    rec = pd.concat(recalls)
    by_type = (rec.groupby("defect_type").agg(planted=("planted", "sum"), detected=("detected", "sum"))
               .assign(recall=lambda d: d["detected"] / d["planted"]).sort_values("recall"))
    a.out.mkdir(parents=True, exist_ok=True)
    runs.to_csv(a.out / "robustness_runs.csv", index=False)
    by_type.reset_index().to_csv(a.out / "robustness_recall_by_type.csv", index=False)

    print(f"Seeds: {a.seeds}  |  fleet size: {a.n}  |  runtime {time.time() - t0:.0f}s")
    print(f"Overall recall: mean {runs.recall.mean():.1%}, min {runs.recall.min():.1%}, max {runs.recall.max():.1%}")
    print(f"False positives (total over all seeds): {runs.false_positives.sum()}")
    print(f"Findings on clean fleets (total): {runs.clean_fleet_findings.sum()}")
    print(f"Audit CI coverage of the true error rate: {runs.ci_covers.mean():.0%} (target ≈ 95%)")
    print(f"Mean true rate {runs.true_rate.mean():.1%} vs mean estimate {runs.est_rate.mean():.1%}")
    print("\nRecall by defect type (pooled):")
    print(by_type.to_string(float_format=lambda x: f"{x:.1%}"))


if __name__ == "__main__":
    main()
