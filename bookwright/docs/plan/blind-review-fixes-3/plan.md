# 三次盲评暴露缺陷整改（plan-127）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**计划 127**——整改三次盲评暴露的算法深度、模板、事实、契约与版面残余问题。
>
> **状态：进行中**（工具链整改、回归测试与四语料确定性 r13 复核已落地；2026-12-19 完成两次独立完整 `--generate llm` 受控复跑并备好匿名盲评包 `data/tmp/plan127-blind/`，但两次 `longform_rounds` 均因机制档案坐标不在 `anchors` 白名单被判 `citations absent from the evidence`（6/6 草稿拒收、0 评审），自动长文门禁未过；仍开：修复该回归、两名独立盲评复评 ≥80（待 blind re-score）。）

## 现状

plan-126 后三次独立盲评 A/B 均 64/95（≈67.4/100，低于 80）：算法/状态机深度不足、模板/重复段偏高、Open/ch-5 残留事实错误、词截断/空标题、A 长文契约误拒真实符号 `DB.Begin`、B 一致性门禁误判“共同构成”模板句（门禁 11/12），生成草稿拒收仍 18/78 与 9/81。

## 动作

从调用图/私有函数/多跳路径生成机制级流程与状态机段落；精简/参数化模板并检测重复；事实核对与引用修复；修长文契约与一致性门禁误拒/误判；清理截断/空标题/占位；补测试与 LLM/盲评复跑。

## 整改结果（2026-12-19 北京时间）

