---
name: bgm-director
description: A method and set of decision rules for automatically scoring (配乐) a video—after reading the script or watching the film, choose one existing piece of music that fits the film instead of asking a person to choose or limiting the search to a fixed library, then lay it under the film as a playable preview; when needed, do a small amount of design (pause, skip an unsuitable section, change songs, or hit one climax). It covers three film types: drama (戏) with dialogue, voiceover (口播) from start to finish, and no-dialogue (无台词) films (stream of consciousness, film edits, scenery, silent films). Use it when the user asks for “配乐”, “选 BGM”, “这条片用什么音乐”, “风格不搭”, “音乐抢戏了”, “太宏大/太素/忽高忽低/太小声”, “这里停一下”, or “换首歌”. Do not use it when the user only asks for information about a song, wants a beat-matched video (choose the song first, then edit the images), or wants a new piece of music generated. Triggers in Chinese and Japanese: 配乐、选 BGM、这条片用什么音乐、音乐抢戏了、BGMを付けて、選曲して、この動画に合う音楽。
license: Non-commercial research license (see LICENSE)
compatibility: Needs Python 3.10+ with the packages in requirements.txt, and ffmpeg and ffprobe on PATH. Network access is used only for optional lookups (Wikipedia by default).
---

Language: this is the authoritative English `SKILL.md`; the Chinese version has the same content. Chinese script names, parameter names, and JSON field names still work (`python tools/铺片.py 编排单.json`) and use the same program as the English form (`python tools/bgm.py lay cue_sheet.json`). The interface language is set by `BGM_LANG` or `lang` in the config and can be `en` (the default), `zh`, or `ja`; to use Chinese, set `BGM_LANG=zh` or write `"lang": "zh"` in the config file. If `--audience` is omitted, the audience defaults to the interface language.

# Scoring skill (配乐) (v0.11)

**Say this plainly first**: these rules grew out of a few dozen previews (试听片); most numbers were tested on only one or two samples, and the text marks them as “starting values” (起步值). AI cannot hear sound, so only a person can judge whether it works. See `CHANGELOG.md` for the update log.

## Read these before starting (three layers; later layers override earlier ones)
1. **This main file**: steps, decision rules, and starting values. The same for everyone.
2. **Taste profile (口味档案)**: any `.md` file in `local/` whose name starts with `taste` or `口味`, if it exists. It records what this user has said, songs they approved or rejected, and things they absolutely do not want.
3. **Project config (项目配置)**: any `.md` file in `local/` whose name starts with `project` or `项目`, if it exists. It records the fixed sound world (声音世界), volume numbers, and delivery process for this series.

What the user says this time > project config > taste profile > the starting values in this file.
- Put the user's feedback in the taste profile (use the format in `templates/taste_profile.md`, and record the original wording exactly); do not change this file. An opinion stated about one film changes only that film. When the same opinion appears on two or three films, write it as a “rule” in the taste profile.
- `local/` is private and must not enter any public repository.

## Two bottom lines
1. **Whether you have the right to use a song is the user's responsibility, and must be considered first.** This skill selects from existing music, much of it copyrighted recordings. If you lay (铺片) it under a film and publish it, a platform may mute it, take it down, limit its reach, or a rights holder may contact you; being short, non-commercial, or using only one section does not guarantee safety. `fetch` uses YouTube. By default, it is off: when the `youtube` source is not enabled, it returns `source_off` (exit code 4) without searching or downloading. By default, use an audio file you have the right to use and put its path in `song` in the cue sheet (编排单). To use `fetch`, add `youtube` to `sources` to search. To download, also set `allow_download: true` or pass `--i-have-rights` for that run. Having rights to a song does not by itself give permission to download it from YouTube; YouTube's terms require permission from YouTube as well. Write one sentence in the track brief (点歌单) for each song saying “how I plan to use it legally”; if you cannot write one, mark it “authorization unresolved” and record a fallback song with a clear authorization path. Popular songs that are legal only inside a platform must be added with the platform's own feature during upload, not mixed into the finished film. By default, reactions read only Wikipedia; LRCLIB is also enabled when fetching lyrics. Other platform sources are off by default; see “Platform terms” in `tools/README.md` for the reasons. A disabled source that was not read does not mean nobody recognises the song.
2. **The output is a preview (试听片), not a finished film.** A self-check (自查) can measure hard faults (硬伤), but not fit or associations. Do not publish until someone has listened from start to finish and approved it. If this skill is connected to a fully automated pipeline, a person must be present at the publishing step.

