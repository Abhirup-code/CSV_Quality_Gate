import csv

import pytest

from qualitygate.checks import read_csv, run_checks
from qualitygate.quarantine import write_quarantine

RULES = {"columns": {"id": {"type": "int", "required": True}, "qty": {"type": "int", "required": True}}}


def run(tmp_path, text):
    path = tmp_path / "data.csv"
    path.write_text(text, encoding="utf-8")
    header, rows = read_csv(path)
    issues = run_checks(header, rows, RULES)
    write_quarantine(tmp_path / "q", header, rows, issues)
    with open(tmp_path / "q" / "failed.csv", newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def test_every_row_has_as_many_fields_as_the_header(tmp_path):
    rows = run(tmp_path, "id,qty\n1,5\n2,7,extra\n3\n4,x\n")
    widths = {len(r) for r in rows}
    assert len(widths) == 1, f"failed.csv is ragged: {widths}"


def test_a_row_with_fields_to_spare_keeps_them_in_a_named_column(tmp_path):
    rows = run(tmp_path, "id,qty\n2,7,extra\n")
    assert rows[0] == ["_line", "_errors", "id", "qty", "_extra_1"]
    assert rows[1][2:] == ["2", "7", "extra"]


def test_a_short_row_is_padded_rather_than_shifted(tmp_path):
    rows = run(tmp_path, "id,qty\n9\n")
    assert rows[0] == ["_line", "_errors", "id", "qty"]
    assert rows[1][0] == "2"
    assert rows[1][2:] == ["9", ""]


def test_the_header_gains_nothing_when_no_row_overflows(tmp_path):
    rows = run(tmp_path, "id,qty\n1,x\n")
    assert rows[0] == ["_line", "_errors", "id", "qty"]


def test_a_reader_lines_the_columns_up_with_their_names(tmp_path):
    pd = pytest.importorskip("pandas")
    run(tmp_path, "id,qty\n2,7,extra\n")
    frame = pd.read_csv(tmp_path / "q" / "failed.csv")
    assert list(frame.columns) == ["_line", "_errors", "id", "qty", "_extra_1"]
    assert frame.loc[0, "_line"] == 2
    assert frame.loc[0, "id"] == 2
    assert frame.loc[0, "qty"] == 7
