import json
import os
import sys
import time
from pathlib import Path
from xml.etree import ElementTree

from automation.report import write_html_report, write_run_reports


def test_html_report_includes_case_description_expected_actual_and_status(tmp_path):
    report_path = write_html_report(
        [
            {
                "requirement_key": "DEMO-1",
                "title": "Show task <title>",
                "description": "A task <should> appear.",
                "status": "FAILED",
                "duration_seconds": 1.25,
                "steps": [
                    {
                        "description": "Check task text",
                        "expected_result": "The element contains 'task'.",
                        "actual_result": "No matching text.",
                        "status": "FAILED",
                        "error": "Expected text was not found.",
                    }
                ],
            }
        ],
        tmp_path / "report.html",
    )

    report = report_path.read_text(encoding="utf-8")
    assert "DEMO-1" in report
    assert "A task &lt;should&gt; appear." in report
    assert "The element contains &#x27;task&#x27;." in report
    assert "No matching text." in report
    assert "FAILED" in report
    assert "Show task &lt;title&gt;" in report


def test_cli_run_writes_report_and_returns_case_status(tmp_path, monkeypatch):
    from automation import cli

    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "requirements.json").write_text(
        json.dumps(
            [
                {
                    "key": "DEMO-1",
                    "summary": "Login requirement",
                    "description": "A valid user can sign in.",
                }
            ]
        ),
        encoding="utf-8",
    )
    case = {
        "requirement_key": "DEMO-1",
        "title": "Sign in",
        "steps": [],
    }
    result = {
        "requirement_key": "DEMO-1",
        "title": "Sign in",
        "description": "Login requirement\n\nA valid user can sign in.",
        "status": "FAILED",
        "duration_seconds": 0.1,
        "steps": [
            {
                "description": "Open the login page",
                "expected_result": "The page loads.",
                "actual_result": "Not found.",
                "status": "FAILED",
                "error": "HTTP 404",
            }
        ],
    }
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["automation.cli", "run"])
    monkeypatch.setattr(cli, "load_cases", lambda: [case])
    run_id = "20261222-140000-123456"
    monkeypatch.setattr(cli, "create_run_id", lambda: run_id)
    screenshot_dirs = []

    def fake_run_case(case, description, screenshot_dir):
        screenshot_dirs.append(screenshot_dir)
        return result

    monkeypatch.setattr(cli, "run_case", fake_run_case)

    assert cli.main() == 1
    assert screenshot_dirs == [
        Path(f"artifacts/results/{run_id}/screenshots")
    ]
    run_dir = artifacts / "results" / run_id
    html_reports = list((run_dir / "html").glob("*.html"))
    xml_reports = list((run_dir / "xml").glob("*.xml"))
    assert len(html_reports) == len(xml_reports) == 1
    assert html_reports[0].name == "test-results.html"
    assert xml_reports[0].name == "test-results.xml"
    report = html_reports[0].read_text(encoding="utf-8")
    assert "Login requirement" in report
    assert "A valid user can sign in." in report
    assert "HTTP 404" in report
    xml_root = ElementTree.parse(xml_reports[0]).getroot()
    assert xml_root.attrib["tests"] == "1"
    assert xml_root.attrib["failures"] == "1"
    assert xml_root.find(".//failure").attrib["message"] == "HTTP 404"


def test_run_reports_keep_only_the_ten_newest_execution_folders(tmp_path):
    results_dir = tmp_path / "results"
    results_dir.mkdir()
    old_mtime = time.time() - 1000

    for index in range(11):
        run_id = f"20250101-000000-{index:06d}"
        run_dir = results_dir / run_id
        html_path = run_dir / "html" / "test-results.html"
        xml_path = run_dir / "xml" / "test-results.xml"
        html_path.parent.mkdir(parents=True)
        xml_path.parent.mkdir(parents=True)
        for path in (html_path, xml_path):
            path.write_text("old report", encoding="utf-8")
            timestamp = old_mtime + index
            os.utime(path, (timestamp, timestamp))
        screenshot_dir = run_dir / "screenshots"
        screenshot_dir.mkdir(parents=True)
        screenshot_path = screenshot_dir / "failure.png"
        screenshot_path.write_bytes(b"old screenshot")
        os.utime(screenshot_path, (timestamp, timestamp))

    html_path, xml_path = write_run_reports([], results_dir)

    run_dirs = [path for path in results_dir.iterdir() if path.is_dir()]
    assert len(run_dirs) == 10
    assert html_path.exists()
    assert xml_path.exists()
    assert html_path.parent.parent == xml_path.parent.parent
    assert not (results_dir / "20250101-000000-000000").exists()
    assert (
        results_dir
        / "20250101-000000-000010"
        / "screenshots"
        / "failure.png"
    ).is_file()


def test_each_run_gets_a_unique_html_and_xml_pair(tmp_path):
    first_html, first_xml = write_run_reports([], tmp_path)
    second_html, second_xml = write_run_reports([], tmp_path)

    assert first_html.parent.name == "html"
    assert first_xml.parent.name == "xml"
    assert first_html.parent.parent == first_xml.parent.parent
    assert second_html.parent.parent == second_xml.parent.parent
    assert first_html.parent.parent != second_html.parent.parent
    assert all(
        path.exists()
        for path in (first_html, first_xml, second_html, second_xml)
    )


def test_legacy_flat_reports_are_migrated_with_screenshot_links(tmp_path):
    results_dir = tmp_path / "results"
    run_id = "20250101-000000-000000"
    legacy_stem = f"test-results-{run_id}"
    results_dir.mkdir()
    legacy_html = results_dir / f"{legacy_stem}.html"
    legacy_xml = results_dir / f"{legacy_stem}.xml"
    legacy_html.write_text(
        f'<a href="screenshots/{legacy_stem}/failure.png">Failure screenshot</a>',
        encoding="utf-8",
    )
    legacy_xml.write_text("<testsuites />", encoding="utf-8")
    legacy_screenshot_dir = results_dir / "screenshots" / legacy_stem
    legacy_screenshot_dir.mkdir(parents=True)
    (legacy_screenshot_dir / "failure.png").write_bytes(b"old screenshot")

    write_run_reports([], results_dir, run_id="20260101-000000-000000")

    migrated_html = results_dir / run_id / "html" / "test-results.html"
    migrated_xml = results_dir / run_id / "xml" / "test-results.xml"
    migrated_screenshot = results_dir / run_id / "screenshots" / "failure.png"
    assert '../screenshots/failure.png' in migrated_html.read_text(encoding="utf-8")
    assert migrated_xml.is_file()
    assert migrated_screenshot.is_file()
    assert not legacy_html.exists()
    assert not legacy_xml.exists()
