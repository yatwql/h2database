#!/usr/bin/env python3
"""Forward-reference signpost insertion."""

from __future__ import annotations

import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

from lib import _prereq  # noqa: E402


class SignpostTest(unittest.TestCase):
    def test_forward_names_get_the_owning_chapter_and_fences_stay_verbatim(self):
        owners = {"Widget": [3], "Gadget": [4], "Hero": [1]}
        text = "\n".join(
            [
                "# 第1章 测试章节",
                "",
                "这里提到 `Widget` 与 `Gadget`，正文保持原样。",
                "",
                "- 列表提到 `Widget`。",
                "",
                "```text",
                "`Widget` 在围栏里不插入",
                "```",
            ]
        )
        out = _prereq.signpost_text(text, 1, owners)
        self.assertIn("`Widget`（第3章）", out)
        self.assertIn("`Gadget`（第4章）", out)
        self.assertIn("`Widget` 在围栏里不插入", out)
        self.assertNotIn("`Hero`（", out)
        self.assertEqual(_prereq.signpost_text(out, 1, owners), out)

    def test_existing_signpost_is_left_alone(self):
        owners = {"Widget": [3]}
        text = "第3章已经介绍 `Widget`，这里再引用一次。"
        self.assertEqual(_prereq.signpost_text(text, 1, owners), text)


if __name__ == "__main__":
    unittest.main()
