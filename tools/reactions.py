"""Read what a video's audience associates with a candidate song and how people use it.
For recognition-first selection, read each candidate before choosing (SKILL, step 3).

The audience determines where to look. For Chinese viewers, NetEase top comments describe
listeners' memories, the comment total measures participation, and the original duration
feeds fetch.py --original-duration. Bilibili titles, tags and views for "title BGM" and
"title artist" show how others have used it. For English, Japanese, Korean and other
audiences, read top comments on the most-viewed matching YouTube video and the lead and
usage sections on the audience's Wikipedia. Allow one or two minutes per song. On 11-30,
six concurrent songs all timed out on YouTube and Wikipedia returned 429.

Read only public pages for the named song, without signing in or surveying trends.
Wait 0.7 seconds between NetEase and Bilibili requests, and one second for Wikipedia
and other websites. Cache each source separately and reread missing or expired results.
Allow zero retries per request and stop reading that source on 403, 429 or verification.
The cache records previous reads. Song selection is open to any source.

Usage: python reactions.py "title" "artist" [--audience language] [--region country]
       [--aka "local nickname"] [--out result.json] [--refresh]

For Chinese audiences, check NetEase even for foreign songs. Of 114 foreign songs tested,
38 yielded little there: classical works, film themes scattered across hundreds of
recordings, and meme songs known locally by a nickname (Frolic, the Curb Your Enthusiasm
theme). For these, search the local nickname with --aka and rely mainly on Bilibili.
Literal title and artist matching can miss translations. Inspect the selected recording.
When NetEase lacks rights to an artist such as Jay Chou, covers and empty entries provide
little comment evidence. Breakup stories and jokes say little about shared associations.
Discard Bilibili results for different songs with the same title. Plays and comments show
that people listened, but cannot measure how many viewers would recognise the song.
"""

import sys, re, json, time, argparse, urllib.parse, urllib.request, urllib.error, http.cookiejar
import hashlib, os, tempfile
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from pathlib import Path
from config import VERSION, get_config, ensure_configured_directory, is_source_enabled
import i18n
from i18n import t, tprint as print

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
HTTP_OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
_BILIBILI_OPENED = False

# Historical command-line and cache names are fixed protocol strings in every locale.
AKA_OPTION = "--叫法"
OUT_OPTION = "--出"
REFRESH_OPTION = "--重读"
AUDIENCE_OPTION = "--观众"
REGION_OPTION = "--地区"
BAD_CACHE_SUFFIX = ".坏"
CACHE_LOCK_DIRECTORY = ".锁"

# Match verification responses, titles, scripts and article markers published by external sites.
BLOCKED_RESPONSE_PATTERN = (
    r"(?i)(?:HTTP(?: Error)?|code|status)\s*[:=]?\s*(?:403|429)\b|"
    r"\b(?:403 Forbidden|429 Too Many Requests)\b|captcha|验证码|安全验证|人机验证|验证页|访问验证|"
    r"too many requests|ratelimited|access denied|请求被拦截|checking your browser|verify (?:that )?you are human|"
    r"confirm you.{0,8}not a bot|just a moment\s*\.{2,}|cf-chl-|challenge-platform"
)
VERSION_PATTERN = r"live|现场|伴奏|instrumental|remix|cover|翻自|demo|dj"
HANGUL_PATTERN = r"[가-힣]"
MELON_EMPTY_RESULTS_PATTERN = r"검색\s*결과가\s*없습니다"
MELON_TITLE_PREFIX = "곡명"
KANA_PATTERN = r"[ぁ-んァ-ヶ]"
HAN_PATTERN = r"[一-龥]"
NICONICO_NO_ENTRY_PATTERN = r"(?:まだ記事が作成されていません|この記事は存在しません)"
NICONICO_FORUM = "掲示板 "
NICONICO_DEFINITION = "とは、"
SEARCH_PUNCTUATION = r"[\s\-_'\"“”‘’·・,，.。!！?？()（）\[\]【】《》]+"
TITLE_PARENS_PATTERN = r"[（(].*?[）)]"
FULLWIDTH_SLASH = "／"
ALIAS_SEPARATORS = r"[／/；;|]"
ARTIST_SEPARATORS = r"[/、,，&\s]+"

WIKIPEDIA_USAGE_SECTIONS = [
    "popular culture",
    "in media",
    "in film",
    "in television",
    "legacy",
    "usage",
    "use in",
    "uses",
    "cultural impact",
    "大衆文化",
    "使用",
    "タイアップ",
    "影響",
    "대중문화",
    "사용",
    "영향",
    "流行文化",
    "影响",
    "cultura popular",
    "culture populaire",
    "rezeption",
    "verwendung",
]

# These country spellings and chart abbreviations occur in user input and Wikipedia records.
REGION_ALIASES = {
    "美国": ("United States", "United States of America", "USA", "US", "RIAA"),
    "英国": ("United Kingdom", "UK", "Britain", "BPI", "Official Charts"),
    "日本": ("Japan", "Oricon", "RIAJ"),
    "德国": ("Germany", "GfK", "BVMI"),
    "巴西": ("Brazil", "Brasil", "Pro-Música Brasil"),
    "墨西哥": ("Mexico", "México", "AMPROFON"),
    "印度": ("India", "IMI"),
    "加拿大": ("Canada", "Canadian", "Music Canada"),
    "澳大利亚": ("Australia", "ARIA"),
    "新西兰": ("New Zealand", "RMNZ"),
    "法国": ("France", "SNEP"),
    "意大利": ("Italy", "FIMI"),
    "西班牙": ("Spain", "PROMUSICAE"),
    "葡萄牙": ("Portugal", "AFP"),
    "荷兰": ("Netherlands", "Dutch", "NVPI"),
    "比利时": ("Belgium", "Ultratop"),
    "瑞士": ("Switzerland", "Swiss", "IFPI Schweiz"),
    "奥地利": ("Austria", "Ö3"),
    "瑞典": ("Sweden", "Sverigetopplistan"),
    "挪威": ("Norway", "VG-lista"),
    "丹麦": ("Denmark", "Hitlisten"),
    "芬兰": ("Finland",),
    "爱尔兰": ("Ireland", "Irish", "IRMA"),
    "韩国": ("South Korea", "Gaon", "Circle Chart"),
    "中国": ("China",),
    "阿根廷": ("Argentina", "CAPIF"),
}
UK_REGION = "英国"
US_REGION = "美国"


def _current_timestamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _get_status(result):
    if any(key.endswith("fetch_failed") for key in result):
        return "fetch_failed"
    if "not_found" in result or "top_comments_unavailable" in result or result.get("results") == []:
        return "not_found"
    return "read"


def _with_source_status(fetcher):
    @wraps(fetcher)
    def add_status(*args, **options):
        result = fetcher(*args, **options)
        return {**result, "status": _get_status(result), "collected_at": _current_timestamp()}

    return add_status


def _require_list(data, key):
    value = data[key]
    if not isinstance(value, list):
        raise ValueError(t("reactions.expected_list", field=key))
    return value


