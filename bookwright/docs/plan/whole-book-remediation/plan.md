# 整书盲评缺陷系统整改（plan-154）

> **状态：进行中**
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 定位：BoltDB 整书缺陷的单一事实源、语义契约、结构呈现与整书门禁整改；验收口径按 `benchmark-rubric.md`。

## 当前状态

- 离线整改已完成：A 单一事实源（A1 单元/类型/常量名册、A2 路径记录/可解析/保留同源）、B 语义契约（B1 分支动作、B2 error 清理句过滤、B3 字段职责与注释对比）、C 结构呈现（封面/前置页、依赖方向、图表/索引）与 D 门禁（D1 `book_consistency` 占位符/空壳节/重复表判据、D2 `review_packet` sha256 清单）均已落地并带回归。
- BoltDB 离线回放：隔离副本 `data/tmp/plan154-replay/` 刷新 6 章事实块后 `book_consistency` 全绿；清理刷新块外旧手稿残留后 `book_quality` 全部达标。正式 BoltDB 手稿已同步离线通过的事实层。
- 首轮整书付费重跑已完成：`book_benchmark --generate llm` 结果 `outcome=ok`、自动门禁 12/12、`book_score=100`、覆盖 100%；账本 74 calls / 3.41 CNY（预算 10 CNY / 200 calls），回滚基线 `data/tmp/plan154-paid/before-manuscript`，失败候选稿留档 `data/tmp/plan154-paid/failed-candidate-manuscript`。
- 最近付费重跑自动门禁 12/12、`book_score=100`；2+1 盲评 81.1/76.8/77.9（中位 77.9）仍未达 ≥80，已按回滚策略恢复付费前基线；候选留档 `data/tmp/plan159-paid/failed-candidate-manuscript`。

## 盲评回写（下一轮离线待办）

- A（计数/单一事实源）：统一核心单元、实质单元、公开单元、公开入口口径并给出换算；`chapter_model` 已接入文件/入口计数，继续清理图示硬编码与第 1/5/6 章跨节计数冲突（rf-529/rf-530）。
- B（语义契约/模板）：受管标记/脏页缓存/清理句槽位与断言去重已修；继续修可读性模板与字面量/断句（rf-527/rf-528）及第 6 章标题/骨架错位（rf-529）。
- C（结构/呈现）：§5.8 表格列数/重复表、依赖空节已修；继续修术语表 `page.Type` 跨包错挂、图示漏文件/重复图与事实表 `<br>` 堆叠（rf-530）。
- D（门禁）：把上述计数跨节冲突、图示数字矛盾、模板误套与空节加入一致性/质量负面回归。

## 下一步与验收

1. 完成上述离线修复并在 BoltDB 隔离副本回放，确认自动门禁 12/12、`book_score=100`、覆盖 100%、`book_quality problems=[]`、`book_consistency violations=0`。
2. 按预算闸门申请下一轮整书付费重跑与 2+1 盲评（输入含 sha256 manifest）；验收均值/中位 ≥80、各维 ≥3、无维度 <2，成本/耗时在预算内。
3. 通过后更新 `plan-153` M3 与 `plan-128` 验收状态；未通过继续按 A/B/C/D 回写。

## 关联任务

- `plan-153`：M3 整书验收等待本计划付费重跑与盲评；M4/M5 继续进行。
- `plan-152`/`plan-135`：结构去重、模板可读性与图示口径随本计划收口。
- `plan-128`：整书双盲验收等待本计划与 `plan-153` M3 通过；`plan-148`/`plan-149` 单章与成本结论保持有效。
