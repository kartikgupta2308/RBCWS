import base64
import json

import pytest

from automation.ollama_client import (
    _case_schema,
    _extract_cases,
    diagnose_failure,
    generate_cases,
)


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
    assert goto_schema["properties"]["value"]["enum"] == [
        "/",
        "/login",
        "/v1/getAllProducts",
    ]
    click_schema = next(
        step for step in step_schemas if step["properties"]["action"]["enum"] == ["click"]
    )
    assert click_schema["required"] == ["action", "selector"]


def test_diagnose_failure_sends_screenshot_to_local_vision_model(
    tmp_path, monkeypatch
):
    screenshot = tmp_path / "failure.png"
    screenshot.write_bytes(b"fake png bytes")
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": "TEST_CASE_ISSUE: selector mismatch."}

    def fake_post(url, json, timeout):
        captured.update(url=url, payload=json, timeout=timeout)
        return FakeResponse()

    monkeypatch.setenv("OLLAMA_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_VISION_MODEL", "local-vision-model")
    monkeypatch.setattr("automation.ollama_client.requests.post", fake_post)

    diagnosis = diagnose_failure(
        screenshot,
        "Login test",
        "DEMO-1",
        "Check the welcome heading",
        "Welcome",
        "Expected text was not found.",
    )

    assert diagnosis == "TEST_CASE_ISSUE: selector mismatch."
    assert captured["url"] == "http://127.0.0.1:11434/api/generate"
    assert captured["payload"]["model"] == "local-vision-model"
    assert captured["payload"]["images"] == [
        base64.b64encode(b"fake png bytes").decode("ascii")
    ]


def test_diagnose_failure_rejects_non_local_ollama_url(tmp_path, monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "https://example.com")

    with pytest.raises(ValueError, match="local Ollama"):
        diagnose_failure(
            tmp_path / "missing.png", "Case", "DEMO-1", "Step", "Expected", "Error"
        )


def test_generate_cases_can_write_to_a_temporary_output_path(tmp_path, monkeypatch):
    generated_case = {
        "requirement_key": "DEMO-1",
        "title": "Open the sign-in page",
        "steps": [{"action": "goto", "value": "/login"}],
    }

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": json.dumps([generated_case])}

    monkeypatch.setattr(
        "automation.ollama_client.requests.post",
        lambda *_args, **_kwargs: FakeResponse(),
    )
    output_path = tmp_path / "changed-cases.json"

    result_path = generate_cases([{"key": "DEMO-1"}], output_path)

    assert result_path == output_path
    assert json.loads(output_path.read_text(encoding="utf-8")) == [generated_case]
