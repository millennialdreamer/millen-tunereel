# Tools

**These tools measure facts and carry out the cue sheet (编排单). They do not make judgments.** The model chooses songs and arranges them according to `SKILL.md`.

## Install
1. Python 3.10 or later (the author's machine has 3.12). Create your own environment in the skill directory:
   ```bash
   python3 -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   ```
   On Windows PowerShell, use `py -m venv .venv; .venv\Scripts\Activate.ps1`.
2. `ffmpeg` and `ffprobe` must be on `PATH` and run directly from the command line (run `-version` to check). `yt-dlp` is optional and is not installed by default. It is needed only when the `youtube` source is enabled; then install it with `pip install yt-dlp` and make sure it runs directly from the command line.
3. (Optional) For the speech detection model, see "Speech detection model" below. The tools also run without it.
4. Check the config: `python tools/bgm.py config`.

Other operating systems and versions have not been tested. Installation from scratch on a clean machine has not been tested either. The versions on the author's machine are listed at the end of `requirements.txt`.

## Config (machine-specific settings)
The config file is `~/.config/bgm-director/config.json`; the tools run without it. For each setting, the environment variable takes precedence over the config file, which takes precedence over the default:

| Key (old Chinese key) | Environment variable | Default | What it controls |
|---|---|---|---|
| `"audio_cache"` (`"音频缓存"`) | `BGM_CACHE_DIR` | `~/.cache/bgm-director/audio` | Where fetched songs are stored |
| `"reaction_cache"` (`"反应缓存"`) | `BGM_REACTION_DIR` | `~/.cache/bgm-director/reactions` | Where songs already checked (comments from each platform) are recorded. Do not put it in the skill directory or repository |
| `"model_dir"` (`"模型目录"`) | `BGM_PANNS_DIR` | `~/panns_data` | Speech detection model files |
| `"allow_download"` (`"允许下载"`) | `BGM_ALLOW_DOWNLOAD` | `false` | Whether songs may actually be downloaded (see "Copyright") |
| `"reaction_ttl_days"` (`"反应过期天"`) | `BGM_REACTION_TTL_DAYS` | `180` | Days until a checked song is checked again |
| `"sources"` (`"来源"`) | `BGM_SOURCES` | `["wikipedia"]` | Reaction sources. Name each enabled source: `netease`, `bilibili`, `youtube`, `melon`, `niconico`, `knowyourmeme`, or `wikipedia`. There is no "all" option. A disabled source returns `source_off`. |
| `"contact"` (`"联系方式"`) | `BGM_CONTACT` | (empty) | Optional contact details. The User-Agent sent to Wikimedia and LRCLIB includes the project URL; when `contact` is set, it also includes your contact details. |
| `"lang"` | `BGM_LANG` | `"en"` | Interface language: `en` (default), `zh`, or `ja`. |

Enabling a source whose terms prohibit access or are unclear is the user's own decision and responsibility. A source not read does not mean that no one recognises the song; the rationale must state accurately that this source was not read.

## Copyright
`fetch` uses YouTube, so it is off by default. When `youtube` is not enabled in `sources`, it returns `source_off` (exit code 4) without searching or downloading. By default, use an audio file you have the right to use and put its path directly in the cue sheet's `song` field. To use `fetch`, first add `youtube` to `sources` to search. To download, also set `"allow_download": true` or pass `--i-have-rights` for that run. Having rights to a song does not by itself give permission to download it from YouTube; YouTube's terms require permission from YouTube as well. The tool cannot verify rights for you.

## Tools
| Command | Original Chinese script (also directly runnable) | What it does | Output |
|---|---|---|---|
| `python tools/bgm.py analyze-video <video> [--subs srt]` | `量片子.py` | Measures shot lengths, hard cuts, gradual transitions, where the image breathes, and whether cuts follow the beat; listens to the original audio (原声) for seconds with speech and for music; estimates the film type (片型); makes a shot contact sheet | `片子量测.json`, `镜头拼图_N.jpg` |
| `python tools/bgm.py reactions <title> [artist] [--audience zh\|en\|ja\|ko\|…] [--region US] [--aka "audience name for it"] [--refresh] [--out 结果.json]` | `取反应.py` | Checks how one candidate song is received by an audience. By default, it reads Wikipedia only. Once the relevant sources are enabled, it can read NetEase Cloud Music top comments and Bilibili for Chinese audiences, YouTube top comments for other audiences, Melon comments for Korean, Niconico Pedia for Japanese, and Know Your Meme for English. Wikipedia includes page views, country certifications, and charts. Each source records `read`, `not_found`, `fetch_failed`, or `source_off`. Results go into the reaction cache and are not read again unnecessarily. | Prints results; records them in the reaction cache |
| `python tools/bgm.py fetch <title> [artist] [--version piano] [--original-duration seconds] [--query "…"] [--search-only] [--i-have-rights]` | `取音频.py` | Searches YouTube by song title for audio and scores results (to identify the original version). Exit codes: 0 fetched / used cache / search only; 2 not found (wrong result selected); 3 fetch failed (network or download problem; retry); 4 not downloaded, or source is off | Audio cache `<曲名_作者>/音频.m4a`, `来源.json` |
| `python tools/bgm.py analyze-track <audio> [--no-vocal-detect] [--recompute]` | `量歌.py` | Measures tempo, whether there is a clear beat, when the melody enters, sections, loudness and fullness (体量) of each section, build-up boundaries, gaps between phrases, dynamic range, proportion of vocal frequencies, texture (质感) (roughness, brightness centre, share of percussion), and how many dB may be lost on a phone. Requires at least 8 seconds; audio of 15 seconds or less yields one section only | `<音频>.量.json` |
| `python tools/bgm.py lyrics <audio> <title> [artist] [--query a-few-words] [--apply-offset]` | `取歌词.py` | For songs with vocals: finds the second at which each lyric line occurs (lrclib.net). Used only to check content, find the chorus, and find windows without singing. Compares the lyric database duration with the audio on hand; a difference over 2 seconds is marked unreliable. The "alignment suggestion" is only a suggestion; times are not shifted by default | `<音频>.歌词.json` |
| `python tools/bgm.py find-repeats <audio> <second>` | `找重复.py` | Uses one melodic phrase as a template and finds every occurrence of the same phrase | Prints results and records them in `.量.json` |
| `python tools/bgm.py beat-match <video-analysis.json> <song> --song-start seconds` | `对拍.py` | After choosing a song, finds a starting point (optionally with a little speed change) that puts beats on cut points; also measures how many matches a blind search would find, and reports no match unless the result is substantially better | Prints results |
| `python tools/bgm.py lay <cue_sheet.json>` | `铺片.py` | Lays (铺片) music according to the cue sheet: segments, pauses, skips within a song (automatically reconnecting the groove), song changes (overlap, short join, or silence), speed changes, and level steps (台阶); sets volume by film type; brings voiceover (口播) and no-dialogue (无台词) films to target loudness | Finished film or audio track, `.音乐轨.wav`, `.铺片报告.json` |
| `python tools/bgm.py check <cue_sheet.json>` | `自查.py` | After laying, checks eleven items in four categories: hard faults (硬伤), warnings, fit, and design. Exits with code 1 if a hard fault did not pass. Requires laying again if the cue sheet changed afterward | `.自查单.json` |
| `python tools/bgm.py preview <cue_sheet.json>` | `出试听.py` | One command: lay, then self-check (自查) | Same as above |
| `python tools/bgm.py config` | `配置.py` | Prints the configuration in effect: cache folders, enabled sources, downloads on or off, language | — |
| `python tools/bgm.py <command>` | `bgm.py` | Unified entry point; commands use English names | Runs the selected tool |
| `i18n.py` and `i18n_catalog.json` | — | Interface language layer; field names, values, and prompts follow `tools/i18n_catalog.json` | English, Chinese, or Japanese interface |
| `python tools/check_i18n.py` | `check_i18n.py` | Checks which tool text or fields are missing from the translation catalog | Prints missing entries |
| `python tools/bgm.py demo [folder]` | `demo` | Offline: uses ffmpeg to make a 12-second test film and test tone, writes an English-field cue sheet, analyzes the tone, lays it, and self-checks it. Proves only that the install works | Files stay in the folder; if omitted, a temporary folder is created |
| `python tools/run_tests.py` | `run_tests.py` | Runs every `tools/test_*.py` suite on any system; exits nonzero if any suite fails | Offline test suites |
| `python tools/check_docs.py` | `check_docs.py` | Checks whether each section in the three language versions has the same number of table rows | Prints mismatches, if any |

The cue sheet format and the meaning of every field are documented in `references/07_cue_sheet_format.md`.

## How to run one film
```bash
cd <skill-directory>
python tools/bgm.py analyze-video 片.mp4 [--subs 片.srt]
python tools/bgm.py reactions "Song title" "Artist" --audience <audience-language> # Example: --audience en
python tools/bgm.py fetch "Song title" "Artist" --original-duration 153 # No need to fetch audio already on hand
python tools/bgm.py analyze-track <audio>
python tools/bgm.py find-repeats <audio> <second-to-align>       # When needed
python tools/bgm.py beat-match <video-analysis.json> <audio> --song-start 12.4 # Only if the film was already cut to a beat
python tools/bgm.py preview cue_sheet.json
```
The result is a preview (试听片). Do not publish until a person has listened from start to finish and approved it. The self-check always has `"approval_required": true` and `"human_approved": false`. Exit code 0 means only that zero hard faults failed; it does not mean the preview can be published. An automated pipeline must check these fields, and only a person may change them to record approval.

## Minimal example (no network or model needed)
`python tools/bgm.py demo [folder]` uses ffmpeg to generate a 12-second test film and a test tone, writes a cue sheet with English fields, analyzes the tone, lays it under the film, and self-checks it. It uses no network, model, or real music. Files stay in the given folder; if you omit it, the tool creates a temporary folder. This proves only that the install works.

## Speech detection model (optional)
Without subtitles, the lay tool uses PANNs to detect "which seconds contain speech" in the original audio; the track analysis tool uses it to estimate vocals. It needs:
- `pip install panns-inference` (also installs torch);
- Two files in the model directory (`~/panns_data` by default): `class_labels_indices.csv` (about 14 KB) and `Cnn14_DecisionLevelMax.pth` (about 312 MB). The PANNs project (Kong et al., audioset_tagging_cnn) released both publicly; get them from its release page. This skill neither includes nor automatically downloads them.
If the package is not installed or a file is missing, the tools state which file is missing and where it belongs. The lay tool then stops automatically protecting dialogue lines (台词): **for films with speech, supply subtitles or dialogue windows (`dialogue_windows`) yourself**. The report will warn you.

## Self-tests
`python tools/run_tests.py` runs every `tools/test_*.py` suite on any system. It exits nonzero if any suite fails.

`python tools/check_i18n.py` checks which entries are missing from the translation catalog.

`python tools/check_docs.py` checks whether every section in the three language versions has the same number of table rows.

## Rules for reading platforms
- Read public pages only. Do not log in or use any account. Leave an interval between requests. If a source returns 403, 429, or a verification page, do not touch it again in that run. Do not change disguise or bypass it.
- Fetched comments and lyrics belong to others. Keep them only in the reaction cache on your machine; do not commit or forward them.

## Platform terms

| Platform | What the tool does | What the terms / robots.txt say | Default |
|---|---|---|---|
| Wikipedia / Wikimedia | Reads articles and page views through the official API | The official API is publicly provided, with published use rules: identify yourself in the User-Agent and include contact details, do not make concurrent requests, and follow Retry-After on 429 | **On** |
| LRCLIB | Calls the public API for timed lyrics | The official documentation provides an open API with no key. It requires a self-identifying program name, request intervals, and following Retry-After on 429. It does not address copyright in the lyrics themselves | **On** (`lyrics` command) |
| YouTube | Searches for songs, reads top comments, and downloads audio through yt-dlp | The Terms of Service (2023-12-15 version) prohibit automated access to the service (except public search engines following robots.txt, or with prior written permission from YouTube); they prohibit downloading content unless the service explicitly provides that option or prior written permission has been obtained from YouTube and the rights holder. robots.txt disallows `/results` and `/comment` for all programs. The official YouTube Data API can read search results and public comments (key required; data may be stored for up to 30 days); this tool does not use it | Off |
| Bilibili | Requests the search API | The terms prohibit using bots, crawlers, or scripts to obtain data without written consent; robots.txt for `api.bilibili.com` and `search.bilibili.com` disallows `/` for all programs | Off |
| Know Your Meme | Requests the site's search page | robots.txt disallows `/search` for all programs; the terms prohibit accessing content through unauthorised technical means | Off |
| Melon | Requests the search page and comment endpoint | robots.txt for `www.melon.com` and `cmt.melon.com` disallows `/` for all programs; the terms prohibit copying or distributing information in the service without consent | Off |
| NetEase Cloud Music | Requests the web interface to read top comments | robots.txt prohibits only an unrelated path for general programs, but explicitly prohibits AI-training crawlers. An older terms page prohibits using the service through unauthorised third-party software; the current terms body was not read | Off (unclear) |
| Nico Nico Pedia | Reads article pages | robots.txt permits article pages (`/a/`) and requires `Crawl-delay: 5`; the site's rules body was not read | Off (unclear) |

This table reports what the terms say; it is not legal advice. Terms can change; this was read on 2026-11-30. Enabling a source that is off by default, or whose terms are unclear or prohibitive, is the user's own decision and responsibility.

Pages read:
- Wikimedia: <https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy/en>, <https://www.mediawiki.org/wiki/API:Etiquette/en>, <https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines>, <https://en.wikipedia.org/robots.txt>
- LRCLIB: <https://lrclib.net/docs.txt>, <https://github.com/tranxuanthang/lrclib>
- YouTube: <https://www.youtube.com/t/terms>, <https://www.youtube.com/robots.txt>, <https://developers.google.com/youtube/terms/api-services-terms-of-service>
- Bilibili: <https://www.bilibili.com/blackboard/protocal/licence.html>, <https://api.bilibili.com/robots.txt>, <https://search.bilibili.com/robots.txt>
- Know Your Meme: <https://knowyourmeme.com/terms-of-service>, <https://knowyourmeme.com/robots.txt>
- Melon: <https://www.melon.com/robots.txt>, <https://cmt.melon.com/robots.txt>, <https://info.melon.com/terms/web/terms1_1.html>
- NetEase Cloud Music: <https://music.163.com/robots.txt>, <https://music.163.com/html/web2/service.html> (older terms page; the current terms body was not read)
- Nico Nico Pedia: <https://dic.nicovideo.jp/robots.txt> (the site's rules body was not read)

## Language
The interface language is set by `BGM_LANG` or `lang` in the config: `en` (default), `zh`, or `ja`. The unified entry point is `python tools/bgm.py <command>`; `--lang ja` is also available. The original Chinese script files, such as `铺片.py`, also remain directly runnable. JSON fields accept English names and old Chinese names, including a mix. The program internals always use Chinese. In `zh`, fields and prompts are Chinese as before; in `en` and `ja`, field names, values, commands, and help are English or Japanese. In the self-check, about six in ten explanatory sentences on the author's test films were translated as complete sentences; the rest were output in Chinese as-is, not half translated. Output file suffixes remain Chinese: `.自查单.json`, `.铺片报告.json`, `.量.json`, and `.音乐轨.wav`. Sentences missing from `tools/i18n_catalog.json` are output in Chinese as-is. After changing a field or a Chinese sentence, run `python tools/check_i18n.py` to see what is missing. `--audience` means who the video is for, not the interface language; if omitted, it defaults to the interface language. For example, use `--audience en` for an English-speaking audience.

## What has been tested (as it is)
- Lay and self-check have run on about forty films (all three film types); fewer than ten were listened to and commented on by a person.
- Video analysis: "cut to the beat" was checked against only one trailer; speech detection found 5 of 7 dialogue lines in one film.
- Beat-matching (对拍): pairing a trailer with its own original audio reported 79% matched (a blind search usually found 39%).
- Reactions: the Chinese path has read over two hundred songs; English, Japanese, Korean, and Spanish were each run end to end for only one or two songs.
- **Not tested**: installation from scratch on a clean machine; Windows or Linux; long films (video and audio are read fully into memory, so films tens of minutes long use a lot of memory); how speed changes sound; voiceover in other languages.

## Known limitations
- **Cannot listen.** Every judgment comes from knowledge of the song and measured numbers.
- **Speech detection is not accurate enough:** it can miss quiet speech, speech covered by music, and sounds that do not count as speech ("shh"); it can also mistake vocals in music for speech. Provide subtitles when available.
- **Film type is a rough estimate:** it uses the share of the film with speech, so dialogue-heavy drama (戏) can be classified as voiceover. The cue sheet takes precedence.
- **Track section boundaries are imprecise:** accuracy is roughly within 1 second, and worse for quiet piano pieces. The self-check item "did it land on a boundary" is therefore only a warning.
- **Vocal detection in songs is unreliable:** a sung song may have a measured vocal share of 0.
- **Fullness only measures how filled the sound is:** it cannot measure character; each series must set its own ceiling.
- **Gradual transition detection is approximate:** it uses changes in colour distribution, is accurate to roughly half a second, and can mistake large camera moves for transitions. Beat-matching does not use it.
- **The beat-matching tolerance is borrowed:** a cut point counts as aligned if it is no more than 0.12 seconds early or 0.04 seconds late, based on broadcast audio-video sync standards and one trailer measurement.
- **Song changes do not add transition sound effects** (rises or impacts). Overlap requires spare audio at the start of the next song; otherwise the tool warns that the actual result is a hard cut.
- **Fetching audio uses only YouTube:** if an official release is absent, it can find only fan uploads or covers. It cannot rank an upload of the original with an honest title below an official upload; matching duration does not prove it is the original.
- **Reaction matching compares literal text.** Different translated and original titles can be marked unmatched; use the "fetched item" line as the reference.
- **Finished-film loudness of -14 LUFS** is a common streaming-platform reference value, not a requirement for every platform.
- **"Audible on a phone" uses a hard cutoff at 200 Hz:** real phones roll off gradually. This check only guards against "measured loud bass, but sounds quiet".
- **Texture measurement can detect roughness, not excitement:** it cannot measure a build-up followed by a burst.
- **Recordings with sharp accents** will have their accents reduced by four or five dB or more through limiting when brought to target loudness. The lay tool reports this; a person must decide.
- **Drama:** one dialogue line can hold the volume down for an entire segment. The lay tool names the line and how much lower the volume is.
- **Speech detection is loaded more than once in one workflow:** `analyze-video` and `lay` each detect the same original audio. Vocal detection, enabled by default when analyzing a song, is not reliable. This only makes the workflow slower; it does not affect the result.
- **Film type and beat alignment each have two separate methods.** `analyze-video` estimates film type roughly, while `lay` determines it for laying. `beat-match` compares matches with a blind search; `check` compares them with the random hit rate estimated from beat spacing. The numbers may differ; see each field description for what it means.
- **Films and audio are read fully into memory.** A film longer than half an hour may use several GB of memory; there is no chunked processing. Split long films yourself first.
