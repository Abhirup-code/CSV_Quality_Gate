import pytest

from qualitygate.checks import check_cell
from qualitygate.rules import RulesError, validate_rules


@pytest.mark.parametrize("length", ["5", 2.5, True, -1, None, [5]])
def test_max_length_must_be_a_whole_number_of_characters(length):
    with pytest.raises(RulesError, match="max_length must be a whole number"):
        validate_rules({"columns": {"note": {"max_length": length}}})


def test_a_string_length_used_to_raise_part_way_through_the_file():
    """check_cell compared len(value) with the raw rule, so a string blew up mid-run."""
    with pytest.raises(TypeError):
        check_cell("abcdefgh", {"max_length": "5"})
    with pytest.raises(RulesError):
        validate_rules({"columns": {"note": {"max_length": "5"}}})


def test_a_whole_number_still_works():
    spec = validate_rules({"columns": {"note": {"max_length": 5}}})["columns"]["note"]
    assert check_cell("abcde", spec) == []
    assert check_cell("abcdef", spec) == [("max_length", "length 6 exceeds 5")]


def test_zero_is_allowed_and_means_no_characters():
    spec = validate_rules({"columns": {"note": {"max_length": 0}}})["columns"]["note"]
    assert check_cell("a", spec) == [("max_length", "length 1 exceeds 0")]
