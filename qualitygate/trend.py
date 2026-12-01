"""Compare a run with an earlier one, so a pipeline can tell improving data from rotting data.

A single run only says pass or fail. With --max-error-rate a file can fail the same way every day
and nobody notices it getting worse, or fix half its rows and get no credit for it. This reads the
report.json of an earlier run and says what moved.
"""
import json


def read_baseline(path):
    """The summary from an earlier report.json, or None when there is nothing usable there."""
    try:
        with open(path, encoding="utf-8") as f:
            summary = json.load(f)["summary"]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
        return None
    return summary if isinstance(summary, dict) and "errors" in summary else None


def mismatch(before, after):
    """A message when the two runs are not comparable, else None.

    Nothing tied a baseline to the run it came from, so pointing --baseline at the wrong
    folder produced a confident diff between two unrelated datasets: every rule the new file
    broke was reported as "newly broken", and --fail-on-worse failed the build on it.

    Only the rules are checked, not the file name. A daily pipeline writes orders-2026-12-01
    and orders-2026-12-02, and comparing those is the whole point. Two runs under the same
    rules are comparable whatever the files were called; two runs under different rules are
    not, whatever they were called.
    """
    was, now = before.get("rules"), after.get("rules")
    if was and now and was != now:
        return f"baseline was checked with different rules ({was}, not {now})"
    return None


def _rules(summary):
    """The rules that produced errors. Falls back to by_rule for a report written before
    error_rules existed, which counted warnings in with the errors."""
    found = summary.get("error_rules")
    return found if found is not None else summary.get("by_rule", {})


def compare_runs(before, after):
    """What changed between two runs of the same rules."""
    was, now = _rules(before), _rules(after)
    new_rules = {rule: count for rule, count in now.items() if rule not in was}
    fixed_rules = sorted(rule for rule in was if rule not in now)
    errors = (before.get("errors", 0), after.get("errors", 0))
    status = (before.get("status", "?"), after.get("status", "?"))
    return {
        "status": status,
        "errors": errors,
        "warnings": (before.get("warnings", 0), after.get("warnings", 0)),
        "row_pass_rate": (before.get("row_pass_rate"), after.get("row_pass_rate")),
        "new_rules": new_rules,
        "fixed_rules": fixed_rules,
        # More errors, a rule broken that was clean before, or a run that used to pass.
        # Warnings are deliberately not here. --fail-on-warning is the flag for caring about
        # warnings, and folding them in meant --fail-on-worse stopped a build over a new
        # warning on a run that passed, with no way to ask for one without the other.
        "worse": errors[1] > errors[0]
        or bool(new_rules)
        or (status[0] == "PASS" and status[1] == "FAIL"),
    }


def _moved(name, pair):
    """Nothing to say when it did not move, or when one side never recorded it.

    An older report has no row_pass_rate, and formatting a missing value put the line
    "row pass rate None% to 98.5%" in front of whoever ran it.
    """
    if pair[0] is None or pair[1] is None or pair[0] == pair[1]:
        return None
    return f"{name} {pair[0]} to {pair[1]}"


def describe(diff):
    """One line for the console: what got better, what got worse."""
    parts = [
        part
        for part in (
            _moved("errors", diff["errors"]),
            _moved("warnings", diff["warnings"]),
            _moved("row pass rate",
                   tuple(None if v is None else f"{v}%" for v in diff["row_pass_rate"])),
        )
        if part
    ]
    if diff["fixed_rules"]:
        parts.append("no longer broken: " + ", ".join(diff["fixed_rules"]))
    if diff["new_rules"]:
        parts.append(
            "newly broken: "
            + ", ".join(f"{rule} ({count})" for rule, count in sorted(diff["new_rules"].items()))
        )
    return "Compared with the baseline: " + ("; ".join(parts) if parts else "no change") + "."
