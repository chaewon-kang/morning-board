# Status

## Current task

Step 1 is built and the board is published by GitHub's daily workflow. 47 employers are read directly (Greenhouse 24, Ashby 18, Lever 5) and 29 are linked only. The first upload was on 2026-11-30.

A new session or a new machine starts from [docs/HANDOVER.md](docs/HANDOVER.md).

## Open items

Work through these in order. Remove an item when it is done.

1. **Fix the visa and pay wording rules (found by review on 2026-11-30; not yet fixed).** No posting on the published board is affected today (none is labelled "sponsorship stated"), but the rules are wrong:
   - A question must never count as an offer on its own. `"Is visa sponsorship available? No, not at this time."` currently comes out `yes`; it must be `no`. Positive patterns apply to statements only.
   - The question-and-answer rule accepts employer-side questions only (`do you / does <employer> offer | provide | sponsor | support ...`, `is / are visa sponsorship | support available | offered | provided`, a bare `visa sponsorship?` or `visa support?`). Questions addressed to the applicant must give `unknown`: `"Do you want visa sponsorship? Yes"`, `"Do you seek visa support? Yes"`, `"Is visa sponsorship important to you? Yes"`, `"Is visa sponsorship a must for you? Yes"`, `"Do you plan to apply for visa sponsorship? Yes"`. So must a Yes/No option list: `"Visa sponsorship?\nYes\nNo"` and `"Visa sponsorship?\n- Yes\n- No"`.
   - Price context cancels weak pay wording: `"The product costs $99/year."`, `"Subscription is $10/year."`, `"Tuition is $20,000/year."` and `"Our customers pay $20/month."` must give `unknown` for pay, while `"$65,000/year"`, `"Pays $20/hr."` and any sentence with salary, wage, stipend, compensation or hourly plus an amount still give `yes`.
   - Each sentence above becomes a test. The fixture test (`tests/test_sponsorship_fixtures.py`) must still show no false `yes`.
2. **Set `h1b_lottery_exempt: true` for Astera Institute** in `config/employers.yaml`, with the reason in its `why`: its own posting states "As a nonprofit organization, we're exempt from the H-1B cap". Record it in `SOURCES.md`.
3. **Add a test that the commit identity configured for the repository is a GitHub no-reply address** (skip when no identity is configured, as on a hosted runner), then say so in `docs/HANDOVER.md`.
4. **Apply the findings of the whole-branch review of step 1,** if any were recorded after this line was written (see the journal).
5. **Confirm that a scheduled run succeeds** (21:00 UTC daily), through the public API `https://api.github.com/repos/<owner>/<repository>/actions/runs` (look for a run whose `event` is `schedule`). Then tick Task 13 Step 6 and the first acceptance item in `docs/plan.md`.
6. **Start design step 2 (breadth).** The source research is in [docs/research/step-2-sources.md](docs/research/step-2-sources.md). Write the step 2 plan as `docs/plan-step-2.md`, then build it. Its first task is a small GitHub-run probe that reads robots rules and feeds from a hosted runner, because the first development network could not reach many job sites.

## Decisions

- `main` is the published branch. Every push to it runs the tests and rebuilds the board. (During the first build, work happened on a local branch named `step-1` and was pushed to `main`.)
- The first upload came early, as the plan's "Order for the deadline" says, because the first development machine was temporary.
- Rulings made while step 1 was built are listed in [docs/decisions-step-1.md](docs/decisions-step-1.md).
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

GitHub disables scheduled workflows in a public repository after 60 days with no repository activity; they can be enabled again from the Actions page. Source: https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows

- A weekly workflow, `.github/workflows/keepalive.yml`, enables the daily workflow again through GitHub's API (`gh workflow enable daily.yml`, permission `actions: write` only). This is how keepalive workflows reset the 60-day pause; it has not yet been seen to work over a quiet stretch. If it does not, the page shows "This board was last updated <n> days ago. The daily run may have stopped." once the board is more than 36 hours old.
- One daily run asks for at most 8 minutes, and stops asking a provider after 3 employers in a row fail because its host is struggling (timeout, 429 or 5xx). Employers not asked keep yesterday's postings, marked stale. The job's limit is 20 minutes.
- A posting carried from an earlier run is dropped after 7 days, and its score decays like a fresh one's.
- If the previous board cannot be downloaded for any reason other than a 404, the daily job stops and the published board stays as it is.
