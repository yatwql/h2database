#!/usr/bin/env python3
"""The Web console's dedicated content-report route and page control."""

from __future__ import annotations

import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from http import server
from unittest import mock

import _fixture

TAGS = ("layer:app", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class ContentReportRouteTest(unittest.TestCase):
    """The report route runs the shared action and returns its whole Markdown text."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = _fixture.build_book(cls.tmp.name)
        cls.web = _fixture.load_module(cls.root, "web")
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), cls.web.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        cls.tmp.cleanup()

    def request(self, method: str, path: str, body: bytes | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Content-Type": "application/json"} if body is not None else {}
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        payload, status = response.read(), response.status
        conn.close()
        return status, payload

    def post(self, path: str, payload):
        return self.request("POST", path, json.dumps(payload).encode())

    def test_page_offers_a_dedicated_content_report_button_and_output(self):
        status, raw = self.request("GET", "/")
        html = raw.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("contentReport()", html)
        self.assertIn("/api/reports/content", html)
        self.assertIn('id="report-out"', html)
        self.assertIn("生成内容报告", html)

    def test_content_report_route_runs_the_action_and_returns_full_output(self):
        report = "# 内容报告\n\n| 维度 | 读数 |\n| --- | --- |\n| 手稿 | 2 章 |\n"
        with mock.patch.object(self.web.actions, "run", return_value=(0, report)) as run:
            status, raw = self.post("/api/reports/content", {"book": self.root, "edition": "main"})
        body = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(body, {"code": 0, "output": report})
        self.assertEqual(run.call_args.args[0], "content-report")
        self.assertEqual(run.call_args.kwargs["book"], self.root)
        self.assertEqual(run.call_args.kwargs["edition"], "main")

    def test_the_report_runs_under_the_action_lock(self):
        class RecordingLock:
            def __init__(self):
                self.entered = 0
                self.exited = 0

            def __enter__(self):
                self.entered += 1

            def __exit__(self, *_exc):
                self.exited += 1

        lock = RecordingLock()
        with (
            mock.patch.object(self.web, "ACTION_LOCK", lock),
            mock.patch.object(self.web.actions, "run", return_value=(0, "报告正文")),
        ):
            status, _raw = self.post("/api/reports/content", {})
        self.assertEqual(status, 200)
        self.assertEqual(lock.entered, 1)
        self.assertEqual(lock.exited, 1)

    def test_a_failing_content_report_answers_500_with_the_error(self):
        with mock.patch.object(self.web.actions, "run", side_effect=RuntimeError("report broke")):
            status, raw = self.post("/api/reports/content", {})
        body = json.loads(raw)
        self.assertEqual(status, 500)
        self.assertEqual(body["code"], 1)
        self.assertIn("report broke", body["output"])

    def test_a_body_that_is_not_a_json_object_is_refused_without_running(self):
        with mock.patch.object(self.web.actions, "run") as run:
            status, raw = self.post("/api/reports/content", [1, 2])
        self.assertEqual(status, 400)
        self.assertIn("JSON object", json.loads(raw)["output"])
        run.assert_not_called()

    def test_a_body_that_is_not_json_is_refused_without_running(self):
        with mock.patch.object(self.web.actions, "run") as run:
            status, raw = self.request("POST", "/api/reports/content", b"{not json")
        self.assertEqual(status, 400)
        self.assertIn("invalid JSON", json.loads(raw)["output"])
        run.assert_not_called()

    def test_content_report_request_for_a_directory_that_is_no_book_is_refused(self):
        empty = os.path.join(self.tmp.name, "no-book-here")
        os.makedirs(empty, exist_ok=True)
        with mock.patch.object(self.web.actions, "run") as run:
            status, raw = self.post("/api/reports/content", {"book": empty})
        self.assertEqual(status, 400)
        self.assertIn("book.toml", json.loads(raw)["output"])
        run.assert_not_called()

    def test_a_nonzero_report_exit_code_is_returned_with_its_output(self):
        with mock.patch.object(self.web.actions, "run", return_value=(1, "error: no report\n")):
            status, raw = self.post("/api/reports/content", {})
        body = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(body, {"code": 1, "output": "error: no report\n"})


if __name__ == "__main__":
    unittest.main()
