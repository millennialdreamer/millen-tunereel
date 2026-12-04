"""Lay music under a film according to a cue sheet. Use a song in segments, pause it,
skip part of it, switch songs, or set a fixed level for each segment.
Three film types have their own level rules: drama with dialogue, continuous voiceover,
and films with no dialogue. Omit "film_type" to detect it from the original audio.

Usage:
  python tools/bgm.py lay <cue_sheet.json>      (normally use `python tools/bgm.py preview`, which runs the self-check next)
  Every field is documented in references/07_cue_sheet_format.md; this is a short reminder.

Cue sheet (JSON):
{
  "film": "path to the film (video or audio, including video without an audio track)",
  "song": "path to the song (used unless a segment specifies its own song)",
  "segments": [ {"film_start": 0, "film_end": 38.75, "song_start": 1.0},      <- film 0–38.75s uses the song from 1.0s
                {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0} ], <- a gap between segments pauses the music
     Each segment can also specify:
       "song"       Use another song here (for a film that uses two or three songs in succession).
       "speed"      1.03 is 3% faster at the same pitch. Use only to align beats with cuts. Up to 3% is safe,
                    3–5% raises a warning, and over 5% is easy to hear. Give "song_start" in seconds of the original song.
       "fade_in_s" "fade_out_s" (seconds)
       "gain_db"    Raise or lower this segment by a few dB relative to the others. In segments with dialogue,
                    the tightest line determines the final level, so the gain may be inaudible.
       "steps": [{"at_s": 47.3, "ramp_s": 2.5, "drop_db": 4, "why": "scene change"}]
                    Make a gradual, planned change in level. "at_s" is when the change finishes, after a ramp lasting "ramp_s" seconds.
                    Omit "drop_db" to let the dialogue lines at the next level set it (it may stay up).
                    A negative value raises the level, as far as the dialogue allows.
     To skip part of a song, set the next "film_start" to the previous "film_end" (no gap) and set
     "song_start" to the destination. The join crossfades automatically ("seam_s" defaults to 0.3).
     To change songs without a gap, again set "film_start" to the preceding "film_end" and give the new segment
     its own "song". The two songs overlap ("seam_s" defaults to 2. Try 2–3 for slow songs without drums,
     or 0.1 for a hard cut between songs with a beat).
  "film_type": "drama" | "voiceover" | "no_dialogue"    Omit to detect it (speech in at least 60% of the film counts as voiceover;
                                                         no detected speech counts as no dialogue).
  "subtitles": "path to SRT"   or   "dialogue_windows": [[start, end], …]
        Omit both to detect speech in the original audio with PANNs. Detected lines receive the same protection.
        It may miss quiet speech or speech masked by music. The report marks the source as "auto_detected".
        Original sounds to protect (a door closing, a distant line) can also go in "dialogue_windows".
  "original_audio": "keep" (default) | "mute"    "mute" silences the film's own sound (for film edits or audio that already
        contains music). "original_audio_gain_db" raises or lowers the entire original track.
  "ducking_mode": "whole_segment"    Default. Each segment has a fixed level independent of individual lines
        (listeners found per-line ducking uneven). The older "per_line" mode ducks each line and comes back up afterward.
  — Level defaults by film type (all can be overridden in the cue sheet) —
    drama:    "dialogue_above_music_min_db": 15 (starting value from one animated short-drama series' delivery spec;
              other films have been tried at 10), "music_floor_db": -14
    voiceover: "dialogue_above_music_min_db": 10.5, "music_floor_db": -13
              Both numbers apply to the band a phone can reproduce (above 200 Hz). The full-range figures are 6 and 8:
              listeners found music 16 dB down too quiet. The revision measured 8 dB down full-range and drew no further
              complaint. The song lost 6 dB below 200 Hz, the voiceover only 1 dB, giving 10.5 and 13 in the phone band.
              This keeps bass-heavy songs from measuring loud enough yet sounding quiet on a phone.
              "output_loudness_lufs": -14 (adjust voiceover and music together to this loudness and limit the peaks;
              use null to skip the adjustment).
              "vocal_space_cut_db": 3 (cut the music slightly around 2.5 kHz, the most important speech band, so it can
              play louder without obscuring the voiceover. Use 0 for no cut).
    no_dialogue: "output_loudness_lufs": -14 (music leads, so use platform loudness. If the original audio is kept and
                 is already loud, match its loudness and issue a warning).
              "ambient_audio_leads": true   No speech, but the film's own sound is what matters (cooking, skateboard wheels,
                 game effects, street sounds). Lay the music underneath it.
                 "music_below_ambient_db": 6 (an untested starting value), then adjust the original audio and music together
                 to "output_loudness_lufs". Set "original_audio" to "keep".
                 Use 0 to match steady location sound (streets, wheels), or -8 for music 8 dB above the average level
                 of peaky location sound (a knife, a cat's meow, game effects). At equal levels these peaky sounds only
                 allow -21 to -24 LUFS overall, and the music disappears on a phone. With music 8 dB above, the mix can
                 reach about -17 LUFS and the peaks still stand out. Both settings are untested on a full mix.
              The older "music_loudness_without_dialogue_db": -20 still applies when supplied.
  "starting_ducking_db": 8        Used only with "per_line".
  "film_start_fade_s": 1.5, "film_end_fade_s": 2.0, "pre_pause_fade_s": 0.25, "resume_fade_in_s": 0.03,
  "stabilize_first": false        Off by default. When on, flattens the song's dynamics (up to 9 dB boost or 6 dB cut)
                                 and suppresses its own builds.
  "key_moment": 45.0              Used by the self-check only (omit if there is no such moment).
  "fullness_limit": 50            Used by the self-check only (the fullest sound accepted for this series;
                                 see section seven of references/04_texture_dictionary.md).
  "out": "output path (.mp4 includes picture; .wav/.m4a are audio only)"
}
Outputs: finished film or audio track, <out>.music.wav (the laid music alone for self-checking),
and <out>.lay_report.json (read its "warnings").
"""

import os
import subprocess
import sys
import tempfile
import i18n
from i18n import t, tprint as print
import numpy as np
from common import (
    load_cue_sheet,
    OUTPUT_NAMES,
    find_existing,
    out_path,
    load,
    load_atempo,
    rms_db,
    read_subtitles,
    merge_dialogue_windows,
    has_video_track,
    save,
    analyze_original_audio,
    analyze_loudness,
    analyze_loudness_array,
    filter_phone_audible_audio,
)

SR = 48000
FILM_TYPE_DEFAULTS = {
    "drama": {"dialogue_above_music_min_db": 15, "music_floor_db": -14},
    "voiceover": {"dialogue_above_music_min_db": 10.5, "music_floor_db": -13},
    "no_dialogue": {"dialogue_above_music_min_db": 10, "music_floor_db": -14},
}


def apply_vocal_ducking_eq(B, cut_db, center_hz=2500.0, Q=0.9):
    """Cut a broad, shallow notch in the music around the main speech band (2.5 kHz), leaving bass and treble alone."""
    from scipy.signal import lfilter

    amplitude = 10 ** (-abs(cut_db) / 40)
    w0 = 2 * np.pi * center_hz / SR
    alpha = np.sin(w0) / (2 * Q)
    numerator = np.array([1 + alpha * amplitude, -2 * np.cos(w0), 1 - alpha * amplitude])
    denominator = np.array([1 + alpha / amplitude, -2 * np.cos(w0), 1 - alpha / amplitude])
    return lfilter(numerator / denominator[0], denominator / denominator[0], B, axis=0).astype(
        np.float32
    )


def build_ducking_curve(t, windows, db, fade_in_s=0.6, fade_out_s=1.0):
    attenuation = np.zeros(len(t), np.float32)
    for start, end in windows:
        weight = np.zeros(len(t), np.float32)
        weight[(t >= start) & (t <= end)] = 1
        ramp = (t >= start - fade_in_s) & (t < start)
        weight[ramp] = 0.5 - 0.5 * np.cos(np.pi * (t[ramp] - (start - fade_in_s)) / fade_in_s)
        ramp = (t > end) & (t <= end + fade_out_s)
        weight[ramp] = 0.5 + 0.5 * np.cos(np.pi * (t[ramp] - end) / fade_out_s)
        attenuation = np.maximum(attenuation, weight * db)
    return attenuation


