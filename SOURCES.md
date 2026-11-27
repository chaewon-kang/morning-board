# Sources

## Accepted

- Greenhouse Job Board API, an official public API: `https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`. Fixture: board `arcinstitute`, captured 2026-11-27 with one request, trimmed to five postings (the top-level `meta.total` still says 21).
- Differences from the expected mapping: none in field names. `content` arrives HTML-escaped (`&lt;p&gt;`), which `html_to_text` handles; every posting carried `first_published`, so the `updated_at` fallback is exercised only by a test.

## Link-only

Nothing is recorded yet.

## Rejected

Nothing is recorded yet.

## Visa-fact checks

Nothing is recorded yet.

A web check on 2026-11-27 used law-firm and university pages, not official ones. It must be redone against official sources before any visa label ships.
