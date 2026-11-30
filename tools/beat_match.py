"""Align a chosen song's beats to the cut points of an already edited film.

This belongs to the arrangement stage, not song selection. Never reject a song
that otherwise fits just because its beats do not line up. This is mainly for
films without dialogue whose edits are already fixed (montages and strongly
beat-driven edits). Abstract, slow, or dissolve-heavy films usually need no
beat matching.

Usage:
  python beat_match.py <video_analysis.json> <song> --film-start 0 --film-end 60 --song-start 12.4 [--search 2.0] [--speed 3] [--early 0.12 --late 0.04] [--with-dissolves]
    --song-start  Pick an approximate point in the song by phrase first.
    --search      Search this many seconds to either side (default 2). A wider
                  range makes a chance match more likely, so keep it small.
    --speed       Maximum speed change in percent (default 0). Up to 3 is safe;
                  above 5 can be audible. Speed changes cannot fix cuts with
                  irregular spacing.
    --early/late  A cut counts as aligned if it is at most 0.12 seconds early
                  or 0.04 seconds late by default. A picture change before
                  the accent is less noticeable than an accent before the cut.

The reported song start can have a fractional second: the whole song moves
slightly to align its beats, and the fade-in can cover this. If the start is
exactly at the beginning of a phrase, listen for a clipped opening.
Each suggested start reports both its alignment rate and the rate achievable
by chance. If the former is not clearly higher, do not force beat matching.
"""
import os
import argparse

import i18n
from i18n import t, tprint as print
import numpy as np
from analyze_track import analyze_track


RNG = np.random.default_rng(0)


def measure_beat_alignment(cut_points, beat_times_s, tolerance):
    """Return the aligned fraction and per-cut mask for sorted film beat times.

    Tolerance is (early, late): a cut may precede its beat by at most `early`
    seconds or follow it by at most `late` seconds. The early side is wider
    because a picture change before an accent is less noticeable. Broadcast
    sync guidance says sound 45 ms early is noticeable, versus 125 ms late;
    in one locally tested trailer cut to beats, cuts preceded beats by 57 ms
    on average.
    """
    early, late = tolerance
    if not len(cut_points) or not len(beat_times_s): return 0.0, np.zeros(len(cut_points), bool)
    i = np.searchsorted(beat_times_s, cut_points); next_gap = beat_times_s[np.clip(i, 0, len(beat_times_s) - 1)] - cut_points; previous_gap = cut_points - beat_times_s[np.clip(i - 1, 0, len(beat_times_s) - 1)]
    matched = ((next_gap >= 0) & (next_gap <= early)) | ((previous_gap >= 0) & (previous_gap <= late))
    return float(matched.mean()), matched


def find_beat_match(cut_points, beat_times_s, film_start_s, film_end_s, song_start_s, search_range_s, max_tempo_shift_pct, tolerance):
    cut_points = np.array([cut for cut in cut_points if film_start_s + 0.3 <= cut <= film_end_s - 0.3])
    speeds = [1.0] if max_tempo_shift_pct <= 0 else sorted({round(1 + shift / 100, 4) for shift in np.arange(-max_tempo_shift_pct, max_tempo_shift_pct + 0.01, 0.5)})
    results = []
    for speed in speeds:
        for song_position in np.arange(song_start_s - search_range_s, song_start_s + search_range_s + 1e-6, 0.01):
            if song_position < 0: continue
            film_beats = film_start_s + (beat_times_s - song_position) / speed
            ratio, _ = measure_beat_alignment(cut_points, film_beats, tolerance)
            # On ties, prefer a start nearer the requested one and less speed change.
            results.append((ratio - 0.002 * abs(song_position - song_start_s) - 0.4 * abs(speed - 1), ratio, round(float(song_position), 2), speed))
    results.sort(reverse=True)
    return cut_points, results


