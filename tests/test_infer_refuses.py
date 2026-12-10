import pytest

from qualitygate.checks import read_csv, run_checks
from qualitygate.cli import main
from qualitygate.infer import InferError, infer_rules
from qualitygate.rules import validate_rules


def test_a_repeated_header_name_is_refused():
    """Two columns of one name collapse to one rule, and the checker then fails the file."""
    with pytest.raises(InferError, match="repeats a column name"):
        infer_rules(["id", "name", "id"], [(2, ["1", "a", "2"])])


def test_the_message_names_the_column_and_where_it_sits():
    with pytest.raises(InferError, match=r"'id' at columns 1, 3"):
        infer_rules(["id", "name", "id"], [(2, ["1", "a", "2"])])


def test_rules_used_to_be_drafted_that_the_file_itself_failed(tmp_path):
    path = tmp_path / "dup.csv"
    path.write_text("id,name,id\n1,a,2\n3,b,4\n", encoding="utf-8")
    header, rows = read_csv(path)
    with pytest.raises(InferError):
        infer_rules(header, rows)
    # What it used to draft: one rule per distinct name, which run_checks reports as an error.
    drafted = {"columns": {"id": {"type": "int"}, "name": {"type": "string"}}}
    broken = [i for i in run_checks(header, rows, validate_rules(drafted)) if i["rule"] == "duplicate_column"]
    assert broken, "the old draft really did fail its own file"


def test_a_file_with_no_header_is_refused():
    with pytest.raises(InferError, match="no header row"):
        infer_rules([], [])


def test_the_command_reports_the_problem_instead_of_writing_unusable_rules(tmp_path, capsys):
    path = tmp_path / "dup.csv"
    path.write_text("id,id\n1,2\n", encoding="utf-8")
    out = tmp_path / "rules.json"
    assert main(["infer", str(path), "--out", str(out)]) == 2
    assert "repeats a column name" in capsys.readouterr().err
    assert not out.exists(), "nothing is written when the rules cannot be drafted"


def test_an_empty_file_reports_rather_than_writing_rules_that_will_not_load(tmp_path, capsys):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    assert main(["infer", str(path)]) == 2
    assert "no header row" in capsys.readouterr().err


def test_an_ordinary_file_is_still_inferred(tmp_path):
    path = tmp_path / "ok.csv"
    path.write_text("id,name\n1,a\n2,b\n", encoding="utf-8")
    header, rows = read_csv(path)
    rules = validate_rules(infer_rules(header, rows))
    assert [i for i in run_checks(header, rows, rules) if i["severity"] == "error"] == []
