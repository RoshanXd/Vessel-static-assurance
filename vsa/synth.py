"""Synthetic Vessel Static data with known (planted) defects.

No company data is used. The generator builds:

1. a *clean* fleet of container-ship profiles whose bay structure, principal
   dimensions and capacities are internally consistent,
2. a *reference* extract that represents what the vessel documentation says,
3. a *coded* copy (what is in the planning system) into which realistic defects
   are planted, with a ground-truth log of every defect.

The ground truth turns the rule engine into something we can measure:
recall (share of planted defects caught) and false positives (findings on clean data).

Defect types mirror failure modes seen in master-data work generally: keying
errors, unit/decimal slips, reflag/rename changes not propagated, structural
(bay/row/tier) coding errors, duplicates and records not re-verified.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .reference import (
    CONTAINER_WIDTH_M, MID_BY_FLAG, STANDARD_HEIGHT_M, imo_check_digit,
)
from .schema import BAY_COLUMNS, REFERENCE_COLUMNS, VESSEL_COLUMNS

AS_OF = dt.date(2026, 12, 1)

# Class templates: (weight in fleet, 40 ft bays, deck rows, hold rows, deck tiers, hold tiers, deck tier start)
CLASS_TEMPLATES = {
    "Feeder":      dict(w=0.35, n40=(8, 11),  rd=(9, 11),  rh=(7, 9),   td=(4, 5),  th=(5, 6),   deck_start=82,
                        dwt_per_teu=(13.0, 15.0), dwt_gt=(1.20, 1.40), draft_depth=(0.64, 0.72),
                        nt_gt=(0.45, 0.60), ends_m=(32, 45)),
    "Panamax":     dict(w=0.25, n40=(15, 17), rd=(13, 13), rh=(10, 11), td=(5, 6),  th=(7, 8),   deck_start=82,
                        dwt_per_teu=(12.0, 13.5), dwt_gt=(1.15, 1.35), draft_depth=(0.62, 0.70),
                        nt_gt=(0.45, 0.58), ends_m=(45, 65)),
    "Neo-Panamax": dict(w=0.25, n40=(19, 21), rd=(19, 20), rh=(16, 17), td=(8, 9),  th=(9, 10),  deck_start=82,
                        dwt_per_teu=(10.5, 12.0), dwt_gt=(1.00, 1.15), draft_depth=(0.52, 0.58),
                        nt_gt=(0.42, 0.52), ends_m=(55, 75)),
    "ULCV":        dict(w=0.15, n40=(23, 24), rd=(23, 24), rh=(20, 21), td=(9, 10), th=(10, 11), deck_start=80,
                        dwt_per_teu=(9.3, 10.3), dwt_gt=(0.97, 1.05), draft_depth=(0.48, 0.54),
                        nt_gt=(0.40, 0.48), ends_m=(65, 80)),
}

SOURCE_CHANNELS = {
    # channel: (share of fleet, defect propensity multiplier)
    "Line-provided structured template": (0.40, 0.6),
    "Scanned drawing / PDF": (0.35, 1.4),
    "Copied from sister vessel": (0.25, 1.6),
}

ADJ = ["Coral", "Silver", "Northern", "Eastern", "Golden", "Ocean", "Pacific", "Harbour", "Crimson", "Azure",
       "Emerald", "Steady", "Bright", "Morning", "Southern", "Atlas", "Swift", "Royal", "Island", "Polar"]
NOUN = ["Horizon", "Spirit", "Star", "Pioneer", "Voyager", "Trader", "Venture", "Wave", "Harmony", "Explorer",
        "Unity", "Meridian", "Progress", "Crest", "Bridge", "Promise", "Current", "Compass", "Courier", "Tide"]
OPERATORS = [f"Line {c}" for c in "ABCDEFGH"]


TRUTH_COLUMNS = ["vessel_id", "defect_type", "field", "detail", "expected_rules", "root_cause", "linked_id"]


@dataclass
class SynthResult:
    clean: pd.DataFrame
    clean_bays: pd.DataFrame
    vessels: pd.DataFrame       # coded (with defects)
    bays: pd.DataFrame          # coded bay structure (with defects)
    reference: pd.DataFrame     # documentation extract
    truth: pd.DataFrame         # ground truth of planted defects
    bayplan: pd.DataFrame | None = None  # occupied positions from recent arrival bay plans (BAPLIE-like)


# ---------------------------------------------------------------------------
# Identifiers
# ---------------------------------------------------------------------------

def _imo(rng, used: set[str]) -> str:
    while True:
        six = "9" + "".join(str(d) for d in rng.integers(0, 10, 5))
        imo = six + str(imo_check_digit(six))
        if imo not in used:
            used.add(imo)
            return imo


def _mmsi(rng, flag: str, used: set[str]) -> str:
    while True:
        mid = int(rng.choice(sorted(MID_BY_FLAG[flag])))
        mmsi = f"{mid}{int(rng.integers(0, 1_000_000)):06d}"
        if mmsi not in used:
            used.add(mmsi)
            return mmsi


def _call_sign(rng, used: set[str]) -> str:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    while True:
        cs = "".join(rng.choice(list(letters), 2)) + "".join(str(d) for d in rng.integers(0, 10, 3)) + rng.choice(list(letters))
        if cs not in used:
            used.add(cs)
            return cs


def _name(rng, used: set[str]) -> str:
    for _ in range(1000):
        n = f"{rng.choice(ADJ)} {rng.choice(NOUN)}".upper()
        if n not in used:
            used.add(n)
            return n
    n = f"{rng.choice(ADJ)} {rng.choice(NOUN)} {len(used)}".upper()
    used.add(n)
    return n


# ---------------------------------------------------------------------------
# Clean fleet
# ---------------------------------------------------------------------------

def _bays_for(rng, vid: str, t: dict) -> tuple[list[dict], dict]:
    n40 = int(rng.integers(t["n40"][0], t["n40"][1] + 1))
    rd = int(rng.integers(t["rd"][0], t["rd"][1] + 1))
    rh = int(rng.integers(t["rh"][0], min(t["rh"][1], rd) + 1))
    td = int(rng.integers(t["td"][0], t["td"][1] + 1))
    th = int(rng.integers(t["th"][0], t["th"][1] + 1))

    rows = []
    for i in range(n40):
        # Bow bays are narrower and shallower; the aftmost hold is slightly shallower.
        taper_r = 4 if i == 0 else 2 if i == 1 else 0
        d_rows = max(rd - taper_r, 2)
        h_rows = max(min(rh - taper_r - (2 if i == n40 - 1 else 0), d_rows), 2)
        d_tiers = max(td - (2 if i == 0 else 0), 1)
        h_tiers = max(th - (2 if i == 0 else 1 if i == n40 - 1 else 0), 1)
        for bay in (4 * i + 1, 4 * i + 3):
            rows.append(dict(vessel_id=vid, bay=bay, section="H", rows=h_rows, tiers=h_tiers,
                             row_00=bool(h_rows % 2), tier_start=2 + 2 * (th - h_tiers), reefer_slots=0))
            rows.append(dict(vessel_id=vid, bay=bay, section="D", rows=d_rows, tiers=d_tiers,
                             row_00=bool(d_rows % 2), tier_start=t["deck_start"], reefer_slots=0))
    return rows, dict(n40=n40, rd=rd, rh=rh, td=td, th=th)


def _allocate_reefers(rng, bay_rows: list[dict], teu: int) -> int:
    target = min(int(teu * rng.uniform(0.05, 0.12)), int(rng.integers(1_800, 2_300)))
    remaining = target
    # Reefer stacks sit aft on deck first, then aft holds.
    for section in ("D", "H"):
        for r in sorted((b for b in bay_rows if b["section"] == section), key=lambda b: -b["bay"]):
            if remaining <= 0:
                break
            take = min(r["rows"] * r["tiers"] // 2, remaining)
            r["reefer_slots"] = take
            remaining -= take
    return target - remaining


def generate_clean(n: int = 160, seed: int = 7, as_of: dt.date = AS_OF) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    classes = list(CLASS_TEMPLATES)
    weights = np.array([CLASS_TEMPLATES[c]["w"] for c in classes])
    flags = list(MID_BY_FLAG)
    channels = list(SOURCE_CHANNELS)
    ch_w = np.array([SOURCE_CHANNELS[c][0] for c in channels])
    used_imo, used_mmsi, used_cs, used_name = set(), set(), set(), set()

    vessels, bays = [], []
    for k in range(1, n + 1):
        vid = f"VS-{k:04d}"
        cls = str(rng.choice(classes, p=weights / weights.sum()))
        t = CLASS_TEMPLATES[cls]
        bay_rows, g = _bays_for(rng, vid, t)
        teu = int(sum(b["rows"] * b["tiers"] for b in bay_rows))
        reefers = _allocate_reefers(rng, bay_rows, teu)
        bays.extend(bay_rows)

        # Cargo length plus bow, stern, accommodation and engine room (class-specific).
        loa = round(g["n40"] * 13.2 + rng.uniform(*t["ends_m"]), 2)
        beam = round(g["rd"] * CONTAINER_WIDTH_M + rng.uniform(0.4, 2.5), 2)
        if cls == "Panamax":
            beam = round(rng.uniform(32.20, 32.30), 2)
        depth = round(g["th"] * STANDARD_HEIGHT_M + rng.uniform(-2.5, 1.0), 2)
        # Ratios are class-specific: big ships carry less deadweight per TEU and draw less relative to depth.
        dwt = round(teu * rng.uniform(*t["dwt_per_teu"]), -1)
        gt = round(dwt / rng.uniform(*t["dwt_gt"]), 0)
        flag = str(rng.choice(flags))
        verified = as_of - dt.timedelta(days=int(rng.integers(20, 700)))
        coded = verified - dt.timedelta(days=int(rng.integers(0, 60)))
        d20 = round(rng.uniform(70, 100), 0)
        h20 = round(rng.uniform(150, 240), 0)

        vessels.append(dict(
            vessel_id=vid, imo_no=_imo(rng, used_imo), vessel_name=_name(rng, used_name),
            call_sign=_call_sign(rng, used_cs), mmsi=_mmsi(rng, flag, used_mmsi), flag=flag,
            operator=str(rng.choice(OPERATORS)), year_built=int(rng.integers(1998, 2026)),
            loa_m=loa, lbp_m=round(loa * rng.uniform(0.94, 0.97), 2), beam_m=beam, depth_m=depth,
            summer_draft_m=round(min(depth * rng.uniform(*t["draft_depth"]), 16.5), 2),
            dwt_t=dwt, gt=gt, nt=round(gt * rng.uniform(*t["nt_gt"]), 0),
            teu_capacity=teu, reefer_plugs=reefers,
            deck_rows_max=g["rd"], hold_rows_max=max(b["rows"] for b in bay_rows if b["section"] == "H"),
            deck_tiers_max=g["td"], hold_tiers_max=g["th"],
            deck_stack_wt20_t=d20, deck_stack_wt40_t=round(d20 * rng.uniform(1.15, 1.40), 0),
            hold_stack_wt20_t=h20, hold_stack_wt40_t=round(h20 * rng.uniform(1.10, 1.30), 0),
            hatch_cover_type=str(rng.choice(["Pontoon", "Pontoon", "Pontoon", "Folding", "Hatchless"])),
            source_channel=str(rng.choice(channels, p=ch_w / ch_w.sum())),
            last_coded_date=coded, last_verified_date=verified,
        ))
    return pd.DataFrame(vessels, columns=VESSEL_COLUMNS), pd.DataFrame(bays, columns=BAY_COLUMNS)


def reference_from(clean: pd.DataFrame, rng) -> pd.DataFrame:
    ref = clean.copy()
    ref["doc_type"] = rng.choice(["Ship's particulars + bay plan", "Class register extract", "Line vessel profile"], len(ref))
    ref["doc_date"] = [d + dt.timedelta(days=int(rng.integers(0, 10))) for d in ref["last_coded_date"]]
    return ref[REFERENCE_COLUMNS].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Defect injection
# ---------------------------------------------------------------------------

# defect_type: (relative frequency, rules expected to catch it, suggested root cause)
DEFECTS = {
    "missing_mandatory":     (1.2, ["C01"], "Missing source information"),
    "imo_transposition":     (0.8, ["V01", "X00"], "Keying / transcription error"),
    "reflag_partial":        (0.6, ["K01", "X01"], "Change not propagated (reflag/rename)"),
    "reflag_missed":         (0.6, ["X01"], "Change not propagated (reflag/rename)"),
    "rename_missed":         (0.8, ["X01"], "Change not propagated (reflag/rename)"),
    "decimal_shift":         (1.0, ["V04", "K03", "X01"], "Unit / decimal error"),
    "loa_lbp_swap":          (0.6, ["K02", "X01"], "Keying / transcription error"),
    "teu_mismatch":          (0.9, ["K07", "X01"], "Keying / transcription error"),
    "reefer_mismatch":       (0.8, ["K08", "X01"], "Copied / outdated source"),
    "stack_weight_swap":     (0.7, ["K09"], "Keying / transcription error"),
    "beam_keying":           (0.7, ["X01"], "Keying / transcription error"),
    "bay_even_number":       (0.6, ["S01"], "Structural coding error"),
    "row_parity":            (0.8, ["S03"], "Structural coding error"),
    "hold_rows_exceed":      (0.6, ["K05"], "Structural coding error"),
    "deck_tier_start":       (0.6, ["S02"], "Structural coding error"),
    "tier_count_short":      (0.7, ["K07", "B01"], "Structural coding error"),
    # Control gap by design: stack weights are not in the documentation extract and a small
    # keying error stays plausible, so no rule is expected to catch it (drives a recommendation).
    "stack_weight_keying":   (0.5, ["NONE"], "Keying / transcription error"),
    "stale_verification":    (1.0, ["T01"], "Overdue re-verification"),
    "duplicate_record":      (0.4, ["U01", "U02", "U03"], "Duplicate record"),
}


def inject_defects(clean: pd.DataFrame, bays: pd.DataFrame, reference: pd.DataFrame, rng,
                   rate: float = 0.38, as_of: dt.date = AS_OF, id_offset: int = 0
                   ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[dict]]:
    """Return (coded vessels, coded bays, reference, truth rows). Inputs are not modified."""
    v = clean.copy()
    b = bays.copy()
    ref = reference.copy()
    v = v.astype({"vessel_name": object, "flag": object, "mmsi": object, "imo_no": object})
    truth: list[dict] = []
    names = list(DEFECTS)
    freq = np.array([DEFECTS[d][0] for d in names])
    mandatory_pool = ["call_sign", "mmsi", "summer_draft_m", "gt", "nt", "reefer_plugs",
                      "deck_stack_wt20_t", "hold_stack_wt40_t", "hatch_cover_type", "year_built"]
    dup_records = []

    for idx in v.index:
        vid = v.at[idx, "vessel_id"]
        propensity = SOURCE_CHANNELS[v.at[idx, "source_channel"]][1]
        if rng.random() > rate * propensity:
            continue
        n_def = int(rng.choice([1, 1, 1, 2, 2, 3]))
        chosen = list(rng.choice(names, size=n_def, replace=False, p=freq / freq.sum()))
        # Blanking a field is applied last and never to a field another defect touched, so defects
        # do not mask each other (which would understate recall).
        chosen.sort(key=lambda d: d == "missing_mandatory")
        touched: set[str] = set()
        for d in chosen:
            field, detail, linked = "", "", ""
            # Locate the document by the vessel's TRUE IMO: an IMO typo planted earlier must not
            # stop a reflag/rename from reaching the documentation.
            ref_idx = ref.index[ref["imo_no"] == clean.at[idx, "imo_no"]]
            if d == "missing_mandatory":
                field = str(rng.choice([f for f in mandatory_pool if f not in touched]))
                v.at[idx, field] = None
            elif d == "imo_transposition":
                s = v.at[idx, "imo_no"]
                for _ in range(10):
                    i = int(rng.integers(1, 6))
                    t = s[:i] + s[i + 1] + s[i] + s[i + 2:]
                    if t != s and imo_check_digit(t[:6]) != int(t[6]):
                        break
                else:
                    t = s[:6] + str((int(s[6]) + 1) % 10)
                v.at[idx, "imo_no"], field, detail = t, "imo_no", f"{s} → {t}"
            elif d in ("reflag_partial", "reflag_missed"):
                old_flag = v.at[idx, "flag"]
                new_flag = str(rng.choice([f for f in MID_BY_FLAG if f != old_flag]))
                new_mmsi = f"{min(MID_BY_FLAG[new_flag])}{int(rng.integers(0, 1_000_000)):06d}"
                ref.loc[ref_idx, "flag"] = new_flag
                ref.loc[ref_idx, "mmsi"] = new_mmsi
                ref.loc[ref_idx, "doc_date"] = as_of - dt.timedelta(days=int(rng.integers(5, 60)))
                if d == "reflag_partial":       # flag updated, MMSI forgotten
                    v.at[idx, "flag"] = new_flag
                field, detail = "flag/mmsi", f"{old_flag} → {new_flag}"
            elif d == "rename_missed":
                new_name = f"{rng.choice(ADJ)} {rng.choice(NOUN)} II".upper()
                ref.loc[ref_idx, "vessel_name"] = new_name
                ref.loc[ref_idx, "doc_date"] = as_of - dt.timedelta(days=int(rng.integers(5, 60)))
                field, detail = "vessel_name", f"{v.at[idx, 'vessel_name']} → {new_name}"
            elif d == "decimal_shift":
                field = str(rng.choice(["loa_m", "beam_m", "summer_draft_m"]))
                factor = 10 if rng.random() < 0.5 else 0.1
                v.at[idx, field] = round(v.at[idx, field] * factor, 2)
                detail = f"×{factor:g}"
            elif d == "loa_lbp_swap":
                v.at[idx, "loa_m"], v.at[idx, "lbp_m"] = v.at[idx, "lbp_m"], v.at[idx, "loa_m"]
                field = "loa_m/lbp_m"
            elif d == "teu_mismatch":
                old = int(v.at[idx, "teu_capacity"])
                v.at[idx, "teu_capacity"] = int(round(old * rng.choice([0.88, 0.92, 1.06, 1.12])))
                field, detail = "teu_capacity", f"{old} → {v.at[idx, 'teu_capacity']}"
            elif d == "reefer_mismatch":
                old = int(v.at[idx, "reefer_plugs"])
                v.at[idx, "reefer_plugs"] = int(old + rng.choice([-1, 1]) * max(20, int(old * 0.25)))
                field, detail = "reefer_plugs", f"{old} → {v.at[idx, 'reefer_plugs']}"
            elif d == "stack_weight_swap":
                v.at[idx, "deck_stack_wt20_t"], v.at[idx, "deck_stack_wt40_t"] = (
                    v.at[idx, "deck_stack_wt40_t"], v.at[idx, "deck_stack_wt20_t"])
                field = "deck_stack_wt20_t/40_t"
            elif d == "beam_keying":
                v.at[idx, "beam_m"] = round(v.at[idx, "beam_m"] + rng.uniform(0.6, 1.5), 2)
                field = "beam_m"
            elif d == "stack_weight_keying":
                field = str(rng.choice(["deck_stack_wt20_t", "hold_stack_wt20_t"]))
                old = v.at[idx, field]
                v.at[idx, field] = old + float(rng.choice([-1, 1]) * rng.integers(4, 9))
                detail = f"{old:g} → {v.at[idx, field]:g} t"
            elif d in ("bay_even_number", "row_parity", "hold_rows_exceed", "deck_tier_start", "tier_count_short"):
                vb = b.index[b["vessel_id"] == vid]
                if d == "bay_even_number":
                    j = int(rng.choice(vb))
                    old = int(b.at[j, "bay"])
                    b.at[j, "bay"] = old + 1
                    field, detail = "bay", f"bay {old:02d} coded as {old + 1:02d}"
                elif d == "row_parity":
                    j = int(rng.choice(vb))
                    b.at[j, "row_00"] = not bool(b.at[j, "row_00"])
                    field, detail = "row_00", f"bay {int(b.at[j, 'bay']):02d}{b.at[j, 'section']}"
                elif d == "hold_rows_exceed":
                    holds = [j for j in vb if b.at[j, "section"] == "H"]
                    j = int(rng.choice(holds))
                    deck_j = b.index[(b["vessel_id"] == vid) & (b["bay"] == b.at[j, "bay"]) & (b["section"] == "D")]
                    wider = int(b.loc[deck_j, "rows"].max()) + 2
                    b.at[j, "rows"] = wider
                    b.at[j, "row_00"] = bool(wider % 2)
                    field, detail = "rows", f"bay {int(b.at[j, 'bay']):02d}H"
                elif d == "deck_tier_start":
                    decks = [j for j in vb if b.at[j, "section"] == "D"]
                    j = int(rng.choice(decks))
                    b.at[j, "tier_start"] = 2
                    field, detail = "tier_start", f"bay {int(b.at[j, 'bay']):02d}D"
                else:  # tier_count_short: top tier of one section missing
                    j = int(rng.choice([j for j in vb if b.at[j, "tiers"] > 2]))
                    b.at[j, "tiers"] = int(b.at[j, "tiers"]) - 1
                    if b.at[j, "section"] == "H":   # hold tiers are numbered bottom-up from a raised start
                        b.at[j, "tier_start"] = int(b.at[j, "tier_start"]) + 2
                    b.at[j, "reefer_slots"] = min(int(b.at[j, "reefer_slots"]), int(b.at[j, "rows"]) * int(b.at[j, "tiers"]))
                    field, detail = "tiers", f"bay {int(b.at[j, 'bay']):02d}{b.at[j, 'section']}"
            elif d == "stale_verification":
                v.at[idx, "last_verified_date"] = as_of - dt.timedelta(days=int(rng.integers(760, 1400)))
                field = "last_verified_date"
            elif d == "duplicate_record":
                dup = v.loc[idx].copy()
                id_offset += 1
                dup["vessel_id"] = f"VS-{9000 + id_offset:04d}"
                dup_records.append(dup)
                dup_bays = b[b["vessel_id"] == vid].copy()
                dup_bays["vessel_id"] = dup["vessel_id"]
                b = pd.concat([b, dup_bays], ignore_index=True)
                field, detail, linked = "imo_no", f"duplicate as {dup['vessel_id']}", dup["vessel_id"]
            touched.update(field.replace("_t/40_t", "_t").split("/"))
            touched.update({"deck_stack_wt20_t", "deck_stack_wt40_t"} if d == "stack_weight_swap" else set())
            touched.update({"flag", "mmsi"} if d.startswith("reflag") else set())
            truth.append(dict(vessel_id=vid, defect_type=d, field=field, detail=detail,
                              expected_rules=",".join(DEFECTS[d][1]), root_cause=DEFECTS[d][2],
                              linked_id=linked))

    if dup_records:
        v = pd.concat([v, pd.DataFrame(dup_records)], ignore_index=True)
    return v, b, ref, truth


def bayplan_from(clean: pd.DataFrame, clean_bays: pd.DataFrame, rng, share: float = 0.5,
                 occupancy: float = 0.45) -> pd.DataFrame:
    """Occupied positions (BBRRTT) from the latest arrival bay plan of a share of the fleet.

    Generated from the TRUE structure, as a real bay plan reflects the physical ship.
    40 ft containers are reported in the even bay between two 20 ft bays.
    """
    from .positions import section_positions
    called = clean.sample(frac=share, random_state=int(rng.integers(0, 2**31)))
    out = []
    by_vessel = {vid: g for vid, g in clean_bays.groupby("vessel_id")}
    for vid, imo in zip(called["vessel_id"], called["imo_no"]):
        for x in by_vessel[vid].to_dict("records"):
            for row, tier in section_positions(x):
                if rng.random() < occupancy:
                    is40 = x["bay"] % 4 == 1 and rng.random() < 0.6
                    bay = x["bay"] + 1 if is40 else x["bay"]
                    out.append((imo, f"{bay:02d}{row:02d}{tier:02d}"))
    bp = pd.DataFrame(out, columns=["imo_no", "position"]).drop_duplicates()
    return bp.reset_index(drop=True)


def generate(n: int = 160, seed: int = 7, rate: float = 0.38, as_of: dt.date = AS_OF) -> SynthResult:
    clean, clean_bays = generate_clean(n, seed, as_of)
    rng = np.random.default_rng(seed + 1)
    reference = reference_from(clean, rng)
    vessels, bays, reference, truth = inject_defects(clean, clean_bays, reference, rng, rate, as_of)
    bayplan = bayplan_from(clean, clean_bays, np.random.default_rng(seed + 2))
    return SynthResult(clean, clean_bays, vessels, bays, reference,
                       pd.DataFrame(truth, columns=TRUTH_COLUMNS), bayplan)


def simulate_next_cycle(res: SynthResult, cycle1_vessels_with_findings: set[str], seed: int = 11,
                        rectify_rate: float = 0.75, rate: float = 0.20,
                        as_of: dt.date = dt.date(2027, 3, 1)) -> SynthResult:
    """Simulate a later audit cycle.

    * A share of the vessels with cycle-1 findings are rectified (restored to the clean truth).
    * A new batch of updates arrives (re-coding, reflags, renames) and introduces new defects,
      using the same propensities, so some issues recur on the same vessel and rule.
    """
    rng = np.random.default_rng(seed)
    v, b = res.vessels.copy(), res.bays.copy()
    ref = res.reference.copy()

    real_ids = set(res.clean["vessel_id"])  # duplicates (VS-9xxx) are rectified by deletion below
    rectified = {vid for vid in sorted(cycle1_vessels_with_findings & real_ids) if rng.random() < rectify_rate}
    # Rectification: restore record from truth, drop duplicate records, refresh verification date.
    v = v[~v["vessel_id"].str.startswith("VS-9")]
    b = b[~b["vessel_id"].str.startswith("VS-9")]
    fixed = res.clean.set_index("vessel_id").loc[sorted(rectified)].reset_index()
    # Changes in the documentation (reflag/rename) become the new truth for rectified vessels.
    ref_by_imo = ref.set_index("imo_no")
    for i, row in fixed.iterrows():
        if row["imo_no"] in ref_by_imo.index:
            r = ref_by_imo.loc[row["imo_no"]]
            for c in ("vessel_name", "flag", "mmsi"):
                fixed.at[i, c] = r[c]
        fixed.at[i, "last_verified_date"] = as_of - dt.timedelta(days=int(rng.integers(1, 60)))
    v = pd.concat([v[~v["vessel_id"].isin(rectified)], fixed], ignore_index=True)
    b = pd.concat([b[~b["vessel_id"].isin(rectified)],
                   res.clean_bays[res.clean_bays["vessel_id"].isin(rectified)]], ignore_index=True)
    v = v.sort_values("vessel_id").reset_index(drop=True)
    b = b.sort_values(["vessel_id", "bay", "section"]).reset_index(drop=True)

    # New truth = currently coded state of clean vessels, used as the base for new defects.
    clean_now = v.copy()
    v2, b2, ref2, truth = inject_defects(clean_now, b, ref, rng, rate, as_of, id_offset=50)
    return SynthResult(res.clean, res.clean_bays, v2, b2, ref2,
                       pd.DataFrame(truth, columns=res.truth.columns), res.bayplan)
