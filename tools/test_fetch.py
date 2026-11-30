"""离线回归：搜索、下载和 ffprobe 都用假子进程，文件操作走真实临时目录。"""
import os as _os; _os.environ["BGM_LANG"] = "zh"; _os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"   # 这些测试核对的是程序内部的中文结果，来源全开
import unittest as _ut
if not hasattr(_ut.TestCase, "enterContext"):        # Python 3.10 没有这个方法，补一个等价的
    def _进(self, 管理器):
        值 = 管理器.__enter__(); self.addCleanup(管理器.__exit__, None, None, None); return 值
    _ut.TestCase.enterContext = _进
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import 配置


class 取音频测试(unittest.TestCase):
    def setUp(self):
        临时 = tempfile.TemporaryDirectory()
        self.addCleanup(临时.cleanup)
        self.根 = Path(临时.name, "缓存")
        self.配置文件 = Path(临时.name, "配置.json")
        self.enterContext(patch.dict(os.environ, {"BGM_CACHE_DIR": str(self.根), "BGM_PANNS_DIR": 临时.name}))
        os.environ.pop("BGM_ALLOW_DOWNLOAD", None)
        self.enterContext(patch.object(配置, "配置文件", str(self.配置文件)))
        self.工具 = importlib.import_module("取音频")
        # 各用例使用各自的缓存，包括用 runpy 启动的新命令行入口。
        self.enterContext(patch("共用.缓存", str(self.根)))
        self.enterContext(patch.object(self.工具, "缓存", str(self.根)))
        self.候选 = [{"title": "曲", "channel": "作者 - Topic", "duration": 100,
                    "webpage_url": "甲"}]
        self.搜索 = []
        self.下载 = []
        self.探测 = []
        self.下载安排 = {}
        self.搜索出错 = False
        self.enterContext(patch.object(subprocess, "run", side_effect=self.假子进程))

    def 假子进程(self, 命令, **选项):
        if 命令[0] == "yt-dlp" and "--skip-download" in 命令:
            self.搜索.append(命令[1])
            输出 = "\n".join(json.dumps(条) for 条 in self.候选)
            return subprocess.CompletedProcess(命令, 1 if self.搜索出错 else 0, "" if self.搜索出错 else 输出,
                                               "搜索中断" if self.搜索出错 else "")
        if 命令[0] == "yt-dlp":
            链接 = 命令[1]
            目录 = Path(命令[命令.index("-o") + 1]).parent
            self.下载.append((链接, 目录))
            行为 = self.下载安排.get(链接, "成功")
            (目录 / "遗留.part").write_bytes(b"part")
            (目录 / "音频.m4a").write_text(链接 if 行为 in ("成功", "非零", "超时") else 行为, encoding="utf-8")
            if 行为 == "超时":
                raise subprocess.TimeoutExpired(命令, 600)
            return subprocess.CompletedProcess(命令, int(行为 == "非零"), "", "模拟下载错误")
        if 命令[0] == "ffprobe":
            self.assertIn("a:0", 命令)
            标记 = Path(命令[-1]).read_text(encoding="utf-8")
            self.探测.append(标记)
            if 标记 == "损坏":
                if 选项.get("check"):
                    raise subprocess.CalledProcessError(1, 命令)
                return subprocess.CompletedProcess(命令, 1, "", "解析失败")
            音轨 = {"codec_type": "video" if 标记 == "视频" else "audio",
                  "duration": {"太短": "1.0", "未知": "N/A", "无穷": "inf"}.get(标记, "100.25")}
            输出 = json.dumps({"streams": [] if 标记 == "无音轨" else [音轨]})
            return subprocess.CompletedProcess(命令, 0, 输出, "")
        self.fail(f"意外的子进程：{命令}")

    def 命令行(self, *参数):
        输出 = io.StringIO()
        with patch.object(sys, "argv", ["取音频.py", "曲", "作者", *参数]), contextlib.redirect_stdout(输出):
            with self.assertRaises(SystemExit) as 退出:
                runpy.run_path(self.工具.__file__, run_name="__main__")
        return 退出.exception.code, 输出.getvalue()

    def test_小数原版时长改变真实打分并打印(self):
        self.候选.append(dict(self.候选[0], duration=200.75, webpage_url="乙"))
        旧码, 旧输出 = self.命令行("--只搜")
        self.assertEqual(旧码, 0)
        self.assertIn("会选： 曲 甲", 旧输出)
        码, 输出 = self.命令行("--版本", "原版", "--版本", "录音", "--候选", "6", "--搜索词", "曲 作者",
                            "--只搜", "--原版时长", "200.75", "--确认有权使用")
        self.assertEqual(码, 0)
        for 内容 in ("200.75 秒", "会选： 曲 乙", "时长和原版一样", "时长和原版差100秒"):
            self.assertIn(内容, 输出)
        self.assertIn("ytsearch6:曲 作者", self.搜索)
        self.assertFalse(self.下载)

    def test_未授权只搜索并说明如何打开(self):
        结果 = self.工具.取("曲", "作者")
        self.assertEqual(结果["状态"], "没下载")
        self.assertEqual(结果["会选"], 结果["候选"][0])
        码, 输出 = self.命令行()
        self.assertEqual(码, 4)
        for 内容 in ('"允许下载": true', "--确认有权使用", "会选： 曲 甲"):
            self.assertIn(内容, 输出)
        self.assertTrue(self.搜索)
        self.assertFalse(self.下载)
        self.assertFalse(self.根.exists())

    def test_配置授权下载和未授权复用旧缓存(self):
        self.配置文件.write_text('{"允许下载": true}', encoding="utf-8")
        码, 输出 = self.命令行()
        self.assertEqual(码, 0)
        self.assertIn("状态： 取到", 输出)
        目录 = self.根 / "曲_作者"
        self.assertEqual({项.name for 项 in 目录.iterdir()}, {"音频.m4a", "来源.json"})
        来源 = json.loads((目录 / "来源.json").read_text(encoding="utf-8"))
        for 字段 in ("曲名", "作者", "版本词", "分", "标题", "频道", "时长", "播放", "链接", "理由", "大小MB"):
            self.assertIn(字段, 来源)
        self.配置文件.unlink()
        self.搜索.clear()
        码, 输出 = self.命令行("--原版时长", "55.5")
        self.assertEqual(码, 0)
        self.assertIn("用缓存", 输出)
        self.assertIn("未比对", 输出)
        self.assertFalse(self.搜索)
        self.assertEqual(len(self.下载), 1)

    def test_空结果低分和搜索报错的退出码(self):
        self.候选.clear()
        self.assertEqual(self.命令行()[0], 2)
        self.候选.append({"title": "另一首", "duration": 2, "webpage_url": "丙"})
        self.assertEqual(self.命令行()[0], 2)
        self.搜索出错 = True
        码, 输出 = self.命令行()
        self.assertEqual(码, 3)
        self.assertIn("搜索报错", 输出)
        self.assertFalse(self.下载)

    def test_坏缓存或坏来源会重取(self):
        目录 = self.根 / "曲_作者"
        目录.mkdir(parents=True)
        (目录 / "旁边的笔记").touch()
        for 音频, 来源 in [("损坏", "{}"), ("无音轨", "{}"), ("太短", "{}"), (None, "{}"),
                         ("旧歌", None), ("旧歌", "{"), ("旧歌", "null")]:
            with self.subTest(音频=音频, 来源=来源):
                for 名, 内容 in (("音频.m4a", 音频), ("来源.json", 来源)):
                    文件 = 目录 / 名
                    文件.unlink(missing_ok=True)
                    if 内容 is not None:
                        文件.write_text(内容, encoding="utf-8")
                结果 = self.工具.取("曲", "作者", 确认有权=True)
                self.assertEqual(结果["状态"], "取到")
                self.assertEqual((目录 / "音频.m4a").read_text(encoding="utf-8"), "甲")
                self.assertEqual(json.loads((目录 / "来源.json").read_text(encoding="utf-8")), 结果["来源"])
                self.assertTrue((目录 / "旁边的笔记").exists())

    def test_所有下载失败都清理临时文件(self):
        for 行为 in ("非零", "超时", "损坏", "无音轨", "视频", "太短", "未知", "无穷"):
            with self.subTest(行为=行为):
                self.下载安排["甲"] = 行为
                码, 输出 = self.命令行("--确认有权使用")
                self.assertEqual(码, 3)
                self.assertIn("没取成", 输出)
                self.assertFalse((self.根 / "曲_作者").exists())
                self.assertFalse(self.下载[-1][1].exists())
                self.assertEqual(list(self.根.iterdir()), [])

    def test_首选失败后次选独立暂存且来源匹配(self):
        self.候选.append(dict(self.候选[0], webpage_url="乙"))
        self.下载安排["甲"] = "非零"
        结果 = self.工具.取("曲", "作者", 确认有权=True)
        self.assertEqual(结果["状态"], "取到")
        self.assertEqual(结果["来源"]["链接"], "乙")
        self.assertEqual(Path(结果["音频"]).read_text(encoding="utf-8"), "乙")
        self.assertEqual([条 for 条, _ in self.下载], ["甲", "乙"])
        self.assertNotEqual(self.下载[0][1], self.下载[1][1])
        self.assertTrue(all(not 路.exists() for _, 路 in self.下载))
        self.assertNotIn("甲", self.探测)

    def test_并发提交只发布一对音频和来源(self):
        汇合 = Barrier(2, timeout=10)
        原提交 = self.工具._存入缓存

        def 同时提交(临时, 目录, 来源):
            汇合.wait()
            return 原提交(临时, 目录, 来源)

        def 分别搜索(曲名, 作者, 版本词, 个数, 搜索词, 原版时长):
            return [{"分": 10, "时长": 100, "标题": 曲名, "链接": 搜索词}]

        with patch.object(self.工具, "_存入缓存", side_effect=同时提交), patch.object(self.工具, "搜", side_effect=分别搜索):
            with ThreadPoolExecutor(max_workers=2) as 线程池:
                任务 = [线程池.submit(self.工具.取, "曲", "作者", 搜索词=词, 确认有权=True) for 词 in ("甲", "乙")]
                结果 = [项.result() for 项 in 任务]
        self.assertCountEqual([项["状态"] for 项 in 结果], ["取到", "用缓存"])
        self.assertEqual(结果[0]["来源"], 结果[1]["来源"])
        self.assertEqual(Path(结果[0]["音频"]).read_text(encoding="utf-8"), 结果[0]["来源"]["链接"])

    def test_点号曲名的修复只落在曲目目录(self):
        self.根.mkdir()
        上层文件 = self.根.parent / "音频.m4a"
        上层文件.write_bytes(b"keep")
        self.候选 = [dict(self.候选[0], title="..")]
        结果 = self.工具.取("..", 确认有权=True)
        self.assertEqual(结果["状态"], "取到")
        self.assertEqual(Path(结果["音频"]).parent.parent, self.根)
        self.assertEqual(上层文件.read_bytes(), b"keep")

    def test_来源提交失败会撤回音频(self):
        目录 = self.根 / "曲_作者"
        目录.mkdir(parents=True)
        (目录 / "笔记").touch()
        原替换 = os.replace

        def 模拟替换(起, 止):
            if Path(止) == 目录 / "来源.json":
                raise OSError("模拟写盘失败")
            return 原替换(起, 止)

        with patch.object(os, "replace", side_effect=模拟替换):
            结果 = self.工具.取("曲", "作者", 确认有权=True)
        self.assertEqual(结果["状态"], "没取成")
        self.assertIn("模拟写盘失败", 结果["原因"])
        self.assertEqual([项.name for 项 in 目录.iterdir()], ["笔记"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
