import csv
from pathlib import Path
from typing import Dict, List

from .utils import ms_to_timestamp


def _fmt_pct(value):
    if value is None:
        return "-"
    return f"{value * 100:.2f}%"


def write_csv(path: str, rows: List[Dict]):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "creator",
        "video_title",
        "video_url",
        "published_at",
        "action",
        "ticker",
        "entry_date",
        "entry_price",
        "exit_date",
        "exit_price",
        "horizon_days",
        "stock_return",
        "benchmark_return",
        "alpha",
        "category",
        "snippet",
        "timestamp",
    ]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_report(path: str, overview: Dict, creator_summaries: List[Dict], recommendations: List[Dict]):
    Path(path).parent.mkdir(parents=True, exist_ok=True)

    creator_blocks = []
    for creator in creator_summaries:
        rows = []
        for metric in creator["metrics"]:
            rows.append(
                f"<tr><td>{metric['window_label']}</td><td>{metric['horizon_label']}</td>"
                f"<td>{_fmt_pct(metric['avg_alpha'])}</td><td>{_fmt_pct(metric['hit_rate'])}</td>"
                f"<td>{metric['category_summary']}</td></tr>"
            )
        creator_blocks.append(
            f"""
            <section class="card">
              <h2>{creator['name']}</h2>
              <p class="muted">Videos analyzed: {creator['videos_analyzed']} | Recommendations: {creator['rec_count']}</p>
              <table>
                <thead>
                  <tr><th>Window</th><th>Horizon</th><th>Avg Alpha</th><th>Hit Rate</th><th>Categories</th></tr>
                </thead>
                <tbody>
                  {''.join(rows)}
                </tbody>
              </table>
            </section>
            """
        )

    rec_rows = []
    for rec in recommendations:
        rec_rows.append(
            "<tr>"
            f"<td>{rec['creator']}</td>"
            f"<td><a href='{rec['video_url']}' target='_blank' rel='noopener noreferrer'>{rec['video_title']}</a></td>"
            f"<td>{rec['published_at']}</td>"
            f"<td>{rec['action']}</td>"
            f"<td>{rec['ticker']}</td>"
            f"<td>{rec['horizon_days']}</td>"
            f"<td>{_fmt_pct(rec['stock_return'])}</td>"
            f"<td>{_fmt_pct(rec['benchmark_return'])}</td>"
            f"<td>{_fmt_pct(rec['alpha'])}</td>"
            f"<td>{rec['category']}</td>"
            f"<td><span class='snippet'>{rec['snippet']}</span><span class='timestamp'>{rec['timestamp']}</span></td>"
            "</tr>"
        )

    html = f"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Creator Recommendation Report</title>
  <style>
    :root {{
      --bg: #f4f3ef;
      --card: #ffffff;
      --ink: #1e1e1e;
      --muted: #666666;
      --accent: #0b7285;
      --accent-soft: #e6f4f1;
    }}
    body {{
      margin: 0;
      font-family: "Georgia", "Times New Roman", serif;
      background: var(--bg);
      color: var(--ink);
    }}
    header {{
      padding: 32px 40px;
      background: linear-gradient(135deg, #fef7e0 0%, #e3f2f4 100%);
      border-bottom: 2px solid #e0ded7;
    }}
    h1 {{ margin: 0 0 8px; font-size: 32px; }}
    .muted {{ color: var(--muted); }}
    main {{ padding: 24px 40px 60px; display: grid; gap: 20px; }}
    .card {{ background: var(--card); padding: 20px; border-radius: 12px; box-shadow: 0 12px 30px rgba(0,0,0,0.08); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid #eceae3; vertical-align: top; }}
    th {{ background: var(--accent-soft); }}
    .snippet {{ display: block; margin-bottom: 6px; }}
    .timestamp {{ display: block; color: var(--muted); font-size: 12px; }}
    .badge {{ display: inline-block; padding: 4px 10px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); font-size: 12px; }}
  </style>
</head>
<body>
  <header>
    <h1>Creator Recommendation Report</h1>
    <p class="muted">Generated: {overview['generated_at']} | Coverage: {overview['videos_processed']} processed, {overview['videos_skipped']} skipped</p>
    <p class="muted">Benchmark: {overview['benchmark']}</p>
  </header>
  <main>
    <section class="card">
      <h2>Coverage Summary</h2>
      <p>Total videos found: {overview['videos_total']}<br />Videos processed: {overview['videos_processed']}<br />Videos skipped (no captions): {overview['videos_skipped']}</p>
      <p>Recommendations extracted: {overview['recommendations_total']}</p>
    </section>
    {''.join(creator_blocks)}
    <section class="card">
      <h2>Recommendations</h2>
      <table>
        <thead>
          <tr>
            <th>Creator</th>
            <th>Video</th>
            <th>Published</th>
            <th>Action</th>
            <th>Ticker</th>
            <th>Horizon</th>
            <th>Stock Return</th>
            <th>Benchmark Return</th>
            <th>Alpha</th>
            <th>Category</th>
            <th>Evidence</th>
          </tr>
        </thead>
        <tbody>
          {''.join(rec_rows)}
        </tbody>
      </table>
    </section>
    <section class="card">
      <h2>Disclaimer</h2>
      <p class="muted">This report evaluates publicly stated opinions and is not financial advice.</p>
    </section>
  </main>
</body>
</html>
    """

    with open(path, "w") as f:
        f.write(html)
