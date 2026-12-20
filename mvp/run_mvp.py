#!/usr/bin/env python3
import argparse
import datetime as dt
import json
import logging
from pathlib import Path
from typing import Dict, List, Tuple

from lib import db
from lib.captions import parse_vtt
from lib.extract import extract_recommendations
from lib.prices import (
    ensure_benchmark_prices,
    ensure_prices,
    get_benchmark_price_on_or_after,
    get_stock_price_on_or_after,
)
from lib.report import write_csv, write_report
from lib.scoring import (
    categorize_alpha,
    compute_recommendation_alpha,
    compute_return,
    horizon_is_mature,
    summarize_alphas,
)
from lib.tickers import TickerUniverse, load_tickers
from lib.utils import DATE_FMT, dump_json, ms_to_timestamp, parse_yt_date, utc_now_iso
from lib.youtube import expand_sources, fetch_caption_text, fetch_video_info


def load_config(path: Path) -> Dict:
    with path.open("r") as file:
        return json.load(file)


def get_or_create_creator(conn, name: str, channel_url: str) -> int:
    conn.execute(
        """
        INSERT INTO creators (name, platform, channel_url, created_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(channel_url) DO UPDATE SET name = excluded.name
        """,
        (name, "youtube", channel_url, utc_now_iso()),
    )
    conn.commit()
    return conn.execute(
        "SELECT id FROM creators WHERE channel_url = ?", (channel_url,)
    ).fetchone()[0]


def insert_video(conn, creator_id: int, info: Dict, caption_status: str) -> int:
    youtube_id = info.get("id")
    conn.execute(
        """
        INSERT INTO videos
        (creator_id, youtube_id, title, description, published_at, duration_s, caption_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(youtube_id) DO UPDATE SET
            creator_id = excluded.creator_id,
            title = excluded.title,
            description = excluded.description,
            published_at = excluded.published_at,
            duration_s = excluded.duration_s,
            caption_status = excluded.caption_status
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
    return conn.execute(
        "SELECT id FROM videos WHERE youtube_id = ?", (youtube_id,)
    ).fetchone()[0]


def clear_video_analysis(conn, video_id: int) -> None:
    recommendation_ids = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM recommendations WHERE video_id = ?", (video_id,)
        )
    ]
    if recommendation_ids:
        placeholders = ",".join("?" for _ in recommendation_ids)
        conn.execute(
            f"DELETE FROM returns WHERE recommendation_id IN ({placeholders})",
            recommendation_ids,
        )
        conn.execute(
            f"DELETE FROM entities WHERE recommendation_id IN ({placeholders})",
            recommendation_ids,
        )
    conn.execute("DELETE FROM recommendations WHERE video_id = ?", (video_id,))
    conn.execute("DELETE FROM caption_segments WHERE video_id = ?", (video_id,))
    conn.commit()


def insert_segments(conn, video_id: int, segments: List[Dict], language: str) -> None:
    conn.executemany(
        """
        INSERT INTO caption_segments (video_id, start_ms, end_ms, text, language)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            (video_id, segment["start_ms"], segment["end_ms"], segment["text"], language)
            for segment in segments
        ],
    )
    conn.commit()


