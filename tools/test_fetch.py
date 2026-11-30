"""Offline regression tests: subprocess calls are mocked and cache file operations use temporary directories."""
import os as _os
_os.environ["BGM_LANG"] = "zh"
_os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"  # Tests cover legacy Chinese-facing output; all sources are enabled.
import unittest as _ut
if not hasattr(_ut.TestCase, "enterContext"):
    def _enter_context(self, manager):
        value = manager.__enter__()
        self.addCleanup(manager.__exit__, None, None, None)
        return value
    _ut.TestCase.enterContext = _enter_context
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import config


class FetchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.cache_root = Path(temporary.name, "cache")
        self.config_path = Path(temporary.name, "config.json")
        self.enterContext(patch.dict(os.environ, {"BGM_CACHE_DIR": str(self.cache_root), "BGM_PANNS_DIR": temporary.name}))
        os.environ.pop("BGM_ALLOW_DOWNLOAD", None)
        self.enterContext(patch.object(config, "CONFIG_PATH", str(self.config_path)))
        self.tool = importlib.import_module("fetch")
        self.enterContext(patch("common.AUDIO_CACHE_DIR", str(self.cache_root)))
        self.enterContext(patch.object(self.tool, "AUDIO_CACHE_DIR", str(self.cache_root)))
        self.candidates = [{"title": "\u66f2", "channel": "\u4f5c\u8005 - Topic", "duration": 100, "webpage_url": "\u7532"}]
        self.searches = []
        self.downloads = []
        self.probes = []
        self.download_plan = {}
        self.search_error = False
        self.enterContext(patch.object(subprocess, "run", side_effect=self.fake_subprocess))

    def fake_subprocess(self, command, **options):
        if command[0] == "yt-dlp" and "--skip-download" in command:
            self.searches.append(command[1])
            output = "\n".join(json.dumps(item) for item in self.candidates)
            return subprocess.CompletedProcess(command, 1 if self.search_error else 0, "" if self.search_error else output, "\u641c\u7d22\u4e2d\u65ad" if self.search_error else "")
        if command[0] == "yt-dlp":
            link = command[1]
            directory = Path(command[command.index("-o") + 1]).parent
            self.downloads.append((link, directory))
            behavior = self.download_plan.get(link, "\u6210\u529f")
            (directory / "leftover.part").write_bytes(b"part")
            (directory / "audio.m4a").write_text(link if behavior in ("\u6210\u529f", "\u975e\u96f6", "\u8d85\u65f6") else behavior, encoding="utf-8")
            if behavior == "\u8d85\u65f6": raise subprocess.TimeoutExpired(command, 600)
            return subprocess.CompletedProcess(command, int(behavior == "\u975e\u96f6"), "", "\u6a21\u62df\u4e0b\u8f7d\u9519\u8bef")
        if command[0] == "ffprobe":
            self.assertIn("a:0", command)
            marker = Path(command[-1]).read_text(encoding="utf-8")
            self.probes.append(marker)
            if marker == "\u635f\u574f":
                if options.get("check"): raise subprocess.CalledProcessError(1, command)
                return subprocess.CompletedProcess(command, 1, "", "\u89e3\u6790\u5931\u8d25")
            stream = {"codec_type": "video" if marker == "\u89c6\u9891" else "audio", "duration": {"\u592a\u77ed": "1.0", "\u672a\u77e5": "N/A", "\u65e0\u7a77": "inf"}.get(marker, "100.25")}
            output = json.dumps({"streams": [] if marker == "\u65e0\u97f3\u8f68" else [stream]})
            return subprocess.CompletedProcess(command, 0, output, "")
        self.fail(f"Unexpected subprocess: {command}")

    def run_cli(self, *arguments):
        output = io.StringIO()
        with patch.object(sys, "argv", ["fetch.py", "\u66f2", "\u4f5c\u8005", *arguments]), contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as exit_info: runpy.run_path(self.tool.__file__, run_name="__main__")
        return exit_info.exception.code, output.getvalue()

    def test_reference_duration_affects_scoring_and_output(self):
        self.candidates.append(dict(self.candidates[0], duration=200.75, webpage_url="\u4e59"))
        old_code, old_output = self.run_cli("--\u53ea\u641c")
        self.assertEqual(old_code, 0)
        self.assertIn("\u4f1a\u9009： \u66f2 \u7532", old_output)
        code, output = self.run_cli("--\u7248\u672c", "\u539f\u7248", "--\u7248\u672c", "\u5f55\u97f3", "--\u5019\u9009", "6", "--\u641c\u7d22\u8bcd", "\u66f2 \u4f5c\u8005", "--\u53ea\u641c", "--\u539f\u7248\u65f6\u957f", "200.75", "--\u786e\u8ba4\u6709\u6743\u4f7f\u7528")
        self.assertEqual(code, 0)
        for value in ("200.75 \u79d2", "\u4f1a\u9009： \u66f2 \u4e59", "\u65f6\u957f\u548c\u539f\u7248\u4e00\u6837", "\u65f6\u957f\u548c\u539f\u7248\u5dee100\u79d2"):
            self.assertIn(value, output)
        self.assertIn("ytsearch6:\u66f2 \u4f5c\u8005", self.searches)
        self.assertFalse(self.downloads)

    def test_unconfirmed_request_searches_without_downloading(self):
        result = self.tool.fetch_audio("\u66f2", "\u4f5c\u8005")
        self.assertEqual(result["status"], "not_downloaded")
        self.assertEqual(result["would_select"], result["candidates"][0])
        code, output = self.run_cli()
        self.assertEqual(code, 4)
        for value in ('"\u5141\u8bb8\u4e0b\u8f7d": true', "--\u786e\u8ba4\u6709\u6743\u4f7f\u7528", "\u4f1a\u9009： \u66f2 \u7532"):
            self.assertIn(value, output)
        self.assertTrue(self.searches)
        self.assertFalse(self.downloads)
        self.assertFalse(self.cache_root.exists())

    def test_authorized_download_writes_new_cache_names_and_reads_legacy_cache(self):
        self.config_path.write_text('{"\u5141\u8bb8\u4e0b\u8f7d": true}', encoding="utf-8")
        code, output = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("\u72b6\u6001： \u53d6\u5230", output)
        directory = self.cache_root / "\u66f2_\u4f5c\u8005"
        self.assertEqual({item.name for item in directory.iterdir()}, {"audio.m4a", "source.json"})
        source = json.loads((directory / "source.json").read_text(encoding="utf-8"))
        for field in ("\u66f2\u540d", "\u4f5c\u8005", "\u7248\u672c\u8bcd", "\u5206", "\u6807\u9898", "\u9891\u9053", "\u65f6\u957f", "\u64ad\u653e", "\u94fe\u63a5", "\u7406\u7531", "\u5927\u5c0fMB"):
            self.assertIn(field, source)
        legacy_directory = self.cache_root / "legacy"
        legacy_directory.mkdir()
        (legacy_directory / "\u97f3\u9891.m4a").write_text("valid", encoding="utf-8")
        (legacy_directory / "\u6765\u6e90.json").write_text('{"\u66f2\u540d":"\u65e7\u6b4c"}', encoding="utf-8")
        self.assertEqual(self.tool._read_audio_cache(str(legacy_directory))["title"], "\u65e7\u6b4c")

    def test_empty_results_low_score_and_search_error_exit_codes(self):
        self.candidates.clear()
        self.assertEqual(self.run_cli()[0], 2)
        self.candidates.append({"title": "\u53e6\u4e00\u9996", "duration": 2, "webpage_url": "\u4e19"})
        self.assertEqual(self.run_cli()[0], 2)
        self.search_error = True
        code, output = self.run_cli()
        self.assertEqual(code, 3)
        self.assertIn("\u641c\u7d22\u62a5\u9519", output)
        self.assertFalse(self.downloads)

    def test_invalid_cache_is_replaced_and_unrelated_file_is_preserved(self):
        directory = self.cache_root / "\u66f2_\u4f5c\u8005"
        directory.mkdir(parents=True)
        (directory / "note.txt").touch()
        (directory / "audio.m4a").write_text("\u635f\u574f", encoding="utf-8")
        (directory / "source.json").write_text("{}", encoding="utf-8")
        result = self.tool.fetch_audio("\u66f2", "\u4f5c\u8005", confirm_rights=True)
        self.assertEqual(result["status"], "fetched")
        self.assertEqual((directory / "audio.m4a").read_text(encoding="utf-8"), "\u7532")
        self.assertTrue((directory / "note.txt").exists())

    def test_concurrent_commits_publish_matching_audio_and_source(self):
        barrier = Barrier(2, timeout=10)
        original_store = self.tool._store_audio_in_cache
        def synchronized_store(temporary_path, cache_dir, source):
            barrier.wait()
            return original_store(temporary_path, cache_dir, source)
        def separate_search(title, artist, version_terms, limit, search_terms, reference_duration_s):
            return [{"score": 10, "duration_s": 100, "search_result_title": title, "link": search_terms}]
        with patch.object(self.tool, "_store_audio_in_cache", side_effect=synchronized_store), patch.object(self.tool, "search_tracks", side_effect=separate_search):
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks = [pool.submit(self.tool.fetch_audio, "\u66f2", "\u4f5c\u8005", search_terms=term, confirm_rights=True) for term in ("\u7532", "\u4e59")]
                results = [task.result() for task in tasks]
        self.assertCountEqual([item["status"] for item in results], ["fetched", "cached"])
        self.assertEqual(results[0]["source"], results[1]["source"])
        self.assertEqual(Path(results[0]["audio"]).read_text(encoding="utf-8"), results[0]["source"]["link"])


    def test_all_download_failures_clean_temporary_files(self):
        for behavior in ("\u975e\u96f6", "\u8d85\u65f6", "\u635f\u574f", "\u65e0\u97f3\u8f68", "\u89c6\u9891", "\u592a\u77ed", "\u672a\u77e5", "\u65e0\u7a77"):
            with self.subTest(behavior=behavior):
                self.download_plan["\u7532"] = behavior
                code, output = self.run_cli("--\u786e\u8ba4\u6709\u6743\u4f7f\u7528")
                self.assertEqual(code, 3)
                self.assertIn("\u6ca1\u53d6\u6210", output)
                self.assertFalse((self.cache_root / "\u66f2_\u4f5c\u8005").exists())
                self.assertFalse(self.downloads[-1][1].exists())
                self.assertEqual(list(self.cache_root.iterdir()), [])

    def test_failed_first_candidate_uses_separate_staging_for_next_candidate(self):
        self.candidates.append(dict(self.candidates[0], webpage_url="\u4e59"))
        self.download_plan["\u7532"] = "\u975e\u96f6"
        result = self.tool.fetch_audio("\u66f2", "\u4f5c\u8005", confirm_rights=True)
        self.assertEqual(result["status"], "fetched")
        self.assertEqual(result["source"]["link"], "\u4e59")
        self.assertEqual(Path(result["audio"]).read_text(encoding="utf-8"), "\u4e59")
        self.assertEqual([link for link, _ in self.downloads], ["\u7532", "\u4e59"])
        self.assertNotEqual(self.downloads[0][1], self.downloads[1][1])
        self.assertTrue(all(not path.exists() for _, path in self.downloads))
        self.assertNotIn("\u7532", self.probes)

    def test_dot_title_repair_stays_inside_song_cache_directory(self):
        self.cache_root.mkdir()
        parent_file = self.cache_root.parent / "audio.m4a"
        parent_file.write_bytes(b"keep")
        self.candidates = [dict(self.candidates[0], title="..")]
        result = self.tool.fetch_audio("..", confirm_rights=True)
        self.assertEqual(result["status"], "fetched")
        self.assertEqual(Path(result["audio"]).parent.parent, self.cache_root)
        self.assertEqual(parent_file.read_bytes(), b"keep")

    def test_failed_source_publish_rolls_back_audio(self):
        directory = self.cache_root / "\u66f2_\u4f5c\u8005"
        directory.mkdir(parents=True)
        (directory / "note.txt").touch()
        original_replace = os.replace
        def fail_source_publish(source, target):
            if Path(target) == directory / "source.json": raise OSError("\u6a21\u62df\u5199\u76d8\u5931\u8d25")
            return original_replace(source, target)
        with patch.object(os, "replace", side_effect=fail_source_publish):
            result = self.tool.fetch_audio("\u66f2", "\u4f5c\u8005", confirm_rights=True)
        self.assertEqual(result["status"], "fetch_failed")
        self.assertIn("\u6a21\u62df\u5199\u76d8\u5931\u8d25", result["cause"])
        self.assertEqual([item.name for item in directory.iterdir()], ["note.txt"])


if __name__ == "__main__": unittest.main(verbosity=2)
