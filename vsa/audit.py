"""Static Audit: risk-based sampling, vessel scorecards, findings register and audit trail.

Design:
* The rule engine runs on 100% of profiles (automated, detective control).
* The Static Audit is a manual check of a SAMPLE of profiles against the original
  documents, covering what rules cannot see (e.g. values not in any extract).
  The sample combines
    - a targeted part (highest risk scores) to find problems efficiently, and
    - a simple random part, so the population error rate can be estimated without bias.
* Every vessel gets a scorecard on accuracy, completeness and consistency, plus a
  planning-readiness status (RAG) driven by the most severe open finding.
* The findings register carries owner, status, due date (by severity SLA) and
  resolution, with an append-only, hash-chained audit trail.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math

import numpy as np
import pandas as pd

from .reference import size_class
from .rules import RULES
from .schema import MANDATORY, XREF_FIELDS

# Initial risk weights: assumptions to recalibrate with audit results (see analytics.calibrate_risk).
# Open findings get a low weight on purpose: those vessels are already in the rectification workflow,
# and the manual audit adds most value on profiles whose errors the rules cannot see.
RISK_WEIGHTS = {"staleness": 0.40, "size": 0.20, "channel": 0.30, "open_findings": 0.10}
SIZE_RISK = {"ULCV": 1.0, "Neo-Panamax": 0.8, "Panamax": 0.6, "Feeder": 0.4, "Unknown": 1.0}
CHANNEL_RISK = {"Copied from sister vessel": 1.0, "Scanned drawing / PDF": 0.8,
                "Line-provided structured template": 0.3}
SLA_DAYS = {"Critical": 2, "Major": 7, "Minor": 30}
STATUSES = ["Open", "Under review", "Rectified", "Accepted as-is", "False positive"]
# Headline DQ score = 100 minus a penalty per distinct failed rule, by severity (floored at 0).
# A pure pass-rate average hides a single critical error among ~30 fields, which is exactly
# the error that matters to planning, so the headline is severity-weighted. Dimension pass
# rates are still reported separately.
SEVERITY_PENALTY = {"Critical": 25, "Major": 10, "Minor": 3}


# ---------------------------------------------------------------------------
# Scorecards
# ---------------------------------------------------------------------------

def vessel_scores(vessels: pd.DataFrame, findings: pd.DataFrame) -> pd.DataFrame:
    """Accuracy, completeness, consistency (0–100) and planning-readiness RAG per vessel."""
    consistency_rules = [r for r in RULES.values() if r.dimension in ("Validity", "Consistency", "Uniqueness")]
    f = findings if len(findings) else pd.DataFrame(columns=["vessel_id", "rule_id", "dimension", "severity", "field"])
    rows = []
    for v in vessels.to_dict("records"):
        fv = f[f["vessel_id"] == v["vessel_id"]]
        n_missing = (fv["rule_id"] == "C01").sum()
        completeness = 1 - min(n_missing, len(MANDATORY)) / len(MANDATORY)
        if (fv["rule_id"] == "X00").any():
            accuracy = 0.0   # cannot be verified at all
        else:
            wrong = fv.loc[fv["rule_id"] == "X01", "field"].nunique()
            accuracy = 1 - min(wrong, len(XREF_FIELDS)) / len(XREF_FIELDS)
        failed = fv.loc[fv["dimension"].isin(["Validity", "Consistency", "Uniqueness"]), "rule_id"].nunique()
        consistency = 1 - failed / len(consistency_rules)
        sev = set(fv["severity"])
        rag = "Red" if "Critical" in sev else "Amber" if "Major" in sev else "Green"
        distinct = fv.drop_duplicates("rule_id")
        penalty = sum(SEVERITY_PENALTY[s] for s in distinct["severity"])
        rows.append({
            "vessel_id": v["vessel_id"], "imo_no": v.get("imo_no"), "vessel_name": v.get("vessel_name"),
            "size_class": size_class(v.get("teu_capacity")), "operator": v.get("operator"),
            "source_channel": v.get("source_channel"),
            "accuracy": round(100 * accuracy, 1), "completeness": round(100 * completeness, 1),
            "consistency": round(100 * consistency, 1), "dq_score": float(max(0, 100 - penalty)),
            "critical": int((fv["severity"] == "Critical").sum()), "major": int((fv["severity"] == "Major").sum()),
            "minor": int((fv["severity"] == "Minor").sum()), "findings": int(len(fv)),
            "planning_readiness": rag,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Risk-based audit sampling
# ---------------------------------------------------------------------------

def risk_scores(vessels: pd.DataFrame, findings: pd.DataFrame, as_of: dt.date) -> pd.DataFrame:
    open_counts = findings.groupby("vessel_id").size() if len(findings) else pd.Series(dtype=int)
    rows = []
    for v in vessels.to_dict("records"):
        try:
            days = (as_of - pd.to_datetime(v.get("last_verified_date")).date()).days
        except (TypeError, ValueError):
            days = 1_000  # unknown verification date counts as stale
        staleness = min(days / 730, 1.5) / 1.5
        size = SIZE_RISK[size_class(v.get("teu_capacity"))]
        channel = CHANNEL_RISK.get(v.get("source_channel"), 1.0)
        n_open = int(open_counts.get(v["vessel_id"], 0))
        open_f = min(n_open / 3, 1.0)
        score = (RISK_WEIGHTS["staleness"] * staleness + RISK_WEIGHTS["size"] * size
                 + RISK_WEIGHTS["channel"] * channel + RISK_WEIGHTS["open_findings"] * open_f)
        rows.append({"vessel_id": v["vessel_id"], "vessel_name": v.get("vessel_name"),
                     "days_since_verified": days, "size_class": size_class(v.get("teu_capacity")),
                     "source_channel": v.get("source_channel"), "open_findings": n_open,
                     "risk_score": round(100 * score, 1)})
    return pd.DataFrame(rows).sort_values("risk_score", ascending=False).reset_index(drop=True)


def audit_sample(risk: pd.DataFrame, n_targeted: int = 20, n_random: int = 30, seed: int = 3) -> pd.DataFrame:
    """Targeted top-risk vessels plus a simple random sample of the rest (for unbiased estimation)."""
    targeted = risk.head(n_targeted).assign(sample_type="Targeted (risk)")
    rest = risk.iloc[n_targeted:]
    random_part = rest.sample(n=min(n_random, len(rest)), random_state=seed).assign(sample_type="Random")
    return pd.concat([targeted, random_part], ignore_index=True)


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def estimate_error_rate(sample: pd.DataFrame, defective_ids: set[str], population: int) -> dict:
    """Stratified estimate of the share of profiles with at least one error.

    The targeted stratum is a census of the top-risk profiles (its errors are counted, not estimated);
    the random stratum is a simple random sample of the remaining N_rest profiles, scaled up to N_rest.
    Using the random part alone would be biased low, because the riskiest profiles were removed first.
    """
    tgt = sample[sample["sample_type"] != "Random"]
    rnd = sample[sample["sample_type"] == "Random"]
    k_t = int(tgt["vessel_id"].isin(defective_ids).sum())
    k_r = int(rnd["vessel_id"].isin(defective_ids).sum())
    n_r, n_rest = len(rnd), population - len(tgt)
    if n_r == 0 or population == 0:
        return {"n": n_r, "with_error": k_r, "rate": float("nan"), "ci_low": float("nan"), "ci_high": float("nan")}
    lo_r, hi_r = wilson_interval(k_r, n_r)
    rate = (k_t + k_r / n_r * n_rest) / population
    return {"n": n_r, "with_error": k_r, "targeted_n": len(tgt), "targeted_with_error": k_t, "rate": rate,
            "ci_low": (k_t + lo_r * n_rest) / population, "ci_high": (k_t + hi_r * n_rest) / population}


def required_sample_size(p: float = 0.3, margin: float = 0.10, z: float = 1.96, population: int | None = None) -> int:
    """Sample size for estimating a proportion within ±margin, with finite-population correction."""
    n0 = z * z * p * (1 - p) / (margin * margin)
    if population:
        n0 = n0 / (1 + (n0 - 1) / population)
    return int(math.ceil(n0))


# ---------------------------------------------------------------------------
# Findings register and audit trail
# ---------------------------------------------------------------------------

def findings_register(findings: pd.DataFrame, as_of: dt.date, cycle: str = "C1") -> pd.DataFrame:
    reg = findings.copy()
    reg.insert(1, "audit_cycle", cycle)
    reg["detected_date"] = as_of
    reg["due_date"] = [as_of + dt.timedelta(days=SLA_DAYS[s]) for s in reg["severity"]]
    reg["status"] = "Open"
    reg["owner"] = "Vessel Static team"
    reg["confirmed_root_cause"] = ""
    reg["resolution_note"] = ""
    reg["closed_date"] = pd.Series([None] * len(reg), index=reg.index, dtype=object)
    return reg


class AuditTrail:
    """Append-only event log; each event's hash covers the previous hash (tamper-evident)."""

    COLUMNS = ["seq", "timestamp", "actor", "action", "finding_id", "before", "after", "prev_hash", "hash"]

    def __init__(self):
        self.events: list[dict] = []

    @staticmethod
    def _digest(e: dict) -> str:
        payload = {k: e[k] for k in ("seq", "timestamp", "actor", "action", "finding_id", "before", "after", "prev_hash")}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()

    def append(self, actor: str, action: str, finding_id: str, before="", after="", timestamp=None) -> dict:
        e = {"seq": len(self.events) + 1, "timestamp": str(timestamp or dt.datetime.now().replace(microsecond=0)),
             "actor": actor, "action": action, "finding_id": finding_id, "before": str(before), "after": str(after),
             "prev_hash": self.events[-1]["hash"] if self.events else "GENESIS"}
        e["hash"] = self._digest(e)
        self.events.append(e)
        return e

    def verify(self) -> tuple[bool, int | None]:
        """Return (ok, first broken seq)."""
        prev = "GENESIS"
        for e in self.events:
            if e["prev_hash"] != prev or self._digest(e) != e["hash"]:
                return False, e["seq"]
            prev = e["hash"]
        return True, None

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.events, columns=self.COLUMNS)

    @classmethod
    def from_frame(cls, df: pd.DataFrame) -> "AuditTrail":
        t = cls()
        t.events = [{k: (int(v) if k == "seq" else ("" if pd.isna(v) else str(v))) for k, v in r.items()}
                    for r in df[cls.COLUMNS].to_dict("records")]
        return t


