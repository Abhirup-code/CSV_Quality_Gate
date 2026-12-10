"""Rules that cannot change between rows are worked out once for the run."""
import datetime as dt

from qualitygate.checks import check_cell, column_limits, run_checks

TODAY_RULES = {"columns": {"d": {"type": "date", "format": "%Y-%m-%d", "max": "today"}}}


def test_today_is_one_date_for_the_whole_file(monkeypatch):
    # The clock used to be read once per cell, so a run crossing midnight judged its first
    # rows against one date and its last rows against the next.
    calls = []
    real = dt.date.today

    class Clock(dt.date):
        @classmethod
        def today(cls):
            calls.append(1)
            return real()

    monkeypatch.setattr(dt, "date", Clock)
    rows = [(n + 2, [real().isoformat()]) for n in range(50)]
    run_checks(["d"], rows, TODAY_RULES)
    assert len(calls) == 1, f"the clock was read {len(calls)} times for 50 rows"


def test_the_allowed_list_is_turned_into_a_set_once():
    limits = column_limits({"allowed": ["a", "b", 3]})
    assert limits["allowed"] == frozenset({"a", "b", "3"})


def test_bounds_are_parsed_once():
    limits = column_limits({"type": "date", "format": "%Y-%m-%d", "min": "2020-01-01"})
    # A whole moment, so a format carrying a time keeps it. A date-only format is midnight.
    assert limits["min"] == dt.datetime(2020, 1, 1, 0, 0)
    assert limits["max"] is None


def test_check_cell_still_works_without_precomputed_limits():
    # The argument is optional, so the function is still usable on its own.
    spec = {"type": "int", "min": 0, "max": 10}
    assert check_cell("5", spec) == []
    assert [r for r, _ in check_cell("11", spec)] == ["max"]
    assert [r for r, _ in check_cell("-1", spec)] == ["min"]


def test_precomputed_and_recomputed_limits_agree():
    spec = {"type": "int", "min": 0, "max": 10, "allowed": [1, 5, 11]}
    for value in ("1", "5", "11", "7", "-3"):
        assert check_cell(value, spec) == check_cell(value, spec, (), column_limits(spec))
