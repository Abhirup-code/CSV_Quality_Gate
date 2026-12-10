"""Load and validate a JSON rules file."""
import datetime as dt
import json
import re

VALID_TYPES = {"string", "int", "float", "date"}
COLUMN_KEYS = {"type", "required", "unique", "min", "max", "allowed",
               "pattern", "format", "max_length", "severity", "max_blank_rate", "null_values"}
DATASET_KEYS = {"min_rows", "no_duplicate_rows", "compare", "null_values"}
COMPARE_OPS = {"<", "<=", "==", "!=", ">", ">="}
COMPARE_KEYS = {"left", "op", "right", "severity"}
SEVERITIES = {"error", "warning"}


class RulesError(ValueError):
    """Raised when a rules file is malformed."""


def validate_rules(rules):
    if not isinstance(rules, dict):
        raise RulesError("rules file must contain a JSON object")
    columns = rules.get("columns")
    if not isinstance(columns, dict) or not columns:
        raise RulesError("rules must define a non-empty 'columns' object")

    for name, spec in columns.items():
        if not isinstance(spec, dict):
            raise RulesError(f"column '{name}': rules must be an object")
        unknown = set(spec) - COLUMN_KEYS
        if unknown:
            raise RulesError(f"column '{name}': unknown rule(s) {sorted(unknown)}")
        col_type = spec.get("type", "string")
        if col_type not in VALID_TYPES:
            raise RulesError(f"column '{name}': type must be one of {sorted(VALID_TYPES)}")
        if spec.get("severity", "error") not in SEVERITIES:
            raise RulesError(f"column '{name}': severity must be 'error' or 'warning'")
        # These are read with spec.get(name), so any non-empty value turned the rule on.
        # "required": "no" and "required": false read the same way to a person and the
        # opposite way to the checker, and the first one silently meant required.
        for flag in ("required", "unique"):
            if flag in spec and not isinstance(spec[flag], bool):
                raise RulesError(f"column '{name}': {flag} must be true or false")
        if "null_values" in spec:
            _check_null_values(f"column '{name}'", spec["null_values"])
        # A string here was never rejected and never read as one value: "allowed": "abc" became
        # the set {"a", "b", "c"}, so the cell "abc" was reported as not allowed and the cell
        # "a" sailed through. A rule that inverts itself is worse than one that refuses to load.
        if "allowed" in spec:
            if not isinstance(spec["allowed"], list) or not spec["allowed"]:
                raise RulesError(f"column '{name}': allowed must be a non-empty list of values")
        # Anything but an integer reached check_cell and met len(value) > spec["max_length"],
        # which raised TypeError part-way through the file: a stack trace instead of a report,
        # after the run had already printed progress and written nothing.
        if "max_length" in spec:
            length = spec["max_length"]
            if isinstance(length, bool) or not isinstance(length, int) or length < 0:
                raise RulesError(f"column '{name}': max_length must be a whole number of characters, 0 or more")
        if "max_blank_rate" in spec:
            rate = spec["max_blank_rate"]
            if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0 <= rate <= 100:
                raise RulesError(f"column '{name}': max_blank_rate must be a percentage from 0 to 100")
        for bound in ("min", "max"):
            if bound in spec:
                _check_bound(name, bound, spec[bound], col_type, spec.get("format"))
        if "pattern" in spec:
            try:
                re.compile(spec["pattern"])
            except re.error as exc:
                raise RulesError(f"column '{name}': bad pattern ({exc})") from exc

    dataset = rules.get("dataset", {})
    unknown = set(dataset) - DATASET_KEYS
    if unknown:
        raise RulesError(f"dataset: unknown rule(s) {sorted(unknown)}")
    if "null_values" in dataset:
        _check_null_values("dataset", dataset["null_values"])
    validate_compare(rules.get("dataset", {}).get("compare", []), columns)
    return rules


def _check_null_values(where, values):
    """null_values is a list of the placeholder strings that mean "no value", such as NULL or N/A."""
    if not isinstance(values, list):
        raise RulesError(f"{where}: null_values must be a list of strings")
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise RulesError(f"{where}: null_values must be a list of non-empty strings")


def _check_bound(name, bound, value, col_type, fmt):
    """min/max must be a number for number columns, or a date (or "today") for date columns."""
    where = f"column '{name}': {bound}"
    if col_type in {"int", "float"}:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RulesError(f"{where} must be a number")
    elif col_type == "date":
        if value == "today":
            return
        try:
            dt.datetime.strptime(str(value), fmt or "%Y-%m-%d")
        except ValueError:
            raise RulesError(f"{where} must be a date in the column's format, or \"today\"") from None
    else:
        raise RulesError(f"column '{name}': min/max need type int, float, or date")


def _kind(spec):
    col_type = spec.get("type", "string")
    return "number" if col_type in {"int", "float"} else col_type


def validate_compare(comparisons, columns):
    """Each comparison names two columns of the same kind and one of the six operators."""
    if not isinstance(comparisons, list):
        raise RulesError("dataset: 'compare' must be a list")
    for n, item in enumerate(comparisons, start=1):
        where = f"compare #{n}"
        if not isinstance(item, dict):
            raise RulesError(f"{where}: must be an object")
        unknown = set(item) - COMPARE_KEYS
        if unknown:
            raise RulesError(f"{where}: unknown key(s) {sorted(unknown)}")
        for side in ("left", "right"):
            if item.get(side) not in columns:
                raise RulesError(f"{where}: '{side}' must name a column in the rules")
        if item.get("op") not in COMPARE_OPS:
            raise RulesError(f"{where}: 'op' must be one of {sorted(COMPARE_OPS)}")
        if item.get("severity", "error") not in SEVERITIES:
            raise RulesError(f"{where}: severity must be 'error' or 'warning'")
        left, right = columns[item["left"]], columns[item["right"]]
        if _kind(left) != _kind(right):
            raise RulesError(f"{where}: '{item['left']}' and '{item['right']}' have different types")


def load_rules(path):
    try:
        with open(path, encoding="utf-8") as f:
            rules = json.load(f)
    except json.JSONDecodeError as exc:
        raise RulesError(f"rules file is not valid JSON: {exc}") from exc
    return validate_rules(rules)
