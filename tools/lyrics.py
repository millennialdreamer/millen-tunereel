"""Find the timestamp of every synced lyric line for a vocal track.

LRCLIB (lrclib.net) is queried by title and artist only.  The audio is compared
with the library version, and a first-vocal detector can suggest a global offset.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request

from common import get_duration, out_path, save
from config import VERSION, get_config
from i18n import t, tprint as print


def search_lyrics(title, artist):
    query = urllib.parse.urlencode(
        {"track_name": title, "artist_name": artist} if artist else {"track_name": title}
    )
    contact = get_config("contact")
    request = urllib.request.Request(
        "https://lrclib.net/api/search?"
        + query,
        headers={
            "User-Agent": f"millen-tunereel/{VERSION} (https://github.com/millennialdreamer/millen-tunereel"
            + ("; " + contact if contact else "")
            + ") python-urllib"
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def parse_synced_lyrics(lrc):
    lyric_lines = []
    for line in (lrc or "").splitlines():
        timestamp_matches = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", line)
        lyric_text = re.sub(r"\[[^\]]*\]", "", line).strip()
        for minutes, seconds in timestamp_matches:
            if lyric_text:
                lyric_lines.append(
                    {
                        "time_s": round(int(minutes) * 60 + float(seconds), 2),
                        "lyric_text": lyric_text,
                    }
                )
    return sorted(lyric_lines, key=lambda item: item["time_s"])


def fetch_lyrics(audio_path, title, artist=""):
    audio_duration = (
        get_duration(audio_path) if audio_path and os.path.exists(audio_path) else None
    )
    try:
        search_results = search_lyrics(title, artist) or (
            search_lyrics(title, "") if artist else []
        )
    except Exception as exception:
        return {
            "fetch_failed": t(
                "lyrics.fetch_failed",
                error_type=type(exception).__name__,
                error=exception,
            )
        }
    synced_results = [
        result for result in search_results if result.get("syncedLyrics")
    ]
    if not synced_results:
        if search_results:
            reason = t("lyrics.has_unsynced_lyrics")
        else:
            reason = t("lyrics.song_not_found")
        return {"not_found": t("lyrics.no_synced_lyrics", reason=reason)}
    if audio_duration:
        synced_results.sort(
            key=lambda result: abs((result.get("duration") or 0) - audio_duration)
        )
    result = synced_results[0]
    duration_difference = (
        round((result.get("duration") or 0) - audio_duration, 1)
        if audio_duration
        else None
    )
    duration_matches = bool(
        duration_difference is not None and abs(duration_difference) <= 2.0
    )
    output = {
        "source": "lrclib.net",
        "track": result.get("trackName"),
        "artist": result.get("artistName"),
        "album": result.get("albumName"),
        "lyrics_duration_s": result.get("duration"),
        "audio_duration_s": round(audio_duration, 1) if audio_duration else None,
        "difference_s": duration_difference,
        "reliable": duration_matches,
        "duration_matches": duration_matches,
        "lyric_lines": parse_synced_lyrics(result["syncedLyrics"]),
    }
    if duration_difference is None:
        output["warnings"] = t("lyrics.no_audio_duration_warning")
    elif not output["reliable"]:
        output["warnings"] = t(
            "lyrics.duration_mismatch_warning",
            lyrics_duration=result.get("duration"),
            audio_duration=f"{audio_duration:.1f}",
            difference=duration_difference,
        )
    return output


def align_lyrics(audio_path, result):
    """Suggest a global lyric offset from the first detected vocal entry.

    LRCLIB timestamps describe the album version, while the supplied audio may
    have extra or missing material at the beginning.  The first vocal entry is
    detected with PANNs in half-second windows; a sizeable difference becomes a
    suggested offset for the caller to apply explicitly.
    """
    from common import analyze_original_audio

    audio_analysis = analyze_original_audio(audio_path)
    if audio_analysis.get("not_measured") or not result.get("lyric_lines"):
        result["alignment_suggestion"] = {
            "offset_s": None,
            "basis": t("lyrics.no_vocal_entry"),
        }
        return result
    half_second_analysis = audio_analysis["per_0_5_s"]
    vocal_probability = [
        max(singing, speech)
        for singing, speech in zip(
            half_second_analysis["singing"], half_second_analysis["speech"]
        )
    ]
    first_entry = next(
        (
            index * 0.5
            for index in range(len(vocal_probability) - 2)
            if vocal_probability[index] >= 0.4
            and vocal_probability[index + 1] >= 0.4
            and vocal_probability[index + 2] >= 0.3
        ),
        None,
    )
    if first_entry is None:
        result["alignment_suggestion"] = {
            "offset_s": None,
            "basis": t("lyrics.vocal_entry_not_detected"),
        }
        result["alignment"] = t(
            "lyrics.alignment_basis_only",
            basis=result["alignment_suggestion"]["basis"],
        )
        return result
    offset = round(first_entry - result["lyric_lines"][0]["time_s"], 2)
    result["vocal_entry_s_heard"] = first_entry
    result["first_lyric_s_from_library"] = result["lyric_lines"][0]["time_s"]
    suggested_offset = offset if 0.75 < abs(offset) <= 20 else None
    result["alignment_suggestion"] = {
        "offset_s": suggested_offset,
        "basis": t(
            "lyrics.vocal_first_entry",
            first_entry=first_entry,
            first_lyric=result["lyric_lines"][0]["time_s"],
        ),
    }
    if suggested_offset is not None:
        result["alignment"] = t("lyrics.suggest_offset", offset=offset)
    elif abs(offset) > 20:
        result["alignment"] = t("lyrics.offset_too_large", offset=offset)
    else:
        result["alignment"] = t("lyrics.offset_small", offset=offset)
    return result


if __name__ == "__main__":
    argument_parser = argparse.ArgumentParser()
    argument_parser.add_argument("audio", metavar="audio")
    argument_parser.add_argument("title", metavar="title")
    argument_parser.add_argument("artist", nargs="?", default="", metavar="artist")
    argument_parser.add_argument(
        "--query",
        "--\u627e",
        dest="search",
        default="",
        help=t("lyrics.search_help"),
    )
    argument_parser.add_argument(
        "--apply-offset",
        "--\u7167\u5efa\u8bae\u632a",
        dest="apply_offset",
        action="store_true",
        help=t("lyrics.apply_offset_help"),
    )
    arguments = argument_parser.parse_args()
    result = fetch_lyrics(arguments.audio, arguments.title, arguments.artist)
    if result.get("lyric_lines") and os.path.exists(arguments.audio):
        result = align_lyrics(arguments.audio, result)
        offset = (result.get("alignment_suggestion") or {}).get("offset_s")
        if arguments.apply_offset and offset is not None:
            for lyric_line in result["lyric_lines"]:
                lyric_line["original_time_s"] = lyric_line["time_s"]
                lyric_line["time_s"] = round(lyric_line["time_s"] + offset, 2)
    if result.get("lyric_lines"):
        if os.path.exists(arguments.audio):
            save(result, out_path(arguments.audio, "lyrics"))
        print(
            t(
                "lyrics.summary",
                track=result["track"],
                artist=result["artist"],
                lyrics_duration=result["lyrics_duration_s"],
                audio_duration=result["audio_duration_s"],
                difference=result["difference_s"],
                reliability=(
                    t("lyrics.reliable")
                    if result["reliable"]
                    else t("lyrics.unreliable")
                ),
                line_count=len(result["lyric_lines"]),
            )
        )
        if result.get("warnings"):
            print(t("lyrics.warning_line", warning=result["warnings"]))
        if result.get("alignment"):
            print(t("lyrics.alignment_line", alignment=result["alignment"]))
        for lyric_line in result["lyric_lines"]:
            if not arguments.search or arguments.search in lyric_line["lyric_text"]:
                print(
                    t(
                        "lyrics.lyric_line",
                        time=f"{lyric_line['time_s']:>7.2f}",
                        text=lyric_line["lyric_text"],
                    )
                )
    else:
        print(result.get("not_found") or result.get("fetch_failed"))
        sys.exit(2 if result.get("not_found") else 3)
