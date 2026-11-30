#!/usr/bin/env python3
"""bgm.py - one entry point for the bgm-director tools.

    python bgm.py <command> [arguments]        python bgm.py <command> -h
    python bgm.py --lang ja <command> ...      (or set BGM_LANG / "lang" in the config file)

The tools themselves are English-named scripts next to this file.
"""
import os, sys, runpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n  # noqa: E402

COMMANDS = {
    "analyze-video": ("analyze_video", {"en": "read the film: cuts, motion, speech, original audio", "zh": "量片子：切点、运动、说话、原声", "ja": "映像を解析：カット、動き、発話、元の音声"}),
    "reactions": ("reactions", {"en": "what an audience says about one named song (cached after the first read)", "zh": "读某群观众对一首点了名的歌的反应（读过一次就记住）", "ja": "指定した1曲への視聴者の反応を読む（初回以降はキャッシュ）"}),
    "fetch": ("fetch", {"en": "find a recording; search only unless downloads are enabled", "zh": "找录音；没开下载时只搜不下", "ja": "音源を探す（ダウンロードを有効にしない限り検索のみ）"}),
    "lyrics": ("lyrics", {"en": "timed lyrics from lrclib.net", "zh": "从 lrclib.net 取带时间的歌词", "ja": "lrclib.net からタイムスタンプ付き歌詞を取得"}),
    "analyze-track": ("analyze_track", {"en": "read a track: tempo, sections, loudness, fullness", "zh": "量歌：速度、段落、响度、体量", "ja": "曲を解析：テンポ、構成、ラウドネス、音の厚み"}),
    "find-repeats": ("find_repeats", {"en": "find where a passage of the track comes back", "zh": "找歌里同一段在哪里再出现", "ja": "曲中で同じフレーズが再び現れる位置を探す"}),
    "beat-match": ("beat_match", {"en": "how well the film's cuts land on the track's beats", "zh": "片子的切点和歌的拍子对不对得上", "ja": "カット点が曲のビートに合うかを調べる"}),
    "lay": ("lay", {"en": "lay the music under the film from a cue sheet", "zh": "照编排单把音乐铺到片子上", "ja": "キューシートどおりに音楽を敷き込む"}),
    "check": ("check", {"en": "self-check the result for mechanical faults", "zh": "自查硬伤", "ja": "機械的な欠陥をセルフチェック"}),
    "preview": ("preview", {"en": "lay + check in one go", "zh": "铺片＋自查一步做完", "ja": "敷き込みとセルフチェックを一度に実行"}),
    "demo": ("demo", {"en": "offline test run with a generated film and tone: proves the install works", "zh": "离线试跑：自己生成一条测试片和一段测试音，验证装好了", "ja": "オフライン動作確認：テスト映像とテスト音を生成して実行"}),
    "config": ("config", {"en": "show the configuration in effect", "zh": "看当前配置", "ja": "現在の設定を表示"}),
}
_USAGE = {"en": "usage: python bgm.py [--lang en|zh|ja] <command> [arguments]\n\ncommands:", "zh": "用法：python bgm.py [--lang en|zh|ja] <命令> [参数]\n\n命令：",
          "ja": "使い方: python bgm.py [--lang en|zh|ja] <コマンド> [引数]\n\nコマンド:"}
_MORE = {"en": "\n`python bgm.py <command> -h` shows a command's arguments.", "zh": "\n`python bgm.py <命令> -h` 看这个命令的参数。", "ja": "\n`python bgm.py <コマンド> -h` で各コマンドの引数を表示します。"}
_SHEET = ("lay", "check", "preview")
_SHEET_USAGE = {"en": "usage: python bgm.py {0} <cue_sheet.json>\n\n{1}\nThe cue sheet format is in references/07_cue_sheet_format.md.",
                "zh": "用法：python bgm.py {0} <编排单.json>\n\n{1}\n编排单怎么写见 zh/references/07_编排单格式.md。",
                "ja": "使い方: python bgm.py {0} <cue_sheet.json>\n\n{1}\nキューシートの書き方は ja/references/07_cue_sheet_format.md を参照。"}
_MISSING = {"en": "Python package \"{0}\" is not installed. Run: pip install -r requirements.txt",
            "zh": "缺 Python 包「{0}」。先跑：pip install -r requirements.txt",
            "ja": "Python パッケージ「{0}」がインストールされていません。実行: pip install -r requirements.txt"}
_UNKNOWN = {"en": "unknown command: {0}", "zh": "没有这个命令：{0}", "ja": "不明なコマンド: {0}"}


def usage():
    language = i18n.lang()
    lines = [_USAGE[language]] + [f"  {name:<14} {text[language]}" for name, (_, text) in COMMANDS.items()] + [_MORE[language]]
    return "\n".join(lines)


def _hide_non_ascii_options():
    """Keep Chinese aliases usable while omitting them from non-Chinese help output."""
    if i18n.lang() == "zh":
        return
    import argparse
    formatter = argparse.HelpFormatter
    original = formatter._format_action_invocation

    def format_action_invocation(self, action):
        visible = [option for option in action.option_strings if option.isascii()]
        if visible and len(visible) != len(action.option_strings):
            original_options = action.option_strings
            action.option_strings = visible
            try:
                return original(self, action)
            finally:
                action.option_strings = original_options
        return original(self, action)

    formatter._format_action_invocation = format_action_invocation


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) >= 2 and argv[0] == "--lang":
        i18n.set_lang(argv[1]); argv = argv[2:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(usage()); return 0
    if argv[0] not in COMMANDS:
        print(_UNKNOWN[i18n.lang()].format(argv[0]), file=sys.stderr); print(usage(), file=sys.stderr); return 2
    if argv[0] in _SHEET and (len(argv) < 2 or argv[1] in ("-h", "--help")):
        language = i18n.lang(); wanted = len(argv) >= 2
        print(_SHEET_USAGE[language].format(argv[0], COMMANDS[argv[0]][1][language]), file=sys.stdout if wanted else sys.stderr)
        return 0 if wanted else 2
    module = COMMANDS[argv[0]][0]
    sys.argv = ["bgm.py " + argv[0]] + argv[1:]
    _hide_non_ascii_options()
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    except ModuleNotFoundError as exc:                  # a dependency is missing: say what to run, no traceback
        if not exc.name or exc.name.split(".")[0] in {name for name, _ in COMMANDS.values()} | {"common", "config", "i18n"}: raise
        print(_MISSING[i18n.lang()].format(exc.name), file=sys.stderr); return 1
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr); return 1
        return exc.code or 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
