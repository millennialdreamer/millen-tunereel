"""铺片：照一张"编排单"把歌铺到片子上。能分段用歌、中间停、跳过歌里一段、换歌、每段一个固定音量。
三种片子用三套音量规矩（"片型"）：有台词的戏、从头说到尾的口播、完全没台词。不写片型就自己从原声里认。

用法：
  python 铺片.py <编排单.json>      （一般用 出试听.py，它会接着跑自查）

编排单（json）：
{
  "片": "片子路径（视频或音频；没有声音轨的视频也行）",
  "歌": "歌的路径（每段没另写"歌"就用这首）",
  "段": [ {"片起": 0, "片止": 38.75, "歌起": 1.0},          ← 片子 0–38.75 秒用歌的 1.0 秒起
          {"片起": 45.0, "片止": 115.6, "歌起": 162.0} ],    ← 两段之间留空就是"停"
     每段可加：
       "歌"       这一段用另一首歌（一条片两三首接力时用）
       "变速"     1.03＝快 3%，不变调。只为让拍子和剪辑对上时用：3% 以内放心用，3–5% 会提醒，超过 5% 容易听出来。"歌起"仍按原曲的秒数写
       "淡入" "淡出"（秒）
       "增益dB"   这一段比别的段高或低几 dB。注意：有台词的段，音量最后由最吃紧的那句台词定，增益可能听不出来
       "台阶": [{"片秒": 47.3, "用时": 2.5, "降dB": 4, "为什么": "换场"}]
                  这一段在这里有计划地慢慢变一级。"片秒"是变完的那一刻，过渡在它之前"用时"秒里做。
                  "降dB"不写：下一级按它自己那几句台词定（可能不降）。写负数＝往上抬（只在没被台词卡住时抬得动）
     跳过歌里的一段：后一段的"片起"写成前一段的"片止"（不留空），"歌起"写跳到的地方 → 自动做交叉接缝（"接缝秒"默认 0.3）。
     换歌不留空：同样把"片起"接上前一段的"片止"，这一段另写"歌" → 两首交叠着换（"接缝秒"默认 2，没鼓点的慢歌可以 2–3；有鼓点的两首要硬接就写 0.1）
  "片型": "戏" | "口播" | "无台词"     不写就自己认（说话占片长 6 成以上算口播；认不出有人说话算无台词）
  "字幕": "srt 路径"   或  "台词窗": [[起, 止], …]
        都没给：自己从原声里认哪几秒有人说话（PANNs），认出来的照样保护；会漏轻声和被音乐盖住的话，报告里写明是"自动认的"
        要保住的原声（一声门响、一句远处的话）也可以写进"台词窗"
  "原声": "留"（默认）| "去"         "去"＝静掉片子自己的声音（影视剪辑、原声里本来就有音乐时）；"原声增益dB": 整体抬或压原声
  "让位方式": "整段"      默认。每段一个固定音量，不跟台词上下（试听反馈：逐句压会忽高忽低）。"逐句"是旧办法：每句压下、说完抬回
  —— 音量，按片型给的默认值（都能在编排单里改）——
    戏：    "台词比音乐至少高dB": 15（起步值：一个动画短剧系列的交付要求；别的片试过放到 10）  "音乐底dB": -14
    口播：  "台词比音乐至少高dB": 10.5                 "音乐底dB": -13
            口播片这两个数只算手机放得出来的那部分声音（200 Hz 以上）。全频量是 6 和 8：试听反馈嫌低 16 dB 太小声，改后的那版实测全频 8、
            再听没再嫌小；那首曲子有 6 dB 在 200 Hz 以下、口播只有 1 dB，所以换成手机听得见的部分是 10.5 和 13。
            这样重低音的曲子不会"量着够响、手机上偏小"
            "成片响度LUFS": -14（口播和音乐一起调到这个响度，冒尖的用限幅削；写 null 就不调）
            "让出人声dB": 3（把音乐 2.5 千赫上下——人说话最要紧的那一段——削掉一点，音乐可以大声而不糊住口播；写 0 不削）
    无台词："成片响度LUFS": -14（音乐是主角，按平台的响度做；原声留着且本身就响时，音乐做到和原声一样响并提醒）
            "环境声当主角": true   没人说话，但片子自己的声音才是要听的（做菜声、滑板轮子声、游戏音效、街声）：音乐垫在它下面
                                   "音乐比环境声低dB": 6（起步值，没人听过），然后原声和音乐整条一起做到"成片响度LUFS"。原声要写"留"
                                   写 0＝音乐和现场声一样响（现场声平的：街声、轮子声）；写 -8＝音乐比现场声的平均电平高 8 dB
                                   （现场声尖的：刀声、猫叫、游戏音效。尖的声音一样响时整条只能做到 -21 到 -24 LUFS，音乐在手机上听不见；
                                   高 8 dB 时能做到 -17 上下，尖峰照样冒得出来）。整条配用这两个数，都没人听过
            旧写法 "没台词时音乐响度dB": -20 写了就照旧按它
  "让位起步dB": 8              只在"逐句"时用
  "片头淡入": 1.5, "片尾淡出": 2.0, "停前淡出": 0.25, "回来淡入": 0.03,
  "先稳": false                默认关。开了会把歌自己的强弱压平（最多升 9 降 6 dB），歌里的抬升会被压掉
  "最重要一刻": 45.0           铺片不用，自查用（没有那一刻就不写）
  "体量上限": 50               铺片不用，自查用（这个系列认可过的最满程度，见 references/04_质感词典.md 第七节）
  "出": "输出路径（.mp4 带画面；.wav/.m4a 只出声音）"
}
出：成片或音轨、<出>.音乐轨.wav（铺好后的音乐单独一条，给自查用）、<出>.铺片报告.json（里面的"提醒"要看）
"""
import sys, os, json, subprocess, tempfile
import i18n
from i18n import tprint as print, T
import numpy as np
from 共用 import load, load变速, rms_db, 读字幕, 合并窗, 有视频轨, 存, 听原声, 判片型, 响度, 响度_数组, 手机听得见

SR = 48000
片型默认 = {"戏": {"台词比音乐至少高dB": 15, "音乐底dB": -14}, "口播": {"台词比音乐至少高dB": 10.5, "音乐底dB": -13}, "无台词": {"台词比音乐至少高dB": 10, "音乐底dB": -14}}


def 让出人声(B, 削dB, 中心=2500.0, Q=0.9):
    """给音乐在人声最要紧的频段挖一个宽而浅的坑（2.5 千赫上下）。低音和高音不动。"""
    from scipy.signal import lfilter
    A_ = 10 ** (-abs(削dB) / 40); w0 = 2 * np.pi * 中心 / SR; al = np.sin(w0) / (2 * Q)
    b = np.array([1 + al * A_, -2 * np.cos(w0), 1 - al * A_]); a = np.array([1 + al / A_, -2 * np.cos(w0), 1 - al / A_])
    return lfilter(b / a[0], a / a[0], B, axis=0).astype(np.float32)


