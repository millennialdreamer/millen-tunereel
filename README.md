<p align="center"><img src="docs/social-preview@2x.png" width="860" alt="millen-tunereel: score a video with music that already exists"></p>

<p align="center">millen-tunereel is one of the three skills in <a href="https://github.com/millennialdreamer/millen-reels">millen-reels</a>.</p>

<p align="center"><b>English</b> · <a href="README.zh.md">中文</a> · <a href="README.ja.md">日本語</a></p>

<p align="center">
<a href="https://github.com/millennialdreamer/millen-tunereel/actions/workflows/tests.yml"><img src="https://github.com/millennialdreamer/millen-tunereel/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-24292f" alt="Apache-2.0 licence"></a>
<a href="SKILL.md"><img src="https://img.shields.io/badge/agent%20skill-SKILL.md-d1462f" alt="Agent skill"></a>
<a href="docs/demo/README.md"><img src="https://img.shields.io/badge/demo-listen-1b1b1f" alt="Demo"></a>
</p>

# millen-tunereel

A skill for AI coding agents (Claude Code and similar) that scores a video with **existing** music. The agent reads the cut, decides what kind of music belongs under it, names one track, lays it in, sets the levels and hands back a preview you can play, with a self-check of what a machine can measure.

It does **not** generate music, and it does not hand you a list to choose from. It is a set of judgement rules (`SKILL.md`), reference notes, and small measuring tools.

> **Read this first.** The output is a preview: a person listens before anything is published. Whether you may use a given recording is yours to settle; the tools do not download music unless you turn that on.

## What is different about it

- **It chooses, it does not generate.** The agent names one real, existing track and says why. It is not limited to a library, and it does not hand you a list to pick from.
- **Fit comes before beat-sync.** Most automatic scoring starts from tempo and energy. Here the order is fixed: does this music belong to this film; will it upstage the film; only then, is there one place worth designing (a stop, a skipped section, one timed climax). A track is never chosen because it lines up with a cut.
- **Two directions, stated up front.** *Fit-first* looks for the track that belongs. *Recognition-first* looks for a track this film's audience already recognises, and checks that against what that audience actually says about the song, in their language, one named candidate at a time. No chart scraping, no trend lists.
- **Three film types, three sets of level rules.** Scripted drama scenes with dialogue, wall-to-wall voiceover and films without speech are mixed differently, with the numbers written down and marked with how many samples stand behind each.
- **A cue sheet you can read.** The plan is a small JSON file: which part of the song under which part of the film, where it stops, where it steps down. You can edit it by hand and lay it again; the result is reproducible.
- **A self-check that knows its limits.** It reports what failed, what was not measured, and what a machine cannot measure at all. The agent cannot hear, and the files it writes say so: every result is marked as needing a person's approval.
- **Your taste is a layer, not a fork.** Shared rules, then your taste profile, then the project config, then what you said just now; each later layer overrides the earlier ones. Feedback goes into your own profile and changes your own way of working only.
- **Careful by default.** You bring the audio. Only sources whose terms permit automated reading are on. What each platform's terms say is written down with links.

## Where it is useful

- Short videos, vlogs, explainers and AI-made films that need one fitting track under them, with dialogue kept clear.
- Iterating in plain words: "too grand", "stop the music here", "change the song", "it is fighting the voiceover". The rules say which layer each of these changes.
- A first pass before an editor listens: the hard faults are already measured, so the listening can be about whether it fits.
- Pipelines that make many videos, as long as a person stays at the publish step.

## Use it with the other millen skills

