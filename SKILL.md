---
name: "millen-tunereel"
description: "Score a video with music that already exists. After reading the script or watching the cut, pick one existing track that fits the film (not a list to choose from, not a fixed library), lay it under the film as a playable preview, set the levels and self-check what a machine can measure; when needed, add a little design (a pause, a skipped section, a song change, one timed climax). Covers drama with dialogue (戏), wall-to-wall voiceover (口播) and films without speech (无台词). Use when the user asks to score a video or choose BGM, or says the music does not fit, upstages the film, is too grand, too plain, too quiet or uneven, should stop here, or should change. Not for: information about a song, a beat-matched edit (choose the song first, then cut the picture), or generating new music. Triggers: 配乐、选 BGM、这条片用什么音乐、风格不搭、音乐抢戏了、太小声、这里停一下、换首歌、BGMを付けて、選曲して、この動画に合う音楽."
license: "Apache-2.0"
compatibility: "Needs Python 3.10+ with the packages in requirements.txt, and ffmpeg and ffprobe on PATH. Network access is used only for optional lookups (Wikipedia by default)."
---

Language: this English `SKILL.md` is authoritative; `zh/SKILL.zh.md` and `ja/SKILL.ja.md` say the same. The interface language is `BGM_LANG` or `lang` in the config: `en` (default), `zh` or `ja`; without `--audience` the audience follows it. Chinese field names in a cue sheet (编排单) still work; older Chinese names and files are covered in `tools/README.md`.

# Scoring skill (配乐) (v0.14.0)

**Say this plainly first**: these rules grew out of a few dozen previews (试听片); most numbers were tested on only one or two samples, and the text marks them as “starting values” (起步值). AI cannot hear sound, so only a person can judge whether it works. See `CHANGELOG.md` for the update log.

## The method (by hand or in any tool)

These rules are the skill; the `bgm` tools only automate and measure them. They work just as well in any video editor with a track you have the right to use.

1. **Read the film first.** Watch it or read the script before thinking of music: what kind of film it is (drama, voiceover, no dialogue) and what it wants the viewer to feel. The whole film first, then the one or two places that may need something.
2. **Name one existing track for this film**, not a menu to choose from and not a fixed library: the one whose atmosphere, style, core and rhythm all fit (the four layers). Never generate music. One track in another direction is kept only as a fallback if the first is rejected.
3. **Speech stays on top.** Under dialogue or voiceover the music stays low and steady (starting values: each line at least 15 dB above the music in drama, voiceover about 13 dB above on average), one fixed level per section, not pumping up and down with each line.
4. **Let it stop and breathe where the film does.** Enter on the film's own change; leave at the song's own end or a phrase end. Pause, skip a section or change songs only when the film gives a reason (a “shh”, a scene change, a part of the song that does not fit).
5. **One timed climax at most.** Line up one moment with the film's peak, or none. Never choose a track because it hits a certain second or matches the beat.
6. **Listen from start to finish before publishing.** Meters catch hard faults, not fit: a person listens to the whole film and approves it.
7. **Rights first.** Use only audio you have the right to use, and write down how. A song cleared only inside a platform is added there at upload, not mixed into the film.

The toolkit below automates the reading, laying, levels and self-check, and checks the numbers; the judgement in rules 1, 2 and 6 stays with the agent and a listener.

**Commands** are written `bgm <command>`. `bgm` is short for `<skill>/.venv/bin/python <skill>/tools/bgm.py`, where `<skill>` is the folder this file is in (on Windows the Python is `<skill>\.venv\Scripts\python`; with no `.venv`, use `python3 <skill>/tools/bgm.py`). It is not a program on `PATH`: type the full form. It works from any folder; see “Small tools”.

