#!/usr/bin/env python3
import argparse
import datetime as dt
import json
import logging
import os
from pathlib import Path
from typing import Dict, List

from lib import db
from lib.captions import parse_vtt
from lib.extract import extract_recommendations
from lib.prices import ensure_benchmark, ensure_prices, get_benchmark_price, get_stock_price
from lib.report import write_csv, write_report
from lib.scoring import add_days, categorize_alpha, compute_return, summarize_scores
from lib.tickers import TickerUniverse, load_tickers
from lib.utils import DATE_FMT, dump_json, ms_to_timestamp, parse_yt_date, utc_now_iso
from lib.youtube import expand_sources, fetch_caption_text, fetch_video_info


def load_config(path: Path) -> Dict:
    with path.open("r") as f:
        return json.load(f)


def get_or_create_creator(conn, name: str, channel_url: str) -> int:
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT OR IGNORE INTO creators (name, platform, channel_url, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (name, "youtube", channel_url, utc_now_iso()),
    )
    conn.commit()
    cursor.execute("SELECT id FROM creators WHERE channel_url = ?", (channel_url,))
    return cursor.fetchone()[0]


def insert_video(conn, creator_id: int, info: Dict, caption_status: str) -> int:
    cursor = conn.cursor()
    youtube_id = info.get("id")
    cursor.execute(
        """
        INSERT OR IGNORE INTO videos
        (creator_id, youtube_id, title, description, published_at, duration_s, caption_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            creator_id,
            youtube_id,
            info.get("title"),
            info.get("description"),
            info.get("published_at"),
            info.get("duration"),
            caption_status,
            utc_now_iso(),
        ),
    )
    conn.commit()
    cursor.execute("SELECT id FROM videos WHERE youtube_id = ?", (youtube_id,))
    return cursor.fetchone()[0]


def insert_segments(conn, video_id: int, segments: List[Dict], language: str):
    cursor = conn.cursor()
    cursor.executemany(
        """
        INSERT INTO caption_segments (video_id, start_ms, end_ms, text, language)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            (video_id, seg["start_ms"], seg["end_ms"], seg["text"], language)
            for seg in segments
        ],
    )
    conn.commit()


def insert_recommendation(conn, video_id: int, creator_id: int, rec: Dict) -> int:
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO recommendations (video_id, creator_id, action, snippet, start_ms, end_ms, confidence, extracted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            video_id,
            creator_id,
            rec["action"],
            rec["snippet"],
            rec["start_ms"],
            rec["end_ms"],
            max(e["confidence"] for e in rec["entities"]),
            utc_now_iso(),
        ),
    )
    conn.commit()
    return cursor.lastrowid


