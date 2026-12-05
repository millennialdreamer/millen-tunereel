#!/usr/bin/env python3
"""Offline tests for the entry point: help, language, and what a wrong path or a broken cue sheet prints.

    python tools/test_bgm.py

Runs bgm.py in a subprocess the way a user would. No network, no model, no media files.
"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BGM = os.path.join(HERE, "bgm.py")


def run(*args, cwd=None, lang="en"):
    env = dict(os.environ, BGM_DIRECTOR_CONFIG=os.path.join(tempfile.gettempdir(), "no-such-config.json"),
               BGM_LANG=lang, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    for name in ("BGM_SOURCES", "BGM_DEBUG", "BGM_ALLOW_DOWNLOAD"): env.pop(name, None)
    r = subprocess.run([sys.executable, "-B", BGM, *args], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout, r.stderr


class EntryPoint(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="millen-tunereel-test-")

    def test_help_for_commands_without_arguments(self):
        for command in ("demo", "config"):
            for flag in ("-h", "--help"):
                code, out, err = run(command, flag, cwd=self.folder)
                self.assertEqual(code, 0, (command, flag, err))
                self.assertIn("bgm.py " + command, out)
        self.assertEqual(os.listdir(self.folder), [], "asking for help must not create files")

    def test_demo_refuses_a_folder_named_like_an_option(self):
        code, out, err = run("demo", "-x", cwd=self.folder)
        self.assertEqual(code, 2)
        self.assertEqual(os.listdir(self.folder), [])

    def test_usage_names_the_command(self):
        code, out, err = run("analyze-video", "-h")
        self.assertEqual(code, 0, err)
        self.assertIn("usage: bgm.py analyze-video", out)

    def test_lang_before_or_after_the_command(self):
        for args in (("--lang", "zh", "config"), ("config", "--lang", "zh")):
            code, out, err = run(*args)
            self.assertEqual(code, 0, err)
            self.assertIn("配置文件", out, args)       # "配置文件"

    def test_unknown_language_is_reported(self):
        code, out, err = run("--lang", "fr", "config")
        self.assertEqual(code, 0)
        self.assertIn("fr", err)
        self.assertIn("Config file", out)

    def test_wrong_inputs_give_one_line_not_a_traceback(self):
        broken = os.path.join(self.folder, "broken.json")
        with open(broken, "w", encoding="utf-8") as stream: stream.write('{"film": "x.mp4"')
        no_film = os.path.join(self.folder, "no_film.json")
        with open(no_film, "w", encoding="utf-8") as stream: json.dump({"song": "a.mp3", "segments": []}, stream)
        cases = [(("lay", os.path.join(self.folder, "missing.json")), "missing.json"),
                 (("preview", broken), "JSON"),
                 (("lay", no_film), "film"),
                 (("check", os.path.join(self.folder, "missing.json")), "missing.json")]
        for args, expected in cases:
            code, out, err = run(*args, cwd=self.folder)
            self.assertEqual(code, 1, (args, out, err))
            self.assertNotIn("Traceback", out + err, args)
            self.assertIn(expected, err, args)

    def test_malformed_cue_sheets_give_one_line_not_a_traceback(self):
        good_segment = {"film_start": 0, "film_end": 3}
        base = {"film": "f.mp4", "song": "s.mp3", "out": "o.mp4", "segments": [good_segment]}
        cases = {"array": ([], "JSON object"), "string": ("scored.mp4", "JSON object"), "number": (5, "JSON object"),
                 "times": (dict(base, segments=[{"film_start": "zero", "film_end": 3}]), '"film_start" must be a number'),
                 "bool_time": (dict(base, segments=[{"film_start": 0, "film_end": True}]), '"film_end" must be a number'),
                 "song_start": (dict(base, segments=[{"film_start": 0, "film_end": 3, "song_start": [1]}]), '"song_start" must be a number'),
                 "segments": (dict(base, segments={"film_start": 0}), '"segments" must be a list'),
                 "segment": (dict(base, segments=[7]), "Segment 1 must be a JSON object"),
                 "steps": (dict(base, segments=[dict(good_segment, steps=3)]), '"steps" must be a list'),
                 "film": (dict(base, film=12), '"film" must be a file path'),
                 "key_moment": (dict(base, key_moment="climax"), '"key_moment" must be a number'),
                 "windows": (dict(base, dialogue_windows=[[1, "x"]]), '"dialogue_windows" must be a list of [start, end]')}
        for label, (sheet, expected) in cases.items():
            path = os.path.join(self.folder, label + ".json")
            with open(path, "w", encoding="utf-8") as stream: json.dump(sheet, stream)
            for command in ("lay", "check", "preview"):
                code, out, err = run(command, path, cwd=self.folder)
                self.assertEqual(code, 1, (label, command, out, err))
                self.assertNotIn("Traceback", out + err, (label, command))
                self.assertIn(expected, err, (label, command))
        code, out, err = run("lay", os.path.join(self.folder, "times.json"), cwd=self.folder, lang="zh")
        self.assertEqual(code, 1, err)
        self.assertIn("片起", err)
        self.assertNotIn("Traceback", err)

    def test_one_version_everywhere(self):
        import re
        root = os.path.dirname(HERE)
        read = lambda *parts: open(os.path.join(root, *parts), encoding="utf-8").read()
        sys.path.insert(0, HERE)
        from config import VERSION
        found = {"tools/config.py": VERSION,
                 ".claude-plugin/plugin.json": json.loads(read(".claude-plugin", "plugin.json"))["version"],
                 "CHANGELOG.md": re.search(r"^## v(\d[\w.]*)", read("CHANGELOG.md"), re.M).group(1)}
        for name in ("SKILL.md", "zh/SKILL.zh.md", "ja/SKILL.ja.md"):
            found[name] = re.search(r"^# .*v(\d+\.\d+\.\d+)", read(*name.split("/")), re.M).group(1)
        self.assertEqual(len(set(found.values())), 1, found)

    def test_unknown_source_name_is_reported(self):
        env_backup = os.environ.get("BGM_SOURCES")
        os.environ["BGM_SOURCES"] = "wikipedia,youtub"
        try:
            env = dict(os.environ, BGM_DIRECTOR_CONFIG=os.path.join(tempfile.gettempdir(), "no-such-config.json"), BGM_LANG="en", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
            r = subprocess.run([sys.executable, "-B", BGM, "config"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        finally:
            if env_backup is None: os.environ.pop("BGM_SOURCES", None)
            else: os.environ["BGM_SOURCES"] = env_backup
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("youtub", r.stderr)


class Output(unittest.TestCase):
    def test_machine_fields_and_faststart_in_every_language(self):
        import shutil
        if not shutil.which("ffmpeg"): self.skipTest("ffmpeg not installed")
        for lang in ("zh", "en"):
            folder = tempfile.mkdtemp(prefix="millen-tunereel-test-")
            code, out, err = run("demo", folder, lang=lang)
            self.assertEqual(code, 0, (lang, err[-500:]))
            checks = [name for name in os.listdir(folder) if name.endswith(".self_check.json")]
            self.assertEqual(len(checks), 1, (lang, os.listdir(folder)))
            with open(os.path.join(folder, checks[0]), encoding="utf-8") as stream: machine = json.load(stream)["machine"]
            self.assertEqual(set(machine), {"hard_fault_numbers_failed", "hard_fault_numbers_unmeasured", "film_type_token",
                                            "needs_human_approval", "human_approved_flag"}, lang)
            self.assertIn(machine["film_type_token"], ("drama", "voiceover", "no_dialogue"))
            self.assertIs(machine["human_approved_flag"], False)
            video = os.path.join(folder, checks[0][: -len(".self_check.json")])
            with open(video, "rb") as stream: data = stream.read()
            self.assertLess(data.find(b"moov"), data.find(b"mdat"), "mp4 must start playing before it is fully downloaded")


if __name__ == "__main__":
    unittest.main()
