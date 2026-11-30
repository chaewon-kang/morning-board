# Morning Board — Step 2 Implementation Plan: breadth

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add job boards and feeds as a second, clearly labelled kind of source, so the board shows more academic, UK, Korean and visa-explicit postings without weakening what its labels mean.

**Architecture:** Step 1 reads employers' own hiring pages. Step 2 adds "boards": feeds and one discussion thread, declared in `config/boards.yaml`, fetched by two new adapters, and shown as "via <board> · not verified" unless the feed is an employer's own. A posting found both ways keeps its direct form. Sources this network cannot reach are checked from a GitHub runner by a small probe.

**Tech Stack:** as step 1 (Python 3.12, `uv`, `httpx`, `pyyaml`, `selectolax`, `python-dateutil`, pytest; vanilla page; GitHub Actions), plus `feedparser` for RSS and Atom.

**Spec:** [docs/superpowers/specs/2026-11-27-morning-board-design.md](superpowers/specs/2026-11-27-morning-board-design.md), sections "Origin and trust", "Sources" and "Step 2 — breadth". Source research: [docs/research/step-2-sources.md](research/step-2-sources.md). Step 1's plan, for conventions: [docs/plan.md](plan.md). Start from [docs/HANDOVER.md](HANDOVER.md) on a new machine.

## Global Constraints

- Everything in step 1's Global Constraints still binds: never label on a guess; public sources only; polite generic client (`morning-board/0.1 (personal job board; polite)`, one request per host every 2 seconds, 20-second timeout, at most 2 retries, no retry on 401 or 403); never LinkedIn or Indeed; never work around a block or a failed connection; privacy rules; `npm test` before every commit; field-notebook commit messages; decisions recorded in `STATUS.md` and `QUESTIONS.md`.
- **The bar for a source (QUESTIONS.md Q23):** read by program only if the listings are public without a login, there is an official API or feed meant for programs or robots rules allow the path, the site's terms do not forbid automated reading, and it can be read with a handful of requests a day. Unclear terms mean link-only. Every accepted board records its robots and terms evidence, with the date, in `SOURCES.md`.
- **Origin is never upgraded.** A posting from a board is `origin: "board"` and reads "via <board> · not verified" on the page, even when the thread or feed says employers post there themselves. Only a feed published on an employer's own domain for its own jobs is `origin: "direct"`.
- **Direct wins.** When the same posting arrives from an employer's page and from a board, the board copy is dropped.
- Regions and fields are unchanged: `KR`, `US`, `CA`, `UK`, `GLOBAL`, `OTHER`, `UNKNOWN`; continental Europe is `OTHER`. A board that is mostly continental Europe is not added.
- The exported JSON stays `schema: 1`; new keys are additions, and yesterday's published board must still be readable by today's code.
- Tests never use the network. Real fixtures come from one polite request each, trimmed by deleting whole entries only.
- Some hosts cannot be reached from the first development network. Such a host is checked through the probe (Task 1) or recorded as "not confirmed"; nothing is assumed about it.

## Review Focus

1. **A board posting passes itself off as direct, or a board's convention is over-read.** A thread token such as `VISA` must mean exactly what the thread's own rules say and nothing more. Pinned in Tasks 2 and 4.
2. **A feed changes shape or returns a login or error page with status 200.** It must show as failed, keep yesterday's postings as stale, and never look healthy. Pinned in Tasks 3 and 4.
3. **Free text from strangers.** Feed and thread text is rendered as text; links that are not http(s) are dropped; a hostile entry cannot break parsing of its siblings. Pinned in Tasks 3 and 4.
4. **The same job twice.** A posting on a board and on the employer's page appears once, as direct; two different jobs with similar titles at one employer are not merged. Pinned in Task 5.
5. **An item with no employer or no place.** Board items often lack both. The card must say so honestly ("employer not stated"), and the place must be `UNKNOWN`, never a prior borrowed from the board. Pinned in Tasks 2 and 3.

---

## File map