def _is_blocked(message):
    return re.search(BLOCKED_RESPONSE_PATTERN, message)


def _check_verification_page(body):
    if body.lstrip().startswith("<") and (
        _is_blocked(_strip_html(body))
        or re.search(r'cf-chl-|challenge-platform|class=["\'][^"\']*(?:g-recaptcha|h-captcha)', body)
    ):
        raise ValueError(t("reactions.verification_page"))


def _check_api_code(data, expected_code):
    if data.get("code") != expected_code:
        raise ValueError(
            t("reactions.api_code", code=str(data.get("code")), detail=data.get("message") or data.get("msg", ""))
        )


def read_page_json(url, ref):
    time.sleep(0.7)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref})
    with HTTP_OPENER.open(req, timeout=25) as response:
        body = response.read().decode("utf-8", "replace")
        _check_verification_page(body)
        if body.lstrip().startswith("<"):
            raise ValueError(t("reactions.json_returned_html"))
        return json.loads(body)


def normalize_search_text(s):
    return re.sub(SEARCH_PUNCTUATION, "", (s or "").lower())


@_with_source_status
def read_netease_comments(title, artist="", aliases="", comment_limit=15):
    output = {"search_query": f"{aliases or title} {artist}".strip()}
    try:
        data = read_page_json(
            "https://music.163.com/api/cloudsearch/pc?"
            + urllib.parse.urlencode({"s": output["search_query"], "type": 1, "limit": 8}),
            "https://music.163.com/",
        )
        _check_api_code(data, 200)
        result = data["result"]
        songs = (
            [] if result.get("songs") is None and result.get("songCount") == 0 else _require_list(result, "songs")
        )
        if not songs and result.get("songCount", 0) > 0:
            raise ValueError(t("reactions.netease_missing_songs"))
        if not songs:
            output["not_found"] = t("reactions.netease_no_results")
            return output
        output["top_song_search_results"] = [
            {
                "id": song["id"],
                "song_name": song["name"],
                "artist": [performer["name"] for performer in song.get("ar", [])],
                "time_s": song.get("dt", 0) // 1000,
            }
            for song in songs
        ]
        title_aliases = [
            normalize_search_text(re.sub(TITLE_PARENS_PATTERN, "", alias))
            for alias in re.split(ALIAS_SEPARATORS, f"{title}{FULLWIDTH_SLASH}{aliases}")
            if alias.strip()
        ]

        # Rank title and artist matches first and penalize live, instrumental, and cover versions.
        def similarity(song):
            name = (
                normalize_search_text(song["name"])
                + "|"
                + normalize_search_text(" ".join(song.get("alia") or []) + " ".join(song.get("tns") or []))
            )
            artists = normalize_search_text("".join(performer["name"] for performer in song.get("ar", [])))
            score = (
                3
                if any(
                    alias and (alias in name or normalize_search_text(song["name"]) in alias)
                    for alias in title_aliases
                )
                else 0
            ) + (
                3
                if artist
                and any(
                    normalize_search_text(alias) and normalize_search_text(alias) in artists
                    for alias in re.split(ARTIST_SEPARATORS, artist)
                    if len(alias) > 1
                )
                else 0
            )
            if re.search(VERSION_PATTERN, song["name"].lower()):
                score -= 2
            return -score

        song = sorted(songs, key=similarity)[0]
        output["retrieved_item"] = t(
            "reactions.netease_selected",
            title=song["name"],
            artists="/".join(performer["name"] for performer in song.get("ar", [])),
            song_id=str(song["id"]),
            seconds=str(song.get("dt", 0) // 1000),
        )
        output["identity_match"] = (
            t("reactions.title_artist_match")
            if similarity(song) <= -6
            else (
                t("reactions.title_or_artist_match")
                if similarity(song) <= -3
                else t("reactions.title_artist_mismatch")
            )
        )
        output["original_duration_s"] = song.get("dt", 0) // 1000
        comment = read_page_json(
            f"https://music.163.com/api/v1/resource/comments/R_SO_4_{song['id']}?limit=20&offset=0",
            "https://music.163.com/",
        )
        _check_api_code(comment, 200)
        if not isinstance(comment["total"], int):
            raise ValueError(t("reactions.netease_comment_total"))
        output["comment_total"] = comment["total"]
        output["top_comments"] = [
            {"likes": item.get("likedCount"), "body_text": item["content"].replace("\n", " ")[:260]}
            for item in _require_list(comment, "hotComments")[:comment_limit]
        ]
    except Exception as error:
        output["fetch_failed"] = t("reactions.fetch_retry", error_type=type(error).__name__, detail=error)
    return output


@_with_source_status
def read_bilibili_videos(query, limit=12):
    global _BILIBILI_OPENED
    try:
        if not _BILIBILI_OPENED:
            time.sleep(0.7)
            with HTTP_OPENER.open(
                urllib.request.Request("https://www.bilibili.com/", headers={"User-Agent": UA}), timeout=20
            ) as page:
                _check_verification_page(page.read().decode("utf-8", "replace"))
            _BILIBILI_OPENED = True
        data = read_page_json(
            "https://api.bilibili.com/x/web-interface/search/type?"
            + urllib.parse.urlencode({"search_type": "video", "keyword": query, "page": 1}),
            "https://www.bilibili.com/",
        )
        _check_api_code(data, 0)
        page = data["data"]
        result = [] if page.get("result") is None and page.get("numResults") == 0 else _require_list(page, "result")
        if not result and page.get("numResults", 0) > 0:
            raise ValueError(t("reactions.bilibili_missing_videos"))
        return {
            "search_query": query,
            "results": [
                {
                    "play_count": video.get("play"),
                    "search_result_title": re.sub("<.*?>", "", video["title"]),
                    "tags": video.get("tag", "")[:100],
                    "date": time.strftime("%Y-%m", time.localtime(video.get("pubdate", 0))),
                }
                for video in result[:limit]
            ],
        }
    except Exception as error:
        return {
            "search_query": query,
            "fetch_failed": t("reactions.bilibili_fetch_error", error_type=type(error).__name__, detail=error),
        }


WIKIPEDIA_LANGUAGES = {
    "English": "en",
    "Japanese": "ja",
    "Korean": "ko",
    "Spanish": "es",
    "Portuguese": "pt",
    "French": "fr",
    "German": "de",
    "Russian": "ru",
    "Indonesian": "id",
    "Vietnamese": "vi",
    "Thai": "th",
    "Arabic": "ar",
    "Hindi": "hi",
    "Chinese": "zh",
    "Italian": "it",
    "Turkish": "tr",
}
LANGUAGE_CODE_TO_AUDIENCE = {language_code: name for name, language_code in WIKIPEDIA_LANGUAGES.items()}
UNCLASSIFIABLE_AUDIENCE_NOTE = t("reactions.unknown_comment_language")


def _normalize_audience(audience):
    name = audience.strip()
    # The language names are also keys of the per-language comment counts.
    catalog = i18n.catalog()
    legacy_language = catalog["values_back"].get(name, catalog["keys_back"].get(name))
    if legacy_language in WIKIPEDIA_LANGUAGES:
        return legacy_language
    lowered = name.lower()
    for language in WIKIPEDIA_LANGUAGES:
        if lowered == language.lower():
            return language
    if not re.fullmatch(r"[a-z]{2,12}(?:-[a-z0-9]{1,12})*", lowered) or len(lowered) > 63:
        raise ValueError(t("reactions.invalid_audience"))
    return LANGUAGE_CODE_TO_AUDIENCE.get(lowered, lowered)


def detect_comment_language(s):
    """Roughly detect a comment language from its script, then common words for Latin text. Return other if unclear."""
    if re.search(KANA_PATTERN, s):
        return "Japanese"
    if re.search(HANGUL_PATTERN, s):
        return "Korean"
    if re.search(HAN_PATTERN, s):
        return "Chinese"
    if re.search(r"[а-яА-ЯёЁ]", s):
        return "Russian"
    if re.search(r"[؀-ۿ]", s):
        return "Arabic"
    if re.search(r"[ก-๙]", s):
        return "Thai"
    if re.search(r"[ऀ-ॿ]", s):
        return "Hindi"
    if re.search(r"[ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", s.lower()):
        return "Vietnamese"
    words = re.findall(r"[a-zà-ÿ']+", s.lower())
    word_tables = {
        "English": "the and this is of to it was my that you in for when who song i's with are have not just but from they what",
        "Spanish": "el la que de es una esta los canción mi en por muy pero cuando las del con para como más yo",
        "Portuguese": "que não uma essa música meu muito você isso com mais quando é do da em para os eu um",
        "French": "le la les est une cette chanson je et que pas pour dans avec qui ce c'est des du mon",
        "German": "der die das ist und ich nicht ein eine dieses lied mit für auf von zu den war wie",
        "Indonesian": "yang dan ini lagu aku di itu saya banget gak ada dari untuk dengan tidak ke sama kalau",
        "Italian": "il che di è la una questa canzone non per con mi sono più come del quando io",
        "Turkish": "bir bu ve çok şarkı için ama ben de da gibi kadar daha ne var",
    }
    score = {
        language: sum(1 for word in words if word in set(vocabulary.split()))
        for language, vocabulary in word_tables.items()
    }
    best_language = max(score, key=score.get)
    return (
        best_language if score[best_language] >= 2 or (score[best_language] == 1 and len(words) <= 4) else "other"
    )


@_with_source_status
def read_youtube_reactions(title, artist="", aliases="", audience="English", comment_limit=15):
    """Read what YouTube listeners recall, ranked by likes. Views count listeners worldwide.
    Start with the most-viewed matching video, where listeners gather. Classify mixed-language
    comments, show the target language first, and count each language. An absent audience
    language is itself evidence about who gathered under this video."""
    import subprocess
    from fetch import score_search_result, get_artist_variants

    audience = _normalize_audience(audience)
    output = {"search_query": f"{aliases or title} {artist}".strip()}
    if audience not in WIKIPEDIA_LANGUAGES:
        output["warnings"] = t("reactions.unknown_comment_language")

    def run_yt_dlp(args, timeout):
        time.sleep(0.7)
        return subprocess.run(
            [
                "yt-dlp",
                "--ignore-config",
                "--retries",
                "0",
                "--extractor-retries",
                "0",
                "--sleep-requests",
                "0.7",
                *args,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

    try:
        response = run_yt_dlp(
            [f"ytsearch8:{output['search_query']}", "--flat-playlist", "--dump-single-json", "--abort-on-error"],
            240,
        )
        if (
            response.returncode
            or _is_blocked(response.stderr)
            or re.search(r"incomplete data|unable to download|ERROR:", response.stderr, re.I)
        ):
            raise ValueError(t("reactions.youtube_search_failed", detail=response.stderr.strip()[-200:]))
        candidates = []
        for data in _require_list(json.loads(response.stdout), "entries"):
            if not data.get("title") or not (data.get("id") or data.get("webpage_url") or data.get("url")):
                raise ValueError(t("reactions.youtube_invalid_candidate"))
            score, _ = score_search_result(data, aliases or title, get_artist_variants(artist), [], ())
            candidates.append(
                {
                    "score": score,
                    "search_result_title": data.get("title"),
                    "channel_name": data.get("channel") or data.get("uploader"),
                    "duration_s": data.get("duration"),
                    "play_count": data.get("view_count"),
                    "link": data.get("webpage_url")
                    or data.get("url")
                    or ("https://www.youtube.com/watch?v=" + data.get("id", "")),
                }
            )
        if not candidates:
            output["not_found"] = t("reactions.youtube_no_results")
            return output
        candidates.sort(key=lambda item: -item["score"])
        output["top_video_search_results"] = [
            {
                "search_result_title": candidate["search_result_title"],
                "channel_name": candidate["channel_name"],
                "play_count": candidate["play_count"],
                "time_s": candidate["duration_s"],
                "match_score": candidate["score"],
            }
            for candidate in candidates[:6]
        ]
        matching_videos = [
            candidate for candidate in candidates if candidate["score"] >= max(4, candidates[0]["score"] - 3)
        ] or candidates[:1]
        comments = []
        for candidate in sorted(matching_videos, key=lambda item: -(item["play_count"] or 0))[
            :3
        ]:  # Official audio channels often disable comments. Try the next most-viewed match then.
            output["retrieved_item"] = t(
                "reactions.youtube_selected",
                title=candidate["search_result_title"],
                channel=candidate["channel_name"],
                views=str(candidate["play_count"]),
                seconds=str(candidate["duration_s"]),
            )
            output["identity_match"] = (
                t("reactions.youtube_identity_match")
                if candidate["score"] >= 9
                else t("reactions.youtube_identity_uncertain")
            )
            output["play_count"] = max(output.get("play_count") or 0, candidate["play_count"] or 0)
            output["link"] = candidate["link"]
            response = run_yt_dlp(
                [
                    "--skip-download",
                    "--write-comments",
                    "--extractor-args",
                    "youtube:max_comments=80,80,0,0;comment_sort=top",
                    "-J",
                    candidate["link"],
                ],
                400,
            )
            if _is_blocked(response.stderr):
                output["top_comments_fetch_failed"] = t(
                    "reactions.youtube_blocked", detail=response.stderr.strip()[-200:]
                )
                return output
            if response.returncode or re.search(
                r"incomplete data|unable to download|ERROR:", response.stderr, re.I
            ):
                output["top_comments_fetch_failed"] = response.stderr.strip()[-200:] or t(
                    "reactions.downloader_exit_code", code=str(response.returncode)
                )
                continue
            details = json.loads(response.stdout)
            if re.search(r"comments (?:are |have been )?(?:disabled|turned off)", response.stderr, re.I):
                continue
            if details.get("comment_count") == 0 and details.get("comments") is None:
                continue
            comments = sorted(_require_list(details, "comments"), key=lambda item: -(item.get("like_count") or 0))
            if not comments and (details.get("comment_count") or 0) > 0:
                output["top_comments_fetch_failed"] = t("reactions.youtube_empty_comment_list")
                continue
            if comments:
                output.pop("top_comments_fetch_failed", None)
                break
        if "top_comments_fetch_failed" in output:
            return output
        if not comments:
            output["top_comments_unavailable"] = t("reactions.youtube_comments_unavailable")
            return output
        comments = [
            {
                "likes": item.get("like_count"),
                "comment_language": detect_comment_language(item["text"]),
                "body_text": (item.get("text") or "").replace("\n", " ")[:260],
            }
            for item in comments
        ]
        counts = {}
        for item in comments:
            counts[item["comment_language"]] = counts.get(item["comment_language"], 0) + 1
        output["comments_read_count"] = len(comments)
        output["comment_counts_by_language"] = dict(sorted(counts.items(), key=lambda kv: -kv[1]))
        output["top_comments"] = [item for item in comments if item["comment_language"] == audience][:comment_limit]
        output["top_comments_other_languages"] = [
            item for item in comments if item["comment_language"] != audience
        ][: 6 if output["top_comments"] else comment_limit]
        if not output["top_comments"] and audience in WIKIPEDIA_LANGUAGES:
            output["warnings"] = t(
                "reactions.no_audience_comments", count=str(len(comments)), audience=i18n.display(audience)
            )
    except Exception as error:
        output["fetch_failed"] = t("reactions.youtube_retry", error_type=type(error).__name__, detail=error)
    return output


SOURCE_IDS = {
    "netease": "netease",
    "bilibili": "bilibili",
    "youtube": "youtube",
    "wikipedia": "wikipedia",
    "melon": "melon",
    "niconico": "niconico",
    "knowyourmeme": "knowyourmeme",
}
SOURCE_DISABLED_NOTE = t("reactions.source_disabled_note", source="{0}")


def get_user_agent():
    """Identify the program by name, version and user contact to Wikipedia and the lyrics service."""
    contact = get_config("contact")
    return f"millen-tunereel/{VERSION} (https://github.com/millennialdreamer/millen-tunereel{'; ' + contact if contact else ''}) python-urllib"


def _read_wikipedia(language, params, url=None):
    user_agent = (
        get_user_agent()
    )  # Wikipedia requires an honest User-Agent and may rate-limit browser impersonation.
    url = url or (
        f"https://{language}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json"})
    )
    time.sleep(1)
    with urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": user_agent}), timeout=40
    ) as response:
        body = response.read().decode("utf-8", "replace")
    _check_verification_page(body)
    if body.lstrip().startswith("<"):
        raise ValueError(t("reactions.wiki_returned_html"))
    data = json.loads(body)
    if "error" in data or "errors" in data:
        raise ValueError(t("reactions.wiki_api_error", detail=data.get("error", data.get("errors"))))
    return data


def fetch_wikipedia_pageviews(language, page_title):
    """Count human views, excluding crawlers, over 12 complete months to measure interest by language."""
    now_local = time.localtime()
    last_year, last_month = (
        (now_local.tm_year, now_local.tm_mon - 1) if now_local.tm_mon > 1 else (now_local.tm_year - 1, 12)
    )
    data = _read_wikipedia(
        language,
        {},
        f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{language}.wikipedia/all-access/user/"
        f"{urllib.parse.quote(page_title.replace(' ', '_'), safe='')}/monthly/{last_year - 1}{last_month:02d}0100/{last_year}{last_month:02d}2800",
    )
    months = _require_list(data, "items")
    if not months:
        raise ValueError(t("reactions.wiki_missing_months"))
    return sum(item["views"] for item in months[-12:])


@_with_source_status
def read_wikipedia_data(title, artist="", language="en"):
    """Read the lead and film/pop-culture uses for classical pieces, film themes and memes.
    Twelve months of views indicate interest among readers of this language. A missing article
    is informative too. English chart peaks and sales certifications measure reach by country.
    Count how many languages have an article."""
    output = {"language": language, "search_query": f"{title} {artist}".strip()}
    try:
        for search_term in dict.fromkeys([output["search_query"], title]):
            search = _read_wikipedia(
                language, {"action": "query", "list": "search", "srsearch": search_term, "srlimit": 4}
            )
            search_results = _require_list(search["query"], "search")
            if search_results:
                break
        if not search_results:
            output["not_found"] = t("reactions.wiki_no_results", language=language)
            return output
        output["found_wiki_pages"] = [item["title"] for item in search_results]
        page = sorted(
            search_results,
            key=lambda item: (
                0
                if normalize_search_text(title) in normalize_search_text(item["title"])
                or normalize_search_text(item["title"]) in normalize_search_text(title)
                else 1
            ),
        )[0]["title"]
        page_data = list(
            _read_wikipedia(
                language,
                {"action": "query", "prop": "extracts|langlinks", "explaintext": 1, "titles": page, "lllimit": 500},
            )["query"]["pages"].values()
        )[0]
        if "missing" in page_data:
            output["not_found"] = t("reactions.wiki_missing_article", language=language)
            return output
        sections = re.split(r"\n==+\s*(.+?)\s*==+\n", page_data["extract"])
        output["retrieved_item"] = page
        output["intro"] = sections[0].strip()[:700]
        if not (
            normalize_search_text(title) in normalize_search_text(page)
            or normalize_search_text(re.sub(TITLE_PARENS_PATTERN, "", page)) in normalize_search_text(title)
        ):
            output["warnings"] = t("reactions.wiki_title_mismatch")
        output["usage_sections"] = [
            {"section_heading": sections[i], "body_text": sections[i + 1].strip().replace("\n", " ")[:900]}
            for i in range(1, len(sections) - 1, 2)
            if any(term in sections[i].lower() for term in WIKIPEDIA_USAGE_SECTIONS) and sections[i + 1].strip()
        ][:4]
        links = {item["lang"]: item["*"] for item in page_data.get("langlinks", [])}
        output["wiki_language_count"] = len(links) + 1
        try:
            output["pageviews_12_months"] = fetch_wikipedia_pageviews(language, page)
        except Exception as error:
            output["pageviews_fetch_failed"] = str(error)[:80]
            if _is_blocked(str(error)) or t("reactions.stop_marker") in str(error):
                return output
        english_page = page if language == "en" else links.get("en")
        if english_page:
            try:
                if language != "en":
                    output["english_wiki_pageviews_12_months"] = fetch_wikipedia_pageviews("en", english_page)
                wikitext = _read_wikipedia(
                    "en", {"action": "parse", "page": english_page, "prop": "wikitext", "redirects": 1}
                )["parse"]["wikitext"]["*"]
                certifications = []
                for item in re.findall(r"\{\{[Cc]ertification Table Entry\|([^}]*)\}\}", wikitext):
                    data = dict(part.split("=", 1) for part in item.split("|") if "=" in part)
                    if data.get("region"):
                        certifications.append(
                            t(
                                "reactions.wiki_certification",
                                region=data["region"].strip(),
                                number=(data.get("number") or "").strip(),
                                award=(data.get("award") or "").strip(),
                            ).replace(" ×", " ")
                        )
                output["sales_certifications_by_country"] = certifications
                output["peak_chart_positions_by_country"] = [
                    t("reactions.chart_position", chart=chart.strip(), position=rank)
                    for chart, rank in re.findall(r"\{\{[Ss]ingle chart\|([^|}]+)\|(\d+)", wikitext)
                ][:30]
            except Exception as error:
                output["charts_certifications_fetch_failed"] = str(error)[:80]
    except Exception as error:
        output["fetch_failed"] = t(
            "reactions.wiki_fetch_error", error_type=type(error).__name__, detail=str(error)[:160]
        )
    return output


