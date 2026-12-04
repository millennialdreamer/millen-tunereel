# 04 Texture (质感) Dictionary

Commands are written `bgm <command>`, short for `<skill>/.venv/bin/python <skill>/tools/bgm.py <command>` (`<skill>` is the skill folder; on Windows the Python is `<skill>\.venv\Scripts\python`; with no `.venv`, `python3 <skill>/tools/bgm.py`). See “Small tools” in `SKILL.md`.

**Evidence note**: The correspondences were compiled from common conclusions in music psychology. Sources have not yet been checked. The numbers are marked as project delivery requirements, measurements from small samples, or uncalibrated starting values (起步值). Small-sample measurements do not mean they apply to every film type (片型), project, or playback device. Listening feedback always states the sample range.

## I. What the measurements correspond to in listening
| What is measured | Low | High |
|---|---|---|
| Tempo (beats per minute) | 70 or below: still, heavy, solemn, sad | 130 or above: urgent, excited, tense. 70–100: unhurried; 100–130: light and brisk |
| Bright/dark (major/minor) | Minor: dark, worried | Major: bright, warm. This is only a tendency; slow major music can still be very sad |
| Pitch | Low register: heavy, threatening, grounded | High register: light, bright, vulnerable |
| Loudness and variation | Small variation: steady, restrained | Large variation: strongly dramatic |
| Sparse/dense (notes per second) | Sparse: negative space, quiet | Dense: busy, full |
| Connected/separated | Connected: soft, lyrical | Separated: playful, tense, mechanical |
| Timbre | Dark, round: warm, close | Bright, sharp: cold, piercing |
| Reverb | Dry: close, private | Large: distant, spacious, evocative of memories |
| Beat | No clear beat: floating, dazed | Strong beat: driving; the body moves with it |
| Harmony | Consonant: stable | Dissonant: uneasy |

## II. How much headroom a song uses (1 least, 5 most)
| Feature | Usage |
|---|---|
| A long sustained bed with no melody | 1 |
| Repeated patterns and looping drums, with no main melody | 2 |
| A clear instrumental melody | 3 |
| Wordless voice, humming | 3 |
| Lyrics in another language | 4 |
| Lyrics in the same language as the film | 5 |
| A famous song the audience recognises (认得) | Add 1 to the applicable base score |
| Large variation, with sudden accents | Add 1 to the applicable base score |

## III. How much headroom the film leaves
| Film condition | Headroom | Usable up to |
|---|---|---|
| Chinese voiceover (口播) throughout, at least 4 Chinese characters per second, with a shot change every two or three seconds | Very small | 1–2 |
| There is narration but it has pauses, or there is space between dialogue | Small to medium | 1–2 while people speak, up to 3 in the gaps |
| One or two lines occasionally, with long stretches of image only | Medium to large | 2 while people speak, up to 4 otherwise |
| Nobody speaks at all, and the shots are long | Large | Up to 5 |

**Headroom changes within one film.** Use a weak section of the song where people speak; only show the melody where nobody speaks. “4 Chinese characters per second” applies only to Chinese. Do not apply this character rate directly to other languages. Judge from the share of speaking time, pauses, and shot density. If a number is needed, calibrate it separately for each language.

## IV. How many points the image has earned, and how strong the music can be
**The table below says “how far the music may go,” not “how far it must go.”** If a film has a moment like the one in the third row, the music can open up there. Its fullness (体量) must stay within what the film can support. The old instruction to “you must use the strongest section and rate it toward the high end” is void.
| What is happening in the image | Music ceiling |
|---|---|
| An ordinary small event, with no conflict | Light. Do not use large variation |
| There is something at stake; someone is waiting for an outcome | You can let the music build, but do not use the strongest section |
| A turn happens, a secret is revealed, or a character makes a decision | You can consider using the strongest section; “once” is only a short-film test-mix starting parameter, not a universal limit on the number of times |
| After the strongest section | Usually consider pulling it down; whether to peak again depends on film length, chapters, and narrative purpose |

