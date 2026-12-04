# 小工具

**这些工具只量事实、照单子干活，不下判断。** 选哪首、怎么排，是模型照 `zh/SKILL.zh.md` 定的。

## 装
1. Python 3.10 以上（作者机器上是 3.12）。在技能目录下建一个自己的环境：
   ```bash
   python3 -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   ```
   Windows PowerShell 用 `py -m venv .venv; .venv\Scripts\Activate.ps1` 建环境并启用。
2. `ffmpeg`、`ffprobe` 必须在 `PATH` 上，命令行里能直接跑。`yt-dlp` 是可选的，`requirements.txt` 默认不装；只有打开 `youtube` 来源才需要，那时自己 `pip install yt-dlp`，并保证命令行里能直接跑。
3. （可选）认说话的模型，见下面「认说话的模型」。不装也能跑。
4. 看一眼配置：`python tools/bgm.py config`。

离线测试和 `demo` 在自动测试的 Linux、Windows、macOS 上都跑通了；真片子只在一台 Mac 上配过；插件和 Skills CLI 两种装法还没在干净机器上真装过。作者机器上的版本写在 `requirements.txt` 末尾。

## 配置（每台机器不一样的东西）
配置文件 `~/.config/bgm-director/config.json`（文件夹沿用技能改名前的名字，改名前装好的照样能用），没有也能跑。读取顺序：环境变量 > 配置文件 > 默认值。

| 键 | 环境变量 | 默认 | 是什么 |
|---|---|---|---|
| `audio_cache`（中文旧名`"音频缓存"`） | `BGM_CACHE_DIR` | `~/.cache/bgm-director/audio` | 取回来的歌放哪 |
| `reaction_cache`（中文旧名`"反应缓存"`） | `BGM_REACTION_DIR` | `~/.cache/bgm-director/reactions` | 读过的歌（各平台评论）记哪。别放进技能目录，别进仓库 |
| `model_dir`（中文旧名`"模型目录"`） | `BGM_PANNS_DIR` | `~/panns_data` | 认说话的模型文件 |
| `allow_download`（中文旧名`"允许下载"`） | `BGM_ALLOW_DOWNLOAD` | `false` | 许不许真的把歌下载下来（见「版权」） |
| `reaction_ttl_days`（中文旧名`"反应过期天"`） | `BGM_REACTION_TTL_DAYS` | `180` | 读过的歌多少天后重读 |
| `sources`（中文旧名`"来源"`） | `BGM_SOURCES` | `["wikipedia"]` | 要开哪个平台就把名字写进去：`netease` `bilibili` `youtube` `melon` `niconico` `knowyourmeme`。没有「全开」写法。关着的来源回「没开」（英文界面下是 `source_off`） |
| `contact`（中文旧名`"联系方式"`） | `BGM_CONTACT` | 空 | 发给维基和 LRCLIB 的 User-Agent 会带项目网址；填了就再带上用的人的邮箱或网址，建议填 |
| `lang` | `BGM_LANG` | `en` | 界面语言：`en`／`zh`／`ja` |
| （配置文件本身） | `BGM_DIRECTOR_CONFIG` | `~/.config/bgm-director/config.json` | 换一个位置放配置文件 |

打开条款不许或没说清的来源，是用的人自己的决定和责任。「没读」不等于「没人认得」；理由书要照实写「这个来源没读」。

## 版权
默认用自己有权使用的音频文件，路径直接写进编排单的 `"歌"`。`python tools/bgm.py fetch` 走 YouTube；`youtube` 来源没开时直接回「没开」、退出码 4，不搜也不下。要搜先在 `sources`（中文旧名「来源」）里加 `youtube`；要下载还得另外设置 `allow_download: true`，或这一次加 `--确认有权使用`。
工具不会、也没法替你核对授权。就算对这首歌有权利，从 YouTube 下载也要 YouTube 的许可。

## 工具
| 命令 | 模块文件 | 干什么 | 出什么 |
|---|---|---|---|
| `python tools/bgm.py <命令>` | `bgm.py` | 统一入口，跑英文命令；例如 `python tools/bgm.py lay cue_sheet.json` | 按所选命令输出 |
| `python tools/bgm.py demo [文件夹]` | `demo.py` | 离线试跑：用 ffmpeg 生成 12 秒测试片和测试音，写英文字段编排单，量、铺、自查；只证明装好了 | 文件留在指定文件夹；不指定就新建临时文件夹 |
| — | `i18n.py` | 界面语言层；字段名、取值和提示语照 `tools/i18n_catalog.json` 对照 | 英文、中文或日文界面 |
| `python tools/check_i18n.py` | `check_i18n.py` | 查每个编号三种语言齐不齐、占位对不对、代码里有没有残留的中日文 | 缺项报告 |
| `python tools/run_tests.py` | `run_tests.py` | 在任何系统上跑全部 `tools/test_*.py`；有一套没过就以非零退出 | 测试结果 |
| `python tools/check_docs.py` | `check_docs.py` | 检查三种语言的文件每一节的表格行数是不是一样 | 检查结果 |
| `python tools/bgm.py analyze-video <视频> [--字幕 srt]` | `analyze_video.py` | 镜头长短、硬切、渐变转场、画面在哪换气、是不是照拍子剪的；装了可选的认说话模型（见下文）时听原声：哪几秒有人说话、原声里有没有音乐；估片型；镜头拼图 | `video_analysis.json`、`contact_sheet_N.jpg` |
| `python tools/bgm.py reactions "曲名" "歌手" [--观众 中文\|英文\|日文\|韩文\|… 或 zh\|en\|ja\|ko\|…] [--地区 美国] [--叫法 "这群观众怎么叫它"] [--重读] [--出 结果.json]` | `reactions.py` | 一首候选歌在某群观众那里的反应。默认只读维基；打开对应来源后，中文可读网易云热评和 B 站，别的可读 YouTube 热评，韩文加 Melon 留言，日文加ニコニコ大百科，英文加 Know Your Meme。维基含浏览量、各国认证和榜单。每个来源各记「读到／没有／没取成／没开」；读过的记进反应缓存，不重复读 | 打印；记进反应缓存 |
| `python tools/bgm.py fetch "曲名" "作者" [--版本 钢琴] [--原版时长 秒] [--搜索词 "…"] [--只搜] [--确认有权使用]` | `fetch.py` | 按歌名从 YouTube 找音频并打分（认原版）。退出码：0 取到／用缓存／只搜，2 取不到（点错了），3 没取成（网或下载的问题，重试），4 没下载，或来源没开。中文界面下 JSON 和打印都是 没开／取不到／没取成／没下载；英文界面下 JSON 里是 `source_off`／`no_match`／`fetch_failed`／`not_downloaded`，打印成 off／no match／fetch failed／not downloaded | 音频缓存 `<曲名_作者>/audio.m4a`、`source.json` |
| `python tools/bgm.py analyze-track <音频> [--不认人声] [--重算]` | `analyze_track.py` | 速度、有没有明确拍子、旋律进来的秒数、段落、每段响度和体量、变强的交界、乐句间隙、强弱差、人声频段占多少、质地（毛糙、亮度重心、敲击占比）、手机上少掉多少 dB。至少 8 秒；15 秒以内只出一段 | `<audio>.analysis.json` |
| `python tools/bgm.py lyrics <音频> "曲名" "歌手" [--找 几个字] [--照建议挪]` | `lyrics.py` | 有人声的歌：每一句歌词在第几秒（歌词库 lrclib.net）。只用来看内容、找副歌、找没人唱的窗。会比歌词库的长度和手里音频的长度，差 2 秒以上就标不可信。「校准建议」只是建议，默认不挪时间 | `<audio>.lyrics.json` |
| `python tools/bgm.py find-repeats <音频> <秒>` | `find_repeats.py` | 拿一句旋律当模板，找同一句每次出现的地方 | 打印，并记进 `.analysis.json` |
| `python tools/bgm.py beat-match <video_analysis.json> <歌> --歌起 秒` | `beat_match.py` | 歌定好之后，找一个起点（可加一点变速）让拍子落在切点上；同时算「瞎找也能找到多少」，没高出一截就说对不上 | 打印 |
| `python tools/bgm.py lay <编排单.json>` | `lay.py` | 照编排单铺：分段、停、跳过歌里一段（自动接律动）、换歌（交叠、短接缝、留空三种）、变速、台阶；按片型定音量；口播和无台词片做到目标响度 | 成片或音轨、`.music.wav`、`.lay_report.json` |
| `python tools/bgm.py check <编排单.json>` | `check.py` | 铺完量十一项，分硬伤、提醒、搭配、设计四类。有硬伤没过时退出码 1。编排单在铺片之后改过会要求先重铺 | `.self_check.json` |
| `python tools/bgm.py preview <编排单.json>` | `preview.py` | 一条命令：铺片，接着自查 | 同上 |
| `python tools/bgm.py config` | `config.py` | 打印当前生效的配置：缓存目录、开着哪些来源、许不许下载、界面语言 | — |