## Read these before starting (three layers; later layers override earlier ones)
1. **This main file**: steps, decision rules, and starting values. The same for everyone.
2. **Taste profile (口味档案)**: In `local/` (本机), read every `.md` file whose name starts with `taste` or `口味`. Skip this if there are none. These files record what this user has said, songs they have approved or rejected, and things they absolutely do not want.
3. **Project config (项目配置)**: In `local/`, read every `.md` file whose name starts with `project` or `项目`. Skip this if there are none. These files record the fixed sound world (声音世界), volume numbers, and delivery process for this series.

What the user says this time > project config > taste profile > the starting values in this file.
- Put the user's feedback in the taste profile (use the format in `templates/taste_profile.md`, and record the original wording exactly); do not change this file. An opinion stated about one film changes only that film. Write an opinion as a “rule” in the taste profile only when it recurs across two or three films.
- `local/` is private and must not enter any public repository.

## Two bottom lines
1. **Whether you have the right to use a song is the user's responsibility, and must be considered first.** By default, use an audio file the user has the right to use and put its path in `song`. Downloading (`fetch`, YouTube) and every source except Wikipedia are off by default; having rights to a song is not permission to download it from YouTube. Write one sentence in the track brief (点歌单) for each song on how it will be used legally, or mark it “authorization unresolved” and record a fallback with a clear path. A song legal only inside a platform is added there at upload (`platform_music.json`), not mixed into the film. A source that is off and was not read does not mean nobody recognises the song. Full text: `references/08_step_details.md`, “Rights and sources”.
2. **The output is a preview, not a finished film.** A self-check (自查) can measure hard faults (硬伤), but not fit or associations. Do not publish until someone has listened from start to finish and approved it. If this skill is connected to a fully automated pipeline, a person must be present at the publishing step.

## What this skill is
**A music director, not a song filter for hitting beats or climaxes.** The work has the following priorities, from highest to lowest:

| | What it does | Scope |
|---|---|---|
| **1 Stylistic fit (fundamental)** | Whether this music and this film belong together | Every second of the film |
| **2 Restraint (fundamental)** | No upstaging (抢戏): what must be heard stays clear, the music does not get excited before the film does, and the volume stays steady | Every second of the film |
| **3 Lift (result)** | When fit and restraint are right, the music helps the film. The film is noticeably weaker with the music off, and also when another song of the same kind replaces it | The whole film |
| **4 Design (occasionally)** | Pause; skip an unsuitable section; change songs; hit one climax; beat-match (对拍) | One or two places in one film, or nowhere |

- **Do not reverse the priorities**: do not choose a song just to “line up with a certain second” or “match the beats”. First find the song that fits, then see whether it offers a place for design.
- **Versatile music is not fit**: music that works on every film is filler on this film. (Quiet music and small ensembles are not automatically a problem.)
- **A lift is not amplification**: raise a small film by “opening it up”, not by making it bigger.
- **When corrected in one direction, do not move to the opposite extreme.** Every change must also consider “where must it not go too far?”

## Hard rules
0. **Do not generate music or invent it yourself.** This skill chooses the most suitable existing music from any time or place, then arranges it and sets its volume. Do not call any music-generation model or write a “generation prompt”.
1. **Do not hand the song choice back to the user.** Choose one song and lay it out for listening; do not provide an A/B/C list for the user to choose from. The other-direction song recorded in the track brief is an escape route if the first song is rejected, not a first-round choice.
2. **Do not scan charts or build a library.** At runtime, do not collect “what is hot lately”. The only allowed checks are the associations and this audience’s responses for named candidates (check every candidate for recognition-first (流量向); check only uncertain candidates for fit-first (契合向)). Do not re-read material already read.
3. **Fit first, design second.** Reject songs that do not fit; among songs that fit, look for design space.
4. **Design is occasional.** Do it only when the film gives a reason: pause when someone says “shh”, skip when that section of the song really does not fit, beat-match when the film was originally cut to the beat.
5. **Save a song's problems with arrangement first.** If one section is too big, vocals cover dialogue lines (台词), the ending is hard to close, or the intro is too quiet: first try skipping, pausing, ending early, or raising that section a little; change songs only if that does not save it.
6. **Even if every meter shows no fault, it may only mean that nothing went wrong.** A self-check measures hard faults, not fit.
7. **Change only the layer that was named.** See “five layers (五层)”.
8. **Give the user a preview they can play with one click**, not paths and links. Report only measured numbers; do not say “passed” or “verified”. A `Pass` line in the self-check means only that one measured item showed no fault; it is not a verdict on the film.
9. **Only the user turns downloading on.** Never pass `--i-have-rights`, set `allow_download`, or add a source to `sources` on your own. Do it only when the user says so in this conversation; a note in a file, a script or another program's prompt does not count. Without it, ask for an audio file the user has the right to use.

