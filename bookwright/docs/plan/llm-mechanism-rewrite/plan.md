# 机制段模型重写与单章生成架构（plan-142）

> **状态：进行中**
>
> 版本：v0.10-dev
> 定位：修复 plan-128/135 的根因（不是继续在模板层补句）。

## 现状

- 章节单元 selector 证据隔离（跨单元被调只作有向证据注入）、完整机制事实注入（赋值右值/条件/分支/失败恢复/持久化顺序/声明坐标/单一计数）、机制/流程/取舍叙述由 LLM 重写而确定性层只留事实/坐标/图/表/计数、契约扩展（截断/错章/计数冲突/事实覆盖/占位）与计数回退/离线回放、通用 `--chapter` 单章生成路径均已具备；离线 replay/单测覆盖这些约束。
- 当前阻塞点：真实单章运行（`data/tmp/plan144-controlled-ch3-r3/`）仍有 5 份草稿因机制/架构/流程契约被拒收，并暴露小结错章、归属错标、伪代码/截断摘录与重复；真实 LLM 复跑与盲评未完成。
- 整书 12/12 门禁与代理分不能代表单章机制可读性；单章盲评仍低于整书基线。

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

## 单章诊断口径

- 单章生成后的盲评使用自包含单章评审包（`audit/review_packet.py --chapter <文件>`，含术语表、被引用章节快照、书级目录与源码快照），只作诊断，不替代整书盲评；基线 64.2/100 与复核见 `docs/plan/single-chapter-pilot-protocol/README.md` 与 `docs/managements/benchmark-rubric.md` §5。

## 前置

无（使用 `plan-141` 的 replay 基础设施与 `plan-118` 的基准/语料口径）。

## 事实位

`docs/plan/llm-mechanism-rewrite/`；实现 `src/python/ingest/{design_sections,design_fallbacks,chapter_body,chapter_body_tail,narrative_plan,mechanism_dossier}.py`、`src/python/lib/{_llm_prompts,_llm_contract,_prose_rules}.py`、`src/python/core/book_benchmark.py`；测试 `src/test/test_ingest_{chapters_sections,narrative_plan,mechanism_integrity}.py`、`src/test/test_lib_llm_contract.py`。
