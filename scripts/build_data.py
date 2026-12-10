#!/usr/bin/env python3
"""Rebuild data/sp500tr-real-monthly.csv.

Sources:
  * Shiller monthly dataset (1871 .. mid-2024): price, CPI, real total-return price.
  * S&P 500 Total Return index (^SP500TR) + CPI-U (CPIAUCNS) from FRED for recent months.

Requires the packages in requirements.txt (pandas, xlrd, requests). Needs network access.
"""

import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

SHILLER_URL = (
    "https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/"
    "downloads/ie_data.xls"
)
TR_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500TR"
    "?interval=1mo&range=10y"
)
CPI_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS"
CUTOVER = "2024-07"  # last month taken from Shiller; later months are spliced
USER_AGENT = "Mozilla/5.0 (real-sp500tr build script)"

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def shiller_rows(payload):
    """Return price, dividend, CPI, and real total-return price through CUTOVER, indexed by month."""
    df = pd.read_excel(
        io.BytesIO(payload), sheet_name="Data", header=None, usecols=[0, 1, 2, 4, 9],
        names=["date", "price", "div", "cpi", "real_tr"], engine="xlrd",
    )
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["date", "price", "cpi", "real_tr"])
    year = df["date"].astype(int)
    month = ((df["date"] - year) * 100).round().astype(int)
    df = df.assign(year=year, month=month, key=year.map("{:04d}".format) + "-" + month.map("{:02d}".format))
    df = df[(df.year >= 1871) & (df.year <= 2100) & df.month.between(1, 12) & (df.key <= CUTOVER)]
    if df.empty:
        sys.exit("error: no Shiller rows parsed")
    df.index = pd.PeriodIndex(df["key"], freq="M", name="date")
    return df[["price", "div", "cpi", "real_tr"]].sort_index()


def total_return_months(payload):
    """Monthly close of ^SP500TR as a month-indexed Series."""
    result = json.loads(payload)["chart"]["result"][0]
    values = (result["indicators"].get("adjclose") or result["indicators"]["quote"])[0]
    values = values.get("adjclose") or values["close"]
    series = pd.Series(
        values,
        index=pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_localize(None),
    )
    series = series.dropna()
    return series.groupby(series.index.to_period("M")).last()


def cpi_months(payload):
    """CPI-U as a month-indexed Series."""
    series = pd.read_csv(
        io.BytesIO(payload), index_col="observation_date", parse_dates=True, na_values="."
    )["CPIAUCNS"].dropna()
    series.index = series.index.to_period("M")
    return series


def check_1990(shiller, out):
    """Independent cross-check: rebuild real total return from price + dividends."""
    sub = shiller.loc["1990-01":]
    gaps = sub.index[sub["div"].isna()]
    if len(gaps):
        sub = sub.loc[:gaps[0]].iloc[:-1]
    factors = (sub["price"] + sub["div"] / 12) / sub["price"].shift(1) * sub["cpi"].shift(1) / sub["cpi"]
    cumulative = factors.prod()
    end = sub.index[-1]
    if end not in out.index:
        sys.exit("error: checkpoint month %s missing from series" % end)
    observed = out.at[end, "real_tr"] / out.at["1990-01", "real_tr"]
    error = observed / cumulative - 1
    print("checkpoint 1990-01 -> %s: price+dividend %.3fx vs series %.3fx (diff %.4f%%)"
          % (end, cumulative, observed, error * 100))
    if abs(error) > 0.02:
        sys.exit("error: 1990 checkpoint differs by more than 2%%")


def main():
    print("fetching sources ...")
    resp = requests.get(SHILLER_URL, headers={"User-Agent": USER_AGENT}, timeout=120)
    resp.raise_for_status()
    shiller = shiller_rows(resp.content)

    resp = requests.get(TR_URL, headers={"User-Agent": USER_AGENT}, timeout=120)
    resp.raise_for_status()
    tr = total_return_months(resp.content)

    resp = requests.get(CPI_URL, headers={"User-Agent": USER_AGENT}, timeout=120)
    resp.raise_for_status()
    cpi_fred = cpi_months(resp.content)

    cpi0, real0 = shiller["cpi"].iat[0], shiller["real_tr"].iat[0]
    out = pd.DataFrame({
        "nominal_tr": shiller["real_tr"] / real0 * shiller["cpi"] / cpi0,
        "real_tr": shiller["real_tr"] / real0,
        "cpi": shiller["cpi"],
    })

    # Splice later months from the official total-return index + FRED CPI-U.
    anchor = shiller.index[-1]
    if anchor not in tr.index:
        sys.exit("error: no ^SP500TR value for splice month %s" % anchor)

    end = cpi_fred.index.intersection(tr.index).max()
    months = pd.period_range(anchor, end, freq="M")
    tr = tr.reindex(months)
    if tr.isna().any():
        sys.exit("error: ^SP500TR has no value for %s" % tr[tr.isna()].index[0])

    cpi = cpi_fred.reindex(pd.period_range(anchor + 1, end, freq="M"))
    if cpi.notna().sum() == 0:
        sys.exit("error: no CPI-U data from %s to %s" % (anchor + 1, end))
    cpi = np.exp(np.log(cpi).interpolate().bfill().ffill())
    cpi.loc[anchor] = shiller["cpi"].iloc[-1]
    cpi = cpi.reindex(months)

    factors = (tr / tr.shift(1) * cpi.shift(1) / cpi).iloc[1:]
    real = shiller["real_tr"].iloc[-1] / real0 * factors.cumprod()
    out = pd.concat([out, pd.DataFrame({
        "nominal_tr": real * cpi.loc[real.index] / cpi0,
        "real_tr": real,
        "cpi": cpi.loc[real.index],
    })])

    if len(out) < 1800:
        sys.exit("error: unexpected row count %d" % len(out))

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = DATA_DIR / "sp500tr-real-monthly.csv"
    text = out.assign(cpi=out["cpi"].map("{:.3f}".format))
    text.index.name = "date"
    text.to_csv(csv_path, float_format="%.6f", lineterminator="\r\n")

    # Sanity checks
    last = out.index[-1]
    years = (len(out) - 1) / 12
    cagr = out["real_tr"].iloc[-1] ** (1 / years) - 1
    ret_1990 = out["real_tr"].iloc[-1] / out["real_tr"].loc["1990-01"] - 1
    print("rows:", len(out))
    print("first:", out.index[0], "last:", last)
    print("real multiple:", round(out["real_tr"].iloc[-1], 3),
          " x $10,000 = $%s" % f"{out['real_tr'].iloc[-1] * 10000:,.0f}")
    print("real CAGR: %.3f%%" % (cagr * 100))
    print("real total return 1990-01 -> %s: %.1f%%" % (last, ret_1990 * 100))
    check_1990(shiller, out)
    print("wrote", csv_path)


if __name__ == "__main__":
    main()
