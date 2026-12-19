#!/usr/bin/env python3
"""The Web console: the page, the JSON API and the bind/shutdown path."""

from __future__ import annotations

import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http import server
from unittest import mock

import _fixture

TAGS = ("layer:app", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class WebConsoleTest(unittest.TestCase):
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

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def request(self, method: str, path: str, body: bytes | None = None):
        # the full suite runs many servers and subprocesses at once; a loopback
        # handshake that needs more than a moment is slow, not broken
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Content-Type": "application/json"} if body is not None else {}
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        payload = response.read()
        status = response.status
        conn.close()
        return status, payload

    def get(self, path: str):
        return self.request("GET", path)

    def post(self, path: str, body: bytes):
        return self.request("POST", path, body)

    def test_index_renders_actions_and_app_title(self):
        status, payload = self.get("/")
        html = payload.decode("utf-8")
        self.assertEqual(status, 200)
        self.assertIn("bookwright", html)
        self.assertIn("status", html)
        self.assertIn("sync-templates", html)
        self.assertIn("rebuild-book", html)
        self.assertIn("longform-review", html)

    def test_index_alias_serves_same_page(self):
        status, _payload = self.get("/index.html")
        self.assertEqual(status, 200)

    def test_status_endpoint_returns_json(self):
        _status, raw = self.get("/api/status")
        payload = json.loads(raw)
        self.assertIn("code", payload)
        self.assertIn("output", payload)

    def test_the_page_shows_the_session_usage_line(self):
        status, raw = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("本次启动 LLM", raw.decode("utf-8"))

    def test_usage_endpoint_returns_session_text_and_totals(self):
        totals = {
            "calls": 2,
            "prompt_tokens": 20,
            "completion_tokens": 10,
            "tokens": 30,
            "cost": 0.1,
            "currency": "CNY",
        }
        with (
            mock.patch.object(
                self.web._llm,
                "session_compact",
                return_value="本次启动：2 次调用 · 30 token · ≈ ¥0.1000",
            ),
            mock.patch.object(
                self.web._llm,
                "session_summary",
                return_value="本次启动：2 次调用，30 token（入 20 / 出 10） ≈ ¥0.1000",
            ),
            mock.patch.object(self.web._llm, "session_totals", return_value=totals),
        ):
            status, raw = self.get("/api/usage")
        payload = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertIn("2 次调用", payload["compact"])
        self.assertIn("入 20 / 出 10", payload["full"])
        self.assertEqual(payload["totals"], totals)

    def test_unknown_get_is_404(self):
        status, _payload = self.get("/nope")
        self.assertEqual(status, 404)

    def sibling_book(self, name: str) -> str:
        """A book next to this one: the library is the active book's parent."""
        parent = os.path.dirname(os.path.abspath(self.root))
        sibling = os.path.join(parent, f"{name}-{os.getpid()}")
        _fixture.build_book(sibling)
        self.addCleanup(shutil.rmtree, sibling, True)
        return sibling

    def test_the_book_list_offers_the_active_book_and_its_neighbours(self):
        sibling = self.sibling_book("second-book")
        status, raw = self.get("/api/books")
        payload = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(os.path.abspath(payload["current"]), os.path.abspath(self.root))
        offered = {os.path.abspath(book["root"]) for book in payload["books"]}
        self.assertIn(os.path.abspath(self.root), offered)
        self.assertIn(os.path.abspath(sibling), offered)

    def test_an_action_request_may_name_its_book(self):
        sibling = self.sibling_book("third-book")
        before = self.web._config.current().root
        _status, raw = self.post(
            "/api/run", json.dumps({"action": "status", "book": sibling}).encode()
        )
        self.assertEqual(json.loads(raw)["code"], 0)
        # the request selects a book for that run only; the console keeps its own
        self.assertEqual(self.web._config.current().root, before)

    def test_a_request_naming_a_directory_that_is_no_book_is_refused(self):
        empty = os.path.join(self.tmp.name, "no-book-here")
        os.makedirs(empty, exist_ok=True)
        status, raw = self.post(
            "/api/run", json.dumps({"action": "status", "book": empty}).encode()
        )
        self.assertEqual(status, 400)
        self.assertIn("book.toml", json.loads(raw)["output"])

    def test_the_page_names_the_book_it_serves(self):
        _status, raw = self.get("/")
        html = raw.decode("utf-8")
        self.assertIn("测试之书", html)
        self.assertIn("0.1", html)

    def retitle(self, root: str, title: str) -> None:
        """Give a fixture book a title of its own, so responses can be told apart."""
        path = os.path.join(root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        import re

        with open(path, "w", encoding="utf-8") as fh:
            fh.write(re.sub(r'title = "[^"]*"', f'title = "{title}"', text, count=1))

    def test_two_concurrent_requests_each_get_the_book_they_named(self):
        first = self.sibling_book("concurrent-a")
        second = self.sibling_book("concurrent-b")
        self.retitle(first, "甲书")
        self.retitle(second, "乙书")
        seen = {}

        def run(name: str, root: str) -> None:
            _status, raw = self.post(
                "/api/run", json.dumps({"action": "status", "book": root}).encode()
            )
            seen[name] = json.loads(raw)["output"]

        threads = [
            threading.Thread(target=run, args=("a", first)),
            threading.Thread(target=run, args=("b", second)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertIn("甲书", seen["a"])
        self.assertNotIn("乙书", seen["a"])
        self.assertIn("乙书", seen["b"])
        self.assertNotIn("甲书", seen["b"])

    def test_post_runs_action(self):
        _status, raw = self.post("/api/run", json.dumps({"action": "status"}).encode())
        payload = json.loads(raw)
        self.assertEqual(payload["code"], 0)

    def test_post_llm_ask_passes_prompt(self):
        _status, raw = self.post(
            "/api/run", json.dumps({"action": "llm-ask", "prompt": "你好"}).encode()
        )
        payload = json.loads(raw)
        self.assertIn(payload["code"], (0, 1, 2))

    def test_post_longform_review_reaches_the_shared_action(self):
        with mock.patch.object(
            self.web.actions, "run", return_value=(0, "LLM 长文审稿：1 章，0 发现，修复 0")
        ) as run:
            _status, raw = self.post("/api/run", json.dumps({"action": "longform-review"}).encode())
        payload = json.loads(raw)
        self.assertIn("LLM 长文审稿", payload["output"])
        self.assertEqual(run.call_args.args[0], "longform-review")

    def test_post_analyze_forwards_the_refresh_switch(self):
        with mock.patch.object(
            self.web.actions, "run", return_value=(0, "刷新 1 章 / 跳过 0 章（无标记块）")
        ) as run:
            _status, raw = self.post(
                "/api/run", json.dumps({"action": "analyze", "refresh": True}).encode()
            )
        self.assertIn("刷新", json.loads(raw)["output"])
        self.assertTrue(run.call_args.kwargs["refresh"])
        self.assertFalse(run.call_args.kwargs["force"])

    def test_post_sync_templates_forwards_the_force_switch(self):
        with mock.patch.object(self.web.actions, "run", return_value=(0, "synced")) as run:
            _status, raw = self.post(
                "/api/run",
                json.dumps({"action": "sync-templates", "force": True}).encode(),
            )
        self.assertIn("synced", json.loads(raw)["output"])
        self.assertTrue(run.call_args.kwargs["force"])

    def test_post_rebuild_book_forwards_the_force_switch(self):
        with mock.patch.object(self.web.actions, "run", return_value=(0, "rebuilt")) as run:
            _status, raw = self.post(
                "/api/run",
                json.dumps({"action": "rebuild-book", "force": True}).encode(),
            )
        self.assertIn("rebuilt", json.loads(raw)["output"])
        self.assertTrue(run.call_args.kwargs["force"])

    def test_an_action_that_raises_answers_with_a_code(self):
        def boom(*_args, **_kwargs):
            raise RuntimeError("no provider")

        with mock.patch.object(self.web.actions, "run", side_effect=boom):
            status, raw = self.post("/api/run", json.dumps({"action": "status"}).encode())
        payload = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(payload["code"], 1)
        self.assertIn("no provider", payload["output"])

    def test_post_invalid_json_is_400(self):
        status, _payload = self.post("/api/run", b"{not json")
        self.assertEqual(status, 400)

    def test_post_unknown_path_is_404(self):
        status, _payload = self.post("/api/other", b"{}")
        self.assertEqual(status, 404)

    def test_main_binds_and_exits_on_interrupt(self):
        buffer = io.StringIO()
        calls = []

        class FakeServer:
            def __init__(self, address, handler):
                calls.append(address)

            def serve_forever(self):
                raise KeyboardInterrupt

            def server_close(self):
                calls.append("closed")

        original = self.web.server.ThreadingHTTPServer
        self.web.server.ThreadingHTTPServer = FakeServer
        try:
            with redirect_stdout(buffer):
                code = self.web.main(["--port", "9999"])
        finally:
            self.web.server.ThreadingHTTPServer = original
        self.assertEqual(code, 0)
        self.assertEqual(calls[0], ("127.0.0.1", 9999))
        self.assertIn("bye", buffer.getvalue())

    def test_main_starts_and_logs_the_llm_session_on_shutdown(self):
        class FakeServer:
            def __init__(self, address, handler):
                pass

            def serve_forever(self):
                raise KeyboardInterrupt

            def server_close(self):
                pass

        original = self.web.server.ThreadingHTTPServer
        self.web.server.ThreadingHTTPServer = FakeServer
        try:
            with (
                redirect_stdout(io.StringIO()),
                mock.patch.object(self.web._llm, "session_start") as start,
                mock.patch.object(self.web._llm, "log_session_usage") as logged,
            ):
                code = self.web.main(["--port", "9999"])
        finally:
            self.web.server.ThreadingHTTPServer = original
        self.assertEqual(code, 0)
        start.assert_called_once()
        logged.assert_called_once()


class SnapshotRoutesTest(unittest.TestCase):
    """The snapshot routes only parse and answer; the service supplies every word.

    The replies are pinned here as `actions.run`'s return values, because that is the
    boundary: what the page gets is the service's sentence, unchanged, plus the status
    the page keys its overwrite/restore question on.
    """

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

    def post(self, path: str, payload: dict):
        return self.request("POST", path, json.dumps(payload).encode())

    def test_the_listing_is_what_the_service_says(self):
        one = {
            "label": "2026-06-15-a",
            "kind": "pair",
            "companions": ["x"],
            "holds": "manuscript",
            "batch_agrees": True,
            "files": 2,
            "bytes": 30,
        }
        with mock.patch.object(self.web.snapshots, "list_snapshots", return_value=[one]):
            status, raw = self.request("GET", "/api/snapshots")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["snapshots"], [one])

    def test_the_trash_listing_is_what_the_service_says(self):
        one = {
            "entry": "a-20260101-010101",
            "name": "a",
            "label": "a",
            "deleted_at": "2026-01-01T01:01:01",
            "files": 1,
            "bytes": 9,
        }
        with mock.patch.object(self.web.snapshots, "list_trash", return_value=[one]):
            status, raw = self.request("GET", "/api/snapshots/trash")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["trash"], [one])

    def test_each_kind_reaches_its_own_action_with_both_switches(self):
        cases = {
            "manuscript": "snapshot-manuscript",
            "artifacts": "snapshot-artifacts",
            "pair": "snapshot-pair",
        }
        for kind, action in cases.items():
            with mock.patch.object(self.web.actions, "run", return_value=(0, "已建立")) as run:
                status, raw = self.post(
                    "/api/snapshots", {"kind": kind, "label": "L", "force": True, "suffix": False}
                )
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(raw)["output"], "已建立")
            self.assertEqual(run.call_args.args[0], action)
            self.assertEqual(run.call_args.kwargs["label"], "L")
            self.assertTrue(run.call_args.kwargs["force"])
            self.assertFalse(run.call_args.kwargs["suffix"])

    def test_an_unknown_kind_is_400_and_runs_nothing(self):
        with mock.patch.object(self.web.actions, "run") as run:
            status, _raw = self.post("/api/snapshots", {"kind": "everything"})
        self.assertEqual(status, 400)
        run.assert_not_called()

    def test_a_refusal_answers_409_so_the_page_can_offer_the_overwrite(self):
        with mock.patch.object(
            self.web.actions, "run", return_value=(2, "快照 L 已经存在；同名不覆盖")
        ):
            status, raw = self.post("/api/snapshots", {"kind": "artifacts", "label": "L"})
        self.assertEqual(status, 409)
        self.assertIn("已经存在", json.loads(raw)["output"])

    def test_delete_and_restore_and_empty_reach_their_actions(self):
        for path, payload, action in (
            ("/api/snapshots/delete", {"label": "a"}, "snapshot-delete"),
            ("/api/snapshots/restore", {"label": "a", "force": True}, "snapshot-restore"),
            ("/api/snapshots/empty-trash", {}, "snapshot-empty-trash"),
        ):
            with mock.patch.object(self.web.actions, "run", return_value=(0, "好")) as run:
                status, _raw = self.post(path, payload)
            self.assertEqual(status, 200)
            self.assertEqual(run.call_args.args[0], action)

    def test_the_archive_listing_and_its_trash_are_what_the_service_says(self):
        one = {
            "date": "2026-12-01",
            "kinds": ["dist"],
            "files": 2,
            "bytes": 20,
            "retention_days": 45,
        }
        gone = {
            "entry": "2026-12-01-20261202-101010",
            "date": "2026-12-01",
            "files": 2,
            "bytes": 20,
        }
        with mock.patch.object(self.web.archives, "list_archives", return_value=[one]):
            status, raw = self.request("GET", "/api/archives")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["archives"], [one])
        with mock.patch.object(self.web.archives, "trash", return_value=[gone]):
            status, raw = self.request("GET", "/api/archives/trash")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["trash"], [gone])

    def test_a_payload_that_does_not_parse_runs_no_archive_verb(self):
        with mock.patch.object(self.web.actions, "run") as run:
            status, _raw = self.request("POST", "/api/archives/restore", b"{not json")
        self.assertEqual(status, 400)
        run.assert_not_called()

    def test_an_archive_payload_that_is_not_an_object_runs_no_verb(self):
        for path in ("/api/archives/delete", "/api/archives/restore"):
            with self.subTest(path=path):
                with mock.patch.object(self.web.actions, "run") as run:
                    status, _raw = self.request("POST", path, b"[1, 2]")
                self.assertEqual(status, 400)
                run.assert_not_called()

    def test_the_three_archive_verbs_reach_their_actions(self):
        for path, payload, action, key in (
            ("/api/archives/delete", {"date": "2026-12-01"}, "archive-delete", "date"),
            (
                "/api/archives/restore",
                {"date": "2026-12-01-20261202-101010"},
                "archive-restore",
                "date",
            ),
            ("/api/archives/empty-trash", {}, "archive-empty-trash", None),
        ):
            with mock.patch.object(self.web.actions, "run", return_value=(0, "好")) as run:
                status, raw = self.post(path, payload)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(raw)["output"], "好")
            self.assertEqual(run.call_args.args[0], action)
            if key:
                self.assertEqual(run.call_args.kwargs[key], payload[key])
            else:
                self.assertEqual(run.call_args.kwargs, {})

    def test_a_comparison_answers_with_the_report_and_the_file_it_landed_in(self):
        detail = {
            "label": "june",
            "sides": ("manuscript",),
            "code": 0,
            "text": "报告正文\n",
            "report": "/reports/compare-june.md",
        }
        with mock.patch.object(
            self.web.actions, "snapshot_compare_detail", return_value=detail
        ) as compare:
            status, raw = self.post("/api/snapshots/compare", {"label": "june"})
        body = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(body["output"], "报告正文\n")
        self.assertEqual(body["report"], "/reports/compare-june.md")
        self.assertEqual(compare.call_args.args[0], "june")

    def test_a_refused_comparison_is_409_with_the_services_sentence(self):
        detail = {
            "label": "x",
            "sides": (),
            "code": 2,
            "text": "error: 这份快照的产物侧没有可比的读数\n",
            "report": "",
        }
        with mock.patch.object(self.web.actions, "snapshot_compare_detail", return_value=detail):
            status, raw = self.post("/api/snapshots/compare", {"label": "x"})
        self.assertEqual(status, 409)
        self.assertIn("没有可比的读数", json.loads(raw)["output"])

    def test_every_snapshot_route_refuses_a_body_that_is_not_an_object(self):
        for path in (
            "/api/snapshots",
            "/api/snapshots/delete",
            "/api/snapshots/restore",
            "/api/snapshots/compare",
        ):
            with self.subTest(path=path):
                with mock.patch.object(self.web.actions, "run") as run:
                    status, raw = self.request("POST", path, json.dumps([1, 2]).encode())
                self.assertEqual(status, 400)
                self.assertIn("JSON object", json.loads(raw)["output"])
                run.assert_not_called()

    def test_a_snapshot_route_refuses_a_body_that_is_not_json(self):
        for path in ("/api/snapshots/delete", "/api/snapshots/restore", "/api/snapshots/compare"):
            with self.subTest(path=path):
                status, raw = self.request("POST", path, b"{not json")
                self.assertEqual(status, 400)
                self.assertIn("invalid JSON", json.loads(raw)["output"])

    def test_a_failing_comparison_answers_500_without_pretending_it_ran(self):
        with mock.patch.object(
            self.web.actions, "snapshot_compare_detail", side_effect=RuntimeError("broken")
        ):
            status, raw = self.post("/api/snapshots/compare", {"label": "june"})
        self.assertEqual(status, 500)
        self.assertEqual(json.loads(raw)["code"], 1)
        self.assertEqual(json.loads(raw)["report"], "")
        self.assertIn("broken", json.loads(raw)["output"])

    def test_a_failing_snapshot_action_answers_500(self):
        with mock.patch.object(self.web.actions, "run", side_effect=RuntimeError("broken")):
            status, raw = self.post("/api/snapshots/delete", {"label": "june"})
        self.assertEqual(status, 500)
        self.assertIn("broken", json.loads(raw)["output"])

    def test_a_malformed_body_creates_nothing(self):
        with mock.patch.object(self.web.actions, "run") as run:
            status, _raw = self.request("POST", "/api/snapshots", b"{not json")
        self.assertEqual(status, 400)
        run.assert_not_called()


