#!/usr/bin/env python3
"""Rebuild data/sp500tr-real-monthly.csv and data/sp500tr-data.js.

Sources:
  * Shiller monthly dataset (1871 .. mid-2024): price, CPI, real total-return price.
  * S&P 500 Total Return index (^SP500TR) + CPI-U (CPIAUCNS) from FRED for recent months.

Requires Python 3 and xlrd (pip install xlrd). Needs network access.
"""

import csv
import io
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

try:
    import xlrd
except ImportError:  # pragma: no cover
    sys.exit("error: xlrd is required (pip install xlrd)")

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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")


def fetch(url, user_agent=USER_AGENT):
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def ym(date):
    return "%04d-%02d" % (date.year, date.month)


def shiller_rows(payload):
    """Yield (ym, price, cpi, real_tr_price) through CUTOVER, ascending."""
    book = xlrd.open_workbook(file_contents=payload)
    sheet = book.sheet_by_name("Data")
    out = []
    for r in range(sheet.nrows):
        raw = sheet.cell_value(r, 0)
        if not isinstance(raw, float):
            continue
        year = int(raw)
        month = int(round((raw - year) * 100))
        if not (1871 <= year <= 2100 and 1 <= month <= 12):
            continue
        key = "%04d-%02d" % (year, month)
        if key > CUTOVER:
            continue
        price, div, cpi, real_tr = (sheet.cell_value(r, i) for i in (1, 2, 4, 9))
        if not all(isinstance(v, float) for v in (price, cpi, real_tr)):
            continue
        out.append((key, price, div, cpi, real_tr))
    if not out:
        sys.exit("error: no Shiller rows parsed")
    return out


def total_return_months(payload):
    """Monthly close of ^SP500TR, grouped by YYYY-MM; last value in each month."""
    data = json.loads(payload)
    result = data["chart"]["result"][0]
    timestamps = result["timestamp"]
    quote = result["indicators"]["quote"][0]["close"]
    adj = result["indicators"].get("adjclose", [{}])[0].get("adjclose")
    out = {}
    for i, ts in enumerate(timestamps):
        value = adj[i] if adj else quote[i]
        if value is None:
            continue
        key = ym(datetime.fromtimestamp(ts, tz=timezone.utc))
        out[key] = float(value)
    return out


def cpi_months(payload):
    out = {}
    for row in csv.DictReader(io.StringIO(payload.decode("utf-8"))):
        try:
            out[row["observation_date"][:7]] = float(row["CPIAUCNS"])
        except (KeyError, ValueError):
            continue
    return out


def month_index(key):
    year, month = (int(x) for x in key.split("-"))
    return year * 12 + (month - 1)


