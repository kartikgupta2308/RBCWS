import pytest

from automation.cases import validate_cases


def test_valid_review_case_is_accepted():
    cases = [
        {
            "requirement_key": "DEMO-1",
            "title": "Sign in and see task board",
            "steps": [
                {"action": "goto", "value": "/login"},
                {"action": "fill", "selector": "#username", "value": "$DEMO_USERNAME"},
                {"action": "fill", "selector": "#password", "value": "$DEMO_PASSWORD"},
                {"action": "click", "selector": "#login-submit"},
                {"action": "expect_text", "selector": "h1", "value": "Your task board"},
            ],
        }
    ]
    assert validate_cases(cases) == cases


@pytest.mark.parametrize(
    "step",
    [
        {"action": "goto", "value": "https://example.com"},
        {"action": "run_python", "value": "print('unexpected')"},
        {"action": "click", "selector": "xpath=//button"},
        {"action": "click", "selector": "body"},
    ],
)
def test_unsafe_or_unsupported_step_is_rejected(step):
    cases = [
        {
            "requirement_key": "DEMO-1",
            "title": "Rejected case",
            "steps": [step],
        }
    ]
    with pytest.raises(ValueError):
        validate_cases(cases)


def test_invalid_jira_key_is_rejected():
    with pytest.raises(ValueError, match="invalid requirement key"):
        validate_cases(
            [
                {
                    "requirement_key": "RBC WS-1",
                    "title": "Bad key",
                    "steps": [{"action": "goto", "value": "/login"}],
                }
            ]
        )
