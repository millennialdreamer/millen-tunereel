"""Measure shot lengths, visual movement and brightness, original audio and speech, editing pace,
visual transitions, and build a contact sheet with one or more frames per shot.
Measure facts only; do not judge.
- Hard cuts: detect coarsely, then refine to within one frame for beat matching. Detect dissolves separately; their timing is approximate and camera movement can be mistaken for one.
- Original audio: detect speech intervals and music, then estimate the film type (drama, talking head, or no dialogue). Speech windows can be detected without subtitles, but speaking rate cannot.
- Editing pace: estimate whether cuts follow a beat and, if so, the approximate BPM.

Usage:
  python analyze_video.py <video> [--subs file.srt] [--out directory]
Output: <out>/video_analysis.json, <out>/contact_sheet_1.jpg, ...
"""
import sys, os, re, argparse, subprocess
import i18n
from i18n import t, tprint as print
import numpy as np
from common import load, get_duration, read_subtitles, count_text_units, merge_dialogue_windows, save, analyze_original_audio, infer_film_type

FPS, W, H = 8, 160, 90


def _display_enum(value):
    """Display an enum through i18n, with a fallback for the supplied reversed catalog map."""
    shown = i18n.display(value)
    if i18n.lang() == "zh" and shown == value:
        shown = i18n.catalog()["values_back"].get(value, value)
    return shown


def read_video_frames(path):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"fps={FPS},scale={W}:{H}",
                                   "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def find_cut_points(frame_differences):
    """frame_differences[i] is the difference between frame i and the previous frame. A cut is a local peak well above nearby values."""
    n = len(frame_differences); cuts = []
    for i in range(1, n):
        a, b = max(0, i - FPS * 2), min(n, i + FPS * 2)
        nearby = np.delete(frame_differences[a:b], i - a)
        baseline = np.median(nearby) + 1e-6
        if frame_differences[i] > 18 and frame_differences[i] > 4 * baseline and frame_differences[i] >= frame_differences[max(0, i - 2):i + 3].max():
            if not cuts or (i - cuts[-1]) > FPS * 0.4:
                cuts.append(i)
    return cuts


def refine_cut_points(path, time_s, search_radius_s=0.3):
    """A coarse cut is only accurate to 1/8 second. Search within 0.3 seconds at the source frame rate and take the frame with the largest visual change."""
    a = max(0.0, time_s - search_radius_s)
    # showinfo timestamps are emitted at info level. At error level there are no lines, so fall back to average frame spacing.
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-ss", f"{a:.3f}", "-t", f"{2 * search_radius_s:.3f}", "-i", path, "-an", "-vf", f"scale={W}:{H},showinfo",
                        "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True)
    f = np.frombuffer(r.stdout, np.uint8)
    if len(f) < 3 * W * H: return round(time_s, 3)
    f = f[:len(f) // (W * H) * W * H].reshape(-1, H, W).astype(np.int16)
    pts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr.decode(errors="ignore"))]
    d = np.abs(f[1:] - f[:-1]).mean(axis=(1, 2)); i = int(np.argmax(d)) + 1
    if len(pts) == len(f): return round(a + pts[i] - pts[0] + 0.0, 3) if pts[0] < 1e-6 else round(a + pts[i] - pts[0], 3)
    return round(a + i * (2 * search_radius_s) / len(f), 3)


