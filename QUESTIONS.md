# Morning Board — Provisional Decisions for Brainstorming

Recorded 2026-11-27, Asia/Seoul, while writing [docs/plan.md](docs/plan.md).

The user initially delegated unresolved choices, then reopened Superpowers brainstorming on 2026-11-27 to answer questions one at a time. Entries are agent proposals unless explicitly marked confirmed. Revisit them individually and record the user's answers; related choices within an entry may need separate questions. The brief remains the baseline until the user agrees to changes. No source research, implementation, test run, Git initialization, or deployment has happened in this planning pass.

## Why this exists

### Q00 — What is the board for?

**Confirmed (2026-11-27):** Recorded in neutral words in the design, [docs/superpowers/specs/2026-11-27-morning-board-design.md](docs/superpowers/specs/2026-11-27-morning-board-design.md), under "Why this exists" and "What the user decided". The user's own wording is kept out of the repository.

## Product and presentation

### Q01 — Relevance or exploration?

**Confirmed preference (2026-11-27):** Balanced exploration. The user's answer: "Balanced exploration would be great". Prioritize useful matches while leaving room for adjacent opportunities that could reveal a new direction.

**Still provisional:** Starting with all three fields and all regions selected; showing ten cards per stream, with eight top matches and up to two qualifying matches from fields/sources absent from those eight; providing Show more. The preference above does not approve these numerical or interface choices.

**Reason:** Balance immediate usefulness with discovery of fields and regions that interest the user. Preserve relevance while adding variety.

**Revisit:** After the first week of real feedback, or if the board feels noisy or repetitive. Initial weights and display counts are configuration choices, not hard product limits.

### Q02 — What does the Remote chip mean?

**Decision:** It selects GLOBAL availability. The separate remote-only filter selects remote work arrangements within the chosen country/global filters. US-only remote is still US. Unknown locations are visible with all regions selected and recoverable through an explicit option after narrowing regions.

**Reason:** Work arrangement and geographic eligibility are different facts. Combining them would conceal useful restricted-remote roles or imply that the user can work from Korea when that is not established.

### Q03 — How should multi-country and ambiguous regions work?

**Decision:** Add `eligible_regions` while retaining the brief's scalar `region`. Explicit US-and-Canada postings match either country and use `region=UNKNOWN` as the scalar value; render their known country tags instead of a misleading Unknown label. Ambiguous Americas/APAC wording alone does not prove GLOBAL or Korean eligibility. Only a single-country source prior may fill missing country data.

**Reason:** A single enum cannot represent multiple explicit countries. This is a deliberate conservative clarification of the brief's remote-location vocabulary; broad regional phrases must not collapse into worldwide access.

### Q04 — What constitutes sponsorship evidence?

**Decision:** Explicit visa sponsorship is required for yes. Relocation assistance or openness to international applicants alone means unknown. Explicit denial means no; contradictory explicit support/denial means unknown with an explanation. Keep unknown jobs visible and hide-sponsorship-no off initially.

**Reason:** This overrides the brief's weak positive examples in favor of its stronger rule: never guess yes. At least 40 labelled real examples must produce zero false-positive yes results before the classifier milestone passes. This fixture result is not a claim of universal accuracy.

**Superseded on 2026-11-30 by Q28:** the board no longer gives a sponsorship verdict; it quotes the posting's own sentences about visas.

### Q05 — What about courses, volunteering, deadlines, and missing event times?

**Decision:** Opportunities have extensible tags rather than a fixed subtype list. The humane-hour filter affects timed online events; untimed opportunities remain visible. Explicit `time_status` distinguishes known, unknown, and untimed cases, so a missing timestamp is not mistaken for an untimed course. An online event with no reliable time is stored but hidden by default with a recovery count. Date-only application deadlines are never converted into invented midnight event starts. Preserve separate optional deadline/end fields when sources provide them; archive after the known end, or after the start when no end exists.

**Reason:** Opportunities are broader than events, and calendar ambiguity must not silently remove relevant courses or invent attendance times. KST boundaries are inclusive at 08:00 and 23:30.

### Q06 — How much personalization belongs in v1?

**Decision:** Use explainable keyword/regex scoring, configurable kind weights, 14-day recency half-life, and a 0.25 sponsorship-no multiplier for explicitly non-KR jobs. The health-tech field requires both product/design and healthcare keyword groups. Feedback drives insights first; it does not silently change ranking.