def match_beats(analysis_path, track_path, film_start_s, film_end_s, song_start_s, search_range_s=2.0, max_tempo_shift_pct=0.0, tolerance=(0.12, 0.04), include_dissolves=False):
    film_analysis = i18n.load_path(analysis_path); track_analysis = analyze_track(track_path)
    beat_times_s = np.array(track_analysis["beat_times_s"], float)
    cut_points = list(film_analysis.get("cut_times_s", [])) + (list(film_analysis.get("fade_duration_s", [])) if include_dissolves else [])
    if film_end_s is None: film_end_s = film_analysis["duration_s"]
    used_cuts, results = find_beat_match(cut_points, beat_times_s, film_start_s, film_end_s, song_start_s, search_range_s, max_tempo_shift_pct, tolerance)
    beat_interval_s = float(np.median(np.diff(beat_times_s))) if len(beat_times_s) > 2 else None
    out = {"film": film_analysis["film"], "song": os.path.abspath(track_path), "film_segment": [film_start_s, film_end_s], "cut_count": int(len(used_cuts)), "song_beat_interval_s": beat_interval_s, "song_has_clear_beat": track_analysis.get("has_clear_beat")}
    if len(used_cuts) < 4 or beat_interval_s is None:
        out["conclusion"] = t("beat_match.too_few_cuts", count=len(used_cuts)); return out
    if not track_analysis.get("has_clear_beat"):
        out["warnings"] = t("beat_match.no_clear_beat")
    # Alignment without searching, at the originally requested start.
    original_ratio, _ = measure_beat_alignment(used_cuts, film_start_s + (beat_times_s - song_start_s), tolerance)
    # Chance baseline: rearrange cuts randomly 40 times, repeat the same search,
    # and take the middle and high values.
    chance_ratios = []
    for _ in range(40):
        random_cuts = np.sort(RNG.uniform(film_start_s + 0.3, film_end_s - 0.3, len(used_cuts)))
        _, random_results = find_beat_match(random_cuts, beat_times_s, film_start_s, film_end_s, song_start_s, search_range_s, max_tempo_shift_pct, tolerance); chance_ratios.append(random_results[0][1])
    chance_median, chance_high = float(np.median(chance_ratios)), float(np.percentile(chance_ratios, 95))
    best_matches = []
    for _, ratio, song_position, speed in results:
        if all(abs(song_position - match["song_start"]) > 0.15 or speed != match["speed"] for match in best_matches): best_matches.append({"song_start": song_position, "speed": speed, "matched_ratio": round(ratio, 2)})
        if len(best_matches) >= 3: break
    best = best_matches[0]
    _, matched_mask = measure_beat_alignment(used_cuts, film_start_s + (beat_times_s - best["song_start"]) / best["speed"], tolerance)
    out.update({"keep_original_start": {"song_start": song_start_s, "matched_ratio": round(original_ratio, 2)}, "best_matches": best_matches,
                "chance_match": {"median": round(chance_median, 2), "p95": round(chance_high, 2)},
                "unmatched_cut_times_s": [round(float(cut), 2) for cut, matched in zip(used_cuts, matched_mask) if not matched],
                "actual_match": bool(best["matched_ratio"] > chance_high + 0.05 and best["matched_ratio"] >= 0.5)})
    out["conclusion"] = (t("beat_match.aligned", song_start=best["song_start"], speed_clause=(t("beat_match.speed_clause", speed_pct=f"{(best['speed'] - 1) * 100:+.1f}") if abs(best["speed"] - 1) > 1e-4 else ""), matched_pct=f"{best['matched_ratio']:.0%}", chance_median_pct=f"{chance_median:.0%}", chance_high_pct=f"{chance_high:.0%}")
                         if out["actual_match"] else
                         t("beat_match.unaligned", matched_pct=f"{best['matched_ratio']:.0%}", chance_median_pct=f"{chance_median:.0%}", chance_high_pct=f"{chance_high:.0%}"))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("analysis", metavar="video_analysis"); parser.add_argument("track", metavar="song"); parser.add_argument("--film-start", "--\u7247\u8d77", dest="film_start_s", type=float, default=0.0, help=t("beat_match.help_film_start")); parser.add_argument("--film-end", "--\u7247\u6b62", dest="film_end_s", type=float, help=t("beat_match.help_film_end"))
    parser.add_argument("--song-start", "--\u6b4c\u8d77", dest="song_start_s", type=float, required=True, help=t("beat_match.help_song_start")); parser.add_argument("--search", "--\u627e", dest="search_range_s", type=float, default=2.0, help=t("beat_match.help_search"))
    parser.add_argument("--speed", "--\u53d8\u901f", dest="max_tempo_shift_pct", type=float, default=0.0, help=t("beat_match.help_speed")); parser.add_argument("--early", "--\u65e9", dest="early_s", type=float, default=0.12, help=t("beat_match.help_early")); parser.add_argument("--late", "--\u665a", dest="late_s", type=float, default=0.04, help=t("beat_match.help_late")); parser.add_argument("--with-dissolves", "--\u7b97\u6e10\u53d8", dest="include_dissolves", action="store_true", help=t("beat_match.help_dissolves"))
    args = parser.parse_args()
    result = match_beats(args.analysis, args.track, args.film_start_s, args.film_end_s, args.song_start_s, args.search_range_s, args.max_tempo_shift_pct, (args.early_s, args.late_s), args.include_dissolves)
    print(t("beat_match.summary", count=result["cut_count"], beat_interval=result["song_beat_interval_s"]))
    if result.get("warnings"): print(t("beat_match.warning_prefix") + result["warnings"])
    if "best_matches" in result:
        print(t("beat_match.original_start", matched_pct=f"{result['keep_original_start']['matched_ratio']:.0%}"))
        for match in result["best_matches"]: print(t("beat_match.candidate", song_start=match["song_start"], speed_pct=f"{(match['speed'] - 1) * 100:+.1f}", matched_pct=f"{match['matched_ratio']:.0%}"))
    print(result["conclusion"])
