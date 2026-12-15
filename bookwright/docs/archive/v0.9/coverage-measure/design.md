# 覆盖率量测与测试步骤合并

> 状态：已完成。计划与验收只在 `docs/managements/plan.md` 的该计划。

带 `src/python/**` 改动的推送在 `tests` 之后又追加 `cover-changed`，同一次套件跑两遍，
后一遍还是串行量测。落地：覆盖率量测按 `tests` 同一并行规则运行——`pytest-cov` 启动
xdist worker（`-n --dist loadfile`，worker 数取 `test_workers`），会话结束把各 worker 的
数据合并成一份；完整快档上逐文件读数与串行测量一致（227 个文件，0 处差异），
`coverage report` / `coverage json` 的读者不变。没装 `pytest-cov` 时退回串行的
`coverage run`。判定仍只收窄到变更文件，每文件棘轮与下限不变，`tests` 步的 junit
报告也没有改动。