## V. Loudness of dialogue lines (台词) and music (small-sample measurements and project parameters)
The loudness numbers, applicable film types, and evidence status are collected in Section VIII. The test-mix method for ducking (让位) uses one fixed volume per section and does not follow dialogue up and down (`bgm lay` defaults to `whole_segment`). The old method—combining dialogue lines no more than 2 seconds apart into one event, ramping the music down over 0.6 seconds and back up over 1.0 second—is used only when the cue sheet (编排单) explicitly sets `"ducking_mode": "per_line"`; these are parameters of the current implementation, not requirements for every project.

## VI. Where the melody really comes in
Listening feedback says that when the music has already started timing but no sound can be heard for the first ten-plus seconds, the start point is judged incorrectly. The start is not where there is “a little sound”; it is where the loudness is at the same order of magnitude as later. When measuring, look for the second when the loudness curve first reaches the average level of the later section.

## VII. The fullness ruler (7 samples; starting reference only)
Measurement method: in this section's time-frequency representation, measure what percentage of cells are less than 30 dB below the loudest cell in this section. A whole song, a section, and an 8-second window each use a different range, so their fullness values cannot be compared with each other. If parts with very different loudness are measured together, the quieter part lowers the fullness value. Thresholds such as the fullness ceiling are based on this measurement. The more instruments there are and the fuller the sound, the higher the number. Item 7 of `bgm check` uses this. `bgm analyze-track` also reports the fullness of each section, so you can see it while choosing a song without waiting for the lay operation (铺片) to finish.
| Section | Fullness | Listening feedback from one series with a fixed sound world (声音世界) |
|---|---|---|
| The full-orchestra section of “Reprise” (“ふたたび”, orchestral version) | 64 | Negative: 「并不适用于这么宏大的音乐」 (It does not suit music this grand) |
| Climax of “人生のメリーゴーランド” | 45 | Positive |
| After the strings enter in “あの日の川” | 38 | Style-positive: 「对上了」 (It matched) |
| Chorus of “すずめ” | 37 | Positive |
| Second half of the piano version of “いつも何度でも” | 24 | Positive |
| First piece of Schumann’s *Kinderszenen* | 18 | Negative: 「只能说是不出错」 (The only thing you can say is that it does not make a mistake); the problem is no lift, not simply that it is small |
| “風のとおり道” | 17 | Positive |

- **Fullness 50 is only the test-mix starting ceiling for the series above**, inferred from positive feedback at 45 and negative feedback at 64. The middle was not tested. Other projects do not inherit this ceiling and may have no fullness ceiling.
- Low fullness does not mean it fails (17 was accepted); what matters is whether it opens up at that moment.
- This ruler cannot measure character: the same 45 can be a lively, lilting waltz or solemn brass.
- **This measurement may rate “small music with background noise and large reverb” as very full** (old records, lo-fi, ambient music). All 7 samples are piano and orchestral; these categories were not tested. The table records only those 7 samples in that series and is not a cross-series ceiling. Recalibrate before changing series or genre.
- In the table in Section I, only tempo, variation, onset density, and fullness are tool measurements; brightness/darkness, timbre, reverb, and harmony depend on understanding the track and are not measured values.
- The “headroom” in Sections II and III is another way of saying “keep the music from upstaging (抢戏) the film.” A film with dense speech and fast cuts needs emptier music. The `headroom_use_estimate` reported by `bgm analyze-track` is only a rough estimate.

## VIII. Loudness for three film types (project requirements, test-mix measurements, and starting values)
| Film type | How to set the level | Number | Source |
|---|---|---|---|
| Drama (戏; scripted scenes with dialogue) | Minimum level of each dialogue line above the music | 15 dB | Delivery requirement for an animated short-drama series in one fixed sound world; not the default for every video with dialogue |
| Short, fast voiceover test mix | Voiceover average while speaking louder than music by | **About 13 dB in the phone band (200 Hz and above), at most 17; at least 10.5 dB per line** (level-setting parameter; limiting takes off about another half dB; a single finished preview (试听片) measured about 12.5 and 10.0). Full-band measurement: about 8 dB, at most 12, at least 6 per line | A test mix of one Chinese hot-topic short voiceover and one song: a full-band difference of 16 dB was reported as too quiet. After adjustment, the full-band difference was about 8 dB, and listening feedback no longer flagged low volume. The song’s energy below 200 Hz was 6 dB higher than the voiceover, so the phone-band equivalent is about 13 dB. This is one sample only; it does not represent other voiceovers, languages, or devices |
| Voiceover, no-dialogue (无台词) | Overall loudness of the finished film | -14 LUFS, with true peak no higher than -1 dBTP | A common streaming-platform reference starting value; Measurements have previously found YouTube using this value. It is not a single standard for all platforms. When the release target is unknown, report the measured value and the assumption used |
| No-dialogue | Difference between the music’s own quietest and loudest parts | Remind when the quietest 8 seconds are at least 14 dB below the loudest 8 seconds | Uncalibrated reminder starting value. Classical recordings commonly have 15–20 dB; on phone speakers, the quiet parts cannot be heard |
| No-dialogue, with original audio (原声) kept | Music louder than sounds in the original audio by | Remind at 8 dB or more | Uncalibrated reminder starting value; the research found no direct number |

- **Platform loudness information (consulted before, not fully verified)**: No public target loudness was found for Douyin or TikTok, and there is no comparison result from uploading versions at different loudness levels and measuring the downloads. Volcengine Video-on-Demand measures loudness and its player has a “volume leveling” function, but it has not published a target value (official documentation https://docs.volcengine.com/docs/4/4657/); CapCut’s “Normalize Loudness” target is -23 LUFS (official site https://www.capcut.com/resource/audacity-normalize); one user post says Jianying Pro (剪映专业版) has a “Douyin -12 LUFS” setting, but this is a single unverified source; practitioner voiceover-finished-video materials mostly fall between -16 and -12. An old test mix proposed trying -12 when the audio sounded light in a feed, with a range of -16 to -12; this is not a platform standard or verified conclusion. A planned comparison of three versions at -9, -14, and -20 LUFS was not completed.
- **Phones do not reproduce low frequencies**: Most phones substantially attenuate frequencies at or below 200 Hz, and 100 Hz is almost absent (LANDR https://blog.landr.com/make-bass-audible-phone-speakers/). So use 200 Hz as the boundary for “audible on a phone”; 200–500 Hz is also weak on phones (inference).
- Sources for voiceover films vary widely: research says at least 10, MediaStorm says 20–22, overseas long-video tutorials say 18–24, and Chinese short-video creators say 9–12. The difference may relate to film type: short voiceovers for Chinese short-video audiences often use music as thrust; long videos need speech to remain clear for longer, so music may act as a bed. The 13/10.5 dB in the table comes only from a phone-band test mix of one Chinese hot-topic short voiceover and is a starting value; long-form educational films and other languages, platforms, and devices need separate settings.
- For a bed under voiceover: no voice, no ear-catching main melody, steady rhythm, and not too much loudness variation. The lower the `vocal_band_ratio` from `bgm analyze-track` (the share of energy from 1–4 kHz), the less it blocks the voiceover. Two trap tracks once used as voiceover test references were 0.04; the introduction of *The Rite of Spring* was 0.41. There is no decision ruler yet.
- `bgm lay` defaults to cutting 3 dB around 2.5 kHz for voiceover films (`vocal_space_cut_db`; write 0 for no cut). One measurement showed a small effect: music in the voice band (1–4 kHz) was only 1.1–1.5 dB quieter, overall loudness changed by 0.1 dB, and the brightness centroid fell by 2–4%. These measurements are not a general effect conclusion. If the track originally has less than 2% of its total energy in that band, the lay operation does not cut it.
- **Source and limits of the phone-band simulation**: Bass-heavy tracks may be loud enough on the meter but sound quiet because phone speakers cannot reproduce frequencies at or below 200 Hz. `bgm analyze-track` reports `phone_loss_db`; among the tracks measured so far it was 1–2 for piano and orchestral tracks, about 6 for each of two trap reference tracks, and 7.7 for a pulsing-bass reference track; `bgm lay` reminds you at 9 or more. 200 Hz is a starting boundary, not a property of every device.
- A lay operation also reminds you when full-band voiceover is less than 6 dB louder than the music: bass-heavy music does not show on a phone, but booms in headphones.

## IX. Beat-matching (对拍) and speed-change numbers (starting values)
- **A cut point (切点) slightly early against the beat is inconspicuous; late is conspicuous.** Up to 0.12 seconds early and up to 0.04 seconds late are test-mix tolerance starting values, not universal limits. A broadcast audio-video sync standard was used as a reference (audio is noticed at 45 milliseconds early and 125 milliseconds late); one trailer measured cut points an average of 57 milliseconds early against the beat. No experiment specifically testing cuts against musical beats was found.
- **How many cut points in professional samples land on beats** (measured with the same ruler for three films): one trailer 64% (random 23%); one AI short 39% (random 44%); another AI short 41% (random 28%). Even films cut to the beat are only six or seven out of ten cuts on it; not every cut is locked.
- **Speed change**: Up to 3% is safe; record a 3–5% speed change in the cue sheet and be careful with solo piano and similar material; changes of 5% or more are easy to hear. Do not use changes of 10% or more. Speed change cannot help a film whose cut-point intervals have no pattern.
- **Beat-matching order**: Move the start point → cut the music on musical phrases (jump cuts) → change speed only at the end.

## X. A ruler for how agitated a track feels (the “texture” value from `bgm analyze-track`)
A Chinese hot-topic voiceover preview received this feedback: “Fast-paced works, but it is a little too fiery and agitated.” Measurements of comparison samples suggest that the difference may be in texture, not only speed; this is an observation from one film:
| Track | Used for | Onsets per second | Roughness | Brightness centroid | Percussive share | Single-preview feedback |
|---|---|---|---|---|---|---|
| Dark trap reference track (heavy bass, fast hi-hats, hard drop) | Short voiceover test-mix reference | 5.5 | **0.25** | **2300 Hz** | 31% | Feedback on this preview found it a little too fiery and agitated |
| “Perpetuum Mobile” | Silent-film montage | 4.5 | 0.01 | 960 Hz | 5% | Single-preview feedback: the cheerful quality was also fine |
| Introduction of *The Rite of Spring* | No-dialogue short film | 2.8 | 0.01 | 1070 Hz | 9% | Single-preview feedback: absurd, nonsensical, fitting |
| “Intriguing Possibilities” (*The Social Network* soundtrack) | One version of a short voiceover, with music chosen from an existing library | 4.4 | 0.06 (0.045 for the section used) | 940 Hz (800 for the section used) | 8% | Combined feedback from this and two other previews: “fine”; no itemized evaluation |
| “Dayvan Cowboy” | Stream-of-consciousness short film | — | 0.09 (0.05 for the section used) | 2200 Hz (1900 for the section used) | 14% | Combined feedback from this and two other previews: “fine”; no itemized evaluation |

- **Roughness** = how much the sound in 1–8 kHz resembles noise: high for hi-hats, distortion, and noisy synths; low for piano, strings, and woodwinds. **Brightness centroid** = the frequency in hertz where the sound’s center of gravity lies.
- A fast track is not necessarily agitated: *Perpetuum Mobile* is as fast as the track that was criticized as agitated. So do not treat “too agitated” by slowing it down.
- **Single-sample reference**: Roughness of at least 0.2 and a centroid of at least 2000 Hz are close to the agitated reference track that received negative feedback. There is only one negative sample, so this cannot rule out other voiceover tracks; other users can compare these values against their current project’s listening preferences.
- “Fiery” is not only texture: a structure that builds and then explodes (drop), and drums that keep pushing upward, also feel fiery. They cannot be measured here; avoid them when choosing a track by understanding the music.

## XI. Pace of the films and the music used in them (3 samples)
| Film type and sample | Average shot length | Speech | Music onsets per second | Music beat | Single-preview feedback |
|---|---|---|---|---|---|
| Chinese hot-topic voiceover sample | 3.9 seconds | 5.1 Chinese characters per second, speaking 95% of the time | 5.5 | 144 BPM | Fast pace is fine (agitation is a separate issue) |
| Silent-film segment sample | 4.2 seconds (median 3.4) | None | 4.5 | 112 BPM, fixed pattern | Also fine |
| No-dialogue short-film sample | 9.2 seconds (median 5.3) | None | 2.8 | Free tempo | Very good |

These three samples show a correspondence: “the faster the film, the denser the musical onsets; the slower the film, the sparser the music.” There is no counterexample; the sample size is 3, so use this only as a reference, not a rule. The 5.1 characters per second in the Chinese voiceover sample counts Chinese characters only and does not apply to other languages.
