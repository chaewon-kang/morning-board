# Probe

A small tool for looking at a few web addresses from a GitHub runner, when the development network cannot reach them.

How to use it:

1. Create a branch named `probe/<something>`.
2. Put one address per line in `probe/targets.txt` (blank lines and lines starting with `#` are skipped; at most 60).
3. Push the branch and wait for the "Probe" run to finish.
4. Fetch the branch and read `probe/results/`: `index.json` lists every address, and `01.json`, `02.json` and so on hold each answer (status, content type, final address, size, and the first 30,000 characters of text).

The probe makes one polite request per address: the project's own User-Agent, at least two seconds between requests to one host, no retry. A failure is written down, not hidden. Results are never merged into `main`.
