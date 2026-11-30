# キューシート形式

実行は `python tools/bgm.py lay cue_sheet.json`。中国語のフィールド名も引き続き認識し、英語と混在させられる。

敷き込み（铺片）：一枚のキューシート（编排单）に従って、映像に曲を敷く。曲をセグメントごとに使う、途中で止める、曲の一部を飛ばす、曲を替える、各セグメントを一定音量にすることができる。

映像タイプ（片型）ごとに、三種類の音量ルールがある。セリフのあるドラマ（戏）、最初から最後まで語るナレーション（口播）、セリフなし（无台词）である。映像タイプを書かなければ、元の音声から自動判定する。

## 使い方

```text
python tools/bgm.py lay <cue_sheet.json>      （通常は python tools/bgm.py preview を使う。続けてセルフチェック（自查）を実行する）
```

## キューシート（JSON）

`why` と `direction` は人とAI向けのメモ欄であり、ツールは読み取らず、使用しない。英語のフィールド名を誤記した場合や、ツールが知らない名前を書いた場合、`python tools/bgm.py lay` は注意を出し、黙って無視することはない。

以下の例で使うフィールドは、`film`（片）、`song`（歌）、`segments`（段）、`film_start`（片起）、`film_end`（片止）、`song_start`（歌起）、`speed`（变速）、`fade_in_s`（淡入）、`fade_out_s`（淡出）、`gain_db`（增益dB）、`steps`（台阶）、`at_s`（片秒）、`ramp_s`（用时）、`drop_db`（降dB）、`direction`（方向）、`why`（为什么）、`seam_s`（接缝秒）、`film_type`（片型）、`subtitles`（字幕）、`dialogue_windows`（台词窗）、`start`（起）、`end`（止）、`original_audio`（原声）、`original_audio_gain_db`（原声增益dB）、`ducking_mode`（让位方式）、`dialogue_above_music_min_db`（台词比音乐至少高dB）、`music_floor_db`（音乐底dB）、`output_loudness_lufs`（成片响度LUFS）、`vocal_space_cut_db`（让出人声dB）、`ambient_audio_leads`（环境声当主角）、`music_below_ambient_db`（音乐比环境声低dB）、`music_loudness_without_dialogue_db`（没台词时音乐响度dB）、`starting_ducking_db`（让位起步dB）、`film_start_fade_s`（片头淡入）、`film_end_fade_s`（片尾淡出）、`pre_pause_fade_s`（停前淡出）、`resume_fade_in_s`（回来淡入）、`stabilize_first`（先稳）、`key_moment`（最重要一刻）、`fullness_limit`（体量上限）、`film_analysis`（片子量测）、`beat_match_early_s`（对拍早秒）、`beat_match_late_s`（对拍晚秒）、`beat_match_jump_cuts`（跳接对拍）、`song_change_seam_s`（换歌接缝秒）、`voiceover_above_music_max_db`（口播比音乐最多高dB）、`out`（出）である。

