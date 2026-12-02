"""Public reference knowledge used by the validation rules.

Everything here comes from public standards, not from any terminal's internal data:

* IMO ship identification number: 7 digits, the last is a check digit
  (IMO Resolution A.1117(30)).
* MMSI: 9 digits; for ships, the first 3 digits are the Maritime Identification
  Digits (MID) allocated by the ITU to the flag state (ITU-R M.585).
* Bay / row / tier slot numbering for container ships (ISO 9711-2 style, as used in
  BAPLIE bay plans): odd bays = 20 ft positions, even bays = 40 ft positions;
  rows numbered from the centreline (00), odd to starboard, even to port;
  hold tiers 02, 04, ... and deck tiers from 80 or 82 upwards.

The MID table is a SUBSET covering the common open-registry and major flags.
Extend it from the ITU MARS table before production use.
"""

# ITU Maritime Identification Digits for common container-ship flags (subset).
MID_BY_FLAG: dict[str, set[int]] = {
    "Singapore": {563, 564, 565, 566},
    "Panama": {351, 352, 353, 354, 355, 356, 357, 370, 371, 372, 373},
    "Liberia": {636, 637},
    "Marshall Islands": {538},
    "Malta": {215, 229, 248, 249, 256},
    "Hong Kong": {477},
    "Portugal": {263},
    "Portugal (Madeira)": {255},
    "Denmark": {219, 220},
    "Germany": {211, 218},
    "Bahamas": {308, 309, 311},
    "Cyprus": {209, 210, 212},
    "Antigua and Barbuda": {304, 305},
}

FLAG_BY_MID: dict[int, str] = {mid: flag for flag, mids in MID_BY_FLAG.items() for mid in mids}

# ISO container dimensions used in structural plausibility checks (metres).
CONTAINER_WIDTH_M = 2.438        # 8 ft
HIGH_CUBE_HEIGHT_M = 2.896       # 9 ft 6 in
STANDARD_HEIGHT_M = 2.591        # 8 ft 6 in
FORTY_FT_LENGTH_M = 12.192       # 40 ft

HATCH_COVER_TYPES = ("Pontoon", "Folding", "Hatchless")

# Vessel size classes (by nominal TEU), aligned with the presets in the
# Voyage Emissions Estimator so the two tools speak the same language.
SIZE_CLASSES = [
    ("Feeder", 0, 3_000),
    ("Panamax", 3_000, 8_000),
    ("Neo-Panamax", 8_000, 16_000),
    ("ULCV", 16_000, 10**9),
]


def size_class(teu) -> str:
    try:
        teu = float(teu)
    except (TypeError, ValueError):
        return "Unknown"
    if teu != teu:  # NaN
        return "Unknown"
    for name, lo, hi in SIZE_CLASSES:
        if lo <= teu < hi:
            return name
    return "Unknown"


def imo_check_digit(first_six: str) -> int:
    """Check digit = sum(digit_i * weight_i) mod 10 with weights 7..2."""
    return sum(int(d) * w for d, w in zip(first_six, range(7, 1, -1))) % 10


def is_valid_imo(value) -> bool:
    s = str(value).strip().upper().removeprefix("IMO").strip()
    if len(s) != 7 or not s.isdigit():
        return False
    return imo_check_digit(s[:6]) == int(s[6])


def mmsi_mid(value) -> int | None:
    s = str(value).strip()
    if len(s) != 9 or not s.isdigit():
        return None
    return int(s[:3])
