import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import Page
from werkzeug.serving import make_server

from automation import runner
from app import create_app
from automation.report import write_html_report
from automation.runner import run_case


def test_browser_execution_is_written_with_step_results(tmp_path, monkeypatch):
    username = os.getenv("DEMO_USERNAME", "demo")
    password = os.getenv("DEMO_PASSWORD", "demo123")
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "report-test-key",
            "DEMO_USERNAME": username,
            "DEMO_PASSWORD": password,
        }
    )
    server = make_server("127.0.0.1", 0, app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv(
        "WEB_BASE_URL", f"http://127.0.0.1:{server.server_port}"
    )
    wait_durations = []

    def record_wait(_page, timeout):
        wait_durations.append(timeout)

    monkeypatch.setattr(Page, "wait_for_timeout", record_wait)

    case = {
        "requirement_key": "DEMO-1",
        "title": "Sign in and view the board",
        "steps": [
            {"action": "goto", "value": "/v1/getAllProducts"},
            {"action": "expect_text", "selector": "body", "value": "200 ok"},
            {"action": "goto", "value": "/login"},
            {"action": "fill", "selector": "#username", "value": "$DEMO_USERNAME"},
            {"action": "fill", "selector": "#password", "value": "$DEMO_PASSWORD"},
            {"action": "click", "selector": "#login-submit"},
            {"action": "expect_text", "selector": "h1", "value": "Your task board"},
            {
                "action": "expect_text",
                "selector": "#welcome-message",
                "value": "Signed in as $DEMO_USERNAME",
            },
        ],
    }

    try:
        result = run_case(case, "Verify that a user can sign in.")
    finally:
        server.shutdown()
        thread.join(timeout=5)

    assert result["status"] == "PASSED"
    assert [step["status"] for step in result["steps"]] == ["PASSED"] * 8
    assert wait_durations == [2000] * (len(case["steps"]) - 1)
    assert "redacted" in result["steps"][4]["actual_result"]

    report_path = write_html_report([result], tmp_path / "report.html")
    report = report_path.read_text(encoding="utf-8")
    assert "Verify that a user can sign in." in report
    assert "The element contains &#x27;Your task board&#x27;." in report
    assert "Your task board" in report
    assert "Input filled successfully; entered value redacted." in report


def test_failure_screenshot_is_saved_and_diagnosed(tmp_path, monkeypatch):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "failure-test-key",
            "DEMO_USERNAME": "tester",
            "DEMO_PASSWORD": "safe-test-password",
        }
    )
    server = make_server("127.0.0.1", 0, app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("WEB_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("PLAYWRIGHT_HEADLESS", "true")
    monkeypatch.setenv("PLAYWRIGHT_DIAGNOSE_FAILURES", "true")
    monkeypatch.setattr(Page, "wait_for_timeout", lambda _page, _timeout: None)
    diagnosis_calls = []

    def fake_diagnose_failure(*args):
        diagnosis_calls.append(args)
        return "TEST_CASE_ISSUE: the expected heading does not match the page."

    monkeypatch.setattr(runner, "diagnose_failure", fake_diagnose_failure)
    case = {
        "requirement_key": "DEMO-2",
        "title": "Detect an incorrect heading expectation",
        "steps": [
            {"action": "goto", "value": "/login"},
            {"action": "expect_text", "selector": "h1", "value": "Wrong heading"},
        ],
    }

    run_dir = tmp_path / "results" / "20261222-140000-123456"
    try:
        result = run_case(case, screenshot_dir=run_dir / "screenshots")
    finally:
        server.shutdown()
        thread.join(timeout=5)

    failed_step = result["steps"][1]
    screenshot_path = Path(failed_step["screenshot_path"])
    assert result["status"] == "FAILED"
    assert screenshot_path.is_file()
    assert screenshot_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert failed_step["diagnosis"].startswith("TEST_CASE_ISSUE")
    assert len(diagnosis_calls) == 1

    report_path = write_html_report(
        [result], run_dir / "html" / "failure-report.html"
    )
    report = report_path.read_text(encoding="utf-8")
    assert "Failure screenshot" in report
    expected_link = f'../screenshots/{screenshot_path.name}'
    assert f'href="{expected_link}"' in report
    assert report.count("Failure screenshot") == 1
    assert "TEST_CASE_ISSUE" in report
