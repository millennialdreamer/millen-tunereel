<p align="center"><img src="docs/social-preview@2x.png" width="860" alt="bgm-director: score a video with music that already exists"></p>

<p align="center"><b>English</b> · <a href="README.zh.md">中文</a> · <a href="README.ja.md">日本語</a></p>

# bgm-director

A skill for AI coding agents (Claude Code and similar) that scores a video with **existing** music. The agent reads the cut, decides what kind of music belongs under it, names one track, lays it in, sets the levels and hands back a preview you can play, with a self-check of what a machine can measure.

It does **not** generate music, and it does not hand you a list to choose from. It is a set of judgement rules (`SKILL.md`), reference notes, and small measuring tools.

> **Read this first.** The licence is non-commercial (see [License](#license)). The output is a preview: a person listens before anything is published. Whether you may use a given recording is yours to settle; the tools do not download music unless you turn that on.

## Try it in two minutes

No network, no model, no real music: this only proves the install works.

```bash
git clone https://github.com/millennialdreamer/bgm-director ~/.claude/skills/bgm-director      # or wherever your agent loads skills from
cd ~/.claude/skills/bgm-director
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python tools/bgm.py demo
```

On Windows PowerShell, replace the third line with `py -m venv .venv; .venv\Scripts\Activate.ps1`. `ffmpeg` and `ffprobe` must be on `PATH`.

`demo` makes a 12-second test film and a test tone, writes a cue sheet, lays the tone under the film and self-checks it. Then ask your agent to score a real video: it will follow `SKILL.md`.

## What it produces

A cue sheet the agent writes (which part of the song goes under which part of the film):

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

and, next to the preview, a self-check that separates what failed from what was merely not measured:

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

Exit code 0 means no hard fault failed. It does not mean "publishable": the self-check file always says `"approval_required": true, "human_approved": false`.

## How it works

<p align="center"><img src="docs/seven-steps.en.png" width="100%" alt="Seven steps: read the film, name candidates, get the audio, analyse and choose, design if any, write the cue sheet, lay and self-check. A person listens before anything is published."></p>

- **Two directions.** *Fit-first*: the track that belongs to this film. *Recognition-first*: a track this film's audience already knows, checked against what that audience says about it.
- **Three film types**, each with its own level rules: drama (scenes with dialogue), voiceover (talk from start to end), no-dialogue.
- **Your taste overrides the defaults.** Your own profile and project settings live in `local/` (git-ignored) and are read first, so your feedback shapes your copy without rewriting the shared rules.

## Honest status

- Built from a few dozen test previews by one author. Fewer than ten were listened to and commented on by a person. Most numbers are starting values with one or two samples behind them, and are marked as such.
- The agent cannot hear. The tools measure mechanical faults only (speech masked by music, unstable levels, loudness). Whether the music *fits* is for a person to judge.
- English is the main interface and the authoritative documentation. Inside, the measuring code works in Chinese (file names, identifiers, output file suffixes). Sentences the translation catalog does not cover are printed in Chinese rather than guessed at: on the author's test films that is about four in ten of the self-check's explanatory sentences.
- Real films have been scored on one Mac only. The offline test suites and the `demo` run also pass in CI on Linux, Windows and macOS; no real film has been scored there. Long videos (half an hour and more) are read into memory whole.
- "Which songs does this audience recognise" has been exercised mostly for Chinese-speaking audiences. For English, Japanese, Korean and Spanish it has only been shown to return data.
- If many people use the recognition-first direction, their videos will converge on the same well-known tracks. The used-songs list only prevents repeats within your own projects.

## Two things you must handle yourself

1. **Rights.** The skill picks from real, mostly copyrighted recordings. Putting one under a video and publishing it can get the video muted, taken down or claimed. By default you supply the audio file: put its path in `song` in the cue sheet. `fetch` goes through YouTube and is off until you add `youtube` to `sources`; downloading additionally needs `allow_download: true` or `--i-have-rights`. Holding rights to a song does not by itself permit downloading it from YouTube: YouTube's terms require YouTube's permission too.
2. **A person listens before anything is published.** If you wire this into an automated pipeline, keep a human at the publish step.

## Platforms

By default the tools read only Wikipedia (official API) and, for timed lyrics, LRCLIB. NetEase Cloud Music, Bilibili, YouTube, Melon, Niconico Pedia and Know Your Meme are **off**: their terms or robots.txt forbid automated reading, or could not be read. Each can be turned on by name, at your own judgement and responsibility. What each platform's terms say, with links, is in "Platform terms" in [`tools/README.md`](tools/README.md).

## What is in here

| Path | What |
|---|---|
| `SKILL.md` | The rules the agent follows: priorities, two directions, three film types, seven steps per film |
| `references/` | Method notes, about 30 "sound world" cards, association risks, measurement dictionary, arrangement techniques, finding songs an audience recognises, the cue sheet format |
| `tools/` | `bgm.py` and the tools behind it: analyse the cut, look up reactions to a song, analyse a track, lay music under the film, self-check. See [`tools/README.md`](tools/README.md) |
| `templates/` | Empty templates: taste profile, project config, used-songs list, track brief |
| `zh/`, `ja/` | The same documents in Chinese and Japanese |
| `UPDATING.md`, `CONTRIBUTING.md` | How to keep the notes current, and how to contribute |

Checks you can run: `python tools/run_tests.py` (offline suites), `python tools/check_i18n.py` (translation catalog), `python tools/check_docs.py` (the three languages have the same shape).

## Contributing

The most useful contribution is a listening report: a film type, the track that was picked, and what a person heard. See [`CONTRIBUTING.md`](CONTRIBUTING.md). Security reports: [`SECURITY.md`](SECURITY.md).

## License

Non-commercial research license: learning, research and personal non-commercial use only. See [`LICENSE`](LICENSE). It covers this repository, not the music: every recording you use has its own rights holder.
