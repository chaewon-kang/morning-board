# Morning Board

A personal job board. A Python pipeline reads public job listings from employers' own hiring pages (through the hiring systems' official interfaces) and from one job board's feed, sorts them against a few fields of interest, and writes a static page. Boards it does not read, and employers it cannot read, are listed on the page as links.
It runs once a day on GitHub Actions and publishes to GitHub Pages.
What a posting says about visas and pay is shown as a quotation of its own words, never as a verdict; where nothing was found, the card says nothing, and "unknown" is an honest answer for place and remote work.

Under **Hide**, select **citizenship required** or **no visa sponsorship** to exclude listings that explicitly state that restriction. Both filters start off and are saved in your browser. The rules match common phrases, so check the original listing before applying.

## Where it is

The board is published at `https://<owner>.github.io/<repository>/`.

## Running it locally

- `uv run python fetch.py` builds the data into `public/data/`.
- `uv run python -m http.server 8787 -d public` serves the page at `http://localhost:8787/`.
- `npm test` runs the Python tests with `uv`, then the Node tests, and reports which suite failed if any did. It needs `uv` and Node.

## How it runs

- `Checks` runs the tests on every push and pull request, except pushes to `probe/` branches.
- `Daily board` fetches the postings every day at 21:00 UTC (06:00 in Korea), and on every push to `main` that changes more than records (Markdown files and `docs/`), then publishes `public/` to GitHub Pages. If the fetch or its validation fails, nothing is deployed and the previous page stays up.

To run it by hand: open the Actions tab, choose "Daily board", then "Run workflow".
The page appears at `https://<owner>.github.io/<repository>/`.

GitHub switches scheduled workflows off in a public repository after 60 days with no repository activity. `Keep the schedule awake` runs once a week and enables `Daily board` again through GitHub's API, which is meant to keep that from happening. If the daily run stops anyway, the page says how many days old the board is; open the Actions tab and enable the workflow again. See https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows
