import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv

from automation.cases import CASE_FILE, load_cases, validate_cases
from automation.jira_client import fetch_requirements
from automation.ollama_client import generate_cases
from automation.report import RESULTS_DIR, create_run_id, write_run_reports
from automation.runner import run_case


load_dotenv()

REQUIREMENTS_FILE = Path("artifacts/requirements.json")
SYNCED_REQUIREMENTS_FILE = Path("artifacts/requirements.synced.json")


def _requirement_signature(requirement):
    return tuple(
        requirement.get(field, "")
        for field in ("summary", "description", "issue_type", "labels")
    )


def _changed_requirements(previous, current):
    previous_by_key = {requirement["key"]: requirement for requirement in previous}
    return [
        requirement
        for requirement in current
        if requirement["key"] not in previous_by_key
        or _requirement_signature(requirement)
        != _requirement_signature(previous_by_key[requirement["key"]])
    ]


def _merge_draft_cases(existing_cases, generated_cases):
    generated_by_key = {}
    for case in generated_cases:
        generated_by_key.setdefault(case["requirement_key"], []).append(case)

    merged = []
    replaced_keys = set()
    for case in existing_cases:
        key = case["requirement_key"]
        if key in generated_by_key:
            if key not in replaced_keys:
                merged.extend(generated_by_key[key])
                replaced_keys.add(key)
        else:
            merged.append(case)

    for case in generated_cases:
        key = case["requirement_key"]
        if key not in replaced_keys:
            merged.extend(generated_by_key[key])
            replaced_keys.add(key)
    return validate_cases(merged)


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _sync_requirements(requirements_path):
    previous_requirements = (
        json.loads(SYNCED_REQUIREMENTS_FILE.read_text(encoding="utf-8"))
        if SYNCED_REQUIREMENTS_FILE.exists()
        else []
    )
    draft_exists = CASE_FILE.exists()
    existing_cases = (
        json.loads(CASE_FILE.read_text(encoding="utf-8")) if draft_exists else []
    )
    if draft_exists and existing_cases != []:
        validate_cases(existing_cases)

    requirements = fetch_requirements()
    changed = _changed_requirements(previous_requirements, requirements)
    if not existing_cases or not SYNCED_REQUIREMENTS_FILE.exists():
        changed = requirements

    if changed:
        with TemporaryDirectory() as temporary_directory:
            generated_path = generate_cases(
                changed, Path(temporary_directory) / "changed-cases.json"
            )
            generated_cases = json.loads(
                generated_path.read_text(encoding="utf-8")
            )
        merged_cases = _merge_draft_cases(existing_cases, generated_cases)
        _write_json(CASE_FILE, merged_cases)
        print(
            f"Updated draft cases for {len(changed)} new or changed requirements "
            f"at {CASE_FILE}"
        )
    else:
        print("No new or updated Jira requirements; draft cases are unchanged.")

    _write_json(requirements_path, requirements)
    _write_json(SYNCED_REQUIREMENTS_FILE, requirements)
    print(f"Saved {len(requirements)} Jira requirements to {requirements_path}")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Jira to reviewed browser-test workflow")
    parser.add_argument(
        "command",
        choices=("fetch", "generate", "sync", "run"),
        help="Workflow step to run",
    )
    args = parser.parse_args()
    requirements_path = REQUIREMENTS_FILE

    if args.command == "run":
        cases = load_cases()
        requirements = (
            json.loads(requirements_path.read_text(encoding="utf-8"))
            if requirements_path.exists()
            else []
        )
        descriptions = {
            item["key"]: "\n\n".join(
                part
                for part in (item.get("summary", ""), item.get("description", ""))
                if part
            )
            for item in requirements
        }
        results = []
        run_id = create_run_id()
        screenshot_dir = RESULTS_DIR / run_id / "screenshots"
        for case in cases:
            result = run_case(
                case,
                descriptions.get(case["requirement_key"], case["title"]),
                screenshot_dir=screenshot_dir,
            )
            results.append(result)
            print(
                f"[{result['status']}] {result['requirement_key']}: "
                f"{result['title']}"
            )
            for index, step in enumerate(result["steps"], start=1):
                print(
                    f"  [{step['status']}] Step {index}: {step['description']}"
                )
                if step["error"]:
                    print(f"    {step['error']}")
                if step.get("screenshot_path"):
                    print(f"    Screenshot: {step['screenshot_path']}")
                if step.get("screenshot_error"):
                    print(f"    Screenshot failed: {step['screenshot_error']}")
                if step.get("diagnosis"):
                    print(f"    Local LLM diagnosis: {step['diagnosis']}")
                if step.get("diagnosis_error"):
                    print(f"    LLM diagnosis unavailable: {step['diagnosis_error']}")
        html_path, xml_path = write_run_reports(results, run_id=run_id)
        print(f"HTML report: {html_path}")
        print(f"XML report: {xml_path}")
        return int(any(result["status"] == "FAILED" for result in results))

    if args.command == "sync":
        return _sync_requirements(requirements_path)

    if args.command == "fetch":
        requirements = fetch_requirements()
        _write_json(requirements_path, requirements)
        print(f"Saved {len(requirements)} Jira requirements to {requirements_path}")
    else:
        requirements = json.loads(requirements_path.read_text(encoding="utf-8"))

    if args.command == "generate":
        case_path = generate_cases(requirements)
        _write_json(SYNCED_REQUIREMENTS_FILE, requirements)
        print(f"Generated draft cases at {case_path}; review before approval.")


if __name__ == "__main__":
    raise SystemExit(main())
