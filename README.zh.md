<p align="center"><img src="docs/social-preview@2x.png" width="860" alt="millen-tunereel：用现成音乐给视频配乐"></p>

<p align="center">millen-tunereel 是 <a href="https://github.com/millennialdreamer/millen-reels">millen-reels</a> 三个技能里的一个。</p>

<p align="center"><a href="README.md">English</a> · <b>中文</b> · <a href="README.ja.md">日本語</a></p>

<p align="center">
<a href="https://github.com/millennialdreamer/millen-tunereel/actions/workflows/tests.yml"><img src="https://github.com/millennialdreamer/millen-tunereel/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-24292f" alt="Apache-2.0 licence"></a>
<a href="zh/SKILL.zh.md"><img src="https://img.shields.io/badge/agent%20skill-SKILL.md-d1462f" alt="Agent skill"></a>
<a href="docs/demo/README.zh.md"><img src="https://img.shields.io/badge/demo-listen-1b1b1f" alt="Demo"></a>
</p>

# millen-tunereel

给 AI 编程助手（Claude Code 等）用的技能，用**现成的**音乐给视频配乐。助手读片、判断适合什么音乐、定一首歌、铺进片子、调好音量，再交回一条能播放的试听片，以及机器能量出的自查结果。

它**不**生成音乐，也不交一份歌单让你挑。它由判断规矩（`SKILL.md`，中文对照见 `zh/SKILL.zh.md`）、参考笔记和量测小工具组成。

> **先读这里。** 交付的是试听片：发布前要有人听。某段录音能不能用，要由你自己确定；除非你打开下载开关，否则工具不会下载音乐。

## 有什么不一样

- **选歌，不生成。** 助手定一首真实存在的歌，说明为什么选它。不局限在一个曲库里，也不交一份歌单让你挑。
- **先搭配，后对拍。** 多数自动配乐从速度和能量入手。这里顺序固定：这首音乐属不属于这条片；会不会抢戏；最后才看有没有一处值得做设计（停一下、跳过一段、卡一次高潮）。不因为能对上切点就选一首歌。
- **两个方向，开头说清。** 契合向找属于这条片的歌。流量向找这群观众已经认得的歌，逐首点名，用他们的语言核对他们怎么谈这首歌。不扫榜，不列热歌单。
- **三种片型，三套音量规矩。** 有台词的戏、从头说到尾的口播、无台词的片子，混音做法不同。数字都写下来，标明背后有多少样本。
- **看得懂的编排单。** 方案是一张小 JSON 文件：歌的哪段铺在片子的哪段，哪里停、哪里收一级。可以手改，再铺一遍；结果能复现。
- **自查知道自己量不了什么。** 哪项没过、哪项没量、哪些事机器根本量不了，都写明。AI 听不到声音，写出的文件也这么说：每次结果都标着需要人批准。
- **口味单独一层，不用另改一套。** 共用规矩、你的口味档案、项目配置、这次说的话，后面的盖前面的。反馈记进你自己的档案，只改你自己的做法。
- **默认谨慎。** 音频由你提供。只打开条款允许自动读取的来源。各平台条款怎么写，文中有记录和链接。

## 适合用在哪

- 短视频、vlog、解说片、AI 做的片子，需要一首搭配的歌垫在下面，台词也听得清。
- 用平常话来回改：「太宏大」「这里停音乐」「换首歌」「和口播打架了」。规矩写明每句话该改哪一层。
- 给剪辑师听之前先做一版：硬伤已经量过，人听的时候可以专心判断搭不搭。
- 批量做视频的流水线，发布那一步仍要有人。

## 和另外两个 millen 技能一起用

