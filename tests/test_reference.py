from vsa.positions import section_rows, section_tiers
from vsa.reference import imo_check_digit, is_valid_imo, mmsi_mid, size_class


def test_imo_check_digit_known_example():
    # Worked example from the IMO numbering scheme: 9074729 -> 9*7+0*6+7*5+4*4+7*3+2*2 = 139 -> 9
    assert imo_check_digit("907472") == 9
    assert is_valid_imo("9074729")
    assert is_valid_imo("IMO 9074729")
    assert not is_valid_imo("9074728")
    assert not is_valid_imo("907472")
    assert not is_valid_imo("90747A9")


def test_mmsi_mid():
    assert mmsi_mid("563012345") == 563
    assert mmsi_mid("56301234") is None
    assert mmsi_mid("ABC012345") is None


def test_size_class_bands():
    assert size_class(1700) == "Feeder"
    assert size_class(4500) == "Panamax"
    assert size_class(13000) == "Neo-Panamax"
    assert size_class(20000) == "ULCV"
    assert size_class(None) == "Unknown"


def test_row_numbering_iso_convention():
    assert section_rows(5, True) == [0, 1, 3, 2, 4]        # 00 + 2 starboard + 2 port
    assert section_rows(4, False) == [1, 3, 2, 4]
    assert len(section_rows(13, True)) == 13
    assert section_tiers(82, 4) == [82, 84, 86, 88]