| Path | Responsibility |
| --- | --- |
| `scripts/probe.py`, `.github/workflows/probe.yml`, `probe/targets.txt` | Read named addresses from a GitHub runner and commit the answers to a probe branch |
| `config/boards.yaml`, `morning_board/models.py`, `config.py` | Board declarations, the `Board` type, loading |
| `sources/feed.py`, `sources/hn.py` | RSS/Atom adapter; Hacker News "Who is hiring" adapter |
| `morning_board/dedupe.py` | Dropping board copies of direct postings |
| `morning_board/pipeline.py`, `export.py`, `validate.py` | Boards in the daily run and in the exported files |
| `public/js/logic.js`, `app.js` | Board label on cards, boards in the footer |
| `config/employers.yaml` | More employers on the three systems already read |
| `SOURCES.md`, `STATUS.md`, `QUESTIONS.md`, `JOURNAL.md` | Evidence, state, decisions, notes |

**Order:** Task 1 first (its answers decide Task 6). Tasks 2 → 3 → 4 → 5 in order. Task 6 needs Tasks 1 and 3. Tasks 7 and 8 are independent of the rest. Task 9 last.

---

### Task 0: Label rules hardening

- [x] A second review of step 1's fix round found the label rules still letting unsupported wording through (an applicant's "Does your current employer sponsor your visa? Yes" read as sponsorship stated). The ways to say yes were cut to a few tight shapes, a limit on the next sentence or line cancels an offer, and the provider and the location must agree on the remote badge.
- [x] The standing adversarial corpus is `tests/fixtures/classifiers/adversarial.yaml`, run by `tests/test_adversarial.py`; every future change to a classifier keeps it green.

### Task 1: A probe that reads addresses from a GitHub runner

**Files:**
- Create: `scripts/probe.py`, `.github/workflows/probe.yml`, `probe/README.md`, `tests/test_probe.py`
- Modify: `tests/test_workflows.py`, `.gitignore` (nothing under `probe/` is ignored on probe branches; on `main` only `probe/README.md` exists)

**Interfaces:**
- Produces: `python scripts/probe.py TARGETS_FILE OUT_DIR` reads one address per line (`#` comments allowed), makes one GET per address through `PoliteHttp` rules (generic User-Agent, 2 seconds per host, no retry on refusal), and writes `OUT_DIR/<nn>.json` with `{"url", "status", "content_type", "final_url", "bytes", "body_head"}` (`body_head` is the first 30,000 characters as text; non-text bodies give `""`) plus `OUT_DIR/index.json`. A transport failure is recorded (`"status": null, "error": "<type>"`), never raised.
- `probe.yml`: triggers on `push` to branches `probe/**` only; permissions `contents: write`; steps: checkout, set up `uv`, `uv sync --frozen --no-dev`, run the probe on `probe/targets.txt` into `probe/results/`, commit `probe/results/` back to the same branch with the workflow's own identity. It never touches `main` and never publishes Pages.

- [x] **Step 1:** Write failing tests with `httpx.MockTransport`: a 200 text answer is recorded with its head; a 404 is recorded with status 404; a transport error is recorded with `status` null; a binary answer has an empty `body_head`; comment and blank lines in the targets file are skipped; an address that is not http(s) is recorded as refused without a request. In `tests/test_workflows.py`: `probe.yml` triggers only on `probe/**`, its only permission is `contents: write`, it uses no action outside the six already allowed, and it has no Pages step.
- [x] **Step 2:** Run the tests. Expected: FAIL. Implement. Run again. Expected: PASS. `npm test`. Commit and push to `main`.
- [x] **Step 3:** First real probe. On a branch `probe/2026-11-30-sources`, write `probe/targets.txt` from section 5 of the research file, limited to: the `robots.txt`, terms page and feed addresses of jobs.ac.uk, the UK university feeds (Lancaster, Derby, Royal Holloway, Brighton, LSHTM, Surrey), BRIC BioJob, NeuroStars terms, Hacker News guidelines and the Algolia API page. Push the branch, wait for the run (public API: `/actions/runs?branch=<branch>`), `git fetch` the branch, and read `probe/results/`.
- [x] **Step 4:** Record in `SOURCES.md`, per source: what the robots rules and terms say (quote the lines that matter), the feed's item fields, and the verdict under the bar: accepted as a board, accepted as an employer's own feed, link-only, or rejected. Commit on `main`.