编排单的格式和每个字段的意思，写在 `zh/references/07_编排单格式.md`。每个命令还有表里没列的参数，`python tools/bgm.py <命令> -h` 能看到全部。

## 一条片怎么串
```bash
cd <技能目录>
python tools/bgm.py analyze-video 片.mp4 [--字幕 片.srt]
python tools/bgm.py reactions "曲名" "歌手" --观众 <语言代码>  # 这条片给谁看；例如 --观众 en
python tools/bgm.py fetch "曲名" "作者" --原版时长 153         # 手里已有的音频不用取
python tools/bgm.py analyze-track <音频>
python tools/bgm.py find-repeats <音频> <要对准的那一秒>              # 需要时
python tools/bgm.py beat-match <video_analysis.json> <音频> --歌起 12.4     # 只有片子本来照拍子剪的才用
python tools/bgm.py preview 编排单.json
```
出来的是试听片。有人从头听完并点头之前不要发布。
自查单里永远有 `"approval_required": true`（中文字段 `"需要人批准"`）和 `"human_approved": false`（`"有人批准过"`）。退出码 0 只说明硬伤没过的是 0 项，不等于可以发布。接自动流程的人应该看这两个字段，而且只能由人把它改成批准。

## 最小例子（不联网、不要模型）
```bash
python tools/bgm.py demo [文件夹]
```
不联网、不要模型、不要真音乐：用 ffmpeg 生成一条 12 秒测试片和一段测试音，写一张英文字段的编排单，量一下、铺上去、自查。文件留在那个文件夹里；不给文件夹就新建一个临时文件夹。它只证明装好了。

## 认说话的模型（可选）
只有装了可选的 PANNs 包、放好下面两份模型文件，没给字幕时铺片才会从原声里认「哪几秒有人说话」并保护；量歌用它估人声。要：
- `pip install panns-inference`（会连带装 torch）；
- 在模型目录（默认 `~/panns_data`）放两份文件：`class_labels_indices.csv`（约 14 KB）和 `Cnn14_DecisionLevelMax.pth`（约 312 MB）。这两份是 PANNs 项目（Kong 等，audioset_tagging_cnn）公开发布的，去它的发布页取；本技能不带、也不自动下载。
工具先查这两份模型文件在不在，自己绝不下载模型。没装或缺文件时：用到它的那一步报「没量」，并写明缺哪个文件、该放哪；铺片不再自动保护台词——**有人说话的片必须自己给字幕或「台词窗」**，报告里会提醒。

## 自测
```bash
python tools/run_tests.py
python tools/check_i18n.py
python tools/check_docs.py
```
`run_tests.py` 在任何系统上把 `tools/test_*.py` 全跑一遍，有一套没过就以非零退出。`check_i18n.py` 查每个编号三种语言齐不齐、占位对不对、代码里有没有残留的中日文；`check_docs.py` 查三种语言的文件每一节的表格行数是不是一样。平台接口改没改，要真读一首歌才知道——每季度各跑一次（`zh/更新办法.md`）。

## 读各平台的规矩
- 只读公开页面，不登录、不带任何账号。每次请求之间有间隔；一个来源回了 403、429 或验证页，这一次运行里就不再碰它——不换伪装、不绕。
- 读回来的评论、歌词是别人的东西：只放在你机器上的反应缓存里，别提交、别转发。

## 各平台条款

