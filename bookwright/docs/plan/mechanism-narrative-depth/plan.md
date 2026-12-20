# 机制主干叙事与重复摘要整改（plan-129）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：按 plan-128 的校准后盲评暴露的问题整改生成内容：补齐机制主干叙事、清掉重复摘要与事实矛盾。
>
> **状态：进行中**（校准后最新盲评两名独立评审 63.2/67.4 未过 80：Commit 叙事把失败分支 tx.rollback 与 StrictMode 专属 Check 写成主链并漏 freelist.write/tx.write/writeMeta/close；freelist.allocate/node.spill/splitTwo/Bucket.spill/meta.validate/mmap 仍只列名；外依赖图跨章同样重复、路径图无中间跳、同段模板重述仍多；已落地：调用链解析默认跳数 3→5；`mechanism_dossier.call_order` 抽取方法体内调用顺序进入机制总览/流程叙事/提示词事实；跨节源码摘录共享去重并按机理摘录补足；语言包与确定性句去对冲；章号去跨章重复。确定性 boltdb 读数：二级节 12.17、三级节 26.17、围栏 14.67、表行 52.33、句长 35.3、重复句比 0.9%，形状保持目标区间；机制链行读数与重复围栏读数已入 `book_quality`/基准报告（boltdb 35 链行、重复围栏 1、重复句比 0.9%）；仍开：跨章依赖块/事实矛盾、机制覆盖门禁阈值及 LLM 复跑+盲评；语言包提示词已加入机制事实约束（只写可证明的状态/归属/顺序，禁扩写未支持职责）。

## 方法与收敛规则

- **控制流事实优先**：每机制先产出事实契约（正常路径/错误分支/不变量各自绑定源码摘录与坐标）；只有同一顶层基本块的调用才进主干，嵌套块/错误处理归条件分支，不把分支排成主链（`rf-416` 已修 `call_plan`）。
- **句子级审核**：草稿中每个顺序断言（先/再/然后/→/最后）必须能在所引摘录中按同序找到，否则拒收重写；包/单元/不变量计数由同一事实源计算。
- **小样先行**：先对 1 个机制（Commit）输出单章样张，过事实契约 + 句子审核 + 两名评审抽样 ≥4 分（总分≥80）后才铺整本和跑完整 LLM；预算/复跑次数预先锁定。
- **形态只是底线**：形态/重复读数保持区间即可，不再用自动代理分替代盲评分。

## 现状

plan-128 两次完整 LLM 复跑的自动侧均满分（`book_score` 100、门禁 12/12、覆盖 100%，`data/tmp/benchmarks/plan128-llm-{a,b}.json`），但两名独立盲评对 A/B 两包均只给 64/95（67.4/100，`data/tmp/plan128-blind/reviews/reviewer-{1,2}.md`）：

- **机制主干只有坐标没有叙述**：`node.split`/`splitTwo`、`rebalance`、`spill`、内联桶落盘、`freelist` 的读写编码与释放、`Commit` 的 `rebalance → spill → freelist.free → allocate → write → grow → writeBack` 端到端顺序始终没有串起来；`FillPercent` 只给阈值不解释分裂时机；章名中的「errors 机制」正文没有对应。
- **摘要与摘录重复**：同一组源码摘录多节重放、生成标记外露；同一批单元列表在 §1.2.2/§1.4.2/§1.7/§1.8.2 等重复出现；图 1-3 与图 1-6 逐字重复、图 1-1 的外部依赖块在后续各章重复；每章都重复「覆盖 1 个包、4,564 行」等包级统计，章边界过粗；通篇「节选未展示…不能推断」的对冲措辞。
- **事实矛盾**：`DB.meta` 被说成解析页号、ch2 用「事务日志」概括而无 WAL、cache 状态被写成 occupied/pending 混用、ch4 讲「页面引用计数」、`DB.meta` 行为与自身表格冲突。

自动满分与人工 67.4 的落差说明现有门禁量不到「能否据此讲清机制」；本次整改以盲评证据为准，不改量表/不放宽门槛。

## 动作

1. **机制主干叙事**（`ingest/mechanism_dossier.py`、`ingest/design_fallbacks.py`、`ingest/design_sections.py`、`ingest/reference_brief.py`、语言包提示词/模板）：从已解析调用链/私有函数/字段写者生成按机制分节的确定性叙述，至少覆盖分裂/再平衡/溢出/内联桶/空闲页编码/事务提交端到端顺序；每节给出入口、数据变化、约束与坐标，并为 LLM 任务补充对应机制证据与契约要求。
2. **重复摘要清理**（`ingest/design_sections.py`、`ingest/chapter_body.py`、`src/python/lib/_prose_dedupe.py`、图/表生成处）：同一机制只保留一次源码摘录；跨节/跨章的单元列表、依赖块、调用路径与图同一「seen」去重或只留一处并交叉引用；包级统计改为章级事实，不逐章复读；删除「节选未展示/不能推断」类对冲句与生成标记外露。
3. **事实一致性修复**（`ingest/source_model.py`、`ingest/design_fallbacks.py`、生成文案与契约）：以源码事实纠正 `DB.meta` 行为、无 WAL/事务日志、cache free+pending 状态、页面引用计数、`FillPercent` 语义；新增针对性回归断言。
4. **快层与读数**：保持 plan-128 形态区间达标（二级节 6–14、三级节 ≥10、围栏 ≥10、表行 ≤130、平均句长 35–45、重复句比 ≤1%）；新增机制关键词覆盖率与跨节重复摘录/重复单元/重复图读数，补对应单元测试；同一快照确定性复跑指标一致。

## 验收

- 快层：确定性形态读数保持目标区间、机制主干关键词与端到端顺序在章节中出现且带真实坐标；重复摘录/重复单元/重复图读数清零或降至声明阈值；相关旧断言与新增回归测试全绿，文档/配置/架构/文件长度门禁通过。
- 评审节点（按 `benchmark-rubric.md` §2.2 校准后）：两次完整 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，成本不超事先预算；两名独立盲评总分 ≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3。

## 前置

无（校准已通过，见 `docs/plan/reference-method/plan.md`；先做确定性整改并过快层，再进入评审节点）。

## 事实位

`docs/plan/mechanism-narrative-depth/`；盲评原始评分 `data/tmp/plan128-blind/reviews/`、`data/tmp/plan128-blind/packet-{a,b}/`；LLM 复跑报告 `data/tmp/benchmarks/plan128-llm-{a,b}.json`；确定性基准 `data/tmp/benchmarks/plan128-final3.json`、`plan128-h2-sent3.json`。
