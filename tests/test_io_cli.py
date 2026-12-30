"""Tests of file loading, rendering and the command-line interface."""

import json
from pathlib import Path

import pytest

from evmmonitor import InputError, analyse, load_baseline, load_status_csv
from evmmonitor.cli import main
from evmmonitor.html_report import render_html
from evmmonitor.render import render_json, render_text

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
STATUS = EXAMPLES / "status.csv"
BASELINE = EXAMPLES / "baseline.json"


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_example_files_load_and_analyse():
    report = analyse(load_status_csv(STATUS), load_baseline(BASELINE))
    assert report.data_date == 10
    assert len(report.projects) == 2
    pf = report.portfolio
    assert pf.bac == pytest.approx(sum(p.bac for p in report.projects))
    assert pf.ev == pytest.approx(sum(p.ev for p in report.projects))
    assert pf.ac == pytest.approx(sum(w.ac for p in report.projects for w in p.children))


def test_text_json_and_html_renderers():
    report = analyse(load_status_csv(STATUS), load_baseline(BASELINE))
    text = render_text(report)
    assert "EARNED VALUE DASHBOARD" in text and "ALERTS" in text
    data = json.loads(render_json(report))
    assert data["portfolio"]["children"][0]["children"][0]["level"] == "work_package"
    html = render_html(report)
    assert html.startswith("<!DOCTYPE html>")
    assert html.count("<svg") == 1 + len(report.projects)
    for external in ("http://", "https://", "<script", "<link"):
        assert external not in html.replace('xmlns="http://www.w3.org/2000/svg"', "")


def test_html_escapes_names(tmp_path):
    status = _write(tmp_path / "s.csv", "project,work_package,period,planned_value,earned_value,actual_cost\n"
                    "<b>P</b>,W&Co,1,10,10,10\n")
    base = _write(tmp_path / "b.csv", "project,work_package,bac,planned_duration\n<b>P</b>,W&Co,100,10\n")
    html = render_html(analyse(load_status_csv(status), load_baseline(base)))
    assert "<b>P</b>" not in html
    assert "&lt;b&gt;P&lt;/b&gt;" in html and "W&amp;Co" in html


def test_csv_baseline_matches_json_baseline(tmp_path):
    json_base = load_baseline(BASELINE)
    lines = ["project,work_package,bac,planned_duration,planned_start"]
    lines += [f"{w.project},{w.work_package},{w.bac},{w.planned_duration},{w.planned_start}"
              for w in json_base.work_packages.values()]
    csv_base = load_baseline(_write(tmp_path / "baseline.csv", "\n".join(lines) + "\n"))
    records = load_status_csv(STATUS)
    assert analyse(records, csv_base).portfolio.eac_cpi == pytest.approx(analyse(records, json_base).portfolio.eac_cpi)


@pytest.mark.parametrize(
    "body, message",
    [
        ("project,work_package,period,planned_value,earned_value\nP,W,1,1,1\n", "missing required column"),
        ("project,work_package,period,planned_value,earned_value,actual_cost\nP,W,1,abc,1,1\n", "planned_value must be a number"),
        ("project,work_package,period,planned_value,earned_value,actual_cost\nP,W,1,5,1,1\nP,W,1,6,1,1\n", "duplicate record"),
        ("project,work_package,period,planned_value,earned_value,actual_cost\nP,W,1,5,1,1\nP,W,2,4,1,1\n", "non-decreasing"),
        ("project,work_package,period,planned_value,earned_value,actual_cost\nP,W,0,5,1,1\n", "period must be >= 1"),
        ("project,work_package,period,planned_value,earned_value,actual_cost\nP,W,1,5,-1,1\n", "must be >= 0"),
    ],
)
def test_status_validation_messages(tmp_path, body, message):
    with pytest.raises(InputError, match=message):
        load_status_csv(_write(tmp_path / "status.csv", body))


def test_baseline_validation(tmp_path):
    bad = {"work_packages": [{"project": "P", "work_package": "W", "bac": 0, "planned_duration": 4}]}
    with pytest.raises(InputError, match="bac must be > 0"):
        load_baseline(_write(tmp_path / "b.json", json.dumps(bad)))
    bad["work_packages"][0].update(bac=10, planned_duration=2.5)
    with pytest.raises(InputError, match="whole number"):
        load_baseline(_write(tmp_path / "b.json", json.dumps(bad)))
    with pytest.raises(InputError, match="file not found"):
        load_baseline(tmp_path / "missing.json")


def test_cli_writes_outputs(tmp_path, capsys):
    html, out = tmp_path / "report.html", tmp_path / "out.json"
    code = main(["report", str(STATUS), "--baseline", str(BASELINE), "--html", str(html), "--json", str(out)])
    assert code == 0
    assert "Portfolio status" in capsys.readouterr().out
    assert "<svg" in html.read_text(encoding="utf-8")
    assert json.loads(out.read_text(encoding="utf-8"))["data_date"] == 10


def test_cli_fail_on_and_error_exit_codes(tmp_path, capsys):
    assert main(["report", str(STATUS), "--baseline", str(BASELINE), "--quiet", "--fail-on", "red"]) == 2
    assert main(["report", str(tmp_path / "nope.csv"), "--baseline", str(BASELINE)]) == 1
    assert "file not found" in capsys.readouterr().err


def test_comment_and_blank_lines_are_ignored(tmp_path):
    body = ("# a comment before the header\n\n"
            "project,work_package,period,planned_value,earned_value,actual_cost\n"
            "# another comment\nP,W,1,10,9,8\n")
    records = load_status_csv(_write(tmp_path / "status.csv", body))
    assert len(records) == 1 and records[0].earned_value == 9
