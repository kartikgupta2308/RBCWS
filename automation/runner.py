import os
import re
from datetime import datetime
from pathlib import Path
from time import perf_counter
from urllib.parse import urljoin, urlparse

import requests
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from automation.ollama_client import diagnose_failure


FAILURE_SCREENSHOT_DIR = Path("artifacts/failure-screenshots")


def _base_url():
    value = os.getenv("WEB_BASE_URL", "http://127.0.0.1:8000").rstrip("/") + "/"
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("WEB_BASE_URL must be an absolute HTTP or HTTPS URL.")
    return value


def _headless_mode():
    value = os.getenv("PLAYWRIGHT_HEADLESS", "true").strip().lower()
    if value not in {"true", "false"}:
        raise ValueError("PLAYWRIGHT_HEADLESS must be 'true' or 'false'.")
    return value == "true"


def _failure_diagnosis_enabled():
    value = os.getenv("PLAYWRIGHT_DIAGNOSE_FAILURES", "false").strip().lower()
    if value not in {"true", "false"}:
        raise ValueError("PLAYWRIGHT_DIAGNOSE_FAILURES must be 'true' or 'false'.")
    return value == "true"


def _resolve_value(value):
    return value.replace("$DEMO_USERNAME", os.getenv("DEMO_USERNAME", "demo")).replace(
        "$DEMO_PASSWORD", os.getenv("DEMO_PASSWORD", "demo123")
    )


def _save_failure_screenshot(page, case, step_number, screenshot_dir):
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    safe_key = re.sub(r"[^A-Za-z0-9_-]+", "-", case["requirement_key"]).strip("-")
    safe_title = re.sub(r"[^A-Za-z0-9_-]+", "-", case["title"]).strip("-")
    timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
    filename = f"{timestamp}-{safe_key}-{safe_title}-step-{step_number:02d}.png"
    screenshot_path = screenshot_dir / filename
    page.screenshot(path=str(screenshot_path), full_page=True)
    return screenshot_path.resolve()


def _step_description(step):
    action = step["action"]
    selector = step.get("selector", "")
    if action == "goto":
        return f"Open the {step['value']} page"
    if action == "fill":
        return f"Enter test data in {selector}"
    if action == "click":
        return f"Click {selector}"
    if action == "expect_text":
        return f"Check text in {selector}"
    return f"Check visibility of {selector}"


def _expected_result(step):
    action = step["action"]
    if action == "goto":
        return f"The page at {step['value']} loads without an HTTP error."
    if action == "fill":
        return "The input accepts the configured test value."
    if action == "click":
        return "The control accepts the click."
    if action == "expect_text":
        return f"The element contains {step['value']!r}."
    return "The element is visible."


def run_case(case, description=None, screenshot_dir=None):
    base_url = _base_url()
    diagnose_failures = _failure_diagnosis_enabled()
    screenshot_dir = Path(screenshot_dir or FAILURE_SCREENSHOT_DIR)
    started = perf_counter()
    result = {
        "requirement_key": case["requirement_key"],
        "title": case["title"],
        "description": description or case["title"],
        "status": "PASSED",
        "duration_seconds": 0.0,
        "steps": [],
    }
    setup_failed = False
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=_headless_mode())
            try:
                page = browser.new_page()
                for step_index, step in enumerate(case["steps"]):
                    if step_index:
                        page.wait_for_timeout(2000)
                    action = step["action"]
                    step_result = {
                        "description": _step_description(step),
                        "expected_result": _expected_result(step),
                        "actual_result": "",
                        "status": "PASSED",
                        "error": "",
                        "screenshot_path": "",
                        "screenshot_error": "",
                        "diagnosis": "",
                        "diagnosis_error": "",
                    }
                    try:
                        if action == "goto":
                            response = page.goto(
                                urljoin(base_url, step["value"].lstrip("/"))
                            )
                            status = response.status if response else "unknown"
                            if response and response.status >= 400:
                                raise AssertionError(
                                    f"Page returned HTTP {response.status}."
                                )
                            step_result["actual_result"] = (
                                f"Loaded {page.url} (HTTP {status})."
                            )
                        elif action == "fill":
                            page.locator(step["selector"]).fill(
                                _resolve_value(step["value"])
                            )
                            step_result["actual_result"] = (
                                "Input filled successfully; entered value redacted."
                            )
                        elif action == "click":
                            page.locator(step["selector"]).click()
                            step_result["actual_result"] = "Click completed."
                        elif action == "expect_text":
                            expected = _resolve_value(step["value"])
                            actual = page.locator(step["selector"]).inner_text()
                            if expected not in actual:
                                raise AssertionError(
                                    f"Expected {expected!r}; observed {actual!r}."
                                )
                            step_result["actual_result"] = actual
                        elif action == "expect_visible":
                            visible = page.locator(step["selector"]).is_visible()
                            if not visible:
                                raise AssertionError("Element was not visible.")
                            step_result["actual_result"] = "Element is visible."
                        else:
                            raise ValueError(f"Unsupported action: {action}")
                    except (AssertionError, PlaywrightError) as exc:
                        step_result["status"] = "FAILED"
                        step_result["error"] = str(exc)
                        step_result["actual_result"] = (
                            step_result["actual_result"] or "Step did not complete."
                        )
                        result["status"] = "FAILED"
                        try:
                            screenshot_path = _save_failure_screenshot(
                                page, case, step_index + 1, screenshot_dir
                            )
                            step_result["screenshot_path"] = str(screenshot_path)
                        except (OSError, PlaywrightError) as screenshot_error:
                            step_result["screenshot_error"] = str(screenshot_error)
                        if step_result["screenshot_path"] and diagnose_failures:
                            try:
                                step_result["diagnosis"] = diagnose_failure(
                                    step_result["screenshot_path"],
                                    case["title"],
                                    case["requirement_key"],
                                    step_result["description"],
                                    step_result["expected_result"],
                                    step_result["error"],
                                )
                            except (
                                OSError,
                                ValueError,
                                requests.RequestException,
                            ) as diagnostic_error:
                                step_result["diagnosis_error"] = str(diagnostic_error)
                    result["steps"].append(step_result)
                    if step_result["status"] == "FAILED":
                        break
            finally:
                browser.close()
    except PlaywrightError as exc:
        result["status"] = "FAILED"
        if result["steps"]:
            last_step = result["steps"][-1]
            last_step["status"] = "FAILED"
            last_step["error"] = str(exc)
            last_step["actual_result"] = "Browser cleanup failed."
        else:
            setup_failed = True
            result["steps"].append(
                {
                    "description": "Start Chromium and connect to the practice app",
                    "expected_result": "Chromium starts and the app is reachable.",
                    "actual_result": "Browser setup failed.",
                    "status": "FAILED",
                    "error": str(exc),
                }
            )
    finally:
        result["duration_seconds"] = round(perf_counter() - started, 3)

    failed = next(
        (index for index, step in enumerate(result["steps"]) if step["status"] == "FAILED"),
        None,
    )
    if failed is not None:
        next_case_step = 0 if setup_failed else failed + 1
        for step in case["steps"][next_case_step:]:
            result["steps"].append(
                {
                    "description": _step_description(step),
                    "expected_result": _expected_result(step),
                    "actual_result": "Not run because an earlier step failed.",
                    "status": "NOT RUN",
                    "error": "",
                }
            )
    return result
