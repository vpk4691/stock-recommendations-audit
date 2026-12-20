import csv
import html
from pathlib import Path
from typing import Dict, List


CSV_FIELDS = [
    "creator",
    "video_title",
    "video_url",
    "evidence_url",
    "published_at",
    "action",
    "ticker",
    "confidence",
    "horizon_days",
    "evaluation_status",
    "status_reason",
    "target_exit_date",
    "entry_date",
    "entry_price",
    "exit_date",
    "exit_price",
    "stock_return",
    "benchmark_return",
    "alpha",
    "category",
    "benchmark",
    "snippet",
    "timestamp",
]

# Spreadsheet apps run a cell that starts with one of these as a formula.
FORMULA_TRIGGER_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
# Fields copied from YouTube. Numeric fields are left alone so negative values stay numbers.
UNTRUSTED_TEXT_FIELDS = ("creator", "video_title", "snippet")


def _neutralize_formula(value):
    if isinstance(value, str) and value.startswith(FORMULA_TRIGGER_PREFIXES):
        return "'" + value
    return value


def _escape(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _fmt_pct(value):
    if value is None:
        return "-"
    return f"{value * 100:.2f}%"


def _fmt_price(value):
    if value is None:
        return "-"
    return f"{value:.2f}"


def write_csv(path: str, rows: List[Dict]):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            safe_row = dict(row)
            for field in UNTRUSTED_TEXT_FIELDS:
                if field in safe_row:
                    safe_row[field] = _neutralize_formula(safe_row[field])
            writer.writerow(safe_row)


def _creator_block(creator: Dict) -> str:
    metric_rows = []
    for metric in creator["metrics"]:
        metric_rows.append(
            "<tr>"
            f"<td>{_escape(metric['window_label'])}</td>"
            f"<td>{_escape(metric['horizon_label'])}</td>"
            f"<td>{metric['sample_size']}</td>"
            f"<td>{_fmt_pct(metric['avg_alpha'])}</td>"
            f"<td>{_fmt_pct(metric['hit_rate'])}</td>"
            f"<td><code>{_escape(metric['category_summary'])}</code></td>"
            "</tr>"
        )
    return f"""
    <section class="card">
      <h2>{_escape(creator['name'])}</h2>
      <p class="muted">Videos analyzed: {creator['videos_analyzed']} | Recommendations: {creator['rec_count']}</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Window</th><th>Horizon</th><th>Completed</th><th>Avg directional alpha</th><th>Hit rate</th><th>Categories</th></tr></thead>
          <tbody>{''.join(metric_rows)}</tbody>
        </table>
      </div>
    </section>
    """


def _recommendation_row(rec: Dict) -> str:
    status = rec["evaluation_status"]
    reason = f"<span class=\"reason\">{_escape(rec['status_reason'])}</span>" if rec.get("status_reason") else ""
    return (
        "<tr>"
        f"<td>{_escape(rec['creator'])}</td>"
        f"<td><a href=\"{_escape(rec['video_url'])}\" target=\"_blank\" rel=\"noopener noreferrer\">{_escape(rec['video_title'])}</a></td>"
        f"<td>{_escape(rec['published_at'])}</td>"
        f"<td>{_escape(rec['action'])}</td>"
        f"<td><strong>{_escape(rec['ticker'])}</strong></td>"
        f"<td>{rec['horizon_days']}d</td>"
        f"<td><span class=\"badge status-{_escape(status)}\">{_escape(status)}</span>{reason}</td>"
        f"<td>{_escape(rec['target_exit_date'])}</td>"
        f"<td>{_escape(rec.get('entry_date') or '-')}<br><span class=\"muted\">{_fmt_price(rec.get('entry_price'))}</span></td>"
        f"<td>{_escape(rec.get('exit_date') or '-')}<br><span class=\"muted\">{_fmt_price(rec.get('exit_price'))}</span></td>"
        f"<td>{_fmt_pct(rec.get('stock_return'))}</td>"
        f"<td>{_fmt_pct(rec.get('benchmark_return'))}</td>"
        f"<td>{_fmt_pct(rec.get('alpha'))}</td>"
        f"<td>{_escape(rec['category'])}</td>"
        f"<td><span class=\"snippet\">{_escape(rec['snippet'])}</span>"
        f"<a class=\"timestamp\" href=\"{_escape(rec['evidence_url'])}\" target=\"_blank\" rel=\"noopener noreferrer\">Open at {_escape(rec['timestamp'])}</a></td>"
        "</tr>"
    )


def write_report(
    path: str,
    overview: Dict,
    creator_summaries: List[Dict],
    recommendations: List[Dict],
):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    creator_blocks = [_creator_block(creator) for creator in creator_summaries]
    recommendation_rows = [_recommendation_row(rec) for rec in recommendations]

    document = f"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Creator Recommendation Audit</title>
  <style>
    :root {{ --paper:#f3f0e8; --card:#fffefa; --ink:#172026; --muted:#687077; --teal:#006b69; --line:#ddd8ca; --warn:#9a5a00; --danger:#a12b2b; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:"Avenir Next","Gill Sans",sans-serif; color:var(--ink); background:radial-gradient(circle at 8% 0%,#dfeee9 0,transparent 34rem),var(--paper); }}
    header {{ padding:42px clamp(20px,5vw,64px) 30px; border-bottom:1px solid var(--line); }}
    h1 {{ margin:0 0 10px; font-family:Georgia,serif; font-size:clamp(30px,5vw,52px); letter-spacing:-.035em; }}
    h2 {{ font-family:Georgia,serif; }}
    .muted {{ color:var(--muted); }}
    main {{ padding:26px clamp(16px,4vw,56px) 70px; display:grid; gap:20px; }}
    .card {{ background:rgba(255,254,250,.94); padding:22px; border:1px solid rgba(210,204,188,.8); border-radius:14px; box-shadow:0 14px 38px rgba(45,52,49,.07); }}
    .stats {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(145px,1fr)); gap:12px; }}
    .stat {{ padding:14px; background:#f6f4ed; border-radius:10px; }}
    .stat strong {{ display:block; font-size:24px; }}
    .table-wrap {{ overflow-x:auto; }}
    table {{ width:100%; border-collapse:collapse; font-size:13px; min-width:820px; }}
    th,td {{ text-align:left; padding:9px; border-bottom:1px solid #ece8de; vertical-align:top; }}
    th {{ color:#34424a; background:#e5efeb; white-space:nowrap; }}
    a {{ color:var(--teal); }}
    code {{ white-space:nowrap; }}
    .snippet {{ display:block; min-width:260px; max-width:430px; margin-bottom:7px; line-height:1.4; }}
    .timestamp {{ font-size:12px; }}
    .badge {{ display:inline-block; padding:4px 8px; border-radius:999px; background:#e0edeb; color:var(--teal); font-size:11px; font-weight:700; text-transform:uppercase; }}
    .status-pending {{ color:var(--warn); background:#fff0d4; }}
    .status-missing_data {{ color:var(--danger); background:#f9dddd; }}
    .reason {{ display:block; max-width:190px; margin-top:5px; color:var(--muted); font-size:11px; line-height:1.3; }}
  </style>
</head>
<body>
  <header>
    <h1>Creator Recommendation Audit</h1>
    <p class="muted">Generated {_escape(overview['generated_at'])}. Directional alpha is measured against {_escape(overview['benchmark'])}; pending and unavailable horizons are excluded from scores.</p>
  </header>
  <main>
    <section class="card">
      <h2>Coverage</h2>
      <div class="stats">
        <div class="stat"><strong>{overview['videos_processed']}</strong><span>videos processed</span></div>
        <div class="stat"><strong>{overview['videos_skipped']}</strong><span>videos skipped</span></div>
        <div class="stat"><strong>{overview['recommendations_total']}</strong><span>recommendations</span></div>
        <div class="stat"><strong>{overview['conflicts_skipped']}</strong><span>conflicts skipped</span></div>
        <div class="stat"><strong>{overview['completed_horizons']}</strong><span>completed horizons</span></div>
        <div class="stat"><strong>{overview['pending_horizons']}</strong><span>pending horizons</span></div>
        <div class="stat"><strong>{overview['missing_data_horizons']}</strong><span>missing-data horizons</span></div>
      </div>
    </section>
    {''.join(creator_blocks)}
    <section class="card">
      <h2>Audited Claims</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Creator</th><th>Video</th><th>Published</th><th>Action</th><th>Ticker</th><th>Horizon</th><th>Status</th><th>Target exit</th><th>Actual entry / price</th><th>Actual exit / price</th><th>Stock return</th><th>Benchmark return</th><th>Directional alpha</th><th>Category</th><th>Evidence</th></tr></thead>
          <tbody>{''.join(recommendation_rows)}</tbody>
        </table>
      </div>
    </section>
    <section class="card"><h2>Method Note</h2><p class="muted">Entry and exit use the first trading session on or after the publication and target dates. Buy/hold alpha is stock return minus benchmark return; sell alpha is the inverse. This evaluates public claims and is not financial advice.</p></section>
  </main>
</body>
</html>
"""
    with open(path, "w", encoding="utf-8") as file:
        file.write(document)
