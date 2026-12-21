import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from automation.jira_client import fetch_requirements
from automation.ollama_client import generate_cases


load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Jira to reviewed browser-test workflow")
    parser.add_argument(
        "command", choices=("fetch", "generate", "sync"), help="Workflow step to run"
    )
    args = parser.parse_args()
    requirements_path = Path("artifacts/requirements.json")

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
    main()
