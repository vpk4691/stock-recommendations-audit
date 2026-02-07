#!/usr/bin/env python3
import csv
import os
import sys
from pathlib import Path
import requests

API_URL = "https://www.alphavantage.co/query"


def main():
    api_key = os.getenv("ALPHAVANTAGE_API_KEY")
    if not api_key:
        print("Missing ALPHAVANTAGE_API_KEY environment variable", file=sys.stderr)
        sys.exit(1)

    params = {
        "function": "LISTING_STATUS",
        "apikey": api_key,
    }

    print("Fetching listing status from Alpha Vantage...")
    resp = requests.get(API_URL, params=params, timeout=60)
    resp.raise_for_status()

    lines = resp.text.splitlines()
    reader = csv.DictReader(lines)

    rows = []
    for row in reader:
        if row.get("status") != "Active":
            continue
        if row.get("assetType") not in ("Stock", "ETF"):
            continue
        symbol = row.get("symbol", "").strip()
        name = row.get("name", "").strip()
        exchange = row.get("exchange", "").strip()
        if not symbol or not name:
            continue
        rows.append({
            "symbol": symbol,
            "name": name,
            "exchange": exchange,
            "market": "US",
        })

    output_path = Path(__file__).resolve().parents[1] / "data" / "tickers_us.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["symbol", "name", "exchange", "market"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} tickers to {output_path}")


if __name__ == "__main__":
    main()
