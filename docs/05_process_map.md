# 05 · Vessel Static process map: as-is hypothesis and to-be design

> The as-is map below is a **hypothesis** built from how master-data maintenance typically runs. It is the
> starting point for Phase 1 observation and the April workshops, not a description of any terminal's actual
> process. Replace each step with what is observed, and record time per step and hand-offs.

## As-is (hypothesis to validate)

```mermaid
flowchart TD
    T1([Trigger: new vessel / first call]) --> R
    T2([Trigger: reflag, rename, modification]) --> R
    T3([Trigger: planner reports a mismatch]) --> R
    R[Request documents from line / agent<br/><i>email, manual follow-up</i>] --> W{Documents<br/>complete?}
    W -- no --> R
    W -- yes --> S{Sister vessel<br/>already coded?}
    S -- yes --> CP[Copy sister profile,<br/>adjust differences<br/><i>manual</i>]
    S -- no --> CN[Code profile from drawings / PDFs<br/><i>manual keying, bay by bay</i>]
    CP --> PC[Peer check<br/><i>visual, unstructured</i>]
    CN --> PC
    PC --> REL[Release to planning]
    REL --> USE[Used for ship planning]
    USE --> ISS{Issue found<br/>at planning or quay?}
    ISS -- yes --> T3
    ISS -- no --> AUD[Occasional audit<br/><i>ad hoc sample</i>]
```

### Touchpoints to measure (template)

| # | Step | Manual? | Typical issue (hypothesis) | Measure in Phase 1 |
|---|---|---|---|---|
| 1 | Request documents | Yes | Chasing, incomplete sets, unclear which version | Requests/week, days to complete set |
| 2 | Decide sister-copy vs new | Yes | Differences between sisters missed | % profiles copied; errors per copied profile |
| 3 | Key particulars | Yes | Transposed digits, unit slips | Minutes per profile; keying errors found later |
| 4 | Key bay structure | Yes | Row 00, tier numbering, even/odd bays | Minutes per vessel; structural findings |
| 5 | Peer check | Yes | No checklist, depends on reviewer | % checked; findings caught at peer check |
| 6 | Reflag / rename update | Yes | Only some identifiers updated | Time from document date to profile update |
| 7 | Issue from planning / quay | Reactive | Error discovered late, at highest cost | Incidents/month attributed to static data |
| 8 | Audit | Yes, ad hoc | No sample design, no trend, no trail | Profiles audited/quarter; findings/profile |

### Pain-point categories to look for

* **Repetition:** the same values typed into several places, or re-checked by several people.
* **Unstructured inputs:** PDFs and drawings instead of structured data.
* **Late detection:** errors found by planners or at the quay instead of at coding.
* **No feedback loop:** recurring errors are fixed one by one, never at source.
* **Invisible state:** nobody can say how good the data is today, or whether it is improving.

## To-be design

```mermaid
flowchart TD
    T([Trigger: new vessel, reflag/rename, modification,<br/>or automated alert]) --> I
    I[Structured intake<br/>standard template + document checklist<br/>with document dates] --> C
    C[Code profile<br/><i>sister copy only via 'diff checklist'</i>] --> V
    V[Automated validation<br/>rule engine: C, V, K, S, U, X rules] --> G{Critical or<br/>Major findings?}
    G -- yes --> C
    G -- no --> M[Maker-checker sign-off<br/>risk-based checklist]
    M --> REL[Release to planning<br/>with readiness status]
    REL --> OPS[Each arrival: bay-plan reconciliation B01<br/>+ nightly full-population rule run]
    OPS --> ALERT{New finding?}
    ALERT -- yes --> REG[Findings register<br/>SLA, owner, audit trail]
    REG --> C
    ALERT -- no --> OPS
    REL --> AUD[Quarterly Static Audit<br/>stratified sample, documented method]
    AUD --> REG
    REG --> AN[Monthly analytics:<br/>Pareto, root cause, recurrence]
    AN --> FIX[Fix at source:<br/>templates, rules, training, line data]
    FIX --> I
```

### What changes

| Aspect | As-is (hypothesis) | To-be |
|---|---|---|
| Detection point | Planning / quay / ad hoc audit | At coding (automated), on each arrival (B01), nightly (full run) |
| Checks | Visual peer check | 32 explainable rules + risk-based maker-checker checklist |
| Inputs | PDFs and email | Structured template + document checklist with dates |
| Reflag / rename | Depends on someone noticing | X01 flags identity mismatches when the document is newer than the coding |
| Audit | Ad hoc | Quarterly, stratified sample, estimated error rate with CI |
| Learning | Fix one by one | Root-cause and recurrence analysis drive fixes at source |
| Visibility | None | Dashboard + Excel register with SLA and audit trail |

## RACI (proposed)

| Activity | Vessel Static team | Ship planning | Line / agent | IT / system owner | Intern (project) |
|---|---|---|---|---|---|
| Intake and coding | **R/A** | C | C (documents) | | R (under guidance) |
| Automated validation run | A | I | | C (access) | **R** (prototype) |
| Maker-checker sign-off | **R/A** | I | | | |
| Bay-plan reconciliation alerts | A | **R** (raise) | | C | R (prototype) |
| Static Audit | **A** | C | | | **R** |
| Findings rectification | **R/A** | C | C | | |
| Analytics and dashboard | A | I | | C | **R** |
| Rule catalogue maintenance | **A** | C | | | R (to handover) |
