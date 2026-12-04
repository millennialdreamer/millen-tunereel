"""Measure a music preview after laying it, without asking a model to judge it.

Hard faults are checks 1 (dialogue margin: initially 15 dB for drama and 10.5 dB
for voiceover above 200 Hz), 8 (uneven ducking), and 9 (music level). A full-band
voiceover gap of 16 dB was criticised as too quiet; a gap of 8 dB was not.
Check 8 judges whole-segment ducking; the older per-line method is reported only.
Drama skips check 9 because dialogue determines its music level.

Warnings are checks 3 (ending), 4 (music from start to finish), and 5 (cuts at
song boundaries). They do not count as failed hard faults. Continuous music is
normal for no-dialogue and voiceover films. Fit checks 7 (fullness limit) and 11
(roughness and brightness) cover only measurable aspects. Check 11 has just one
negative voiceover example. Design checks 2 (key moment), 6 (loudness change),
and 10 (cuts on beats) matter only when that design was attempted. Check 10 is
measured only with film analysis and is mainly useful for tightly cut films.

Character, timbre, visual fit, associations, and whether music feels out of place
require a person and the rationale document. Whether an audience waits during a
music stop requires the script. The boundaries used in checks 3
and 5 can miss quiet piano phrasing by 1-6 seconds and barely apply to ambient
music, so these checks are warnings only. The 4 dB, 1.5 s, 0.97, 10 s, and
13 dB thresholds are initial values.

Usage: python check.py <cue_sheet.json> after laying the music. The self-check
is written to <out>.self_check.json; preview.py usually runs both steps.
"""

import os
import sys
import i18n
from i18n import t, tprint as print
import numpy as np
from common import (
    load_cue_sheet,
    load,
    rms_db,
    read_subtitles,
    save,
    analyze_fullness,
    filter_phone_audible_audio,
    find_existing,
    out_path,
)

SAMPLE_RATE = 22050
CHECK_CATEGORIES = {
    "1": "hard_faults",
    "8": "hard_faults",
    "9": "hard_faults",
    "3": "warnings",
    "4": "warnings",
    "5": "warnings",
    "7": "pairing",
    "11": "pairing",
    "2": "design_checks",
    "6": "design_checks",
    "10": "design_checks",
}

# Exact prefixes in old lay warnings are needed to recognize legacy reports.
LEGACY_AMBIENT_WARNING_PREFIX = "环境声当主角："
LEGACY_EQUAL_LOUDNESS_WARNING_TEXT = "和原声一样响"


def find_nearest_value(item, values, tolerance=1.0):
    if not values:
        return None
    distance = min(values, key=lambda value: abs(value - item))
    return (
        (round(distance, 2), round(abs(distance - item), 2))
        if abs(distance - item) <= tolerance
        else None
    )


def check_mix(cue_sheet_path):
    cue_sheet = load_cue_sheet(cue_sheet_path)
    output_base = os.path.expanduser(cue_sheet["out"])
    lay_report = i18n.load_path(find_existing(output_base, "lay_report"))
    if lay_report.get("cue_sheet_hash"):
        # A cue sheet changed after laying no longer describes the actual film.
        import hashlib

        if (
            hashlib.md5(open(cue_sheet_path, "rb").read()).hexdigest()
            != lay_report["cue_sheet_hash"]
        ):
            raise SystemExit(t("check.message_013"))
    film_type = lay_report.get("film_type", "drama")
    original_audio = load(os.path.expanduser(cue_sheet["film"]), SAMPLE_RATE)
    music_audio = load(find_existing(output_base, "music"), SAMPLE_RATE)
    sample_count = min(len(original_audio), len(music_audio))
    original_audio, music_audio = (
        original_audio[:sample_count],
        music_audio[:sample_count],
    )
    if lay_report.get("original_audio") == "mute":
        original_audio = np.zeros_like(original_audio)
    actual_gain = lay_report.get("actual_original_audio_gain_db")
    if actual_gain is None:
        actual_gain = float(cue_sheet.get("original_audio_gain_db", 0) or 0) + float(
            lay_report.get("overall_peak_reduction_db", 0) or 0
        )
    # Match the original-audio level in the final mix.
    original_audio = original_audio * 10 ** (float(actual_gain) / 20)
    limiter_path = find_existing(output_base, "limiter")
    if os.path.exists(limiter_path):
        # Laying applied this same limiter curve to the original-audio peaks.
        analysis = np.load(limiter_path)
        original_audio = original_audio * np.interp(
            np.arange(sample_count) / SAMPLE_RATE,
            np.arange(len(analysis)) / 200.0,
            analysis,
        ).astype(np.float32)
    segments = lay_report["segments"]
    results = []
    key_moment = cue_sheet.get("key_moment")
    for segment in segments:
        segment.setdefault("song_path", os.path.expanduser(cue_sheet.get("song", "")))
    analysis_cache = {}

    def track_analysis(path):
        if path not in analysis_cache:
            candidate = find_existing(path, "audio_analysis")
            analysis = i18n.load_path(candidate) if os.path.exists(candidate) else None
            if analysis:
                # A motif repeated 2-8 times can mark a cut; an omnipresent motif cannot.
                repeat_points = sorted(
                    {
                        item["time_s"]
                        for report in analysis.get("repeat_search", [])
                        if 2 <= len(report["matching_locations"]) <= 8
                        for item in report["matching_locations"]
                    }
                )
                analysis["editable_boundaries_s"] = sorted(
                    set(analysis["editable_boundaries_s"]) | set(repeat_points)
                )
            analysis_cache[path] = analysis
        return analysis_cache[path]

    audio_cache = {}

    def song_audio(path):
        if path not in audio_cache:
            audio_cache[path] = load(path, SAMPLE_RATE)
        return audio_cache[path]

    def segment_at(time_s):
        # On a seam, use the later segment because the earlier song is gone.
        available = [
            item
            for item in segments
            if item["film_start"] - 0.05 <= time_s <= item["actual_film_end"]
        ]
        return available[-1] if available else None

    subtitle_lines = {}
    if cue_sheet.get("subtitles"):
        for subtitle_line in read_subtitles(os.path.expanduser(cue_sheet["subtitles"])):
            subtitle_lines[round(subtitle_line["start"], 2)] = subtitle_line[
                "first_line"
            ]
    dialogue_lines = [
        (start, end, subtitle_lines.get(round(start, 2), ""))
        for start, end in lay_report.get(
            "dialogue_windows", cue_sheet.get("dialogue_windows", [])
        )
    ]
    required_db = float(
        lay_report.get(
            "dialogue_above_music_min_db",
            cue_sheet.get("dialogue_above_music_min_db", 15),
        )
    )
    dialogue_source = lay_report.get("dialogue_source", "")
    if dialogue_lines:
        details = []
        phone_band = film_type == "voiceover" and "phone" in lay_report.get(
            "dialogue_music_difference_method", ""
        )
        original_audible, music_audible = (
            (
                filter_phone_audible_audio(original_audio, SAMPLE_RATE),
                filter_phone_audible_audio(music_audio, SAMPLE_RATE),
            )
            if phone_band
            else (original_audio, music_audio)
        )
        for start, end, text in dialogue_lines:
            start_index, end_index = (
                int(start * SAMPLE_RATE),
                min(sample_count, int(end * SAMPLE_RATE)),
            )
            # Match laying: windows shorter than 0.1 seconds do not count.
            if end_index - start_index < SAMPLE_RATE * 0.1:
                continue
            music_slice = music_audible[start_index:end_index]
            difference = (
                rms_db(original_audible[start_index:end_index]) - rms_db(music_slice)
                if np.any(np.abs(music_audio[start_index:end_index]) > 1e-05)
                else None
            )
            details.append(
                {
                    "start": start,
                    "end": end,
                    "subtitle_text": text[:20],
                    "original_audio_above_music_db": None
                    if difference is None
                    else round(difference, 1),
                }
            )
        available = [
            item["original_audio_above_music_db"]
            for item in details
            if item["original_audio_above_music_db"] is not None
        ]
        insufficient = [
            item
            for item in details
            if item["original_audio_above_music_db"] is not None
            and item["original_audio_above_music_db"] < required_db - 0.5
        ]
        note = (
            t(
                "check.message_020",
                part_1=len(dialogue_lines),
                part_2=format(min(available), ".1f"),
                part_3=format(required_db, "g"),
            )
            if available
            else t("check.message_021")
        )
        if phone_band:
            note += t("check.message_022")
        if dialogue_source == "auto_detected":
            note += t("check.message_023")
        if film_type == "no_dialogue" and insufficient:
            note += t("check.message_024")
        results.append(
            {
                "check_item": t("check.message_025"),
                "passed": not insufficient,
                "note": note,
                "insufficient_lines": insufficient,
            }
        )
    elif film_type == "no_dialogue" and lay_report.get(
        "detected_unprotected_speech_windows"
    ):
        # Speech in a nominally silent film is measured but not automatically protected.
        details = []
        for start, end in lay_report["detected_unprotected_speech_windows"]:
            start_index, end_index = (
                int(start * SAMPLE_RATE),
                min(sample_count, int(end * SAMPLE_RATE)),
            )
            if end_index - start_index < SAMPLE_RATE * 0.1 or not np.any(
                np.abs(music_audio[start_index:end_index]) > 1e-05
            ):
                continue
            details.append(
                {
                    "start": start,
                    "end": end,
                    "original_audio_above_music_db": round(
                        float(
                            rms_db(original_audio[start_index:end_index])
                            - rms_db(music_audio[start_index:end_index])
                        ),
                        1,
                    ),
                }
            )
        lowest = min(
            (item["original_audio_above_music_db"] for item in details), default=None
        )
        results.append(
            {
                "check_item": t("check.message_026"),
                "passed": None,
                "note": t(
                    "check.message_027",
                    part_1=len(lay_report["detected_unprotected_speech_windows"]),
                )
                + (
                    t(
                        "check.message_028",
                        part_1=len(details),
                        part_2=format(lowest, ".1f"),
                    )
                    if lowest is not None
                    else t("check.message_029")
                )
                + t("check.message_030"),
                "unprotected_lines": details,
            }
        )
    elif film_type == "no_dialogue":
        results.append(
            {
                "check_item": t("check.message_031"),
                "passed": True,
                "note": t("check.message_032")
                + (
                    t("check.message_033")
                    if lay_report.get("original_audio") == "mute"
                    else t("check.message_034")
                    if not lay_report.get("original_audio_analysis", {}).get(
                        "not_measured"
                    )
                    else t("check.message_035")
                )
                + t("check.message_036"),
            }
        )
    else:
        results.append(
            {
                "check_item": t("check.message_037"),
                "passed": None,
                "note": t("check.message_038"),
            }
        )
    if key_moment is None:
        results.append(
            {
                "check_item": t("check.message_039"),
                "passed": None,
                "note": t("check.message_040"),
            }
        )
    else:
        segment = segment_at(key_moment)
        analysis = track_analysis(segment["song_path"]) if segment else None
        if not segment:
            results.append(
                {
                    "check_item": t("check.message_041"),
                    "passed": False,
                    "note": t("check.message_042", part_1=key_moment),
                }
            )
        elif not analysis:
            results.append(
                {
                    "check_item": t("check.message_043"),
                    "passed": None,
                    "note": t("check.message_044"),
                }
            )
        else:
            song_time = segment["song_start"] + (
                key_moment - segment["film_start"]
            ) * float(segment.get("speed", 1))
            rising = find_nearest_value(
                song_time,
                [item["trim_s"] for item in analysis.get("rising_boundaries", [])],
                1.5,
            )
            boundary = find_nearest_value(
                song_time, analysis["editable_boundaries_s"], 1.5
            ) or find_nearest_value(song_time, analysis.get("phrase_gaps_s", []), 0.6)
            just_returned = (
                abs(key_moment - segment["film_start"]) <= 0.3
                and segment is not segments[0]
            )
            if rising:
                note = t("check.message_045", part_1=rising[0], part_2=rising[1])
            elif boundary:
                note = t("check.message_046", part_1=boundary[0], part_2=boundary[1])
            else:
                note = t("check.message_047", part_1=format(song_time, ".1f"))
            if just_returned:
                note += t("check.message_048")
            results.append(
                {
                    "check_item": t("check.message_049"),
                    "passed": bool(rising or boundary),
                    "note": note,
                }
            )
    last_segment = segments[-1]
    # Check whether the ending reaches a phrase boundary or a quieter passage.
    song_end = last_segment["song_end"]
    analysis = track_analysis(last_segment["song_path"])
    if analysis:
        fade_out = float(
            last_segment.get("fade_out_s", cue_sheet.get("film_end_fade_s", 2.0))
        )
        boundaries = (
            analysis["editable_boundaries_s"]
            + analysis.get("phrase_gaps_s", [])
            + [analysis["audio_end_s"], analysis["duration_s"]]
        )
        in_window = [
            value
            for value in boundaries
            if song_end - fade_out - 0.5 <= value <= song_end + 0.3
        ]
        nearest_in_window = (
            round(min(in_window, key=lambda value: abs(value - song_end)), 2)
            if in_window
            else None
        )
        nearest = min(boundaries, key=lambda value: abs(value - song_end))
        song_signal = song_audio(last_segment["song_path"])
        end_index = int(song_end * SAMPLE_RATE)
        tail_loudness = rms_db(
            song_signal[
                max(0, end_index - int((fade_out + 1.5) * SAMPLE_RATE)) : max(
                    1, end_index - int(fade_out * SAMPLE_RATE)
                )
            ]
        )
        overall_loudness = rms_db(song_signal[np.abs(song_signal) > 0.0001])
        passed = bool(nearest_in_window) or tail_loudness <= overall_loudness - 6
        note = (
            t("check.message_050", part_1=song_end)
            + (
                t(
                    "check.message_051",
                    part_1=format(fade_out, ".1f"),
                    part_2=nearest_in_window,
                )
                if nearest_in_window
                else t(
                    "check.message_052",
                    part_1=nearest,
                    part_2=format(abs(nearest - song_end), ".1f"),
                )
            )
            + t(
                "check.message_055",
                part_1=t("check.message_053")
                if tail_loudness < overall_loudness
                else t("check.message_054"),
                part_2=format(abs(overall_loudness - tail_loudness), ".1f"),
            )
            + ("" if passed else t("check.message_056"))
        )
        results.append(
            {"check_item": t("check.message_057"), "passed": passed, "note": note}
        )
    else:
        results.append(
            {
                "check_item": t("check.message_058"),
                "passed": None,
                "note": t("check.message_059"),
            }
        )
    fills_film = (
        lay_report["music_film_ratio"] > 0.97
        and lay_report["music_in_s"] < 0.5
        and (not lay_report["pauses"])
    )
    if film_type in ("voiceover", "no_dialogue"):
        results.append(
            {
                "check_item": t("check.message_060"),
                "passed": True,
                "note": t(
                    "check.message_061",
                    part_1=format(lay_report["music_film_ratio"], ".0%"),
                    part_2=lay_report["music_in_s"],
                    part_3=len(lay_report["pauses"]),
                    part_4=i18n.display(film_type, "film_type"),
                ),
            }
        )
    else:
        results.append(
            {
                "check_item": t("check.message_062"),
                "passed": not fills_film,
                "note": t(
                    "check.message_063",
                    part_1=format(lay_report["music_film_ratio"], ".0%"),
                    part_2=lay_report["music_in_s"],
                    part_3=len(lay_report["pauses"]),
                )
                + (t("check.message_064") if fills_film else ""),
            }
        )
    # Check segment starts, ends before pauses, and the song side of jump cuts.
    cuts = [
        (
            t("check.message_065", part_1=index + 1),
            segment["song_start"],
            segment["song_path"],
        )
        for index, segment in enumerate(segments)
    ]
    cuts += [
        (
            t("check.message_066", part_1=index + 1),
            segment["song_end"],
            segment["song_path"],
        )
        for index, segment in enumerate(segments[:-1])
        if not (
            segments[index + 1].get("joins_previous_segment")
            and (not segments[index + 1].get("song_changes"))
        )
    ]
    cuts += [
        (
            t("check.message_067", part_1=item["at_s"]),
            item["from_song_s"],
            segment_at(item["at_s"])["song_path"],
        )
        for item in lay_report.get("jump_cuts", [])
    ]
    details = []
    for cut_name, value, path in cuts:
        analysis = track_analysis(path)
        if not analysis:
            details.append(
                {"cut_number": cut_name, "in_song_s": value, "at_boundary": None}
            )
            continue
        points = (
            analysis["editable_boundaries_s"]
            + [
                analysis["melody_entry_s"],
                0.0,
                analysis["audio_end_s"],
                analysis["duration_s"],
            ]
            + [item["trim_s"] for item in analysis.get("rising_boundaries", [])]
        )
        details.append(
            {
                "cut_number": cut_name,
                "in_song_s": value,
                "at_boundary": bool(
                    find_nearest_value(value, points, 1.5)
                    or find_nearest_value(value, analysis.get("phrase_gaps_s", []), 0.6)
                ),
            }
        )
    if all((item["at_boundary"] is None for item in details)):
        results.append(
            {
                "check_item": t("check.message_068"),
                "passed": None,
                "note": t("check.message_069"),
            }
        )
    else:
        off_boundary = [item for item in details if item["at_boundary"] is False]
        results.append(
            {
                "check_item": t("check.message_070"),
                "passed": not off_boundary,
                "note": t("check.message_071", part_1=len(details))
                + (
                    t("check.message_072")
                    if not off_boundary
                    else t("check.message_073")
                    + t("check.cut_separator").join(
                        (
                            t(
                                "check.message_074",
                                part_1=item["cut_number"],
                                part_2=item["in_song_s"],
                            )
                            for item in off_boundary
                        )
                    )
                    + t("check.message_075")
                ),
                "details": details,
            }
        )
    if key_moment is None:
        results.append(
            {
                "check_item": t("check.message_076"),
                "passed": None,
                "note": t("check.message_077"),
            }
        )
    else:
        # The three seconds on each side are a design reference, not a fit verdict.
        index = int(key_moment * SAMPLE_RATE)
        before = music_audio[max(0, index - 3 * SAMPLE_RATE) : index]
        after = music_audio[index : min(sample_count, index + 3 * SAMPLE_RATE)]
        silent_before = not np.any(
            np.abs(music_audio[max(0, index - SAMPLE_RATE) : index]) > 0.0001
        )
        has_after = np.any(np.abs(after) > 0.0001)
        if not has_after:
            results.append(
                {
                    "check_item": t("check.message_078"),
                    "passed": False,
                    "note": t("check.message_079", part_1=key_moment),
                }
            )
        elif silent_before:
            results.append(
                {
                    "check_item": t("check.message_080"),
                    "passed": True,
                    "note": t(
                        "check.message_081",
                        part_1=key_moment,
                        part_2=format(rms_db(after), ".1f"),
                    ),
                }
            )
        else:
            rises = rms_db(after) - rms_db(before)
            results.append(
                {
                    "check_item": t("check.message_082"),
                    "passed": bool(rises >= 4),
                    "note": t(
                        "check.message_083",
                        part_1=key_moment,
                        part_2=format(rms_db(before), ".1f"),
                        part_3=format(rms_db(after), ".1f"),
                        part_4=format(rises, "+.1f"),
                    )
                    + ("" if rises >= 4 else t("check.message_084")),
                }
            )
    limit = cue_sheet.get("fullness_limit")
    measurements = []
    # Scan used song passages in eight-second windows every four seconds.
    for segment in segments:
        song_signal = song_audio(segment["song_path"])
        start = segment["song_start"]
        while start < segment["song_end"] - 2:
            value = analyze_fullness(
                song_signal[
                    int(start * SAMPLE_RATE) : int(
                        min(start + 8, segment["song_end"]) * SAMPLE_RATE
                    )
                ],
                SAMPLE_RATE,
            )
            if value is not None:
                measurements.append(
                    (
                        value,
                        round(start, 1),
                        os.path.basename(os.path.dirname(segment["song_path"]))
                        if len(analysis_cache) > 1 or len(audio_cache) > 1
                        else "",
                    )
                )
            start += 4
    if not measurements:
        results.append(
            {
                "check_item": t("check.message_085"),
                "passed": None,
                "note": t("check.message_086"),
            }
        )
    else:
        fullest, where, which_song = max(measurements)
        least_full = min(measurements)[0]
        location = (
            t("check.song_title", title=which_song)
            if which_song
            else t("check.message_087")
        ) + t("check.message_088", part_1=where)
        if limit is None:
            results.append(
                {
                    "check_item": t("check.message_089"),
                    "passed": None,
                    "note": t(
                        "check.message_090",
                        part_1=format(least_full, ".0f"),
                        part_2=format(fullest, ".0f"),
                        part_3=location,
                    ),
                }
            )
        else:
            results.append(
                {
                    "check_item": t("check.message_091"),
                    "passed": bool(fullest <= float(limit)),
                    "note": t(
                        "check.message_092",
                        part_1=format(least_full, ".0f"),
                        part_2=format(fullest, ".0f"),
                        part_3=location,
                        part_4=limit,
                    )
                    + ("" if fullest <= float(limit) else t("check.message_093")),
                }
            )
    from common import analyze_texture

    # Only voiceover has one negative reference for roughness and brightness.
    candidate = analyze_texture(music_audio, SAMPLE_RATE)
    if candidate:
        measure_note = t(
            "check.message_094",
            part_1=candidate["roughness"],
            part_2=candidate["spectral_centroid_hz"],
            part_3=format(candidate["percussive_ratio"], ".0%"),
        )
        if film_type == "voiceover":
            agitated = (
                candidate["roughness"] >= 0.2
                and candidate["spectral_centroid_hz"] >= 2000
            )
            ending_note = (
                t("check.message_095")
                if agitated
                else t("check.message_096")
                if candidate["spectral_centroid_hz"] < 700
                else t("check.message_097")
            )
            results.append(
                {
                    "check_item": t("check.message_098"),
                    "passed": not agitated,
                    "note": measure_note + t("check.message_099") + ending_note,
                }
            )
        else:
            results.append(
                {
                    "check_item": t("check.message_100"),
                    "passed": None,
                    "note": measure_note + t("check.message_101"),
                }
            )
    else:
        results.append(
            {
                "check_item": t("check.message_102"),
                "passed": None,
                "note": t("check.message_103"),
            }
        )
    # Inspect only gain added while laying: exclude fades and the song's own dynamics.
    # Explicit cue-sheet steps and song changes are planned, except a step down
    # within ten seconds after the key moment.
    gain_curve = lay_report.get("gain_curve_db_per_0_5_s")
    per_line = lay_report.get("ducking_mode") == "per_line"
    if not gain_curve:
        results.append(
            {
                "check_item": t("check.message_104"),
                "passed": None,
                "note": t("check.message_105"),
            }
        )
    else:
        drops = []
        index = 1
        while index < len(gain_curve):
            if (
                gain_curve[index] is not None
                and gain_curve[index - 1] is not None
                and (gain_curve[index] < gain_curve[index - 1] - 0.05)
            ):
                first_index = index - 1
                while (
                    index < len(gain_curve)
                    and gain_curve[index] is not None
                    and (gain_curve[index] < gain_curve[index - 1] - 0.05)
                ):
                    index += 1
                drop = gain_curve[first_index] - gain_curve[index - 1]
                if drop >= 1.5:
                    drops.append((first_index * 0.5, (index - 1) * 0.5, round(drop, 1)))
            else:
                index += 1
        # Also catch unexpected upward jumps: a seam once jumped 6 dB and escaped a drop-only check.
        rises = []
        index = 1
        while index < len(gain_curve):
            if (
                gain_curve[index] is not None
                and gain_curve[index - 1] is not None
                and (gain_curve[index] > gain_curve[index - 1] + 0.05)
            ):
                first_index = index - 1
                while (
                    index < len(gain_curve)
                    and gain_curve[index] is not None
                    and (gain_curve[index] > gain_curve[index - 1] + 0.05)
                ):
                    index += 1
                if gain_curve[index - 1] - gain_curve[first_index] >= 1.5:
                    rises.append(
                        (
                            first_index * 0.5,
                            (index - 1) * 0.5,
                            round(gain_curve[index - 1] - gain_curve[first_index], 1),
                        )
                    )
            else:
                index += 1
        step_windows = [
            (item["at_s"] - float(item.get("ramp_s", 2.5)) - 0.6, item["at_s"] + 0.6)
            for segment in segments
            for item in segment.get("steps", [])
        ]
        change_windows = [
            (
                item["at_s"] - item["seam_s"] / 2 - 0.6,
                item["at_s"] + item["seam_s"] / 2 + 0.6,
            )
            for item in lay_report.get("song_changes", [])
        ]
        planned = [
            event
            for event in drops
            if any(
                (
                    start <= event[0] and event[1] <= end
                    for start, end in step_windows + change_windows
                )
            )
        ]
        unplanned = [event for event in drops if event not in planned]
        # A planned step down within ten seconds after the key moment is still too early.
        too_early = [
            event
            for event in planned
            if key_moment is not None
            and key_moment <= event[0] < key_moment + 10
            and any(
                (start <= event[0] and event[1] <= end for start, end in step_windows)
            )
        ]
        note = t("check.message_106", part_1=len(drops)) + (
            t("check.drop_open")
            + t("check.cut_separator").join(
                (
                    t("check.message_107", part_1=start, part_2=end, part_3=distance)
                    for start, end, distance in drops
                )
            )
            + t("check.drop_close")
            if drops
            else ""
        )
        if planned:
            note += t("check.message_108", part_1=len(planned))
        unplanned_rises = [
            event
            for event in rises
            if not any(
                (
                    start <= event[0] and event[1] <= end
                    for start, end in step_windows + change_windows
                )
            )
        ]
        if unplanned_rises:
            note += t("check.message_109") + t("check.cut_separator").join(
                (
                    t("check.message_110", part_1=start, part_2=end, part_3=distance)
                    for start, end, distance in unplanned_rises
                )
            )
            unplanned = unplanned + unplanned_rises
        if per_line:
            results.append(
                {
                    "check_item": t("check.message_111"),
                    "passed": None,
                    "note": note + t("check.message_112"),
                }
            )
        else:
            if unplanned:
                note += t("check.message_113")
            if too_early:
                note += t("check.message_114")
            results.append(
                {
                    "check_item": t("check.message_115"),
                    "passed": not unplanned and (not too_early),
                    "note": note,
                }
            )
    loudness = lay_report.get("output_loudness") or {}
    if film_type == "voiceover":
        average = lay_report.get("average_dialogue_above_music_db")
        phone = "phone" in lay_report.get("dialogue_music_difference_method", "")
        maximum = float(
            cue_sheet.get("voiceover_above_music_max_db", 17 if phone else 12)
        )
        target = lay_report.get("target_output_loudness_lufs")
        if average is None:
            results.append(
                {
                    "check_item": t("check.message_117"),
                    "passed": None,
                    "note": t("check.message_118"),
                }
            )
        else:
            target_met = (
                target is None
                or loudness.get("LUFS") is None
                or abs(loudness["LUFS"] - target) <= 1.5
            )
            results.append(
                {
                    "check_item": t("check.message_119"),
                    "passed": bool(average <= maximum and target_met),
                    "note": t(
                        "check.message_120",
                        part_1=average,
                        part_2=format(maximum, ".0f"),
                    )
                    + (
                        t("check.message_121")
                        + str(
                            lay_report.get("average_dialogue_above_music_full_band_db")
                        )
                        if phone
                        else ""
                    )
                    + t("check.message_122", part_1=loudness.get("LUFS"))
                    + (
                        t("check.message_123", part_1=format(target, ".0f"))
                        if target is not None
                        else ""
                    )
                    + t("check.message_124", part_1=loudness.get("true_peak_dbtp"))
                    + ("" if average <= maximum else t("check.message_125"))
                    + ("" if target_met else t("check.message_126")),
                }
            )
    elif film_type == "no_dialogue":
        target = lay_report.get("target_output_loudness_lufs")
        if target is None or loudness.get("LUFS") is None:
            results.append(
                {
                    "check_item": t("check.message_127"),
                    "passed": None,
                    "note": t("check.message_128", part_1=loudness.get("LUFS")),
                }
            )
        # Old reports lack mix_mode; only an applied warning establishes this legacy mode.
        elif lay_report.get("mix_mode") == "live_sound_leads" or (
            "mix_mode" not in lay_report
            and any(
                (
                    item.startswith(LEGACY_AMBIENT_WARNING_PREFIX)
                    for item in lay_report.get("warnings", [])
                )
            )
        ):
            results.append(
                {
                    "check_item": t("check.message_131"),
                    "passed": None,
                    "note": t(
                        "check.message_132",
                        part_1=loudness["LUFS"],
                        part_2=loudness.get("true_peak_dbtp"),
                        part_3=format(target, ".0f"),
                    ),
                }
            )
        elif lay_report.get("mix_mode") == "same_loudness_as_original" or (
            "mix_mode" not in lay_report
            and lay_report.get("original_audio_analysis", {}).get(
                "original_audio_loudness_db"
            )
            is not None
            and any(
                (
                    LEGACY_EQUAL_LOUDNESS_WARNING_TEXT in item
                    for item in lay_report.get("warnings", [])
                )
            )
        ):
            results.append(
                {
                    "check_item": t("check.message_135"),
                    "passed": None,
                    "note": t(
                        "check.message_136",
                        part_1=loudness["LUFS"],
                        part_2=loudness.get("true_peak_dbtp"),
                        part_3=format(target, ".0f"),
                    ),
                }
            )
        else:
            passed = abs(loudness["LUFS"] - target) <= 1.5 and (
                loudness.get("true_peak_dbtp") is None
                or loudness["true_peak_dbtp"] <= -0.5
            )
            results.append(
                {
                    "check_item": t("check.message_137"),
                    "passed": bool(passed),
                    "note": t(
                        "check.message_138",
                        part_1=loudness["LUFS"],
                        part_2=format(target, ".0f"),
                        part_3=loudness.get("true_peak_dbtp"),
                    )
                    + (
                        t(
                            "check.message_139",
                            part_1=-lay_report["max_limiter_reduction_db"],
                        )
                        if lay_report.get("max_limiter_reduction_db")
                        else ""
                    ),
                }
            )
    else:
        results.append(
            {
                "check_item": t("check.message_140"),
                "passed": True,
                "note": t(
                    "check.message_141",
                    part_1=loudness.get("LUFS"),
                    part_2=loudness.get("true_peak_dbtp"),
                )
                + (
                    t(
                        "check.message_142",
                        part_1=lay_report["average_dialogue_above_music_db"],
                    )
                    if lay_report.get("average_dialogue_above_music_db") is not None
                    else ""
                ),
            }
        )
    film_analysis_path = cue_sheet.get("film_analysis")
    if not film_analysis_path or not os.path.exists(
        os.path.expanduser(film_analysis_path)
    ):
        results.append(
            {
                "check_item": t("check.message_143"),
                "passed": None,
                "note": t("check.message_144"),
            }
        )
    else:
        cut_times = i18n.load_path(film_analysis_path).get("cut_times_s", [])
        # An early visual cut with the accent following is less conspicuous than
        # a late cut: allow 0.12 s early or 0.04 s late, as in beat_match.py.
        early, late = (
            float(cue_sheet.get("beat_match_early_s", 0.12)),
            float(cue_sheet.get("beat_match_late_s", 0.04)),
        )
        per_segment = []
        for segment in segments:
            analysis = track_analysis(segment["song_path"])
            segment_cuts = np.array(
                [
                    item
                    for item in cut_times
                    if segment["film_start"] + 0.3
                    <= item
                    <= segment["actual_film_end"] - 0.3
                ]
            )
            if (
                not analysis
                or len(segment_cuts) < 4
                or (not analysis.get("has_clear_beat"))
            ):
                continue
            beats = segment["film_start"] + (
                np.array(analysis["beat_times_s"]) - segment["song_start"]
            ) / float(segment.get("speed", 1))
            index = np.searchsorted(beats, segment_cuts)
            next_beat = beats[np.clip(index, 0, len(beats) - 1)] - segment_cuts
            previous_beat = segment_cuts - beats[np.clip(index - 1, 0, len(beats) - 1)]
            aligned = (next_beat >= 0) & (next_beat <= early) | (previous_beat >= 0) & (
                previous_beat <= late
            )
            beat_gap = float(np.median(np.diff(beats)))
            per_segment.append(
                (
                    len(segment_cuts),
                    int(aligned.sum()),
                    min(1.0, (early + late) / beat_gap),
                )
            )
        if not per_segment:
            results.append(
                {
                    "check_item": t("check.message_145"),
                    "passed": None,
                    "note": t("check.message_146"),
                }
            )
        else:
            total = sum((item[0] for item in per_segment))
            nearest_in_window = sum((item[1] for item in per_segment))
            chance = sum((item[0] * item[2] for item in per_segment)) / total
            results.append(
                {
                    "check_item": t("check.message_147"),
                    "passed": bool(nearest_in_window / total >= chance + 0.25),
                    "note": t(
                        "check.message_148",
                        part_1=total,
                        part_2=nearest_in_window,
                        part_3=format(nearest_in_window / total, ".0%"),
                        part_4=format(chance, ".0%"),
                    ),
                }
            )
    item_number = lambda item: item["check_item"].split(" ")[0]
    for item in results:
        item["class_label"] = CHECK_CATEGORIES.get(item_number(item), "warnings")
    results.sort(
        key=lambda item: (
            {"hard_faults": 0, "warnings": 1, "pairing": 2, "design_checks": 3}[
                item["class_label"]
            ],
            int(item_number(item)),
        )
    )
    report = {
        "cue_sheet": os.path.abspath(cue_sheet_path),
        "film_type": film_type,
        "results": results,
        "lay_warnings": lay_report.get("warnings", []),
        "hard_faults_failed": [
            item["check_item"]
            for item in results
            if item["class_label"] == "hard_faults" and item["passed"] is False
        ],
        "hard_faults_unmeasured": [
            item["check_item"]
            for item in results
            if item["class_label"] == "hard_faults" and item["passed"] is None
        ],
        "unmeasurable": t("check.message_150"),
        "release_status": t("check.message_151"),
        "approval_required": True,
        "human_approved": False,
    }
    # For other programs: the same facts under names and values that never change with the interface language.
    report["machine"] = {
        "hard_fault_numbers_failed": [int(item_number(item)) for item in results
                                      if item["class_label"] == "hard_faults" and item["passed"] is False],
        "hard_fault_numbers_unmeasured": [int(item_number(item)) for item in results
                                          if item["class_label"] == "hard_faults" and item["passed"] is None],
        "film_type_token": film_type,
        "needs_human_approval": True,
        "human_approved_flag": False,
    }
    # Downstream automation always sees approval as required and not yet granted.
    # Exit status zero means no measured hard fault failed; it never authorizes release.
    save(report, out_path(output_base, "self_check"))
    return report


