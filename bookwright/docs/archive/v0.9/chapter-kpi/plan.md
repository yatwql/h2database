# 章级 KPI 台账 · 计划

1. 写 `audit/chapter_kpi.py`：从 `metrics.manuscript_tree()['chapters']`、`reader.measure_chapter()`、
   `_sentences.prose_sentences()` 与练习形状聚合，一章一行；抓取、计量、舍入各自成纯函数，
   `main()` 只留参数解析与打印。
2. 把练习的形状移进 `lib/_mdutil.py`，`audit/book_quality.py` 与台账读同一个 `EXERCISE_RE`。
3. 文本表按章列出全部章、偏低项在单元格标 `↓`，表下打印判法与各参与列的均值；`--json` 输出同一份
   结构（含 `sources`）。
4. 用例 `src/test/test_audit_chapter_kpi.py`：各列读数取自现有读数、偏低标记的两个方向、均句不参与
   判断、全部章出现、`--json` 结构与来源。
5. `folder.md` 的脚本表与测试模块表各增一行；`lib/_entries.py` 声明它是不进 `make.py` 步骤表的
   报告工具。
