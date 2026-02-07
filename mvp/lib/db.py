import sqlite3
from pathlib import Path


def connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS creators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            platform TEXT,
            channel_url TEXT UNIQUE,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            creator_id INTEGER,
            youtube_id TEXT UNIQUE,
            title TEXT,
            description TEXT,
            published_at TEXT,
            duration_s INTEGER,
            caption_status TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS caption_segments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id INTEGER,
            start_ms INTEGER,
            end_ms INTEGER,
            text TEXT,
            language TEXT
        );

        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id INTEGER,
            creator_id INTEGER,
            action TEXT,
            snippet TEXT,
            start_ms INTEGER,
            end_ms INTEGER,
            confidence REAL,
            extracted_at TEXT
        );

        CREATE TABLE IF NOT EXISTS entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recommendation_id INTEGER,
            raw_mention TEXT,
            resolved_ticker_id INTEGER,
            resolution_confidence REAL,
            market_hint TEXT
        );

        CREATE TABLE IF NOT EXISTS tickers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT UNIQUE,
            name TEXT,
            exchange TEXT,
            market TEXT
        );

        CREATE TABLE IF NOT EXISTS prices_daily (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker_id INTEGER,
            date TEXT,
            close REAL,
            source TEXT,
            UNIQUE(ticker_id, date, source)
        );

        CREATE TABLE IF NOT EXISTS benchmarks_daily (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            benchmark TEXT,
            date TEXT,
            close REAL,
            source TEXT,
            UNIQUE(benchmark, date, source)
        );

        CREATE TABLE IF NOT EXISTS returns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recommendation_id INTEGER,
            horizon_days INTEGER,
            entry_date TEXT,
            entry_price REAL,
            exit_date TEXT,
            exit_price REAL,
            stock_return REAL,
            benchmark_return REAL,
            alpha REAL
        );

        CREATE TABLE IF NOT EXISTS creator_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            creator_id INTEGER,
            window_start TEXT,
            window_end TEXT,
            horizon_days INTEGER,
            avg_alpha REAL,
            hit_rate REAL,
            category_counts_json TEXT
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            status TEXT,
            payload_json TEXT,
            created_at TEXT,
            updated_at TEXT
        );
        """
    )

    conn.commit()


def upsert_tickers(conn: sqlite3.Connection, rows) -> None:
    cursor = conn.cursor()
    cursor.executemany(
        """
        INSERT INTO tickers (symbol, name, exchange, market)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(symbol) DO UPDATE SET
            name=excluded.name,
            exchange=excluded.exchange,
            market=excluded.market
        """,
        rows,
    )
    conn.commit()


def get_ticker_id(conn: sqlite3.Connection, symbol: str):
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM tickers WHERE symbol = ?", (symbol,))
    row = cursor.fetchone()
    return row[0] if row else None