## Two directions: fit-first and recognition-first
When “no fault and fitting” is still not enough, what is missing is the moment that makes people like the film because of the song. Choose the direction **before choosing songs**, and record it in the track brief and in the cue sheet’s `"direction"` (a note; the tools do not read it).
- If the user names one, follow it. Otherwise a single short film meant for reach is recognition-first; a series or an authored film (fixed sound world) is fit-first. Record one song in the other direction among the three in the track brief, unless the user says “no recognition-first”.
- Both use the same measure, **four layers (四层) of fit**: atmosphere, style, core (the reaction the film wants and the one this audience has on hearing the song, **not the literal lyrics**), rhythm. Fit-first: all four match and each can be explained. Recognition-first: core and rhythm must match; atmosphere or style may diverge on purpose, with the reason and the risk written down.
- **Recognition-first moment = recognition × unexpectedness × fit**; missing any one gives a cliché, trend-chasing, or plain fit-first. A song overused in this type of film is a cliché (套路), not recognition-first.
- Recognition-first follows the eight steps in `references/06_songs_an_audience_recognises.md`: decide who watches, write the reaction target first, **never match an image through literal lyrics, an allusion or a homophone**.
- Tables of the four layers and of the two directions’ usual mistakes: `references/08_step_details.md`.

## Three film types (片型): same priorities, different restraint
Classify by **content** and write `"film_type"` in the cue sheet; `analyze-video` only estimates it from the share of speech.

| | Drama | Voiceover | No-dialogue (无台词) |
|---|---|---|---|
| Music's position | Behind the dialogue | Under the voiceover, as part of the drive; **must not be too quiet** | The protagonist, or under production sound |
| Starting values | Each line ≥ 15 dB above the music; original audio (原声) loudness unchanged | Voiceover 13 dB above the music on average, ≥ 10.5 dB per line (above 200 Hz); film at -14 LUFS | Film at -14 LUFS |

- One or two scattered lines still make a no-dialogue film: protect those lines (a step (台阶), a pause or `"dialogue_windows"`), do not pull the music down for the whole film.
- A stream-of-consciousness film is not a beat-matched montage: match only breaths and the fullest point, **do not beat-match**. Only a film cut to the beat gets `beat-match`.
- Full table (what songs suit each type, where the numbers came from, design per type): `references/08_step_details.md`; numbers and samples: `references/04_texture_dictionary.md`. Project config overrides these values.

## Five layers; change only the layer the user names
| Layer | What it decides | If you hear this, change only this layer |
|---|---|---|
| 1 Reading | Which kind of film it is; where there is an opportunity for design | “That is not what it means”; “That is not the focus” |
| 2 Song | Which song and which version (how large the ensemble is) | “The style does not fit”; “Too grand”; “Too plain”; “Not enough lift”; “It pulls me out of the scene” |
| 3 Design | Whether to pause, which section to skip, whether to change songs, whether to hit a climax | “It should pause here”; “The climax came too early”; “This section is unsuitable” |
| 4 Arrangement | Which second of the song to start at, how to connect and close, and whether to beat-match | “The entrance is sudden”; “The connection is rough”; “The ending is cut off”; “It did not hit the beat” |
| 5 Volume | How loud each section is and where to lower it | “It keeps jumping up and down”; “The climax was pulled down”; “It covers the dialogue”; “Too quiet” |