## What this skill is
**A music director, not a song filter for hitting beats or climaxes.** The live hierarchy, from largest to smallest:

| | What it does | Scope |
|---|---|---|
| **1 Fit (this)** | Whether this music and this film belong together | Every second of the film |
| **2 Restraint (this)** | No upstaging (抢戏): what must be heard stays clear, the music does not get excited before the film does, and the volume stays steady | Every second of the film |
| **3 Lift (result)** | When fit and restraint are right, the music helps the film. Turning it off loses something; replacing it with another song of the same kind also loses something | The whole film |
| **4 Design (occasionally)** | Pause; skip an unsuitable section; change songs; hit one climax; beat-match (对拍) | One or two places in one film, or nowhere |

- **Do not reverse the priorities**: do not choose a song just to “line up with a certain second” or “match the beats”. First find the song that fits, then see whether it offers a place for design.
- **Versatile music is not fit**: music that works on every film is filler on this film. (Quiet music and small ensembles are not automatically a problem.)
- **A lift is not amplification**: raise a small film by “opening it up”, not by making it bigger.
- **When corrected in one direction, do not move to the opposite extreme.** Every change must also consider “where must it not go too far?”

## Hard rules
0. **Do not generate music or invent it yourself.** This skill chooses the most suitable existing music from any time or place, then arranges it and sets its volume. Do not call any music-generation model or write a “generation prompt”.
1. **Do not hand the song choice back to the user.** Choose one song and lay it out for listening; do not provide an A/B/C list for the user to choose from. The other-direction song recorded in the track brief is an escape route if the first song is rejected, not a first-round choice.
2. **Do not scan charts or build a library.** At runtime, do not collect “what is hot lately”. The only allowed checks are the associations and this audience’s responses for named candidates (check every candidate for recognition-first; check only uncertain candidates for fit-first). Do not re-read material already read.
3. **Fit first, design second.** Reject songs that do not fit; among songs that fit, look for design space.
4. **Design is occasional.** Do it only when the film gives a reason: pause when someone says “shh”, skip when that section of the song really does not fit, beat-match when the film was originally cut to the beat.
5. **Save a song's problems with arrangement first.** If one section is too big, vocals cover dialogue, the ending is hard to close, or the intro is too quiet: first try skipping, pausing, ending early, or raising that section a little; change songs only if that does not save it.
6. **Even if every meter shows no fault, it may only mean that nothing went wrong.** A self-check measures hard faults, not fit.
7. **Change only the layer that was named.** See “five layers”.
8. **Give the user a preview they can play with one click**, not paths and links. Report only measured numbers; do not say “passed” or “verified”.

## Two directions: fit-first (契合向) and recognition-first (流量向)
When “no fault and fitting” is still not enough, what is missing is the moment that makes people “like the film because of this song”. So there are two directions. **Choose the direction before choosing songs, and write it in the track brief and cue sheet as `"direction"`. This is a note for people and AI; the tools do not read or use it:**
- If the user specifies one, follow it. If not: for a single short film intended for reach, make recognition-first the main direction; for a series or an authored film (one with a fixed sound world), make fit-first the main direction.
- Whichever is primary, record one song in the other direction among the three songs in the track brief, to use if the first is rejected. If the user says “no recognition-first”, use fit-first for all of them.

