import datetime as dt

from qualitygate.checks import check_cell, column_limits
from qualitygate.rules import validate_rules


def column(**extra):
    return validate_rules({"columns": {"seen": {"type": "date", **extra}}})["columns"]["seen"]


def test_a_time_in_the_format_is_part_of_the_comparison():
    """Both sides used to collapse to the bare date, so 18:00 was not after 12:00."""
    spec = column(format="%Y-%m-%d %H:%M", max="2026-01-01 12:00")
    assert check_cell("2026-01-01 11:59", spec) == []
    assert check_cell("2026-01-01 12:00", spec) == []
    assert check_cell("2026-01-01 18:00", spec) == [
        ("max", "2026-01-01 18:00 is after the maximum of 2026-01-01 12:00")]


def test_a_minimum_with_a_time_rejects_earlier_in_the_same_day():
    spec = column(format="%Y-%m-%d %H:%M", min="2026-01-01 09:00")
    assert check_cell("2026-01-01 08:59", spec)[0][0] == "min"
    assert check_cell("2026-01-01 09:01", spec) == []


def test_today_as_a_maximum_covers_the_whole_of_today():
    """Midnight would have made every timestamp from today look like tomorrow's problem."""
    spec = column(format="%Y-%m-%d %H:%M", max="today")
    today = dt.date.today()
    assert check_cell(f"{today.isoformat()} 23:59", spec) == []
    tomorrow = (today + dt.timedelta(days=1)).isoformat()
    assert check_cell(f"{tomorrow} 00:01", spec)[0][0] == "max"


def test_today_as_a_minimum_starts_at_the_first_instant():
    spec = column(format="%Y-%m-%d %H:%M", min="today")
    today = dt.date.today()
    assert check_cell(f"{today.isoformat()} 00:00", spec) == []
    yesterday = (today - dt.timedelta(days=1)).isoformat()
    assert check_cell(f"{yesterday} 23:59", spec)[0][0] == "min"


def test_plain_dates_are_unchanged():
    spec = column(min="2026-01-01", max="2026-06-30")
    assert check_cell("2026-03-15", spec) == []
    assert check_cell("2025-12-31", spec)[0][0] == "min"
    assert check_cell("2026-07-01", spec)[0][0] == "max"
    assert column_limits(spec)["min"] == dt.datetime(2026, 1, 1)


def test_two_date_columns_still_compare_with_each_other():
    from qualitygate.checks import compare_cells
    columns = {"a": {"type": "date"}, "b": {"type": "date"}}
    index = {"a": 0, "b": 1}
    item = {"left": "b", "op": ">=", "right": "a"}
    assert compare_cells(["2026-01-02", "2026-01-03"], index, columns, item) is None
    assert compare_cells(["2026-01-03", "2026-01-02"], index, columns, item) is not None
