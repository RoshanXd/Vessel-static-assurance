# 02 · Vessel Static primer and data model

## What a Vessel Static profile is

A vessel profile in the planning system describes the ship as a container carrier. It has two layers:

1. **Particulars (header):** identity (IMO, name, call sign, MMSI, flag), principal dimensions (LOA, LBP, beam,
   depth, draft), tonnages (DWT, GT, NT), capacity (TEU, reefer plugs), summary structure (max rows and tiers on
   deck and in the hold), stack-weight limits and hatch-cover type.
2. **Structure (detail):** per bay and section (deck / hold): rows, tiers, centreline row, tier numbering, reefer
   slots. This is what a stowage plan is drawn on.

Ship planning trusts both layers. An error in the header misleads berth and crane planning. An error in the
structure misleads the plan itself.

## Data model used in this kit

```mermaid
erDiagram
    VESSEL_PROFILE ||--o{ BAY_SECTION : "has"
    VESSEL_PROFILE ||--o| DOCUMENTATION_EXTRACT : "verified against (IMO)"
    VESSEL_PROFILE ||--o{ BAYPLAN_POSITION : "used in latest arrival (IMO)"
    VESSEL_PROFILE ||--o{ FINDING : "has"
    FINDING ||--o{ AUDIT_EVENT : "history"
    VESSEL_PROFILE {
        string vessel_id PK
        string imo_no
        string vessel_name
        string call_sign
        string mmsi
        string flag
        float loa_m
        float beam_m
        int teu_capacity
        int reefer_plugs
        float deck_stack_wt20_t
        date last_verified_date
    }
    BAY_SECTION {
        string vessel_id FK
        int bay "odd = 20 ft"
        string section "D or H"
        int rows
        int tiers
        bool row_00
        int tier_start
        int reefer_slots
    }
    DOCUMENTATION_EXTRACT {
        string imo_no
        string doc_type
        date doc_date
    }
    BAYPLAN_POSITION {
        string imo_no
        string position "BBRRTT"
    }
    FINDING {
        string finding_id PK
        string rule_id
        string severity
        string status
    }
```

The full field list, with type, unit, mandatory flag, plausible range, **authoritative source document** and
**planning use**, is generated from the code: [generated/data_dictionary.md](generated/data_dictionary.md).
That table is the *source-of-truth matrix*: for any field, it says which document wins in a dispute.

## How particulars translate into planning requirements (worked examples)

| Static fact | Planning requirement it creates |
|---|---|
| Bay 05, hold, 9 rows (odd) → row 00 exists | Slots 05 00 TT exist; a profile without row 00 shifts every row by one, so port/starboard positions no longer match the ship |
| Deck tier start 82, 5 tiers | Deck tiers 82–90; a profile with tier start 02 makes deck stacks look like hold stacks |
| Deck 20 ft stack limit 90 t, 40 ft 120 t | Planner cannot exceed 90 t on a 20 ft deck stack; swapped limits silently allow 120 t |
| 13 rows across a 32.2 m beam | Crane outreach must cover 13 rows; rows × 2.438 m must fit within the beam |
| 400 reefer plugs | At most 400 powered reefers, at the specific positions coded |
| Summer draft 13.5 m | Berth/channel depth and under-keel clearance checks |
| Reflag Liberia → Malta | Flag, MMSI (country code changes), often call sign: all must change together |

## Typical failure modes (what the rules look for)

| Failure mode | Example | Caught by |
|---|---|---|
| Keying / transcription | IMO digits transposed; beam 32.2 keyed as 33.0 | V01, X00, X01 |
| Unit / decimal | LOA 2,950 instead of 295.0 | V04, K03 |
| Change not propagated | Vessel renamed or reflagged; profile still has old identifiers | X01 (doc newer than coding), K01 |
| Structural coding | Even bay number for a 20 ft bay; row 00 flag wrong; deck tier numbered as hold | S01, S02, S03, B01 |
| Copied from sister vessel | Reefer count or hatch layout of the sister ship left unchanged | K08, X01 |
| Swapped values | LOA ↔ LBP; 20 ft ↔ 40 ft stack limits | K02, K09 |
| Duplicates | Same hull on two profiles | U01–U03 |
| Not re-verified | Profile older than 24 months | T01 |

## Candidate extensions (confirm relevance in Phase 1)

45 ft capability per bay; lashing-bridge heights; visibility-line limits per bay; IMDG restricted zones; hatch-cover
dimensions and weights; air draft; cell-guide (no-lashing) holds; per-bay stack weights instead of vessel-level limits.
Each would add fields to `vsa/schema.py` and, where possible, a rule.
