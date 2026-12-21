# plan-132：plan-128 前置收口（基准阻塞与当前样张复核）

> 版本：v0.10-dev

**状态**：已完成。

## 目标

在进入 plan-128 的最终两次 LLM 复跑与独立盲评前，收口 `book_benchmark.py` 遗留阻塞、当前样张确定性重生成与全门禁复核，核对旧书模板迁移，并给出生成契约误拒的结论。

## 范围

- 修复 `src/python/core/book_benchmark.py` 遗留阻塞并补回归测试。
- 对当前样张执行确定性重生成与全门禁复核。
- 核对旧书模板迁移与生成契约误拒结论。

## 验收

- `book_benchmark.py` 无遗留阻塞且相关测试通过。
- 当前样张确定性重生成后全门禁通过。
- 模板迁移与生成契约检查有明确结论。
- 证据写回 `docs/managements/plan.md` 的 `plan-132` 条目，解除 plan-128 前置。

## 证据

- `book_benchmark.py`：`--work-root` 创建失败由 `try/except OSError` 收束为 `ToolError`（退出码 2）；非法书容器经 `try/except OSError` 清理后抛出 `ToolError`（退出码 2，消息指向目标目录 `target`）。回归用例见 `src/test/test_core_book_benchmark.py`。
- 样例验证只限本地工作区：`books/boltdb-source-code-analysis` 不在仓库内、不随本次改动提交，报告落在已忽略的 `data/tmp/benchmarks/plan132-boltdb-deterministic.json`，不可从干净检出复现。该次确定性重生成读数：`book_score` 100、覆盖 100%、门禁 12/12（其中 `longform_rounds` 沿用既有 `state/longform-report.json` 的通过结论，不是本次确定性生成产生）、`book_quality` problems 0；该书模板版本为 8，与打包默认模板一致。
- 本次确定性复跑没有执行 LLM 生成，因此没有触发生成契约误拒，也不能作为生成契约不误拒的证据；契约结论依据 `test_lib_llm_contract.py` 的回归（含限定名/连接词误拒用例）。「LLM 复跑中复核生成契约误拒」作为残余项保留在 plan-128 与 `docs/plan/reference-method/plan.md`。
- 残余观察（不阻塞门禁）：样例长文 findings 117 条、0 errors；`narrative_ratio` 0.421，低于 `reviewer_readiness` 目标 0.45（该项只报告、不阻断门禁）；分章区间 0.332–0.49 是本书各章自身的最小/最大值，不是参照区间。
- 本地 `check_runner --mode p0`、`scripts/check-book.sh`（本地工作区样例书）与文档门禁通过。

## 事实位

`docs/archive/v0.10/rerun-prereq/`；基准工具与阻塞修复 `src/python/core/book_benchmark.py`；样例报告（本地工作区，不入库）`data/tmp/benchmarks/plan132-boltdb-deterministic.json`。
