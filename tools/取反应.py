"""取反应：一首候选歌，这条片的观众听到它想起什么、别人拿它配什么。流量向定歌前每首候选都读一遍（SKILL"流量向怎么找歌"第 3 步）。
去哪读跟着"片子给谁看"走（--观众）：
- 中文（默认）：网易云热评＋B 站搜索，下面两行。
- 英文、日文、韩文…：YouTube 上这首歌播放最多的那条视频的热评＋那种语言的维基百科（开头一段和"在影视、流行文化里怎么被用"那几节）。
  要一两分钟一首；一首一首读，别几首同时读（11-30 六首同时读，YouTube 全超时、维基回 429）。
- 网易云这首歌的热评（按点赞排）＝听的人自己说想起什么；评论总数＝有多少人听；原版多长（给 取音频.py 的 --原版时长 用）
- B 站搜"歌名 BGM"、"歌名 歌手"出来的视频标题、标签、播放量＝别人拿它干了什么
只读公开页面，不登录；只查点名的这一首，不采"最近什么火"。网易云和 B 站请求之间歇 0.7 秒，维基及其他网页请求间隔 1 秒。
每个来源单独存进配置的反应缓存，缺失或过期才重读。单个请求最多重试 0 次，遇到 403、429 或验证页，本次查询停止读该来源。
"读过的歌"只是记下读过什么，不是曲库：选歌照旧不限来源，没读过的歌照样能提、提了就读一次。

用法：
  python 取反应.py "曲名" "歌手" [--观众 中文|英文|日文|…] [--地区 美国] [--叫法 "那群观众怎么叫它"] [--出 结果.json] [--重读]
要小心的：
- 外国歌也读网易云：要的是中文观众的反应，网易云上外国歌的热评就是中文听众写的。
  但三类外国歌网易云上读不到东西（试过 114 首外国歌，38 首这样）：古典曲、影视主题曲（同一首散在几百个录音条目里，取到的常是没人评的那条）、
  中文网上只知道外号不知道原名的梗曲（《Frolic》＝"消消气主题曲"）。这三类加 --叫法 写中文外号，主要看 B 站那一半。
- "对上了吗"是程序比字面比出来的，常不准（译名、原文名不同）：以"取的是"那一行为准，自己判断是不是同一首。
- 网易云上没版权的歌手（周杰伦等），搜到的是翻唱或空条目、评论只有几条：不说明没人认得，照"没有热评证据"写。
- 热评多数是私人故事（失恋、段子）的，公共反应要打折。B 站结果里同名不同歌的要剔掉。
- 评论数、播放量只能说明有人听，说明不了"刷到的人里多少认得"。
"""
import sys, re, json, time, argparse, urllib.parse, urllib.request, urllib.error, http.cookiejar
import hashlib, os, tempfile
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from pathlib import Path
from 配置 import 配置, 要目录
from 配置 import 来源开着
import i18n
from i18n import tprint as print, T

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
开 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
_B站开过 = False


def _时间():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _状态(结果):
    if any(键.endswith("没取成") for 键 in 结果): return "没取成"
    if "没有" in 结果 or "热评没有" in 结果 or 结果.get("结果") == []: return "没有"
    return "读到"


def _来源(读取):
    @wraps(读取)
    def 带状态(*参数, **选项):
        结果 = 读取(*参数, **选项)
        return {**结果, "状态": _状态(结果), "采集时间": _时间()}
    return 带状态


def _列表(数据, 键):
    值 = 数据[键]
    if not isinstance(值, list): raise ValueError(f"{键} 不是预期的列表")
    return 值


def _被拦(消息):
    return re.search(r"(?i)(?:HTTP(?: Error)?|code|status)\s*[:=]?\s*(?:403|429)\b|"
                     r"\b(?:403 Forbidden|429 Too Many Requests)\b|captcha|验证码|安全验证|人机验证|验证页|访问验证|"
                     r"too many requests|ratelimited|access denied|请求被拦截|checking your browser|verify (?:that )?you are human|"
                     r"confirm you.{0,8}not a bot|just a moment\s*\.{2,}|cf-chl-|challenge-platform", 消息)


def _查验证页(正文):
    if 正文.lstrip().startswith("<") and (_被拦(_净(正文)) or re.search(r'cf-chl-|challenge-platform|class=["\'][^"\']*(?:g-recaptcha|h-captcha)', 正文)):
        raise ValueError("来源返回验证页，本次停读")


def _查业务码(数据, 成功码):
    if 数据.get("code") != 成功码:
        raise ValueError(f"接口 code {数据.get('code')} {数据.get('message') or 数据.get('msg', '')}")


def 读(url, ref):
    time.sleep(0.7)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref})
    with 开.open(req, timeout=25) as r:
        正文 = r.read().decode("utf-8", "replace")
        _查验证页(正文)
        if 正文.lstrip().startswith("<"): raise ValueError("JSON 接口返回网页，本次停读")
        return json.loads(正文)


def 归(s): return re.sub(r"[\s\-_'\"“”‘’·・,，.。!！?？()（）\[\]【】《》]+", "", (s or "").lower())


