import json
from pathlib import Path

import pytest

from automation import cli


def requirement(key, summary, description=""):
    return {
        "key": key,
        "summary": summary,
        "issue_type": "Story",
        "description": description,
        "labels": "",
    }


def test_sync_replaces_only_changed_and_new_requirement_drafts(tmp_path, monkeypatch):
    requirements_path = tmp_path / "requirements.json"
    synced_requirements_path = tmp_path / "requirements.synced.json"
    draft_path = tmp_path / "test_cases.draft.json"
    previous_requirements = [
        requirement("RW-1", "Login"),
        requirement("RW-2", "Task board", "Old acceptance criteria"),
    ]
    current_requirements = [
        requirement("RW-1", "Login"),
        requirement("RW-2", "Task board", "Updated acceptance criteria"),
        requirement("RW-3", "Logout"),
    ]
    existing_cases = [
        {
            "requirement_key": "RW-1",
            "title": "Existing login draft",
            "steps": [{"action": "goto", "value": "/login"}],
        },
        {
            "requirement_key": "RW-2",
            "title": "Old task board draft",
            "steps": [{"action": "goto", "value": "/"}],
        },
        {
            "requirement_key": "RW-9",
            "title": "Unchanged local draft",
            "steps": [{"action": "goto", "value": "/login"}],
        },
    ]
    requirements_path.write_text(json.dumps(current_requirements), encoding="utf-8")
    synced_requirements_path.write_text(
        json.dumps(previous_requirements), encoding="utf-8"
    )
    draft_path.write_text(json.dumps(existing_cases), encoding="utf-8")
    monkeypatch.setattr(cli, "CASE_FILE", draft_path)
    monkeypatch.setattr(cli, "SYNCED_REQUIREMENTS_FILE", synced_requirements_path)
    monkeypatch.setattr(cli, "fetch_requirements", lambda: current_requirements)
    generated_keys = []

    def generate_changed(requirements, output_path):
        generated_keys.extend(item["key"] for item in requirements)
        generated_cases = [
            {
                "requirement_key": item["key"],
                "title": f"Updated {item['key']} draft",
                "steps": [{"action": "goto", "value": "/login"}],
            }
            for item in requirements
        ]
        output_path = Path(output_path)
        output_path.write_text(json.dumps(generated_cases), encoding="utf-8")
        return output_path

    monkeypatch.setattr(cli, "generate_cases", generate_changed)

    assert cli._sync_requirements(requirements_path) == 0

    saved_cases = json.loads(draft_path.read_text(encoding="utf-8"))
    assert generated_keys == ["RW-2", "RW-3"]
    assert [(case["requirement_key"], case["title"]) for case in saved_cases] == [
        ("RW-1", "Existing login draft"),
        ("RW-2", "Updated RW-2 draft"),
        ("RW-9", "Unchanged local draft"),
        ("RW-3", "Updated RW-3 draft"),
    ]
    assert json.loads(requirements_path.read_text(encoding="utf-8")) == current_requirements
    assert (
        json.loads(synced_requirements_path.read_text(encoding="utf-8"))
        == current_requirements
    )


def test_sync_keeps_existing_files_when_case_generation_fails(tmp_path, monkeypatch):
    requirements_path = tmp_path / "requirements.json"
    synced_requirements_path = tmp_path / "requirements.synced.json"
    draft_path = tmp_path / "test_cases.draft.json"
    previous_requirements = [requirement("RW-1", "Original")]
    current_requirements = [requirement("RW-1", "Updated")]
    existing_cases = [
        {
            "requirement_key": "RW-1",
            "title": "Existing draft",
            "steps": [{"action": "goto", "value": "/login"}],
        }
    ]
    requirements_path.write_text(json.dumps(current_requirements), encoding="utf-8")
    synced_requirements_path.write_text(
        json.dumps(previous_requirements), encoding="utf-8"
    )
    draft_path.write_text(json.dumps(existing_cases), encoding="utf-8")
    monkeypatch.setattr(cli, "CASE_FILE", draft_path)
    monkeypatch.setattr(cli, "SYNCED_REQUIREMENTS_FILE", synced_requirements_path)
    monkeypatch.setattr(cli, "fetch_requirements", lambda: current_requirements)

    def fail_generation(_requirements, _output_path):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(cli, "generate_cases", fail_generation)

    with pytest.raises(RuntimeError, match="model unavailable"):
        cli._sync_requirements(requirements_path)

    assert json.loads(requirements_path.read_text(encoding="utf-8")) == current_requirements
    assert (
        json.loads(synced_requirements_path.read_text(encoding="utf-8"))
        == previous_requirements
    )
    assert json.loads(draft_path.read_text(encoding="utf-8")) == existing_cases


def test_sync_skips_generation_when_requirements_and_drafts_are_unchanged(
    tmp_path, monkeypatch
):
    requirements_path = tmp_path / "requirements.json"
    synced_requirements_path = tmp_path / "requirements.synced.json"
    draft_path = tmp_path / "test_cases.draft.json"
    requirements = [requirement("RW-1", "Login")]
    existing_cases = [
        {
            "requirement_key": "RW-1",
            "title": "Existing login draft",
            "steps": [{"action": "goto", "value": "/login"}],
        }
    ]
    requirements_path.write_text(json.dumps(requirements), encoding="utf-8")
    synced_requirements_path.write_text(json.dumps(requirements), encoding="utf-8")
    draft_path.write_text(json.dumps(existing_cases), encoding="utf-8")
    monkeypatch.setattr(cli, "CASE_FILE", draft_path)
    monkeypatch.setattr(cli, "SYNCED_REQUIREMENTS_FILE", synced_requirements_path)
    monkeypatch.setattr(cli, "fetch_requirements", lambda: requirements)

    def unexpected_generation(_requirements, _output_path):
        raise AssertionError("generation should be skipped")

    monkeypatch.setattr(cli, "generate_cases", unexpected_generation)

    assert cli._sync_requirements(requirements_path) == 0
    assert json.loads(draft_path.read_text(encoding="utf-8")) == existing_cases
