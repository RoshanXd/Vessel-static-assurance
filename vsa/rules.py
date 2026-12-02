"""Vessel Static validation rule engine.

Every rule has an ID, a data-quality dimension, a severity, a plain-language
description of its logic, the planning impact if it is wrong, and a suggested
root-cause category. Rules are pure functions of
(vessels, bays, reference, as_of) and return findings, so they can run:

* at coding time (preventive control: fix before release to planning),
* on a schedule across the whole population (detective control: audit),
* on an uploaded file in the dashboard (self-service check).

Severity drives a planning-readiness RAG status:
  Critical -> Red    (could produce an unsafe or unworkable stowage plan)
  Major    -> Amber  (wrong planning or identification information)
  Minor    -> Green with notes (housekeeping)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from dataclasses import dataclass
from typing import Callable

import pandas as pd

from .reference import (
    CONTAINER_WIDTH_M, FLAG_BY_MID, FORTY_FT_LENGTH_M, HATCH_COVER_TYPES, MID_BY_FLAG, STANDARD_HEIGHT_M,
    is_valid_imo, mmsi_mid,
)
from .schema import FIELD_BY_NAME, MANDATORY, RANGED, XREF_FIELDS

SEVERITY_ORDER = {"Critical": 0, "Major": 1, "Minor": 2}

FINDING_COLUMNS = [
    "finding_id", "vessel_id", "imo_no", "vessel_name", "rule_id", "rule_name", "dimension", "severity",
    "field", "location", "coded_value", "expected_value", "message", "suggested_root_cause",
]


@dataclass(frozen=True)
class Rule:
    rule_id: str
    name: str
    dimension: str
    severity: str
    root_cause: str
    logic: str
    impact: str
    fn: Callable


RULES: dict[str, Rule] = {}


def rule(rule_id, name, dimension, severity, root_cause, logic, impact):
    def deco(fn):
        RULES[rule_id] = Rule(rule_id, name, dimension, severity, root_cause, logic, impact, fn)
        return fn
    return deco


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _blank(x) -> bool:
    if x is None:
        return True
    if isinstance(x, float) and x != x:
        return True
    try:
        if pd.isna(x):
            return True
    except (TypeError, ValueError):
        pass
    return isinstance(x, str) and not x.strip()


def _num(x):
    if _blank(x):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _date(x):
    if _blank(x):
        return None
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    try:
        return pd.to_datetime(x).date()
    except (TypeError, ValueError):
        return None


def _f(row, field="", location="", coded="", expected="", message=""):
    return dict(vessel_id=row["vessel_id"], imo_no=row.get("imo_no"), vessel_name=row.get("vessel_name"),
                field=field, location=location, coded_value=coded, expected_value=expected, message=message)


def _fmt(x):
    if _blank(x):
        return ""
    if isinstance(x, float):
        return f"{x:g}"
    return str(x)


# ---------------------------------------------------------------------------
# Completeness
# ---------------------------------------------------------------------------

@rule("C01", "Mandatory field populated", "Completeness", "Major", "Missing source information",
      "Every mandatory field in the data dictionary must be populated before release to planning.",
      "Planners fall back on assumptions or manual look-ups; blocks automated checks downstream.")
def c01(v, b, ref, as_of, bp=None):
    out = []
    for _, r in v.iterrows():
        for f in MANDATORY:
            if f in r.index and _blank(r[f]):
                out.append(_f(r, f, "", "", "value required", f"{FIELD_BY_NAME[f].label} is missing."))
            elif f not in r.index:
                out.append(_f(r, f, "", "", "column required", f"Column '{f}' is absent from the record set."))
    return out


# ---------------------------------------------------------------------------
# Validity
# ---------------------------------------------------------------------------

@rule("V01", "IMO number check digit", "Validity", "Critical", "Keying / transcription error",
      "IMO number must be 7 digits and the 7th must equal sum(d1..d6 × 7..2) mod 10.",
      "The vessel cannot be reliably matched to schedules, BAPLIE messages or documents.")
def v01(v, b, ref, as_of, bp=None):
    return [_f(r, "imo_no", "", _fmt(r["imo_no"]), "valid 7-digit IMO with check digit",
               "IMO number fails the check-digit test.")
            for _, r in v.iterrows() if not _blank(r["imo_no"]) and not is_valid_imo(r["imo_no"])]


@rule("V02", "MMSI format", "Validity", "Major", "Keying / transcription error",
      "MMSI must be exactly 9 digits.",
      "AIS-based arrival tracking cannot link to the vessel profile.")
def v02(v, b, ref, as_of, bp=None):
    return [_f(r, "mmsi", "", _fmt(r["mmsi"]), "9 digits", "MMSI is not 9 digits.")
            for _, r in v.iterrows() if not _blank(r["mmsi"]) and mmsi_mid(r["mmsi"]) is None]


@rule("V03", "Call sign format", "Validity", "Minor", "Keying / transcription error",
      "Call sign must be 4–7 upper-case letters or digits.",
      "EDI messages keyed on call sign may not match.")
def v03(v, b, ref, as_of, bp=None):
    pat = re.compile(r"^[A-Z0-9]{4,7}$")
    return [_f(r, "call_sign", "", _fmt(r["call_sign"]), "4–7 alphanumerics", "Call sign format is invalid.")
            for _, r in v.iterrows() if not _blank(r["call_sign"]) and not pat.match(str(r["call_sign"]).strip())]


@rule("V04", "Value within plausible range", "Validity", "Major", "Unit / decimal error",
      "Numeric fields must be numbers inside the plausibility range in the data dictionary "
      "(catches ×10 / ÷10 slips and feet-vs-metre mix-ups).",
      "Wrong dimensions distort berth allocation, crane coverage and draft checks.")
def v04(v, b, ref, as_of, bp=None):
    out = []
    for _, r in v.iterrows():
        for f in RANGED:
            if f not in r.index or _blank(r[f]):
                continue
            x, fd = _num(r[f]), FIELD_BY_NAME[f]
            if x is None:
                out.append(_f(r, f, "", _fmt(r[f]), "numeric", f"{fd.label} is not a number."))
            elif not fd.lo <= x <= fd.hi:
                out.append(_f(r, f, "", _fmt(x), f"{fd.lo:g}–{fd.hi:g} {fd.unit}".strip(),
                              f"{fd.label} {x:g} {fd.unit} is outside the plausible range.".replace("  ", " ")))
    return out


@rule("V05", "Allowed value list", "Validity", "Minor", "Keying / transcription error",
      f"Hatch cover type must be one of: {', '.join(HATCH_COVER_TYPES)}.",
      "Lid handling sequence may be planned wrongly.")
def v05(v, b, ref, as_of, bp=None):
    return [_f(r, "hatch_cover_type", "", _fmt(r["hatch_cover_type"]), " / ".join(HATCH_COVER_TYPES),
               "Hatch cover type is not an allowed value.")
            for _, r in v.iterrows()
            if not _blank(r["hatch_cover_type"]) and r["hatch_cover_type"] not in HATCH_COVER_TYPES]


# ---------------------------------------------------------------------------
# Consistency (internal plausibility across fields)
# ---------------------------------------------------------------------------

@rule("K01", "MMSI country code matches flag", "Consistency", "Major", "Change not propagated (reflag/rename)",
      "The MMSI's first 3 digits (MID) must belong to the flag state. Skipped when the flag is not in the MID table.",
      "Typical symptom of a reflag where only some identifiers were updated.")
def k01(v, b, ref, as_of, bp=None):
    out = []
    for _, r in v.iterrows():
        mid = mmsi_mid(r["mmsi"]) if not _blank(r["mmsi"]) else None
        if mid is None or _blank(r["flag"]) or r["flag"] not in MID_BY_FLAG:
            continue
        if mid not in MID_BY_FLAG[r["flag"]]:
            out.append(_f(r, "mmsi", "", f"{r['mmsi']} (MID {mid} = {FLAG_BY_MID.get(mid, 'unknown')})",
                          f"MID of {r['flag']}", "MMSI country code does not match the flag."))
    return out


def _pair_rule(v, test, field, expected, message):
    out = []
    for _, r in v.iterrows():
        res = test(r)
        if res is not None:
            out.append(_f(r, field, "", res, expected, message))
    return out


@rule("K02", "LBP shorter than LOA", "Consistency", "Major", "Keying / transcription error",
      "Length between perpendiculars must be less than length overall.",
      "Swapped lengths distort berth allocation and stability references.")
def k02(v, b, ref, as_of, bp=None):
    def t(r):
        loa, lbp = _num(r["loa_m"]), _num(r["lbp_m"])
        return f"LOA {loa:g} / LBP {lbp:g}" if loa and lbp and lbp >= loa else None
    return _pair_rule(v, t, "loa_m/lbp_m", "LBP < LOA", "LBP is not shorter than LOA (possible swap).")


@rule("K03", "Length-to-beam ratio", "Consistency", "Major", "Unit / decimal error",
      "LOA / beam must be between 4.5 and 9.5 for container ships.",
      "A ratio outside this band almost always means a unit or decimal slip in LOA or beam.")
def k03(v, b, ref, as_of, bp=None):
    def t(r):
        loa, beam = _num(r["loa_m"]), _num(r["beam_m"])
        if loa and beam and not 4.5 <= loa / beam <= 9.5:
            return f"{loa / beam:.2f}"
        return None
    return _pair_rule(v, t, "loa_m/beam_m", "4.5–9.5", "Length-to-beam ratio is implausible.")


@rule("K04", "Rows fit within beam", "Consistency", "Major", "Structural coding error",
      f"Max deck rows × {CONTAINER_WIDTH_M} m (container width) must not exceed the beam.",
      "Rows the hull cannot carry would be offered to planners, or beam is wrong.")
def k04(v, b, ref, as_of, bp=None):
    def t(r):
        rows, beam = _num(r["deck_rows_max"]), _num(r["beam_m"])
        if rows and beam and rows * CONTAINER_WIDTH_M > beam:
            return f"{rows:g} rows = {rows * CONTAINER_WIDTH_M:.1f} m vs beam {beam:g} m"
        return None
    return _pair_rule(v, t, "deck_rows_max", "rows × 2.438 ≤ beam", "Deck rows do not fit within the beam.")


@rule("K05", "Hold rows not wider than deck rows", "Consistency", "Critical", "Structural coding error",
      "In every bay, hold rows must not exceed deck rows (the hull narrows below deck); "
      "header max hold rows must not exceed header max deck rows.",
      "Non-existent hold cells could be planned, causing re-stows at the quay.")
def k05(v, b, ref, as_of, bp=None):
    out = []
    if not b.empty:
        piv = b.pivot_table(index=["vessel_id", "bay"], columns="section", values="rows", aggfunc="max")
        if {"D", "H"} <= set(piv.columns):
            bad = piv[piv["H"] > piv["D"]].reset_index().assign(section="H")
            out += _bay_findings(v, bad, "rows", lambda x: f"{int(x['H'])}", lambda x: f"≤ {int(x['D'])} (deck rows)",
                                 "Hold rows exceed deck rows in this bay.")
    for _, r in v.iterrows():
        h, d = _num(r["hold_rows_max"]), _num(r["deck_rows_max"])
        if h and d and h > d:
            out.append(_f(r, "hold_rows_max", "", f"{h:g}", f"≤ {d:g}", "Max hold rows exceed max deck rows."))
    return out


@rule("K06", "Hold tiers fit within depth", "Consistency", "Major", "Structural coding error",
      f"Max hold tiers × {STANDARD_HEIGHT_M} m must not exceed moulded depth + 4.0 m (hatch coaming allowance).",
      "Hold stack heights the hull cannot carry, or a wrong depth.")
def k06(v, b, ref, as_of, bp=None):
    def t(r):
        tiers, depth = _num(r["hold_tiers_max"]), _num(r["depth_m"])
        if tiers and depth and tiers * STANDARD_HEIGHT_M > depth + 4.0:
            return f"{tiers:g} tiers = {tiers * STANDARD_HEIGHT_M:.1f} m vs depth {depth:g} m"
        return None
    return _pair_rule(v, t, "hold_tiers_max", "tiers × 2.591 ≤ depth + 4", "Hold tiers do not fit within the depth.")


def _structure_totals(b: pd.DataFrame) -> pd.DataFrame:
    if b.empty:
        return pd.DataFrame(columns=["slots", "reefers"])
    g = b.assign(slots=b["rows"] * b["tiers"]).groupby("vessel_id")
    return pd.DataFrame({"slots": g["slots"].sum(), "reefers": g["reefer_slots"].sum()})


@rule("K07", "TEU capacity matches bay structure", "Consistency", "Major", "Keying / transcription error",
      "Nominal TEU capacity must be within ±1% of the sum of rows × tiers over all bay sections.",
      "Capacity used for booking and planning limits disagrees with the slot structure.")
def k07(v, b, ref, as_of, bp=None):
    tot = _structure_totals(b)
    out = []
    for _, r in v.iterrows():
        teu = _num(r["teu_capacity"])
        if teu is None or r["vessel_id"] not in tot.index:
            continue
        s = int(tot.at[r["vessel_id"], "slots"])
        if s and abs(teu - s) / s > 0.01:
            out.append(_f(r, "teu_capacity", "", f"{teu:g}", f"{s} (from bay structure)",
                          f"TEU capacity differs from bay structure by {(teu - s) / s:+.1%}."))
    return out


@rule("K08", "Reefer plugs match reefer slots", "Consistency", "Major", "Copied / outdated source",
      "Reefer plug count must equal the number of reefer-capable slots in the bay structure.",
      "Reefers could be planned to positions without power, or capacity is under-used.")
def k08(v, b, ref, as_of, bp=None):
    tot = _structure_totals(b)
    out = []
    for _, r in v.iterrows():
        rp = _num(r["reefer_plugs"])
        if rp is None or r["vessel_id"] not in tot.index:
            continue
        s = int(tot.at[r["vessel_id"], "reefers"])
        if int(rp) != s:
            out.append(_f(r, "reefer_plugs", "", f"{rp:g}", f"{s} (reefer slots)", "Reefer plug count does not match reefer slots."))
    return out


@rule("K09", "Stack weight limits ordered", "Consistency", "Critical", "Keying / transcription error",
      "40 ft stack limit ≥ 20 ft stack limit (deck and hold), and hold 20 ft limit ≥ deck 20 ft limit.",
      "Swapped limits let planners overload 20 ft stacks: a lashing and structural safety risk.")
def k10(v, b, ref, as_of, bp=None):
    out = []
    checks = [("deck_stack_wt40_t", "deck_stack_wt20_t", "Deck 40 ft limit is below the 20 ft limit (possible swap)."),
              ("hold_stack_wt40_t", "hold_stack_wt20_t", "Hold 40 ft limit is below the 20 ft limit (possible swap)."),
              ("hold_stack_wt20_t", "deck_stack_wt20_t", "Hold 20 ft limit is below the deck 20 ft limit.")]
    for _, r in v.iterrows():
        for hi, lo, msg in checks:
            a, c = _num(r[hi]), _num(r[lo])
            if a is not None and c is not None and a < c:
                out.append(_f(r, hi, "", f"{a:g} t", f"≥ {c:g} t ({lo})", msg))
    return out


@rule("K10", "Deadweight-to-GT ratio", "Consistency", "Minor", "Unit / decimal error",
      "DWT / GT must be between 0.7 and 1.6 for container ships.",
      "Outliers usually mean a tonnage slip; affects dues and loadable-weight checks.")
def k11(v, b, ref, as_of, bp=None):
    def t(r):
        dwt, gt = _num(r["dwt_t"]), _num(r["gt"])
        return f"{dwt / gt:.2f}" if dwt and gt and not 0.7 <= dwt / gt <= 1.6 else None
    return _pair_rule(v, t, "dwt_t/gt", "0.7–1.6", "DWT-to-GT ratio is implausible.")


@rule("K11", "Net tonnage below gross tonnage", "Consistency", "Minor", "Keying / transcription error",
      "Net tonnage must be less than gross tonnage.",
      "Port-due calculations use a wrong basis.")
def k12(v, b, ref, as_of, bp=None):
    def t(r):
        nt, gt = _num(r["nt"]), _num(r["gt"])
        return f"NT {nt:g} / GT {gt:g}" if nt and gt and nt >= gt else None
    return _pair_rule(v, t, "nt", "NT < GT", "Net tonnage is not below gross tonnage.")


@rule("K12", "Draft below depth", "Consistency", "Major", "Unit / decimal error",
      "Summer draft must be less than moulded depth.",
      "Under-keel clearance checks would use an impossible draft.")
def k13(v, b, ref, as_of, bp=None):
    def t(r):
        dr, de = _num(r["summer_draft_m"]), _num(r["depth_m"])
        return f"draft {dr:g} / depth {de:g}" if dr and de and dr >= de else None
    return _pair_rule(v, t, "summer_draft_m", "draft < depth", "Summer draft is not below moulded depth.")


@rule("K13", "Bay count fits within LOA", "Consistency", "Major", "Structural coding error",
      f"Number of 40 ft bays × {FORTY_FT_LENGTH_M} m must not exceed 92% of LOA.",
      "Extra bays in the structure, or LOA is wrong.")
def k14(v, b, ref, as_of, bp=None):
    out = []
    if b.empty:
        return out
    n40 = b.groupby("vessel_id")["bay"].nunique() / 2
    for _, r in v.iterrows():
        loa = _num(r["loa_m"])
        if loa and r["vessel_id"] in n40.index and n40[r["vessel_id"]] * FORTY_FT_LENGTH_M > 0.92 * loa:
            out.append(_f(r, "loa_m", "", f"{n40[r['vessel_id']]:g} × 40 ft bays vs LOA {loa:g} m",
                          "bays × 12.19 ≤ 0.92 × LOA", "Bay count does not fit within the vessel length."))
    return out


# ---------------------------------------------------------------------------
# Structure (bay / row / tier coding)
# ---------------------------------------------------------------------------

def _bay_findings(v, bad: pd.DataFrame, field, coded, expected, message):
    """Turn flagged bay rows into findings. Only the flagged rows are iterated (fast on large structures)."""
    if bad.empty:
        return []
    ident = v.drop_duplicates("vessel_id").set_index("vessel_id")[["imo_no", "vessel_name"]]
    bad = bad[bad["vessel_id"].isin(ident.index)]
    out = []
    for x in bad.to_dict("records"):
        r = {"vessel_id": x["vessel_id"], **ident.loc[x["vessel_id"]].to_dict()}
        out.append(_f(r, field, f"{int(x['bay']):02d}{x['section']}", coded(x), expected(x), message))
    return out


@rule("S01", "Bay numbering valid", "Consistency", "Critical", "Structural coding error",
      "20 ft bays must carry odd numbers; each (bay, section) must be unique.",
      "Even numbers denote 40 ft positions; a mis-numbered bay shifts or duplicates slots in the plan.")
def s01(v, b, ref, as_of, bp=None):
    if b.empty:
        return []
    out = _bay_findings(v, b[b["bay"] % 2 == 0], "bay", lambda x: f"{int(x['bay']):02d}",
                        lambda x: "odd bay number", "20 ft bay coded with an even (40 ft) number.")
    out += _bay_findings(v, b[b.duplicated(["vessel_id", "bay", "section"], keep="first")], "bay",
                         lambda x: "duplicate", lambda x: "unique bay/section", "Bay section is coded more than once.")
    return out


@rule("S02", "Tier numbering valid", "Consistency", "Critical", "Structural coding error",
      "Hold tiers start at an even number below 80 and stay below 80; deck tiers start at an even number "
      "of 80 or more and the top tier must not exceed 98.",
      "Deck/hold confusion places containers in the wrong part of the ship.")
def s02(v, b, ref, as_of, bp=None):
    if b.empty:
        return []
    top = b["tier_start"] + 2 * (b["tiers"] - 1)
    odd = b["tier_start"] % 2 == 1
    hold_bad = (b["section"] == "H") & (odd | (b["tier_start"] < 2) | (top >= 80))
    deck_bad = (b["section"] == "D") & (odd | (b["tier_start"] < 80) | (top > 98))
    span = lambda x: f"{int(x['tier_start']):02d}–{int(x['tier_start'] + 2 * (x['tiers'] - 1)):02d}"
    return (_bay_findings(v, b[hold_bad], "tier_start", span, lambda x: "02…78", "Hold tier numbering is invalid.")
            + _bay_findings(v, b[deck_bad], "tier_start", span, lambda x: "80…98", "Deck tier numbering is invalid."))


@rule("S03", "Centreline row consistent with row count", "Consistency", "Critical", "Structural coding error",
      "A bay section with an odd number of rows has a centreline row 00; an even count has none.",
      "Every row in the section shifts by one position: port/starboard slots no longer match the ship.")
def s03(v, b, ref, as_of, bp=None):
    if b.empty:
        return []
    bad = b[b["row_00"].astype(bool) != (b["rows"] % 2 == 1)]
    return _bay_findings(
        v, bad, "row_00",
        lambda x: f"{int(x['rows'])} rows, row 00 {'present' if x['row_00'] else 'absent'}",
        lambda x: f"row 00 {'present' if int(x['rows']) % 2 else 'absent'}",
        "Centreline row flag is inconsistent with the row count.")


@rule("S04", "No gaps in bay sequence", "Consistency", "Minor", "Structural coding error",
      "Odd bay numbers in each section should run 01, 03, 05 … without gaps.",
      "A missing bay removes capacity from the plan (check it is not a genuine gap, e.g. accommodation).")
def s04(v, b, ref, as_of, bp=None):
    out = []
    vi = v.drop_duplicates("vessel_id").set_index("vessel_id")
    for (vid, sec), g in b.groupby(["vessel_id", "section"]):
        if vid not in vi.index:
            continue
        odd = sorted(int(x) for x in g["bay"] if int(x) % 2)
        if not odd:
            continue
        missing = sorted(set(range(1, odd[-1] + 1, 2)) - set(odd))
        if missing:
            r = vi.loc[vid].copy()
            r["vessel_id"] = vid
            out.append(_f(r, "bay", sec, ", ".join(f"{m:02d}" for m in missing), "continuous odd sequence",
                          "Bay sequence has gaps."))
    return out


@rule("S05", "Header maxima match bay structure", "Consistency", "Major", "Structural coding error",
      "Max deck/hold rows and tiers in the header must equal the maxima in the bay structure.",
      "Summary limits used by planners and the detailed structure disagree.")
def s05(v, b, ref, as_of, bp=None):
    out = []
    if b.empty:
        return out
    agg = b.groupby(["vessel_id", "section"]).agg(rows=("rows", "max"), tiers=("tiers", "max")).unstack()
    pairs = [("deck_rows_max", "rows", "D"), ("hold_rows_max", "rows", "H"),
             ("deck_tiers_max", "tiers", "D"), ("hold_tiers_max", "tiers", "H")]
    for _, r in v.iterrows():
        if r["vessel_id"] not in agg.index:
            continue
        for hf, col, sec in pairs:
            hv = _num(r[hf])
            sv = agg.loc[r["vessel_id"]].get((col, sec))
            if hv is not None and sv is not None and sv == sv and int(hv) != int(sv):
                out.append(_f(r, hf, sec, f"{hv:g}", f"{int(sv)} (bay structure)",
                              f"{FIELD_BY_NAME[hf].label} differs from the bay structure."))
    return out


# ---------------------------------------------------------------------------
# Uniqueness
# ---------------------------------------------------------------------------

def _dupes(v, field, msg):
    s = v[field].astype(str).str.strip()
    mask = (~v[field].map(_blank)) & s.duplicated(keep=False)
    return [_f(r, field, "", _fmt(r[field]), "unique", msg) for _, r in v[mask].iterrows()]


@rule("U01", "IMO number unique", "Uniqueness", "Critical", "Duplicate record",
      "Each IMO number may appear on one vessel profile only.",
      "Planners may pick the outdated profile of the same hull.")
def u01(v, b, ref, as_of, bp=None):
    return _dupes(v, "imo_no", "IMO number appears on more than one vessel record.")


@rule("U02", "MMSI unique", "Uniqueness", "Major", "Duplicate record",
      "Each MMSI may appear on one vessel profile only.", "AIS matching becomes ambiguous.")
def u02(v, b, ref, as_of, bp=None):
    return _dupes(v, "mmsi", "MMSI appears on more than one vessel record.")


@rule("U03", "Call sign unique", "Uniqueness", "Major", "Duplicate record",
      "Each call sign may appear on one vessel profile only.", "EDI matching becomes ambiguous.")
def u03(v, b, ref, as_of, bp=None):
    return _dupes(v, "call_sign", "Call sign appears on more than one vessel record.")


# ---------------------------------------------------------------------------
# Timeliness
# ---------------------------------------------------------------------------

@rule("T01", "Verified within 24 months", "Timeliness", "Minor", "Overdue re-verification",
      "Last verification date must be within 730 days of the audit date.",
      "Older profiles are more likely to miss modifications, reflags or renames.")
def t01(v, b, ref, as_of, bp=None):
    out = []
    for _, r in v.iterrows():
        d = _date(r["last_verified_date"])
        if d and (as_of - d).days > 730:
            out.append(_f(r, "last_verified_date", "", str(d), f"≥ {as_of - dt.timedelta(days=730)}",
                          f"Not verified for {(as_of - d).days} days."))
    return out


@rule("T02", "Dates plausible", "Timeliness", "Minor", "Keying / transcription error",
      "Coding and verification dates must not be in the future; a record changed after its last "
      "verification needs re-verification.",
      "Audit trail and re-verification scheduling become unreliable.")
def t02(v, b, ref, as_of, bp=None):
    out = []
    for _, r in v.iterrows():
        c, ve = _date(r["last_coded_date"]), _date(r["last_verified_date"])
        for name, d in (("last_coded_date", c), ("last_verified_date", ve)):
            if d and d > as_of:
                out.append(_f(r, name, "", str(d), f"≤ {as_of}", "Date is in the future."))
        if c and ve and c > ve and c <= as_of:
            out.append(_f(r, "last_verified_date", "", str(ve), f"≥ {c} (last coded)",
                          "Record changed after its last verification."))
    return out


# ---------------------------------------------------------------------------
# Accuracy (cross-reference against vessel documentation)
# ---------------------------------------------------------------------------

def _norm(x):
    return re.sub(r"\s+", " ", str(x).strip().upper())


def _latest_docs(ref: pd.DataFrame) -> pd.DataFrame:
    """One document row per IMO: the most recent by doc_date (older versions are superseded)."""
    d = ref.copy()
    if "doc_date" in d:
        d["_d"] = pd.to_datetime(d["doc_date"], errors="coerce")
        d = d.sort_values("_d", na_position="first").drop(columns="_d")
    d = d.drop_duplicates("imo_no", keep="last")
    return d.set_index(d["imo_no"].astype(str))


def _match_reference(r, ref_by_imo, ref):
    imo = str(r["imo_no"]).strip() if not _blank(r["imo_no"]) else ""
    if imo in ref_by_imo.index:
        return ref_by_imo.loc[imo], "IMO"
    for key in ("call_sign", "mmsi"):
        if not _blank(r[key]):
            hit = ref_by_imo[ref_by_imo[key].astype(str) == str(r[key])]
            if len(hit) == 1:
                return hit.iloc[0], key
    return None, None


@rule("X00", "Documentation found for vessel", "Accuracy", "Major", "Keying / transcription error",
      "Each vessel profile must match a documentation record by IMO number "
      "(falls back to call sign / MMSI to suggest the likely document).",
      "The profile cannot be verified, and the IMO may be wrong.")
def x00(v, b, ref, as_of, bp=None):
    out = []
    if ref is None or ref.empty:
        return out
    ref_by_imo = _latest_docs(ref)
    for _, r in v.iterrows():
        doc, how = _match_reference(r, ref_by_imo, ref)
        if how == "IMO":
            continue
        if doc is not None:
            out.append(_f(r, "imo_no", "", _fmt(r["imo_no"]), f"{doc['imo_no']} (document matched by {how})",
                          "No document under this IMO; a document with the same "
                          f"{how.replace('_', ' ')} has a different IMO."))
        else:
            out.append(_f(r, "imo_no", "", _fmt(r["imo_no"]), "matching document",
                          "No vessel documentation found for this record."))
    return out


@rule("X01", "Coded value matches documentation", "Accuracy", "Major", "Keying / transcription error",
      "Each cross-referenced field must equal the documented value (numeric fields within the tolerance "
      "in the data dictionary). Identity mismatches where the document is newer than the coding are "
      "classed as changes not propagated.",
      "Planning runs on values that differ from the vessel's own documents.")
def x01(v, b, ref, as_of, bp=None):
    out = []
    if ref is None or ref.empty:
        return out
    ref_by_imo = _latest_docs(ref)
    for _, r in v.iterrows():
        doc, how = _match_reference(r, ref_by_imo, ref)
        if doc is None:
            continue
        for f in XREF_FIELDS:
            if f == "imo_no" and how != "IMO":
                continue  # reported by X00
            if f not in r.index or f not in doc.index or _blank(r[f]) or _blank(doc[f]):
                continue
            tol = FIELD_BY_NAME[f].xref_tol
            cv, dv = r[f], doc[f]
            if FIELD_BY_NAME[f].dtype in ("int", "float"):
                a, d = _num(cv), _num(dv)
                if a is None or d is None:
                    continue
                if abs(a - d) <= (tol or 0) * abs(d) + 1e-9:
                    continue
                cv, dv = f"{a:g}", f"{d:g}"
            elif _norm(cv) == _norm(dv):
                continue
            finding = _f(r, f, "", _fmt(cv), _fmt(dv), f"{FIELD_BY_NAME[f].label} differs from documentation.")
            doc_date, coded = _date(doc.get("doc_date")), _date(r.get("last_coded_date"))
            if f in ("vessel_name", "flag", "mmsi", "call_sign") and doc_date and coded and doc_date > coded:
                finding["suggested_root_cause"] = "Change not propagated (reflag/rename)"
                finding["message"] += f" Document dated {doc_date} is newer than the coding ({coded})."
            out.append(finding)
    return out


# ---------------------------------------------------------------------------
# Operational reconciliation (bay plan vs Vessel Static)
# ---------------------------------------------------------------------------

@rule("B01", "Bay plan positions exist in Vessel Static", "Accuracy", "Critical", "Structural coding error",
      "Every position reported as occupied in the vessel's latest arrival bay plan (BAPLIE) must exist in the "
      "coded bay structure. A 40 ft position (even bay) needs the slot in both adjoining 20 ft bays.",
      "The ship physically has slots the profile lacks (or rows are shifted): planners see a structure that "
      "does not match the ship, and the arrival plan cannot be loaded cleanly.")
def b01(v, b, ref, as_of, bp=None):
    from .positions import slot_set
    if bp is None or bp.empty or b.empty:
        return []
    ident = v.drop_duplicates("imo_no").set_index(v.drop_duplicates("imo_no")["imo_no"].astype(str))
    bp = bp.assign(imo_no=bp["imo_no"].astype(str))
    bp = bp[bp["imo_no"].isin(ident.index)]
    if bp.empty:
        return []
    vid_of = ident["vessel_id"].to_dict()
    bp = bp.assign(vessel_id=bp["imo_no"].map(vid_of),
                   bay=bp["position"].str[:2].astype(int), row=bp["position"].str[2:4].astype(int),
                   tier=bp["position"].str[4:6].astype(int))
    slots = slot_set(b[b["vessel_id"].isin(set(bp["vessel_id"]))])
    missing = []
    for x in bp.itertuples(index=False):
        bays = (x.bay - 1, x.bay + 1) if x.bay % 2 == 0 else (x.bay,)
        if not all((x.vessel_id, bb, x.row, x.tier) in slots for bb in bays):
            missing.append((x.vessel_id, x.bay, "D" if x.tier >= 80 else "H", x.position))
    if not missing:
        return []
    m = pd.DataFrame(missing, columns=["vessel_id", "bay", "section", "position"])
    m["bay20"] = m["bay"].where(m["bay"] % 2 == 1, m["bay"] - 1)
    out = []
    names = v.drop_duplicates("vessel_id").set_index("vessel_id")
    for (vid, bay20, sec), g in m.groupby(["vessel_id", "bay20", "section"]):
        r = {"vessel_id": vid, "imo_no": names.at[vid, "imo_no"], "vessel_name": names.at[vid, "vessel_name"]}
        sample = ", ".join(sorted(g["position"])[:4])
        out.append(_f(r, "bay structure", f"{int(bay20):02d}{sec}", f"{len(g)} positions missing (e.g. {sample})",
                      "all occupied positions exist", "Positions used in the latest bay plan do not exist in the coded structure."))
    return out


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

def finding_id(vessel_id, rule_id, field, location) -> str:
    """Deterministic, so the same issue keeps its ID across audit cycles (enables recurrence tracking)."""
    key = f"{vessel_id}|{rule_id}|{field}|{location}"
    return "F-" + hashlib.sha1(key.encode()).hexdigest()[:8].upper()


def prepare(vessels: pd.DataFrame, bays: pd.DataFrame | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalise types so uploaded CSVs behave like generated data."""
    v = vessels.copy()
    for c in ("imo_no", "mmsi", "call_sign", "vessel_id"):
        if c in v.columns:
            v[c] = v[c].map(lambda x: x if _blank(x) else str(x).strip().removesuffix(".0"))
    b = pd.DataFrame(columns=["vessel_id", "bay", "section", "rows", "tiers", "row_00", "tier_start", "reefer_slots"]) \
        if bays is None else bays.copy()
    if not b.empty:
        b["vessel_id"] = b["vessel_id"].astype(str)
        for c in ("bay", "rows", "tiers", "tier_start", "reefer_slots"):
            b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0).astype(int)
        b["row_00"] = b["row_00"].map(lambda x: str(x).strip().lower() in ("true", "1", "yes", "y"))
        b["section"] = b["section"].astype(str).str.strip().str.upper()
    return v, b


