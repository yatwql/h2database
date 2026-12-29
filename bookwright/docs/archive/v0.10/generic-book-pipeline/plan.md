# 通用成书流水线与默认模板包（plan-111）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：语言无关源模型、默认模板包、覆盖矩阵、评审流水线与确定性评分的基础设施。
>
> **状态：已完成**

## 当前能力

- `ingest/source_model.py`：从源码清单构建包/单元、调用/依赖边、失败/不变量与测试分类，按规模、公开 API、调用度、依赖扇入与文档覆盖计算确定性重要性；可选 Git 活跃度信号。
- `ingest/digest.py`/`chapter_plan.py`/`outline.py`/`chapter_body.py`：统一使用源模型选择单元、过滤测试并生成标题/简介与证据坐标；跨章引用标题与章节编号一致。
- `lib/_defaults/`：统一默认包（配置、风格、模板、语言包、`book.toml.tmpl`、`baselines/manifest.json`）；脚手架由默认包生成，空基线种子通过 `baselines --check`。
- `audit/source_coverage.py`/`audit/book_score.py`/`core/review_rounds.py`：覆盖矩阵、确定性评分与多视角审稿报告；无清单/无手稿时优雅降级。

## 验收

覆盖矩阵、评分、审稿与多语言确定性基准可复跑；默认包可被新书脚手架继承；文档/配置/测试门禁通过。

## 事实位

`docs/archive/v0.10/generic-book-pipeline/`；实现见 `src/python/ingest/`、`src/python/core/scaffold.py`、`src/python/audit/`、`src/python/lib/_defaults/`。
