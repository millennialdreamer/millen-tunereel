"""Offline tests for the language boundary and top-level command wrapper.

Run with: python test_i18n.py
"""
import contextlib, io, json, os, sys, tempfile, unittest

os.environ["BGM_DIRECTOR_CONFIG"] = "/nonexistent/config.json"
for _key in ("BGM_LANG", "BGM_SOURCES", "BGM_ALLOW_DOWNLOAD"):
    os.environ.pop(_key, None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n, bgm, check_i18n  # noqa: E402


class LanguageBoundary(unittest.TestCase):
    def setUp(self):
        i18n.set_lang("en")

    def tearDown(self):
        for key in ("BGM_LANG", "BGM_SOURCES"):
            os.environ.pop(key, None)
        i18n.set_lang(None)

    def test_defaults_to_english_and_recognizes_all_languages(self):
        os.environ.pop("BGM_LANG", None)
        self.assertEqual(i18n.set_lang(None), "en")
        for supplied, expected in (("zh", "zh"), ("ja", "ja"), ("中文", "zh"), ("ja_JP", "ja"), ("xx", "en")):
            os.environ["BGM_LANG"] = supplied
            self.assertEqual(i18n.set_lang(None), expected)

    def test_legacy_chinese_fields_load_as_english_fields(self):
        legacy = {"片型": "戏", "原声": "去", "歌": "drama", "段": [{"片起": 0, "片止": 9.5, "歌起": 12,
                  "台阶": [{"片秒": 3, "用时": 2, "降dB": 6}]}]}
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as stream:
            json.dump(legacy, stream, ensure_ascii=False)
            path = stream.name
        try:
            loaded = i18n.load_path(path)
        finally:
            os.unlink(path)
        self.assertEqual(loaded["film_type"], "drama")
        self.assertEqual(loaded["original_audio"], "mute")
        self.assertEqual(loaded["song"], "drama")  # Song text is not an enum value.
        self.assertEqual(loaded["segments"][0]["steps"][0], {"at_s": 3, "ramp_s": 2, "drop_db": 6})
        self.assertEqual(i18n.load(io.StringIO('{"片型":"口播","segments":[]}')), {"film_type": "voiceover", "segments": []})

    def test_json_write_round_trips_in_all_languages(self):
        internal = {"film_type": "no_dialogue", "passed": True, "warnings": [],
                    "segments": [{"film_start": 0, "film_end": 5, "song_start": 1.5}], "title": "没有", "status": "not_found"}
        for language in ("en", "ja"):
            i18n.set_lang(language)
            buffer = io.StringIO()
            i18n.dump(internal, buffer)
            written = buffer.getvalue()
            self.assertEqual(json.loads(written), internal)
            self.assertEqual(i18n.load(io.StringIO(written)), internal)
        i18n.set_lang("zh")
        buffer = io.StringIO()
        i18n.dump(internal, buffer)
        written = buffer.getvalue()
        legacy = json.loads(written)
        self.assertEqual(list(legacy), ["片型", "过", "提醒", "段", "曲名", "状态"])
        self.assertEqual(legacy["片型"], "无台词")
        self.assertEqual(legacy["状态"], "没有")
        self.assertEqual(i18n.load(io.StringIO(written)), internal)

    def test_user_notes_are_unchanged_and_duplicate_field_spellings_fail(self):
        value = i18n.load(io.StringIO('{"custom_note":"A","meta":{"remark":"drama","lang_name":"Japanese"},"片型":"戏"}'))
        self.assertEqual(value["custom_note"], "A")
        self.assertEqual(value["meta"], {"remark": "drama", "lang_name": "Japanese"})
        self.assertEqual(value["film_type"], "drama")
        i18n.set_lang("zh")
        with self.assertRaises(SystemExit):
            i18n.load(io.StringIO('{"title":"a","曲名":"b"}'))

    def test_translation_templates_work_for_three_languages_and_reject_missing_ids_or_arguments(self):
        for language, expected in (("zh", "同一个字段写了两遍：「title」和「曲名」是同一个字段的两种写法，只留一个"),
                                  ("en", None), ("ja", None)):
            i18n.set_lang(language)
            rendered = i18n.t("i18n.field_written_twice", first="title", second="曲名")
            if expected is not None:
                self.assertEqual(rendered, expected)
            else:
                self.assertTrue(rendered)
                self.assertNotEqual(rendered, expected)
        with self.assertRaises((KeyError, ValueError)):
            i18n.t("i18n.message_that_does_not_exist")
        with self.assertRaises((KeyError, ValueError)):
            i18n.t("i18n.field_written_twice", first="title")

    def test_unknown_fields_lists_unrecognized_ascii_names(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as stream:
            json.dump({"film_type": "drama", "segments": [{"film_strat": 1, "film_end": 2}], "unknown_field": 3}, stream)
            path = stream.name
        try:
            self.assertEqual(i18n.unknown_fields(path), ["film_strat", "unknown_field"])
        finally:
            os.unlink(path)

    def test_i18n_checker_has_no_problems(self):
        _, problems, _ = check_i18n.check()
        self.assertEqual(problems, [])

    def test_top_level_entry_points(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(bgm.main(["--lang", "ja", "help"]), 0)
        self.assertIn("キューシート", output.getvalue())
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            self.assertEqual(bgm.main(["--lang", "en", "no-such-command"]), 2)
        self.assertIn("unknown command", errors.getvalue())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(bgm.main(["--lang", "en", "config"]), 0)
        self.assertIn("wikipedia", output.getvalue())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(bgm.main(["--lang", "en", "reactions", "--help"]), 0)
        self.assertIn("--audience", output.getvalue())
        self.assertNotIn("--观众", output.getvalue())
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            self.assertEqual(bgm.main(["--lang", "en", "lay"]), 2)
        self.assertIn("usage: python bgm.py lay", errors.getvalue())


class SourceSwitches(unittest.TestCase):
    def setUp(self):
        self.cache_dir = tempfile.mkdtemp()
        os.environ["BGM_REACTION_DIR"] = self.cache_dir
        os.environ["BGM_CACHE_DIR"] = self.cache_dir
        os.environ.pop("BGM_SOURCES", None)
        os.environ.pop("BGM_ALLOW_DOWNLOAD", None)
        i18n.set_lang("zh")

    def tearDown(self):
        for key in ("BGM_REACTION_DIR", "BGM_CACHE_DIR", "BGM_SOURCES", "BGM_LANG"):
            os.environ.pop(key, None)
        i18n.set_lang(None)

    def test_wikipedia_is_the_only_enabled_source_by_default(self):
        import config
        self.assertEqual(config.get_config(key="sources"), ["wikipedia"])
        self.assertFalse(config.get_config(key="allow_download"))
        self.assertTrue(config.is_source_enabled(source="wikipedia"))
        self.assertFalse(config.is_source_enabled(source="netease"))
        os.environ["BGM_SOURCES"] = "wikipedia,youtube"
        self.assertIn("youtube", config.get_config(key="sources"))
        os.environ["BGM_SOURCES"] = "all"
        self.assertEqual(config.get_config(key="sources"), ["all"])
        os.environ["BGM_SOURCES"] = "wikipedia, netease"
        self.assertEqual(config.get_config(key="sources"), ["wikipedia", "netease"])

    def test_disabled_sources_are_not_fetched_or_cached_as_missing(self):
        import reactions
        def forbidden(*args, **kwargs):
            raise AssertionError("A disabled source was accessed")
        original_netease, original_bilibili, original_wikipedia = reactions.read_netease_comments, reactions.read_bilibili_videos, reactions.read_wikipedia_data
        reactions.read_netease_comments = reactions.read_bilibili_videos = forbidden
        reactions.read_wikipedia_data = lambda title, artist, language: {"retrieved_item": "test entry", "language": language}
        try:
            result = reactions.fetch_reactions(title="test song", artist="test artist", audience="Chinese")
        finally:
            reactions.read_netease_comments, reactions.read_bilibili_videos, reactions.read_wikipedia_data = original_netease, original_bilibili, original_wikipedia
        self.assertEqual(result["netease"]["status"], "source_off")
        self.assertIn("netease", result["netease"]["source_off"])
        self.assertTrue(all(item["status"] == "source_off" for item in result["bilibili"]))
        self.assertEqual(result["wikipedia"]["language"], "zh")
        cache_path = reactions.get_legacy_cache_path(title="test song", artist="test artist", audience="Chinese")
        cached = i18n.load_path(cache_path)
        self.assertIn("wikipedia", cached)
        self.assertNotIn("netease", cached)
        self.assertNotIn("bilibili", cached)

    def test_chinese_audience_does_not_read_wikipedia_when_netease_is_enabled(self):
        import reactions
        os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili"
        original_netease, original_bilibili, original_wikipedia = reactions.read_netease_comments, reactions.read_bilibili_videos, reactions.read_wikipedia_data
        reactions.read_netease_comments = lambda *args, **kwargs: {"retrieved_item": "x", "top_comments": []}
        reactions.read_bilibili_videos = lambda query, *args, **kwargs: {"search_query": query, "results": []}
        reactions.read_wikipedia_data = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("Unexpected Wikipedia read"))
        try:
            result = reactions.fetch_reactions(title="second test song", artist="test artist", audience="Chinese")
        finally:
            reactions.read_netease_comments, reactions.read_bilibili_videos, reactions.read_wikipedia_data = original_netease, original_bilibili, original_wikipedia
        self.assertNotIn("wikipedia", result)

    def test_fetch_does_not_search_or_download_by_default(self):
        import fetch
        original_search = fetch.search_tracks
        fetch.search_tracks = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("Search ran while YouTube was disabled"))
        try:
            result = fetch.fetch_audio(title="test song", artist="test artist")
        finally:
            fetch.search_tracks = original_search
        self.assertEqual(result["status"], "source_off")
        self.assertIn("youtube", result["cause"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