millen-tunereel is one of three skills in [millen-reels](https://github.com/millennialdreamer/millen-reels). Each works alone and none requires another; together they cover a short explainer from story to sound.

| Skill | What it adds when used with this one |
|---|---|
| millen-plotreel | Story structure. Its beat sheet says where the turn or climax is, which is usually where the one designed moment goes (a stop, a timed climax) and where a song change can sit |
| millen-vfreel | Explainer videos drawn by code. When this skill is installed, it hands over a cut with narration and sound effects only, this skill names and lays one track, and the scored video goes back into the episode. Without it, vfreel works as before |

All three can be installed from one marketplace: `/plugin marketplace add millennialdreamer/millen-reels`. How they call each other is written in the collection's `CONVENTIONS.md`.

## Hear it on a real film

Seventy seconds of the open film *Caminandes 2*, scored by the skill from three tracks that may be redistributed: [the result](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_scored.mp4), [the film's own soundtrack for comparison](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_original.mp4), and [how the run went](docs/demo/README.md): which track it named and why, the one place it stopped the music, what the self-check printed, and what the demo does not show.

## Install

**Claude Code**, as a plugin:

```text
/plugin marketplace add millennialdreamer/millen-tunereel
/plugin install millen-tunereel@millen-tunereel
```

**Any agent the Skills CLI supports** (Claude Code, Codex, Cursor, Gemini CLI and others):

```bash
npx skills add millennialdreamer/millen-tunereel
```

**By hand**: clone the repository into the folder your agent loads skills from, as in the next section (`~/.claude/skills/` for Claude Code, `~/.agents/skills/` for Codex).

Whichever route you use, the tools still need their Python packages and `ffmpeg`. The quickest route is to tell your agent: *"Set up millen-tunereel: follow its AGENTS.md, install the requirements and run the demo."*

## Try it in two minutes

No network, no model, no real music: this only proves the install works.

```bash
git clone https://github.com/millennialdreamer/millen-tunereel ~/.claude/skills/millen-tunereel      # or wherever your agent loads skills from
cd ~/.claude/skills/millen-tunereel
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python tools/bgm.py demo
```

On Windows PowerShell, replace the third line with `py -m venv .venv; .venv\Scripts\Activate.ps1`. `ffmpeg` and `ffprobe` must be on `PATH`.

`demo` makes a 12-second test film and a test tone, writes a cue sheet, lays the tone under the film and self-checks it. Add `--lang zh` or `--lang ja` (or set `BGM_LANG`) for a Chinese or Japanese interface. Then ask your agent to score a real video: it will follow `SKILL.md`.

## What it produces

A cue sheet the agent writes (which part of the song goes under which part of the film):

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

and, next to the preview, a self-check that separates what failed from what was merely not measured:

```text
[Pass    ] hard fault | 1 Dialogue stays above the music: 3 lines; the tightest line is 10.2 dB above the music (needs 10)
[Pass    ] hard fault | 8 Music is not ducked up and down: Times the lay process lowered the music: 0
...
[Not done  ] design | 10 Cut points land on beats: The cue sheet has no "film_analysis" (beat-matching was not done)

0 hard fault(s) failed.
Reminders, fit, and design checks are only guides; do not change songs just for them. Fit (character, timbre, visual style, associations) cannot be measured and needs a human listen.
Release status: Awaiting a human listen: this is a preview. The self-check can measure hard faults, but not fit, associations, or whether this song can legally be used. Do not publish until someone has listened from start to finish, approved it, and confirmed that the song may be used
```

Exit code 0 means no hard fault failed. It does not mean "publishable": the self-check file always says `"approval_required": true, "human_approved": false`.

## How it works

<p align="center"><img src="docs/seven-steps.en.png" width="100%" alt="Seven steps: read the film, name candidates, get the audio, analyse and choose, design if any, write the cue sheet, lay and self-check. A person listens before anything is published."></p>

- **Two directions.** *Fit-first*: the track that belongs to this film. *Recognition-first*: a track this film's audience already recognises, checked against what that audience says about it.
- **Three film types**, each with its own level rules: drama (scenes with dialogue), voiceover (talk from start to end), no-dialogue.
- **Your taste overrides the starting values.** Your taste profile and project config live in `local/` (git-ignored), and the agent reads them first. Your feedback changes your own way of working without rewriting the shared rules.

## Honest status

- Built from a few dozen test previews by one author. Fewer than ten were listened to and commented on by a person. Most numbers are starting values with one or two samples behind them, and are marked as such.
- The agent cannot hear. The tools measure hard faults only (speech masked by music, unstable levels, loudness). Whether the music *fits* is for a person to judge.
- English is the main interface, and the English documentation is authoritative. The program is written entirely in English: file names, function names, field names, values, and output file names. Every prompt, warning, and error has an ID and English, Chinese, and Japanese wording in `tools/i18n_catalog.json`; it outputs each whole message in the interface language instead of leaving untranslated sentences in Chinese.
- Real films have been scored on one Mac only. The offline test suites and the `demo` run also pass in CI on Linux, Windows and macOS; no real film has been scored there. Long videos (half an hour and more) are read into memory whole.
- "Which songs does this audience recognise" has been exercised mostly for Chinese-speaking audiences. For English, Japanese, Korean and Spanish it has only been shown to return data.
- The plugin route has been tried from a clean Claude Code profile: `/plugin marketplace add millennialdreamer/millen-tunereel`, then `/plugin install millen-tunereel@millen-tunereel`, installs it and the offline demo runs from the installed copy. The Skills CLI route has not been tried on a clean machine.
- If many people use the recognition-first direction, their videos may converge on the same well-known tracks. The used-songs list only prevents repeats within your own projects.

## Two things you must handle yourself

1. **Rights.** The skill picks from real, mostly copyrighted recordings. Putting one under a video and publishing it can get the video muted, taken down or claimed. By default you supply the audio file: put its path in `song` in the cue sheet. `fetch` goes through YouTube and is off until you add `youtube` to `sources`; downloading additionally needs `allow_download: true` or `--i-have-rights`. Holding rights to a song does not by itself permit downloading it from YouTube: YouTube's terms require YouTube's permission too.
2. **A person listens before anything is published.** If you wire this into an automated pipeline, keep a human at the publish step.

## Platforms

By default the tools read only Wikipedia (official API) and, for timed lyrics, LRCLIB. NetEase Cloud Music, Bilibili, YouTube, Melon, Niconico Pedia and Know Your Meme are **off**: their terms or robots.txt forbid automated reading, or could not be read. Each can be turned on by name, at your own judgement and responsibility. What each platform's terms say, with links, is in "Platform terms" in [`tools/README.md`](tools/README.md).

## What is in here

| Path | What |
|---|---|
| `SKILL.md` | The rules the agent follows: priorities, two directions, three film types, seven steps per film |
| `references/` | Method notes, 38 "sound world" cards, association risks, texture dictionary, arrangement techniques, finding songs an audience recognises, the cue sheet format, full checklists for each step |
| `tools/` | `bgm.py` and the tools behind it: analyse the cut, look up reactions to a song, analyse a track, lay music under the film, self-check. See [`tools/README.md`](tools/README.md) |
| `templates/` | Empty templates: taste profile, project config, used-songs list, track brief |
| `docs/demo/` | A real run on an open film: how it went, the cue sheet, and what the self-check said; the scored result and the original for comparison are linked from tag `v0.13.2`, so installs do not copy the video |
| `AGENTS.md`, `.claude-plugin/` | Install and maintenance notes for agents; the manifests that let Claude Code install the repo as a plugin |
| `zh/`, `ja/` | The same documents in Chinese and Japanese |
| `UPDATING.md`, `CONTRIBUTING.md` | How to keep the notes current, and how to contribute |

Checks you can run: `python tools/run_tests.py` (offline suites), `python tools/check_i18n.py` (translation catalog), `python tools/check_docs.py` (the three languages have the same shape).

## Contributing

The most useful contribution is a listening report: a film type, the track that was picked, and what a person heard. See [`CONTRIBUTING.md`](CONTRIBUTING.md). Security reports: [`SECURITY.md`](SECURITY.md).

## License

Apache-2.0. See [`LICENSE`](LICENSE). It covers this repository, not the music: every recording you use has its own rights holder.

<!-- more-from-author:start -->

## If it helped

A ⭐ on [millen-tunereel](https://github.com/millennialdreamer/millen-tunereel) is how other people find it. Questions, ideas, or what you made with it: [open a discussion](https://github.com/millennialdreamer/millen-tunereel/discussions).

More from the same author:

- [millen-prism](https://github.com/millennialdreamer/millen-prism): rank social posts by save-rate instead of likes (Xiaohongshu, Bilibili, Douyin)
- [millen-cheaplane](https://github.com/millennialdreamer/millen-cheaplane): an MCP server that hands grunt work to cheap models and keeps your premium quota
- [millen-reels](https://github.com/millennialdreamer/millen-reels): three skills that make a short explainer video: structure, video, music
- [millen-plotreel](https://github.com/millennialdreamer/millen-plotreel): story structure and voiceover, line by line, from a one-line idea
- [millen-vfreel](https://github.com/millennialdreamer/millen-vfreel): a news topic in, a sourced vertical explainer video out (Remotion)
- [millen-mirage](https://github.com/millennialdreamer/millen-mirage): know when your browser automation is being throttled, before you are banned
- [millen-projtree](https://github.com/millennialdreamer/millen-projtree): break teams, goals and projects into trees where every node answers the same questions

<!-- more-from-author:end -->
