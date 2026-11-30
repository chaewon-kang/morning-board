# Decisions made while step 2 was built

These are the rulings made on the user's behalf during step 2 (2026-11-30), in the order they were made inside each group. Each says what was decided, why, and what it costs if it was wrong. The user may reverse any of them. Decisions about what the board should do are also in [QUESTIONS.md](../QUESTIONS.md); the evidence for each source is in [SOURCES.md](../SOURCES.md). Step 1's rulings are in [decisions-step-1.md](decisions-step-1.md).

The last section lists the small defects that are still open. The whole-project review of step 2 and the next session start from it.

## Sources and the bar

1. **Step 2 builds what clearly passes the bar and no more.** The bar is the one in QUESTIONS.md Q23. Built: the board model and a feed reader, with NeuroStars as the first board, and eight more employers. Not built: Hacker News, de-duplication, and the UK feeds (entries 2 to 4). *Why:* after the probe, only NeuroStars passed. *Cost if wrong:* step 2 added little breadth. The big gains (Workday, a 사람인 key, Hacker News) are the user's decisions, and they are put to the user in STATUS.md.
2. **Hacker News stays link-only.** Scraping its pages is rejected outright. The reasoning and the quoted terms are in SOURCES.md ("Probe verdicts") and QUESTIONS.md Q30. *Cost if wrong:* the most visa-explicit source found is left out. The official API is the one route the user could allow; it would need a cache of comment ids so a daily run makes only a few requests (one cold read is about 300 to 400).
3. **Task 5, de-duplication of a board posting against a direct one, is not built.** The only board read carries no employer names, so there is nothing to compare. It returns when a board that names employers is added. *Cost if wrong:* if such a board is added without it, one job can appear twice. The plan carries the note.
4. **Task 6, the UK feeds, is not built; the six universities are links.** Their terms were not read and the visible postings fit the fields poorly. jobs.ac.uk gave no feed at all that day. *Cost if wrong:* fewer UK academic postings. The plan carries the note.

## Boards

5. **A board's posts are shown as title, link and the board's own labels only, with the board named on the card.** NeuroStars posts are licensed CC BY-NC-SA 3.0, so no post body is republished (the body is read for matching and never exported). *Cost:* none known. *Broken and mended:* the quotation change (entry 9) quoted visa and pay sentences from board posts too, until the whole-project review found it; entry 21 restores the condition.
6. **A board's source id is `<kind>:<id>`, and a board exposes `slug`.** The health check and the carry-over of yesterday's postings then work for boards exactly as for employers. *Cost:* the export code depends on that form (see the open findings).
7. **An empty employer is valid all the way through, and a board never lends a place.** A board post often names neither. The card says "employer not stated", and the place is unknown unless the post gives one. *Cost:* such cards say less.

## Labels and quotations