| 平台 | 工具做什么 | 条款／robots.txt 怎么写 | 默认 |
|---|---|---|---|
| Wikipedia／Wikimedia | 用官方 API 读词条、浏览量 | 官方公开提供 API，并公布了使用规矩：User-Agent 自报身份并带联系方式、不并发、429 照 Retry-After | **开** |
| LRCLIB | 调公开接口取带时间的歌词 | 官方文档开放接口、不要密钥；要求自报程序名、请求间隔、429 照 Retry-After。歌词本身的版权它没有交代 | **开**（`lyrics` 命令） |
| YouTube | 经 yt-dlp 搜歌、读热评、下载音频 | 服务条款（2023-12-15 版）不许用自动化手段访问服务（例外：公共搜索引擎照 robots.txt，或事先拿到 YouTube 书面许可）；不许下载内容，除非服务本身明确提供或事先拿到 YouTube 和权利人的书面许可。robots.txt 对所有程序 Disallow `/results`、`/comment`。官方 YouTube Data API 可以读搜索结果和公开评论（要密钥，数据最多存 30 天）——本工具没有接 | 关 |
| 哔哩哔哩 | 请求搜索接口 | 条款不许未经书面同意用机器人、爬虫、脚本获取数据；`api.bilibili.com` 和 `search.bilibili.com` 的 robots.txt 对所有程序 `Disallow: /` | 关 |
| Know Your Meme | 请求站内搜索页 | robots.txt 对所有程序 `Disallow: /search`；条款不许用未经授权的技术手段访问内容 | 关 |
| Melon | 请求搜索页和留言接口 | `www.melon.com`、`cmt.melon.com` 的 robots.txt 对所有程序 `Disallow: /`；条款禁止未经同意复制、传播服务里的信息 | 关 |
| 网易云音乐 | 请求网页端接口读热评 | robots.txt 对一般程序只禁一个无关路径，但点名禁止 AI 训练爬虫；旧版条款页禁止经未授权的第三方软件使用服务；现行条款正文没读到 | 关（没说清） |
| ニコニコ大百科 | 读词条页 | robots.txt 许可词条页（`/a/`），要求 Crawl-delay: 5；站内规约正文没读到 | 关（没说清） |

条款表读过的页面（2026-11-30）：
- Wikimedia：<https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy/en>、<https://www.mediawiki.org/wiki/API:Etiquette/en>、<https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines>、<https://en.wikipedia.org/robots.txt>
- LRCLIB：<https://lrclib.net/docs.txt>、<https://github.com/tranxuanthang/lrclib>
- YouTube：<https://www.youtube.com/t/terms>、<https://www.youtube.com/robots.txt>、<https://developers.google.com/youtube/terms/api-services-terms-of-service>
- 哔哩哔哩：<https://www.bilibili.com/blackboard/protocal/licence.html>、<https://api.bilibili.com/robots.txt>、<https://search.bilibili.com/robots.txt>
- Know Your Meme：<https://knowyourmeme.com/terms-of-service>、<https://knowyourmeme.com/robots.txt>
- Melon：<https://www.melon.com/robots.txt>、<https://cmt.melon.com/robots.txt>、<https://info.melon.com/terms/web/terms1_1.html>
- 网易云音乐：<https://music.163.com/robots.txt>、<https://music.163.com/html/web2/service.html>（旧版条款页；现行条款正文没读到）
- ニコニコ大百科：<https://dic.nicovideo.jp/robots.txt>（站内规约正文没读到）

这里只说条款写了什么，不是法律意见。条款会改，上表是 2026-11-30 读到的。打开默认关着的来源，是用的人自己的决定和责任。

## 语言

程序现在全是英文写的：文件名、函数名、字段名、取值、输出文件名。中文脚本名没有了，统一入口是 `python tools/bgm.py <命令>`。`common.py` 是共用模块，没有对应命令。

界面语言由环境变量 `BGM_LANG` 或配置里的 `lang` 定，取 `en`（默认）／`zh`／`ja`。命令行也可以加 `--lang zh`，放在命令前后都行。`--观众` 是这条片给谁看，不是界面语言；不写时才默认等于界面语言。例如 `--观众 en` 表示给英语观众看。

编排单里的中文字段名和中文取值照认，可以和英文混写；命令行的中文参数别名（`--观众` 等）、配置文件里的中文旧键照认；以前写下的缓存和量测文件（中文文件名、中文字段）照旧能读。界面语言设成 `zh` 时，程序写出的 JSON 用中文字段名和中文取值，和以前的版本一字不差。

每一句提示、提醒、报错都有编号，在 `tools/i18n_catalog.json` 里英文、中文、日文各有一份；界面语言是哪种就整句出哪种，不再有没翻译的句子原样出中文。`python tools/check_i18n.py` 查：每个编号三种语言齐不齐、占位对不对、代码里有没有残留的中日文。

输出文件用下面的新名字，旧名字的文件照旧能读：