millen-tunereel 是 [millen-reels](https://github.com/millennialdreamer/millen-reels) 三个技能里的一个。每个都能单独用，谁也不依赖谁；合在一起，能把一条短解说片从故事做到声音。

| 技能 | 和本技能一起用时多了什么 |
|---|---|
| millen-plotreel | 故事结构。它的节拍表标出转折或高潮在哪，那里通常就是唯一一处设计（停一下、卡一次高潮）该放的地方，章节交界也是换歌可以放的地方 |
| millen-vfreel | 用代码画的解说视频。装了本技能时，它先交一版只有旁白和音效的片，本技能点一首歌铺上，配好乐的片再回到那一集里。没装本技能，它照旧工作 |

三个可以从同一个插件市场装：`/plugin marketplace add millennialdreamer/millen-reels`。它们怎么互相调用，写在合集的 `CONVENTIONS.md` 里。

## 在一条真片子上听听

开放版权动画《Caminandes 2》里的七十秒，技能从三首可以转载的曲子里选了一首配上：[配乐后的结果](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_scored.mp4)、[片子自己的配乐，用来对照](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_original.mp4)，以及[这一次是怎么跑的](docs/demo/README.zh.md)：点了哪首、为什么，唯一停了音乐的那一处，自查打印了什么，这个演示没展示什么。

## 安装

**Claude Code**，当插件装：

```text
/plugin marketplace add millennialdreamer/millen-tunereel
/plugin install millen-tunereel@millen-tunereel
```

**Skills CLI 支持的任何助手**（Claude Code、Codex、Cursor、Gemini CLI 等）：

```bash
npx skills add millennialdreamer/millen-tunereel
```

**手动**：把仓库克隆到你的助手读取技能的文件夹，做法见下一节（Claude Code 是 `~/.claude/skills/`，Codex 是 `~/.agents/skills/`）。

不管哪种装法，工具都还需要 Python 依赖和 `ffmpeg`。最省事的办法是直接跟助手说：*「把 millen-tunereel 装好：照它的 AGENTS.md 做，装依赖，跑一遍 demo。」*

## 两分钟试跑

不联网、不要模型、不要真音乐：这只证明装好了。

```bash
git clone https://github.com/millennialdreamer/millen-tunereel ~/.claude/skills/millen-tunereel      # 或放在你的助手读取技能的地方
cd ~/.claude/skills/millen-tunereel
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python tools/bgm.py demo
```

Windows PowerShell 把第三行换成 `py -m venv .venv; .venv\Scripts\Activate.ps1`。`ffmpeg` 和 `ffprobe` 必须在 `PATH` 上。

`demo` 会生成一条 12 秒测试片和一段测试音，写编排单，把测试音铺进片子并自查。要中文界面就加 `--lang zh`（或设 `BGM_LANG=zh`）。然后让助手给真正的视频配乐：它会照 `SKILL.md` 做（中文对照见 `zh/SKILL.zh.md`）。

## 会交出什么

助手写的编排单（歌的哪段铺在片子的哪段）：

```json
{
  "film": "cut.mp4",
  "song": "track.m4a",
  "film_type": "drama",
  "subtitles": "cut.srt",
  "dialogue_above_music_min_db": 10,
  "segments": [
    {"film_start": 0, "film_end": 38.75, "song_start": 1.0},
    {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0}
  ],
  "out": "preview.mp4"
}
```

试听片旁还有一张自查单，分清哪项没过、哪项没量：

```text
[过    ] 硬伤｜1 台词压得住音乐：3 句，最吃紧的一句高 10.2 dB（要 10）
[过    ] 硬伤｜8 没有被压得忽高忽低：铺片自己把音乐压下去 0 次
...
[没做  ] 设计｜10 切点落在拍子上：编排单没写"片子量测"（没做对拍）

硬伤没过 0 项。
提醒、搭配、设计几项只是参考，不为了它们去换歌。搭配（气质、音色、画风、联想）量不了，要人听。
发布状态：待人听：这是试听片。自查只量得出硬伤，量不出搭配、联想和有没有权用这首歌。有人从头听完并点头、确认过这首歌能不能用之前，不要发布
```

退出码 0 只说明硬伤没过的是 0 项，不等于「可以发布」：自查单里永远有 `"approval_required": true, "human_approved": false`。

## 怎么运作

<p align="center"><img src="docs/seven-steps.zh.png" width="100%" alt="七步：读片、点候选、取音频、量歌定歌、看要不要做设计、写编排单、铺片自查。发布前有人听。"></p>

- **两个方向。** 契合向：选属于这条片的歌。流量向：选这群观众已经认得的歌，并核对他们怎么谈这首歌。
- **三种片型**，各有音量规矩：戏（有台词的场景）、口播（从头说到尾）、无台词。
- **你的口味盖过起步值。** 口味档案和项目配置放在 `local/`（已被 git 忽略），助手会先读。你的反馈能改你自己的做法，不用改共用规矩。

## 照实说

- 规矩来自一个作者的几十条测试试听片。有人听过并给过话的不到十条。多数数字是只凭一两个样本定的起步值，文中都标明了。
- AI 听不到声音。工具只量硬伤（台词被音乐盖住、音量不稳、响度）；搭不搭要人判断。
- 英文是主界面，英文文档是准本。程序现在全是英文写的：文件名、函数名、字段名、取值、输出文件名。每一句提示、提醒、报错都有编号，在 `tools/i18n_catalog.json` 里有英、中、日三种说法；按界面语言整句输出，不再把没翻译的句子原样输出中文。
- 真实的片子只在一台 Mac 上配过。离线测试和 `demo` 试跑在自动测试里的 Linux、Windows、macOS 上也跑通了；那几个系统上还没配过真片子。长片（半小时以上）会整条读进内存。
- 「这群观众认得哪些歌」主要在中文观众上试过；英文、日文、韩文、西班牙文只确认能读回数据。
- 插件这种装法已经在一个干净的 Claude Code 环境里真装过：先 `/plugin marketplace add millennialdreamer/millen-tunereel`，再 `/plugin install millen-tunereel@millen-tunereel`，装得上，装好的那份能跑离线试跑。Skills CLI 这种装法还没有在干净的机器上试过。
- 如果很多人都用流量向，配出来的视频可能集中在同一批名曲上。用过清单只能防止你自己的项目里重复用歌。

## 两件事要你自己管

1. **权利。** 技能从真实录音里选歌，多数有版权。铺进视频发布，可能被消音、下架或遭到权利主张。默认由你提供音频文件，在编排单的 `song` 里写路径。`fetch` 走 YouTube；先把 `youtube` 加进 `sources` 才会打开。下载还需 `allow_download: true` 或 `--i-have-rights`。你有权用一首歌，不代表你有权从 YouTube 下载；YouTube 的条款还要求得到 YouTube 的许可。
2. **发布前有人听。** 接入自动流程时，发布那一步仍要由人把关。

## 平台

工具默认只读维基百科（官方 API），取带时间的歌词时还读 LRCLIB。网易云音乐、哔哩哔哩、YouTube、Melon、ニコニコ大百科、Know Your Meme **默认关闭**：条款或 robots.txt 禁止自动读取，或条款正文没读到。可以逐个点名打开，由你自己判断并承担责任。各平台条款及链接见 [`zh/tools/README.md`](zh/tools/README.md) 的「各平台条款」。

## 目录里有什么

| 路径 | 内容 |
|---|---|
| `SKILL.md`（中文对照 `zh/SKILL.zh.md`） | 助手遵循的规矩：主次、两个方向、三种片型、每条片七步 |
| `zh/references/` | 方法论、38 张声音世界卡、联想风险、质感词典、编排手法、按观众找认得的歌、编排单格式、每一步的完整清单 |
| `tools/` | `bgm.py` 和它调用的工具：量片子、查一首歌的反应、量歌、铺片、自查。见 [`zh/tools/README.md`](zh/tools/README.md) |
| `zh/templates/` | 空模板：口味档案、项目配置、用过清单、点歌单 |
| `docs/demo/` | 在一条开放版权片子上真跑的一次：怎么跑的、编排单、自查说了什么；配乐后的结果和对照的原片链接到标签 `v0.13.2`，装技能时不拷视频 |
| `AGENTS.md`、`.claude-plugin/` | 给 AI 助手看的安装和维护说明；让 Claude Code 把仓库当插件装的清单 |
| `zh/`、`ja/` | 同一套文档的中文、日文版 |
| `zh/更新办法.md`、`zh/CONTRIBUTING.zh.md` | 怎么更新笔记、怎么贡献 |

可跑的检查：`python tools/run_tests.py`（离线测试）、`python tools/check_i18n.py`（查翻译对照表）、`python tools/check_docs.py`（查三种语言的文件结构）。

## 参与贡献

最有用的贡献是试听报告：片型、选中的歌、一个人听到了什么。见 [`zh/CONTRIBUTING.zh.md`](zh/CONTRIBUTING.zh.md)。安全问题见 [`SECURITY.md`](SECURITY.md)。

## 许可

Apache-2.0 许可，见 [`LICENSE`](LICENSE)。它管的是这个仓库，不是音乐；每段录音都有各自的权利人。

<!-- more-from-author:start -->

## 觉得有用

给 [millen-tunereel](https://github.com/millennialdreamer/millen-tunereel) 点个 ⭐，别人才搜得到它。有问题、想法，或者用它做了什么，欢迎[发个讨论](https://github.com/millennialdreamer/millen-tunereel/discussions)。

同一作者的其他项目：

- [millen-prism](https://github.com/millennialdreamer/millen-prism): 按收藏率而不是点赞给小红书、B站、抖音内容排序
- [millen-cheaplane](https://github.com/millennialdreamer/millen-cheaplane): MCP 服务：把杂活交给便宜模型，省下主力模型的额度
- [millen-reels](https://github.com/millennialdreamer/millen-reels): 三个技能合起来做一条解说短片：结构、画面、配乐
- [millen-plotreel](https://github.com/millennialdreamer/millen-plotreel): 一句想法排成故事结构，逐句写口播
- [millen-vfreel](https://github.com/millennialdreamer/millen-vfreel): 给一个话题，出一条每句都有出处的竖屏解说片（Remotion）
- [millen-mirage](https://github.com/millennialdreamer/millen-mirage): 浏览器自动化被限流时提前知道，别等到封号
- [millen-projtree](https://github.com/millennialdreamer/millen-projtree): 把团队、目标、项目拆成树，每个节点回答同样几个问题

<!-- more-from-author:end -->
