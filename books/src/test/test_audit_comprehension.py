#!/usr/bin/env python3
"""Reader-side metrics: proxies for "can a reader follow this", measured per chapter."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

GOOD = """# 第1章 示例

> **本章导读**: 起点。
> **前置知识**: 无。

## 1.1 为什么用 COW

COW 让写入只复制必要的页，因此旧读者不受影响。

如图 1-1 所示，复制发生在页粒度。

```text
+----+
| A  |
+----+
```

**图 1-1: 展示 COW 的页粒度复制**

`Page.copy()` 的实现只复制被修改的页，其余共享。

```java
// Page.java:380-385
```

这就是为什么 COW 适合读多写少的场景。
"""

BAD = """# 第2章 示例

## 2.1 概述

下面我们来看一下这个模块的整体情况，它包含了很多内容，涉及多个方面，需要慢慢展开说明。

```text
+----+
| B  |
+----+
```

**图 2-1: 展示模块结构**

```java
// Page.java:1-2
```
"""


class ComprehensionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "comprehension")
        self.config = self.mod.settings()

    def measure(self, text: str) -> dict:
        lines = text.split('\n')
        title, block = self.mod.chapter_blocks(lines)[0]
        return self.mod.measure_chapter(title, block, self.config)

    def test_a_section_that_opens_with_a_conclusion_counts(self):
        self.assertEqual(self.measure(GOOD)['first_sentence_rate'], 100.0)

    def test_a_section_that_opens_with_a_lead_in_does_not(self):
        self.assertEqual(self.measure(BAD)['first_sentence_rate'], 0.0)

    def test_a_referenced_figure_counts_and_a_bare_one_does_not(self):
        self.assertEqual(self.measure(GOOD)['figure_referenced_rate'], 100.0)
        self.assertEqual(self.measure(BAD)['figure_referenced_rate'], 0.0)

    def test_an_excerpt_followed_by_prose_counts_as_explained(self):
        self.assertEqual(self.measure(GOOD)['excerpt_explained_rate'], 100.0)
        self.assertEqual(self.measure(BAD)['excerpt_explained_rate'], 0.0)

    def test_the_chapter_lead_names_its_prerequisites(self):
        self.assertEqual(self.measure(GOOD)['prerequisite_rate'], 100.0)
        self.assertEqual(self.measure(BAD)['prerequisite_rate'], 0.0)

    def test_the_three_weakest_metrics_are_named(self):
        row = self.measure(BAD)
        weak = self.mod.obstacles(row)
        self.assertEqual(len(weak), 3)
        self.assertLessEqual(weak[0][1], weak[-1][1])

    def test_the_report_prints_one_line_per_chapter(self):
        root = _fixture.build_book(os.path.join(self.tmp.name, 'report'))
        module = _fixture.load_module(root, "comprehension")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main([])
        self.assertEqual(code, 0)
        self.assertIn('读者侧度量', buffer.getvalue())

    def test_json_carries_the_six_rates(self):
        root = _fixture.build_book(os.path.join(self.tmp.name, 'json'))
        module = _fixture.load_module(root, "comprehension")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main(['--json'])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        keys = {key for key, _label in module.METRICS}
        for row in payload['chapters']:
            self.assertTrue(keys <= set(row), row)


if __name__ == "__main__":
    unittest.main()
