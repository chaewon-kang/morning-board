# Status

A new session or a new machine starts here, then reads [docs/HANDOVER.md](docs/HANDOVER.md) for the reading list and the setup.

## Current state

Steps 1 and 2 of the design are built. The board is published by GitHub Actions at `https://<owner>.github.io/<repository>/`. It is rebuilt every day at 21:00 UTC (06:00 in Korea) and on every push to `main` that changes code, config or a field file; a push that changes only records (Markdown files and `docs/`) does not rebuild it.

- **Employers.** `config/employers.yaml` holds 90 employers. 55 are read directly from their own hiring pages: Greenhouse 28, Ashby 21, Lever 6. 35 are linked only: the page shows the link and nothing is fetched. Why each one is where it is: [SOURCES.md](SOURCES.md).
- **Boards.** One board is read: NeuroStars, a forum's jobs feed (`config/boards.yaml`). Its cards read "via NeuroStars · not verified", and nothing of a post's text is quoted. Nine boards that are not read are listed on the page as links, in the footer under "Job boards this page does not read", each with the reason it is not read: Hacker News "Who is hiring?", jobs.ac.uk, BRIC BioJob, HigherEdJobs, Nature Careers, the Society for Neuroscience job board, 사람인, 잡코리아 and 하이브레인넷. They are `kind: link` entries in `config/boards.yaml`, and nothing is ever fetched from them. Two are not listed yet, and each needs its address confirmed by a probe from a GitHub runner: Science Careers, whose domain the research marks "verify domain" (on 2026-11-30 one plain request from the first development network to its address failed its certificate check (that network intercepts the host), so the address stayed unverified), and USAJOBS, whose jobs-site address the records never held. (QUESTIONS.md Q29)
- **Visa and pay are quotations,** not verdicts. A card shows at most two of the posting's own sentences about visas and the pay the employer states. Two optional Hide filters check titles and full descriptions for explicit citizenship requirements and visa sponsorship denials. Both start off. Missing or ambiguous wording stays visible so a reader can check the original posting. There is no longer a filter for visa mentions alone (2026-12-28, amending Q28).
- **Fields can be changed freely.** Each field is one file in `fields/`; adding, deleting or rewording one needs no code and no test change (HANDOVER.md, "Changing fields").
- **Records.** Rulings made while building: [docs/decisions-step-1.md](docs/decisions-step-1.md) and [docs/decisions-step-2.md](docs/decisions-step-2.md). The second also lists the small defects still open.

## Open items

Work through these in order. Remove an item when it is done.

1. **Confirm that a scheduled run succeeds** (21:00 UTC daily), through the public API `https://api.github.com/repos/<owner>/<repository>/actions/runs` (look for a run whose `event` is `schedule`). Then tick Task 13 Step 6 and the first acceptance item in `docs/plan.md`. This is still open because every run so far was started by a push.
2. **Step 3: opportunities and news.** It needs its own plan, written from the design document ([docs/superpowers/specs/2026-11-27-morning-board-design.md](docs/superpowers/specs/2026-11-27-morning-board-design.md), "Step 3"). Name it `docs/plan-step-3.md`, in the form of [docs/plan-step-2.md](docs/plan-step-2.md). **Before step 3's feeds are read,** fix the findings marked "Before any further free-text source" at the end of [docs/decisions-step-2.md](docs/decisions-step-2.md): the pay field and the workplace setting as attributes of the item, the breaker keyed by host, duplicate ids in one feed, `HTTPS://` in capitals, and one bad entry failing its whole feed.
3. **Step 4: feedback and insights,** after step 3. It also needs its own plan.

## Waiting on the user

Everything here is optional except the first question, which only the user can answer. The board works without any of it.

1. **Should roles that say they are unpaid be hidden again, or shown with the sentence quoted as now?** "Roles must be paid" was the user's own decision; the board now hides nothing for its words (QUESTIONS.md Q28). Hiding by wording also hid paying jobs: "Unpaid Claims Specialist" is a salaried role, and "We do not offer unpaid internships; all interns are paid" hid a paying internship. Showing them means an unpaid role can appear on the page, with its sentence quoted for the reader to skip.
2. **A 사람인 (Saramin) API key,** for Korean postings. The adapter is not built yet; it will be built once a key exists. It is not known whether a personal project is approved. Steps (from the research of 2026-11-30, not re-confirmed):
   1. On the 사람인 open API site, `https://oapi.saramin.co.kr/`, apply for use (이용신청).
   2. Wait for approval. The time is not stated on the site. The site's FAQ is at `https://oapi.saramin.co.kr/help`.
   3. Sign in, and register an app under [Application] > [앱 등록].
   4. Read the key in the app list ([내 앱리스트]).
   5. Store it as the repository secret `SARAMIN_KEY`: on GitHub, the repository's Settings → Secrets and variables → Actions → New repository secret. Never put the key in a file in the repository.

   The site's rules (read in the research of 2026-11-30): up to 500 posting calls a day, the key is not to be shared, no resale (from a summarising fetch, not re-confirmed). Until the key exists, the page lists 사람인 as disabled ("no key").
