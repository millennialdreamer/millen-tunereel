# 小ツール

**これらのツールは事実を計測し、指示どおりに処理するだけで、判断はしない。** 曲の選択や並べ方は、エージェントが `ja/SKILL.ja.md` のルールに従って決める。

## インストール

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

Windows PowerShell では次を使う。

```powershell
py -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`ffmpeg` と `ffprobe` は `PATH` 上に必要だ。`yt-dlp` は `requirements.txt` に含まれず、既定ではインストールされない。`youtube` 情報源を有効にする場合だけ `pip install yt-dlp` を実行し、コマンドラインから直接実行できるようにする。

## 設定（マシンごとに異なる項目）

読み込み順は、環境変数 > 設定ファイル > デフォルト値。

| キー | 環境変数 | デフォルト値 | 内容 |
|---|---|---|---|
| `audio_cache` | `BGM_CACHE_DIR` | `~/.cache/bgm-director/audio` | 取得した曲の保存先 |
| `reaction_cache` | `BGM_REACTION_DIR` | `~/.cache/bgm-director/reactions` | 読み込んだ曲の反応の保存先。スキルディレクトリに置かず、リポジトリにも含めない |
| `model_dir` | `BGM_PANNS_DIR` | `~/panns_data` | 話者検出モデルのファイル |
| `allow_download` | `BGM_ALLOW_DOWNLOAD` | `false` | 曲を実際にダウンロードしてよいか（「権利」参照） |
| `reaction_ttl_days` | `BGM_REACTION_TTL_DAYS` | `180` | 読み込んだ曲を何日後に再調査するか |
| `sources` | `BGM_SOURCES` | `["wikipedia"]` | 読む情報源を名前で指定する。`netease`、`bilibili`、`youtube`、`melon`、`niconico`、`knowyourmeme`。全情報源を有効にする `all` はない |
| `contact` | `BGM_CONTACT` | 空 | 設定すると、Wikimedia と LRCLIB に送る User-Agent にプロジェクト URL と使用者自身の連絡先を含める。入力を推奨 |
| `lang` | `BGM_LANG` | `en` | 画面表示の言語。`en`、`zh`、`ja` を指定する |

Wikimedia と LRCLIB に送る User-Agent にはプロジェクト URL（`https://github.com/millennialdreamer/bgm-director`）が含まれる。`contact` を設定すると、使用者自身の連絡先も含まれる。

## 権利

適切な既定の方法は、使う人が使用権のある音声ファイルを自分で用意し、そのパスをキューシートの `song` に書くことだ。`fetch` は YouTube を使うため、`sources` に `youtube` を追加する必要がある。これで検索が有効になる。ダウンロードにはさらに `allow_download: true` または今回だけ `--i-have-rights` が必要だ。YouTube の条項では、曲を使う権利があっても、YouTube からダウンロードするには YouTube の許可が必要だ。ツールは使用許諾を確認しないし、確認することもできない。
`youtube` の情報源が無効な場合、`fetch` は『没开』を返して終了コード 4 で終了し、検索もダウンロードもしません。

## ツール

