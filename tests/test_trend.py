"""Comparing a run with an earlier one."""
import json

from qualitygate import trend
from qualitygate.cli import main
from qualitygate.trend import compare_runs, describe, read_baseline

RULES = {"columns": {"amount": {"type": "int", "required": True}}}


def run(tmp_path, body, name, **flags):
    """Check a one-column CSV and return (exit code, stdout+stderr)."""
    csv = tmp_path / f"{name}.csv"
    csv.write_text("amount\n" + body)
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps(RULES))
    argv = [str(csv), "--rules", str(rules), "--out", str(tmp_path / name)]
    for flag, value in flags.items():
        argv.append(f"--{flag.replace('_', '-')}")
        if value is not True:
            argv.append(str(value))
    return main(argv)


def summary(**fields):
    return {"status": "FAIL", "errors": 4, "warnings": 1, "row_pass_rate": 90.0,
            "by_rule": {"type": 4}, **fields}


def test_fewer_errors_is_not_worse():
    diff = compare_runs(summary(errors=9, by_rule={"type": 9}), summary())
    assert diff["worse"] is False
    assert diff["errors"] == (9, 4)
    assert "errors 9 to 4" in describe(diff)


def test_more_errors_is_worse():
    diff = compare_runs(summary(), summary(errors=9, by_rule={"type": 9}))
    assert diff["worse"] is True


def test_a_rule_broken_for_the_first_time_is_worse_even_at_the_same_count():
    before = summary(errors=4, by_rule={"type": 4})
    after = summary(errors=4, by_rule={"type": 2, "required": 2})
    diff = compare_runs(before, after)
    assert diff["worse"] is True and diff["new_rules"] == {"required": 2}
    assert "newly broken: required (2)" in describe(diff)


def test_a_rule_that_stopped_breaking_is_named():
    before = summary(by_rule={"type": 2, "unique": 2})
    diff = compare_runs(before, summary(by_rule={"type": 2}))
    assert diff["fixed_rules"] == ["unique"] and diff["worse"] is False
    assert "no longer broken: unique" in describe(diff)


def test_a_run_that_used_to_pass_is_worse_even_with_errors_tolerated():
    """--max-error-rate can keep the status at PASS; falling off that is still a regression."""
    before = summary(status="PASS", errors=0, by_rule={})
    diff = compare_runs(before, summary(status="FAIL"))
    assert diff["worse"] is True


def test_no_change_reads_as_no_change():
    assert describe(compare_runs(summary(), summary())) == "Compared with the baseline: no change."


def test_the_comparison_is_printed_and_does_not_change_the_exit_code(tmp_path, capsys):
    assert run(tmp_path, "1\n2\n", "first") == 0
    assert run(tmp_path, "1\nx\n", "second", baseline=tmp_path / "first") == 1
    assert "newly broken: type (1)" in capsys.readouterr().out
    # The data improved, so the run passes even though the baseline failed.
    assert run(tmp_path, "1\n2\n", "third", baseline=tmp_path / "second") == 0


def test_fail_on_worse_fails_a_run_that_would_otherwise_pass(tmp_path, capsys):
    assert run(tmp_path, "1\n2\n", "first") == 0
    code = run(tmp_path, "1\n2\n3\n", "second", baseline=tmp_path / "first",
               max_error_rate=100, fail_on_worse=True)
    assert code == 0  # same clean data, nothing got worse
    code = run(tmp_path, "x\n2\n", "third", baseline=tmp_path / "first",
               max_error_rate=100, fail_on_worse=True)
    assert code == 1
    assert "PASS" in capsys.readouterr().out  # the gate itself tolerated the bad row


def test_a_missing_baseline_says_so_and_passes(tmp_path, capsys):
    assert run(tmp_path, "1\n2\n", "only", baseline=tmp_path / "nowhere", fail_on_worse=True) == 0
    assert "nothing to compare" in capsys.readouterr().err


