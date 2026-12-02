"""Slot positions (bay / row / tier) implied by a Vessel Static bay section.

Row convention (ISO 9711 style): centreline row 00 when present; starboard rows
01, 03, 05 ...; port rows 02, 04, 06 .... Tiers run from tier_start in steps of 2.
"""

from __future__ import annotations


def section_rows(n_rows: int, row_00: bool) -> list[int]:
    n = int(n_rows)
    rows = [0] if row_00 else []
    rest = n - len(rows)
    stbd = (rest + 1) // 2
    port = rest // 2
    return rows + [2 * i + 1 for i in range(stbd)] + [2 * i + 2 for i in range(port)]


def section_tiers(tier_start: int, tiers: int) -> list[int]:
    return [int(tier_start) + 2 * i for i in range(int(tiers))]


def section_positions(x: dict) -> list[tuple[int, int]]:
    return [(r, t) for r in section_rows(x["rows"], bool(x["row_00"]))
            for t in section_tiers(x["tier_start"], x["tiers"])]


def slot_set(bays) -> set[tuple[str, int, int, int]]:
    """All (vessel_id, bay, row, tier) slots in a bay-structure DataFrame."""
    out = set()
    for x in bays.to_dict("records"):
        for r, t in section_positions(x):
            out.add((x["vessel_id"], int(x["bay"]), r, t))
    return out