8. **No fifth round of pattern tightening.** Four rounds of rules that read free text were each broken by a reviewer's new sentences. The fault is structural: a yes or no inferred from prose cannot be made safe by listing patterns. *Cost:* the labels published at the time kept their known weak spots (some paid, remote and "no sponsorship" labels may have been unsupported) until the approach changed. Entry 9 ended that.
9. **The board quotes a posting instead of judging it.** The user was asked and had not answered when the other tasks were done, so this went ahead as an interim, reversible decision. Visa: at most two of the posting's own sentences, never a yes or no. Pay: the employer's own pay field, or a line under a pay heading. Remote: the hiring system's setting and the location line only. The sponsorship score penalty and the "hide no sponsorship" filter are gone, and "mentions visas only" is new. *Cost if wrong:* a filter the brief asked for is gone, cards are a line or two longer, and pay in running prose is not shown. A limit in the sentence after an offer ("We sponsor visas. However, not for this role.") is not quoted with the offer: a quotation is usually one sentence, sometimes longer, and since fix round 3 it is marked wherever the posting's line goes on ("We sponsor visas. …"). QUESTIONS.md Q28 has the user-facing text.
10. **The bare word "CPT" is no longer a visa word.** On a health board it is mostly a billing code: four of 43 quoted cards had only billing sentences. "Curricular practical training" replaced it, and a student's "OPT/CPT" is still caught by OPT. *Cost if wrong:* a posting that says only "CPT" and nothing else about visas loses its quote.
11. **A stray quote from "executive sponsors" next to "work" is accepted.** It happens about once per run, and the reader can see it is irrelevant. *Cost if wrong:* an occasional irrelevant line on a card. No further rule-tuning.
12. **The sentence splitter may only err toward a longer quote.** A sentence ends only after an ordinary lowercase word with every bracket closed (amended in fix round 2: a capitalised word, an initialism, a number or one letter never ends one, with no abbreviation list for them). A unit longer than 240 characters is quoted as a window around the wording that matched, with "…" at each cut end; a pay line is cut only at its end. *Why:* a quote cut at "must be authorized to work in the U.S." lost the words "without sponsorship". *Cost:* some quotes run two sentences. *Amended in fix round 3:* no list is ever complete ("esp.", "eg.", "viz.", "wk." still ended a sentence), so a quote now carries "… " in front where it starts after its line's start and " …" behind where it stops before its line's end, a window cut included; a wrong guess can only give a shorter, marked quote. A sentence the window cannot cut gives its slot to the next and is counted. The window is centred on the first visa wording in its unit, so a second one later in a long unit can fall outside the quote; the cut is marked. *Cost:* most quotes from the middle of a paragraph carry a mark.
13. **No skip rule hides a visa sentence, and a card never says "visa: not mentioned".** The equal-opportunity and E-Verify skip words never remove a sentence that names a visa, a sponsor or a visa type. When nothing is found the card shows no visa line, and the page footer explains once that this means only "no such wording found". *Why:* an absence claim is false whenever extraction misses, and no rule can promise it never misses. *Cost:* the reader must keep the footer note in mind; some boilerplate that names visas is now quoted.
14. **Quotes are ranked, and the ones left out are counted.** Order (amended in fix round 2): a sponsor sentence with a visa term, then a visa or named visa type, then other terms, then a boilerplate-shaped sentence that still names a visa, a sponsor or a visa type, then a sponsor sentence with only a context word; the last is never counted. Every hyphen-like character counts as "-" for matching. When both slots are full the card says "+ N more visa sentences in the posting" (`visa_more`). *Why:* no ordering can pick the important sentence without judging it. *Cost:* one more optional key in the exported file and one more line on a card.
15. **A pay line is quoted whole.** The quote is the rest of the line after the pay heading (or the line under it), with a bare "Pay" heading needing a colon, and no 80-character cut. *Why:* pulling out the figure alone had read "€45 000" as "€45". *Cost:* pay lines are longer and less even.
16. **Nothing hides a job as unpaid** (amended in fix round 2; round 1 still let the title hide it). The title is on the card for the reader ("Unpaid Claims Specialist" is a salaried job). A description sentence becomes the pay quote only when "unpaid" or "무급" stands with a role word. *Why:* a silent wrong hide is the costliest error for a user afraid of missing jobs ("We do not offer unpaid internships; all interns are paid" had hidden a paying job). *Cost:* an unpaid role now appears on the board, and the reader must skip it. The brief's "must pay" filter is gone.

## Fields

17. **The tests read a frozen copy of the five first fields, so the user can add, delete and reword the live fields without a test turning red.** The copy is `tests/fixtures/fields/`. The live `fields/` folder has one test that names no field: every file loads, every pattern runs, and an employer a field carries loads. One more test proves on a copy of the frozen fields, with probe words no real field could match, that a field can be added, deleted and reworded (amended after the whole-project review: it first ran on the live folder, and three correct edits turned it red). *Why:* the design promises free field changes, and a red mark for a correct edit teaches the reader to ignore red marks. *Cost:* the named-case tests no longer guard the live seed files, and the frozen copy can drift from the live ones. How to change a field is in HANDOVER.md.

## Process

18. **Only the session that leads the work pushes**, to `main` and to probe branches. Workers never push. *Why:* a push is outward-facing. *Cost:* a little waiting.
19. **How the first session coordinated its work.** Work continued in place on the branch `step-1`, one writer in the tree at a time, with reviews overlapping the next task, so a fix could land on top of a later commit. Commits use the repository's no-reply identity with the writing assistant named in the trailer, as in step 1. Tests run as `uv run python -m pytest` and a Node test glob, together as `npm test`, with no `__init__.py` under `tests/`. *Cost:* none beyond the late fixes.
20. **The question about labels (entry 9) was put to the user, and the work went ahead on quotations in the meantime.** That is the rule in HANDOVER.md: decide, record, proceed, unless the step is irreversible or outward-facing. *Cost:* the user may find the page changed; QUESTIONS.md Q28 records it and the user may reverse it.

## After the whole-project review

The review and what was done about each of its findings are in [review-step-2.md](review-step-2.md). These are the rulings its fix wave made.

21. **A board's posts are not quoted unless the board's entry allows it.** A board carries `excerpts`, false unless `config/boards.yaml` says `true`; NeuroStars says `false`. For such a board's posts the card shows no visa quote and no pay quote, only the number of visa sentences found ("2 visa sentences in the posting, not quoted") and the visa types named: a count and a name are labels, not the post's words. Employers' own postings are quoted as before. *Why:* entry 5's condition, which the quotation change had broken. *Cost:* a NeuroStars card shows no pay or visa wording; the reader opens the post. The user may allow short attributed excerpts (QUESTIONS.md Q29).