def insert_recommendation(conn, video_id: int, creator_id: int, rec: Dict) -> int:
    cursor = conn.execute(
        """
        INSERT INTO recommendations
        (video_id, creator_id, action, snippet, start_ms, end_ms, confidence, extracted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            video_id,
            creator_id,
            rec["action"],
            rec["snippet"],
            rec["start_ms"],
            rec["end_ms"],
            rec["confidence"],
            utc_now_iso(),
        ),
    )
    conn.commit()
    return cursor.lastrowid


def insert_entity(conn, recommendation_id: int, rec: Dict, ticker_id: int) -> None:
    conn.execute(
        """
        INSERT INTO entities
        (recommendation_id, raw_mention, resolved_ticker_id, resolution_confidence, market_hint)
        VALUES (?, ?, ?, ?, 'US')
        """,
        (
            recommendation_id,
            rec["raw_mention"],
            ticker_id,
            rec["resolution_confidence"],
        ),
    )
    conn.commit()


def reset_run_tables(conn) -> None:
    conn.executescript(
        """
        DELETE FROM returns;
        DELETE FROM entities;
        DELETE FROM recommendations;
        DELETE FROM caption_segments;
        DELETE FROM creator_scores;
        DELETE FROM videos;
        DELETE FROM creators;
        """
    )
    conn.commit()


def _pending_or_missing_row(rec, benchmark_symbol, horizon, target_date, status, reason=""):
    video_url = f"https://www.youtube.com/watch?v={rec['youtube_id']}"
    seconds = int(rec["start_ms"] / 1_000)
    return {
        "creator": rec["creator_name"],
        "video_title": rec["title"],
        "video_url": video_url,
        "evidence_url": f"{video_url}&t={seconds}s",
        "published_at": rec["published_at"],
        "action": rec["action"],
        "ticker": rec["symbol"],
        "confidence": rec["confidence"],
        "horizon_days": horizon,
        "evaluation_status": status,
        "status_reason": reason,
        "target_exit_date": target_date.isoformat(),
        "entry_date": None,
        "entry_price": None,
        "exit_date": None,
        "exit_price": None,
        "stock_return": None,
        "benchmark_return": None,
        "alpha": None,
        "category": "Pending" if status == "pending" else "Unavailable",
        "benchmark": benchmark_symbol,
        "snippet": rec["snippet"],
        "timestamp": ms_to_timestamp(rec["start_ms"]),
    }


def evaluate_recommendation(conn, rec, benchmark_symbol: str, horizon: int, today: dt.date):
    published_date = dt.date.fromisoformat(rec["published_at"])
    target_date = published_date + dt.timedelta(days=horizon)
    status = "pending" if not horizon_is_mature(published_date, horizon, today) else "completed"
    row = _pending_or_missing_row(
        rec,
        benchmark_symbol,
        horizon,
        target_date,
        status,
    )

    entry = get_stock_price_on_or_after(conn, rec["ticker_id"], published_date)
    if not entry:
        row.update(
            evaluation_status="missing_data",
            category="Unavailable",
            status_reason="No stock price within 7 days after publication",
        )
        return row

    benchmark_entry = get_benchmark_price_on_or_after(conn, benchmark_symbol, entry.date)
    if not benchmark_entry:
        row.update(
            evaluation_status="missing_data",
            category="Unavailable",
            status_reason="No benchmark price near the stock entry date",
        )
        return row

    row.update(entry_date=entry.date.isoformat(), entry_price=entry.close)
    if status == "pending":
        row["status_reason"] = "Horizon has not elapsed"
        return row

    exit_point = get_stock_price_on_or_after(conn, rec["ticker_id"], target_date)
    if not exit_point:
        row.update(
            evaluation_status="missing_data",
            category="Unavailable",
            status_reason="No stock price within 7 days after the target exit date",
        )
        return row

    benchmark_exit = get_benchmark_price_on_or_after(
        conn, benchmark_symbol, exit_point.date
    )
    if not benchmark_exit:
        row.update(
            evaluation_status="missing_data",
            category="Unavailable",
            status_reason="No benchmark price near the stock exit date",
        )
        return row

    stock_return = compute_return(entry.close, exit_point.close)
    benchmark_return = compute_return(benchmark_entry.close, benchmark_exit.close)
    alpha = compute_recommendation_alpha(rec["action"], stock_return, benchmark_return)
    row.update(
        evaluation_status="completed",
        status_reason="",
        exit_date=exit_point.date.isoformat(),
        exit_price=exit_point.close,
        stock_return=stock_return,
        benchmark_return=benchmark_return,
        alpha=alpha,
        category=categorize_alpha(alpha),
    )
    return row


def tickers_with_recommendations(conn) -> List[Tuple[int, str]]:
    """Return every ticker referenced by a stored recommendation.

    Evaluation covers all stored recommendations, including those from earlier
    runs, so price refreshes must cover the same set or old calls would be
    scored against a stale cache.
    """
    return [
        (row["id"], row["symbol"])
        for row in conn.execute(
            """
            SELECT DISTINCT t.id, t.symbol
            FROM entities e
            JOIN tickers t ON t.id = e.resolved_ticker_id
            ORDER BY t.symbol
            """
        )
    ]


def evaluate_and_store_returns(
    conn, benchmark_symbol: str, horizons: List[int], today: dt.date
) -> List[Dict]:
    """Evaluate every stored recommendation and rebuild the derived returns table.

    Returns are derived data. Rebuilding them each run keeps incremental runs
    (without --reset) from accumulating duplicate rows that creator scores would
    count more than once.
    """
    conn.execute("DELETE FROM returns")
    recommendations = conn.execute(
        """
        SELECT r.id, r.action, r.snippet, r.start_ms, r.end_ms, r.confidence,
               v.published_at, v.title, v.youtube_id,
               c.name AS creator_name,
               e.raw_mention, t.id AS ticker_id, t.symbol
        FROM recommendations r
        JOIN videos v ON v.id = r.video_id
        JOIN creators c ON c.id = r.creator_id
        JOIN entities e ON e.recommendation_id = r.id
        JOIN tickers t ON t.id = e.resolved_ticker_id
        ORDER BY v.published_at, r.start_ms
        """
    ).fetchall()

    evaluation_rows = []
    for recommendation in recommendations:
        for horizon in horizons:
            row = evaluate_recommendation(
                conn, recommendation, benchmark_symbol, horizon, today
            )
            evaluation_rows.append(row)
            if row["evaluation_status"] != "completed":
                continue
            conn.execute(
                """
                INSERT INTO returns
                (recommendation_id, horizon_days, entry_date, entry_price, exit_date,
                 exit_price, stock_return, benchmark_return, alpha)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recommendation["id"],
                    horizon,
                    row["entry_date"],
                    row["entry_price"],
                    row["exit_date"],
                    row["exit_price"],
                    row["stock_return"],
                    row["benchmark_return"],
                    row["alpha"],
                ),
            )
    conn.commit()
    return evaluation_rows


