# Status

## Current task

Step 1 is built and the board is published by GitHub's daily workflow. 55 employers are read directly (Greenhouse 28, Ashby 21, Lever 6) and 35 are linked only. The first upload was on 2026-11-30.

A new session or a new machine starts from [docs/HANDOVER.md](docs/HANDOVER.md).

## Open items

Work through these in order. Remove an item when it is done.

1. **Confirm that a scheduled run succeeds** (21:00 UTC daily), through the public API `https://api.github.com/repos/<owner>/<repository>/actions/runs` (look for a run whose `event` is `schedule`). Then tick Task 13 Step 6 and the first acceptance item in `docs/plan.md`.
2. **Build design step 2 (breadth).** The plan is [docs/plan-step-2.md](docs/plan-step-2.md); work through its tasks in order and tick them off there. Task 10 (quote the posting instead of judging it) is done; Task 11 froze the seed fields in `tests/fixtures/fields/`, so the user can add, delete and reword the live fields without a test turning red (how-to in HANDOVER.md, "Changing fields"); Tasks 4, 5 and 6 were not built (reasons in the plan). Task 1's live probe (its Steps 3 and 4) is still open. The source research is in [docs/research/step-2-sources.md](docs/research/step-2-sources.md).

## Decisions

- `main` is the published branch. Every push to it runs the tests and rebuilds the board. (During the first build, work happened on a local branch named `step-1` and was pushed to `main`.)
- The first upload came early, as the plan's "Order for the deadline" says, because the first development machine was temporary.
- Rulings made while step 1 was built are listed in [docs/decisions-step-1.md](docs/decisions-step-1.md).
- Requests use the generic User-Agent `morning-board/0.1 (personal job board; polite)`, so no account name, address or repository link reaches any employer's server.
- Commits use the GitHub no-reply identity, so no personal e-mail address enters the public history.
- Tests run as `uv run python -m pytest`, a form that works on every platform.
- Workday stays link-only (2026-11-30): its terms do not clearly permit reading, so the project's rule for unclear terms applies. See SOURCES.md.
- The upload joined the repository's own first commit by a merge; nothing was overwritten.
- A privacy test fails the build if a tracked file is a CV, lives under `private/`, or holds an e-mail address outside a short allowed list.

## Dependencies

- `httpx`: HTTP client with a mock transport for tests.
- `pyyaml`: field and config files.
- `selectolax`: HTML to plain text.
- `python-dateutil`: date parsing.
- `pytest`: tests.
- `feedparser`: RSS and Atom parsing for the feed adapter (boards such as NeuroStars).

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

- A weekly workflow, `.github/workflows/keepalive.yml`, enables the daily workflow again through GitHub's API (`gh workflow enable daily.yml`, permission `actions: write` only). This is the approach keepalive workflows use to reset the 60-day pause; it has not yet been seen to work over a quiet stretch. If it does not, the page shows "This board was last updated <n> days ago. The daily run may have stopped." once the board is more than 36 hours old.
- One daily run starts no new request after 8 minutes, and stops asking a provider after 3 employers in a row fail because its host is struggling (timeout, transport error, 429 or 5xx). Employers not asked keep yesterday's postings, marked stale. The job's limit is 20 minutes.
- A posting carried from an earlier run is dropped after 7 days, and its score decays like a fresh one's.
- If the previous board cannot be downloaded for any reason other than a 404, the daily job stops and the published board stays as it is.
- The page shows by default only cards with a keyword in the title; the others are counted under the list and one click shows them (QUESTIONS.md Q27).
- Visa and pay are quotations of the posting's own words, not verdicts (QUESTIONS.md Q28); the remote badge comes only from the provider's workplace setting and the location line. "Unknown" is common and honest. A card with no visa or pay line means only that the board found no such wording; only a title saying "unpaid" hides a job.
- A visa quote can be noise: in the live run of 2026-11-30, 1 of 43 quoted cards was quoted for "executive sponsors" beside the word "work", which is accepted. Four more were quoted only for "CPT" used as the medical billing code; the bare "CPT" was then replaced by "curricular practical training". The vocabulary is in `config/visa.yaml`.
- The whole-project review of 2026-11-30 and its minor findings that are still open are in [docs/review-step-1.md](docs/review-step-1.md).