@_来源
def 网易云(曲名, 作者="", 叫法="", 热评条数=15):
    出 = {"搜的": f"{叫法 or 曲名} {作者}".strip()}
    try:
        d = 读("https://music.163.com/api/cloudsearch/pc?" + urllib.parse.urlencode({"s": 出["搜的"], "type": 1, "limit": 8}), "https://music.163.com/")
        _查业务码(d, 200)
        结果 = d["result"]
        歌 = [] if 结果.get("songs") is None and 结果.get("songCount") == 0 else _列表(结果, "songs")
        if not 歌 and 结果.get("songCount", 0) > 0: raise ValueError("网易云有搜索结果却缺少歌曲")
        if not 歌: 出["没有"] = "网易云搜不到"; return 出
        出["搜到的前几首"] = [{"id": s["id"], "名": s["name"], "歌手": [a["name"] for a in s.get("ar", [])], "秒": s.get("dt", 0) // 1000} for s in 歌]
        叫 = [归(re.sub(r"[（(].*?[）)]", "", w)) for w in re.split(r"[／/；;|]", f"{曲名}／{叫法}") if w.strip()]

        def 像(s):   # 歌名对得上、歌手对得上的排前面；不要现场、伴奏、翻唱
            名 = 归(s["name"]) + "|" + 归(" ".join(s.get("alia") or []) + " ".join(s.get("tns") or [])); 手 = 归("".join(a["name"] for a in s.get("ar", [])))
            分 = (3 if any(w and (w in 名 or 归(s["name"]) in w) for w in 叫) else 0) + (3 if 作者 and any(归(w) and 归(w) in 手 for w in re.split(r"[/、,，&\s]+", 作者) if len(w) > 1) else 0)
            if re.search(r"live|现场|伴奏|instrumental|remix|cover|翻自|demo|dj", s["name"].lower()): 分 -= 2
            return -分
        s = sorted(歌, key=像)[0]
        出["取的是"] = f"{s['name']} — {'/'.join(a['name'] for a in s.get('ar', []))}（id {s['id']}，{s.get('dt', 0) // 1000} 秒）"
        出["对上了吗"] = "歌名歌手都对上" if 像(s) <= -6 else ("只对上一样，自己看是不是同一首" if 像(s) <= -3 else "歌名歌手字面都没对上，自己看是不是同一首")
        出["原版时长秒"] = s.get("dt", 0) // 1000
        c = 读(f"https://music.163.com/api/v1/resource/comments/R_SO_4_{s['id']}?limit=20&offset=0", "https://music.163.com/")
        _查业务码(c, 200)
        if not isinstance(c["total"], int): raise ValueError("网易云评论总数格式变了")
        出["评论总数"] = c["total"]
        出["热评"] = [{"赞": x.get("likedCount"), "话": x["content"].replace("\n", " ")[:260]} for x in _列表(c, "hotComments")[:热评条数]]
    except Exception as x:
        出["没取成"] = f"{type(x).__name__}: {x}（不是歌的问题，过一会儿重试）"
    return 出


@_来源
def B站(词, 条数=12):
    global _B站开过
    try:
        if not _B站开过:
            time.sleep(0.7)
            with 开.open(urllib.request.Request("https://www.bilibili.com/", headers={"User-Agent": UA}), timeout=20) as 页:
                _查验证页(页.read().decode("utf-8", "replace"))
            _B站开过 = True
        d = 读("https://api.bilibili.com/x/web-interface/search/type?" + urllib.parse.urlencode({"search_type": "video", "keyword": 词, "page": 1}), "https://www.bilibili.com/")
        _查业务码(d, 0)
        页 = d["data"]
        结果 = [] if 页.get("result") is None and 页.get("numResults") == 0 else _列表(页, "result")
        if not 结果 and 页.get("numResults", 0) > 0: raise ValueError("B 站有搜索结果却缺少视频")
        return {"搜的": 词, "结果": [{"播放": v.get("play"), "标题": re.sub("<.*?>", "", v["title"]), "标签": v.get("tag", "")[:100],
                                  "日期": time.strftime("%Y-%m", time.localtime(v.get("pubdate", 0)))} for v in 结果[:条数]]}
    except Exception as x:
        return {"搜的": 词, "没取成": f"{type(x).__name__}: {x}"}


维基语言 = {"英文": "en", "日文": "ja", "韩文": "ko", "西班牙文": "es", "葡萄牙文": "pt", "法文": "fr", "德文": "de", "俄文": "ru",
        "印尼文": "id", "越南文": "vi", "泰文": "th", "阿拉伯文": "ar", "印地文": "hi", "中文": "zh", "意大利文": "it", "土耳其文": "tr"}
代码对应观众 = {代码: 名 for 名, 代码 in 维基语言.items()}
分不出提示 = "这种语言程序分不出，不能判断热评里有多少是这群观众写的。"


def _观众名(观众):
    名 = 观众.strip().lower()
    if 名 in 维基语言: return 名
    if not re.fullmatch(r"[a-z]{2,12}(?:-[a-z0-9]{1,12})*", 名) or len(名) > 63:
        raise ValueError("观众请填中文语言名或维基语言代码")
    return 代码对应观众.get(名, 名)

用法节 = ["popular culture", "in media", "in film", "in television", "legacy", "usage", "use in", "uses", "cultural impact",
       "大衆文化", "使用", "タイアップ", "影響", "대중문화", "사용", "영향", "流行文化", "影响", "cultura popular", "culture populaire", "rezeption", "verwendung"]


def 哪国话(s):
    """一句评论是哪国话写的（粗分：先看文字，拉丁字母的再看常用词）。分不出的回"别的"。"""
    if re.search(r"[ぁ-んァ-ヶ]", s): return "日文"
    if re.search(r"[가-힣]", s): return "韩文"
    if re.search(r"[一-龥]", s): return "中文"
    if re.search(r"[а-яА-ЯёЁ]", s): return "俄文"
    if re.search(r"[؀-ۿ]", s): return "阿拉伯文"
    if re.search(r"[ก-๙]", s): return "泰文"
    if re.search(r"[ऀ-ॿ]", s): return "印地文"
    if re.search(r"[ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", s.lower()): return "越南文"
    词 = re.findall(r"[a-zà-ÿ']+", s.lower())
    表 = {"英文": "the and this is of to it was my that you in for when who song i's with are have not just but from they what",
         "西班牙文": "el la que de es una esta los canción mi en por muy pero cuando las del con para como más yo",
         "葡萄牙文": "que não uma essa música meu muito você isso com mais quando é do da em para os eu um",
         "法文": "le la les est une cette chanson je et que pas pour dans avec qui ce c'est des du mon",
         "德文": "der die das ist und ich nicht ein eine dieses lied mit für auf von zu den war wie",
         "印尼文": "yang dan ini lagu aku di itu saya banget gak ada dari untuk dengan tidak ke sama kalau",
         "意大利文": "il che di è la una questa canzone non per con mi sono più come del quando io",
         "土耳其文": "bir bu ve çok şarkı için ama ben de da gibi kadar daha ne var"}
    分 = {k: sum(1 for w in 词 if w in set(v.split())) for k, v in 表.items()}
    最 = max(分, key=分.get)
    return 最 if 分[最] >= 2 or (分[最] == 1 and len(词) <= 4) else "别的"


@_来源
def YouTube(曲名, 作者="", 叫法="", 观众="英文", 热评条数=15):
    """不是中文观众时用：YouTube 上这首歌的热评（按点赞排）＝听的人自己说想起什么；播放量＝全世界有多少人听（不分国家）。
    挑哪条视频：像这首歌的里面播放最多的那条（听的人聚在那里）。热评是各国人混着写的，所以一条条分出是哪国话，
    先给这群观众那种话写的；每种话各占多少也给出来（这群观众的话一条都没有，本身就是个信号）。"""
    import subprocess
    from 取音频 import 打分, 作者写法
    观众 = _观众名(观众)
    出 = {"搜的": f"{叫法 or 曲名} {作者}".strip()}
    if 观众 not in 维基语言:
        出["提醒"] = 分不出提示

    def 调用(参数, 超时):
        time.sleep(0.7)
        return subprocess.run(["yt-dlp", "--ignore-config", "--retries", "0", "--extractor-retries", "0",
                               "--sleep-requests", "0.7", *参数], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=超时)

    try:
        r = 调用([f"ytsearch8:{出['搜的']}", "--flat-playlist", "--dump-single-json", "--abort-on-error"], 240)
        if r.returncode or _被拦(r.stderr) or re.search(r"incomplete data|unable to download|ERROR:", r.stderr, re.I):
            raise ValueError("YouTube 搜索失败 " + r.stderr.strip()[-200:])
        cs = []
        for d in _列表(json.loads(r.stdout), "entries"):
            if not d.get("title") or not (d.get("id") or d.get("webpage_url") or d.get("url")):
                raise ValueError("YouTube 候选缺少标题或链接")
            分, 因 = 打分(d, 叫法 or 曲名, 作者写法(作者), [], ())
            cs.append({"分": 分, "标题": d.get("title"), "频道": d.get("channel") or d.get("uploader"), "时长": d.get("duration"), "播放": d.get("view_count"),
                       "链接": d.get("webpage_url") or d.get("url") or ("https://www.youtube.com/watch?v=" + d.get("id", ""))})
        if not cs: 出["没有"] = "YouTube 搜不到"; return 出
        cs.sort(key=lambda x: -x["分"])
        出["搜到的前几条"] = [{"标题": c["标题"], "频道": c["频道"], "播放": c["播放"], "秒": c["时长"], "像不像": c["分"]} for c in cs[:6]]
        像 = [c for c in cs if c["分"] >= max(4, cs[0]["分"] - 3)] or cs[:1]
        评 = []
        for c in sorted(像, key=lambda x: -(x["播放"] or 0))[:3]:   # 播放最多的那条；它关了评论（官方音轨频道常这样）就换下一条
            出["取的是"] = f"{c['标题']} — {c['频道']}（播放 {c['播放']}，{c['时长']} 秒）"
            出["对上了吗"] = "标题作者都像" if c["分"] >= 9 else "不太像，自己看是不是同一首"
            出["播放"] = max(出.get("播放") or 0, c["播放"] or 0); 出["链接"] = c["链接"]
            r = 调用(["--skip-download", "--write-comments", "--extractor-args",
                    "youtube:max_comments=80,80,0,0;comment_sort=top", "-J", c["链接"]], 400)
            if _被拦(r.stderr):
                出["热评没取成"] = "YouTube 拒绝请求，本次停读：" + r.stderr.strip()[-200:]
                return 出
            if r.returncode or re.search(r"incomplete data|unable to download|ERROR:", r.stderr, re.I):
                出["热评没取成"] = r.stderr.strip()[-200:] or f"yt-dlp 退出码 {r.returncode}"
                continue
            详情 = json.loads(r.stdout)
            if re.search(r"comments (?:are |have been )?(?:disabled|turned off)", r.stderr, re.I): continue
            if 详情.get("comment_count") == 0 and 详情.get("comments") is None: continue
            评 = sorted(_列表(详情, "comments"), key=lambda x: -(x.get("like_count") or 0))
            if not 评 and (详情.get("comment_count") or 0) > 0:
                出["热评没取成"] = "视频有评论，未读到评论列表里的内容"
                continue
            if 评:
                出.pop("热评没取成", None)
                break
        if "热评没取成" in 出: return 出
        if not 评: 出["热评没有"] = "像这首歌的前几条视频都关了评论或没人评，换个叫法再读（--重读 加 --叫法）"; return 出
        话 = [{"赞": x.get("like_count"), "哪国话": 哪国话(x["text"]), "话": (x.get("text") or "").replace("\n", " ")[:260]} for x in 评]
        数 = {}
        for x in 话: 数[x["哪国话"]] = 数.get(x["哪国话"], 0) + 1
        出["读了几条"] = len(话); 出["各种话各几条"] = dict(sorted(数.items(), key=lambda kv: -kv[1]))
        出["热评"] = [x for x in 话 if x["哪国话"] == 观众][:热评条数]
        出["别的话写的热评"] = [x for x in 话 if x["哪国话"] != 观众][:6 if 出["热评"] else 热评条数]
        if not 出["热评"] and 观众 in 维基语言: 出["提醒"] = f"点赞最多的 {len(话)} 条里没有一条是{观众}写的：这条视频下面聚的不是这群观众。换成他们那边的叫法再搜（--叫法），或者照\"没有这群观众的热评\"写。"
    except Exception as x:
        出["没取成"] = f"{type(x).__name__}: {x}（不是歌的问题，过一会儿重试）"
    return 出


来源号 = {"网易云": "netease", "B站": "bilibili", "YouTube": "youtube", "维基": "wikipedia", "Melon": "melon", "ニコニコ大百科": "niconico", "梗百科": "knowyourmeme"}
没开提示 = '这个来源默认关着（原因见 README「各平台条款」）。要用，在配置文件的 "sources" 里加上 "{0}"；用不用由你自己判断、自己负责。'


def 自报():
    """给允许程序读取的平台（维基、歌词库）看的身份：程序名、版本、用的人留的联系方式。"""
    联系 = 配置("联系方式")
    return f"bgm-director/0.11 (https://github.com/millennialdreamer/bgm-director{'; ' + 联系 if 联系 else ''}) python-urllib"


def _维基读(语言, 参, 址=None):
    ua = 自报()   # 维基要自报是什么程序、怎么联系到用的人；冒充浏览器会被 429
    url = 址 or (f"https://{语言}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({**参, "format": "json"}))
    time.sleep(1)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=40) as r:
        正文 = r.read().decode("utf-8", "replace")
    _查验证页(正文)
    if 正文.lstrip().startswith("<"): raise ValueError("维基接口返回网页，本次停读")
    数据 = json.loads(正文)
    if "error" in 数据 or "errors" in 数据: raise ValueError(f"维基接口报错：{数据.get('error', 数据.get('errors'))}")
    return 数据


def 浏览量(语言, 条目):
    """这种语言的维基上，这个条目最近 12 个整月被人翻了多少次（只算人，不算爬虫）。＝说这种话的人里有多少在查它，能分观众。"""
    今 = time.localtime(); 末年, 末月 = (今.tm_year, 今.tm_mon - 1) if 今.tm_mon > 1 else (今.tm_year - 1, 12)
    d = _维基读(语言, {}, f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{语言}.wikipedia/all-access/user/"
               f"{urllib.parse.quote(条目.replace(' ', '_'), safe='')}/monthly/{末年 - 1}{末月:02d}0100/{末年}{末月:02d}2800")
    月份 = _列表(d, "items")
    if not 月份: raise ValueError("浏览量接口缺少月份记录")
    return sum(x["views"] for x in 月份[-12:])


@_来源
def 维基(曲名, 作者="", 语言="en"):
    """这首歌在那种语言的维基百科上：
    - 开头一段，加上讲"在影视、流行文化里怎么被用"的那几节（古典曲、影视主题曲、梗曲靠这个）
    - 近 12 个月浏览量（说这种话的人里有多少在查它——能分观众的数；这种语言没有条目也是个信号）
    - 英文条目里的各国销量认证、各国榜单最高位（哪国卖得动、上过榜——能分国家的硬数），多少种语言有条目"""
    出 = {"语言": 语言, "搜的": f"{曲名} {作者}".strip()}
    try:
        for 搜词 in dict.fromkeys([出["搜的"], 曲名]):
            搜索 = _维基读(语言, {"action": "query", "list": "search", "srsearch": 搜词, "srlimit": 4})
            中 = _列表(搜索["query"], "search")
            if 中: break
        if not 中: 出["没有"] = f"{语言} 维基搜不到这首歌：说这种话的人没给它写条目"; return 出
        出["搜到的条目"] = [x["title"] for x in 中]
        页 = sorted(中, key=lambda x: 0 if 归(曲名) in 归(x["title"]) or 归(x["title"]) in 归(曲名) else 1)[0]["title"]
        面 = list(_维基读(语言, {"action": "query", "prop": "extracts|langlinks", "explaintext": 1, "titles": 页, "lllimit": 500})["query"]["pages"].values())[0]
        if "missing" in 面: 出["没有"] = f"{语言} 维基没有这个条目"; return 出
        段 = re.split(r"\n==+\s*(.+?)\s*==+\n", 面["extract"])
        出["取的是"] = 页; 出["开头"] = 段[0].strip()[:700]
        if not (归(曲名) in 归(页) or 归(re.sub(r"[（(].*?[）)]", "", 页)) in 归(曲名)):
            出["提醒"] = "搜到的条目名字不像这首歌本身（可能是歌手、专辑的条目，或这种语言没有这首歌的条目）：下面的浏览量不能当这首歌的。"
        出["怎么被用"] = [{"节": 段[i], "话": 段[i + 1].strip().replace("\n", " ")[:900]} for i in range(1, len(段) - 1, 2)
                      if any(k in 段[i].lower() for k in 用法节) and 段[i + 1].strip()][:4]
        链 = {x["lang"]: x["*"] for x in 面.get("langlinks", [])}
        出["多少种语言有条目"] = len(链) + 1
        try: 出["近12个月浏览量"] = 浏览量(语言, 页)
        except Exception as x:
            出["浏览量没取成"] = str(x)[:80]
            if _被拦(str(x)) or "本次停读" in str(x): return 出
        英 = 页 if 语言 == "en" else 链.get("en")
        if 英:
            try:
                if 语言 != "en": 出["英文维基近12个月浏览量"] = 浏览量("en", 英)
                w = _维基读("en", {"action": "parse", "page": 英, "prop": "wikitext", "redirects": 1})["parse"]["wikitext"]["*"]
                证 = []
                for x in re.findall(r"\{\{[Cc]ertification Table Entry\|([^}]*)\}\}", w):
                    d = dict(p.split("=", 1) for p in x.split("|") if "=" in p)
                    if d.get("region"): 证.append(f"{d['region'].strip()} {(d.get('number') or '').strip()}×{(d.get('award') or '').strip()}".replace(" ×", " "))
                出["各国销量认证"] = 证
                出["各国榜单最高位"] = [f"{a.strip()} 第{b}" for a, b in re.findall(r"\{\{[Ss]ingle chart\|([^|}]+)\|(\d+)", w)][:30]
            except Exception as x: 出["认证榜单没取成"] = str(x)[:80]
    except Exception as x:
        出["没取成"] = f"{type(x).__name__}: {str(x)[:160]}"
    return 出


def _净(h):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S); return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).replace("&quot;", '"').replace("&amp;", "&")


def _读页(url, ref=None):
    time.sleep(1)
    with 开.open(urllib.request.Request(url, headers={"User-Agent": UA, **({"Referer": ref} if ref else {})}), timeout=40) as r:
        正文 = r.read().decode("utf-8", "replace")
    _查验证页(正文)
    return 正文


@_来源
def Melon(曲名, 作者="", 热评条数=15):
    """韩国观众：Melon（韩国最大的音乐平台）这首歌下面的留言，按点赞排＝韩国听众自己说想起什么；留言总数＝有多少人来说过话。不登录读得到。
    韩文维基没人用，韩国观众主要靠这个。搜的时候歌名歌手写韩文。"""
    出 = {"搜的": f"{曲名} {作者}".strip()}
    try:
        b = _读页("https://www.melon.com/search/song/index.htm?" + urllib.parse.urlencode({"q": 出["搜的"]}), "https://www.melon.com/")
        ids = list(dict.fromkeys(re.findall(r"goSongDetail\('(\d+)'\)", b)))
        if not ids:
            if not re.search(r"검색\s*결과가\s*없습니다", _净(b)): raise ValueError("Melon 搜索页缺少结果标记")
            出["没有"] = "Melon 搜不到"; return 出
        d = _读页("https://www.melon.com/song/detail.htm?songId=" + ids[0], "https://www.melon.com/")
        名 = re.search(r'<div class="song_name">(.*?)</div>', d, re.S); 手 = re.search(r'class="artist_name"[^>]*>\s*<span[^>]*>(.*?)</span>', d, re.S)
        if not 名 or not 手: raise ValueError("Melon 详情页缺少歌名或歌手")
        出["取的是"] = f"{_净(名.group(1)).replace('곡명', '').strip()} — {_净(手.group(1))}（songId {ids[0]}）"
        回应 = json.loads(_读页("https://cmt.melon.com/cmt/api/api_loadPgn.json?" + urllib.parse.urlencode(
            {"chnlSeq": "103", "contsRefValue": ids[0], "pageNo": "1", "pageSize": str(热评条数 + 5), "sortType": "1"}), "https://www.melon.com/song/detail.htm?songId=" + ids[0]))
        状态码 = 回应.get("status", {})
        if isinstance(状态码, dict): 状态码 = 状态码.get("code", 200)
        if "error" in 回应 or any(码 not in (0, 200, "0", "200") for 码 in (状态码, 回应.get("code", 200))):
            raise ValueError(f"Melon 接口报错 {状态码} {回应.get('code', '')} {回应.get('error', '')}")
        c = 回应["result"]
        出["留言总数"] = c["pageInfo"]["totalCnt"]
        出["热评"] = [{"赞": x.get("cmtInfo", {}).get("recmCnt"), "日期": x.get("cmtInfo", {}).get("dsplyDate"),
                     "话": _净(x["cmtInfo"]["cmtCont"])[:260]} for x in _列表(c, "cmtList")[:热评条数]]
    except Exception as x:
        出["没取成"] = f"{type(x).__name__}: {str(x)[:160]}"
    return 出


@_来源
def ニコ百科(名):
    """日本观众：ニコニコ大百科（日本网民写的词条，讲一个东西在日本网上是什么梗、怎么被用）。外国歌在日本怎么被用也常有（《Yakety Sax》有词条）。"""
    出 = {"搜的": 名}
    try:
        b = _读页("https://dic.nicovideo.jp/a/" + urllib.parse.quote(名))
        if re.search(r"(?:まだ記事が作成されていません|この記事は存在しません)", _净(b)):
            出["没有"] = "ニコニコ大百科没有这个词条"; return 出
        正文 = re.search(r"""<[^>]+\bid=["']article["'][^>]*>(.*?)(?:<[^>]+\bid=["']bbs["']|$)""", b, re.S)
        if not 正文 or not (x := _净(正文[1]).strip()): raise ValueError("ニコニコ大百科缺少词条正文标记")
        n = x.find("掲示板 "); k = n + 4 if 0 < n < 4000 else max(x.find("とは、") - 30, 0)   # 正文在页内目录（…関連項目 掲示板）后面，前面是广告
        出["取的是"] = _净(re.search(r"<title>(.*?)</title>", b, re.S).group(1))[:80]; 出["话"] = x[k:k + 1100].strip()
    except urllib.error.HTTPError as e:
        出["没有" if e.code == 404 else "没取成"] = "ニコニコ大百科没有这个词条" if e.code == 404 else f"HTTP {e.code}"
    except Exception as x:
        出["没取成"] = f"{type(x).__name__}: {str(x)[:160]}"
    return 出


@_来源
def 梗百科(曲名):
    """英文观众：Know Your Meme（英文网上的梗百科）有没有这首歌的条目、怎么写它被拿来干什么。没有条目＝它在英文网上不算一个梗（不等于没人认得）。"""
    出 = {"搜的": 曲名}
    try:
        b = _读页("https://knowyourmeme.com/search?" + urllib.parse.urlencode({"context": "entries", "sort": "relevance", "q": 曲名}))
        链 = list(dict.fromkeys(m for m in re.findall(r'href="(/memes/[^"/]+)"', b)))
        中 = [m for m in 链 if 归(曲名) in 归(m.split("/")[-1])]
        if not 中:
            if not re.search(r"(?i)\bno (?:search )?results (?:were )?found\b", _净(b)):
                if not 链 or not re.search(r"(?i)search results", _净(b)):
                    raise ValueError("Know Your Meme 搜索页缺少结果标记")
            出["没有"] = "Know Your Meme 没有名字对得上的条目"; return 出
        e = _读页("https://knowyourmeme.com" + 中[0]); x = _净(e)
        出["取的是"] = _净(re.search(r"<title>(.*?)</title>", e, re.S).group(1))[:90]
        k = x.find("About")
        if k < 0: raise ValueError("Know Your Meme 详情页缺少 About 标记")
        出["话"] = x[k:k + 1200].strip()
    except Exception as x:
        出["没取成"] = f"{type(x).__name__}: {str(x)[:160]}"
    return 出


# 浏览量怎么看：只能和同一种语言里的别的歌比，不同语言之间不能比（英文维基的人多得多）。
# 下面是 2026-11-30 量的参照（近 12 个月），"认得的""小众的"两堆是整理的人自己挑的几十首，不是谁验过的门槛，只当一把粗尺子。
浏览量参照 = {
    "en": "英文维基参照：公认认得的 11 首（Bohemian Rhapsody、Sweet Caroline、Eye of the Tiger…）15 万–64 万；耳朵认得但叫不出名的器乐主题（Yakety Sax、碟中谍主题、洛奇主题）5 万–6 万；小众的 0.3 万–0.8 万。",
    "ja": "日文维基参照：公认认得的 10 首（上を向いて歩こう、残酷な天使のテーゼ、ルパン三世のテーマ…）4.4 万–12.4 万；在日本也有名的外国歌（Seven Nation Army、Sweet Caroline）1.5 万上下。",
    "es": "西班牙文维基参照：公认认得的 5 首（Despacito、Bésame mucho、La bamba…）1.9 万–5.2 万；Sweet Caroline 1.6 万；Yakety Sax 0.2 万。",
    "ko": "韩文维基没什么人用（강남스타일 一年才 5400 次、아리랑 1.8 万），这个数在韩文里分不出认得不认得，别用它下结论。",
}


地区写法 = {
    "美国": ("United States", "United States of America", "USA", "US", "RIAA"),
    "英国": ("United Kingdom", "UK", "Britain", "BPI", "Official Charts"),
    "日本": ("Japan", "Oricon", "RIAJ"), "德国": ("Germany", "GfK", "BVMI"),
    "巴西": ("Brazil", "Brasil", "Pro-Música Brasil"), "墨西哥": ("Mexico", "México", "AMPROFON"),
    "印度": ("India", "IMI"), "加拿大": ("Canada", "Canadian", "Music Canada"),
    "澳大利亚": ("Australia", "ARIA"), "新西兰": ("New Zealand", "RMNZ"),
    "法国": ("France", "SNEP"), "意大利": ("Italy", "FIMI"), "西班牙": ("Spain", "PROMUSICAE"),
    "葡萄牙": ("Portugal", "AFP"), "荷兰": ("Netherlands", "Dutch", "NVPI"),
    "比利时": ("Belgium", "Ultratop"), "瑞士": ("Switzerland", "Swiss", "IFPI Schweiz"),
    "奥地利": ("Austria", "Ö3"), "瑞典": ("Sweden", "Sverigetopplistan"),
    "挪威": ("Norway", "VG-lista"), "丹麦": ("Denmark", "Hitlisten"),
    "芬兰": ("Finland",), "爱尔兰": ("Ireland", "Irish", "IRMA"),
    "韩国": ("South Korea", "Gaon", "Circle Chart"), "中国": ("China",), "阿根廷": ("Argentina", "CAPIF"),
}


def _地区记录(维基结果, 地区):
    地区 = 地区.strip().casefold()
    国家 = next((名 for 名, 词 in 地区写法.items() if 地区 in (名, *(项.casefold() for 项 in 词))), 地区)

    def 行属哪国(行):
        # 模板名既有 UKindie、USdance 这样的简称，也有 Billboard Canadian Hot 100。
        文 = re.sub(r"([a-z])([A-Z])", r"\1 \2", 行)
        if re.search(r"billboard\s*(?:global|euro)", 文, re.I): return ""
        模板名 = re.sub(r"^billboard[ _-]*", "", 行.casefold())
        for 名, 词 in 地区写法.items():
            if any(re.search(r"(?<![a-z])" + re.escape(项) + r"(?![a-z])", 文, re.I) for 项 in (名, *词)): return 名
            if any(模板名.startswith(项.casefold()) for 项 in 词 if len(项) > 2): return 名
        if 行.startswith("UK"): return "英国"
        if 行.startswith("US"): return "美国"
        if re.search(r"Billboard", 文, re.I): return "美国"
        if 地区 and re.search(r"(?<!\w)" + re.escape(地区) + r"(?!\w)", 文.casefold()): return 地区
        return ""

    结果 = {键: [行 for 行 in 维基结果.get(键, []) if 行属哪国(行) == 国家] for 键 in ("各国销量认证", "各国榜单最高位")}
    if not any(结果.values()): 结果["提示"] = "这个地区没有认证和榜单记录（不等于没人认得）"
    return 结果


def _旧名前缀(曲名, 作者, 观众):
    名 = f"{归(曲名)}__{归(作者)}" + ("" if 观众 == "中文" else f"__{观众}")
    return re.sub(r"[/\\:*?<>|]+", "", 名)[:120]


def 读过路(曲名, 作者="", 观众="中文"):
    观众 = _观众名(观众)
    身份 = json.dumps([曲名, 作者, 观众], ensure_ascii=False, separators=(",", ":"))
    摘要 = hashlib.sha256(身份.encode("utf-8")).hexdigest()[:8]
    前缀 = re.sub(r'[\x00-\x1f"]', "", _旧名前缀(曲名, 作者, 观众))[:48]
    return Path(要目录("反应缓存")) / f"{前缀}_{摘要}.json"


def _读缓存(路, 曲名, 作者, 观众):
    旧名 = _旧名前缀(曲名, 作者, 观众) + ".json"
    候选 = [路]
    if len(旧名.encode("utf-8")) <= 255 and "\0" not in 旧名:
        候选.append(路.with_name(旧名))
    for 文件 in 候选:
        try:
            记录 = json.loads(文件.read_text("utf-8"))
            if not isinstance(记录, dict): raise ValueError("缓存不是对象")
        except FileNotFoundError:
            continue
        except (UnicodeError, ValueError):
            os.replace(文件, 文件.with_suffix(文件.suffix + ".坏"))
            continue
        if (记录.get("曲名", 曲名), 记录.get("作者", 作者), _观众名(记录.get("观众", 观众))) == (曲名, 作者, 观众):
            return 文件, 记录
    return 路, {}


def _写缓存(路, 记录):
    临时路 = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=路.parent, delete=False) as 文件:
            临时路 = 文件.name
            json.dump(记录, 文件, ensure_ascii=False, indent=1)
        os.replace(临时路, 路)
    finally:
        if 临时路: Path(临时路).unlink(missing_ok=True)


@contextmanager
def _缓存锁(路):
    """同一首歌、同一观众串行补读，避免后写入的进程抹去另一个进程取得的来源。"""
    锁目录 = 路.parent / ".锁"
    锁目录.mkdir(exist_ok=True)
    with (锁目录 / 路.stem).open("a+b") as 文件:
        if os.name == "nt":
            import errno, msvcrt
            文件.seek(0)
            while True:
                try:
                    msvcrt.locking(文件.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as 错:
                    if 错.errno != errno.EACCES: raise
                    time.sleep(0.5)
        else:
            import fcntl
            fcntl.flock(文件, fcntl.LOCK_EX)
        yield  # 关闭文件时，操作系统会释放锁。


def _已过期(旧, 天数):
    try:
        采集 = datetime.fromisoformat(旧["采集时间"]).timestamp()  # 兼容旧版的本地年月日时分
        return 旧.get("过期") or time.time() - 采集 > 天数 * 86400
    except (KeyError, TypeError, ValueError, OverflowError):
        return True


def 取反应(曲名, 作者="", 叫法="", 重读=False, 观众="中文", *, 地区=""):
    """按观众选来源。各来源独立复用、补读和过期；地区只筛选已有的维基记录。"""
    观众 = _观众名(观众)
    路 = 读过路(曲名, 作者, 观众)
    with _缓存锁(路):
        return _读各来源(路, 曲名, 作者, 叫法, 重读, 观众, 地区)


def _读各来源(路, 曲名, 作者, 叫法, 重读, 观众, 地区):
    原路, 旧记录 = _读缓存(路, 曲名, 作者, 观众)
    天数 = 配置("反应过期天")
    if 旧记录 and not 重读: 叫法 = 旧记录.get("叫法", 叫法)
    名 = 叫法 or 曲名
    基本 = {"曲名": 曲名, "作者": 作者, "叫法": 叫法, "观众": 观众, "采集时间": 旧记录.get("采集时间")}
    返回, 缓存 = 基本.copy(), 基本.copy()
    补读过 = False
    停读原因 = ""

    def 取一份(旧, 读取, *参数):
        nonlocal 补读过, 停读原因
        if not isinstance(旧, dict): 旧 = None
        if 旧:
            旧 = {**旧, "状态": 旧.get("状态", _状态(旧)), "采集时间": 旧.get("采集时间", 旧记录.get("采集时间"))}
            if 旧["状态"] not in ("读到", "没有"): 旧 = None
        if 旧 and not 重读 and not _已过期(旧, 天数): return 旧
        if not 来源开着(当前号): return 旧 or {"状态": "没开", "没开": 没开提示.format(当前号)}
        补读过 = True
        if 读取 is B站 and 停读原因:
            新 = {"搜的": 参数[0], "没取成": 停读原因}
        else:
            新 = 读取(*参数)
        新.setdefault("状态", _状态(新))
        新.setdefault("采集时间", _时间())
        if 新["状态"] == "没取成":
            原因 = next((str(值) for 键, 值 in 新.items() if 键.endswith("没取成")), "本次请求失败")
            if 读取 is B站 and (_被拦(原因) or "本次停读" in 原因): 停读原因 = "B 站本次停读：" + 原因
            if 旧: return {**旧, "过期": True, "重读失败原因": 原因}
        return 新

    def 记(项):
        return {键: 值 for 键, 值 in 项.items() if 键 != "重读失败原因"}

    if 观众 == "中文":
        来源 = [("网易云", 网易云, (曲名, 作者, 叫法))]
        # 网易云没开（公开版的默认）时，中文观众至少还有中文维基这一份条款许可的来源；网易云开着就照旧，不多读
        if not 来源开着("netease") and 来源开着("wikipedia"): 来源.append(("维基", 维基, (名, 作者, "zh")))
    else:
        来源 = [("YouTube", YouTube, (曲名, 作者, 叫法, 观众)), ("维基", 维基, (名, 作者, 维基语言.get(观众, 观众)))]
        if 观众 == "韩文": 来源.append(("Melon", Melon, (名, 作者)))
        if 观众 == "日文": 来源.append(("ニコニコ大百科", ニコ百科, (名,)))
        if 观众 == "英文": 来源.append(("梗百科", 梗百科, (曲名,)))
    for 键, 读取, 参数 in 来源:
        当前号 = 来源号[键]
        项 = 取一份(旧记录.get(键), 读取, *参数)
        if 键 == "YouTube" and 观众 not in 维基语言: 项["提醒"] = 分不出提示
        返回[键] = 项
        if 项["状态"] in ("读到", "没有"): 缓存[键] = 记(项)
    if 观众 == "中文":
        旧搜索 = {项.get("查询序号", 序): 项 for 序, 项 in enumerate(旧记录.get("B站", [])) if isinstance(项, dict)}
        返回["B站"] = []
        for 序, 词 in enumerate((f"{名} BGM", f"{名} {作者}".strip())):
            当前号 = "bilibili"
            项 = 取一份(旧搜索.get(序), B站, 词)
            项["查询序号"] = 序
            返回["B站"].append(项)
            if 项["状态"] in ("读到", "没有"): 缓存.setdefault("B站", []).append(记(项))

    if 补读过:
        返回["采集时间"] = 缓存["采集时间"] = time.strftime("%Y-%m-%d %H:%M")
    else:
        返回["读过的"] = True
    if 缓存.keys() - 基本.keys() and (补读过 or 原路 != 路):
        _写缓存(路, 缓存)
        if 原路 != 路: 原路.unlink(missing_ok=True)
    if 地区:
        返回["这个地区的认证和榜单"] = _地区记录(返回.get("维基", {}), 地区)
    return 返回


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("曲名", metavar="title"); ap.add_argument("歌手", nargs="?", default="", metavar="artist"); ap.add_argument("--aka", "--叫法", dest="叫法", default="", help=T("这群观众怎么叫这首歌（外号、译名）；搜的时候用它")); ap.add_argument("--out", "--出", dest="出", default="", help=T("把结果另存成一份 JSON"))
    ap.add_argument("--refresh", "--重读", dest="重读", action="store_true", help=T("读过也再上网读一次（上次取错了条目、换了叫法时用）"))
    ap.add_argument("--audience", "--观众", dest="观众", default=i18n.default_audience(), type=_观众名, help=T("这条片给谁看：中文／英文、日文、韩文…或语言代码（zh、en、ja、ko…）。不写时等于界面语言。读哪些平台看配置里开了哪些来源"))
    ap.add_argument("--region", "--地区", dest="地区", default="", help=T("从已有认证、榜单中单列这个地区的记录，可填中文或英文国名"))
    a = ap.parse_args()
    r = 取反应(a.曲名, a.歌手, a.叫法, a.重读, a.观众, 地区=a.地区)
    if a.出:
        with open(a.出, "w", encoding="utf-8") as 文件: i18n.dump(r, 文件, ensure_ascii=False, indent=1)
    print("读过的，没上网（" + r.get("采集时间", "") + " 读的）" if r.get("读过的") else "刚上网读的" + ("，已记下" if 读过路(a.曲名, a.歌手, a.观众).exists() else "，没读全、没记"))
    if a.地区:
        筛选 = r["这个地区的认证和榜单"]
        print(f"这个地区的认证和榜单（{a.地区}）")
        for 项, 值 in 筛选.items():
            if 值: print("  ", 项, "、".join(值) if isinstance(值, list) else 值)
    for 来源名 in ("网易云", "B站", "YouTube", "维基", "Melon", "ニコニコ大百科", "梗百科"):
        if 来源名 not in r: continue
        for 项 in r[来源名] if 来源名 == "B站" else [r[来源名]]:
            if 项.get("过期"): print(f"⚠ {来源名} 重读失败，沿用 {项['采集时间']} 的过期记录。", 项.get("重读失败原因", ""))
            elif 项["状态"] == "没取成": print(f"{来源名} 没取成，本次未缓存。", next((值 for 键, 值 in 项.items() if 键.endswith("没取成")), ""))
            elif 项["状态"] == "没开": print(f"{来源名} 没开。", 项["没开"])
    if "YouTube" in r:
        y = r["YouTube"]; w = r["维基"]
        print("YouTube：", y.get("取的是") or y.get("没有") or y.get("没取成") or ("没开" if y.get("状态") == "没开" else None), "｜", y.get("对上了吗", ""), y.get("热评没取成", ""), y.get("热评没有", ""))
        if y.get("各种话各几条"): print(f"  点赞最多的 {y.get('读了几条')} 条里各种话各几条：", y["各种话各几条"])
        if y.get("提醒"): print("  ⚠", y["提醒"])
        for c in y.get("热评", []): print(f"  {str(c['赞']):>7} 赞  {c['话'][:130]}")
        for c in y.get("别的话写的热评", [])[:5]: print(f"  （{c['哪国话']}）{str(c['赞']):>5} 赞  {c['话'][:110]}")
        print(f"维基（{w.get('语言')}）：", w.get("取的是") or w.get("没有") or w.get("没取成") or ("没开" if w.get("状态") == "没开" else None), "｜搜到", w.get("搜到的条目", ""))
        print("  近 12 个月浏览量：", w.get("近12个月浏览量", w.get("浏览量没取成")), "｜英文维基：", w.get("英文维基近12个月浏览量", "—"), "｜多少种语言有条目：", w.get("多少种语言有条目"))
        if w.get("提醒"): print("  ⚠", w["提醒"])
        print("  ", 浏览量参照.get(w.get("语言"), "这种语言没有量过参照：浏览量只能拿同一种语言里你确定大家都认得的两三首歌现量一下来比（python 取反应.py 那首歌 --观众 同一种）。"))
        if w.get("各国销量认证"): print("  各国销量认证：", "、".join(w["各国销量认证"]))
        if w.get("各国榜单最高位"): print("  各国榜单最高位：", "、".join(w["各国榜单最高位"][:16]))
        if w.get("开头"): print("  开头：", w["开头"][:300])
        for s in w.get("怎么被用", []): print(f"  〔{s['节']}〕{s['话'][:300]}")
        for 键 in ("Melon", "ニコニコ大百科", "梗百科"):
            if 键 not in r: continue
            m = r[键]; print(f"{键}：", m.get("取的是") or m.get("没有") or m.get("没取成") or ("没开" if m.get("状态") == "没开" else None), ("｜留言 " + str(m.get("留言总数"))) if "留言总数" in m else "")
            for c in m.get("热评", []): print(f"  {str(c['赞']):>6} 赞 {c.get('日期', '')}  {c['话'][:120]}")
            if m.get("话"): print("  ", m["话"][:500])
        sys.exit(0)
    n = r["网易云"]
    print("网易云：", n.get("取的是") or n.get("没有") or n.get("没取成") or ("没开" if n.get("状态") == "没开" else None), "｜", n.get("对上了吗", ""), "｜评论", n.get("评论总数"))
    if ("取的是" in n or "热评" in n or "对上了吗" in n) and n.get("对上了吗") != "歌名歌手都对上":
        print("⚠ 程序比字面，歌名歌手没全对上（译名、原文名不同也会这样）：先看上面「取的是」那一行是不是你要的那首。是，就照常用；不是，这份热评别当证据，换 --叫法 加 --重读。")
    for c in n.get("热评", []): print(f"  {str(c['赞']):>7} 赞  {c['话'][:110]}")
    if "维基" in r:
        w = r["维基"]
        print(f"维基（{w.get('语言')}）：", w.get("取的是") or w.get("没有") or w.get("没取成") or ("没开" if w.get("状态") == "没开" else None), "｜搜到", w.get("搜到的条目", ""))
        print("  近 12 个月浏览量：", w.get("近12个月浏览量", w.get("浏览量没取成")), "｜多少种语言有条目：", w.get("多少种语言有条目"))
        if w.get("开头"): print("  开头：", w["开头"][:300])
    for b in r["B站"]:
        print("B 站搜：", b.get("搜的", ""), b.get("没取成", "") or ("没开" if b.get("状态") == "没开" else ""))
        for v in b.get("结果", [])[:8]: print(f"  {str(v['播放']):>8} 播放 {v['日期']}  {v['标题'][:60]}")
