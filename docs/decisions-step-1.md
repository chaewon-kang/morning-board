# Decisions made while step 1 was built

These are the rulings the coordinating agent made on the user's behalf during step 1 (2026-11-27 to 2026-11-30), in the order they were made. Each says what was decided, why, and what it costs if it was wrong. The user may reverse any of them. Decisions about what the board should do are also in [QUESTIONS.md](../QUESTIONS.md); this file adds the ones made in the middle of the work.

## How the work was organized

1. **Work on a side branch until the user approved the first upload.** Nothing public existed before the user said what may be public. *Cost if wrong:* a short wait.
2. **Build order changed for a deadline.** One source, the pipeline, the page and the workflows came first so the board could be published early; the other adapters followed. *Cost:* none.
3. **Commits use the GitHub no-reply identity, set for this repository only.** A personal or work address must never enter the public history. *Cost:* none.
4. **Tests run as `uv run python -m pytest`, and JavaScript tests through a glob.** Both forms work on every platform. *Cost:* none; the hosted checks would show a problem.
5. **Reviews overlapped the next task.** Each task was reviewed while the next was being built, and fixes were applied in order. *Cost:* a fix sometimes landed on top of a later commit.
6. **Each worker's commit names the model that did the work.** Accurate attribution was preferred over a uniform trailer. *Cost:* none.

## Privacy

7. **The privacy check looks at new files before they are committed,** not only at files already tracked. A sample address had slipped into a test file because the first version looked only at tracked files. *Cost:* none.
8. **The account name stays in `docs/plan.md`.** It is the public account that hosts this repository and is visible in the repository's own address. *Cost:* none.

## Labels: never on a guess

9. **A bare "must be authorized to work in the US" is `unknown`, not `no`.** Only an explicit denial of sponsorship is `no`; a sponsored worker is also authorized. *Cost:* some real refusals show as "visa not stated".
10. **`paid: yes` needs an amount in a sentence with pay wording.** An amount alone (a fee, a bonus) is not pay. *Cost:* some real pay statements show as "pay not stated".
11. **"Sponsorship stated" needs visa or work-authorization wording in the same sentence.** "We sponsor a seminar series" must not count. *Cost:* none known.
12. **An unrecognized place is `UNKNOWN`, whatever the employer's home country.** A posting in Oulu, Finland had been tagged US because the employer is American. The employer's country is used only when the location is empty or generic, or to settle a known ambiguous name. *Cost:* odd-format addresses show as unknown until the vocabulary grows.
13. **A question is never an offer on its own.** Only a question the employer asks about itself and answers ("Do you offer visa support? Yes.") can count; anything addressed to the applicant, or a Yes/No option list, cannot. *Cost:* some genuine question-and-answer offers show as "visa not stated".
14. **Price context cancels weak pay wording.** Cost, fee, tuition, subscription and similar words stop an amount from counting as pay unless a strong word such as salary or stipend is present. *Cost:* some real pay statements show as "pay not stated".

## Employers and sources

15. **A hiring board is accepted only after its identity is shown by its own content.** Two boards with the names of neurotech companies turned out to belong to unrelated firms; both were removed entirely, because a link to the wrong company is worse than no link. *Cost:* two entries.
16. **An employer based in continental Europe was dropped** although one of its postings was remote in the US; one posting is not evidence of where it hires. *Cost:* one link.
17. **The "no H-1B lottery" tag is set only for universities and clearly nonprofit research institutes.** One institute's tag was withheld until the hiring entity is confirmed to be the nonprofit. *Cost:* a missing tag.
18. **One institute gets the tag on the strength of its own published statement** that it is exempt from the H-1B cap. The tag still promises no sponsorship. *Cost:* a wrong tag if the employer's statement is wrong.
19. **Employers on Workday stay link-only.** Workday's terms forbid programs that extract data from or interact with its sites, and do not say whether customer career sites are covered; the project's rule is that unclear terms mean link, not read. *Cost:* universities, the largest source of academic jobs, are links. The user may reverse this (QUESTIONS.md Q23).
20. **Pages that could not be confirmed are kept as links only for universities and research institutes,** and are labelled "page not confirmed". *Cost:* a few links may be stale.

## The daily run and the page

21. **The single-employer debug switch never writes anything.** It could otherwise have replaced the published board with one employer's postings. *Cost:* none.
22. **No keepalive for the schedule.** GitHub pauses scheduled runs after 60 days without repository activity; one click re-enables them. A permanent fix is tied to how state is stored and was left for step 2. *Cost:* a paused board if the repository is left untouched for 60 days.
23. **The first upload joined the repository's own first commit by a merge.** Nothing in the user's repository was overwritten. *Cost:* one merge commit in the history.
24. **"Show" on the hidden-places line also reveals unknown-place postings.** *Cost:* none.
25. **One action is pinned to an exact version.** It publishes no moving major tag; assuming it did made the first two hosted runs fail. *Cost:* the version must be raised by hand.

## Known and left open

- Company boilerplate can make an unrelated role match a field (QUESTIONS.md Q27).
- Postings carried over from a failed source have no age limit; they are marked "from an earlier run".
- A job with an unknown place and "no sponsorship" still takes the scoring penalty meant for jobs abroad.
- Small test gaps and robustness notes from the task reviews are listed in the journal entries for each task.