def smooth_signal(x, window_s):
    width = max(1, int(window_s * 100))
    return np.convolve(x, np.ones(width) / width, "same")


def stabilize_music_level(B, window_s=1.5, smoothing_s=2.0, max_boost_db=9.0, max_cut_db=6.0):
    mono = B.mean(axis=1)
    hop = SR // 100
    frame_count = len(mono) // hop
    if frame_count < 10:
        return B
    power = (mono[: frame_count * hop].reshape(frame_count, hop) ** 2).mean(axis=1)
    level_db = 10 * np.log10(smooth_signal(power, window_s) + 1e-12)
    active = level_db > -50
    if not active.any():
        return B
    gain_db = np.clip(np.median(level_db[active]) - level_db, -max_cut_db, max_boost_db)
    gain_db[~active] = 0
    gain_db = smooth_signal(gain_db, smoothing_s)
    sample_gain_db = np.interp(np.arange(len(mono)), np.arange(frame_count) * hop + hop / 2, gain_db)
    return B * (10 ** (sample_gain_db / 20))[:, None].astype(np.float32)


def align_transition_seam(S1, p1, S2, p2, search_range_s=0.5, lookahead_s=2.5):
    """Match the groove across a jump cut so a song with a clear pulse does not stumble.
    Compare the onset profile of the next few seconds at the original position against each
    frame within half a second of the destination, and choose the closest match.
    Return the shift in seconds and the similarity before and after shifting. Scores span
    0–1. Low scores throughout mean there is no clear groove to align."""
    import librosa

    hop = 220
    fps = 22050 / hop

    def onset_profile(x):
        mono = librosa.resample(np.ascontiguousarray(x.mean(axis=1)), orig_sr=SR, target_sr=22050)
        onsets = librosa.onset.onset_strength(y=mono, sr=22050, hop_length=hop)
        return onsets - onsets.mean()

    lookbehind_samples = int(0.5 * SR)
    lookahead_samples = int(lookahead_s * SR)
    radius = int(search_range_s * SR)
    if (
        p1 - lookbehind_samples < 0
        or p1 + lookahead_samples > len(S1)
        or p2 - lookbehind_samples - radius < 0
        or p2 + lookahead_samples + radius > len(S2)
    ):
        return 0.0, None, None
    reference = onset_profile(S1[p1 - lookbehind_samples : p1 + lookahead_samples])
    search_profile = onset_profile(
        S2[p2 - lookbehind_samples - radius : p2 + lookahead_samples + radius]
    )
    n = len(reference)
    correlations = []
    for k in range(0, len(search_profile) - n + 1):
        candidate = search_profile[k : k + n]
        correlations.append(
            float(
                np.dot(reference, candidate)
                / (np.linalg.norm(reference) * np.linalg.norm(candidate) + 1e-9)
            )
        )
    correlations = np.array(correlations)
    center_index = int(round(search_range_s * fps))
    center_index = min(center_index, len(correlations) - 1)
    k = int(np.argmax(correlations))
    return (k - center_index) / fps, float(correlations[center_index]), float(correlations[k])


