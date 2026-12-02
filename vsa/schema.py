"""Vessel Static data dictionary: the data contract every other module relies on.

Each field records:
* what it is and its unit,
* whether it is mandatory before a vessel profile is released to ship planning,
* a plausibility range for container ships,
* the vessel document that is the authoritative source (the "source-of-truth matrix"),
* why ship planning or operations needs it (the planning impact),
* the tolerance used when cross-referencing it against documentation.

Ranges are generic engineering plausibility bounds for container ships, not
terminal-specific limits.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    dtype: str                    # "str" | "int" | "float" | "date"
    unit: str
    mandatory: bool
    lo: float | None              # plausibility lower bound (numeric fields)
    hi: float | None              # plausibility upper bound
    source_doc: str               # authoritative document
    planning_use: str             # why planners need it
    xref_tol: float | None = None  # relative tolerance for cross-reference; None = exact; nan = not compared


NA = float("nan")

FIELDS: list[Field] = [
    # Identity
    Field("vessel_id", "Vessel record ID", "str", "", True, None, None,
          "Internal key", "Primary key for the vessel profile", NA),
    Field("imo_no", "IMO number", "str", "", True, None, None,
          "Certificate of Registry", "Unique hull identifier; joins schedules, BAPLIE and documents", None),
    Field("vessel_name", "Vessel name", "str", "", True, None, None,
          "Certificate of Registry", "Berth schedule and EDI matching", None),
    Field("call_sign", "Call sign", "str", "", True, None, None,
          "Certificate of Registry / Ship Station Licence", "Identifier used in EDI messages (e.g. BAPLIE)", None),
    Field("mmsi", "MMSI", "str", "", True, None, None,
          "Ship Station (Radio) Licence", "AIS tracking of arrival and berthing", None),
    Field("flag", "Flag state", "str", "", True, None, None,
          "Certificate of Registry", "Regulatory and port-state requirements", None),
    Field("operator", "Operator / line", "str", "", False, None, None,
          "Line notification", "Liaison for clarifications", NA),
    Field("year_built", "Year built", "int", "year", True, 1970, 2027,
          "Certificate of Registry / Class certificate", "Age-related checks", 0.0),
    # Principal dimensions
    Field("loa_m", "Length overall", "float", "m", True, 80, 420,
          "General Arrangement plan / Class register", "Berth allocation and quay crane coverage", 0.002),
    Field("lbp_m", "Length between perpendiculars", "float", "m", True, 75, 410,
          "Stability booklet / GA plan", "Stability and draft survey calculations", 0.002),
    Field("beam_m", "Beam (moulded breadth)", "float", "m", True, 15, 65,
          "General Arrangement plan", "Quay crane outreach and row coverage", 0.002),
    Field("depth_m", "Moulded depth", "float", "m", True, 8, 35,
          "General Arrangement plan", "Plausibility of hold tier count", NA),
    Field("summer_draft_m", "Summer draft", "float", "m", True, 5, 17,
          "International Load Line Certificate", "Berth depth and under-keel clearance", 0.002),
    # Tonnages
    Field("dwt_t", "Deadweight", "float", "t", True, 3_000, 260_000,
          "Loading manual / Stability booklet", "Total loadable weight (cargo, fuel, stores)", 0.005),
    Field("gt", "Gross tonnage", "float", "", True, 3_000, 240_000,
          "International Tonnage Certificate (ITC 69)", "Port dues and regulatory thresholds", 0.005),
    Field("nt", "Net tonnage", "float", "", True, 1_500, 120_000,
          "International Tonnage Certificate (ITC 69)", "Port dues", 0.005),
    # Capacity and configuration
    Field("teu_capacity", "Nominal TEU capacity", "int", "TEU", True, 300, 25_000,
          "Bay plan / Capacity plan", "Upper bound for stowage planning", 0.0),
    Field("reefer_plugs", "Reefer plugs", "int", "plugs", True, 0, 2_500,
          "Bay plan / Electrical plan", "Reefer allocation and monitoring", 0.0),
    Field("deck_rows_max", "Max rows on deck", "int", "rows", True, 4, 26,
          "Bay plan", "Crane outreach and lashing", NA),
    Field("hold_rows_max", "Max rows in hold", "int", "rows", True, 3, 24,
          "Bay plan", "Hold stowage limits", NA),
    Field("deck_tiers_max", "Max tiers on deck", "int", "tiers", True, 2, 12,
          "Bay plan / Cargo Securing Manual", "Stack height, visibility and lashing limits", NA),
    Field("hold_tiers_max", "Max tiers in hold", "int", "tiers", True, 2, 13,
          "Bay plan", "Hold stack height", NA),
    Field("deck_stack_wt20_t", "Deck stack weight limit, 20 ft", "float", "t", True, 30, 130,
          "Cargo Securing Manual", "Maximum weight per 20 ft deck stack", NA),
    Field("deck_stack_wt40_t", "Deck stack weight limit, 40 ft", "float", "t", True, 40, 170,
          "Cargo Securing Manual", "Maximum weight per 40 ft deck stack", NA),
    Field("hold_stack_wt20_t", "Hold stack weight limit, 20 ft", "float", "t", True, 60, 320,
          "Loading manual (tank-top strength)", "Maximum weight per 20 ft hold stack", NA),
    Field("hold_stack_wt40_t", "Hold stack weight limit, 40 ft", "float", "t", True, 80, 420,
          "Loading manual (tank-top strength)", "Maximum weight per 40 ft hold stack", NA),
    Field("hatch_cover_type", "Hatch cover type", "str", "", True, None, None,
          "General Arrangement plan", "Lid handling sequence at the quay", NA),
    # Record metadata
    Field("source_channel", "Source channel", "str", "", False, None, None,
          "Coding record", "How the source information arrived (for root-cause analysis)", NA),
    Field("last_coded_date", "Last coded", "date", "", True, None, None,
          "Coding record", "Change history", NA),
    Field("last_verified_date", "Last verified", "date", "", True, None, None,
          "Audit record", "Timeliness of verification", NA),
]

FIELD_BY_NAME = {f.name: f for f in FIELDS}
VESSEL_COLUMNS = [f.name for f in FIELDS]
MANDATORY = [f.name for f in FIELDS if f.mandatory]
NUMERIC = [f.name for f in FIELDS if f.dtype in ("int", "float")]
RANGED = [f.name for f in FIELDS if f.lo is not None]


def _compared(f: Field) -> bool:
    # NaN means "not compared": NaN != NaN.
    return f.xref_tol is None or f.xref_tol == f.xref_tol


XREF_FIELDS = [f.name for f in FIELDS if _compared(f) and f.name != "vessel_id"]

# Bay structure: one row per 20 ft bay (odd number) per section.
BAY_COLUMNS = ["vessel_id", "bay", "section", "rows", "tiers", "row_00", "tier_start", "reefer_slots"]

# Reference documentation extract: the authoritative values the coding is checked against.
REFERENCE_COLUMNS = XREF_FIELDS + ["doc_type", "doc_date"]


def data_dictionary():
    """Return the dictionary as a DataFrame (for docs, the app and the Excel workbook)."""
    import pandas as pd

    def tol(f: Field) -> str:
        if not _compared(f):
            return "not cross-referenced"
        if f.xref_tol is None or f.xref_tol == 0:
            return "exact"
        return f"±{f.xref_tol:.1%}"

    return pd.DataFrame([
        {
            "Field": f.name, "Label": f.label, "Type": f.dtype, "Unit": f.unit,
            "Mandatory": "Yes" if f.mandatory else "No",
            "Plausible range": "" if f.lo is None else f"{f.lo:g} – {f.hi:g}",
            "Authoritative source": f.source_doc, "Planning use": f.planning_use,
            "Cross-reference": tol(f),
        }
        for f in FIELDS
    ])
