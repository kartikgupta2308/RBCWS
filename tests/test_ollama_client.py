import json

import pytest

from automation.ollama_client import _case_schema, _extract_cases


VALID_CASE = {
    "requirement_key": "DEMO-1",
    "title": "Open the sign-in page",
    "steps": [{"action": "goto", "value": "/login"}],
}


@pytest.mark.parametrize(
    "response",
    [
        json.dumps([VALID_CASE]),
        json.dumps({"test_cases": [VALID_CASE]}),
    ],
)
def test_extract_cases_accepts_array_or_test_cases_wrapper(response):
    assert _extract_cases(response) == [VALID_CASE]


def test_extract_cases_reports_empty_model_output():
    with pytest.raises(ValueError, match="Ollama returned no test cases"):
        _extract_cases('{"test_cases": []}')


def test_extract_cases_drops_irrelevant_fields_from_click_steps():
    case = {
        **VALID_CASE,
        "steps": [{"action": "click", "selector": "#login-submit", "value": ""}],
    }
    assert _extract_cases(json.dumps({"test_cases": [case]}))[0]["steps"] == [
        {"action": "click", "selector": "#login-submit"}
    ]


def test_case_schema_limits_count_and_selectors():
    schema = _case_schema(["DEMO-1", "DEMO-2"])
    test_cases = schema["properties"]["test_cases"]
    assert test_cases["minItems"] == test_cases["maxItems"] == 2
    step_schemas = test_cases["items"]["properties"]["steps"]["items"]["oneOf"]
    goto_schema = next(
        step for step in step_schemas if step["properties"]["action"]["enum"] == ["goto"]
    )
    assert goto_schema["properties"]["value"]["enum"] == ["/", "/login"]
    click_schema = next(
        step for step in step_schemas if step["properties"]["action"]["enum"] == ["click"]
    )
    assert click_schema["required"] == ["action", "selector"]
