"""Shared helpers for the video music tools.

NumPy is required. Filtering uses SciPy; spectral analysis uses librosa; original
sound detection uses panns-inference and torch. Reading media and measuring
loudness also require ffmpeg and ffprobe on PATH.
"""
import hashlib
import json
import os
import re
import subprocess

import i18n
import numpy as np
from config import ensure_configured_directory, get_config
from i18n import t

AUDIO_CACHE_DIR = get_config("audio_cache")

# The CJK range is data used to recognize text in external subtitle files.
CJK_TEXT_PATTERN = r"[\u3040-\u30ff\u4e00-\u9fff]"

# Each pair contains the new output name and its legacy name.
OUTPUT_NAMES = {
    "lay_report": (".lay_report.json", ".\u94fa\u7247\u62a5\u544a.json"),
    "self_check": (".self_check.json", ".\u81ea\u67e5\u5355.json"),
    "music": (".music.wav", ".\u97f3\u4e50\u8f68.wav"),
    "limiter": (".limiter.npy", ".\u9650\u5e45.npy"),
    "audio_analysis": (".analysis.json", ".\u91cf.json"),
    "analysis": (".analysis.json", ".\u91cf.json"),            # same file; the name the analysis tools use
    "lyrics": (".lyrics.json", ".\u6b4c\u8bcd.json"),
    "audio": ("audio.m4a", "\u97f3\u9891.m4a"),
    "source": ("source.json", "\u6765\u6e90.json"),
    "analysis_dir": ("_bgm_analysis_", "_\u914d\u4e50\u91cf\u6d4b_"),
    "video_analysis": ("video_analysis.json", "\u7247\u5b50\u91cf\u6d4b.json"),
    "contact_sheet": ("contact_sheet_{n}.jpg", "\u955c\u5934\u62fc\u56fe_{n}.jpg"),
}


def _output_name(base, kind, index, legacy=False):
    name = OUTPUT_NAMES[kind][int(legacy)]
    if kind == "analysis_dir":
        video = os.path.abspath(os.fspath(base))
        return os.path.join(os.path.dirname(video), name + os.path.splitext(os.path.basename(video))[0])
    if kind in ("audio", "source", "video_analysis", "contact_sheet"):
        if kind == "contact_sheet" and index is not None:
            name = name.format(n=index)
        return os.path.join(os.fspath(base), name)
    return os.fspath(base) + name


def out_path(base, kind, index=None):
    """Return the English output path. Contact sheets accept a one-based index."""
    return _output_name(base, kind, index)


def find_existing(base, kind, index=None):
    """Prefer the English path, then the legacy path, then the English path."""
    new_path = _output_name(base, kind, index)
    if os.path.exists(new_path):
        return new_path
    old_path = _output_name(base, kind, index, legacy=True)
    return old_path if os.path.exists(old_path) else new_path


_SHEET_PATHS = ("film", "song", "subtitles", "out", "film_analysis")
_SHEET_NUMBERS = ("speed", "seam_s", "song_change_seam_s", "original_audio_gain_db", "output_loudness_lufs", "music_floor_db",
                  "dialogue_above_music_min_db", "voiceover_above_music_max_db", "vocal_space_cut_db", "music_below_ambient_db",
                  "music_loudness_without_dialogue_db", "starting_ducking_db", "film_start_fade_s", "film_end_fade_s",
                  "pre_pause_fade_s", "resume_fade_in_s", "key_moment", "fullness_limit", "beat_match_early_s", "beat_match_late_s")
_SEGMENT_NUMBERS = ("film_start", "film_end", "song_start", "speed", "fade_in_s", "fade_out_s", "gain_db", "seam_s")
_STEP_NUMBERS = ("at_s", "ramp_s", "drop_db")