- **机制/状态机证据**：新增通用 `ingest/mechanism_dossier.py`，按共享调用符号与类型 owner 聚类已解析多跳路径，输出每簇入口、最长调用链、全部落点（含 `freelist.pending/release/rollback`、`node.split/rebalance/spill`、`DB.mmap/grow`、inline bucket 规则、Tx commit、Cursor seek/search 等证据）、同文件不变量/失败入口与完整方法摘录；`_base.resolve_paths` 记录中间 `steps`，Go 适配器补齐 `var x = &T{}`/`x = &T{}` 字面量绑定使 `Open` 等入口及私有 helper 链可解析；`design_fallbacks`/`design_sections`/`longform_evidence` 与提示词（默认语言包同步）逐一要求解释机制档案而非只点名，确定性 flows/tradeoffs 与证据块同步展开机制链与落点。
- **契约与一致性误拒**：`_llm_contract` 接受事实命名空间内的限定名（`DB.Begin`、`freelist.pending` 等）并收窄绝对断言（连接词“只有”不再误拒、`仅为…字段/入口` 与“全部失败分支关闭”等未证实断言仍拒），引用检查接受事实/摘录中的限定符号与坐标；`audit/book_consistency.py` 改用同一组模板句模式（“共同构成对外契约”不再判 boilerplate），并新增空标签、`：—` 占位、未证实清理断言、单位表降序、最大类型/文件断言与跨章归属（含本章全部 owner）检查。
- **残留事实/格式**：提示词与确定性文案不再断言“各步失败都 close”；表格按行数降序、逐类导读按规模单调、最小包按真实行数；跨章索引列出全部主责章节并按章号参数化去重；`design_sections` 移除 `：—`；`_syntax.clip_text`/`INVARIANT_LIMIT=120` 与 `_clip.clip_complete` 句点边界消除 `50% bu`/`sorts o`/句中断句；`_sentences.needs_space` 保留英文句号后空格；机制链/落点以短句组织控制平均句长。
- **回归与确定性复核**：新增/扩展 `test_lib_llm_contract.py`、`test_ingest_mechanism_integrity.py`、`test_audit_book_consistency.py`、黄金锁（`steps` 与词边界截断）；确定性 r13 基准 `data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json` 四语料均 `book_score` 100.0、覆盖 100.0%、判定门禁 11/11（`book_consistency` 0 矛盾）；boltdb 6 章/2,740 非空行/1,318 坐标/机制 279/279（多跳 127，较 r12 268/121 增加）、平均句长 40.9、重复句比 2.4%、长行 0；Rust 3,469 非空行、retype 2,818、C 1,123，均无失败项。
- **LLM 两次复跑（2026-12-19 北京时间，待 blind re-score）**：报告 `data/tmp/benchmarks/plan127-llm-{a,b}.json` 与 `-longform.json`/`-usage.jsonl`/`-ledger.jsonl`，手稿副本 `data/tmp/plan127-book-{a,b}/`，盲评包 `data/tmp/plan127-blind/`（映射包外 `data/tmp/plan127-blind-mapping.json`）；A/B 均 6 章、100% 覆盖（2/26/90）、机制 279/279（多跳 127）、`book_score` 100、判定门禁 11/11、`book_consistency` 0 矛盾、`source_refs` 1,355/1,343 全有效；A 2,921 非空行/157 节/21 图/50 表/1,421 坐标/63 行/90,767 token/¥1.525563/194.466s，B 2,926/157/21/50/1,409/63 行/115,434 token/¥1.678227/191.791s；生成草稿仅各拒 2 项（A `sort.Interface`/`CLI`，B `之首`+`MVCC`/未证实清理+`meta.pageSize`），较 plan-126 的 18/9 大幅下降；`：—` 0、`50% bu`/`sizes.The` 0、旧错值/测试污染/占位/未证实清理断言均 0，机制词频显著上升（`meta.write` 1、split 19/16、spill 10/8、rebalance 24/22、search 33/32）。
- **新回归（阻塞自动长文）**：`longform_evidence` 将 `mechanisms` 加入证据并把机制档案（含坐标）送入提示词，但任务 `anchors` 白名单只取 `evidence["anchors"]`、未收录机制档案坐标，`longform_apply._citation_problems` 因此把 LLM 引用的真实机制坐标（如 `db.go:698`、`freelist.go:111`、`tx.go:457`）全部判为 `citations absent from the evidence`；两次均 `tasks=6 calls=6 findings=0 errors=6 accepted 0 rejected 6`，`longform_rounds` 门禁失败（11/12），长文三节回退确定性文本、评审未运行。另残留 ch2–5「依赖协作关系」列 12 条却无条目（跨章去重删掉与 ch1 重复的依赖行）。
- **仍开**：修复机制坐标未入 `anchors` 白名单导致的全部长文拒收回归并重跑长文；清理 ch2–5 空依赖列表；两名独立盲评复评 ≥80 仍待执行（待 blind re-score），`plan-127` 保持进行中，不标完成。

## 验收

两次完整 LLM 构建与两名独立盲评复评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3，自动门禁/稳定性全过且缺陷有回归测试。

## 事实位

`docs/plan/blind-review-fixes-3/`；确定性报告 `data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json`；LLM 复跑报告 `data/tmp/benchmarks/plan127-llm-{a,b}.json`，手稿副本 `data/tmp/plan127-book-{a,b}/`，盲评包 `data/tmp/plan127-blind/`（映射 `data/tmp/plan127-blind-mapping.json`）。

## plan-128 方法重置取代说明

plan-128 已把生成方法从「旧骨架逐条补丁」换成「参照标定的机制优先成书 + 快层断言 + 评审节点盲评」（见 `docs/plan/reference-method/plan.md`）：章节先由通用参照 brief 生成机制总览，叙事小节在前，表与图作为支撑附录；提示词/模板/配置与 `book_quality` 读数同步改写，四语料确定性前后基准均 `book_score` 100、判定门禁 11/11。

plan-127 本项范围仅保留其已列整改与长文锚点回归/既有测试（并行轨道，不重开旧式逐条补丁循环）；本项之后若仍需盲评复评，按 plan-128 评审节点协议在机制优先产物上执行，新暴露缺陷按机制缺口记录到 `reference-method` 或对应主题，不再为旧骨架增加表格/索引/模板补丁。
