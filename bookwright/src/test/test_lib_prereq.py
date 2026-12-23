#!/usr/bin/env python3
"""Forward-reference signpost insertion."""

from __future__ import annotations

import unittest
from unittest import mock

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

    def test_member_references_after_de_or_dot_are_not_tagged_as_foreign_type(self):
        owners = {"page": [5], "Cursor": [4], "Widget": [3]}
        text = "落点为 `DB` 的 `page`。另及 `Bucket` 的 `Cursor`；并提及 `Widget`。"
        out = _prereq.signpost_text(text, 1, owners)
        self.assertIn("`DB` 的 `page`。", out)
        self.assertNotIn("`page`（第5章）", out)
        self.assertNotIn("`Cursor`（第4章）", out)
        self.assertIn("`Widget`（第3章）", out)

    def test_existing_signpost_is_left_alone(self):
        owners = {"Widget": [3]}
        text = "第3章已经介绍 `Widget`，这里再引用一次。"
        self.assertEqual(_prereq.signpost_text(text, 1, owners), text)

    def test_a_unit_name_that_collides_with_a_package_name_is_not_signposted(self):
        inventory = {
            "packages": {
                "manuscript": {"classes": [{"name": "audit"}, {"name": "WidgetEngine"}]},
                "audit": {"classes": [{"name": "EvidenceIndex"}]},
            }
        }
        mapping = {"ch1.md": ["manuscript"], "ch2.md": ["audit"]}
        numbering = {"ch1.md": [1], "ch2.md": [2]}
        with (
            mock.patch.object(_prereq, "inventory", return_value=inventory),
            mock.patch.object(_prereq._config, "chapter_packages", return_value=mapping),
            mock.patch.object(_prereq._config, "chapter_numbering", return_value=numbering),
        ):
            owners = _prereq.owner_map()
        self.assertNotIn("audit", owners)
        self.assertEqual(owners["WidgetEngine"], [1])
        self.assertEqual(owners["EvidenceIndex"], [2])

    def test_a_unit_owned_by_two_chapters_records_both_owners(self):
        inventory = {
            "packages": {
                "one": {"classes": [{"name": "SharedType"}]},
                "two": {"classes": [{"name": "SharedType"}]},
            }
        }
        mapping = {"ch1.md": ["one"], "ch2.md": ["two"]}
        numbering = {"ch1.md": [1], "ch2.md": [2]}
        with (
            mock.patch.object(_prereq, "inventory", return_value=inventory),
            mock.patch.object(_prereq._config, "chapter_packages", return_value=mapping),
            mock.patch.object(_prereq._config, "chapter_numbering", return_value=numbering),
        ):
            owners = _prereq.owner_map()
        self.assertEqual(owners["SharedType"], [1, 2])
        self.assertEqual(
            _prereq.signpost_text("引用 `SharedType`。", 1, owners), "引用 `SharedType`。"
        )


if __name__ == "__main__":
    unittest.main()
