import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from automation.cases import load_cases
from automation.jira_client import fetch_requirements
from automation.ollama_client import generate_cases
from automation.report import write_html_report
from automation.runner import run_case


load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Jira to reviewed browser-test workflow")
    parser.add_argument(
        "command",
        choices=("fetch", "generate", "sync", "run"),
        help="Workflow step to run",
    )
    args = parser.parse_args()
    requirements_path = Path("artifacts/requirements.json")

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
        for case in cases:
            result = run_case(
                case, descriptions.get(case["requirement_key"], case["title"])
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
        report_path = write_html_report(results)
        print(f"HTML report: {report_path}")
        return int(any(result["status"] == "FAILED" for result in results))

    if args.command in {"fetch", "sync"}:
        requirements = fetch_requirements()
        requirements_path.parent.mkdir(parents=True, exist_ok=True)
        requirements_path.write_text(
            json.dumps(requirements, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Saved {len(requirements)} Jira requirements to {requirements_path}")
    else:
        requirements = json.loads(requirements_path.read_text(encoding="utf-8"))

    if args.command in {"generate", "sync"}:
        case_path = generate_cases(requirements)
        print(f"Generated draft cases at {case_path}; review before approval.")


if __name__ == "__main__":
    raise SystemExit(main())