def _strip_html(h):
    text = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).replace("&quot;", '"').replace("&amp;", "&")


def _read_html_page(url, ref=None):
    time.sleep(1)
    with HTTP_OPENER.open(
        urllib.request.Request(url, headers={"User-Agent": UA, **({"Referer": ref} if ref else {})}), timeout=40
    ) as response:
        body = response.read().decode("utf-8", "replace")
    _check_verification_page(body)
    return body


@_with_source_status
def read_melon_comments(title, artist="", comment_limit=15):
    """Read public comments on Melon, Korea's largest music platform, without signing in.
    Likes rank listeners' recollections and the comment total measures participation.
    Korean Wikipedia sees little use, so rely mainly on Melon and search in Korean."""
    output = {"search_query": f"{title} {artist}".strip()}
    try:
        body = _read_html_page(
            "https://www.melon.com/search/song/index.htm?" + urllib.parse.urlencode({"q": output["search_query"]}),
            "https://www.melon.com/",
        )
        song_ids = list(dict.fromkeys(re.findall(r"goSongDetail\('(\d+)'\)", body)))
        if not song_ids:
            if not re.search(MELON_EMPTY_RESULTS_PATTERN, _strip_html(body)):
                raise ValueError(t("reactions.melon_search_structure"))
            output["not_found"] = t("reactions.melon_no_results")
            return output
        data = _read_html_page(
            "https://www.melon.com/song/detail.htm?songId=" + song_ids[0], "https://www.melon.com/"
        )
        name = re.search(r'<div class="song_name">(.*?)</div>', data, re.S)
        artists = re.search(r'class="artist_name"[^>]*>\s*<span[^>]*>(.*?)</span>', data, re.S)
        if not name or not artists:
            raise ValueError(t("reactions.melon_song_details"))
        output["retrieved_item"] = t(
            "reactions.melon_selected",
            title=_strip_html(name.group(1)).replace(MELON_TITLE_PREFIX, "").strip(),
            artist=_strip_html(artists.group(1)),
            song_id=song_ids[0],
        )
        response = json.loads(
            _read_html_page(
                "https://cmt.melon.com/cmt/api/api_loadPgn.json?"
                + urllib.parse.urlencode(
                    {
                        "chnlSeq": "103",
                        "contsRefValue": song_ids[0],
                        "pageNo": "1",
                        "pageSize": str(comment_limit + 5),
                        "sortType": "1",
                    }
                ),
                "https://www.melon.com/song/detail.htm?songId=" + song_ids[0],
            )
        )
        status_code = response.get("status", {})
        if isinstance(status_code, dict):
            status_code = status_code.get("code", 200)
        if "error" in response or any(
            code not in (0, 200, "0", "200") for code in (status_code, response.get("code", 200))
        ):
            raise ValueError(
                t(
                    "reactions.melon_api_error",
                    status=str(status_code),
                    code=str(response.get("code", "")),
                    detail=response.get("error", ""),
                )
            )
        comment = response["result"]
        output["message_count"] = comment["pageInfo"]["totalCnt"]
        output["top_comments"] = [
            {
                "likes": item.get("cmtInfo", {}).get("recmCnt"),
                "date": item.get("cmtInfo", {}).get("dsplyDate"),
                "body_text": _strip_html(item["cmtInfo"]["cmtCont"])[:260],
            }
            for item in _require_list(comment, "cmtList")[:comment_limit]
        ]
    except Exception as error:
        output["fetch_failed"] = t(
            "reactions.melon_fetch_error", error_type=type(error).__name__, detail=str(error)[:160]
        )
    return output