```jsonc
{
  "film": "映像のパス（動画または音声。音声トラックのない動画でもよい）",
  "song": "曲のパス（各セグメントに別の `song` がなければこの曲を使う）",
  "segments": [ {"film_start": 0, "film_end": 38.75, "song_start": 1.0},          ← 映像の 0–38.75 秒に曲の 1.0 秒から使う
                {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0} ],    ← セグメント間を空けると「停止」になる
     各セグメントには次も追加できる：
       "song"       このセグメントだけ別の曲を使う（一本の映像で二、三曲をつなぐ場合）
       "speed"      1.03＝3%速くする。音程は変えない。ビートと編集を合わせる場合だけ使う：3%以内なら安心して使え、3–5%では警告が出て、5%を超えると聞き取りやすい。「song_start」は原曲の秒数で書く
       "fade_in_s" "fade_out_s"（秒）
       "gain_db"    このセグメントを他のセグメントより数 dB 大きく、または小さくする。注意：セリフのあるセグメントでは、一番余裕のないセリフが最終音量を決めるため、ゲインが聞き取れないことがある
       "steps": [{"at_s": 47.3, "ramp_s": 2.5, "drop_db": 4, "why": "場面転換"}]  ← "why"（为什么）はメモ欄であり、ツールは読み取らず、使用しない
                    ここで計画的に一段階ゆっくり変える。「at_s」は変化が終わった瞬間であり、その前の「ramp_s」秒で遷移する。
                    「drop_db」を書かなければ、次の段階はその段階自身のセリフで決まる（下がらないこともある）。負数を書くと上げる（セリフに止められていない場合だけ上げられる）
     曲の一部を飛ばす：次のセグメントの「film_start」を前のセグメントの「film_end」と同じにする（空けない）。「song_start」に飛び先を書く → 自動でクロスシームを作る（「seam_s」のデフォルトは 0.3）。
     空けずに曲を替える：同じように「film_start」を前のセグメントの「film_end」につなぎ、このセグメントに別の「song」を書く → 二曲を重ねて替える（「seam_s」のデフォルトは 2。ビートのないスロー曲なら 2–3、ビートのある二曲をハードに切り替えるなら 0.1 と書く）
  "film_type": "drama" | "voiceover" | "no_dialogue"     書かなければ自動判定する（話し声が映像の6割以上なら voiceover、話し声を認識できなければ no_dialogue）
  "subtitles": "srt のパス"   または  "dialogue_windows": [[start, end], …]
        どちらもない場合：オプションの PANNs パッケージをインストールし、二つのモデルファイルを配置した場合に限り、元の音声のどの時間帯に話し声があるかを認識して保護する。小さい声や音楽に埋もれた声は漏れることがあり、レポートには「auto_detected」と明記する
        インストールしていなければ自動保護は行われない。話し声のある映像では、必ず自分で「subtitles」または「dialogue_windows」を指定する必要があり、レポートにも注意が出る
        残したい元音声（ドアの音、遠くの一言）も「dialogue_windows」に書ける
  "original_audio": "keep"（デフォルト）| "mute"         「mute」＝映像本来の音を消す（映像編集時、または元音声にすでに音楽がある場合）。「original_audio_gain_db」：元音声全体を上げ下げする
  "ducking_mode": "whole_segment"      デフォルト。各セグメントを一定音量にし、セリフに合わせて上下させない（試聴のフィードバック：一行ごとに下げると音量が上がったり下がったりする）。「per_line」は旧方式：各行を下げ、話し終わったら戻す
  —— 音量。映像タイプごとのデフォルト値（すべてキューシートで変更できる）——
    drama：     "dialogue_above_music_min_db": 15（初期値：あるアニメ短編シリーズの納品要件。別の映像では 10 まで試した）  "music_floor_db": -14
    voiceover： "dialogue_above_music_min_db": 10.5                                      "music_floor_db": -13
               ナレーション映像では、この二つの数値はスマートフォンで再生できる部分（200 Hz以上）だけを数える。全帯域の測定値は 6 と 8 である。試聴では、音楽がナレーションより 16 dB 低いと小さすぎると言われ、改訂版の全帯域実測は 8、
               もう一度聴いても小さいとは言われなかった。その曲は 200 Hz 未満が 6 dB、ナレーションは 1 dB だけなので、スマートフォンで聞こえる部分は 10.5 と 13 になる。
               これで低音の多い曲が、測定上は十分大きいのにスマートフォンでは小さくなることを防ぐ。
               "output_loudness_lufs": -14（ナレーションと音楽を合わせてこのラウドネスにする。尖った部分はリミッターで削る。調整しない場合は null と書く）
               "vocal_space_cut_db": 3（人の声に最も重要な帯域である音楽の 2.5 kHz 前後を少し削り、ナレーションを埋めずに音楽を大きくできるようにする。削らない場合は 0 と書く）
    no_dialogue: "output_loudness_lufs": -14（音楽が主役。プラットフォームのラウドネスに合わせる。元音声を残し、それ自体が大きい場合は音楽を元音声と同じ大きさにして知らせる）
                 "ambient_audio_leads": true   話し声はないが、映像本来の音を聴かせる場合（料理の音、スケートボードの車輪、ゲーム音、街の音）：音楽をその下に敷く
                                                "music_below_ambient_db": 6（初期値。誰も試聴していない）。その後、元音声と音楽全体を「output_loudness_lufs」に合わせる。元音声は「keep」と書く
                                                0＝音楽と現場音を同じ大きさにする（街の音、車輪の音のように現場音が平らな場合）。-8＝音楽を現場音の平均レベルより 8 dB 上にする
                                                （刃物の音、猫の鳴き声、ゲーム音のように現場音が尖っている場合。尖った音を同じ大きさにすると全体は -21 から -24 LUFS にしかできず、スマートフォンで音楽が聞こえない。
                                                8 dB 上なら -17 前後にでき、尖ったピークも出せる）。この二つの数値で全体をミックスしたものは、まだ誰も試聴していない
                 旧方式 "music_loudness_without_dialogue_db": -20：書いた場合は旧方式で処理する
  "starting_ducking_db": 8              「per_line」のときだけ使う
  "film_start_fade_s": 1.5, "film_end_fade_s": 2.0, "pre_pause_fade_s": 0.25, "resume_fade_in_s": 0.03,
  "stabilize_first": false              デフォルトはオフ。オンにすると曲本来の強弱を平らにする（最大で 9 dB 上げ、6 dB 下げる）。曲の盛り上がりは押しつぶされる
  "key_moment": 45.0                    敷き込みでは使わず、セルフチェックで使う（その瞬間がなければ書かない）
  "fullness_limit": 50                  敷き込みでは使わず、セルフチェックで使う（このシリーズが認めた最も厚い状態。ja/references/04_texture_dictionary.md 第七節を参照）
  "film_analysis": "video_analysis.json のパス"   analyze-video が書き出す video_analysis.json のパス。敷き込みでは使わない。セルフチェックの項目 10 に必要（なければ「未実施」になる）
  "beat_match_early_s": 0.12, "beat_match_late_s": 0.04    セルフチェックの項目 10 で、カットが拍よりどれだけ早く／遅くても拍に合ったとみなすか（既定 0.12 と 0.04）
  "beat_match_jump_cuts": true          既定 true。隣り合うセグメントが同じ曲を使うとき、敷き込みは後ろのセグメントの曲開始位置をコンマ数秒ずらして拍をつなぐ。false でオフ（セグメント単位でもシート全体でも書ける）
  "song_change_seam_s": 2.0             既定 2.0。間を空けずに曲を替えるときの重なり秒数（シート全体）。セグメント自身の「seam_s」が優先
  "voiceover_above_music_max_db": 17    ナレーション映像のみ（既定 17：スマートフォンで聞こえる帯域だけで数えた値。全帯域では 12）。ナレーションが平均でこれ以上音楽より大きいと、セルフチェックの項目 9 が「音楽が小さすぎる」で不合格になる
  "out": "出力パス（.mp4 は映像付き。.wav/.m4a は音声だけ）"
}
```

出力：完成した映像または音声トラック、`<out>.music.wav`（敷き込んだ音楽だけのトラック。セルフチェック用）、`<out>.lay_report.json`（中の `warnings`（提醒）を確認する）。

