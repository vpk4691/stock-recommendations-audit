import logging
from typing import Dict, List

import requests
from yt_dlp import YoutubeDL


def _ydl() -> YoutubeDL:
    return YoutubeDL({"quiet": True, "skip_download": True})


def expand_sources(video_urls: List[str], channel_urls: List[str], max_per_channel: int) -> List[str]:
    urls = []
    seen = set()

    for url in video_urls:
        if url not in seen:
            seen.add(url)
            urls.append(url)

    if not channel_urls:
        return urls

    with YoutubeDL({"quiet": True, "skip_download": True, "extract_flat": True}) as ydl:
        for channel_url in channel_urls:
            try:
                info = ydl.extract_info(channel_url, download=False)
            except Exception as exc:
                logging.warning("Failed to read channel %s: %s", channel_url, exc)
                continue
            entries = info.get("entries") or []
            count = 0
            for entry in entries:
                if count >= max_per_channel:
                    break
                video_id = entry.get("id") or entry.get("url")
                if not video_id:
                    continue
                video_url = f"https://www.youtube.com/watch?v={video_id}"
                if video_url in seen:
                    continue
                seen.add(video_url)
                urls.append(video_url)
                count += 1

    return urls


def fetch_video_info(url: str) -> Dict:
    with _ydl() as ydl:
        return ydl.extract_info(url, download=False)


def fetch_caption_text(info: Dict, language: str, use_auto: bool) -> str:
    subtitles = info.get("subtitles") or {}
    automatic = info.get("automatic_captions") or {}

    candidates = subtitles.get(language) or []
    if not candidates and use_auto:
        candidates = automatic.get(language) or []

    if not candidates:
        return ""

    # Prefer VTT, fallback to SRT.
    chosen = None
    for ext in ("vtt", "srt"):
        for candidate in candidates:
            if candidate.get("ext") == ext:
                chosen = candidate
                break
        if chosen:
            break

    if not chosen:
        chosen = candidates[0]

    url = chosen.get("url")
    if not url:
        return ""

    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.text