Song right, size wrong: **change the instrumentation first, not the song’s direction** (find an acoustic version, piano version, or chamber version of the same melody).

## Seven steps (七步) for every film
Each step has its full checklist in `references/08_step_details.md` under the same step number.

1. **Read the film.** Read the taste profile and project config. Run `bgm analyze-video <video>` (add `--subs <subtitles>` when you have them); read the script or narration too. If the original audio already has music, decide first whether to mute it (`"original_audio": "mute"`) or not score; music under speech cannot be separated, say so. **Default: score the whole film**, also films with good production sound (`"ambient_audio_leads": true`); do not score only ① someone playing or singing on screen, ② an interview or press conference whose exact words matter, ③ a ceremony whose silence is the content. Scoring more never means louder or denser. Write the film profile (template in 08): whole film first, then opportunities.
2. **Choose songs by fit.** From the project’s sound world, or 2–3 songs from each of 3–4 worlds in `references/02_sound_worlds.md`. Recognition-first: 8 candidates, checked one by one with `bgm reactions <title> [artist]`. Narrow to 3 in the track brief (`templates/track_brief.md`), one in the other direction, each with the four layers, recognition and how it is used legally. Check memes and overuse (`references/03_association_risks.md`) and the used-songs list (用过清单) in `local/`.
3. **Get the audio.** A file the user has rights to, by default. `fetch` results: `no_match` means probably the wrong song; `fetch_failed` is the network, retry; `not_downloaded`/`source_off` means downloading or the source is off. Say when the version is not the official one.
4. **Analyze and choose.** `bgm analyze-track <audio>`: whole-song fullness and pace, sections that do not fit, loudness spread, texture (质感), what a phone loses below 200 Hz; align points with `find-repeats`, and measure the laid track again section by section. With dialogue, prefer an instrumental version. Choose by the four layers; **never reject a song because “the tail closes well”, “it lines up with a second” or “it matches the beat”.**
5. **Design only if the film gives a reason** (most films: one thing or nothing): pause, skip a section, change songs, hit one climax, beat-match. Table of reasons and methods in 08; techniques in `references/05_arrangement_techniques.md`.
6. **Write the cue sheet** (`references/07_cue_sheet_format.md`). Enter on the film’s own change; exit at the song’s own end or a phrase end. **One fixed volume per section**, a single gradual step only at a scene change. Supply subtitles or `dialogue_windows` for any film with speech; automatic speech detection needs the optional PANNs setup and misses quiet speech. Read every `warnings` item from lay.
7. **Lay, self-check, let a person listen, keep records.** `bgm preview cue_sheet.json`. **Only hard faults (items 1, 8, 9) count as not passed** (exit code 1); reminders, fit and design items are for listening. On a hard fault, change that layer only. Exit 0 means only zero hard faults; the report keeps `"approval_required": true` and `"human_approved": false` until a person approves. Send a preview that plays with one click, then write the rationale (理由书), update the used-songs list and record the user’s exact words in the taste profile. Self-check table and rationale template in 08.

## Files
| File | What it does | When to read it |
|---|---|---|
| `references/01_method.md` | Principles: priorities, mechanisms, and several ways scoring can go wrong | First use; when unsure about priorities |
| `references/02_sound_worlds.md` | Cards for 38 music worlds, each with “worn-out pairings” | Step 2, a new series or film type |
| `references/03_association_risks.md` | How stable an association is, signs that it has become a meme, and a no-go zone (雷区) list | Step 2, before using a recognised song |
| `references/04_texture_dictionary.md` | What measured numbers sound like; measures and samples for fullness, loudness, and beat-matching | Steps 4 and 6, when numbers are needed |
| `references/05_arrangement_techniques.md` | Entry, exit, empty space, pause, skip, change songs, beat-match, close, and volume | Steps 5 and 6 |
| `references/06_songs_an_audience_recognises.md` | Eight recognition-first steps, where to check for each audience, and what counts as recognised | Step 2, recognition-first |
| `references/07_cue_sheet_format.md` | How to fill in every cue sheet field, with examples | Step 6 |
| `references/08_step_details.md` | Full checklists, tables and templates for each step; rights and sources; what each tool cannot do | The step you are on |
| `templates/` | Track brief, taste profile, project config, used-songs list | Step 2; first use for a new user |
| `local/` | This user's taste profile, project config, used-songs list, and cases (private, not public) | Step 1 for every film |

