> Newer decisions live in docs/superpowers/specs/2026-11-27-morning-board-design.md and win where they differ.

# BRIEF.md — "Morning Board": a personal opportunity dashboard

## What this is
A local-first daily dashboard that aggregates three streams — **jobs**, **opportunities**
(meetups, webinars, 공모전, volunteering, courses, it does not tie to this, be flexible with opportunities please), and **news to read** — news as in like related field news, some new information to catch up on to, across one or more

**fields** the user is exploring and one or more **regions** (Korea, US, Canada).
One page, checked once a day like the morning paper. Must run on a macos laptop from a single cloned
folder, and later from GitHub Actions + GitHub Pages with no server.

The user is based in Seoul (Asia/Seoul) and is applying both locally and to US/Canada roles.
Everything about region handling follows from that.

## How we work (Superpowers)
This project uses the Superpowers plugin. Phase order is fixed:
1. **Brainstorm + plan WITH the user** (`/superpowers:brainstorm`, then write the plan).
   This is the only phase where questions are welcome. Pressure-test the field × region model,
   the source list, and the page layout. Put the resulting plan in `docs/plan.md`.
2. **Execution is autonomous.** From the first implementation commit onward: do not ask the
   user questions. Decide, record the decision and reason in `STATUS.md`, proceed. Use TDD and
   the debugging skills as Superpowers prescribes. Use subagents for independent work (source
   adapters are independent of each other — parallelize them).
3. A new session always begins by reading `docs/plan.md`, `STATUS.md`, `JOURNAL.md`, in that
   order, and resumes from the last unchecked plan item.

## Core concepts
- **Source**: one adapter that fetches items from one place (API, RSS, or HTML page). Lives in
  `sources/<name>.py`. Declares `kind: job|opportunity|news`, `method: api|rss|html`,
  `regions: [KR|US|CA|GLOBAL]`, `rate_limit`, and implements `fetch()` and `healthcheck()`.
  Returns normalized `Item`s (below). Caches raw responses in `cache/`.
- **Item**: `{id, kind, title, org, url, posted_at, location_raw, region (KR|US|CA|GLOBAL|
  UNKNOWN), remote (onsite|hybrid|remote|remote_global|unknown), sponsorship (yes|no|unknown),
  starts_at (for events, tz-aware), online (bool, for events), summary, raw_tags, source_id}`.
- **Field**: a YAML profile in `fields/<slug>.yaml`: `name, include: [...], exclude: [...],
  sources: [...] | all, weight: {job, opp, news}`. Fields are discovered by scanning the folder.
  Adding a field must require zero code.
- **Region**: a fixed set — `KR`, `US`, `CA`, `GLOBAL` (remote-worldwide / online). Assigned per
  Item by the region classifier (below). Each source also declares the regions it serves, used
  as a prior when an item's location is ambiguous.
- **Match**: an Item scored against a Field, filtered by selected Regions. Scoring v1 =
  keyword/regex with field weights + recency decay + a penalty for `sponsorship: no` on
  non-KR jobs. Scoring v2 (behind a flag) = LLM tagging via `claude -p` headless, producing
  `{relevance 0–1, one_line_why, tags}`. If the LLM is unavailable, v1 runs. The app must
  never depend on the LLM existing.
- **Feedback**: every card has 👍 / 👎 / ★save; every click-through is logged, with field,
  region, source, and kind. Stored in SQLite. Never drop feedback on schema changes — write a
  migration test that proves it survives.

## Classifiers (rule-based, tested, no LLM required)
- **Region**: from `location_raw` + source prior. Vocab in `config/regions.yaml`: country
  names, US state names/abbreviations, Canadian provinces, major cities, "Seoul/서울/판교/…",
  "Remote – US only", "Remote (Americas)", "Remote – worldwide/anywhere/APAC ok" → GLOBAL.
- **Remote**: `onsite|hybrid|remote|remote_global`. "Hybrid 3 days", "in-office" → hybrid/onsite;
  "remote (US)" → remote (region US); "remote anywhere/worldwide/async" → remote_global.
