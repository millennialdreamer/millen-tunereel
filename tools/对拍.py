"""对拍：歌已经按搭配定好之后，找一个起点（必要时加一点点变速），让歌的拍子尽量落在片子的切点上。
**这是编排那一层的活，不是选歌的办法。** 不许因为"对不上拍"淘汰一首搭配对的歌（别变成卡节拍的歌曲筛选器）。
主要给没台词、画面已经剪死的片用（影视剪辑、卡点感强的混剪）。意识流、慢片、叠化多的片多半不需要对拍。

用法：
  python 对拍.py <片子量测.json> <歌> --片起 0 --片止 60 --歌起 12.4 [--找 2.0] [--变速 3] [--早 0.12 --晚 0.04] [--算渐变]
    --歌起   想从歌的哪一秒起（先按乐句定一个大概的）
    --找     在这个起点前后各找几秒（默认 2 秒；找的范围越大越容易"蒙对"，所以别放太大）
    --变速   最多变速百分之几（默认 0＝不变速；3 以内放心，超过 5 容易听出来。切点间隔本身没规律的片，变速帮不上忙）
    --早 --晚  切点比拍子早多少秒以内、晚多少秒以内算落上（默认早 0.12、晚 0.04：画面先换、重音后到不显眼，反过来才显眼）
出的"歌起"会带小数：那是把歌整体挪了零点几秒去凑拍子，淡入盖得住；要是起点正好是一句的开头，听一下头有没有被吃掉
出：打印最好的几个起点。每个都给"对上的比例"和"瞎找也能找到的比例"——前者没比后者高出一截，就是对不上，别硬对。
"""
import sys, os, json, argparse
import i18n
from i18n import tprint as print, T
import numpy as np
from 量歌 import 量

RNG = np.random.default_rng(0)


def 中(切, 拍片秒, 容):
    """切点里有多少比例"落在拍子上"。容＝(早, 晚)：切点比拍子早不超过"早"秒、或晚不超过"晚"秒，算落上。
    早的那边放得宽：画面先换、重音后到不显眼，反过来才显眼（广播的音画同步标准：声音早到 45 毫秒就能察觉，晚到要 125 毫秒；
    本机实测一条照拍子剪的预告片，切点平均比拍子早 57 毫秒）。拍片秒＝拍子换算到片子上的秒数（已排序）。
    返回（比例，每个切点落没落上）。"""
    早, 晚 = 容
    if not len(切) or not len(拍片秒): return 0.0, np.zeros(len(切), bool)
    i = np.searchsorted(拍片秒, 切); 后 = 拍片秒[np.clip(i, 0, len(拍片秒) - 1)] - 切; 前 = 切 - 拍片秒[np.clip(i - 1, 0, len(拍片秒) - 1)]
    上 = ((后 >= 0) & (后 <= 早)) | ((前 >= 0) & (前 <= 晚))
    return float(上.mean()), 上


def 找(切, 拍, 片起, 片止, 歌起, 范围, 最大变速, 容):
    切 = np.array([c for c in 切 if 片起 + 0.3 <= c <= 片止 - 0.3])
    速表 = [1.0] if 最大变速 <= 0 else sorted({round(1 + x / 100, 4) for x in np.arange(-最大变速, 最大变速 + 0.01, 0.5)})
    结果 = []
    for 速 in 速表:
        for g in np.arange(歌起 - 范围, 歌起 + 范围 + 1e-6, 0.01):
            if g < 0: continue
            拍片 = 片起 + (拍 - g) / 速
            比, _ = 中(切, 拍片, 容)
            # 一样好的时候，挑离原来起点近、变速小的
            结果.append((比 - 0.002 * abs(g - 歌起) - 0.4 * abs(速 - 1), 比, round(float(g), 2), 速))
    结果.sort(reverse=True)
    return 切, 结果


