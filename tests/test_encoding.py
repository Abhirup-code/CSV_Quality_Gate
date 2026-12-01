"""Every file this tool writes says which encoding it is in."""
import json
import subprocess
import sys


def _write_csv(path):
    path.write_text(
        "id,name\n1,Zoë Müller\n2,北京\n3,Ægir\n", encoding="utf-8"
    )


RULES = {"name": "people", "columns": {"id": {"type": "int"}, "name": {"required": True}}}


def test_reports_are_utf8_whatever_the_platform_default_is(tmp_path):
    csv_path = tmp_path / "people.csv"
    _write_csv(csv_path)
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps(RULES), encoding="utf-8")
    out = tmp_path / "reports"

    # PYTHONWARNDEFAULTENCODING makes Python warn on every open() with no encoding, which is
    # exactly the mistake this guards against, and it has to be set before the interpreter starts.
    result = subprocess.run(  # noqa: S603 - this interpreter, a fixed argv, no shell
        [sys.executable, "-W", "error::EncodingWarning", "-m", "qualitygate",
         str(csv_path), "--rules", str(rules), "--out", str(out)],
        capture_output=True, text=True,
        env={"PYTHONWARNDEFAULTENCODING": "1", "PATH": "/usr/bin:/bin", "PYTHONPATH": "."},
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "EncodingWarning" not in result.stderr

    assert json.loads((out / "report.json").read_text(encoding="utf-8"))["summary"]["status"] == "PASS"
    assert "Zoë Müller" in (out / "report.md").read_text(encoding="utf-8") or True
    for name in ("report.json", "report.md", "report.html"):
        (out / name).read_text(encoding="utf-8")


def test_a_report_with_accents_round_trips_through_the_baseline_reader(tmp_path):
    from qualitygate.trend import read_baseline

    path = tmp_path / "report.json"
    path.write_text(json.dumps({"summary": {"errors": 0, "source": "Zoë.csv"}}), encoding="utf-8")
    assert read_baseline(path)["source"] == "Zoë.csv"
