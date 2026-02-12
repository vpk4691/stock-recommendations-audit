# Creator Recommendation MVP (No-Cost, YouTube-Only)

This MVP ingests YouTube videos with available captions, extracts explicit buy/hold/sell statements, maps company names to US tickers, and computes benchmark-relative returns using free Alpha Vantage daily price data.

## What This MVP Does
- YouTube-only ingestion (video + channel URLs)
- Captions-only extraction (skips videos with no captions)
- Explicit buy/hold/sell detection
- US equity returns vs S&P 500 (via SPY)
- HTML report + CSV export

## Setup
1. Install Python 3.11+
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Set Alpha Vantage API key:
   ```bash
   export ALPHAVANTAGE_API_KEY="YOUR_KEY"
   ```
4. Copy config:
   ```bash
   cp config.example.json config.json
   ```
5. Edit `mvp/config.json` with your YouTube video/channel URLs.
6. Optional: if captions appear but download as empty, set:
   ```json
   "cookies_from_browser": "chrome"
   ```
   Supported values include `chrome`, `brave`, `edge`, and `firefox`.

## Run
```bash
python run_mvp.py --reset
```

Outputs:
- `mvp/reports/report.html`
- `mvp/reports/recommendations.csv`

## Ticker Universe
A small US ticker snapshot is included in `mvp/data/tickers_us.csv`. For real coverage, update it using:
```bash
python scripts/update_tickers.py
```

## Notes
- Captions-only: videos without captions are skipped.
- Month windows use a 30-day approximation.
- `config.json` is ignored by git; keep any local-only settings there.
- This report is informational and not financial advice.
