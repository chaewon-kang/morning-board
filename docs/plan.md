# Morning Board — Step 1 Implementation Plan: live on GitHub

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish a daily, public, jobs-only Morning Board on GitHub Pages that shows real postings fetched directly from verified employers' hiring pages, filterable by field and place.

**Architecture:** A Python pipeline runs on GitHub Actions each morning: fetch per employer → normalize → classify (place, remote, visa wording, pay) → score against YAML fields → write static JSON. A plain HTML/CSS/JS page on GitHub Pages reads that JSON. The only state carried between runs is the previously published JSON, read back from the live site.

**Tech Stack:** Python 3.12, `uv`, `httpx`, `pyyaml`, `selectolax`, `python-dateutil`, pytest; vanilla HTML/CSS/JS with Node's built-in test runner; GitHub Actions and Pages.

**Spec:** [docs/superpowers/specs/2026-11-27-morning-board-design.md](superpowers/specs/2026-11-27-morning-board-design.md). It wins over [BRIEF.md](../BRIEF.md) where they differ. [CLAUDE.md](../CLAUDE.md) gives the working rules. Executors read all three.

**Scope:** This plan covers the design's step 1 only. Steps 2 to 5 are outlined at the end and each gets its own plan when reached.

## Global Constraints

- Python 3.12 with `uv`. No frontend framework. No mandatory LLM.
- Runs on GitHub Actions and GitHub Pages, free account, public repository and page. Nothing may depend on the development machine or require `make`.
- Regions: `KR`, `US`, `CA`, `UK`, `GLOBAL`, `OTHER`, `UNKNOWN`. Continental Europe is `OTHER` and hidden by default.
- Five fields, one YAML file each, discovered by scanning `fields/`. Adding a field requires zero code.
- Every job carries `origin: direct | board`. Step 1 has direct sources only. The page never says "verified" or "safe".
- Never label sponsorship `yes`, `paid: yes`, or a region on a guess. Unknown is an honest answer.
- Public pages and official APIs only. A source with no documented API is fetched only if it is public without login, its robots rules allow the path, and its terms do not forbid reading public listings by program; otherwise it is link-only. The client sends the generic User-Agent `morning-board/0.1 (personal job board; polite)` with no account name, address or repository link. At most one request per host every 2 seconds, 20-second timeout, at most 2 retries, honor `Retry-After`, no retry on 401/403. Never LinkedIn or Indeed. Never bypass a block or a TLS check.
- `myworkdayjobs.com` could not be reached from the first development network. Greenhouse, Lever, Ashby, 사람인, PyPI, npm and GitHub were reachable. Sources that could not be reached are checked on GitHub runners or through the web search tools.
- **Privacy:** the CV, `private/`, `.env`, feedback exports and raw caches are never committed or published. Public files carry no name, contact details or employer of the user. Commits use the repository-local GitHub no-reply identity: the user name `<owner>` and the address `<id>+<owner>@users.noreply.github.com`.
- Run `npm test` before every commit. Commit small and often. Message = what changed + why, in the journal's naturalist voice: a field notebook, observation first, then the act. Example: `Teach the board to read places: "Boston, MA" is US, "Milan" stays out of sight`.
- Execution is autonomous. Record decisions and reasons in `STATUS.md`; append open questions with the interim decision to `QUESTIONS.md`. Keep `JOURNAL.md` and `SOURCES.md` current at each task.
- Real data only: no invented slugs, postings, timestamps or source health.

## Review Focus

1. **A source answers 200 with an empty or reshaped payload.** The board must show that source as empty or failed, never healthy, and keep yesterday's postings marked stale after a failure. Pinned in Tasks 6–8 and 11.
2. **Visa wording that negates or contradicts itself** ("not eligible for H-1B sponsorship", support and denial in one posting). Never `yes`. Pinned in Tasks 3 and 10.
3. **Ambiguous places** ("Cambridge", "Georgia", "Remote (Americas)", "New York or Toronto"). No confident wrong region. Pinned in Task 3.
4. **Hostile or odd posting content**: HTML or script in titles, `javascript:` links. Rendered as text; unsafe links dropped. Pinned in Tasks 2 and 12.
5. **A run where every source fails, or browser storage is unavailable.** An empty board must not replace a good one, and the page must still render with defaults. Pinned in Tasks 11 and 12.

---

## File map

| Path | Responsibility |
| --- | --- |
| `.gitignore`, `pyproject.toml`, `.python-version`, `package.json`, `scripts/test.mjs` | Privacy guard, runtime, the `npm test` wrapper |
| `morning_board/models.py`, `text.py`, `config.py` | Types, text normalization, YAML loading |
| `morning_board/classify.py`, `matching.py` | Place, remote, visa, pay rules; scoring |
| `morning_board/http.py` | Polite cached HTTP client |
| `sources/__init__.py`, `base.py`, `greenhouse.py`, `lever.py`, `ashby.py` | Source registry, protocol, adapters |
| `morning_board/pipeline.py`, `export.py`, `validate.py`, `fetch.py` | Daily run, JSON export, export validation, CLI |
| `config/regions.yaml`, `visa.yaml`, `employers.yaml`; `fields/*.yaml` | Editable rules, employer directory, field profiles |
| `public/index.html`, `styles.css`, `js/logic.js`, `js/app.js` | The page |
| `scripts/verify_employers.py` | Live check of every employer entry |
| `.github/workflows/checks.yml`, `daily.yml` | Tests on push; daily fetch and Pages deploy |
| `tests/`, `tests/sources/`, `tests/js/`, `tests/fixtures/` | Tests and real fixtures |
| `STATUS.md`, `JOURNAL.md`, `SOURCES.md`, `QUESTIONS.md` | Resume state, field notes, source decisions, open questions |

