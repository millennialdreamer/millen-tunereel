# Cue sheet format

Commands are written `bgm <command>`, short for `<skill>/.venv/bin/python <skill>/tools/bgm.py <command>` (`<skill>` is the skill folder; on Windows the Python is `<skill>\.venv\Scripts\python`; with no `.venv`, `python3 <skill>/tools/bgm.py`). See “Small tools” in `SKILL.md`.

Run `bgm lay cue_sheet.json`; Chinese field names are still accepted and can be mixed with English.

lay (铺片): use a cue sheet (编排单) to lay music under a film. It supports using music in segments, pauses between segments, skipping a part of a song, changing songs, and one fixed level per segment.

Three film types (片型) use three volume rules: drama (戏), voiceover (口播), and no-dialogue (无台词). If film type is not written, it is identified from the original audio.

## Usage

```text
bgm lay <cue_sheet.json>      (normally use bgm preview, which then runs self-check (自查))
```

Relative paths in the cue sheet (`film`, `song`, `subtitles`, `out`, a segment's `song`) are read from the cue sheet's own folder, wherever the command is run from. A path that exists only relative to the current folder is still accepted, as before v0.13.1. Paths must be local files; a web address is not fetched.

## Cue sheet (JSON)

The fields used below are: `film` (片), `song` (歌), `segments` (段), `film_start` (片起), `film_end` (片止), `song_start` (歌起), `speed` (变速), `fade_in_s` (淡入), `fade_out_s` (淡出), `gain_db` (增益dB), `steps` (台阶), `at_s` (片秒), `ramp_s` (用时), `drop_db` (降dB), `direction`, `why` (为什么), `seam_s` (接缝秒), `film_type` (片型), `subtitles` (字幕), `dialogue_windows` (台词窗), `start` (起), `end` (止), `original_audio` (原声), `original_audio_gain_db` (原声增益dB), `ducking_mode` (让位方式), `dialogue_above_music_min_db` (台词比音乐至少高dB), `music_floor_db` (音乐底dB), `output_loudness_lufs` (成片响度LUFS), `vocal_space_cut_db` (让出人声dB), `ambient_audio_leads` (环境声当主角), `music_below_ambient_db` (音乐比环境声低dB), `music_loudness_without_dialogue_db` (没台词时音乐响度dB), `starting_ducking_db` (让位起步dB), `film_start_fade_s` (片头淡入), `film_end_fade_s` (片尾淡出), `pre_pause_fade_s` (停前淡出), `resume_fade_in_s` (回来淡入), `stabilize_first` (先稳), `key_moment` (最重要一刻), `fullness_limit` (体量上限), `film_analysis` (片子量测), `beat_match_early_s` (对拍早秒), `beat_match_late_s` (对拍晚秒), `beat_match_jump_cuts` (跳接对拍), `song_change_seam_s` (换歌接缝秒), `voiceover_above_music_max_db` (口播比音乐最多高dB), and `out` (出).

`direction` and `why` are notes for people and AI; the tools do not read or use them. If an English field name is misspelled or otherwise unknown, `bgm lay` warns instead of silently ignoring it.

```jsonc
{
  "film": "film path (video or audio; a video with no audio track is also fine)",
  "song": "song path (this song is used when a segment does not write another `song`)",
  "segments": [ {"film_start": 0, "film_end": 38.75, "song_start": 1.0},          ← use the song from 1.0 s for film seconds 0–38.75
                {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0} ],    ← leaving space between segments means a “pause”
     Each segment may also add:
       "song"       use another song for this segment (for two or three songs taking turns in one film)
       "speed"      1.03 = 3% faster, without changing pitch. Use only to line the beat up with the edit: up to 3% is safe, 3–5% gets a warning, and over 5% is easy to hear. Write "song_start" in seconds of the original song
       "fade_in_s" "fade_out_s" (seconds)
       "gain_db"    make this segment several dB louder or quieter than the others. Note: in a segment with dialogue, the tightest dialogue line sets the final level, so the gain may not be audible
       "steps": [{"at_s": 47.3, "ramp_s": 2.5, "drop_db": 4, "why": "scene change"}]
                    deliberately change by one level gradually here. "why" is a note for people and AI; the tools do not read or use it. "at_s" is the moment the change is finished; the transition is made during the preceding "ramp_s" seconds.
                    If "drop_db" is omitted, the next level is set by its own dialogue lines (it may not drop). A negative number means raise it (only when dialogue does not hold it down)
     To skip part of a song: set the next segment's "film_start" to the previous segment's "film_end" (no gap), and set "song_start" to the jump destination → an automatic cross-seam is made ("seam_s" defaults to 0.3).
     To change songs without a gap: likewise connect "film_start" to the previous segment's "film_end", and write another "song" in this segment → the two songs overlap during the change ("seam_s" defaults to 2; a slow song without beats can use 2–3; for two beat-driven songs that should hard-cut, write 0.1)
  "song_change_seam_s": 2.0           sheet-wide overlap when the song changes without a gap; a segment's own "seam_s" wins
  "beat_match_jump_cuts": true        default. When adjacent segments use the same song, lay nudges the later segment's song start by a fraction of a second so the beat carries across the seam; write false (on a segment or for the whole sheet) to turn it off
  "film_type": "drama" | "voiceover" | "no_dialogue"     if omitted, identify it automatically (voiceover means speech covers at least 6 tenths of the film; if speech is not detected, count it as no-dialogue)
  "subtitles": "srt path"   or  "dialogue_windows": [[start, end], …]
        If neither is given: only when the optional PANNs package is installed and both model files are in place will the tool detect which seconds contain speech in the original audio and protect them; quiet speech and speech covered by music can be missed, and the report says the speech was "auto_detected"
        If the PANNs package is not installed or either model file is missing, speech is not protected automatically; for a film with speech, you must provide "subtitles" or "dialogue_windows" yourself, and the report will warn you.
        Original sounds that must be kept (the sound of a door, a distant line) can also be written into "dialogue_windows"
  "original_audio": "keep" (default) | "mute"         "mute" = silence the film's own sound (for film editing, or when the original audio already contains music); "original_audio_gain_db": raise or lower the original audio overall
  "ducking_mode": "whole_segment"      default. One fixed level per segment, without following dialogue up and down (listening feedback: per-line ducking jumps up and down). "per_line" is the old method: lower each line, then raise it after the line ends
  —— Volume, with defaults by film type (all can be changed in the cue sheet) ——
    drama:     "dialogue_above_music_min_db": 15 (starting value: delivery requirement for one animated short-drama series; another film was tested at 10)  "music_floor_db": -14
    voiceover: "dialogue_above_music_min_db": 10.5                                      "music_floor_db": -13
               For voiceover films, these two numbers count only the part of the sound a phone can reproduce (above 200 Hz). The full-range measurements are 6 and 8: listening feedback found music 16 dB below the voiceover too quiet; the revised version measured 8 full-range,
               and it was not found too quiet on another listen. That song has 6 dB below 200 Hz, while the voiceover has only 1 dB, so the phone-audible parts are 10.5 and 13.
               This keeps bass-heavy songs from measuring loud enough while being quiet on a phone.
               "output_loudness_lufs": -14 (bring voiceover and music together to this loudness; use limiting to cut peaks; write null to skip adjustment)
               "vocal_space_cut_db": 3 (cut a little around 2.5 kHz in the music—the most important speech band—so the music can be loud without blurring the voiceover; write 0 for no cut)
               "voiceover_above_music_max_db": 17 counting only the phone-audible band (12 full-range): voiceover films only; self-check item 9 fails when the voiceover is on average more than this above the music
    no_dialogue: "output_loudness_lufs": -14 (music is the lead; follow platform loudness; if original audio is kept and already loud, make music as loud as it and issue a warning)
                 "ambient_audio_leads": true   no one is speaking, but the film's own sound is what matters (cooking sounds, skateboard wheels, game sound effects, street sound): put music underneath it
                                                "music_below_ambient_db": 6 (starting value, no one has listened to it), then bring original audio and music together to "output_loudness_lufs". Write "keep" for original audio
                                                0 = music and live sound are equally loud (even live sound: street sound, wheels); -8 = music is 8 dB above the average level of live sound
                                                (sharp live sounds: knife sounds, cat meows, game sound effects. If sharp sounds are equally loud, the whole track can only reach -21 to -24 LUFS and music cannot be heard on a phone;
                                                at 8 dB above, it can reach around -17, while peaks still come through). No one has listened to a complete mix with these two numbers
                 Old form "music_loudness_without_dialogue_db": -20: if written, use the old rule
  "starting_ducking_db": 8              used only with "per_line"
  "film_start_fade_s": 1.5, "film_end_fade_s": 2.0, "pre_pause_fade_s": 0.25, "resume_fade_in_s": 0.03,
  "stabilize_first": false              off by default. When on, flatten the song's own dynamics (raise by at most 9, lower by at most 6 dB); rises in the song will be pressed down
  "key_moment": 45.0                    not used by lay; used by self-check (omit when there is no such moment)
  "fullness_limit": 50                  not used by lay; used by self-check (the fullest level this series has accepted; see section seven of references/04_texture_dictionary.md)
  "film_analysis": "path to the video_analysis.json written by analyze-video"      not used by lay; self-check item 10 needs it (without it item 10 says "not done")
  "beat_match_early_s": 0.12, "beat_match_late_s": 0.04    how far before / after a beat a cut may fall and still count as on the beat in self-check item 10
  "out": "output path (.mp4 includes picture; .wav/.m4a outputs audio only)"
}
```

Output: the finished film or audio track, `<out>.music.wav` (the laid music as a separate track for self-check), and `<out>.lay_report.json` (read its `warnings` (提醒)).

## Self-check file: fields for programs

`<out>.self_check.json` follows the interface language: with `--lang zh` its field names and values are Chinese (`硬伤没过`), otherwise English (`hard_faults_failed`). A program should read `machine`, which is written the same way in every language:

```jsonc
{
  "machine": {
    "hard_fault_numbers_failed": [1],        numbers of the hard-fault checks that failed (empty: none failed)
    "hard_fault_numbers_unmeasured": [],     numbers of the hard-fault checks that could not be measured
    "film_type_token": "voiceover",          drama | voiceover | no_dialogue
    "needs_human_approval": true,            always true
    "human_approved_flag": false             always false: the tools never approve
  }
}
```

Exit status 0 from `check` or `preview` means no measured hard fault failed. It never means the film may be published.

## A song that may be used only inside a platform

Some songs may be used only through a platform's own music feature when uploading. Do not lay them into the film. Write `platform_music.json` in the folder where the cue sheet would be, and deliver the film without music:

```jsonc
{
  "platform": "douyin",                         where the song will be added
  "song": "title", "artist": "artist",
  "song_start": 12.0,                           second in the song to start from, if the platform lets you choose
  "volume": "about 30% in the app",              how loud, as the person will set it in the app; narration must stay clearly above it
  "film_start": 0.0, "film_end": 58.0,          the part of the film it should cover (on most platforms, the whole film)
  "why": "...",                                 one sentence: why this song
  "fallback": "..."                             a song with a clear licence (path or title), in case the platform does not offer this one
}
```

No tool reads or checks this file, and the self-check cannot measure a song that is not in the mix. A person adds the song when uploading and listens to the result before publishing.
