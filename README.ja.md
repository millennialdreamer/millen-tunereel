<p align="center"><img src="docs/social-preview@2x.png" width="860" alt="bgm-director: 既存の音楽で動画に選曲・音楽付け"></p>

<p align="center"><a href="README.md">English</a> · <a href="README.zh.md">中文</a> · <b>日本語</b></p>

# bgm-director

AIコーディングエージェント（Claude Codeなど）向けに、**既存の**音楽を動画に選曲・音楽付けするスキルです。エージェントは映像のカットを読み、どんな音楽が合うかを決め、1曲を指定し、敷き込みと音量調整を行い、再生できる試聴版と、機械で測れる項目のセルフチェックを返します。

音楽は生成しません。候補一覧から選ばせることもしません。判断ルール（`ja/SKILL.ja.md`）、参考資料、小さな計測ツールで構成されています。

> **最初にお読みください。** ライセンスは非商用です（[ライセンス](#ライセンス)を参照）。出力は試聴版であり、公開前に人が聴きます。録音を使う権利の確認は利用者の責任です。ツールは、利用者が有効にしない限り音楽をダウンロードしません。

## 2分で試す

ネットワーク不要、モデル不要、実際の音楽も使いません。これはインストールの確認だけを行います。

```bash
git clone https://github.com/millennialdreamer/bgm-director ~/.claude/skills/bgm-director      # またはエージェントがスキルを読み込む場所
cd ~/.claude/skills/bgm-director
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python tools/bgm.py demo
```

Windows PowerShell では3行目を `py -m venv .venv; .venv\Scripts\Activate.ps1` に置き換えます。`ffmpeg` と `ffprobe` は `PATH` 上に必要です。

`demo` は12秒のテスト映像とテスト音を作成し、キューシートを書き、映像に音を敷き込み、セルフチェックを行います。その後、エージェントに実際の動画を選曲・音楽付けさせると、`ja/SKILL.ja.md` に従って進めます。

## 出力するもの

エージェントが書くキューシート（曲のどの部分を映像のどこに敷くか）：

```json
{
  "film": "cut.mp4",
  "song": "track.m4a",
  "film_type": "drama",
  "subtitles": "cut.srt",
  "segments": [
    {"film_start": 0, "film_end": 38.75, "song_start": 1.0},
    {"film_start": 45.0, "film_end": 115.6, "song_start": 162.0}
  ],
  "out": "preview.mp4"
}
```

そして試聴版の隣に、失敗した項目と未測定の項目を分けるセルフチェックを出力します。

```text
[Pass    ] hard_faults | 1 Dialogue stays above the music: 7 lines; the tightest line is 12.3 dB above the music (needs 10)
[Pass    ] hard_faults | 8 Music is not ducked up and down: The lay process lowered the music 0 times
...
[Not done  ] design_checks | 10 Cut points land on beats: The cue sheet has no "film_analysis" (beat-matching was not done)

0 hard fault(s) failed.
Release status: Awaiting a human listen: this is a preview. The self-check can measure hard faults, but not fit,
associations, or whether this song can legally be used. Do not publish until someone has listened from start to
finish, approved it, and confirmed that the song may be used
```

終了コード0は、機械的な欠陥が0件だったことを示します。公開可能という意味ではありません。セルフチェックには常に `"approval_required": true, "human_approved": false` が記録されます。

## 動作のしくみ

<p align="center"><img src="docs/seven-steps.ja.png" width="100%" alt="7つの手順：映像を読む、候補を挙げる、音声を取得する、分析して選ぶ、必要なら設計する、キューシートを書く、敷き込みとセルフチェックをする。公開前に人が聴く。"></p>

- **2つの方向。** *フィット優先*：この映像に合う曲。*認知度優先*：この映像の観客がすでに知っている曲を選び、その観客の反応を確認します。
- **3つの映像タイプ**があり、それぞれ音量のルールがあります。ドラマ（セリフのある芝居）、ナレーション（語り通し）、セリフなしです。
- **好みは既定値より優先されます。** 個人のプロファイルとプロジェクト設定は `local/`（gitで無視される領域）に置き、先に読み込みます。共有ルールを書き換えずに、自分用の設定へフィードバックを反映できます。

## 現状について

- 1人の作者による数十本の試聴版をもとに作られています。人が聴いてコメントしたものは10本未満です。多くの数値は1〜2件のサンプルに基づく初期値で、その旨を明記しています。
- エージェントは音を聴けません。ツールが測るのは機械的な欠陥だけです（音楽がセリフを覆う、音量が不安定、ラウドネスなど）。音楽が映像に合うかどうかは人が判断します。
- 英語が主なインターフェースで、正式な文書の基準です。計測コードの内部では中国語を使い（ファイル名、識別子、出力ファイルの拡張子）、翻訳カタログにない文は推測で訳さず中国語のまま出力します。作者のテスト映像では、セルフチェックの説明文は約10文中6文が全文翻訳され、残りは中国語のままです。
- 実際の動画に選曲・音楽付けをしたのは Mac 1台だけです。オフラインテストと `demo` は CI の Linux、Windows、macOS でも通っていますが、それらの環境で実際の動画を扱ったことはありません。長い動画（30分以上）は全体をメモリに読み込みます。
- 「この観客層が聞き覚えのある曲」の検索は、主に中国語話者向けに試しています。英語、日本語、韓国語、スペイン語では、データが返ることを確認しただけです。
- 認知度優先を多くの人が使うと、動画に同じ有名曲が集まる可能性があります。使用済み曲リストが重複を防ぐのは、自分のプロジェクト内だけです。

## 利用者自身が対応する2つのこと

1. **権利。** このスキルは実在する、主に著作権で保護された録音から曲を選びます。動画に敷いて公開すると、消音、削除、権利申し立ての対象になることがあります。既定では利用者が使用権のある音声ファイルを用意し、そのパスをキューシートの `song` に書きます。`fetch` は YouTube を使い、`sources` に `youtube` を追加するまでオフです。ダウンロードにはさらに `allow_download: true` または今回だけ `--i-have-rights` が必要です。曲を使う権利があっても、YouTube からダウンロードするには YouTube の許可が必要です。
2. **公開前に人が聴くこと。** 出力は納品物ではなく試聴版です。自動化パイプラインに組み込む場合も、公開工程には人を入れてください。

## プラットフォーム

既定ではツールは Wikipedia（公式API）だけを読み、時間付き歌詞の取得では LRCLIB も使います。NetEase Cloud Music、Bilibili、YouTube、Melon、ニコニコ大百科、Know Your Meme は**オフ**です。各サービスの条項または robots.txt が自動取得を禁じているか、確認できていません。使う情報源は名前で個別に有効化できます。条件と参照リンクは [`ja/tools/README.md`](ja/tools/README.md) の「各プラットフォームの利用条件」を参照してください。

## 収録内容

| パス | 内容 |
|---|---|
| `ja/SKILL.ja.md` | エージェントが従うルール：優先順位、2つの方向、3つの映像タイプ、1本ごとの7つの手順 |
| `ja/references/` | 方法論、約30枚の「サウンドワールド」カード、連想リスク、計測用語集、編曲手法、観客が聞き覚えのある曲の探し方、キューシート形式 |
| `tools/` | `bgm.py` と関連ツール：映像分析、曲の反応調査、曲の分析、音楽の敷き込み、セルフチェック。[`ja/tools/README.md`](ja/tools/README.md)を参照 |
| `ja/templates/` | 空のテンプレート：好みプロファイル、プロジェクト設定、使用済み曲リスト、選曲メモ |
| `zh/`、`ja/` | 同じ文書の中国語版、日本語版 |
| `ja/UPDATING.md`、`ja/CONTRIBUTING.ja.md` | 参考資料を最新に保つ方法と、貢献方法 |

実行できるチェック：`python tools/run_tests.py`（オフラインテスト）、`python tools/check_i18n.py`（翻訳カタログ）、`python tools/check_docs.py`（3言語で同じ構成になっているか）。

## 貢献

最も役立つ貢献は試聴レポートです。映像タイプ、選ばれた曲、人が聴いてどう感じたかをお知らせください。[`ja/CONTRIBUTING.ja.md`](ja/CONTRIBUTING.ja.md)を参照してください。セキュリティ報告は [`SECURITY.md`](SECURITY.md) を参照してください。

## ライセンス

非商用の研究ライセンスです。学習、研究、個人の非商用利用に限ります。[`LICENSE`](LICENSE)を参照してください。このライセンスが対象とするのはこのリポジトリであり、音楽ではありません。使用する録音にはそれぞれ権利者がいます。
