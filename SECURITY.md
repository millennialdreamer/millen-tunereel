# Security

## Reporting

Please report security problems privately through GitHub's "Report a vulnerability" button on the repository's Security tab. Do not open a public issue for them.

Useful to include: what you ran, on which system, what happened, and what you expected.

## What counts

- A cue sheet, subtitle file, song title or config value that makes the tools run a command, or read or write a file, outside what the documentation says.
- A crafted response from a platform that does the same.
- Private data (anything under `local/`, cached platform comments) ending up somewhere it should not.

## What the tools do on your machine

- They run `ffmpeg` and `ffprobe`, and `yt-dlp` only if you turn the `youtube` source on.
- They write next to the output file you name, next to the film or audio file you analyse (`_bgm_analysis_<name>/`, `<audio>.analysis.json`), into the folder you give `demo` (or a new temporary one), and into the cache folders shown by `python tools/bgm.py config`.
- They contact the network only for the sources listed in `sources` (Wikipedia by default) and for LRCLIB when you ask for lyrics. They never download a model: the optional speech-detection model is used only if you have put its two files in place yourself.

## Supported versions

Only the latest version on the default branch.
