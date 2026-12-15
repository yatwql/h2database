# 混合变更按域组合检查档位

> 状态：待办。台账见 `docs/managements/plan.md` 的 该计划。

1. `check_runner` 增加混合域 → 步骤并集的计划函数，保留 `auto_mode` 的单域映射。
2. 推送路径与 `run()` 接入，用例覆盖多域并集、去重与 infra 回退 `p1`。
3. `testplan.md` 与钩子注释同步。