def test_a_damaged_baseline_is_ignored(tmp_path):
    for text in ["", "{}", "not json", '{"summary": null}', '{"summary": {"status": "PASS"}}']:
        path = tmp_path / "report.json"
        path.write_text(text)
        assert read_baseline(path) is None
    path.write_text(json.dumps({"summary": summary()}))
    assert read_baseline(path)["errors"] == 4


def test_each_file_in_a_run_finds_its_own_baseline(tmp_path, capsys):
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps(RULES))
    good, bad = tmp_path / "good.csv", tmp_path / "bad.csv"
    good.write_text("amount\n1\n")
    bad.write_text("amount\n1\n")
    args = [str(good), str(bad), "--rules", str(rules)]
    assert main([*args, "--out", str(tmp_path / "before")]) == 0
    bad.write_text("amount\nx\n")
    assert main([*args, "--out", str(tmp_path / "after"), "--baseline", str(tmp_path / "before")]) == 1
    out = capsys.readouterr().out
    assert out.count("Compared with the baseline") == 2
    assert "no change" in out and "newly broken: type (1)" in out


def test_a_baseline_from_different_rules_is_not_compared():
    # Pointing --baseline at the wrong folder used to produce a confident diff between two
    # unrelated datasets, and --fail-on-worse failed the build on it.
    before = {"rules": "customers", "errors": 0, "status": "PASS", "by_rule": {}}
    after = {"rules": "orders", "errors": 7, "status": "FAIL", "by_rule": {"type": 7}}
    assert "different rules" in trend.mismatch(before, after)


def test_the_same_rules_on_a_differently_named_file_are_still_compared():
    # A daily pipeline writes orders-2026-12-01.csv then orders-2026-12-02.csv. Comparing
    # those two is the reason this feature exists.
    before = {"source": "orders-2026-12-01.csv", "rules": "orders", "errors": 0, "by_rule": {}}
    after = {"source": "orders-2026-12-02.csv", "rules": "orders", "errors": 1, "by_rule": {}}
    assert trend.mismatch(before, after) is None


def test_a_baseline_that_never_recorded_its_rules_is_still_compared():
    assert trend.mismatch({"errors": 0}, {"rules": "orders", "errors": 1}) is None


def test_an_older_baseline_does_not_print_a_row_pass_rate_of_none():
    old = {"errors": 1, "warnings": 0, "status": "FAIL", "by_rule": {}}
    new = {"errors": 1, "warnings": 0, "status": "FAIL", "row_pass_rate": 30.0, "by_rule": {}}
    line = trend.describe(trend.compare_runs(old, new))
    assert "None" not in line
    assert "row pass rate" not in line


def _summary(**kwargs):
    base = {"rules": "r", "errors": 0, "warnings": 0, "status": "PASS",
            "row_pass_rate": 100.0, "by_rule": {}, "error_rules": {}}
    return {**base, **kwargs}


def test_a_new_warning_is_not_worse():
    # --fail-on-worse used to stop a build when a rule that only warns appeared, on a run
    # that passed, whether or not --fail-on-warning was given.
    before = _summary()
    after = _summary(warnings=3, by_rule={"max_length": 3}, error_rules={})
    assert trend.compare_runs(before, after)["worse"] is False


def test_a_new_error_is_still_worse():
    before = _summary()
    after = _summary(errors=3, status="FAIL", by_rule={"type": 3}, error_rules={"type": 3})
    assert trend.compare_runs(before, after)["worse"] is True


def test_a_rule_that_stopped_erroring_is_still_reported_as_fixed():
    before = _summary(errors=2, status="FAIL", by_rule={"type": 2}, error_rules={"type": 2})
    after = _summary()
    assert trend.compare_runs(before, after)["fixed_rules"] == ["type"]


def test_an_older_report_without_error_rules_still_compares():
    # Those reports counted warnings in with the errors; using by_rule is the closest thing
    # to the truth available from them.
    before = {"rules": "r", "errors": 0, "by_rule": {}}
    after = _summary(errors=1, by_rule={"type": 1}, error_rules={"type": 1})
    assert trend.compare_runs(before, after)["new_rules"] == {"type": 1}
