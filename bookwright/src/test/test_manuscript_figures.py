#!/usr/bin/env python3
"""The three sentences a figure needs: each draft is one the gate already accepts.

The command derives a caption, a citation sentence and a cluster bridge from the fence's
statement row. What these cases hold it to is not the wording — that is a person's — but the
predicate: the draft, put where the gate reads it, passes, and a deliberately displaced
sentence does not. A figure whose fence states nothing has no drafts and says why.
"""

from __future__ import annotations

import importlib
import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

from lib import _mdutil, write_checks  # noqa: E402 - after the path insert above

_clusters = importlib.import_module("figure_clusters")

# One `###` section, three figures close enough to be a cluster, each with a statement row.
CHAPTER_ONE = """# 第1章 测试章节

### 1.1 三层结构

**图 1-1: 三层 B-Tree 完整结构示意图**

```text
<!-- 示意：三层 B-Tree 的分界键把键空间切成叶子区段，键为示例数据 -->
┌──────────────┐
│ Root（分界键）│
└──────────────┘
```

**图 1-2: 展示二分查找每层丢掉一半分支**

```text
<!-- 示意：二分查找从根往下每层丢掉一半分支，键为示例数据 -->
┌──────────────┐
│ Leaf（区段）  │
└──────────────┘
```

**图 1-3: 展示满页分裂的前后三态**

```text
<!-- 示意：满页分裂的前、中、后三态，中位键上推到父节点 -->
┌──────────────┐
│ Split（三态）│
└──────────────┘
```
"""

# A fence that states nothing about itself: no `示意：`, no `源：`.
CHAPTER_TWO = """# 第2章 测试章节

### 2.1 无处可读的一张图

**图 2-1: 展示一个没有声明行的图**

```text
┌──────────────┐
│ 只有画，没有声明 │
└──────────────┘
```
"""


def with_caption(lines: list[str], at: int, text: str) -> list[str]:
    """`lines` with the title of the caption on line `at` (0-based) replaced by `text`."""
    stripped = lines[at].strip()
    match = _mdutil.figure_shapes()["caption"].match(stripped)
    assert match is not None  # `at` came from the derivation's own caption reading
    start, end = match.span(2)
    candidate = list(lines)
    candidate[at] = stripped[:start] + text + stripped[end:]
    return candidate


def with_line(lines: list[str], at: int, text: str) -> list[str]:
    """`lines` with `text` inserted as a line of its own just above line `at` (0-based)."""
    candidate = list(lines)
    candidate.insert(at, text)
    return candidate


class DerivedSentenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.write("ch1-test.md", CHAPTER_ONE)
        self.write("ch2-test.md", CHAPTER_TWO)
        _fixture.refresh_config(self.root)
        self.addCleanup(_fixture.refresh_config, _fixture.BOOK_ROOT)

    def write(self, name: str, text: str) -> None:
        path = os.path.join(self.root, "data", "manuscript", name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def lines(self, name: str) -> list[str]:
        path = os.path.join(self.root, "data", "manuscript", name)
        with open(path, encoding="utf-8") as handle:
            return handle.read().split("\n")

    def run_derive(self, figure: str) -> tuple[int, str]:
        # the script is named by its path: `figures.py` also exists in `audit/`, and a
        # basename lookup would reach that one
        script = os.path.join(_fixture.TOOLS_DIR, "manuscript", "figures.py")
        return _fixture.run_inproc(self.root, script, "--derive", figure, "--json")

    def derive(self, figure: str) -> dict:
        code, out = self.run_derive(figure)
        self.assertEqual(code, 0, out[-600:])
        payload = json.loads(out[out.index("{") :])
        for draft in payload["drafts"]:
            self.assertEqual(draft["complaint"], "", draft)
        return payload

    def test_the_derived_caption_passes_the_topic_rule_and_a_displaced_one_does_not(self):
        payload = self.derive("图 1-1")
        caption = payload["drafts"][0]
        self.assertEqual(caption["kind"], "图注")
        lines = self.lines("ch1-test.md")
        at = payload["line"] - 1
        self.assertEqual(write_checks.topic_drifts(with_caption(lines, at, caption["text"])), [])
        # the same words over the drawing next door are what the rule exists for
        displaced = self.derive("图 1-2")["drafts"][0]["text"]
        flagged = write_checks.topic_drifts(with_caption(lines, at, displaced))
        self.assertEqual([drift.fig_id for drift in flagged], ["1-1"])

    def test_the_derived_citation_is_the_accepted_form_and_a_mention_is_not(self):
        payload = self.derive("图 1-1")
        sentence = payload["drafts"][1]["text"]
        reference = _mdutil.figure_shapes()["reference"].search(sentence)
        assert reference is not None  # the draft always names its own figure
        self.assertEqual(reference.group(1), "1-1")
        self.assertTrue(write_checks.accepted_citation(sentence, reference))
        mention = "图 1-1 中画出了层与叶子的关系。"
        found = _mdutil.figure_shapes()["reference"].search(mention)
        assert found is not None
        self.assertFalse(write_checks.accepted_citation(mention, found))

    def test_the_derived_bridge_is_read_by_the_cluster_gate_and_a_plain_lead_in_is_not(self):
        payload = self.derive("图 1-1")
        bridge = [draft for draft in payload["drafts"] if draft["kind"] == "桥接句"]
        self.assertEqual(len(bridge), 1)
        for member in ("图 1-1", "图 1-2", "图 1-3"):
            self.assertIn(member, bridge[0]["text"])
        lines = self.lines("ch1-test.md")
        first = payload["line"] - 1
        self.assertTrue(
            _clusters.has_bridge(with_line(lines, first, bridge[0]["text"]), first + 1)[0]
        )
        plain = "下面开始讲三层结构。"
        self.assertFalse(_clusters.has_bridge(with_line(lines, first, plain), first + 1)[0])

    def test_a_fence_without_a_statement_row_is_refused_with_a_reason(self):
        code, out = self.run_derive("图 2-1")
        self.assertEqual(code, 1, out[-600:])
        payload = json.loads(out[out.index("{") :])
        self.assertEqual(payload["drafts"], [])
        self.assertIn("声明行", payload["refusal"])


if __name__ == "__main__":
    unittest.main()
