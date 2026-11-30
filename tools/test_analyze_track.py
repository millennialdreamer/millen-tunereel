"""量歌、找重复的回归测试；外部响应均用替身，不联网、不启动子进程。"""
import os as _os; _os.environ["BGM_LANG"] = "zh"; _os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"   # 这些测试核对的是程序内部的中文结果，来源全开
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("NUMBA_CACHE_DIR", tempfile.gettempdir() + "/bgm-numba-test-cache")
import 量歌
import 找重复


class 测量歌(unittest.TestCase):
    def _歌(self, d, 内容=b"fake audio file"):
        p = os.path.join(d, "歌.wav")
        with open(p, "wb") as f: f.write(内容)
        return p

    def test_换文件丢弃旧重复结果并提醒(self):
        with tempfile.TemporaryDirectory() as d:
            歌 = self._歌(d); 出 = 歌 + ".量.json"
            重复 = [{"给的秒": 20, "贴到最近的起音": 20.1}]
            with open(出, "w", encoding="utf-8") as f:
                json.dump({"找重复": 重复, "音频身份": {"文件大小": 999, "修改时间": 1.0}}, f)      # 记的是另一个文件
            r = 量歌.合并找重复({}, 出, 量歌.音频身份(歌), 歌)
            self.assertNotIn("找重复", r)
            self.assertTrue(r.get("提醒"))
            print("换文件：旧找重复已丢弃，提醒已生成")

    def test_同一文件重算沿用重复结果(self):
        with tempfile.TemporaryDirectory() as d:
            歌 = self._歌(d); 出 = 歌 + ".量.json"; 身份 = 量歌.音频身份(歌)
            重复 = [{"给的秒": 20, "贴到最近的起音": 20.1}]
            with open(出, "w", encoding="utf-8") as f:
                json.dump({"找重复": 重复, "音频身份": 身份}, f)
            r = 量歌.合并找重复({}, 出, 身份, 歌)
            self.assertEqual(r["找重复"], 重复)
            print("同一文件重算：旧找重复已沿用")

    def test_老量测没记身份照老办法认(self):
        with tempfile.TemporaryDirectory() as d:
            歌 = self._歌(d); 出 = 歌 + ".量.json"; 身份 = 量歌.音频身份(歌)
            with open(出, "w", encoding="utf-8") as f:
                json.dump({"文件大小": os.path.getsize(歌), "找重复": [{"给的秒": 5}]}, f)      # 老格式：没有"音频身份"
            self.assertTrue(量歌.同一个文件(json.load(open(出, encoding="utf-8")), 身份, 出, 歌))
            with mock.patch.object(量歌, "load", side_effect=AssertionError("命中老量测时不该再读音频")):
                self.assertEqual(量歌.量(歌)["找重复"], [{"给的秒": 5}])
            with open(出, "w", encoding="utf-8") as f:
                json.dump({"文件大小": 12345, "找重复": [{"给的秒": 5}]}, f)      # 大小对不上：不认
            self.assertFalse(量歌.同一个文件(json.load(open(出, encoding="utf-8")), 身份, 出, 歌))
            print("老量测：大小没变照旧命中、不重读音频；大小变了不认")

    def test_找重复结果附带身份(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._歌(d)
            y = np.zeros(22050 * 12, dtype=np.float32)
            with mock.patch.object(找重复, "load", return_value=y), \
                 mock.patch.object(找重复.librosa.feature, "chroma_cqt", return_value=np.ones((12, 500))), \
                 mock.patch.object(找重复.librosa.onset, "onset_detect", return_value=np.array([1.0])), \
                 mock.patch.object(找重复.ss, "find_peaks", return_value=(np.array([], dtype=int), {})):
                r = 找重复.找(p, 1.0)
            self.assertEqual(r["音频身份"], 量歌.音频身份(p))
            print("找重复结果：带着音频身份（大小、修改时间）")

    def test_十秒音频段落不崩且为单段(self):
        # 生成确定性的 10 秒测试音频；仅走段落分段入口，不触发外部模型或网络。
        sr = 量歌.SR
        t = np.arange(sr * 10, dtype=np.float32) / sr
        y = 0.2 * np.sin(2 * np.pi * 440 * t)
        _, _, 段 = 量歌.段落(y)
        self.assertEqual(len(段), 1)
        self.assertEqual(段[0][:2], [0.0, 10.0])
        print("10 秒测试音频：段落成功，输出单段 [0, 10]")


if __name__ == "__main__":
    unittest.main(verbosity=2)
