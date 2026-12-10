"""A JUnit file that no CI system can parse is no use, and dirty data is the input here."""
import xml.etree.ElementTree as ET

import pytest

from qualitygate.checks import read_csv, run_checks
from qualitygate.report import summarize, to_junit, to_junit_files
from qualitygate.rules import validate_rules


def build(tmp_path, text, rules):
    path = tmp_path / "data.csv"
    path.write_text(text, encoding="utf-8")
    header, rows = read_csv(path)
    rules = validate_rules(rules)
    issues = run_checks(header, rows, rules)
    return summarize(issues, len(rows)), issues, rules["columns"]


@pytest.mark.parametrize("char", ["\x00", "\x0b", "\x0c", "\x1f", "\x7f", "\x08"])
def test_a_control_character_in_a_value_still_parses(tmp_path, char):
    args = build(tmp_path, f"id,note\n1,bad{char}value\n", {"columns": {"note": {"pattern": "[a-z]+"}}})
    ET.fromstring(to_junit(*args))


def test_a_control_character_in_a_column_name_still_parses(tmp_path):
    args = build(tmp_path, "id,no\x0bte\n1,x\n", {"columns": {"no\x0bte": {"type": "int"}}})
    ET.fromstring(to_junit(*args))


def test_the_character_is_shown_rather_than_dropped(tmp_path):
    args = build(tmp_path, "id,note\n1,bad\x0bvalue\n", {"columns": {"note": {"pattern": "[a-z]+"}}})
    xml = to_junit(*args)
    assert "\x0b" not in xml
    assert "bad\\x0bvalue" in xml


def test_several_files_parse_too(tmp_path):
    summary, issues, columns = build(tmp_path, "id,note\n1,bad\x1fvalue\n",
                                     {"columns": {"note": {"pattern": "[a-z]+"}}})
    ET.fromstring(to_junit_files([(summary, issues), (summary, issues)], columns))


def test_tabs_and_newlines_are_left_alone(tmp_path):
    args = build(tmp_path, 'id,note\n1,"a\tb"\n', {"columns": {"note": {"pattern": "[a-z]+"}}})
    xml = to_junit(*args)
    ET.fromstring(xml)
    assert "\\x09" not in xml
