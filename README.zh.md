[English](README.md) | 中文 | [日本語](README.ja.md)

# bgm-director

给 AI 编程助手（Claude Code 等）用的配乐技能：读片子，定出该配什么样的音乐，从**现成的**音乐里选一首，铺上去、定好音量，交回一条能直接播的试听片。

不生成音乐，也不让人先从歌单里挑。它由判断规矩（`zh/SKILL.zh.md`）、参考笔记和量测小工具组成。

英文是主界面；界面语言可选英文、中文、日文。程序内部仍用中文算，没收进 `tools/i18n_catalog.json` 的句子会原样输出中文。中文脚本名、参数名和 JSON 旧字段照旧能用；英文入口也能用：`python tools/bgm.py lay cue_sheet.json` 和 `python tools/铺片.py 编排单.json` 是同一套程序。

## 照实说

- 规矩是一个作者从几十条试听片里写出来的。有人听过并给过话的不到十条；多数数字只在一两条片上试过，文中标了"起步值"。
- AI 听不到声音。工具只量硬伤，例如台词被音乐盖住、音量忽高忽低、响度不合适；搭不搭要人听。
- 没试过：干净机器从零安装、Windows、Linux、长片、中文以外语言的口播。
- "这群观众认不认得这首歌"主要在中文观众上用过。英文、日文、韩文、西班牙文只试到能读回数据，还没拿它们配过一条试听片。

## 两件事要你自己管

1. **有没有权用这首歌。** 技能从现成的音乐里选歌，多数录音有版权。铺进片子发布，可能被消音、下架或遭到权利主张。默认自己提供有权使用的音频文件，把路径写进编排单的 `"歌"`。`取音频.py` 走 YouTube，默认关着；要搜先在 `sources`（中文旧名"来源"）里加 `youtube`，要下载还得另外设置 `allow_download: true`，或这一次加 `--确认有权使用`。就算对这首歌有权利，从 YouTube 下载也要 YouTube 的许可。见 `LICENSE`。
2. **发布前有人听。** 出来的是试听片，不是成片。接进自动流程时，发布那一步要有人从头听完。

## 这里有什么

| 路径 | 是什么 |
|---|---|
| `zh/SKILL.zh.md` | 给助手的规矩：主次、契合向和流量向、三种片型、每条片的七步 |
| `zh/references/` | 方法论、三十多张声音世界卡、联想风险、质感词典、编排手法、按观众找认得的歌 |
| `tools/` | Python 小工具：量片子、查一首歌的观众反应、取音频、量歌、铺片、自查。见 `zh/tools/README.md` |
| `zh/templates/` | 口味档案、项目配置、用过清单的空模板 |
| `zh/更新办法.md` | 怎么定期更新这些笔记 |

你自己的口味档案、项目配置和记录放在 `local/`（不进仓库）。技能会先读它们；你的反馈能改你这份的起步值，不用改共用的规矩。

## 安装

```bash
git clone https://github.com/millennialdreamer/bgm-director ~/.claude/skills/bgm-director      # 或放在你的助手读取技能的地方
cd ~/.claude/skills/bgm-director
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
# 命令行还要能直接跑：ffmpeg、ffprobe（打开 `youtube` 来源才用得到 yt-dlp）
cd tools && for t in test_*.py; do python -B "$t"; done      # 离线自测
```

看当前配置：`python tools/bgm.py config`。然后让助手给一条视频配乐。细的装法、不联网的最小例子和可选的认说话模型，见 `zh/tools/README.md`。

## 工具读哪些平台

默认只读维基（取歌词时还读 LRCLIB 歌词库）；网易云音乐、哔哩哔哩、YouTube、Melon、ニコニコ大百科、Know Your Meme 六家默认关。各家的条款和原因见 `zh/tools/README.md` 的"各平台条款"。

## 许可

非商业研究许可，见 `LICENSE`。
