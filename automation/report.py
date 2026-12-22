import os
import re
import shutil
from datetime import datetime
from html import escape
from pathlib import Path
from xml.etree import ElementTree

RESULTS_DIR = Path("artifacts/results")
MAX_RESULT_RUNS = 10
REPORT_FILE = RESULTS_DIR / "test-results.html"
RUN_ID_PATTERN = re.compile(r"^\d{8}-\d{6}-\d{6}$")


def _text(value):
    return escape(str(value or ""))


def write_html_report(results, report_file=REPORT_FILE):
    passed_cases = sum(result["status"] == "PASSED" for result in results)
    failed_cases = sum(result["status"] == "FAILED" for result in results)
    passed_steps = sum(
        step["status"] == "PASSED"
        for result in results
        for step in result["steps"]
    )
    failed_steps = sum(
        step["status"] == "FAILED"
        for result in results
        for step in result["steps"]
    )
    not_run_steps = sum(
        step["status"] == "NOT RUN"
        for result in results
        for step in result["steps"]
    )

    case_sections = []
    for result in results:
        rows = []
        for index, step in enumerate(result["steps"], start=1):
            status_class = step["status"].lower().replace(" ", "-")
            error = (
                f'<div class="error">{_text(step["error"])}</div>'
                if step.get("error")
                else ""
            )
            screenshot = ""
            if step.get("screenshot_path"):
                screenshot_path = Path(step["screenshot_path"])
                relative_path = os.path.relpath(
                    screenshot_path, Path(report_file).parent
                ).replace(os.sep, "/")
                screenshot = (
                    f'<div><a href="{_text(relative_path)}">Failure screenshot</a></div>'
                )
            screenshot_error = (
                f'<div class="error">Screenshot failed: '
                f'{_text(step["screenshot_error"])}</div>'
                if step.get("screenshot_error")
                else ""
            )
            diagnosis = (
                f'<div class="diagnosis"><strong>Local LLM diagnosis:</strong> '
                f'{_text(step["diagnosis"])}</div>'
                if step.get("diagnosis")
                else ""
            )
            diagnosis_error = (
                f'<div class="error">LLM diagnosis unavailable: '
                f'{_text(step["diagnosis_error"])}</div>'
                if step.get("diagnosis_error")
                else ""
            )
            rows.append(
                f"""<tr>
                  <td>{index}</td>
                  <td>{_text(step["description"])}</td>
                  <td>{_text(step["expected_result"])}</td>
                  <td>{_text(step["actual_result"])}{error}{screenshot}
                    {screenshot_error}{diagnosis}{diagnosis_error}</td>
                  <td><span class="status {status_class}">{_text(step["status"])}</span></td>
                </tr>"""
            )
        status_class = result["status"].lower()
        case_sections.append(
            f"""<section class="case {status_class}">
              <header>
                <div>
                  <span class="requirement">{_text(result["requirement_key"])}</span>
                  <h2>{_text(result["title"])}</h2>
                </div>
                <span class="status {status_class}">{_text(result["status"])}</span>
              </header>
              <p class="description">{_text(result["description"])}</p>
              <p class="duration">Duration: {result["duration_seconds"]:.3f}s</p>
              <div class="table-wrap">
                <table>
                  <thead><tr>
                    <th>#</th><th>Step description</th><th>Expected result</th>
                    <th>Actual result</th><th>Status</th>
                  </tr></thead>
                  <tbody>{''.join(rows)}</tbody>
                </table>
              </div>
            </section>"""
        )

    generated_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Browser test execution report</title>
  <style>
    :root {{ font-family: Segoe UI, Arial, sans-serif; color: #172033; background: #f3f6fb; }}
    body {{ margin: 0; padding: 28px; }}
    main {{ max-width: 1200px; margin: auto; }}
    h1 {{ margin: 0 0 8px; }}
    .muted, .duration {{ color: #657187; }}
    .summary {{ display: flex; flex-wrap: wrap; gap: 12px; margin: 22px 0; }}
    .metric, .case {{ background: white; border: 1px solid #e2e8f0; border-radius: 12px; }}
    .metric {{ min-width: 130px; padding: 14px 18px; }}
    .metric strong {{ display: block; font-size: 24px; }}
    .case {{ margin: 16px 0; padding: 20px; }}
    .case.failed {{ border-left: 5px solid #c62828; }}
    .case.passed {{ border-left: 5px solid #218739; }}
    header {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }}
    h2 {{ margin: 5px 0; font-size: 20px; }}
    .requirement {{ color: #3563e9; font-size: 12px; font-weight: 700; }}
    .description {{ white-space: pre-wrap; line-height: 1.5; }}
    .duration {{ font-size: 13px; }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; min-width: 760px; }}
    th, td {{ border-top: 1px solid #e8edf4; padding: 10px; text-align: left; vertical-align: top; }}
    th {{ background: #f8faff; font-size: 13px; }}
    .status {{ display: inline-block; border-radius: 999px; padding: 4px 9px; font-size: 12px; font-weight: 700; white-space: nowrap; }}
    .status.passed {{ color: #176b2c; background: #e8f6ec; }}
    .status.failed {{ color: #a11b1b; background: #ffeded; }}
    .status.not-run {{ color: #6a5a10; background: #fff7d6; }}
    .error {{ margin-top: 6px; color: #a11b1b; white-space: pre-wrap; }}
    @media (max-width: 640px) {{ body {{ padding: 14px; }} .case {{ padding: 14px; }} }}
  </style>
</head>
<body>
  <main>
    <h1>Browser test execution report</h1>
    <p class="muted">Generated { _text(generated_at) }</p>
    <div class="summary">
      <div class="metric">Test cases<strong>{len(results)}</strong></div>
      <div class="metric">Passed cases<strong>{passed_cases}</strong></div>
      <div class="metric">Failed cases<strong>{failed_cases}</strong></div>
      <div class="metric">Passed steps<strong>{passed_steps}</strong></div>
      <div class="metric">Failed steps<strong>{failed_steps}</strong></div>
      <div class="metric">Not run<strong>{not_run_steps}</strong></div>
    </div>
    {''.join(case_sections) if case_sections else '<p>No test cases were executed.</p>'}
  </main>
</body>
</html>
"""
    report_file = Path(report_file)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(document, encoding="utf-8")
    return report_file


def write_junit_xml(results, report_file):
    failed_cases = sum(result["status"] == "FAILED" for result in results)
    total_duration = sum(float(result.get("duration_seconds", 0)) for result in results)
    suite_attributes = {
        "name": "browser tests",
        "tests": str(len(results)),
        "failures": str(failed_cases),
        "errors": "0",
        "skipped": "0",
        "time": f"{total_duration:.3f}",
    }
    root = ElementTree.Element(
        "testsuites",
        {
            "tests": suite_attributes["tests"],
            "failures": suite_attributes["failures"],
            "errors": suite_attributes["errors"],
            "time": suite_attributes["time"],
        },
    )
    suite = ElementTree.SubElement(root, "testsuite", suite_attributes)

    for result in results:
        testcase = ElementTree.SubElement(
            suite,
            "testcase",
            {
                "classname": str(result["requirement_key"]),
                "name": str(result["title"]),
                "time": f"{float(result.get('duration_seconds', 0)):.3f}",
            },
        )
        if result["status"] != "FAILED":
            continue

        failed_steps = [
            step for step in result["steps"] if step["status"] == "FAILED"
        ]
        message = next(
            (step.get("error") for step in failed_steps if step.get("error")),
            "Test case failed.",
        )
        failure = ElementTree.SubElement(
            testcase,
            "failure",
            {"type": "TestFailure", "message": str(message)},
        )
        failure.text = "\n".join(
            f"{step['description']}: {step.get('error', '')}"
            for step in failed_steps
        )

    ElementTree.indent(root, space="  ")
    report_file = Path(report_file)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    ElementTree.ElementTree(root).write(
        report_file,
        encoding="utf-8",
        xml_declaration=True,
    )
    return report_file


def create_run_id():
    return datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")


def _migrate_legacy_result_files(results_dir):
    for legacy_report in list(results_dir.glob("test-results-*.*")):
        if legacy_report.suffix not in {".html", ".xml"}:
            continue
        prefix = "test-results-"
        if not legacy_report.stem.startswith(prefix):
            continue
        run_id = legacy_report.stem[len(prefix) :]
        if not RUN_ID_PATTERN.fullmatch(run_id):
            continue

        report_type = legacy_report.suffix[1:]
        report_dir = results_dir / run_id / report_type
        report_dir.mkdir(parents=True, exist_ok=True)
        migrated_report = report_dir / f"test-results{legacy_report.suffix}"
        legacy_report.replace(migrated_report)
        if report_type == "html":
            content = migrated_report.read_text(encoding="utf-8")
            content = content.replace(
                f'href="screenshots/{legacy_report.stem}/',
                'href="../screenshots/',
            )
            migrated_report.write_text(content, encoding="utf-8")

    legacy_screenshot_root = results_dir / "screenshots"
    if not legacy_screenshot_root.is_dir():
        return

    for legacy_dir in list(legacy_screenshot_root.iterdir()):
        prefix = "test-results-"
        if not legacy_dir.is_dir() or not legacy_dir.name.startswith(prefix):
            continue
        run_id = legacy_dir.name[len(prefix) :]
        if not RUN_ID_PATTERN.fullmatch(run_id):
            continue

        screenshot_dir = results_dir / run_id / "screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        for screenshot in legacy_dir.iterdir():
            if screenshot.is_file():
                screenshot.replace(screenshot_dir / screenshot.name)
        legacy_dir.rmdir()

    if not any(legacy_screenshot_root.iterdir()):
        legacy_screenshot_root.rmdir()


def _result_run_mtime(run_dir):
    files = [path for path in run_dir.rglob("*") if path.is_file()]
    return max(
        (path.stat().st_mtime_ns for path in files),
        default=run_dir.stat().st_mtime_ns,
    )


def _prune_old_result_runs(results_dir, keep=MAX_RESULT_RUNS):
    runs = [
        path
        for path in results_dir.iterdir()
        if path.is_dir() and RUN_ID_PATTERN.fullmatch(path.name)
    ]
    newest_first = sorted(runs, key=_result_run_mtime, reverse=True)
    for old_run in newest_first[keep:]:
        shutil.rmtree(old_run)


def write_run_reports(results, results_dir=RESULTS_DIR, run_id=None):
    results_dir = Path(results_dir)
    run_id = run_id or create_run_id()
    if not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError("run_id must use the generated timestamp format.")

    _migrate_legacy_result_files(results_dir)
    run_dir = results_dir / run_id
    html_path = write_html_report(
        results, run_dir / "html" / "test-results.html"
    )
    xml_path = write_junit_xml(
        results, run_dir / "xml" / "test-results.xml"
    )
    _prune_old_result_runs(results_dir)
    return html_path, xml_path