- **Sponsorship** (jobs, non-KR): scan description for positive signals ("visa sponsorship
  available", "we sponsor", "relocation assistance", "open to international candidates") and
  negative signals ("must be authorized to work in the US/Canada", "no sponsorship", "US citizens
  or permanent residents only", "unable to sponsor"). Positive → yes; negative → no; neither →
  unknown. Precision matters more than recall here: a false "yes" is worse than an "unknown".
  Keep the vocab in `config/sponsorship.yaml` and build a labelled fixture set of ≥40 real
  postings to test against.
- **Humane hour** (events): convert `starts_at` to Asia/Seoul; flag `humane: true` if it falls
  between 08:00 and 23:30 KST. Online events outside that window are still stored but hidden
  by default.

## Sources (implement in this order; prove each works before the next)
Reliability over coverage. Official APIs and RSS first; HTML scraping last. For every source:
respect robots.txt, polite User-Agent, rate-limit, cache raw responses, never fetch anything
behind a login. Record every rejected candidate and why in `SOURCES.md`.
**Do NOT implement LinkedIn or Indeed.**

### Jobs — ATS APIs (backbone for all regions)
1. Greenhouse (`boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`),
   Lever (`api.lever.co/v0/postings/{slug}?mode=json`),
   Ashby (`api.ashbyhq.com/posting-api/job-board/{slug}`), Workable public boards.
   Company slugs live in `config/ats_companies.yaml`, grouped by region, each with a note on
   why it's there. Seed by researching: (a) Korean startups and Seoul offices of foreign
   companies on these ATSs; (b) US/CA design-forward product companies and remote-first
   companies known to hire internationally. Verify every slug returns postings before adding.
### Jobs — Korea
2. 사람인 open API (official; env `SARAMIN_KEY`).
3. 원티드 (JSON endpoint behind its search; fragile — wrap in healthcheck).
4. 로켓펀치, 리멤버 커리어, 노트폴리오 jobs, 서핏 jobs, 디스콰이엇.
### Jobs — US / Canada / remote
5. Hacker News "Who is hiring" monthly thread via the Algolia API (parse top-level comments;
   extract org, role, remote/onsite, location, sponsorship phrases — this thread is unusually
   explicit about visas).
6. Remote OK (JSON API), We Work Remotely (RSS), Himalayas (API), Jobicy (API).
7. Dribbble jobs, Behance jobs (design-specific; HTML).
8. Built In (US city boards; HTML, fragile). Canada Job Bank (jobbank.gc.ca feeds).
### Opportunities
9. Luma (lu.ma) — Seoul tech/design calendars AND online design/product events globally.
10. 온오프믹스, 이벤터스 (event-us.kr), 페스타.
11. 링커리어, 위비티 (공모전/대외활동), 1365 자원봉사포털 (volunteering).
12. 한국디자인진흥원 notices. Online: ADPList events, Figma/Config community events, IxDA.
### News
13. RSS set in `config/feeds.yaml`: NN/g, Smashing Magazine, UX Collective, Figma blog,
    Google Design, A List Apart, 요즘IT, 서핏, selected 브런치 authors, 커리어리. Editable list.
14. Hacker News via Algolia API, filtered by field keywords.

## Fields to seed
- `ux-design.yaml` — UX/UI/product design, 프로덕트 디자이너, UX 리서처, 서비스 디자인,
  interaction design, design systems. English + Korean keyword pairs.
- `product-planning.yaml` — 서비스기획, PM/PO, 프로덕트 매니저, 기획자, product manager,
  product operations, technical program manager.
- `health-tech-product.yaml` — intersection of the above with 헬스케어/디지털헬스/병원,
  digital health, healthtech, clinical workflow, EHR/EMR.
Exclude lists remove obvious noise: "10+ years", "director/VP" (configurable), unrelated
"designer" roles (interior, fashion, graphic-only unless the field says otherwise).

## The page
One page. Row one: **field chips** (multi-select). Row two: **region chips** (KR / US / CA /
Remote). Selections persist. Below: three sections — Jobs / Opportunities / Read — each a
list of cards. Card: title, org, location + a small region tag, badges (`remote`, `remote·global`,
`hybrid`, `sponsorship ✓`, `sponsorship ✗`, `online`, `KST-friendly`), one-line why-it-matched,
source tag, field tag, age. Actions: open, 👍, 👎, ★. A ★ view for saved items.
A thin "Sources" footer shows each source's last fetch time and health (green/amber/red).
Filters above the job list: "hide sponsorship ✗", "remote only". Filter above events:
"KST-friendly only" (on by default). Mobile-fine. No login. No accounts.

Visual direction: calm, newspaper-like, text-first. One serif for headings, one sans for body,
generous whitespace, light theme by default with a proper dark mode. Badges are small
text-only chips, muted — the sponsorship ✗ badge is the only one allowed a hint of colour.
No heavy borders, no gradients, no icons beyond the three actions. "Morning paper", not
"job portal". Loads instantly from static JSON.

Second page, `/insights`: what the user has actually read and reacted to over time — by field,
by region, by source, by keyword; which field×region cells get 👍; sources producing only 👎
(candidates to drop); share of non-KR jobs that were sponsorship ✓ vs ✗ vs unknown. Tables and
hairline sparklines. This page exists to answer "which field, which region".

## Architecture
- Python 3.12, `uv`. `httpx`, `feedparser`, `selectolax`, `pyyaml`, `python-dateutil`, stdlib
  `sqlite3` + `zoneinfo`. Minimal deps; justify each in `STATUS.md`.
- `fetch.py`: run enabled sources → normalize → classify (region/remote/sponsorship/humane) →
  dedupe (URL, then fuzzy title+org) → score per field → write SQLite → export
  `public/data/*.json` (one file per kind, plus `meta.json` with source health).
- `public/`: static site, vanilla HTML/CSS/JS, no framework, reads the JSON.
  Feedback goes to a tiny local API (`serve.py`, FastAPI) when local; on Pages it falls back to
  localStorage with export/import. Document the tradeoff in `STATUS.md`.
- `make daily` = fetch + export. `make serve` = local server at :8787.
- Deterministic normalization; idempotent fetch (running twice changes nothing).
- Tests (pytest): per-adapter parser tests on cached real fixtures; classifier tests on the
  labelled fixture sets; dedupe; scoring; schema-migration-preserves-feedback. TDD throughout.
- Portable: `git clone` → `uv sync` → `make daily && make serve` on a fresh laptop.
  Secrets only via env vars; `.env.example` provided.

## Source-discovery cycle (autonomous, after Milestone 5)
Each cycle: pick the thinnest **field × region** cell by item count → research 3–5 candidate
sources → implement the legitimate ones (public, no login, robots-ok) → healthcheck → journal
entry: added, rejected and why, items/day per source, dedupe rate. Stop adding to a cell when
the last two additions yielded <5% new items.

## Milestones (commit at the end of each; check items off in docs/plan.md)
0. Brainstorm + plan with the user. Scaffold, schema, Item/Field/Region models, scoring v1,
   classifiers with fixture tests, STATUS/JOURNAL/SOURCES. Tests green.
1. Sources 1 (all four ATSs, seeded slugs for KR + US/CA), 2, 13. First real `make daily`.
   Page renders real data with field + region chips.
2. Sources 3–4 (KR) and 5–6 (US/CA/remote). Sponsorship badge live. Dedupe solid.
   Source health footer.
3. Feedback (👍👎★) + click logging + `/insights` with the field×region view.
4. Sources 7–12 and 14. Humane-hour filter. LLM scoring v2 behind a flag via `claude -p`,
   graceful fallback.
5. GitHub Actions daily workflow + Pages deploy. Confirm a run succeeds with the laptop closed.
6+. Source-discovery cycles. New `fields/*.yaml` as the user adds them.

## Rules of engagement
- After the brainstorm, don't ask the user questions; decide and write it down.
- Reliability beats coverage. A source that works every day > three that work sometimes.
- Nothing behind a login, nothing that violates a site's terms, nothing that hammers servers.
- Sponsorship: never guess "yes". Unknown is an honest answer.
- Keep the page boring and fast. Show real scores, never a fake "match %".
- Don't stop to ask. Make the call, proceed, and append the question + your interim decision
to QUESTIONS.md. The user reviews QUESTIONS.md at each milestone and may reverse decisions.