@_with_source_status
def read_niconico_entry(name):
    """Look up Japanese contributors' accounts of local memes and how a song is used.
    Foreign songs can have entries too, including Yakety Sax."""
    output = {"search_query": name}
    try:
        body = _read_html_page("https://dic.nicovideo.jp/a/" + urllib.parse.quote(name))
        if re.search(NICONICO_NO_ENTRY_PATTERN, _strip_html(body)):
            output["not_found"] = t("reactions.niconico_no_entry")
            return output
        article = re.search(r"""<[^>]+\bid=["']article["'][^>]*>(.*?)(?:<[^>]+\bid=["']bbs["']|$)""", body, re.S)
        if not article or not (item := _strip_html(article[1]).strip()):
            raise ValueError(t("reactions.niconico_article_structure"))
        index = item.find(NICONICO_FORUM)
        cutoff = (
            index + 4 if 0 < index < 4000 else max(item.find(NICONICO_DEFINITION) - 30, 0)
        )  # The article body follows the in-page table of contents; content before it is advertising.
        output["retrieved_item"] = _strip_html(re.search(r"<title>(.*?)</title>", body, re.S).group(1))[:80]
        output["body_text"] = item[cutoff : cutoff + 1100].strip()
    except urllib.error.HTTPError as page:
        output["not_found" if page.code == 404 else "fetch_failed"] = (
            t("reactions.niconico_not_found_http")
            if page.code == 404
            else t("reactions.niconico_http_error", code=str(page.code))
        )
    except Exception as error:
        output["fetch_failed"] = t(
            "reactions.niconico_fetch_error", error_type=type(error).__name__, detail=str(error)[:160]
        )
    return output


@_with_source_status
def read_knowyourmeme_entry(title):
    """Read what English-speaking meme communities use the song for. A missing entry suggests
    it is not an established meme there, though listeners may still recognise it."""
    output = {"search_query": title}
    try:
        body = _read_html_page(
            "https://knowyourmeme.com/search?"
            + urllib.parse.urlencode({"context": "entries", "sort": "relevance", "q": title})
        )
        links = list(dict.fromkeys(match for match in re.findall(r'href="(/memes/[^"/]+)"', body)))
        search_results = [
            match for match in links if normalize_search_text(title) in normalize_search_text(match.split("/")[-1])
        ]
        if not search_results:
            if not re.search(r"(?i)\bno (?:search )?results (?:were )?found\b", _strip_html(body)):
                if not links or not re.search(r"(?i)search results", _strip_html(body)):
                    raise ValueError(t("reactions.meme_search_structure"))
            output["not_found"] = t("reactions.meme_no_entry")
            return output
        page = _read_html_page("https://knowyourmeme.com" + search_results[0])
        item = _strip_html(page)
        output["retrieved_item"] = _strip_html(re.search(r"<title>(.*?)</title>", page, re.S).group(1))[:90]
        cutoff = item.find("About")
        if cutoff < 0:
            raise ValueError(t("reactions.meme_article_structure"))
        output["body_text"] = item[cutoff : cutoff + 1200].strip()
    except Exception as error:
        output["fetch_failed"] = t(
            "reactions.meme_fetch_error", error_type=type(error).__name__, detail=str(error)[:160]
        )
    return output


