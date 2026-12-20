import unittest

from lib.captions import parse_vtt


class CaptionParsingTests(unittest.TestCase):
    def test_rolling_youtube_captions_emit_only_novel_words(self):
        vtt = """WEBVTT

00:00:00.000 --> 00:00:01.000
Alpha

00:00:01.000 --> 00:00:02.000
Alpha Beta

00:00:02.000 --> 00:00:03.000
Beta

00:00:03.000 --> 00:00:04.000
<c>Beta Gamma &amp; Delta</c>
"""

        segments = parse_vtt(vtt)

        self.assertEqual(
            [segment["text"] for segment in segments],
            ["Alpha", "Beta", "Gamma & Delta"],
        )


if __name__ == "__main__":
    unittest.main()
