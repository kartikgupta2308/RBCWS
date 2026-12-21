import os
from threading import Thread

from werkzeug.serving import make_server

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

    case = {
        "requirement_key": "DEMO-1",
        "title": "Sign in and view the board",
        "steps": [
            {"action": "goto", "value": "/login"},
            {"action": "fill", "selector": "#username", "value": "$DEMO_USERNAME"},
            {"action": "fill", "selector": "#password", "value": "$DEMO_PASSWORD"},
            {"action": "click", "selector": "#login-submit"},
            {"action": "expect_text", "selector": "h1", "value": "Your task board"},
        ],
    }

    try:
        result = run_case(case, "Verify that a user can sign in.")
    finally:
        server.shutdown()
        thread.join(timeout=5)

    assert result["status"] == "PASSED"
    assert [step["status"] for step in result["steps"]] == ["PASSED"] * 5
    assert "redacted" in result["steps"][2]["actual_result"]

    report_path = write_html_report([result], tmp_path / "report.html")
    report = report_path.read_text(encoding="utf-8")
    assert "Verify that a user can sign in." in report
    assert "The element contains &#x27;Your task board&#x27;." in report
    assert "Your task board" in report
    assert "Input filled successfully; entered value redacted." in report
