# 04 · Static Audit methodology

## Purpose

The rule engine checks 100% of profiles for what can be checked automatically. The **Static Audit** is a manual
re-verification of a sample of profiles against original documents. It answers two questions:

1. *How good is the data really?* An unbiased error-rate estimate with a confidence interval.
2. *What are the rules missing?* Errors the auditor finds that no rule flagged. Each one is a candidate new rule,
   or a new field for the documentation extract.

## Audit cycle

```mermaid
flowchart LR
    A[Plan: risk scores + sample] --> B[Prepare: pre-filled worksheet<br/>with rule findings]
    B --> C[Verify against documents<br/>field by field, bay by bay]
    C --> D[Record findings<br/>register + evidence]
    D --> E[Rectify / accept<br/>within SLA]
    E --> F[Analyse: error rate, root causes,<br/>recurrence, rule gaps]
    F --> G[Improve rules, templates,<br/>risk weights]
    G --> A
```

Proposed cadence: baseline audit in March, second cycle in May (two cycles allow recurrence to be measured), then
quarterly.

## Sample design

**Stratified: targeted census + simple random sample.**

* **Targeted stratum:** the top-N profiles by risk score are all audited. This finds problems efficiently.
* **Random stratum:** a simple random sample of the *remaining* profiles. This makes estimation possible.

Risk score (initial weights; recalibrate after each cycle with `analytics.calibrate_risk`):

| Factor | Weight | Rationale |
|---|---|---|
| Days since last verification (capped at 1.5 × 730) | 40% | Older profiles miss more changes |
| Source channel (copied from sister vessel > scanned PDF > structured template) | 30% | Hypothesis from Phase 1; test it with audit results |
| Size class (ULCV > Neo-Panamax > Panamax > Feeder) | 20% | Bigger ships, more slots, more impact per error |
| Open findings from the rule engine | 10% | Low on purpose: those profiles are already in rectification |

**Estimating the error rate.** Using only the random part is biased low, because the riskiest profiles were removed
before sampling. Prototype v1 did exactly that and under-estimated (flaw 9 in [08](08_validation_and_flaw_log.md)).
The correct estimator:

```
rate = ( errors in targeted stratum  +  (errors in random sample / random sample size) × profiles not targeted ) / all profiles
```

with a 95% interval from the Wilson interval of the random-sample proportion, scaled the same way. On 100 synthetic
fleets the estimator's bias was +0.2 points (standard error 0.7) and the interval covered the true rate in 97% of
runs.

**Sample size.** To estimate a proportion *p* within ±*m* at 95% confidence:
n₀ = 1.96² · p(1−p) / m², then finite-population correction n = n₀ / (1 + (n₀−1)/N).
For N = 160, p ≈ 0.4 and m = 0.10, about 60 random profiles are needed (`audit.required_sample_size`). The default
of 30 random profiles gives a wider interval (±~14 points); choose with the team based on audit capacity.

## Procedure per profile

Use [`templates/static_audit_checklist.md`](../templates/static_audit_checklist.md). In short:

1. Pull the latest documents (registry, tonnage, load line, GA, bay plan, Cargo Securing Manual). Note each document's date.
2. Verify identity fields; check for reflag or rename since the last coding.
3. Verify dimensions, tonnages and capacities within the tolerances in the data dictionary.
4. Verify structure bay by bay: rows, row 00, tiers and tier numbering, reefer slots. Compare with the latest arrival bay plan if available.
5. Verify stack limits against the Cargo Securing Manual / loading manual. *No automated rule covers a plausible keying error here.*
6. For every discrepancy, record: field, location, coded value, document value, document reference and date,
   severity, suggested root cause.
7. Record "no discrepancy" explicitly for audited profiles without findings. Absence of evidence must be evidence.

## Findings lifecycle and audit trail

```mermaid
stateDiagram-v2
    [*] --> Open : detected (rule engine or auditor)
    Open --> UnderReview : assigned / investigating
    UnderReview --> Rectified : corrected against source document
    UnderReview --> AcceptedAsIs : genuine vessel feature, documented exception
    UnderReview --> FalsePositive : rule wrong, so tune the rule
    Open --> Rectified
    Rectified --> [*]
    AcceptedAsIs --> [*]
    FalsePositive --> [*]
```

* Each finding carries: ID (stable across cycles), rule, severity, field, location, coded vs expected value,
  suggested and confirmed root cause, owner, due date (SLA), status, resolution note, closed date.
* Every status change is appended to the **audit trail**: actor, timestamp, before → after. Each event's SHA-256 hash
  includes the previous event's hash, so any later edit of history breaks the chain and is detected
  (`AuditTrail.verify()`). This gives an auditable record without special software. In production, the team's system
  of record should hold the trail; the hash chain shows the requirement.
* "False positive" closures feed back into the rule catalogue (threshold or logic change, logged with reason).

## Reporting per audit

1. Scope and sample (targeted + random, sizes, risk weights used).
2. Estimated error rate with 95% CI, by dimension and by severity.
3. Top recurring discrepancies (Pareto by rule and by field) and root causes.
4. Findings that no rule caught → proposed new rules / extract fields.
5. Cycle comparison (persistent / recurring / new) from the second cycle on.
6. Actions with owners and dates.