def _published_date(info, url: str):
    if info.get("upload_date"):
        return parse_yt_date(info["upload_date"])
    if info.get("timestamp"):
        return dt.datetime.fromtimestamp(
            info["timestamp"], tz=dt.timezone.utc
        ).date()
    logging.warning("Missing publish date for %s", url)
    return None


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

    db_path = base_dir / config.get("database_path", "mvp.sqlite")
    output_dir = base_dir / config.get("output_dir", "reports")
    conn = db.connect(str(db_path))
    db.init_schema(conn)
    if args.reset:
        reset_run_tables(conn)

    ticker_rows = load_tickers(str(base_dir / "data" / "tickers_us.csv"))
    db.upsert_tickers(
        conn,
        [(item["symbol"], item["name"], item["exchange"], item["market"]) for item in ticker_rows],
    )
    universe = TickerUniverse(ticker_rows)

    urls = expand_sources(
        config.get("youtube_video_urls", []),
        config.get("youtube_channel_urls", []),
        config.get("max_videos_per_channel", 50),
        cookies_from_browser=cookies_from_browser,
    )
    analysis_windows = config.get("analysis_windows_months", [6, 12])
    earliest_date = dt.date.today() - dt.timedelta(days=max(analysis_windows) * 30)
    coverage = {
        "videos_total": len(urls),
        "videos_processed": 0,
        "videos_skipped": 0,
        "recommendations_total": 0,
        "conflicts_skipped": 0,
        "completed_horizons": 0,
        "pending_horizons": 0,
        "missing_data_horizons": 0,
    }

    for url in urls:
        try:
            info = fetch_video_info(url, cookies_from_browser=cookies_from_browser)
        except Exception as exc:
            logging.warning("Failed to fetch video info for %s: %s", url, exc)
            coverage["videos_skipped"] += 1
            continue

        published_date = _published_date(info, url)
        if not published_date or published_date < earliest_date:
            if published_date:
                logging.info(
                    "Skipping %s - published %s, before cutoff %s",
                    url,
                    published_date,
                    earliest_date,
                )
            coverage["videos_skipped"] += 1
            continue

        channel_url = info.get("channel_url") or info.get("uploader_url") or ""
        creator_name = info.get("uploader") or info.get("channel") or "Unknown Creator"
        creator_id = get_or_create_creator(conn, creator_name, channel_url)
        published_info = {**info, "published_at": published_date.strftime(DATE_FMT)}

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
            insert_video(conn, creator_id, published_info, "missing")
            coverage["videos_skipped"] += 1
            continue

        segments = parse_vtt(caption_text)
        video_id = insert_video(conn, creator_id, published_info, "available")
        clear_video_analysis(conn, video_id)
        insert_segments(conn, video_id, segments, config.get("language", "en"))

        recommendations, conflicts = extract_recommendations(segments, universe)
        coverage["conflicts_skipped"] += len(conflicts)
        for conflict in conflicts:
            logging.info(
                "Skipping %s because the video contains conflicting actions: %s",
                conflict["symbol"],
                ", ".join(conflict["actions"]),
            )

        for recommendation in recommendations:
            ticker_id = db.get_ticker_id(conn, recommendation["symbol"])
            if not ticker_id:
                continue
            recommendation_id = insert_recommendation(
                conn, video_id, creator_id, recommendation
            )
            insert_entity(conn, recommendation_id, recommendation, ticker_id)

        coverage["videos_processed"] += 1
        coverage["recommendations_total"] += len(recommendations)

    benchmark_symbol = config.get("benchmark_symbol", "SPY")
    ensure_benchmark_prices(conn, benchmark_symbol)
    for ticker_id, symbol in tickers_with_recommendations(conn):
        ensure_prices(conn, ticker_id, symbol)

    horizons = config.get("horizons_days", [30, 90, 180, 365])
    today = dt.date.today()
    evaluation_rows = evaluate_and_store_returns(conn, benchmark_symbol, horizons, today)
    for row in evaluation_rows:
        coverage[f"{row['evaluation_status']}_horizons"] += 1

    conn.execute("DELETE FROM creator_scores")
    conn.commit()
    creator_summaries = []
    for creator in conn.execute("SELECT id, name FROM creators ORDER BY name"):
        metrics = []
        for window in analysis_windows:
            window_start = (today - dt.timedelta(days=window * 30)).strftime(DATE_FMT)
            window_end = today.strftime(DATE_FMT)
            for horizon in horizons:
                alpha_rows = conn.execute(
                    """
                    SELECT ret.alpha
                    FROM returns ret
                    JOIN recommendations rec ON rec.id = ret.recommendation_id
                    JOIN videos v ON v.id = rec.video_id
                    WHERE rec.creator_id = ?
                      AND v.published_at BETWEEN ? AND ?
                      AND ret.horizon_days = ?
                    """,
                    (creator["id"], window_start, window_end, horizon),
                ).fetchall()
                alphas = [row["alpha"] for row in alpha_rows]
                summary = summarize_alphas(alphas)
                category_json = dump_json(summary["category_counts"])
                metrics.append(
                    {
                        "window_label": f"Last {window} months",
                        "horizon_label": f"{horizon} days",
                        "sample_size": len(alphas),
                        "avg_alpha": summary["avg_alpha"],
                        "hit_rate": summary["hit_rate"],
                        "category_summary": category_json,
                    }
                )
                conn.execute(
                    """
                    INSERT INTO creator_scores
                    (creator_id, window_start, window_end, horizon_days, avg_alpha,
                     hit_rate, category_counts_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        creator["id"],
                        window_start,
                        window_end,
                        horizon,
                        summary["avg_alpha"],
                        summary["hit_rate"],
                        category_json,
                    ),
                )
        creator_summaries.append(
            {
                "name": creator["name"],
                "videos_analyzed": conn.execute(
                    "SELECT COUNT(*) FROM videos WHERE creator_id = ? AND caption_status = 'available'",
                    (creator["id"],),
                ).fetchone()[0],
                "rec_count": conn.execute(
                    "SELECT COUNT(*) FROM recommendations WHERE creator_id = ?",
                    (creator["id"],),
                ).fetchone()[0],
                "metrics": metrics,
            }
        )
    conn.commit()

    overview = {
        "generated_at": utc_now_iso(),
        "benchmark": benchmark_symbol,
        **coverage,
    }
    report_path = output_dir / "report.html"
    csv_path = output_dir / "recommendations.csv"
    write_report(str(report_path), overview, creator_summaries, evaluation_rows)
    write_csv(str(csv_path), evaluation_rows)
    logging.info("Report written to %s", report_path)
    logging.info("CSV written to %s", csv_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
