# Review of step 2

A whole-project review of step 2 was made on 2026-11-30, over the range `0b07ded..7db9827`. It read the design, both plans, the decisions, QUESTIONS, STATUS, HANDOVER, SOURCES and the journal; every file under `morning_board/`, `sources/`, `scripts/probe.py`, `.github/workflows/`, `public/` and `fetch.py`; and the tests' logic. It ran `npm test` once and probed the code offline with a mocked transport and no network.

**Verdict:** ready to be called finished "with fixes". No Critical issue. Four Important ones, all small: three came from tasks interacting, and one was a step 1 weakness that step 2 widened.

## What the review confirmed

- Origin is never upgraded: no path turns a board posting into a direct one, through the adapters, the labels, carry-over, export, validation or the page.
- A board posting with no employer and no place flows through cleanly; a failed board shows as stale with its true reason and keeps yesterday's postings.
- Older boards load: one without the quotes, `source_name`, `title_hit` or `meta.boards`, and with the old `paid` and `sponsorship` verdicts, was carried, exported and validated.
- The feed adapter holds against hostile input: non-feeds fail, unsafe links are dropped, markup comes out as text, an external entity is not resolved, an entity bomb fails fast.
- The page is safe: no `innerHTML`, `eval` or inline style; all data goes in as text nodes; every link goes through `safeUrl`; the Content-Security-Policy is unchanged.
- Nothing hides a job because of a posting's words.
- The live quotes are good: of 40 visa quotes, 39 are real statements and one is the accepted "executive sponsors" noise; every pay quote is within 244 characters.
- Workflow permissions are minimal, and no file content, branch name or address can reach a shell script.
- Privacy holds: every commit carries the no-reply identity, the User-Agent is generic, and no name or personal address is in a tracked file, with one exception (fixed below, F11).
- The records are honest: each ruling has its cost, and an acceptance box is left unticked on purpose.

## The four Important findings, and what was done

1. **A board's posts were quoted, against the condition NeuroStars was accepted on.** Its posts are CC BY-NC-SA, and the board was let in to show title, link and labels only; the quotation change then quoted visa and pay sentences from every body, and two NeuroStars cards showed a pay excerpt. The test that claimed to prove the body is never exported used a post with no such wording. *Done:* a board carries `excerpts`, false unless `config/boards.yaml` says true, and NeuroStars says false. Such a card shows "2 visa sentences in the posting, not quoted" and the visa types named, and no words of the post. The test now sends the reviewer's post through the daily run's own path. The user may allow short attributed excerpts (QUESTIONS.md Q29). Decision 21.
2. **The boards called "linked only" were linked nowhere.** *Done:* `config/boards.yaml` lists them as `kind: link`, with a name, the site's address and a short reason; `meta.json` carries them as `board_links`, and the footer lists them under "Job boards this page does not read". A link is never fetched. The `hn` kind, which had no adapter, is gone. Nine boards are listed. Science Careers and USAJOBS are not: the one's address is unverified, and the records hold no address for the other's jobs site. Decision 22.
3. **Correct field edits still turned the checks red.** Deleting four fields, limiting one to two hiring systems, or adding a field with common title words each failed the proof test, which read the live `fields/` folder. *Done:* the proof and the "add a field" test run on the frozen copy with probe words no real field could match; the employer tests read the directory alone. Only the well-formed check reads the live folder. On a scratch copy the three edits leave the field tests green. HANDOVER.md says so exactly.
4. **One posting with half an emoji stopped the whole board.** An unpaired surrogate made the export raise, and the morning run published nothing. *Done:* text is cleaned where it enters (`as_text`, `html_to_text`), and the JSON writer cleans again as a second guard. The reviewer's three inputs export as valid UTF-8 and validate.

## Minor findings fixed in the same wave

- **F1.** When visa sentences were found but none could be quoted, the card showed nothing and "mentions visas only" dropped it. The card now says "1 visa sentence in the posting, not quoted", and the filter keeps exactly the cards that show a visa line (one function decides both), which leaves out Korean postings.
- **F2.** A bullet inside a line ended a quote unmarked ("We sponsor visas • not for contractors" lost its limit). Only a real line break ends a line now; a pay line runs past an inline bullet, and a benefit word cancels it only beside the amount. The test helper now defines a line by real breaks and knows the real pay headings.
- **F3.** The sentence splitter was quadratic on one long line; 200,000 characters of "Dr. Smith. " took minutes. It is linear now, and a test bounds it.
- **F4.** The page note says that "…" marks where the same line goes on, and that nothing is hidden for what a posting says about visas or pay, so an unpaid role can appear.
- **F5.** "Global Health Center, Boston" with a remote setting read as worldwide remote. Worldwide now counts only when it is the place itself.
- **F6.** "Victoria, CA" names Canada and the US as candidates; "Guelph, CA" is Canada.
- **F7.** A `code_cities` entry whose code is not an abbreviation is refused at load, by file name, instead of raising `KeyError` mid-run.
- **F8.** A feed title over 300 characters is cut at a space and marked; an entry whose id is over 500 characters is skipped and counted.
- **F9.** A push that changes only records (`**/*.md`, `docs/**`) no longer rebuilds the board. Decision 23.
- **F10.** Checks no longer run on `probe/` branches.
- **F11.** Records: the plan writes `<owner>` for the account; a bad `re:` pattern in a field file is refused by file name when the fields load; the design note, the readme, the counts in SOURCES.md, the visa vocabulary's comment and the decisions file were corrected; the probe's lapse on Hacker News's crawl delay is recorded, with the rule of one address per host per probe run.

## Findings still open

Each has its condition. They are also listed at the end of [decisions-step-2.md](decisions-step-2.md).

