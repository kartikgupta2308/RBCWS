import os
import re
from typing import Any

import requests
from dotenv import load_dotenv


load_dotenv()


def _description_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(filter(None, (_description_text(item) for item in value)))
    if isinstance(value, dict):
        text = value.get("text", "")
        children = _description_text(value.get("content", []))
        return "\n".join(part for part in (text, children) if part)
    return ""


def fetch_requirements() -> list[dict[str, str]]:
    base_url = os.getenv("JIRA_BASE_URL", "").rstrip("/")
    project_key = os.getenv("JIRA_PROJECT_KEY", "").strip()
    email = os.getenv("JIRA_EMAIL", "")
    api_token = os.getenv("JIRA_API_TOKEN", "")
    if not all((base_url, project_key, email, api_token)):
        raise ValueError(
            "Set JIRA_BASE_URL, JIRA_PROJECT_KEY, JIRA_EMAIL, and JIRA_API_TOKEN."
        )
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", project_key):
        raise ValueError(
            "JIRA_PROJECT_KEY must be the Jira project key (uppercase letters, digits, "
            "or underscores; no spaces)."
        )

    issues = []
    next_page_token = None
    seen_page_tokens = set()
    while True:
        params = {
            "jql": f'project = "{project_key}" ORDER BY updated DESC',
            "fields": "summary,description,issuetype,labels",
            "maxResults": 100,
        }
        if next_page_token:
            if next_page_token in seen_page_tokens:
                raise RuntimeError("Jira returned a repeated pagination token.")
            seen_page_tokens.add(next_page_token)
            params["nextPageToken"] = next_page_token
        response = requests.get(
            f"{base_url}/rest/api/3/search/jql",
            params=params,
            auth=(email, api_token),
            headers={"Accept": "application/json"},
            timeout=30,
        )
        response.raise_for_status()
        page = response.json()
        issues.extend(page.get("issues", []))
        next_page_token = page.get("nextPageToken")
        if not next_page_token or page.get("isLast", False):
            break
    return [
        {
            "key": issue["key"],
            "summary": issue["fields"].get("summary", ""),
            "issue_type": (issue["fields"].get("issuetype") or {}).get("name", ""),
            "description": _description_text(issue["fields"].get("description")),
            "labels": ", ".join(issue["fields"].get("labels") or []),
        }
        for issue in issues
    ]
