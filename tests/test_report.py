import json
import sys

from automation.report import write_html_report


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
    monkeypatch.setattr(cli, "run_case", lambda case, description: result)

    assert cli.main() == 1
    report = (artifacts / "test-results.html").read_text(encoding="utf-8")
    assert "Login requirement" in report
    assert "A valid user can sign in." in report
    assert "HTTP 404" in report
