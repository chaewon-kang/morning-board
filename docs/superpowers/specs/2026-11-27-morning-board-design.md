# Morning Board — design

**Date:** 2026-11-27 (Asia/Seoul)
**Status:** the record of the brainstorm of 2026-11-27. Steps 1 and 2 have since been built from it; [STATUS.md](../../../STATUS.md) says what stands today.

## How this document relates to the brief

[BRIEF.md](../../../BRIEF.md) is the original spec and art direction. This document records what a brainstorm with the user changed on 2026-11-27. **Where the two differ, this document wins**, because it records the user's later answers. Anything the brief says that this document does not touch still stands: the source rules, the art direction, the Item model, the classifier philosophy, autonomous execution after approval.

Throughout, **"Decided"** means the user said it. **"Agent's call"** means the agent proposed it and the user has not yet objected; the user may reverse any of these.

## Why this exists

The user is worn out by job searching. They check many sites, fear they are missing sources, and have no source list of their own for the US and Canada. They want three things:

1. **One page** instead of many sites.
2. **Fake and bad postings screened out.** The specific fear is fake jobs that lure foreign applicants into AI video calls to harvest their face and voice. They trust postings on an employer's own site over postings scattered across recruiting pages and social media.
3. **Academic research roles alongside industry ones**: paid technician, assistant or trainee-type positions, mainly in the US, with visa information visible.

They are **not fixed on a field yet** and want to switch and add fields freely.

Success looks like this: the user stops opening job sites by hand, trusts what the page shows, and can tell at a glance where a posting came from and what it says about visas and pay.

## Goals

1. One page, refreshed every morning, with no computer of the user's switched on.
2. Every job shows its **origin**: fetched from the employer's own hiring page, or reposted by a job board.
3. The agent finds and verifies the US and Canada sources. This is the core work of the project.
4. Fields can be switched on the page and added without code. A field can bring its own sources.
5. Visa and pay information is shown as the posting states it, never guessed.
6. A first version is live on GitHub within a few days, and nothing depends on the development machine.

## Non-goals

