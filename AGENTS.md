# Guide for agents

This file tells an AI agent how to install millen-tunereel and how to change it without breaking it.

## What this repo is

One agent skill. `SKILL.md` at the repo root is what the agent reads when it scores a video. `references/` holds the longer notes it points to, `tools/` holds small Python tools behind one entry point (`tools/bgm.py <command>`, run with the skill's own `.venv` Python), and `zh/` and `ja/` hold the same documents in Chinese and Japanese.

## Installing it for a user

1. Put the repo where the user's agent loads skills from. For Claude Code that is `~/.claude/skills/millen-tunereel`; for Codex it is `~/.agents/skills/millen-tunereel`. `npx skills add millennialdreamer/millen-tunereel` does this for most agents.
2. The tools need Python 3.10 or newer, and `ffmpeg` and `ffprobe` on `PATH`. In the skill folder run `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` (on Windows: `py -m venv .venv`, then `.venv\Scripts\pip install -r requirements.txt`). Install missing packages into this `.venv`, never into the system Python.
3. Run `.venv/bin/python tools/bgm.py demo` (on Windows `.venv\Scripts\python tools\bgm.py demo`). It needs no network, no model and no real music. If it ends with a preview file and a self-check, the install works.
4. Do not turn on downloads or extra reaction sources for the user. Those are off by default for reasons explained in `tools/README.md`; the user decides.

## Key files

- `SKILL.md`: the rules. English is authoritative; `zh/SKILL.zh.md` and `ja/SKILL.ja.md` must say the same thing.
- `tools/i18n_catalog.json`: every sentence the tools print, in English, Chinese and Japanese, plus the field-name and value tables.
- `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`: let Claude Code install the repo as a plugin. `skills` points at the repo root.
- `docs/demo/`: a real run on an open film, with what it does not show. Its two video clips are linked from tag `v0.13.2`, not kept in the tree: do not add media files to the repository.
- `CHANGELOG.md`: release notes, newest first.

## Rules for changes

- Change the English document first, then `zh/` and `ja/`. The three must keep the same sections and the same number of table rows.
- A sentence the tools print lives in `tools/i18n_catalog.json` in all three languages. Do not put Chinese or Japanese text, or full-width punctuation, in the code.
- Keep the version the same in the `SKILL.md` title, the first versioned `CHANGELOG.md` heading (an "Unreleased" section may sit above it), `.claude-plugin/plugin.json`, and `VERSION` in `tools/config.py` (the User-Agent the tools send). `tools/test_bgm.py` checks that they agree.
- Do not add anything that generates music, scans charts, or builds a music library. The skill picks from music that already exists.
- Do not write that the output was judged good. The tools measure faults; a person listens.

## Checks before publishing

```bash
python tools/run_tests.py
python tools/check_i18n.py
python tools/check_docs.py
python tools/bgm.py demo demo-out
claude plugin validate .
git status --porcelain        # the checks must leave nothing behind
```
