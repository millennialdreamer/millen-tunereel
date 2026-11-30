"""Offline regression tests with HTTP, yt-dlp, and sleep intercepted by test doubles."""

import io
import json
import os
import runpy
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import ExitStack, redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import i18n
from i18n import t
import reactions


# These serialized records and names are fixtures from the Chinese cache format.
LEGACY_REGIONAL_CHARTS = "这个地区的认证和榜单"
LEGACY_NETEASE = "网易云"
LEGACY_STATUS = "状态"
LEGACY_READ = "读到"
LEGACY_TIMESTAMP = "采集时间"
LEGACY_CHINESE_RECORD = {
    "曲名": "Song",
    "作者": "Artist",
    "采集时间": None,
    "观众": "中文",
    "网易云": {"取的是": "同名翻唱", "对上了吗": "只对上一样", "热评": []},
    "B站": [{"搜的": "Song BGM", "结果": []}, {"搜的": "Song Artist", "结果": []}],
}
LEGACY_ENGLISH_RECORD = {
    "曲名": "Song",
    "作者": "Artist",
    "采集时间": None,
    "观众": "英文",
    "YouTube": {"热评没取成": "上次失败"},
    "维基": {"没有": "查无条目"},
    "梗百科": {"没有": "查无条目"},
}
LEGACY_ENGLISH_FILE = "song__artist__英文.json"
ENGLISH_CACHE_PATTERN = r"^song__artist__英文_[0-9a-f]{8}\.json$"
BAD_CACHE_EXTENSION = ".json.坏"
LONG_TITLE = "长曲名"
# Digest suffixes from the original tool for Song / Artist, in the audience order below.
LEGACY_DIGESTS = (
    "2e6bf354 37e0049d 5d8c2b07 1be2491a 453d9558 6f04b3c4 e6b2b69b 7b3dbe27 "
    "3a5dab36 fa78e9ad 47408956 4ad933d3 9e80021a bd12eb36 3551e1a7 416447f1"
).split()
LEGACY_AUDIENCES = "中文 英文 日文 韩文 西班牙文 葡萄牙文 法文 德文 俄文 印尼文 越南文 泰文 阿拉伯文 印地文 意大利文 土耳其文".split()
US_REGION = "美国"
BRAZIL_REGION = "巴西"
JAPAN_REGION = "日本"
AUDIENCE_FLAG = "--观众"
REGION_FLAG = "--地区"
OUT_FLAG = "--出"

# Match legacy console output independently of the translation under test.
ORICON_CHART_LINE = "各国榜单最高位 Oricon 第3"
HOT_100_FIRST = "Billboardhot100 第1"
UK_INDIE_SECOND = "UKindie 第2"
ORICON_THIRD = "Oricon 第3"
CANADIAN_HOT_100_FOURTH = "Billboard Canadian Hot 100 第4"
UNKNOWN_LANGUAGE_PHRASE = "这种语言程序分不出"
NO_COMMENTS_PHRASE = "没有一条"
MISMATCH_PHRASE = "这份热评别当证据，换 --叫法 加 --重读"
NO_REGIONAL_RECORDS = "这个地区没有认证和榜单记录（不等于没人认得）"

# External verification pages and API responses as received by the old parser.
HUMAN_CHECK_PAGE = "<title>人机验证</title>"
SECURITY_CHECK_PAGE = "<html><title>安全验证</title></html>"
CAPTCHA_RESPONSE = "验证码"
MELON_DETAIL_PAGE = '<div class="song_name">곡명 Song</div><a class="artist_name"><span>Artist</span></a>'
MELON_EMPTY_PAGE = "<p>검색 결과가 없습니다</p>"
BILIBILI_HOME = "<title>B站</title>"


def video_fixture(video_id="1"):
    return {"id": video_id, "title": "Song", "channel": "Artist", "duration": 180, "view_count": 1234}


def completed_process(body, stderr="", returncode=0):
    return subprocess.CompletedProcess([], returncode, json.dumps(body), stderr)


