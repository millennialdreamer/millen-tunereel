"""量片子：镜头长短、画面动得多不多、亮度、原声、有没有人说话、剪辑的步子、画面在哪里换了一口气，并拼一张"每个镜头一帧"的大图给模型看。
只量事实，不下判断。
- 硬切：先粗找再精修到一帧以内（对拍要用）。叠化、渐变另外找（"渐变秒"，准到半秒上下，会把大幅度的运镜误认进来）。
- 原声：自己听哪几秒有人说话、原声里有没有音乐，据此估片型（戏 / 口播 / 无台词）。没给字幕也能有台词窗，只是不算语速。
- 剪辑步子：这条片是不是照着某个拍子剪的（影视剪辑、卡点片常见），是的话大约多少 BPM。

用法：
  python 量片子.py <视频> [--字幕 xx.srt] [--出 目录]
出：<出>/片子量测.json、<出>/镜头拼图_1.jpg …
"""
import sys, os, re, argparse, subprocess
import i18n
from i18n import tprint as print, T
import numpy as np
from 共用 import load, 时长, 读字幕, 数字数, 合并窗, 存, 听原声, 判片型

FPS, W, H = 8, 160, 90


def 读小帧(path):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"fps={FPS},scale={W}:{H}",
                                   "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def 找切点(d):
    """d[i] 是第 i 帧和前一帧的差。切点＝差值远高于周围、又是局部最高的帧。"""
    n = len(d); cuts = []
    for i in range(1, n):
        a, b = max(0, i - FPS * 2), min(n, i + FPS * 2)
        周围 = np.delete(d[a:b], i - a)
        基 = np.median(周围) + 1e-6
        if d[i] > 18 and d[i] > 4 * 基 and d[i] >= d[max(0, i - 2):i + 3].max():
            if not cuts or (i - cuts[-1]) > FPS * 0.4:
                cuts.append(i)
    return cuts


def 精修切点(path, t, 宽=0.3):
    """粗找的切点只准到 1/8 秒。在它前后 0.3 秒里按片子本来的帧率再找一次，取画面变化最大的那一帧。"""
    a = max(0.0, t - 宽)
    # showinfo 的帧时间戳是按 info 级别打出来的：日志级别压到 error 就一行都没有，只能退回去按平均帧距估
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-ss", f"{a:.3f}", "-t", f"{2 * 宽:.3f}", "-i", path, "-an", "-vf", f"scale={W}:{H},showinfo",
                        "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True)
    f = np.frombuffer(r.stdout, np.uint8)
    if len(f) < 3 * W * H: return round(t, 3)
    f = f[:len(f) // (W * H) * W * H].reshape(-1, H, W).astype(np.int16)
    pts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr.decode(errors="ignore"))]
    d = np.abs(f[1:] - f[:-1]).mean(axis=(1, 2)); i = int(np.argmax(d)) + 1
    if len(pts) == len(f): return round(a + pts[i] - pts[0] + 0.0, 3) if pts[0] < 1e-6 else round(a + pts[i] - pts[0], 3)
    return round(a + i * (2 * 宽) / len(f), 3)


