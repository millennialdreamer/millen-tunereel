**English** | [中文](README.zh.md) | [日本語](README.ja.md)

# Demo: seventy seconds of a cartoon, scored by the skill

A real run of the seven steps on a film anyone may redistribute, with music anyone may redistribute. Nothing here was tuned afterwards; the cue sheet and the self-check output below are what the run produced.

| File | What it is |
|---|---|
| [`caminandes2_scored.mp4`](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_scored.mp4) | The skill's result: the film's own soundtrack muted, one existing track laid under it |
| [`caminandes2_original.mp4`](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_original.mp4) | The same seventy seconds with the film's own score and sound, for comparison |
| [`cue_sheet.json`](cue_sheet.json) | The cue sheet the agent wrote; `python tools/bgm.py preview cue_sheet.json` turns it into the scored file |

**Read this first.** The film already has a score, written for it by Jan Morgenstern, and it won an award. This demo does not claim to beat it. It shows what the skill does when it is handed a picture and has to find something that already exists: which track it names, why, what it does with it, and what it admits it cannot judge. Whether the result is any good is for a listener to say; the tools cannot hear.

## The run

Settings were the public defaults: English interface, reactions read from Wikipedia only, downloads off. The candidate pool was limited to three tracks by Kevin MacLeod, because a public demo needs music that may be redistributed. A normal run is not limited to a library.

**The film as the agent read it.** No dialogue, not cut to a beat (15 cuts in 70 s). A llama wants what is on the other side of an electric fence. It tries, is thrown back, tries again; at 30.9 s the camera closes in on its tail drifting toward the wire, at 32.4 s it is hit, and the flash is seen from space. In the morning it sits scorched beside the bush it wanted, and at about 55 s the bush goes up in flames. Small, mischievous, a plan that fails twice. What must not happen: the music laughing before the picture does.

**The three songs.**

| Track | Direction | Verdict | Why |
|---|---|---|---|
| Sneaky Snitch | fit-first | **chosen** | Tiptoeing, low and unhurried (86 BPM), with gaps between phrases where a visual gag can land. The core matches: someone scheming who is about to be caught |
| Fluffing a Duck | fit-first | fallback | Bouncy and comic, but it would sit under any funny clip; music that fits everything is not a fit for this film |
| Monkeys Spinning Monkeys | recognition-first | rejected | Recognised (Wikipedia's article on the composer lists it among the most played tracks on TikTok), and that is the problem: on a cute-animal clip the reaction is "this one again" |

For the other two tracks the default sources could not confirm how well an audience knows them; the brief says so rather than guessing.

**One piece of design.** The film gives a reason to stop: the close-up of the tail, where the audience waits for the result. The music stops at 30.87 s on the end of a phrase and comes back on the hit at 32.37 s from the start of a later phrase, placed so that the track reaches its own ending under the credits instead of being faded. Everything else is left alone.

## What the self-check said

```text
Output: scored.mp4
Music enters at 0s and exits at 70.0s, covering 98% of the video | stops: 1 | skipped song sections: 0 | ducking mode: whole_segment
⚠ Lay warning: This song has 10 dB of energy below 200 Hz, which phone speakers cannot reproduce. It may meter loud but sound quiet and thin on a phone. Music is the only sound in a no-dialogue film. Try a song with more midrange or use another passage.
⚠ Lay warning: To reach the final loudness, the loudest peaks were limited by 5.0 dB. Too much limiting can make the sound dull. Lower "output_loudness_lufs" or use a section with less variation.
Film type: no_dialogue
[Pass    ] hard fault | 1 Dialogue stays above the music: No dialogue (the original audio was entirely muted); skip this check
[Pass    ] hard fault | 8 Music is not ducked up and down: Times the lay process lowered the music: 0
[Pass    ] hard fault | 9 Music is loud enough: Final film: -14.3 LUFS (target -14; within 1.5 counts as reached), peak -1.6 dBTP (must be no more than -0.5), limiter reduced at most 5.0 dB
[No issue  ] reminder | 3 Ending falls at a phrase end or quiet point: Song used through 136.13s, the fade-out misses a phrase ending; the nearest is at 136.62s in the song (offset 0.5s); the 1.5 seconds before the fade-out are 28.5 dB lower than the whole-song average
[No issue  ] reminder | 4 Music does not run from start to finish: Music covers 98% of the film and enters at 0s; stops: 1. Filling a no_dialogue film is normal
[No issue  ] reminder | 5 Every cut falls on a song boundary: 3 cuts all fall on boundaries or phrase gaps found by analyze-track
[Not compared  ] fit | 7 Fullest point stays within the fullness limit: Fullness of the used song section: 7–16; the fullest is the song over the 8 seconds starting at 29.4s. The cue sheet has no "fullness_limit", so it cannot be compared (set the limit for each series; see section 7 of references/04_texture_dictionary.md)
[Not compared  ] fit | 11 Not too intense or agitated: Laid music: roughness 0.076, brightness centroid 625 Hz, percussion share 7%. This film type has no benchmark yet; only the numbers are reported (see section 10 of references/04_texture_dictionary.md)
[Aligned  ] design | 2 Most important moment aligns with a song boundary: Aligned with the start of a phrase at 98.5s in the song (offset 0.0s); this moment also falls just as the music returns after a stop, jump cut, or song change
[Aligned  ] design | 6 Music loudness change at the most important moment: It is silent before 32.37s; music enters from silence (-14.0 dB over the next 3 seconds). Note: this shows only that it got louder, not whether the returning music fits
[Not done  ] design | 10 Cut points land on beats: The cue sheet has no "film_analysis" (beat-matching was not done)

0 hard fault(s) failed.
Reminders, fit, and design checks are only guides; do not change songs just for them. Fit (character, timbre, visual style, associations) cannot be measured and needs a human listen.
Release status: Awaiting a human listen: this is a preview. The self-check can measure hard faults, but not fit, associations, or whether this song can legally be used. Do not publish until someone has listened from start to finish, approved it, and confirmed that the song may be used
```

Measured afterwards on the laid music track: silent from 30.9 to 32.3 s; loudest from 47 to 56 s (-14.9 dB); the track's own ending fades between 66 and 67.5 s.

## What this demo does not show

| Limit | What it means here |
|---|---|
| The two warnings stand | The chosen track is bass-heavy and will sound smaller on a phone, and reaching -14 LUFS cost 5 dB of limiting on its accents. The run kept the track and says so |
| Muting the soundtrack removed the sound effects too | The film's music and effects are one track; the tools can keep it or mute it, not separate it. The hit at 32.4 s is silent in the scored version |
| Three candidates, one composer | The pool was limited by what may be redistributed, not by what would suit the film best |
| The chosen track is on the skill's own overused list | `references/03_association_risks.md` and card 35 of `references/02_sound_worlds.md` name "Sneaky Snitch" (and "Monkeys Spinning Monkeys") as worn out, an observation from Chinese-language platforms. With only three redistributable tracks to choose from, the run used it anyway; with an open choice, for that audience, it would be avoided |
| Fit was not measured | It cannot be. The reasons in the table above are the agent's reading, and a listener may disagree |

## Run it yourself

The music and the full film are not in this repository, and the two clips above are not in the current tree either: they stay at tag `v0.13.2`, so that installing the skill does not copy 10 MB of video. Get "Sneaky Snitch" from incompetech.com and the film from the Internet Archive (item `Caminandes2GranDillama`).

Relative paths in a cue sheet are read from the cue sheet's own folder, wherever you run the command, so keep the film and the track next to it:

1. Make a working folder and copy [`cue_sheet.json`](cue_sheet.json) into it.
2. Cut 0:55–2:05 of the film and save it there as `film.mp4`.
3. Save the track there as `tracks/sneaky_snitch.mp3`.
4. From that folder, run the three commands below, replacing `<skill>` with the path of this repository.

```bash
python <skill>/tools/bgm.py analyze-video film.mp4
python <skill>/tools/bgm.py analyze-track tracks/sneaky_snitch.mp3
python <skill>/tools/bgm.py preview cue_sheet.json
```

The result is `scored.mp4` in the working folder.

## Credits

| Work | Credit | Licence |
|---|---|---|
| Film: *Caminandes 2: Gran Dillama* (2013), excerpt 0:55–2:05, re-encoded | (CC) Blender Foundation, caminandes.com. Directed by Pablo Vazquez; music and sound by Jan Morgenstern | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| Music: "Sneaky Snitch" | Kevin MacLeod (incompetech.com) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `caminandes2_scored.mp4` | The film above with its soundtrack removed and the track above edited and laid under it | The two licences above apply to their parts |

The repository's Apache-2.0 licence covers the code and documents, not these two video files.
