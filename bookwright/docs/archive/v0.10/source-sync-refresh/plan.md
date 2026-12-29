# plan-140：源码更新后的手稿同步刷新（1-2/1-1）

> **状态：已完成**——`core/source_sync.py` 已接入 `core/actions.py`（`analyze-refresh`/`analyze-llm` 后置阶段），`_source_root()` 使用 `_config.source_tree("src_main")` 并补真实解析回归；`folder.md`/`testplan.md` 判据已登记；BoltDB 样张源同步幂等 `ok`、`figure_facts/content_depth/source_refs` 全通过。
>
> 版本：v0.10-dev
> 定位：把“源码更新 → 手稿同步”做成 `1-2`（及 `1-1` 后置）的完整动作，而不是要求用户手动跑多个工具。

## 方案与边界

- `analyze-refresh` / `analyze-llm` 后置源同步阶段（跳过 `markers` 预览）：重定位手写源码摘录、应用图 `源：/省略：`、刷新自动术语表、汇总 `figure_facts`/`content_depth`/`source_refs` 未决项。
- 只改源码派生的摘录/坐标/来源/术语事实，不改人工叙述；无源码树或对应源文件时跳过并报告；工具链不写死书/仓专名；重复执行幂等。
- 未决项以统一清单返回，不在动作末尾只抛门禁。

## 验收

普通用户按 TUI `1-2`（或 CLI 对应动作）即可在源码更新后同步手稿；重复执行结果一致且不改人工叙述；BoltDB 样张 `figure_facts`/`content_depth`/`source_refs`/`book_consistency` 通过；无法自动修复项有明确清单；相关单测与内容门禁通过。

## 事实位

`docs/archive/v0.10/source-sync-refresh/`；入口 `src/python/core/actions.py`、`src/python/core/ingest_report.py`、`src/python/manuscript/excerpt.py`、`src/python/manuscript/figure_provenance.py`、`src/python/ingest/back_glossary.py`、`src/python/audit/{figure_facts,content_depth,source_refs}.py`。