| 新しいコマンド | 旧スクリプト名 | 内容 | 出力 |
|---|---|---|---|
| `python tools/bgm.py analyze-video <video> [--subs srt]` | `量片子.py` | カットの長さ、ハードカット、ディゾルブ、映像の呼吸点、ビートに合わせて編集されているかを分析する。元の音声も確認し、話者がいる秒数、元音声内の音楽、映像タイプを推定する。カット一覧のコンタクトシートも作る | `片子量测.json`、`镜头拼图_N.jpg` |
| `python tools/bgm.py reactions <title> [artist] [--audience <audience>] [--region US] [--aka "別名"] [--refresh] [--out result.json]` | `取反应.py` | 特定の観客層における候補曲への反応を調べる。既定では Wikipedia だけを読みます。対応する情報源を有効にすると、中国語では NetEase Cloud Music の人気コメントと Bilibili、その他の言語では YouTube の人気コメントを読めます。韓国語では Melon のコメント、日本語ではニコニコ大百科、英語では Know Your Meme も対象です。Wikipedia からは閲覧数、各国の認定、チャートも読みます。情報源ごとに『读到／没有／没取成／没开』の状態を記録します（英語表示で『没开』は `source_off`）。読まなかったことは『誰も聞き覚えがない』という意味ではありません。調査結果は反応キャッシュに保存し、繰り返し読まない | 表示、反応キャッシュに記録 |
| `python tools/bgm.py fetch <title> [artist] [--version piano] [--original-duration 秒] [--query "…"] [--search-only] [--i-have-rights]` | `取音频.py` | 曲名でYouTubeを検索し、音声を採点する（原版を識別する）。終了コード：0 取得／キャッシュ利用／検索のみ、2 取得できない（候補違い）、3 取得失敗（ネットワークまたはダウンロードの問題、再試行）、4 ダウンロードしていない、または情報源がオフ | 音声キャッシュ `<曲名_作者>/音频.m4a`、`来源.json` |
| `python tools/bgm.py analyze-track <audio> [--no-vocal-detect] [--recompute]` | `量歌.py` | テンポ、明確な拍の有無、旋律が入る秒数、セクション、各セクションのラウドネスと音の厚み、盛り上がりの境目、フレーズ間の隙間、強弱差、ボーカル帯域の割合、音の質感（粗さ、明るさの中心、打撃音の割合）、スマートフォン再生で失われるdBを計測する。最低8秒。15秒以内なら1セクションのみ出力 | `<音频>.量.json` |
| `python tools/bgm.py lyrics <audio> <title> [artist] [--query "歌詞の一部"] [--apply-offset]` | `取歌词.py` | ボーカル入りの曲について、歌詞の各行が何秒にあるかを調べる（歌詞データベース lrclib.net）。内容の確認、サビ探し、歌のない区間探しにのみ使う。データベースの曲長と手元の音声の長さに2秒以上の差がある場合、信頼できないと記す。『校准建议』は提案にすぎず、デフォルトでは時刻をずらしません。 | `<音频>.歌词.json` |
| `python tools/bgm.py find-repeats <audio> <second> [--length 秒] [--threshold 値]` | `找重复.py` | 旋律の一部をテンプレートとして、同じ箇所が現れる位置を探す | 表示し、`.量.json` に記録 |
| `python tools/bgm.py beat-match <video-analysis.json> <song> --song-start 秒 [--film-start 秒] [--film-end 秒] [--search] [--speed 値] [--early 秒] [--late 秒]` | `对拍.py` | 曲が決まった後、拍がカット点に合う開始点を探す（少しの速度変更も可能）。同時に「適当に探してもどれくらい合うか」を計算し、差が十分でなければ合っていないと報告する | 表示 |
| `python tools/bgm.py lay <cue_sheet.json>` | `铺片.py` | キューシートに従って敷き込む：区間分割、停止、曲の一部を飛ばす（リズムを自動接続）、曲の切り替え（重ねる、短い接続、無音の3種）、速度変更、ステップ。映像タイプに応じて音量を設定し、ナレーションとセリフなし動画は目標ラウドネスに合わせる | 完成動画または音声トラック、`.音乐轨.wav`、`.铺片报告.json` |
| `python tools/bgm.py check <cue_sheet.json>` | `自查.py` | 敷き込み後に11項目を計測し、機械的な欠陥、注意、組み合わせ、設計の4種類に分ける。機械的な欠陥が未解決なら終了コード1。敷き込み後にキューシートを変更した場合、先に敷き込み直すよう求める | `.自查单.json` |
| `python tools/bgm.py preview <cue_sheet.json>` | `出试听.py` | 1コマンドで敷き込み、その後セルフチェックを実行する | 同上 |
| `python tools/bgm.py config` | `配置.py` | 現在有効な設定として、キャッシュディレクトリ、有効な情報源、ダウンロードの可否、画面表示の言語を表示します。 | 表示 |
| `python tools/bgm.py <command>` | — | 英語コマンドを使う統一入口 | — |
| `tools/i18n.py`、`tools/i18n_catalog.json` | — | 言語処理層と対応表 | — |
| `python tools/check_i18n.py` | — | 対応表に不足する項目を確認する | 表示 |
| `python tools/bgm.py demo [folder]` | — | オフラインでテスト映像とテスト音を作り、敷き込みとセルフチェックを実行する | 指定フォルダーまたは一時フォルダーにファイルを保存 |
| `python tools/run_tests.py` | — | `tools/test_*.py` をすべて実行する | 表示、失敗時はゼロ以外の終了コード |
| `python tools/check_docs.py` | — | 3言語の各節の表の行数を確認する | 表示 |

**公開前の承認：** セルフチェックには常に `"approval_required": true` と `"human_approved": false` がある。終了コード 0 は機械的な欠陥が 0 件だったことだけを示し、公開してよいという意味ではない。自動処理につなぐ場合はこの二つのフィールドを確認し、人だけが承認に変更する。

