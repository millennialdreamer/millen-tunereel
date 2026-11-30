#!/usr/bin/env python3
"""demo.py - an offline run that proves the install works. No network, no model, no real music.

    python tools/bgm.py demo [folder]

It makes a 12-second test film and a 40-second test tone with ffmpeg, writes a cue sheet with
English field names, analyses the tone, lays it under the film and runs the self-check.
The files are left in the folder (a new temporary folder if none is given) so you can open them.
"""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import i18n  # noqa: E402

TEXT = {
    "missing": {"en": "{0} is not on PATH. Install ffmpeg (it provides ffmpeg and ffprobe) and try again.",
                "zh": "命令行里找不到 {0}。先装 ffmpeg（它带 ffmpeg 和 ffprobe）再试。",
                "ja": "{0} が PATH にありません。ffmpeg（ffmpeg と ffprobe を含む）をインストールしてからやり直してください。"},
    "making": {"en": "Making a test film and a test tone in {0}", "zh": "在 {0} 里做一条测试片和一段测试音", "ja": "{0} にテスト映像とテスト音を作成します"},
    "usage": {"en": "usage: python bgm.py demo [folder]\n\nMakes a 12-second test film and a test tone, lays the tone under the film and self-checks it.\nNo network, no model, no real music. Files go to [folder], or to a new temporary folder.",
              "zh": "用法：python bgm.py demo [文件夹]\n\n生成一条 12 秒测试片和一段测试音，把测试音铺进片子并自查。\n不联网、不要模型、不要真音乐。文件放进 [文件夹]，不写就新建一个临时文件夹。",
              "ja": "使い方: python bgm.py demo [フォルダ]\n\n12 秒のテスト映像とテスト音を作り、映像に音を敷いてセルフチェックします。\nネットワーク、モデル、実際の音楽は不要です。ファイルは [フォルダ] に、指定がなければ新しい一時フォルダに置きます。"},
    "failed": {"en": "Step failed: {0}", "zh": "这一步没成：{0}", "ja": "この手順が失敗しました: {0}"},
    "done": {"en": "\nDone. Open these to look and listen:\n  preview     {0}\n  cue sheet   {1}\n  self-check  {2}\nThis was a test tone, not music. For a real film, ask your agent to score it.",
             "zh": "\n做完了。打开看、打开听：\n  试听片   {0}\n  编排单   {1}\n  自查单   {2}\n这只是一段测试音，不是音乐。真片子让你的 AI 助手去配。",
             "ja": "\n完了。開いて確認してください：\n  試聴版           {0}\n  キューシート     {1}\n  セルフチェック   {2}\nこれはテスト音で、音楽ではありません。実際の映像はエージェントに依頼してください。"},
}


def say(key, *args, file=sys.stdout):
    print(TEXT[key][i18n.lang()].format(*args), file=file, flush=True)


def run(command):
    result = subprocess.run(command)
    if result.returncode not in (0,):
        say("failed", " ".join(os.path.basename(str(part)) if os.sep in str(part) else str(part) for part in command[:4]), file=sys.stderr)
        sys.exit(result.returncode or 1)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help"):
        say("usage"); return 0
    if len(argv) > 1 or (argv and argv[0].startswith("-")):      # "-h" must never become a folder name
        say("usage", file=sys.stderr); return 2
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            say("missing", tool, file=sys.stderr); return 2
    folder = os.path.abspath(argv[0]) if argv else tempfile.mkdtemp(prefix="millen-tunereel-demo-")
    os.makedirs(folder, exist_ok=True)
    film, song, cue, output = (os.path.join(folder, name) for name in ("film.mp4", "tone.wav", "cue_sheet.json", "preview.mp4"))
    say("making", folder)
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=12:s=320x240", "-f", "lavfi", "-i", "anullsrc", "-shortest", film])
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=40", song])
    with open(cue, "w", encoding="utf-8") as stream:
        json.dump({"film": film, "song": song, "film_type": "no_dialogue",
                   "segments": [{"film_start": 0, "film_end": 12, "song_start": 5}], "out": output}, stream, indent=1)
    bgm = os.path.join(HERE, "bgm.py"); env = dict(os.environ, BGM_LANG=i18n.lang())
    for step in (["analyze-track", song], ["preview", cue]):
        result = subprocess.run([sys.executable, "-B", bgm] + step, env=env)
        if result.returncode != 0:
            say("failed", "bgm.py " + step[0], file=sys.stderr); return result.returncode
    say("done", output, cue, output + ".self_check.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
