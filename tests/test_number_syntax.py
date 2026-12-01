"""A number in a CSV cell is plain digits, not Python source."""
import pytest

from qualitygate.checks import parse_value

REJECTED = [
    "1_000",      # Python literal underscores
    "1_0.5",
    "１２３",       # full-width digits
    "٤٢",          # Arabic-Indic digits
    "١٢٣.٥",
    "0x1f",
    "1e",
    "",
    " 12",        # the caller strips, so a stray space here is a real mismatch
    "12 ",
    "+ 12",
    "1,000",
]


@pytest.mark.parametrize("text", REJECTED)
def test_int_rejects_what_is_not_plain_digits(text):
    with pytest.raises(ValueError):
        parse_value(text, "int")


@pytest.mark.parametrize("text", [t for t in REJECTED if t not in {"1e"}])
def test_float_rejects_the_same(text):
    with pytest.raises(ValueError):
        parse_value(text, "float")


@pytest.mark.parametrize("text,expected", [
    ("0", 0), ("12", 12), ("-12", -12), ("+12", 12), ("007", 7),
])
def test_int_still_accepts_ordinary_integers(text, expected):
    assert parse_value(text, "int") == expected


@pytest.mark.parametrize("text,expected", [
    ("0.5", 0.5), (".5", 0.5), ("5.", 5.0), ("-2.25", -2.25),
    ("1e3", 1000.0), ("1.5E-2", 0.015), ("12", 12.0),
])
def test_float_still_accepts_ordinary_numbers(text, expected):
    assert parse_value(text, "float") == expected


@pytest.mark.parametrize("text", ["nan", "inf", "-inf", "Infinity"])
def test_float_still_refuses_values_that_are_not_finite(text):
    with pytest.raises(ValueError):
        parse_value(text, "float")
