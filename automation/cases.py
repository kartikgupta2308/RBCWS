import json
import re
from pathlib import Path


CASE_FILE = Path("artifacts/test_cases.draft.json")
APPROVED_CASE_FILE = Path("artifacts/test_cases.approved.json")
MAX_CASES = 20
MAX_STEPS = 30
ALLOWED_ACTIONS = {"goto", "fill", "click", "expect_text", "expect_visible"}
SAFE_SELECTORS = {
    "#username",
    "#password",
    "#login-submit",
    "#task-title",
    "#add-task",
    "#task-list",
    "#task-list li",
    "#empty-state",
    "#welcome-message",
    "#logout",
    "body",
    "h1",
    ".count",
    ".task-item",
    ".task-item button",
}
SAFE_PATHS = {"/login", "/", "/v1/getAllProducts"}
REQUIREMENT_KEY = re.compile(r"^[A-Z][A-Z0-9_]*-\d+$")
SAFE_SELECTOR_PATTERN = re.compile(r"^[A-Za-z0-9_#.\[\]=\"' :>+~*(),|^$-]+$")
REQUIRED_STEP_FIELDS = {
    "goto": {"action", "value"},
    "fill": {"action", "selector", "value"},
    "click": {"action", "selector"},
    "expect_text": {"action", "selector", "value"},
    "expect_visible": {"action", "selector"},
}


def is_safe_selector(selector):
    return (
        isinstance(selector, str)
        and 0 < len(selector) <= 160
        and bool(SAFE_SELECTOR_PATTERN.fullmatch(selector))
        and not selector.startswith(("xpath=", "text=", "//"))
    )


def validate_cases(cases):
    if not isinstance(cases, list):
        raise ValueError("Test cases must be returned as a JSON array.")
    if not cases:
        raise ValueError("Ollama returned no test cases.")
    if len(cases) > MAX_CASES:
        raise ValueError(f"Ollama returned more than {MAX_CASES} test cases.")
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict) or set(case) != {
            "requirement_key",
            "title",
            "steps",
        }:
            raise ValueError(f"Case {index} must have requirement_key, title, and steps.")
        if not isinstance(case["requirement_key"], str) or not REQUIREMENT_KEY.fullmatch(
            case["requirement_key"]
        ):
            raise ValueError(f"Case {index} has an invalid requirement key.")
        if not isinstance(case["title"], str) or not case["title"].strip():
            raise ValueError(f"Case {index} needs a non-empty title.")
        steps = case["steps"]
        if not isinstance(steps, list) or not steps or len(steps) > MAX_STEPS:
            raise ValueError(f"Case {index} must have between 1 and {MAX_STEPS} steps.")
        for step_index, step in enumerate(steps, start=1):
            if not isinstance(step, dict) or step.get("action") not in ALLOWED_ACTIONS:
                raise ValueError(f"Case {index}, step {step_index} has an unsupported action.")
            action = step["action"]
            required_fields = REQUIRED_STEP_FIELDS[action]
            if set(step) != required_fields:
                raise ValueError(
                    f"Case {index}, step {step_index} has invalid fields for {action}."
                )
            if action == "goto":
                path = step.get("value")
                if path not in SAFE_PATHS:
                    raise ValueError(
                        f"Case {index}, step {step_index} uses unsupported path {path!r}; "
                        f"use one of {sorted(SAFE_PATHS)}."
                    )
            else:
                selector = step.get("selector")
                if not is_safe_selector(selector):
                    raise ValueError(
                        f"Case {index}, step {step_index} uses unsupported selector "
                        f"{selector!r}."
                    )
            if action in {"fill", "expect_text"} and not isinstance(step.get("value"), str):
                raise ValueError(f"Case {index}, step {step_index} needs a text value.")
    return cases


def load_cases(path=APPROVED_CASE_FILE):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_cases(data)
