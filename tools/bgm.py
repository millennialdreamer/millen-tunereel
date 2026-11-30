#!/usr/bin/env python3
"""bgm.py - one entry point for the bgm-director tools.

    python bgm.py <command> [arguments]        python bgm.py <command> -h
    python bgm.py --lang ja <command> ...      (or set BGM_LANG / "lang" in the config file)

The tools themselves are the Chinese-named scripts next to this file; they still run directly.
This wrapper gives them English command names and translates what they print and why they stop.
"""
import os, sys, runpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n  # noqa: E402

COMMANDS = {
    "analyze-video": ("量片子", {"en": "read the film: cuts, motion, speech, original audio", "zh": "量片子：切点、运动、说话、原声", "ja": "映像を解析：カット、動き、発話、元の音声"}),
    "reactions": ("取反应", {"en": "what an audience says about one named song (cached after the first read)", "zh": "读某群观众对一首点了名的歌的反应（读过一次就记住）", "ja": "指定した1曲への視聴者の反応を読む（初回以降はキャッシュ）"}),
    "fetch": ("取音频", {"en": "find a recording; search only unless downloads are enabled", "zh": "找录音；没开下载时只搜不下", "ja": "音源を探す（ダウンロードを有効にしない限り検索のみ）"}),
    "lyrics": ("取歌词", {"en": "timed lyrics from lrclib.net", "zh": "从 lrclib.net 取带时间的歌词", "ja": "lrclib.net からタイムスタンプ付き歌詞を取得"}),
    "analyze-track": ("量歌", {"en": "read a track: tempo, sections, loudness, fullness", "zh": "量歌：速度、段落、响度、体量", "ja": "曲を解析：テンポ、構成、ラウドネス、音の厚み"}),
    "find-repeats": ("找重复", {"en": "find where a passage of the track comes back", "zh": "找歌里同一段在哪里再出现", "ja": "曲中で同じフレーズが再び現れる位置を探す"}),
    "beat-match": ("对拍", {"en": "how well the film's cuts land on the track's beats", "zh": "片子的切点和歌的拍子对不对得上", "ja": "カット点が曲のビートに合うかを調べる"}),
    "lay": ("铺片", {"en": "lay the music under the film from a cue sheet", "zh": "照编排单把音乐铺到片子上", "ja": "キューシートどおりに音楽を敷き込む"}),
    "check": ("自查", {"en": "self-check the result for mechanical faults", "zh": "自查硬伤", "ja": "機械的な欠陥をセルフチェック"}),
    "preview": ("出试听", {"en": "lay + check in one go", "zh": "铺片＋自查一步做完", "ja": "敷き込みとセルフチェックを一度に実行"}),
    "demo": ("demo", {"en": "offline test run with a generated film and tone: proves the install works", "zh": "离线试跑：自己生成一条测试片和一段测试音，验证装好了", "ja": "オフライン動作確認：テスト映像とテスト音を生成して実行"}),
    "config": ("配置", {"en": "show the configuration in effect", "zh": "看当前配置", "ja": "現在の設定を表示"}),
}
_USAGE = {"en": "usage: python bgm.py [--lang en|zh|ja] <command> [arguments]\n\ncommands:", "zh": "用法：python bgm.py [--lang en|zh|ja] <命令> [参数]\n\n命令：",
          "ja": "使い方: python bgm.py [--lang en|zh|ja] <コマンド> [引数]\n\nコマンド:"}
_MORE = {"en": "\n`python bgm.py <command> -h` shows a command's arguments.", "zh": "\n`python bgm.py <命令> -h` 看这个命令的参数。", "ja": "\n`python bgm.py <コマンド> -h` で各コマンドの引数を表示します。"}
_SHEET = ("lay", "check", "preview")
_SHEET_USAGE = {"en": "usage: python bgm.py {0} <cue_sheet.json>\n\n{1}\nThe cue sheet format is in references/07_cue_sheet_format.md.",
                "zh": "用法：python bgm.py {0} <编排单.json>\n\n{1}\n编排单怎么写见 zh/references/07_编排单格式.md。",
                "ja": "使い方: python bgm.py {0} <cue_sheet.json>\n\n{1}\nキューシートの書き方は ja/references/07_cue_sheet_format.md を参照。"}
_UNKNOWN = {"en": "unknown command: {0}", "zh": "没有这个命令：{0}", "ja": "不明なコマンド: {0}"}


def usage():
    L = i18n.lang()
    lines = [_USAGE[L]] + [f"  {name:<14} {text[L]}" for name, (_, text) in COMMANDS.items()] + [_MORE[L]]
    return "\n".join(lines)


def _english_help(prog):
    """The tools build their argparse parsers with Chinese dest names. Show the command as it was
    typed, and name option values after the English flag instead of the Chinese dest."""
    import argparse
    init = argparse.ArgumentParser.__init__
    add = argparse._ActionsContainer.add_argument

    def new_init(self, *a, **k):
        k.setdefault("prog", prog); init(self, *a, **k)

    def new_add(self, *names, **k):
        flags = [n for n in names if n.startswith("--") and n.isascii()]
        if flags and "metavar" not in k and k.get("action") in (None, "store", "append"):
            k["metavar"] = flags[0].lstrip("-").upper().replace("-", "_")
        return add(self, *names, **k)
    argparse.ArgumentParser.__init__ = new_init
    argparse._ActionsContainer.add_argument = new_add
    if i18n.lang() != "zh":                       # the Chinese aliases still work; they are just not listed
        inv = argparse.HelpFormatter._format_action_invocation

        def new_inv(self, action):
            keep = [s for s in action.option_strings if s.isascii()]
            if keep and len(keep) != len(action.option_strings):
                old = action.option_strings; action.option_strings = keep
                try: return inv(self, action)
                finally: action.option_strings = old
            return inv(self, action)
        argparse.HelpFormatter._format_action_invocation = new_inv


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) >= 2 and argv[0] == "--lang":
        i18n.set_lang(argv[1]); argv = argv[2:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(usage()); return 0
    if argv[0] not in COMMANDS:
        print(_UNKNOWN[i18n.lang()].format(argv[0]), file=sys.stderr); print(usage(), file=sys.stderr); return 2
    if argv[0] in _SHEET and (len(argv) < 2 or argv[1] in ("-h", "--help")):
        L = i18n.lang(); wanted = len(argv) >= 2
        print(_SHEET_USAGE[L].format(argv[0], COMMANDS[argv[0]][1][L]), file=sys.stdout if wanted else sys.stderr)
        return 0 if wanted else 2
    module = COMMANDS[argv[0]][0]
    sys.argv = ["bgm.py " + argv[0]] + argv[1:]
    _english_help("bgm.py " + argv[0])
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    except SystemExit as e:
        if isinstance(e.code, str):
            print(i18n.exit_message(e.code), file=sys.stderr); return 1
        return e.code or 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