22. **The boards that are not read are listed on the page as links.** `config/boards.yaml` holds them as `kind: link`, each with a name, the site's own address and a short reason ("its terms forbid automated reading", "needs a key only the user can request", "terms not read"); `meta.json` carries them as `board_links`, and the footer lists them under "Job boards this page does not read". A link board has no adapter and is never fetched. The kind `hn` is gone: it had no adapter, and Hacker News is one of the links. Each address was taken from the records, not checked over the network; USAJOBS is left out because the records hold no address for its jobs site. *Why:* the user asked for one page for all sources, and the records already called these boards "linked only". *Cost:* ten more lines in the footer; an address can go stale unnoticed.

23. **A push that changes only records does not rebuild the board.** The daily workflow's push trigger ignores `**/*.md` and `docs/**`; the schedule and the manual start are unchanged. *Why:* every push to `main` re-read all 56 sources, fifteen times on one day of record-keeping, against the bar's "a handful of requests a day". *Cost:* a push that changes only a Markdown file inside `public/` or `fields/` would not rebuild the board; there is none today. The Checks workflow also no longer runs on pushes to `probe/` branches, whose answers hold the addresses the stray-address test flags.

## Small findings still open

Each was found in a review of one task and left open on purpose. Each was checked against the code or the records on 2026-11-30 and still holds, except where it says "not confirmed". Findings from step 1 are in [review-step-1.md](review-step-1.md). Findings that were fixed in the same round (the Task 10 fix round, the Task 7 wording fix) are not listed.

**The probe (Task 1)**
- Redirect hops are not paced; the two-second gap covers only the host asked for (`scripts/probe.py`).
- An address written `HTTPS://` in capitals is refused (`scripts/probe.py`).
- A space after `head=` is not read as an override, so the whole line is taken as the address (`scripts/probe.py`).
- A second push to a probe branch during a run fails that run (`.github/workflows/probe.yml`; not confirmed again).
- `probe.yml` holds the runner's no-reply address, so the test that looks for addresses cannot cover it (`tests/test_workflows.py`).

**Boards (Tasks 2 and 3)**
- A board of kind `hn` with a non-empty `url` is accepted (`morning_board/config.py`).
- The meta rows assume source ids of the form `<kind>:<id>` (`morning_board/export.py`, `board_rows`).
- Import order in `morning_board/config.py` is untidy (`import re` after `import yaml`).
- A sentence in the Task 2 journal entry overstates what the change did (`JOURNAL.md`, "boards come into the model"); the sentence was not pinned down.
- Two entries in one feed with the same id: only the first is kept, silently (`sources/feed.py`).
- The summary line of a run says "employers" but counts boards too (`fetch.py`).
- No test makes one feed entry raise to prove its siblings survive (`tests/sources/test_feed.py`).
- A feed's `xml:base` can point a relative link at another host. The link is still http(s) and nothing is fetched (`sources/feed.py`).

**Employers (Task 7)**
- The "Rejected" row for FuriosaAI and KRAFTON does not say whether any of their postings were in Korea (`SOURCES.md`).
- Faculty's `fields` list rests on a claim that is not recorded as checked; so do the `why` lines of Coupang ("mostly engineering, product and design") and Ai2 ("roles in Seattle") (`config/employers.yaml`).

**Quotations, places and matching (Task 10)**
- The word "global" in the location line becomes `remote_global` whenever the one arrangement found is remote. It happens only when the provider says Remote (or the location names remote) and the location also holds "global": `classify_remote("Global Health Center, Boston", "Workplace type: Remote.
...")` gives `remote_global`. With no remote setting the same location gives `unknown`. Checked on 2026-11-30 (`morning_board/classify.py`, `_WORLDWIDE`).
- A place such as "Victoria, CA", "Guelph, CA" or "Hybrid (Toronto, CA; Boston, MA)" is read as the US (`morning_board/classify.py`, `config/regions.yaml`; checked on 2026-11-30).
- The employer's pay field is passed to the matcher in the description text as a last line starting "Pay (from the employer's pay field): ". The line also feeds keyword matching, and a Greenhouse or feed description whose own last line imitates it would be quoted as the employer's pay field. It should be a separate attribute of the item (`sources/ashby.py`, `sources/lever.py`, `morning_board/text.py`, `morning_board/classify.py`).
- A limit stated in the next sentence is not quoted with its offer. This is inherent in quoting sentences; it is stated in QUESTIONS.md Q28.

**Field tests (Task 11)**
- The live-fields test passes with zero field files (`tests/test_config.py`, `test_live_field_files_are_well_formed`).
- The proof test's check that a reworded field lost its old word is trivially true if the field's `include` entries are all `re:` patterns (`tests/test_config.py`).
- The proof test also fails if a live `config/` file is malformed, with an unclear message (`tests/test_config.py`).
- "A new field shows as a button" is tested as data only, not in the page (`tests/js/logic.test.mjs`).