# Compare pageviews only with other songs in the same language; English Wikipedia has far more readers.
# These 2026-11-30 references cover the previous 12 months. The familiar and niche groups are a few dozen hand-picked examples, not validated thresholds.
PAGEVIEW_REFERENCES = {
    "en": t("reactions.pageviews_english"),
    "ja": t("reactions.pageviews_japanese"),
    "es": t("reactions.pageviews_spanish"),
    "ko": t("reactions.pageviews_korean"),
}


def _filter_wikipedia_by_region(wikipedia_result, region):
    region = region.strip().casefold()
    country = next(
        (name for name, query in REGION_ALIASES.items() if region in (name, *(item.casefold() for item in query))),
        region,
    )

    def line_belongs_to_country(line):
        # Template names include abbreviations such as UKindie and USdance, as well as Billboard Canadian Hot 100.
        text = re.sub(r"([a-z])([A-Z])", r"\1 \2", line)
        if re.search(r"billboard\s*(?:global|euro)", text, re.I):
            return ""
        template_name = re.sub(r"^billboard[ _-]*", "", line.casefold())
        for name, query in REGION_ALIASES.items():
            if any(
                re.search(r"(?<![a-z])" + re.escape(item) + r"(?![a-z])", text, re.I) for item in (name, *query)
            ):
                return name
            if any(template_name.startswith(item.casefold()) for item in query if len(item) > 2):
                return name
        if line.startswith("UK"):
            return UK_REGION
        if line.startswith("US"):
            return US_REGION
        if re.search(r"Billboard", text, re.I):
            return US_REGION
        if region and re.search(r"(?<!\w)" + re.escape(region) + r"(?!\w)", text.casefold()):
            return region
        return ""

    result = {
        key: [line for line in wikipedia_result.get(key, []) if line_belongs_to_country(line) == country]
        for key in ("sales_certifications_by_country", "peak_chart_positions_by_country")
    }
    if not any(result.values()):
        result["hint"] = t("reactions.no_regional_records")
    return result


def _legacy_audience_name(audience):
    # Prefix and digest both use the historical audience spelling in every interface.
    if audience not in WIKIPEDIA_LANGUAGES:
        return audience
    catalog = i18n.catalog()
    return catalog["values"].get(audience, catalog["keys"][audience])


def _legacy_cache_prefix(title, artist, audience):
    legacy_audience = _legacy_audience_name(audience)
    name = f"{normalize_search_text(title)}__{normalize_search_text(artist)}" + (
        "" if audience == "Chinese" else f"__{legacy_audience}"
    )
    return re.sub(r"[/\\:*?<>|]+", "", name)[:120]


def get_legacy_cache_path(title, artist="", audience="Chinese"):
    audience = _normalize_audience(audience)
    identity = json.dumps(
        [title, artist, _legacy_audience_name(audience)], ensure_ascii=False, separators=(",", ":")
    )
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:8]
    prefix = re.sub(r'[\x00-\x1f"]', "", _legacy_cache_prefix(title, artist, audience))[:48]
    return Path(ensure_configured_directory("reaction_cache")) / f"{prefix}_{digest}.json"


def _read_reaction_cache(cache_path, title, artist, audience):
    legacy_name = _legacy_cache_prefix(title, artist, audience) + ".json"
    candidates = [cache_path]
    if len(legacy_name.encode("utf-8")) <= 255 and "\0" not in legacy_name:
        candidates.append(cache_path.with_name(legacy_name))
    for file in candidates:
        try:
            record = i18n.load_path(file)
            if not isinstance(record, dict):
                raise ValueError(t("reactions.invalid_cache"))
        except FileNotFoundError:
            continue
        except (UnicodeError, ValueError):
            os.replace(file, file.with_suffix(file.suffix + BAD_CACHE_SUFFIX))
            continue
        if (
            record.get("title", title),
            record.get("author", artist),
            _normalize_audience(record.get("audience", audience)),
        ) == (title, artist, audience):
            return file, record
    return cache_path, {}


def _write_reaction_cache(cache_path, record):
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache_path.parent, delete=False) as file:
            temporary_path = file.name
            i18n.dump(record, file, ensure_ascii=False, indent=1)
        os.replace(temporary_path, cache_path)
    finally:
        if temporary_path:
            Path(temporary_path).unlink(missing_ok=True)


@contextmanager
def _reaction_cache_lock(cache_path):
    """Serialize refreshes for one song and audience so concurrent writes do not overwrite other source results."""
    lock_dir = cache_path.parent / CACHE_LOCK_DIRECTORY
    lock_dir.mkdir(exist_ok=True)
    with (lock_dir / cache_path.stem).open("a+b") as file:
        if os.name == "nt":
            import errno, msvcrt

            file.seek(0)
            while True:
                try:
                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as error:
                    if error.errno != errno.EACCES:
                        raise
                    time.sleep(0.5)
        else:
            import fcntl

            fcntl.flock(file, fcntl.LOCK_EX)
        yield  # The operating system releases the lock when the file closes.


def _is_expired(record, ttl_days):
    try:
        collected_timestamp = datetime.fromisoformat(
            record["collected_at"]
        ).timestamp()  # Accept legacy local date and time strings.
        return record.get("stale") or time.time() - collected_timestamp > ttl_days * 86400
    except (KeyError, TypeError, ValueError, OverflowError):
        return True


def fetch_reactions(title, artist="", aliases="", refresh=False, audience="Chinese", *, region=""):
    """Choose sources by audience; reuse and refresh each source independently, then optionally filter existing Wikipedia data by region."""
    audience = _normalize_audience(audience)
    cache_path = get_legacy_cache_path(title, artist, audience)
    with _reaction_cache_lock(cache_path):
        return _fetch_reaction_sources(cache_path, title, artist, aliases, refresh, audience, region)