**The two directions use the same measure: four layers (四层) of fit.** (The “eight aspects” below are the details of the four layers, to help make each layer concrete.)
| Layer | Question | Details (eight aspects) |
|---|---|---|
| Atmosphere | At this moment, is the film cold or warm, loose or tight, large or small? | Character, fullness (体量), timbre |
| Style | What sound world does its era, place, and visual style belong to? | Era and place, visual style, series |
| Core | What reaction does the film want? What reaction does this audience have on hearing the song (what period of their life did it accompany, and in what situations do they normally hear it)? **Not the literal meaning of the lyrics** | Association |
| Rhythm | The pace, how dense the notes are, and where it breathes | Pace |

| | Fit-first | Recognition-first |
|---|---|---|
| Desired effect | “The music feels as if it grew out of this film” | “It is this song?!”—recognised, unexpected, and especially right |
| What the four layers require | All four layers must match, and each must be explainable | **Core and rhythm must match**; this is the bottom line. Atmosphere and style may intentionally diverge—the divergence is where “unexpected” comes from, but write why they diverge and what risk that creates |
| How many people recognise it | Neither a bonus nor a penalty. If the four layers are tied, choose the one more people recognise | Most of the target audience recognises (认得) it within three seconds (can hum it or name where it comes from). For a niche film, use a song from that niche |
| Most common mistake | Choosing only songs nobody knows and treating “obscure” as “refined” | Leaving only popularity: the song is hot but unrelated to the film; or it has already been overused in this type of film, so the reaction is “this song again” |
| Rule to prevent the mistake | At least one of the three songs must have medium-or-higher recognition; if none does, write why this film cannot find one | Do not choose a song unless you can write where the core matches. A song overused in this type of film does not count as recognition-first; it counts as a cliché (套路) (查 `references/02_sound_worlds.md` cards for “worn-out pairings”) |

**The recognition-first moment = recognition × unexpectedness × fit.** It does not work if any one is missing: recognised (认得) and fitting but predictable is a cliché (套路); recognised and unexpected but not fitting is trend-chasing; unexpected and fitting but not recognised is fit-first.

**How recognition-first finds songs, where to check, and what counts as recognised**: follow the eight steps in `references/06_songs_an_audience_recognises.md`. The three most important lines: first decide who will watch this film; first write a rough reaction target, then derive songs from that reaction; **never match an image using the literal lyrics, an allusion, or a homophone**.

## Three film types: same priorities, different restraint
Classify the film type (片型) by **content**, and write it in the cue sheet (编排单) as `"film_type"`. `analyze-video` estimates it from “what share of the film is speech”; this is only a rough estimate (a dialogue-heavy drama may be estimated as voiceover), so use your judgment from watching the film.

| | Drama | Voiceover | No-dialogue |
|---|---|---|---|
| What it is | Character dialogue drives the plot | Narration or explanation is the main content, spoken from start to finish | Images or production sound are the main content: stream of consciousness, film edits, scenery, silent films, cooking, street footage, and similar |
| Music's position | Behind the dialogue | Under the voiceover, as part of the drive | The protagonist; or under production sound |
| What “no upstaging” means | Every dialogue line (台词) is clear | The voiceover is clear, but **the music must not be too quiet** | Do not make the music spell out what the images mean; do not cover the film's own sounds (footsteps, waves, one sudden sound) |
| Starting values | Each dialogue line at least 15 dB above the music (program default); do not change the original audio's loudness | Voiceover 13 dB above the music on average, at least 10.5 dB for each line (counting only above 200 Hz, which a phone can reproduce); make the whole film -14 LUFS | Make the whole film -14 LUFS; production sound as protagonist has another set of numbers (step 1) |
| Where these numbers came from | 15 is a delivery requirement from one animated short-drama series; another film was tested at 10 | Tested on only one one-minute, fast-paced Chinese explainer | -14 is a common reference loudness for streaming platforms; change it if your platform has another requirement |
| What songs to choose | A recognised song can be borrowed directly, and works best where there is no dialogue | Use instrumental music with a non-grabbing main melody and steady movement. For fit-first, choose an instrumental passage from a soundtrack; For recognition-first, choose an accompaniment version or an instrumental passage of a recognised song. Fast is fine, but do not let it become rough or piercing (one preview response); also do not switch to something dark and slow because of this | A recognised song can be borrowed if the association fits; if one song cannot carry the film, change songs in relay |
| Design | Pause, skip, hit one climax | Usually none; at most, line up the song's own rises and falls with sections of the script | Line up the music's breaths with the image's breaths; pause; change songs. Beat-match only a montage with a strong beat-matching feel |

