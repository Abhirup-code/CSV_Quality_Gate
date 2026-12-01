"""Names out of the checked file cannot break the report's tables."""
from qualitygate.report import summarize, to_markdown


def _report(column):
    issues = [{"row": 2, "column": column, "rule": "type", "value": "x",
               "message": "'x' is not a valid int", "severity": "error"}]
    return to_markdown(summarize(issues, 10, source="f.csv", rules_name="r"), issues)


def _table_rows(text):
    return [line for line in text.splitlines() if line.startswith("|")]


def test_a_pipe_in_a_column_name_does_not_add_a_cell():
    # "a|b" used to render as "| a|b | 1 |", which Markdown reads as three cells.
    rows = _table_rows(_report("a|b"))
    assert all(row.count("|") - row.count("\\|") == 3 for row in rows), rows


def test_the_name_is_still_readable():
    assert "a\\|b" in _report("a|b")


def test_a_newline_in_a_name_does_not_end_the_row():
    assert "\n" not in _report("a\nb").split("## Issues by column")[1].splitlines()[3]


def test_an_ordinary_name_is_untouched():
    assert "| region | 1 |" in _report("region")
