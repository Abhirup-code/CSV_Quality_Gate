import pytest

from qualitygate.checks import check_cell
from qualitygate.rules import RulesError, validate_rules


@pytest.mark.parametrize("flag", ["required", "unique"])
@pytest.mark.parametrize("value", ["no", "false", "yes", 0, 1, None, []])
def test_flags_must_be_true_or_false(flag, value):
    with pytest.raises(RulesError, match=f"{flag} must be true or false"):
        validate_rules({"columns": {"c": {flag: value}}})


def test_the_word_no_used_to_mean_required():
    """A non-empty string is truthy, so "required": "no" turned the rule on."""
    assert check_cell("", {"required": "no"}) == [("required", "value is missing")]
    with pytest.raises(RulesError):
        validate_rules({"columns": {"c": {"required": "no"}}})


@pytest.mark.parametrize("flag", ["required", "unique"])
def test_real_booleans_still_load(flag):
    for value in (True, False):
        assert validate_rules({"columns": {"c": {flag: value}}})["columns"]["c"][flag] is value