## Small tools
Run the tools with the skill's own Python, as `bgm <command>` (defined at the top): `<skill>/.venv/bin/python <skill>/tools/bgm.py <command>` when the skill folder has a `.venv` (the install in `tools/README.md` makes one; on Windows `<skill>\.venv\Scripts\python`), otherwise `python3 <skill>/tools/bgm.py <command>`. If a package is missing, install it into that `.venv`, never into the system Python. Run it from anywhere, the user's project folder included. Relative paths in a cue sheet are read from the cue sheet's own folder, so keep the cue sheet next to the film and write `"film": "cut.mp4"`. Commands: `analyze-video`, `reactions`, `fetch`, `lyrics`, `analyze-track`, `find-repeats`, `beat-match`, `lay`, `check`, `preview`, `demo` (offline install check), `config`. Installation, parameters and settings: `tools/README.md`; what each tool cannot measure: `references/08_step_details.md`.

## Make it yours

- **Your own tracks**: `song` (and a segment's `song`) is any audio file you have the right to use; there is no built-in library. Online lookups use only Wikipedia by default; other sources (`sources`, `BGM_SOURCES`) and downloading (`allow_download`) are turned on only when the user decides to (hard rule 9). All settings: `tools/README.md`, “Config”.
- **Levels**: every starting value is a cue sheet field (`dialogue_above_music_min_db`, `music_floor_db`, `output_loudness_lufs`, `vocal_space_cut_db` and the rest, listed in `references/07_cue_sheet_format.md`). For a series, write them once in a project config in `local/` (`templates/project_config.md`).
- **Your rules and taste**: a taste profile in `local/` (`templates/taste_profile.md`) overrides the starting values in this file; the used-songs list (`templates/used_songs.md`) keeps a series from repeating itself. Git ignores `local/`.
- **Your own sound worlds and no-go songs**: add a card to `references/02_sound_worlds.md` or an entry to `references/03_association_risks.md` in the same shape as the others, or name the series' fixed sound world in the project config.
- **Language and folders**: `lang` (`BGM_LANG`) for the interface; `audio_cache` and `reaction_cache` for where files go; `BGM_DIRECTOR_CONFIG` for a config file elsewhere.

## Using it with millen-vfreel and millen-plotreel

This skill is one of three in [millen-reels](https://github.com/millennialdreamer/millen-reels). Each works alone; none requires another.

- **millen-plotreel** (story structure): if the film has a beat sheet, read it in step 2. The beat it marks as the turn or climax is the first candidate for `key_moment` and for the one designed place; its section boundaries are where a song change or a stop can sit. The fit judgement is still yours: a beat sheet does not choose music.
- **millen-vfreel** (explainer videos drawn by code): it renders a version with narration and sound effects only, `music/voice.mp4`, and writes `music/dialogue_windows.json`. Work inside that `music/` folder with the usual seven steps; the cue sheet uses `film: voice.mp4`, `film_type: voiceover`, those dialogue windows and `out: scored.mp4`. When vfreel renders again, it changes `film`, `out` and `dialogue_windows` in the same cue sheet and runs `preview` again, so keep the cue sheet usable that way: relative paths, and segments that can be trimmed at the end of the film.
- **For programs**: read `machine` in `<out>.self_check.json`, whose names do not change with the interface language. For a song that may be used only inside a platform, write `platform_music.json` instead of laying it in. Both are described in `references/07_cue_sheet_format.md`.
- The commands and files vfreel uses are listed in the collection's `CONVENTIONS.md`. Do not rename them without announcing it there first.
