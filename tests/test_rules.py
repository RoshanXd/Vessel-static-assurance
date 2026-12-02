import datetime as dt

import pandas as pd
import pytest

from vsa import rules, synth

AS_OF = synth.AS_OF


def ids(findings):
    return set(findings["rule_id"])


def test_clean_fleet_has_no_findings(fleet):
    ref = synth.reference_from(fleet.clean, __import__("numpy").random.default_rng(1))
    f = rules.run_rules(fleet.clean, fleet.clean_bays, ref, AS_OF, bayplan=fleet.bayplan)
    assert f.empty, f[["vessel_id", "rule_id", "message"]].head().to_string()


@pytest.mark.parametrize("field,value,expected", [
    ("imo_no", "9074728", {"V01"}),
    ("mmsi", "12345", {"V02"}),
    ("call_sign", "ab-12", {"V03"}),
    ("beam_m", 3.2, {"V04"}),
    ("hatch_cover_type", "Sliding", {"V05"}),
    ("call_sign", None, {"C01"}),
])
def test_single_field_defects(one_clean, field, value, expected):
    v, b, ref = one_clean
    v.at[0, field] = value
    f = rules.run_rules(v, b, None, AS_OF)
    assert expected <= ids(f)


def test_reflag_partial_triggers_mid_rule(one_clean):
    v, b, ref = one_clean
    v.at[0, "flag"] = "Singapore" if v.at[0, "flag"] != "Singapore" else "Liberia"
    assert "K01" in ids(rules.run_rules(v, b, None, AS_OF))


def test_swaps_and_ratios(one_clean):
    v, b, ref = one_clean
    v.at[0, "loa_m"], v.at[0, "lbp_m"] = v.at[0, "lbp_m"], v.at[0, "loa_m"]
    v.at[0, "deck_stack_wt20_t"], v.at[0, "deck_stack_wt40_t"] = v.at[0, "deck_stack_wt40_t"], v.at[0, "deck_stack_wt20_t"]
    v.at[0, "nt"] = v.at[0, "gt"] + 1
    v.at[0, "summer_draft_m"] = v.at[0, "depth_m"] + 1
    assert {"K02", "K09", "K11", "K12"} <= ids(rules.run_rules(v, b, None, AS_OF))


def test_structure_rules(one_clean):
    v, b, ref = one_clean
    b.at[0, "bay"] = 2                                   # even 20 ft bay
    i = b.index[b["section"] == "D"][3]
    b.at[i, "tier_start"] = 2                            # deck tier numbered like hold
    j = b.index[b["section"] == "D"][5]
    b.at[j, "row_00"] = not b.at[j, "row_00"]            # centreline flag flipped
    f = rules.run_rules(v, b, None, AS_OF)
    assert {"S01", "S02", "S03"} <= ids(f)


def test_capacity_and_reefer_consistency(one_clean):
    v, b, ref = one_clean
    v.at[0, "teu_capacity"] = int(v.at[0, "teu_capacity"] * 1.1)
    v.at[0, "reefer_plugs"] = int(v.at[0, "reefer_plugs"]) + 50
    assert {"K07", "K08"} <= ids(rules.run_rules(v, b, None, AS_OF))


def test_cross_reference_and_propagation_root_cause(one_clean):
    v, b, ref = one_clean
    ref.at[0, "vessel_name"] = "NEW NAME"
    ref.at[0, "doc_date"] = AS_OF
    v.at[0, "last_coded_date"] = AS_OF - dt.timedelta(days=200)
    v.at[0, "last_verified_date"] = AS_OF - dt.timedelta(days=100)
    f = rules.run_rules(v, b, ref, AS_OF)
    x = f[f["rule_id"] == "X01"]
    assert len(x) == 1 and x.iloc[0]["suggested_root_cause"].startswith("Change not propagated")


def test_wrong_imo_matched_via_call_sign(one_clean):
    v, b, ref = one_clean
    v.at[0, "imo_no"] = "9074729"
    f = rules.run_rules(v, b, ref, AS_OF)
    x00 = f[f["rule_id"] == "X00"]
    assert len(x00) == 1 and "matched by call_sign" in x00.iloc[0]["expected_value"]


def test_duplicates(one_clean):
    v, b, ref = one_clean
    v2 = pd.concat([v, v.assign(vessel_id="VS-9999")], ignore_index=True)
    assert {"U01", "U02", "U03"} <= ids(rules.run_rules(v2, b, None, AS_OF))


def test_timeliness(one_clean):
    v, b, ref = one_clean
    v.at[0, "last_verified_date"] = AS_OF - dt.timedelta(days=900)
    assert "T01" in ids(rules.run_rules(v, b, None, AS_OF))


def test_bayplan_reconciliation_detects_missing_tier(fleet):
    vid_imo = dict(zip(fleet.clean["vessel_id"], fleet.clean["imo_no"]))
    called = set(fleet.bayplan["imo_no"])
    vid = next(v for v, i in vid_imo.items() if i in called)
    v = fleet.clean[fleet.clean["vessel_id"] == vid].reset_index(drop=True)
    b = fleet.clean_bays[fleet.clean_bays["vessel_id"] == vid].copy().reset_index(drop=True)
    assert rules.run_rules(v, b, None, AS_OF, ["B01"], fleet.bayplan).empty
    b["tiers"] = b["tiers"] - 1                          # every section loses its top tier
    assert "B01" in ids(rules.run_rules(v, b, None, AS_OF, ["B01"], fleet.bayplan))


def test_upload_style_input_is_normalised(one_clean, tmp_path):
    """CSV round-trip: IMO/MMSI read back as integers, dates as strings, booleans as text."""
    v, b, ref = one_clean
    v.to_csv(tmp_path / "v.csv", index=False)
    b.to_csv(tmp_path / "b.csv", index=False)
    v2, b2 = pd.read_csv(tmp_path / "v.csv"), pd.read_csv(tmp_path / "b.csv")
    assert rules.run_rules(v2, b2, None, AS_OF).empty


def test_missing_columns_are_reported_not_crashing(one_clean):
    v, b, ref = one_clean
    f = rules.run_rules(v.drop(columns=["gt", "nt"]), b, None, AS_OF)
    assert {"gt", "nt"} <= set(f.loc[f["rule_id"] == "C01", "field"])


def test_finding_ids_are_stable():
    assert rules.finding_id("VS-1", "K07", "teu_capacity", "") == rules.finding_id("VS-1", "K07", "teu_capacity", "")
    assert rules.finding_id("VS-1", "K07", "teu_capacity", "") != rules.finding_id("VS-2", "K07", "teu_capacity", "")


def test_every_rule_is_documented():
    for r in rules.RULES.values():
        assert r.logic and r.impact and r.severity in rules.SEVERITY_ORDER


def test_latest_document_version_wins(one_clean):
    v, b, ref = one_clean
    old = ref.copy()
    old.at[0, "vessel_name"] = "OLD NAME"
    old.at[0, "doc_date"] = AS_OF - dt.timedelta(days=3000)
    both = pd.concat([ref, old], ignore_index=True)       # superseded version listed last
    assert rules.run_rules(v, b, both, AS_OF).empty


def test_runs_without_structure_or_documents(one_clean):
    v, b, ref = one_clean
    assert rules.run_rules(v, None, None, AS_OF).empty