def _json_kind(value):
    """The JSON name of a value's type, for messages."""
    if value is None: return "null"
    if isinstance(value, bool): return "true/false"
    if isinstance(value, (int, float)): return "number"
    if isinstance(value, str): return "string"
    if isinstance(value, list): return "array"
    return "object" if isinstance(value, dict) else type(value).__name__


def _as_number(value):
    """A finite float, or None when the value is not one. "12.5" (a number in quotes) is accepted."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)): return None
    try: number = float(value)
    except ValueError: return None
    return number if np.isfinite(number) else None


def validate_cue_sheet(sheet, path):
    """Check the shape of a cue sheet before any tool uses it: an object at the top, file paths as
    text, "segments" as a list of objects, numbers where numbers belong. A wrong shape stops with one
    line saying where (exit code 1), not a traceback. Numbers written in quotes become numbers."""
    def name(field):                                   # the field as the user may have written it
        return i18n.catalog()["keys"].get(field, field) if i18n.lang() == "zh" else field

    def shown(value):
        return json.dumps(value, ensure_ascii=False)[:60]

    def text_path(holder, field, label):
        value = holder.get(field)
        if field in holder and value is not None and not (isinstance(value, str) and value.strip()):
            raise SystemExit(t("common.cue_sheet_path_not_text", field=label, value=shown(value)))

    def numbers(holder, fields, segment=None):
        for field in fields:
            if holder.get(field) is None: continue
            number = _as_number(holder[field])
            if number is None and segment is None:
                raise SystemExit(t("common.cue_sheet_not_number", field=name(field), value=shown(holder[field])))
            if number is None:
                raise SystemExit(t("common.cue_sheet_segment_not_number", segment=segment, field=name(field), value=shown(holder[field])))
            if isinstance(holder[field], str): holder[field] = number

    if not isinstance(sheet, dict):
        raise SystemExit(t("common.cue_sheet_not_object", path=path, kind=_json_kind(sheet)))
    for field in _SHEET_PATHS: text_path(sheet, field, name(field))
    numbers(sheet, _SHEET_NUMBERS)
    windows = sheet.get("dialogue_windows")
    if windows is not None:
        if not isinstance(windows, list): windows = [windows]
        for i, window in enumerate(windows, 1):
            pair = [_as_number(x) for x in window] if isinstance(window, (list, tuple)) and len(window) == 2 else [None]
            if None in pair: raise SystemExit(t("common.cue_sheet_bad_window", field=name("dialogue_windows"), index=i, value=shown(window)))
            windows[i - 1] = pair
    segments = sheet.get("segments")
    if segments is not None and not isinstance(segments, list):
        raise SystemExit(t("common.cue_sheet_segments_not_list", field=name("segments"), kind=_json_kind(segments)))
    for i, segment in enumerate(segments or [], 1):
        if not isinstance(segment, dict):
            raise SystemExit(t("common.cue_sheet_segment_not_object", segment=i, kind=_json_kind(segment)))
        text_path(segment, "song", f"{name('segments')}[{i}].{name('song')}")
        numbers(segment, _SEGMENT_NUMBERS, i)
        steps = segment.get("steps")
        if steps is None: continue
        if not isinstance(steps, list) or not all(isinstance(step, dict) for step in steps):
            raise SystemExit(t("common.cue_sheet_steps_not_list", segment=i, field=name("steps")))
        for step in steps: numbers(step, _STEP_NUMBERS, i)
    return sheet


def load_cue_sheet(path):
    """Read a cue sheet. Relative paths in it are read from the cue sheet's own folder, so the
    tools can be run from anywhere (the skill folder included). A file found only relative to the
    current folder is still used, as before v0.13.1; "out" then stays relative to the current folder too."""
    sheet = validate_cue_sheet(i18n.load_path(path), path)
    base = os.path.dirname(os.path.abspath(os.path.expanduser(path)))
    from_cwd = False

    def resolve(value, is_input=True):
        nonlocal from_cwd
        if not isinstance(value, str) or not value:
            return value
        value = os.path.expanduser(value)
        if os.path.isabs(value):
            return value
        beside = os.path.join(base, value)
        if is_input and not os.path.exists(beside) and os.path.exists(value):
            from_cwd = True
            return os.path.abspath(value)
        return beside

    for key in ("film", "song", "subtitles"):
        if key in sheet:
            sheet[key] = resolve(sheet[key])
    for segment in sheet.get("segments") or []:
        if isinstance(segment, dict) and "song" in segment:
            segment["song"] = resolve(segment["song"])
    if "out" in sheet:
        out = os.path.expanduser(sheet["out"]) if isinstance(sheet["out"], str) else sheet["out"]
        sheet["out"] = os.path.abspath(out) if from_cwd and isinstance(out, str) else resolve(out, is_input=False)
    return sheet


def ensure_audio_cache():
    ensure_configured_directory("audio_cache")


ENSURE_AUDIO_CACHE = ensure_audio_cache


def load(path, sr=22050, ch=1):
    """Read any media audio with ffmpeg as float32; stereo has shape (n, 2)."""
    result = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    if result.returncode != 0 or not result.stdout:
        if not has_audio_track(path) and os.path.exists(path):  # Silent AI-generated video: treat the entire track as silence.
            audio = np.zeros(int(get_duration(path) * sr) * ch, np.float32)
            return audio.reshape(-1, ch) if ch > 1 else audio
        raise SystemExit(t("common.audio_unreadable", path=path, error=result.stderr.decode(errors="ignore")[-300:]))
    audio = np.frombuffer(result.stdout, np.float32).copy()
    return audio.reshape(-1, ch) if ch > 1 else audio


def has_audio_track(path):
    output = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
                            capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return "audio" in output


def get_duration(path):
    output = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(output.decode().strip())


def has_video_track(path):
    output = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
                            capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return "video" in output


def rms_db(x):
    x = np.asarray(x, np.float64)
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)) if len(x) else -90.0


def read_subtitles(path):
    """Read SRT into start/end/text/first_line records; keep both bilingual lines."""
    text = open(path, encoding="utf-8-sig").read()
    output = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [line for line in block.strip().splitlines() if line.strip()]
        for i, line in enumerate(lines):
            match = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", line)
            if match:
                groups = [int(value) for value in match.groups()]
                start = groups[0] * 3600 + groups[1] * 60 + groups[2] + groups[3] / 1000
                end = groups[4] * 3600 + groups[5] * 60 + groups[6] + groups[7] / 1000
                subtitle_lines = lines[i + 1:]
                output.append({"start": round(start, 3), "end": round(end, 3), "subtitle_text": " / ".join(subtitle_lines), "first_line": subtitle_lines[0] if subtitle_lines else ""})
                break
    return output


def count_text_units(text):
    """Count Chinese/Japanese characters and English words."""
    cjk = len(re.findall(CJK_TEXT_PATTERN, text))
    english = len(re.findall(r"[A-Za-z0-9']+", text))
    return cjk + english


def merge_dialogue_windows(dialogue_windows, max_gap_s=2.0, padding_before_s=0.4, padding_after_s=0.3):
    """Merge dialogue gaps shorter than 2 s so preview volume does not jump."""
    windows = sorted((start - padding_before_s, end + padding_after_s) for start, end in dialogue_windows)
    merged = []
    for start, end in windows:
        if merged and start - merged[-1][1] < max_gap_s:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return [(max(0.0, start), end) for start, end in merged]


def save(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        i18n.dump(obj, file, ensure_ascii=False, indent=1)
    return path


def make_short_name(text, n=40):
    original = text
    text = re.sub(r'[\\/:*?"<>|\s]+', "_", text).strip("_")
    prefix = text[:n]
    if prefix != text:
        return prefix + "_" + hashlib.sha256(original.encode()).hexdigest()[:8]
    return text or hashlib.md5(text.encode()).hexdigest()[:8]


PANNS = get_config("model_dir")
SPEECH_CLASSES = ["Speech", "Male speech, man speaking", "Female speech, woman speaking", "Child speech, kid speaking", "Conversation", "Narration, monologue"]
SINGING_CLASSES = ["Singing", "Male singing", "Female singing", "Child singing", "Choir", "Rapping", "Vocal music", "A capella", "Humming", "Chant"]


def _load_original_audio_detector(labels, weights_path):
    import importlib.util
    import sys
    from types import ModuleType

    # panns-inference 0.1.1 reads a CSV from home while importing config and may use wget to overwrite undersized weights.
    if os.path.getsize(weights_path) < 300_000_000:
        raise ValueError(t("common.incomplete_weights", weights_path=weights_path))
    installation = importlib.util.find_spec("panns_inference")
    if installation is None:
        raise ModuleNotFoundError(t("common.missing_panns"))
    # Load the original inference under an isolated package name so its relative .config import gets our labels.
    # Different labels use different modules; direct panns_inference imports elsewhere keep their own config.
    package_name = "_bgm_panns_" + hashlib.sha256("\0".join(labels).encode()).hexdigest()
    if package_name not in sys.modules:
        package = ModuleType(package_name)
        package.__path__ = installation.submodule_search_locations
        model_config = ModuleType(package_name + ".config")
        model_config.labels = labels
        model_config.classes_num = len(labels)
        sys.modules.setdefault(model_config.__name__, model_config)
        sys.modules.setdefault(package_name, package)
    inference = importlib.import_module(package_name + ".inference")
    return inference.SoundEventDetection(checkpoint_path=weights_path, device="cpu")


def analyze_original_audio(path, threshold=0.5):
    """Detect speech, music, and near silence in original audio with PANNs.

    Without subtitles this protects dialogue (added 2026-11-29). The model detects
    speech presence, not words; quiet, masked, or sung speech may be missed.
    Return speech/music/activity ratios, half-second scores, and windows, or a
    not_measured reason if the model cannot load.
    """
    import csv
    labels_file = "class_labels_indices.csv"
    weights_file = "Cnn14_DecisionLevelMax.pth"
    missing = [name for name in (labels_file, weights_file) if not os.path.isfile(os.path.join(PANNS, name))]
    if missing:
        return {"not_measured": t("common.missing_model_files", files=t("common.list_separator").join(missing), model_dir=PANNS)}
    try:
        with open(os.path.join(PANNS, labels_file), encoding="utf-8") as file:
            names = [row["display_name"] for row in csv.DictReader(file)]
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            detector = _load_original_audio_detector(names, os.path.join(PANNS, weights_file))
    except Exception as error:
        return {"not_measured": t("common.detector_load_failed", error_type=type(error).__name__, error=error, model_dir=PANNS, labels_file=labels_file, weights_file=weights_file)}
    audio = load(path, 32000); duration = len(audio) / 32000
    if duration < 1: return {"not_measured": t("common.video_too_short")}
    speech_indices = [names.index(name) for name in SPEECH_CLASSES if name in names]; music_index = names.index("Music"); singing_indices = [names.index(name) for name in SINGING_CLASSES if name in names]
    speech, music, singing = [], [], []
    segment_size = 32000 * 30
    for i in range(0, len(audio), segment_size):
        chunk = audio[i:i + segment_size]
        if len(chunk) < 32000: chunk = np.pad(chunk, (0, 32000 - len(chunk)))
        frames = detector.inference(chunk[None, :])[0]  # (frames, 527), 100 frames per second
        frame_count = 50
        for j in range(0, len(frames) - frame_count + 1, frame_count):
            block = frames[j:j + frame_count]
            speech.append(float(block[:, speech_indices].max())); music.append(float(block[:, music_index].mean())); singing.append(float(block[:, singing_indices].max()))
    half_second_count = int(duration * 2); speech, music, singing = speech[:half_second_count], music[:half_second_count], singing[:half_second_count]
    db = [rms_db(audio[i * 16000:(i + 1) * 16000]) for i in range(half_second_count)]
    # Start with definite speech (>= threshold), then include adjacent weaker cells (>= threshold - 0.2) to keep quiet phrase edges.
    windows = []; start = None
    for i, probability in enumerate(speech + [0]):
        active = probability >= threshold - 0.2 and (i >= half_second_count or db[i] > -55)
        if active and start is None: start = i
        if not active and start is not None:
            if max(speech[start:i]) >= threshold: windows.append([start * 0.5, i * 0.5])
            start = None
    merged = []
    for start, end in windows:  # Merge speech gaps of 1 second or less into one line.
        if merged and start - merged[-1][1] <= 1.0: merged[-1][1] = end
        else: merged.append([start, end])
    merged = [[round(start, 2), round(min(end, duration), 2)] for start, end in merged]
    audible = [level > -50 for level in db]
    music_windows = []  # Original music: join gaps <= 1 second; ignore windows shorter than 1.5 seconds.
    for i, probability in enumerate(music):
        if probability > 0.3:
            if music_windows and i * 0.5 - music_windows[-1][1] <= 1.0: music_windows[-1][1] = (i + 1) * 0.5
            else: music_windows.append([i * 0.5, (i + 1) * 0.5])
    music_windows = [[round(start, 2), round(min(end, duration), 2)] for start, end in music_windows if end - start >= 1.5]
    return {"speech_windows": merged, "speech_ratio": round(sum(end - start for start, end in merged) / duration, 3), "original_audio_music_windows": music_windows,
            "original_audio_music_ratio": round(float(np.mean([probability > 0.3 for probability in music])), 3) if music else 0.0,
            "original_audio_singing_ratio": round(float(np.mean([probability > 0.4 for probability in singing])), 3) if singing else 0.0,
            "original_audio_active_ratio": round(float(np.mean(audible)), 3) if audible else 0.0,
            "original_audio_loudness_db": round(rms_db(audio), 1),
            "per_0_5_s": {"speech": [round(value, 2) for value in speech], "music": [round(value, 2) for value in music], "singing": [round(value, 2) for value in singing]}}


def infer_film_type(audio_analysis, has_subtitles=False):
    """Classify speech ratio; a film type in the cue sheet takes priority elsewhere."""
    if audio_analysis.get("not_measured"): return "drama" if has_subtitles else "no_dialogue"
    ratio = audio_analysis["speech_ratio"]
    return "no_dialogue" if ratio < 0.10 else ("voiceover" if ratio >= 0.6 else "drama")  # Sparse speech: music leads, with those lines protected separately.


def analyze_loudness(path):
    """Measure whole-file EBU R128 LUFS and true peak with ffmpeg."""
    result = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    summary = result[result.rfind("Summary:"):] if "Summary:" in result else ""
    integrated = re.search(r"I:\s*(-?[\d.]+)\s*LUFS", summary); peak = re.search(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", summary); variation = re.search(r"LRA:\s*(-?[\d.]+)\s*LU", summary)
    parse = lambda match: None if (match is None or match.group(1) == "-inf") else float(match.group(1))
    return {"LUFS": parse(integrated), "true_peak_dbtp": parse(peak), "loudness_variation_lu": parse(variation)}


def analyze_loudness_array(x, sr):
    """Measure an in-memory float32 mono or stereo audio array as above."""
    import tempfile
    x = np.asarray(x, np.float32); ch = 1 if x.ndim == 1 else x.shape[1]
    with tempfile.TemporaryDirectory() as directory:
        raw = f"{directory}/x.f32"; x.tofile(raw); wav = f"{directory}/x.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", raw, "-c:a", "pcm_f32le", wav], check=True)
        return analyze_loudness(wav)


def filter_phone_audible_audio(x, sr, highpass_hz=200.0):
    """Filter frequencies below 200 Hz, a starting estimate for phone speakers.

    Use this for the voice-to-music gap in voiceovers: strong bass can measure
    loud across all frequencies but sound quieter on a phone. In the second
    test round on 2026-11-29, one song had 82% of energy below 120 Hz.
    """
    import scipy.signal
    sos = scipy.signal.butter(4, highpass_hz, btype="high", fs=sr, output="sos")
    return scipy.signal.sosfilt(sos, np.asarray(x, np.float64), axis=0).astype(np.float32)


def analyze_texture(y, sr):
    """Measure roughness, spectral center, high-frequency and percussion shares.

    This describes sound texture, not tempo. A fast commentary test called one
    track too intense: roughness 0.29, center 2170 Hz. Perpetuum Mobile was just
    as fast (5 notes per second), but roughness 0.01 and center 930 Hz. See
    section 10 of the texture glossary. Roughness is noise-likeness from 1 to
    8 kHz; center is the weighted spectral center; high-frequency share is
    above 5 kHz. Only frequencies below 11 kHz count across sample rates.
    """
    import librosa
    y = np.asarray(y, np.float32)
    if y.ndim > 1: y = y.mean(axis=1)
    y = y[:int(240 * sr)]
    if len(y) < sr * 2 or not np.any(np.abs(y) > 1e-5): return None
    fft_size = 2048 if sr <= 24000 else 4096
    spectrum = np.abs(librosa.stft(y, n_fft=fft_size, hop_length=fft_size // 4)); frequencies = librosa.fft_frequencies(sr=sr, n_fft=fft_size)
    spectrum = spectrum[frequencies <= 11025]; frequencies = frequencies[frequencies <= 11025]
    volume = spectrum.sum(axis=0); spectrum = spectrum[:, volume > volume.max() * 0.01]  # Skip silent frames.
    power = spectrum ** 2; total = power.sum() + 1e-12
    harmonic, percussive = librosa.decompose.hpss(spectrum)
    band = power[(frequencies >= 1000) & (frequencies <= 8000)] + 1e-12
    roughness = float(np.mean(np.exp(np.mean(np.log(band), axis=0)) / np.mean(band, axis=0)))
    center = float(np.median((frequencies[:, None] * spectrum).sum(axis=0) / (spectrum.sum(axis=0) + 1e-9)))
    return {"roughness": round(roughness, 3), "spectral_centroid_hz": int(round(center)), "high_frequency_ratio": round(float(power[frequencies >= 5000].sum() / total), 4),
            "percussive_ratio": round(float((percussive ** 2).sum() / ((harmonic ** 2).sum() + (percussive ** 2).sum() + 1e-12)), 3),
            "low_frequency_ratio_below_120_hz": round(float(power[frequencies <= 120].sum() / total), 3)}


def load_atempo(path, sr, ch, speed):
    """Read a song with pitch-preserving ffmpeg atempo; for small beat-matching shifts."""
    if abs(speed - 1) < 1e-4: return load(path, sr, ch)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-vn", "-af", f"atempo={speed:.5f}", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"])
    audio = np.frombuffer(raw, np.float32).copy()
    return audio.reshape(-1, ch) if ch > 1 else audio


def analyze_fullness(w, sr=22050):
    """Percent of mel bands within 30 dB of the loudest band per frame.

    More instruments give a fuller sound. Section 7 of the texture glossary
    records an animated drama series: 45 was accepted, 64 was rejected as too
    grand. This measure cannot determine a track's personality.
    """
    import librosa
    if len(w) < sr: return None
    power = np.abs(librosa.stft(np.asarray(w, dtype=np.float32), n_fft=4096, hop_length=1024)) ** 2
    mel = librosa.power_to_db(librosa.feature.melspectrogram(S=power, sr=sr, n_mels=48), ref=np.max)
    return round(float(((mel > -30).mean(axis=0)).mean() * 100), 1)
