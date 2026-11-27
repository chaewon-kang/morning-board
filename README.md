# Morning Board

A personal job board. A Python pipeline reads public job listings from employers' official job-board interfaces, sorts them against a few fields of interest, and writes a static page.
It is meant to run once a day on GitHub Actions and publish to GitHub Pages.
It labels what it can read and says "unknown" when it cannot.

## Tests

```
npm test
```

This runs the Python tests with `uv`, then the Node tests, and reports which suite failed if any did. It needs `uv` and Node.

## Daily run

`uv run python fetch.py` will be the daily entry point. It does not exist yet.
