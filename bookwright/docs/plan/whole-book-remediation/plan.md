# 整书盲评缺陷系统整改（plan-154）

> **状态：进行中**
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 定位：BoltDB 整书缺陷的单一事实源、语义契约、结构呈现与整书门禁整改；验收口径按 `benchmark-rubric.md`。

## 当前状态

- 离线整改已完成：A 单一事实源（A1 单元/类型/常量名册、A2 路径记录/可解析/保留同源）、B 语义契约（B1 分支动作、B2 error 清理句过滤、B3 字段职责与注释对比）、C 结构呈现（封面/前置页、依赖方向、图表/索引）与 D 门禁（D1 `book_consistency` 占位符/空壳节/重复表判据、D2 `review_packet` sha256 清单）均已落地并带回归。
- BoltDB 离线回放：隔离副本 `data/tmp/plan154-replay/` 刷新 6 章事实块后 `book_consistency` 全绿；清理刷新块外旧手稿残留后 `book_quality` 全部达标。正式 BoltDB 手稿已同步离线通过的事实层。
- 整书付费重跑已完成：`book_benchmark --generate llm` 结果 `outcome=ok`、自动门禁 12/12、`book_score=100`、覆盖 100%；账本 74 calls / 3.41 CNY（预算 10 CNY / 200 calls），回滚基线 `data/tmp/plan154-paid/before-manuscript`。

## 下一步与验收

1. 使用 `data/tmp/plan154-paid/review/*.packet.md` 与 `review-manifest.json` 执行 2+1 盲评；确认自动门禁 12/12、`book_score=100`、覆盖 100%、`book_quality problems=[]`、`book_consistency violations=0`。
2. 按 2 名独立评审 + 分歧/临界第三人复核盲评；输入含全部手稿、术语表、索引、源码与量表的 sha256 manifest；验收均值/中位 ≥80、各维 ≥3、无维度 <2，成本/耗时在预算内。
3. 通过后更新 `plan-153` M3 与 `plan-128` 验收状态；未通过则把缺陷按 A/B/C/D 回写本计划继续离线迭代。

## 关联任务

- `plan-153`：M3 整书验收等待本计划付费重跑与盲评；M4/M5 继续进行。
- `plan-152`/`plan-135`：结构去重、模板可读性与图示口径随本计划收口。
- `plan-128`：整书双盲验收等待本计划与 `plan-153` M3 通过；`plan-148`/`plan-149` 单章与成本结论保持有效。
