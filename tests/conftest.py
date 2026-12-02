import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vsa import synth  # noqa: E402


@pytest.fixture(scope="session")
def fleet():
    return synth.generate(n=60, seed=7)


@pytest.fixture()
def one_clean(fleet):
    """A single clean vessel, its bays and a matching documentation row (fresh copies per test)."""
    v = fleet.clean.iloc[[0]].copy().reset_index(drop=True)
    b = fleet.clean_bays[fleet.clean_bays["vessel_id"] == v.at[0, "vessel_id"]].copy().reset_index(drop=True)
    ref = synth.reference_from(v, __import__("numpy").random.default_rng(0))
    return v, b, ref