def simulate_workflow(register: pd.DataFrame, trail: AuditTrail, as_of: dt.date, seed: int = 5) -> pd.DataFrame:
    """Walk findings through the workflow so the register and dashboards show a realistic mix of statuses.

    Illustrative only: statuses here are simulated, not observed.
    """
    rng = np.random.default_rng(seed)
    reg = register.copy()
    ts0 = dt.datetime.combine(as_of, dt.time(8, 0))
    for i, r in reg.iterrows():
        trail.append("rule-engine", "DETECTED", r["finding_id"], "", r["rule_id"], ts0)
    changes = []
    for i, r in reg.iterrows():
        u = rng.random()
        days = int(rng.integers(0, SLA_DAYS[r["severity"]] * 2 + 1))
        ts = ts0 + dt.timedelta(days=days, hours=int(rng.integers(1, 9)))
        if u < 0.55:
            new = "Rectified"
            reg.at[i, "resolution_note"] = "Corrected against source document"
            reg.at[i, "confirmed_root_cause"] = r["suggested_root_cause"]
            reg.at[i, "closed_date"] = ts.date()
        elif u < 0.65 and r["severity"] == "Minor":
            new = "Accepted as-is"
            reg.at[i, "resolution_note"] = "Genuine vessel feature; documented exception"
            reg.at[i, "closed_date"] = ts.date()
        elif u < 0.85:
            new = "Under review"
        else:
            continue
        changes.append((ts, r["finding_id"], new))
        reg.at[i, "status"] = new
    for ts, fid, new in sorted(changes):   # chronological trail
        trail.append("auditor", "STATUS_CHANGE", fid, "Open", new, ts)
    return reg