song_response = {
    "code": 200,
    "result": {"songs": [{"id": 7, "name": "Song", "ar": [{"name": "Artist"}], "dt": 180000}]},
}
comment_response = {
    "code": 200,
    "total": 1,
    "hotComments": [{"likedCount": 7, "content": "Reminds me of graduation"}],
}
no_song_response = {"code": 200, "result": {"songCount": 0}}
empty_search_response = {"code": 0, "data": {"result": []}}
missing_wikipedia_response = {"query": {"search": []}}
missing_meme_response = "<h1>Search Results</h1><p>No results found</p>"
charts_certifications_wikitext = (
    "{{Certification Table Entry|region=United States|award=Gold}}{{Certification Table Entry|region=Japan|award=Gold}}"
    "{{Single chart|Billboardhot100|1}}{{Single chart|UKindie|2}}{{Single chart|Oricon|3}}"
    "{{Single chart|Billboard Canadian Hot 100|4}}{{Single chart|Billboard Global 200|5}}"
)
wikipedia_responses = [
    {"query": {"search": [{"title": "Song"}]}},
    {"query": {"pages": {"1": {"extract": "Introduction"}}}},
    {"items": [{"views": 12}]},
    {"parse": {"wikitext": {"*": charts_certifications_wikitext}}},
]


class ReactionsTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(i18n.set_lang)
        self.addCleanup(stack.close)
        stack.enter_context(
            patch.dict(
                os.environ,
                {
                    "BGM_LANG": "zh",
                    "BGM_SOURCES": "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme",
                },
            )
        )
        i18n.set_lang("zh")
        self.directory = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(
            patch.dict(os.environ, {"BGM_REACTION_DIR": str(self.directory), "BGM_REACTION_TTL_DAYS": "180"})
        )
        self.pages, self.processes, self.urls, self.commands, self.unexpected = [], [], [], [], []
        stack.enter_context(patch.object(reactions, "_BILIBILI_OPENED", False))
        stack.enter_context(patch.object(urllib.request.OpenerDirector, "open", side_effect=self.fake_http))
        stack.enter_context(patch.object(urllib.request, "urlopen", side_effect=self.fake_http))
        stack.enter_context(patch.object(subprocess, "run", side_effect=self.fake_process))
        stack.enter_context(
            patch.object(
                socket.socket, "connect", side_effect=AssertionError(t("reactions.test_network_forbidden"))
            )
        )
        self.sleep = stack.enter_context(patch.object(reactions.time, "sleep"))

    def tearDown(self):
        self.assertEqual(self.unexpected, [], t("reactions.test_unexpected_request"))
        self.assertEqual((self.pages, self.processes), ([], []), t("reactions.test_unused_responses"))

    def fake_http(self, request, **options):
        self.urls.append(request.full_url)
        if not self.pages:
            self.unexpected.append(request.full_url)
            raise AssertionError(t("reactions.test_extra_http_request"))
        response = self.pages.pop(0)
        if isinstance(response, int):
            error = urllib.error.HTTPError(
                request.full_url, response, t("reactions.test_http_reason"), {}, io.BytesIO()
            )
            self.addCleanup(error.close)
            raise error
        if not isinstance(response, str):
            response = json.dumps(response)
        return io.BytesIO(response.encode())

    def fake_process(self, args, **options):
        self.commands.append(args)
        if not self.processes:
            self.unexpected.append(args)
            raise AssertionError(t("reactions.test_extra_downloader"))
        return self.processes.pop(0)

    def add_youtube_comments(self):
        self.processes.extend(
            [
                completed_process({"entries": [video_fixture()]}),
                completed_process({"comments": [{"like_count": 8, "text": "I love this song"}]}),
            ]
        )

    def fetch_song_reactions(self, audience="Chinese", **options):
        return reactions.fetch_reactions("Song", "Artist", audience=audience, **options)

    def cache_path(self, audience="Chinese"):
        return reactions.get_legacy_cache_path("Song", "Artist", audience)

    def cached_record(self, audience="Chinese"):
        return i18n.load_path(self.cache_path(audience))

    def run_cli(self, *args):
        output = io.StringIO()
        with patch.object(sys, "argv", ["reactions.py", "Song", "Artist", *args]), redirect_stdout(output):
            try:
                runpy.run_path(reactions.__file__, run_name="__main__")
            except SystemExit as exit_error:
                self.assertEqual(exit_error.code, 0)
        return output.getvalue()

    def test_language_aliases_and_cache_identity(self):
        for code, language, legacy_name, digest in zip(
            "zh en ja ko es pt fr de ru id vi th ar hi it tr".split(),
            "Chinese English Japanese Korean Spanish Portuguese French German Russian Indonesian Vietnamese Thai Arabic Hindi Italian Turkish".split(),
            LEGACY_AUDIENCES,
            LEGACY_DIGESTS,
        ):
            self.assertEqual(reactions._normalize_audience(code), language)
            self.assertEqual(reactions._normalize_audience(legacy_name), language)
            self.assertEqual(reactions._normalize_audience(language.lower()), language)
            prefix = "song__artist" if code == "zh" else f"song__artist__{legacy_name}"
            self.assertEqual(self.cache_path(language).name, f"{prefix}_{digest}.json")
            self.assertEqual(self.cache_path(legacy_name), self.cache_path(language))
            self.assertEqual(self.cache_path(code), self.cache_path(language))
        self.assertRegex(self.cache_path("en").name, ENGLISH_CACHE_PATTERN)
        name = LONG_TITLE * 90
        self.assertNotEqual(reactions.get_legacy_cache_path(name, "a"), reactions.get_legacy_cache_path(name, "b"))
        self.assertNotEqual(
            reactions.get_legacy_cache_path(name, "a", "en"), reactions.get_legacy_cache_path(name, "a", "ja")
        )
        self.assertNotEqual(reactions.get_legacy_cache_path("a/b"), reactions.get_legacy_cache_path("ab"))
        with self.assertRaises(ValueError):
            self.fetch_song_reactions("en.example/path")

    def test_english_reactions_and_regional_cache(self):
        self.add_youtube_comments()
        self.pages.extend([*wikipedia_responses, missing_meme_response])
        original = self.fetch_song_reactions("en", region=US_REGION)
        self.assertEqual(original["audience"], "English")
        self.assertEqual(original["youtube"]["top_comments"][0]["body_text"], "I love this song")
        self.assertEqual(
            original["regional_charts_certifications"],
            {
                "sales_certifications_by_country": ["United States Gold"],
                "peak_chart_positions_by_country": [HOT_100_FIRST],
            },
        )
        for region, expected in [
            ("United States", [HOT_100_FIRST]),
            ("United Kingdom", [UK_INDIE_SECOND]),
            ("Japan", [ORICON_THIRD]),
            ("Canada", [CANADIAN_HOT_100_FOURTH]),
        ]:
            cached = self.fetch_song_reactions("English", region=region)
            self.assertTrue(cached["read_from_cache"])
            self.assertEqual(cached["regional_charts_certifications"]["peak_chart_positions_by_country"], expected)
            self.assertEqual(cached["wikipedia"], original["wikipedia"])
        self.assertNotIn("regional_charts_certifications", self.fetch_song_reactions("en"))
        self.assertNotIn("regional_charts_certifications", self.cached_record("English"))
        self.assertEqual(len(list(self.directory.glob("*.json"))), 1)
        export_path = self.directory / "export.json"
        output_text = self.run_cli(AUDIENCE_FLAG, "en", REGION_FLAG, BRAZIL_REGION, OUT_FLAG, str(export_path))
        hint = NO_REGIONAL_RECORDS
        self.assertIn(hint, output_text)
        self.assertIn(
            ORICON_CHART_LINE, self.run_cli(AUDIENCE_FLAG, LEGACY_AUDIENCES[1], REGION_FLAG, JAPAN_REGION)
        )
        self.assertIn(hint, json.loads(export_path.read_text("utf-8"))[LEGACY_REGIONAL_CHARTS].values())
        for args in self.commands:
            for name in ("--retries", "--extractor-retries"):
                self.assertEqual(args[args.index(name) + 1], "0")

    def test_unknown_language_and_comments(self):
        self.add_youtube_comments()
        self.pages.extend([missing_wikipedia_response, missing_wikipedia_response])
        result = self.fetch_song_reactions("nl")
        self.assertTrue(all(url.startswith("https://nl.wikipedia.org/") for url in self.urls))
        self.assertIn(UNKNOWN_LANGUAGE_PHRASE, result["youtube"]["warnings"])
        self.assertNotIn(NO_COMMENTS_PHRASE, result["youtube"]["warnings"])
        self.assertEqual(len(result["youtube"]["top_comments_other_languages"]), 1)
        self.assertEqual(result["wikipedia"]["status"], "not_found")

    def test_japanese_and_korean_sources(self):
        for code, name, source, missing in [
            ("ja", "Japanese", "niconico", 404),
            ("ko", "Korean", "melon", MELON_EMPTY_PAGE),
        ]:
            self.processes.append(completed_process({"entries": []}))
            self.pages.extend([missing_wikipedia_response, missing_wikipedia_response, missing])
            result = self.fetch_song_reactions(code)
            self.assertEqual(result["audience"], name)
            self.assertEqual(result[source]["status"], "not_found")
            self.assertEqual(result["wikipedia"]["language"], code)
            self.assertTrue(self.fetch_song_reactions(name)["read_from_cache"])

    def test_total_failure_does_not_cache(self):
        self.pages.extend([{"code": 301}, HUMAN_CHECK_PAGE])
        result = self.fetch_song_reactions()
        self.assertEqual(result["netease"]["status"], "fetch_failed")
        self.assertEqual([item["status"] for item in result["bilibili"]], ["fetch_failed", "fetch_failed"])
        self.assertFalse(self.cache_path().exists())

    def test_chinese_routes_and_independent_second_search(self):
        self.pages.extend(
            [song_response, comment_response, BILIBILI_HOME, empty_search_response, {"code": 0, "data": {}}]
        )
        response = self.fetch_song_reactions("zh")
        self.assertEqual(response["netease"]["status"], "read")
        self.assertEqual(response["netease"]["original_duration_s"], 180)
        self.assertEqual([item["status"] for item in response["bilibili"]], ["not_found", "fetch_failed"])
        self.assertTrue(all(item["collected_at"] for item in response["bilibili"]))
        self.assertEqual(len(self.cached_record()["bilibili"]), 1)
        self.pages.append(empty_search_response)
        second = self.fetch_song_reactions("Chinese")
        self.assertIn("keyword=Song+Artist", self.urls[-1])
        self.assertEqual(second["bilibili"][1]["status"], "not_found")
        self.assertEqual(response["netease"], second["netease"])
        self.assertTrue(self.fetch_song_reactions("zh")["read_from_cache"])
        self.assertTrue(all(item.args == (0.7,) for item in self.sleep.call_args_list))

    def test_first_search_failure_refetches_only_first(self):
        self.pages.extend([no_song_response, BILIBILI_HOME, {"code": -1}, empty_search_response])
        self.fetch_song_reactions()
        self.assertEqual([item["search_index"] for item in self.cached_record()["bilibili"]], [1])
        self.pages.append(empty_search_response)
        self.fetch_song_reactions()
        self.assertIn("keyword=Song+BGM", self.urls[-1])

    def test_concurrent_requests_fetch_once(self):
        barrier = Barrier(2)

        def query(audience):
            barrier.wait(5)
            return self.fetch_song_reactions(audience)

        self.pages.extend([no_song_response, BILIBILI_HOME, empty_search_response, empty_search_response])
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(query, ["zh", LEGACY_AUDIENCES[0]]))
        self.assertEqual(sum(bool(item.get("read_from_cache")) for item in result), 1)
        self.assertEqual(len(self.cached_record()["bilibili"]), 2)

    def test_netease_api_codes_and_shapes(self):
        for response in (
            [{"code": 301, "result": {"songs": []}}],
            [{"code": 200, "result": {}}],
            [song_response, {"code": 403, "total": 0, "hotComments": []}],
            [song_response, {"code": 200, "total": 0}],
            [song_response, {"code": 200, "total": 1, "hotComments": [{}]}],
            [{"code": 200, "result": {"songs": [], "songCount": 2}}],
        ):
            self.pages.extend(response)
            result = reactions.read_netease_comments("Song")
            self.assertEqual(result["status"], "fetch_failed")
            self.assertNotIn("not_found", result)
        self.pages.append(no_song_response)
        self.assertEqual(reactions.read_netease_comments("Song")["status"], "not_found")

    def test_bilibili_block_stops_and_recovers(self):
        for index, block in enumerate((403, 429, SECURITY_CHECK_PAGE, {"code": -412, "message": CAPTCHA_RESPONSE})):
            with self.subTest(block=block):
                reactions._BILIBILI_OPENED = False
                self.pages.extend([no_song_response, BILIBILI_HOME, block])
                result = reactions.fetch_reactions(str(index))
                self.assertEqual([item["status"] for item in result["bilibili"]], ["fetch_failed"] * 2)
                self.assertIn(t("reactions.stop_marker"), result["bilibili"][1]["fetch_failed"])
                self.pages.extend([empty_search_response, empty_search_response])
                self.assertEqual(reactions.fetch_reactions(str(index))["bilibili"][1]["status"], "not_found")

    def test_youtube_candidate_errors_and_no_comments(self):
        for response in (
            [completed_process({})],
            [completed_process({"entries": [{}]})],
            [completed_process({"entries": []}, "failed", 1)],
            [completed_process({"entries": []}, "WARNING: incomplete data")],
            [completed_process({"entries": [video_fixture()]}), completed_process({})],
            [
                completed_process({"entries": [video_fixture()]}),
                completed_process({"comment_count": 9, "comments": []}),
            ],
            [
                completed_process({"entries": [video_fixture()]}),
                completed_process({"comments": []}, "WARNING: unable to download API page"),
            ],
            [
                completed_process({"entries": [video_fixture(), video_fixture("2")]}),
                completed_process({}, t("reactions.test_network_failure"), 1),
                completed_process({"comments": []}),
            ],
        ):
            self.processes.extend(response)
            self.assertEqual(reactions.read_youtube_reactions("Song")["status"], "fetch_failed")
        for response in (
            [completed_process({"entries": []})],
            [completed_process({"entries": [video_fixture()]}), completed_process({"comment_count": 0})],
            [
                completed_process({"entries": [video_fixture()]}),
                completed_process({"id": "1"}, "Comments are turned off"),
            ],
        ):
            self.processes.extend(response)
            self.assertEqual(reactions.read_youtube_reactions("Song")["status"], "not_found")

    def test_youtube_block_does_not_try_another_video(self):
        for reason in ("HTTP Error 403", "HTTP Error 429", "Sign in to confirm you’re not a bot"):
            self.processes.extend(
                [
                    completed_process({"entries": [video_fixture(), video_fixture("2")]}),
                    completed_process({"comments": []}, reason),
                ]
            )
            self.assertEqual(reactions.read_youtube_reactions("Song")["status"], "fetch_failed")

    def test_wikipedia_failure_refetches_only_wikipedia(self):
        self.add_youtube_comments()
        self.pages.extend([*wikipedia_responses[:2], 429, missing_meme_response])
        response = self.fetch_song_reactions("en")
        self.assertEqual(response["wikipedia"]["status"], "fetch_failed")
        self.assertIn("pageviews_fetch_failed", response["wikipedia"])
        self.assertNotIn("wikipedia", self.cached_record("en"))
        self.pages.extend(wikipedia_responses)
        second = self.fetch_song_reactions("English")
        self.assertEqual(second["wikipedia"]["pageviews_12_months"], 12)
        self.assertEqual(second["youtube"], response["youtube"])
        self.assertEqual(second["knowyourmeme"]["status"], "not_found")
        self.assertTrue(self.fetch_song_reactions("en")["read_from_cache"])

    def test_wikipedia_errors_and_verification_pages(self):
        for response in (
            [{"error": {"code": "ratelimited"}}],
            [{"query": {}}],
            [{"query": {"search": {}}}],
            [*wikipedia_responses[:2], "<title>captcha</title>"],
            [*wikipedia_responses[:2], {}, wikipedia_responses[3]],
            [*wikipedia_responses[:3], {"parse": {}}],
        ):
            self.pages.extend(response)
            self.assertEqual(reactions.read_wikipedia_data("Song")["status"], "fetch_failed")

    def test_page_verification_and_empty_results(self):
        for fetcher, empty in [
            (reactions.read_melon_comments, MELON_EMPTY_PAGE),
            (reactions.read_niconico_entry, 404),
            (reactions.read_knowyourmeme_entry, missing_meme_response),
        ]:
            for page in (403, 429, "<h1>Verify you are human</h1>", "<div>Updated page</div>"):
                self.pages.append(page)
                self.assertEqual(fetcher("Song")["status"], "fetch_failed")
            self.pages.append(empty)
            self.assertEqual(fetcher("Song")["status"], "not_found")

    def test_page_details_and_comment_shapes(self):
        search_html = "<a onclick=\"goSongDetail('7')\">Song</a>"
        detail_html = MELON_DETAIL_PAGE
        for tail in (
            ["<title>New page</title>"],
            [detail_html, {"result": {}}],
            [detail_html, {"code": 500, "result": {"cmtList": [], "pageInfo": {"totalCnt": 0}}}],
            [detail_html, {"status": {"code": 429}, "result": {"cmtList": [], "pageInfo": {"totalCnt": 0}}}],
        ):
            self.pages.extend([search_html, *tail])
            self.assertEqual(reactions.read_melon_comments("Song")["status"], "fetch_failed")
        self.pages.extend(
            [
                search_html,
                detail_html,
                {"result": {"cmtList": [{"cmtInfo": {"cmtCont": "A comment"}}], "pageInfo": {"totalCnt": 1}}},
            ]
        )
        self.assertEqual(reactions.read_melon_comments("Song")["top_comments"][0]["body_text"], "A comment")
        self.pages.extend(['<a href="/memes/song">Song</a>', "<title>Song</title>"])
        self.assertEqual(reactions.read_knowyourmeme_entry("Song")["status"], "fetch_failed")
        self.pages.append('<title>Song</title><div id="article">Short article body</div><div id="bbs"></div>')
        self.assertEqual(reactions.read_niconico_entry("Song")["body_text"], "Short article body")

    def test_legacy_cache_time_and_mismatch_warning(self):
        collected_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        record = {**LEGACY_CHINESE_RECORD, LEGACY_TIMESTAMP: collected_at}
        legacy_path = self.directory / "song__artist.json"
        legacy_path.write_text(json.dumps(record))
        self.assertIn(MISMATCH_PHRASE, self.run_cli(AUDIENCE_FLAG, "zh"))
        self.assertEqual(self.cached_record()["netease"]["collected_at"], collected_at)
        self.assertFalse(legacy_path.exists())
        foreign_legacy = {**LEGACY_ENGLISH_RECORD, LEGACY_TIMESTAMP: collected_at}
        (self.directory / LEGACY_ENGLISH_FILE).write_text(json.dumps(foreign_legacy))
        self.add_youtube_comments()
        result = self.fetch_song_reactions("en")
        self.assertEqual(result["youtube"]["status"], "read")
        self.assertEqual(result["wikipedia"]["collected_at"], collected_at)

    def test_new_cache_precedence_and_collision_rejection(self):
        self.pages.extend([no_song_response, BILIBILI_HOME, empty_search_response, empty_search_response])
        self.fetch_song_reactions()
        legacy_path = self.directory / "song__artist.json"
        legacy_path.write_text(t("reactions.test_legacy_precedence"))
        self.assertTrue(self.fetch_song_reactions()["read_from_cache"])
        self.assertTrue(legacy_path.exists())
        self.cache_path().unlink()
        legacy_path.write_text(
            json.dumps({"title": "So/ng", "author": "Artist", "netease": {"retrieved_item": "Another song"}})
        )
        self.pages.extend([no_song_response, empty_search_response, empty_search_response])
        self.assertEqual(self.fetch_song_reactions()["netease"]["status"], "not_found")
        self.assertTrue(legacy_path.exists())

    def test_stale_cache_failure_and_refresh(self):
        self.pages.extend(
            [song_response, comment_response, BILIBILI_HOME, empty_search_response, empty_search_response]
        )
        self.fetch_song_reactions()
        record = self.cached_record()
        original_time = (datetime.now() - timedelta(days=3)).isoformat()
        record["netease"]["collected_at"] = original_time
        self.cache_path().write_text(json.dumps(record))
        with patch.dict(os.environ, {"BGM_REACTION_TTL_DAYS": "2"}):
            self.pages.append(403)
            item = self.fetch_song_reactions()["netease"]
            self.assertTrue(item["stale"])
            self.assertEqual(item["collected_at"], original_time)
            self.assertEqual(item["top_comments"], record["netease"]["top_comments"])
            self.assertNotIn("refresh_failure_reason", self.cached_record()["netease"])
            self.pages.append(no_song_response)
            self.assertNotIn("stale", self.fetch_song_reactions()["netease"])
        self.pages.extend([song_response, comment_response, empty_search_response, empty_search_response])
        result = reactions.fetch_reactions("Song", "Artist", "Nickname", True, "Chinese")
        self.assertEqual(result["netease"]["search_query"], "Nickname Artist")
        self.assertEqual(result["bilibili"][0]["search_query"], "Nickname BGM")

    def test_corrupt_cache_quarantine_and_atomic_write(self):
        cache_path = self.cache_path()
        for original_bytes in (b"{broken", b"\xff"):
            cache_path.write_bytes(original_bytes)
            reactions._BILIBILI_OPENED = False
            self.pages.extend([no_song_response, BILIBILI_HOME, empty_search_response, empty_search_response])
            self.assertEqual(self.fetch_song_reactions()["netease"]["status"], "not_found")
            self.assertEqual(cache_path.with_suffix(BAD_CACHE_EXTENSION).read_bytes(), original_bytes)
        original_bytes = cache_path.read_bytes()

        def interrupt(temporary_path, destination):
            self.assertEqual(Path(temporary_path).parent, cache_path.parent)
            self.assertEqual(Path(destination), cache_path)
            self.assertEqual(
                json.loads(Path(temporary_path).read_text("utf-8"))[LEGACY_NETEASE][LEGACY_STATUS], LEGACY_READ
            )
            raise OSError(t("reactions.test_replace_interrupted"))

        with (
            patch.object(os, "replace", side_effect=interrupt),
            self.assertRaisesRegex(OSError, t("reactions.test_replace_interrupted")),
        ):
            self.pages.extend([song_response, comment_response, empty_search_response, empty_search_response])
            self.fetch_song_reactions(refresh=True)
        self.assertEqual(cache_path.read_bytes(), original_bytes)
        self.assertEqual(
            {item for item in self.directory.iterdir() if item.is_file()},
            {cache_path, cache_path.with_suffix(BAD_CACHE_EXTENSION)},
        )


def load_tests(loader, tests, pattern):
    loader.testMethodPrefix = "test_"
    return loader.loadTestsFromTestCase(ReactionsTests)


if __name__ == "__main__":
    unittest.main(verbosity=2)