**Changed on 2026-11-30 (Q28):** the 0.25 sponsorship-no multiplier is removed, with the verdict it read.

**Reason:** This avoids a feedback loop that prematurely hides unexplored fields. Record unknown posting dates honestly and apply a fixed 0.5 recency factor. Details show numeric rule scores, not match percentages.

### Q07 — How should visual details be settled?

**Decision:** Follow the supplied art direction: system serif headings, system sans-serif body text with Korean fallbacks, generous whitespace, no external font request required, quiet text badges, the three specified action icons, and persistent light/dark themes. Preserve Jobs / Opportunities / Read as separate sections; use ordinary tables and hairline sparklines for insights.

**Reason:** This satisfies the explicit visual direction without making font downloads or a framework part of the runtime. Judge the actual layout on desktop and mobile during the UI milestone.

## Data and reliability

### Q08 — What schema additions are justified?

**Decision:** Add `eligible_regions`, nullable `humane`, `time_status`, internal `description_text`, and optional `source_native_id` to support conservative classification and durable identity. Source provenance and ID aliases have their own storage records. Only add distinct deadline/end fields when actual opportunity fixtures require them. Version exported JSON and feedback documents.

**Reason:** Classification needs full plain-text evidence, multi-country filters need multiple values, and a title edit must not erase a save. Do not publish full internal descriptions/raw responses unnecessarily.

### Q09 — How do we avoid merging different jobs?

**Decision:** Exact canonical URL match first; retain semantic URL parameters. Fuzzy candidates need exact normalized organization, at least 0.95 title similarity, overlapping eligible regions, compatible role/location information, and no conflicting requisition IDs. Ambiguous candidates stay separate. Preserve all provenance and redirects from old item IDs.

**Reason:** A duplicate card is less damaging than merging distinct requisitions and corrupting feedback. Native provider IDs should survive title/URL edits.

### Q10 — Where does feedback live across local and hosted modes?

**Decision:** Use separate feed and personal-feedback SQLite databases locally. On Pages, use versioned browser storage with export/import. Persist local API submissions to a browser outbox before sending; retry by UUID. There is no automatic cross-device synchronization, account, or hosted write API.

**Reason:** Pages must remain static, and personal feedback must not leak into published data or CI artifacts. Independent feedback snapshots retain insights for expired listings. Quota/API failures must be visible; never acknowledge an event that was not stored.

### Q11 — How are insights counted?

**Decision:** Store selected field/region context and item/source/kind/keyword snapshots with each event. Count every click event; derive current reaction/save state from the latest applicable event. Count each event once overall, while field/region breakdowns may overlap and are labelled accordingly. On Pages, disclose that history belongs to this browser/device.

**Reason:** Multi-select filters and expired items otherwise create misleading totals. Imported retries must not inflate counts.

### Q12 — How should failed sources and old data behave?

**Decision:** Isolate source failures and retain the last successful data. Distinguish empty success, missing credentials, stale cache, forbidden access, and parser failure. Do not infer closure from an incomplete or failed response. After complete successful snapshots, absent jobs have a seven-day grace before default-view archival; explicitly closed/expired entries can leave the active view immediately. Preserve feedback-linked history.

**Reason:** A blocked request should not empty the board or falsely tell the user that jobs disappeared. Freshness and last-success times remain visible.

### Q13 — What are the initial fetching limits?

**Decision:** One concurrent request per host, two-second minimum interval, 20-second timeout, two retries maximum, 24-hour raw-cache TTL, and conditional requests where supported. Stricter source policies and Retry-After take precedence; do not retry forbidden/authentication failures. Bound initial ATS discovery at ten candidate companies per region and accept only verified slugs with real postings.

**Reason:** These are conservative project defaults, not claims about any provider's actual limits. Every provider's policy and endpoint must be verified before use.

### Q14 — What if a named source is unavailable or needs credentials?

**Decision:** Treat the list as candidates subject to verification. Record evidence, date, and rejection/disabled reason in SOURCES.md; continue with legitimate sources. Missing SARAMIN_KEY disables Saramin visibly. Do not invent slugs, fixtures, endpoints, or placeholder adapters to claim complete coverage.

**Reason:** Reliability and permitted access outrank nominal source count. Milestone reports must distinguish working integrations, unavailable external dependencies, and rejected candidates. No named source has been validated merely by appearing in this plan.

### Q15 — How can adapters be parallel while sources are proved in order?

