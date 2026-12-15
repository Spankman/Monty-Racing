"""Tests for form blend venue tiers and carnival windows."""
from datetime import date

from research.form_blend_segments import carnival, tier


def test_one_venue_per_tier():
    assert tier("Randwick", "NSW") == "metro"
    assert tier("Newcastle", "NSW") == "provincial"
    assert tier("Yeppoon", "QLD") == "country"
    assert tier("Mount Isa", "QLD") == "remote"


def test_nt_venue():
    assert tier("Darwin", "NT") == "remote"
    assert tier("Alice Springs", "NT") == "remote"


def test_mount_isa():
    assert tier("Mount Isa", "QLD") == "remote"


def test_name_normalisation():
    # different case and spacing
    assert tier("  RANDWICK  ", "NSW") == "metro"
    assert tier("mount   isa", "QLD") == "remote"
    assert tier("NEWCASTLE", "NSW") == "provincial"


def test_nz_carnival_wrap():
    assert carnival("NZ", date(2026, 12, 31)) is True
    assert carnival("NZ", date(2026, 1, 5)) is True
    assert carnival("NZ", date(2026, 1, 15)) is False


def test_nz_window_edges():
    # NZ window 12-20 to 01-10 inclusive
    assert carnival("NZ", date(2026, 12, 20)) is True
    assert carnival("NZ", date(2026, 1, 10)) is True
    assert carnival("NZ", date(2026, 12, 19)) is False
    assert carnival("NZ", date(2026, 1, 11)) is False


def test_other_carnival_edges():
    # NSW spring: 09-01 to 10-31
    assert carnival("NSW", date(2026, 9, 1)) is True
    assert carnival("NSW", date(2026, 10, 31)) is True
    assert carnival("NSW", date(2026, 8, 31)) is False
    assert carnival("NSW", date(2026, 11, 1)) is False
