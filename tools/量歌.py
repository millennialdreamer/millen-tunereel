"""量歌：速度、能量起伏、有没有人声、段落（哪几段是重复的、哪段最强）、旋律真正进来的地方、能下刀的交界、占多少余量、质地（躁不躁）、手机上放不放得出来。
只量事实。段落是按"重复"和"响度"算出来的，不认识主歌副歌这些名字；"最强的重复段"多半是副歌，要自己核对。

用法：
  python 量歌.py <音频> [--不认人声]
出：<音频>.量.json（算过的直接读）
"""
import sys, os, json, argparse, csv
import i18n
from i18n import tprint as print, T
import numpy as np, scipy, scipy.signal, scipy.ndimage, scipy.linalg, scipy.sparse.csgraph
import librosa
from sklearn.cluster import KMeans
from 共用 import load, 存
from 配置 import 配置

SR = 22050
PANNS = 配置("模型目录")
人声类 = ["Singing", "Male singing", "Female singing", "Child singing", "Choir", "Rapping", "Vocal music", "A capella", "Humming", "Chant"]


def 段落(y):
    """按拍子对齐的音色和和声特征做"自相似"，谱聚类分段（librosa 文档里 McFee & Ellis 的做法）。"""
    hop = 512
    tempo, beats = librosa.beat.beat_track(y=y, sr=SR, hop_length=hop, trim=False)
    tempo = float(np.atleast_1d(tempo)[0])
    if len(y) / SR <= 15:
        # 短音频不足以稳定做谱聚类，保留为一个完整段落。
        return tempo, np.asarray(beats), [[0.0, len(y) / SR, 0]]
    if len(beats) < 16:                       # 没有明确拍子（氛围音乐）：改按 1 秒一格
        beats = np.arange(0, len(y) // hop, int(SR / hop))
    C = librosa.amplitude_to_db(np.abs(librosa.cqt(y=y, sr=SR, hop_length=hop, bins_per_octave=36, n_bins=36 * 6)), ref=np.max)
    Cs = librosa.util.sync(C, beats, aggregate=np.median)
    M = librosa.util.sync(librosa.feature.mfcc(y=y, sr=SR, hop_length=hop, n_mfcc=13), beats)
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
    k = int(np.clip(round(len(y) / SR / 45) + 2, 3, 6))        # 大约每 45 秒一种段落，3–6 种
    X = evecs[:, :k] / (np.cumsum(evecs ** 2, axis=1)[:, k - 1:k] ** 0.5 + 1e-9)
    ids = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(X)
    bt = librosa.frames_to_time(beats, sr=SR, hop_length=hop)
    bt = np.concatenate([bt, [len(y) / SR]])
    边 = [0] + [i for i in range(1, n) if ids[i] != ids[i - 1]] + [n]
    segs = []
    for a, b in zip(边[:-1], 边[1:]):
        t0, t1 = float(bt[min(a, len(bt) - 1)]), float(bt[min(b, len(bt) - 1)])
        if a == 0: t0 = 0.0
        segs.append([t0, t1, int(ids[a])])
    # 太短的段（不到 6 秒）并进前一段
    out = []
    for s in segs:
        if out and (s[1] - s[0] < 6.0 or out[-1][2] == s[2]): out[-1][1] = s[1]
        else: out.append(s)
    if len(out) > 1 and out[0][1] - out[0][0] < 6.0:
        out[1][0] = out[0][0]; out = out[1:]
    return tempo, bt[:-1], out


def 人声(y):
    try:
        from panns_inference import SoundEventDetection
        names = [r["display_name"] for r in csv.DictReader(open(f"{PANNS}/class_labels_indices.csv", encoding="utf-8"))]
        sed = SoundEventDetection(checkpoint_path=f"{PANNS}/Cnn14_DecisionLevelMax.pth", device="cpu")
    except Exception as ex:
        return None, f"没量（{type(ex).__name__}）"
    y32 = librosa.resample(y, orig_sr=SR, target_sr=32000); seg = 32000 * 10; out = []
    vi = [names.index(n) for n in 人声类 if n in names]
    for i in range(0, len(y32), seg):
        c = y32[i:i + seg]
        if len(c) < 32000: continue
        out.append(float(sed.inference(c[None, :])[0].max(axis=0)[vi].max()))
    return out, ""


def 音频身份(path):
    """这个路径上现在是哪个文件：大小＋修改时间。换了文件（哪怕路径没变）这两样会变。"""
    return {"文件大小": os.path.getsize(path), "修改时间": round(os.path.getmtime(path), 3)}


def 同一个文件(旧, 身份, 出, path):
    """旧量测量的是不是现在这个文件。老量测没记身份的，照老办法认：量测比音频新、大小没变。"""
    旧身 = 旧.get("音频身份")
    if isinstance(旧身, dict) and "修改时间" in 旧身:
        return 旧身.get("文件大小") == 身份["文件大小"] and abs(float(旧身["修改时间"]) - 身份["修改时间"]) < 0.01
    return os.path.getmtime(出) >= os.path.getmtime(path) and 旧.get("文件大小", 身份["文件大小"]) == 身份["文件大小"]


def 合并找重复(res, 出, 身份, path=None):
    """重算时留住 找重复.py 记过的点——但只留量的是现在这个文件的；换过歌的旧点丢掉并说一声。"""
    if os.path.exists(出):
        try:
            with open(出, encoding="utf-8") as f: 旧 = i18n.load(f)
            if 旧.get("找重复"):
                if 同一个文件(旧, 身份, 出, path or res["文件"]):
                    res["找重复"] = 旧["找重复"]
                else:
                    res.setdefault("提醒", []).append("这个路径上的音频换过了：旧的\"找重复\"结果量的不是这首，已丢掉，要用就重新跑 找重复.py")
        except Exception: pass
    return res


def 量(path, 认人声=True, 重算=False):
    出 = path + ".量.json"
    身份 = 音频身份(path)
    if os.path.exists(出) and not 重算:
        try:
            with open(出, encoding="utf-8") as f: 旧 = i18n.load(f)
        except Exception: 旧 = None      # 坏的量测当没有，重量
        # 歌文件换过就不认旧的量测，重量
        if 旧 and 同一个文件(旧, 身份, 出, path): return 旧
    y = load(path, SR); 长 = len(y) / SR
    if 长 < 8: raise SystemExit(f"这段音频只有 {长:.1f} 秒，太短，量不了（最少需要 8 秒）")
    hop = SR // 2
    rms = librosa.feature.rms(y=y, frame_length=hop, hop_length=hop, center=False)[0]
    db = 20 * np.log10(rms + 1e-9)
    有声 = db > (np.percentile(db, 95) - 45)
    # 旋律真正进来：只看中频（300–4000 Hz，旋律所在；低音铺底不算），第一次升到"后面主体的中位数减 8 dB"并保持 2 秒
    # （试听反馈：「从音乐开始算就是有音乐开始算啊 前十多秒都没声音」——《風のとおり道》前 30 秒是很响的低音铺底，全频响度看不出来）
    sos = scipy.signal.butter(4, [300, 4000], btype="band", fs=SR, output="sos")
    ym = scipy.signal.sosfilt(sos, y)
    mdb = 20 * np.log10(librosa.feature.rms(y=ym, frame_length=hop, hop_length=hop, center=False)[0] + 1e-9)
    后 = mdb[len(mdb) // 4:]
    主体 = float(np.median(后[后 > np.percentile(后, 95) - 45])) if len(后) else float(np.median(mdb))
    进 = 0.0
    for i in range(len(mdb) - 4):
        if (mdb[i:i + 4] > 主体 - 8).all(): 进 = i * 0.5; break
    尾 = float((np.where(有声)[0].max() + 1) * 0.5) if 有声.any() else 长
    tempo, 拍, segs = 段落(y)
    种 = {}
    for a, b, c in segs:
        i0, i1 = int(a * 2), max(int(a * 2) + 1, int(b * 2))
        种.setdefault(c, []).append((a, b, float(np.mean(db[i0:i1]))))
    名 = {}                                   # 按第一次出现的先后叫 甲乙丙丁…
    for a, b, c in segs:
        if c not in 名: 名[c] = "甲乙丙丁戊己"[len(名)]
    段表 = []
    for a, b, c in segs:
        i0, i1 = int(a * 2), max(int(a * 2) + 1, int(b * 2))
        段表.append({"起": round(a, 2), "止": round(b, 2), "长": round(b - a, 2), "类": 名[c],
                    "响度dB": round(float(np.mean(db[i0:i1])), 1), "这类出现几次": len(种[c])})
    from 共用 import 体量 as _体量
    for s_ in 段表: s_["体量"] = _体量(y[int(s_["起"] * SR):int(s_["止"] * SR)], SR)
    体量8 = [_体量(y[int(a * SR):int((a + 8) * SR)], SR) for a in range(0, max(1, int(长) - 7), 8)]
    # 最强的重复段：出现 2 次以上的类里平均最响的；没有重复的就取最响的类
    cand = {c: v for c, v in 种.items() if len(v) >= 2 and sum(b - a for a, b, _ in v) >= 15} or 种
    强 = max(cand, key=lambda c: np.mean([x[2] for x in cand[c]]))
    强段 = [{"起": round(a, 2), "止": round(b, 2), "响度dB": round(e, 1)} for a, b, e in 种[强]]
    # 8 秒平滑后的最响处
    k = 16; sm = np.convolve(np.pad(db, (k // 2, k // 2), mode="edge"), np.ones(k) / k, mode="valid")[:len(db)]; 顶 = float(np.argmax(sm) * 0.5)
    # 变强的交界：下一段比上一段响 3 dB 以上、且高于全曲中位——"进高潮"的候选点
    中位 = float(np.median(db[有声])) if 有声.any() else float(np.median(db))
    h2 = SR // 20                                                   # 50 毫秒一格，用来把交界精修到"真正变响的那一下"
    fine = 20 * np.log10(librosa.feature.rms(y=y, frame_length=h2 * 2, hop_length=h2, center=True)[0] + 1e-9)

    def 精修(t, 范围=2.5):
        i0, i1 = max(20, int((t - 范围) * 20)), min(len(fine) - 20, int((t + 范围) * 20))
        if i1 <= i0: return round(t, 2)
        升 = [fine[i:i + 20].mean() - fine[i - 20:i].mean() for i in range(i0, i1)]
        return round((i0 + int(np.argmax(升))) / 20, 2)
    # 乐句间隙：响度明显凹下去的地方（一句唱完、弹完换气的地方），比段落细，收尾和下刀都能用
    fs = np.convolve(fine, np.ones(6) / 6, mode="same")
    谷, _ = scipy.signal.find_peaks(-fs, prominence=9.0, distance=80)      # 凹下去 9 dB 以上、相隔 4 秒以上才算（4 dB 时钢琴曲每 4 秒就有一处，太松）
    间隙 = [round(float(i / 20), 2) for i in 谷 if 进 < i / 20 < 尾 - 1]
    def 找升(t, 宽=12.0):
        """段落的边界是按音色、和声的重复分的，常比"真正变响的那一下"晚好几秒（11-29 晚：《Dayvan Cowboy》边界在 137 秒，真正变响在 126 秒，差 11 秒，
        照边界铺的话起飞那一下会早到）。先在边界前后 12 秒里找"后 4 秒比前 4 秒响得最多"的地方，再交给 精修 定到 50 毫秒。找到的那一下不到 3 dB 就还用边界。"""
        i0, i1 = max(80, int((t - 宽) * 20)), min(len(fine) - 80, int((t + 宽) * 20))
        if i1 <= i0: return t
        升 = [fine[i:i + 80].mean() - fine[i - 80:i].mean() for i in range(i0, i1)]
        k = int(np.argmax(升))
        return (i0 + k) / 20 if 升[k] >= 3.0 else t
    def 定升(t):
        """边界附近 2.5 秒里本来就有一下明显的变响（前后各 1 秒差 4 dB 以上）：就用它（老办法，对干脆的进入最准）。没有，才放宽到 12 秒去找。"""
        r = 精修(t); i = int(r * 20)
        if 20 <= i < len(fine) - 20 and fine[i:i + 20].mean() - fine[i - 20:i].mean() >= 4.0: return r
        return 精修(找升(t))
    变强 = [{"秒": s2["起"], "精修秒": 定升(s2["起"]), "从dB": s1["响度dB"], "到dB": s2["响度dB"]} for s1, s2 in zip(段表[:-1], 段表[1:])
            if s2["响度dB"] - s1["响度dB"] >= 3 and s2["响度dB"] >= 中位 - 1 and s2["长"] >= 8]
    onset = librosa.onset.onset_strength(y=y, sr=SR)
    # 律动清不清楚：起音轮廓隔一拍和自己像不像（0–1）。持续的固定音型（钢琴分解和弦、鼓组）高；自由速度的独奏、氛围低。
    # 稀疏但很准的重拍（预告片那种"咚——咚——"）这个数低，要靠起音的强弱对比（旧办法）认——所以两个数有一个过线就算有明确拍子
    oc = onset[:int(240 * SR / 512)] - onset[:int(240 * SR / 512)].mean()
    ac = librosa.autocorrelate(oc); ac = ac / (ac[0] + 1e-9); fps = SR / 512
    lo, hi = int(fps * 60 / 200), min(len(ac) - 1, int(fps * 60 / 50))
    律动 = float(ac[lo:hi].max()) if hi > lo else 0.0
    对比 = float(np.std(onset) / (np.mean(onset) + 1e-9))
    # 给口播垫底合不合适：人说话最要紧的 1–4 千赫，这首歌有多少能量挤在那里（越少越不挡口播）
    Sp = np.abs(librosa.stft(y[:int(180 * SR)], n_fft=2048, hop_length=1024)) ** 2; fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    中频 = float(Sp[(fr >= 1000) & (fr <= 4000)].sum() / (Sp.sum() + 1e-12))
    起音 = librosa.onset.onset_detect(onset_envelope=onset, sr=SR, units="time")
    密 = len(起音) / max(长, 1)
    起伏 = float(np.percentile(db[有声], 95) - np.percentile(db[有声], 20)) if 有声.any() else 0.0
    from 共用 import 躁不躁, 手机听得见, rms_db as _rms
    质地 = 躁不躁(y, SR) or {}
    手机少 = round(_rms(y[np.abs(y) > 1e-5]) - _rms(手机听得见(y, SR)[np.abs(y) > 1e-5]), 1) if np.any(np.abs(y) > 1e-5) else None
    for s_ in 段表:
        q = 躁不躁(y[int(s_["起"] * SR):int(s_["止"] * SR)], SR)
        if q: s_["毛糙"] = q["毛糙"]; s_["亮度重心Hz"] = q["亮度重心Hz"]
    res = {"文件": os.path.abspath(path), "文件大小": os.path.getsize(path), "音频身份": 身份, "时长": round(长, 2), "速度BPM": round(tempo, 1), "有明确拍子": bool(len(拍) >= 16 and (律动 >= 0.4 or 对比 > 0.9)), "律动清晰度": round(律动, 2), "起音强弱对比": round(对比, 2),
           "人声频段占比": round(中频, 3), "人声频段_说明": "1–4 千赫的能量占全部的多少。给口播垫底时越低越好；起步值，还没有尺子",
           "旋律进来秒": round(进, 1), "声音结束秒": round(尾, 1), "最响处秒_8秒平滑": round(顶, 1),
           "起伏dB": round(起伏, 1), "每秒起音数": round(密, 2),
           "质地": 质地, "质地_说明": "躁不躁看这里（不看快慢）：毛糙、亮度重心、高频占比、敲击占比。尺子见 04_质感词典.md 第十节：口播片上毛糙 0.29、重心 2170 Hz 的那首被嫌\"太燃太躁\"",
           "手机上少掉dB": 手机少, "手机_说明": "200 Hz 以下手机外放放不出来，这首歌有多少 dB 在那里。9 以上：仪表上够响、手机上偏小偏空",
           "段落": 段表, "最强的重复段_类": 名[强], "最强的重复段": 强段,
           "变强的交界": 变强,
           "能下刀的交界秒": [round(s["起"], 2) for s in 段表[1:]],
           "乐句间隙秒": 间隙,
           "体量_每8秒": 体量8, "体量_最大": max([x for x in 体量8 if x is not None] or [0]),
           "体量_说明": "每一帧里离最强不到 30 dB 的频带占多少（%）。尺子见 04_质感词典.md 第七节；量不出性格",
           "拍点秒": [round(float(t), 2) for t in 拍], "响度dB_每0.5秒": [round(float(x), 1) for x in db]}
    if 认人声:
        pv, 注 = 人声(y)
        if pv is None: res["人声"] = 注
        else:
            res["人声概率_每10秒"] = [round(x, 3) for x in pv]; res["人声占比"] = round(float(np.mean(np.array(pv) > 0.4)), 3)
            res["人声_提醒"] = "不可靠：实测漏判过《すずめ》（有人唱，量出来 0）。有没有人声以曲目资料为准，这个数只当旁证"
    else:
        res["人声"] = "没量（指定不认）"
    # 占多少余量（对照 references/04_质感词典.md；起步值）
    占 = 2 if 密 < 1.5 else 3
    if 起伏 < 6 and 密 < 1.0: 占 = 1
    if isinstance(res.get("人声占比"), float) and res["人声占比"] > 0.3: 占 = 4
    if 起伏 > 14: 占 += 1
    res["占余量_估"] = int(min(占, 5)); res["占余量_说明"] = "起步值：没算歌词语言和名气，有同语言歌词再加 1，是名曲再加 1"
    合并找重复(res, 出, 身份, path)
    存(res, 出)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("音频", metavar="audio"); ap.add_argument("--no-vocal-detect", "--不认人声", dest="不认人声", action="store_true", help=T("跳过认歌声那一步")); ap.add_argument("--recompute", "--重算", dest="重算", action="store_true", help=T("不用已有的量测，重新量一遍"))
    a = ap.parse_args()
    r = 量(a.音频, not a.不认人声, a.重算)
    print(f"{r['时长']}s｜{r['速度BPM']} BPM｜旋律进来 {r['旋律进来秒']}s｜最响处 {r['最响处秒_8秒平滑']}s｜起伏 {r['起伏dB']} dB｜人声占比 {r.get('人声占比', r.get('人声'))}｜占余量约 {r['占余量_估']}")
    print("段落：" + "  ".join(f"{s['类']}[{s['起']:.0f}-{s['止']:.0f}s {s['响度dB']:.0f}dB 体量{s.get('体量')}]" for s in r["段落"]))
    print(f"最强的重复段（{r['最强的重复段_类']}）起点：" + "、".join(f"{s['起']:.1f}s" for s in r["最强的重复段"]))
    print(f"乐句间隙 {len(r['乐句间隙秒'])} 处")
    q = r.get("质地") or {}
    if q: print(f"质地：毛糙 {q['毛糙']}｜亮度重心 {q['亮度重心Hz']} Hz｜高频 {q['高频占比']:.1%}｜敲击 {q['敲击占比']:.0%}｜120 Hz 以下 {q['低频占比_120以下']:.0%}｜手机上少掉 {r.get('手机上少掉dB')} dB")
    print("变强的交界：" + ("、".join(f"{x['秒']:.1f}s→精修 {x['精修秒']}s（{x['从dB']:.0f}→{x['到dB']:.0f}dB）" for x in r["变强的交界"]) or "没有"))
