"""A repeated header name used to mean only the last of them was ever checked."""
from qualitygate.checks import run_checks

HEADER = ["id", "amount", "amount"]
RULES = {"columns": {"amount": {"type": "int"}}}


def test_a_repeated_column_is_reported():
    issues = run_checks(HEADER, [(2, ["1", "10", "20"])], RULES)
    duplicate = [i for i in issues if i["rule"] == "duplicate_column"]
    assert len(duplicate) == 1
    assert duplicate[0]["column"] == "amount"
    assert duplicate[0]["severity"] == "error"
    assert duplicate[0]["row"] is None


def test_the_message_says_where_the_copies_are():
    issues = run_checks(HEADER, [(2, ["1", "10", "20"])], RULES)
    message = next(i["message"] for i in issues if i["rule"] == "duplicate_column")
    assert "appears 2 times" in message
    assert "columns 2, 3" in message


def test_a_bad_value_in_the_skipped_copy_no_longer_passes_silently():
    # "oops" sits in the first 'amount' column, which was never checked. The file came back
    # clean apart from the other column's problem.
    issues = run_checks(HEADER, [(2, ["1", "oops", "20"])], RULES)
    assert any(i["rule"] == "duplicate_column" for i in issues)


def test_a_repeated_header_nobody_wrote_a_rule_for_is_left_alone():
    issues = run_checks(["id", "note", "note"], [(2, ["1", "a", "b"])], RULES)
    assert [i["rule"] for i in issues] == ["missing_column"]


def test_unique_headers_report_nothing():
    issues = run_checks(["id", "amount"], [(2, ["1", "10"])], RULES)
    assert not [i for i in issues if i["rule"] == "duplicate_column"]
