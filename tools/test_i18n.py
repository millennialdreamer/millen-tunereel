"""语言层的离线测试：英文字段进得来、三种语言出得去、中文界面一字不动、来源开关默认只开维基。
python test_i18n.py
"""
import contextlib, io, json, os, sys, tempfile, unittest

os.environ["BGM_DIRECTOR_CONFIG"] = "/不存在/config.json"        # 用默认配置：别人机器上就是这样
for _k in ("BGM_LANG", "BGM_SOURCES", "BGM_ALLOW_DOWNLOAD"): os.environ.pop(_k, None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n, bgm, check_i18n  # noqa: E402


class 语言层(unittest.TestCase):
    def setUp(self): i18n.set_lang("en")
    def tearDown(self): os.environ.pop("BGM_LANG", None); os.environ.pop("BGM_SOURCES", None); i18n.set_lang(None)

    def test_默认是英文_三种都认(self):
        os.environ.pop("BGM_LANG", None)
        self.assertEqual(i18n.set_lang(None), "en")
        for 写, 得 in (("zh", "zh"), ("ja", "ja"), ("中文", "zh"), ("ja_JP", "ja"), ("xx", "en")):
            os.environ["BGM_LANG"] = 写; self.assertEqual(i18n.set_lang(None), 得)

    def test_英文编排单读进来变成内部的中文字段(self):
        单 = {"film": "a.mp4", "song": "drama", "film_type": "drama", "original_audio": "mute",
             "segments": [{"film_start": 0, "film_end": 9.5, "song_start": 12, "steps": [{"at_s": 3, "ramp_s": 2, "drop_db": 6}]}]}
        里 = i18n.to_internal(单)
        self.assertEqual(里["片型"], "戏"); self.assertEqual(里["原声"], "去")
        self.assertEqual(里["歌"], "drama")                       # 路径、歌名这类原样的值不许被当成记号换掉
        self.assertEqual(里["段"][0]["台阶"][0], {"片秒": 3, "用时": 2, "降dB": 6})
        self.assertEqual(i18n.to_internal({"片型": "口播", "segments": []}), {"片型": "口播", "段": []})     # 中英混写

    def test_出去再进来不走样(self):
        里 = {"片型": "无台词", "过": True, "硬伤": [], "段": [{"片起": 0, "片止": 5, "歌起": 1.5, "变速": 1.0}], "曲名": "没有", "状态": "没取成"}
        for 语 in ("en", "ja"):
            i18n.set_lang(语); 外 = i18n.to_output(里)
            self.assertIn("film_type", 外); self.assertEqual(外["film_type"], "no_dialogue"); self.assertEqual(外["title"], "没有")
            self.assertFalse([k for k in 外 if i18n._CJK.search(k)], "字段名里还有中文")
            self.assertEqual(i18n.to_internal(外), 里)

    def test_用户自己写的东西不被改(self):
        里 = i18n.to_internal({"custom_note": "A", "meta": {"remark": "drama", "lang_name": "Japanese"}, "film_type": "drama"})
        self.assertEqual(里["custom_note"], "A"); self.assertEqual(里["meta"], {"remark": "drama", "lang_name": "Japanese"}); self.assertEqual(里["片型"], "戏")
        外 = i18n.to_output({"备注_自己写的": "戏", "片型": "戏"})
        self.assertEqual(外["备注_自己写的"], "戏"); self.assertEqual(外["film_type"], "drama")
        with self.assertRaises(SystemExit): i18n.to_internal({"title": "a", "曲名": "b"})          # 同一个字段中英文各写一遍

    def test_中文界面一字不动(self):
        i18n.set_lang("zh")
        里 = {"片型": "戏", "提醒": ["编排单的\"段\"是空的：至少要写一段"]}
        self.assertIs(i18n.to_output(里), 里)
        self.assertEqual(i18n.dumps(里, indent=1), json.dumps(里, ensure_ascii=False, indent=1))
        b = io.StringIO()
        with contextlib.redirect_stdout(b): i18n.tprint("状态：", "没下载", {"片型": "戏"})
        self.assertEqual(b.getvalue(), "状态： 没下载 {'片型': '戏'}\n")

    def test_句子按界面语言换_带数字的也换(self):
        目录 = i18n.catalog()
        带洞 = next(m for m in 目录["tpl"] if m[2]["zh"].count("{") == 1 and len(m[2]["zh"]) > 12 and "{{" not in m[2]["zh"])[2]
        原 = 带洞["zh"].replace("{0}", "7")
        for 语 in ("en", "ja"):
            i18n.set_lang(语); 译 = i18n.translate(原)
            self.assertNotEqual(译, 原); self.assertIn("7", 译)
        i18n.set_lang("en")
        self.assertEqual(i18n.translate("这句话对照表里肯定没有，一二三"), "这句话对照表里肯定没有，一二三")      # 没收的句子原样出，不瞎翻
        self.assertEqual(i18n.translate("no CJK here"), "no CJK here")

    def test_对照表是全的(self):
        _, _, _, 缺, 毛病 = check_i18n.check()
        self.assertEqual(毛病, []); self.assertEqual([x[1:] for x in 缺], [])

    def test_统一入口(self):
        b = io.StringIO()
        with contextlib.redirect_stdout(b): self.assertEqual(bgm.main(["--lang", "ja", "help"]), 0)
        self.assertIn("キューシート", b.getvalue())
        e = io.StringIO()
        with contextlib.redirect_stderr(e): self.assertEqual(bgm.main(["--lang", "en", "no-such"]), 2)
        self.assertIn("unknown command", e.getvalue())
        b = io.StringIO()
        with contextlib.redirect_stdout(b): self.assertEqual(bgm.main(["--lang", "en", "config"]), 0)
        self.assertIn("wikipedia", b.getvalue())


class 来源开关(unittest.TestCase):
    def setUp(self):
        self.缓存 = tempfile.mkdtemp(); os.environ["BGM_REACTION_DIR"] = self.缓存; os.environ["BGM_CACHE_DIR"] = self.缓存
        os.environ.pop("BGM_SOURCES", None); i18n.set_lang("zh")
    def tearDown(self):
        for k in ("BGM_REACTION_DIR", "BGM_CACHE_DIR", "BGM_SOURCES", "BGM_LANG"): os.environ.pop(k, None)
        i18n.set_lang(None)

    def test_默认只开维基(self):
        import 配置
        self.assertEqual(配置.配置("来源"), ["wikipedia"]); self.assertFalse(配置.配置("允许下载"))
        os.environ["BGM_SOURCES"] = "wikipedia,youtube"; self.assertIn("youtube", 配置.配置("来源"))
        os.environ["BGM_SOURCES"] = "all"; self.assertEqual(配置.配置("来源"), ["all"])      # 没有"一键全开"：每个来源要自己点名
        os.environ["BGM_SOURCES"] = "wikipedia, netease"; self.assertEqual(配置.配置("来源"), ["wikipedia", "netease"])

    def test_关着的来源不上网_也不记成没有(self):
        import 取反应
        def 不许调(*a, **k): raise AssertionError("来源关着，却去读了")
        旧 = (取反应.网易云, 取反应.B站, 取反应.维基); 取反应.网易云 = 取反应.B站 = 不许调
        取反应.维基 = lambda 名, 作者, 语言: {"取的是": "测试条目", "语言": 语言}
        try: r = 取反应.取反应("测试曲", "测试人", 观众="中文")
        finally: 取反应.网易云, 取反应.B站, 取反应.维基 = 旧
        self.assertEqual(r["网易云"]["状态"], "没开"); self.assertIn("netease", r["网易云"]["没开"])
        self.assertTrue(all(x["状态"] == "没开" for x in r["B站"]))
        self.assertEqual(r["维基"]["语言"], "zh")                      # 网易云没开时，中文观众改读中文维基
        import json as _j
        记 = _j.loads(取反应.读过路("测试曲", "测试人", "中文").read_text("utf-8"))
        self.assertIn("维基", 记); self.assertNotIn("网易云", 记); self.assertNotIn("B站", 记)      # 没读的来源不记成"没有"

    def test_网易云开着时中文观众照旧不读维基(self):
        import 取反应
        os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili"
        旧 = (取反应.网易云, 取反应.B站, 取反应.维基)
        取反应.网易云 = lambda *a, **k: {"取的是": "x", "热评": []}; 取反应.B站 = lambda 词, *a: {"搜的": 词, "结果": []}
        取反应.维基 = lambda *a, **k: (_ for _ in ()).throw(AssertionError("网易云开着，不该多读维基"))
        try: r = 取反应.取反应("测试曲二", "测试人", 观众="中文")
        finally: 取反应.网易云, 取反应.B站, 取反应.维基 = 旧
        self.assertNotIn("维基", r)

    def test_取音频默认不搜不下(self):
        import 取音频
        旧 = 取音频.搜; 取音频.搜 = lambda *a, **k: (_ for _ in ()).throw(AssertionError("来源关着，却去搜了"))
        try: r = 取音频.取("测试曲", "测试人")
        finally: 取音频.搜 = 旧
        self.assertEqual(r["状态"], "没开"); self.assertIn("youtube", r["原因"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