def 压曲线(t, 段, db, 下=0.6, 上=1.0):
    d = np.zeros(len(t), np.float32)
    for a, b in 段:
        w = np.zeros(len(t), np.float32)
        w[(t >= a) & (t <= b)] = 1
        m = (t >= a - 下) & (t < a); w[m] = 0.5 - 0.5 * np.cos(np.pi * (t[m] - (a - 下)) / 下)
        m = (t > b) & (t <= b + 上); w[m] = 0.5 + 0.5 * np.cos(np.pi * (t[m] - b) / 上)
        d = np.maximum(d, w * db)
    return d


def 平(x, 秒):
    k = max(1, int(秒 * 100)); return np.convolve(x, np.ones(k) / k, "same")


def 稳(B, 窗秒=1.5, 平秒=2.0, 最多升=9.0, 最多降=6.0):
    m = B.mean(axis=1); h = SR // 100; nb = len(m) // h
    if nb < 10: return B
    p = (m[:nb * h].reshape(nb, h) ** 2).mean(axis=1)
    lv = 10 * np.log10(平(p, 窗秒) + 1e-12)
    有 = lv > -50
    if not 有.any(): return B
    g = np.clip(np.median(lv[有]) - lv, -最多降, 最多升); g[~有] = 0
    g = 平(g, 平秒)
    gs = np.interp(np.arange(len(m)), np.arange(nb) * h + h / 2, g)
    return B * (10 ** (gs / 20))[:, None].astype(np.float32)


def 接缝对齐(S1, p1, S2, p2, 范围=0.5, 看=2.5):
    """跳过歌里一段时，让接缝两边的律动接得上（不然有明确律动的歌会"踉跄"一下）。
    拿"本来接着要放的那几秒"的起音轮廓，去和"跳到的地方前后半秒"一格一格比，找最像的那个位置。
    返回（该挪多少秒，挪之前有多像，挪之后有多像）。像的程度 0–1；都不像＝这里没有明显律动，不用对。"""
    import librosa
    hop = 220; fps = 22050 / hop
    def 轮廓(x):
        m = librosa.resample(np.ascontiguousarray(x.mean(axis=1)), orig_sr=SR, target_sr=22050)
        o = librosa.onset.onset_strength(y=m, sr=22050, hop_length=hop); return o - o.mean()
    前 = int(0.5 * SR); 后 = int(看 * SR); r = int(范围 * SR)
    if p1 - 前 < 0 or p1 + 后 > len(S1) or p2 - 前 - r < 0 or p2 + 后 + r > len(S2): return 0.0, None, None
    ref = 轮廓(S1[p1 - 前:p1 + 后]); 全 = 轮廓(S2[p2 - 前 - r:p2 + 后 + r]); n = len(ref); 各 = []
    for k in range(0, len(全) - n + 1):
        e = 全[k:k + n]; 各.append(float(np.dot(ref, e) / (np.linalg.norm(ref) * np.linalg.norm(e) + 1e-9)))
    各 = np.array(各); 中 = int(round(范围 * fps)); 中 = min(中, len(各) - 1); k = int(np.argmax(各))
    return (k - 中) / fps, float(各[中]), float(各[k])