Volume numbers can be changed in the cue sheet; if the project config has values, follow the project config. The full numbers and their individual samples are in `references/04_texture_dictionary.md`.

- **A film with only one or two scattered lines counts as no-dialogue**: treat the music as protagonist and protect those lines separately (write a step to lower the music before the line, pause, or put it in `"dialogue_windows"`). Do not pull the music down for the whole film because of one line. If lay recognises speech but no protection was added, it will report it.
- **A stream-of-consciousness film and a beat-matched montage are different things**:
  - Stream-of-consciousness and atmosphere films: cut points are irregular by nature. The music's job is to provide one line that sticks unrelated images into one thing. Match only two things: the music's breath with the image's breath, and the music's fullest point with the film's fullest point. Let the music flow through other cut points; **do not beat-match**.
- For montages with a strong beat-matching feel and trailers, `python tools/bgm.py analyze-video <video>` reports “looks cut to the beat, approximately how many BPM”. The pace must match; after choosing the song, use `python tools/bgm.py beat-match <video-analysis.json> <song> --song-start <seconds>` to find the start point.
  - Tested in practice: 64% of the cut points in one trailer fell on beats in the original music; the cut points in two AI dialogue-free shorts had no relation to the beats in the original music. Professional films are not all beat-matched.

## Five layers (五层); change only the layer the user names
| Layer | What it decides | If you hear this, change only this layer |
|---|---|---|
| 1 Reading | Which kind of film it is; where there is an opportunity for design | “That is not what it means”; “That is not the focus” |
| 2 Song | Which song and which version (how large the ensemble is) | “The style does not fit”; “Too grand”; “Too plain”; “Not enough lift”; “It breaks the film” |
| 3 Design | Whether to pause, which section to skip, whether to change songs, whether to hit a climax | “It should pause here”; “The climax came too early”; “This section is unsuitable” |
| 4 Arrangement | Which second of the song to start at, how to connect and close, and whether to beat-match | “The entrance is sudden”; “The connection is rough”; “The ending is cut off”; “It did not hit the beat” |
| 5 Volume | How loud each section is and where to lower it | “It keeps jumping up and down”; “The climax was pulled down”; “It covers the dialogue”; “Too quiet” |

Song right, size wrong: **change the instrumentation first, not the song’s direction** (find an original version, piano version, or chamber version of the same melody).

## Seven steps (七步) for every film

