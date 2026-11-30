"""取歌词回归测试：所有网络、音频和校准响应均为替身。"""
import os as _os; _os.environ["BGM_LANG"] = "zh"; _os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"   # 这些测试核对的是程序内部的中文结果，来源全开
import contextlib
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))
import 取歌词
import 共用


class 假响应:
    def __init__(self, 内容): self.内容 = 内容
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self): return json.dumps(self.内容).encode()


class 取歌词测试(unittest.TestCase):
    def setUp(self):
        self.结果 = [{"trackName": "曲", "artistName": "歌手", "duration": 200,
                    "syncedLyrics": "[00:10.00]第一句\n[00:20.00]第二句"}]

    def 调用命令(self, 文件, 选项=(), 网络=None, 保存=None):
        args = ["取歌词.py", 文件, "曲", "歌手", *选项]
        输出 = io.StringIO()
        with patch.object(sys, "argv", args), patch.object(取歌词.urllib.request, "urlopen", 网络), \
             patch.object(共用, "时长", return_value=100), \
             patch("共用.听原声", return_value={"每半秒": {"唱": [0.1] * 30 + [0.9] * 3, "说话": [0] * 33}}), \
             patch.object(共用, "存", side_effect=保存), contextlib.redirect_stdout(输出):
            try:
                runpy.run_module("取歌词", run_name="__main__")
                代码 = 0
            except SystemExit as 出口:
                代码 = 出口.code
        return 代码, 输出.getvalue()

    def test_长度差大仍不可信且默认不移动(self):
        with tempfile.NamedTemporaryFile() as f:
            with patch.object(取歌词, "时长", return_value=100), patch.object(取歌词, "查", return_value=self.结果), \
                 patch("共用.听原声", return_value={"每半秒": {"唱": [0.1] * 30 + [0.9] * 3, "说话": [0] * 33}}):
                r = 取歌词.取歌词(f.name, "曲", "歌手")
                原句 = [x["秒"] for x in r["句"]]
                取歌词.校准(f.name, r)
            self.assertFalse(r["可信"])
            self.assertFalse(r["长度对得上"])
            self.assertEqual([x["秒"] for x in r["句"]], 原句)
            self.assertEqual(r["校准建议"]["偏移秒"], 5.0)

    def test_cli退出码且显式挪时保留原始时间(self):
        with tempfile.NamedTemporaryFile() as f:
            ok, _ = self.调用命令(f.name, 网络=lambda *a, **k: 假响应(self.结果),
                                  保存=lambda obj, path: self.assertEqual([x["秒"] for x in obj["句"]], [10.0, 20.0]))
            self.assertEqual(ok, 0)
            code, _ = self.调用命令(f.name, ["--照建议挪"], 网络=lambda *a, **k: 假响应(self.结果),
                                      保存=lambda obj, path: self.assertEqual(
                                          (obj["句"][0]["秒"], obj["句"][0]["原始时间"]), (15.0, 10.0)))
            self.assertEqual(code, 0)

    def test_没结果与网络失败退出码(self):
        with tempfile.NamedTemporaryFile() as f:
            code, _ = self.调用命令(f.name, 网络=lambda *a, **k: 假响应([]))
            self.assertEqual(code, 2)
            def 失败(*a, **k): raise OSError("offline fake")
            code, _ = self.调用命令(f.name, 网络=失败)
            self.assertEqual(code, 3)


if __name__ == "__main__": unittest.main(verbosity=2)
