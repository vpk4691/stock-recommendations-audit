import datetime as dt
import json
import re


DATE_FMT = "%Y-%m-%d"


def utc_now_iso():
    return dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def parse_yt_date(date_str: str) -> dt.date:
    # yt-dlp provides upload_date as YYYYMMDD
    return dt.datetime.strptime(date_str, "%Y%m%d").date()


def ms_to_timestamp(ms: int) -> str:
    seconds = int(ms / 1000)
    return str(dt.timedelta(seconds=seconds))


def normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def dump_json(data) -> str:
    return json.dumps(data, ensure_ascii=True)


def load_json(text: str):
    return json.loads(text)
