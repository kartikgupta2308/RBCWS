from pathlib import Path

import pytest

from automation.cases import APPROVED_CASE_FILE, load_cases
from automation.runner import run_case


if not Path(APPROVED_CASE_FILE).exists():
    pytest.skip(
        "No reviewed cases found. Copy and review artifacts/test_cases.draft.json "
        "as artifacts/test_cases.approved.json to enable browser tests.",
        allow_module_level=True,
    )


@pytest.mark.parametrize("case", load_cases(), ids=lambda case: case["title"])
def test_approved_requirement_case(case):
    result = run_case(case)
    details = "\n".join(
        f"{step['status']}: {step['description']} - {step['error']}"
        for step in result["steps"]
    )
    assert result["status"] == "PASSED", details
