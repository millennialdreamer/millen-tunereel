# How to update

The rules of this skill grew out of films that were tested. They will become outdated. There are three kinds of updates.

## Routine updates (after each film)
- What the user said: record their exact words in `local/taste_profile.md`. Change only the part they named.
- Which song was used: record it in `local/used_songs.md`.
- If a song cannot be fetched, or its measured results differ greatly from what was expected, add a note to the relevant card in `references/02_sound_worlds.md`.
- **Do not change the main file because of one user's opinion.** Put that person's opinion in their taste profile (口味档案). Change the main file only when the finding holds across users and projects.

## Regular updates (once a quarter is suggested)
Do market research only at this point, not for every film.

| What to update | Why it becomes outdated | How to update it |
|---|---|---|
| No-go zone (雷区) list (`references/03_association_risks.md`) | New memes (梗) keep appearing; the model knows only what predates its training cutoff | Use the brief below, separately for each audience |
| Clichés (套路) (the "worn-out pairing" line on each card in `references/02_sound_worlds.md`) | New songs get overused | Same as above |
| Examples that mean different things to different audiences | Platform trends change; a singer gets into trouble, or an event gives a song a new meaning | Pick a few songs used frequently recently and check each one once |
| Sound worlds (声音世界) | New composers, soundtracks, and scenes appear | Look for well-regarded soundtracks and instrumental albums from the past year |
| Entries marked "written from knowledge, not checked" | They may have been wrong from the start | Check a sample and correct errors |
| Whether the tools still work | Platform APIs and pages change | Run each tool once ("Self-tests" in `tools/README.md`) |
| Songs already checked | Comments and usage change | Recheck automatically after six months by default; use `--refresh` when something seems wrong |
| Starting values (起步值) | They have not been validated | Once the used-songs list (用过清单) has reached the teens, adjust them against listener feedback |

### Research brief (for a person or an AI with internet access; make one for each audience)
```
Task: Update a list of "scoring (配乐) no-go zones and clichés" for an audience in [language, region].
Research (look only at the last 6 months):
1. On short-video platforms commonly used by this audience, which songs or instrumental tracks recently became memes? For each: title, artist, what the meme is (one sentence), roughly when it took off, whether a remix or sped-up version is popular, and links to two or three examples.
2. Which songs have recently been used heavily as background music, with comments such as "又是这首" (this song again) or "听腻了" (tired of hearing it)? For each: title, artist, what content it is mainly paired with, and the exact wording and links for two or three such comments.
3. Have any old songs suddenly become popular again? Why? Has any song changed meaning because the singer got into trouble or because of an event?
4. Well-regarded film, series, animation, and game soundtracks from the past year, plus instrumental, ambient, and neoclassical albums: title, composer, and one sentence on how each feels. Choose ones that have not been overused in short videos.
Requirements: Link every item; distinguish "I saw many people use it this way" from "an article says so"; write "not found" when you cannot find something, and do not invent from memory; stop if a login is required.
Deliverable: one Markdown file, with a section for each of the four items above.
```

## Each time you try a new film type (片型)
When you encounter a kind of film not yet tested (a long educational film, a song with vocals, two songs in sequence, voiceover (口播) in another language, etc.):
1. First run the current process and **measure the music track segment by segment**. Do not look only at whether the self-check (自查) passed. This has happened: after a jump, the level rose 6 dB, while all three hard faults (硬伤) showed "passed" at the time.
2. Find two or three professional finished films of the same kind. Measure their original scoring (the proportion of cut points (切点) on beats, loudness, and the difference between voiceover and music) as a reference.
3. Fix problems found in the tools where possible (report them or correct them automatically), rather than adding another rule to the main file.
4. Promote a finding to the main file only after someone has listened and given feedback. If nobody has listened, call it a "starting value".

## Prevent swings between extremes
- **All numbers are starting values.** Most have only one or two samples. Do not treat findings in the text that state a sample size as settled conclusions.
- Before changing the main file, check which existing rule conflicts with the new one. Delete the conflicting rule then; do not leave two versions.
- When you change the main file to set priorities or direction, also state how far it must not go.

## Keeping the three languages in sync
Use the English version as the source of truth. Change the English file first, then sync the matching files in `zh/` and `ja/`. Run `python tools/check_docs.py` to check whether each section in the three language versions has the same number of table rows. The program is written in English; use `python tools/bgm.py <command>` as the single entry point. The Chinese script names are gone. Every prompt, warning, and error message has an ID and English, Chinese, and Japanese versions in `tools/i18n_catalog.json`, and is output as a whole sentence in the interface language. Add or change all three versions together. Run `python tools/check_i18n.py` to check that every ID has all three languages, placeholders match, and no Chinese or Japanese text remains in the code. Put each user's own taste only in `local/`.