Two probes ran on 2026-11-30, with a longer address list than Step 3 names: `probe/2026-11-30-sources` (36 addresses) and `probe/2026-11-30-terms` (6, the Hacker News terms and the BRIC guide in full). Their verdicts are in `SOURCES.md`, "Probe verdicts".

### Task 2: Boards as a kind of source

**Files:**
- Create: `config/boards.yaml`, `tests/test_boards.py`
- Modify: `morning_board/models.py`, `config.py`, `classify.py`, `export.py`, `validate.py`, `public/js/logic.js`, `public/js/app.js`, `tests/js/logic.test.mjs`, the sample fixtures

**Interfaces:**
- Produces:

```python
# models.py (frozen dataclass)
class Board:
    id: str              # lower-case hyphenated, unique
    name: str            # shown on the page
    kind: str            # "feed" | "hn"
    url: str             # the feed address for kind "feed"; "" for "hn"
    origin: str          # "board", or "direct" for an employer's own feed
    org: str             # the employer's name when origin is "direct", else ""
    region: str | None   # a region code only for an employer's own feed, else None
    why: str; verified: str; verified_result: str
# Item gains
    source_name: str = ""    # the board's name for items that came through a board
# config.py
def load_boards(root: Path) -> list[Board]    # config/boards.yaml; an invalid entry raises ConfigError naming the file
# classify.py
def classify_item(item, employer, rules, *, prior: str | None = None) -> Item   # prior is used when no employer is given
```

- Exported items gain `source_name` (empty for employer postings). `meta.json` gains `boards: [{id, name, kind, origin, status, count, reason}]`.
- The page: a board item's origin badge reads `via <source_name> · not verified`; an item whose `org` is empty shows `employer not stated`; the Sources footer lists each board after the hiring systems.

- [x] **Step 1:** Write failing tests: a valid `boards.yaml` loads; `origin: direct` without `org`, or `origin: board` with a `region`, raises `ConfigError`; an item from a board with no location and no employer is `UNKNOWN` (no prior is borrowed from a board whose `region` is `None`); export carries `source_name` and the `boards` rows; `validate_export` accepts a board from before this change. JavaScript: the badge text for a board item; `employer not stated`; yesterday's board without `source_name` still renders.
- [x] **Step 2:** Run. Expected: FAIL. Implement. `config/boards.yaml` starts as an empty list. Run. Expected: PASS. `npm test`. Commit.

### Task 3: A feed adapter, first real board: NeuroStars

**Files:**
- Create: `sources/feed.py`, `tests/sources/test_feed.py`, `tests/fixtures/feed/neurostars.xml`
- Modify: `pyproject.toml` (`feedparser`), `sources/__init__.py` only if the registry needs the new name, `morning_board/pipeline.py`, `tests/test_pipeline.py`, `config/boards.yaml`, `SOURCES.md`

**Interfaces:**
- Consumes: `Board`, `Item`, `html_to_text`, `PoliteHttp`, `SourceParseError`, `check`.
- Produces: `sources/feed.py` with `SYSTEM = "feed"`, `KIND = "job"`, `METHOD = "rss"`, `parse(body: bytes, board: Board) -> list[Item]`, `fetch(board: Board, http: PoliteHttp) -> list[Item]`. `Item.id = f"feed:{board.id}:{<entry id or link>}"`, `source_id = f"feed:{board.id}"`, `origin = board.origin`, `org = board.org`, `source_name = board.name` when origin is `board`. `location_raw` is `""` unless the feed carries a location element. `posted_at` from the entry's published or updated time, UTC.
- `run_daily` fetches every board after the employers through the same `check`, breaker and budget, with carry-over on failure exactly as for employers.

- [x] **Step 1:** NeuroStars' terms were read in Task 1. If they forbid automated reading, stop this task's NeuroStars part, record link-only, and use the next accepted feed from Task 1 as the first real board. Otherwise capture `https://neurostars.org/tag/jobs.rss` with one request and trim to five entries.
- [x] **Step 2:** Write failing tests: every entry parsed; first entry's title, link and UTC time; text has no tags; `origin`, `source_name` and ids as above; an entry without a link is skipped; a feed where every entry is unusable raises `SourceParseError`; an empty feed returns `[]`; an HTML page with status 200 ("please sign in") raises `SourceParseError`; a `javascript:` link is dropped; a title with markup comes out as text. Pipeline: a failing board keeps yesterday's items as stale; a healthy board's items appear with `source_name`.
- [x] **Step 3:** Run. Expected: FAIL. Implement. Add NeuroStars to `config/boards.yaml` with its evidence. Run. Expected: PASS. `npm test`. Commit.

