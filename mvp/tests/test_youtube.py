import os
import unittest
from unittest import mock

import requests

from lib import youtube


VIDEO_INFO = {
    "id": "video-id",
    "webpage_url": "https://www.youtube.com/watch?v=video-id",
    "subtitles": {"en": [{"ext": "vtt", "url": "https://captions.test/en.vtt"}]},
    "automatic_captions": {},
}


def _rate_limited_response():
    response = requests.Response()
    response.status_code = 429
    return response


class CaptionFetchFallbackTests(unittest.TestCase):
    def test_http_error_on_direct_caption_url_uses_ytdlp_fallback(self):
        with mock.patch.object(
            youtube.requests, "get", return_value=_rate_limited_response()
        ), mock.patch.object(
            youtube, "_download_captions_fallback", return_value="WEBVTT\n"
        ) as fallback, self.assertLogs(level="WARNING") as logs:
            text = youtube.fetch_caption_text(VIDEO_INFO, "en", use_auto=False)

        self.assertEqual(text, "WEBVTT\n")
        fallback.assert_called_once_with(VIDEO_INFO, "en", False, None)
        self.assertIn("429", logs.output[0])
        self.assertNotIn("captions.test", logs.output[0])


class FakeYoutubeDL:
    """Stands in for yt-dlp: records options and writes the given subtitle files."""

    files_to_write = {}
    last_options = None

    def __init__(self, options):
        FakeYoutubeDL.last_options = options
        self.directory = os.path.dirname(options["outtmpl"])

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def download(self, urls):
        for name, body in self.files_to_write.items():
            with open(os.path.join(self.directory, name), "w", encoding="utf-8") as file:
                file.write(body)


class CaptionDownloadFallbackTests(unittest.TestCase):
    def test_auto_captions_are_not_requested_when_disabled(self):
        FakeYoutubeDL.files_to_write = {}
        with mock.patch.object(youtube, "YoutubeDL", FakeYoutubeDL):
            youtube._download_captions_fallback(VIDEO_INFO, "en", False, None)

        self.assertFalse(FakeYoutubeDL.last_options["writeautomaticsub"])

    def test_requested_language_order_decides_which_file_is_used(self):
        FakeYoutubeDL.files_to_write = {
            "video-id.en-orig.vtt": "auto track",
            "video-id.en.vtt": "creator track",
        }
        with mock.patch.object(youtube, "YoutubeDL", FakeYoutubeDL):
            text = youtube._download_captions_fallback(VIDEO_INFO, "en", True, None)

        self.assertEqual(text, "creator track")


if __name__ == "__main__":
    unittest.main()