class WebScriptGuardTest(unittest.TestCase):
    """`web.py` run as a script: `--help` leaves before a port is bound."""

    def test_help_prints_the_bind_options_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixture.build_book(tmp)
            code, out = _fixture.run_inproc(root, "web.py", "--help")
        self.assertEqual(code, 0)
        self.assertIn("--port", out)
        self.assertIn("book root to serve", out)


class UnreadableBookChoiceTest(unittest.TestCase):
    """A neighbour directory that cannot be configured is still offered."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.web = _fixture.load_module(self.root, "web")

    def test_a_candidate_without_a_readable_config_is_listed_empty(self):
        error = self.web._config.ConfigError
        with (
            mock.patch.object(
                self.web._config, "candidate_books", return_value=["/elsewhere/broken"]
            ),
            mock.patch.object(self.web._config, "Config", side_effect=error("bad")),
        ):
            payload = self.web.book_choices()
        self.assertEqual([book["root"] for book in payload["books"]], ["/elsewhere/broken"])
        self.assertEqual(payload["books"][0]["title"], "")

    def test_web_remembers_the_chosen_book(self):
        with mock.patch("core.book_choice.remember") as remember:
            self.web._remember_choice("/tmp/book")
            self.web._remember_choice("")
        remember.assert_called_once_with("/tmp/book")


if __name__ == "__main__":
    unittest.main()
