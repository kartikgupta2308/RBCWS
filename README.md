# RBCWS requirement-to-test practice project

This project includes a small local web app to practise browser testing, plus a
review-first workflow that fetches Jira Cloud requirements, drafts test cases
with Ollama `mistral`, and runs approved cases using Python, pytest, and Playwright.
The model produces a constrained JSON action list, not executable Python code.

## 1. Start the practice app

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The default local practice
login is `demo` / `demo123`; change these in `.env` if desired. The app binds to
loopback and stores demo tasks in the browser session. It is for local practice,
not production deployment.

The local mock products endpoint `GET /v1/getAllProducts` returns JSON with a
`200 ok` status message and sample products for API practice.

## 2. Configure Jira Cloud and Ollama

Edit `.env` and set `JIRA_BASE_URL`, `JIRA_PROJECT_KEY`, `JIRA_EMAIL`, and
`JIRA_API_TOKEN`. Jira project keys cannot contain spaces; use the short key
shown in issue keys, for example `ABC` in `ABC-123`. Create an API token in
your Atlassian account and keep it only in `.env`.

Install/start Ollama, then ensure the model is available:

```powershell
ollama pull mistral
```

The workflow expects Ollama at `http://localhost:11434`; set `OLLAMA_URL` or
`OLLAMA_MODEL` in `.env` to change this.

Failed browser steps save full-page screenshots under
`artifacts/results/<run-id>/screenshots/`, alongside that execution's reports.
Screenshots are retained with their run, so pruning old reports also removes
their screenshots. To request a diagnosis from a local vision-capable Ollama
model, install one and enable it in `.env`:

```powershell
ollama pull llava
```

```dotenv
PLAYWRIGHT_DIAGNOSE_FAILURES=true
OLLAMA_VISION_MODEL=llava
```

The diagnosis classifies the likely cause and suggests debugging steps; it does
not edit code. Screenshot upload is restricted to a local Ollama URL
(`localhost`, `127.0.0.1`, or `::1`), and diagnosis is disabled by default.
Screenshots are kept locally and ignored by git.

## 3. Fetch requirements and draft cases

Run these commands from the project root:

```powershell
python -m automation.cli fetch
python -m automation.cli generate
# Or fetch and update changed/new drafts:
python -m automation.cli sync
```

Fetched requirements and generated drafts are written under `artifacts/` and
ignored by git. The generated cases are untrusted suggestions. Review every
case and edit `artifacts/test_cases.draft.json`; only copy a reviewed version
to `artifacts/test_cases.approved.json` to make it runnable.

After reviewing and editing the draft, copy it to the approved file:

```powershell
Copy-Item .\artifacts\test_cases.draft.json .\artifacts\test_cases.approved.json
```

`sync` compares the latest Jira requirements with the last successfully
generated snapshot in `artifacts/requirements.synced.json`. It regenerates
drafts only for new or changed requirements, preserves other draft cases, and
never modifies approved cases. Running `fetch` alone does not advance this
snapshot. On the first sync, or when no draft file exists, it generates drafts
for all fetched requirements.

The runner accepts only a small allowlist (`goto`, `fill`, `click`,
`expect_text`, `expect_visible`), CSS selectors, and relative paths. It rejects
arbitrary Python, unsupported actions, and external navigation targets. Demo
credentials are referenced using `$DEMO_USERNAME` / `$DEMO_PASSWORD` and are
resolved at run time, not sent to Ollama or saved in case files.

## 4. Run approved cases and view the HTML report

Start the app in one terminal and keep it running:

```powershell
python app.py
```

In a second terminal, run the reviewed cases. Playwright is headless by
default. To watch the browser, set `PLAYWRIGHT_HEADLESS` to `false` first:

```powershell
$env:PLAYWRIGHT_HEADLESS = "false"
python -m automation.cli run
```

For the default headless run, just run:

```powershell
python -m automation.cli run
```

The runner waits two seconds between consecutive steps in each case.

Each run gets its own timestamped folder under `artifacts/results/`, with the
HTML report in `html/`, the JUnit XML report in `xml/`, and any screenshots in
`screenshots/`. The 10 newest runs and their screenshots are kept; older run
folders are deleted. The command prints the paths for both reports. Open the
HTML report for the Jira requirement
description, expected and actual results, durations, and pass/fail status for
every executed step. Failed steps include links to their screenshots and,
when enabled, the local LLM diagnosis. Failed cases return a non-zero exit
code; steps after the first failure are marked not run.

Run the app and case-validation unit tests separately with `pytest`. If an
approved case file exists, pytest also runs those browser cases against
`WEB_BASE_URL` (defaults to `http://127.0.0.1:8000`). Do not approve cases
against an untrusted target URL.