def lay_music(cue_sheet_path):
    sheet = load_cue_sheet(cue_sheet_path)
    for field in i18n.unknown_fields(cue_sheet_path):
        print(t("lay.unknown_field", field=field))
    film_path, output_path = os.path.expanduser(sheet["film"]), os.path.expanduser(sheet["out"])
    original_audio = load(film_path, SR, 2)
    warnings = []
    warned = set()
    try:
        from common import get_duration

        media_duration = get_duration(film_path)
        if (
            media_duration - len(original_audio) / SR > 1.0
        ):  # Pad a short audio track to the picture duration, or a fault in the input file would truncate the film.
            warnings.append(
                t(
                    "lay.short_audio_track",
                    audio_s=f"{len(original_audio) / SR:.1f}",
                    film_s=f"{media_duration:.1f}",
                    silent_s=f"{media_duration - len(original_audio) / SR:.1f}",
                )
            )
            original_audio = np.concatenate(
                [
                    original_audio,
                    np.zeros(
                        (int(media_duration * SR) - len(original_audio), original_audio.shape[1]),
                        original_audio.dtype,
                    ),
                ]
            )
    except Exception:
        pass
    if (
        len(original_audio) and float(np.abs(original_audio).max()) > 1.0
    ):  # A heavily compressed source may decode above full scale. Players already clip these peaks, so use the clipped signal without turning down the entire film.
        if sheet.get("original_audio") != "mute":  # Nothing to warn about when the original audio is not in the mix.
            warnings.append(
                t("lay.source_clipped", peak_db=f"{20 * np.log10(float(np.abs(original_audio).max())):.1f}")
            )
        original_audio = np.clip(original_audio, -1.0, 1.0)
    n = len(original_audio)
    time_axis = np.arange(n) / SR
    film_duration = n / SR

    # Listen to the original audio for speech and existing music.
    audio_analysis = analyze_original_audio(film_path)
    audio_summary = {k: v for k, v in audio_analysis.items() if k != "per_0_5_s"}
    mute_original = sheet.get("original_audio") == "mute"
    lines = []
    dialogue_source = "not_found"
    if sheet.get("subtitles"):
        lines = [
            (line["start"], line["end"])
            for line in read_subtitles(os.path.expanduser(sheet["subtitles"]))
        ]
        dialogue_source = "subtitles"
        if not lines:
            warnings.append(
                t("lay.empty_subtitles", path=sheet["subtitles"])
            )  # An empty subtitle file gives no evidence that the film is silent.
    elif sheet.get("dialogue_windows"):
        lines = [tuple(x) for x in sheet["dialogue_windows"]]
        dialogue_source = "dialogue_windows"
    invalid_windows = [(a, b) for a, b in lines if not (0 <= a < b) or a >= film_duration]
    if invalid_windows:
        raise SystemExit(
            t("lay.invalid_dialogue_times")
            + t("lay.span_separator").join(
                (t("lay.span", start=a, end=b) for a, b in invalid_windows[:5])
            )
        )
    if lines:
        pass
    elif (
        audio_analysis.get("speech_windows")
        and sheet.get("film_type") != "no_dialogue"
        and not mute_original
    ):
        lines = [tuple(x) for x in audio_analysis["speech_windows"]]
        dialogue_source = "auto_detected"
        warnings.append(
            t("lay.detected_dialogue", count=len(lines), ratio=f"{audio_analysis['speech_ratio']:.0%}")
        )
    else:
        lines = []
        dialogue_source = "not_found"
    unprotected_windows = []
    if (
        not lines
        and audio_analysis.get("speech_windows")
        and sheet.get("film_type") == "no_dialogue"
        and not mute_original
    ):
        # Music leads on an explicit no-dialogue sheet. Keep its level, but record speech we detected and left unprotected.
        unprotected_windows = [
            [round(float(a), 2), round(float(b), 2)] for a, b in audio_analysis["speech_windows"]
        ]
        warnings.append(
            t("lay.unprotected_speech", count=len(unprotected_windows))
            + t("lay.span_separator").join(
                (
                    t("lay.span_seconds", start=f"{a:.1f}", end=f"{b:.1f}")
                    for a, b in unprotected_windows[:6]
                )
            )
            + (t("lay.ellipsis") if len(unprotected_windows) > 6 else "")
            + t("lay.unprotected_speech_advice")
        )
    if mute_original:
        lines = []
    speech_fraction = sum(b - a for a, b in lines) / max(film_duration, 1e-6)
    # Below 10% speech coverage, treat music as the lead and protect the few dialogue lines separately so they do not quiet the whole film.
    # On 11-29, scoring a car ad with a single closing voiceover line as drama produced only -27.5 LUFS.
    film_type = sheet.get("film_type") or (
        "no_dialogue"
        if speech_fraction < 0.10
        else ("voiceover" if speech_fraction >= 0.6 else "drama")
    )
    if film_type not in FILM_TYPE_DEFAULTS:
        shown_type = (
            i18n.display(film_type, "film_type") if film_type in i18n.catalog()["values"] else film_type
        )
        raise SystemExit(t("lay.invalid_film_type", film_type=shown_type))
    music_leads = (
        film_type == "no_dialogue"
    )  # Set music-led films by output loudness rather than dialogue level.
    cache_filename, legacy_cache_filename = OUTPUT_NAMES["audio"]
    legacy_cache_prefix = os.path.splitext(legacy_cache_filename)[0] + "."

    def song_name(path):
        filename = os.path.basename(path)
        if filename == cache_filename or filename.startswith(legacy_cache_prefix):
            return os.path.basename(os.path.dirname(path))
        return filename

    if not audio_analysis.get("not_measured"):
        if audio_analysis["original_audio_music_ratio"] > 0.3 and not mute_original:
            warnings.append(
                t("lay.existing_music", ratio=f"{audio_analysis['original_audio_music_ratio']:.0%}")
            )
        if (
            dialogue_source in ("subtitles", "dialogue_windows")
            and audio_analysis.get("speech_windows")
            and not mute_original
        ):
            # Report essentially uncovered windows. Partial coverage often reflects small offsets between subtitles and speech onset.
            uncovered = [
                window
                for window in audio_analysis["speech_windows"]
                if window[1] - window[0] >= 1.5
                and sum(max(0, min(window[1], b + 0.5) - max(window[0], a - 0.5)) for a, b in lines)
                < 0.3 * (window[1] - window[0])
            ]
            if uncovered:
                warnings.append(
                    t("lay.uncovered_speech")
                    + t("lay.span_separator").join(
                        (
                            t("lay.span_seconds", start=f"{a:.1f}", end=f"{b:.1f}")
                            for a, b in uncovered[:6]
                        )
                    )
                )
    elif not lines and not mute_original and sheet.get("film_type") != "no_dialogue":
        warnings.append(t("lay.speech_detection_failed", reason=audio_analysis["not_measured"]))
    if mute_original:
        original_audio = np.zeros_like(original_audio)
    elif sheet.get("original_audio_gain_db"):
        original_audio = original_audio * np.float32(
            10 ** (float(sheet["original_audio_gain_db"]) / 20)
        )

    # Place the songs.
    if not sheet.get("segments"):
        raise SystemExit(t("lay.empty_segments"))
    segments = sorted(sheet["segments"], key=lambda segment: segment["film_start"])
    songs = {}
    for i, segment in enumerate(segments):
        if not (0 <= segment["film_start"] < segment["film_end"]):
            raise SystemExit(
                t(
                    "lay.invalid_segment_bounds",
                    segment=i + 1,
                    start=segment["film_start"],
                    end=segment["film_end"],
                )
            )
        if segment["film_start"] >= film_duration:
            raise SystemExit(
                t(
                    "lay.segment_past_end",
                    segment=i + 1,
                    start=segment["film_start"],
                    duration=f"{film_duration:.1f}",
                )
            )
        if i > 0 and segment["film_start"] < segments[i - 1]["film_end"] - 0.06:
            raise SystemExit(
                t(
                    "lay.overlapping_segments",
                    previous=i,
                    following=i + 1,
                    end=segments[i - 1]["film_end"],
                    start=segment["film_start"],
                )
            )
        # Check numeric input here so a typo in the sheet produces a clear error.
        try:
            song_start, segment_speed = (
                float(segment.get("song_start", 0)),
                float(segment.get("speed", sheet.get("speed", 1.0))),
            )
        except (TypeError, ValueError):
            raise SystemExit(t("lay.non_numeric_segment", segment=i + 1))
        if not (song_start >= 0 and np.isfinite(song_start)):
            raise SystemExit(
                t("lay.invalid_song_start", segment=i + 1, start=segment.get("song_start"))
            )
        if not (0.5 <= segment_speed <= 2.0):
            raise SystemExit(t("lay.invalid_speed", segment=i + 1, speed=f"{segment_speed:g}"))
        segment.setdefault("song_start", 0)
        for x in segment.get("steps", []):
            if not isinstance(x, dict) or "at_s" not in x:
                raise SystemExit(t("lay.invalid_step", segment=i + 1))
            if not (segment["film_start"] < float(x["at_s"]) < min(segment["film_end"], film_duration)):
                raise SystemExit(
                    t(
                        "lay.step_outside_segment",
                        segment=i + 1,
                        at=x["at_s"],
                        start=segment["film_start"],
                        end=min(segment["film_end"], round(film_duration, 2)),
                    )
                )
            if float(x.get("ramp_s", 2.5)) < 0:
                raise SystemExit(t("lay.negative_ramp", segment=i + 1, at=x["at_s"]))
    for i, segment in enumerate(segments):
        song_path = segment.get("song") or sheet.get("song")
        if not song_path:
            raise SystemExit(t("lay.missing_song", segment=i + 1))
        song_path = os.path.expanduser(song_path)
        speed = float(segment.get("speed", sheet.get("speed", 1.0)))
        if abs(speed - 1) > 0.03 and f"speed{song_path}{speed}" not in warned:
            warned.add(f"speed{song_path}{speed}")
            warnings.append(
                t("lay.speed_change", segment=i + 1, percent=f"{(speed - 1) * 100:+.1f}")
                + (t("lay.speed_over_five") if abs(speed - 1) > 0.05 else t("lay.speed_three_to_five"))
            )
        k = (song_path, round(speed, 5))
        if k not in songs:
            song_file = (
                find_existing(os.path.dirname(song_path), "audio")
                if os.path.basename(song_path) in OUTPUT_NAMES["audio"]
                else song_path
            )
            song_audio = load_atempo(song_file, SR, 2, speed)
            songs[k] = (
                stabilize_music_level(song_audio) if sheet.get("stabilize_first", False) else song_audio
            )  # Since 11-29, stabilization defaults off to preserve the song's own builds.
        song_audio = songs[k]
        a, b = int(segment["film_start"] * SR), min(n, int(segment["film_end"] * SR))
        song_sample = int(segment["song_start"] / speed * SR)
        # For adjacent segments of the same song, nudge song_start a fraction of a second to align the groove. Set beat_match_jump_cuts to false to disable.
        if (
            i > 0
            and abs(segment["film_start"] - segments[i - 1]["film_end"]) < 0.06
            and segments[i - 1]["_song_key"] == k
            and segment.get("beat_match_jump_cuts", sheet.get("beat_match_jump_cuts", True))
        ):
            shift_s, similarity_before, similarity_after = align_transition_seam(
                song_audio,
                segments[i - 1]["_song_sample"] + segments[i - 1]["_length"],
                song_audio,
                song_sample,
            )
            if similarity_after is not None:
                if (
                    similarity_after >= 0.45
                    and similarity_after - similarity_before >= 0.1
                    and abs(shift_s) > 0.015
                ):
                    song_sample += int(shift_s * SR)
                    segment["song_start_from_cue_sheet"] = segment["song_start"]
                    segment["song_start"] = round(song_sample / SR * speed, 3)
                    segment["seam_alignment"] = {
                        "shifted_s": round(shift_s, 2),
                        "rhythm_similarity_before_shift": round(similarity_before, 2),
                        "after_shift": round(similarity_after, 2),
                    }
                    warnings.append(
                        t(
                            "lay.seam_aligned",
                            segment=i + 1,
                            before=segment["song_start_from_cue_sheet"],
                            after=segment["song_start"],
                            original_score=f"{similarity_before:.2f}",
                            aligned_score=f"{similarity_after:.2f}",
                        )
                    )
                else:
                    segment["seam_alignment"] = {
                        "shifted_s": 0,
                        "rhythm_similarity": round(similarity_before, 2),
                        "best_similarity_only": round(similarity_after, 2),
                    }
                    if similarity_after >= 0.45 and similarity_before < 0.3:
                        pass
                    elif similarity_after < 0.3 and similarity_before < 0.3:
                        segment["seam_alignment"]["note"] = t("lay.no_shared_groove")
        length = min(b - a, len(song_audio) - song_sample)
        if length <= 0:
            raise SystemExit(
                t(
                    "lay.song_too_short",
                    segment=i + 1,
                    start=segment["song_start"],
                    duration=f"{len(song_audio) / SR * speed:.1f}",
                )
            )
        if length < (b - a) - int(0.2 * SR):
            warnings.append(
                t(
                    "lay.song_runs_out",
                    segment=i + 1,
                    end=f"{(a + length) / SR:.1f}",
                    planned_end=segment["film_end"],
                    missing_s=f"{(b - a - length) / SR:.1f}",
                )
            )
        segment["_song_key"], segment["_start_sample"], segment["_song_sample"], segment["_length"] = (
            k,
            a,
            song_sample,
            length,
        )
        segment["song_path"], segment["speed"] = song_path, speed
        segment["song_end"] = round(segment["song_start"] + length / SR * speed, 2)
        segment["actual_film_end"] = round((a + length) / SR, 2)
    # Recordings differ in level. Match each song's used passages to the first song before setting the overall level. With one song this has no effect.
    used_audio = {}
    for segment in segments:
        used_audio.setdefault(segment["_song_key"], []).append(
            songs[segment["_song_key"]][
                segment["_song_sample"] : segment["_song_sample"] + segment["_length"]
            ].mean(axis=1)
        )
    song_levels = {
        k: rms_db(np.concatenate(v)[np.abs(np.concatenate(v)) > 1e-5])
        if np.any(np.abs(np.concatenate(v)) > 1e-5)
        else -60.0
        for k, v in used_audio.items()
    }
    reference_level = song_levels[segments[0]["_song_key"]]
    match_gains = {k: np.float32(10 ** ((reference_level - v) / 20)) for k, v in song_levels.items()}
    music_bed = np.zeros((n, 2), np.float32)
    envelope = np.zeros(n, np.float32)
    for i, segment in enumerate(segments):
        a, song_sample, length = segment["_start_sample"], segment["_song_sample"], segment["_length"]
        music_bed[a : a + length] = (
            songs[segment["_song_key"]][song_sample : song_sample + length]
            * match_gains[segment["_song_key"]]
        )
        e = np.ones(length, np.float32)
        fade_in = segment.get(
            "fade_in_s",
            sheet.get("film_start_fade_s", 1.5) if i == 0 else sheet.get("resume_fade_in_s", 0.03),
        )
        fade_out = segment.get(
            "fade_out_s",
            sheet.get("film_end_fade_s", 2.0)
            if i == len(segments) - 1
            else sheet.get("pre_pause_fade_s", 0.25),
        )
        # Adjacent segments skip part of a song or change songs. Skip the edge fades here and crossfade the join below.
        if i > 0 and abs(segment["film_start"] - segments[i - 1]["film_end"]) < 0.06:
            fade_in = 0
            segment["joins_previous_segment"] = True
            segment["song_changes"] = segment["_song_key"] != segments[i - 1]["_song_key"]
        if i < len(segments) - 1 and abs(segments[i + 1]["film_start"] - segment["film_end"]) < 0.06:
            fade_out = 0
        k = min(length, int(fade_in * SR))
        if k > 1:
            e[:k] *= np.linspace(0, 1, k)
        k = min(length, int(fade_out * SR))
        if k > 1:
            e[-k:] *= np.linspace(1, 0, k)
        e *= 10 ** (
            float(segment.get("gain_db", 0)) / 20
        )  # Raise or lower this segment alone by a few dB.
        envelope[a : a + length] = e
    # Equal-power crossfade: extend the outgoing song and start the incoming song early, fading across half the seam on either side.
    jump_cuts = []
    song_changes = []
    for i in range(1, len(segments)):
        if not segments[i].get("joins_previous_segment"):
            continue
        previous, following = segments[i - 1], segments[i]
        j = following["_start_sample"]
        h = int(
            float(
                following.get(
                    "seam_s",
                    sheet.get("song_change_seam_s", 2.0)
                    if following["song_changes"]
                    else sheet.get("seam_s", 0.3),
                )
            )
            / 2
            * SR
        )
        outgoing_audio, incoming_audio = songs[previous["_song_key"]], songs[following["_song_key"]]
        p1 = previous["_song_sample"] + (j - previous["_start_sample"])
        p2 = following["_song_sample"]
        requested_half = h
        h = max(0, min(h, p2, len(outgoing_audio) - p1, p1, len(incoming_audio) - p2, j, n - j))
        if (
            requested_half > 8 and h < 0.5 * requested_half
        ):  # Both sides need spare audio. A song starting at zero or a preceding song already at its end cannot supply the requested overlap.
            reason = (
                t("lay.seam_at_song_start")
                if p2 < requested_half
                else (
                    t("lay.seam_at_song_end")
                    if len(outgoing_audio) - p1 < requested_half
                    else t("lay.seam_at_film_edge")
                )
            )
            warnings.append(
                t(
                    "lay.short_crossfade",
                    at=following["film_start"],
                    requested=f"{2 * requested_half / SR:.1f}",
                    actual=f"{2 * h / SR:.2f}",
                    reason=reason,
                    minimum=f"{requested_half / SR:.1f}",
                )
            )
        if h > 8:
            blend = np.linspace(0, 1, 2 * h, dtype=np.float32)[:, None]
            music_bed[j - h : j + h] = outgoing_audio[p1 - h : p1 + h] * match_gains[
                previous["_song_key"]
            ] * np.cos(blend * np.pi / 2) + incoming_audio[p2 - h : p2 + h] * match_gains[
                following["_song_key"]
            ] * np.sin(blend * np.pi / 2)
            g1, g2 = (
                10 ** (float(previous.get("gain_db", 0)) / 20),
                10 ** (float(following.get("gain_db", 0)) / 20),
            )
            envelope[j - h : j + h] = g1 + (g2 - g1) * blend[:, 0]
        following["_half_seam"] = h
        if following["song_changes"]:
            song_changes.append(
                {
                    "at_s": following["film_start"],
                    "from_track": song_name(previous["song_path"]),
                    "to_track": song_name(following["song_path"]),
                    "seam_s": round(2 * h / SR, 2),
                }
            )
        else:
            jump_cuts.append(
                {
                    "at_s": following["film_start"],
                    "from_song_s": previous["song_end"],
                    "to_song_s": following["song_start"],
                    "skipped_s": round(following["song_start"] - previous["song_end"], 2),
                    "seam_s": round(2 * h / SR, 2),
                }
            )

    for i in range(
        1, len(segments)
    ):  # Record changes across gaps too (end one song, leave a breath, start the next), so the self-check recognises the intended level change.
        if (
            not segments[i].get("joins_previous_segment")
            and segments[i]["song_path"] != segments[i - 1]["song_path"]
        ):
            song_changes.append(
                {
                    "at_s": segments[i]["film_start"],
                    "from_track": song_name(segments[i - 1]["song_path"]),
                    "to_track": song_name(segments[i]["song_path"]),
                    "seam_s": 0,
                    "gap_between_s": round(
                        segments[i]["film_start"] - segments[i - 1]["actual_film_end"], 2
                    ),
                    "transition_method": t("lay.change_after_pause"),
                }
            )
    vocal_cut_db = float(sheet.get("vocal_space_cut_db", 3 if film_type == "voiceover" else 0))
    if vocal_cut_db > 0 and "vocal_space_cut_db" not in sheet:
        # Skip the cut when the song already has little energy in the 1–4 kHz voice band. Cutting only darkens it without clearing more space for speech.
        # Second test on 11-29: a 3 dB cut reduced this band by just 1.1–1.5 dB, changed overall loudness by 0.1 dB and lowered the spectral centroid by 2–4%.
        import scipy.signal as signal

        music_signal = music_bed.mean(axis=1)
        active_samples = np.abs(music_signal) > 1e-5
        if active_samples.any():
            voice_band = signal.sosfilt(
                signal.butter(4, [1000, 4000], btype="band", fs=SR, output="sos"), music_signal
            )
            if rms_db(voice_band[active_samples]) - rms_db(music_signal[active_samples]) < -17:
                vocal_cut_db = 0.0  # Less than 2% of total energy.
    if vocal_cut_db > 0:
        music_bed = apply_vocal_ducking_eq(music_bed, vocal_cut_db)
    # Set music levels.
    mono = original_audio.mean(axis=1)
    music_mono = music_bed.mean(axis=1)
    has_music = np.abs(music_mono) > 1e-5
    phone_music = filter_phone_audible_audio(music_mono, SR)
    phone_loss_db = (
        round(rms_db(music_mono[has_music]) - rms_db(phone_music[has_music]), 1)
        if has_music.any()
        else 0.0
    )  # How many dB of the song are in bass that a phone cannot reproduce?
    use_phone_band = (
        film_type == "voiceover"
    )  # For voiceover, measure the dialogue-to-music gap in the phone-audible band.
    dialogue_band, music_band = (
        (filter_phone_audible_audio(mono, SR), phone_music) if use_phone_band else (mono, music_mono)
    )
    song_db = rms_db(music_band[has_music]) if has_music.any() else -60.0
    if phone_loss_db >= 9 and film_type != "drama":
        warnings.append(
            t("lay.bass_below_phone_band", loss=f"{phone_loss_db:.0f}")
            + (t("lay.voiceover_phone_level") if use_phone_band else t("lay.choose_midrange"))
        )
    required_margin = float(
        sheet.get(
            "dialogue_above_music_min_db", FILM_TYPE_DEFAULTS[film_type]["dialogue_above_music_min_db"]
        )
    )
    music_floor = float(sheet.get("music_floor_db", FILM_TYPE_DEFAULTS[film_type]["music_floor_db"]))
    ducking_depth = float(sheet.get("starting_ducking_db", 8))
    minimum_margin = None
    fixed_music_level = "music_loudness_without_dialogue_db" in sheet
    ambient_leads = False
    match_original = False
    ducking_mode = sheet.get(
        "ducking_mode", "whole_segment"
    )  # Whole-segment ducking has been the default since 11-29. Listeners found per-line ducking uneven.
    if not lines or music_leads:
        ducking_mode = "whole_segment"
    if ducking_mode != "whole_segment" and any(x.get("steps") for x in segments):
        warnings.append(t("lay.steps_ignored"))
    if ducking_mode == "whole_segment" and lines and any(float(x.get("gain_db", 0)) for x in segments):
        warnings.append(t("lay.gain_constrained"))
    mask = np.zeros(n, bool)
    for a, b in lines:
        mask |= (time_axis >= a) & (time_axis < b)
    dialogue_db = rms_db(dialogue_band[mask]) if lines and mask.any() else None
    if ducking_mode == "whole_segment":
        # Listening feedback: “The level keeps changing; it shouldn't drop at the climax.” Hold one music level per segment instead of ducking and recovering with each line.
        # Even the tightest line needs the specified margin over the music. Let the song supply its own dynamics.
        ducking_windows = []
        ducking_depth = 0.0
        gain_db = np.zeros(n, np.float32)  # Gain in dB before fades. Apply the envelope last.
        protected_lines = (
            [] if music_leads else lines
        )  # When music leads, check isolated lines after mixing so they do not set the level for the entire segment.

        def set_level(a0, a1, g, exclude_line=None):
            margins = []
            measured_lines = []
            for _ in range(20):
                margins = []
                measured_lines = []
                for line_start, line_end in protected_lines:
                    if exclude_line == (line_start, line_end):
                        continue
                    sample_start, sample_end = (
                        max(a0, int(line_start * SR)),
                        min(a1, int(line_end * SR)),
                    )
                    if sample_end - sample_start < SR * 0.1:
                        continue  # Like the self-check, protect all lines of at least 0.1 seconds.
                    window_music = music_band[sample_start:sample_end] * (
                        10 ** (g / 20) * envelope[sample_start:sample_end]
                    )
                    if np.any(np.abs(window_music) > 1e-5):
                        margins.append(
                            rms_db(dialogue_band[sample_start:sample_end]) - rms_db(window_music)
                        )
                        measured_lines.append((line_start, line_end))
                if not margins or min(margins) >= required_margin:
                    break
                g -= (required_margin - min(margins)) + 0.2
            return g, margins, (measured_lines[int(np.argmin(margins))] if margins else None)

        for segment in segments:
            a0, a1 = (
                segment["_start_sample"],
                segment["_start_sample"] + segment["_length"],
            )  # Use actual sample positions. On 11-29, rounding a three-decimal film_end left a few milliseconds before a join without a level, causing a 6 dB jump.
            # The envelope already includes gain_db. Start films without dialogue at -20, then adjust to output loudness.
            starting_level = (
                (dialogue_db + music_floor)
                if (dialogue_db is not None and not music_leads)
                else float(sheet.get("music_loudness_without_dialogue_db", -20))
            ) - song_db
            steps = sorted(segment.get("steps", []), key=lambda x: x["at_s"])
            boundaries = [a0] + [int(x["at_s"] * SR) for x in steps] + [a1]
            levels = []
            for k in range(len(boundaries) - 1):
                starting_gain = starting_level
                if k > 0 and steps[k - 1].get("drop_db") is not None:
                    d = float(steps[k - 1]["drop_db"])
                    starting_gain = (
                        min(starting_level, levels[k - 1] - d) if d >= 0 else levels[k - 1] - d
                    )  # A negative drop raises the level and can take it above its starting value.
                g, margins, limiting_line = set_level(boundaries[k], boundaries[k + 1], starting_gain)
                levels.append(g)
                gain_db[boundaries[k] : boundaries[k + 1]] = g
                if (
                    limiting_line and g < starting_gain - 0.1
                ):  # If one line constrained this level, calculate how much louder it could be without that line.
                    g2, _, _ = set_level(
                        boundaries[k], boundaries[k + 1], starting_gain, exclude_line=limiting_line
                    )
                    if g2 - g >= 4:
                        warnings.append(
                            t(
                                "lay.line_limits_segment",
                                line_start=f"{limiting_line[0]:.1f}",
                                line_end=f"{limiting_line[1]:.1f}",
                                start=f"{boundaries[k] / SR:.1f}",
                                end=f"{boundaries[k + 1] / SR:.1f}",
                                reduction=f"{g2 - g:.1f}",
                            )
                        )
            for k, x in enumerate(
                steps
            ):  # Ramp from the preceding level to the next during the ramp_s seconds before each step.
                e = int(x["at_s"] * SR)
                b0 = max(boundaries[k], e - int(float(x.get("ramp_s", 2.5)) * SR))
                if e > b0:
                    window = 0.5 - 0.5 * np.cos(np.pi * np.arange(e - b0) / (e - b0))
                    gain_db[b0:e] = levels[k] + (levels[k + 1] - levels[k]) * window
                    # A line during the ramp may exceed the allowed music level. Check the minimum dialogue margin after mixing and item 1 of the self-check.
            segment["segment_level_db"] = (
                [round(float(g), 1) for g in levels] if steps else round(float(levels[0]), 1)
            )
        # Match both sides of a jump cut to the quieter level. Repeat along chains until level. For song changes, interpolate across the seam instead.
        for i in [i for _ in range(len(segments)) for i in range(1, len(segments))]:
            if not segments[i].get("joins_previous_segment") or segments[i].get("song_changes"):
                continue
            if (
                abs(float(segments[i].get("gain_db", 0)) - float(segments[i - 1].get("gain_db", 0)))
                > 0.01
                and f"jump{i}" not in warned
            ):
                warned.add(f"jump{i}")
                warnings.append(t("lay.jump_cut_gain_mismatch", previous=i, following=i + 1))
            j = segments[i]["_start_sample"]
            left_start, right_end = (
                segments[i - 1]["_start_sample"],
                segments[i]["_start_sample"] + segments[i]["_length"],
            )
            left_gain, right_gain = float(gain_db[j - 1]), float(gain_db[min(n - 1, j)])
            g = min(left_gain, right_gain)
            k = j - 1
            while k >= left_start and abs(gain_db[k] - left_gain) < 1e-6:
                gain_db[k] = g
                k -= 1
            k = j
            while k < right_end and abs(gain_db[k] - right_gain) < 1e-6:
                gain_db[k] = g
                k += 1
        for segment in segments:
            if segment.get("song_changes") and segment.get("_half_seam", 0) > 8:
                j, h = segment["_start_sample"], segment["_half_seam"]
                left_gain, right_gain = float(gain_db[j - h - 1]), float(gain_db[min(n - 1, j + h)])
                gain_db[j - h : j + h] = np.linspace(left_gain, right_gain, 2 * h)
        linear_gain = (10 ** (gain_db / 20)) * envelope
        # When music leads, use the platform loudness measure. If retained original audio is already loud, match it and warn.
        if (
            music_leads
            and not fixed_music_level
            and np.any(np.abs(music_mono) > 1e-5)
            and sheet.get("output_loudness_lufs", -14) is None
        ):
            fixed_music_level = True
            warnings.append(t("lay.null_loudness"))
        # With no speech, the original sound may still lead (cooking, wheels, game effects). Lay music below it, then bring both to output loudness.
        if (
            music_leads
            and not fixed_music_level
            and sheet.get("ambient_audio_leads")
            and np.any(np.abs(music_mono) > 1e-5)
        ):
            if mute_original or not np.any(np.abs(mono) > 1e-4):
                warnings.append(t("lay.ambient_setting_ignored"))
            else:
                ambient_margin_db = float(sheet.get("music_below_ambient_db", 6))
                has_music = envelope > 0.5
                original_level = (
                    rms_db(mono[has_music]) if has_music.any() else rms_db(mono)
                )  # Compare average levels only where music is present.
                music_level = (
                    rms_db((music_mono * linear_gain)[has_music])
                    if has_music.any()
                    else rms_db(music_mono * linear_gain)
                )
                d = (original_level - ambient_margin_db) - music_level
                linear_gain *= 10 ** (d / 20)
                gain_db += d
                ambient_leads = True
                warnings.append(t("lay.ambient_leads", margin=f"{ambient_margin_db:g}"))
        if (
            music_leads
            and not fixed_music_level
            and not ambient_leads
            and np.any(np.abs(music_mono) > 1e-5)
        ):
            target_lufs = float(sheet.get("output_loudness_lufs", -14))
            original_level = (
                analyze_loudness_array(original_audio, SR)["LUFS"]
                if np.any(np.abs(mono) > 1e-4)
                else None
            )
            if original_level is not None and original_level > target_lufs - 6:
                music_level = analyze_loudness_array(music_bed * linear_gain[:, None], SR)["LUFS"]
                if music_level is not None:
                    d = original_level - music_level
                    linear_gain *= 10 ** (d / 20)
                    gain_db += d
                    match_original = True
                    warnings.append(
                        t(
                            "lay.match_original_loudness",
                            original=f"{original_level:.1f}",
                            target=f"{target_lufs:.0f}",
                        )
                    )
            else:
                for _ in range(4):
                    current_lufs = analyze_loudness_array(
                        original_audio + music_bed * linear_gain[:, None], SR
                    )["LUFS"]
                    if current_lufs is None or abs(target_lufs - current_lufs) < 0.3:
                        break
                    d = target_lufs - current_lufs
                    linear_gain *= 10 ** (d / 20)
                    gain_db += d
                # Quiet original audio can contain sounds other than music or speech. Music at platform loudness can sit far above them.
                if (
                    original_level is not None
                    and not audio_analysis.get("not_measured")
                    and audio_analysis["original_audio_active_ratio"] > 0.5
                    and audio_analysis["original_audio_music_ratio"] < 0.3
                ):
                    music_level = analyze_loudness_array(music_bed * linear_gain[:, None], SR)["LUFS"]
                    if music_level is not None and music_level - original_level > 8:
                        warnings.append(
                            t(
                                "lay.music_masks_original",
                                original=f"{original_level:.1f}",
                                margin=f"{music_level - original_level:.0f}",
                            )
                        )
            for segment in segments:
                segment.pop("segment_level_db", None)
        all_margins = []
        for line_start, line_end in lines:
            sample_start, sample_end = int(line_start * SR), min(n, int(line_end * SR))
            window_music = music_band[sample_start:sample_end] * linear_gain[sample_start:sample_end]
            if np.any(np.abs(window_music) > 1e-5):
                all_margins.append(
                    rms_db(dialogue_band[sample_start:sample_end]) - rms_db(window_music)
                )
        minimum_margin = min(all_margins) if all_margins else None
        if music_leads and lines:
            for line_start, line_end in lines:
                sample_start, sample_end = int(line_start * SR), min(n, int(line_end * SR))
                window_music = (
                    music_bed[sample_start:sample_end] * linear_gain[sample_start:sample_end, None]
                ).mean(axis=1)
                if sample_end - sample_start < SR * 0.1 or not np.any(np.abs(window_music) > 1e-5):
                    continue
                d = rms_db(mono[sample_start:sample_end]) - rms_db(window_music)
                if d < required_margin:
                    warnings.append(
                        t(
                            "lay.speech_below_margin",
                            start=f"{line_start:.1f}",
                            end=f"{line_end:.1f}",
                            margin=f"{d:.1f}",
                            required=f"{required_margin:.0f}",
                        )
                    )
    else:
        base = (dialogue_db + music_floor) - song_db
        ducking_windows = merge_dialogue_windows(lines)
        for _ in range(8):
            linear_gain = (
                10 ** ((base - build_ducking_curve(time_axis, ducking_windows, ducking_depth)) / 20)
                * envelope
            )
            margins = []
            for a, b in lines:
                sample_start, sample_end = int(a * SR), min(n, int(b * SR))
                window_music = (
                    music_band[sample_start:sample_end] * linear_gain[sample_start:sample_end]
                )
                if np.any(np.abs(window_music) > 1e-5):
                    margins.append(
                        rms_db(dialogue_band[sample_start:sample_end]) - rms_db(window_music)
                    )
            minimum_margin = min(margins) if margins else None
            if minimum_margin is None or minimum_margin >= required_margin or ducking_depth >= 24:
                break
            ducking_depth = min(24.0, ducking_depth + (required_margin - minimum_margin) + 0.3)
    # Average dialogue margin during speech. Too large a margin means the music in a voiceover film is too quiet.
    mean_margin = None
    full_range_mean_margin = None
    if lines and mask.any():
        measured_music = (music_band * linear_gain)[mask]
        if np.any(np.abs(measured_music) > 1e-5):
            mean_margin = round(dialogue_db - rms_db(measured_music[np.abs(measured_music) > 1e-6]), 1)
        full_band_music = (music_mono * linear_gain)[mask]
        if np.any(np.abs(full_band_music) > 1e-5):
            full_range_mean_margin = round(
                rms_db(mono[mask]) - rms_db(full_band_music[np.abs(full_band_music) > 1e-6]), 1
            )
    if use_phone_band and full_range_mean_margin is not None and full_range_mean_margin < 6:
        warnings.append(
            t("lay.bass_heavy_voiceover", full_range=full_range_mean_margin, phone=mean_margin)
        )
    # Record actual music gain every 0.5 seconds in dB, with None where there is no music, so the self-check can detect uneven levels.
    gain_curve = []  # Exclude deliberate arrangement fades from the level fluctuation check.
    for k in range(0, n, SR // 2):
        g = linear_gain[k : k + SR // 2]
        envelope_window = envelope[k : k + SR // 2]
        active = envelope_window > 0.02
        gain_curve.append(
            None
            if not active.any()
            else round(float(20 * np.log10(np.median(g[active] / envelope_window[active]) + 1e-12)), 1)
        )
    music_track = music_bed * linear_gain[:, None]
    mix = original_audio + music_track
    mix_gain_db = 0.0
    if (film_type == "voiceover" or ambient_leads) and sheet.get(
        "output_loudness_lufs", -14
    ) is not None:
        # Bring voiceover and music to platform loudness together to preserve the gap. Adjust both tracks together for ambient-led films too.
        current_lufs = analyze_loudness_array(mix, SR)["LUFS"]
        if current_lufs is not None:
            mix_gain_db = round(float(sheet.get("output_loudness_lufs", -14)) - current_lufs, 2)
            if ambient_leads and mix_gain_db > 18:
                warnings.append(t("lay.quiet_ambient", gain=f"{mix_gain_db:.0f}"))
                mix_gain_db = 18.0
            if ambient_leads:
                headroom = (
                    float(20 * np.log10(10 ** (-1 / 20) / max(float(np.abs(mix).max()), 1e-9))) + 4.0
                )  # Raise the level only as far as 4 dB of peak limiting allows.
                if mix_gain_db > headroom:
                    warnings.append(
                        t(
                            "lay.peaky_ambient",
                            reduction=f"{mix_gain_db - headroom + 4:.0f}",
                            shortfall=f"{mix_gain_db - headroom:.0f}",
                        )
                    )
                    mix_gain_db = round(headroom, 2)
            k = np.float32(10 ** (mix_gain_db / 20))
            mix = mix * k
            music_track = music_track * k
    peak = np.abs(mix).max()
    peak_limit = 10 ** (-1 / 20)
    overall_cut_db = 0.0
    limiter_cut_db = 0.0
    limiter_curve = None
    if (
        peak > peak_limit and film_type != "drama"
    ):  # Drama preserves the original audio exactly, without a limiter.
        # Reach platform loudness for voiceover and no-dialogue films by limiting individual peaks with 5 ms lookahead and a gradual release.
        from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d

        env = maximum_filter1d(np.abs(mix).max(axis=1), int(SR * 0.005) * 2 + 1)
        g = np.minimum(
            1.0, (peak_limit * 0.93) / np.maximum(env, 1e-9)
        )  # Leave a little over half a dB of headroom. AAC peaks can rise slightly (to -0.1 in the 11-29 test).
        g = uniform_filter1d(minimum_filter1d(g, int(SR * 0.02)), int(SR * 0.02)).astype(np.float32)
        mix = mix * g[:, None]
        music_track = music_track * g[:, None]
        limiter_cut_db = round(float(20 * np.log10(g.min() + 1e-9)), 1)
        limiter_curve = minimum_filter1d(
            g, SR // 200
        )[
            :: SR // 200
        ].astype(
            np.float32
        )  # Save one value per 5 ms. The self-check must apply the same limiting to the original audio to reproduce the mix.
        if (
            lines and mask.any()
        ):  # Limiting mainly trims voice peaks, reducing the dialogue margin by a fraction of a dB. Report post-limit measurements to match the mix and the self-check (code review).
            limited_margins = []
            for line_start, line_end in lines:
                sample_start, sample_end = int(line_start * SR), min(n, int(line_end * SR))
                window_music = (
                    music_band[sample_start:sample_end]
                    * linear_gain[sample_start:sample_end]
                    * g[sample_start:sample_end]
                )
                if sample_end - sample_start >= SR * 0.1 and np.any(np.abs(window_music) > 1e-5):
                    limited_margins.append(
                        rms_db(dialogue_band[sample_start:sample_end] * g[sample_start:sample_end])
                        - rms_db(window_music)
                    )
            if limited_margins:
                minimum_margin = min(limited_margins)
            measured_music = (music_band * linear_gain * g)[mask]
            if np.any(np.abs(measured_music) > 1e-5):
                mean_margin = round(
                    rms_db((dialogue_band * g)[mask])
                    - rms_db(measured_music[np.abs(measured_music) > 1e-6]),
                    1,
                )
            full_band_music = (music_mono * linear_gain * g)[mask]
            if np.any(np.abs(full_band_music) > 1e-5):
                full_range_mean_margin = round(
                    rms_db((mono * g)[mask]) - rms_db(full_band_music[np.abs(full_band_music) > 1e-6]),
                    1,
                )
            if not music_leads and minimum_margin < required_margin - 1.0:
                warnings.append(
                    t(
                        "lay.limited_dialogue_margin",
                        margin=f"{minimum_margin:.1f}",
                        required=f"{required_margin:g}",
                    )
                )
        if limiter_cut_db <= -4:
            warnings.append(t("lay.heavy_limiting", reduction=-limiter_cut_db))
        peak = np.abs(mix).max()
    if peak > peak_limit and film_type == "drama" and np.any(np.abs(music_track) > 1e-5):
        # Drama must preserve the original audio exactly. Plucked guqin or piano peaks often push a mix over full scale, so turn down only those music peaks.
        from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d

        window = int(SR * 0.005) * 2 + 1
        ceiling = max(
            peak_limit, float(np.abs(original_audio).max())
        )  # If the original already hits full scale, the mix must stay under its original peak.
        headroom = np.maximum(
            ceiling * 0.97 - maximum_filter1d(np.abs(original_audio).max(axis=1), window), 0.0
        )
        g = np.minimum(
            1.0, headroom / np.maximum(maximum_filter1d(np.abs(music_track).max(axis=1), window), 1e-9)
        )
        g = uniform_filter1d(minimum_filter1d(g, int(SR * 0.02)), int(SR * 0.02)).astype(np.float32)
        music_track = music_track * g[:, None]
        mix = original_audio + music_track
        peak_music_cut_db = round(float(20 * np.log10(g.min() + 1e-9)), 1)
        cut_duration_s = round(float((g < 0.7).sum()) / SR, 2)
        if peak_music_cut_db <= -3:
            warnings.append(
                t("lay.music_peak_reduction", duration=cut_duration_s)
                + (
                    t("lay.music_clears_peaks")
                    if peak_music_cut_db < -30
                    else t("lay.maximum_music_cut", cut=-peak_music_cut_db)
                )
                + t("lay.music_peak_reduction_advice")
            )
        peak = np.abs(mix).max()
    if peak > peak_limit:
        mix *= peak_limit / peak
        music_track = music_track * (peak_limit / peak)
        overall_cut_db = round(float(20 * np.log10(peak_limit / peak)), 1)
        if overall_cut_db <= -1:
            warnings.append(t("lay.entire_mix_attenuated", reduction=-overall_cut_db))
    # With no dialogue the music is the only main sound. Quiet passages vanish on a phone, and long absolute silences sound like broken playback.
    dynamics = None
    if music_leads:
        measured_music = music_track.mean(axis=1)
        windows = []
        for k in range(0, n - 8 * SR, 4 * SR):
            if envelope[k : k + 8 * SR].min() > 0.5:
                windows.append((rms_db(measured_music[k : k + 8 * SR]), k / SR))
        if len(windows) >= 2:
            (quiet_level, quiet_start), (loud_level, loud_start) = min(windows), max(windows)
            dynamics = {
                "quietest_8_s_db": round(quiet_level, 1),
                "in_film_s": round(quiet_start, 1),
                "loudest_8_s_db": round(loud_level, 1),
                "at_time_s": round(loud_start, 1),
                "gap_db": round(loud_level - quiet_level, 1),
            }
            if loud_level - quiet_level > 14:
                warnings.append(
                    t(
                        "lay.music_dynamic_range",
                        difference=f"{loud_level - quiet_level:.0f}",
                        quiet_start=f"{quiet_start:.0f}",
                        loud_start=f"{loud_start:.0f}",
                    )
                )
        silent_original = mute_original or not np.any(np.abs(mono) > 1e-4)
        for i in range(len(segments) - 1):
            gap_s = segments[i + 1]["film_start"] - segments[i]["actual_film_end"]
            if gap_s > 3.0 and (
                silent_original
                or rms_db(
                    mono[
                        int(segments[i]["actual_film_end"] * SR) : int(
                            segments[i + 1]["film_start"] * SR
                        )
                    ]
                )
                < -55
            ):
                warnings.append(
                    t(
                        "lay.silent_pause",
                        start=f"{segments[i]['actual_film_end']:.1f}",
                        end=f"{segments[i + 1]['film_start']:.1f}",
                        duration=f"{gap_s:.1f}",
                    )
                )
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    if limiter_curve is not None:
        np.save(out_path(output_path, "limiter"), limiter_curve)
    else:
        # Discard stale curves under either filename; the self-check can read both.
        for suffix in OUTPUT_NAMES["limiter"]:
            if os.path.exists(output_path + suffix):
                os.remove(output_path + suffix)
    with tempfile.TemporaryDirectory() as temp_dir:
        mix_raw = f"{temp_dir}/mix.f32"
        mix.astype(np.float32).tofile(mix_raw)
        audio_input_args = ["-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", mix_raw]
        if output_path.lower().endswith(".mp4") and has_video_track(film_path):
            command = (
                ["ffmpeg", "-v", "error", "-y", "-i", film_path]
                + audio_input_args
                + [
                    "-map",
                    "0:v",
                    "-map",
                    "1:a",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "256k",
                    "-movflags",
                    "+faststart",
                    output_path,
                ]
            )
        elif output_path.lower().endswith(".wav"):
            command = (
                ["ffmpeg", "-v", "error", "-y"] + audio_input_args + ["-c:a", "pcm_s16le", output_path]
            )
        else:
            command = (
                ["ffmpeg", "-v", "error", "-y"]
                + audio_input_args
                + ["-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", output_path]
            )
        subprocess.run(command, check=True)
        music_raw = f"{temp_dir}/m.f32"
        music_track.astype(np.float32).tofile(music_raw)
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                "f32le",
                "-ar",
                str(SR),
                "-ac",
                "2",
                "-i",
                music_raw,
                "-c:a",
                "pcm_s16le",
                out_path(output_path, "music"),
            ],
            check=True,
        )
    for segment in segments:
        for k in [k for k in segment if k.startswith("_")]:
            segment.pop(k)
    pauses = [
        {
            "pause_at_s": segments[i]["actual_film_end"],
            "resume_at_s": segments[i + 1]["film_start"],
            "pause_duration_s": round(
                segments[i + 1]["film_start"] - segments[i]["actual_film_end"], 2
            ),
        }
        for i in range(len(segments) - 1)
        if segments[i + 1]["film_start"] - segments[i]["actual_film_end"] > 0.5
    ]
    import hashlib

    # The self-check chooses its comparisons from mix_mode. Warning text can mention a setting even when it had no effect.
    mix_mode = (
        "follow_dialogue"
        if not music_leads
        else (
            "live_sound_leads"
            if ambient_leads
            else "same_loudness_as_original"
            if match_original
            else "fixed_level"
            if fixed_music_level
            else "music_focus"
        )
    )
    report = {
        "cue_sheet": os.path.abspath(cue_sheet_path),
        "cue_sheet_hash": hashlib.md5(open(cue_sheet_path, "rb").read()).hexdigest(),
        "mix_mode": mix_mode,
        "out": output_path,
        "music_track": out_path(output_path, "music"),
        "film_duration_s": round(film_duration, 2),
        "film_type": film_type,
        "film_type_source": "from_cue_sheet" if sheet.get("film_type") else "self_detected",
        "dialogue_source": dialogue_source,
        "dialogue_windows": [[round(a, 2), round(b, 2)] for a, b in lines],
        "detected_unprotected_speech_windows": unprotected_windows,
        "speech_film_ratio": round(speech_fraction, 3),
        "original_audio_analysis": audio_summary,
        "original_audio": "mute" if mute_original else "keep",
        "segments": segments,
        "pauses": pauses,
        "song_count_used": len(songs),
        "dialogue_line_count": len(lines),
        "ducking_segments": [[round(a, 2), round(b, 2)] for a, b in ducking_windows],
        "ducking_depth_db": round(float(ducking_depth), 1) if lines else None,
        "dialogue_above_music_min_db": required_margin,
        "min_dialogue_above_music_db": round(float(minimum_margin), 1)
        if minimum_margin is not None
        else None,
        "average_dialogue_above_music_db": mean_margin,
        "average_dialogue_above_music_full_band_db": full_range_mean_margin,
        "dialogue_music_difference_method": "phone_audible_band" if use_phone_band else "full_range",
        "this_song_phone_loss_db": phone_loss_db,
        "output_loudness": analyze_loudness(output_path),
        "target_output_loudness_lufs": float(sheet.get("output_loudness_lufs", -14))
        if (
            (music_leads and not fixed_music_level)
            or (film_type == "voiceover" and sheet.get("output_loudness_lufs", -14) is not None)
        )
        else None,
        "overall_loudness_adjustment_db": mix_gain_db,
        "actual_original_audio_gain_db": round(
            float(sheet.get("original_audio_gain_db", 0) or 0) + mix_gain_db + overall_cut_db, 2
        ),
        "vocal_space_cut_db": vocal_cut_db,
        "no_dialogue_music_dynamics": dynamics,
        "jump_cuts": jump_cuts,
        "song_changes": song_changes,
        "overall_peak_reduction_db": overall_cut_db,
        "max_limiter_reduction_db": limiter_cut_db,
        "warnings": warnings,
        "ducking_mode": ducking_mode,
        "gain_curve_db_per_0_5_s": gain_curve,
        "music_in_s": segments[0]["film_start"],
        "music_out_s": segments[-1]["actual_film_end"],
        "music_film_ratio": round(
            sum(segment["actual_film_end"] - segment["film_start"] for segment in segments)
            / film_duration,
            3,
        ),
    }
    # On disk, legacy Chinese reports include the historical stem suffix.
    disk_report = report
    if i18n.lang() == "zh":
        disk_report = {**report, "music_track": output_path + OUTPUT_NAMES["music"][1]}
    save(disk_report, out_path(output_path, "lay_report"))
    return report


if __name__ == "__main__":
    report = lay_music(sys.argv[1])
    print(t("lay.output_path", path=report["out"]))
    print(
        t(
            "lay.film_summary",
            film_type=i18n.display(report["film_type"]),
            source=i18n.display(report["film_type_source"]),
            start=report["music_in_s"],
            end=report["music_out_s"],
            coverage=f"{report['music_film_ratio']:.0%}",
            count=len(report["pauses"]),
        )
        + "".join(
            (
                t(
                    "lay.pause_detail",
                    start=pause["pause_at_s"],
                    end=pause["resume_at_s"],
                    duration=pause["pause_duration_s"],
                )
                for pause in report["pauses"]
            )
        )
    )
    if report["dialogue_line_count"]:
        print(
            t(
                "lay.dialogue_summary",
                count=report["dialogue_line_count"],
                source=i18n.display(report["dialogue_source"]),
                minimum=report["min_dialogue_above_music_db"],
                mean=report["average_dialogue_above_music_db"],
                band=i18n.display(report["dialogue_music_difference_method"]),
                full_range=report["average_dialogue_above_music_full_band_db"],
                loss=report["this_song_phone_loss_db"],
            )
        )
    print(
        t(
            "lay.loudness_summary",
            loudness=report["output_loudness"]["LUFS"],
            peak=report["output_loudness"]["true_peak_dbtp"],
        )
    )
    for warning in report["warnings"]:
        print(t("lay.warning", warning=warning))