def _fetch_reaction_sources(cache_path, title, artist, aliases, refresh, audience, region):
    original_path, old_record = _read_reaction_cache(cache_path, title, artist, audience)
    ttl_days = get_config("reaction_ttl_days")
    if old_record and not refresh:
        aliases = old_record.get("aka", aliases)
    name = aliases or title
    base_record = {
        "title": title,
        "author": artist,
        "aka": aliases,
        "audience": audience,
        "collected_at": old_record.get("collected_at"),
    }
    result, cache_record = base_record.copy(), base_record.copy()
    fetched_any = False
    stop_reason = ""

    def fetch_one(record, fetcher, *args):
        nonlocal fetched_any, stop_reason
        if not isinstance(record, dict):
            record = None
        if record:
            record = {
                **record,
                "status": record.get("status", _get_status(record)),
                "collected_at": record.get("collected_at", old_record.get("collected_at")),
            }
            if record["status"] not in ("read", "not_found"):
                record = None
        if record and not refresh and not _is_expired(record, ttl_days):
            return record
        if not is_source_enabled(current_source):
            return record or {
                "status": "source_off",
                "source_off": t("reactions.source_disabled_note", source=current_source),
            }
        fetched_any = True
        if fetcher is read_bilibili_videos and stop_reason:
            new = {"search_query": args[0], "fetch_failed": stop_reason}
        else:
            new = fetcher(*args)
        new.setdefault("status", _get_status(new))
        new.setdefault("collected_at", _current_timestamp())
        if new["status"] == "fetch_failed":
            reason = next(
                (str(value) for key, value in new.items() if key.endswith("fetch_failed")),
                t("reactions.request_failed"),
            )
            if fetcher is read_bilibili_videos and (_is_blocked(reason) or t("reactions.stop_marker") in reason):
                stop_reason = t("reactions.bilibili_stopped", reason=reason)
            if record:
                return {**record, "stale": True, "refresh_failure_reason": reason}
        return new

    def cacheable_source_record(item):
        return {key: value for key, value in item.items() if key != "refresh_failure_reason"}

    if audience == "Chinese":
        sources = [("netease", read_netease_comments, (title, artist, aliases))]
        # If Netease is disabled by default, Chinese audiences can still use the permitted Chinese Wikipedia source.
        if not is_source_enabled("netease") and is_source_enabled("wikipedia"):
            sources.append(("wikipedia", read_wikipedia_data, (name, artist, "zh")))
    else:
        sources = [
            ("youtube", read_youtube_reactions, (title, artist, aliases, audience)),
            ("wikipedia", read_wikipedia_data, (name, artist, WIKIPEDIA_LANGUAGES.get(audience, audience))),
        ]
        if audience == "Korean":
            sources.append(("melon", read_melon_comments, (name, artist)))
        if audience == "Japanese":
            sources.append(("niconico", read_niconico_entry, (name,)))
        if audience == "English":
            sources.append(("knowyourmeme", read_knowyourmeme_entry, (title,)))
    for key, fetcher, args in sources:
        current_source = SOURCE_IDS[key]
        item = fetch_one(old_record.get(key), fetcher, *args)
        if key == "youtube" and audience not in WIKIPEDIA_LANGUAGES:
            item["warnings"] = t("reactions.unknown_comment_language")
        result[key] = item
        if item["status"] in ("read", "not_found"):
            cache_record[key] = cacheable_source_record(item)
    if audience == "Chinese":
        old_search = {
            item.get("search_index", index): item
            for index, item in enumerate(old_record.get("bilibili", []))
            if isinstance(item, dict)
        }
        result["bilibili"] = []
        for index, query in enumerate((f"{name} BGM", f"{name} {artist}".strip())):
            current_source = "bilibili"
            item = fetch_one(old_search.get(index), read_bilibili_videos, query)
            item["search_index"] = index
            result["bilibili"].append(item)
            if item["status"] in ("read", "not_found"):
                cache_record.setdefault("bilibili", []).append(cacheable_source_record(item))

    if fetched_any:
        result["collected_at"] = cache_record["collected_at"] = time.strftime("%Y-%m-%d %H:%M")
    else:
        result["read_from_cache"] = True
    if cache_record.keys() - base_record.keys() and (fetched_any or original_path != cache_path):
        _write_reaction_cache(cache_path, cache_record)
        if original_path != cache_path:
            original_path.unlink(missing_ok=True)
    if region:
        result["regional_charts_certifications"] = _filter_wikipedia_by_region(result.get("wikipedia", {}), region)
    return result


