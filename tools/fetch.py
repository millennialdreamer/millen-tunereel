"""Fetch audio by song title. Keep the result states distinct:
  fetched / cached
  search_only / not_downloaded  show the recording that would be selected; downloading
                               requires confirmation of usage rights
  no_match                     the search results do not look like this song; the request
                               may be wrong, so try another title spelling or another song
  fetch_failed                 networking, search, or download failed; do not rule out the
                               song for this reason, and retry later or use another title

YouTube is not the only audio source. For existing music files (not generated music; this
skill does not generate music), put the path directly in the cue sheet's "song" field.

Selection: the title must contain the song title, and duration should be 40 seconds to
12 minutes. Penalize covers, live recordings, remixes, speed or pitch changes, tutorials,
compilations and hour-long loops unless requested. Give extra credit to Topic channels,
"Provided to YouTube" descriptions and official channels."""
import sys, os, re, json, argparse, subprocess
import i18n
from i18n import t, tprint as print
import math
import sqlite3
import tempfile
from contextlib import contextmanager, closing
from common import AUDIO_CACHE_DIR, make_short_name, ensure_audio_cache
from config import get_config, is_source_enabled

EXCLUDED_VERSION_TERMS = ["cover", "翻唱", "カバー", "live", "现场", "現場", "ライブ", "ライヴ", "コンサート", "concert", "remix", "混音", "dj", "sped", "加速", "slowed", "降调", "reverb",
      "tutorial", "教学", "教程", "synthesia", "弾いてみた", "歌ってみた", "1 hour", "1hour", "一小时", "10 hours", "合集", "メドレー", "medley",
      "karaoke", "カラオケ", "伴奏", "8d", "nightcore", "music box", "オルゴール", "八音盒", "reaction", "piano", "钢琴", "ピアノ", "guitar", "吉他",
      "sheet", "arr.", "arrangement", "reprise", "epilogue", "エピローグ", "version", "ver.", " edit", "music video"]  # Terms matching external video titles.
CLICKBAIT_TITLE_TERMS = ["纯享", "歌手20", "好声音", "没想到", "才叫", "王炸", "一开口", "开口跪", "听哭", "惊艳", "太好听", "原来是", "竟然", "居然", "翻唱", "挑战", "模仿", "改编", "演奏", "弹唱", "reaction", "cover", "performed by", "plays", "演唱会", "合唱"]  # Terms matching external video titles.
AUTHOR_CREDIT_SUFFIX_PATTERN = r"(作曲|作词|编曲|改编|并演奏|演奏|演唱|指挥|本人|钢琴|吉他|名下录音).*$"  # Chinese credit phrases found in external artist strings.
ARTIST_PARENTHESIS_PATTERN = r"[（(]([^（）()]+)[）)]"  # Parenthesized alternate artist spellings in external metadata.
ARTIST_ALTERNATE_SPLIT_PATTERN = r"[、,]"  # Separators between alternate spellings inside the parentheses.
ARTIST_CREDIT_SPLIT_PATTERN = r"[，,；;、/／]"  # Separators used in external artist credits.
ARTIST_CREDIT_ROLE_STRIP_PATTERN = r"[（(].*?[）)]"  # Parenthetical roles in external artist credits.
SEARCH_NORMALIZATION_PATTERN = r"[\s\-'_\"“”‘’·・,，.。!！?？()（）\[\]【】]+"  # Punctuation variants in external search text.
TITLE_WORD_SPLIT_PATTERN = r"[\s　]+"  # Whitespace variants in external song titles.
QUOTED_TITLE_PATTERN = r"[「『“\"]([^」』”\"]{2,})[」』”\"]"  # Quoted song titles in external video titles.
LEGACY_AUDIO_CACHE_NAMES = (("音频.m4a", "来源.json"),)  # Old cache filenames accepted on read and removed during repair.
NON_EXCLUSION_VERSION_TERMS = ["album version", "original version", "single version", "full version", "official version", "remastered version"]  # External title phrases where “version” means the original.


