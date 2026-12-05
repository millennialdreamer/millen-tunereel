"""Offline regression tests; run this file directly."""
import os as _os
_os.environ["BGM_LANG"] = "zh"
_os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"

import builtins
import hashlib
import importlib
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch


class CommonTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.cache = Path(temporary.name, "\u81ea\u9009\u7f13\u5b58")
        self.models = Path(temporary.name, "\u81ea\u9009\u6a21\u578b")
        self.models.mkdir()
        environment = patch.dict(os.environ, {"BGM_CACHE_DIR": str(self.cache), "BGM_PANNS_DIR": str(self.models)})
        environment.start()
        self.addCleanup(environment.stop)
        self.common = importlib.reload(sys.modules["common"]) if "common" in sys.modules else importlib.import_module("common")

    def test_config_paths_and_both_cache_entries(self):
        self.assertEqual(self.common.AUDIO_CACHE_DIR, str(self.cache))
        self.assertEqual(self.common.PANNS, str(self.models))
        for entry in (self.common.ensure_audio_cache, self.common.ENSURE_AUDIO_CACHE):
            self.assertIsNone(entry())
            self.assertTrue(self.cache.is_dir())
            self.cache.rmdir()

    def test_untruncated_names_match_previous_result(self):
        cases = [("\u4e2d\u6587  \u6b4c / A:*\uff1f", 40), ("_A??B  C_", 40), ("\u957f" * 40, 40),
                 ("", 40), ("", -1), ("\u4e0d\u9650\u957f\u5ea6", None), (' \\/:*?"<>| ', 40),
                 ("\u5c0f" * 7, 7), ("?" * 42 + "\u77ed", 40)]
        for original, limit in cases:
            with self.subTest(original=original):
                cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", original).strip("_")
                expected = cleaned[:limit] or hashlib.md5(cleaned.encode()).hexdigest()[:8]
                self.assertEqual(self.common.make_short_name(original, limit), expected)

    def test_long_name_digest_covers_full_identity(self):
        prefix = "\u66f2" * 40
        originals = [prefix + tail for tail in ("_\u7532_\u539f\u7248", "_\u4e59_\u539f\u7248", "_\u7532_\u73b0\u573a", "/\u7532_\u73b0\u573a")]
        short_names = [self.common.make_short_name(name) for name in originals]
        self.assertEqual(len(set(short_names)), len(originals))
        for original, short_name in zip(originals, short_names):
            self.assertEqual(short_name, prefix + "_" + hashlib.sha256(original.encode()).hexdigest()[:8])

    def test_missing_model_files_listed_before_import(self):
        labels, weights = "class_labels_indices.csv", "Cnn14_DecisionLevelMax.pth"
        original_import = builtins.__import__

        def offline_import(name, *args, **kwargs):
            if name in ("panns_inference", "librosa"):
                self.fail("Model import happened with missing model files")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=offline_import):
            for present in ((), (labels,), (weights,)):
                with self.subTest(present=present):
                    for name in (labels, weights):
                        (self.models / name).unlink(missing_ok=True)
                    for name in present:
                        (self.models / name).touch()
                    result = self.common.analyze_original_audio("\u7247")
                    self.assertEqual(set(result), {"not_measured"})
                    for name in (labels, weights):
                        self.assertEqual(name in result["not_measured"], name not in present)
                    self.assertIn(str(self.models), result["not_measured"])

    def test_incomplete_weights_reported_before_loading(self):
        (self.models / "class_labels_indices.csv").write_text("display_name\nMusic\n", encoding="utf-8")
        weights = self.models / "Cnn14_DecisionLevelMax.pth"
        weights.touch()
        result = self.common.analyze_original_audio("\u7247")
        self.assertIn("\u6743\u91cd\u6587\u4ef6\u4e0d\u5b8c\u6574", result["not_measured"])
        self.assertIn(str(weights), result["not_measured"])

    def test_custom_labels_reach_model_and_load_failure_is_reported(self):
        (self.models / "class_labels_indices.csv").write_text("display_name\nMusic\nSpeech\nSinging\n", encoding="utf-8")
        weights = self.models / "Cnn14_DecisionLevelMax.pth"
        with weights.open("wb") as file:
            file.truncate(300_000_000)  # Sparse fake weights satisfy the upstream size check.
        fake_package = self.models / "panns_inference"
        fake_package.mkdir()
        (fake_package / "__init__.py").write_text("raise AssertionError('\u4e0d\u5e94\u5bfc\u5165\u4f1a\u8054\u7f51\u7684\u9ed8\u8ba4\u914d\u7f6e')", encoding="utf-8")
        (fake_package / "inference.py").write_text(
            "from .config import labels, classes_num\n"
            "def SoundEventDetection(checkpoint_path, device):\n"
            "    assert labels == ['Music', 'Speech', 'Singing'] and classes_num == 3\n"
            f"    assert checkpoint_path == {str(weights)!r} and device == 'cpu'\n"
            "    raise RuntimeError('\u6a21\u62df\u6743\u91cd\u52a0\u8f7d\u5931\u8d25')\n", encoding="utf-8")
        with patch.dict(sys.modules), patch.object(sys, "path", [str(self.models), *sys.path]):
            result = self.common.analyze_original_audio("\u7247")
        self.assertIn("\u6a21\u62df\u6743\u91cd\u52a0\u8f7d\u5931\u8d25", result["not_measured"])
        self.assertIn(str(self.models), result["not_measured"])

    def test_output_paths_prefer_new_then_legacy(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "result"
            for kind in ("lay_report", "self_check", "music", "limiter", "audio_analysis", "lyrics"):
                with self.subTest(kind=kind):
                    new_path = Path(self.common.out_path(base, kind))
                    legacy_path = Path(str(base) + self.common.OUTPUT_NAMES[kind][1])
                    self.assertEqual(self.common.find_existing(base, kind), str(new_path))
                    legacy_path.touch()
                    self.assertEqual(self.common.find_existing(base, kind), str(legacy_path))
                    new_path.touch()
                    self.assertEqual(self.common.find_existing(base, kind), str(new_path))
            cache = Path(directory) / "cache"
            cache.mkdir()
            self.assertEqual(self.common.out_path(cache, "audio"), str(cache / "audio.m4a"))
            self.assertEqual(self.common.out_path(cache, "source"), str(cache / "source.json"))
            self.assertEqual(self.common.out_path(cache, "video_analysis"), str(cache / "video_analysis.json"))
            self.assertEqual(self.common.out_path(cache, "contact_sheet", 2), str(cache / "contact_sheet_2.jpg"))
            self.assertEqual(self.common.out_path(Path(directory) / "video.mp4", "analysis_dir"), str(Path(directory) / "_bgm_analysis_video"))


    def test_cue_sheet_paths_are_read_from_its_own_folder(self):
        import json
        with tempfile.TemporaryDirectory() as project, tempfile.TemporaryDirectory() as elsewhere:
            Path(project, "film.mp4").write_bytes(b"")
            Path(project, "tracks").mkdir()
            Path(project, "tracks", "a.mp3").write_bytes(b"")
            sheet = Path(project, "cue_sheet.json")
            sheet.write_text(json.dumps({"film": "film.mp4", "song": "tracks/a.mp3", "out": "scored.mp4",
                                         "segments": [{"song": "http://example.com/x.mp3"}]}), encoding="utf-8")
            here = os.getcwd()
            try:
                os.chdir(elsewhere)
                loaded = self.common.load_cue_sheet(str(sheet))
            finally:
                os.chdir(here)
            real = os.path.realpath
            self.assertEqual(real(loaded["film"]), real(Path(project, "film.mp4")))
            self.assertEqual(real(loaded["song"]), real(Path(project, "tracks", "a.mp3")))
            self.assertEqual(real(loaded["out"]), real(Path(project, "scored.mp4")))
            self.assertTrue(os.path.isabs(loaded["segments"][0]["song"]), "a URL must become a local path, never a network address")
            # Before v0.13.1 relative paths were read from the current folder: a sheet written that way still works.
            other = Path(elsewhere, "sheets"); other.mkdir()
            old = other / "old.json"
            old.write_text(json.dumps({"film": "film.mp4", "out": "scored.mp4"}), encoding="utf-8")
            try:
                os.chdir(project)
                loaded = self.common.load_cue_sheet(str(old))
            finally:
                os.chdir(here)
            self.assertEqual(real(loaded["film"]), real(Path(project, "film.mp4")))
            self.assertEqual(real(loaded["out"]), real(Path(project, "scored.mp4")))

    def test_cue_sheet_shape_is_checked_and_quoted_numbers_become_numbers(self):
        sheet = {"film": "f.mp4", "segments": [{"film_start": "0", "film_end": 3, "song_start": "1.5",
                                                 "steps": [{"at_s": "2", "ramp_s": 1}]}], "dialogue_windows": [["1", 2]]}
        checked = self.common.validate_cue_sheet(sheet, "cue_sheet.json")
        self.assertEqual(checked["segments"][0]["film_start"], 0.0)
        self.assertEqual(checked["segments"][0]["song_start"], 1.5)
        self.assertEqual(checked["segments"][0]["steps"][0]["at_s"], 2.0)
        self.assertEqual(checked["dialogue_windows"], [[1.0, 2.0]])
        self.assertEqual(self.common.validate_cue_sheet({"output_loudness_lufs": None}, "x")["output_loudness_lufs"], None)
        for broken in ([], "x", {"segments": "all"}, {"segments": [None]}, {"film": ["a"]},
                       {"segments": [{"film_start": "nan", "film_end": 2}]}, {"music_floor_db": {}}, {"dialogue_windows": [[1]]}):
            with self.assertRaises(SystemExit, msg=broken) as caught:
                self.common.validate_cue_sheet(broken, "cue_sheet.json")
            self.assertIsInstance(caught.exception.code, str, broken)


if __name__ == "__main__":
    unittest.main(verbosity=2)