def 找渐变(F, cuts):
    """叠化、慢慢化过去的转场：一秒前后的颜色分布变了很多，附近又没有硬切。按颜色分布比，镜头平移不太会误认。"""
    q = (F // 64).astype(np.int32); idx = q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]
    hist = np.stack([np.bincount(x.ravel(), minlength=64) for x in idx]).astype(np.float32); hist /= hist.sum(axis=1, keepdims=True)
    k = FPS; hd = np.zeros(len(F))
    hd[k:] = 0.5 * np.abs(hist[k:] - hist[:-k]).sum(axis=1)
    out = []
    for i in range(k, len(F) - 1):
        if hd[i] >= 0.30 and hd[i] >= hd[max(k, i - k):i + k + 1].max():
            c = i - k // 2
            if all(abs(c - x) > FPS * 0.9 for x in cuts) and (not out or c - out[-1] > FPS * 1.5): out.append(c)
    return out


def _齐不齐(切, 长):
    """切点对某个速度"齐不齐"：把每个切点落在一拍里的位置画到一个圆上，都挤在同一处就齐（1），散开就不齐（0）。挑最齐的那个速度。"""
    步 = float(np.clip(12.0 / max(长, 1), 0.03, 0.5)); bpm = np.arange(60, 180 + 步, 步)
    R = np.abs(np.exp(2j * np.pi * 切[None, :] * bpm[:, None] / 60.0).mean(axis=1)); i = int(np.argmax(R))
    return float(R[i]), float(bpm[i])


def 剪辑步子(切, 长):
    """这条片是不是照着拍子剪的（预告片、卡点混剪常见）。
    最齐的速度是挑出来的，随便一堆切点也能挑出一个"还算齐"的——所以要和"同样多的切点随机乱放、同样地挑"比，高出一截才算。
    （11-29 实测：不比的话，口播解说片 13 个切点也会被判成"照 178 BPM 剪的"。）"""
    切 = np.array(sorted(切))
    if len(切) < 8: return {"切点数": int(len(切)), "照拍子剪的": None, "说明": "切点不到 8 个，看不出来"}
    R, bpm = _齐不齐(切, 长)
    rng = np.random.default_rng(0)
    乱 = sorted(_齐不齐(np.sort(rng.uniform(0, 长, len(切))), 长)[0] for _ in range(60))
    乱中, 乱高 = float(np.median(乱)), float(乱[int(len(乱) * 0.95) - 1])
    T = 60.0 / bpm; ph = float(np.angle(np.exp(2j * np.pi * 切 / T).mean()) / (2 * np.pi) * T) % T
    差 = np.abs((切 - ph) / T - np.round((切 - ph) / T)) * T
    return {"切点数": int(len(切)), "每分钟切几刀": round(len(切) / 长 * 60, 1),
            "照拍子剪的": bool(R >= 乱高 + 0.08), "最像的速度BPM": round(bpm, 1), "第一拍秒": round(ph, 2),
            "齐的程度": round(R, 2), "乱放也有的齐": {"一般": round(乱中, 2), "偏高": round(乱高, 2)},
            "离格子不到80毫秒的切点": round(float((差 <= 0.08).mean()), 2),
            "说明": "齐的程度比乱放的偏高值还高出一截才算。BPM 可能是真实速度的一半、两倍或一倍半。起步值：只拿一条预告片和几条不卡拍的片核对过"}


def 画面段落(每秒, cuts秒, 长):
    """画面在哪里换了一口气：亮度、颜色浓淡、动得多不多、切得密不密，前 8 秒和后 8 秒差得最多的地方。"""
    X = np.array([[x["亮度"], x["饱和"], x["运动"], x["切密"]] for x in 每秒], float)
    if len(X) < 20: return []
    X = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-6); w = 8; nov = np.zeros(len(X))
    for i in range(w, len(X) - w): nov[i] = np.linalg.norm(X[i:i + w].mean(axis=0) - X[i - w:i].mean(axis=0))
    out = []
    for i in range(w, len(X) - w):
        if nov[i] >= 1.2 and nov[i] >= nov[max(0, i - w):i + w + 1].max():
            t = float(i); 近 = min(cuts秒, key=lambda c: abs(c - t)) if cuts秒 else None
            if 近 is not None and abs(近 - t) <= 2.0: t = 近
            前, 后 = X[i - w:i].mean(axis=0), X[i:i + w].mean(axis=0); 变 = []
            for j, (甲, 乙) in enumerate([("变亮", "变暗"), ("颜色变浓", "颜色变淡"), ("动得更多", "动得更少"), ("切得更密", "切得更疏")]):
                if abs(后[j] - 前[j]) >= 0.8: 变.append(甲 if 后[j] > 前[j] else 乙)
            out.append({"秒": round(t, 2), "变了什么": "、".join(变) or "综合变化", "强": round(float(nov[i]), 2)})
    return out


