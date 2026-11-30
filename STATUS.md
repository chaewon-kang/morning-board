# Status

## Current task

The daily round is built and has run for real (Task 11), and the page that reads `public/data/` is built (Task 12; it awaits a look in a real browser). Task 13 steps 1 to 3 are done: `.github/workflows/checks.yml` runs the tests on every push, and `.github/workflows/daily.yml` fetches each morning at 21:00 UTC and deploys only `public/` to Pages, tested as data in `tests/test_workflows.py`. The first upload is next and waits on the owner: create the repository, answer what may be public, turn on Pages. The rest of Task 9 (Lever and Ashby adapters, more research, the link-only pages that could not be confirmed) follows the first upload.

## Decisions

- Work happens on branch `step-1`. `main` stays empty until the user approves the first upload, so nothing public exists before then.
- The first upload comes early and with one source (Greenhouse), as the plan's "Order for the deadline" says, because the development machine is temporary and a scheduled run must succeed before it goes.
- Requests use the generic User-Agent `morning-board/0.1 (personal job board; polite)`, so no account name, address or repository link reaches any employer's server.
- Commits use the GitHub no-reply identity, so no personal e-mail address enters the public history.
- Tests run through `uv run python -m pytest`, because on the development machine Windows application control blocks `pytest.exe`. The same command works on Linux.
- A privacy test fails the build if a tracked file is a CV, lives under `private/`, or holds an e-mail address outside a short allowed list.

## Dependencies

- `httpx`: HTTP client with a mock transport for tests.
- `pyyaml`: field and config files.
- `selectolax`: HTML to plain text.
- `python-dateutil`: date parsing.
- `pytest`: tests.

## Waiting on the user

1. Create an empty public GitHub repository.
2. Answer Q25 in QUESTIONS.md about what may be public.
3. Turn on Pages with GitHub Actions as the source.
4. Optionally apply for a 사람인 API key.

## Action versions

Looked up on 2026-11-27 from each action's latest release; the workflows use the major version.

- `actions/checkout` v7 (v7.0.1)
- `astral-sh/setup-uv` pinned to the exact tag `v10.4.0`: it publishes no moving major tag (checked 2026-11-30), and the first runs on GitHub failed at "Set up job" for this reason
- `actions/setup-node` v7 (v7.1.0)
- `actions/configure-pages` v6 (v6.0.0)
- `actions/upload-pages-artifact` v5 (v5.0.0)
- `actions/deploy-pages` v5 (v5.0.1)

## Known limits

GitHub disables scheduled workflows in a public repository after 60 days with no repository activity; they can be enabled again from the Actions page. No keepalive is built; that decision is deferred. Source: https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows
