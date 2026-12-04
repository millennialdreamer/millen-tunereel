# Find Songs an Audience Recognises (认得): Recognition-First (流量向)

Commands are written `bgm <command>`, short for `<skill>/.venv/bin/python <skill>/tools/bgm.py <command>` (`<skill>` is the skill folder; on Windows the Python is `<skill>\.venv\Scripts\python`; with no `.venv`, `python3 <skill>/tools/bgm.py`). See “Small tools” in `SKILL.md`.

In the main file's “Two Directions” section, recognition-first means “Wait, it's this song!”—recognised, unexpected, and a particularly good fit. This document explains how to find songs and where to check them.
Status (as observed): For Chinese-speaking audiences, this approach has been used to score (配乐) about forty previews (试听片). People listened to 4 of them and said the music fit; no one has listened to the rest. For other audiences, it has only been tested to the point of “the data can be read”; not one film has been scored.

## Remember what gets it wrong
The easiest mistake is **matching lyrics to images**. A lyric says “left hand, right hand,” so you score chopping vegetables; an allusion is about “being kicked out and invited back,” so you score someone's return to a job. 7 such cases were tried, and listeners said, “Basically all wrong: people's reactions when they hear these songs are completely different from the meaning you matched from the lyrics.”
When people hear a song they recognise, they do not read the lyrics. The song already carries a whole bundle of things in their minds: a period of life, an emotion, and the situations where they usually hear it.

**Never use these as reasons to choose a song**: the literal meaning of the title or lyrics matches something in the image; allusions, homophones, or analogies; “it's unexpected because the genres are different”; “I think it feels like it fits.”
(If the user explicitly asks for a homophone joke or a lyric joke, do that—that is their design, not your reason for choosing the song.)

## Eight steps

0. **First decide who this film is for.** “Recognises” and “what it brings to mind” are about a particular audience. The same song gets different reactions from different groups (“Seven Nation Army”: English sources say “collective pressure”; top comments (热评) from Chinese listeners say “the whole stadium sings after a goal”). Write down the language. If audiences in different regions who speak the same language differ a lot (the US and India for English; Spain and Mexico for Spanish), write down the region too. If no one says, use the speech and subtitles in the film and the platform where it will be posted. Follow this audience through every step below.
1. **Write the target reaction first. Do not include song titles at this step.** Keep it broad—public reactions a song brings to a group of people fall into only a few broad kinds: memories of a period, childhood, nostalgia, rousing support, regret in love, light comedy, a failure, an awkward ending, finally getting what you waited for, an expert appears, quiet healing, tension that something is about to happen, memories of a particular TV series or game. Describe the reaction the film needs at this broad level, then add one sentence saying “which moment in the film needs it most.” If you write a detail unique to this film (“remembering sitting on the floor watching an older relative fix something as a child”), no song will match it (tried; all 13 songs were judged not to match).
   Also check whether the film has a **fixed-use moment**: a reversal, a failure, an entrance, an appearance, a success at last, a farewell, or a flashback. Songs with fixed uses are used for these moments.
2. **Generate 8 candidates from the reaction.** Ask “Which songs immediately come to this audience's mind when they want this kind of reaction?” not “Which song's lyrics match?” **Recognised means recognised by this audience**: their hits, themes from films, animation, and games they watched growing up, meme songs (梗曲) with fixed uses online, famous classical passages everyone knows, and foreign-language songs that are also famous in their community. Songs famous only in another language community do not count. For each song, specify which version and which passage people will recognise.
3. **Read this audience's reactions to each candidate, then decide** (`bgm reactions "title" "artist" --audience zh|en|ja|ko|… [--region US]`). Where to read is in the next section. This checks candidates already named. **It is not a search for “what's popular lately.”**
4. **It counts as recognition-first only if all four conditions pass**:
   - This audience recognises it (see “How much counts as recognised” below for how to tell);
   - The public reaction you read is the same kind as the target reaction (compare at a broad level; it need not mention the specific thing in the film);
   - The version and passage are clear;
   - There is a place for it in the film.
   If it does not pass, downgrade it to fit-first (契合向) or do not use it. **Do not avoid using it just because you “cannot prove it”**—three screening gates were tried, yet none of the songs in the 4 previews that listeners said fit passed them. If evidence is insufficient, write “no evidence” as it is and leave it for a human listen.
5. **Get the exact version named in the track brief (点歌单).** If the original version is specified, live variety-show performances, covers, remixes, and arrangements do not count. Use `bgm fetch "title" --original-duration <seconds>` to compare against the original duration. After fetching, still check the title and channel—a cover by someone else has been found with a duration that matched to the second. If specifying an instrumental or backing-track version (common for voiceover (口播) films), check its source and confirm that the passage people recognise is still there.
6. **For songs with vocals, get the lyrics first** (`bgm lyrics <audio> "title"`). Do only three things: check whether the passage you plan to use contains profanity or content that conflicts with the film (some meme songs are profanity-filled rap all the way through, though the meme is only in the first ten seconds); find the second where the chorus starts; find a window without singing (for voiceover films). **Do not use lyrics as a reason to choose the song.**
7. **The passage people recognise should appear early** (in the first few seconds), or fall at its fixed-use moment.

When scoring a batch of films, there are only so many songs that people recognise and that work well. Several films may select the same song (tried: one song was selected by 4 films). First come, first served; later films use the second choice. Do not repeat a song within the same account or series (see “used-songs list (用过清单)” in the main file).

**“Recognised” means recognised over the long term; do not chase “what's popular this week.”** Models do not know what's popular this week, and the tool does not scan charts at run time. Add current hits in periodic updates (`UPDATING.md`).

## Where to read (no login needed; what has been read is recorded and is not read again)

| Audience | Where to read | What it tells you | Default |
|---|---|---|---|
| Chinese | Chinese Wikipedia (read only when NetEase is off; mainland audiences rarely use it, so treat it as weak evidence); top comments for the song on NetEase Cloud Music (sorted by likes), total comment count; search Bilibili for “song title BGM” | What listeners say it brings to mind; what others use it with | Wikipedia on; NetEase and Bilibili off |
| English | English Wikipedia (the opening and the “In popular culture / Legacy” sections); Know Your Meme; YouTube top comments | How it is used; whether it is a meme | Wikipedia on; other sources off |
| Japanese | Japanese Wikipedia (including “タイアップ”); Niconico Pedia; YouTube top comments | Which work the song belongs to; how it is used online in Japan | Wikipedia on; other sources off |
| Korean | Korean Wikipedia article text; comments under the song on Melon (sorted by likes); YouTube top comments | The Korean equivalent of NetEase Cloud Music top comments. Few people use Korean Wikipedia; read only its article text, not its page views | Wikipedia on; Melon and YouTube off |
| Other languages | Wikipedia in that language; YouTube top comments | There is currently no comments section on their own platform, so evidence will be thin | Wikipedia on; other sources off |

With the default config, recognition evidence mainly comes from Wikipedia page views, certifications, charts, and descriptions of how a song has been used in the article. The user must enable the top-comment half in `sources` (the old Chinese name is `来源`). If a source is disabled and was not read, write “not read” in the rationale (理由书); do not treat it as “nobody recognises it.”

For every non-Chinese audience, there are also three numbers: page views for that article on Wikipedia in that language over the last 12 months; sales certifications and peak chart positions by country on the English article (use `--region` to show one region); YouTube views (worldwide, not by country).

Things to watch for while reading:
- **First check whether the result is the same song.** The tool gives a match verdict (`identity_match`); this is often wrong (translated titles and original titles differ). Use the entry it selected (`retrieved_item`, printed on each source's first line) and judge for yourself. Do not treat old records whose verdict says “check whether it is the same song” as evidence; try another name and reread (`--aka "what this audience calls it" --refresh`).
- **Not being able to read anything does not mean people do not recognise it.** When a platform lacks rights to an artist’s recordings, it may have only covers of their songs, with only a few comments; a classical piece or a film theme may be scattered across hundreds of recording entries, and the one fetched often has no reviews; meme-song audiences may know only a nickname (“Frolic” is called “消消气主题曲” (“the calm-down theme song”) online in Chinese). For these cases, add `--aka` and focus mainly on the “what others use it with” half. If nothing can be read from either source, write “no evidence” as it is; do not force a recognition judgment. (Of 114 foreign songs tried for Chinese audiences, nothing could be read on NetEase Cloud Music for 38.)
- **One audience's reactions cannot stand in for another's.** What you find online in English does not count as Chinese listeners' reactions, and vice versa. YouTube top comments are written by people from many countries. The tool separates them by language; it shows the comments written in this audience's language. If none of the most-liked comments are in that language, it means the video has not drawn that audience.
- **Top comments under official music videos often discuss the video or boost view counts**, and do not say what the song brings to mind. Top comments for older songs and meme songs are more useful. Give more weight to the Wikipedia and encyclopedia side.
- Most top comments are personal stories (breakups, jokes); discount them when judging the public reaction.
- If a source reports an error, rate limit, or page redesign, the tool marks it `fetch_failed` (English output: “fetch failed”)—that means it could not read the source, not that “nobody recognises it.”

## How much counts as recognised
The threshold has not been validated. These are only rough measures. State the basis in the rationale:
- Chinese: Thousands of NetEase Cloud Music comments means some people listen to it; tens or hundreds of thousands means it is a household name. Comment count only shows that people listen; it does not show “how many people who come across it recognise it.”
- For other audiences, consider these three together: ① whether the Wikipedia article in that language says things like “widely known” or “often used for…”; ② whether the region has sales certifications and whether it charted; ③ where its page views fall against reference songs in the same language. The references were measured in 2026-11 using a few dozen songs (the person who compiled them chose both groups of songs):

  | Language | Widely recognised | Niche | Notes |
  |---|---|---|---|
  | English | 150,000–640,000 | 3,000–8,000 | The groups are distinct |
  | Japanese | 44,000–124,000 | No clean group could be measured | Foreign songs also famous in Japan: around 15,000 |
  | Spanish | 19,000–52,000 | Around 2,000 | Broadly distinct |
  | Korean | — | — | Korean Wikipedia is not used; this number cannot be used |

- Page views underestimate instrumental themes and meme songs that people recognise by ear but cannot name (Yakety Sax and the Mission: Impossible theme have only 50,000–60,000 in English). For these, use ①. Page views in different languages cannot be compared.
- These numbers systematically lean toward older songs, platforms that can be read, and Chinese and English. When evidence for a small-language audience is thin, say so and have someone who knows that audience listen.

## How recognition-first fits the three film types (片型)
- **Voiceover**: A recognised melody competes with the voiceover. Options: use an instrumental or backing-track version (write “backing track” in the version field when fetching), an instrumental passage from a soundtrack, or use the lyrics timing and only use a window without singing (do not loop a few seconds of intro throughout the whole film); or let the main melody appear only for two or three seconds at the start or in a part at the end with no speech, and use its rhythmic passage underneath in the middle. Keep the same volume rules.
- **Drama (戏)**: Music still sits behind dialogue (台词). Recognised songs work best where there is no dialogue.
- **No-dialogue (无台词)**: Music is the main subject, so this is the best fit for recognition-first. Songs with vocals can be used, but do not match lyrics to images.

## Balance
- If recognition-first is rejected, go back to the fit-first song in the track brief, **not to another, more popular song**. If fit-first is rejected as “not memorable,” switch to the recognition-first song in the track brief, **not to an even more obscure fit-first song**.
- **Do not take either too far**: recognition-first does not mean using a hit song in every film; fit-first does not mean recognised songs are now forbidden.
- Platforms are more likely to detect copyright in recognised songs. Before using one, pass the main file's “Two bottom lines.”

## What can happen over time (users need to know)
- **Everything starts to sound alike**: Everyone picks songs they recognise, so the same types of films get the same few songs, and “recognised” becomes “this song again.” Check “worn-out pairings” (套路) on each card in `references/02_sound_worlds.md`; record songs used on your account in the used-songs list.
- **A song's meaning can change**: An artist gets into trouble, or an event gives a song a new meaning. Read records and lists do not learn this on their own. Before publishing, think again about the chosen song: has anything recently become associated with it? Think especially carefully if the film is celebratory or commercial. If unsure, change it.
- **Read records expire**: By default, reread every six months; use `--refresh` any time something seems wrong.