### Task 4: Hacker News "Who is hiring"

**Files:**
- Create: `sources/hn.py`, `tests/sources/test_hn.py`, `tests/fixtures/hn/threads.json`, `tests/fixtures/hn/comments.json`
- Modify: `config/boards.yaml`, `config/visa.yaml` or `classify.py` (thread convention), `tests/test_classify.py`, `SOURCES.md`

**Interfaces:**
- Produces: `sources/hn.py` with `SYSTEM = "hn"`, `find_thread(body: bytes) -> str` (the id of the newest story by the hiring account whose title starts "Ask HN: Who is hiring?"), `parse_comments(body: bytes, board: Board, story_id: str) -> list[Item]`, `fetch(board, http)`. Addresses: `https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=10`, then `https://hn.algolia.com/api/v1/search?tags=comment,story_<id>&hitsPerPage=1000&page=<n>`.
- One item per **top-level** comment (its parent is the story). First line split on `|`: the first part is `org`; the part that names a role is the title (the whole first line when none is clear); the remaining parts joined with `"; "` are `location_raw`. `url` is `https://news.ycombinator.com/item?id=<comment id>`. `description_text` is the comment as plain text.
- **Thread convention:** the thread's own rules say to add `REMOTE`, `INTERNS` and/or `VISA` "when that sort of candidate is welcome". A standalone upper-case `VISA` part in the first line therefore gives sponsorship `yes`; `NO VISA` or "no visa" gives `no`. This applies only to items whose `source_id` starts with `hn:`. Quote the rule text from the real thread in `SOURCES.md`.

- [ ] **Step 1:** Capture the two real answers (one request each), trimmed to five threads and to ten comments that include a reply, a `VISA` header, a remote header and one with no pipes.
- [ ] **Step 2:** Write failing tests: the newest hiring thread is found and "Who wants to be hired?" is ignored; a reply to a comment creates no item; `org`, title, `location_raw`, link and time of a real comment; `VISA` in the header gives `yes` and the word "visa" inside the body alone does not; `NO VISA` gives `no`; a header without pipes gives an item with empty `org`; not-JSON and reshaped answers raise `SourceParseError`; no comments returns `[]`.
- [ ] **Step 3:** Run. Expected: FAIL. Implement. Add the board to `config/boards.yaml`. Run. Expected: PASS. `npm test`. Commit.

Not built: the Hacker News site terms ban robots and data gathering and do not say the official interface is exempt, so Hacker News stays a link.

### Task 5: Direct wins

**Files:**
- Create: `morning_board/dedupe.py`, `tests/test_dedupe.py`
- Modify: `morning_board/pipeline.py`, `export.py` (`counts.dropped_duplicate`)

**Interfaces:**
- Produces: `drop_board_copies(items: list[Item]) -> tuple[list[Item], int]`. A board item is dropped when a direct item has the same canonical URL (scheme and host lower-cased, fragment and tracking parameters removed, trailing slash ignored), or the same normalized employer name and a title similarity of at least 0.95 (`difflib.SequenceMatcher` on normalized titles). Board items with an empty `org` are compared by URL only. Direct items are never dropped; two board items are never merged with each other.

- [ ] **Step 1:** Write failing tests: same URL with a tracking parameter is dropped; same employer and same title is dropped; same employer, "Research Technician I" against "Research Technician II" is kept; different employer, same title is kept; an empty `org` is kept unless the URL matches; the count is returned.
- [ ] **Step 2:** Run. Expected: FAIL. Implement and wire into `run_daily` before matching. Run. Expected: PASS. `npm test`. Commit.

Not built: the only board read so far (NeuroStars) carries no employer names, so there is nothing to compare a direct posting with.

### Task 6: The feeds the probe approved

