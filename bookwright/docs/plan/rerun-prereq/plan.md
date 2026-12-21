# plan-132：plan-128 前置收口（基准阻塞与当前样张复核）

> 版本：v0.10-dev

**状态**：待办。

## 目标

在进入 `plan-128` 的最终两次 LLM 复跑与独立盲评前，收口 `book_benchmark.py` 遗留阻塞、当前样张确定性重生成与全门禁复核、旧书模板迁移与生成契约误拒检查。

## 范围

- 修复 `src/python/core/book_benchmark.py` 遗留阻塞并补回归测试。
- 对当前样张执行确定性重生成与全门禁复核。
- 核对旧书模板迁移与生成契约误拒结论。

## 验收

- `book_benchmark.py` 无遗留阻塞且相关测试通过。
- 当前样张确定性重生成后全门禁通过。
- 模板迁移与生成契约检查有明确结论。
- 证据写回 `docs/managements/plan.md` 的 `plan-132` 条目，解除 `plan-128` 前置。

## 事实位

`docs/plan/rerun-prereq/`；基准工具与阻塞修复 `src/python/core/book_benchmark.py`；当前样张报告 `data/tmp/benchmarks/`。
