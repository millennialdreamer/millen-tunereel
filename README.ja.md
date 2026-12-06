<p align="center"><img src="docs/social-preview@2x.png" width="860" alt="millen-tunereel：既存の音楽で動画に音楽を付ける"></p>

<p align="center">millen-tunereel は <a href="https://github.com/millennialdreamer/millen-reels">millen-reels</a> の 3 つのスキルのうちの 1 つです。</p>

<p align="center"><a href="README.md">English</a> · <a href="README.zh.md">中文</a> · <b>日本語</b></p>

<p align="center">
<a href="https://github.com/millennialdreamer/millen-tunereel/actions/workflows/tests.yml"><img src="https://github.com/millennialdreamer/millen-tunereel/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-24292f" alt="Apache-2.0 licence"></a>
<a href="ja/SKILL.ja.md"><img src="https://img.shields.io/badge/agent%20skill-SKILL.md-d1462f" alt="Agent skill"></a>
<a href="docs/demo/README.ja.md"><img src="https://img.shields.io/badge/demo-listen-1b1b1f" alt="Demo"></a>
</p>

# millen-tunereel

AIコーディングエージェント（Claude Code など）向けの、**既存の**音楽で動画に選曲・音楽付け（配乐）をするスキルです。エージェントは編集済みの映像を読み、その下にどんな音楽が合うかを決め、1曲を名指しし、敷き込み（铺片）、音量を設定して、再生できる試聴版（试听片）を返します。機械で測れる項目のセルフチェック（自查）も付きます。

音楽を生成することは**ありません**。候補の一覧を渡して選ばせることもしません。判断のルール（`SKILL.md`、日本語版は `ja/SKILL.ja.md`）、参考資料、小さな計測ツールで構成されています。

> **最初にお読みください。** 出力は試聴版です。公開する前に必ず人が聴きます。ある録音を使ってよいかどうかは、利用者自身が判断してください。ツールは、利用者が有効にしない限り音楽をダウンロードしません。

## 何が違うのか

- **生成せず、選びます。** エージェントは実在する既存の曲を1曲名指しし、理由を説明します。特定のライブラリに限定されず、一覧から選ばせることもしません。
- **ビート合わせより、映像とのフィットが先です。** 多くの自動の音楽付けは、テンポとエネルギーから始まります。ここでは順序が決まっています。この音楽はこの映像に合うか、映像を食わないか（抢戏）、その後で初めて、設計する価値のある箇所が1つあるか（音楽の停止、セクションを飛ばす、クライマックスを1か所合わせる）を考えます。カットに合うという理由で曲を選ぶことはありません。
- **2つの方向を最初に明示します。** *フィット優先*（契合向）は、映像にふさわしい曲を探します。*認知度優先*（流量向）は、この映像の観客層にすでに聞き覚えのある（认得）曲を探し、その観客層がその言語で実際にその曲について何と言っているかを、名前を挙げた候補1曲ずつ照合します。チャートの収集も、流行曲のリストもありません。
- **3つの映像タイプ（片型）に、3組の音量ルールがあります。** セリフのある脚本どおりのドラマ（芝居、戏）、全編を語りが埋めるナレーション動画（口播）、発話のない映像（无台词）は、それぞれ違う方法でミックスします。数値は書き出し、それぞれの裏にいくつのサンプルがあるかを明記しています。
- **読めるキューシート（编排单）。** 計画は小さな JSON ファイルです。曲のどの部分を映像のどの部分の下に置くか、どこで止めるか、どこで音量を一段下げるかを書きます。手で編集して敷き込み直せ、結果は再現できます。
- **自分の限界を知っているセルフチェック。** 何が不合格だったか、何が未測定か、機械ではまったく測れないものは何かを報告します。エージェントは音を聴けず、書き出すファイルにもそう記されます。すべての結果に、人の承認が必要だと記録されます。
- **好みは分岐ではなく、層の1つです。** 共有ルール、好みプロファイル、プロジェクト設定、たった今の発言の順に重なり、後の層が前の層より優先されます。フィードバックは自分のプロファイルに入り、自分の作業のしかただけを変えます。
- **既定で慎重です。** 音声は利用者が用意します。規約が自動での読み取りを認めている情報源だけがオンです。各プラットフォームの規約の内容を、リンク付きで書き出しています。

## 役に立つ場面