3. **A USAJOBS API key,** for US federal postings. Request it with the form on the USAJOBS developer site, `https://developer.usajobs.gov/apirequest/`; the key is sent by e-mail. Nothing is built for it yet. Federal roles are mostly open to US citizens only, so the board would have to show who may apply. The research notes say the API wants the registered e-mail address in a request header, which clashes with this project's rule that no address reaches a server; that needs a decision when the adapter is built.
4. **Hacker News: allow or keep link-only.** Allowing it means reading the official API; QUESTIONS.md Q30 says what that would bring and cost.
5. **Workday: reverse the link-only decision or keep it** (QUESTIONS.md Q23). It decides whether universities on Workday are read or only linked.
6. **Quotations instead of verdicts:** reversible (QUESTIONS.md Q28).
7. **Short excerpts from NeuroStars posts:** off; the user may allow them (QUESTIONS.md Q29).

## Decisions

- `main` is the published branch. Every push to it runs the tests; a push that changes code, config or a field file also rebuilds the board, and a records-only push does not. (During the first build, work happened on a local branch named `step-1` and was pushed to `main`.)
- The first upload came early, as the plan's "Order for the deadline" says, because the first development machine was temporary.
- Rulings made while step 1 was built are in [docs/decisions-step-1.md](docs/decisions-step-1.md); those of step 2 are in [docs/decisions-step-2.md](docs/decisions-step-2.md).
- Requests use the generic User-Agent `morning-board/0.1 (personal job board; polite)`, so no account name, address or repository link reaches any employer's server.
- Commits use the GitHub no-reply identity, so no personal e-mail address enters the public history.
- Tests run as `uv run python -m pytest`, a form that works on every platform.
- Workday stays link-only (2026-11-30): its terms do not clearly permit reading, so the project's rule for unclear terms applies. See SOURCES.md.
- Hacker News stays link-only (2026-11-30), and so do the other boards the two probes asked about, except NeuroStars. See SOURCES.md, "Probe verdicts", and QUESTIONS.md Q29 and Q30.
- The board quotes a posting's own words about visas and pay instead of judging them (2026-11-30, QUESTIONS.md Q28).
- The upload joined the repository's own first commit by a merge; nothing was overwritten.
- A privacy test fails the build if a tracked file is a CV, lives under `private/`, or holds an e-mail address outside a short allowed list.

## Dependencies

- `httpx`: HTTP client with a mock transport for tests.
- `pyyaml`: field and config files.
- `selectolax`: HTML to plain text.
- `python-dateutil`: date parsing.
- `pytest`: tests.
- `feedparser`: RSS and Atom parsing for the feed adapter (boards such as NeuroStars).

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
- One daily run starts no new request after 8 minutes, and stops asking a provider after 3 employers (or boards) of one kind in a row fail because its host is struggling (timeout, transport error, 429 or 5xx). Employers not asked keep yesterday's postings, marked stale. The job's limit is 20 minutes.
- A posting carried from an earlier run is dropped after 7 days, and its score decays like a fresh one's.
- If the previous board cannot be downloaded for any reason other than a 404, the daily job stops and the published board stays as it is.
- The page shows by default only cards with a keyword in the title; the others are counted under the list and one click shows them (QUESTIONS.md Q27).
- Visa and pay are quotations of the posting's own words, not verdicts (QUESTIONS.md Q28); the remote badge comes only from the provider's workplace setting and the location line. "Unknown" is common and honest. A card with no visa or pay line means only that the board found no such wording, except a card from a job board: its posts are not quoted, so it never shows a pay line and gives only a count of visa sentences. Nothing hides a job as unpaid. A quote is an excerpt, usually one sentence: it is marked "… " or " …" wherever the posting's line goes on, a limit in a neighbouring sentence is not quoted with it, and the page note says what the mark means.
- A visa quote can be noise: in the first live run of 2026-11-30, 1 of 43 quoted cards was quoted for "executive sponsors" beside the word "work", which is accepted. Four more were quoted only for "CPT" used as the medical billing code; the bare "CPT" was then replaced by "curricular practical training", and the published board then had 39 cards with a visa quote (counted from `data/jobs.json`). The vocabulary is in `config/visa.yaml`.
- Board postings carry no employer and no place of their own, so a NeuroStars card says "employer not stated" and its place is unknown. The feed is mostly postdoc, PhD and faculty posts; few fit the user's fields.
- Korean coverage is thin: 16 postings in the published board on 2026-11-30, 13 of them from one company. Academic coverage is thin as well: 9 cards matched the academic neuroscience field, from 6 sources. Both wait on the user's choices above.
- The review of step 1 and its minor findings that are still open are in [docs/review-step-1.md](docs/review-step-1.md); the review of step 2 is in [docs/review-step-2.md](docs/review-step-2.md), and the step 2 findings still open, each with its condition, are at the end of docs/decisions-step-2.md.
