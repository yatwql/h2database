# 机制段模型重写与单章生成架构（plan-142）

> **状态：待办**——生成器目前只让模型写少量 lead/小结/回顾，核心机制段仍由确定性模板拼装；本项把机制/流程/取舍叙事交给模型按证据重写，确定性层只保留事实、坐标、图、表与计数。
>
> 版本：v0.10-dev
> 定位：修复 plan-128/135 的根因（不是继续在模板层补句）。

## 现状

- `analyze-llm` 的 LLM 产出集中在少量草稿句（实测六章约 80 行），核心机制、提交/写入/状态变化/失败分支仍由确定性 `body_step_paragraph`/模板拼装。
- 章节证据只按包/文件粗粒度过滤，章节 selector 与共享包内其他单元会泄漏到 prompt/确定性段落，出现小结写错章、跨章重复、关键事实（如双元页、校验和、持久化顺序）未进入证据。
- 当前约束：整书 12/12 门禁与代理分不能代表单章机制可读性；单章盲评 53–62 分，模板规则补丁无法达到 ≥80。

## 动作

1. **证据作用域**：按 `book.toml` 的章节单元 selector 过滤 units、paths、mechanisms、core mechanism targets 与模板上下文；共享包按单元归属取证据，跨单元被调只作为有向证据注入，不再整包重复。
2. **事实注入**：机制 prompt 携带方法体状态变化（完整赋值右值）、完整条件/分支、失败与恢复、持久化/校验/清理顺序、声明点坐标、单一计数来源；禁止截断引文与“详见别章/术语表”占位。
3. **生成职责重划**：核心机制/流程/设计取舍段必须由 LLM 基于上述事实重写为自包含叙述；确定性层只生成坐标表、类型/调用图、数据表、计数与证据附录，不再把步骤串当主叙事。
4. **契约与回退**：`_prose_rules`/`_llm_contract` 增加断句、截断、错章符号、计数冲突、机制事实覆盖的校验；拒收可回退但必须计数并可回放；离线 replay/单测覆盖新 prompt 输出。
5. **单章生成**：为通用 `analyze`/`benchmark` 增加 `--chapter <文件>` 路径（不写书名），只重建目标章，共享 state/inventory/outline 不变。

## 验收

- 离线单章重建的机制段由模型产出，包含状态变化、条件/失败、恢复/持久化顺序与声明点坐标，不出现模板步骤墙、错章小结、截断引文、跨章重复或“详见术语表”占位。
- 机制事实覆盖测试（对固定事实集断言关键符号/状态/分支出现，不写书/仓名）通过；章节 selector 隔离测试通过；无关系数/引用/截断与 replay 两次一致通过。
- 新增/更新单测、`ruff`、`check_architecture`、`file_length`、`doc_drift`、`plan_coverage` 绿；本项验收不消耗付费额度。

## 前置

无（使用 `plan-141` 的 replay 基础设施与 `plan-118` 的基准/语料口径）。

## 事实位

`docs/plan/llm-mechanism-rewrite/`；实现 `src/python/ingest/{design_sections,design_fallbacks,chapter_body,chapter_body_tail,narrative_plan,mechanism_dossier}.py`、`src/python/lib/{_llm_prompts,_llm_contract,_prose_rules}.py`、`src/python/core/book_benchmark.py`；测试 `src/test/test_ingest_{chapters_sections,narrative_plan,mechanism_integrity}.py`、`src/test/test_lib_llm_contract.py`。
