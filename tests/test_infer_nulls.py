"""Inference reads placeholders as missing, the way the checker does."""
from qualitygate.infer import infer_column, infer_rules


def test_a_column_of_placeholders_is_not_required():
    # It used to read NULL as an ordinary string, so a column that is entirely empty came
    # out "required": True and the file passed its own inferred rules.
    assert infer_column(["NULL", "NULL", "NULL"], {"null"}) == {"type": "string"}


def test_placeholders_do_not_become_allowed_values():
    spec = infer_column(["West", "N/A", "West", "South", "n/a", "South"], {"n/a"})
    assert spec.get("allowed") == ["South", "West"]


def test_a_column_is_only_required_when_every_row_has_a_real_value():
    assert infer_column(["a", "b", "c"], set()).get("required") is True
    assert infer_column(["a", "NULL", "c"], {"null"}).get("required") is None


def test_the_placeholders_found_are_written_into_the_rules():
    header = ["id", "region"]
    rows = [(2, ["1", "West"]), (3, ["2", "NULL"]), (4, ["3", "N/A"])]
    rules = infer_rules(header, rows)
    assert rules["dataset"]["null_values"] == ["NULL", "N/A"]


def test_a_file_with_no_placeholders_gets_no_null_values_rule():
    rules = infer_rules(["id"], [(2, ["1"]), (3, ["2"])])
    assert "null_values" not in rules["dataset"]


def test_a_number_column_full_of_placeholders_is_not_typed_from_them():
    spec = infer_column(["10", "NULL", "30"], {"null"})
    assert spec["type"] == "int"
    assert spec.get("required") is None