- ショート動画、vlog、解説動画、AIで作った映像に、セリフを聞き取りやすく保ったまま、合う曲を1曲敷きたいとき。
- 「大げさすぎる」「ここで音楽を止めて」「曲を替えて」「ナレーションとぶつかっている」といった普通の言葉で直していくとき。それぞれがどの層を変えるかはルールに書いてあります。
- 編集者が聴く前の最初のたたき台。機械的な欠陥（硬伤）はすでに測ってあるので、聴くときは合っているかどうかに集中できます。
- 大量の動画を作るパイプライン。ただし、公開の工程には人を置いてください。

## ほかの millen スキルと一緒に使う

millen-tunereel は [millen-reels](https://github.com/millennialdreamer/millen-reels) の 3 つのスキルのうちの 1 つです。どれも単独で動き、互いに依存しません。組み合わせると、短い解説動画をストーリーから音までまとめて扱えます。

| スキル | このスキルと一緒に使うと加わること |
|---|---|
| millen-plotreel | ストーリー構成。ビートシートが転換点やクライマックスの位置を示します。そこが、ふつう唯一の設計箇所（音楽を止める、クライマックスを合わせる）を置く場所であり、曲を替えられる場所でもあります |
| millen-vfreel | コードで描く解説動画。このスキルが入っていれば、ナレーションと効果音だけの版を渡し、このスキルが 1 曲を選んで敷き込み、音楽を付けた映像がそのエピソードに戻ります。入っていなければ、vfreel はこれまでどおり動きます |

3 つとも同じマーケットプレイスからインストールできます：`/plugin marketplace add millennialdreamer/millen-reels`。互いの呼び出し方は、コレクションの `CONVENTIONS.md` に書かれています。

## 実際の映像で聴く

オープンな映画『Caminandes 2』の70秒に、再配布できる3曲の中からスキルが音楽を付けました：[結果](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_scored.mp4)、[比較用の作品本来のサウンドトラック](https://github.com/millennialdreamer/millen-tunereel/blob/v0.13.2/docs/demo/caminandes2_original.mp4)、[実行の記録](docs/demo/README.ja.md)。記録には、どの曲を名指しし、なぜ選んだか、音楽を止めた1か所、セルフチェックが出力した内容、このデモが示していないことを書いています。

## インストール

**Claude Code**（プラグインとして）：

```text
/plugin marketplace add millennialdreamer/millen-tunereel
/plugin install millen-tunereel@millen-tunereel
```

**Skills CLI が対応するエージェント**（Claude Code、Codex、Cursor、Gemini CLI など）：

```bash
npx skills add millennialdreamer/millen-tunereel
```

**手動**：エージェントがスキルを読み込むフォルダーに、次の節のようにリポジトリをクローンします（Claude Code なら `~/.claude/skills/`、Codex なら `~/.agents/skills/`）。

どの方法でも、ツールには Python パッケージと `ffmpeg` が必要です。いちばん早いのは、エージェントにこう頼むことです：*「millen-tunereel をセットアップして。AGENTS.md に従って依存パッケージを入れ、demo を実行して。」*

## 2分で試す

ネットワークもモデルも実際の音楽も使いません。インストールが動くことを確かめるだけです。

```bash
git clone https://github.com/millennialdreamer/millen-tunereel ~/.claude/skills/millen-tunereel      # またはエージェントがスキルを読み込む場所
cd ~/.claude/skills/millen-tunereel
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python tools/bgm.py demo
```

Windows PowerShell では、3行目を `py -m venv .venv; .venv\Scripts\Activate.ps1` に置き換えてください。`ffmpeg` と `ffprobe` が `PATH` 上にある必要があります。

`demo` は12秒のテスト映像とテスト音を作り、キューシートを書き、テスト音を映像の下に敷き込んでセルフチェックします。`--lang zh` か `--lang ja` を付ける（または `BGM_LANG` を設定する）と、中国語か日本語の表示になります。その後、エージェントに実際の動画への音楽付けを頼むと、`SKILL.md`（日本語版は `ja/SKILL.ja.md`）に従って進めます。

## 出力されるもの

エージェントが書くキューシート（曲のどの部分を映像のどの部分の下に置くか）：

```json
{
  "film": "cut.mp4",
  "song": "track.m4a",
  "film_type": "drama",
  "subtitles": "cut.srt",
  "dialogue_above_music_min_db": 10,
  "segments": [
    {"film_start": 0, "film_end": 38.75, "song_start": 1.0},
    {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0}
  ],
  "out": "preview.mp4"
}
```

そして試聴版の隣に、不合格だったものと、単に未測定のものを分けて示すセルフチェック（以下は `--lang ja` での表示）：

```text
[合格    ] 機械的な欠陥｜1 セリフが音楽より聞こえる：3 行。最も余裕のない行は音楽より 10.2 dB 大きい（必要値 10）
[合格    ] 機械的な欠陥｜8 音楽が上下に揺れるようにダッキングされていない：敷き込み処理が音楽を 0 回下げた
...
[未実施  ] 設計｜10 カット点が拍に合う：キューシートに "film_analysis" がない（ビート合わせをしていない）

機械的な欠陥で不合格は 0 項目。
注意・フィット・設計の項目は参考にすぎず、それだけを理由に曲を替えない。フィット（雰囲気、音色、画風、連想）は測定できないので、人が聞く必要がある。
公開状態：人による試聴待ち：これは試聴版だ。セルフチェックで測れるのは機械的な欠陥だけで、フィットや連想、この曲の使用権は判断できない。誰かが最初から最後まで聞いて了承し、使用可能な曲か確認するまでは公開しない
```

終了コード 0 は、機械的な欠陥に不合格がなかったという意味です。「公開してよい」という意味ではありません。セルフチェックのファイルには常に `"approval_required": true, "human_approved": false` と書かれています。

## しくみ

<p align="center"><img src="docs/seven-steps.ja.png" width="100%" alt="7つの手順：映像を読む、候補を挙げる、音声を入手する、分析して選ぶ、必要なら設計する、キューシートを書く、敷き込んでセルフチェックする。公開する前に人が聴きます。"></p>

- **2つの方向。** *フィット優先*：この映像にふさわしい曲。*認知度優先*：この映像の観客層にすでに聞き覚えのある曲で、その観客層がその曲について何と言っているかと照合したもの。
- **3つの映像タイプ**に、それぞれの音量ルールがあります：ドラマ（芝居。セリフのある場面）、ナレーション動画（最初から最後まで語る）、セリフなし。
- **好みは初期値（起步值）より優先されます。** 好みプロファイル（口味档案）とプロジェクト設定（项目配置）は `local/`（git の対象外）に置かれ、エージェントが最初に読みます。フィードバックは、共有ルールを書き換えずに、自分の作業のしかたを変えます。

## 現状（正直に）

- 1人の作者による数十本のテスト用試聴版から作られました。人が聴いてコメントしたのは10本未満です。ほとんどの数値はサンプル1、2件に基づく初期値で、そのように明記しています。
- エージェントは音を聴けません。ツールが測るのは機械的な欠陥だけです（音楽に覆われた発話、不安定な音量、ラウドネス）。音楽が*合っているか*を判断するのは人です。
- 主なインターフェースは英語で、英語のドキュメントが正です。プログラムはすべて英語で書かれています：ファイル名、関数名、フィールド名、値、出力ファイル名です。すべての案内、注意、エラーには ID があり、`tools/i18n_catalog.json` に英語、中国語、日本語の文があります。未翻訳の文を中国語のまま残すのではなく、各メッセージを表示言語の完結した文として出力します。
- 実際の映像に音楽を付けたのは Mac 1台だけです。オフラインのテストスイートと `demo` の実行は CI の Linux、Windows、macOS でも通っていますが、そこで実際の映像に音楽を付けたことはありません。長い動画（30分以上）は丸ごとメモリに読み込まれます。
- 「この観客層はどの曲に聞き覚えがあるか」は、主に中国語話者の観客層で試してきました。英語、日本語、韓国語、スペイン語では、データが返ることを確かめただけです。
- プラグインによるインストールは、クリーンな Claude Code の環境で実際に試しました。`/plugin marketplace add millennialdreamer/millen-tunereel` のあと `/plugin install millen-tunereel@millen-tunereel` でインストールでき、インストールされたコピーからオフラインの試運転も動きます。Skills CLI によるインストールは、クリーンな環境ではまだ試していません。
- 多くの人が認知度優先の方向を使うと、それぞれの動画が同じ有名曲に集まるおそれがあります。使用済み曲リスト（用过清单）が防ぐのは、自分のプロジェクト内での重複だけです。

## 自分で対処すべき2つのこと

1. **権利。** このスキルは、実在する、主に著作権のある録音から曲を選びます。それを動画の下に敷いて公開すると、動画がミュートされたり、削除されたり、権利を申し立てられたりすることがあります。既定では音声ファイルは利用者が用意し、そのパスをキューシートの `song` に書きます。`fetch` は YouTube を経由し、`sources` に `youtube` を追加するまでオフです。ダウンロードにはさらに `allow_download: true` か `--i-have-rights` が必要です。曲の権利を持っていても、それだけで YouTube からのダウンロードが認められるわけではありません。YouTube の規約では、YouTube の許可も必要です。
2. **公開する前に人が聴くこと。** 自動化したパイプラインに組み込む場合も、公開の工程には人を置いてください。

## プラットフォーム

既定では、ツールが読むのは Wikipedia（公式API）と、時刻付き歌詞のための LRCLIB だけです。NetEase Cloud Music、Bilibili、YouTube、Melon、ニコニコ大百科、Know Your Meme は**オフ**です。規約か robots.txt が自動での読み取りを禁じているか、規約を読めなかったためです。それぞれ名前を指定して、利用者自身の判断と責任で有効にできます。各プラットフォームの規約の内容とリンクは、[`ja/tools/README.md`](ja/tools/README.md) の「プラットフォームの利用規約」にあります。

## 収録内容

| パス | 内容 |
|---|---|
| `SKILL.md`（日本語版 `ja/SKILL.ja.md`） | エージェントが従うルール：優先順位、2つの方向、3つの映像タイプ、映像ごとの7つの手順 |
| `references/`（日本語版 `ja/references/`） | 方法の解説、38枚の「サウンドワールド（声音世界）」カード、連想リスク、質感辞典、曲の組み立てテクニック、観客層が聞き覚えのある曲の探し方、キューシートの形式、手順ごとの完全なチェックリスト |
| `tools/` | `bgm.py` とその裏のツール：映像の分析、曲への反応の調査、曲の分析、映像の下への音楽の敷き込み、セルフチェック。[`ja/tools/README.md`](ja/tools/README.md) を参照 |
| `templates/`（日本語版 `ja/templates/`） | 空のテンプレート：好みプロファイル、プロジェクト設定、使用済み曲リスト、選曲メモ（点歌单） |
| `docs/demo/` | オープンな映画での実際の実行：経過、キューシート、セルフチェックの出力。音楽を付けた結果と比較用のオリジナルはタグ `v0.13.2` へのリンクで、インストール時に動画はコピーされません |
| `AGENTS.md`、`.claude-plugin/` | エージェント向けのインストールと保守の説明。Claude Code がこのリポジトリをプラグインとしてインストールするためのマニフェスト |
| `zh/`、`ja/` | 同じ文書の中国語版と日本語版 |
| `UPDATING.md`、`CONTRIBUTING.md`（日本語版 `ja/UPDATING.md`、`ja/CONTRIBUTING.ja.md`） | 資料を最新に保つ方法と、貢献のしかた |

実行できるチェック：`python tools/run_tests.py`（オフラインのテストスイート）、`python tools/check_i18n.py`（翻訳カタログ）、`python tools/check_docs.py`（3言語の構成が同じか）。

## 貢献

いちばん役に立つ貢献は試聴レポートです：映像タイプ、選ばれた曲、人が聴いてどう感じたか。[`ja/CONTRIBUTING.ja.md`](ja/CONTRIBUTING.ja.md) を参照してください。セキュリティの報告：[`SECURITY.md`](SECURITY.md)。

## ライセンス

Apache-2.0。[`LICENSE`](LICENSE) を参照してください。対象はこのリポジトリで、音楽は対象外です。使う録音には、それぞれ権利者がいます。

<!-- more-from-author:start -->

## 役に立ったら

[millen-tunereel](https://github.com/millennialdreamer/millen-tunereel) に ⭐ を付けてもらえると、ほかの人が見つけやすくなります。質問・アイデア・作ったものは [Discussions](https://github.com/millennialdreamer/millen-tunereel/discussions) へどうぞ。

同じ作者のほかのプロジェクト：

- [millen-prism](https://github.com/millennialdreamer/millen-prism): いいね数ではなく保存率で SNS 投稿を分析（小紅書・ビリビリ・抖音）
- [millen-cheaplane](https://github.com/millennialdreamer/millen-cheaplane): 雑務を安いモデルに回してメインモデルの枠を節約する MCP サーバー
- [millen-reels](https://github.com/millennialdreamer/millen-reels): 構成・映像・音楽の 3 スキルで短い解説動画を作る
- [millen-plotreel](https://github.com/millennialdreamer/millen-plotreel): 一行のアイデアから物語構成とナレーションを作る
- [millen-vfreel](https://github.com/millennialdreamer/millen-vfreel): 話題を入れると出典付きの縦型解説動画が出る（Remotion）
- [millen-mirage](https://github.com/millennialdreamer/millen-mirage): ブラウザ自動化が絞られ始めたら BAN の前に気づく
- [millen-projtree](https://github.com/millennialdreamer/millen-projtree): チーム・目標・プロジェクトを、全ノードが同じ問いに答えるツリーに分解

<!-- more-from-author:end -->
