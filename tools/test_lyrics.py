"""Regression tests for the lyrics module with network, audio, and detector fakes."""
import contextlib
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ["BGM_LANG"] = "zh"
os.environ["BGM_SOURCES"] = (
    "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"
)

sys.path.insert(0, os.path.dirname(__file__))
import common
import lyrics


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self):
        return json.dumps(self.content).encode()


class LyricsTests(unittest.TestCase):
    def setUp(self):
        self.results = [
            {
                "trackName": "\u66f2",
                "artistName": "\u6b4c\u624b",
                "duration": 200,
                "syncedLyrics": "[00:10.00]\u7b2c\u4e00\u53e5\n[00:20.00]\u7b2c\u4e8c\u53e5",
            }
        ]

    def call_cli(self, path, options=(), network=None, save=None):
        args = ["lyrics.py", path, "\u66f2", "\u6b4c\u624b", *options]
        output = io.StringIO()
        with patch.object(sys, "argv", args), patch.object(
            lyrics.urllib.request, "urlopen", network
        ), patch.object(common, "get_duration", return_value=100), patch(
            "common.analyze_original_audio",
            return_value={
                "per_0_5_s": {
                    "singing": [0.1] * 30 + [0.9] * 3,
                    "speech": [0] * 33,
                }
            },
        ), patch.object(lyrics, "save", side_effect=save), contextlib.redirect_stdout(
            output
        ):
            try:
                runpy.run_module("lyrics", run_name="__main__")
                exit_code = 0
            except SystemExit as exit_exception:
                exit_code = exit_exception.code
        return exit_code, output.getvalue()

    def test_large_duration_difference_is_unreliable_and_does_not_move(self):
        with tempfile.NamedTemporaryFile() as temporary_file:
            with patch.object(lyrics, "get_duration", return_value=100), patch.object(
                lyrics, "search_lyrics", return_value=self.results
            ), patch(
                "common.analyze_original_audio",
                return_value={
                    "per_0_5_s": {
                        "singing": [0.1] * 30 + [0.9] * 3,
                        "speech": [0] * 33,
                    }
                },
            ):
                result = lyrics.fetch_lyrics(temporary_file.name, "\u66f2", "\u6b4c\u624b")
                original_times = [line["time_s"] for line in result["lyric_lines"]]
                lyrics.align_lyrics(temporary_file.name, result)
            self.assertFalse(result["reliable"])
            self.assertFalse(result["duration_matches"])
            self.assertEqual(
                [line["time_s"] for line in result["lyric_lines"]], original_times
            )
            self.assertEqual(result["alignment_suggestion"]["offset_s"], 5.0)

    def test_cli_exit_code_and_explicit_offset_keep_original_time(self):
        with tempfile.NamedTemporaryFile() as temporary_file:
            ok, _ = self.call_cli(
                temporary_file.name,
                network=lambda *args, **kwargs: FakeResponse(self.results),
                save=lambda obj, path: self.assertEqual(
                    [line["time_s"] for line in obj["lyric_lines"]], [10.0, 20.0]
                ),
            )
            self.assertEqual(ok, 0)
            code, _ = self.call_cli(
                temporary_file.name,
                ["--\u7167\u5efa\u8bae\u632a"],
                network=lambda *args, **kwargs: FakeResponse(self.results),
                save=lambda obj, path: self.assertEqual(
                    (
                        obj["lyric_lines"][0]["time_s"],
                        obj["lyric_lines"][0]["original_time_s"],
                    ),
                    (15.0, 10.0),
                ),
            )
            self.assertEqual(code, 0)

    def test_no_result_and_network_failure_exit_codes(self):
        with tempfile.NamedTemporaryFile() as temporary_file:
            code, _ = self.call_cli(
                temporary_file.name,
                network=lambda *args, **kwargs: FakeResponse([]),
            )
            self.assertEqual(code, 2)

            def fail(*args, **kwargs):
                raise OSError("offline fake")

            code, _ = self.call_cli(temporary_file.name, network=fail)
            self.assertEqual(code, 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
