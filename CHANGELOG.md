# Changelog

## v0.14.0 (2026-12-05)

- **Method first.** `SKILL.md` (and the Chinese and Japanese versions) opens with “The method (by hand or in any tool)”: seven rules that make scoring work without the toolkit (read the film first; name one existing track, not a menu; speech stays on top; stop and breathe where the film does; one timed climax at most; listen start to finish before publishing; rights first). The `bgm` tools automate and check them. A new “Make it yours” section lists what a user can change: their own tracks and sources, levels, taste and rules, sound worlds, language and folders.
- **A malformed cue sheet gives one line, not a traceback.** `lay`, `check` and `preview` now check the cue sheet's shape before using it: an object at the top (not an array or a string), file paths as text, `segments` as a list of objects, `steps` as a list of objects, `dialogue_windows` as `[start, end]` pairs, and numbers where numbers belong (segment times, levels, `key_moment` and the rest). A wrong shape names the field and segment and exits with code 1, in English, Chinese or Japanese. A number written in quotes (`"12.5"`) is still accepted.
- **The demo clips no longer ship with the skill.** The two demo videos (10 MB) were copied into every install, plugin and Skills CLI included. They are now linked from tag `v0.13.2`; the demo write-up, the cue sheet and the offline `bgm demo` are unchanged. `docs/index.html`, a demo page that was never served (GitHub Pages is not on for this repository; the collection's page is millen-reels), is removed with them.
- The demo write-up said relative paths in a cue sheet were read from the folder the command runs in; since v0.13.1 they are read from the cue sheet's own folder. It now says so. The cue sheet format notes said “as before v0.14” for the same change; they now say v0.13.1.
- One version everywhere: `0.14.0` in the three `SKILL.md` titles, `.claude-plugin/plugin.json`, this file and the User-Agent the tools send (`VERSION` in `tools/config.py`; before, the titles said v0.13, the plugin 0.13.2 and the User-Agent 0.13). A test checks that they agree.
- `check_i18n.py` no longer lists 18 messages as unused: they are used through a computed id (`analyze_video.change_*`), a constant (`fetch.disabled_note`) or by the tests. It now counts those uses; no message was removed.
- `.github/dependabot.yml` keeps the GitHub Actions in the workflow up to date (weekly).

## v0.13.2 (2026-12-04)

- **One command form everywhere.** `SKILL.md` defines `bgm <command>` once at the top as short for `<skill>/.venv/bin/python <skill>/tools/bgm.py <command>` (`python3 <skill>/tools/bgm.py` without a `.venv`), and the seven steps, `references/`, `tools/README.md` and the tools' own messages now use it. Before, “Small tools” said to use the skill's `.venv` from any folder while the steps still said `python tools/bgm.py`, which works only from the skill folder.
- `AGENTS.md` names the environment exactly: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`, then `.venv/bin/python tools/bgm.py demo`.
- Where `references/08_step_details.md` and `tools/README.md` explain how to turn on YouTube, `allow_download` or `--i-have-rights`, they now add: only when the user says so in this conversation (hard rule 9).
- `tools/README.md` said the plugin route was not tried on a clean machine; it now agrees with `README.md` and v0.13.1: it was tried from a clean Claude Code profile. The Skills CLI route is still untried.
- The missing-package message gives Windows commands on Windows (`py -m venv .venv`, `.venv\Scripts\python`).
- `analyze-track` (and so `demo`) printed `vocal share Not measured (ModuleNotFoundError)` when the optional panns-inference package is missing; it now says the optional package is not installed, or that the optional model files are missing. The JSON fields are unchanged.

## v0.13.1 (2026-12-04)

- **Only the user turns downloading on** (new hard rule 9): the agent never passes `--i-have-rights`, sets `allow_download` or adds a source on its own; it does so only when the user says so in the conversation.
- `SKILL.md` says to run the tools with the skill's own `.venv/bin/python` and to install missing packages there; the missing-package message says how.
- The demo notes named the wrong licence (MIT); they now say Apache-2.0, like `LICENSE`.
- `tools/README.md` explains why the config folder keeps the old name.
- `SKILL.md` front matter: the licence field said MIT; it now says Apache-2.0, like `LICENSE`. The description was 1,167 characters, over the 1,024 that skill loaders accept; it is now shorter and says the same things. The release check now fails on either.
- The plugin route was tried from a clean Claude Code profile: it installs, and the offline demo runs from the installed copy.
- **Relative paths in a cue sheet are read from the cue sheet's own folder**, so the tools can be run from anywhere. Before, they were read from the folder the command ran in, while `SKILL.md` said to run from the skill folder: an agent that did both could not find the film, or wrote the preview into the skill (inside the plugin cache, for a plugin install). A path that exists only relative to the current folder still works. A web address in a cue sheet is no longer handed to ffmpeg; it is treated as a local path.
- **`SKILL.md` is less than half as long** (41 KB to 19 KB), so an agent loads less before it starts. It keeps the priorities, bottom lines, hard rules, the two directions, the three film types, the five layers and the seven steps in short form. The full checklists, tables and templates moved word for word to the new `references/08_step_details.md` (rights and sources, the four-layer tables, the film-type table, the film profile template, fetch results, the design table, the self-check table and rationale template, what each tool cannot measure). The language note points to `tools/README.md` for older Chinese names. Hard rule 8 says what a `Pass` line in the self-check means.
- Issue form: links for security reports and for the millen-reels collection.

## v0.13 (2026-12-03)

**Licence**
- **Apache-2.0** (was MIT), the same licence as the other millen skills (millen-vfreel, millen-plotreel). It adds an explicit patent grant. It still covers this repository, not the music you use.

**Working with the other millen skills**
- Part of the **millen-reels** collection with millen-plotreel and millen-vfreel. Each works alone. README and SKILL have a section on using them together; the commands and files millen-vfreel relies on are listed in the collection's `CONVENTIONS.md`.
- `<out>.self_check.json` has a new `machine` block whose names and values do not change with the interface language (failed and unmeasured hard-fault numbers, film type, approval flags). Existing fields, Chinese ones included, are unchanged.
- A song that may be used only inside a platform now has a written hand-off: `platform_music.json` (format in `references/07_cue_sheet_format.md`), and the film is delivered without music.
- `lay` writes mp4 and m4a with `+faststart`, so the file can start playing before it has fully downloaded.

**Name and installation**
- **Renamed to `millen-tunereel`** (was `bgm-director`). The command (`python tools/bgm.py`), the `BGM_*` environment variables and the config and cache folders (`~/.config/bgm-director/`, `~/.cache/bgm-director/`) keep their names, so existing setups keep working.
- **Three ways to install**: as a Claude Code plugin (`.claude-plugin/plugin.json` and `marketplace.json`), through the Skills CLI (`npx skills add`), or by cloning. `AGENTS.md` tells an agent how to set the skill up. The plugin manifests pass `claude plugin validate`; the first two routes have not yet been tried on a clean machine.

**Demo**
- **Demo on a real film** (`docs/demo/`): seventy seconds of the open film *Caminandes 2: Gran Dillama* (CC BY 3.0) scored with "Sneaky Snitch" by Kevin MacLeod (CC BY 4.0), next to the film's own soundtrack, with the cue sheet, the self-check output in three languages and a list of what the demo does not show.
- **Demo page** (`docs/index.html`): the two clips playable side by side, in three languages.

**Tools**
- A wrong path, a broken cue sheet or a missing required field now gives one line saying what is wrong, not a traceback (`BGM_DEBUG=1` shows the traceback). A missing Python package is reported the same way.
- `demo -h` and `config -h` print help (`demo -h` used to create a folder called `-h`). Help and usage lines name the command (`bgm.py analyze-video`), not the module file.
- `--lang` works before or after the command; an unknown language or an unknown name in `sources` is reported instead of ignored.
- `analyze-track` checks for the two speech-model files before loading the library, so that library can no longer fetch them by itself, and its start-up lines no longer appear in the output.
- `lay` no longer warns that the film's original audio clips when that audio is muted. `analyze-video` no longer leaves an empty folder behind when the film does not exist.
- English and Japanese output shows labels instead of internal tokens for check categories (`hard fault`, `reminder`, `fit`, `design`), statuses, sources and languages. Values you write in a cue sheet keep their token (in Japanese: label plus token). English output has no full-width punctuation; `check_i18n.py` rejects it.
- Chinese messages no longer name the removed scripts (`铺片.py`, `量歌.py`, `找重复.py`, `取反应.py`) or the old `.量.json` file name. The Chinese JSON field names and values are unchanged.
- New offline suite `tools/test_bgm.py` for the entry point. CI also runs Python 3.11 and 3.13 on Linux, runs the demo in Chinese and Japanese, and fails if a check leaves files behind.

**Documents**
- A full read-through of all three languages against the code: six cue sheet fields that the code reads were missing from `references/07_cue_sheet_format.md` (`film_analysis`, `beat_match_early_s`, `beat_match_late_s`, `beat_match_jump_cuts`, `song_change_seam_s`, `voiceover_above_music_max_db`); two tables in `references/06` did not render; statements about what was tested, about defaults and about the printed status labels now agree across files; the README sample output is from a real run.
- README: badges, an Install section, and a line in "Honest status" about the untested install routes.

## v0.12 (2026-11-30)

The tools are now written in English, every message exists in three languages, and the licence is MIT.

**English code**
- File names, functions, variables, internal field names and enum values are English: `lay.py`, `check.py`, `analyze_video.py`, `reactions.py` and so on. The Chinese-named scripts are gone; use `python tools/bgm.py <command>`.
- Output files have English names: `<out>.lay_report.json`, `<out>.self_check.json`, `<out>.music.wav`, `<audio>.analysis.json`, `<audio>.lyrics.json`, `_bgm_analysis_<name>/video_analysis.json`, `contact_sheet_N.jpg`. Files written by earlier versions under their Chinese names are still found and read.
- Still accepted, so nothing an existing user has breaks: Chinese field names and values in cue sheets (mixed with English if you like), the Chinese option aliases (`--观众`), Chinese keys in the config file, and old caches.
- With `lang: zh`, the JSON the tools write is byte-for-byte what v0.11 produced, and so was the printed text when this was checked (both versions run on six films, every line and every file compared). Since then a few Chinese sentences that still named the removed scripts have been corrected; see "Unreleased".

**Messages**
- Every sentence the tools show has an id and an English, a Chinese and a Japanese template in `tools/i18n_catalog.json` (about 500 messages). The earlier approach, translating finished Chinese sentences after the fact, covered about six in ten self-check sentences; that gap is closed.
- `python tools/check_i18n.py` now checks that each id exists in all three languages with the same placeholders, that each call passes exactly those, and that no CJK text is left in the code apart from option aliases and data used to match what other sites publish.

**Licence**
- MIT (was a non-commercial research licence). The licence covers this repository, not the music you use.

**Documents**
- README: two new sections, "What is different about it" and "Where it is useful", in all three languages.
- All documents updated for the new file and command names, and every line of the Chinese and Japanese versions checked against the English.

## v0.11 (2026-11-30)

Three languages, English first; platform terms checked; safer defaults.

**Languages**
- Documentation in English (authoritative, in place), Chinese (`zh/`) and Japanese (`ja/`). `tools/check_i18n.py` and the maintainer's packaging step check that the three stay in step.
- One English entry point: `python tools/bgm.py <command>`. English flag names everywhere; the old Chinese flags and script names still work.
- Cue sheets, reports and self-checks: English field names and enum values are accepted on input (mixed with Chinese if you like) and written on output. Interface language: `BGM_LANG` or `lang` in the config (`en` default, `zh`, `ja`). With `zh`, output is byte-for-byte what it was before.
- The measuring code still works in Chinese internally. `tools/i18n.py` translates at the edges from `tools/i18n_catalog.json` (about 400 field names, 76 values and 400 message templates). A sentence the catalog does not cover is printed in Chinese rather than guessed at.
- `--audience` now defaults to the audience of the interface language instead of always Chinese.
- New `references/07_cue_sheet_format.md` (and `zh/`, `ja/`): every cue sheet field with examples; it used to live only in a Chinese docstring.
- `lay` warns about field names it does not know (usually a typo) instead of silently ignoring them.
- The English and Japanese documents were checked section by section against the Chinese originals by a second pass; the corrections it proposed were applied.

**For a first-time reader**
- `python tools/bgm.py demo`: an offline run with a generated test film and tone that proves the install works. `python tools/run_tests.py` runs every offline suite on any OS; `python tools/check_docs.py` checks that the three languages have the same sections and tables.
- English help for every command and option; `lay`, `check` and `preview` print usage when called without a cue sheet.
- The self-check file always carries `"approval_required": true, "human_approved": false`. Exit code 0 means no hard fault failed, not "publishable".
- Field values are mapped between languages only under fields that hold an enum; notes you type are never rewritten. Writing one field twice (English and Chinese name) is an error instead of a silent overwrite.
- Output is forced to UTF-8, so legacy Windows code pages no longer crash on CJK text.
- README rewritten; cover image and a seven-step diagram in three languages; CONTRIBUTING, SECURITY, issue and pull-request templates; a CI workflow that runs the offline suites on Linux, Windows and macOS.

**Platform terms** (read 2026-11-30; see "Platform terms" in `tools/README.md`)
- `yt-dlp` is no longer installed by default; it is needed only if you turn the `youtube` source on. There is no "all sources" shortcut: each source is named individually.
- New `sources` setting. Only Wikipedia is on by default (LRCLIB lyrics are also permitted and stay on). NetEase, Bilibili, YouTube, Melon, Niconico Pedia and Know Your Meme are off until the user turns them on: their terms or robots.txt forbid automated reading, or could not be read.
- `fetch` goes through YouTube, so it is off by default too. The default route is now an audio file you supply. The previous wording ("confirm you hold rights to the song, then download") was not enough: YouTube's terms require YouTube's own permission to download.
- A source that is off returns `source_off` and is never cached as "nobody knows this song".
- For a Chinese audience, when NetEase is off the tool reads Chinese Wikipedia instead (weak evidence for mainland audiences).
- New `contact` setting, sent in the User-Agent to Wikipedia and LRCLIB as their rules ask.

**Fixes**
- `analyze-video`: the per-frame refinement of cut times never received frame timestamps (ffmpeg log level hid them) and always fell back to an estimate. It now reads them. On constant-frame-rate test films the results are unchanged.
- Docs: "fullness" is now described as what the code measures (share of time-frequency cells within 30 dB of the loudest cell *in the stretch measured*), so values from different stretch lengths are not comparable.

**Known, not done**
- The speech model is loaded more than once per run; vocal detection in `analyze-track` is unreliable and on by default.
- Film type and "cuts on beats" are each judged in two places by different rules.
- Whole films and tracks are read into memory; no chunking for long videos.
- Windows and Linux untested. No preview has been made for a non-Chinese audience.
- YouTube's official Data API (the permitted way to read search results and comments) is not wired in.

## v0.10 (2026-11-30)

Tidied for publication: layering, contradictions removed, gates added, tool bugs fixed.

- **Layers.** The main file keeps only what is the same for everyone; one user's taste and one project's numbers moved to a private folder. Three empty templates.
- **Gates.** Audio fetching searched only, without downloading, unless enabled; every self-check carries "release status: awaiting a human listen".
- **Contradictions removed** between the main file and the references (ten of them: when to go online, what decides a pick, default full-length scoring, meme songs, which version to fetch, how film types are defined, where the level numbers come from).
- **Tools.** Config file instead of hard-coded paths; per-source status and expiry for cached reactions; API errors no longer recorded as "no such song"; lyrics timing is no longer shifted automatically; `lay` reports unprotected speech; non-zero exit code on hard faults; five offline test suites.

## Earlier

v0.1–v0.9 grew inside the author's own projects. Their notes are not part of the public version.
