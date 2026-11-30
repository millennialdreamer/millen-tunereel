"""找重复：给歌里一个时间点，找出这首歌里"旋律和它一样"的其他地方，准到 0.1 秒上下。
用在：量歌.py 给的段落交界只准到 1 秒上下（安静的钢琴曲实测会差 1–6 秒），最重要的那个点要对准时，用它核一次。
办法：把那个点后面几秒的音高分布当模板，在整首歌里滑着比。只量事实，不下判断。

用法：
  python 找重复.py <音频> <秒> [--长 6] [--门 0.8]
出：打印，并记进 <音频>.量.json 的 "找重复"（自查.py 会把这些点也算作歌的交界）
"""
import sys, os, json, argparse, warnings
import i18n
from i18n import tprint as print, T
import numpy as np
warnings.filterwarnings("ignore")
import librosa, scipy.signal as ss
from 共用 import load, 存

SR, HOP = 22050, 512


def 找(path, 秒, 长=6.0, 门=0.8):
    y = load(path, SR)
    身份 = {"文件大小": os.path.getsize(path), "修改时间": round(os.path.getmtime(path), 3)}
    C = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=HOP)
    C = C / (np.linalg.norm(C, axis=0, keepdims=True) + 1e-9)
    起音 = librosa.onset.onset_detect(y=y, sr=SR, hop_length=HOP, units="time", backtrack=True)
    贴 = float(起音[np.argmin(np.abs(起音 - 秒))]) if len(起音) and np.min(np.abs(起音 - 秒)) <= 1.0 else float(秒)
    a, n = int(贴 * SR / HOP), int(长 * SR / HOP)
    T = C[:, a:a + n]
    if T.shape[1] < n: raise SystemExit("这个点离歌尾太近，模板不够长")
    分 = np.array([(C[:, i:i + n] * T).sum() / n for i in range(C.shape[1] - n)])
    pk, _ = ss.find_peaks(分, height=门, distance=int(3 * SR / HOP))
    同 = [{"秒": round(i * HOP / SR, 2), "像": round(float(分[i]), 3)} for i in pk]
    return {"给的秒": 秒, "贴到最近的起音": round(贴, 2), "模板长": 长, "同样的地方": 同, "音频身份": 身份}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("音频", metavar="audio"); ap.add_argument("秒", type=float, metavar="second"); ap.add_argument("--length", "--长", dest="长", type=float, default=6.0, help=T("拿多长的一段去比，单位秒（默认 6）")); ap.add_argument("--threshold", "--门", dest="门", type=float, default=0.8, help=T("像到多少才算同一段，0 到 1（默认 0.8）"))
    a = ap.parse_args()
    r = 找(a.音频, a.秒, a.长, a.门)
    print(f"模板：{r['贴到最近的起音']}s 起 {a.长}s")
    for x in r["同样的地方"]: print(f"  {x['秒']:>7}s  像 {x['像']}")
    q = a.音频 + ".量.json"
    if os.path.exists(q):
        d = i18n.load_path(q); d.setdefault("找重复", [])
        d["找重复"] = [x for x in d["找重复"] if abs(x["贴到最近的起音"] - r["贴到最近的起音"]) > 0.05] + [r]
        存(d, q); print("已记进", q)