def format_check_status(item):
    """Format the check result with the original column alignment."""
    if item["class_label"] == "design_checks":
        return {
            True: t("check.message_153"),
            False: t("check.message_154"),
            None: t("check.message_155"),
        }[item["passed"]]
    if item["class_label"] == "warnings":
        return {
            True: t("check.message_156"),
            False: t("check.message_157"),
            None: t("check.message_158"),
        }[item["passed"]]
    if item["class_label"] == "pairing":
        return {
            True: t("check.message_159"),
            False: t("check.message_160"),
            None: t("check.message_161"),
        }[item["passed"]]
    return {
        True: t("check.message_162"),
        False: t("check.message_163"),
        None: t("check.message_164"),
    }[item["passed"]]


def print_check_report(report):
    print(
        t(
            "check.message_165",
            part_1=i18n.display(report.get("film_type"), "film_type"),
        )
    )
    for item in report["results"]:
        print(
            t(
                "check.report_line",
                status=format_check_status(item),
                category=i18n.display(item["class_label"], "class_label"),
                check_item=item["check_item"],
                note=item["note"],
            )
        )
    print(
        t("check.message_166", part_1=len(report["hard_faults_failed"]))
        + (
            t("check.message_167", part_1=len(report["hard_faults_unmeasured"]))
            if report["hard_faults_unmeasured"]
            else ""
        )
        + t("check.summary_period")
    )
    print(t("check.message_168"))
    if report.get("release_status"):
        print(t("check.message_169") + report["release_status"])


def get_exit_code(report):
    """Return 1 only when a hard fault failed; unmeasured checks do not fail."""
    return 1 if report.get("hard_faults_failed") else 0


if __name__ == "__main__":
    report = check_mix(sys.argv[1])
    print_check_report(report)
    sys.exit(get_exit_code(report))