def 铺(单路径):
    单 = i18n.load_path(单路径)
    for _k in i18n.unknown_fields(单路径): print(f"⚠ 编排单里有不认识的字段名「{_k}」，程序没用上它（多半是拼错了；字段名见 references/07_cue_sheet_format.md）")
    片, 出 = os.path.expanduser(单["片"]), os.path.expanduser(单["出"])
    A = load(片, SR, 2); 提醒 = []; 提醒记 = set()
    try:
        from 共用 import 时长
        全长 = 时长(片)
        if 全长 - len(A) / SR > 1.0:       # 声音轨比画面短（片子文件本身的毛病）：照画面的长度补上空白，不然片子会被截短
            提醒.append(f"片子的声音轨只有 {len(A) / SR:.1f} 秒，画面有 {全长:.1f} 秒：后面 {全长 - len(A) / SR:.1f} 秒的原声是空的。多半是片子文件本身有毛病（下载、导出时断了），先查片子")
            A = np.concatenate([A, np.zeros((int(全长 * SR) - len(A), A.shape[1]), A.dtype)])
    except Exception: pass
    if len(A) and float(np.abs(A).max()) > 1.0:        # 原声自己就超了满刻度（压得很满的片解码出来会这样）：播放器里本来就是削平的，照削平后的算，不为这几下把整条压低
        提醒.append(f"片子的原声自己就超了满刻度（解码出来最高 +{20 * np.log10(float(np.abs(A).max())):.1f} dB）。播放器放它时这几下本来就是削平的，这里照削平后的算")
        A = np.clip(A, -1.0, 1.0)
    n = len(A); t = np.arange(n) / SR; 片长 = n / SR

    # —— 先听片子自己的声音：有没有人说话、原声里有没有音乐 ——
    听 = 听原声(片)
    听简 = {k: v for k, v in 听.items() if k != "每半秒"}
    去原声 = 单.get("原声") == "去"
    行 = []; 台词来源 = "没有"
    if 单.get("字幕"):
        行 = [(l["起"], l["止"]) for l in 读字幕(os.path.expanduser(单["字幕"]))]; 台词来源 = "字幕"
        if not 行: 提醒.append(f"字幕文件里一句都没读出来（{单['字幕']}），改成自己从原声里认说话")      # 空字幕不能当成"没人说话"
    elif 单.get("台词窗"):
        行 = [tuple(x) for x in 单["台词窗"]]; 台词来源 = "台词窗"
    坏 = [(a, b) for a, b in 行 if not (0 <= a < b) or a >= 片长]
    if 坏: raise SystemExit("台词的起止时间不对（要 0 ≤ 起 < 止，且在片长以内）：" + "、".join(f"{a}–{b}" for a, b in 坏[:5]))
    if 行: pass
    elif 听.get("说话窗") and 单.get("片型") != "无台词" and not 去原声:
        行 = [tuple(x) for x in 听["说话窗"]]; 台词来源 = "自动认的"
        提醒.append(f"没给能用的字幕或台词窗，从原声里自己认出 {len(行)} 处有人说话（占片长 {听['说话占比']:.0%}），按这些保护台词。自动认会漏轻声和被盖住的话，有字幕还是给字幕")
    else:
        行 = []; 台词来源 = "没有"
    没保护窗 = []
    if not 行 and 听.get("说话窗") and 单.get("片型") == "无台词" and not 去原声:
        # 编排单写了"无台词"：音乐当主角，不为这几句把整条压低。但认出来的说话要说出来、记进报告，不能当成"没认出有人说话"
        没保护窗 = [[round(float(a), 2), round(float(b), 2)] for a, b in 听["说话窗"]]
        提醒.append(f"编排单写了\"无台词\"，但原声里认出 {len(没保护窗)} 处有人说话（" + "、".join(f"{a:.1f}–{b:.1f}s" for a, b in 没保护窗[:6]) + ("…" if len(没保护窗) > 6 else "")
                  + "），这几处没有自动保护。要保护：在这几句前写台阶收下去、说完抬回来，或在这几句停，或把它们写进\"台词窗\"")
    if 去原声: 行 = []
    说占 = sum(b - a for a, b in 行) / max(片长, 1e-6)
    # 说话不到片长一成：算无台词（音乐当主角），那几句话另外保护——不让一两句话把整条片的音乐拖到很轻
    # （11-29 实测：一条汽车广告全片只有结尾一句旁白，按"戏"算，成片只有 -27.5 LUFS）
    片型 = 单.get("片型") or ("无台词" if 说占 < 0.10 else ("口播" if 说占 >= 0.6 else "戏"))
    if 片型 not in 片型默认: raise SystemExit(f"\"片型\"只能写 戏 / 口播 / 无台词，现在是 {片型}")
    主角 = 片型 == "无台词"          # 音乐是主角：按成片响度做，不按台词定音量
    名 = lambda p_: os.path.basename(os.path.dirname(p_)) if os.path.basename(p_).startswith("音频.") else os.path.basename(p_)
    if not 听.get("没量"):
        if 听["原声有音乐占比"] > 0.3 and not 去原声:
            提醒.append(f"片子的原声里本来就有音乐（约占 {听['原声有音乐占比']:.0%} 的时间）。再铺一首，两首会打架。想清楚：静掉原声（\"原声\": \"去\"），还是这条片不该再铺")
        if 台词来源 in ("字幕", "台词窗") and 听.get("说话窗") and not 去原声:
            # 只报"整处都没被盖到"的：盖到一半的多半是字幕和开口差一点，不算漏
            漏 = [w for w in 听["说话窗"] if w[1] - w[0] >= 1.5 and sum(max(0, min(w[1], b + 0.5) - max(w[0], a - 0.5)) for a, b in 行) < 0.3 * (w[1] - w[0])]
            if 漏: 提醒.append("这几处原声里像有人说话，但字幕/台词窗没盖到，现在没保护：" + "、".join(f"{a:.1f}–{b:.1f}s" for a, b in 漏[:6]))
    elif not 行 and not 去原声 and 单.get("片型") != "无台词":
        提醒.append(f"没给字幕，自动认说话也没跑起来（{听['没量']}）。片子要是有人说话，台词现在没有任何保护")
    if 去原声: A = np.zeros_like(A)
    elif 单.get("原声增益dB"): A = A * np.float32(10 ** (float(单["原声增益dB"]) / 20))

    # —— 把歌摆上去 ——
    if not 单.get("段"): raise SystemExit("编排单的\"段\"是空的：至少要写一段")
    段 = sorted(单["段"], key=lambda s: s["片起"]); 歌库 = {}
    for i, s in enumerate(段):
        if not (0 <= s["片起"] < s["片止"]): raise SystemExit(f"第 {i + 1} 段的片起片止不对（片起 {s['片起']}，片止 {s['片止']}）")
        if s["片起"] >= 片长: raise SystemExit(f"第 {i + 1} 段的片起 {s['片起']}s 已经超过片长 {片长:.1f}s")
        if i > 0 and s["片起"] < 段[i - 1]["片止"] - 0.06: raise SystemExit(f"第 {i} 段和第 {i + 1} 段叠在一起了（前一段到 {段[i - 1]['片止']}s，后一段从 {s['片起']}s 起）。要交叠着换就让两段首尾相接，交叠由\"接缝秒\"管")
        # 数字先查一遍，别让写错的编排单漏到后面变成一屏看不懂的报错
        try: 歌起_, 速_ = float(s.get("歌起", 0)), float(s.get("变速", 单.get("变速", 1.0)))
        except (TypeError, ValueError): raise SystemExit(f"第 {i + 1} 段的\"歌起\"或\"变速\"不是数字")
        if not (歌起_ >= 0 and np.isfinite(歌起_)): raise SystemExit(f"第 {i + 1} 段的\"歌起\"要是 0 或正数（现在是 {s.get('歌起')}）")
        if not (0.5 <= 速_ <= 2.0): raise SystemExit(f"第 {i + 1} 段的\"变速\"要在 0.5–2 之间（现在是 {速_:g}；对拍一般只动 3% 以内）")
        s.setdefault("歌起", 0)
        for x in s.get("台阶", []):
            if not isinstance(x, dict) or "片秒" not in x: raise SystemExit(f"第 {i + 1} 段的\"台阶\"每一项要写成 {{\"片秒\": 秒, \"用时\": 秒, \"降dB\": 数}}")
            if not (s["片起"] < float(x["片秒"]) < min(s["片止"], 片长)): raise SystemExit(f"第 {i + 1} 段的台阶在 {x['片秒']}s，不在这一段里面（这一段是 {s['片起']}–{min(s['片止'], round(片长, 2))}s）")
            if float(x.get("用时", 2.5)) < 0: raise SystemExit(f"第 {i + 1} 段 {x['片秒']}s 那个台阶的\"用时\"不能是负数")
    for i, s in enumerate(段):
        p = s.get("歌") or 单.get("歌")
        if not p: raise SystemExit(f"第 {i + 1} 段没写用哪首歌（编排单顶上也没写\"歌\"）")
        p = os.path.expanduser(p); 速 = float(s.get("变速", 单.get("变速", 1.0)))
        if abs(速 - 1) > 0.03 and f"速{p}{速}" not in 提醒记:
            提醒记.add(f"速{p}{速}"); 提醒.append(f"第 {i + 1} 段变速 {(速 - 1) * 100:+.1f}%：" + ("超过 5%，容易听出来，必须试听；独奏和稀疏的曲子更明显" if abs(速 - 1) > 0.05 else "3–5%，一般听不出，独奏钢琴这类要留意"))
        k = (p, round(速, 5))
        if k not in 歌库:
            S = load变速(p, SR, 2, 速)
            歌库[k] = 稳(S) if 单.get("先稳", False) else S      # 11-29 起默认不稳：稳会把歌自己的抬升压掉
        S = 歌库[k]
        a, b = int(s["片起"] * SR), min(n, int(s["片止"] * SR)); g0 = int(s["歌起"] / 速 * SR)
        # 跳接（同一首歌、紧挨着上一段）：自动把"歌起"挪零点几秒，让律动接得上。不想挪就写 "跳接对拍": false
        if i > 0 and abs(s["片起"] - 段[i - 1]["片止"]) < 0.06 and 段[i - 1]["_k"] == k and s.get("跳接对拍", 单.get("跳接对拍", True)):
            挪, 像前, 像后 = 接缝对齐(S, 段[i - 1]["_g0"] + 段[i - 1]["_长"], S, g0)
            if 像后 is not None:
                if 像后 >= 0.45 and 像后 - 像前 >= 0.1 and abs(挪) > 0.015:
                    g0 += int(挪 * SR); s["歌起_编排单写的"] = s["歌起"]; s["歌起"] = round(g0 / SR * 速, 3)
                    s["接缝对齐"] = {"挪了秒": round(挪, 2), "律动像不像_挪前": round(像前, 2), "挪后": round(像后, 2)}
                    提醒.append(f"第 {i + 1} 段是跳接：为了让律动接得上，歌起从 {s['歌起_编排单写的']}s 自动挪到 {s['歌起']}s（接缝两边的律动相似度 {像前:.2f} → {像后:.2f}）")
                else:
                    s["接缝对齐"] = {"挪了秒": 0, "律动像不像": round(像前, 2), "最像也只有": round(像后, 2)}
                    if 像后 >= 0.45 and 像前 < 0.3: pass
                    elif 像后 < 0.3 and 像前 < 0.3: s["接缝对齐"]["说明"] = "接缝两边没有明显的共同律动（自由速度的曲子本来如此；有鼓点的曲子就要听一下接缝）"
        长 = min(b - a, len(S) - g0)
        if 长 <= 0: raise SystemExit(f"第 {i + 1} 段：歌不够长（歌起 {s['歌起']}s，歌总长 {len(S) / SR * 速:.1f}s）")
        if 长 < (b - a) - int(0.2 * SR):
            提醒.append(f"第 {i + 1} 段：歌在片子 {(a + 长) / SR:.1f}s 就放完了，编排单写的是用到 {s['片止']}s，后面 {(b - a - 长) / SR:.1f} 秒没有音乐")
        s["_k"], s["_a"], s["_g0"], s["_长"] = k, a, g0, 长
        s["歌路径"], s["变速"] = p, 速
        s["歌止"] = round(s["歌起"] + 长 / SR * 速, 2); s["实际片止"] = round((a + 长) / SR, 2)
    # 几首歌录得有响有轻：按各自用到的那些段，先拉到和第一首一样响，再统一定音量（只用一首歌时这一步等于什么都没做）
    用 = {}
    for s in 段: 用.setdefault(s["_k"], []).append(歌库[s["_k"]][s["_g0"]:s["_g0"] + s["_长"]].mean(axis=1))
    各响 = {k: rms_db(np.concatenate(v)[np.abs(np.concatenate(v)) > 1e-5]) if np.any(np.abs(np.concatenate(v)) > 1e-5) else -60.0 for k, v in 用.items()}
    基 = 各响[段[0]["_k"]]; 归 = {k: np.float32(10 ** ((基 - v) / 20)) for k, v in 各响.items()}
    B = np.zeros((n, 2), np.float32); 包 = np.zeros(n, np.float32)
    for i, s in enumerate(段):
        a, g0, 长 = s["_a"], s["_g0"], s["_长"]
        B[a:a + 长] = 歌库[s["_k"]][g0:g0 + 长] * 归[s["_k"]]
        e = np.ones(长, np.float32)
        头 = s.get("淡入", 单.get("片头淡入", 1.5) if i == 0 else 单.get("回来淡入", 0.03))
        尾 = s.get("淡出", 单.get("片尾淡出", 2.0) if i == len(段) - 1 else 单.get("停前淡出", 0.25))
        # 这一段紧挨着上一段／下一段（中间没留空）：是跳过了歌里一段，或者换了歌。两头不做淡入淡出，后面统一做交叉接缝
        if i > 0 and abs(s["片起"] - 段[i - 1]["片止"]) < 0.06: 头 = 0; s["接上一段"] = True; s["换歌"] = s["_k"] != 段[i - 1]["_k"]
        if i < len(段) - 1 and abs(段[i + 1]["片起"] - s["片止"]) < 0.06: 尾 = 0
        k = min(长, int(头 * SR))
        if k > 1: e[:k] *= np.linspace(0, 1, k)
        k = min(长, int(尾 * SR))
        if k > 1: e[-k:] *= np.linspace(1, 0, k)
        e *= 10 ** (float(s.get("增益dB", 0)) / 20)      # 这一段单独抬高或压低几 dB
        包[a:a + 长] = e
    # 交叉接缝（等功率）：接缝前后各半个"接缝秒"里，上一段继续往后放、下一段提前一点放，一个渐弱一个渐强
    跳接 = []; 换歌 = []
    for i in range(1, len(段)):
        if not 段[i].get("接上一段"): continue
        前, 后 = 段[i - 1], 段[i]
        j = 后["_a"]; h = int(float(后.get("接缝秒", 单.get("换歌接缝秒", 2.0) if 后["换歌"] else 单.get("接缝秒", 0.3))) / 2 * SR)
        S1, S2 = 歌库[前["_k"]], 歌库[后["_k"]]
        p1 = 前["_g0"] + (j - 前["_a"]); p2 = 后["_g0"]
        要缝 = h
        h = max(0, min(h, p2, len(S1) - p1, p1, len(S2) - p2, j, n - j))
        if 要缝 > 8 and h < 0.5 * 要缝:      # 交叠要两边都有多出来的声音：后一段从歌的第 0 秒起、或前一段正好用到歌的结尾，就叠不出来
            为何 = "后一段是从歌的开头起的，前面没有声音可以提前放" if p2 < 要缝 else ("前一段已经用到歌的结尾" if len(S1) - p1 < 要缝 else "接缝离片头片尾太近")
            提醒.append(f"{后['片起']}s 这个接缝想交叠 {2 * 要缝 / SR:.1f} 秒，实际只叠了 {2 * h / SR:.2f} 秒（{为何}），听起来是硬切。要交叠：让后一段的\"歌起\"晚一点（至少 {要缝 / SR:.1f} 秒），或让前一段早一点收")
        if h > 8:
            w = np.linspace(0, 1, 2 * h, dtype=np.float32)[:, None]
            B[j - h:j + h] = S1[p1 - h:p1 + h] * 归[前["_k"]] * np.cos(w * np.pi / 2) + S2[p2 - h:p2 + h] * 归[后["_k"]] * np.sin(w * np.pi / 2)
            g1, g2 = 10 ** (float(前.get("增益dB", 0)) / 20), 10 ** (float(后.get("增益dB", 0)) / 20)
            包[j - h:j + h] = g1 + (g2 - g1) * w[:, 0]
        后["_缝半"] = h
        if 后["换歌"]: 换歌.append({"片秒": 后["片起"], "从": 名(前["歌路径"]), "到": 名(后["歌路径"]), "接缝秒": round(2 * h / SR, 2)})
        else: 跳接.append({"片秒": 后["片起"], "从歌": 前["歌止"], "到歌": 后["歌起"], "跳过秒": round(后["歌起"] - 前["歌止"], 2), "接缝秒": round(2 * h / SR, 2)})

    for i in range(1, len(段)):      # 中间留了空的换歌（前一首收掉、留一口气、后一首进）也记进"换歌"，自查才知道这里的音量变化是写明的
        if not 段[i].get("接上一段") and 段[i]["歌路径"] != 段[i - 1]["歌路径"]:
            换歌.append({"片秒": 段[i]["片起"], "从": 名(段[i - 1]["歌路径"]), "到": 名(段[i]["歌路径"]), "接缝秒": 0, "中间空了秒": round(段[i]["片起"] - 段[i - 1]["实际片止"], 2), "怎么换": "前一首收掉，留一口气，后一首进"})
    让 = float(单.get("让出人声dB", 3 if 片型 == "口播" else 0))
    if 让 > 0 and "让出人声dB" not in 单:
        # 这首歌在人声那一段（1–4 千赫）本来就没什么东西时不削：削了挡不住更多口播，只会让本来就暗的曲子更暗
        # （11-29 第二轮实测：削 3 dB，那一段里的音乐只轻 1.1–1.5 dB，整体响度变 0.1 dB，亮度重心低 2–4%）
        import scipy.signal as _sg
        _m = B.mean(axis=1); _有 = np.abs(_m) > 1e-5
        if _有.any():
            _中 = _sg.sosfilt(_sg.butter(4, [1000, 4000], btype="band", fs=SR, output="sos"), _m)
            if rms_db(_中[_有]) - rms_db(_m[_有]) < -17: 让 = 0.0          # 不到全部能量的 2%
    if 让 > 0: B = 让出人声(B, 让)
    # —— 定音量 ——
    mono = A.mean(axis=1); bm = B.mean(axis=1)
    有乐 = np.abs(bm) > 1e-5
    bm手 = 手机听得见(bm, SR)
    曲掉 = round(rms_db(bm[有乐]) - rms_db(bm手[有乐]), 1) if 有乐.any() else 0.0      # 这首歌有多少 dB 在手机放不出来的低频里
    带 = 片型 == "口播"                      # 口播片：口播和音乐的差，只按手机听得见的部分量
    monoQ, bmQ = (手机听得见(mono, SR), bm手) if 带 else (mono, bm)
    曲db = rms_db(bmQ[有乐]) if 有乐.any() else -60.0
    if 曲掉 >= 9 and 片型 != "戏":
        提醒.append(f"这首歌有 {曲掉:.0f} dB 的声音在 200 Hz 以下，手机外放放不出来：仪表上够响，手机上会偏小、偏空。" + ("口播片已经按手机听得见的部分定音量。" if 带 else "没台词的片音乐是唯一的声音，最好换一首中频有东西的，或换一段。"))
    要高 = float(单.get("台词比音乐至少高dB", 片型默认[片型]["台词比音乐至少高dB"])); 底 = float(单.get("音乐底dB", 片型默认[片型]["音乐底dB"]))
    深 = float(单.get("让位起步dB", 8)); 最小 = None
    旧无台词 = "没台词时音乐响度dB" in 单
    环境主角 = False; 同原声 = False
    方式 = 单.get("让位方式", "整段")      # 11-29 起默认整段（逐句被嫌忽高忽低）
    if not 行 or 主角: 方式 = "整段"
    if 方式 != "整段" and any(x.get("台阶") for x in 段): 提醒.append("编排单写了\"台阶\"，但让位方式不是\"整段\"，台阶没有起作用")
    if 方式 == "整段" and 行 and any(float(x.get("增益dB", 0)) for x in 段): 提醒.append("整段让位时，\"增益dB\"只在这一段没被台词卡住时才听得出来；被台词卡住的段，音量由最吃紧的那句定")
    mask = np.zeros(n, bool)
    for a, b in 行: mask |= (t >= a) & (t < b)
    台词db = rms_db(monoQ[mask]) if 行 and mask.any() else None
    if 方式 == "整段":
        # 试听反馈「声音忽高忽低 不应该高潮就拉低」：每一段音乐只定一个音量，不跟着每句台词压下又抬起。
        # 这一段里最吃紧的那句台词也要比音乐高够 dB；音乐只剩它自己本来的起伏。
        让位段 = []; 深 = 0.0
        纯 = np.zeros(n, np.float32)        # 纯＝不含淡入淡出的增益（dB），最后再乘包络
        保 = [] if 主角 else 行          # 音乐当主角时，不让个别几句话决定整段音量；那几句铺完另外查
        def 定音量(a0, a1, g, 不算=None):
            差 = []; 句 = []
            for _ in range(20):
                差 = []; 句 = []
                for la, lb in 保:
                    if 不算 == (la, lb): continue
                    i0, i1 = max(a0, int(la * SR)), min(a1, int(lb * SR))
                    if i1 - i0 < SR * 0.1: continue        # 和自查一致：0.1 秒以上的台词都保护
                    mb = bmQ[i0:i1] * (10 ** (g / 20) * 包[i0:i1])
                    if np.any(np.abs(mb) > 1e-5): 差.append(rms_db(monoQ[i0:i1]) - rms_db(mb)); 句.append((la, lb))
                if not 差 or min(差) >= 要高: break
                g -= (要高 - min(差)) + 0.2
            return g, 差, (句[int(np.argmin(差))] if 差 else None)
        for s in 段:
            a0, a1 = s["_a"], s["_a"] + s["_长"]      # 用真实的采样位置，不用四舍五入过的秒数（11-29：片止带三位小数时，接缝前会漏掉几毫秒没定音量，跳接两边音量差出 6 dB）
            # "增益dB"已经乘在包络里，这里不再加。整条片没台词时先按 -20 摆上，后面再按成片响度校
            g0 = ((台词db + 底) if (台词db is not None and not 主角) else float(单.get("没台词时音乐响度dB", -20))) - 曲db
            阶 = sorted(s.get("台阶", []), key=lambda x: x["片秒"])
            边 = [a0] + [int(x["片秒"] * SR) for x in 阶] + [a1]
            级 = []
            for k in range(len(边) - 1):
                起 = g0
                if k > 0 and 阶[k - 1].get("降dB") is not None:
                    d = float(阶[k - 1]["降dB"])
                    起 = min(g0, 级[k - 1] - d) if d >= 0 else 级[k - 1] - d      # 负数＝往上抬，可以高过起步的音量
                g, 差, 卡 = 定音量(边[k], 边[k + 1], 起); 级.append(g)
                纯[边[k]:边[k + 1]] = g
                if 卡 and g < 起 - 0.1:      # 这一级被某句台词压低了：算一下没有这句的话能高多少
                    g2, _, _ = 定音量(边[k], 边[k + 1], 起, 不算=卡)
                    if g2 - g >= 4:
                        提醒.append(f"{卡[0]:.1f}–{卡[1]:.1f}s 那一句卡住了音量：为了让它比音乐高够 dB，{边[k] / SR:.1f}–{边[k + 1] / SR:.1f}s 这一段音乐整个低了 {g2 - g:.1f} dB。要是觉得这段音乐太轻，可以在这句前后停，或在它前面设一个台阶")
            for k, x in enumerate(阶):           # 过渡：在台阶前"用时"秒里，从上一级慢慢变到下一级
                e = int(x["片秒"] * SR); b0 = max(边[k], e - int(float(x.get("用时", 2.5)) * SR))
                if e > b0:
                    w = 0.5 - 0.5 * np.cos(np.pi * np.arange(e - b0) / (e - b0))
                    纯[b0:e] = 级[k] + (级[k + 1] - 级[k]) * w
                    # 注意：过渡那几秒里要是正好有台词，这里不保证压得住——铺完看"最小台词比音乐dB"和自查第 1 项
            s["这段音量dB"] = [round(float(g), 1) for g in 级] if 阶 else round(float(级[0]), 1)
        # 跳接的两段算同一个音量：接缝两边谁高就降到和低的一样。连跳几处时多走几遍，直到都平。换歌的接缝不拉平，只把音量在接缝里慢慢过渡
        for i in [i for _ in range(len(段)) for i in range(1, len(段))]:
            if not 段[i].get("接上一段") or 段[i].get("换歌"): continue
            if abs(float(段[i].get("增益dB", 0)) - float(段[i - 1].get("增益dB", 0))) > 0.01 and f"跳接{i}" not in 提醒记:
                提醒记.add(f"跳接{i}"); 提醒.append(f"第 {i} 段和第 {i + 1} 段是跳接，却写了不同的\"增益dB\"，接缝两边音量会差一截")
            j = 段[i]["_a"]; L0, R1 = 段[i - 1]["_a"], 段[i]["_a"] + 段[i]["_长"]
            gl, gr = float(纯[j - 1]), float(纯[min(n - 1, j)]); g = min(gl, gr)
            k = j - 1
            while k >= L0 and abs(纯[k] - gl) < 1e-6: 纯[k] = g; k -= 1
            k = j
            while k < R1 and abs(纯[k] - gr) < 1e-6: 纯[k] = g; k += 1
        for s in 段:
            if s.get("换歌") and s.get("_缝半", 0) > 8:
                j, h = s["_a"], s["_缝半"]; gl, gr = float(纯[j - h - 1]), float(纯[min(n - 1, j + h)])
                纯[j - h:j + h] = np.linspace(gl, gr, 2 * h)
        lin = (10 ** (纯 / 20)) * 包
        # 无台词：音乐是主角，按成片响度做（平台的量法）。原声留着且本身就响的，音乐做到和原声一样响，并提醒
        if 主角 and not 旧无台词 and np.any(np.abs(bm) > 1e-5) and 单.get("成片响度LUFS", -14) is None:
            旧无台词 = True; 提醒.append("\"成片响度LUFS\" 写了 null：不按平台响度做，音乐按 -20 dB 摆上（和旧写法 \"没台词时音乐响度dB\" 一样）")
        # 没人说话，但片子自己的声音才是主角（做菜声、轮子声、游戏音效）：音乐垫在它下面，再整条一起做到成片响度
        if 主角 and not 旧无台词 and 单.get("环境声当主角") and np.any(np.abs(bm) > 1e-5):
            if 去原声 or not np.any(np.abs(mono) > 1e-4):
                提醒.append("写了\"环境声当主角\"，但原声被去掉了或本来就没声：这一项没起作用，音乐照平常的无台词片做")
            else:
                低 = float(单.get("音乐比环境声低dB", 6)); 有乐 = 包 > 0.5
                原响 = rms_db(mono[有乐]) if 有乐.any() else rms_db(mono)          # 只比音乐在的那一段：两边都按平均电平算
                乐响 = rms_db((bm * lin)[有乐]) if 有乐.any() else rms_db(bm * lin)
                d = (原响 - 低) - 乐响; lin *= 10 ** (d / 20); 纯 += d
                环境主角 = True
                提醒.append(f"环境声当主角：音乐在的那一段，音乐比片子自己的声音低 {低:g} dB（平均电平），然后整条一起做到成片响度。这个数是起步值，没人听过")
        if 主角 and not 旧无台词 and not 环境主角 and np.any(np.abs(bm) > 1e-5):
            目标 = float(单.get("成片响度LUFS", -14))
            原响 = 响度_数组(A, SR)["LUFS"] if np.any(np.abs(mono) > 1e-4) else None
            if 原响 is not None and 原响 > 目标 - 6:
                乐响 = 响度_数组(B * lin[:, None], SR)["LUFS"]
                if 乐响 is not None:
                    d = 原响 - 乐响; lin *= 10 ** (d / 20); 纯 += d; 同原声 = True
                    提醒.append(f"没台词，但片子自己的原声已经有 {原响:.1f} LUFS（成片目标 {目标:.0f}），音乐做成和原声一样响。原声里要是有要听清的声音（脚步、海浪、一声响），听一下有没有被盖；要让音乐当主角就压原声（\"原声增益dB\"）或写\"原声\": \"去\"")
            else:
                for _ in range(4):
                    现 = 响度_数组(A + B * lin[:, None], SR)["LUFS"]
                    if 现 is None or abs(目标 - 现) < 0.3: break
                    d = 目标 - 现; lin *= 10 ** (d / 20); 纯 += d
                # 原声不响，但有它自己的声音（不是音乐、不是说话）：音乐做到平台响度后会比它高出一大截
                if 原响 is not None and not 听.get("没量") and 听["原声有声占比"] > 0.5 and 听["原声有音乐占比"] < 0.3:
                    乐响 = 响度_数组(B * lin[:, None], SR)["LUFS"]
                    if 乐响 is not None and 乐响 - 原响 > 8:
                        提醒.append(f"片子的原声里有它自己的声音（不是音乐也不是说话，{原响:.1f} LUFS），现在音乐比它响 {乐响 - 原响:.0f} dB。这些声音要是戏的一部分（机关、脚步、海浪、一声响），会被盖住：抬原声（\"原声增益dB\"），或把\"成片响度LUFS\"调低")
            for s in 段: s.pop("这段音量dB", None)
        差全 = []
        for la, lb in 行:
            i0, i1 = int(la * SR), min(n, int(lb * SR))
            mb = bmQ[i0:i1] * lin[i0:i1]
            if np.any(np.abs(mb) > 1e-5): 差全.append(rms_db(monoQ[i0:i1]) - rms_db(mb))
        最小 = min(差全) if 差全 else None
        if 主角 and 行:
            for la, lb in 行:
                i0, i1 = int(la * SR), min(n, int(lb * SR)); mb = (B[i0:i1] * lin[i0:i1, None]).mean(axis=1)
                if i1 - i0 < SR * 0.1 or not np.any(np.abs(mb) > 1e-5): continue
                d = rms_db(mono[i0:i1]) - rms_db(mb)
                if d < 要高: 提醒.append(f"{la:.1f}–{lb:.1f}s 有人说话，只比音乐高 {d:.1f} dB（要 {要高:.0f}）。这条片音乐是主角，工具不会为这一句把整段音乐压低：在这句前面写一个台阶收下去、说完再写一个负的\"降dB\"抬回来，或者在这句停")
    else:
        base = (台词db + 底) - 曲db
        让位段 = 合并窗(行)
        for _ in range(8):
            lin = 10 ** ((base - 压曲线(t, 让位段, 深)) / 20) * 包
            差 = []
            for a, b in 行:
                i0, i1 = int(a * SR), min(n, int(b * SR))
                mb = bmQ[i0:i1] * lin[i0:i1]
                if np.any(np.abs(mb) > 1e-5): 差.append(rms_db(monoQ[i0:i1]) - rms_db(mb))
            最小 = min(差) if 差 else None
            if 最小 is None or 最小 >= 要高 or 深 >= 24: break
            深 = min(24.0, 深 + (要高 - 最小) + 0.3)
    # 说话的时候，台词平均比音乐高多少（口播片看这个：太高＝音乐太小声）
    平均高 = None; 平均高全 = None
    if 行 and mask.any():
        mm = (bmQ * lin)[mask]
        if np.any(np.abs(mm) > 1e-5): 平均高 = round(台词db - rms_db(mm[np.abs(mm) > 1e-6]), 1)
        mf = (bm * lin)[mask]
        if np.any(np.abs(mf) > 1e-5): 平均高全 = round(rms_db(mono[mask]) - rms_db(mf[np.abs(mf) > 1e-6]), 1)
    if 带 and 平均高全 is not None and 平均高全 < 6:
        提醒.append(f"口播全频只比音乐高 {平均高全} dB（手机听得见的部分高 {平均高}）：这首歌低频很重，手机上不显，戴耳机会觉得轰。把\"音乐底dB\"调低一两 dB，或换一段低频少些的")
    # 记下实际加在音乐上的增益曲线（每 0.5 秒一个，dB；没音乐的地方记 None），给自查看有没有忽高忽低
    增益曲线 = []          # 不含淡入淡出（那是编排里定的进出，不算忽高忽低）
    for k in range(0, n, SR // 2):
        g = lin[k:k + SR // 2]; 包k = 包[k:k + SR // 2]; 有 = 包k > 0.02
        增益曲线.append(None if not 有.any() else round(float(20 * np.log10(np.median(g[有] / 包k[有]) + 1e-12)), 1))
    乐 = B * lin[:, None]
    M = A + 乐
    整调 = 0.0
    if (片型 == "口播" or 环境主角) and 单.get("成片响度LUFS", -14) is not None:
        # 口播片：口播和音乐一起调到平台的响度（两者的差不变）。环境声当主角的片也一样：原声和音乐一起调
        现 = 响度_数组(M, SR)["LUFS"]
        if 现 is not None:
            整调 = round(float(单.get("成片响度LUFS", -14)) - 现, 2)
            if 环境主角 and 整调 > 18:
                提醒.append(f"原声很轻，要整条抬 {整调:.0f} dB 才到成片响度，底噪也会跟着抬起来：只抬了 18 dB。把\"成片响度LUFS\"写低一点（比如 -18）更干净")
                整调 = 18.0
            if 环境主角:
                余 = float(20 * np.log10(10 ** (-1 / 20) / max(float(np.abs(M).max()), 1e-9))) + 4.0     # 抬到"限幅最多削 4 dB"为止
                if 整调 > 余:
                    提醒.append(f"现场声很尖（刀声、落地声这类），要做到成片响度得把尖峰削掉 {整调 - 余 + 4:.0f} dB，会削坏：只抬到削 4 dB 以内，成片会比目标轻 {整调 - 余:.0f} dB 上下")
                    整调 = round(余, 2)
            k = np.float32(10 ** (整调 / 20)); M = M * k; 乐 = 乐 * k
    pk = np.abs(M).max(); lim = 10 ** (-1 / 20)
    缩 = 0.0; 限幅 = 0.0; 限幅线 = None
    if pk > lim and 片型 != "戏":   # 戏：原声要和底片一模一样，不上限幅
        # 口播片、没台词的片要做到平台的响度，冒尖的几下用限幅削掉（提前 5 毫秒看、慢慢放），不整条压低
        from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
        env = maximum_filter1d(np.abs(M).max(axis=1), int(SR * 0.005) * 2 + 1)
        g = np.minimum(1.0, (lim * 0.93) / np.maximum(env, 1e-9))      # 留出半个多 dB：压成 AAC 后峰值还会冒一点（11-29 实测冒到 -0.1）
        g = uniform_filter1d(minimum_filter1d(g, int(SR * 0.02)), int(SR * 0.02)).astype(np.float32)
        M = M * g[:, None]; 乐 = 乐 * g[:, None]; 限幅 = round(float(20 * np.log10(g.min() + 1e-9)), 1)
        限幅线 = minimum_filter1d(g, SR // 200)[::SR // 200].astype(np.float32)      # 每 5 毫秒一个，给自查用：原声也被同一条限幅压过，自查要照样压一遍才和成片一致
        if 行 and mask.any():      # 限幅主要削的是人声的尖峰，削完台词和音乐的差会小零点几 dB：报告里的数按削完的算，才和成片、和自查一致（代码审查指出）
            差后 = []
            for la, lb in 行:
                i0, i1 = int(la * SR), min(n, int(lb * SR)); mb = bmQ[i0:i1] * lin[i0:i1] * g[i0:i1]
                if i1 - i0 >= SR * 0.1 and np.any(np.abs(mb) > 1e-5): 差后.append(rms_db(monoQ[i0:i1] * g[i0:i1]) - rms_db(mb))
            if 差后: 最小 = min(差后)
            mm = (bmQ * lin * g)[mask]
            if np.any(np.abs(mm) > 1e-5): 平均高 = round(rms_db((monoQ * g)[mask]) - rms_db(mm[np.abs(mm) > 1e-6]), 1)
            mf = (bm * lin * g)[mask]
            if np.any(np.abs(mf) > 1e-5): 平均高全 = round(rms_db((mono * g)[mask]) - rms_db(mf[np.abs(mf) > 1e-6]), 1)
            if not 主角 and 最小 < 要高 - 1.0: 提醒.append(f"限幅削完以后，最吃紧的一句只比音乐高 {最小:.1f} dB（定音量时按 {要高:g} 定的，限幅一般会吃掉半个 dB 上下，这次吃得多）。把\"音乐底dB\"调低 1 dB，或把\"成片响度LUFS\"调低一点少削些")
        if 限幅 <= -4: 提醒.append(f"为了做到成片响度，最响的几下被限幅削了 {-限幅} dB，削得多了会发闷。可以把\"成片响度LUFS\"调低一点，或换一段起伏小些的")
        pk = np.abs(M).max()
    if pk > lim and 片型 == "戏" and np.any(np.abs(乐) > 1e-5):
        # 戏：原声要和底片一模一样。混完冒顶多半是音乐自己的尖峰（古琴、钢琴的一下一下）叠上去的：只把音乐冒尖的那几下压下去，原声不动
        from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
        w = int(SR * 0.005) * 2 + 1
        顶 = max(lim, float(np.abs(A).max()))          # 原声自己就顶到头的片：混完不许比原声自己的最高处更高
        余 = np.maximum(顶 * 0.97 - maximum_filter1d(np.abs(A).max(axis=1), w), 0.0)
        g = np.minimum(1.0, 余 / np.maximum(maximum_filter1d(np.abs(乐).max(axis=1), w), 1e-9))
        g = uniform_filter1d(minimum_filter1d(g, int(SR * 0.02)), int(SR * 0.02)).astype(np.float32)
        乐 = 乐 * g[:, None]; M = A + 乐; 削乐 = round(float(20 * np.log10(g.min() + 1e-9)), 1)
        压秒 = round(float((g < 0.7).sum()) / SR, 2)
        if 削乐 <= -3: 提醒.append(f"音乐叠上原声会破音：原声不动，只在冒顶的那几下把音乐压下去（合计 {压秒} 秒" + ("，原声自己顶到头的地方音乐整个让开" if 削乐 < -30 else f"，最多压 {-削乐} dB") + "）。压的时间长了会听出音乐一抖一抖，那就把音乐整体放低一点（\"音乐底dB\"）")
        pk = np.abs(M).max()
    if pk > lim:
        M *= lim / pk; 乐 = 乐 * (lim / pk); 缩 = round(float(20 * np.log10(lim / pk)), 1)
        if 缩 <= -1: 提醒.append(f"混完太响，整条（连原声）一起压低了 {-缩} dB 防破音")
    # 没台词的片，音乐是唯一的主声：太轻的段落在手机上等于没声，彻底没声的停顿像播放坏了
    轻重 = None
    if 主角:
        mm = 乐.mean(axis=1); 窗 = []
        for k in range(0, n - 8 * SR, 4 * SR):
            if 包[k:k + 8 * SR].min() > 0.5: 窗.append((rms_db(mm[k:k + 8 * SR]), k / SR))
        if len(窗) >= 2:
            (轻, 轻在), (重, 重在) = min(窗), max(窗); 轻重 = {"最轻8秒dB": round(轻, 1), "在片子": round(轻在, 1), "最响8秒dB": round(重, 1), "在": round(重在, 1), "差dB": round(重 - 轻, 1)}
            if 重 - 轻 > 14:
                提醒.append(f"音乐自己的强弱差了 {重 - 轻:.0f} dB：片子 {轻在:.0f}s 起那 8 秒比最响的（{重在:.0f}s 起）轻这么多。没台词的片音乐是唯一的声音，手机外放时轻的那段几乎听不见。办法：给轻的那一段写\"增益dB\"抬起来；或开\"先稳\"把强弱收窄；或换一个录音、换一段")
        原静 = 去原声 or not np.any(np.abs(mono) > 1e-4)
        for i in range(len(段) - 1):
            空 = 段[i + 1]["片起"] - 段[i]["实际片止"]
            if 空 > 3.0 and (原静 or rms_db(mono[int(段[i]["实际片止"] * SR):int(段[i + 1]["片起"] * SR)]) < -55):
                提醒.append(f"片子 {段[i]['实际片止']:.1f}–{段[i + 1]['片起']:.1f}s 停了 {空:.1f} 秒，这几秒是彻底没声（片子自己也没有声音）。短的真空有力，长了像播放坏了：超过 3 秒就听一下，或让前一段的尾巴拖长一点、后一段提前慢慢进")
    os.makedirs(os.path.dirname(os.path.abspath(出)), exist_ok=True)
    if 限幅线 is not None: np.save(出 + ".限幅.npy", 限幅线)
    elif os.path.exists(出 + ".限幅.npy"): os.remove(出 + ".限幅.npy")
    with tempfile.TemporaryDirectory() as td:
        raw = f"{td}/mix.f32"; M.astype(np.float32).tofile(raw)
        入 = ["-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw]
        if 出.lower().endswith(".mp4") and 有视频轨(片):
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", 片] + 入 + ["-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", 出]
        elif 出.lower().endswith(".wav"):
            cmd = ["ffmpeg", "-v", "error", "-y"] + 入 + ["-c:a", "pcm_s16le", 出]
        else:
            cmd = ["ffmpeg", "-v", "error", "-y"] + 入 + ["-c:a", "aac", "-b:a", "256k", 出]
        subprocess.run(cmd, check=True)
        raw2 = f"{td}/m.f32"; 乐.astype(np.float32).tofile(raw2)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", raw2, "-c:a", "pcm_s16le", 出 + ".音乐轨.wav"], check=True)
    for s in 段:
        for k in [k for k in s if k.startswith("_")]: s.pop(k)
    停 = [{"停在": 段[i]["实际片止"], "回来": 段[i + 1]["片起"], "停多久": round(段[i + 1]["片起"] - 段[i]["实际片止"], 2)} for i in range(len(段) - 1)
          if 段[i + 1]["片起"] - 段[i]["实际片止"] > 0.5]
    import hashlib
    # 混音方式：自查按这个字段判断该比什么，不去搜提醒里的字眼（提醒是给人看的，"写了但没起作用"时里面也有同样的字眼）
    混音方式 = "跟着台词" if not 主角 else ("现场声当主角" if 环境主角 else "和原声一样响" if 同原声 else "按固定电平" if 旧无台词 else "音乐当主角")
    报 = {"编排单": os.path.abspath(单路径), "编排单摘要": hashlib.md5(open(单路径, "rb").read()).hexdigest(), "混音方式": 混音方式,
          "出": 出, "音乐轨": 出 + ".音乐轨.wav", "片长": round(片长, 2), "片型": 片型, "片型来源": "编排单写的" if 单.get("片型") else "自己认的",
          "台词来源": 台词来源, "台词窗": [[round(a, 2), round(b, 2)] for a, b in 行], "认出但没自动保护的说话窗": 没保护窗, "说话占片长": round(说占, 3), "听原声": 听简, "原声": "去" if 去原声 else "留",
          "段": 段, "停": 停, "用了几首歌": len(歌库),
          "台词句数": len(行), "让位段": [[round(a, 2), round(b, 2)] for a, b in 让位段], "让位深度dB": round(float(深), 1) if 行 else None,
          "台词比音乐至少高dB": 要高, "最小台词比音乐dB": round(float(最小), 1) if 最小 is not None else None, "说话时台词平均比音乐高dB": 平均高, "说话时台词平均比音乐高dB_全频": 平均高全,
          "台词和音乐的差怎么量的": "只算手机放得出来的部分（200 Hz 以上）" if 带 else "全频", "这首歌在手机上少掉dB": 曲掉,
          "成片响度": 响度(出), "成片响度目标LUFS": float(单.get("成片响度LUFS", -14)) if ((主角 and not 旧无台词) or (片型 == "口播" and 单.get("成片响度LUFS", -14) is not None)) else None,
          "成片响度整条调了dB": 整调, "原声实际增益dB": round(float(单.get("原声增益dB", 0) or 0) + 整调 + 缩, 2), "让出人声dB": 让,
          "无台词_音乐轻重": 轻重, "跳接": 跳接, "换歌": 换歌, "防破音整体压低dB": 缩, "限幅最多削dB": 限幅, "提醒": 提醒, "让位方式": 方式, "增益曲线dB_每0.5秒": 增益曲线, "音乐进点": 段[0]["片起"], "音乐出点": 段[-1]["实际片止"], "音乐占片长": round(sum(s["实际片止"] - s["片起"] for s in 段) / 片长, 3)}
    存(报, 出 + ".铺片报告.json")
    return 报


if __name__ == "__main__":
    r = 铺(sys.argv[1])
    print(f"出：{r['出']}")
    print(f"片型：{r['片型']}（{r['片型来源']}）｜音乐 {r['音乐进点']}s 进、{r['音乐出点']}s 出，占片长 {r['音乐占片长']:.0%}｜停 {len(r['停'])} 次" + "".join(f"（{x['停在']}→{x['回来']}，{x['停多久']}s）" for x in r["停"]))
    if r["台词句数"]:
        print(f"台词 {r['台词句数']} 处（{r['台词来源']}）｜最吃紧的一句比音乐高 {r['最小台词比音乐dB']} dB｜平均高 {r['说话时台词平均比音乐高dB']} dB（{r['台词和音乐的差怎么量的']}；全频平均高 {r['说话时台词平均比音乐高dB_全频']}）｜这首歌在手机上少掉 {r['这首歌在手机上少掉dB']} dB")
    print(f"成片响度 {r['成片响度']['LUFS']} LUFS，最高峰 {r['成片响度']['最高峰dBTP']} dBTP")
    for x in r["提醒"]: print("⚠ " + x)
