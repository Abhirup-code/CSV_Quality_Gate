"""Core checks. Row numbers are CSV line numbers (header is line 1)."""
import csv
import datetime as dt
import math
import operator
import re

OPERATORS = {"<": operator.lt, "<=": operator.le, "==": operator.eq,
             "!=": operator.ne, ">": operator.gt, ">=": operator.ge}


def read_csv(path, delimiter=","):
    """Return (header, rows) where rows is a list of (line_number, cells)."""
    # utf-8-sig drops the invisible byte-order mark Excel puts at the start of "CSV UTF-8" files,
    # which would otherwise become part of the first column's name.
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f, delimiter=delimiter)
        header = next(reader, [])
        rows = [(n, cells) for n, cells in enumerate(reader, start=2) if cells]
    return [h.strip() for h in header], rows


def null_set(spec, dataset=None):
    """The placeholders that stand for "no value" in a column: its own list, or the dataset default.

    Compared after stripping and lowercasing, so "N/A", "n/a", and " NA " all count.
    """
    values = spec.get("null_values", (dataset or {}).get("null_values", ()))
    return frozenset(str(v).strip().lower() for v in values if str(v).strip())


def is_blank(value, nulls=()):
    """True when a cell holds nothing, or a placeholder that stands for nothing."""
    text = value.strip()
    return not text or text.lower() in nulls


# int() and float() accept Python source syntax and every Unicode digit, which is more than a
# CSV cell is allowed to be. "1_000" parsed as 1000, the full-width "１２３" as 123 and the
# Arabic-Indic "٤٢" as 42, so all three passed a type check, satisfied min and max, and were
# written into passed.csv as clean data. Anything downstream that is not Python then fails on
# them, which is the opposite of what a quality gate is for.
INTEGER = re.compile(r"[+-]?[0-9]+")
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def parse_value(text, col_type, fmt=None):
    """Convert text to its type, or raise ValueError."""
    if col_type == "int":
        if not INTEGER.fullmatch(text):
            raise ValueError("not an integer")
        return int(text)
    if col_type == "float":
        if not DECIMAL.fullmatch(text):
            raise ValueError("not a number")
        value = float(text)
        if math.isnan(value) or math.isinf(value):
            raise ValueError("not a finite number")
        return value
    if col_type == "date":
        # The whole moment, not .date(). A format carrying a time used to have that time
        # thrown away, so a max of "2026-01-01 12:00" accepted "2026-01-01 18:00": both
        # became the bare date, and 18:00 was not after 12:00. A date-only format lands on
        # midnight, so plain dates compare exactly as they did.
        return dt.datetime.strptime(text, fmt or "%Y-%m-%d")
    return text


def _bound(spec, key, col_type):
    """The min or max to compare with, as a number or a moment. "today" means the day of the run.

    "today" spans the whole day: as a minimum it is the first instant of it, as a maximum the
    last. For a date-only column that is the same answer either way, but a column whose format
    carries a time needs 14:00 today to be inside "max": "today", not six hours past it.
    """
    if key not in spec:
        return None
    if col_type != "date":
        return spec[key]
    if spec[key] == "today":
        edge = dt.time.min if key == "min" else dt.time.max
        return dt.datetime.combine(dt.date.today(), edge)
    return parse_value(str(spec[key]), "date", spec.get("format"))


def column_limits(spec):
    """The parts of a column's rules that do not change from one row to the next.

    These were worked out again for every cell: the min and max re-parsed from the rules on
    each one, and "allowed" rebuilt as a fresh list of strings. The dates mattered more than
    the arithmetic. A "max": "today" column asked the clock once per cell, so a run that
    crossed midnight checked its first rows against one date and its last rows against
    another, and a file could fail on values that were in range when the run started.
    """
    col_type = spec.get("type", "string")
    return {
        "type": col_type,
        "min": _bound(spec, "min", col_type),
        "max": _bound(spec, "max", col_type),
        "allowed": None if "allowed" not in spec else frozenset(str(a) for a in spec["allowed"]),
    }


def check_cell(raw, spec, nulls=(), limits=None):
    """Return a list of (rule, message) problems for one cell."""
    value = raw.strip()
    if is_blank(value, nulls):
        if not spec.get("required"):
            return []
        stands_for = f" ('{value}' stands for no value)" if value else ""
        return [("required", f"value is missing{stands_for}")]

    limits = column_limits(spec) if limits is None else limits
    col_type = limits["type"]
    try:
        parsed = parse_value(value, col_type, spec.get("format"))
    except ValueError:
        return [("type", f"'{value}' is not a valid {col_type}")]

    problems = []
    if col_type in {"int", "float", "date"}:
        low, high = limits["min"], limits["max"]
        if low is not None and parsed < low:
            problems.append(("min", f"{value} is {'before' if col_type == 'date' else 'below'} "
                                    f"the minimum of {spec['min']}"))
        if high is not None and parsed > high:
            problems.append(("max", f"{value} is {'after' if col_type == 'date' else 'above'} "
                                    f"the maximum of {spec['max']}"))
    if limits["allowed"] is not None and value not in limits["allowed"]:
        problems.append(("allowed", f"'{value}' is not one of {spec['allowed']}"))
    if "pattern" in spec and not re.fullmatch(spec["pattern"], value):
        problems.append(("pattern", f"'{value}' does not match the required pattern"))
    if "max_length" in spec and len(value) > spec["max_length"]:
        problems.append(("max_length", f"length {len(value)} exceeds {spec['max_length']}"))
    return problems


