"""Regression tests for track analysis and repeated-section search."""
import os as _os
_os.environ["BGM_LANG"] = "zh"
_os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("NUMBA_CACHE_DIR", tempfile.gettempdir() + "/bgm-numba-test-cache")
import analyze_track
import find_repeats


class TrackAnalysisTests(unittest.TestCase):
    def _make_track(self, directory, contents=b"fake audio file"):
        path = os.path.join(directory, "track.wav")
        with open(path, "wb") as stream:
            stream.write(contents)
        return path

    def test_changed_file_discards_repeat_results_and_warns(self):
        with tempfile.TemporaryDirectory() as directory:
            track = self._make_track(directory)
            output = track + ".analysis.json"
            repeats = [{"requested_time_s": 20, "snap_to_nearest_onset": 20.1}]
            with open(output, "w", encoding="utf-8") as stream:
                json.dump({"repeat_search": repeats, "audio_identity": {"file_size_bytes": 999, "modified_at": 1.0}}, stream)
            result = analyze_track.merge_repeat_search_results({}, output, analyze_track.get_audio_identity(track), track)
            self.assertNotIn("repeat_search", result)
            self.assertTrue(result.get("warnings"))
            print("Changed file: old repeat results discarded and warning added")

    def test_recompute_keeps_repeat_results_for_same_file(self):
        with tempfile.TemporaryDirectory() as directory:
            track = self._make_track(directory)
            output = track + ".analysis.json"
            identity = analyze_track.get_audio_identity(track)
            repeats = [{"requested_time_s": 20, "snap_to_nearest_onset": 20.1}]
            with open(output, "w", encoding="utf-8") as stream:
                json.dump({"repeat_search": repeats, "audio_identity": identity}, stream)
            result = analyze_track.merge_repeat_search_results({}, output, identity, track)
            self.assertEqual(result["repeat_search"], repeats)
            print("Same-file recompute: old repeat results kept")

    def test_legacy_analysis_without_identity_uses_size_and_mtime(self):
        with tempfile.TemporaryDirectory() as directory:
            track = self._make_track(directory)
            output = track + ".\u91cf.json"
            identity = analyze_track.get_audio_identity(track)
            with open(output, "w", encoding="utf-8") as stream:
                json.dump({"\u6587\u4ef6\u5927\u5c0f": os.path.getsize(track), "\u627e\u91cd\u590d": [{"\u7ed9\u7684\u79d2": 5}]}, stream)
            self.assertTrue(analyze_track.is_same_audio_file(__import__("i18n").load_path(output), identity, output, track))
            with mock.patch.object(analyze_track, "load", side_effect=AssertionError("legacy hit must not reread audio")):
                self.assertEqual(analyze_track.analyze_track(track)["repeat_search"], [{"requested_time_s": 5}])
            with open(output, "w", encoding="utf-8") as stream:
                json.dump({"\u6587\u4ef6\u5927\u5c0f": 12345, "\u627e\u91cd\u590d": [{"\u7ed9\u7684\u79d2": 5}]}, stream)
            self.assertFalse(analyze_track.is_same_audio_file(__import__("i18n").load_path(output), identity, output, track))
            print("Legacy analysis: matching size reuses cache; changed size misses")

    def test_repeat_result_includes_file_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._make_track(directory)
            audio = np.zeros(22050 * 12, dtype=np.float32)
            with mock.patch.object(find_repeats, "load", return_value=audio), \
                 mock.patch.object(find_repeats.librosa.feature, "chroma_cqt", return_value=np.ones((12, 500))), \
                 mock.patch.object(find_repeats.librosa.onset, "onset_detect", return_value=np.array([1.0])), \
                 mock.patch.object(find_repeats.signal, "find_peaks", return_value=(np.array([], dtype=int), {})):
                result = find_repeats.find_repeated_sections(path, 1.0)
            self.assertEqual(result["audio_identity"], analyze_track.get_audio_identity(path))
            print("Repeat search result includes file size and modification time")

    def test_ten_second_track_returns_one_section(self):
        sample_rate = analyze_track.SR
        time = np.arange(sample_rate * 10, dtype=np.float32) / sample_rate
        audio = 0.2 * np.sin(2 * np.pi * 440 * time)
        _, _, sections = analyze_track.analyze_sections(audio)
        self.assertEqual(len(sections), 1)
        self.assertEqual(sections[0][:2], [0.0, 10.0])
        print("10-second sample: one section [0, 10]")


if __name__ == "__main__":
    unittest.main(verbosity=2)
