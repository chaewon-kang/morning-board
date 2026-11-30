# Review of step 1

A whole-project review of step 1 was made on 2026-11-30, on the code as published that day. It read the design, the plan, every module, the page and the workflows, rebuilt all 1,284 postings of the day from cached responses to check each label against the wording that produced it, and probed the pure functions offline.

**Verdict:** ready to be called finished "with fixes". The structure was sound and the publish gate real, but the remote badge was wrong on published cards, the "sponsorship stated" and "paid" rules could be fooled by a list or a question, and an unattended run could stop or go stale without the page saying so.

## Fixed in the same day's fix wave

- **Lists and sentences.** `html_to_text` keeps block boundaries as lines, and the visa and pay rules cut the text into sentences before normalising it, so two neighbouring bullets never make one "sentence".
- **Questions and prices.** A question never counts as an offer; only employer-side questions answered Yes or No count; a price beside weak pay wording cancels it.
- **Remote, hybrid, on-site.** The provider's own workplace type decides first, then the location, then only a clear statement about the role.
- **A foreign city with a two-letter code** ("Toronto, CA", "Tel Aviv, IL") is no longer read as a US state.
- **The daily run.** A host that keeps failing is not asked again that day, a run stops asking after 8 minutes, a posting with a link that is not http(s) is left out instead of blocking the board, carried postings expire after 7 days and decay, and yesterday's board is never mistaken for missing.
- **The page.** It says when the board is more than 36 hours old; a weekly keepalive enables the daily workflow again; description-only matches are hidden by default behind a count (QUESTIONS.md Q27).
- **Records.** A test checks the commit identity; wording about the first development machine and network is neutral; Astera Institute is marked lottery-exempt from its own posting.

## Minor findings, left open

1. `first_seen` is written as a UTC date (`morning_board/pipeline.py`) but read as a Seoul date (`public/js/logic.js`, `toMs`), so the 21:00 UTC run dates a posting one day early. Left open.
2. `STATUS.md` does not say in plain words that academic coverage is thin (the live board had 7 academic cards from 5 employers). Left open.
3. Every push to `main` re-reads all 47 boards and deploys without waiting for the tests (`.github/workflows/daily.yml`, `push` trigger). Left open.
4. The schedule fires at minute 0 (`.github/workflows/daily.yml`), when GitHub documents the most delays; `tests/test_workflows.py` pins the string. Left open.
5. Actions are pinned by tag, not by commit, in a job that holds `pages: write` and `id-token: write`; the workflow test would reject a commit pin. Left open.
6. `Retry-After` given as a date is ignored, and the 20-second timeout is per phase, not per request (`morning_board/http.py`). The run budget now stops new requests after 8 minutes, but one slow request is still bounded only by these timeouts. Left open.
7. A card prints the whole location; one live card has a 764-character place line (`public/js/app.js`, `cardNode`). Left open.
8. "no H-1B lottery" can appear beside "no sponsorship", and the tag is explained nowhere (`public/js/logic.js`, `badges`). Left open.
9. Two include patterns for one phrase double the score: `fields/ux-design.yaml` counts "UX/UI Designer" through both `UI designer` and `re:ux\s*/\s*ui designer`. The neurotech case (`biosignal` beside `re:biosignals?`) was fixed in this wave. Left open for ux-design.
10. The bare word "Global" as a location gives "remote · global" though nothing said remote (`config/regions.yaml`, `worldwide`). Left open.
11. `.gitignore` gaps: `*.bundle`, `.env.local` and similar are not ignored. Left open.
12. The repository's first commit, made on GitHub's website, records the account's public profile display name as author; every other commit uses the handle. Left open for the user.
13. Twenty-two of the 29 link-only careers pages were never confirmed, and `scripts/verify_employers.py` never requests link-only pages. Left open.
14. The employer's name comes from the directory, not from the response (`sources/greenhouse.py`, `sources/lever.py`, `sources/ashby.py`), so a board address taken over by another company would show under the listed name. Left open.
15. A field added later starts switched off for anyone with saved preferences (`public/js/logic.js`, `loadPrefs`). Left open.
16. A quiet reshape is not detected: postings that all lose their description, or an employer that drops from many postings to none, show as "ok" or "empty". Left open.
17. "Does X offer relocation and/or visa support? Yes" reads as `sponsorship: yes` (`config/visa.yaml`, `qa_questions`); the fix wave keeps this on purpose for the one real case. Left open.
18. Greenhouse falls back to `updated_at` for the posting date (`sources/greenhouse.py`), so an edited posting would look new. Left open.

## Second look at the fix round (2026-11-30)

A second reviewer checked the fix round (commits `e972413` to `b7e0e19`). Most of it held. In the label rules it found one Critical and five Important problems of one kind: a rule added to keep true labels let through wording the posting does not support. The worst was an applicant's question read as an offer ("Does your current employer sponsor your visa? Yes" gave "sponsorship stated"). The others: option lists and limits on the next line not cancelling an offer; pay headings and the words "a year" or "an hour" joining benefits and prices to pay; "N days a week" and "fully remote" deciding the badge from sentences about clinics, customers or patient monitoring; a provider and a location that disagree; and "Delhi, IN", "London, CA" and "Remote - Toronto, CA" read as US places.

Task 0 of `docs/plan-step-2.md` closed it: fewer and tighter ways to say yes, and a standing adversarial corpus, `tests/fixtures/classifiers/adversarial.yaml`, holding every sentence the reviewers used.
