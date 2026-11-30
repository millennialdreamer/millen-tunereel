"""取反应的离线回归测试。所有 HTTP、yt-dlp 和休眠都由测试替身接管。"""
import os as _os; _os.environ["BGM_LANG"] = "zh"; _os.environ["BGM_SOURCES"] = "wikipedia,netease,bilibili,youtube,melon,niconico,knowyourmeme"   # 这些测试核对的是程序内部的中文结果，来源全开
import unittest as _ut
if not hasattr(_ut.TestCase, "enterContext"):        # Python 3.10 没有这个方法，补一个等价的
    def _进(self, 管理器):
        值 = 管理器.__enter__(); self.addCleanup(管理器.__exit__, None, None, None); return 值
    _ut.TestCase.enterContext = _进
import io
import json
import os
import runpy
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import ExitStack, redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import 取反应 as 工具


def 视频(编号="1"):
    return {"id": 编号, "title": "Song", "channel": "Artist", "duration": 180, "view_count": 1234}


def 完成(正文, 错误="", 退出码=0):
    return subprocess.CompletedProcess([], 退出码, json.dumps(正文), 错误)


歌曲 = {"code": 200, "result": {"songs": [{"id": 7, "name": "Song", "ar": [{"name": "Artist"}], "dt": 180000}]}}
评论 = {"code": 200, "total": 1, "hotComments": [{"likedCount": 7, "content": "想起了毕业那天"}]}
无歌 = {"code": 200, "result": {"songCount": 0}}
空搜索 = {"code": 0, "data": {"result": []}}
无维基 = {"query": {"search": []}}
无梗 = "<h1>Search Results</h1><p>No results found</p>"
认证榜单 = "{{Certification Table Entry|region=United States|award=Gold}}{{Certification Table Entry|region=Japan|award=Gold}}" \
         "{{Single chart|Billboardhot100|1}}{{Single chart|UKindie|2}}{{Single chart|Oricon|3}}" \
         "{{Single chart|Billboard Canadian Hot 100|4}}{{Single chart|Billboard Global 200|5}}"
维基成功 = [{"query": {"search": [{"title": "Song"}]}}, {"query": {"pages": {"1": {"extract": "简介"}}}},
          {"items": [{"views": 12}]}, {"parse": {"wikitext": {"*": 认证榜单}}}]