**Files:**
- Create: one real fixture per accepted feed under `tests/fixtures/feed/` (taken from the probe's results), a parametrized test per feed in `tests/sources/test_feed_real.py`
- Modify: `config/boards.yaml`, `sources/feed.py` only if a real feed needs a field the adapter does not read, `SOURCES.md`

- [ ] **Step 1:** For each source Task 1 accepted (candidates: jobs.ac.uk subject feeds for neuroscience, biological sciences and computer sciences; the UK universities' own feeds; BRIC BioJob), add a `boards.yaml` entry. A university's own feed is `origin: direct` with `org` and `region: UK`. jobs.ac.uk and BRIC are `origin: board`.
- [ ] **Step 2:** For each, a test on its real fixture pins the count, the first entry's title and link, and where the feed carries them the employer and place. Extend the adapter with tests first if a real feed carries the employer or place in an element it does not yet read.
- [ ] **Step 3:** `npm test`. Run `uv run python fetch.py` if the hosts are reachable from the current network; otherwise push and read the published `meta.json`. Record per board: items fetched, items matched per field. A board that yields nothing relevant for the five fields over the run is removed again and recorded as such. Commit.

Not built: the UK university feeds' terms were not read and the feeds fit the fields poorly, so the six universities are links.

### Task 7: More employers on the systems already read

**Files:**
- Modify: `config/employers.yaml`, `SOURCES.md`

- [x] **Step 1:** From section 3 of the research file, add the employers whose identity was shown by their own board content. Korean employers get `region: KR`. Skip any whose postings are only in continental Europe.
- [x] **Step 2:** `uv run python scripts/verify_employers.py --write` until it exits 0; an entry that is not `ok` becomes link-only or is removed. `tests/test_employers.py` passes unchanged. `npm test`. Commit.

### Task 8: Carried over from the step 1 review

**Files:**
- Modify: `morning_board/classify.py`, `tests/test_classify.py`

- [x] **Step 1:** When the provider's workplace type and the location text name different arrangements (for example the location says "Remote US" and the provider says Hybrid), the remote value is `unknown`. Tests first: that case gives `unknown`; agreement between the two gives the agreed value; either one alone still decides.
- [x] **Step 2:** `npm test`. Commit.

Done as part of Task 0 (label rules hardening).

### Task 10: Quote the posting instead of judging it

- [x] The board stops inferring visa, pay and remote verdicts from prose: a card quotes at most two of the posting's own sentences about visas, and the stated pay from the employer's own pay field or a tight pay line; the remote arrangement comes from the provider's setting and the location line only. No rule hides a job as unpaid (since fix round 2).
- [x] The sponsorship score factor and the "hide no sponsorship" filter are gone; "mentions visas only" is new. The export keeps `schema: 1`, a constant `sponsorship: "unknown"`, and reads yesterday's board. The region reader sets arrangement words aside and keeps a bare "CA" open.
- [x] The adversarial corpus became an extraction corpus with the task 0 review's sentences added; the 41 real excerpts are asked only whether the ones about visas are quoted (`tests/test_visa_excerpts.py`). Decision: `QUESTIONS.md` Q28.
- [x] Fix round 1 after review: a sentence ends only where certain; boilerplate words never hide a visa sentence; quotes are ranked and the ones left out counted (`visa_more`); no "not mentioned" line, with a footer note instead; a pay line is quoted whole; a description's "unpaid" sentence is quoted.
- [x] Fix round 2 after re-review: a sentence ends only after a lowercase word with brackets closed; a long unit is quoted as a window around its visa wording; hyphens are read alike; five ranks, with noise never counted; nothing hides a job as unpaid, not even the title; the page says a quote is an excerpt.
- [x] Fix round 3: a quote is marked "… " or " …" wherever it does not reach its line's ends, so a wrong guess about a sentence's end is never silent; a sentence the window cannot cut gives up its slot and is counted; `classify_pay` takes only the text; the page note explains the mark.

### Task 11: Let the field files change without turning the checks red

- [x] The five seed fields are frozen in `tests/fixtures/fields/` (`seed_root` fixture); every test that names a field or pins its words, weights, `sources` or count reads the copy, not the live `fields/`.
- [x] One test checks that the live folder is well-formed (every file loads, every pattern compiles and runs) without naming a field. One proof on a copy of `fields/` and `config/` adds, deletes and rewords a field, with an employer still naming the deleted slug, and the board matches, exports and validates. The page's handling of a vanished remembered field has a test.
- [x] `docs/HANDOVER.md` has a "Changing fields" section.

### Task 9: Records and acceptance

- [x] `SOURCES.md` holds the probe verdicts per source, with the robots and terms evidence. `docs/decisions-step-2.md` gathers the rulings of step 2 and the small findings still open. `QUESTIONS.md` Q29 to Q32 say which boards were accepted and refused, why Hacker News is link-only, why Tasks 5 and 6 were not built, and what 사람인 and USAJOBS need. (The Hacker News `VISA` convention was never built, so it is not a decision; Q30 says what it would be.)
- [x] `STATUS.md` is rewritten for a new session, with the exact steps to request a 사람인 key and a USAJOBS key. `docs/HANDOVER.md` is complete for another computer or another Claude account. `JOURNAL.md` has a dated entry.
- [x] Checks and Daily board succeeded on GitHub for the published commit `66fdcd0` (read from the public API on 2026-11-30), and the published `meta.json` shows the NeuroStars row `ok` with 17 items.
- [x] After the records were pushed, Checks and Daily board were confirmed again: both succeeded for `9e4d62e` (public API, 2026-11-30).

### Fix wave after the whole-project review

The review of 2026-11-30 (`docs/review-step-2.md`) found four Important issues and a list of smaller ones. One wave fixed them.

- [x] A broken character (half an emoji) in a posting no longer stops the board: text is cleaned where it enters and again when the files are written.
- [x] The field tests read the frozen copy; only the well-formed check reads the live `fields/` folder. The reviewer's three edits leave the field tests green on a scratch copy.
- [x] A board's posts are not quoted unless its entry says `excerpts: true`; NeuroStars says false. A card with visa sentences but no quote says how many, and "mentions visas only" keeps exactly the cards with a visa line.
- [x] The boards the page does not read are listed in its footer with their links and reasons (`kind: link`); the `hn` kind is gone.
- [x] An inline bullet no longer ends a quote; the sentence splitter is linear.
- [x] The page note, "global" as a place, Victoria and Guelph, the regions file check, long feed titles and ids.
- [x] Records-only pushes do not rebuild the board; the checks skip probe branches.
- [x] The records: `docs/review-step-2.md`, the open findings with their conditions, the first question to the user in `STATUS.md`.
- [x] After the re-check: a board's carried postings lose their quotes, the page note says board posts are not quoted, and two records and two link reasons now say only what was seen.

## Step 2 acceptance

Checked on 2026-11-30 against the published board at `https://<owner>.github.io/<repository>/data/` and the run list of the public API.

- [x] At least one board is published and healthy, and its cards read "via <board> · not verified". `meta.json` has one `boards` row: NeuroStars, status `ok`, 17 items. `jobs.json` has 17 items whose `origin` is `board`, all with `source_name` NeuroStars; the page's badge rule (`originBadge` in `public/js/logic.js`) turns that into "via NeuroStars · not verified". The live page itself was not opened.
- [ ] A posting present both directly and on a board appears once, as direct. **Not ticked:** Task 5 was not built. NeuroStars names no employers, so no such posting could arise yet.
- [x] Every accepted board has its robots and terms evidence in `SOURCES.md`; every refused one has its reason. `SOURCES.md`, "Probe verdicts", covers each board the probes asked about; boards that were not probed are in the research note.
- [x] The published board has postings for Korea. 16 items in `jobs.json` have region `KR` (Coupang 13, TwelveLabs 2, Sendbird 1).
- [x] `STATUS.md` names the next step; nothing personal is in the repository or on the page. `STATUS.md` names step 3 as the next step. The privacy test passes in `npm test`, and the files written in this task were read for names, contact details and employers of the user: none.

## Not in this step

- 사람인 and USAJOBS adapters: each needs a key only the user can request. They are built when a key exists.
- Sources that stayed link-only (HigherEdJobs, Nature Careers, Science Careers, the Society for Neuroscience job board, 잡코리아, 하이브레인넷, Workday-hosted universities).
- Opportunities and news (step 3), feedback and insights (step 4).
