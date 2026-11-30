"""取歌词：给一首有人声的歌找"每一句在第几秒"，好让某一句歌词落在片子的某一刻（流量向最常用的设计）。
歌词库用 LRCLIB（lrclib.net，公开免费，不用登录）。只按歌名和歌手查，不传别的东西。

用法：
  python 取歌词.py <音频> "曲名" "歌手" [--找 初妆]
出：<音频>.歌词.json   {"句": [{"秒": 30.52, "词": "…"}], "歌词时长", "音频时长", "差秒", "可信"}
    --找：打印含这几个字的句子在第几秒

要小心的：
- 歌词的时间是照**专辑版**打的。取到的音频要是 MV 版、现场版、前面多了一段的版本，时间会整体偏。
  所以会比"歌词库里这首歌多长"和"手里这条音频多长"：差 2 秒以内才算可信；差得多就别照着对，换音频版本。
- 时间是人手打的，一般准到半秒上下。工具会自己听这条音频里人声第一次进来在第几秒，和歌词第一句比，差得多就把所有句子整体挪过去（"校准"）。
- 查不到、或只有不带时间的歌词：照实说"没有"，别猜。
"""
import sys, os, re, json, argparse, urllib.parse, urllib.request
from 共用 import 时长, 存
from 配置 import 配置
import i18n
from i18n import tprint as print, T


def 查(曲名, 歌手):
    q = urllib.parse.urlencode({"track_name": 曲名, "artist_name": 歌手} if 歌手 else {"track_name": 曲名})
    req = urllib.request.Request("https://lrclib.net/api/search?" + q, headers={"User-Agent": "bgm-director/0.11 (https://github.com/millennialdreamer/bgm-director" + ("; " + 配置("联系方式") if 配置("联系方式") else "") + ") python-urllib"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def 拆(lrc):
    句 = []
    for line in (lrc or "").splitlines():
        ms = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", line)
        词 = re.sub(r"\[[^\]]*\]", "", line).strip()
        for m, s in ms:
            if 词: 句.append({"秒": round(int(m) * 60 + float(s), 2), "词": 词})
    return sorted(句, key=lambda x: x["秒"])


def 取歌词(音频, 曲名, 歌手=""):
    音长 = 时长(音频) if 音频 and os.path.exists(音频) else None
    try:
        rs = 查(曲名, 歌手) or (查(曲名, "") if 歌手 else [])
    except Exception as ex:
        return {"没取成": f"歌词库连不上（{type(ex).__name__}: {ex}）。不是歌的问题，过一会儿重试"}
    有 = [r for r in rs if r.get("syncedLyrics")]
    if not 有:
        return {"没有": "歌词库里" + ("有这首歌，但只有不带时间的歌词" if rs else "查不到这首歌") + "。没法知道哪一句在第几秒"}
    if 音长: 有.sort(key=lambda r: abs((r.get("duration") or 0) - 音长))
    r = 有[0]; 差 = round((r.get("duration") or 0) - 音长, 1) if 音长 else None
    对长 = bool(差 is not None and abs(差) <= 2.0)
    out = {"来源": "lrclib.net", "曲": r.get("trackName"), "歌手": r.get("artistName"), "专辑": r.get("albumName"),
           "歌词时长": r.get("duration"), "音频时长": round(音长, 1) if 音长 else None, "差秒": 差,
           "可信": 对长, "长度对得上": 对长, "句": 拆(r["syncedLyrics"])}
    if 差 is None: out["提醒"] = "没给音频，没法比长度：歌词时间照专辑版，用之前先核对手里的音频是不是专辑版"
    elif not out["可信"]: out["提醒"] = f"歌词库里这首歌 {r.get('duration')} 秒，手里的音频 {音长:.1f} 秒，差 {差} 秒：多半不是同一个版本，歌词的时间会整体偏，别照着对"
    return out


def 校准(音频, r):
    """歌词的时间是照专辑版打的，手里的音频前面可能多一段或少一段。
    办法：听这条音频里人声第一次进来在第几秒（PANNs，准到半秒），和歌词第一句的时间比，差得多就把所有句子整体挪过去。"""
    from 共用 import 听原声
    听 = 听原声(音频)
    if 听.get("没量") or not r.get("句"):
        r["校准建议"] = {"偏移秒": None, "依据": "没量到可用的人声位置，不能计算偏移"}
        return r
    半 = 听["每半秒"]; 声 = [max(a, b) for a, b in zip(半["唱"], 半["说话"])]
    首 = next((i * 0.5 for i in range(len(声) - 2) if 声[i] >= 0.4 and 声[i + 1] >= 0.4 and 声[i + 2] >= 0.3), None)
    if 首 is None:
        r["校准建议"] = {"偏移秒": None, "依据": "没听出人声在哪进来（有伴奏的流行歌上常常听不出）"}
        r["校准"] = r["校准建议"]["依据"] + "；可信度只看长度是否对得上"
        return r
    偏 = round(首 - r["句"][0]["秒"], 2)
    r["人声进来秒_听出来的"] = 首; r["歌词第一句秒_歌词库的"] = r["句"][0]["秒"]
    建议偏 = 偏 if 0.75 < abs(偏) <= 20 else None
    r["校准建议"] = {"偏移秒": 建议偏, "依据": f"听到人声首入 {首} 秒，歌词第一句为 {r['句'][0]['秒']} 秒；此检测在有伴奏的流行歌上可能不准"}
    if 建议偏 is not None:
        r["校准"] = f"建议整体偏移 {偏} 秒（负数是早）；依据是听到的人声首入位置，可能不准"
    elif abs(偏) > 20:
        r["校准"] = f"人声位置和歌词库差了 {偏} 秒，超出建议范围，未建议偏移；此检测可能不准"
    else:
        r["校准"] = f"人声进来的地方和歌词库只差 {偏} 秒，未建议偏移"
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("音频", metavar="audio"); ap.add_argument("曲名", metavar="title"); ap.add_argument("歌手", nargs="?", default="", metavar="artist"); ap.add_argument("--query", "--找", dest="找", default="", help=T("只列出含这个词的歌词行"))
    ap.add_argument("--apply-offset", "--照建议挪", dest="照建议挪", action="store_true", help=T("显式应用校准建议，并保留每句原始时间"))
    a = ap.parse_args()
    r = 取歌词(a.音频, a.曲名, a.歌手)
    if r.get("句") and os.path.exists(a.音频):
        r = 校准(a.音频, r)
        偏 = (r.get("校准建议") or {}).get("偏移秒")
        if a.照建议挪 and 偏 is not None:
            for x in r["句"]:
                x["原始时间"] = x["秒"]
                x["秒"] = round(x["秒"] + 偏, 2)
    if r.get("句"):
        if os.path.exists(a.音频): 存(r, a.音频 + ".歌词.json")
        print(f"《{r['曲']}》{r['歌手']}｜歌词库 {r['歌词时长']} 秒，音频 {r['音频时长']} 秒，差 {r['差秒']}｜{'可信' if r['可信'] else '不可信'}｜{len(r['句'])} 句")
        if r.get("提醒"): print("！" + r["提醒"])
        if r.get("校准"): print("校准：" + r["校准"])
        for x in r["句"]:
            if not a.找 or a.找 in x["词"]: print(f"  {x['秒']:>7.2f}  {x['词']}")
    else:
        print(r.get("没有") or r.get("没取成"))
        sys.exit(2 if r.get("没有") else 3)
