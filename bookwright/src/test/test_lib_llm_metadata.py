#!/usr/bin/env python3
"""LLM usage rows carry diagnostic metadata for failure characterization."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class LlmMetadataTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.llm = _fixture.load_module(self.root, "_llm")

    def test_anthropic_response_records_stop_reason_bytes_and_content_types(self) -> None:
        spec = {
            "kind": "anthropic",
            "base_url": "https://a.invalid",
            "api_key_env": "ANTHROPIC_KEY",
        }
        os.environ["ANTHROPIC_KEY"] = "k"
        self.addCleanup(os.environ.pop, "ANTHROPIC_KEY", None)
        body = {
            "content": [
                {"type": "thinking", "thinking": "..."},
                {"type": "text", "text": "短文本"},
            ],
            "stop_reason": "max_tokens",
            "usage": {"input_tokens": 11, "output_tokens": 2046},
        }
        with mock.patch.object(self.llm, "_post_json", return_value=body):
            text = self.llm._complete_anthropic(
                "提示", "primary", spec, {"max_tokens": 4096}, "m"
            )
        self.assertEqual(text, "短文本")
        with open(self.llm.usage_log(), encoding="utf-8") as fh:
            row = json.loads(fh.read().splitlines()[-1])
        self.assertEqual(row["stop_reason"], "max_tokens")
        self.assertEqual(row["response_bytes"], len("短文本".encode()))
        self.assertEqual(row["content_types"], ["text", "thinking"])


if __name__ == "__main__":
    unittest.main()
