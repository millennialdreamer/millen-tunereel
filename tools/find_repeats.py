"""Find repeated melodic passages in an audio track."""
import sys
import os
import argparse
import warnings

import i18n
from i18n import t, tprint as print
import numpy as np
warnings.filterwarnings("ignore")
import librosa
import scipy.signal as signal
from common import load, save, out_path, find_existing

SR, HOP = 22050, 512


def find_repeated_sections(path, time_s, template_length_s=6.0, similarity_threshold=0.8):
    audio = load(path, SR)
    audio_identity = {"file_size_bytes": os.path.getsize(path), "modified_at": round(os.path.getmtime(path), 3)}
    chroma = librosa.feature.chroma_cqt(y=audio, sr=SR, hop_length=HOP)
    chroma = chroma / (np.linalg.norm(chroma, axis=0, keepdims=True) + 1e-9)
    onsets = librosa.onset.onset_detect(y=audio, sr=SR, hop_length=HOP, units="time", backtrack=True)
    snapped_time = float(onsets[np.argmin(np.abs(onsets - time_s))]) if len(onsets) and np.min(np.abs(onsets - time_s)) <= 1.0 else float(time_s)
    start_frame, template_frames = int(snapped_time * SR / HOP), int(template_length_s * SR / HOP)
    template = chroma[:, start_frame:start_frame + template_frames]
    if template.shape[1] < template_frames:
        raise SystemExit(t("find_repeats.template_too_short"))
    scores = np.array([(chroma[:, i:i + template_frames] * template).sum() / template_frames for i in range(chroma.shape[1] - template_frames)])
    peaks, _ = signal.find_peaks(scores, height=similarity_threshold, distance=int(3 * SR / HOP))
    matches = [{"time_s": round(i * HOP / SR, 2), "similarity": round(float(scores[i]), 3)} for i in peaks]
    return {"requested_time_s": time_s, "snap_to_nearest_onset": round(snapped_time, 2), "template_length_s": template_length_s, "matching_locations": matches, "audio_identity": audio_identity}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", metavar="audio")
    parser.add_argument("time_s", type=float, metavar="second")
    parser.add_argument("--length", "--长", dest="template_length_s", type=float, default=6.0, help=t("find_repeats.help_length"))
    parser.add_argument("--threshold", "--门", dest="similarity_threshold", type=float, default=0.8, help=t("find_repeats.help_threshold"))
    args = parser.parse_args()
    result = find_repeated_sections(args.audio, args.time_s, args.template_length_s, args.similarity_threshold)
    print(t("find_repeats.template", start=result["snap_to_nearest_onset"], length=args.template_length_s))
    for match in result["matching_locations"]:
        print(t("find_repeats.match", time=f"{match['time_s']:>7}", similarity=match["similarity"]))
    existing_path = find_existing(args.audio, "analysis")
    if os.path.exists(existing_path):
        data = i18n.load_path(existing_path)
        data.setdefault("repeat_search", [])
        data["repeat_search"] = [item for item in data["repeat_search"] if abs(item["snap_to_nearest_onset"] - result["snap_to_nearest_onset"]) > 0.05] + [result]
        destination = out_path(args.audio, "analysis")
        save(data, destination)
        print(t("find_repeats.saved", path=destination))
