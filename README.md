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

## How it runs

- `Checks` runs the tests on every push and pull request.
- `Daily board` fetches the postings every day at 21:00 UTC (06:00 in Korea), and on every push to `main`, then publishes `public/` to GitHub Pages. If the fetch or its validation fails, nothing is deployed and the previous page stays up.

To run it by hand: open the Actions tab, choose "Daily board", then "Run workflow".
The page appears at `https://<owner>.github.io/<repository>/`.

GitHub switches scheduled workflows off in a public repository after 60 days with no repository activity. If the daily run stops, open the Actions tab and enable the workflow again. See https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows
