"""本机配置：凡是"每台机器不一样"的东西（缓存放哪、模型在哪、许不许下载、读哪些平台、界面语言）都从这里拿，程序里不写死任何人的路径。

读的顺序：环境变量 > 配置文件 > 默认值。
配置文件：~/.config/bgm-director/config.json（想换位置就设环境变量 BGM_DIRECTOR_CONFIG）。没有这个文件也能跑，全用默认值。
键写英文、写中文旧名都认。

  键（英文／中文旧名）               环境变量               默认值                              是什么
  "audio_cache"／"音频缓存"          BGM_CACHE_DIR         ~/.cache/bgm-director/audio        取回来的歌放哪
  "reaction_cache"／"反应缓存"       BGM_REACTION_DIR      ~/.cache/bgm-director/reactions    读过的歌（各平台评论）记哪。不要放进技能目录、不要进仓库
  "model_dir"／"模型目录"            BGM_PANNS_DIR         ~/panns_data                       PANNs 的标签表和权重（认说话、认歌声用）
  "allow_download"／"允许下载"       BGM_ALLOW_DOWNLOAD    false                              取音频.py 许不许真的把歌下载下来（另外还要开着 youtube 这个来源）
  "reaction_ttl_days"／"反应过期天"  BGM_REACTION_TTL_DAYS 180                                读过的歌超过多少天要重读
  "sources"／"来源"                  BGM_SOURCES           ["wikipedia"]                      许程序去读哪些平台。默认只开条款许可程序读取的维基百科；
                                                                                             其余（netease bilibili youtube melon niconico knowyourmeme）
                                                                                             的条款不许或没说清，要用的人自己加上、自己负责。"all"＝全开
  "contact"／"联系方式"              BGM_CONTACT           空                                 你的联系方式（邮箱或网址），写进发给维基和歌词库的自报身份里——它们的规矩要求这样
  "lang"／"语言"                     BGM_LANG              en                                 界面语言：en／zh／ja（i18n.py 读它）

例（~/.config/bgm-director/config.json）：
  {"audio_cache": "/Volumes/某块盘/bgm/audio", "lang": "zh", "contact": "you@example.org"}
"""
import os, json
from i18n import tprint as print

_默认 = {"音频缓存": "~/.cache/bgm-director/audio", "反应缓存": "~/.cache/bgm-director/reactions",
       "模型目录": "~/panns_data", "允许下载": False, "反应过期天": 180, "来源": ["wikipedia"], "联系方式": ""}
_环境 = {"音频缓存": "BGM_CACHE_DIR", "反应缓存": "BGM_REACTION_DIR", "模型目录": "BGM_PANNS_DIR",
       "允许下载": "BGM_ALLOW_DOWNLOAD", "反应过期天": "BGM_REACTION_TTL_DAYS", "来源": "BGM_SOURCES", "联系方式": "BGM_CONTACT"}
_英文键 = {"audio_cache": "音频缓存", "reaction_cache": "反应缓存", "model_dir": "模型目录", "allow_download": "允许下载",
        "reaction_ttl_days": "反应过期天", "sources": "来源", "contact": "联系方式"}
全部来源 = ["wikipedia", "netease", "bilibili", "youtube", "melon", "niconico", "knowyourmeme"]
配置文件 = os.path.expanduser(os.environ.get("BGM_DIRECTOR_CONFIG", "~/.config/bgm-director/config.json"))


def _读文件():
    try:
        with open(配置文件, encoding="utf-8") as f:
            d = json.load(f)
        return {_英文键.get(k, k): v for k, v in d.items()} if isinstance(d, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as x:
        raise SystemExit(f"配置文件读不了（{配置文件}）：{type(x).__name__}: {x}。改好它，或者先挪开。")


def 配置(键):
    """拿一项配置。路径类的会展开 ~；"允许下载"回真假；"反应过期天"回数字；"来源"回一串小写的平台名。"""
    键 = _英文键.get(键, 键)
    if 键 not in _默认: raise KeyError(键)
    值 = os.environ.get(_环境[键])
    if 值 is None and 键 == "音频缓存": 值 = os.environ.get("配乐缓存")   # 老名字，照旧认
    if 值 is None: 值 = _读文件().get(键, _默认[键])
    if 键 == "允许下载": return 值 if isinstance(值, bool) else str(值).strip().lower() in ("1", "true", "yes", "是", "真")
    if 键 == "反应过期天": return float(值)
    if 键 == "来源":
        项 = [str(x).strip().lower() for x in (值 if isinstance(值, (list, tuple)) else str(值).replace("，", ",").split(",")) if str(x).strip()]
        return list(全部来源) if "all" in 项 or "全部" in 项 else 项
    if 键 == "联系方式": return str(值).strip()
    return os.path.expanduser(str(值))


def 来源开着(名):
    """这个平台许不许程序去读（用的人在配置里定）。"""
    return 名 in 配置("来源")


def 要目录(键):
    """拿一个目录并保证它在、能写；不在又建不出来（比如外接盘没插）就照实报，不偷偷换地方。"""
    路 = 配置(键)
    try:
        os.makedirs(路, exist_ok=True)
    except Exception as x:
        raise SystemExit(f"{键}（{路}）建不出来：{type(x).__name__}: {x}。外接盘没插就插上，或在 {配置文件} 里换个地方。")
    if not os.access(路, os.W_OK): raise SystemExit(f"{键}（{路}）写不进去。在 {配置文件} 里换个地方。")
    return 路


if __name__ == "__main__":
    import i18n
    print("配置文件：", 配置文件, "（有）" if os.path.exists(配置文件) else "（没有，全用默认值）")
    for k in _默认: print(f"  {k}：{配置(k)}")
    print(f"  语言：{i18n.lang()}")