def find_dissolves(frames, cut_indices):
    """Find dissolves: the color distribution changes substantially over one second with no nearby hard cut. Comparing distributions reduces false detections from camera pans."""
    q = (frames // 64).astype(np.int32); idx = q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]
    hist = np.stack([np.bincount(x.ravel(), minlength=64) for x in idx]).astype(np.float32); hist /= hist.sum(axis=1, keepdims=True)
    k = FPS; hd = np.zeros(len(frames))
    hd[k:] = 0.5 * np.abs(hist[k:] - hist[:-k]).sum(axis=1)
    out = []
    for i in range(k, len(frames) - 1):
        if hd[i] >= 0.30 and hd[i] >= hd[max(k, i - k):i + k + 1].max():
            c = i - k // 2
            if all(abs(c - x) > FPS * 0.9 for x in cut_indices) and (not out or c - out[-1] > FPS * 1.5): out.append(c)
    return out


def _measure_cut_alignment(cut_points, duration_s):
    """Measure alignment to a tempo by placing each cut position within a beat on a circle. Clustered points score near 1; scattered points score near 0. Return the best tempo."""
    pace = float(np.clip(12.0 / max(duration_s, 1), 0.03, 0.5)); bpm = np.arange(60, 180 + pace, pace)
    R = np.abs(np.exp(2j * np.pi * cut_points[None, :] * bpm[:, None] / 60.0).mean(axis=1)); i = int(np.argmax(R))
    return float(R[i]), float(bpm[i])


def analyze_edit_pace(cut_points, duration_s):
    """Estimate whether the clip was edited to a beat, as is common in trailers and beat-synced montages.
    The best-aligned tempo is selected from many candidates, so random cuts can also appear aligned. Compare against equally numerous random cuts and count only a clear margin.
    (11-29 test: without this comparison, a talking-head commentary clip with 13 cuts was classified as edited to 178 BPM.)"""
    cut_points = np.array(sorted(cut_points))
    if len(cut_points) < 8: return {"cut_count": int(len(cut_points)), "beat_cut_editing": None, "note": t("analyze_video.too_few_cuts")}
    R, bpm = _measure_cut_alignment(cut_points, duration_s)
    rng = np.random.default_rng(0)
    random_scores = sorted(_measure_cut_alignment(np.sort(rng.uniform(0, duration_s, len(cut_points))), duration_s)[0] for _ in range(60))
    random_median, random_high = float(np.median(random_scores)), float(random_scores[int(len(random_scores) * 0.95) - 1])
    T = 60.0 / bpm; ph = float(np.angle(np.exp(2j * np.pi * cut_points / T).mean()) / (2 * np.pi) * T) % T
    deviation = np.abs((cut_points - ph) / T - np.round((cut_points - ph) / T)) * T
    return {"cut_count": int(len(cut_points)), "cuts_per_minute": round(len(cut_points) / duration_s * 60, 1),
            "beat_cut_editing": bool(R >= random_high + 0.08), "best_fit_tempo_bpm": round(bpm, 1), "first_beat_s": round(ph, 2),
            "alignment_strength": round(R, 2), "random_alignment_baseline": {"median": round(random_median, 2), "p95": round(random_high, 2)},
            "cuts_within_80_ms_of_grid": round(float((deviation <= 0.08).mean()), 2),
            "note": t("analyze_video.beat_note")}


def analyze_visual_sections(metrics_per_second, cut_times_s, duration_s):
    """Find visual breathing points where brightness, saturation, motion, or cut density differs most between the preceding and following 8 seconds."""
    X = np.array([[x["brightness"], x["saturation"], x["motion"], x["cut_density"]] for x in metrics_per_second], float)
    if len(X) < 20: return []
    X = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-6); w = 8; nov = np.zeros(len(X))
    for i in range(w, len(X) - w): nov[i] = np.linalg.norm(X[i:i + w].mean(axis=0) - X[i - w:i].mean(axis=0))
    out = []
    for i in range(w, len(X) - w):
        if nov[i] >= 1.2 and nov[i] >= nov[max(0, i - w):i + w + 1].max():
            time_s = float(i); nearest = min(cut_times_s, key=lambda c: abs(c - time_s)) if cut_times_s else None
            if nearest is not None and abs(nearest - time_s) <= 2.0: time_s = nearest
            before, after = X[i - w:i].mean(axis=0), X[i:i + w].mean(axis=0); changes = []
            for j, (increase_id, decrease_id) in enumerate([("brighter", "darker"), ("more_saturated", "less_saturated"), ("more_motion", "less_motion"), ("denser_cuts", "sparser_cuts")]):
                if abs(after[j] - before[j]) >= 0.8: changes.append(t(f"analyze_video.change_{increase_id}" if after[j] > before[j] else f"analyze_video.change_{decrease_id}"))
            out.append({"time_s": round(time_s, 2), "change_description": t("common.list_separator").join(changes) or t("analyze_video.change_overall"), "strength": round(float(nov[i]), 2)})
    return out


