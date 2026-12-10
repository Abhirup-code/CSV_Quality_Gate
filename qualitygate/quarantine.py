"""Split a checked file into rows that passed and rows that failed, so a pipeline can load the good
rows and hold the bad ones back for review."""
import csv
from pathlib import Path


def split_rows(rows, issues):
    """(passed, failed) where failed rows carry a summary of their errors. Warnings do not fail a row."""
    problems = {}
    for issue in issues:
        if issue["severity"] == "error" and issue["row"] is not None:
            where = f"{issue['column']}: " if issue["column"] else ""
            problems.setdefault(issue["row"], []).append(where + issue["message"])
    passed = [cells for line, cells in rows if line not in problems]
    failed = [(line, cells, "; ".join(problems[line])) for line, cells in rows if line in problems]
    return passed, failed


def write_quarantine(folder, header, rows, issues, delimiter=","):
    """Write passed.csv and failed.csv into folder and return (passed count, failed count)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    passed, failed = split_rows(rows, issues)
    with open(folder / "passed.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerow(header)
        writer.writerows(passed)
    # A row with the wrong number of fields is exactly the kind of row that lands here, and
    # writing it as it came left failed.csv ragged: a header of 4 fields above a row of 5.
    # Nothing refuses to read that. pandas takes the first field as the index and shifts every
    # column one to the left, so the reasons column fills with line numbers and the last column
    # of data is dropped, quietly. Every row is padded to one width instead, and a row with
    # fields to spare gets named _extra_1, _extra_2 and so on, which loses nothing.
    spare = max((len(cells) - len(header) for _, cells, _ in failed), default=0)
    columns = ["_line", "_errors", *header, *(f"_extra_{n}" for n in range(1, spare + 1))]
    width = len(columns) - 2
    with open(folder / "failed.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerow(columns)
        for line, cells, errors in failed:
            writer.writerow([line, errors, *cells, *[""] * (width - len(cells))])
    return len(passed), len(failed)
