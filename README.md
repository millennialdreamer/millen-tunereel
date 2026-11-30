English | [中文](README.zh.md) | [日本語](README.ja.md)

# bgm-director

A skill for AI coding agents (Claude Code and similar) that scores a video with **existing** music: it reads the cut, decides what kind of music belongs under it, picks one track, lays it in, sets levels, and hands back a preview you can play.

It does **not** generate music. It does not ask you to choose from a list. It is a set of judgement rules (`SKILL.md`), reference notes, and small measuring tools.

The interface language is English by default. The English version is authoritative; see `README.zh.md` and `README.ja.md` for the other versions.

## Honest status

- Built from a few dozen test previews by one author. Fewer than ten of them were listened to and commented on by a human. Most numbers in the skill are starting values with one or two samples behind them, and are marked as such.
- The agent cannot hear. The tools measure mechanical faults only (speech masked by music, unstable levels, loudness). Whether the music *fits* is for a person to judge.
- Not tested: a clean install on a fresh machine, Windows or Linux, long-form video, voice-over in languages other than Chinese.
- The English interface is available. The program internals and some messages are still in Chinese. Sentences missing from the translation catalog are output in Chinese as-is.
- The "which songs does this audience recognise" lookup has been exercised mostly for Chinese-speaking audiences. For English, Japanese, Korean and Spanish it has only been shown to return data; no preview has been made with it.

## Two things you must handle yourself

1. **Rights.** The skill picks from real, mostly copyrighted recordings. Putting one under a video and publishing it can get the video muted, taken down or claimed. `fetch` uses YouTube, which is off by default; when the `youtube` source is off, it returns `source_off` (exit code 4) without searching or downloading. The compliant default is for you to provide an audio file you have the right to use and put its path in `song` in the cue sheet. To use `fetch`, add `youtube` to `sources` to search. To download, also set `allow_download: true` or pass `--i-have-rights`. Having rights to a song does not by itself give permission to download it from YouTube; YouTube's terms require permission from YouTube as well. See `LICENSE`.
2. **A person listens before anything is published.** Output is a preview, not a deliverable. If you wire this into an automated pipeline, keep a human at the publish step.

## What is in here

| Path | What |
|---|---|
| `SKILL.md` | The rules the agent follows: priorities, two directions (fit-first / recognition-first), three film types, seven steps per film |
| `references/` | Method notes, ~30 "sound world" cards, association-risk notes, measurement dictionary, arrangement techniques, how to find songs an audience recognises |
| `tools/` | Python tools: analyse the cut, look up audience reactions to a song, fetch audio, analyse a track, lay music under the film, self-check. See `tools/README.md` |
| `templates/` | Empty templates for a personal taste profile, a project config and a used-songs list |
| `UPDATING.md` | How to keep the notes current |

Your own taste profile, project configs and logs go in `local/` (git-ignored). The skill reads them first and they override the defaults — so your feedback shapes *your* copy without rewriting the shared rules.

## Install

```bash
git clone https://github.com/millennialdreamer/bgm-director ~/.claude/skills/bgm-director      # or wherever your agent loads skills from
cd ~/.claude/skills/bgm-director
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
# also needed on PATH: ffmpeg, ffprobe (and yt-dlp only if you turn the `youtube` source on)
cd tools && for t in test_*.py; do python -B "$t"; done      # offline self-tests
```

Then ask your agent to score a video. Details, the minimal offline example and the optional speech-detection model are in `tools/README.md`.
For the smallest first use, run `python tools/bgm.py config` to see the current config.

## Platforms the tools read

By default, only Wikipedia and the timed-lyrics service LRCLIB are enabled. The other six sources are off. See “Platform terms” in `tools/README.md` for details.

## License

Non-commercial research license — see `LICENSE`.