**Decision:** Follow the brief's milestone ordering, including RSS in Milestone 1. Within the active milestone, workers may implement independent adapters against the frozen protocol. The coordinator accepts/promotes them in the listed order after individual fixture/live gates. Shared schema, database, pipeline, and export work has one owner.

**Reason:** This reconciles the brief's explicit parallel-adapter instruction with sequential reliability gates. No worker begins a later milestone's sources early or reverts another worker's changes.

### Q16 — How do exports stay consistent while a refresh is happening?

**Decision:** Write immutable generation directories, validate them, then atomically update the stable meta.json manifest. The browser loads files referenced by that one manifest. Keep the prior successful generation locally and preserve the existing deployment when a new generation fails validation.

**Reason:** Independently overwriting jobs, opportunities, news, and metadata can produce a mixed snapshot. Idempotency means stable item/feedback identity and content for identical inputs; actual fetch-attempt timestamps are allowed to change.

### Q17 — What happens to state in scheduled runs?

**Decision:** CI restores only its public feed-state database from the most recent successful compatible artifact, retained for 30 days. A missing/expired/corrupt artifact triggers a labelled cold rebuild. Local feedback never enters CI. Publish only the validated static site; schedule 06:00 KST daily, with manual dispatch and visible last-success time.

**Reason:** Runner disks are not the persistence design, and a schedule does not promise execution at an exact minute. State artifacts are separate from Pages assets. Verify current platform behavior and permissions during implementation; no hosting has been configured yet.

### Q18 — What does optional LLM scoring change?

**Decision:** Default off; cap at 20 uncached item-field pairs per daily run and 30 seconds per call. Cache by item, field, and prompt version. Validate structured results; use `v1_score * (1 + 0.25 * relevance)` for valid enrichment and preserve v1 for missing/invalid output. Apply the same diversity rule afterward. Never let source text change eligibility rules or execute commands.

**Reason:** The app must run without Claude installed or authenticated, and enabling tagging should not create an unbounded number of paid calls. A relevance value is not a calibrated job-match percentage.

## Workflow and scope

### Q19 — How do npm test and the Python stack fit together?

**Decision:** During foundation implementation, create a minimal package.json and Node script that run pytest plus Node's built-in browser-logic tests and return nonzero if either fails. Node/npm are developer tools; ordinary macOS clone-and-run requires Python/uv and make, with no frontend compilation step.

**Reason:** This honors CLAUDE.md's explicit pre-commit command while keeping the brief's Python/vanilla architecture. No fake passing test script is acceptable. There is no runnable test harness yet, and no commit is made during this planning-only task.

### Q20 — Should a separate spec, Git setup, or implementation start now?

**Superseded process decision:** The user has reopened the regular Superpowers brainstorming workflow. Resume questions one at a time, then review the design and revise the written plan before implementation. The original decision below is retained only as history; its instruction to skip further review no longer applies.

**Decision:** Write the requested plan directly from BRIEF.md and this decision record. Do not add another approval round or duplicate specification. Do not initialize Git, scaffold code, install dependencies, create execution journals, or deploy in this pass. Those steps belong to later implementation tasks; this request authorizes planning only.

**Reason:** The user explicitly ended further brainstorming and delegated unresolved choices, while the standing instruction is not to build yet. There is no existing Git repository to commit into. BRIEF.md and CLAUDE.md stay unchanged.

### Q21 — How far does autonomous source discovery run?

**Decision:** After Milestone 5, process one bounded discovery batch: choose the thinnest field × region cell, research 3–5 candidates, and record measured yield. Stop adding to a cell after two consecutive additions produce under 5% unique new items, using the same seven-day measurement window. A new cycle is separate follow-on work, not an endless loop.

**Reason:** This preserves the brief's learning cycle and stopping rule without pretending that yield is knowable before real runs. Missing measurement time is recorded as pending evidence, not a guessed result.

### Q22 — What is sufficient evidence for portability and deployment?

**Decision:** Require a clean macOS run, a successful remote workflow, and a check of deployed Pages separately. Windows/Linux tests alone do not prove macOS support. If credentials, repository settings, hardware, or elapsed measurement time are unavailable, finish independent work and list the exact outstanding verification in STATUS.md.

**Reason:** Autonomous implementation does not justify claiming unperformed validation or fabricating external access. The current Windows workspace does not change the requested macOS target.

## Reviewer questions on the design (2026-11-27)