def 对(量测路径, 歌, 片起, 片止, 歌起, 范围=2.0, 最大变速=0.0, 容=(0.12, 0.04), 算渐变=False):
    片 = i18n.load_path(量测路径); 歌量 = 量(歌)
    拍 = np.array(歌量["拍点秒"], float)
    切 = list(片.get("切点秒", [])) + (list(片.get("渐变秒", [])) if 算渐变 else [])
    if 片止 is None: 片止 = 片["时长"]
    切用, 结果 = 找(切, 拍, 片起, 片止, 歌起, 范围, 最大变速, 容)
    拍距 = float(np.median(np.diff(拍))) if len(拍) > 2 else None
    out = {"片": 片["片"], "歌": os.path.abspath(歌), "片段": [片起, 片止], "切点数": int(len(切用)), "歌的拍距秒": 拍距, "歌有明确拍子": 歌量.get("有明确拍子")}
    if len(切用) < 4 or 拍距 is None:
        out["结论"] = f"这一段只有 {len(切用)} 个硬切，谈不上对拍。挑一两个要紧的切点，用\"歌起\"或跳接把歌的一句开头落上去就行"; return out
    if not 歌量.get("有明确拍子"):
        out["提醒"] = "量歌认为这首歌没有明确的拍子（氛围音乐、自由速度的钢琴），拍点是硬算出来的，对拍结果不可信"
    # 不找、照原来起点铺，对上多少
    原, _ = 中(切用, 片起 + (拍 - 歌起), 容)
    # 瞎找能找到多少：把切点随机打乱重摆 40 次，各自同样地找一遍，取中间值和偏高的值
    瞎 = []
    for _ in range(40):
        假 = np.sort(RNG.uniform(片起 + 0.3, 片止 - 0.3, len(切用)))
        _, r = 找(假, 拍, 片起, 片止, 歌起, 范围, 最大变速, 容); 瞎.append(r[0][1])
    瞎中, 瞎高 = float(np.median(瞎)), float(np.percentile(瞎, 95))
    好 = [];
    for _, 比, g, 速 in 结果:
        if all(abs(g - x["歌起"]) > 0.15 or 速 != x["变速"] for x in 好): 好.append({"歌起": g, "变速": 速, "对上的比例": round(比, 2)})
        if len(好) >= 3: break
    最 = 好[0]
    _, d = 中(切用, 片起 + (拍 - 最["歌起"]) / 最["变速"], 容)
    out.update({"照原来的起点": {"歌起": 歌起, "对上的比例": round(原, 2)}, "最好的几个": 好,
                "瞎找也能找到": {"一般": round(瞎中, 2), "偏高": round(瞎高, 2)},
                "没对上的切点秒": [round(float(c), 2) for c, x in zip(切用, d) if not x],
                "真对上了": bool(最["对上的比例"] > 瞎高 + 0.05 and 最["对上的比例"] >= 0.5)})
    out["结论"] = (f"歌起改成 {最['歌起']}s" + (f"、变速 {(最['变速'] - 1) * 100:+.1f}%" if abs(最["变速"] - 1) > 1e-4 else "") + f"，{最['对上的比例']:.0%} 的切点落在拍子上（瞎找一般 {瞎中:.0%}、偏高 {瞎高:.0%}）"
                 if out["真对上了"] else
                 f"对不上：最好也只有 {最['对上的比例']:.0%}，和瞎找（一般 {瞎中:.0%}、偏高 {瞎高:.0%}）差不多。这条片的剪辑和这首歌的拍子不是一个步子——别硬对，也别因此换歌；挑一两个要紧的切点落在乐句开头就够了")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("量测", metavar="video_analysis"); ap.add_argument("歌", metavar="song"); ap.add_argument("--film-start", "--片起", dest="片起", type=float, default=0.0); ap.add_argument("--film-end", "--片止", dest="片止", type=float)
    ap.add_argument("--song-start", "--歌起", dest="歌起", type=float, required=True); ap.add_argument("--search", "--找", dest="找", type=float, default=2.0)
    ap.add_argument("--speed", "--变速", dest="变速", type=float, default=0.0); ap.add_argument("--early", "--早", dest="早", type=float, default=0.12); ap.add_argument("--late", "--晚", dest="晚", type=float, default=0.04); ap.add_argument("--with-dissolves", "--算渐变", dest="算渐变", action="store_true")
    a = ap.parse_args()
    r = 对(a.量测, a.歌, a.片起, a.片止, a.歌起, a.找, a.变速, (a.早, a.晚), a.算渐变)
    print(f"切点 {r['切点数']} 个｜歌的拍距 {r['歌的拍距秒']}s")
    if r.get("提醒"): print("⚠ " + r["提醒"])
    if "最好的几个" in r:
        print(f"照原来的起点：{r['照原来的起点']['对上的比例']:.0%}")
        for x in r["最好的几个"]: print(f"  歌起 {x['歌起']}s 变速 {(x['变速'] - 1) * 100:+.1f}% → {x['对上的比例']:.0%}")
    print(r["结论"])