def create_contact_sheets(path, shots, output_dir, shots_per_sheet=24, columns=6):
    from PIL import Image, ImageDraw
    images = []
    # For shots longer than 6 seconds, sample an extra frame about every 4 seconds. If a dissolve is missed, one shot may contain several images (episode 6 included one 22-second shot).
    slot = []
    for s in shots:
        k = max(1, int(round(s["length_s"] / 4.0))) if s["length_s"] >= 6 else 1
        for i in range(k):
            a = s["start"] + s["length_s"] * i / k; b = s["start"] + s["length_s"] * (i + 1) / k
            slot.append({"index_number": s["index_number"] if k == 1 else f"{s['index_number']}.{i + 1}", "start": a, "end": b})
    shots = slot
    for k in range(0, len(shots), shots_per_sheet):
        group = shots[k:k + shots_per_sheet]
        rows = (len(group) + columns - 1) // columns
        tw, th = 320, 180
        big = Image.new("RGB", (columns * tw, rows * (th + 22)), (20, 20, 20))
        dr = ImageDraw.Draw(big)
        for j, s in enumerate(group):
            t = (s["start"] + s["end"]) / 2
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf", f"scale={tw}:{th}",
                                  "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
            if len(raw) == tw * th * 3:
                im = Image.frombytes("RGB", (tw, th), raw)
                big.paste(im, ((j % columns) * tw, (j // columns) * (th + 22)))
            dr.text(((j % columns) * tw + 4, (j // columns) * (th + 22) + th + 4), f"#{s['index_number']}  {s['start']:.1f}-{s['end']:.1f}s", fill=(230, 230, 230))
        p = os.path.join(output_dir, f"contact_sheet_{k // shots_per_sheet + 1}.jpg")
        big.save(p, quality=85); images.append(p)
    return images


def analyze_video(path, subtitle_path=None, output_dir=None, make_contact_sheets=True):
    if not os.path.isfile(path): raise FileNotFoundError(2, "No such file", path)      # before creating the output folder
    output_dir = output_dir or os.path.join(os.path.dirname(os.path.abspath(path)), "_bgm_analysis_" + os.path.splitext(os.path.basename(path))[0])
    os.makedirs(output_dir, exist_ok=True)
    duration_s = get_duration(path)
    F = read_video_frames(path).astype(np.int16)
    gray_frames = F.mean(axis=3)
    d = np.zeros(len(F)); d[1:] = np.abs(gray_frames[1:] - gray_frames[:-1]).mean(axis=(1, 2))
    cuts = find_cut_points(d)
    cut_times = [refine_cut_points(path, c / FPS) for c in cuts]  # Refine to within one frame.
    dissolves = find_dissolves(F.astype(np.uint8), cuts); dissolve_times = [round(c / FPS, 2) for c in dissolves]
    boundaries = [0.0] + cut_times + [duration_s]
    shots = [{"index_number": i + 1, "start": round(boundaries[i], 2), "end": round(min(duration_s, boundaries[i + 1]), 2)} for i in range(len(boundaries) - 1)]
    for s in shots:
        s["length_s"] = round(s["end"] - s["start"], 2)
    # Motion: frame difference after excluding cut frames.
    motion = d.copy(); motion[cuts] = np.nan
    brightness = gray_frames.mean(axis=(1, 2)) / 255
    mx, mn = F.max(axis=3).astype(float), F.min(axis=3).astype(float)
    saturation = ((mx - mn) / (mx + 1e-6)).mean(axis=(1, 2))
    per_five_seconds = []
    for a in np.arange(0, duration_s, 5.0):
        i0, i1 = int(a * FPS), min(len(F), int((a + 5) * FPS))
        if i1 <= i0: break
        per_five_seconds.append({"start": float(a), "cut_count": int(sum(1 for c in cuts if i0 <= c < i1)),
                     "motion": round(float(np.nanmean(motion[i0:i1])), 2), "brightness": round(float(brightness[i0:i1].mean()), 3),
                     "saturation": round(float(saturation[i0:i1].mean()), 3)})
    per_second = []
    for a in range(int(duration_s)):
        i0, i1 = a * FPS, min(len(F), (a + 1) * FPS)
        if i1 <= i0: break
        per_second.append({"brightness": float(brightness[i0:i1].mean()), "saturation": float(saturation[i0:i1].mean()), "motion": float(np.nan_to_num(np.nanmean(motion[i0:i1]))),
                     "cut_density": float(sum(1 for c in cut_times + dissolve_times if a - 2.5 <= c < a + 2.5))})
    # Original-audio loudness.
    y = load(path, 22050); hop = 22050 // 2; nb = len(y) // hop
    original_audio = [round(float(20 * np.log10(np.sqrt((y[i * hop:(i + 1) * hop] ** 2).mean()) + 1e-9)), 1) for i in range(nb)]
    audio_analysis = analyze_original_audio(path); audio_summary = {k: v for k, v in audio_analysis.items() if k != "per_0_5_s"}
    audio_duration = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration", "-of", "csv=p=0", path],
                        capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    try: audio_shortfall_s = round(duration_s - float(audio_duration), 1)
    except ValueError: audio_shortfall_s = None
    res = {"film": os.path.abspath(path), "duration_s": round(duration_s, 2), "estimated_film_type": infer_film_type(audio_analysis, bool(subtitle_path)), "original_audio_analysis": audio_summary,
           "cut_times_s": cut_times, "fade_duration_s": dissolve_times, "edit_pace": analyze_edit_pace(cut_times, duration_s), "visual_breathing_points": analyze_visual_sections(per_second, sorted(cut_times + dissolve_times), duration_s),
           "shot_count": len(shots),
           "mean_shot_length_s": round(float(np.mean([s["length_s"] for s in shots])), 2), "median_shot_length_s": round(float(np.median([s["length_s"] for s in shots])), 2),
           "longest_shot": max(shots, key=lambda s: s["length_s"]), "shortest_shot": min(shots, key=lambda s: s["length_s"]),
           "mean_motion": round(float(np.nanmean(motion)), 2), "mean_brightness": round(float(brightness.mean()), 3),
           "shots": shots, "per_5_s": per_five_seconds, "original_audio_loudness_db_per_0_5_s": original_audio}
    if subtitle_path:
        rows = read_subtitles(subtitle_path)
        speech_duration = sum(l["end"] - l["start"] for l in rows)
        character_count = sum(count_text_units(l["first_line"]) for l in rows)
        windows = merge_dialogue_windows([(l["start"], l["end"]) for l in rows])
        gaps = []; before = 0.0
        for a, b in windows:
            if a - before >= 3: gaps.append([round(before, 2), round(a, 2)])
            before = b
        if duration_s - before >= 3: gaps.append([round(before, 2), round(duration_s, 2)])
        res.update({"dialogue": rows, "dialogue_line_count": len(rows), "speech_ratio": round(speech_duration / duration_s, 3),
                    "text_units_per_second_speech": round(character_count / speech_duration, 2) if speech_duration else 0, "text_units_per_second_film": round(character_count / duration_s, 2),
                    "ducking_segments": [[round(a, 2), round(b, 2)] for a, b in windows], "speech_gaps_over_3_s": gaps})
    else:
        windows = audio_analysis.get("speech_windows")
        if windows is None: res["dialogue"] = t("analyze_video.speech_not_measured", reason=audio_analysis.get("not_measured"))
        else:
            gaps = []; before = 0.0
            for a, b in windows:
                if a - before >= 3: gaps.append([round(before, 2), round(a, 2)])
                before = b
            if duration_s - before >= 3: gaps.append([round(before, 2), round(duration_s, 2)])
            res.update({"dialogue": t("analyze_video.auto_speech_note"),
                        "automatically_detected_speech_windows": windows, "speech_ratio": audio_analysis["speech_ratio"], "speech_gaps_over_3_s": gaps})
    if make_contact_sheets:
        res["contact_sheet"] = create_contact_sheets(path, shots, output_dir)
    if audio_shortfall_s is not None and audio_shortfall_s > 1.0:
        res["audio_track_shortfall_s"] = audio_shortfall_s
        res["review_first"] = t("analyze_video.audio_shortfall", seconds=str(audio_shortfall_s))
        print(t("common.alert", text=res["review_first"]))
    save(res, os.path.join(output_dir, "video_analysis.json"))
    return res, output_dir


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video", metavar="video")
    ap.add_argument("--subs", "--\u5b57\u5e55", dest="subtitle_path", help=t("analyze_video.help_subtitles"))
    ap.add_argument("--out", "--\u51fa", dest="output_dir", help=t("analyze_video.help_output"))
    ap.add_argument("--no-contact-sheet", "--\u4e0d\u62fc\u56fe", dest="no_contact_sheet", action="store_true", help=t("analyze_video.help_no_contact_sheet"))
    a = ap.parse_args()
    r, output_dir = analyze_video(a.video, a.subtitle_path, a.output_dir, not a.no_contact_sheet)
    print(t("analyze_video.summary", duration=str(r["duration_s"]), film_type=_display_enum(r["estimated_film_type"]), hard_cuts=str(len(r["cut_times_s"])), dissolves=str(len(r["fade_duration_s"])), mean_shot=str(r["mean_shot_length_s"]), median_shot=str(r["median_shot_length_s"]), motion=str(r["mean_motion"]), brightness=str(r["mean_brightness"])))
    audio_analysis = r["original_audio_analysis"]
    if not audio_analysis.get("not_measured"): print(t("analyze_video.audio_summary", audible=f"{audio_analysis['original_audio_active_ratio']:.0%}", speech=f"{audio_analysis['speech_ratio']:.0%}", music=f"{audio_analysis['original_audio_music_ratio']:.0%}", loudness=str(audio_analysis["original_audio_loudness_db"])))
    pace = r["edit_pace"]
    if pace.get("beat_cut_editing") is not None:
        beat_note = t("analyze_video.on_beat", bpm=str(pace["best_fit_tempo_bpm"])) if pace["beat_cut_editing"] else t("analyze_video.not_on_beat")
        print(t("analyze_video.pace_summary", cuts_per_minute=str(pace["cuts_per_minute"]), beat_note=beat_note, alignment=str(pace["alignment_strength"]), random_median=str(pace["random_alignment_baseline"]["median"]), random_high=str(pace["random_alignment_baseline"]["p95"])))
    if r["visual_breathing_points"]: print(t("analyze_video.visual_summary", points=t("common.list_separator").join(t("analyze_video.visual_point", time=x["time_s"], change=x["change_description"]) for x in r["visual_breathing_points"])))
    if isinstance(r["dialogue"], list):
        print(t("analyze_video.dialogue_summary", lines=str(r["dialogue_line_count"]), share=f"{r['speech_ratio']:.0%}", units_per_second=str(r["text_units_per_second_speech"]), gap_count=str(len(r["speech_gaps_over_3_s"]))))
    else:
        print(t("analyze_video.dialogue_preview", dialogue=r["dialogue"][:40]))
    print(t("analyze_video.output", path=output_dir))
