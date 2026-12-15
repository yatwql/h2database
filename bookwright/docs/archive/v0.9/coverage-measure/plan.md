# 覆盖率量测与测试步骤合并

> 状态：已完成。台账见 `docs/managements/plan.md` 的 该计划。

1. 已接入并行覆盖率量测：`pytest-cov` + xdist（`-n --dist loadfile`，worker 数取
   `test_workers`），会话结束合并各 worker 的数据；没有 `pytest-cov` 时退回串行
   `coverage run`。完整快档的逐文件读数与串行一致。
2. junit 报告不动（`tests` 步仍是原命令），`order` 的借用照旧；判定的文件集仍是变更集。
3. 用例（`test_lib_coverage_scope.py`）与 `testplan.md` 已同步；`requirements-dev.txt`
   加了 `pytest-cov` 的钉版。
