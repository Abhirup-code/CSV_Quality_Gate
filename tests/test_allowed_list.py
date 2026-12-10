import pytest

from qualitygate.checks import check_cell
from qualitygate.rules import RulesError, validate_rules


def column(spec):
    return validate_rules({"columns": {"status": spec}})["columns"]["status"]


@pytest.mark.parametrize("allowed", ["abc", "", 7, {"a": 1}, []])
def test_allowed_must_be_a_non_empty_list(allowed):
    with pytest.raises(RulesError, match="allowed must be a non-empty list"):
        validate_rules({"columns": {"status": {"allowed": allowed}}})


def test_a_string_used_to_become_a_set_of_its_characters():
    """The rule it produced was the opposite of the one that was written."""
    with pytest.raises(RulesError):
        validate_rules({"columns": {"status": {"allowed": "abc"}}})
    # Written as a list, "abc" is the value that passes and "a" is the one that does not.
    spec = column({"allowed": ["abc"]})
    assert check_cell("abc", spec) == []
    assert check_cell("a", spec) == [("allowed", "'a' is not one of ['abc']")]


def test_a_list_of_numbers_is_still_compared_as_text():
    spec = column({"allowed": [1, 2]})
    assert check_cell("1", spec) == []
    assert check_cell("3", spec)[0][0] == "allowed"