class 取反应测试(unittest.TestCase):
    def setUp(self):
        上下文 = self.enterContext(ExitStack())
        self.目录 = Path(上下文.enter_context(tempfile.TemporaryDirectory()))
        上下文.enter_context(patch.dict(os.environ, {"BGM_REACTION_DIR": str(self.目录), "BGM_REACTION_TTL_DAYS": "180"}))
        self.网页, self.进程, self.网址, self.命令, self.越界 = [], [], [], [], []
        上下文.enter_context(patch.object(工具, "_B站开过", False))
        上下文.enter_context(patch.object(urllib.request.OpenerDirector, "open", side_effect=self.假网页))
        上下文.enter_context(patch.object(urllib.request, "urlopen", side_effect=self.假网页))
        上下文.enter_context(patch.object(subprocess, "run", side_effect=self.假进程))
        上下文.enter_context(patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")))
        self.休眠 = 上下文.enter_context(patch.object(工具.time, "sleep"))

    def tearDown(self):
        self.assertEqual(self.越界, [], "有意料外的请求")
        self.assertEqual((self.网页, self.进程), ([], []), "预置响应应全部用到")

    def 假网页(self, 请求, **选项):
        self.网址.append(请求.full_url)
        if not self.网页:
            self.越界.append(请求.full_url)
            raise AssertionError("多了一次网络请求")
        回应 = self.网页.pop(0)
        if isinstance(回应, int):
            raise urllib.error.HTTPError(请求.full_url, 回应, "测试 HTTP", {}, None)
        if not isinstance(回应, str): 回应 = json.dumps(回应)
        return io.BytesIO(回应.encode())

    def 假进程(self, 参数, **选项):
        self.命令.append(参数)
        if not self.进程:
            self.越界.append(参数)
            raise AssertionError("多了一次 yt-dlp 调用")
        return self.进程.pop(0)

    def 有热评(self):
        self.进程.extend([完成({"entries": [视频()]}), 完成({"comments": [{"like_count": 8, "text": "I love this song"}]})])

    def 查(self, 观众="中文", **选项):
        return 工具.取反应("Song", "Artist", 观众=观众, **选项)

    def 文件(self, 观众="中文"):
        return 工具.读过路("Song", "Artist", 观众)

    def 缓存(self, 观众="中文"):
        return json.loads(self.文件(观众).read_text("utf-8"))

    def 命令行(self, *参数):
        输出 = io.StringIO()
        with patch.object(sys, "argv", ["取反应.py", "Song", "Artist", *参数]), redirect_stdout(输出):
            try: runpy.run_path(工具.__file__, run_name="__main__")
            except SystemExit as 退出: self.assertEqual(退出.code, 0)
        return 输出.getvalue()

    def 测_全部语言别名与缓存身份(self):
        for 代码, 中文名 in zip("zh en ja ko es pt fr de ru id vi th ar hi it tr".split(),
                             "中文 英文 日文 韩文 西班牙文 葡萄牙文 法文 德文 俄文 印尼文 越南文 泰文 阿拉伯文 印地文 意大利文 土耳其文".split()):
            self.assertEqual(工具._观众名(代码), 中文名)
            self.assertEqual(self.文件(代码), self.文件(中文名))
        self.assertRegex(self.文件("en").name, r"^song__artist__英文_[0-9a-f]{8}\.json$")
        名 = "长曲名" * 90
        self.assertNotEqual(工具.读过路(名, "a"), 工具.读过路(名, "b"))
        self.assertNotEqual(工具.读过路(名, "a", "en"), 工具.读过路(名, "a", "ja"))
        self.assertNotEqual(工具.读过路("a/b"), 工具.读过路("ab"))
        with self.assertRaises(ValueError): self.查("en.example/path")

    def 测_英文热评与地区命令行共用缓存(self):
        self.有热评()
        self.网页.extend([*维基成功, 无梗])
        原 = self.查("en", 地区="美国")
        self.assertEqual(原["观众"], "英文")
        self.assertEqual(原["YouTube"]["热评"][0]["话"], "I love this song")
        self.assertEqual(原["这个地区的认证和榜单"], {"各国销量认证": ["United States Gold"], "各国榜单最高位": ["Billboardhot100 第1"]})
        for 地区, 期望 in [("United States", ["Billboardhot100 第1"]), ("United Kingdom", ["UKindie 第2"]),
                         ("Japan", ["Oricon 第3"]), ("Canada", ["Billboard Canadian Hot 100 第4"])]:
            命中 = self.查("英文", 地区=地区)
            self.assertTrue(命中["读过的"])
            self.assertEqual(命中["这个地区的认证和榜单"]["各国榜单最高位"], 期望)
            self.assertEqual(命中["维基"], 原["维基"])
        self.assertNotIn("这个地区的认证和榜单", self.查("en"))
        self.assertNotIn("这个地区的认证和榜单", self.缓存("英文"))
        self.assertEqual(len(list(self.目录.glob("*.json"))), 1)
        出 = self.目录 / "导出.json"
        文字 = self.命令行("--观众", "en", "--地区", "巴西", "--出", str(出))
        提示 = "这个地区没有认证和榜单记录（不等于没人认得）"
        self.assertIn(提示, 文字)
        self.assertIn("各国榜单最高位 Oricon 第3", self.命令行("--观众", "英文", "--地区", "日本"))
        self.assertIn(提示, json.loads(出.read_text())["这个地区的认证和榜单"].values())
        for 参数 in self.命令:
            for 名 in ("--retries", "--extractor-retries"): self.assertEqual(参数[参数.index(名) + 1], "0")

    def 测_未知语言传给维基且保留评论(self):
        self.有热评()
        self.网页.extend([无维基, 无维基])
        结果 = self.查("nl")
        self.assertTrue(all(址.startswith("https://nl.wikipedia.org/") for 址 in self.网址))
        self.assertIn("这种语言程序分不出", 结果["YouTube"]["提醒"])
        self.assertNotIn("没有一条", 结果["YouTube"]["提醒"])
        self.assertEqual(len(结果["YouTube"]["别的话写的热评"]), 1)
        self.assertEqual(结果["维基"]["状态"], "没有")

    def 测_日韩代码走对应的附加来源(self):
        for 代码, 名, 来源, 无条目 in [("ja", "日文", "ニコニコ大百科", 404), ("ko", "韩文", "Melon", "<p>검색 결과가 없습니다</p>")]:
            self.进程.append(完成({"entries": []}))
            self.网页.extend([无维基, 无维基, 无条目])
            结果 = self.查(代码)
            self.assertEqual(结果["观众"], 名)
            self.assertEqual(结果[来源]["状态"], "没有")
            self.assertEqual(结果["维基"]["语言"], 代码)
            self.assertTrue(self.查(名)["读过的"])

    def 测_全失败不写反应缓存(self):
        self.网页.extend([{"code": 301}, "<title>人机验证</title>"])
        返回 = self.查()
        self.assertEqual(返回["网易云"]["状态"], "没取成")
        self.assertEqual([项["状态"] for 项 in 返回["B站"]], ["没取成", "没取成"])
        self.assertFalse(self.文件().exists())

    def 测_中文路由及独立补读第二次搜索(self):
        self.网页.extend([歌曲, 评论, "<title>B站</title>", 空搜索, {"code": 0, "data": {}}])
        一 = self.查("zh")
        self.assertEqual(一["网易云"]["状态"], "读到")
        self.assertEqual(一["网易云"]["原版时长秒"], 180)
        self.assertEqual([项["状态"] for 项 in 一["B站"]], ["没有", "没取成"])
        self.assertTrue(all(项["采集时间"] for 项 in 一["B站"]))
        self.assertEqual(len(self.缓存()["B站"]), 1)
        self.网页.append(空搜索)
        二 = self.查("中文")
        self.assertIn("keyword=Song+Artist", self.网址[-1])
        self.assertEqual(二["B站"][1]["状态"], "没有")
        self.assertEqual(一["网易云"], 二["网易云"])
        self.assertTrue(self.查("zh")["读过的"])
        self.assertTrue(all(项.args == (0.7,) for 项 in self.休眠.call_args_list))

    def 测_第一次搜索失败只补第一份(self):
        self.网页.extend([无歌, "<title>B站</title>", {"code": -1}, 空搜索])
        self.查()
        self.assertEqual([项["查询序号"] for 项 in self.缓存()["B站"]], [1])
        self.网页.append(空搜索)
        self.查()
        self.assertIn("keyword=Song+BGM", self.网址[-1])

    def 测_同歌并发只采集一次(self):
        同时开始 = Barrier(2)
        def 查询(观众):
            同时开始.wait(5)
            return self.查(观众)
        self.网页.extend([无歌, "<title>B站</title>", 空搜索, 空搜索])
        with ThreadPoolExecutor(max_workers=2) as 线程:
            结果 = list(线程.map(查询, ["zh", "中文"]))
        self.assertEqual(sum(bool(项.get("读过的")) for 项 in 结果), 1)
        self.assertEqual(len(self.缓存()["B站"]), 2)

    def 测_网易云业务码与结构(self):
        for 回应 in ([{"code": 301, "result": {"songs": []}}], [{"code": 200, "result": {}}],
                    [歌曲, {"code": 403, "total": 0, "hotComments": []}], [歌曲, {"code": 200, "total": 0}],
                    [歌曲, {"code": 200, "total": 1, "hotComments": [{}]}],
                    [{"code": 200, "result": {"songs": [], "songCount": 2}}]):
            self.网页.extend(回应)
            结果 = 工具.网易云("Song")
            self.assertEqual(结果["状态"], "没取成")
            self.assertNotIn("没有", 结果)
        self.网页.append(无歌)
        self.assertEqual(工具.网易云("Song")["状态"], "没有")

    def 测_B站遇拦停读下次恢复(self):
        for 序, 拦截 in enumerate((403, 429, "<html><title>安全验证</title></html>", {"code": -412, "message": "验证码"})):
            with self.subTest(拦截=拦截):
                工具._B站开过 = False
                self.网页.extend([无歌, "<title>B站</title>", 拦截])
                结果 = 工具.取反应(str(序))
                self.assertEqual([项["状态"] for 项 in 结果["B站"]], ["没取成"] * 2)
                self.assertIn("本次停读", 结果["B站"][1]["没取成"])
                self.网页.extend([空搜索, 空搜索])
                self.assertEqual(工具.取反应(str(序))["B站"][1]["状态"], "没有")

    def 测_YouTube候选错误和无评论(self):
        for 回应 in ([完成({})], [完成({"entries": [{}]})], [完成({"entries": []}, "failed", 1)],
                    [完成({"entries": []}, "WARNING: incomplete data")],
                    [完成({"entries": [视频()]}), 完成({})],
                    [完成({"entries": [视频()]}), 完成({"comment_count": 9, "comments": []})],
                    [完成({"entries": [视频()]}), 完成({"comments": []}, "WARNING: unable to download API page")],
                    [完成({"entries": [视频(), 视频("2")]}), 完成({}, "网络错误", 1), 完成({"comments": []})]):
            self.进程.extend(回应)
            self.assertEqual(工具.YouTube("Song")["状态"], "没取成")
        for 回应 in ([完成({"entries": []})], [完成({"entries": [视频()]}), 完成({"comment_count": 0})],
                    [完成({"entries": [视频()]}), 完成({"id": "1"}, "Comments are turned off")]):
            self.进程.extend(回应)
            self.assertEqual(工具.YouTube("Song")["状态"], "没有")

    def 测_YouTube被拦不换视频(self):
        for 原因 in ("HTTP Error 403", "HTTP Error 429", "Sign in to confirm you’re not a bot"):
            self.进程.extend([完成({"entries": [视频(), 视频("2")]}), 完成({"comments": []}, 原因)])
            self.assertEqual(工具.YouTube("Song")["状态"], "没取成")

    def 测_维基失败不落盘只补维基(self):
        self.有热评()
        self.网页.extend([*维基成功[:2], 429, 无梗])
        一 = self.查("en")
        self.assertEqual(一["维基"]["状态"], "没取成")
        self.assertIn("浏览量没取成", 一["维基"])
        self.assertNotIn("维基", self.缓存("en"))
        self.网页.extend(维基成功)
        二 = self.查("英文")
        self.assertEqual(二["维基"]["近12个月浏览量"], 12)
        self.assertEqual(二["YouTube"], 一["YouTube"])
        self.assertEqual(二["梗百科"]["状态"], "没有")
        self.assertTrue(self.查("en")["读过的"])

    def 测_维基错误结构与验证页(self):
        for 回应 in ([{"error": {"code": "ratelimited"}}], [{"query": {}}], [{"query": {"search": {}}}],
                    [*维基成功[:2], "<title>captcha</title>"], [*维基成功[:2], {}, 维基成功[3]],
                    [*维基成功[:3], {"parse": {}}]):
            self.网页.extend(回应)
            self.assertEqual(工具.维基("Song")["状态"], "没取成")

    def 测_网页验证和改版与正常空结果(self):
        for 读取, 空 in [(工具.Melon, "<p>검색 결과가 없습니다</p>"), (工具.ニコ百科, 404), (工具.梗百科, 无梗)]:
            for 页 in (403, 429, "<h1>Verify you are human</h1>", "<div>新版页面</div>"):
                self.网页.append(页)
                self.assertEqual(读取("Song")["状态"], "没取成")
            self.网页.append(空)
            self.assertEqual(读取("Song")["状态"], "没有")

    def 测_网页详情和留言结构(self):
        搜索 = "<a onclick=\"goSongDetail('7')\">Song</a>"
        详情 = '<div class="song_name">곡명 Song</div><a class="artist_name"><span>Artist</span></a>'
        for 尾 in (["<title>新页面</title>"], [详情, {"result": {}}],
                  [详情, {"code": 500, "result": {"cmtList": [], "pageInfo": {"totalCnt": 0}}}],
                  [详情, {"status": {"code": 429}, "result": {"cmtList": [], "pageInfo": {"totalCnt": 0}}}]):
            self.网页.extend([搜索, *尾])
            self.assertEqual(工具.Melon("Song")["状态"], "没取成")
        self.网页.extend([搜索, 详情, {"result": {"cmtList": [{"cmtInfo": {"cmtCont": "留言"}}], "pageInfo": {"totalCnt": 1}}}])
        self.assertEqual(工具.Melon("Song")["热评"][0]["话"], "留言")
        self.网页.extend(['<a href="/memes/song">Song</a>', "<title>Song</title>"])
        self.assertEqual(工具.梗百科("Song")["状态"], "没取成")
        self.网页.append('<title>Song</title><div id="article">短词条正文</div><div id="bbs"></div>')
        self.assertEqual(工具.ニコ百科("Song")["话"], "短词条正文")

    def 测_旧名继承时间和错歌提醒(self):
        时间 = datetime.now().strftime("%Y-%m-%d %H:%M")
        旧 = {"曲名": "Song", "作者": "Artist", "采集时间": 时间, "观众": "中文",
             "网易云": {"取的是": "同名翻唱", "对上了吗": "只对上一样", "热评": []},
             "B站": [{"搜的": "Song BGM", "结果": []}, {"搜的": "Song Artist", "结果": []}]}
        旧路 = self.目录 / "song__artist.json"
        旧路.write_text(json.dumps(旧))
        self.assertIn("这份热评别当证据，换 --叫法 加 --重读", self.命令行("--观众", "zh"))
        self.assertEqual(self.缓存()["网易云"]["采集时间"], 时间)
        self.assertFalse(旧路.exists())
        外语旧 = {"曲名": "Song", "作者": "Artist", "采集时间": 时间, "观众": "英文",
                "YouTube": {"热评没取成": "上次失败"}, "维基": {"没有": "查无条目"}, "梗百科": {"没有": "查无条目"}}
        (self.目录 / "song__artist__英文.json").write_text(json.dumps(外语旧))
        self.有热评()
        返回 = self.查("en")
        self.assertEqual(返回["YouTube"]["状态"], "读到")
        self.assertEqual(返回["维基"]["采集时间"], 时间)

    def 测_新名优先并拒绝旧名碰撞(self):
        self.网页.extend([无歌, "<title>B站</title>", 空搜索, 空搜索])
        self.查()
        旧路 = self.目录 / "song__artist.json"
        旧路.write_text("旧名不应先读")
        self.assertTrue(self.查()["读过的"])
        self.assertTrue(旧路.exists())
        self.文件().unlink()
        旧路.write_text(json.dumps({"曲名": "So/ng", "作者": "Artist", "网易云": {"取的是": "另一首"}}))
        self.网页.extend([无歌, 空搜索, 空搜索])
        self.assertEqual(self.查()["网易云"]["状态"], "没有")
        self.assertTrue(旧路.exists())

    def 测_过期失败沿用旧值然后恢复及强制全读(self):
        self.网页.extend([歌曲, 评论, "<title>B站</title>", 空搜索, 空搜索])
        self.查()
        旧 = self.缓存()
        原时间 = (datetime.now() - timedelta(days=3)).isoformat()
        旧["网易云"]["采集时间"] = 原时间
        self.文件().write_text(json.dumps(旧))
        with patch.dict(os.environ, {"BGM_REACTION_TTL_DAYS": "2"}):
            self.网页.append(403)
            项 = self.查()["网易云"]
            self.assertTrue(项["过期"])
            self.assertEqual(项["采集时间"], 原时间)
            self.assertEqual(项["热评"], 旧["网易云"]["热评"])
            self.assertNotIn("重读失败原因", self.缓存()["网易云"])
            self.网页.append(无歌)
            self.assertNotIn("过期", self.查()["网易云"])
        self.网页.extend([歌曲, 评论, 空搜索, 空搜索])
        结果 = 工具.取反应("Song", "Artist", "外号", True, "zh")
        self.assertEqual(结果["网易云"]["搜的"], "外号 Artist")
        self.assertEqual(结果["B站"][0]["搜的"], "外号 BGM")

    def 测_坏缓存隔离及原子写入中断(self):
        路 = self.文件()
        for 原文 in (b"{broken", b"\xff"):
            路.write_bytes(原文)
            工具._B站开过 = False
            self.网页.extend([无歌, "<title>B站</title>", 空搜索, 空搜索])
            self.assertEqual(self.查()["网易云"]["状态"], "没有")
            self.assertEqual(路.with_suffix(".json.坏").read_bytes(), 原文)
        原文 = 路.read_bytes()
        def 中断(临时, 目标):
            self.assertEqual(Path(临时).parent, 路.parent)
            self.assertEqual(Path(目标), 路)
            self.assertEqual(json.loads(Path(临时).read_text())["网易云"]["状态"], "读到")
            raise OSError("模拟替换中断")
        with patch.object(os, "replace", side_effect=中断), self.assertRaisesRegex(OSError, "模拟替换中断"):
            self.网页.extend([歌曲, 评论, 空搜索, 空搜索])
            self.查(重读=True)
        self.assertEqual(路.read_bytes(), 原文)
        self.assertEqual({项 for 项 in self.目录.iterdir() if 项.is_file()}, {路, 路.with_suffix(".json.坏")})


def load_tests(加载器, 测试, 模式):
    加载器.testMethodPrefix = "测_"
    return 加载器.loadTestsFromTestCase(取反应测试)


if __name__ == "__main__":
    unittest.main(verbosity=2)
