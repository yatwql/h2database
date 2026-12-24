# 真实响应黄金语料与离线闸门

> 状态：已完成（离线、零付费）。

- 黄金语料：`src/python/lib/_llm_golden.py` 冻结接受与拒收真实形状（必含事实缺失、越界数字、术语表占位）；`verify()` 逐条重放契约检查。
- 付费前闸门：`audit/paid_gate.py` 在离线代理与 replay 校验之外调用 `_llm_golden.verify()`，失败时 `allowed=false` 并列出 `offline LLM golden: ...`，零模型调用。
- 回归：`src/test/test_lib_llm_golden.py` 覆盖语料通过、破坏语料时付费闸门拒绝。
