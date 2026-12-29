#!/usr/bin/env python3
"""LLM providers offline: key resolution, mock provider and the Messages API."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import _fixture
import _netguard

TAGS = ("layer:lib", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class OfflineProviderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.llm = _fixture.load_module(self.root, "_llm")

    def provider_patch(self, provider: str):
        """Patch the provider table so every scenario uses a network provider."""
        config = self.llm.providers()
        config["providers"] = {
            provider: {
                "kind": "openai-compatible",
                "base_url": f"https://{provider}.invalid/v1",
                "api_key_env": f"{provider.upper()}_API_KEY",
                "models": [f"{provider}-test"],
            }
        }
        config["default_provider"] = provider
        routing = config.setdefault("routing", {}).setdefault("scenario", {})
        for name, value in list(routing.items()):
            if isinstance(value, dict):
                value["provider"] = provider
            else:
                routing[name] = {"provider": provider}
        return mock.patch.object(self.llm, "providers", return_value=config)

    def test_real_provider_without_key_is_refused(self):
        patch = self.provider_patch("demo")
        patch.start()
        self.addCleanup(patch.stop)
        with mock.patch.dict(os.environ, {"BOOK_LLM_OFFLINE": "0"}):
            with self.assertRaises(self.llm.LLMError):
                self.llm.complete("hi")

    def test_real_provider_never_reaches_the_network(self):
        patch = self.provider_patch("demo")
        patch.start()
        self.addCleanup(patch.stop)
        os.environ["DEMO_API_KEY"] = "test-key-not-real"
        self.addCleanup(os.environ.pop, "DEMO_API_KEY", None)
        with mock.patch.dict(os.environ, {"BOOK_LLM_OFFLINE": "0"}):
            with self.assertRaises(_netguard.BlockedNetwork):
                self.llm.complete("hi")

    def test_offline_environment_refuses_network_provider_before_transport(self):
        patch = self.provider_patch("demo")
        patch.start()
        self.addCleanup(patch.stop)
        os.environ["DEMO_API_KEY"] = "test-key-not-real"
        self.addCleanup(os.environ.pop, "DEMO_API_KEY", None)
        with (
            mock.patch.dict(os.environ, {"BOOK_LLM_OFFLINE": "1"}),
            mock.patch.object(
                self.llm, "_post_json", side_effect=AssertionError("transport called")
            ) as sender,
        ):
            with self.assertRaises(self.llm.LLMError) as caught:
                self.llm.complete("hi")
        self.assertIn("BOOK_LLM_OFFLINE", str(caught.exception))
        sender.assert_not_called()

    def test_transport_is_mocked_and_parsed(self):
        patch = self.provider_patch("demo")
        patch.start()
        self.addCleanup(patch.stop)
        os.environ["DEMO_API_KEY"] = "test-key-not-real"
        self.addCleanup(os.environ.pop, "DEMO_API_KEY", None)
        reply = {"choices": [{"message": {"content": "离线回答"}}]}
        with (
            mock.patch.dict(os.environ, {"BOOK_LLM_OFFLINE": "0"}),
            mock.patch.object(self.llm, "_post_json", return_value=reply) as sender,
        ):
            text = self.llm.complete("hi")
        self.assertEqual(text, "离线回答")
        self.assertEqual(sender.call_count, 1)

    def test_key_file_is_used_when_env_is_absent(self):
        patch = self.provider_patch("demo")
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("DEMO_API_KEY", None)
        key_path = os.path.join(self.root, "data", "config", "llm_key.json")
        os.makedirs(os.path.dirname(key_path), exist_ok=True)
        with open(key_path, "w", encoding="utf-8") as fh:
            fh.write('{"keys": {"demo": "sk-from-file"}}')
        self.assertEqual(self.llm._api_key("demo", {"api_key_env": "DEMO_API_KEY"}), "sk-from-file")

    def test_environment_wins_over_the_key_file(self):
        key_path = os.path.join(self.root, "data", "config", "llm_key.json")
        os.makedirs(os.path.dirname(key_path), exist_ok=True)
        with open(key_path, "w", encoding="utf-8") as fh:
            fh.write('{"keys": {"demo": "sk-from-file"}}')
        os.environ["DEMO_API_KEY"] = "sk-from-env"
        self.addCleanup(os.environ.pop, "DEMO_API_KEY", None)
        self.assertEqual(self.llm._api_key("demo", {"api_key_env": "DEMO_API_KEY"}), "sk-from-env")

    def test_mock_provider_never_opens_a_socket(self):
        with mock.patch("socket.socket.connect", side_effect=AssertionError("socket opened")):
            self.assertTrue(self.llm.complete("hi"))

    def test_replay_provider_returns_scripted_response_without_network(self):
        fixture = os.path.join(self.root, "data", "replay.json")
        with open(fixture, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "responses": [
                        {
                            "scenario": "chapter-draft",
                            "match": "关键流程",
                            "response": "离线回放回答。",
                        }
                    ]
                },
                fh,
            )
        config = self.llm.providers()
        config["providers"] = {
            "replay": {"kind": "replay", "replay_file": fixture, "models": ["replay"]}
        }
        config["default_provider"] = "replay"
        routing = config.setdefault("routing", {}).setdefault("scenario", {})
        for name, value in list(routing.items()):
            if isinstance(value, dict):
                value["provider"] = "replay"
            else:
                routing[name] = {"provider": "replay"}
        with (
            mock.patch.object(self.llm, "providers", return_value=config),
            mock.patch("socket.socket.connect", side_effect=AssertionError("socket opened")),
        ):
            self.assertEqual(self.llm.complete("关键流程说明"), "离线回放回答。")
            with self.assertRaises(self.llm.LLMError):
                self.llm.complete("没有匹配的提示词")

    def test_environment_replay_override_uses_fixture_without_network(self):
        fixture = os.path.join(self.root, "data", "replay.json")
        with open(fixture, "w", encoding="utf-8") as fh:
            json.dump({"responses": [{"match": "hi", "response": "环境回放回答。"}]}, fh)
        with (
            mock.patch.dict(os.environ, {"BOOKWRIGHT_LLM_REPLAY": fixture}),
            mock.patch("socket.socket.connect", side_effect=AssertionError("socket opened")),
        ):
            self.assertEqual(self.llm.complete("hi"), "环境回放回答。")


class ReplaySimulatorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = os.path.join(self.tmp.name, "books", "demo")
        os.makedirs(self.book)
        self.fixture = os.path.join(self.tmp.name, "replay.json")
        self.out = os.path.join(self.tmp.name, "report.json")

    def test_empty_corpus_is_refused_before_running(self):
        from audit import llm_replay_sim

        with open(self.fixture, "w", encoding="utf-8") as fh:
            json.dump({"responses": []}, fh)
        with self.assertRaises(SystemExit) as ctx:
            llm_replay_sim.main(["--book", self.book, "--replay", self.fixture, "--out", self.out])
        self.assertIn("replay corpus is empty", str(ctx.exception))

    def test_success_path_requires_replayed_calls_and_rejects_zero_rows(self):
        from audit import llm_replay_sim

        with open(self.fixture, "w", encoding="utf-8") as fh:
            json.dump({"responses": [{"match": "x", "response": "y"}]}, fh)
        seen: list[dict] = []

        def fake_call(cmd, env):
            seen.append({"cmd": cmd, "env": env})
            out = cmd[cmd.index("--out") + 1]
            with open(out, "w", encoding="utf-8") as fh:
                json.dump({"metrics": {"llm": {"rows": 1, "rejected": 0}}}, fh)
            return 0

        with mock.patch.object(llm_replay_sim.subprocess, "call", side_effect=fake_call):
            code = llm_replay_sim.main(
                ["--book", self.book, "--replay", self.fixture, "--out", self.out]
            )
        self.assertEqual(code, 0)
        self.assertEqual(seen[0]["env"]["BOOKWRIGHT_LLM_REPLAY"], self.fixture)
        self.assertIn("/books/demo", seen[0]["cmd"][seen[0]["cmd"].index("--book") + 1])

        def zero_call(cmd, env):
            out = cmd[cmd.index("--out") + 1]
            with open(out, "w", encoding="utf-8") as fh:
                json.dump({"metrics": {"llm": {"rows": 0, "rejected": 0}}}, fh)
            return 0

        with mock.patch.object(llm_replay_sim.subprocess, "call", side_effect=zero_call):
            self.assertEqual(
                llm_replay_sim.main(
                    ["--book", self.book, "--replay", self.fixture, "--out", self.out]
                ),
                1,
            )


class AnthropicTransportTest(unittest.TestCase):
    """The Anthropic-compatible chain: no sockets, payload and auth verified."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.llm = _fixture.load_module(self.root, "_llm")
        key_path = os.path.join(self.root, "data", "config", "llm_key.json")
        os.makedirs(os.path.dirname(key_path), exist_ok=True)
        with open(key_path, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "providers": {
                        "demo-anthropic": {
                            "api_key": "sk-test",
                            "model": "demo-model",
                            "endpoint": "https://api.example.invalid/anthropic/v1/messages",
                        }
                    }
                },
                fh,
            )
        config = self.llm.providers()
        config["providers"] = {
            "demo-anthropic": {
                "kind": "anthropic",
                "base_url": "https://api.example.invalid/anthropic",
                "credentials_ref": "demo-anthropic",
                "api_key_env": "DEMO_ANTHROPIC_API_KEY",
                "models": ["demo-model"],
            }
        }
        config["default_provider"] = "demo-anthropic"
        for scenario in config.setdefault("routing", {}).setdefault("scenario", {}).values():
            if isinstance(scenario, dict):
                scenario["provider"] = "demo-anthropic"
        patch = mock.patch.object(self.llm, "providers", return_value=config)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("DEMO_ANTHROPIC_API_KEY", None)

    def fake_connection(self, status: int = 200, body: bytes = b"{}"):
        calls = {}

        class Response:
            def read(self):
                return body

        class Connection:
            def __init__(self, host, port, timeout=None):
                self.host = host
                self.port = port
                self.timeout = timeout
                calls["host"] = host

            def request(self, method, path, body=None, headers=None):
                calls["method"] = method
                calls["path"] = path
                calls["headers"] = dict(headers or {})
                calls["payload"] = json.loads(body or b"{}")

            def getresponse(self):
                return Response()

            def close(self):
                return None

        return Connection, calls

    def test_messages_request_shape_and_headers(self):
        connection, calls = self.fake_connection(
            body=json.dumps({"content": [{"type": "text", "text": "回答"}]}).encode()
        )
        with (
            mock.patch.dict(os.environ, {"BOOK_LLM_OFFLINE": "0"}),
            mock.patch.object(self.llm.http.client, "HTTPSConnection", connection),
        ):
            text = self.llm.complete("你好")
        self.assertEqual(text, "回答")
        self.assertTrue(calls["path"].endswith("/v1/messages"))
        self.assertEqual(calls["headers"]["x-api-key"], "sk-test")
        self.assertIn("anthropic-version", calls["headers"])
        self.assertEqual(calls["payload"]["model"], "demo-model")
        self.assertEqual(calls["payload"]["messages"][0]["content"], "你好")

    def test_missing_text_is_an_error(self):
        connection, _calls = self.fake_connection(body=b'{"content": []}')
        with (
            mock.patch.dict(os.environ, {"BOOK_LLM_OFFLINE": "0"}),
            mock.patch.object(self.llm.http.client, "HTTPSConnection", connection),
            self.assertRaises(self.llm.LLMError),
        ):
            self.llm.complete("hi")

    def test_provider_headers_expand_the_session_placeholder(self):
        os.environ["SESSION_HEADER_KEY"] = "k"
        self.addCleanup(os.environ.pop, "SESSION_HEADER_KEY", None)
        spec = {
            "kind": "anthropic",
            "base_url": "https://api.example.invalid/anthropic",
            "api_key_env": "SESSION_HEADER_KEY",
            "headers": {"x-session-id": "{session_id}"},
        }
        connection, calls = self.fake_connection(
            body=json.dumps({"content": [{"type": "text", "text": "ok"}]}).encode()
        )
        with mock.patch.object(self.llm.http.client, "HTTPSConnection", connection):
            self.llm._complete_anthropic("你好", "session-provider", spec, {}, "m")
            first = calls["headers"]["x-session-id"]
        with mock.patch.object(self.llm.http.client, "HTTPSConnection", connection):
            self.llm._complete_anthropic("你好", "session-provider", spec, {}, "m")
            second = calls["headers"]["x-session-id"]
        self.assertTrue(first)
        self.assertEqual(first, second)
        self.assertEqual(calls["headers"]["x-api-key"], "k")

    def test_error_envelope_is_recorded_at_zero_cost_without_touching_today(self):
        os.environ["SESSION_HEADER_KEY"] = "k"
        self.addCleanup(os.environ.pop, "SESSION_HEADER_KEY", None)
        spec = {
            "kind": "anthropic",
            "base_url": "https://api.example.invalid/anthropic",
            "api_key_env": "SESSION_HEADER_KEY",
        }
        body = {
            "type": "error",
            "error": {"type": "MissingSessionID", "message": "missing header"},
        }
        before = self.llm.take_totals()
        with mock.patch.object(self.llm, "_post_json", return_value=body):
            with self.assertRaises(self.llm.LLMError) as caught:
                self.llm._complete_anthropic(
                    "很长的提示词" * 100, "envelope-provider", spec, {"max_tokens": 8000}, "m"
                )
        self.assertIn("MissingSessionID", str(caught.exception))
        with open(self.llm.usage_log(), encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        row = rows[-1]
        self.assertEqual(row["prompt_tokens"], 0)
        self.assertEqual(row["completion_tokens"], 0)
        self.assertEqual(row["cost"], 0.0)
        self.assertEqual(row["cost_display"], 0.0)
        self.assertFalse(row["ok"])
        self.assertFalse(row["billed"])
        self.assertIn("MissingSessionID", row["error"])
        self.assertEqual(self.llm.today_cost(), 0.0)
        delta = self.llm.since(before)
        self.assertEqual(delta["prompt_tokens"], 0)
        self.assertEqual(delta["completion_tokens"], 0)
        self.assertEqual(delta["cost"], 0.0)

    def test_provider_without_thinking_support_sends_disabled(self):
        os.environ["NO_THINKING_KEY"] = "k"
        self.addCleanup(os.environ.pop, "NO_THINKING_KEY", None)
        spec = {
            "kind": "anthropic",
            "base_url": "https://api.example.invalid/anthropic",
            "api_key_env": "NO_THINKING_KEY",
            "supports_thinking": False,
        }
        seen: list[dict] = []

        def post(_url, payload, *_args, **_kwargs):
            seen.append(payload)
            return {"content": [{"type": "text", "text": "ok"}], "usage": {}}

        with mock.patch.object(self.llm, "_post_json", side_effect=post):
            self.llm._complete_anthropic(
                "提示", "plain-provider", spec, {"thinking": "high", "max_tokens": 8000}, "m"
            )
        self.assertEqual(seen[0]["thinking"], {"type": "disabled"})

    def test_thinking_only_reply_retries_disabled_and_is_remembered(self):
        os.environ["RETRY_THINKING_KEY"] = "k"
        self.addCleanup(os.environ.pop, "RETRY_THINKING_KEY", None)
        spec = {
            "kind": "anthropic",
            "base_url": "https://api.example.invalid/anthropic",
            "api_key_env": "RETRY_THINKING_KEY",
        }
        replies = iter(
            [
                {
                    "content": [{"type": "thinking", "thinking": "..."}],
                    "stop_reason": "max_tokens",
                    "usage": {"input_tokens": 11, "output_tokens": 8000},
                },
                {
                    "content": [{"type": "text", "text": "回答"}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 11, "output_tokens": 5},
                },
            ]
        )
        seen: list[dict] = []

        def post(_url, payload, *_args, **_kwargs):
            seen.append(payload)
            return next(replies)

        with mock.patch.object(self.llm, "_post_json", side_effect=post):
            text = self.llm._complete_anthropic(
                "提示",
                "retry-provider",
                spec,
                {"thinking": "high", "max_tokens": 8000},
                "retry-model",
            )
        self.assertEqual(text, "回答")
        self.assertEqual(seen[0]["thinking"]["type"], "enabled")
        self.assertEqual(seen[1]["thinking"], {"type": "disabled"})
        followup: list[dict] = []

        def also(_url, payload, *_args, **_kwargs):
            followup.append(payload)
            return {"content": [{"type": "text", "text": "再次回答"}], "usage": {}}

        with mock.patch.object(self.llm, "_post_json", side_effect=also):
            self.llm._complete_anthropic(
                "提示",
                "retry-provider",
                spec,
                {"thinking": "high", "max_tokens": 8000},
                "retry-model",
            )
        self.assertEqual(followup[0]["thinking"], {"type": "disabled"})

    def test_missing_key_names_both_sources(self):
        os.remove(os.path.join(self.root, "data", "config", "llm_key.json"))
        with mock.patch.dict(os.environ, {"BOOK_LLM_OFFLINE": "0"}):
            with self.assertRaises(self.llm.LLMError) as ctx:
                self.llm.complete("hi")
        message = str(ctx.exception)
        self.assertIn("all providers failed", message)
        self.assertIn("llm_key.json", message)

    def test_status_reports_configured_providers_without_secrets(self):
        status = self.llm.status()
        self.assertIn("demo-anthropic", status["keys_configured"])
        self.assertNotIn("sk-test", json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
