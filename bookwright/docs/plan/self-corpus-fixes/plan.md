# 工具链自身语料自审缺陷整改（plan-121）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**工具链自身语料自审缺陷整改**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：进行中**——已落地：连通分量预算拆分与多包 ≥2 章保障、`source_names` 自引用/`src` 布局前缀豁免与绝对/克隆根解析、测试过滤以路径段为准、Unit API 截断解除并校验计数、`__future__` 过滤与 Python 根/同包模块内部依赖解析、source_refs 的 Python 类/成员索引与校验、`excerpt` 换行修复；自书确定性基准两次 metrics 一致（9 章、11,328 非空行、覆盖 100%、`book_score` 85.0、门禁 10/11，crossrefs/source_refs 通过，`check_architecture` 自书零误报）；在自书两次基准产物中 `book_consistency` 由 13 条降到 5 条（读数仅限 `data/tmp/selfcorpus-121/report-a.json` / `report-b.json`，不是工作树全局读数），`book_consistency` 残余已清零（`rf-436`：`first_sentence()` 括号内缩写点修复，`unbalanced-delimiter` 0）。仍开：完成双次自书基准复核与全量离线门禁收口。

## 现状

以 bookwright src/python 为语料时暴露：全包经 lib/root 连通塌缩为单章导致 crossrefs 失败；check_architecture 源名取 src 误报 src_*；test_report.py/audit/test_redundancy.py 被文件名误判测试；Unit api 24 条截断；__future__/root 外部依赖；Python 符号引用未校验；`source_names` 对绝对/克隆根取错项目名；`_wrap` 拆断坐标与内联代码标识符；概览分层图标题未被识为分层、子包到父包被误判自反边；`_prereq.owner_map` 把与包同名的单元标注到错误章节。

## 动作

修复连通分量按章节预算/子聚类拆分并补多包>=2章保障；修正 source_names 对绝对/相对/克隆根的解析与自引用豁免；单元测试过滤以路径段为准；解除/提高 API 截断并校验数量；过滤 `__future__`、修正 root 包依赖与标签；补 Python 类/成员引用索引；让图示分层标题识别覆盖概览图，`_wrap` 保持坐标与内联代码/标识符完整，`owner_map` 不给与包同名的单元打跨章 signpost；补测试与基准复跑。

## 验收

工具链自身语料两次确定性基准 metrics 一致、≥2 章且 crossrefs 通过；跨节一致性由 `book_consistency` 检查（本工具链没有独立 structure 门禁），上述两份基准产物中当前残余 5 条 `unbalanced-delimiter` 根因为 `rf-436`；覆盖/得分/质量缺口完整记录；`check_architecture` 在自书下不误报；相关单测与门禁绿。

## 事实位

`docs/plan/self-corpus-fixes/`。

## 证据

- 自书两次确定性基准（`.venv/bin/python src/python/core/book_benchmark.py --source src/python --scaffold --language python --generate deterministic --slug self-121-a|self-121-b --out data/tmp/selfcorpus-121/report-a.json|report-b.json`，无 LLM）：两次 `metrics` 与去耗时后的门禁结果逐字段一致；9/9 章、11,328 非空行、9 包/1,912 单元/2,032 API、覆盖 100%、`book_score` 85.0、门禁 10/11（`crossrefs` 18 refs、`source_refs` 5,561/5,561、`source_coverage`、`book_score`、`figure_facts`、`diagrams`、`placeholders`、`baselines`、`config_schema`、`style_schema` 通过）。
- `rf-436` 已修复：`first_sentence()` 不再在未闭合括号内的缩写点处断句，自书复跑 `book_consistency` violations=0。已修复的工具链自审缺陷包括概览分层图标题自反边误报、长坐标被 `_wrap` 拆断、包名/函数名冲突的 ownership 错标、内联代码被拆导致的括号误报。
- 残余质量缺口（来自两次基准的 `gaps` 全集）：机制路径 1/4 断裂（resolved 0.75、multi-hop 0）；`book_score` 测试污染 7 处；`cross_chapter_template_lines` 14 > 0；`avg_sentence_chars` 51.4 > 45.0；`mechanism_depth` 核心机制入口/状态覆盖 62.5% < 80%；`chapter_diagrams` 最少 2 < 3；`chapter_title_chars` 最大 33 > 32；`section_coordinate_density` 最大 1163 > 50；以及上述 `book_consistency` 的 `rf-436`。
- `ingest/back_glossary.py:197` 的 `apis[:24]` 是该单元进入术语候选时的展示上限，不是 inventory/Unit API 截断；inventory 的 API 计数完整（2,032 API、覆盖 100%、类型表公开入口计数校验通过）。
- 相关单测：`.venv/bin/python -m pytest -q src/test/test_audit_coverage_edges.py src/test/test_audit_check_architecture.py src/test/test_lib_prereq.py src/test/test_ingest_architecture.py src/test/test_audit_book_consistency.py` 全部通过；`check_architecture.py` 在默认书与自书配置下均退出 0。
- 相关单测通过；自书基准产物需在 `rf-436` 修复后重跑并复核。