def run_rules(vessels: pd.DataFrame, bays: pd.DataFrame | None, reference: pd.DataFrame | None,
              as_of: dt.date, rule_ids: list[str] | None = None, bayplan: pd.DataFrame | None = None) -> pd.DataFrame:
    v, b = prepare(vessels, bays)
    ref = None
    if reference is not None:
        ref = reference.copy()
        for c in ("imo_no", "mmsi", "call_sign"):
            if c in ref.columns:
                ref[c] = ref[c].map(lambda x: x if _blank(x) else str(x).strip().removesuffix(".0"))
    # Missing columns become empty so rules can report them instead of crashing.
    for f in FIELD_BY_NAME:
        if f not in v.columns:
            v[f] = None
    rows = []
    for rid, r in RULES.items():
        if rule_ids and rid not in rule_ids:
            continue
        for x in r.fn(v, b, ref, as_of, bayplan):
            x.setdefault("suggested_root_cause", r.root_cause)
            rows.append(dict(rule_id=rid, rule_name=r.name, dimension=r.dimension, severity=r.severity, **x))
    df = pd.DataFrame(rows, columns=FINDING_COLUMNS)
    if df.empty:
        return df
    df["finding_id"] = [finding_id(*k) for k in zip(df["vessel_id"], df["rule_id"], df["field"], df["location"])]
    df = df.drop_duplicates("finding_id")
    df["_s"] = df["severity"].map(SEVERITY_ORDER)
    return df.sort_values(["_s", "vessel_id", "rule_id"]).drop(columns="_s").reset_index(drop=True)


def rule_catalogue() -> pd.DataFrame:
    return pd.DataFrame([
        {"Rule": r.rule_id, "Name": r.name, "Dimension": r.dimension, "Severity": r.severity,
         "Logic": r.logic, "Planning impact": r.impact, "Default root cause": r.root_cause}
        for r in RULES.values()
    ])
