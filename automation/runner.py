import os
from urllib.parse import urljoin, urlparse

from playwright.sync_api import sync_playwright


def _base_url():
    value = os.getenv("WEB_BASE_URL", "http://127.0.0.1:8000").rstrip("/") + "/"
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("WEB_BASE_URL must be an absolute HTTP or HTTPS URL.")
    return value


def _resolve_value(value):
    if value == "$DEMO_USERNAME":
        return os.getenv("DEMO_USERNAME", "demo")
    if value == "$DEMO_PASSWORD":
        return os.getenv("DEMO_PASSWORD", "demo123")
    return value


def run_case(case):
    base_url = _base_url()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        try:
            for step in case["steps"]:
                action = step["action"]
                if action == "goto":
                    page.goto(urljoin(base_url, step["value"].lstrip("/")))
                elif action == "fill":
                    page.locator(step["selector"]).fill(_resolve_value(step["value"]))
                elif action == "click":
                    page.locator(step["selector"]).click()
                elif action == "expect_text":
                    actual = page.locator(step["selector"]).inner_text()
                    assert step["value"] in actual, (
                        f"Expected {step['value']!r} in {actual!r} "
                        f"for selector {step['selector']!r}"
                    )
                elif action == "expect_visible":
                    assert page.locator(step["selector"]).is_visible(), (
                        f"Expected {step['selector']!r} to be visible"
                    )
                else:
                    raise ValueError(f"Unsupported action: {action}")
        finally:
            browser.close()
