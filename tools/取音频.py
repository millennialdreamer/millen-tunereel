"""按歌名取音频。结果要分清：
  取到／用缓存
  只搜／没下载  列出会选的录音，后者需要确认使用权才能下载
  取不到     搜到的都不像这首歌 → 多半是点错了、歌名记岔了，换个写法或换下一首
  没取成     网不通、搜索本身报错、下载失败 → 不是歌的问题，别因此把这首歌划掉；过一会儿重试，或换英文／原文歌名
来源不止 YouTube 一种：本机已有的现成音乐（不是生成的曲子，本 skill 不用生成曲）直接把路径写进编排单的"歌"就行，不用经过这里。

用法：
  python 取音频.py "曲名" "作者" [--版本 钢琴] [--只搜] [--候选 8] [--搜索词 "给 YouTube 搜的一行"]
  --只搜：只列出候选，不下载（看它会选哪条）
  --原版时长：用于候选打分的原录音时长（秒，可带小数）
  --确认有权使用：本次允许下载；也可在配置文件中设 "允许下载": true
出：配置的音频缓存目录/<曲名_作者_版本>/音频.m4a ＋ 来源.json
已经取过的直接用缓存。

怎么挑：标题里要有曲名；时长 40 秒到 12 分钟；
翻唱、现场、混音、加速、降调、教学、合集、一小时循环——没点名要就扣分；
"Topic"频道、"Provided to YouTube"、官方频道加分。
"""
import sys, os, re, json, argparse, subprocess
import i18n
from i18n import tprint as print, T
import math
import sqlite3
import tempfile
from contextlib import contextmanager, closing
from 共用 import 缓存, 存, 短名, 要SSD
from 配置 import 配置, 来源开着

扣 = ["cover", "翻唱", "カバー", "live", "现场", "現場", "ライブ", "ライヴ", "コンサート", "concert", "remix", "混音", "dj", "sped", "加速", "slowed", "降调", "reverb",
      "tutorial", "教学", "教程", "synthesia", "弾いてみた", "歌ってみた", "1 hour", "1hour", "一小时", "10 hours", "合集", "メドレー", "medley",
      "karaoke", "カラオケ", "伴奏", "8d", "nightcore", "music box", "オルゴール", "八音盒", "reaction", "piano", "钢琴", "ピアノ", "guitar", "吉他",
      "sheet", "arr.", "arrangement", "reprise", "epilogue", "エピローグ", "version", "ver.", " edit", "music video"]
标题党 = ["纯享", "歌手20", "好声音", "没想到", "才叫", "王炸", "一开口", "开口跪", "听哭", "惊艳", "太好听", "原来是", "竟然", "居然", "翻唱", "挑战", "模仿", "改编", "演奏", "弹唱", "reaction", "cover", "performed by", "plays", "演唱会", "合唱"]
不算扣 = ["album version", "original version", "single version", "full version", "official version", "remastered version"]   # 这些"version"就是原版


def 作者写法(作者):
    """点歌的人常把作者写成一长串（"杜克·艾灵顿作曲、钢琴，吉米·布兰顿演奏低音提琴""吉村弘（Hiroshi Yoshimura）"），
    整串丢进搜索会一条都搜不到。给几种短写法，一个个试：原样 → 括号里的外文名 → 第一段去掉"作曲、演奏"这些词 → 不带作者。"""
    out = [作者.strip()] if 作者.strip() else []
    for m in re.findall(r"[（(]([^（）()]+)[）)]", 作者):      # 括号里的另一种写法（罗马字、假名）
        out.append(m.split("、")[0].split(",")[0].strip())
    头 = re.split(r"[，,；;、/／]", 作者)[0]
    头 = re.sub(r"[（(].*?[）)]", "", 头)
    头 = re.sub(r"(作曲|作词|编曲|改编|并演奏|演奏|演唱|指挥|本人|钢琴|吉他|名下录音).*$", "", 头).strip()
    if 头: out.append(头)
    out.append("")
    seen = []
    for x in out:
        if x not in seen: seen.append(x)
    return seen


def 归一(s):
    return re.sub(r"[\s\-_'\"“”‘’·・,，.。!！?？()（）\[\]【】]+", "", (s or "").lower())


def 打分(c, 曲名, 作者们, 版本词, 线索=(), 原版时长=None):
    """作者们：同一个作者的几种写法，有一种对上就算。线索：搜索词里除曲名以外的外文词（作者的罗马字、专辑名），标题或频道里有也算对上。
    点了作者却哪种写法都对不上的，扣分——同名的另一首歌（点 Ali Farka Touré 的《Ruby》，搜到 Kaiser Chiefs 的《Ruby》）就是这样混进来的。"""
    t = (c.get("title") or ""); tl = t.lower(); ch = (c.get("channel") or c.get("uploader") or "")
    d = c.get("duration") or 0
    分 = 0; 因 = []
    if 归一(曲名) in 归一(t): 分 += 5; 因.append("标题有曲名")
    else:
        词 = [w for w in re.split(r"[\s　]+", 曲名) if len(w) > 1]
        中 = sum(1 for w in 词 if w.lower() in tl)
        if 词 and 中 >= max(1, len(词) // 2): 分 += 2; 因.append("标题有部分曲名")
        else: 分 -= 4; 因.append("标题没有曲名")
    作者们 = [x for x in ([作者们] if isinstance(作者们, str) else 作者们) if x]
    哪儿 = 归一(t) + "|" + 归一(ch)
    if any(归一(x) in 哪儿 for x in 作者们):
        分 += 3; 因.append("有作者")
        if any(归一(x) in 归一(ch) for x in 作者们): 分 += 2; 因.append("频道就是作者")      # 作者自己的频道、唱片公司给他开的 Topic 频道，多半是原版
        elif any(w in t for w in 标题党): 分 -= 4; 因.append("标题像是在讲这首歌、不是歌本身")   # "某某没想到，外国歌手唱《xx》才叫绝"这种，时长碰巧对得上也不是原版
    elif any(归一(w) in 哪儿 for w in 线索): 分 += 2; 因.append("有搜索词里的名字")
    elif 作者们: 分 -= 3; 因.append("没有作者")
    引 = [归一(q) for q in re.findall(r"[「『“\"]([^」』”\"]{2,})[」』”\"]", t)]
    if len(引) >= 2 and any(q == 归一(曲名) for q in 引) and any(归一(曲名) not in q and q not in 归一(曲名) for q in 引):
        分 -= 3; 因.append("标题里另引了一个曲名（点的这个名字可能只是片名、专辑名）")
    if ch.endswith("- Topic") or "provided to youtube" in (c.get("description") or "").lower(): 分 += 3; 因.append("官方音轨")
    if 40 <= d <= 720: 分 += 1
    else: 分 -= 5; 因.append(f"时长不对({int(d)}s)")
    if 原版时长 and d:      # 知道原版多长（比如音乐平台上查到的）就拿来比：认得的歌认的是那个版本，现场、翻奏、混音的长度多半对不上
        差 = abs(d - 原版时长)
        if 差 <= 4: 分 += 3; 因.append("时长和原版一样")
        elif 差 > 12: 分 -= 2; 因.append(f"时长和原版差{int(差)}秒")
    要 = [w.lower() for w in 版本词]
    for w in 扣:
        if w in tl and not any(w in x or x in w for x in 要) and w.strip() not in 归一(曲名) and not (w == "version" and any(k in tl for k in 不算扣)):
            分 -= 3; 因.append(f"含「{w}」")
            break
    for w in 要:
        if w in tl: 分 += 4; 因.append(f"是要的版本「{w}」")
    return 分, "，".join(因)


def 搜一次(q, 个数=8):
    try:
        r = subprocess.run(["yt-dlp", f"ytsearch{个数}:{q}", "--dump-json", "--no-playlist", "--skip-download", "--no-warnings", "--ignore-errors"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    except Exception as ex:
        raise RuntimeError(f"搜索没跑成（{type(ex).__name__}）")
    out = r.stdout
    if not out.strip() and (r.returncode != 0 or r.stderr.strip()):
        raise RuntimeError("搜索报错：" + (r.stderr or "").strip()[-200:])
    cs = []
    for line in out.splitlines():
        try: cs.append(json.loads(line))
        except Exception: continue
    return cs


def 搜(曲名, 作者, 版本词, 个数=8, 搜索词="", 原版时长=None):
    """几种问法都搜（点歌的人给的搜索词 → 曲名加作者的各种写法 → 只搜曲名），结果并在一起，用同一把尺子打分。
    作者写成一长串时整串搜会一条都搜不到，所以要换短写法；但不管哪种问法搜来的，都要对得上作者才算数。"""
    写法 = 作者写法(作者)
    线索 = [w for w in re.findall(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’\-]{3,}", 搜索词 or "") if 归一(w) not in 归一(曲名)
            and w.lower() not in ("official", "audio", "video", "album", "version", "original", "soundtrack", "remaster", "remastered", "topic", "full", "from", "with", "theme")]
    # 搜索词里明说要的版本（"cover""piano"）不算毛病：点的就是某个人的改编版时，标题里的 cover 不该扣分
    版本词 = list(版本词) + [w.strip() for w in 扣 if len(w.strip()) >= 4 and w.strip() in (搜索词 or "").lower() and w.strip() not in [v.lower() for v in 版本词]]
    问 = ([搜索词] if 搜索词 else []) + [" ".join([曲名, x] + list(版本词)).strip() for x in 写法]
    原 = {}; 错 = None
    for i, q in enumerate(问):
        try:
            for c in 搜一次(q, 个数): 原.setdefault(c.get("webpage_url"), c)
        except RuntimeError as ex:
            错 = ex
        够 = [c for c in 原.values() if 打分(c, 曲名, 写法, 版本词, 线索, 原版时长)[0] >= 9]
        if 够 and i >= 1: break                        # 至少问两种；已经有很像的就不再问
    if not 原 and 错: raise 错
    cs = []
    for c in 原.values():
        分, 因 = 打分(c, 曲名, 写法, 版本词, 线索, 原版时长)
        cs.append({"分": 分, "标题": c.get("title"), "频道": c.get("channel") or c.get("uploader"), "时长": c.get("duration"),
                   "播放": c.get("view_count"), "链接": c.get("webpage_url"), "理由": 因})
    # 同分时：没被扣过分的（不是现场、改编、别的版本）排前面，再看是不是官方音轨
    return sorted(cs, key=lambda x: (-x["分"], 1 if "含「" in x["理由"] else 0, 0 if "官方音轨" in x["理由"] else 1))


def _音频可用(路径):
    if not os.path.isfile(路径):
        return False
    try:
        探测 = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                             "-show_entries", "stream=codec_type,duration", "-of", "json", 路径],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True, timeout=30)
        音轨 = json.loads(探测.stdout)["streams"][0]
        秒 = float(音轨["duration"])
        return 音轨["codec_type"] == "audio" and math.isfinite(秒) and 秒 > 1
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError):
        return False


def _读缓存(目录):
    来源路径 = os.path.join(目录, "来源.json")
    try:
        with open(来源路径, encoding="utf-8") as 文件:
            来源 = json.load(文件)
            if isinstance(来源, dict) and _音频可用(os.path.join(目录, "音频.m4a")):
                # 校验期间如有并发修复，旧来源不能配上新音频。
                if os.path.samestat(os.fstat(文件.fileno()), os.stat(来源路径)):
                    return 来源
    except (OSError, ValueError):
        pass
    return None


@contextmanager
def _缓存锁():
    # 用标准库 SQLite 的跨进程写锁串行检查和提交；搜索、下载都在锁外。
    with closing(sqlite3.connect(os.path.join(缓存, ".取音频 写入锁"), timeout=90)) as 锁:
        锁.execute("BEGIN IMMEDIATE")
        yield


def _清坏文件(目录):
    for 名 in ("音频.m4a", "来源.json"):
        try:
            os.remove(os.path.join(目录, 名))
        except FileNotFoundError:
            pass


def _存入缓存(临时, 目录, 来源):
    # 成品子目录只装通过校验的音频和来源，yt-dlp 的其他输出由临时目录回收。
    成品 = os.path.join(临时, "成品")
    os.mkdir(成品)
    with open(os.path.join(成品, "来源.json"), "w", encoding="utf-8") as 文件:
        json.dump(来源, 文件, ensure_ascii=False, indent=1)
    os.replace(os.path.join(临时, "音频.m4a"), os.path.join(成品, "音频.m4a"))
    with _缓存锁():
        if os.path.isdir(目录):
            已有 = _读缓存(目录)
            if 已有 is not None:
                return 已有
            _清坏文件(目录)
            if os.listdir(目录):
                # 保留老缓存旁的其他文件。来源最后发布，出错时撤回本次提交。
                try:
                    for 名 in ("音频.m4a", "来源.json"):
                        os.replace(os.path.join(成品, 名), os.path.join(目录, 名))
                except OSError:
                    _清坏文件(目录)
                    raise
                return None
            os.rmdir(目录)
        os.replace(成品, 目录)
    return None


没开提示 = ('YouTube 这个来源默认关着：它的条款不许程序自动搜索和下载（见 README「各平台条款」）。'
        '正路是用你自己有权使用的音频文件——把文件路径写进编排单的"歌"。'
        '要用这个工具去搜，在配置文件的 "sources" 里加上 "youtube"；用不用由你自己判断、自己负责。')


def 取(曲名, 作者="", 版本词=(), 只搜=False, 个数=8, 搜索词="", 原版时长=None, *, 确认有权=False):
    版本词 = list(版本词)
    目录名 = 短名("_".join([曲名, 作者] + 版本词))
    # 点号目录会把修复操作指向缓存根或其上一级。
    if 目录名 in (".", ".."):
        目录名 = "曲名 " + 目录名.replace(".", "点")
    目录 = os.path.join(缓存, 目录名)
    现成 = os.path.join(目录, "音频.m4a")
    if not 只搜:
        来源 = _读缓存(目录)
        if 来源 is not None:
            return {"状态": "用缓存", "音频": 现成, "来源": 来源, "原版时长": None}
    if not 来源开着("youtube"):
        return {"状态": "没开", "原因": 没开提示, "候选": [], "原版时长": None}
    try: cs = 搜(曲名, 作者, 版本词, 个数, 搜索词, 原版时长)
    except RuntimeError as ex:
        return {"状态": "没取成", "原因": f"{ex}。这不是歌的问题，别把这首划掉：过一会儿重试", "候选": [], "原版时长": None}
    if not cs:
        return {"状态": "取不到", "原因": "搜不到任何结果（歌名换成原文或英文再搜一次；再没有才算点错）", "候选": [], "原版时长": None}
    比对时长 = 原版时长 if 原版时长 and any(条["时长"] for 条 in cs) else None
    最好 = cs[0]
    结果 = {"候选": cs[:5], "原版时长": 比对时长}
    if 最好["分"] < 4:
        return {"状态": "取不到", "原因": f"最像的一条只有 {最好['分']} 分（{最好['标题']}），多半不是这首歌", **结果}
    if 只搜:
        return {"状态": "只搜", "会选": 最好, **结果}
    if not (确认有权 or 配置("允许下载")):
        return {"状态": "没下载", "原因": '没确认有权使用这段录音。确认后，在配置文件里设 "允许下载": true，或这一次加 --确认有权使用。',
                "会选": 最好, **结果}

    try:
        要SSD()
    except (SystemExit, OSError) as 异常:
        return {"状态": "没取成", "原因": f"音频缓存无法写入：{异常}", **结果}
    错 = ""
    for 这条 in [c for c in cs if c["分"] >= max(4, 最好["分"] - 1)][:3]:      # 头一条下不来就试分数差不多的下一条，最多三条
        try:
            with tempfile.TemporaryDirectory(dir=缓存) as 临时:
                音频 = os.path.join(临时, "音频.m4a")
                下载 = subprocess.run(["yt-dlp", 这条["链接"], "-f", "bestaudio[ext=m4a]/bestaudio", "-x", "--audio-format", "m4a", "--no-playlist",
                                     "--no-warnings", "-o", os.path.join(临时, "音频.%(ext)s")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
                if 下载.returncode:
                    错 = f"yt-dlp 退出码 {下载.returncode}，{(下载.stderr or '')[-300:]}"
                    continue
                if not _音频可用(音频):
                    错 = "ffprobe 未读到时长大于 1 秒的音轨"
                    continue
                来源 = {"曲名": 曲名, "作者": 作者, "版本词": 版本词, **这条, "大小MB": round(os.path.getsize(音频) / 1e6, 2)}
                已有 = _存入缓存(临时, 目录, 来源)
                if 已有 is not None:
                    return {"状态": "用缓存", "音频": 现成, "来源": 已有, **结果}
                return {"状态": "取到", "音频": 现成, "来源": 来源, **结果}
        except (OSError, subprocess.SubprocessError, sqlite3.Error) as 异常:
            错 = f"{type(异常).__name__}: {异常}"
    return {"状态": "没取成", "原因": "找到了像这首歌的，但下载失败（不是歌的问题，过一会儿重试）：" + 错, **结果}


def _命令行():
    ap = argparse.ArgumentParser()
    ap.add_argument("曲名", metavar="title"); ap.add_argument("作者", nargs="?", default="", metavar="artist")
    ap.add_argument("--version", "--版本", dest="版本", action="append", default=[], help=T("要哪个版本，可以写多次（伴奏、钢琴、现场……）")); ap.add_argument("--search-only", "--只搜", dest="只搜", action="store_true", help=T("只列出候选，不下载")); ap.add_argument("--candidates", "--候选", dest="候选", type=int, default=8, help=T("搜几条候选来比"))
    ap.add_argument("--query", "--搜索词", dest="搜索词", default="", help=T("另给一行搜索词（作者的罗马字、专辑名），作者写的是汉字时很有用"))
    ap.add_argument("--original-duration", "--原版时长", dest="原版时长", type=float, help=T("用于候选打分的原录音时长，单位为秒，可带小数"))
    ap.add_argument("--i-have-rights", "--确认有权使用", dest="确认有权使用", action="store_true", help=T('允许本次下载；也可在配置文件中设 "允许下载": true'))
    a = ap.parse_args()
    r = 取(a.曲名, a.作者, a.版本, a.只搜, a.候选, a.搜索词, 原版时长=a.原版时长, 确认有权=a.确认有权使用)
    print("状态：", r["状态"], r.get("原因", ""))
    print("本次打分比对的原版时长：", f"{r['原版时长']} 秒" if r["原版时长"] is not None else "未比对")
    if r.get("会选"): print("会选：", r["会选"]["标题"], r["会选"]["链接"])
    if r.get("音频"): print("音频：", r["音频"])
    for c in r.get("候选", []):
        print(f"  {c['分']:>3}分 {int(c['时长'] or 0):>4}s {c['标题'][:50]}｜{c['频道']}｜{c['理由']}")
    return {"取到": 0, "用缓存": 0, "只搜": 0, "取不到": 2, "没取成": 3, "没下载": 4, "没开": 4}[r["状态"]]


if __name__ == "__main__":
    sys.exit(_命令行())