- Detecting fake postings from their text. The board reports origin; it does not claim to judge honesty.
- Continental Europe.
- LinkedIn, Indeed, or anything behind a login (from the brief).
- Accounts, logins, or automatic syncing of feedback between devices.
- A local server or local feedback database in the early steps (agent's call, see below).
- Deciding the user's visa eligibility. The board shows what postings say.

## Anti-goals

These would make the project a failure even if it technically works:

- A posting labelled "direct", "sponsors visas" or "paid" on a guess.
- A board that looks healthy while its sources have silently broken.
- Personal data in the public project or on the public page: the CV, contact details, or feedback history.
- A build that is not usable before the development machine is gone.
- A page so full that reading it is tiring again (agent's inference from "tired of job searching").

## Constraints

- **Hosting (decided):** GitHub Actions fetches daily; GitHub Pages serves the page. Free account, so the repository and the page are public. The user accepted that anyone with the link can see the job list.
- **Development machine:** Windows and temporary; it will not be available after a few days. `git`, Python 3.12, `uv`, Node and npm are installed. `gh` and `make` are not.
- **Development network:** `myworkdayjobs.com` could not be reached from the first development network. Greenhouse's API and GitHub are reachable. Do not bypass TLS checks. Live checks of sources that could not be reached happen on GitHub's runners, and web research goes through the search tools.
- **GitHub:** the user has an account. No repository exists for this project. The user must create it, because the GitHub command-line tool is not installed.
- **Source rules (brief):** public pages only, respect robots rules and terms, polite identified client, rate limits, cached raw responses. Never LinkedIn or Indeed.
- **Working rules ([CLAUDE.md](../../../CLAUDE.md)):** `npm test` before every commit; small commits; journal voice.
- **After approval (brief):** execution is autonomous. Decisions and reasons go to `STATUS.md` and `QUESTIONS.md`.
- **Stack (brief):** Python 3.12 with `uv`; a static page in plain HTML, CSS and JavaScript reading JSON; no framework; no mandatory LLM.
- **Art direction (brief):** unchanged. Calm, newspaper-like, text-first.

## Approaches considered

**A. GitHub first, small and real — chosen.** Put the project on GitHub at once. A daily job fetches from a first batch of verified employer hiring pages and 사람인, and publishes a simple page with field and place switches. Then grow in steps. *Trade-off:* the first version is small and jobs-only. But it is live before the development machine is gone, and every source is tested where it will really run.

**B. The brief's order, local first.** Build the full foundation locally, then sources, page, feedback and insights, with GitHub last. *Trade-off:* the most thorough base. But university sources could not be reached from the first development network, so they cannot be tested there, and the development machine is gone before the project reaches GitHub.

**C. Source list first, board second.** Research a checked list of hiring pages and hand it over as a page to use by hand; build the board afterwards. *Trade-off:* useful within a day, but the user keeps clicking through pages until the board exists.

**Dropped:** ready-made job-alert services and aggregators as the main source. They are the unverified pool the user wants to avoid.

**The choice:** A, borrowing from C: the page lists every employer hiring page it reads, with links, so the user can browse them by hand from day one. The user replied to the approaches by sharing their GitHub account; the agent read that as choosing A. Approval of this document confirms it.

## What the user decided

- **Reading style:** balanced exploration. Useful matches first, with room for adjacent items that may reveal a new direction.
- **Fields for the prototype:** five, with UX design kept open.
  1. Academic neuroscience research, wet and dry
  2. Medical AI and health-tech engineering
  3. Neurotech and biosignal data science
  4. Product planning in health-tech
  5. UX design
- **Field flexibility:** fields must be switchable and changeable as freely as possible later.
- **Places:** no continental Europe. Abroad means English-speaking countries only. England is acceptable. The US is strongly preferred.
- **Korean sources:** two or three sites are enough, such as 사람인 and 잡코리아.
- **US and Canada sources:** the user has none; the agent finds them.
- **Pay:** academic technician and intern-type roles must be paid.
- **Hosting:** GitHub, public page accepted.

## Agent's calls

### Origin and trust

- Each job carries `origin: direct | board`. `direct` means fetched from the employer's own hiring system. `board` means it came from a job board or aggregator.
- Direct jobs rank above board jobs of similar score. Board jobs stay visible, labelled "via job board · not verified".
- When the same job is found both ways, the card is the direct one and links to the employer's page.
- A "direct only" filter hides board jobs. It starts off, so nothing is hidden silently.
- The "open" action always goes to the employer's own page when one is known.
- The page never says "verified" or "safe". It states where the posting came from.

### Employer directory

- `config/employers.yaml` generalizes the brief's `config/ats_companies.yaml`. Each entry: employer name, type (`university | research_institute | hospital_research | company`), hiring system, slug or URL, region, field tags, `h1b_lottery_exempt` flag, why it is listed, and the date and result of the last verification.
- An employer whose hiring system cannot be read politely or permissibly is kept as **link-only**: it appears in the employer list for browsing by hand but is not fetched.
- The page shows the full employer list with links.

### Visa and pay labels

- Replace the brief's single `sponsorship` value with what the posting states: mentions of H-1B, J-1, "sponsorship available", "no sponsorship", or nothing stated. Keep the brief's rule: never infer a positive from weak wording.
- A "no H-1B lottery" tag appears on jobs from universities and nonprofit research institutes. It is set per employer in the directory, never inferred from posting text. It states a fact about the employer type, not a promise to sponsor.
- `paid: yes | no | unknown`. Jobs stated as unpaid are hidden. Unknown is shown with an honest label.
- Visa rules are in flux. A web check on 2026-11-27 relied on law-firm and university pages, not official ones. Before visa labels ship, recheck the lottery exemption, the H-1B payment proclamation and the J-1 categories against official sources, and record the result in `SOURCES.md` or `STATUS.md`.
- Note (2026-11-30): the visa and pay labels are now quotations of the posting's own words, not verdicts; see `QUESTIONS.md` Q28. After review, a card with no visa wording shows no visa line (not "not mentioned"), and no job is hidden as unpaid, not even by its title.

### Places

- Regions: `KR`, `US`, `CA`, `UK`, `GLOBAL` (worldwide remote), plus `OTHER` and `UNKNOWN`. Korea is kept from the brief, which says the user applies locally from Seoul.
- Regions and their vocabulary live in `config/regions.yaml`, so another English-speaking country can be added without code.
- `OTHER` covers continental Europe and anywhere else not listed. It is hidden by default, with a count and a way to reveal it.
- US jobs get a small ranking boost. It must be small enough that a strong Canada or UK match still beats a weak US one.

### Fields

- One YAML file per field, discovered by scanning the folder, as in the brief.
- A field file may carry its own news feeds and its own employer or source selections, so a new field arrives with its sources.
- The health-tech fields should require both a role keyword group and a healthcare keyword group, so that healthcare alone does not match.

### Sources

- **Korea:** 사람인 (official API, needs a key) and 잡코리아 (access method to verify). A third, research-focused board is optional; candidates to verify are 하이브레인넷 and BRIC.
- **US, Canada, UK:** employers' own hiring pages first, grouped as universities, research institutes, hospital research departments, and medical AI, health-tech and neurotech companies. Then a few academic and specialist job boards, labelled as board origin.
- The brief's long Korean source list and its design-only sources are no longer required. Design sources remain candidates for the UX design field only.
- Every named source is a candidate until verified, as in the earlier draft.

### Feedback and insights

- Feedback lives in the browser, with export and import, as the brief describes for Pages.
- The local feedback API and local SQLite feedback store are out of scope until there is a reason for them.
- Feedback and insights come after sources, in step 4.

### Public project hygiene

- The CV file is never committed. It is excluded before the first commit.
- Public documents use neutral wording: no name, contact details or employer.
- The personal "Why this exists" entry in `QUESTIONS.md` is not committed as written; its substance lives here in neutral words.
- Feedback exports and any state holding personal events never enter the repository or the published site.

### Other

- Add one line at the top of `BRIEF.md` pointing to this document as the newer source of truth, so a future session does not follow superseded parts.
- Entry points are `uv run` commands. A `Makefile` may wrap them, but nothing may require `make`.
- Optional LLM scoring is deferred. It needs an API key on GitHub and the board must not depend on it.

## What the page looks like

The brief's art direction applies. A rough sketch of the finished page:

```
Morning Board                                  Fri 27 Nov · updated 06:04 KST

Fields  [Academic research] [Medical AI] [Neurotech] [Product planning] [UX design]
Places  [Korea] [US] [Canada] [UK] [Remote]
Jobs    [ ] direct only   [ ] hide "no sponsorship"   [ ] remote only

JOBS
Research Technician II · <University>, <Department>            Boston · US
direct from employer · paid · no H-1B lottery · visa: not stated
matched: research technician, fMRI · Academic research · 2d
open  👍  👎  ★

Clinical AI Integration Engineer · <Company>                   Remote · US
direct from employer · remote (US) · visa: "sponsorship available"
matched: FHIR, clinical AI · Medical AI · 1d

Data Analyst, Sleep Laboratory · <Hospital>                    Toronto · CA
via job board · not verified · visa: not stated
matched: sleep, EEG · Neurotech · 4d

Show more (41)        3 hidden outside your places · show

OPPORTUNITIES   (step 3)
READ            (step 3)

Sources   ● Greenhouse 06:01   ● Workday 06:02   ○ 사람인: no key
Employers read today: <full list, each a link to its hiring page>
```

The 👍 👎 ★ actions appear only once they work, in step 4.

## Order of building

**Step 1 — live on GitHub (before the development machine is gone).**
Repository on GitHub. Scaffold, models, and the classifiers needed for one honest card: region, remote, origin, visa-as-stated, pay. Adapters for Greenhouse, Lever and Ashby, plus Workday if it proves readable and permitted. 사람인 if a key exists, otherwise visibly disabled. A first batch of verified employers. The daily workflow and Pages deployment. The page with field and place switches, the sources footer and the employer list.
*Done when:* a scheduled run on GitHub has succeeded with no laptop involved, and the page shows real, direct-origin jobs for at least the academic research and medical AI fields.

**Step 2 — breadth.**
US, Canada and UK source research per field and place. 잡코리아 and the Korean research board. Academic and specialist job boards as board origin. Deduplication between direct and board postings.

**Step 3 — opportunities and news.**
Per-field feeds and event sources. The Korea-time filter for online events, from the brief.

**Step 4 — feedback and insights.**
👍 👎 ★, click logging in the browser, export and import, and the insights page.

**Step 5 and after.**
The brief's source-discovery cycles. Optional LLM scoring if the user asks for it.

This reorders the brief's milestones: GitHub deployment moves from Milestone 5 to step 1.

## Risks to prove early

- **University hiring systems.** Whether Workday and similar systems can be read politely and permissibly is unproven, and cannot be tested from the current network. If not, those employers become link-only or arrive through academic job boards.
- **Blocked runners.** Some sites may refuse GitHub's servers. The source footer must show this honestly; the fallback is link-only.
- **사람인 key.** Only the user can apply for it.
- **잡코리아.** No public API is known. It may end up link-only.
- **Scheduled workflows.** GitHub does not guarantee exact times and may disable schedules on quiet public repositories. Verify the current rule and design for it.
- **Visa facts.** See the recheck requirement above.

## Things only the user can do

These are hand-offs, not questions, and the agent gives click-by-click directions for each:

1. Create an empty public repository on GitHub and sign in when `git` asks on the first push.
2. Turn on Pages for the repository, with GitHub Actions as the source.
3. Optionally apply for a 사람인 API key and add it as a repository secret.
4. Before giving up the development machine, remove private files from it. The project itself is safe on GitHub.

## Continuity

Everything needed to resume lives in the repository: this document, `docs/plan.md`, `STATUS.md`, `JOURNAL.md`, `QUESTIONS.md` and `SOURCES.md`. A new session on any machine follows the brief's resume order and continues from the last unchecked plan item.

## Answers to the reviewer's questions

A reviewer read this document on 2026-11-27 and raised four questions. The user had already asked for building to start, so these are agent's calls, recorded in `QUESTIONS.md` for the user to reverse.

### What counts as "permitted" for a hiring system with no documented API

The brief's bar applies: the listing is public without a login, the site's robots rules do not disallow the path, its terms do not forbid reading public listings by program, and requests stay polite. A source that fails any of these is link-only. A source whose terms are only vaguely worded is link-only until the user says otherwise.

If universities fail the bar, step 1 still counts as done when research institutes on Greenhouse, Lever or Ashby give direct academic postings. Universities then appear as links in the employer list, and `STATUS.md` says plainly that academic coverage is thin.

### The deadline and what comes after

"A few days" is treated as two. The first upload happens as soon as one adapter, the pipeline, the page and the workflows exist, so that a scheduled run can succeed before the machine goes. Further adapters, the wider employer list and the visa fixture set follow that upload.

No next machine is assumed. Step 1 must run unattended for an unknown stretch: a failed source keeps yesterday's postings, an invalid run never replaces a good page, and the footer shows the truth. Any later session resumes from the repository.

### What is public, and under which name

- **Requests to employers:** the client identifies itself with a generic name, `morning-board/0.1 (personal job board; polite)`. It carries no account name, address or repository link.
- **Commits:** they carry the GitHub no-reply address, never a personal or work address.
- **The repository:** it sits under the user's own account name, so the account name appears in the repository and page addresses. The user accepted a public job list. They have not yet been asked about the brief, this design, the journal and `QUESTIONS.md` being public alongside it.
- **Therefore:** nothing is uploaded until the user confirms what may be public. The default offered is a public repository with neutral documents. The alternative is a private repository for code and notes, publishing only the built page to a second public repository; it needs a little more setup by the user.

### The brief's general job boards

Remote OK, We Work Remotely, Himalayas, Jobicy and Built In are no longer required. They are the unverified pool and would crowd the page. Step 2 considers Hacker News "Who is hiring", for its explicit visa wording, Canada Job Bank, as a government source, and academic and specialist boards, all as board origin. The others return only if a field and place stays thin.

## Left to the builder

- How state persists between GitHub runs, within the rule that only public posting data is stored there.
- Data file layout, export format and schema versions.
- HTTP limits, retry policy and cache lifetime.
- Scoring numbers, recency decay, the size of the US boost, deduplication thresholds.
- How `npm test` wraps the Python and JavaScript tests.
- Page layout details within the art direction.
- Which employers form the first batch, and how many.
- Test layout and fixtures.

The earlier draft's provisional decisions in `QUESTIONS.md` (Q02 to Q22) stand as sensible starting defaults for these, except where this document supersedes them: Q03 and Q04 (regions and visa labels change), Q10 (feedback is browser-only for now), Q17 (state on GitHub is the builder's choice), Q20 (this design now exists), and Q22 (GitHub, not macOS, is the first runtime).
