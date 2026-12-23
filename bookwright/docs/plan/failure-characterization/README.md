# 失败特征化结论

> 状态：已完成（离线、零付费）。

## 冻结样本

- 运行目录：`data/tmp/plan144-controlled-ch3-r3/`（`ledger.jsonl`、`report.json`、`benchmark.json`）。
- 响应原文：`books/boltdb-source-code-analysis/state/llm-rejected/`；用量：`state/llm-usage.jsonl`。
- 分类工具：`src/python/audit/failure_taxonomy.py`；脱敏夹具与回归：`src/test/test_audit_failure_taxonomy.py`（内嵌脱敏夹具）、`src/test/test_audit_failure_taxonomy.py`。

## 分类结果（5 份拒收）

| 任务 | 契约问题 | 类别 | 响应字节 | completion tokens | 归因 |
| --- | --- | --- | ---: | ---: | --- |
| mechanism | missing required mechanism facts | missing_required_facts | 315 | 2046 | provider/参数侧：账单 token 远大于返回文本；保存的旧账目无 stop_reason/content_types，不能归因到提示词长度或 max_tokens 上限（2046 < 4096） |
| architecture | missing required mechanism facts (tx.rollback, tx.Check) | missing_required_facts | 1874 | 1806 | 提示词/契约：模型输出未覆盖显式 required_facts |
| architecture | citations absent (tx.go:164) | missing_citations | 1840 | 1486 | 提示词/契约：引用了未提供给该任务的坐标 |
| flows | missing required mechanism facts (tx.Check) | missing_required_facts | 2332 | 0 | 提示词/契约：模型输出漏掉必含事实 |
| tradeoffs | citations absent (22 coords) | missing_citations | 2407 | 1775 | 提示词/契约：坐标不在该任务证据集 |

## 分流与修复

- 契约/提示词闭环：required_facts 与引用集合对齐；修复后真实样本需通过离线黄金回归。
- 截断观测：LLM 用量账目已新增 `stop_reason`、`response_bytes`、`content_types` 字段（`lib/_llm.py`），后续失败可直接区分 provider 截断与契约误拒。
- 生成器/模板：无新分流，已有缺陷仍由后续修复任务跟踪。
- 复现离线报告：

```bash
.venv/bin/python src/python/audit/failure_taxonomy.py \
  --run-dir data/tmp/plan144-controlled-ch3-r3 \
  --state-dir books/boltdb-source-code-analysis/state --json
```

- 成本口径与预算检查：`src/python/audit/cost_audit.py` 支持同配置账目对比；`core/controlled_run.py` 在任何付费调用前要求显式预算上限，并在报告中记录 `acceptance`（零拒收/12 门禁/零作用域泄漏/完整评审包/零拒收拒绝），不满足即失败退出。
