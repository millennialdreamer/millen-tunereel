"""配乐 skill 小工具共用部分。
依赖 numpy；滤波用 scipy，频谱分析用 librosa，原声识别用 panns-inference 和 torch。
读音视频、量响度还需要 PATH 中的 ffmpeg、ffprobe。
"""
import os, re, json, subprocess, hashlib
import i18n
import numpy as np
from 配置 import 配置, 要目录

缓存 = 配置("音频缓存")


def 要SSD():
    要目录("音频缓存")


要缓存 = 要SSD


def load(path, sr=22050, ch=1):
    """用 ffmpeg 读任何音视频的声音，返回 float32。ch=1 是一维，ch=2 是 (n,2)。"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        if not 有音轨(path) and os.path.exists(path):      # 没有声音轨的视频（AI 生成的默片常见）：当成全程无声
            y = np.zeros(int(时长(path) * sr) * ch, np.float32)
            return y.reshape(-1, ch) if ch > 1 else y
        raise SystemExit(f"读不了声音：{path}\n{r.stderr.decode(errors='ignore')[-300:]}")
    y = np.frombuffer(r.stdout, np.float32).copy()
    return y.reshape(-1, ch) if ch > 1 else y


def 有音轨(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return "audio" in out


def 时长(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(out.decode().strip())


def 有视频轨(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return "video" in out


def rms_db(x):
    x = np.asarray(x, np.float64)
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)) if len(x) else -90.0


def 读字幕(path):
    """读 srt，返回 [{起, 止, 字}]。双语字幕两行都算进"字"里，数字数时只数第一行。"""
    txt = open(path, encoding="utf-8-sig").read()
    out = []
    for blk in re.split(r"\n\s*\n", txt.strip()):
        ls = [l for l in blk.strip().splitlines() if l.strip()]
        for i, l in enumerate(ls):
            m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", l)
            if m:
                g = [int(x) for x in m.groups()]
                a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                字 = ls[i + 1:]
                out.append({"起": round(a, 3), "止": round(b, 3), "字": " / ".join(字), "首行": 字[0] if 字 else ""})
                break
    return out


def 数字数(s):
    """中日文按字算，英文按词算。"""
    cjk = len(re.findall(r"[぀-ヿ一-鿿]", s))
    en = len(re.findall(r"[A-Za-z0-9']+", s))
    return cjk + en


def 合并窗(窗, 隙=2.0, 前=0.4, 后=0.3):
    """相邻不到 2 秒的台词并成一段（试听反馈：音量不许忽高忽低）。"""
    w = sorted((a - 前, b + 后) for a, b in 窗)
    合 = []
    for a, b in w:
        if 合 and a - 合[-1][1] < 隙:
            合[-1] = (合[-1][0], max(合[-1][1], b))
        else:
            合.append((a, b))
    return [(max(0.0, a), b) for a, b in 合]


def 存(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f: i18n.dump(obj, f, ensure_ascii=False, indent=1)
    return path


def 短名(s, n=40):
    原名 = s
    s = re.sub(r"[\\/:*?\"<>|\s]+", "_", s).strip("_")
    前缀 = s[:n]
    if 前缀 != s:
        return 前缀 + "_" + hashlib.sha256(原名.encode()).hexdigest()[:8]
    return s or hashlib.md5(s.encode()).hexdigest()[:8]


PANNS = 配置("模型目录")
说话类 = ["Speech", "Male speech, man speaking", "Female speech, woman speaking", "Child speech, kid speaking", "Conversation", "Narration, monologue"]
唱歌类 = ["Singing", "Male singing", "Female singing", "Child singing", "Choir", "Rapping", "Vocal music", "A capella", "Humming", "Chant"]


def _原声识别器(标签, 权重路径):
    import importlib.util
    import sys
    from types import ModuleType

    # panns-inference 0.1.1 在导入 config 时会去主目录找 CSV，构造时会用 wget 覆写过小的权重。
    if os.path.getsize(权重路径) < 300_000_000:
        raise ValueError(f"权重文件不完整，请补齐 {权重路径}")
    安装 = importlib.util.find_spec("panns_inference")
    if 安装 is None:
        raise ModuleNotFoundError("缺少 panns-inference")
    # 在独立包名下加载原装 inference，让它的相对导入 .config 直接拿到本次的标签。
    # 标签不同就用不同的模块，其他工具直接 import panns_inference 时仍使用它自己的配置。
    包名 = "_配乐_panns_" + hashlib.sha256("\0".join(标签).encode()).hexdigest()
    if 包名 not in sys.modules:
        包 = ModuleType(包名)
        包.__path__ = 安装.submodule_search_locations
        模型配置 = ModuleType(包名 + ".config")
        模型配置.labels = 标签
        模型配置.classes_num = len(标签)
        sys.modules.setdefault(模型配置.__name__, 模型配置)
        sys.modules.setdefault(包名, 包)
    推理 = importlib.import_module(包名 + ".inference")
    return 推理.SoundEventDetection(checkpoint_path=权重路径, device="cpu")


def 听原声(path, 门=0.5):
    """听片子自己的声音（PANNs）：哪几秒有人说话、原声里有没有音乐、是不是基本没声。
    没给字幕时靠它保护台词（2026-11-29：原来没字幕就没有任何保护）。
    认的是"有人说话"，不认说了什么；说话声很轻、被音乐盖着、或者是唱出来的，会漏。
    返回 {"说话窗", "说话占比", "原声有音乐占比", "原声有声占比", "原声响度dB", "每半秒": {"说话","音乐","唱"}}；模型装不起来返回 {"没量": 原因}。"""
    import csv
    标签表 = "class_labels_indices.csv"
    权重 = "Cnn14_DecisionLevelMax.pth"
    缺少 = [名 for 名 in (标签表, 权重) if not os.path.isfile(os.path.join(PANNS, 名))]
    if 缺少:
        return {"没量": f"缺少 {'、'.join(缺少)}，请放到模型目录 {PANNS}"}
    try:
        with open(os.path.join(PANNS, 标签表), encoding="utf-8") as 文件:
            names = [r["display_name"] for r in csv.DictReader(文件)]
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            sed = _原声识别器(names, os.path.join(PANNS, 权重))
    except Exception as ex:
        return {"没量": f"原声识别加载失败（{type(ex).__name__}: {ex}）。请检查依赖和模型目录 {PANNS} 里的 {标签表}、{权重}"}
    y = load(path, 32000); 长 = len(y) / 32000
    if 长 < 1: return {"没量": "片子不到 1 秒"}
    si = [names.index(n) for n in 说话类 if n in names]; mi = names.index("Music"); gi = [names.index(n) for n in 唱歌类 if n in names]
    说, 乐, 唱 = [], [], []
    seg = 32000 * 30
    for i in range(0, len(y), seg):
        c = y[i:i + seg]
        if len(c) < 32000: c = np.pad(c, (0, 32000 - len(c)))
        f = sed.inference(c[None, :])[0]            # (帧, 527)，每秒 100 帧
        k = 50
        for j in range(0, len(f) - k + 1, k):
            b = f[j:j + k]
            说.append(float(b[:, si].max())); 乐.append(float(b[:, mi].mean())); 唱.append(float(b[:, gi].max()))
    nb = int(长 * 2); 说, 乐, 唱 = 说[:nb], 乐[:nb], 唱[:nb]
    db = [rms_db(y[i * 16000:(i + 1) * 16000]) for i in range(nb)]
    # 先找"肯定在说话"的格（≥门），再把紧挨着的"有点像"的格（≥门-0.2）并进来：轻声、一句的头尾才不会漏
    窗 = []; 起 = None
    for i, p in enumerate(说 + [0]):
        有 = p >= 门 - 0.2 and (i >= nb or db[i] > -55)
        if 有 and 起 is None: 起 = i
        if not 有 and 起 is not None:
            if max(说[起:i]) >= 门: 窗.append([起 * 0.5, i * 0.5])
            起 = None
    合 = []
    for a, b in 窗:                                  # 中间断不到 1 秒的并成一句
        if 合 and a - 合[-1][1] <= 1.0: 合[-1][1] = b
        else: 合.append([a, b])
    合 = [[round(a, 2), round(min(b, 长), 2)] for a, b in 合]
    有声 = [d > -50 for d in db]
    乐窗 = []                                         # 原声里自带的音乐在哪几秒（断不到 1 秒的并起来，不到 1.5 秒的不算）
    for i, m in enumerate(乐):
        if m > 0.3:
            if 乐窗 and i * 0.5 - 乐窗[-1][1] <= 1.0: 乐窗[-1][1] = (i + 1) * 0.5
            else: 乐窗.append([i * 0.5, (i + 1) * 0.5])
    乐窗 = [[round(a, 2), round(min(b, 长), 2)] for a, b in 乐窗 if b - a >= 1.5]
    return {"说话窗": 合, "说话占比": round(sum(b - a for a, b in 合) / 长, 3), "原声有音乐窗": 乐窗,
            "原声有音乐占比": round(float(np.mean([m > 0.3 for m in 乐])), 3) if 乐 else 0.0,
            "原声有唱歌占比": round(float(np.mean([g > 0.4 for g in 唱])), 3) if 唱 else 0.0,
            "原声有声占比": round(float(np.mean(有声)), 3) if 有声 else 0.0,
            "原声响度dB": round(rms_db(y), 1),
            "每半秒": {"说话": [round(x, 2) for x in 说], "音乐": [round(x, 2) for x in 乐], "唱": [round(x, 2) for x in 唱]}}


def 判片型(听, 有字幕=False):
    """戏＝有人说话但不是从头说到尾；口播＝说话占六成以上；无台词＝没人说话，或说话不到片长一成（只有零星一两句）。只是起步判断，编排单里写了"片型"以它为准。"""
    if 听.get("没量"): return "戏" if 有字幕 else "无台词"
    p = 听["说话占比"]
    return "无台词" if p < 0.10 else ("口播" if p >= 0.6 else "戏")      # 说话不到一成：音乐当主角，那几句另外保护


def 响度(path):
    """成片响度（EBU R128，平台用的那种量法）：整条的 LUFS 和最高峰（dBTP）。用 ffmpeg 自带的量。"""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    尾 = r[r.rfind("Summary:"):] if "Summary:" in r else ""
    I = re.search(r"I:\s*(-?[\d.]+)\s*LUFS", 尾); P = re.search(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", 尾); L = re.search(r"LRA:\s*(-?[\d.]+)\s*LU", 尾)
    f = lambda m: None if (m is None or m.group(1) == "-inf") else float(m.group(1))
    return {"LUFS": f(I), "最高峰dBTP": f(P), "响度起伏LU": f(L)}


def 响度_数组(x, sr):
    """同上，量一段内存里的声音（(n,) 或 (n,2) 的 float32）。"""
    import tempfile
    x = np.asarray(x, np.float32); ch = 1 if x.ndim == 1 else x.shape[1]
    with tempfile.TemporaryDirectory() as td:
        raw = f"{td}/x.f32"; x.tofile(raw); wav = f"{td}/x.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", raw, "-c:a", "pcm_f32le", wav], check=True)
        return 响度(wav)


def 手机听得见(x, sr, 低切=200.0):
    """手机喇叭放不出 200 Hz 以下的声音（起步值）。把这部分滤掉，剩下的才是手机外放时真听得见的。
    口播片量"口播比音乐高多少"用它：重低音的曲子全频量着够响，手机上却偏小声（2026-11-29 第二轮：一首 82% 的能量在 120 Hz 以下的曲子）。"""
    import scipy.signal
    sos = scipy.signal.butter(4, 低切, btype="high", fs=sr, output="sos")
    return scipy.signal.sosfilt(sos, np.asarray(x, np.float64), axis=0).astype(np.float32)


def 躁不躁(y, sr):
    """一段音乐"毛不毛、亮不亮、敲得多不多"。量的是声音的质地，不是快慢。
    试听反馈（一条快节奏解说片）：「快节奏的可以 但有点太燃太躁了」——被嫌的那首毛糙 0.29、亮度重心 2170 Hz；
    同一天他说"欢快的也还行"的《Perpetuum Mobile》一样快（每秒 5 个音），毛糙只有 0.01、重心 930 Hz。尺子见 04_质感词典.md 第十节。
    毛糙＝1–8 千赫里声音有多像噪声（踩镲、失真、沙沙的合成器高，钢琴弦乐低）；亮度重心＝声音的重心在多少赫兹；
    高频占比＝5 千赫以上的能量占多少；敲击占比＝鼓和敲击那一层占多少。只算 11 千赫以下，不同采样率量出来一样。"""
    import librosa
    y = np.asarray(y, np.float32)
    if y.ndim > 1: y = y.mean(axis=1)
    y = y[:int(240 * sr)]
    if len(y) < sr * 2 or not np.any(np.abs(y) > 1e-5): return None
    nf = 2048 if sr <= 24000 else 4096
    S = np.abs(librosa.stft(y, n_fft=nf, hop_length=nf // 4)); fr = librosa.fft_frequencies(sr=sr, n_fft=nf)
    S = S[fr <= 11025]; fr = fr[fr <= 11025]
    响 = S.sum(axis=0); S = S[:, 响 > 响.max() * 0.01]          # 没声的帧不算
    P = S ** 2; tot = P.sum() + 1e-12
    H, Pc = librosa.decompose.hpss(S)
    带 = P[(fr >= 1000) & (fr <= 8000)] + 1e-12
    毛 = float(np.mean(np.exp(np.mean(np.log(带), axis=0)) / np.mean(带, axis=0)))
    重心 = float(np.median((fr[:, None] * S).sum(axis=0) / (S.sum(axis=0) + 1e-9)))
    return {"毛糙": round(毛, 3), "亮度重心Hz": int(round(重心)), "高频占比": round(float(P[fr >= 5000].sum() / tot), 4),
            "敲击占比": round(float((Pc ** 2).sum() / ((H ** 2).sum() + (Pc ** 2).sum() + 1e-12)), 3),
            "低频占比_120以下": round(float(P[fr <= 120].sum() / tot), 3)}


def load变速(path, sr, ch, 速):
    """读歌并不变调地变速（ffmpeg atempo）。速 1.03＝快 3%。只给"对拍"用，幅度要小。"""
    if abs(速 - 1) < 1e-4: return load(path, sr, ch)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-vn", "-af", f"atempo={速:.5f}", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"])
    y = np.frombuffer(raw, np.float32).copy()
    return y.reshape(-1, ch) if ch > 1 else y


def 体量(w, sr=22050):
    """一段声音有多"满"：每一帧里离最强不到 30 dB 的频带占多少（%）。乐器越多、声音越满，数越大。
    尺子见 references/04_质感词典.md 第七节（一个暖色动画短剧系列：45 认可过，64 被否"太宏大"）。量不出性格。"""
    import librosa
    if len(w) < sr: return None
    Sp = np.abs(librosa.stft(np.asarray(w, dtype=np.float32), n_fft=4096, hop_length=1024)) ** 2
    mel = librosa.power_to_db(librosa.feature.melspectrogram(S=Sp, sr=sr, n_mels=48), ref=np.max)
    return round(float(((mel > -30).mean(axis=0)).mean() * 100), 1)