def _repeated(header):
    """Header names that appear more than once, with the positions they appear at."""
    places = {}
    for position, name in enumerate(header):
        places.setdefault(name, []).append(position)
    return {name: at for name, at in places.items() if len(at) > 1}


def _issue(row, column, rule, value, message, severity):
    return {"row": row, "column": column, "rule": rule, "value": value,
            "message": message, "severity": severity}


def run_checks(header, rows, rules):
    """Run every rule and return a list of issue dicts."""
    issues = []
    columns = rules["columns"]
    dataset = rules.get("dataset", {})

    index = {name: i for i, name in enumerate(header)}
    nulls = {name: null_set(spec, dataset) for name, spec in columns.items()}
    # Worked out once for the whole run, not once per cell. "today" in particular has to be
    # one date for the file, or a run that crosses midnight judges its rows by two of them.
    limits = {name: column_limits(spec) for name, spec in columns.items()}
    for name in columns:
        if name not in index:
            issues.append(_issue(None, name, "missing_column", None,
                                 f"column '{name}' is not in the file", "error"))

    # A repeated header name silently collapsed to its last column, so every rule for that name
    # was checked against one column and the earlier ones were never looked at. A gate that
    # reports PASS while skipping a column is worse than one that refuses to run.
    for name, places in _repeated(header).items():
        if name in columns:
            issues.append(_issue(None, name, "duplicate_column", len(places),
                                 f"column '{name}' appears {len(places)} times (columns "
                                 f"{', '.join(str(p + 1) for p in places)}); "
                                 f"rename them so each one can be checked", "error"))

    if "min_rows" in dataset and len(rows) < dataset["min_rows"]:
        issues.append(_issue(None, None, "min_rows", len(rows),
                             f"file has {len(rows)} rows, expected at least {dataset['min_rows']}",
                             "error"))

    seen_unique = {name: {} for name, s in columns.items() if s.get("unique")}
    blanks = {name: 0 for name, s in columns.items() if "max_blank_rate" in s and name in index}
    well_formed = 0
    seen_rows = {}

    for line, cells in rows:
        if len(cells) != len(header):
            issues.append(_issue(line, None, "column_count", len(cells),
                                 f"row has {len(cells)} fields, expected {len(header)}", "error"))
            continue
        well_formed += 1
        for name in blanks:
            if is_blank(cells[index[name]], nulls[name]):
                blanks[name] += 1

        for name, spec in columns.items():
            if name not in index:
                continue
            raw = cells[index[name]]
            severity = spec.get("severity", "error")
            for rule, message in check_cell(raw, spec, nulls[name], limits[name]):
                issues.append(_issue(line, name, rule, raw.strip(), message, severity))
            value = raw.strip()
            if name in seen_unique and not is_blank(value, nulls[name]):
                first = seen_unique[name].get(value)
                if first is None:
                    seen_unique[name][value] = line
                else:
                    issues.append(_issue(line, name, "unique", value,
                                         f"'{value}' already appears on line {first}", severity))

        for item in dataset.get("compare", []):
            problem = compare_cells(cells, index, columns, item, nulls)
            if problem:
                issues.append(_issue(line, item["left"], "compare", cells[index[item["left"]]].strip(),
                                     problem, item.get("severity", "error")))

        if dataset.get("no_duplicate_rows"):
            key = tuple(c.strip() for c in cells)
            first = seen_rows.get(key)
            if first is None:
                seen_rows[key] = line
            else:
                issues.append(_issue(line, None, "duplicate_row", None,
                                     f"row is identical to line {first}", "error"))

    for name, count in blanks.items():
        limit = columns[name]["max_blank_rate"]
        if well_formed and 100 * count > limit * well_formed:
            rate = round(100 * count / well_formed, 1)
            issues.append(_issue(None, name, "max_blank_rate", rate,
                                 f"{rate}% of values are blank ({count} of {well_formed}), "
                                 f"more than the allowed {limit}%", columns[name].get("severity", "error")))
    return issues


def compare_cells(cells, index, columns, item, nulls=None):
    """A message if the row breaks a comparison like ship_date >= order_date, else None.

    A blank or unreadable value is skipped here: the column's own rules report it.
    """
    nulls = nulls or {}
    left, right = item["left"], item["right"]
    if left not in index or right not in index:
        return None
    raw_left, raw_right = cells[index[left]].strip(), cells[index[right]].strip()
    if is_blank(raw_left, nulls.get(left, ())) or is_blank(raw_right, nulls.get(right, ())):
        return None
    try:
        a = parse_value(raw_left, columns[left].get("type", "string"), columns[left].get("format"))
        b = parse_value(raw_right, columns[right].get("type", "string"), columns[right].get("format"))
    except ValueError:
        return None
    if OPERATORS[item["op"]](a, b):
        return None
    return f"{left} {raw_left} is not {item['op']} {right} {raw_right}"