A reviewer read the design before building started. The user had asked for building to begin, so each question has an interim decision the user may reverse. Full reasoning is in the design's "Answers to the reviewer's questions".

### Q23 — What counts as "permitted" for a hiring system with no documented API?

**Interim decision:** The brief's bar. Public without login, robots rules allow the path, terms do not forbid reading public listings by program, polite requests. Anything else is link-only, including sources whose terms are only vaguely worded. If universities fail the bar, step 1 is still done when research institutes on Greenhouse, Lever or Ashby give direct academic postings, and `STATUS.md` says academic coverage is thin.

**Why it is the user's to reverse:** it is a risk-tolerance call. A looser bar would fetch university postings directly.

**Outcome (2026-11-30):** applied to Workday: its terms do not clearly permit reading, so employers on Workday stay link-only. The user may reverse this. See SOURCES.md.

### Q24 — How long is the development machine available, and what does work continue on?

**Interim decision:** Treat "a few days" as two. Upload as soon as one adapter, the pipeline, the page and the workflows exist; widen afterwards. Assume no next machine, so step 1 must run unattended.

**Update (2026-11-30):** the first upload happened on 2026-11-30 and the board is published.

### Q25 — What is public, and under which name?

**Interim decision:** Requests to employers carry a generic client name with no account name or address. Commits carry the GitHub no-reply address. Nothing is uploaded until the user confirms whether the brief, design, journal and this file may be public next to the job list. Default offered: a public repository with neutral documents. Alternative: a private repository for code and notes, publishing only the built page to a second public repository.

**Status:** settled. The user answered on 2026-11-30: one public repository with neutral documents.

### Q26 — Do the brief's general US, Canada and remote job boards still stand?

**Interim decision:** No. Remote OK, We Work Remotely, Himalayas, Jobicy and Built In are dropped as the unverified pool. Step 2 considers Hacker News "Who is hiring", Canada Job Bank, and academic and specialist boards, all as board origin.

**Outcome (2026-11-30):** see Q29 to Q31.

### Q27 — Should a match need a keyword in the title?

On real data, postings at neurotech and health companies can match a field only because the company's own description mentions EEG, FHIR or similar words (for example a warehouse role at a biosignal company).

**Interim decision:** Leave matching as it is and let the user judge after using the board. The simplest tightening would be to require at least one keyword in the title.

**Why it is the user's to reverse:** it trades fewer irrelevant cards against the risk of missing a relevant one.

**Interim decision changed on 2026-11-30:** a whole-project review counted 213 of the 321 published cards (two thirds) matching their field with no keyword in the title, among them a returns processor, a legal counsel and an IT support engineer shown under Medical AI because the employer's standard paragraph mentions AI and healthcare. Description-only matches are now hidden by default behind a visible count ("<n> more match only in the description · show"). Each exported match says whether the title was hit (`title_hit`). The "title matches only" chip turns the filter off with one click and the page remembers the choice; the user may also reverse the default.

### Q28 — Verdicts or quotations for visa, pay and remote?

**Decision (2026-11-30):** quotations. A card shows at most two of the posting's own sentences about visas ("visa: “…”", or the visa types it names), and the stated pay only when it comes from the employer's own pay field or a line under a pay heading ("pay: “…”"). The remote arrangement comes only from the hiring system's workplace setting and the location line. Nothing hides a job as unpaid, not even its title (as amended below).

**Reason:**
- Four rounds of rules that read prose were each broken by new sentences ("We sponsor conference travel; visa holders welcome" read as sponsorship offered; a phone stipend read as paid).
- A quotation cannot assert what the text does not say; the reader judges the sentence.
- Structured fields and the location line are the employer's own data, not an inference, so they still give facts.

**What it costs:** the "hide no sponsorship" filter and the sponsorship score penalty are gone ("mentions visas only" is new), and cards are a line or two longer. Pay stated only in running prose ("The base salary range for this position is …") is not quoted.

**The user's to reverse:** the user was asked and may reverse this.

