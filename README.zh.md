<p align="center"><img src="docs/social-preview@2x.png" width="860" alt="bgm-director：用现成音乐给视频配乐"></p>

<p align="center"><a href="README.md">English</a> · <b>中文</b> · <a href="README.ja.md">日本語</a></p>

# bgm-director

给 AI 编程助手（Claude Code 等）用的技能，用**现成的**音乐给视频配乐。助手读片、判断适合什么音乐、定一首歌、铺进片子、调好音量，再交回一条能播放的试听片，以及机器能量出的自查结果。

它**不**生成音乐，也不交一份歌单让你挑。它由判断规矩（`zh/SKILL.zh.md`）、参考笔记和量测小工具组成。

> **先读这里。** 许可只限非商业用途（见[许可](#许可)）。交付的是试听片：发布前要有人听。某段录音能不能用，要由你自己确定；除非你打开下载开关，否则工具不会下载音乐。

## 两分钟试跑

不联网、不要模型、不要真音乐：这只证明装好了。

```bash
git clone https://github.com/millennialdreamer/bgm-director ~/.claude/skills/bgm-director      # 或放在你的助手读取技能的地方
cd ~/.claude/skills/bgm-director
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python tools/bgm.py demo
```

Windows PowerShell 把第三行换成 `py -m venv .venv; .venv\Scripts\Activate.ps1`。`ffmpeg` 和 `ffprobe` 必须在 `PATH` 上。

`demo` 会生成一条 12 秒测试片和一段测试音，写编排单，把测试音铺进片子并自查。然后让助手给真正的视频配乐：它会照 `zh/SKILL.zh.md` 做。中文脚本名照旧能用。

## 会交出什么

助手写的编排单（歌的哪段铺在片子的哪段）：

```json
{
  "film": "cut.mp4",
  "song": "track.m4a",
  "film_type": "drama",
  "subtitles": "cut.srt",
  "segments": [
    {"film_start": 0, "film_end": 38.75, "song_start": 1.0},
    {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0}
  ],
  "out": "preview.mp4"
}
```

试听片旁还有一张自查单，分清哪项没过、哪项没量：

```text
[Pass    ] hard_faults | 1 Dialogue stays above the music: 7 lines; the tightest line is 12.3 dB above the music (needs 10)
[Pass    ] hard_faults | 8 Music is not ducked up and down: The lay process lowered the music 0 times
...
[Not done  ] design_checks | 10 Cut points land on beats: The cue sheet has no "film_analysis" (beat-matching was not done)

0 hard fault(s) failed.
Release status: Awaiting a human listen: this is a preview. The self-check can measure hard faults, but not fit,
associations, or whether this song can legally be used. Do not publish until someone has listened from start to
finish, approved it, and confirmed that the song may be used
```

退出码 0 只说明硬伤没过的是 0 项，不等于“可以发布”：自查单里永远有 `"approval_required": true, "human_approved": false`。

## 怎么运作

<p align="center"><img src="docs/seven-steps.zh.png" width="100%" alt="七步：读片、点候选、取音频、量歌定歌、看要不要做设计、写编排单、铺片自查。发布前有人听。"></p>

- **两个方向。** 契合向：选属于这条片的歌。流量向：选这群观众已经认得的歌，并核对他们怎么谈这首歌。
- **三种片型**，各有音量规矩：戏（有台词的场景）、口播（从头说到尾）、无台词。
- **你的口味盖过起步值。** 口味档案和项目配置放在 `local/`（已被 git 忽略），助手会先读。你的反馈能改你自己的做法，不用改共用规矩。

## 照实说

- 规矩来自一个作者的几十条测试试听片。有人听过并给过话的不到十条。多数数字是只凭一两个样本定的起步值，文中都标明了。
- AI 听不到声音。工具只量硬伤（台词被音乐盖住、音量不稳、响度）；搭不搭要人判断。
- 英文是主界面，英文文档是准本。量测程序内部用中文（文件名、标识符、输出文件后缀）。对照表没收的句子会原样输出中文，不猜着翻：在作者的测试片上，自查里解释性的句子大约十句有四句如此。
- 真实的片子只在一台 Mac 上配过。离线测试和 `demo` 试跑在自动测试里的 Linux、Windows、macOS 上也跑通了；那几个系统上还没配过真片子。长片（半小时以上）会整条读进内存。
- “这群观众认得哪些歌”主要在中文观众上试过；英文、日文、韩文、西班牙文只确认能读回数据。
- 如果很多人都用流量向，配出来的视频可能集中在同一批名曲上。用过清单只能防止你自己的项目里重复用歌。

## 两件事要你自己管

1. **权利。** 技能从真实录音里选歌，多数有版权。铺进视频发布，可能被消音、下架或遭到权利主张。默认由你提供音频文件，在编排单的 `song` 里写路径。`fetch` 走 YouTube；先把 `youtube` 加进 `sources` 才会打开。下载还需 `allow_download: true` 或 `--i-have-rights`。你有权用一首歌，不代表你有权从 YouTube 下载；YouTube 的条款还要求得到 YouTube 的许可。
2. **发布前有人听。** 接入自动流程时，发布那一步仍要由人把关。

## 平台

工具默认只读维基百科（官方 API），取带时间的歌词时还读 LRCLIB。网易云音乐、哔哩哔哩、YouTube、Melon、ニコニコ大百科、Know Your Meme **默认关闭**：条款或 robots.txt 禁止自动读取，或条款正文没读到。可以逐个点名打开，由你自己判断并承担责任。各平台条款及链接见 [`zh/tools/README.md`](zh/tools/README.md) 的“各平台条款”。

## 目录里有什么

| 路径 | 内容 |
|---|---|
| `zh/SKILL.zh.md` | 助手遵循的规矩：主次、两个方向、三种片型、每条片七步 |
| `zh/references/` | 方法论、约三十张声音世界卡、联想风险、质感词典、编排手法、按观众找认得的歌、编排单格式 |
| `tools/` | `bgm.py` 和它调用的工具：量片子、查一首歌的反应、量歌、铺片、自查。见 [`zh/tools/README.md`](zh/tools/README.md) |
| `zh/templates/` | 空模板：口味档案、项目配置、用过清单、点歌单 |
| `zh/`、`ja/` | 同一套文档的中文、日文版 |
| `zh/更新办法.md`、`zh/CONTRIBUTING.zh.md` | 怎么更新笔记、怎么贡献 |

可跑的检查：`python tools/run_tests.py`（离线测试）、`python tools/check_i18n.py`（查翻译对照表）、`python tools/check_docs.py`（查三种语言的文件结构）。

## 参与贡献

最有用的贡献是试听报告：片型、选中的歌、一个人听到了什么。见 [`zh/CONTRIBUTING.zh.md`](zh/CONTRIBUTING.zh.md)。安全问题见 [`SECURITY.md`](SECURITY.md)。

## 许可

非商业研究许可：仅供学习、研究和个人非商业使用。见 [`LICENSE`](LICENSE)。它管的是这个仓库，不是音乐；每段录音都有各自的权利人。