**Order for the deadline:** the development machine may be gone in two days, and a scheduled run must succeed before then. So the first upload comes early: Tasks 1 → 2 → 3 → 4 → 5, then Task 6 (Greenhouse), a seed of verified Greenhouse employers from Task 9, Task 11, Task 12 and Task 13 up to the first upload. Tasks 7, 8, the rest of 9, 10 and 14 follow that upload. **Nothing is uploaded until the user confirms what may be public** (see the design's "What is public").

**Dependencies and parallelism:** Tasks 1 → 2 → 3 → 4 → 5 run in order. Tasks 6, 7, 8 (adapters) are independent and run in parallel. Tasks 11 and 12 depend only on Tasks 2–5 and the JSON shape defined in Task 11, so they may overlap with the adapters. Task 9 needs 6–8. Task 10 needs 9. Task 13 needs everything before it and a GitHub repository created by the user. Task 14 is gated on a probe.

---

### Task 1: Repository, privacy guard, test harness

**Files:**
- Create: `.gitignore`, `pyproject.toml`, `.python-version`, `package.json`, `scripts/test.mjs`, `tests/test_privacy.py`, `tests/js/smoke.test.mjs`, `README.md`, `STATUS.md`, `JOURNAL.md`, `SOURCES.md`, `private/notes.md` (ignored)
- Modify: `QUESTIONS.md`, `BRIEF.md` (one pointer line at the top), `docs/superpowers/specs/2026-11-27-morning-board-design.md` (neutral wording only)

**Interfaces:**
- Produces: `npm test` runs `uv run pytest -q` then `node --test tests/js/`, and exits nonzero if either fails.

- [x] **Step 1:** `git init -b main`. Set the repository-local identity from Global Constraints with `git config user.name` and `git config user.email`. Do not touch the global config.
- [x] **Step 2:** Write `.gitignore` before anything is staged: `*.docx`, `*.doc`, `*.pdf`, `*.hwp`, `private/`, `.env`, `cache/`, `state/`, `public/data/`, `prev/`, `feedback-export*.json`, `.venv/`, `node_modules/`, `__pycache__/`, `.pytest_cache/`.
- [x] **Step 3:** Write the failing privacy test.

```python
# tests/test_privacy.py
def test_no_personal_files_tracked():
    tracked = git_ls_files()
    assert not [p for p in tracked if p.lower().endswith((".docx", ".doc", ".pdf", ".hwp"))]
    assert not [p for p in tracked if p.startswith("private/") or p == ".env"]

def test_tracked_text_has_no_stray_email_addresses():
    # every e-mail address in tracked files outside tests/fixtures/ must end with an allowed domain
    allowed = ("users.noreply.github.com", "noreply@anthropic.com", "example.com")
    assert stray_emails(git_ls_files(), allowed, skip_prefix="tests/fixtures/") == []
```

- [x] **Step 4:** Create `pyproject.toml` (project `morning-board`, `requires-python = ">=3.12"`, dependencies `httpx`, `pyyaml`, `selectolax`, `python-dateutil`; dev group `pytest`; pytest `testpaths = ["tests"]`, `pythonpath = ["."]`), `.python-version` (`3.12`), `package.json` (`"private": true`, `"scripts": {"test": "node scripts/test.mjs"}`), `scripts/test.mjs`, and a one-assertion `tests/js/smoke.test.mjs`. Run `uv sync`.
- [x] **Step 5:** Move the personal "Why this exists" entry out of `QUESTIONS.md` into `private/notes.md`; leave a two-line neutral entry pointing to the design. In the design, reword the machine and network lines neutrally ("the development machine is temporary"; "some hiring sites could not be reached from the first development network"). Add to the top of `BRIEF.md`: `> Newer decisions live in docs/superpowers/specs/2026-11-27-morning-board-design.md and win where they differ.`
- [x] **Step 6:** Write `STATUS.md` (current task, decisions with reasons, dependency reasons, user hand-offs outstanding), `JOURNAL.md` (first entry), `SOURCES.md` (headings: accepted, link-only, rejected, visa-fact checks), `README.md` (what it is, how to run `uv run python fetch.py` and `npm test`).
- [x] **Step 7:** Run `npm test`. Expected: exit 0. Run `git status --short` and confirm no `.docx` appears.
- [x] **Step 8:** Commit.

### Task 2: Models, text, configuration, five fields

**Files:**
- Create: `morning_board/__init__.py`, `morning_board/models.py`, `morning_board/text.py`, `morning_board/config.py`, `fields/academic-neuroscience.yaml`, `fields/medical-ai.yaml`, `fields/neurotech.yaml`, `fields/health-product-planning.yaml`, `fields/ux-design.yaml`, `config/employers.yaml` (empty list), `tests/test_models.py`, `tests/test_config.py`

**Interfaces:**
- Produces:

```python
# models.py — all frozen dataclasses
REGIONS = ("KR", "US", "CA", "UK", "GLOBAL", "OTHER", "UNKNOWN")
class Item:
    id: str                      # f"{system}:{slug}:{native_id}"
    kind: str                    # "job" | "opportunity" | "news"
    title: str; org: str; url: str
    posted_at: datetime | None   # timezone-aware UTC
    location_raw: str
    description_text: str        # plain text, never exported
    source_id: str               # f"{system}:{slug}"
    origin: str                  # "direct" | "board"
    region: str = "UNKNOWN"
    eligible_regions: tuple[str, ...] = ()
    remote: str = "unknown"      # onsite | hybrid | remote | remote_global | unknown
    sponsorship: str = "unknown" # yes | no | unknown
    visa_mentions: tuple[str, ...] = ()   # subset of ("H-1B", "J-1", "TN", "OPT")
    paid: str = "unknown"        # yes | no | unknown
    h1b_lottery_exempt: bool = False
    raw_tags: tuple[str, ...] = ()
class Field:
    slug: str; name: str
    include: tuple[str, ...]; exclude: tuple[str, ...]
    require_any: tuple[tuple[str, ...], ...]
    weight: dict[str, float]     # keys "job", "opp", "news"
    sources: tuple[str, ...] | str   # "all" or source_id prefixes
    employers: tuple[dict, ...] = () # extra employer entries carried by the field
    feeds: tuple[dict, ...] = ()     # parsed now, used in step 3
class Employer:
    name: str
    type: str      # university | research_institute | hospital_research | company
    system: str    # greenhouse | lever | ashby | workday | link_only
    slug: str; careers_url: str; region: str
    fields: tuple[str, ...]      # informational: which fields it was listed for
    h1b_lottery_exempt: bool
    why: str; verified: str; verified_result: str
class Match:
    item_id: str; field: str; score: float; why: tuple[str, ...]
class SourceHealth:
    source_id: str; status: str  # ok | empty | stale | failed | disabled
    count: int; checked_at: datetime; reason: str = ""
class ConfigError(ValueError): ...

# text.py
def norm(s: str) -> str            # NFC, casefold, whitespace collapsed
def html_to_text(html: str) -> str # unescapes entities, strips tags and script/style, one space between blocks

# config.py
def load_fields(root: Path) -> list[Field]      # fields/*.yaml, slug = file stem, sorted by slug
def load_employers(root: Path, fields: list[Field]) -> list[Employer]  # config/employers.yaml plus field-carried entries; duplicate (system, slug) kept once
```

- [x] **Step 1:** Write failing tests.

```python
def test_korean_text_round_trips():
    assert norm("프로덕트 디자이너") == "프로덕트 디자이너"
def test_html_to_text_neutralizes_markup():
    assert html_to_text("&lt;p&gt;EEG &amp;amp; fMRI&lt;/p&gt;&lt;script&gt;alert(1)&lt;/script&gt;") == "EEG & fMRI"
def test_five_seed_fields_load():
    assert [f.slug for f in load_fields(REPO)] == ["academic-neuroscience", "health-product-planning", "medical-ai", "neurotech", "ux-design"]
def test_adding_a_field_needs_no_code(tmp_path):   # copy fields/, add sixth.yaml
    assert len(load_fields(tmp_path)) == 6
def test_bad_field_file_names_itself(tmp_path):    # weight given as a string
    with pytest.raises(ConfigError, match="broken.yaml"): load_fields(tmp_path)
def test_field_can_carry_its_own_employer(tmp_path):
    assert any(e.slug == "carried" for e in load_employers(tmp_path, load_fields(tmp_path)))
def test_item_rejects_unknown_region():
    with pytest.raises(ValueError): make_item(region="EU")
```

- [x] **Step 2:** Run `uv run pytest tests/test_models.py tests/test_config.py -q`. Expected: FAIL, modules missing.
- [x] **Step 3:** Implement the interfaces. `Item.__post_init__` validates the enumerated values.
- [x] **Step 4:** Write the five field files, English and Korean keywords, `weight: {job: 3, opp: 2, news: 1}`, `sources: all`. Intent per field:
  - `academic-neuroscience`: paid lab roles on both the wet and dry side: research technician, technologist, assistant, associate, specialist, lab manager, neuroimaging or research data analyst, research software engineer, 연구원. `require_any` one group of neuroscience terms (neuro, brain, EEG, fMRI, MRI, sleep, epilepsy, electrophysiology, imaging, 뇌, 신경, 수면). Exclude postdoc, professor, faculty, tenure.
  - `medical-ai`: AI or ML engineer, clinical AI, medical imaging, healthcare integration, interoperability, FHIR, EMR/EHR, solutions or implementation engineer. `require_any` a role group and a healthcare group.
  - `neurotech`: biosignal, EEG, BCI, neural data, sleep technology, signal processing, data scientist. `require_any` a neuro or biosignal group.
  - `health-product-planning`: product manager, product owner, 서비스기획, 기획자, product operations, technical program manager. `require_any` a role group and a healthcare group.
  - `ux-design`: the brief's UX field: product designer, UX/UI designer, UX researcher, 프로덕트 디자이너, service design, design systems. Exclude interior, fashion, graphic-only.
  - All fields exclude `re:\b1[0-9]\+ years`, director, VP, vice president.
- [x] **Step 5:** Run the tests. Expected: PASS. Run `npm test`. Commit.

### Task 3: Classifiers

**Files:**
- Create: `morning_board/classify.py`, `config/regions.yaml`, `config/visa.yaml`, `tests/test_classify.py`

**Interfaces:**
- Consumes: `Item`, `Employer`, `norm` from Task 2.
- Produces:

```python
class Rules: ...                                  # loaded vocabulary
def load_rules(root: Path) -> Rules
def classify_region(location_raw: str, prior: str | None, rules: Rules) -> tuple[str, tuple[str, ...]]  # (region, eligible_regions sorted)
def classify_remote(location_raw: str, text: str) -> str
def classify_sponsorship(text: str, rules: Rules) -> tuple[str, tuple[str, ...]]  # (yes|no|unknown, visa_mentions)
def classify_paid(title: str, text: str) -> str
def classify_item(item: Item, employer: Employer | None, rules: Rules) -> Item   # also copies h1b_lottery_exempt
```

Rules that the tests do not fully determine: worldwide-remote wording gives `("GLOBAL", ("GLOBAL",))`. Exactly one listed country gives that region. Two or more listed regions give `("UNKNOWN", (sorted regions))`. A place in an unlisted country gives `("OTHER", ("OTHER",))`. Nothing resolvable gives the prior if there is one, else `("UNKNOWN", ())`. Sponsorship is `yes` only on an explicit statement that visas are sponsored; relocation help or "international candidates welcome" alone is `unknown`; an explicit denial is `no`; both in one text is `unknown`. Sponsorship stays `unknown` for `KR` items. `paid` is `no` only for wording about the role itself ("unpaid internship", "volunteer position", "without compensation"), and `yes` only when a currency amount is stated.

- [x] **Step 1:** Write failing tests.

```python
@pytest.mark.parametrize("loc,prior,expected", [
    ("Boston, MA", None, ("US", ("US",))),
    ("Toronto, ON", None, ("CA", ("CA",))),
    ("London, ON", None, ("CA", ("CA",))),
    ("London, UK", None, ("UK", ("UK",))),
    ("서울 강남구", None, ("KR", ("KR",))),
    ("Seoul, South Korea", None, ("KR", ("KR",))),
    ("Remote - US", None, ("US", ("US",))),
    ("Remote - Worldwide", None, ("GLOBAL", ("GLOBAL",))),
    ("Remote (Americas)", None, ("UNKNOWN", ())),
    ("Milan, Italy", None, ("OTHER", ("OTHER",))),
    ("New York, NY or Toronto, ON", None, ("UNKNOWN", ("CA", "US"))),
    ("", "US", ("US", ("US",))),
    ("", None, ("UNKNOWN", ())),
    ("Cambridge", "UK", ("UK", ("UK",))),
    ("Cambridge", None, ("UNKNOWN", ())),
    ("Georgia", None, ("UNKNOWN", ())),
])
def test_region(loc, prior, expected): assert classify_region(loc, prior, RULES) == expected

@pytest.mark.parametrize("loc,text,expected", [
    ("Remote - US", "", "remote"), ("Remote - Worldwide", "", "remote_global"),
    ("Boston, MA", "Hybrid, 3 days in office", "hybrid"), ("Boston, MA", "This role is on-site.", "onsite"),
    ("Boston, MA", "", "unknown"),
])
def test_remote(loc, text, expected): assert classify_remote(loc, text) == expected

@pytest.mark.parametrize("text,expected", [
    ("Visa sponsorship is available for this position.", ("yes", ())),
    ("We are unable to sponsor visas for this role.", ("no", ())),
    ("Must be authorized to work in the United States without sponsorship.", ("no", ())),
    ("This position is not eligible for H-1B sponsorship.", ("no", ("H-1B",))),
    ("Relocation assistance is provided.", ("unknown", ())),
    ("We sponsor H-1B visas. Contract roles are not eligible for sponsorship.", ("unknown", ("H-1B",))),
    ("J-1 scholars are welcome to apply.", ("unknown", ("J-1",))),
    ("", ("unknown", ())),
])
def test_sponsorship(text, expected): assert classify_sponsorship(text, RULES) == expected

@pytest.mark.parametrize("title,text,expected", [
    ("Research Intern", "This is an unpaid internship.", "no"),
    ("Lab Volunteer", "Volunteer position in our lab.", "no"),
    ("Research Technician", "Pay range: $24.50 - $31.00 per hour", "yes"),
    ("Research Technician", "Benefits include unpaid leave of absence.", "unknown"),
    ("Research Technician", "", "unknown"),
])
def test_paid(title, text, expected): assert classify_paid(title, text) == expected
```

- [x] **Step 2:** Run `uv run pytest tests/test_classify.py -q`. Expected: FAIL.
- [x] **Step 3:** Write `config/regions.yaml` (countries, US states and abbreviations, Canadian provinces and abbreviations, UK nations and major cities, Korean cities in Korean and English, common continental-European and other countries as `OTHER`, ambiguous names, worldwide-remote phrases) and `config/visa.yaml` (positive phrases, negative phrases, visa-type patterns). Implement the functions.
- [x] **Step 4:** Run the tests. Expected: PASS. Run `npm test`. Commit.

### Task 4: Matching and scoring

**Files:**
- Create: `morning_board/matching.py`, `tests/test_matching.py`

**Interfaces:**
- Consumes: `Item`, `Field`, `Match`, `norm`; the real `fields/*.yaml`.
- Produces:

```python
HALF_LIFE_DAYS = 14; UNDATED_DECAY = 0.5; NO_SPONSOR_FACTOR = 0.25; US_BOOST = 1.1; BOARD_FACTOR = 0.85
def score_item(item: Item, field: Field, now: datetime) -> Match | None
def match_all(items: list[Item], fields: list[Field], now: datetime) -> dict[str, list[Match]]  # item id -> matches, best first
```

Patterns are literal, case-insensitive and NFC-normalized, with word boundaries on ASCII letters, unless prefixed `re:`. An include pattern scores 3 in the title, otherwise 1 in the description, once per pattern. Any exclude pattern in the title removes the match. Each `require_any` group needs one hit in title or description. `score = points × weight[kind] × 2^(−age_days/14) × sponsorship factor × US boost × origin factor`, where the weight key for `opportunity` is `opp`, the sponsorship factor is 0.25 for a non-`KR` job with `sponsorship == "no"`, the US boost applies when `region == "US"`, and the origin factor is 0.85 for `board`. `why` lists the matched include patterns.

- [x] **Step 1:** Write failing tests with a synthetic one-keyword field (`weight.job = 3`).

```python
def test_title_hit_today_kr(): assert score(title_hit, region="KR", age=0) == pytest.approx(9.0)
def test_half_life(): assert score(title_hit, region="KR", age=14) == pytest.approx(4.5)
def test_no_sponsorship_abroad(): assert score(title_hit, region="CA", age=0, sponsorship="no") == pytest.approx(2.25)
def test_us_boost(): assert score(title_hit, region="US", age=0) == pytest.approx(9.9)
def test_board_origin(): assert score(title_hit, region="KR", age=0, origin="board") == pytest.approx(7.65)
def test_undated(): assert score(title_hit, region="KR", posted_at=None) == pytest.approx(4.5)
def test_description_hit_scores_one_point(): assert score(desc_hit, region="KR", age=0) == pytest.approx(3.0)
def test_exclude_in_title_removes(): assert score_item(item("Postdoc keyword"), field_excluding("postdoc"), NOW) is None
def test_pm_does_not_match_rpm(): assert score_item(item("Motor at 3000 rpm"), field_including("PM"), NOW) is None
def test_korean_keyword(): assert score_item(item("뇌과학 연구원 채용"), field_including("연구원"), NOW) is not None
```

Then pin the real fields:

```python
@pytest.mark.parametrize("title,desc,field,matches", [
    ("Research Technician II, Sleep Neuroscience Laboratory", "", "academic-neuroscience", True),
    ("Postdoctoral Fellow, Neuroscience", "", "academic-neuroscience", False),
    ("Research Technician, Plant Genetics", "", "academic-neuroscience", False),
    ("Machine Learning Engineer, Medical Imaging", "Radiology AI for hospitals", "medical-ai", True),
    ("Machine Learning Engineer, Ads Ranking", "", "medical-ai", False),
    ("EEG Data Scientist", "", "neurotech", True),
    ("Product Manager, Clinical Workflow", "EHR integrations for hospitals", "health-product-planning", True),
    ("Product Manager, Payments", "", "health-product-planning", False),
    ("Senior Product Designer", "", "ux-design", True),
    ("Interior Designer", "", "ux-design", False),
    ("프로덕트 디자이너", "", "ux-design", True),
])
def test_seed_fields(title, desc, field, matches): ...
```

- [x] **Step 2:** Run `uv run pytest tests/test_matching.py -q`. Expected: FAIL.
- [x] **Step 3:** Implement. Adjust the field files, not the tests, until the seed-field cases pass.
- [x] **Step 4:** Run the tests. Expected: PASS. Run `npm test`. Commit.

### Task 5: Polite HTTP client and source protocol

**Files:**
- Create: `morning_board/http.py`, `sources/__init__.py`, `sources/base.py`, `tests/test_http.py`, `tests/sources/__init__.py`

**Interfaces:**
- Produces:

```python
# http.py
class HttpError(Exception):
    status: int | None; reason: str
def redact(url: str) -> str      # masks query values whose key contains key, token or secret
class PoliteHttp:
    def __init__(self, cache_dir: Path, *, user_agent: str, min_interval: float = 2.0, timeout: float = 20.0,
                 retries: int = 2, ttl_seconds: int = 86400, transport: httpx.BaseTransport | None = None,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep): ...
    def get(self, url: str) -> bytes

# sources/base.py
class SourceParseError(Exception): ...
def check(module, employer: Employer, http: PoliteHttp, now: datetime) -> tuple[list[Item], SourceHealth]
    # ok when items, empty when the source truly lists none, failed on HttpError or SourceParseError (reason redacted)

# sources/__init__.py
SYSTEMS: dict[str, ModuleType]   # imports greenhouse, lever, ashby, workday, saramin when present; missing modules are skipped
```

Each adapter module exposes `SYSTEM: str`, `KIND = "job"`, `METHOD = "api"`, `fetch(employer: Employer, http: PoliteHttp) -> list[Item]` and a pure `parse(body: bytes, employer: Employer) -> list[Item]`.

- [x] **Step 1:** Write failing tests with `httpx.MockTransport`, a fake clock and a recording `sleep`.

```python
def test_second_get_inside_ttl_uses_cache(): assert network_calls == 1
def test_403_is_not_retried(): assert attempts == 1 and err.status == 403
def test_500_then_success(): assert attempts == 3 and body == b"ok"
def test_three_500s_raise(): assert err.status == 500
def test_429_honors_retry_after(): assert max(sleeps) >= 3
def test_same_host_requests_wait(): assert sleeps[0] >= 2.0
def test_user_agent_is_sent(): assert seen_headers["user-agent"].startswith("morning-board/")
def test_redact_hides_keys(): assert "SECRET" not in redact("https://x.test/?access-key=SECRET&q=ai")
def test_cache_filename_has_no_query(): assert "SECRET" not in "".join(p.name for p in cache_dir.iterdir())
def test_check_reports_failed_with_reason(): assert health.status == "failed" and health.count == 0
def test_check_reports_empty(): assert health.status == "empty"
```

- [x] **Step 2:** Run `uv run pytest tests/test_http.py -q`. Expected: FAIL.
- [x] **Step 3:** Implement. Cache file name is the SHA-256 of the URL. Writes are atomic.
- [x] **Step 4:** Run the tests. Expected: PASS. Run `npm test`. Commit.

### Tasks 6, 7, 8: Greenhouse, Lever and Ashby adapters (parallel, one worker each)

**Files (per adapter `<sys>`):**
- Create: `sources/<sys>.py`, `tests/sources/test_<sys>.py`, `tests/fixtures/<sys>/<slug>.json`
- Touch nothing else. The registry in `sources/__init__.py` picks the module up by name.

**Interfaces:**
- Consumes: `Item`, `Employer`, `html_to_text`, `PoliteHttp`, `SourceParseError`.
- Produces: the adapter module contract from Task 5, with `Item.origin == "direct"`, `Item.id == f"{SYSTEM}:{employer.slug}:{native_id}"`, `Item.source_id == f"{SYSTEM}:{employer.slug}"`, `Item.org == employer.name`.

Endpoints: Greenhouse `https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`; Lever `https://api.lever.co/v0/postings/{slug}?mode=json`; Ashby `https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true`. The real fixture is the truth about field names; confirm against the provider's public documentation and note any difference in `SOURCES.md`.

- [x] **Step 1:** Capture one real response with a single polite GET for a real board that has postings. Trim it to at most five postings, keeping the structure intact. Record the URL and capture date in `SOURCES.md`.
- [x] **Step 2:** Write failing tests.

```python
def test_parses_every_listed_posting(): assert len(items) == LISTED_IN_FIXTURE
def test_first_item_fields(): assert (first.title, first.url, first.org) == (TITLE, URL, employer.name)
def test_identity(): assert first.id == f"{SYSTEM}:{employer.slug}:{NATIVE_ID}" and first.origin == "direct"
def test_description_is_plain_text(): assert "<" not in first.description_text and first.description_text
def test_posted_at_is_utc(): assert first.posted_at is None or first.posted_at.utcoffset() == timedelta(0)
def test_not_json_raises(): pytest.raises(SourceParseError, parse, b"<html>blocked</html>", employer)
def test_reshaped_payload_raises(): pytest.raises(SourceParseError, parse, b'{"unexpected": true}', employer)
def test_empty_board_is_empty_success(): assert parse(EMPTY_PAYLOAD, employer) == []
def test_one_bad_posting_does_not_sink_the_rest(): assert len(parse(ONE_BAD_ONE_GOOD, employer)) == 1
def test_id_survives_title_edit(): assert parse(RETITLED, employer)[0].id == first.id
```

- [x] **Step 3:** Run `uv run pytest tests/sources/test_<sys>.py -q`. Expected: FAIL.
- [x] **Step 4:** Implement `parse` and `fetch`. Unlisted postings are skipped where the provider marks them.
- [x] **Step 5:** Run the tests. Expected: PASS. Run `npm test`. Commit.

### Task 9: Employer directory, first batch

**Files:**
- Create: `scripts/verify_employers.py`, `tests/test_employers.py`
- Modify: `config/employers.yaml`, `SOURCES.md`

**Interfaces:**
- Consumes: `load_employers`, `SYSTEMS`, `check`.
- Produces: a directory of verified entries; `uv run python scripts/verify_employers.py [--write]` prints one line per employer (`status count name`) and with `--write` updates `verified` and `verified_result`.

- [x] **Step 1:** Write the failing test.

```python
def test_directory_is_valid_and_verified():
    employers = load_employers(REPO, load_fields(REPO))
    assert len({(e.system, e.slug) for e in employers}) == len(employers)
    assert all(e.careers_url.startswith("https://") and e.why for e in employers)
    assert all(e.verified and e.verified_result.startswith("ok") for e in employers if e.system != "link_only")
    assert all(e.type in ("university", "research_institute") for e in employers if e.h1b_lottery_exempt)
    assert {"KR", "US"} <= {e.region for e in employers}
```

- [x] **Step 2:** Research candidates with web search, US first: research institutes and universities, hospital research departments, medical AI and health-tech companies, neurotech companies, then Canada, UK and Korea. For each candidate find its hiring system and slug.
- [x] **Step 3:** Verify every Greenhouse, Lever and Ashby slug with one live request. Keep those that return postings. Employers on unreadable or unproven systems (Workday and others) go in as `system: link_only` with their careers URL. Rejected candidates and the reason go to `SOURCES.md`. Aim for breadth across the five fields; do not pad with unverified entries.
- [x] **Step 4:** Recheck against official pages (USCIS, State Department) that universities and nonprofit research organizations are exempt from the H-1B annual cap, and the present state of the H-1B payment proclamation. Record sources and date in `SOURCES.md`. Set `h1b_lottery_exempt` only where the official definition clearly applies.
- [x] **Step 5:** Run `uv run python scripts/verify_employers.py --write`, then `uv run pytest tests/test_employers.py -q`. Expected: PASS. Run `npm test`. Commit.

### Task 10: Sponsorship fixture set

**Files:**
- Create: `tests/fixtures/classifiers/sponsorship.yaml`, `tests/test_sponsorship_fixtures.py`
- Modify: `config/visa.yaml`

- [x] **Step 1:** From real postings fetched in Task 9, collect at least 40 excerpts: sentences about visas, work authorization or relocation, and visa-silent postings. Each entry: `text`, `label` (`yes | no | unknown`), `source_url`, `captured`. At least 8 of each label. Keep excerpts short.
- [x] **Step 2:** Write the test.

```python
def test_fixture_set_is_big_enough(): assert len(F) >= 40 and all(count(l) >= 8 for l in ("yes", "no", "unknown"))
def test_never_a_false_yes(): assert [f for f in F if f.label != "yes" and predicted(f) == "yes"] == []
def test_agreement(): assert agreement(F) >= 0.9
```

- [x] **Step 3:** Run `uv run pytest tests/test_sponsorship_fixtures.py -q`. Tune `config/visa.yaml`, never the labels, until it passes. Rerun `tests/test_classify.py`.
- [x] **Step 4:** Run `npm test`. Commit.

### Task 11: Pipeline, export, validation, command line

**Files:**
- Create: `morning_board/pipeline.py`, `morning_board/export.py`, `morning_board/validate.py`, `fetch.py`, `tests/test_pipeline.py`, `tests/test_export.py`, `tests/js/fixtures/sample-jobs.json`, `tests/js/fixtures/sample-meta.json`

**Interfaces:**
- Consumes: everything from Tasks 2–5. Tests use fake adapter modules, not the real ones.
- Produces:

```python
class RunReport:
    generated_at: datetime; items: list[Item]; matches: dict[str, list[Match]]
    health: list[SourceHealth]; first_seen: dict[str, str]; stale_ids: frozenset[str]
def load_previous(directory: Path) -> dict | None      # last published jobs.json and meta.json; None if absent or invalid
def run_daily(root: Path, now: datetime, http: PoliteHttp, previous: dict | None = None, systems: dict | None = None) -> RunReport
def export_site(report: RunReport, employers: list[Employer], fields: list[Field], out_dir: Path) -> None
def validate_export(out_dir: Path) -> list[str]        # problems; empty list means valid
```

`fetch.py [--out public/data] [--previous DIR] [--only SOURCE_ID]` writes to a temporary directory, validates, then replaces `--out`. Exit 0 when valid, 1 otherwise, leaving `--out` untouched.

`jobs.json`: `{"schema": 1, "generated_at": iso, "items": [...]}`. Each item has `id, kind, title, org, url, posted_at, first_seen, location_raw, region, eligible_regions, remote, sponsorship, visa_mentions, paid, origin, h1b_lottery_exempt, source_id, stale, matches: [{field, score, why}]`. Only items with at least one match are exported. `description_text` is never exported. Keys sorted, items sorted by `id`.

`meta.json`: `{"schema": 1, "generated_at", "fields": [{slug, name}], "regions": [...], "sources": [{id, status, ok, failed, count, checked_at}], "employers": [{name, type, system, careers_url, region, h1b_lottery_exempt, status, count, reason}], "counts": {fetched, matched}}`. `sources` is one row per system; 사람인 appears as `disabled` with reason `no key` until its adapter exists.

Behavior the tests pin: an employer whose fetch fails keeps its previous items, marked `stale: true`, with status `stale`. An employer that truly lists nothing has status `empty` and its previous items are dropped. `first_seen` is carried forward by item id; new items get today's date.

- [x] **Step 1:** Write failing tests.

```python
def test_one_failure_does_not_sink_the_run(): assert statuses == {"fake:good": "ok", "fake:bad": "failed"} and len(report.items) == 2
def test_failed_source_keeps_yesterday_marked_stale(): assert report.stale_ids == {"fake:bad:1"} and status("fake:bad") == "stale"
def test_empty_source_drops_yesterday(): assert "fake:quiet:1" not in ids(report) and status("fake:quiet") == "empty"
def test_first_seen_survives(): assert report.first_seen["fake:good:1"] == "2026-11-20"
def test_export_is_deterministic(): assert bytes_of(run1) == bytes_of(run2)
def test_description_never_exported(): assert "description_text" not in jobs_json_text
def test_validate_rejects_empty_board(): assert "no items" in validate_export(empty_dir)[0]
def test_validate_rejects_unsafe_url(): assert validate_export(dir_with("javascript:alert(1)"))
def test_cli_keeps_old_export_when_invalid(): assert exit_code == 1 and old_jobs_json_unchanged
def test_all_sources_failing_with_no_previous_is_invalid(): assert exit_code == 1
```

- [x] **Step 2:** Run `uv run pytest tests/test_pipeline.py tests/test_export.py -q`. Expected: FAIL.
- [x] **Step 3:** Implement. Write the two sample JSON files for the page tests from a real export once adapters exist; until then hand-build them to the schema above.
- [x] **Step 4:** Run the tests. Expected: PASS. Run `npm test`. Commit.
- [x] **Step 5 (after Task 9):** Run `uv run python fetch.py` twice against the real directory. Expected: exit 0, real jobs, identical `items` on the second run, no duplicate ids. Record counts per source and per field × region in `JOURNAL.md`. Commit.

### Task 12: The page

**Files:**
- Create: `public/index.html`, `public/styles.css`, `public/js/logic.js`, `public/js/app.js`, `tests/js/logic.test.mjs`
- Delete: `tests/js/smoke.test.mjs`

**Interfaces:**
- Consumes: the `jobs.json` and `meta.json` shapes from Task 11.
- Produces (ES module `public/js/logic.js`, no DOM access):

```js
export const DEFAULT_PREFS   // all fields, regions ["KR","US","CA","UK","GLOBAL"], directOnly false, hideNoSponsor false, remoteOnly false, showOther false
export function selectCards(items, prefs)    // one card per item: {...item, score, fieldTags, why}; best score among selected fields; sorted by score desc, then id
export function rankCards(cards, limit = 10) // first 8 by score, then up to 2 cards whose field or source is absent from those 8, then fill by score
export function hiddenCount(items, prefs)    // field-matching items hidden by the place filter
export function ageLabel(iso, nowIso)        // "today", "2d", "3w"
export function safeUrl(u)                   // u when http(s), else null
export function loadPrefs(storage, meta) / savePrefs(storage, prefs)   // never throw
```

Place filter: an item passes when `eligible_regions` intersects the selected regions. `UNKNOWN` items show only while all five place chips are on. `OTHER` items show only when `showOther` is true. `remoteOnly` keeps `remote` and `remote_global`. Chip labels: Korea, US, Canada, UK, Remote (`GLOBAL`).

- [x] **Step 1:** Write failing tests in `tests/js/logic.test.mjs` using the sample fixtures.

```js
test("an item matching two selected fields appears once with both tags")
test("US-only remote is absent when only Remote is selected")
test("a US+CA item shows when only Canada is selected")
test("OTHER is hidden by default and counted by hiddenCount")
test("UNKNOWN shows only with all five places on")
test("rankCards gives two of ten places to a field missing from the top eight")
test("rankCards order is stable for equal scores (by id)")
test("safeUrl('javascript:alert(1)') === null")
test("loadPrefs returns defaults when storage throws or holds corrupt JSON")
test("ageLabel: same day 'today', 2 days '2d', 21 days '3w'")
```

- [x] **Step 2:** Run `node --test tests/js/`. Expected: FAIL.
- [x] **Step 3:** Implement `logic.js`, then `app.js`, `index.html` and `styles.css` to the brief's art direction and the design's sketch: masthead with date and last update, field chips, place chips, job filters, cards (title link, org, location and region tag, text badges for origin, remote, pay, visa wording, "no H-1B lottery", stale; why-matched; field tags; age), "Show more", hidden-count line, sources footer, employer list with links. All fetched text is set with `textContent`. Data URLs are relative so the page works under `/morning-board/`. Light theme by default, dark mode by system setting with a remembered toggle. States for loading, load failure and no matches. Only the "open" action exists in step 1; Opportunities and Read are not rendered yet.
- [x] **Step 4:** Run `node --test tests/js/` and `npm test`. Expected: PASS.
- [x] **Step 5:** Serve `public/` locally with real data (`uv run python -m http.server 8787 -d public`) and look at it at desktop and phone widths in both themes. Check three cards against their source postings for place, remote and visa labels. Record what was seen in `JOURNAL.md`. Commit.

### Task 13: Workflows and first deployment

**Files:**
- Create: `.github/workflows/checks.yml`, `.github/workflows/daily.yml`, `tests/test_workflows.py`

**Interfaces:**
- Consumes: `npm test`; `fetch.py --previous prev --out public/data`.

`daily.yml`: triggers `schedule` at `0 21 * * *` (06:00 KST), `workflow_dispatch`, and `push` to `main`. Permissions `contents: read`, `pages: write`, `id-token: write`. One concurrency group, no cancel-in-progress. Steps: checkout; set up `uv`; `uv sync --frozen`; download the live `data/jobs.json` and `data/meta.json` into `prev/`, tolerating failure; run `fetch.py`; upload only `public/` as the Pages artifact; deploy. A failed fetch or validation stops before deploy, so the previous page stays. `SARAMIN_KEY` is passed from secrets when present.

- [x] **Step 1:** Look up the current major versions of the checkout, setup-uv, setup-node, configure-pages, upload-pages-artifact and deploy-pages actions, and GitHub's current rule on disabling scheduled workflows in quiet public repositories. Record both in `STATUS.md`.
- [x] **Step 2:** Write the failing test.

```python
def test_daily_workflow_contract():
    wf = load(".github/workflows/daily.yml")
    assert "0 21 * * *" in crons(wf) and "workflow_dispatch" in triggers(wf)
    assert permissions(wf) == {"contents": "read", "pages": "write", "id-token": "write"}
    assert index_of_step(wf, "fetch.py") < index_of_step(wf, "deploy-pages")
    assert uploaded_path(wf) == "public"
def test_checks_workflow_runs_npm_test(): assert "npm test" in run_lines(load(".github/workflows/checks.yml"))
```

- [x] **Step 3:** Write both workflows. Run `uv run pytest tests/test_workflows.py -q` and `npm test`. Expected: PASS. Commit.
- [x] **Step 4 (needs the user's repository):** `git remote add origin https://github.com/<owner>/<name>.git`; `git push -u origin main`. The user signs in when prompted. The user then sets Settings → Pages → Source to "GitHub Actions".
- [x] **Step 5:** Confirm through the public API (`/repos/<owner>/<name>/actions/runs`) that checks and the daily workflow succeeded, and through the published `data/meta.json` that sources are healthy from GitHub's runners. Open the published page and compare it with the local one.
- [ ] **Step 6:** After the next 21:00 UTC, confirm a scheduled run succeeded. Record the run and the page address in `STATUS.md` and `JOURNAL.md`. Commit.

### Task 14: Workday probe (gated)

- [x] **Step 1:** Through the web tools, read Workday's robots rules for two hiring hosts and its terms as they apply to public job listings. Record the findings in `SOURCES.md`.
- [x] **Step 2:** If reading is not permitted, keep those employers link-only, record the decision in `STATUS.md` and stop.
- [ ] **Step 3:** If permitted, add a `probe/**`-triggered workflow that fetches one listing response on a GitHub runner and commits it to the probe branch as a fixture. Fetch that branch locally.
- [ ] **Step 4:** Build `sources/workday.py` to the Tasks 6–8 contract and tests against that fixture, adding `PoliteHttp.post_json` if the listing endpoint needs it. Move verified university and institute entries from `link_only` to `workday`. Run `npm test`. Commit.

Outcome 2026-11-30: reading is not clearly permitted; Workday employers stay link-only. See SOURCES.md.

## Step 1 acceptance

- [ ] A scheduled run on GitHub succeeded with no laptop involved.
- [x] The published page shows real, direct-origin jobs for at least the academic research and medical AI fields.
- [x] The sources footer and employer list are truthful, including disabled and link-only entries.
- [x] No personal file or address is in the repository or on the page.
- [ ] `STATUS.md` names the next unchecked task; `JOURNAL.md` and `SOURCES.md` hold the evidence.

## Later steps (each gets its own plan)

- **Step 2 — breadth:** source research per field × place; 사람인 once a key exists; 잡코리아; a Korean research board; academic and specialist job boards as `board` origin; deduplication between direct and board postings.
- **Step 3 — opportunities and news:** per-field feeds and event sources; the Korea-time filter for online events.
- **Step 4 — feedback and insights:** 👍 👎 ★, click logging in the browser, export and import, the insights page.
- **Step 5 and after:** the brief's source-discovery cycles; optional LLM scoring on request.