| 是什么 | 现在的名字 | 以前的名字 |
|---|---|---|
| 铺片报告 | `<out>.lay_report.json` | `<出>.铺片报告.json` |
| 自查单 | `<out>.self_check.json` | `<出>.自查单.json` |
| 只有音乐的那一轨 | `<out>.music.wav` | `<出>.音乐轨.wav` |
| 歌的量测 | `<audio>.analysis.json` | `<音频>.量.json` |
| 歌词 | `<audio>.lyrics.json` | `<音频>.歌词.json` |
| 片子的量测 | `_bgm_analysis_<name>/video_analysis.json` | `_配乐量测_<名>/片子量测.json` |
| 镜头拼图 | `contact_sheet_N.jpg` | `镜头拼图_N.jpg` |
| 缓存里的音频和来源 | `audio.m4a`、`source.json` | `音频.m4a`、`来源.json` |

## 试过什么（照实）
- 铺片、自查在四十来条片上跑过（三种片型都有），其中有人听过并给了话的不到十条。
- 量片子：「照拍子剪的」只拿一条预告片核对过；认说话在一条 7 句台词的片上认出 5 处。
- 对拍：拿预告片配它自己的原声，报 79% 对上（瞎找一般 39%）。
- 取反应：中文那条路读过两百多首；英、日、韩、西语各整跑过一两首。
- **没试过**：插件和 Skills CLI 两种装法在干净机器上的安装；在 Windows、Linux 上配真片子（离线测试和 `demo` 在自动测试的 Linux、Windows、macOS 上都跑通了；真片子只在一台 Mac 上配过）；长片（视频和音频是整条读进内存的，几十分钟的片会很吃内存）；变速后的听感；别的语言的口播。

## 已知的短处
- **听不到。** 所有判断来自对曲子的了解加量出来的数。
- **认说话不够准**：会漏轻声、被音乐盖住的话、不算说话的声音（「嘘」）；也会把音乐里的人声认成说话。有字幕还是给字幕。
- **模型会重复加载**：认说话的模型在一条流程里会被加载不止一次（量片子、铺片各认一遍同一条原声）；量歌默认开着的「认歌声」自己并不可靠。只是慢，不影响结果。
- **片型只是粗估**：按说话占片长几成估的，对白密的戏会被估成口播。以编排单写的为准。
- **两处判法不完全一样**：片型有量片子的粗估、铺片的判定；「切点对没对上拍」也有两种算法（对拍：和乱放比；自查：和拍距推算的随机命中率比）。两个数可能不一致，各自的含义看字段说明。
- **量歌的交界不够准**：准到 1 秒上下，安静钢琴曲更差。所以自查里「落没落在交界上」只当提醒。
- **认唱歌的人声不可靠**：有人唱的歌量出来人声占比可能是 0。
- **体量只是「声音满不满」**：量不出性格；上限要每个系列自己定。
- **渐变转场认个大概**：按颜色分布变化找的，准到半秒，大幅度运镜会误认。对拍不用它。
- **对拍的尺子是借来的**：切点早 0.12 秒、晚 0.04 秒以内算落上，来自广播的音画同步标准和一条预告片的实测。
- **换歌不会加过渡音效**（上升音、重击）。交叠需要后一首前面有多出来的声音；没有时会提醒「实际是硬切」。
- **取音频只走 YouTube**：官方没上架的只能取到网友传的或翻奏；别人把原版传上来、标题也老实的，和官方的分不出高下——时长对得上不等于是原版。
- **取反应的「对上了吗」是比字面比出来的**，译名、原文名不同就会说没对上；以「取的是」那一行为准。
- **整条读进内存**：片子和音频是整条读进内存的，很长的片（半小时以上）可能占几个 GB，没有分块。长片先自己切段。
- **成片响度 -14 LUFS** 是常见流媒体平台的参考值，不是所有平台的要求。
- **「手机听得见」用 200 Hz 一刀切**：真手机是慢慢掉下去的。只用来防「重低音量着响、听着小」。
- **「质地」量得出毛不毛，量不出燃不燃**：蓄力再炸的结构量不了。
- **重音很尖的录音**做到目标响度，重音会被限幅削四五 dB 以上。铺片会报，要人决定。
- **戏**：一句台词能卡住一整段的音量。铺片会点名是哪一句、低了多少。
