# Status

## Current task

Step 1 is built and the board is published by GitHub's daily workflow. 47 employers are read directly (Greenhouse 24, Ashby 18, Lever 5) and 29 are linked only. The first upload was on 2026-11-30.

Open item: confirm that a scheduled run (21:00 UTC) succeeds, through the public API `https://api.github.com/repos/<owner>/<repository>/actions/runs` (look for a run whose event is `schedule`).

Next: the whole-branch review, then design step 2 (breadth: academic and specialist job boards as board origin, Korean sources, Canada and UK employers).

## Decisions

- Work happens on branch `step-1`. `main` stays empty until the user approves the first upload, so nothing public exists before then.
- The first upload comes early and with one source (Greenhouse), as the plan's "Order for the deadline" says, because the development machine is temporary and a scheduled run must succeed before it goes.
- Requests use the generic User-Agent `morning-board/0.1 (personal job board; polite)`, so no account name, address or repository link reaches any employer's server.
- Commits use the GitHub no-reply identity, so no personal e-mail address enters the public history.
- Tests run through `uv run python -m pytest`, because on the development machine Windows application control blocks `pytest.exe`. The same command works on Linux.
- Workday stays link-only (2026-11-30): its terms do not clearly permit reading, so the project's rule for unclear terms applies. See SOURCES.md.
- The upload joined the repository's own first commit by a merge; nothing was overwritten.
- A privacy test fails the build if a tracked file is a CV, lives under `private/`, or holds an e-mail address outside a short allowed list.

## Dependencies

- `httpx`: HTTP client with a mock transport for tests.
- `pyyaml`: field and config files.
- `selectolax`: HTML to plain text.
- `python-dateutil`: date parsing.
- `pytest`: tests.

## Waiting on the user

1. Optionally, an API key from 사람인, added as the repository secret `SARAMIN_KEY`.
2. Optionally, a reversal of the Workday decision (QUESTIONS.md Q23).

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