`--audience` は画面表示の言語ではなく、この動画を見る観客の言語を指定する。例：`--audience en`。省略した場合に限り、画面表示の言語が既定値になる。
設定ファイルでは上表の8つのキーを使う（旧キーも引き続き認識する）。

## 1本の動画の処理手順

```bash
python tools/bgm.py analyze-video video.mp4 [--subs video.srt]
python tools/bgm.py reactions "曲名" "歌手" --audience <audience> # 認知度優先の各候補曲（例：--audience en）
python tools/bgm.py fetch "曲名" "作者" --original-duration 153       # 手元に音声がある場合は取得不要
python tools/bgm.py analyze-track <audio>
python tools/bgm.py find-repeats <audio> <合わせたい秒数>               # 必要な場合
python tools/bgm.py beat-match <video-analysis.json> <audio> --song-start 12.4  # 元からビートに合わせて編集された動画のみ
python tools/bgm.py preview cue_sheet.json
```

出力されるのは試聴版だ。人が最初から最後まで聴いて承認するまで公開してはいけない。

## 最小例（ネット接続不要、モデル不要）

```bash
python tools/bgm.py demo [folder]
```

ネットワーク不要、モデル不要、実際の音楽も使わない。`ffmpeg` で12秒のテスト映像とテスト音を作り、英語フィールド名のキューシートを書き、音を計測して映像に敷き込み、セルフチェックする。ファイルは指定したフォルダーに残る。フォルダーを指定しない場合は一時フォルダーを作成する。これはインストールできていることだけを確認する。

## 話者検出モデル（任意）

字幕がない場合、敷き込み処理はPANNsで元の音声から「話者がいる秒数」を検出する。曲の分析ではボーカルを推定する。必要なもの：

- `pip install panns-inference`（torchも同時にインストールされる）。
- モデルディレクトリ（デフォルト `~/panns_data`）に2つのファイルを置く：`class_labels_indices.csv`（約14 KB）と `Cnn14_DecisionLevelMax.pth`（約312 MB）。これらはPANNsプロジェクト（Kongほか、audioset_tagging_cnn）が公開したファイルで、配布ページから取得する。このスキルには含まれず、自動ダウンロードもしない。

未インストール、またはファイルがない場合、ツールは不足しているファイルと配置先を明記する。敷き込み処理はセリフを自動保護しなくなるため、話者がいる動画には字幕または JSON の `dialogue_windows` を**必ず自分で指定する**。レポートにも注意が記載される。

## セルフテスト

```bash
python tools/run_tests.py
```

すべてのシステムで `tools/test_*.py` を実行する。1つでも失敗すると、ゼロ以外の終了コードで終了する。ネットワークアクセスは行わない。対応表の不足は `python tools/check_i18n.py`、3言語の各節の表の行数は `python tools/check_docs.py` で確認する。

## 各プラットフォームを読む際のルール

- 公開ページのみを読み、ログインせず、アカウント情報も使わない。リクエストの間隔を空ける。情報源が403、429、または認証ページを返した場合、その実行中は再度アクセスしない。偽装を変えたり、回避したりしない。
- 取得したコメントや歌詞は他者の著作物だ。自分のマシン上の反応キャッシュにだけ保存し、コミットも転送もしない。
- インターフェースエラーやページ変更は「取得失敗」と記録する。これは読み取れなかったという意味であり、「誰も聞き覚えがない」という意味ではない。

## 各プラットフォームの利用条件

