# Creator Recommendation Audit MVP

This no-cost, YouTube-only MVP audits explicit stock recommendations in English captions, maps supported company names to US tickers, and measures directional returns against the S&P 500 through SPY.

## What It Does

- Accepts YouTube video and channel URLs.
- Uses creator-provided or YouTube automatic captions; videos without usable captions are skipped.
- Extracts precision-first `buy`, `hold`, and `sell` claims with timestamped evidence.
- Skips conflicting actions for the same ticker in one video rather than guessing.
- Uses the first trading session on or after the recommendation and horizon target dates.
- Scores `buy`/`hold` as stock return minus SPY return and `sell` as the inverse.
- Excludes future (`pending`) and unavailable (`missing_data`) horizons from creator scores.
- Produces an escaped local HTML report and an auditable CSV.

The MVP intentionally prefers partial coverage over false confidence. Caption extraction is heuristic and every detected claim should be reviewed through its evidence link.

## Setup

1. Install Python 3.11 or newer.
2. From the `mvp` directory, install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Create your local configuration:

   ```bash
   cp config.example.json config.json
   ```

4. Add YouTube video or channel URLs to `config.json`.
5. If YouTube exposes captions but blocks anonymous retrieval, set:

   ```json
   "cookies_from_browser": "chrome"
   ```

`config.json`, databases, and generated reports are ignored by Git. Browser cookies are read by `yt-dlp` and are never written to the report or repository.

## Run

From the `mvp` directory:

```bash
python run_mvp.py --reset
```

Outputs:

- `reports/report.html`
- `reports/recommendations.csv`

No market-data API key is required for normal runs. Historical prices currently come from the free, unofficial Yahoo Finance interface through `yfinance`; failures are surfaced as `missing_data` rather than silently using stale prices.

## Result Statuses

- `completed`: The horizon elapsed and both stock and SPY prices were available near the required trading dates. Included in scores.
- `pending`: The horizon has not elapsed. Never included in scores.
- `missing_data`: A required stock or benchmark price was unavailable within seven calendar days. Never included in scores.

`target_exit_date` is the calendar horizon. `entry_date` and `exit_date` are the actual market sessions used in the calculation.

## Tests

```bash
python -m unittest discover -s tests -v
```

The regression suite covers rolling YouTube captions, negated and hypothetical language, contradictory calls, sell-direction scoring, market-session selection, pending horizons, and HTML escaping.

## Ticker Universe

A US ticker snapshot is included at `data/tickers_us.csv`. Refreshing that snapshot remains an optional Alpha Vantage operation:

```bash
export ALPHAVANTAGE_API_KEY="YOUR_KEY"
python scripts/update_tickers.py
```

The key is read only from the environment. Never place it in `config.json` or any tracked file.

## Known MVP Limits

- English, YouTube, US equities, and SPY only.
- Heuristic caption extraction can miss implicit recommendations, pronouns, and caption misspellings.
- Channel-scale ingestion depends on YouTube and `yt-dlp` behavior and can require fresh browser cookies.
- Month windows use a 30-day approximation.
- `yfinance` is suitable for a no-cost personal MVP, not a public production SLA. A licensed market-data provider is required before public launch.

This tool evaluates public claims and is not financial advice.
