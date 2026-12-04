"""Measure tempo, dynamics, vocals, repeated sections, melody entry, cut points, headroom use, texture, and phone playback.
This reports measurements only. Sections are grouped by repetition and loudness, not by verse or chorus labels; verify whether the strongest repeated section is the chorus.

Usage:
  python analyze_track.py <audio> [--no-vocal-detect]
Output: <audio>.analysis.json (existing measurements are reused)
"""
import sys, os, json, argparse, csv
import i18n
from i18n import t, tprint as print
import numpy as np, scipy, scipy.signal, scipy.ndimage, scipy.linalg, scipy.sparse.csgraph
import common
import librosa
from sklearn.cluster import KMeans
from common import load, save, out_path, find_existing
from config import get_config

SR = 22050
PANNS = get_config('model_dir')
# These labels match the English class names in external PANNs model metadata.
VOCAL_CLASSES = ["Singing", "Male singing", "Female singing", "Child singing", "Choir", "Rapping", "Vocal music", "A capella", "Humming", "Chant"]


def analyze_sections(audio):
    """Cluster sections from beat-aligned timbral and harmonic self-similarity (the method described by McFee & Ellis in the librosa documentation)."""
    hop = 512
    tempo, beats = librosa.beat.beat_track(y=audio, sr=SR, hop_length=hop, trim=False)
    tempo = float(np.atleast_1d(tempo)[0])
    if len(audio) / SR <= 15:
        # Very short audio is not stable enough for spectral clustering; keep it as one section.
        return tempo, np.asarray(beats), [[0.0, len(audio) / SR, 0]]
    if len(beats) < 16:                       # Without a clear beat (ambient music), use one-second frames.
        beats = np.arange(0, len(audio) // hop, int(SR / hop))
    C = librosa.amplitude_to_db(np.abs(librosa.cqt(y=audio, sr=SR, hop_length=hop, bins_per_octave=36, n_bins=36 * 6)), ref=np.max)
    Cs = librosa.util.sync(C, beats, aggregate=np.median)
    M = librosa.util.sync(librosa.feature.mfcc(y=audio, sr=SR, hop_length=hop, n_mfcc=13), beats)
    n = Cs.shape[1]
    w = max(3, min(9, n // 20)) | 1
    R = librosa.segment.recurrence_matrix(Cs, width=3, mode="affinity", sym=True)
    Rf = librosa.segment.timelag_filter(scipy.ndimage.median_filter)(R, size=(1, w))
    pd = np.sum(np.diff(M, axis=1) ** 2, axis=0)
    sig = np.median(pd) + 1e-9
    Rp = np.diag(np.exp(-pd / sig), k=1) + np.diag(np.exp(-pd / sig), k=-1)
    dp, dr = Rp.sum(axis=1), Rf.sum(axis=1)
    mu = dp.dot(dp + dr) / (np.sum((dp + dr) ** 2) + 1e-9)
    A = mu * Rf + (1 - mu) * Rp
    L = scipy.sparse.csgraph.laplacian(A, normed=True)
    _, evecs = scipy.linalg.eigh(L)
    evecs = scipy.ndimage.median_filter(evecs, size=(w, 1))
    k = int(np.clip(round(len(audio) / SR / 45) + 2, 3, 6))        # Roughly one section type per 45 seconds, with 3–6 types.
    X = evecs[:, :k] / (np.cumsum(evecs ** 2, axis=1)[:, k - 1:k] ** 0.5 + 1e-9)
    ids = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(X)
    bt = librosa.frames_to_time(beats, sr=SR, hop_length=hop)
    bt = np.concatenate([bt, [len(audio) / SR]])
    boundaries = [0] + [i for i in range(1, n) if ids[i] != ids[i - 1]] + [n]
    segs = []
    for a, b in zip(boundaries[:-1], boundaries[1:]):
        t0, t1 = float(bt[min(a, len(bt) - 1)]), float(bt[min(b, len(bt) - 1)])
        if a == 0: t0 = 0.0
        segs.append([t0, t1, int(ids[a])])
    # Merge sections shorter than 6 seconds into the previous section.
    out = []
    for s in segs:
        if out and (s[1] - s[0] < 6.0 or out[-1][2] == s[2]): out[-1][1] = s[1]
        else: out.append(s)
    if len(out) > 1 and out[0][1] - out[0][0] < 6.0:
        out[1][0] = out[0][0]; out = out[1:]
    return tempo, bt[:-1], out


def analyze_vocals(audio):
    labels_path = os.path.join(PANNS, "class_labels_indices.csv"); weights_path = os.path.join(PANNS, "Cnn14_DecisionLevelMax.pth")
    try:
        # Check the two files first and load through the shared loader: importing panns_inference directly lets that
        # library fetch missing files with wget, and these tools must never download a model on their own.
        if not (os.path.isfile(labels_path) and os.path.isfile(weights_path)): raise FileNotFoundError(PANNS)
        with open(labels_path, encoding="utf-8") as stream: names = [r["display_name"] for r in csv.DictReader(stream)]
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):       # keep the library's own start-up lines out of the output
            sed = common._load_original_audio_detector(names, weights_path)
    except ModuleNotFoundError as ex:                    # the optional package (or torch) is not installed
        return None, t("analyze_track.vocals_package_missing", package=ex.name or "panns-inference")
    except FileNotFoundError:                            # the optional model files are not downloaded
        return None, t("analyze_track.vocals_model_missing", model_dir=PANNS)
    except Exception as ex:
        return None, t("analyze_track.vocals_unmeasured", error=type(ex).__name__)
    y32 = librosa.resample(audio, orig_sr=SR, target_sr=32000); seg = 32000 * 10; out = []
    vi = [names.index(n) for n in VOCAL_CLASSES if n in names]
    for i in range(0, len(y32), seg):
        c = y32[i:i + seg]
        if len(c) < 32000: continue
        out.append(float(sed.inference(c[None, :])[0].max(axis=0)[vi].max()))
    return out, ""


def get_audio_identity(path):
    """Identify the current file at this path by size and modification time; both change when the file is replaced."""
    return {'file_size_bytes': os.path.getsize(path), 'modified_at': round(os.path.getmtime(path), 3)}


def is_same_audio_file(previous_analysis, audio_identity, output_path, path):
    """Check whether an analysis belongs to the current file. Legacy analyses without identity use the old rule: analysis is newer than audio and size is unchanged."""
    previous_identity = previous_analysis.get('audio_identity')
    if isinstance(previous_identity, dict) and 'modified_at' in previous_identity:
        return previous_identity.get('file_size_bytes') == audio_identity['file_size_bytes'] and abs(float(previous_identity['modified_at']) - audio_identity['modified_at']) < 0.01
    return os.path.getmtime(output_path) >= os.path.getmtime(path) and previous_analysis.get('file_size_bytes', audio_identity['file_size_bytes']) == audio_identity['file_size_bytes']


def merge_repeat_search_results(analysis, output_path, audio_identity, path=None):
    """Keep repeat-search results during recomputation only when they belong to this file; discard results for a replaced track and report it."""
    existing_path = find_existing(path or analysis.get("file_path", ""), "analysis")
    if os.path.exists(existing_path):
        try:
            with open(existing_path, encoding="utf-8") as f: previous_analysis = i18n.load(f)
            if previous_analysis.get('repeat_search'):
                if is_same_audio_file(previous_analysis, audio_identity, existing_path, path or analysis['file_path']):
                    analysis['repeat_search'] = previous_analysis['repeat_search']
                else:
                    analysis.setdefault('warnings', []).append(t("analyze_track.repeat_result_discarded"))
        except Exception: pass
    return analysis


def analyze_track(path, analyze_vocals=True, recompute=False):
    detect_vocals = globals()["analyze_vocals"]
    output_path = out_path(path, "analysis")
    existing_path = find_existing(path, "analysis")
    audio_identity = get_audio_identity(path)
    if os.path.exists(existing_path) and not recompute:
        try:
            with open(existing_path, encoding="utf-8") as f: previous_analysis = i18n.load(f)
        except Exception: previous_analysis = None      # Treat a corrupt analysis as missing and measure again.
        # If the track changed, do not reuse the old analysis.
        if previous_analysis and is_same_audio_file(previous_analysis, audio_identity, existing_path, path): return previous_analysis
    audio = load(path, SR); duration_s = len(audio) / SR
    if duration_s < 8: raise SystemExit(t("analyze_track.too_short", duration=f"{duration_s:.1f}"))
    hop = SR // 2
    rms = librosa.feature.rms(y=audio, frame_length=hop, hop_length=hop, center=False)[0]
    db = 20 * np.log10(rms + 1e-9)
    active = db > (np.percentile(db, 95) - 45)
    # Melody entry: use only the mid band (300–4000 Hz, where the melody sits; bass underlay does not count). Find the first point 8 dB below the later main-body median that stays there for 2 seconds.
    # Listening feedback noted that the first ten-plus seconds seemed silent when melody entry was measured from any music. The first 30 seconds of “Kaze no Toorimichi” have loud bass underlay that full-band loudness does not reveal.
    sos = scipy.signal.butter(4, [300, 4000], btype="band", fs=SR, output="sos")
    ym = scipy.signal.sosfilt(sos, audio)
    mdb = 20 * np.log10(librosa.feature.rms(y=ym, frame_length=hop, hop_length=hop, center=False)[0] + 1e-9)
    later = mdb[len(mdb) // 4:]
    main_level = float(np.median(later[later > np.percentile(later, 95) - 45])) if len(later) else float(np.median(mdb))
    melody_entry_s = 0.0
    for i in range(len(mdb) - 4):
        if (mdb[i:i + 4] > main_level - 8).all(): melody_entry_s = i * 0.5; break
    audio_end_s = float((np.where(active)[0].max() + 1) * 0.5) if active.any() else duration_s
    tempo, beats, segs = analyze_sections(audio)
    classes = {}
    for a, b, c in segs:
        i0, i1 = int(a * 2), max(int(a * 2) + 1, int(b * 2))
        classes.setdefault(c, []).append((a, b, float(np.mean(db[i0:i1]))))
    class_names = {}                                   # Assign section labels in order of first appearance.
    for a, b, c in segs:
        if c not in class_names: class_names[c] = "ABCDEF"[len(class_names)]
    sections = []
    for a, b, c in segs:
        i0, i1 = int(a * 2), max(int(a * 2) + 1, int(b * 2))
        sections.append({'start': round(a, 2), 'end': round(b, 2), 'length_s': round(b - a, 2), 'class_label': class_names[c],
                    'loudness_db': round(float(np.mean(db[i0:i1])), 1), 'class_occurrences': len(classes[c])})
    from common import analyze_fullness as _analyze_fullness
    for s_ in sections: s_['fullness'] = _analyze_fullness(audio[int(s_['start'] * SR):int(s_['end'] * SR)], SR)
    fullness_per_8_s = [_analyze_fullness(audio[int(a * SR):int((a + 8) * SR)], SR) for a in range(0, max(1, int(duration_s) - 7), 8)]
    # Strongest repeated section: the loudest on average among classes occurring at least twice; otherwise use the loudest class.
    cand = {c: v for c, v in classes.items() if len(v) >= 2 and sum(b - a for a, b, _ in v) >= 15} or classes
    strongest_class = max(cand, key=lambda c: np.mean([x[2] for x in cand[c]]))
    strongest_sections = [{'start': round(a, 2), 'end': round(b, 2), 'loudness_db': round(e, 1)} for a, b, e in classes[strongest_class]]
    # Loudest point after 8-second smoothing.
    k = 16; sm = np.convolve(np.pad(db, (k // 2, k // 2), mode="edge"), np.ones(k) / k, mode="valid")[:len(db)]; loudest_point = float(np.argmax(sm) * 0.5)
    # Rising boundary: the next section is at least 3 dB louder and above the track median; a candidate build point.
    median_level = float(np.median(db[active])) if active.any() else float(np.median(db))
    h2 = SR // 20                                                   # 50 ms frames, used to refine a boundary to the actual rise.
    fine = 20 * np.log10(librosa.feature.rms(y=audio, frame_length=h2 * 2, hop_length=h2, center=True)[0] + 1e-9)

    def refine(time_s, search_range_s=2.5):
        i0, i1 = max(20, int((time_s - search_range_s) * 20)), min(len(fine) - 20, int((time_s + search_range_s) * 20))
        if i1 <= i0: return round(time_s, 2)
        rise = [fine[i:i + 20].mean() - fine[i - 20:i].mean() for i in range(i0, i1)]
        return round((i0 + int(np.argmax(rise))) / 20, 2)
    # Phrase gaps are clear loudness dips between sung or played phrases; finer than sections and useful for endings and cuts.
    fs = np.convolve(fine, np.ones(6) / 6, mode="same")
    valleys, _ = scipy.signal.find_peaks(-fs, prominence=9.0, distance=80)      # Require a dip of at least 9 dB and 4 seconds between dips; 4 dB marks too many points in piano tracks.
    phrase_gaps_s = [round(float(i / 20), 2) for i in valleys if melody_entry_s < i / 20 < audio_end_s - 1]
    def find_rise(time_s, width_s=12.0):
        """Section boundaries come from repeated timbre and harmony patterns, so they can trail the actual loudness rise by several seconds (Nov 29 evening: the “Dayvan Cowboy” boundary was at 137 s, the real rise at 126 s, an 11 s difference. Starting at the boundary would make the lift arrive early). Search 12 seconds around the boundary for the point where the following 4 seconds are loudest relative to the prior 4 seconds, then refine to 50 ms. Keep the boundary if the rise is under 3 dB."""
        i0, i1 = max(80, int((time_s - width_s) * 20)), min(len(fine) - 80, int((time_s + width_s) * 20))
        if i1 <= i0: return time_s
        rise = [fine[i:i + 80].mean() - fine[i - 80:i].mean() for i in range(i0, i1)]
        k = int(np.argmax(rise))
        return (i0 + k) / 20 if rise[k] >= 3.0 else time_s
    def settle_rise(time_s):
        """If a clear rise already occurs within 2.5 seconds of the boundary (at least a 4 dB difference across the preceding and following seconds), use it; this older method is most accurate for abrupt entries. Otherwise, widen the search to 12 seconds."""
        r = refine(time_s); i = int(r * 20)
        if 20 <= i < len(fine) - 20 and fine[i:i + 20].mean() - fine[i - 20:i].mean() >= 4.0: return r
        return refine(find_rise(time_s))
    rising_boundaries = [{'time_s': s2['start'], 'trim_s': settle_rise(s2['start']), 'from_db': s1['loudness_db'], 'to_db': s2['loudness_db']} for s1, s2 in zip(sections[:-1], sections[1:])
            if s2['loudness_db'] - s1['loudness_db'] >= 3 and s2['loudness_db'] >= median_level - 1 and s2['length_s'] >= 8]
    onset = librosa.onset.onset_strength(y=audio, sr=SR)
    # Rhythm clarity: similarity between onset patterns one beat apart (0–1). Repeating patterns such as arpeggios or drums score higher than rubato solos or ambient music.
    # Sparse but precise heavy beats (such as trailer hits) score low here, so onset-strength contrast is also considered; either metric can indicate a clear beat.
    oc = onset[:int(240 * SR / 512)] - onset[:int(240 * SR / 512)].mean()
    ac = librosa.autocorrelate(oc); ac = ac / (ac[0] + 1e-9); fps = SR / 512
    lo, hi = int(fps * 60 / 200), min(len(ac) - 1, int(fps * 60 / 50))
    rhythm = float(ac[lo:hi].max()) if hi > lo else 0.0
    contrast = float(np.std(onset) / (np.mean(onset) + 1e-9))
    # Voiceover suitability: estimate how much energy falls in the 1–4 kHz speech band; less energy competes less with speech.
    Sp = np.abs(librosa.stft(audio[:int(180 * SR)], n_fft=2048, hop_length=1024)) ** 2; fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    mid_frequency_ratio = float(Sp[(fr >= 1000) & (fr <= 4000)].sum() / (Sp.sum() + 1e-12))
    onsets = librosa.onset.onset_detect(onset_envelope=onset, sr=SR, units="time")
    density = len(onsets) / max(duration_s, 1)
    variation = float(np.percentile(db[active], 95) - np.percentile(db[active], 20)) if active.any() else 0.0
    from common import analyze_texture, filter_phone_audible_audio, rms_db as _rms
    texture = analyze_texture(audio, SR) or {}
    phone_loss_db = round(_rms(audio[np.abs(audio) > 1e-5]) - _rms(filter_phone_audible_audio(audio, SR)[np.abs(audio) > 1e-5]), 1) if np.any(np.abs(audio) > 1e-5) else None
    for s_ in sections:
        q = analyze_texture(audio[int(s_['start'] * SR):int(s_['end'] * SR)], SR)
        if q: s_['roughness'] = q['roughness']; s_['spectral_centroid_hz'] = q['spectral_centroid_hz']
    analysis = {'file_path': os.path.abspath(path), 'file_size_bytes': os.path.getsize(path), 'audio_identity': audio_identity, 'duration_s': round(duration_s, 2), 'tempo_bpm': round(tempo, 1), 'has_clear_beat': bool(len(beats) >= 16 and (rhythm >= 0.4 or contrast > 0.9)), 'rhythm_clarity': round(rhythm, 2), 'onset_strength_contrast': round(contrast, 2),
           'vocal_band_ratio': round(mid_frequency_ratio, 3), 'vocal_band_note': t("analyze_track.vocal_band_note"),
           'melody_entry_s': round(melody_entry_s, 1), 'audio_end_s': round(audio_end_s, 1), 'loudest_point_s_smoothed_8_s': round(loudest_point, 1),
           'variation_db': round(variation, 1), 'onsets_per_second': round(density, 2),
           'texture': texture, 'texture_note': t("analyze_track.texture_note"),
           'phone_loss_db': phone_loss_db, 'phone_note': t("analyze_track.phone_note"),
           'sections': sections, 'strongest_repeat_class': class_names[strongest_class], 'strongest_repeat_sections': strongest_sections,
           'rising_boundaries': rising_boundaries,
           'editable_boundaries_s': [round(s['start'], 2) for s in sections[1:]],
           'phrase_gaps_s': phrase_gaps_s,
           'fullness_per_8_s': fullness_per_8_s, 'fullness_max': max([x for x in fullness_per_8_s if x is not None] or [0]),
           'fullness_note': t("analyze_track.fullness_note"),
           'beat_times_s': [round(float(time_s), 2) for time_s in beats], 'loudness_db_per_0_5_s': [round(float(x), 1) for x in db]}
    if analyze_vocals:
        pv, note = detect_vocals(audio)
        if pv is None: analysis['vocals'] = note
        else:
            analysis['vocal_probability_per_10_s'] = [round(x, 3) for x in pv]; analysis['vocal_ratio'] = round(float(np.mean(np.array(pv) > 0.4)), 3)
            analysis['vocals_warning'] = t("analyze_track.vocals_warning")
    else:
        analysis['vocals'] = t("analyze_track.vocals_skipped")
    # Estimated headroom use (see references/04_Texture_Glossary.md; initial values).
    headroom_use = 2 if density < 1.5 else 3
    if variation < 6 and density < 1.0: headroom_use = 1
    if isinstance(analysis.get('vocal_ratio'), float) and analysis['vocal_ratio'] > 0.3: headroom_use = 4
    if variation > 14: headroom_use += 1
    analysis['headroom_use_estimate'] = int(min(headroom_use, 5)); analysis['headroom_use_note'] = t("analyze_track.headroom_note")
    merge_repeat_search_results(analysis, output_path, audio_identity, path)
    save(analysis, output_path)
    return analysis


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument('audio', metavar="audio"); ap.add_argument("--no-vocal-detect", "--不认人声", dest="no_vocal_detect", action="store_true", help=t("analyze_track.help_no_vocal")); ap.add_argument("--recompute", "--重算", dest="recompute", action="store_true", help=t("analyze_track.help_recompute"))
    a = ap.parse_args()
    r = analyze_track(a.audio, not a.no_vocal_detect, a.recompute)
    print(t("analyze_track.summary", duration=r["duration_s"], tempo=r["tempo_bpm"], melody=r["melody_entry_s"], loudest=r["loudest_point_s_smoothed_8_s"], variation=r["variation_db"], vocals=r.get("vocal_ratio", r.get("vocals")), headroom=r["headroom_use_estimate"]))
    section_text = "  ".join(t("analyze_track.section_item", label=i18n.display(s["class_label"], "class_label"), start=f"{s['start']:.0f}", end=f"{s['end']:.0f}", loudness=f"{s['loudness_db']:.0f}", fullness=s.get("fullness")) for s in r["sections"])
    print(t("analyze_track.sections", sections=section_text))
    starts = t("common.list_separator").join(f"{s['start']:.1f}s" for s in r["strongest_repeat_sections"])
    print(t("analyze_track.strongest_sections", label=i18n.display(r["strongest_repeat_class"], "strongest_repeat_class"), starts=starts))
    print(t("analyze_track.phrase_gaps", count=len(r["phrase_gaps_s"])))
    q = r.get("texture") or {}
    if q: print(t("analyze_track.texture", roughness=q["roughness"], centroid=q["spectral_centroid_hz"], high=f"{q['high_frequency_ratio']:.1%}", percussive=f"{q['percussive_ratio']:.0%}", low=f"{q['low_frequency_ratio_below_120_hz']:.0%}", phone=r.get("phone_loss_db")))
    rising = t("common.list_separator").join(t("analyze_track.rising_item", time=f"{x['time_s']:.1f}", trim=x["trim_s"], from_db=f"{x['from_db']:.0f}", to_db=f"{x['to_db']:.0f}") for x in r["rising_boundaries"]) or t("analyze_track.none")
    print(t("analyze_track.rising_boundaries", boundaries=rising))
