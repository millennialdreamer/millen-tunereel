#!/usr/bin/env python3
"""bgm.py - one entry point for the millen-tunereel tools.

    python bgm.py <command> [arguments]        python bgm.py <command> -h
    python bgm.py --lang ja <command> ...      (or set BGM_LANG / "lang" in the config file)

The tools themselves are English-named scripts next to this file.
"""
import os, sys, runpy, json, subprocess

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
_VENV = ("py -m venv .venv", ".venv\\Scripts\\pip install -r requirements.txt", ".venv\\Scripts\\python") if os.name == "nt" else \
        ("python3 -m venv .venv", ".venv/bin/pip install -r requirements.txt", ".venv/bin/python")
_MISSING = {"en": "Python package \"{0}\" is not installed for this Python. In the skill folder run: %s, then %s; then run the tools with %s" % _VENV,
            "zh": "这个 Python 缺包「{0}」。在技能目录里先跑 %s，再跑 %s，之后用 %s 跑工具" % _VENV,
            "ja": "この Python には「{0}」パッケージがありません。skill のフォルダで %s、続けて %s を実行し、以後は %s でツールを動かしてください" % _VENV}
_FAILED = {
    "not_found": {"en": "File not found: {0}", "zh": "找不到文件：{0}", "ja": "ファイルが見つかりません: {0}"},
    "bad_json": {"en": "This file is not valid JSON ({0}). Check the cue sheet for a missing comma, quote or bracket.",
                 "zh": "这个文件不是合法的 JSON（{0}）。看看编排单是不是少了逗号、引号或括号。",
                 "ja": "このファイルは正しい JSON ではありません（{0}）。キューシートにカンマ、引用符、括弧の抜けがないか確認してください。"},
    "missing_field": {"en": "A required field is missing: {0}. See references/07_cue_sheet_format.md.",
                      "zh": "缺一个必填的字段：{0}。写法见 zh/references/07_编排单格式.md。",
                      "ja": "必須のフィールドがありません: {0}。ja/references/07_cue_sheet_format.md を参照してください。"},
    "helper": {"en": "{0} failed (exit code {1}). Check that the input exists and is a readable audio or video file.",
               "zh": "{0} 没跑成（退出码 {1}）。看看输入的文件在不在、是不是能读的音频或视频。",
               "ja": "{0} が失敗しました（終了コード {1}）。入力ファイルが存在し、読み込める音声または動画か確認してください。"},
    "other": {"en": "{0}: {1}", "zh": "{0}：{1}", "ja": "{0}: {1}"},
    "debug": {"en": "(Set BGM_DEBUG=1 to see the full traceback.)", "zh": "（设 BGM_DEBUG=1 可以看完整的报错。）", "ja": "（BGM_DEBUG=1 を設定すると完全なトレースバックを表示します。）"},
    "bad_lang": {"en": "Unknown language '{0}'; using English. Choose en, zh or ja.", "zh": "不认识的语言「{0}」，改用英文。可选 en、zh、ja。", "ja": "不明な言語「{0}」。英語を使います。en、zh、ja から選んでください。"},
}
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


def _name_program(name):
    """Make each command's help and usage say "bgm.py <command>" instead of the module file name."""
    import argparse
    original = argparse.ArgumentParser.__init__

    def init(self, *args, **kwargs):
        if not args and kwargs.get("prog") is None: kwargs["prog"] = name
        original(self, *args, **kwargs)
    argparse.ArgumentParser.__init__ = init


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--lang" in argv[:-1]:                             # accepted before or after the command
        at = argv.index("--lang"); asked = argv[at + 1]; i18n.set_lang(asked); argv = argv[:at] + argv[at + 2:]
        if asked.strip().lower()[:2] not in ("en", "zh", "ja"): print(_FAILED["bad_lang"][i18n.lang()].format(asked), file=sys.stderr)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(usage()); return 0
    if argv[0] not in COMMANDS:
        print(_UNKNOWN[i18n.lang()].format(argv[0]), file=sys.stderr); print(usage(), file=sys.stderr); return 2
    if argv[0] in _SHEET and (len(argv) < 2 or argv[1] in ("-h", "--help")):
        language = i18n.lang(); wanted = len(argv) >= 2
        print(_SHEET_USAGE[language].format(argv[0], COMMANDS[argv[0]][1][language]), file=sys.stdout if wanted else sys.stderr)
        return 0 if wanted else 2
    if argv[0] == "config" and any(arg in ("-h", "--help") for arg in argv[1:]):     # config takes no arguments
        print("python bgm.py config\n\n" + COMMANDS["config"][1][i18n.lang()]); return 0
    module = COMMANDS[argv[0]][0]
    sys.argv = ["bgm.py " + argv[0]] + argv[1:]
    _hide_non_ascii_options()
    _name_program("bgm.py " + argv[0])
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:      # a wrong path or a broken cue sheet: one line, not a traceback
        if os.environ.get("BGM_DEBUG"): raise
        text = _FAILED; language = i18n.lang()
        if isinstance(exc, FileNotFoundError): line = text["not_found"][language].format(exc.filename or exc)
        elif isinstance(exc, json.JSONDecodeError): line = text["bad_json"][language].format(exc)
        elif isinstance(exc, KeyError): line = text["missing_field"][language].format(exc.args[0] if exc.args else exc)
        elif isinstance(exc, subprocess.CalledProcessError):
            command = exc.cmd[0] if isinstance(exc.cmd, (list, tuple)) else str(exc.cmd).split()[0]
            line = text["helper"][language].format(os.path.basename(str(command)), exc.returncode)
        else: line = text["other"][language].format(type(exc).__name__, exc)
        print(line, file=sys.stderr); print(text["debug"][language], file=sys.stderr); return 1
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