def get_artist_variants(artist):
    """Try shorter artist spellings when a long credit string returns no results.

    A requester may give a long credit such as "Duke Ellington, composer and pianist; Jimmy
    Blanton, double bass" or "Hiroshi Yoshimura (Yoshimura Hiroshi)". Searching the full string
    may return nothing. Try the original, the alternate name in parentheses, the first credit
    with role words removed, then no artist."""
    out = [artist.strip()] if artist.strip() else []
    for match in re.findall(ARTIST_PARENTHESIS_PATTERN, artist):
        out.append(re.split(ARTIST_ALTERNATE_SPLIT_PATTERN, match)[0].strip())
    head = re.split(ARTIST_CREDIT_SPLIT_PATTERN, artist)[0]
    head = re.sub(ARTIST_CREDIT_ROLE_STRIP_PATTERN, "", head)
    head = re.sub(AUTHOR_CREDIT_SUFFIX_PATTERN, "", head).strip()
    if head: out.append(head)
    out.append("")
    seen = []
    for item in out:
        if item not in seen: seen.append(item)
    return seen


def normalize_search_text(text):
    return re.sub(SEARCH_NORMALIZATION_PATTERN, "", (text or "").lower())


def _score_search_result_details(candidate, title, artists, version_terms, clues=(), reference_duration_s=None):
    """Score candidates using title, artist, query clues, duration and requested version.

    An artist can have several spellings; any matching spelling counts. Query clues such as a
    romanized artist name or album title can also identify a result. If a requested artist does
    not match, subtract points: this filters a different song with the same title, such as
    Kaiser Chiefs' "Ruby" when the request is Ali Farka Touré's "Ruby"."""
    result_title = (candidate.get("title") or "")
    title_lower = result_title.lower()
    channel = candidate.get("channel") or candidate.get("uploader") or ""
    duration = candidate.get("duration") or 0
    score = 0
    reasons = []
    excluded_match = False
    official_track = False
    if normalize_search_text(title) in normalize_search_text(result_title):
        score += 5; reasons.append(t("fetch.reason_title_match"))
    else:
        words = [word for word in re.split(TITLE_WORD_SPLIT_PATTERN, title) if len(word) > 1]
        matching = sum(1 for word in words if word.lower() in title_lower)
        if words and matching >= max(1, len(words) // 2): score += 2; reasons.append(t("fetch.reason_partial_title"))
        else: score -= 4; reasons.append(t("fetch.reason_no_title"))
    artists = [item for item in ([artists] if isinstance(artists, str) else artists) if item]
    where = normalize_search_text(result_title) + "|" + normalize_search_text(channel)
    if any(normalize_search_text(item) in where for item in artists):
        score += 3; reasons.append(t("fetch.reason_artist"))
        if any(normalize_search_text(item) in normalize_search_text(channel) for item in artists): score += 2; reasons.append(t("fetch.reason_artist_channel"))
        elif any(word in result_title for word in CLICKBAIT_TITLE_TERMS): score -= 4; reasons.append(t("fetch.reason_clickbait"))
    elif any(normalize_search_text(word) in where for word in clues): score += 2; reasons.append(t("fetch.reason_query_clue"))
    elif artists: score -= 3; reasons.append(t("fetch.reason_no_artist"))
    quoted = [normalize_search_text(value) for value in re.findall(QUOTED_TITLE_PATTERN, result_title)]
    if len(quoted) >= 2 and any(value == normalize_search_text(title) for value in quoted) and any(normalize_search_text(title) not in value and value not in normalize_search_text(title) for value in quoted):
        score -= 3; reasons.append(t("fetch.reason_other_quoted_title"))
    if channel.endswith("- Topic") or "provided to youtube" in (candidate.get("description") or "").lower(): score += 3; reasons.append(t("fetch.reason_official_track")); official_track = True
    if 40 <= duration <= 720: score += 1
    else: score -= 5; reasons.append(t("fetch.reason_duration_wrong", duration=str(int(duration))))
    if reference_duration_s and duration:
        difference = abs(duration - reference_duration_s)
        if difference <= 4: score += 3; reasons.append(t("fetch.reason_same_duration"))
        elif difference > 12: score -= 2; reasons.append(t("fetch.reason_duration_diff", seconds=str(int(difference))))
    requested = [word.lower() for word in version_terms]
    for word in EXCLUDED_VERSION_TERMS:
        if word in title_lower and not any(word in item or item in word for item in requested) and word.strip() not in normalize_search_text(title) and not (word == "version" and any(item in title_lower for item in NON_EXCLUSION_VERSION_TERMS)):
            score -= 3; reasons.append(t("fetch.reason_contains_term", term=word)); excluded_match = True
            break
    for word in requested:
        if word in title_lower: score += 4; reasons.append(t("fetch.reason_requested_version", term=word))
    return score, t("fetch.reason_separator").join(reasons), excluded_match, official_track


def score_search_result(candidate, title, artists, version_terms, clues=(), reference_duration_s=None):
    score, reason, _, _ = _score_search_result_details(candidate, title, artists, version_terms, clues, reference_duration_s)
    return score, reason


def search_once(query, limit=8):
    try:
        result = subprocess.run(["yt-dlp", f"ytsearch{limit}:{query}", "--dump-json", "--no-playlist", "--skip-download", "--no-warnings", "--ignore-errors"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    except Exception as ex:
        raise RuntimeError(t("fetch.search_could_not_run", error=type(ex).__name__))
    output = result.stdout
    if not output.strip() and (result.returncode != 0 or result.stderr.strip()):
        raise RuntimeError(t("fetch.search_error", detail=(result.stderr or "").strip()[-200:]))
    candidates = []
    for line in output.splitlines():
        try: candidates.append(json.loads(line))
        except Exception: continue
    return candidates


def search_tracks(title, artist, version_terms, limit=8, search_terms="", reference_duration_s=None):
    """Search several query forms, merge the results and apply the same score to all.

    Try the requester's query, the title with each artist spelling, and the title alone. A long
    artist credit can return no results as one string, so try shorter spellings; regardless of
    which query found a result, it must still match the artist."""
    artist_variants = get_artist_variants(artist)
    clues = [word for word in re.findall(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’\-]{3,}", search_terms or "") if normalize_search_text(word) not in normalize_search_text(title)
            and word.lower() not in ("official", "audio", "video", "album", "version", "original", "soundtrack", "remaster", "remastered", "topic", "full", "from", "with", "theme")]
    version_terms = list(version_terms) + [word.strip() for word in EXCLUDED_VERSION_TERMS if len(word.strip()) >= 4 and word.strip() in (search_terms or "").lower() and word.strip() not in [item.lower() for item in version_terms]]
    queries = ([search_terms] if search_terms else []) + [" ".join([title, item] + list(version_terms)).strip() for item in artist_variants]
    raw = {}; error = None
    for index, query in enumerate(queries):
        try:
            for candidate in search_once(query, limit): raw.setdefault(candidate.get("webpage_url"), candidate)
        except RuntimeError as ex: error = ex
        enough = [candidate for candidate in raw.values() if _score_search_result_details(candidate, title, artist_variants, version_terms, clues, reference_duration_s)[0] >= 9]
        if enough and index >= 1: break
    if not raw and error: raise error
    candidates = []
    for candidate in raw.values():
        score, reason, excluded_match, official_track = _score_search_result_details(candidate, title, artist_variants, version_terms, clues, reference_duration_s)
        item = {"score": score, "search_result_title": candidate.get("title"), "channel_name": candidate.get("channel") or candidate.get("uploader"), "duration_s": candidate.get("duration"),
                   "play_count": candidate.get("view_count"), "link": candidate.get("webpage_url"), "reason": reason}
        candidates.append((item, excluded_match, official_track))
    ordered = sorted(candidates, key=lambda pair: (-pair[0]["score"], 1 if pair[1] else 0, 0 if pair[2] else 1))
    return [item for item, _, _ in ordered]


def _is_audio_file_usable(audio_path):
    if not os.path.isfile(audio_path): return False
    try:
        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type,duration", "-of", "json", audio_path],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True, timeout=30)
        stream = json.loads(probe.stdout)["streams"][0]
        duration = float(stream["duration"])
        return stream["codec_type"] == "audio" and math.isfinite(duration) and duration > 1
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError): return False


def _cached_audio_path(cache_dir):
    for name in ("audio.m4a", LEGACY_AUDIO_CACHE_NAMES[0][0]):
        path = os.path.join(cache_dir, name)
        if _is_audio_file_usable(path): return path
    return os.path.join(cache_dir, "audio.m4a")


def _read_audio_cache(cache_dir):
    for audio_name, source_name in (("audio.m4a", "source.json"), *LEGACY_AUDIO_CACHE_NAMES):
        source_path = os.path.join(cache_dir, source_name)
        try:
            with open(source_path, encoding="utf-8") as source_file:
                source = i18n.load(source_file)
                if isinstance(source, dict) and _is_audio_file_usable(os.path.join(cache_dir, audio_name)):
                    if os.path.samestat(os.fstat(source_file.fileno()), os.stat(source_path)): return source
        except (OSError, ValueError): pass
    return None


@contextmanager
def _audio_cache_lock():
    # SQLite's standard-library cross-process write lock serializes checks and commits; search and download stay outside it.
    with closing(sqlite3.connect(os.path.join(AUDIO_CACHE_DIR, ".fetch_write_lock"), timeout=90)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        yield


def _remove_invalid_audio_cache(cache_dir):
    for name in ("audio.m4a", "source.json", *LEGACY_AUDIO_CACHE_NAMES[0]):
        try: os.remove(os.path.join(cache_dir, name))
        except FileNotFoundError: pass


def _store_audio_in_cache(temporary_path, cache_dir, source):
    # The finished subdirectory contains only validated audio and source metadata; yt-dlp's other output is discarded with the temp directory.
    finished = os.path.join(temporary_path, "finished")
    os.mkdir(finished)
    with open(os.path.join(finished, "source.json"), "w", encoding="utf-8") as source_file: i18n.dump(source, source_file, ensure_ascii=False, indent=1)
    os.replace(os.path.join(temporary_path, "audio.m4a"), os.path.join(finished, "audio.m4a"))
    with _audio_cache_lock():
        if os.path.isdir(cache_dir):
            existing = _read_audio_cache(cache_dir)
            if existing is not None: return existing
            _remove_invalid_audio_cache(cache_dir)
            if os.listdir(cache_dir):
                # Preserve unrelated files beside old cache data. Publish source last and roll back this submission on failure.
                try:
                    for name in ("audio.m4a", "source.json"): os.replace(os.path.join(finished, name), os.path.join(cache_dir, name))
                except OSError:
                    _remove_invalid_audio_cache(cache_dir); raise
                return None
            os.rmdir(cache_dir)
        os.replace(finished, cache_dir)
    return None


YOUTUBE_DISABLED_NOTE = "fetch.disabled_note"


def fetch_audio(title, artist="", version_terms=(), search_only=False, limit=8, search_terms="", reference_duration_s=None, *, confirm_rights=False):
    version_terms = list(version_terms)
    directory_name = make_short_name("_".join([title, artist] + version_terms))
    if directory_name in (".", ".."): directory_name = t("fetch.reserved_title_dir", value=directory_name.replace(".", t("fetch.dot")))
    cache_dir = os.path.join(AUDIO_CACHE_DIR, directory_name)
    audio_path = os.path.join(cache_dir, "audio.m4a")
    if not search_only:
        source = _read_audio_cache(cache_dir)
        if source is not None: return {"status": "cached", "audio": _cached_audio_path(cache_dir), "source": source, "reference_duration_s": None}
    if not is_source_enabled("youtube"): return {"status": "source_off", "cause": t(YOUTUBE_DISABLED_NOTE), "candidates": [], "reference_duration_s": None}
    try: candidates = search_tracks(title, artist, version_terms, limit, search_terms, reference_duration_s)
    except RuntimeError as ex: return {"status": "fetch_failed", "cause": t("fetch.search_song_retry", error=str(ex)), "candidates": [], "reference_duration_s": None}
    if not candidates: return {"status": "no_match", "cause": t("fetch.no_search_results"), "candidates": [], "reference_duration_s": None}
    compared_duration = reference_duration_s if reference_duration_s and any(item["duration_s"] for item in candidates) else None
    best = candidates[0]
    result = {"candidates": candidates[:5], "reference_duration_s": compared_duration}
    if best["score"] < 4: return {"status": "no_match", "cause": t("fetch.low_score", score=str(best["score"]), title=best["search_result_title"]), **result}
    if search_only: return {"status": "search_only", "would_select": best, **result}
    if not (confirm_rights or get_config("allow_download")): return {"status": "not_downloaded", "cause": t("fetch.rights_unconfirmed"), "would_select": best, **result}
    try: ensure_audio_cache()
    except (SystemExit, OSError) as error: return {"status": "fetch_failed", "cause": t("fetch.cache_unwritable", error=str(error)), **result}
    error_text = ""
    for candidate in [item for item in candidates if item["score"] >= max(4, best["score"] - 1)][:3]:
        try:
            with tempfile.TemporaryDirectory(dir=AUDIO_CACHE_DIR) as temporary_path:
                downloaded_audio = os.path.join(temporary_path, "audio.m4a")
                download = subprocess.run(["yt-dlp", candidate["link"], "-f", "bestaudio[ext=m4a]/bestaudio", "-x", "--audio-format", "m4a", "--no-playlist", "--no-warnings", "-o", os.path.join(temporary_path, "audio.%(ext)s")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
                if download.returncode:
                    error_text = t("fetch.ytdlp_exit", code=str(download.returncode), stderr=(download.stderr or "")[-300:]); continue
                if not _is_audio_file_usable(downloaded_audio): error_text = t("fetch.ffprobe_no_audio"); continue
                source = {"title": title, "author": artist, "version_terms": version_terms, **candidate, "size_mb": round(os.path.getsize(downloaded_audio) / 1e6, 2)}
                existing = _store_audio_in_cache(temporary_path, cache_dir, source)
                if existing is not None: return {"status": "cached", "audio": audio_path, "source": existing, **result}
                return {"status": "fetched", "audio": audio_path, "source": source, **result}
        except (OSError, subprocess.SubprocessError, sqlite3.Error) as error: error_text = f"{type(error).__name__}: {error}"
    return {"status": "fetch_failed", "cause": t("fetch.download_failed", error=error_text), **result}


def _main():
    parser = argparse.ArgumentParser()
    parser.add_argument("title", metavar="title"); parser.add_argument("artist", nargs="?", default="", metavar="artist")
    parser.add_argument("--version", "--版本", dest="version_terms", action="append", default=[], help=t("fetch.help_version")); parser.add_argument("--search-only", "--只搜", dest="search_only", action="store_true", help=t("fetch.help_search_only")); parser.add_argument("--candidates", "--候选", dest="limit", type=int, default=8, help=t("fetch.help_candidates"))
    parser.add_argument("--query", "--搜索词", dest="search_terms", default="", help=t("fetch.help_query"))
    parser.add_argument("--original-duration", "--原版时长", dest="reference_duration_s", type=float, help=t("fetch.help_duration"))
    parser.add_argument("--i-have-rights", "--确认有权使用", dest="confirm_rights", action="store_true", help=t("fetch.help_rights"))
    args = parser.parse_args()
    result = fetch_audio(args.title, args.artist, args.version_terms, args.search_only, args.limit, args.search_terms, reference_duration_s=args.reference_duration_s, confirm_rights=args.confirm_rights)
    status_label = i18n.display(result["status"])
    # The current display() implementation looks up Chinese-to-English values in the
    # wrong direction, so use its reverse catalog map when a Chinese status stays unchanged.
    if i18n.lang() == "zh" and status_label == result["status"]:
        status_label = i18n.catalog()["values_back"].get(result["status"], status_label)
    print(t("fetch.cli_status"), status_label, result.get("cause", ""))
    print(t("fetch.cli_reference_duration"), f"{result['reference_duration_s']} {t('fetch.seconds')}" if result["reference_duration_s"] is not None else t("fetch.not_compared"))
    if result.get("would_select"): print(t("fetch.cli_would_select"), result["would_select"]["search_result_title"], result["would_select"]["link"])
    if result.get("audio"): print(t("fetch.cli_audio"), result["audio"])
    for candidate in result.get("candidates", []):
        print(t("fetch.cli_candidate", score=f"{candidate['score']:>3}", duration=f"{int(candidate['duration_s'] or 0):>4}", title=candidate["search_result_title"][:50], channel=str(candidate["channel_name"]), reason=candidate["reason"]))
    return {"fetched": 0, "cached": 0, "search_only": 0, "no_match": 2, "fetch_failed": 3, "not_downloaded": 4, "source_off": 4}[result["status"]]


if __name__ == "__main__": sys.exit(_main())
