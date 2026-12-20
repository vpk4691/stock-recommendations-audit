import logging
import os
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

import requests
from yt_dlp import YoutubeDL


CAPTION_REQUEST_TIMEOUT_SECONDS = 30


def _ydl(options: Dict | None = None, cookies_from_browser: Optional[object] = None) -> YoutubeDL:
    base = {
        "quiet": True,
        "skip_download": True,
        "ignore_no_formats_error": True,
    }
    if cookies_from_browser:
        # yt-dlp expects a tuple like ("chrome",) instead of a raw string.
        if isinstance(cookies_from_browser, str):
            base["cookiesfrombrowser"] = (cookies_from_browser,)
        else:
            base["cookiesfrombrowser"] = cookies_from_browser
    if options:
        base.update(options)
    return YoutubeDL(base)


def expand_sources(
    video_urls: List[str],
    channel_urls: List[str],
    max_per_channel: int,
    cookies_from_browser: Optional[object] = None,
) -> List[str]:
    urls = []
    seen = set()

    for url in video_urls:
        if url not in seen:
            seen.add(url)
            urls.append(url)

    if not channel_urls:
        return urls

    with _ydl({"extract_flat": True}, cookies_from_browser=cookies_from_browser) as ydl:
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


def fetch_video_info(url: str, cookies_from_browser: Optional[object] = None) -> Dict:
    with _ydl(cookies_from_browser=cookies_from_browser) as ydl:
        return ydl.extract_info(url, download=False)


def _language_variants(language: str, available: Dict) -> List[str]:
    if not language:
        return []

    variants = []
    if language in available:
        variants.append(language)

    # Fallback to language variants like en-US or en-orig when language is 'en'.
    if "-" not in language and "_" not in language:
        prefix = f"{language}-"
        for key in sorted(available.keys()):
            if key.startswith(prefix) or key == f"{language}-orig":
                variants.append(key)

    # De-duplicate while preserving order.
    seen = set()
    ordered = []
    for key in variants:
        if key in seen:
            continue
        seen.add(key)
        ordered.append(key)
    return ordered


def _pick_candidates(captions: Dict, language: str) -> List[Dict]:
    for key in _language_variants(language, captions):
        candidates = captions.get(key) or []
        if candidates:
            return candidates
    return []


def _source_url(info: Dict) -> str:
    if info.get("webpage_url"):
        return info["webpage_url"]
    if info.get("original_url"):
        return info["original_url"]
    if info.get("id"):
        return f"https://www.youtube.com/watch?v={info['id']}"
    return ""


def _first_subtitle_file(directory: str, langs: List[str]) -> Optional[Path]:
    """Pick the downloaded subtitle for the earliest requested language.

    yt-dlp names files <id>.<lang>.vtt; filesystem order is not deterministic.
    """
    for lang in langs:
        matches = sorted(Path(directory).glob(f"*.{lang}.vtt"))
        if matches:
            return matches[0]
    remaining = sorted(Path(directory).rglob("*.vtt"))
    return remaining[0] if remaining else None


def _download_captions_fallback(
    info: Dict, language: str, use_auto: bool, cookies_from_browser: Optional[object]
) -> str:
    source_url = _source_url(info)
    if not source_url:
        return ""

    langs = [language]
    if "-" not in language and "_" not in language:
        langs.append(f"{language}-orig")
        langs.append(f"{language}-US")
        langs.append(f"{language}-GB")

    with tempfile.TemporaryDirectory() as tmpdir:
        opts = {
            "quiet": True,
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": use_auto,
            "subtitleslangs": langs,
            "subtitlesformat": "vtt",
            "outtmpl": os.path.join(tmpdir, "%(id)s.%(ext)s"),
            "ignore_no_formats_error": True,
        }
        if cookies_from_browser:
            if isinstance(cookies_from_browser, str):
                opts["cookiesfrombrowser"] = (cookies_from_browser,)
            else:
                opts["cookiesfrombrowser"] = cookies_from_browser
        try:
            with YoutubeDL(opts) as ydl:
                ydl.download([source_url])
        except Exception as exc:
            logging.warning("Fallback subtitle download failed: %s", exc)
            return ""

        path = _first_subtitle_file(tmpdir, langs)
        if path is None:
            logging.info("Fallback subtitle download produced no VTT file.")
            return ""
        try:
            return path.read_text()
        except Exception as exc:
            logging.warning("Failed to read subtitle file %s: %s", path, exc)
            return ""


def fetch_caption_text(
    info: Dict,
    language: str,
    use_auto: bool,
    cookies_from_browser: Optional[object] = None,
) -> str:
    subtitles = info.get("subtitles") or {}
    automatic = info.get("automatic_captions") or {}

    candidates = _pick_candidates(subtitles, language)
    if not candidates and use_auto:
        candidates = _pick_candidates(automatic, language)

    if not candidates:
        logging.info(
            "No captions found for language '%s'. Available subtitles: %s. Available auto: %s",
            language,
            ", ".join(sorted(subtitles.keys()))[:200],
            ", ".join(sorted(automatic.keys()))[:200],
        )
        return _download_captions_fallback(info, language, use_auto, cookies_from_browser)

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

    try:
        resp = requests.get(url, timeout=CAPTION_REQUEST_TIMEOUT_SECONDS)
        resp.raise_for_status()
    except requests.RequestException as exc:
        # The signed caption URL is not logged; the status code is enough to diagnose.
        status = getattr(exc.response, "status_code", None)
        logging.warning(
            "Direct caption download failed (%s, HTTP status %s); attempting yt-dlp fallback.",
            type(exc).__name__,
            status,
        )
        return _download_captions_fallback(info, language, use_auto, cookies_from_browser)
    if not resp.text.strip():
        logging.info("Caption URL returned empty body; attempting yt-dlp fallback.")
        return _download_captions_fallback(info, language, use_auto, cookies_from_browser)
    return resp.text
