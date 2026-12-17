#!/usr/bin/env python3
"""Web 路由表与实现必须同名同数：一边加、另一边没跟上就红。"""

from __future__ import annotations

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


TAGS = ("layer:audit", "tier:fast")

DOC = """# 契约

| 方法 | 路径 | 语义 |
| --- | --- | --- |
| GET | `/`、`/index.html` | 单页 |
| GET | `/api/status` | 状态 |
| POST | `/api/run` | 动作 |
"""

WEB = '''
def do_GET(self):
    if self.path in ("/", "/index.html"):
        pass
    elif self.path == "/api/status":
        pass
    elif self.path == "/api/run":
        pass
'''


class WebRouteTest(unittest.TestCase):
    def setUp(self):
        self.mod = __import__("audit.web_routes", fromlist=["x"])

    def run_against(self, doc: str, web: str):
        def read(path):
            return doc if path.endswith("DESIGN-WEB.md") else web

        with mock.patch.object(self.mod._fsutil, "read_text", side_effect=read):
            return self.mod.findings()

    def test_matching_lists_have_no_findings(self):
        self.assertEqual(self.run_against(DOC, WEB), [])

    def test_a_route_in_the_code_but_not_the_table_is_named(self):
        web = WEB.replace('elif self.path == "/api/run":', 'elif self.path == "/api/archives":')
        kinds = [f["kind"] for f in self.run_against(DOC, web)]
        self.assertEqual(kinds, ["DOC", "CODE"])
        details = " ".join(f["detail"] for f in self.run_against(DOC, web))
        self.assertIn("/api/archives", details)
        self.assertIn("/api/run", details)

    def test_a_table_row_without_a_handler_is_named(self):
        doc = DOC.replace("| POST | `/api/run` | 动作 |", "| POST | `/api/ghost` | 动作 |")
        details = " ".join(f["detail"] for f in self.run_against(doc, WEB))
        self.assertIn("/api/ghost", details)

    def test_the_two_index_paths_are_one_route(self):
        found = self.run_against(DOC, WEB)
        self.assertFalse([f for f in found if "/index.html" in f["detail"]])


if __name__ == "__main__":
    unittest.main()