def month_key(index):
    return "%04d-%02d" % (index // 12, index % 12 + 1)


def fill_cpi(cpi, start, end):
    """CPI-U by month from start to end, interpolating months FRED never published."""
    out = {}
    known = sorted(k for k in cpi if start <= k <= end)
    for k in known:
        out[k] = cpi[k]
    for i in range(month_index(start), month_index(end) + 1):
        key = month_key(i)
        if key in out:
            continue
        lo = next((j for j in range(i - 1, month_index(start) - 1, -1)
                   if month_key(j) in out), None)
        hi = next((j for j in range(i + 1, month_index(end) + 1)
                   if month_key(j) in out), None)
        if lo is None or hi is None:
            if lo is not None:
                out[key] = out[month_key(lo)]
            elif hi is not None:
                out[key] = out[month_key(hi)]
            else:
                sys.exit("error: no CPI-U data near %s" % key)
        else:
            # geometric interpolation between the surrounding months
            span = hi - lo
            frac = (i - lo) / span
            out[key] = out[month_key(lo)] * (out[month_key(hi)] / out[month_key(lo)]) ** frac
    return out


def main():
    print("fetching sources ...")
    shiller = shiller_rows(fetch(SHILLER_URL))
    tr = total_return_months(fetch(TR_URL))
    cpi_fred = cpi_months(fetch(CPI_URL, user_agent="curl/8.5.0"))

    rows = []
    cpi0 = shiller[0][3]
    real0 = shiller[0][4]
    for key, _price, _div, cpi, real_tr in shiller:
        real = real_tr / real0
        nominal = real * cpi / cpi0
        rows.append((key, nominal, real, cpi))

    # Splice later months from the official total-return index + FRED CPI-U.
    anchor_key, _p, _d, anchor_cpi, anchor_real_tr = shiller[-1]
    if anchor_key not in tr:
        sys.exit("error: no ^SP500TR value for splice month %s" % anchor_key)

    end_key = max(k for k in cpi_fred if k in tr)
    cpi = fill_cpi(cpi_fred, month_key(month_index(anchor_key) + 1), end_key)
    real = anchor_real_tr / real0
    prev_tr = tr[anchor_key]
    prev_cpi = anchor_cpi
    for i in range(month_index(anchor_key) + 1, month_index(end_key) + 1):
        key = month_key(i)
        if key not in tr:
            sys.exit("error: ^SP500TR has no value for %s" % key)
        cpi_t = cpi[key]
        real *= (tr[key] / prev_tr) * (prev_cpi / cpi_t)
        nominal = real * cpi_t / cpi0
        rows.append((key, nominal, real, cpi_t))
        prev_tr, prev_cpi = tr[key], cpi_t

    if len(rows) < 1800:
        sys.exit("error: unexpected row count %d" % len(rows))

    os.makedirs(DATA_DIR, exist_ok=True)
    csv_path = os.path.join(DATA_DIR, "sp500tr-real-monthly.csv")
    with open(csv_path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["date", "nominal_tr", "real_tr", "cpi"])
        for key, nominal, real, cpi in rows:
            writer.writerow([key, "%.6f" % nominal, "%.6f" % real, "%.3f" % cpi])

    js_path = os.path.join(DATA_DIR, "sp500tr-data.js")
    packed = [[key, round(real, 6), round(nominal, 6)] for key, nominal, real, _ in rows]
    with open(js_path, "w") as fh:
        fh.write("/* generated by scripts/build_data.py -- do not edit */\n")
        fh.write("window.SP500TR_DATA = ")
        json.dump(packed, fh, separators=(",", ":"))
        fh.write(";\n")

    # Sanity checks
    first, last = rows[0], rows[-1]
    years = iso_span_years(first[0], last[0])
    cagr = last[2] ** (1 / years) - 1
    ret_1990 = last[2] / next(r[2] for r in rows if r[0] == "1990-01") - 1
    print("rows:", len(rows))
    print("first:", first[0], "last:", last[0])
    print("real multiple:", round(last[2], 3), " x $10,000 = $%s" % f"{last[2] * 10000:,.0f}")
    print("real CAGR: %.3f%%" % (cagr * 100))
    print("real total return 1990-01 -> %s: %.1f%%" % (last[0], ret_1990 * 100))
    check_1990(shiller, rows)
    print("wrote", csv_path)
    print("wrote", js_path)


def check_1990(shiller, rows):
    """Independent cross-check: rebuild real total return from price + dividends."""
    sub = [r for r in shiller if r[0] >= "1990-01"]
    start = sub[0]
    cumulative = 1.0
    prev_key, prev_price, prev_cpi = start[0], start[1], start[3]
    for key, price, div, cpi, _j in sub[1:]:
        if not isinstance(div, float):
            break
        cumulative *= (price + div / 12) / prev_price * (prev_cpi / cpi)
        prev_key, prev_price, prev_cpi = key, price, cpi
    series = {r[0]: r[2] for r in rows}
    if prev_key not in series:
        sys.exit("error: checkpoint month %s missing from series" % prev_key)
    observed = series[prev_key] / series[start[0]]
    error = observed / cumulative - 1
    print("checkpoint 1990-01 -> %s: price+dividend %.3fx vs series %.3fx (diff %.4f%%)"
          % (prev_key, cumulative, observed, error * 100))
    if abs(error) > 0.02:
        sys.exit("error: 1990 checkpoint differs by more than 2%%")


def iso_span_years(start, end):
    sy, sm = (int(x) for x in start.split("-"))
    ey, em = (int(x) for x in end.split("-"))
    return (ey - sy) + (em - sm) / 12


if __name__ == "__main__":
    main()
