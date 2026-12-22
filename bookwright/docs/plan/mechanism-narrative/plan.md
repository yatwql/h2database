# plan-137：核心机制步骤叙事与覆盖

> **状态：已完成**——盲评在覆盖/深度维度仅 3 分：写时复制、双 meta 页崩溃一致性、只读事务快照（`DB.txs`/`minid`）、`freelist.release` 的 pending→ids 时序、`freelist.allocate/free/read/write/reload`、`node.split/splitTwo/rebalance/spill`、页布局偏移与 inline bucket 只在调用链/表格里点名；`ch-3` 深读跳过 Commit/rollback。
>
> 版本：v0.10-dev
> 定位：`plan-135` WP-2 的独立实施项；生成通用能力，不写具体书/仓专名。

## 现状

机制段落主要是“入口→调用名→落点”与参数统计，缺少状态变化/条件分支/代价的步骤级解释；长文证据与确定性 fallback 共用同一薄事实层；深读单元选择按重要性排序，未保证核心类型的入口方法覆盖。

## 动作

1. **机制证据层**：扩展 `mechanism_dossier`/`design_sections`/`narrative_plan`：从方法体抽取每步调用点、条件分支、字段读写、返回值/错误、断言与不变量；生成“问题/前提→输入→状态变化→分支→落点→代价”的步骤级段落（确定性 fallback），长文 LLM 在此基础上改写，禁止只列名称/路径数。
2. **核心机制覆盖清单**：按章节选择器与类型/方法职责自动派生（公开入口 + 主要内部算法方法，如分配/回收/读写/分裂/溢出/提交/回滚），每个核心类型至少 1 个入口深读；经典设计段从源码证据讲清并发/持久化约束，而不是术语点缀。
3. **深读选择与边界**：深读按最大类型×入口重要性×失败/不变量密度排序；禁止未覆盖的截断句（“得到 p.”、“是另一条主干。”），段落须完整收束；失败/不变量表排除普通注释命中。
4. **门禁与测试**：新增“机制深度”判据（核心类型必须有机制正文且覆盖入口方法名+状态/分支动作；仅名称/调用链表判红）；用盲评失败样例补回归。

## 验收

- 核心机制（COW/双 meta 崩溃一致性/只读快照与 pending 回收/freelist 分配回收/node 分裂合并/页布局与 inline bucket）在各章正文有步骤级解释与可核对坐标，覆盖清单 100%。
- 深读每章覆盖主要入口（含 Commit/rollback 等核心入口），无半句截断，无不变量误判。
- 确定性五语料 `book_score` 100、覆盖 100%、门禁全过；新判据带能红用例。

## 前置

无（`plan-135` 的机制深度缺口）。

## 事实位

`docs/plan/mechanism-narrative/`；实现 `src/python/ingest/{mechanism_dossier,design_sections,reference_brief,narrative_plan,chapter_body}.py`、`src/python/core/longform_rounds.py`、`src/python/audit/{book_consistency,book_quality}.py`；证据 `data/tmp/plan135-blind/reviews/`。