def insert_entity(conn, recommendation_id: int, raw: str, ticker_id: int, confidence: float):
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO entities (recommendation_id, raw_mention, resolved_ticker_id, resolution_confidence, market_hint)
        VALUES (?, ?, ?, ?, ?)
        """,
        (recommendation_id, raw, ticker_id, confidence, "US"),
    )
    conn.commit()


def reset_run_tables(conn):
    cursor = conn.cursor()
    cursor.executescript(
        """
        DELETE FROM caption_segments;
        DELETE FROM recommendations;
        DELETE FROM entities;
        DELETE FROM returns;
        DELETE FROM creator_scores;
        DELETE FROM videos;
        DELETE FROM creators;
        """
    )
    conn.commit()


def main():
    parser = argparse.ArgumentParser(description="Run the no-cost YouTube-only MVP pipeline")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = base_dir / config_path

    config = load_config(config_path)

    cookies_from_browser = config.get("cookies_from_browser") or None
    if isinstance(cookies_from_browser, str):
        cookies_from_browser = (cookies_from_browser,)

    api_key = os.getenv("ALPHAVANTAGE_API_KEY")
    if not api_key:
        raise SystemExit("Missing ALPHAVANTAGE_API_KEY environment variable")

    db_path = base_dir / config.get("database_path", "mvp.sqlite")
    output_dir = base_dir / config.get("output_dir", "reports")

    conn = db.connect(str(db_path))
    db.init_schema(conn)
    if args.reset:
        reset_run_tables(conn)

    ticker_rows = load_tickers(str(base_dir / "data" / "tickers_us.csv"))
    db.upsert_tickers(
        conn,
        [(t["symbol"], t["name"], t["exchange"], t["market"]) for t in ticker_rows],
    )
    universe = TickerUniverse(ticker_rows)

    urls = expand_sources(
        config.get("youtube_video_urls", []),
        config.get("youtube_channel_urls", []),
        config.get("max_videos_per_channel", 50),
        cookies_from_browser=cookies_from_browser,
    )

    analysis_windows = config.get("analysis_windows_months", [6, 12])
    max_window_days = max(analysis_windows) * 30
    earliest_date = dt.date.today() - dt.timedelta(days=max_window_days)

    coverage = {
        "videos_total": len(urls),
        "videos_processed": 0,
        "videos_skipped": 0,
        "recommendations_total": 0,
    }

    tickers_needed = set()

    for url in urls:
        try:
            info = fetch_video_info(url, cookies_from_browser=cookies_from_browser)
        except Exception as exc:
            logging.warning("Failed to fetch video info for %s: %s", url, exc)
            continue
        upload_date = info.get("upload_date")
        timestamp = info.get("timestamp")
        if upload_date:
            published_date = parse_yt_date(upload_date)
        elif timestamp:
            published_date = dt.datetime.utcfromtimestamp(timestamp).date()
        else:
            logging.warning("Missing publish date for %s", url)
            continue

        if published_date < earliest_date:
            logging.info("Skipping %s — published %s, before cutoff %s", url, published_date, earliest_date)
            coverage["videos_skipped"] += 1
            continue

        channel_url = info.get("channel_url") or info.get("uploader_url") or ""
        creator_name = info.get("uploader") or info.get("channel") or "Unknown Creator"
        creator_id = get_or_create_creator(conn, creator_name, channel_url)

        try:
            caption_text = fetch_caption_text(
                info,
                config.get("language", "en"),
                config.get("use_auto_captions", True),
                cookies_from_browser=cookies_from_browser,
            )
        except Exception as exc:
            logging.warning("Caption fetch failed for %s: %s", url, exc)
            caption_text = ""
        if not caption_text:
            insert_video(conn, creator_id, {**info, "published_at": published_date.strftime(DATE_FMT)}, "missing")
            coverage["videos_skipped"] += 1
            continue

        segments = parse_vtt(caption_text)
        video_id = insert_video(
            conn,
            creator_id,
            {**info, "published_at": published_date.strftime(DATE_FMT)},
            "available",
        )
        insert_segments(conn, video_id, segments, config.get("language", "en"))

        recs = extract_recommendations(segments, universe)
        for rec in recs:
            rec_id = insert_recommendation(conn, video_id, creator_id, rec)
            for entity in rec["entities"]:
                ticker_id = db.get_ticker_id(conn, entity["symbol"])
                if not ticker_id:
                    continue
                insert_entity(conn, rec_id, entity["raw"], ticker_id, entity["confidence"])
                tickers_needed.add(entity["symbol"])

        coverage["videos_processed"] += 1
        coverage["recommendations_total"] += len(recs)

    benchmark_symbol = config.get("benchmark_symbol", "SPY")
    ensure_benchmark(conn, benchmark_symbol, api_key)

    for symbol in sorted(tickers_needed):
        ticker_id = db.get_ticker_id(conn, symbol)
        if ticker_id:
            ensure_prices(conn, ticker_id, symbol, api_key)

    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT r.id, r.action, r.snippet, r.start_ms, r.end_ms,
               v.published_at, v.title, v.youtube_id,
               c.name as creator_name,
               e.raw_mention, t.id as ticker_id, t.symbol
        FROM recommendations r
        JOIN videos v ON v.id = r.video_id
        JOIN creators c ON c.id = r.creator_id
        JOIN entities e ON e.recommendation_id = r.id
        JOIN tickers t ON t.id = e.resolved_ticker_id
        """
    )
    rec_rows = cursor.fetchall()

    horizons = config.get("horizons_days", [30, 90, 180, 365])
    returns_rows = []

    for rec in rec_rows:
        entry_date = rec["published_at"]
        for horizon in horizons:
            exit_date = add_days(entry_date, horizon)
            entry_price = get_stock_price(conn, rec["ticker_id"], entry_date)
            exit_price = get_stock_price(conn, rec["ticker_id"], exit_date)
            benchmark_entry = get_benchmark_price(conn, benchmark_symbol, entry_date)
            benchmark_exit = get_benchmark_price(conn, benchmark_symbol, exit_date)
            if not entry_price or not exit_price or not benchmark_entry or not benchmark_exit:
                continue
            stock_return = compute_return(entry_price, exit_price)
            benchmark_return = compute_return(benchmark_entry, benchmark_exit)
            alpha = stock_return - benchmark_return
            category = categorize_alpha(alpha)

            cursor.execute(
                """
                INSERT INTO returns
                (recommendation_id, horizon_days, entry_date, entry_price, exit_date, exit_price, stock_return, benchmark_return, alpha)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec["id"],
                    horizon,
                    entry_date,
                    entry_price,
                    exit_date,
                    exit_price,
                    stock_return,
                    benchmark_return,
                    alpha,
                ),
            )
            returns_rows.append(
                {
                    "creator": rec["creator_name"],
                    "video_title": rec["title"],
                    "video_url": f"https://www.youtube.com/watch?v={rec['youtube_id']}",
                    "published_at": entry_date,
                    "action": rec["action"],
                    "ticker": rec["symbol"],
                    "entry_date": entry_date,
                    "entry_price": entry_price,
                    "exit_date": exit_date,
                    "exit_price": exit_price,
                    "horizon_days": horizon,
                    "stock_return": stock_return,
                    "benchmark_return": benchmark_return,
                    "alpha": alpha,
                    "category": category,
                    "snippet": rec["snippet"],
                    "timestamp": ms_to_timestamp(rec["start_ms"]),
                }
            )

    conn.commit()

    creator_summaries = []
    for creator_row in conn.execute("SELECT id, name FROM creators"):
        creator_id = creator_row["id"]
        creator_name = creator_row["name"]
        metrics = []
        for window in analysis_windows:
            window_days = window * 30
            window_start = (dt.date.today() - dt.timedelta(days=window_days)).strftime(DATE_FMT)
            window_end = dt.date.today().strftime(DATE_FMT)
            for horizon in horizons:
                cursor.execute(
                    """
                    SELECT r.alpha
                    FROM returns r
                    JOIN recommendations rec ON rec.id = r.recommendation_id
                    JOIN videos v ON v.id = rec.video_id
                    WHERE rec.creator_id = ?
                      AND v.published_at BETWEEN ? AND ?
                      AND r.horizon_days = ?
                    """,
                    (creator_id, window_start, window_end, horizon),
                )
                alphas = [row[0] for row in cursor.fetchall()]
                recs = [
                    {"alpha": alpha, "category": categorize_alpha(alpha)}
                    for alpha in alphas
                ]
                summary = summarize_scores(recs)
                metrics.append(
                    {
                        "window_label": f"Last {window} months",
                        "horizon_label": f"{horizon} days",
                        "avg_alpha": summary["avg_alpha"],
                        "hit_rate": summary["hit_rate"],
                        "category_summary": dump_json(summary["categories"]),
                    }
                )
                cursor.execute(
                    """
                    INSERT INTO creator_scores
                    (creator_id, window_start, window_end, horizon_days, avg_alpha, hit_rate, category_counts_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        creator_id,
                        window_start,
                        window_end,
                        horizon,
                        summary["avg_alpha"],
                        summary["hit_rate"],
                        dump_json(summary["categories"]),
                    ),
                )
        creator_summaries.append(
            {
                "name": creator_name,
                "videos_analyzed": conn.execute(
                    "SELECT COUNT(*) FROM videos WHERE creator_id = ? AND caption_status = 'available'",
                    (creator_id,),
                ).fetchone()[0],
                "rec_count": conn.execute(
                    "SELECT COUNT(*) FROM recommendations WHERE creator_id = ?",
                    (creator_id,),
                ).fetchone()[0],
                "metrics": metrics,
            }
        )

    conn.commit()

    overview = {
        "generated_at": utc_now_iso(),
        "videos_total": coverage["videos_total"],
        "videos_processed": coverage["videos_processed"],
        "videos_skipped": coverage["videos_skipped"],
        "recommendations_total": coverage["recommendations_total"],
        "benchmark": benchmark_symbol,
    }

    report_path = output_dir / "report.html"
    csv_path = output_dir / "recommendations.csv"
    write_report(str(report_path), overview, creator_summaries, returns_rows)
    write_csv(str(csv_path), returns_rows)

    logging.info("Report written to %s", report_path)
    logging.info("CSV written to %s", csv_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
