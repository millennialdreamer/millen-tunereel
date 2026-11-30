"""离线回归：直接运行本文件。"""
import os as _os; _os.environ["BGM_LANG"] = "zh"; _os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"   # 这些测试核对的是程序内部的中文结果，来源全开
import builtins
import hashlib
import importlib
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch


class 共用测试(unittest.TestCase):
    def setUp(self):
        临时 = tempfile.TemporaryDirectory()
        self.addCleanup(临时.cleanup)
        self.缓存 = Path(临时.name, "自选缓存")
        self.模型 = Path(临时.name, "自选模型")
        self.模型.mkdir()
        环境 = patch.dict(os.environ, {"BGM_CACHE_DIR": str(self.缓存), "BGM_PANNS_DIR": str(self.模型)})
        环境.start()
        self.addCleanup(环境.stop)
        self.共用 = importlib.reload(sys.modules["共用"]) if "共用" in sys.modules else importlib.import_module("共用")

    def test_配置路径和新旧入口(self):
        self.assertEqual(self.共用.缓存, str(self.缓存))
        self.assertEqual(self.共用.PANNS, str(self.模型))
        for 入口 in (self.共用.要SSD, self.共用.要缓存):
            self.assertIsNone(入口())
            self.assertTrue(self.缓存.is_dir())
            self.缓存.rmdir()

    def test_无需截断时逐字兼容(self):
        for 原名, 上限 in [("中文  歌 / A:*？", 40), ("_A??B  C_", 40), ("长" * 40, 40),
                         ("", 40), ("", -1), ("不限长度", None), (" \\/:*?\"<>| ", 40),
                         ("小" * 7, 7), ("?" * 42 + "短", 40)]:
            with self.subTest(原名=原名):
                清理后 = re.sub(r'[\\/:*?"<>|\s]+', "_", 原名).strip("_")
                旧结果 = 清理后[:上限] or hashlib.md5(清理后.encode()).hexdigest()[:8]
                self.assertEqual(self.共用.短名(原名, 上限), 旧结果)

    def test_长名摘要覆盖完整身份(self):
        前缀 = "曲" * 40
        原名们 = [前缀 + 尾 for 尾 in ("_甲_原版", "_乙_原版", "_甲_现场", "/甲_现场")]
        短名们 = [self.共用.短名(名) for 名 in 原名们]
        self.assertEqual(len(set(短名们)), len(原名们))
        for 原名, 短名 in zip(原名们, 短名们):
            self.assertEqual(短名, 前缀 + "_" + hashlib.sha256(原名.encode()).hexdigest()[:8])

    def test_缺少的模型文件逐一列明且先于导入(self):
        标签, 权重 = "class_labels_indices.csv", "Cnn14_DecisionLevelMax.pth"
        原导入 = builtins.__import__

        def 离线导入(名称, *参数, **选项):
            if 名称 in ("panns_inference", "librosa"):
                self.fail("缺资源时不应导入模型")
            return 原导入(名称, *参数, **选项)

        with patch("builtins.__import__", side_effect=离线导入):
            for 现有 in ((), (标签,), (权重,)):
                with self.subTest(现有=现有):
                    for 名 in (标签, 权重):
                        (self.模型 / 名).unlink(missing_ok=True)
                    for 名 in 现有:
                        (self.模型 / 名).touch()
                    结果 = self.共用.听原声("片")
                    self.assertEqual(set(结果), {"没量"})
                    for 名 in (标签, 权重):
                        self.assertEqual(名 in 结果["没量"], 名 not in 现有)
                    self.assertIn(str(self.模型), 结果["没量"])

    def test_不完整的权重在加载前返回没量(self):
        (self.模型 / "class_labels_indices.csv").write_text("display_name\nMusic\n", encoding="utf-8")
        权重 = self.模型 / "Cnn14_DecisionLevelMax.pth"
        权重.touch()
        结果 = self.共用.听原声("片")
        self.assertIn("权重文件不完整", 结果["没量"])
        self.assertIn(str(权重), 结果["没量"])

    def test_自选标签传入模型且初始化失败仍返回没量(self):
        (self.模型 / "class_labels_indices.csv").write_text("display_name\nMusic\nSpeech\nSinging\n", encoding="utf-8")
        权重 = self.模型 / "Cnn14_DecisionLevelMax.pth"
        with 权重.open("wb") as 文件:
            文件.truncate(300_000_000)  # 稀疏的假权重，满足与上游一致的大小检查。
        假包 = self.模型 / "panns_inference"
        假包.mkdir()
        (假包 / "__init__.py").write_text("raise AssertionError('不应导入会联网的默认配置')", encoding="utf-8")
        (假包 / "inference.py").write_text(
            "from .config import labels, classes_num\n"
            "def SoundEventDetection(checkpoint_path, device):\n"
            "    assert labels == ['Music', 'Speech', 'Singing'] and classes_num == 3\n"
            f"    assert checkpoint_path == {str(权重)!r} and device == 'cpu'\n"
            "    raise RuntimeError('模拟权重加载失败')\n", encoding="utf-8")
        with patch.dict(sys.modules), patch.object(sys, "path", [str(self.模型), *sys.path]):
            结果 = self.共用.听原声("片")
        self.assertIn("模拟权重加载失败", 结果["没量"])
        self.assertIn(str(self.模型), 结果["没量"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