- **Before any further free-text source (so before step 3's feeds):** the employer's pay field and the provider's workplace setting travel as attributes on the item, not as lines inside its text; the daily breaker counts a feed by its host, not by its kind; two entries with the same id in one feed are handled on purpose; a link written `HTTPS://` in capitals is accepted; one entry with an invalid character no longer fails its whole feed.
- Science Careers and USAJOBS are not linked yet. Each needs its address confirmed by a probe from a GitHub runner: the first development network blocks the one, and the records never held the other.
- A benefit word after an inline bullet no longer cancels a pay line, so `Salary: $3,000 • monthly housing allowance` is quoted whole; on a line over 240 characters the benefit word can fall outside the marked quote. Accepted as a true quotation beside the point.
- The daily client reads an answer with no size cap. Before a source that could send a very large answer.
- `paid` and `sponsorship` are constants that are still required keys. Retire them with the next schema change.
- A location with two places in one bracket ("Hybrid (Toronto, CA; Boston, MA)") is read as the US. Needs a parsing fix.
- The probe: redirect hops are not paced; a space after `head=` is not read; a second push during a run fails it; `probe.yml` is not covered by the address test; it cannot honour a host's own crawl delay in code (the rule in `probe/README.md` covers it by hand).
- The daily run deploys without waiting for the checks: a step 1 design choice.
- A condition across a line break is not shown with its quote, and a table cell is quoted bare ("Visa sponsorship" beside a cell "No"). This is the largest remaining way a card can mislead, and an accepted limit in QUESTIONS.md Q28.
- The rest of the reviewer's "can wait" list, as it stands: the meta rows assume `<kind>:<id>`; import order in `morning_board/config.py`; a journal sentence that overstates (a dated entry, left as it is); the run summary says "employers" but counts boards; no test makes one feed entry raise; `xml:base` can point a link at another host; the FuriosaAI and KRAFTON row; the unchecked `why` lines of Faculty, Coupang and Ai2; the live-fields test passes with zero files; "a new field shows as a button" is tested as data only; a "$2B valuation" line can be quoted as pay.

## How the reviewer judged the rulings

- **(a) Quotations, no verdict, no "hide no sponsorship" filter:** sound. Four rounds of prose rules failed; the live quotes are almost all denials shown verbatim. The cost is real (about 35 cards the user must skip by reading) and is correctly put to the user.
- **(b) Nothing hides a job as unpaid:** sound on the evidence (no true unpaid hit in the live run, against two shown false hides), and the one ruling that must be put to the user directly, because "roles must be paid" was the user's own decision. It is now the first question in STATUS.md, "Waiting on the user", and the page says that unpaid roles are not filtered (F4).
- **(c) A mark wherever a quote leaves its line:** sound, and narrower than its name. It makes a wrong sentence end visible; it says nothing across a line break. That limit stays open above.
- Also judged sound: no fifth round of pattern tightening; Hacker News link-only (the user's call); Tasks 5 and 6 not built; "CPT" dropped and "executive sponsors" accepted; no "visa: not mentioned"; ranked quotes with a count; the pay line quoted whole. Board posts shown as title, link and labels: sound, but broken by the quotation change (Important 1, fixed). Frozen field copies: sound in intent, incomplete in execution (Important 3, fixed). The board source id with the breaker per kind: fine today, a problem at the second feed (open above).

## What the reviewer declined to judge, and the ruling on each

1. The daily run deploys without waiting for the checks: it stays; listed under the open findings.
2. Whether excerpts of the board's posts fit its licence: no longer arises. Quoting is off for that board (Important 1), and the user may turn it on.
3. Whether the weekly keepalive resets the 60-day pause: unknown until a quiet stretch has passed; STATUS.md, "Known limits", says so.
4. The action versions, the published page and the runs: checked from the public run list on 2026-11-30; all runs succeeded.
5. Whether matches are relevant (such as Coupang roles under health fields): the user's judgement.
6. Facts gathered from the network (the research, the visa facts, the new employers): they stand as recorded, with their "not confirmed" marks.
7. A probe target that redirects to a runner-internal address: accepted; only the repository's owner can choose the targets.
8. Korean postings show no visa line: kept, a step 1 rule.
9. "CA" defaulting to California, and the Greenhouse date fallback: kept, step 1.
10. The look of the quote lines: checked in a headless browser at 360 px, light and dark, by the task that built them.
11. The last unticked box in `docs/plan.md`: waits for the first scheduled run.
12. Files in the first machine's working folder that git ignores: the user's to remove.
13. The first machine's global git identity: the repository's own setting overrides it, and a test guards it.

## The re-check of the fix wave

A second reviewer checked the fix wave (`7db9827..570a791`) and confirmed every finding addressed: the four Important ones, F1 to F11, the records, the items left for later not built, and the removal of the Science Careers link. It left five points, and the last change of step 2 dealt with each:

1. A board's carried postings kept their quotes: when a board whose posts are not quoted failed, yesterday's items were carried whole. Nothing leaked on the published board, but it would have after `excerpts` was turned on and off again. *Done:* carried items of such a board lose their quotes, which are counted with the visa sentences left out (decision 24).
2. The page note's "No line means none was found" was not true of pay on a board card. *Done:* the note says that posts from a job board are not quoted, so such a card gives only a count of visa sentences and never a pay line (decision 25).
3. An unsourced clause about Science Careers' certificate check. *Done:* STATUS.md and the decisions file now say when and from where it was seen.
4. Two link reasons said more than the records. *Done:* HigherEdJobs now reads "no feed asked for; terms not read", and the Society for Neuroscience board "its site gave the probe an empty answer; terms not read".
5. After F2, a benefit word after an inline bullet no longer cancels a pay line. *Recorded, not changed:* it is listed above among the findings still open.

Step 2 ends here.
