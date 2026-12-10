# Real S&P 500 Total Return

A single static web page that charts the S&P 500's **inflation-adjusted total return in USD**, so you can see
long-term investment performance in terms of real purchasing power.

> Status: approved. This file is the contract; the implementation follows it.

## What it shows

One chart: the growth of a hypothetical investment in the S&P 500 (price + reinvested dividends), deflated by
US CPI-U, from January 1871 to the latest complete month.

- Y axis: value of an initial **$10,000** investment in real dollars (dollars of the latest month in the data).
- X axis: calendar time, monthly resolution.
- Default **log scale** so early decades remain visible next to later ones; a **Linear / Log** toggle switches scales.
- Pointer tooltip: date, real value, nominal value, and cumulative real return since inception.
- A short methodology note under the chart (sources, dividends, CPI, limitations).
- Chart only: no summary-stat cards and no time-range presets.

## Static-site constraints

- No backend, no build step required to view the built site, no runtime dependencies or CDN calls.
- The built output works from `file://` and from any static host, including a GitHub Pages project
  subpath (`/<repo>/`), because all asset URLs are relative.
- Data is committed in the repo and loaded locally (a `<script>` data file, because `fetch` of local CSV
  fails under `file://`).
- Viewing the Jekyll *source* `index.html` directly is not supported; use a local build (see Hosting).

## Files

- `index.html` — the page content with Jekyll front matter.
- `_layouts/default.html` — the HTML shell (head, metadata, stylesheet and script tags).
- `assets/main.css` — page styles.
- `assets/app.js` — the chart code (vanilla JS + SVG, no libraries).
- `_config.yml` — Jekyll configuration (title, description, exclusions; no theme or plugins).
- `data/sp500tr-real-monthly.csv` — committed dataset (the source of truth for the numbers).
- `data/sp500tr-data.js` — generated copy of the dataset used by the page; writes `window.SP500TR_DATA`.
- `scripts/build_data.py` — regenerates both data files from the sources (needs network + `xlrd`).
- `Gemfile` — pins the `github-pages` gem for local preview only.
- `.gitignore` — ignores build output (`_site/`, `.jekyll-cache/`, `vendor/`).
- `README.md` — this contract.

## Hosting (GitHub Pages with Jekyll)

- Published as a GitHub Pages **project site**: `https://<owner>.github.io/<repo>/`.
- Source is deployed from the `main` branch, repository root. GitHub Pages runs Jekyll in safe mode, so the
  site uses no plugins and no theme; `_config.yml` excludes `scripts/`, `README.md`, `AGENTS.md`, and
  `Gemfile` from the published output.
- `_layouts/default.html` and `index.html` are processed by Jekyll; `data/` files have no front matter and
  are copied through byte-for-byte.
- The data build is manual and local: run `python3 scripts/build_data.py` and commit the outputs before
  pushing. Pages never runs it.
- Local preview: `bundle exec jekyll serve` (Ruby + Bundler). To check the published output without Ruby,
  open `_site/index.html` from a normal build.
- Deployment steps: `git init`, commit, add the `origin` remote, push `main`; then in the repository
  settings choose **Pages → Build and deployment → Deploy from a branch → main → / (root)**.

## Data definition

**Sources**

- **1871-01 → 2024-07:** Robert Shiller's monthly dataset (`ie_data.xls`), which provides the S&P Composite
  price, dividends, CPI-U, and a real total-return price series. The run uses Shiller's `Real Total Return
  Price` column, which reproduces the standard formula (monthly price change plus dividends reinvested,
  deflated by CPI) to within rounding.
- **2024-08 → latest:** the official S&P 500 Total Return index (`^SP500TR`, monthly close) and CPI-U
  (`CPIAUCNS`) from FRED. The series is anchored to Shiller's last month and forward-filled monthly.

**Series**

- `nominal_tr`: cumulative growth multiple of $1 invested at 1871-01 (price + dividends, no fees or taxes).
- `real_tr`: `nominal_tr` deflated by CPI-U, expressed in dollars of the last month in the data.
- End month: the latest month for which both the total-return index and CPI-U are available. If a monthly CPI
  print is missing (e.g. the October 2025 shutdown gap), the build interpolates it geometrically between the
  neighboring months.

**CSV format** — `data/sp500tr-real-monthly.csv`:

```
date,nominal_tr,real_tr,cpi
1871-01,1.000000,1.000000,12.464
...
```

One row per month, values rounded to 6 decimals. Sorted ascending, no gaps.

## Data build

```
python3 scripts/build_data.py
```

Downloads the sources, writes the CSV and the JS copy, and prints sanity checks (row count, first/last month,
end multiple, real CAGR, and a 1990-onward checkpoint). Requires Python 3 and `xlrd`. Rendering the site with
Jekyll is a separate step; see Hosting.

## Methodology notes (shown on the page)

- History before 1957 is the S&P predecessor index as reconstructed by Shiller; 1871–present is a backtest,
  not a live index.
- Dividends are assumed reinvested monthly; no taxes, fees, or slippage.
- "Real" values use CPI-U and are stated in dollars of the latest month in the data.
- Recent months are spliced from the official S&P 500 Total Return index, so the very latest values can be
  revised slightly as data settles.

## Acceptance criteria

- A Jekyll build (`bundle exec jekyll build`, or the GitHub Pages build) produces `_site/` containing
  `index.html`, `assets/`, and `data/`; the published page renders identically to the current design.
- The built page works when opened from `file://`, and resolves its styles, script, and data under the
  `/<repo>/` project subpath on GitHub Pages.
- The log/linear toggle works, the tooltip reports the correct date and values, and the chart is readable at
  common viewport widths.
- No Liquid errors, and `data/` files are copied unchanged.
- The build script reproduces the committed data and passes its printed checks, including a 1990-onward real
  total return within ~2% of an independent calculation.

<!-- Open questions resolved: history = 1871 (Shiller); data = committed snapshot; scope = chart only. -->
