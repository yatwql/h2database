# 盲评暴露的算法深度、模板与契约残余整改（plan-127）

> **状态：进行中**——双盲评分暴露的机制深度、模板重复、契约误拒与一致性误判已修复并带回归测试；独立盲评复评 ≥80 与下一次完整 LLM 复跑确认待执行。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**盲评暴露缺陷的修复状态与残余**。

## 现状

独立双盲评分 A/B 均为 64/95（约 67.4/100，低于 80）：单维下限已满足，但算法/状态机深度不足（`freelist` pending/release/rollback、node split/rebalance/spill、`DB.mmap` 增长、inline bucket 仅点名）、模板句/重复块偏高、`Open` 失败分支断言错误与 ch-5 断引用、表格/引文中词截断与空标题；自动侧 `longform_rounds` 误拒真实标识符、`book_consistency` 把正常「共同构成」判为模板句、生成草稿拒收 18/78 与 9/81。

当前已落地：`ingest/mechanism_dossier.py` 从多跳/私有调用链、不变量/失败与完整方法摘录生成机制/状态机档案并接入确定性证据/提示词（含 `freelist.pending/release/rollback`、`node.split/rebalance/spill`、`DB.mmap/grow`、inline bucket、`Tx.Commit` 写路径、`Cursor.seek/search`）；`_base.resolve_paths` 记录中间 `steps`，Go 适配器补 `var x = &T{}`/`x = &T{}` 绑定使私有/helper 链可解析；提示词与确定性文案不再断言「各步失败都 close」；契约侧接受事实命名空间限定名（`DB.Begin`、`freelist.pending`）与事实/摘录引用，收窄「只有」等误报并仍拒绝 `仅为…入口`/未证实清理断言；`book_consistency` 改用共享模板句模式并新增空标签/`:—`/未证实清理/单位表降序/最大类型与文件断言/跨章归属检查；表格按规模降序、导读排名单调、最小包按行数、跨章索引列全主责章；截断改边界裁剪（`50% bu` 等消除）并修正英文句号后空格；机制档案坐标/符号并入长文任务 `anchors`/`symbols`（`_mechanism_terms` 与回归测试）；确定性五语料基准均 `book_score` 100、覆盖 100%、门禁 11/11（boltdb 6 章/2,792 非空行/机制 279/279、多跳 127，Rust 3,516 非空行、C 1,134，retype 2,857）。

## 动作

- 用下一次完整 `--generate llm` 复跑确认长文不再拒收与生成契约残余误拒（如 `sort.Interface`/`CLI`、`之首`/`MVCC`/`meta.pageSize`）。
- 由独立盲评者按 rubric 对当前书稿复评并记录；新缺陷按机制缺口记录到 `reference-method` 或对应主题。

## 验收

两次完整 LLM 构建与两名独立盲评复评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3，自动门禁/稳定性全过且缺陷有回归测试。

## 事实位

`docs/plan/blind-review-fixes-3/`；确定性报告 `data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json` 与 `data/tmp/benchmarks/plan129-{before,after}-{boltdb,c,rust,retype,h2}.json`；LLM 复跑报告 `data/tmp/benchmarks/plan127-llm-{a,b}.json`，手稿副本 `data/tmp/plan127-book-{a,b}/`，盲评包 `data/tmp/plan127-blind/`。

## plan-128 方法重置取代说明

plan-128 已把生成方法换成「参照标定的机制优先成书 + 快层断言 + 评审节点盲评」（见 `docs/plan/reference-method/plan.md`）：章节先由通用参照 brief 生成机制总览，叙事小节在前，表与图作为支撑附录；提示词/模板/配置与 `book_quality` 读数同步改写。plan-127 范围保留其整改与长文锚点回归/既有测试；后续盲评复评在机制优先产物上按 plan-128 协议执行，不再为旧骨架增加表格/索引/模板补丁。