if __name__ == "__main__":
    # bgm.py invokes this module with run_module and historically used English metavars.
    invocation = getattr(sys, "orig_argv", ())
    script_args = invocation[: len(invocation) - len(sys.argv) + 1]
    via_bgm = __spec__ is not None and any(Path(arg).name in ("bgm.py", "bgm") for arg in script_args)
    ap = argparse.ArgumentParser(prog="bgm.py reactions" if via_bgm else t("reactions.script_name"))
    # argparse includes the callable name in its invalid-value diagnostic.
    _normalize_audience.__name__ = t("reactions.audience_type")
    ap.add_argument("title", metavar="title")
    ap.add_argument("artist", nargs="?", default="", metavar="artist")
    ap.add_argument(
        "--aka",
        AKA_OPTION,
        metavar="AKA" if via_bgm else t("reactions.metavar_aliases"),
        dest="aliases",
        default="",
        help=t("reactions.aka_help"),
    )
    ap.add_argument(
        "--out",
        OUT_OPTION,
        metavar="OUT" if via_bgm else t("reactions.metavar_output"),
        dest="output",
        default="",
        help=t("reactions.output_help"),
    )
    ap.add_argument(
        "--refresh", REFRESH_OPTION, dest="refresh", action="store_true", help=t("reactions.refresh_help")
    )
    ap.add_argument(
        "--audience",
        AUDIENCE_OPTION,
        metavar="AUDIENCE" if via_bgm else t("reactions.metavar_audience"),
        dest="audience",
        default=i18n.default_audience(),
        type=_normalize_audience,
        help=t("reactions.audience_help"),
    )
    ap.add_argument(
        "--region",
        REGION_OPTION,
        metavar="REGION" if via_bgm else t("reactions.metavar_region"),
        dest="region",
        default="",
        help=t("reactions.region_help"),
    )
    arg = ap.parse_args()
    response = fetch_reactions(arg.title, arg.artist, arg.aliases, arg.refresh, arg.audience, region=arg.region)
    if arg.output:
        with open(arg.output, "w", encoding="utf-8") as file:
            i18n.dump(response, file, ensure_ascii=False, indent=1)
    print(
        t("reactions.cached_prefix") + response.get("collected_at", "") + t("reactions.cached_suffix")
        if response.get("read_from_cache")
        else t(
            "reactions.just_fetched",
            suffix=t("reactions.saved")
            if get_legacy_cache_path(arg.title, arg.artist, arg.audience).exists()
            else t("reactions.incomplete"),
        )
    )
    if arg.region:
        filtered = response["regional_charts_certifications"]
        print(t("reactions.region_heading", region=arg.region))
        for item, value in filtered.items():
            if value:
                print(
                    t(
                        "reactions.regional_record",
                        field=i18n.display(item),
                        records=t("reactions.list_separator").join(value) if isinstance(value, list) else value,
                    )
                )
    if i18n.lang() == "zh":
        source_labels = {name: i18n.display(name) for name in SOURCE_IDS}
    else:
        source_labels = {
            "netease": t("reactions.netease_name"),
            "bilibili": t("reactions.bilibili_name"),
            "youtube": t("reactions.youtube_name"),
            "wikipedia": t("reactions.wikipedia_name"),
            "melon": t("reactions.melon_name"),
            "niconico": t("reactions.niconico_name"),
            "knowyourmeme": t("reactions.knowyourmeme_name"),
        }
    for source_name, source_label in source_labels.items():
        if source_name not in response:
            continue
        for item in response[source_name] if source_name == "bilibili" else [response[source_name]]:
            if item.get("stale"):
                print(
                    t("reactions.stale_record", source=source_label, timestamp=item["collected_at"]),
                    item.get("refresh_failure_reason", ""),
                )
            elif item["status"] == "fetch_failed":
                print(
                    t("reactions.uncached_source", source=source_label),
                    next((value for key, value in item.items() if key.endswith("fetch_failed")), ""),
                )
            elif item["status"] == "source_off":
                print(t("reactions.disabled_source", source=source_label), item["source_off"])
    if "youtube" in response:
        youtube = response["youtube"]
        wiki = response["wikipedia"]
        print(
            t("reactions.youtube_heading"),
            youtube.get("retrieved_item")
            or youtube.get("not_found")
            or youtube.get("fetch_failed")
            or (i18n.display("source_off") if youtube.get("status") == "source_off" else None),
            t("reactions.column_separator"),
            youtube.get("identity_match", ""),
            youtube.get("top_comments_fetch_failed", ""),
            youtube.get("top_comments_unavailable", ""),
        )
        if youtube.get("comment_counts_by_language"):
            print(
                t("reactions.language_counts", count=str(youtube.get("comments_read_count"))),
                {
                    i18n.display(language): count
                    for language, count in youtube["comment_counts_by_language"].items()
                },
            )
        if youtube.get("warnings"):
            print(t("reactions.youtube_warning", warning=youtube["warnings"]))
        for comment in youtube.get("top_comments", []):
            print(t("reactions.top_comment", likes=f"{str(comment['likes']):>7}", text=comment["body_text"][:130]))
        for comment in youtube.get("top_comments_other_languages", [])[:5]:
            print(
                t(
                    "reactions.other_comment",
                    language=i18n.display(comment["comment_language"]),
                    likes=f"{str(comment['likes']):>5}",
                    text=comment["body_text"][:110],
                )
            )
        print(
            t("reactions.wiki_heading", language=wiki.get("language")),
            wiki.get("retrieved_item")
            or wiki.get("not_found")
            or wiki.get("fetch_failed")
            or (i18n.display("source_off") if wiki.get("status") == "source_off" else None),
            t("reactions.articles_found"),
            wiki.get("found_wiki_pages", ""),
        )
        print(
            t("reactions.pageviews_label"),
            wiki.get("pageviews_12_months", wiki.get("pageviews_fetch_failed")),
            t("reactions.english_pageviews_label"),
            wiki.get("english_wiki_pageviews_12_months", t("reactions.no_pageview_count")),
            t("reactions.article_languages_label"),
            wiki.get("wiki_language_count"),
        )
        if wiki.get("warnings"):
            print(t("reactions.wiki_warning", warning=wiki["warnings"]))
        print(
            t(
                "reactions.wiki_comparison",
                reference=PAGEVIEW_REFERENCES.get(wiki.get("language"), t("reactions.pageviews_no_reference")),
            )
        )
        if wiki.get("sales_certifications_by_country"):
            print(
                t("reactions.certifications_label"),
                t("reactions.list_separator").join(wiki["sales_certifications_by_country"]),
            )
        if wiki.get("peak_chart_positions_by_country"):
            print(
                t("reactions.chart_positions_label"),
                t("reactions.list_separator").join(wiki["peak_chart_positions_by_country"][:16]),
            )
        if wiki.get("intro"):
            print(t("reactions.intro_label"), wiki["intro"][:300])
        for song in wiki.get("usage_sections", []):
            print(t("reactions.section_excerpt", heading=song["section_heading"], text=song["body_text"][:300]))
        for key in ("melon", "niconico", "knowyourmeme"):
            if key not in response:
                continue
            match = response[key]
            print(
                t("reactions.source_heading", source=source_labels[key]),
                match.get("retrieved_item")
                or match.get("not_found")
                or match.get("fetch_failed")
                or (i18n.display("source_off") if match.get("status") == "source_off" else None),
                t("reactions.comments_label", count=str(match.get("message_count")))
                if "message_count" in match
                else "",
            )
            for comment in match.get("top_comments", []):
                print(
                    t(
                        "reactions.dated_comment",
                        likes=f"{str(comment['likes']):>6}",
                        date=comment.get("date", ""),
                        text=comment["body_text"][:120],
                    )
                )
            if match.get("body_text"):
                print(t("reactions.entry_excerpt", text=match["body_text"][:500]))
        sys.exit(0)
    netease = response["netease"]
    print(
        t("reactions.netease_label"),
        netease.get("retrieved_item")
        or netease.get("not_found")
        or netease.get("fetch_failed")
        or (i18n.display("source_off") if netease.get("status") == "source_off" else None),
        t("reactions.column_separator"),
        netease.get("identity_match", ""),
        t("reactions.comment_total_label"),
        netease.get("comment_total"),
    )
    # An existing cache can hold the match verdict in the interface language used to collect it.
    matched_verdicts = i18n.catalog()["messages"]["reactions.title_artist_match"].values()
    if ("retrieved_item" in netease or "top_comments" in netease or "identity_match" in netease) and (
        netease.get("identity_match") not in matched_verdicts
    ):
        print(t("reactions.mismatch_warning"))
    for comment in netease.get("top_comments", []):
        print(
            t("reactions.netease_top_comment", likes=f"{str(comment['likes']):>7}", text=comment["body_text"][:110])
        )
    if "wikipedia" in response:
        wiki = response["wikipedia"]
        print(
            t("reactions.local_wiki_heading", language=wiki.get("language")),
            wiki.get("retrieved_item")
            or wiki.get("not_found")
            or wiki.get("fetch_failed")
            or (i18n.display("source_off") if wiki.get("status") == "source_off" else None),
            t("reactions.articles_found"),
            wiki.get("found_wiki_pages", ""),
        )
        print(
            t("reactions.pageviews_label"),
            wiki.get("pageviews_12_months", wiki.get("pageviews_fetch_failed")),
            t("reactions.article_languages_label"),
            wiki.get("wiki_language_count"),
        )
        if wiki.get("intro"):
            print(t("reactions.intro_label"), wiki["intro"][:300])
    for body in response["bilibili"]:
        print(
            t("reactions.bilibili_search_label"),
            body.get("search_query", ""),
            body.get("fetch_failed", "")
            or (i18n.display("source_off") if body.get("status") == "source_off" else ""),
        )
        for video in body.get("results", [])[:8]:
            print(
                t(
                    "reactions.video_result",
                    views=f"{str(video['play_count']):>8}",
                    date=video["date"],
                    title=video["search_result_title"][:60],
                )
            )
