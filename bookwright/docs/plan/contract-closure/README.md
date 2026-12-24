# 契约与提示词闭环记录

> 状态：已完成（离线、零付费）。

## 真实拒收样本的处理结论

来源：`data/tmp/plan144-controlled-ch3-r3/` 的 5 份拒收与 `state/llm-rejected/` 原文，分类见 `docs/plan/failure-characterization/README.md`。

| 样本 | 问题 | 归类 | 处理 |
| --- | --- | --- | --- |
| mechanism（315 字节 / 2046 completion tokens） | missing required mechanism facts | 契约缺陷（clean_reply 被书默认 220 字符截断） | 调整契约优先级：书默认之后应用内置任务上限，mechanism 恢复 1600；提示词顶部重申必含事实 |
| architecture #1 | missing tx.rollback / tx.Check | 真实错误（输出确实缺事实） | 保持拒收；required_facts 覆盖校验不弱化 |
| architecture #2 | citations absent tx.go:164 | 契约误拒（坐标在任务 facts 内） | `core/longform_apply.py` 允许任务 facts 中的坐标作为证据；转绿 |
| flows | missing tx.Check | 真实错误（输出缺必含事实） | 保持拒收 |
| tradeoffs | citations absent 22 coords | 契约误拒（坐标在任务 facts 内） | 同 architecture #2；转绿 |

## 回归与边界

- `_task_citations(task)` 汇总 `anchors` 与 `facts` 中的源码坐标；任务事实之外的坐标仍被拒收（`test_core_longform_rounds.py` 覆盖）。
- 默认不自动重试；对可修复契约问题（必含事实缺失、越界数字、句末边界）允许一次有界修复调用，计入调用账目与预算；账目以最终草稿状态统计未解决拒收，同时保留 `rejected_attempts` 记录尝试拒收。
- 有界修复由 `_llm_contract.repair_needed`/`repair_prompt` 统一驱动，生成入口与长文审稿入口共用同一规则。
- 未弱化覆盖校验：缺失必含事实仍判失败；mechanism 的 220 字符误截断已从契约优先级修复。
- 必含事实在机制/架构/流程/取舍提示词顶部再次逐字列出，减少长提示词尾部被忽略。

## 后续真实样本复核

| 样本 | 问题 | 归类 | 处理 |
| --- | --- | --- | --- |
| architecture | missing tx.stats.WriteTime / tx.Check | 真实错误（输出确未包含必含事实） | 保持拒收；提示词顶部已重申必含事实；不弱化覆盖校验 |
| architecture | missing tx.stats.RebalanceTime / SpillTime / tx.meta.root.root / tx.meta.freelist / WriteTime | 真实错误 | 保持拒收 |
| flows | missing tx.rollback | 真实错误 | 保持拒收 |
| section | numbers absent from the facts: 12 | 真实错误（源字段数并非 12） | 保持拒收；中文 section 提示词补充“不得统计 facts 未给出的数量” |

## 验证命令

```bash
.venv/bin/python -m pytest -q src/test/test_core_longform_rounds.py src/test/test_ingest_longform_evidence.py src/test/test_audit_failure_taxonomy.py
```