### 1. Read the film
- Read the taste profile and project config (if they exist): what this user and this series have said, what is absolutely forbidden; if the project has its own delivery process (review and response), first check whether this film can be delivered now.
- Run `python tools/bgm.py analyze-video <video>`, adding `--subs <subtitles>` when subtitles are available: inspect the contact sheet, its film-type estimate, whether the original audio contains music, whether it was cut to the beat, and where the image breathes. For a film you made yourself, also read the script; for an explainer, read the transcript.
- **If the original audio already contains music** (common in film edits; AI video models sometimes include it): first decide whether to mute the original audio (`"original_audio": "mute"`, which also removes sound effects and ambient sound) or whether this film should not have more music laid under it. Two songs layered together will always fight.
- **If the original audio also has music where someone is speaking**: it cannot be separated and cannot be scored; say so plainly. Lay can only keep or remove the original audio for the whole film.
- **Default: score it, and score the whole film** (the starting default; based on one user's feedback, “too conservative, score more”; the taste profile can change it):
  - Also score films with good production sound, such as cooking, street footage, pets, game recordings, skateboarding, and craft documentaries: keep the production sound, lay music across the whole film, and make both audible. In the cue sheet, write `"ambient_audio_leads": true` and `"music_below_ambient_db"`: write 0 when production sound is even (street noise, wheel noise), -8 when it is sharp (knife sounds, a cat's meow, game sound effects), and 3 when there is one or two lines of narration mixed in. These are all starting values; no one has listened to them.
  - If it needs a pause in the middle, the film itself must provide the reason (someone says “shh”, the image becomes still, or a hard cut to a title).
  - Do not score these three, and be able to say what scoring would damage in each case: ① someone is playing or singing in the image; ② documentary material such as an interview or press conference where the person's exact words must be heard; ③ ceremonies such as a moment of silence where silence itself is the content. If unsure, make one version for a person to hear.
- **Do not go too far**: scoring more does not mean making the music louder, denser, or more intense. Avoid upstaging by choosing the right song and setting the right volume, not by omitting music.
- **Check the film file once first**: if `analyze-video` reports “the audio track is shorter than the image”, the file is faulty; replace it with a good one before measuring.
- Read once with only the image, and once with only the text; places where the two readings disagree are things left unsaid.
- Write the film profile. **Write the upper half (the whole film) first, then the lower half (opportunities).**

```
—— Whole film ——
Film type:       drama / voiceover / no-dialogue (stream of consciousness or beat-matched montage)
Character and fullness:
Era, place, visual style:
Pace:            average seconds per shot, speech density; whether it was cut to the beat
Headroom:        dense speech and fast cuts require more space in the music (see references/04_texture_dictionary.md)
Missing:         an unspoken feeling / an unexplained world / formal movement and closure / a line that ties the images together
Attached to:     which person or thing the music follows
Original audio:  whether any sound must be clear; whether the original audio contains music
Audience:        which audience (language, region), which platform
Must not be:     comedy / sentimentality / horror …
—— Opportunities (write none if there are none) ——
Most important moment: second number and what happens (only a turn, reveal, or decision counts)
Where the image breathes: second number and what it changes to
Places it can pause:       where the film itself gives a reason
Must have no music:
How to close:
```

### 2. Choose songs: choose by fit
- For fit-first, read `references/02_sound_worlds.md` and choose 2–3 songs from each of 3–4 sound worlds. If the project has a fixed sound world, include it among those worlds.
- For recognition-first, make 8 candidates and check one by one whether this audience recognises them. Filter the candidate pool to 3 songs for the track brief. Across the three, include one song in the other direction. For each song, write where each of the four layers matches, how many people in this audience recognise it, and how you plan to use it legally; for recognition-first, also write “where it is unexpected” and check it against `references/06_songs_an_audience_recognises.md`. Use the empty template at `templates/track_brief.md`.
- Risks of recognised songs: meme (梗), overuse (check `references/03_association_risks.md`), and copyright (bottom line 1). Record a fallback song at the same time.
- Do not reuse the same song repeatedly in the same series. Check the used-songs list (用过清单) (the file in `local/` whose name starts with `used` or `用过`; “do not use it a third time” is a starting value).
- By default, `python tools/bgm.py reactions <title> [artist]` reads only Wikipedia; to read other platforms, first enable the corresponding sources in `sources` (legacy Chinese key: “来源”). Mark disabled sources as `source_off` (Chinese output: “没开”), not as “nobody recognises the song”.

### 3. Fetch the audio
By default, use an audio file you have the right to use and put its path in `song` in the cue sheet. `python tools/bgm.py fetch <title> [artist]` uses YouTube; when the `youtube` source is off, it returns `source_off` (Chinese output: “没开”) with exit code 4, without searching or downloading. To search, first add `youtube` to `sources` (legacy Chinese key: “来源”); to download, also set `allow_download: true` or pass `--i-have-rights` for this run. Even if you have rights to the song, downloading it from YouTube also requires YouTube’s permission. Command: `python tools/bgm.py fetch "title" "artist" [--version instrumental] [--original-duration <seconds>]`. Distinguish the results:
- **`no_match`** (Chinese output: “取不到”; everything found looks wrong): you probably chose the wrong song. Search once more using the original or English song title; if it still fails, move to the next song.
- **`fetch_failed`** (Chinese output: “没取成”; network unavailable or download failed): this is not a problem with the song; do not cross it out, retry later.
- **`not_downloaded` / `source_off`** (Chinese output: “没下载” / “没开”): download permission has not been confirmed, or the `youtube` source is off. See bottom line 1.
- Watch the version: original, piano, live, and someone else's cover have different fullness and associations. If what you fetched is not the official source, say so.

### 4. Analyze and choose the song
`python tools/bgm.py analyze-track <audio>` reports sections, each section's loudness and fullness, transitions where it gets stronger, gaps between phrases, whether there is a clear beat, and how much of the vocal range is occupied. Check:
- **Whether the whole song's fullness and pace** fit the film (see the measure in `references/04_texture_dictionary.md`).
- **Which sections fit and which do not** (too big, too dense, vocals, an emotional turn, an intro that is too quiet). Record unsuitable sections so arrangement can skip them or raise them a little.
- **How large its own loudness difference is**: for a film that must meet platform loudness, the quiet sections of a classical recording with a loudness difference of 15 dB or more are inaudible on a phone—raise the quiet sections a little.
- **Texture (质感; how harsh it is)**: roughness, brightness center of gravity, and percussion share. Harshness is here, not in fast or slow. (The measure has only one sample; see `references/04_texture_dictionary.md`.)
- **How much disappears on a phone**: phone speakers cannot reproduce below 200 Hz; a bass-heavy song can be loud enough on the meter but too quiet and empty on a phone. Measure each section again after laying it.
- Check the points that need alignment with `python tools/bgm.py find-repeats <audio> <second>`. The transitions from track analysis are accurate to around one second; quiet piano is worse. **Always measure the music track section by section after laying it, to confirm that the song really gets louder at the intended second.**
- Songs with vocals: note which seconds contain singing; the tool is inaccurate there. When the film has dialogue, look for an instrumental version by default.

**Choose the song**: write reasons for each candidate across the four layers (the eight aspects help make them concrete). For fit-first, all four layers must be explainable; for recognition-first, core and rhythm must be explainable, and if atmosphere or style intentionally diverges, explain clearly why. Eliminate what you cannot explain; choose the remaining song with the most solid reasons. **Do not use “the tail closes well”, “it lines up with a certain second”, or “it matches the beat” as reasons to reject a song.**

### 5. See whether there is design worth doing (most films do only one thing, or nothing)
| Design | What reason must the film provide? | How to do it |
|---|---|---|
| **Pause** | The audience is waiting for a result, and the film itself becomes quiet; a hard cut to a title | Pause for the film's reason, and return on the next shot. When the film itself has no sound, a pause longer than 3 seconds sounds like playback failed: bring the next section in slowly and early |
| **Skip a section of the song** | That section does not fit; or you want the song's own ending to land at the end of the film | Land both ends at the end and beginning of a phrase. Lay automatically makes the join; a rhythmic song also automatically moves the start by a fraction of a second so the beats connect |
| **Change songs** | The film has two different characters before and after, and one song cannot carry it (a short film usually changes at most once) | Change at a place where the image breathes; end the first song at the end of its own phrase. Crossfade two non-drum songs for 2–3 seconds; if the difference is large or the second song begins with a strong accent, end the first, leave 0.3 seconds, and bring the second in hard. A crossfade needs extra sound before the second song (do not start it at second 0) |
| **Hit one climax** | The film has a turn, reveal, or decision | Land the song's “opening up” at that moment; use only weak sections before it |
| **Beat-match** | The film was cut to the beat from the start and the images are locked | After choosing the song by fit, use `python tools/bgm.py beat-match <video-analysis.json> <song> --song-start <seconds>` to find the start; if needed, change speed within 3%. If it says “does not match”, do not force it and do not change songs because of it |
| **Do not** | A voiceover film spoken throughout; ordinary cuts in a stream-of-consciousness film; no such moment in the film | Manage only fit and restraint |

See `references/05_arrangement_techniques.md` for detailed methods.

### 6. Write the cue sheet
See the cue-sheet format in `references/07_cue_sheet_format.md`.
- Entry: land on the film's own change (a cut, a character starting an action, a sentence ending). It does not need to start at second 0.
- Exit: preferably let the song end by itself; second best is a fade-out at the end of a phrase.
- Volume: **one fixed volume for each section**, not up and down with every dialogue line. If it must change, change it once and slowly at a scene change (write a “step” (台阶)); after a climax, do not lower it immediately (starting value: 10 seconds; an opinion from one film).
- If the series has an approved “fullness limit”, write it so self-check can compare against fullness.
- Without subtitles, lay can recognise speech from the original audio and protect those seconds only if the optional PANNs package is installed and both model files are in place. Without them, speech is not protected automatically. It may miss quiet speech, so provide subtitles or `dialogue_windows`; the report will warn you.
- Read every `warnings` item from lay.

### 7. Lay, self-check, let a person listen, and keep records
```bash
python tools/bgm.py preview cue_sheet.json
```
The self-check has four categories. **Only hard faults count as “not passed”** (when there is a hard fault, the program exits with exit code 1):
| Category | Items | What it measures |
|---|---|---|
| Hard fault | 1 | Whether each dialogue line is high enough above the music in dB (when subtitles are absent, check automatically recognised speech; for voiceover films, count only the part a phone can reproduce) |
| Hard fault | 8 | Whether lay made the music jump up and down (every unmarked rise and fall counts) |
| Hard fault | 9 | Whether the music is loud enough: in a voiceover film it must not be much lower than the voiceover; in a no-dialogue film the finished loudness must reach the target. Do not check drama |
| Reminder | 3, 5 | Whether the ending and each cut land on a song transition. Track-analysis transitions are not precise enough; this is only a reminder to listen to these places |
| Reminder | 4 | Whether the music runs from start to finish (full coverage is normal for voiceover and no-dialogue films) |
| Fit | 7 | Whether the fullest parts of the used song sections exceed the series' fullness limit |
| Fit | 11 | Whether the laid music is rough or bright (compare only for voiceover films; the measure has only one sample; report numbers for other types) |
| Design | 2, 6, 10 | Check only if done: whether that moment landed, how much it got louder, and how many cut points landed on beats. If not done, do not check it or change the song for it |

- If there is a hard fault, return to the corresponding layer and change it; do not restart the whole process.
- Let a person listen: send a preview that plays with one click; follow the project config if it has a delivery process. **Do not publish before anyone has listened (bottom line 2). The self-check always has `"approval_required": true` and `"human_approved": false`. Exit code 0 means only that zero hard faults failed; it does not mean the preview can be published. An automated pipeline must check these fields, and only a person may change them to record approval.**
- Write a rationale (理由书), add it to the used-songs list, and record the user's exact words in the taste profile.

```
Fit:       where each of the four layers matches (mark “guess” when you cannot explain it)
Lift:      what the film loses when the music is off; what it loses if replaced with any other song of the same kind
Association: source / this audience's shared reaction / what the evidence is and how solid it is; whether the lyrics conflict with the film
Authorization: how you plan to use it legally; write unresolved if there is no clear path
Design:    which thing was done and what reason the film provided (write not done if none)
Arrangement: second of entry / which section of the song was skipped / how it closes
Volume:    how loud each section is; where it changes and why
Risk:      what is uncertain; what cannot be measured; which song is the fallback
```

## Files
| File | What it does | When to read it |
|---|---|---|
| `references/01_method.md` | Principles: priorities, mechanisms, and several bad methods | First use; when unsure about priorities |
| `references/02_sound_worlds.md` | Cards for more than thirty music worlds, each with “worn-out pairings” | Step 2, a new series or film type |
| `references/03_association_risks.md` | How stable an association is, signs that it has become a meme, and a no-go zone (雷区) list | Step 2, before using a recognised song |
| `references/04_texture_dictionary.md` | What measured numbers sound like; measures and samples for fullness, loudness, and beat-matching | Steps 4 and 6, when numbers are needed |
| `references/05_arrangement_techniques.md` | Entry, exit, empty space, pause, skip, change songs, beat-match, close, and volume | Steps 5 and 6 |
| `references/06_songs_an_audience_recognises.md` | Eight recognition-first steps, where to check for each audience, and what counts as recognised | Step 2, recognition-first |
| `references/07_cue_sheet_format.md` | Every cue sheet field, with examples | Step 6 |
| `templates/track_brief.md` | Empty track brief for the three final songs | Step 2 |
| `tools/bgm.py` | Unified entry point for English commands | Whenever running a tool |
| `tools/i18n.py` and `tools/i18n_catalog.json` | Interface language layer and mappings for field names and prompts | When checking language output |
| `tools/check_i18n.py` | Checks for missing entries in the translation catalog | After changing tool text or fields |
| `templates/` | Empty templates for taste profile, project config, used-songs list, and track brief | First use for a new user |
| `local/` | This user's taste profile, project config, used-songs list, and cases (private, not public) | Step 1 for every film |
| `UPDATING.md` | What to add during regular updates | Maintenance |

## Small tools
The tools are under `tools/`; run the unified entry from the project root as `python tools/bgm.py <command>`. Installation, dependencies, parameters for each tool, and known limitations are in `tools/README.md`; machine-specific settings (cache location and whether downloads are allowed) are in the config file described by `config`.
| Step | Tool | Limitation |
|---|---|---|
| 1 | `analyze-video` | Can only roughly recognise gradient transitions; misses quiet speech; film type is only a rough estimate; “cut to the beat” was checked against only one trailer |
| 2 | `reactions` (the response to one candidate in one audience; remembers what it has read) | “Did it fit?” is often inaccurate; failure to read it does not mean people do not recognise it; the recognition level has no verified threshold |
| 3 | `fetch` | YouTube only; if the official source is not uploaded, it can fetch only a user upload or cover; matching duration does not mean it is the original |
| 4 | `lyrics` (check content, find the chorus, and find windows with no singing) | Lyric timings follow the album version; they will be offset if the fetched audio is not the album version |
| 4 | `analyze-track` and `find-repeats` | Transitions are accurate to around one second; vocal detection is unreliable; they can measure roughness but not “intensity” |
| 5 | `beat-match` | Recognises hard cuts only; not reliable for songs with free tempo |
| 6–7 | `lay`, `check`, and `preview` | Cannot measure character, timbre, visual style, or association in fit; changing songs does not add transition sound effects; recordings with very sharp accents are peak-limited when brought to platform loudness (it will report this) |
| General | `bgm.py` (unified entry point, English commands) | The interface language is set by `BGM_LANG` or `lang` |
| General | `i18n.py`, `i18n_catalog.json` (language layer and translation catalog) | Sentences missing from the catalog are output in Chinese as-is |
| Maintenance | `check_i18n.py` (checks for missing catalog entries) | Run it after changing Chinese sentences or fields in the tools |
| Setup | `demo` (offline run with a generated test film and tone) | Proves the install only; a test tone is not music |
| Maintenance | `run_tests.py` (every offline suite, on any system) | Offline only: it cannot tell whether a platform API has changed |
| Maintenance | `check_docs.py` (same sections and tables in the three languages) | Checks shape, not meaning |
