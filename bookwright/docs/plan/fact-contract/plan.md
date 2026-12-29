# 通用文档块与事实语义契约实施计划

> **状态：已完成**——文档摘要、failures 的 mode/reason、invariants 的 kind 已收口到共享底座，各语言只保留本语言语法规则；统一 schema、黄金夹具、底座单测与多语言矩阵断言已落地。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**通用文档块与事实语义契约**的动作与验收。

---

## 1. 现状

文档摘要、failures 的 mode/reason、invariants 的 kind 由共享底座统一 schema 与截断规则，各语言适配器只保留本语言语法规则。

## 2. 动作

把文档块提取形状、failure/invariant 行字段与截断规则抽象进共享底座；各语言只提供本语言语法规则。

## 3. 验收

所有语言事实行满足统一 schema；文档摘要缺失/存在各有黄金夹具；共享底座有独立单测；各语言事实行契约纳入 `plan-153` M5 多语言矩阵断言。

## 4. 结果

- 事实行契约集中在 `ingest/languages/_syntax.py`：`FAILURE_KEYS`/`INVARIANT_KEYS`、`FAILURE_MODES`/`INVARIANT_KINDS`、`REASON_LIMIT`、`INVARIANT_LIMIT`，以及 `failure_row`/`invariant_row` 构造与 `clip_elided` 截断；`failure_rows`、`comment_invariants` 与六个语言适配器都经构造器产出事实行。
- 文档摘要形状集中在共享底座：`DocSummarySpec`、`doc_summary`、`doc_summary_before`、`leading_doc_summary`（Java 的 Javadoc `DocSpec`/`file_doc` 与块解析保持共享）；各语言只留下本语言语法（Javadoc 标签、Go 生成文件样板、Rust 注释标记与属性、Python AST docstring、C 首部注释、Kotlin 包与类型文档）。
- 黄金夹具：`src/test/fixtures/doc-present/` 与 `doc-missing/` 及其 `golden/*-inventory.json`，覆盖包摘要与单元摘要的存在/缺失。
- 共享底座独立单测与多语言事实契约矩阵在 `src/test/test_language_fact_contract.py`；黄金锁测试改读共享契约常量并纳入两套文档夹具。
- 证据落 `data/tmp/plan92/`（`README.md`、`fact-matrix.json`、`pytest-language.txt`、`pytest-final.txt`、`ruff.txt`）。