| プラットフォーム | ツールの動作 | 条項／robots.txt の記載 | 既定 |
|---|---|---|---|
| Wikipedia／Wikimedia | 公式APIで項目と閲覧数を読む | 公式にAPIを公開し、利用規則を公表している。User-Agentで身元を明かして連絡先を含めること、並列アクセスをしないこと、429ではRetry-Afterに従うこと | **オン** |
| LRCLIB | 公開APIを呼び、時間付き歌詞を取得する | 公式文書にAPIが公開され、キーは不要。User-Agentでプログラム名を示すこと、リクエスト間隔を空けること、429ではRetry-Afterに従うことが求められる。歌詞自体の著作権については記載がない | **オン**（`lyrics` コマンド） |
| YouTube | yt-dlpで曲を検索し、人気コメントを読み、音声をダウンロードする | 利用規約（2023-12-15版）は、自動化された手段によるサービスへのアクセスを禁止する（robots.txtに従う公共検索エンジン、またはYouTubeから事前に書面で許可を得た場合を除く）。サービスが明示的に提供する場合、またはYouTubeと権利者から事前に書面で許可を得た場合を除き、コンテンツのダウンロードも禁止する。robots.txtはすべてのプログラムに `/results` と `/comment` を Disallow。公式YouTube Data APIでは検索結果と公開コメントを読める（キーが必要で、データの保存は最大30日）——このツールは接続していない | オフ |
| Bilibili | 検索APIをリクエストする | 条項は書面による同意なしのボット、クローラー、スクリプトによるデータ取得を禁止する。`api.bilibili.com` と `search.bilibili.com` のrobots.txtはすべてのプログラムに `Disallow: /` | オフ |
| Know Your Meme | サイト内検索ページをリクエストする | robots.txtはすべてのプログラムに `/search` を `Disallow`。条項は許可されていない技術的手段によるコンテンツへのアクセスを禁止する | オフ |
| Melon | 検索ページとコメントAPIをリクエストする | `www.melon.com` と `cmt.melon.com` のrobots.txtはすべてのプログラムに `Disallow: /`。条項は同意のないサービス内情報の複製と配布を禁止する | オフ |
| NetEase Cloud Music | ウェブ版APIをリクエストして人気コメントを読む | robots.txtは一般的なプログラムについて無関係なパスを一つだけ禁止するが、AI学習クローラーを名指しで禁止する。旧版の条項ページは許可されていない第三者ソフトによるサービス利用を禁止している。現行条項の本文は確認できていない | オフ（不明点あり） |
| ニコニコ大百科 | 項目ページを読む | robots.txtは項目ページ（`/a/`）を許可し、`Crawl-delay: 5` を求めている。サイト内規約の本文は確認できていない | オフ（不明点あり） |

**読んだページ（2026-11-30）**

- Wikimedia
  - <https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy/en>
  - <https://www.mediawiki.org/wiki/API:Etiquette/en>
  - <https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines>
  - <https://en.wikipedia.org/robots.txt>
- LRCLIB
  - <https://lrclib.net/docs.txt>
  - <https://github.com/tranxuanthang/lrclib>
- YouTube
  - <https://www.youtube.com/t/terms>
  - <https://www.youtube.com/robots.txt>
  - <https://developers.google.com/youtube/terms/api-services-terms-of-service>
- Bilibili
  - <https://www.bilibili.com/blackboard/protocal/licence.html>
  - <https://api.bilibili.com/robots.txt>
  - <https://search.bilibili.com/robots.txt>
- Know Your Meme
  - <https://knowyourmeme.com/terms-of-service>
  - <https://knowyourmeme.com/robots.txt>
- Melon
  - <https://www.melon.com/robots.txt>
  - <https://cmt.melon.com/robots.txt>
  - <https://info.melon.com/terms/web/terms1_1.html>
- NetEase Cloud Music
  - <https://music.163.com/robots.txt>
  - <https://music.163.com/html/web2/service.html>（旧版条款ページ。現行条項の本文は確認できていない）
- ニコニコ大百科
  - <https://dic.nicovideo.jp/robots.txt>（サイト内規約の本文は確認できていない）

ここでは条項に書かれている内容だけを述べており、法律上の助言ではない。条項は変更される可能性があり、これは2026-11-30に読んだ内容だ。既定でオフの情報源を有効にするかどうかは、使う人自身の判断と責任による。

## 言語

画面表示の言語は環境変数 `BGM_LANG` または設定の `lang` で指定する。`en`（デフォルト）、`zh`、`ja` を選べる。統一入口は `python tools/bgm.py <command>` で、必要に応じて `--lang ja` を追加できる。中国語のスクリプト名（`python tools/铺片.py` など）も引き続き直接実行できる。JSON は英語名と中国語の旧名を混在して使える。出力は画面表示の言語に従い、`zh` ではフィールドとメッセージがすべて中国語になる。`en`／`ja` ではフィールド名、値、コマンド、ヘルプは英語／日本語である。セルフチェックの説明文は作者のテスト映像では約10文中6文が全文翻訳され、残りは中国語のまま出力される（部分翻訳はしない）。出力ファイルの拡張子は引き続き中国語（`.自查单.json`、`.铺片报告.json`、`.量.json`、`.音乐轨.wav`）。`tools/i18n_catalog.json` の不足項目は `python tools/check_i18n.py` で確認する。`--audience` は画面表示の言語ではなく、この動画を見る観客の言語を指定する。省略時に限り、画面表示の言語が既定値となる。

