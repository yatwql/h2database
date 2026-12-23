# 契约与提示词闭环记录

> 状态：已完成（离线、零付费）。

## 真实拒收样本的处理结论

来源：`data/tmp/plan144-controlled-ch3-r3/` 的 5 份拒收与 `state/llm-rejected/` 原文，分类见 `docs/plan/failure-characterization/README.md`。

| 样本 | 问题 | 归类 | 处理 |
| --- | --- | --- | --- |
| mechanism（315 字节 / 2046 completion tokens） | missing required mechanism facts | 真实错误（provider 短文本/隐藏思考） | 保持拒收；用量账目已记录 stop_reason/response_bytes/content_types |
| architecture #1 | missing tx.rollback / tx.Check | 真实错误（输出确实缺事实） | 保持拒收；required_facts 覆盖校验不弱化 |
| architecture #2 | citations absent tx.go:164 | 契约误拒（坐标在任务 facts 内） | `core/longform_apply.py` 允许任务 facts 中的坐标作为证据；转绿 |
| flows | missing tx.Check | 真实错误（输出缺必含事实） | 保持拒收 |
| tradeoffs | citations absent 22 coords | 契约误拒（坐标在任务 facts 内） | 同 architecture #2；转绿 |

## 回归与边界

- `_task_citations(task)` 汇总 `anchors` 与 `facts` 中的源码坐标；任务事实之外的坐标仍被拒收（`test_core_longform_rounds.py` 覆盖）。
- 默认不自动重试；有界修复由 longform rounds 的 `--rounds` 控制并计入调用账目。
- 未弱化覆盖校验：缺失必含事实与短文本截断仍判失败。

## 验证命令

```bash
.venv/bin/python -m pytest -q src/test/test_core_longform_rounds.py src/test/test_ingest_longform_evidence.py src/test/test_audit_failure_taxonomy.py
```