**Amended after review (2026-11-30, fix round 1).** The review found six places where a card still said more than the posting. The rulings all go one way: parse less, quote a larger unit, and say nothing when nothing was found.
- A sentence ends only where that is certain ("U.S.", "Ph.D.", "St." and numbers never end it); a long quote is cut at a space with "…". Cost: some quotes run longer.
- The equal-opportunity and E-Verify skip words never remove a sentence that names a visa, a sponsor or a visa type. Cost: some boilerplate that mentions visas is now quoted.
- The card no longer says "visa: not mentioned": no visa line means only that the board found no such wording, and the footer says so once. Cost: the absence of a line has to be read with that note in mind.
- When both quote slots are full, the card says how many visa sentences it left out ("+ 2 more visa sentences in the posting").
- A pay line is quoted whole (the rest of the line after the pay heading, or the line under it), not as an extracted figure, so the words say what the figure is for. Cost: pay lines are longer and less uniform.
- Prose never hides a job (amended in fix round 2: nothing does, not even the title).
- A quotation is usually one sentence, sometimes longer, and since fix round 3 it is marked "… " in front or " …" behind wherever the posting's line goes on, so a limit in the next sentence is not quoted with its offer but the mark shows there is more ("We sponsor visas. However, not for this role." shows "We sponsor visas. …"). Cost: a card can show an offer without its limit. The card says how many visa sentences it left out only when both slots are full.

**Amended again (2026-11-30, fix round 2).** The re-review found that the fixed abbreviation list, the two-slot order and the title rule were still too weak.
- A sentence ends only after an ordinary lowercase word with every bracket closed ("Mt. Sinai", "Univ. Hospital" and "(incl. H-1B transfers)" no longer end one); no list of capitalised abbreviations is kept.
- A unit longer than 240 characters is quoted as a window around the wording that matched, with "…" at each cut end, so a quote may begin with "…". A pay line, whose amount opens it, is cut only at its end.
- Every hyphen-like character counts as "-" for matching (TN‑1, E‑3, O‑1 with any hyphen); the quote keeps the posting's own character.
- Five ranks: a sponsor with a visa term; a visa or named visa type; another visa term; a boilerplate-shaped sentence that still names a visa, a sponsor or a visa type; a sponsor with only a context word. The count of sentences left out covers the first four only.
- Nothing hides a job as unpaid, not even its title ("Unpaid Claims Specialist" is a salaried job); the title is on the card for the reader. A description sentence is quoted as the pay line only when "unpaid" or "무급" stands with a role word (intern, position, fellowship, volunteer, 인턴 …).

**Accepted limits, and what each costs:**
- A quote may run longer than one sentence, because a doubtful full stop never ends one. Cost: some quotes carry an unrelated sentence or two.
- A true quotation may be beside the point ("executive sponsors", a pay line about a valuation). Cost: an occasional irrelevant line, which the reader can see is irrelevant.
- Wording the board misses leaves the card with no line, which claims nothing. Cost: an absent line says less than it seems; the footer says so.
- A condition stated in a neighbouring sentence is not shown with the quote. Cost: an offer can appear without its limit; the footer says once that a quote is an excerpt.
- No job is hidden for being unpaid. Cost: an unpaid role appears on the board and the reader must skip it; the brief's "must pay" filter is gone.

**Amended again (2026-11-30, fix round 3).** No list of abbreviations is ever complete ("esp.", "eg.", "viz.", "wk." still ended a sentence), so the board no longer depends on knowing where a sentence ends. A quote carries "… " in front where it starts after the start of its line and " …" behind where it stops before the line's end; a cut by the 240-character window is marked the same way. A wrong guess about a sentence's end can now only give a shorter quote that says so. A pay line's quote starts after its heading, which the label "pay:" stands for, so it is marked only behind when cut. When the window cannot cut a sentence, the next one takes its slot and the one left out is counted. The page note says what the mark means. Cost: most quotes taken from the middle of a paragraph now carry a mark, and a card reads a little busier.

## Decisions made in step 2

### Q29 — Which boards did step 2 accept, and which did it refuse?

**Decision (2026-11-30):** one board was accepted and read: NeuroStars, the jobs tag of a neuroimaging forum, as a board (its cards read "via NeuroStars · not verified"). Every other board was refused for reading and is linked only: Hacker News, jobs.ac.uk, the six UK universities' own feeds, BRIC BioJob, SmartRecruiters, Workable, HigherEdJobs, the Society for Neuroscience job board, Nature Careers, HiBrain and JobKorea. The reasons, with the robots lines and terms sentences, are in [SOURCES.md](SOURCES.md), "Probe verdicts".

The research note, [docs/research/step-2-sources.md](docs/research/step-2-sources.md), holds the verdict for the boards that were not probed (Science Careers and others: link-only, nothing read).

**Reason:** the bar in Q23. Most refusals rest on terms that were not read or are unclear, and unclear terms mean link-only. jobs.ac.uk gave no feed that day. Nature's robots file blocks its job feed.

