# Probe

A small tool for looking at a few web addresses from a GitHub runner, when the development network cannot reach them.

How to use it:

1. Create a branch named `probe/<something>`.
2. Put one address per line in `probe/targets.txt` (blank lines and lines starting with `#` are skipped; at most 60).
3. Push the branch and wait for the "Probe" run to finish.
4. Fetch the branch and read `probe/results/`: `index.json` lists every address, and `01.json`, `02.json` and so on hold each answer (status, content type, final address, size, whether the body was cut, and the first 120,000 characters of text).

The probe makes one polite request per address: the project's own User-Agent, at least two seconds between requests to one host, no retry. A failure is written down, not hidden. Results are never merged into `main`.

**One address per host in a probe run**, unless the host's own delay is honoured. The probe cannot read a host's `Crawl-delay`; its gap is always two seconds. The second probe of 2026-11-30 asked `news.ycombinator.com` for two pages two seconds apart although that host's robots file asks for 30 seconds (SOURCES.md, Hacker News). To ask one host for several pages, split them across runs spaced by at least the host's delay.

Details:

- A line can ask for a different length of text for that one address with a trailing ` | head=<n>`, for example `https://example.org/terms | head=400000`. The address is everything before the ` | `. The most that can be asked is 1,000,000; a malformed value is ignored and the default is used.
- Each result and each row of `index.json` carries `truncated`: `true` when the answer was longer than 5 MB and the probe stopped reading, otherwise `false`.
- A malformed address is recorded with the error `refused: invalid address`, and an address that is not http or https with `refused: not http(s)`; neither makes a request.
- Each run first deletes the earlier numbered results (`01.json` and so on) and `index.json` in `probe/results/`, and nothing else, so the folder always matches the list.