def 拼图(path, 镜头, 出目录, 每张=24, 列=6):
    from PIL import Image, ImageDraw
    图 = []
    # 长镜头（6 秒以上）每 4 秒左右多抽一帧：叠化认不出时一个"镜头"里其实有好几个画面（第 6 集实测 22 秒的一个镜头）
    格 = []
    for s in 镜头:
        k = max(1, int(round(s["长"] / 4.0))) if s["长"] >= 6 else 1
        for i in range(k):
            a = s["起"] + s["长"] * i / k; b = s["起"] + s["长"] * (i + 1) / k
            格.append({"号": s["号"] if k == 1 else f"{s['号']}.{i + 1}", "起": a, "止": b})
    镜头 = 格
    for k in range(0, len(镜头), 每张):
        组 = 镜头[k:k + 每张]
        行 = (len(组) + 列 - 1) // 列
        tw, th = 320, 180
        big = Image.new("RGB", (列 * tw, 行 * (th + 22)), (20, 20, 20))
        dr = ImageDraw.Draw(big)
        for j, s in enumerate(组):
            t = (s["起"] + s["止"]) / 2
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf", f"scale={tw}:{th}",
                                  "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
            if len(raw) == tw * th * 3:
                im = Image.frombytes("RGB", (tw, th), raw)
                big.paste(im, ((j % 列) * tw, (j // 列) * (th + 22)))
            dr.text(((j % 列) * tw + 4, (j // 列) * (th + 22) + th + 4), f"#{s['号']}  {s['起']:.1f}-{s['止']:.1f}s", fill=(230, 230, 230))
        p = os.path.join(出目录, f"镜头拼图_{k // 每张 + 1}.jpg")
        big.save(p, quality=85); 图.append(p)
    return 图


def 量(path, 字幕=None, 出目录=None, 要拼图=True):
    出目录 = 出目录 or os.path.join(os.path.dirname(os.path.abspath(path)), "_配乐量测_" + os.path.splitext(os.path.basename(path))[0])
    os.makedirs(出目录, exist_ok=True)
    长 = 时长(path)
    F = 读小帧(path).astype(np.int16)
    灰 = F.mean(axis=3)
    d = np.zeros(len(F)); d[1:] = np.abs(灰[1:] - 灰[:-1]).mean(axis=(1, 2))
    cuts = 找切点(d)
    切秒 = [精修切点(path, c / FPS) for c in cuts]          # 精修到一帧以内
    渐 = 找渐变(F.astype(np.uint8), cuts); 渐秒 = [round(c / FPS, 2) for c in 渐]
    边秒 = [0.0] + 切秒 + [长]
    镜头 = [{"号": i + 1, "起": round(边秒[i], 2), "止": round(min(长, 边秒[i + 1]), 2)} for i in range(len(边秒) - 1)]
    for s in 镜头:
        s["长"] = round(s["止"] - s["起"], 2)
    # 运动：去掉切点那一帧后的帧差
    动 = d.copy(); 动[cuts] = np.nan
    亮 = 灰.mean(axis=(1, 2)) / 255
    mx, mn = F.max(axis=3).astype(float), F.min(axis=3).astype(float)
    饱 = ((mx - mn) / (mx + 1e-6)).mean(axis=(1, 2))
    每5秒 = []
    for a in np.arange(0, 长, 5.0):
        i0, i1 = int(a * FPS), min(len(F), int((a + 5) * FPS))
        if i1 <= i0: break
        每5秒.append({"起": float(a), "切点数": int(sum(1 for c in cuts if i0 <= c < i1)),
                     "运动": round(float(np.nanmean(动[i0:i1])), 2), "亮度": round(float(亮[i0:i1].mean()), 3),
                     "饱和": round(float(饱[i0:i1].mean()), 3)})
    每秒 = []
    for a in range(int(长)):
        i0, i1 = a * FPS, min(len(F), (a + 1) * FPS)
        if i1 <= i0: break
        每秒.append({"亮度": float(亮[i0:i1].mean()), "饱和": float(饱[i0:i1].mean()), "运动": float(np.nan_to_num(np.nanmean(动[i0:i1]))),
                     "切密": float(sum(1 for c in 切秒 + 渐秒 if a - 2.5 <= c < a + 2.5))})
    # 原声响度
    y = load(path, 22050); hop = 22050 // 2; nb = len(y) // hop
    原声 = [round(float(20 * np.log10(np.sqrt((y[i * hop:(i + 1) * hop] ** 2).mean()) + 1e-9)), 1) for i in range(nb)]
    听 = 听原声(path); 听简 = {k: v for k, v in 听.items() if k != "每半秒"}
    声长 = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration", "-of", "csv=p=0", path],
                        capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    try: 声短 = round(长 - float(声长), 1)
    except ValueError: 声短 = None
    res = {"片": os.path.abspath(path), "时长": round(长, 2), "片型_估": 判片型(听, bool(字幕)), "听原声": 听简,
           "切点秒": 切秒, "渐变秒": 渐秒, "剪辑步子": 剪辑步子(切秒, 长), "画面换气的地方": 画面段落(每秒, sorted(切秒 + 渐秒), 长),
           "镜头数": len(镜头),
           "镜头平均长": round(float(np.mean([s["长"] for s in 镜头])), 2), "镜头中位长": round(float(np.median([s["长"] for s in 镜头])), 2),
           "最长镜头": max(镜头, key=lambda s: s["长"]), "最短镜头": min(镜头, key=lambda s: s["长"]),
           "运动均值": round(float(np.nanmean(动)), 2), "亮度均值": round(float(亮.mean()), 3),
           "镜头": 镜头, "每5秒": 每5秒, "原声响度dB_每0.5秒": 原声}
    if 字幕:
        行 = 读字幕(字幕)
        说话秒 = sum(l["止"] - l["起"] for l in 行)
        字数 = sum(数字数(l["首行"]) for l in 行)
        窗 = 合并窗([(l["起"], l["止"]) for l in 行])
        空 = []; 前 = 0.0
        for a, b in 窗:
            if a - 前 >= 3: 空.append([round(前, 2), round(a, 2)])
            前 = b
        if 长 - 前 >= 3: 空.append([round(前, 2), round(长, 2)])
        res.update({"台词": 行, "台词句数": len(行), "说话占比": round(说话秒 / 长, 3),
                    "说话时每秒字数": round(字数 / 说话秒, 2) if 说话秒 else 0, "全片每秒字数": round(字数 / 长, 2),
                    "让位段": [[round(a, 2), round(b, 2)] for a, b in 窗], "没人说话的空档_3秒以上": 空})
    else:
        窗 = 听.get("说话窗")
        if 窗 is None: res["台词"] = f"没量（没给字幕，自动认也没跑起来：{听.get('没量')}）"
        else:
            空 = []; 前 = 0.0
            for a, b in 窗:
                if a - 前 >= 3: 空.append([round(前, 2), round(a, 2)])
                前 = b
            if 长 - 前 >= 3: 空.append([round(前, 2), round(长, 2)])
            res.update({"台词": "没给字幕；下面的说话窗是从原声里自动认的（会漏轻声和被音乐盖住的话），语速没量",
                        "说话窗_自动认的": 窗, "说话占比": 听["说话占比"], "没人说话的空档_3秒以上": 空})
    if 要拼图:
        res["拼图"] = 拼图(path, 镜头, 出目录)
    if 声短 is not None and 声短 > 1.0:
        res["声音轨比画面短秒"] = 声短
        res["先看这条"] = f"声音轨比画面短 {声短} 秒：片子文件多半有毛病（下载、导出时断了）。后面那段\"没人说话、没声音\"是假的，先换一个好的文件再量"
        print("！" + res["先看这条"])
    存(res, os.path.join(出目录, "片子量测.json"))
    return res, 出目录


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("视频", metavar="video"); ap.add_argument("--subs", "--字幕", dest="字幕", help=T("字幕文件（srt）；有就带上")); ap.add_argument("--out", "--出", dest="出", help=T("结果存到哪个目录")); ap.add_argument("--no-contact-sheet", "--不拼图", dest="不拼图", action="store_true", help=T("不出镜头拼图"))
    a = ap.parse_args()
    r, 出 = 量(a.视频, a.字幕, a.出, not a.不拼图)
    print(f"时长 {r['时长']}s｜片型（估）{r['片型_估']}｜硬切 {len(r['切点秒'])} 处、渐变 {len(r['渐变秒'])} 处，镜头平均 {r['镜头平均长']}s，中位 {r['镜头中位长']}s｜运动 {r['运动均值']}｜亮度 {r['亮度均值']}")
    听 = r["听原声"]
    if not 听.get("没量"): print(f"原声：有声 {听['原声有声占比']:.0%}｜有人说话 {听['说话占比']:.0%}｜原声里有音乐 {听['原声有音乐占比']:.0%}｜响度 {听['原声响度dB']} dB")
    步 = r["剪辑步子"]
    if 步.get("照拍子剪的") is not None:
        print(f"剪辑步子：每分钟 {步['每分钟切几刀']} 刀｜" + (f"像是照着拍子剪的，约 {步['最像的速度BPM']} BPM" if 步["照拍子剪的"] else "不像照着拍子剪的") + f"（齐的程度 {步['齐的程度']}；同样多的切点乱放，一般 {步['乱放也有的齐']['一般']}、偏高 {步['乱放也有的齐']['偏高']}）")
    if r["画面换气的地方"]: print("画面换气的地方：" + "、".join(f"{x['秒']}s（{x['变了什么']}）" for x in r["画面换气的地方"]))
    if isinstance(r["台词"], list):
        print(f"台词 {r['台词句数']} 句｜说话占 {r['说话占比']:.0%}｜说话时每秒 {r['说话时每秒字数']} 字｜3 秒以上空档 {len(r['没人说话的空档_3秒以上'])} 处")
    else:
        print("台词：" + r["台词"][:40])
    print("出：", 出)