**What it costs:** little breadth. The boards that fit the user's fields best by title (jobs.ac.uk, BRIC) are links.

**The user's to reverse:** yes. Reading a board's terms and finding no ban is the way to promote it; SOURCES.md says what is still unknown for each.

**Amended after the whole-project review (2026-11-30): the boards that are not read are listed on the page as links.** "Linked only" had meant only that nothing was read; nothing linked them either. The page's footer now lists, under "Job boards this page does not read", Hacker News "Who is hiring?", jobs.ac.uk, BRIC BioJob, HigherEdJobs, Nature Careers, the Society for Neuroscience job board, 사람인, 잡코리아 and 하이브레인넷, each with its address and the reason it is not read. They are `kind: link` entries in `config/boards.yaml`; a link is never fetched. The six UK universities are linked as employers. SmartRecruiters and Workable are hiring systems, not boards, so there is no board page to link. USAJOBS is not listed: the records hold only its API and developer addresses, not its jobs site. Science Careers is not listed either: the research marks its domain "verify domain", and it has not been verified.

**Amended after the whole-project review (2026-11-30): a board's posts are not quoted.** NeuroStars was accepted on the condition that a card shows only a post's title, its link and the board's own labels, because its posts are licensed CC BY-NC-SA 3.0. The quotation change (Q28) had begun quoting visa and pay sentences from board posts too, and two NeuroStars cards showed a pay excerpt. Now a board's posts are quoted only when its entry in `config/boards.yaml` says `excerpts: true`; NeuroStars says `false`. Its cards show the number of visa sentences found ("2 visa sentences in the posting, not quoted") and the visa types named, which are labels, not the post's words.

**The user's to choose:** the user may allow short attributed excerpts from NeuroStars posts by setting `excerpts: true` on its entry. The licence allows sharing with credit, for non-commercial use, under the same licence. This is not legal advice.

### Q30 — Why is Hacker News link-only, and what would allowing it bring?

**Decision (2026-11-30):** link-only. The Y Combinator Terms of Use, which cover the site and, as far as the probe could tell (an inference), "all subdomains", ban robots, scraping and data gathering and say any use not "specifically authorized" is prohibited. The official API's own page states no terms and no limit beyond "There is currently no rate limit." Because the terms are unclear for the API, the bar says link-only. Scraping the site's pages is rejected outright.

**Why it is the user's to reverse:** it is a risk-tolerance call. The user may decide to allow reading the official API. That would bring the monthly "Who is hiring?" thread: one posting per top-level comment, from employers who write there themselves. The thread's habit, per the plan, is to write VISA in a posting's first line when that candidate is welcome. That is the most visa-explicit source the research found. The plan's Task 4 in [docs/plan-step-2.md](docs/plan-step-2.md) is what would then be built. Its first-line rule was written from the plan, and the thread's own rules text was not read in the probe, so read it before relying on it. A cold read of one thread is about 300 to 400 requests; the build would need a cache of comment ids so a daily run makes only a few.

**What it costs to stay link-only:** the thread's postings.

### Q31 — Why were Tasks 5 and 6 not built?

**Decision (2026-11-30):**
- Task 5 (a posting on a board and on an employer's page appears once, as direct): not built. The only board read, NeuroStars, names no employers, so there is nothing to compare. It is built when a board with employer names is added.
- Task 6 (the UK feeds the probe approved): not built. The probe approved none. jobs.ac.uk gave no feed, and the six universities' terms were not read and their visible postings fit poorly. The plan has a note under each task.

**What it costs:** the same job could appear twice if a board with employers is added without Task 5; fewer UK academic postings without Task 6.

### Q32 — 사람인 and USAJOBS: what do they need?

**Decision (2026-11-30):** nothing is built for either until the user has a key, because each key can be requested only by the user.
- 사람인 (Saramin) has an official API for Korean postings. It needs a key from the open API site. Whether a personal project is approved is not known.
- USAJOBS, the US federal jobs site, has an official API with clear terms. It needs a free key requested through a form and sent by e-mail. Most federal roles are open to US citizens only.

The exact steps are in [STATUS.md](STATUS.md), "Waiting on the user". Both are optional.

**What it costs:** Korean coverage stays thin (the published board had 16 Korean postings on 2026-11-30: 13 from Coupang, 2 from TwelveLabs, 1 from Sendbird) and there are no US federal research roles.

