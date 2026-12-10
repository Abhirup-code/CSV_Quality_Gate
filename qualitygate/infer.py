"""Draft a rules file from a CSV that is known to be good.

The draft is a starting point to review, not a final answer. It is deliberately loose where a
guess could be wrong: numbers only get "min": 0 when no value is negative (no maximum is
guessed), and a column only gets an "allowed" list when it has a few values that repeat.
"""
from .checks import is_blank, parse_value

DATE_FORMAT = "%Y-%m-%d"
MAX_ALLOWED_VALUES = 10
# Placeholders that are never a real value, whatever the column holds. The checker has
# understood these since null_values was added; infer did not, so it read them as ordinary
# strings and wrote rules that made them legitimate: a column of NULLs came out "required",
# and a small set of them came out as an "allowed" list with NULL in it. The file then passed
# its own inferred rules while being entirely empty.
#
# Deliberately short. "-", "?" and "unknown" are left out because each is a real value in some
# dataset, and a rules file that quietly discards real data is worse than one that is too
# literal. The draft is meant to be reviewed either way.
COMMON_NULLS = ("NULL", "N/A", "NA", "NONE", "NIL")


def _all_parse(values, col_type, fmt=None):
    try:
        return [parse_value(v, col_type, fmt) for v in values]
    except ValueError:
        return None


def found_nulls(rows):
    """Which of the known placeholders actually appear in this file, in the order listed."""
    seen = {str(c).strip().lower() for cells in rows for c in cells}
    return [n for n in COMMON_NULLS if n.lower() in seen]


def infer_column(values, nulls=()):
    """Rules for one column, from its raw cell values."""
    present = [v.strip() for v in values if not is_blank(v, nulls)]
    spec = {"type": "string"}
    parsed = None
    if present:
        for col_type, fmt in (("int", None), ("float", None), ("date", DATE_FORMAT)):
            parsed = _all_parse(present, col_type, fmt)
            if parsed is not None:
                spec["type"] = col_type
                if fmt:
                    spec["format"] = fmt
                break

    if values and len(present) == len(values):
        spec["required"] = True
    distinct = set(present)
    if len(present) >= 2 and len(distinct) == len(present) and spec["type"] in {"int", "string"}:
        spec["unique"] = True
    if spec["type"] in {"int", "float"} and parsed and min(parsed) >= 0:
        spec["min"] = 0
    if spec["type"] == "string" and 2 <= len(distinct) <= MAX_ALLOWED_VALUES and len(present) >= 2 * len(distinct):
        spec["allowed"] = sorted(distinct)
    return spec


class InferError(ValueError):
    """Raised when no rules can be drafted from the given file."""


def _repeated(header):
    places = {}
    for position, name in enumerate(header):
        places.setdefault(name, []).append(position + 1)
    return {name: at for name, at in places.items() if len(at) > 1}


def infer_rules(header, rows, name="inferred"):
    """A rules object that the given file passes, built only from well-formed rows.

    That promise is the whole point, so a file that cannot keep it is refused rather than
    answered with rules that look fine and do not work.
    """
    if not header:
        raise InferError("the file has no header row, so there are no columns to describe")
    # A rules file keys its columns by name, so two columns called the same thing collapse to
    # one entry, and the checker reports duplicate_column and fails the file. Drafting rules
    # that the file they came from cannot pass is worse than saying so here.
    repeated = _repeated(header)
    if repeated:
        detail = "; ".join(f"'{n}' at columns {', '.join(str(p) for p in at)}"
                           for n, at in sorted(repeated.items()))
        raise InferError(f"the header repeats a column name ({detail}); rename them and try again")
    good = [cells for _, cells in rows if len(cells) == len(header)]
    index = {column: i for i, column in enumerate(header)}  # a repeated header name uses its last column
    placeholders = found_nulls(good)
    nulls = frozenset(n.lower() for n in placeholders)
    columns = {column: infer_column([cells[i] for cells in good], nulls)
               for column, i in index.items()}

    dataset = {}
    if placeholders:
        dataset["null_values"] = placeholders
    if good:
        dataset["min_rows"] = 1
    keys = [tuple(c.strip() for c in cells) for cells in good]
    if len(set(keys)) == len(keys):
        dataset["no_duplicate_rows"] = True
    return {"name": name, "columns": columns, "dataset": dataset}
