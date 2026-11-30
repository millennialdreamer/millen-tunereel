# Contributing

This skill grew out of one author's test previews. What it lacks most is other people's ears.

## The most useful thing: a listening report

Open an issue with the "Listening report" template and tell us:

- the film type (drama, voiceover, no-dialogue) and roughly what the film is about;
- the direction used (fit-first or recognition-first) and the audience it is for;
- the track that was picked, and the two or three it was picked over;
- what a person heard: where it worked, where it did not, in their own words;
- the self-check output, if you have it.

One report about one film is welcome. Do not attach copyrighted audio or video; a description is enough.

## Changing the rules

- English is authoritative. Change the English file first, then the matching files in `zh/` and `ja/`. `python tools/check_docs.py` must pass: it checks that the three have the same sections and tables.
- A rule needs a reason someone can check: a film, what was heard, by whom. Numbers are starting values; say how many samples stand behind a number.
- Do not turn one person's taste into a shared rule. Taste goes in `local/`, which is private and git-ignored.
- Do not add "what is trending" lists or build a song library. The skill only checks named candidates; it does not scan charts.

## Changing the tools

- `python tools/run_tests.py` must pass. The suites are offline; add a test with a faked response rather than a live call.
- The program is written in English. Every message for people has an ID and English, Chinese, and Japanese versions in `tools/i18n_catalog.json`. Add or change all three versions together; `python tools/check_i18n.py` must pass: it checks that every ID has all three languages, that placeholders match, and that no Chinese or Japanese text remains in the code.
- With `BGM_LANG=zh`, the JSON the tools write must keep its Chinese field names and values exactly as they were: existing cue sheets, caches and scripts depend on them. Printed sentences may be corrected.
- No new network source without its terms: add a row to "Platform terms" in `tools/README.md` (all three languages) with links to the pages you read and the date. Sources whose terms forbid automated reading, or are unclear, stay off by default.
- No code that gets around a block, a rate limit or a login.

## Pull requests

Keep them small and say what you ran. If you changed behaviour, say what a user will see differently.

## Licence of contributions

By contributing you agree that your contribution is released under the licence in `LICENSE`.
