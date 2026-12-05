# キューシートの形式

コマンドは `bgm <command>` と書きます。`<skill>/.venv/bin/python <skill>/tools/bgm.py <command>` の略です（`<skill>` は skill のフォルダ。Windows では Python は `<skill>\.venv\Scripts\python`、`.venv` がなければ `python3 <skill>/tools/bgm.py`）。`ja/SKILL.ja.md` の「小さなツール」を参照。

`bgm lay cue_sheet.json` で実行します。中国語のフィールド名も引き続き使え、英語と混在させられます。

敷き込み（铺片）：キューシート（编排单）に従って、映像の下に音楽を敷きます。音楽をセグメントに分けて使う、セグメント間で止める、曲の一部を飛ばす、曲を替える、セグメントごとに音量を一定にする、といったことができます。

3つの映像タイプ（片型）には、3つの音量ルールがあります。ドラマ（芝居、戏）、ナレーション動画（口播）、セリフなし（无台词）です。映像タイプを書かなければ、元の音声から判定します。

## 使い方

```text
bgm lay <cue_sheet.json>      （通常は bgm preview を使う。続けてセルフチェック（自查）も実行する）
```

キューシート内の相対パス（`film`、`song`、`subtitles`、`out`、セグメントの `song`）は、コマンドをどこで実行しても、キューシート自身のフォルダから読みます。現在のフォルダからしか見つからないパスも、v0.13.1 より前と同じく受け付けます。パスはローカルのファイルに限ります。URL を書いてもダウンロードはしません。

## キューシート（JSON）

以下で使うフィールドは次のとおりです：`film`（片）、`song`（歌）、`segments`（段）、`film_start`（片起）、`film_end`（片止）、`song_start`（歌起）、`speed`（变速）、`fade_in_s`（淡入）、`fade_out_s`（淡出）、`gain_db`（增益dB）、`steps`（台阶）、`at_s`（片秒）、`ramp_s`（用时）、`drop_db`（降dB）、`direction`、`why`（为什么）、`seam_s`（接缝秒）、`film_type`（片型）、`subtitles`（字幕）、`dialogue_windows`（台词窗）、`start`（起）、`end`（止）、`original_audio`（原声）、`original_audio_gain_db`（原声增益dB）、`ducking_mode`（让位方式）、`dialogue_above_music_min_db`（台词比音乐至少高dB）、`music_floor_db`（音乐底dB）、`output_loudness_lufs`（成片响度LUFS）、`vocal_space_cut_db`（让出人声dB）、`ambient_audio_leads`（环境声当主角）、`music_below_ambient_db`（音乐比环境声低dB）、`music_loudness_without_dialogue_db`（没台词时音乐响度dB）、`starting_ducking_db`（让位起步dB）、`film_start_fade_s`（片头淡入）、`film_end_fade_s`（片尾淡出）、`pre_pause_fade_s`（停前淡出）、`resume_fade_in_s`（回来淡入）、`stabilize_first`（先稳）、`key_moment`（最重要一刻）、`fullness_limit`（体量上限）、`film_analysis`（片子量测）、`beat_match_early_s`（对拍早秒）、`beat_match_late_s`（对拍晚秒）、`beat_match_jump_cuts`（跳接对拍）、`song_change_seam_s`（换歌接缝秒）、`voiceover_above_music_max_db`（口播比音乐最多高dB）、`out`（出）。

`direction` と `why` は人とAI向けのメモで、ツールは読まず、使いません。英語のフィールド名を書き間違えた場合や、その他の不明なフィールド名がある場合、`bgm lay` は黙って無視せず、注意を出します。

```jsonc
{
  "film": "映像のパス（動画または音声。音声トラックのない動画でもよい）",
  "song": "曲のパス（セグメントで別の `song` を書かなければこの曲を使う）",
  "segments": [ {"film_start": 0, "film_end": 38.75, "song_start": 1.0},          ← 映像の 0–38.75 秒に、曲の 1.0 秒からを使う
                {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0} ],    ← セグメント間を空けると「停止」になる
     各セグメントには次も追加できる：
       "song"       このセグメントで別の曲を使う（1本の映像で2、3曲を受け渡す場合）
       "speed"      1.03 = 3% 速く、音程は変えない。ビートを編集に合わせるときだけ使う：3% 以内は安全、3–5% は注意が出る、5% を超えると聞いてわかりやすい。"song_start" は原曲の秒数で書く
       "fade_in_s" "fade_out_s"（秒）
       "gain_db"    このセグメントをほかより数 dB 大きく、または小さくする。注意：セリフのあるセグメントでは、最も余裕のないセリフが最終的なレベルを決めるので、ゲインが聞き取れないことがある
       "steps": [{"at_s": 47.3, "ramp_s": 2.5, "drop_db": 4, "why": "場面転換"}]
                    ここで意図的に一段ゆっくり変える。"why" は人とAI向けのメモで、ツールは読まず、使わない。"at_s" は変化が終わる瞬間で、その前の "ramp_s" 秒で移行する。
                    "drop_db" を省くと、次の段のレベルはその段自身のセリフで決まる（下がらないこともある）。負の数は上げるという意味（セリフに抑えられていない場合だけ）
     曲の一部を飛ばす：次のセグメントの "film_start" を前のセグメントの "film_end" と同じにし（間を空けない）、"song_start" に飛び先を書く → 自動でクロスフェードのつなぎ目ができる（"seam_s" の既定は 0.3）。
     間を空けずに曲を替える：同じように "film_start" を前のセグメントの "film_end" につなぎ、このセグメントに別の "song" を書く → 切り替えのところで2曲が重なる（"seam_s" の既定は 2。ビートのない遅い曲なら 2–3、ハードカットで切り替えたいビート主体の2曲なら 0.1 と書く）
  "song_change_seam_s": 2.0           間を空けずに曲を替えるときの重なり（シート全体）。セグメント自身の "seam_s" が優先
  "beat_match_jump_cuts": true        既定。隣り合うセグメントが同じ曲を使うとき、敷き込みは後のセグメントの曲の開始位置をコンマ数秒ずらし、つなぎ目で拍がつながるようにする。オフにするには false と書く（セグメント単位でもシート全体でも可）
  "film_type": "drama" | "voiceover" | "no_dialogue"     省略すると自動判定（発話が映像の6割以上なら voiceover。発話を検出できなければ no_dialogue とみなす）
  "subtitles": "srt のパス"   または  "dialogue_windows": [[start, end], …]
        どちらもない場合：任意の PANNs パッケージをインストールし、2つのモデルファイルを配置している場合に限り、ツールは元の音声のどの秒に発話があるかを検出して保護する。小さな声や音楽に覆われた発話は漏れることがあり、レポートには発話が "auto_detected" と記される
        PANNs パッケージがない、またはモデルファイルのどちらかがない場合、発話は自動では保護されない。発話のある映像では "subtitles" か "dialogue_windows" を自分で指定する必要があり、レポートにも注意が出る。
        残したい元の音（ドアの音、遠くの一言）も "dialogue_windows" に書ける
  "original_audio": "keep"（既定）| "mute"         "mute" = 映像本来の音を消す（素材を編集した映像や、元の音声にすでに音楽がある場合）。"original_audio_gain_db"：元の音声全体を上げ下げする
  "ducking_mode": "whole_segment"      既定。セグメントごとに音量を一定にし、セリフに合わせて上下させない（試聴フィードバック：セリフごとのダッキングは音量が上下する）。"per_line" は旧方式：セリフごとに下げ、言い終えたら戻す
  —— 音量。映像タイプごとの既定値（すべてキューシートで変更可）——
    drama:     "dialogue_above_music_min_db": 15（初期値：あるアニメ短編ドラマシリーズの納品要件。別の映像では 10 で試した）  "music_floor_db": -14
    voiceover: "dialogue_above_music_min_db": 10.5                                      "music_floor_db": -13
               ナレーション動画では、この2つの数値はスマートフォンが再生できる部分（200 Hz 以上）だけで数える。全帯域で測ると 6 と 8：試聴で音楽がナレーションより 16 dB 低いと小さすぎるとされ、修正版は全帯域で 8 と測定され、
               聞き直しても小さすぎるとは言われなかった。その曲は 200 Hz 未満が 6 dB、ナレーションは 1 dB しかないので、スマートフォンで聞こえる部分では 10.5 と 13 になる。
               これで、低音の強い曲がメーター上は十分大きいのにスマートフォンでは小さい、ということを防ぐ。
               "output_loudness_lufs": -14（ナレーションと音楽を合わせてこのラウドネスにする。ピークはリミッターで削る。調整しないなら null と書く）
               "vocal_space_cut_db": 3（発話で最も重要な帯域である 2.5 kHz 付近を音楽側で少し削り、ナレーションをぼかさずに音楽を大きくできるようにする。削らないなら 0 と書く）
               "voiceover_above_music_max_db": 17 スマートフォンで聞こえる帯域だけで数えた値（全帯域では 12）：ナレーション動画だけ。ナレーションが平均でこれ以上音楽より大きいと、セルフチェックの第9項目が不合格になる
    no_dialogue: "output_loudness_lufs": -14（音楽が主役。プラットフォームのラウドネスに合わせる。元の音声を残し、それがすでに大きい場合は、音楽をそれと同じ大きさにして注意を出す）
                 "ambient_audio_leads": true   誰も話さないが、映像本来の音が主役の場合（料理の音、スケートボードの車輪、ゲームの効果音、街の音）：音楽をその下に敷く
                                                "music_below_ambient_db": 6（初期値。まだ誰も試聴していない）。その後、元の音声と音楽を合わせて "output_loudness_lufs" にする。元の音声は "keep" と書く
                                                0 = 音楽と現場音を同じ大きさにする（平らな現場音：街の音、車輪）。-8 = 音楽を現場音の平均レベルより 8 dB 上にする
                                                （鋭い現場音：包丁の音、猫の鳴き声、ゲームの効果音。鋭い音と同じ大きさにすると、全体は -21 から -24 LUFS までしか上げられず、スマートフォンでは音楽が聞こえない。
                                                8 dB 上なら -17 前後まで上げられ、ピークも通る）。この2つの数値で作った完成ミックスは、まだ誰も試聴していない
                 旧形式 "music_loudness_without_dialogue_db": -20：書いてあれば旧ルールを使う
  "starting_ducking_db": 8              "per_line" のときだけ使う
  "film_start_fade_s": 1.5, "film_end_fade_s": 2.0, "pre_pause_fade_s": 0.25, "resume_fade_in_s": 0.03,
  "stabilize_first": false              既定はオフ。オンにすると曲本来の強弱を平らにする（上げるのは最大 9 dB、下げるのは最大 6 dB）。曲の盛り上がりは押さえ込まれる
  "key_moment": 45.0                    敷き込みでは使わず、セルフチェックで使う（そうした瞬間がなければ省く）
  "fullness_limit": 50                  敷き込みでは使わず、セルフチェックで使う（このシリーズで受け入れられた最大の音の厚み。ja/references/04_texture_dictionary.md の第七節を参照）
  "film_analysis": "analyze-video が書き出した video_analysis.json のパス"      敷き込みでは使わない。セルフチェックの第10項目に必要（ないと第10項目は「未実施」になる）
  "beat_match_early_s": 0.12, "beat_match_late_s": 0.04    セルフチェックの第10項目で、カットが拍よりどれだけ早く／遅くても拍に合っているとみなすか
  "out": "出力パス（.mp4 は映像付き。.wav/.m4a は音声だけを出力）"
}
```

出力：完成した映像または音声トラック、`<out>.music.wav`（敷き込んだ音楽だけのトラック。セルフチェック用）、`<out>.lay_report.json`（中の `warnings`（提醒）を読んでください）。

## セルフチェックのファイル：プログラム向けのフィールド

`<out>.self_check.json` は表示言語に従います。`--lang zh` ではフィールド名と値が中国語（`硬伤没过`）になり、それ以外では英語（`hard_faults_failed`）です。プログラムは `machine` を読んでください。どの言語でも同じ形で書かれます：

```jsonc
{
  "machine": {
    "hard_fault_numbers_failed": [1],        不合格だった機械的な欠陥の項目番号（空なら不合格なし）
    "hard_fault_numbers_unmeasured": [],     測定できなかった機械的な欠陥の項目番号
    "film_type_token": "voiceover",          drama | voiceover | no_dialogue
    "needs_human_approval": true,            常に true
    "human_approved_flag": false             常に false：ツールが承認することはありません
  }
}
```

`check` や `preview` の終了コード 0 は、測定できた機械的な欠陥に不合格がなかったことだけを意味します。公開してよいという意味には決してなりません。

## プラットフォーム内でしか使えない曲

一部の曲は、アップロード時にプラットフォーム自身の音楽機能を通してしか使えません。そうした曲は映像に敷き込まないでください。キューシートを置くはずのフォルダーに `platform_music.json` を書き、音楽なしの映像を渡します：

```jsonc
{
  "platform": "douyin",                         どのプラットフォームで加えるか
  "song": "title", "artist": "artist",
  "song_start": 12.0,                           曲の何秒目から始めるか（プラットフォームで選べる場合）
  "volume": "about 30% in the app",              アプリで人が設定する音量。ナレーションがはっきり上に聞こえること
  "film_start": 0.0, "film_end": 58.0,          映像のどの部分にかけるか（多くのプラットフォームでは全体）
  "why": "...",                                 この曲を選んだ理由を一文で
  "fallback": "..."                             プラットフォームにこの曲がない場合に備えた、使用許諾が明確な代わりの曲（パスまたは曲名）
}
```

このファイルを読んだり確認したりするツールはありません。ミックスに入っていない曲はセルフチェックでも測れません。アップロード時に人が曲を加え、公開前に最初から最後まで聞いてください。
