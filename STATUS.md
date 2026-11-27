# Status

## Current task

The daily round is built and has run for real (Task 11): fetch, label, score, export, validate, publish only if valid; 24 Greenhouse employers (of 78 in the directory, 54 link-only) gave 581 postings and 178 matches. The page that reads `public/data/` is built (Task 12): field, place and job filters, ranked cards with plain-word badges, a sources footer and the employer list, under a strict content policy with no outside requests. It awaits a look in a real browser. Task 13 (workflows and first deployment) is next. The rest of Task 9 (Lever and Ashby adapters, more research, the link-only pages that could not be confirmed) follows the first upload.

## Decisions

- Work happens on branch `step-1`. `main` stays empty until the user approves the first upload, so nothing public exists before then.
- The first upload comes early and with one source (Greenhouse), as the plan's "Order for the deadline" says, because the development machine is temporary and a scheduled run must succeed before it goes.
- Requests use the generic User-Agent `morning-board/0.1 (personal job board; polite)`, so no account name, address or repository link reaches any employer's server.
- Commits use the GitHub no-reply identity, so no personal e-mail address enters the public history.
- Tests run through `uv run python -m pytest`, because on the development machine Windows application control blocks `pytest.exe`. The same command works on Linux.
- A privacy test fails the build if a tracked file is a CV, lives under `private/`, or holds an e-mail address outside a short allowed list.

## Dependencies

- `httpx`: HTTP client with a mock transport for tests.
- `pyyaml`: field and config files.
- `selectolax`: HTML to plain text.
- `python-dateutil`: date parsing.
- `pytest`: tests.

## Waiting on the user

1. Create an empty public GitHub repository.
2. Answer Q25 in QUESTIONS.md about what may be public.
3. Turn on Pages with GitHub Actions as the source.
4. Optionally apply for a 사람인 API key.
