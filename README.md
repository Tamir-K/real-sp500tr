# Real S&P 500 Total Return

[tamir-k.github.io/real-sp500tr](https://tamir-k.github.io/real-sp500tr/) — one chart of the S&P 500's
inflation-adjusted total return since January 1871.

> Status: approved. This file is the contract.

## What it shows

- The growth of **$10,000** invested in the S&P 500 in January 1871, with dividends reinvested, in the
  purchasing power of the latest month in the data (CPI-U adjusted).
- Monthly resolution, log scale by default, with a **Log / Linear** toggle.
- Hovering the chart shows the date, real value, nominal value, and cumulative real return.

## Reading the chart

- **Real** means after inflation: values are in dollars of the latest month shown.
- **Total return** includes dividends, before taxes, fees, and slippage.
- History before 1957 is Shiller's reconstruction of the S&P predecessor index, not a live index.

## Data and methodology

- **1871–2024:** Robert Shiller's monthly dataset (prices, dividends, and CPI-U), using his real total
  return series.
- **2024 onward:** the official S&P 500 Total Return index and CPI-U from FRED, spliced onto Shiller's last
  month. The newest values can be revised slightly as data settles.
- Real values are the nominal total return deflated by CPI-U, stated in dollars of the latest month. A
  missing monthly CPI print is interpolated between its neighbors.

## Scope

- One chart and a short note under it. No summary cards, no time-range presets.
- Static page: no backend, no accounts, no server-side logic. It reads one committed CSV and must be
  served over HTTP (GitHub Pages or a local server); opening the file directly from disk is not supported.