## 試した内容（事実）

- 敷き込みとセルフチェックは約40本の動画で実行した（3つの映像タイプすべてを含む）。人が聴いてコメントしたものは10本未満。
- 映像分析：「ビートに合わせて編集された」は予告編1本だけで確認した。話者検出は、セリフ7行の動画1本で5か所を検出した。
- ビート合わせ：予告編に元の音声を合わせ、79%が一致と報告した（適当に探した場合は通常39%）。
- 反応調査：中国語の経路では200曲以上を読んだ。英語、日本語、韓国語、スペイン語は各1〜2曲を通して実行した。
- **未検証**：まっさらなマシンへのインストール、Windows、Linux、長尺動画（動画と音声を全体メモリに読み込むため、数十分の動画では大量のメモリを使う）、速度変更後の聴感、他言語のナレーション。

## 既知の制約

- **音を聴けない。** すべての判断は曲についての知識と計測値に基づく。
- **話者検出の精度は十分でない**：小声、音楽に覆われた発話、発話ではない音（「シー」）を見逃すことがある。音楽のボーカルを発話と誤認することもある。字幕がある場合は字幕を使う。
- **映像タイプは大まかな推定にすぎない**：動画の長さに占める発話の割合から推定するため、セリフの多いドラマがナレーションと判定されることがある。キューシートに書かれた値を正とする。
- **曲のセクション境界の計測精度は高くない**：およそ1秒の誤差があり、静かなピアノ曲ではさらに悪い。そのためセルフチェックの「境界に合っているか」は注意として扱う。
- **歌声検出は信頼できない**：ボーカル入りの曲でも、計測上のボーカル割合が0になることがある。
- **音の厚みは「音が満ちているか」だけを測る**：曲の個性は測れない。上限は各シリーズで決める。
- **ディゾルブ検出は概算**：色分布の変化で検出し、精度は約0.5秒。大きなカメラ移動を誤認することがある。ビート合わせには使わない。
- **ビート合わせの基準は借用したもの**：カット点の0.12秒前から0.04秒後までを一致とする。放送の映像・音声同期基準と予告編1本の実測に由来する。
- **曲の切り替えにトランジション効果音（上昇音、ヒット音）は加えない**。重ねるには後の曲の冒頭に余分な音が必要だ。それがない場合は『实际是硬切』と警告します。
- **音声取得はYouTubeのみ**：公式が YouTube に公開していない曲では、ユーザー投稿の音源やカバーしか取得できません。第三者が原版を投稿し、タイトルも正確な場合、公式音源と区別できない。長さが一致しても原版とは限らない。
- **反応調査の『对上了吗』は文字列の比較結果です**。翻訳名と原題が異なると不一致と判定されるため、『取的是』の行を基準にしてください。
- **完成動画のラウドネス -14 LUFS** は一般的なストリーミングプラットフォームの参考値で、すべてのプラットフォームの要件ではない。
- **「スマートフォンで聞こえるか」は200 Hzで一律に切る**：実際のスマートフォンは徐々に低域が減衰する。低音を測ると大きいのに、聴感では小さいという問題を防ぐためだけに使う。
- **「音の質感」は粗さを計測できるが、熱さは測れない**。静かに溜めてから爆発する構成は計測できない。
- **ピークが鋭い録音**を目標ラウドネスにすると、ピークはリミッターで 4〜5 dB 以上削られます。敷き込み処理は報告し、人が判断する。
- **ドラマ**：セリフ1行だけで区間全体の音量を抑える場合がある。敷き込み処理は該当するセリフと、どれだけ音量が低下したかを示す。
- **話者認識モデルは一連の処理で複数回読み込まれる**（映像分析と敷き込みが、同じ元の音声をそれぞれ認識する）。曲分析で既定で有効な「歌声認識」も信頼できない。遅くなるだけで、結果には影響しない。
- **映像タイプには二つの独立した判定がある**（映像分析の概算と敷き込みの判定）。「カット点が拍に合っているか」にも二つの計算方法がある（ビート合わせはランダムに置く場合と比較し、セルフチェックは拍間隔から推定したランダム一致率と比較する）。数値が一致しないことがある。それぞれの意味はフィールドの説明を参照する。
- **映像と音声は全体をメモリに読み込む**。30分を超える長い動画では数GBを使うことがあり、分割読み込みには対応していない。長い動画は先に自分で分割する。
