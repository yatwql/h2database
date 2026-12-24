# 单章成本与规模达标（plan-149）

> **状态：进行中**

拆解单章调用/token 成本，与整书同口径可复算对比，证明 ≤1/4 后才交回 plan-128/135。

## 验收绑定

- 同架构/同配置/同计价口径：`audit/cost_audit.py` 比对两侧账目的 provider、model、display_currency 一致且无未定价调用，才标记 `comparison.comparable=true`。
- 成本门槛：单章成本 ≤ 整书成本 × 1/4（`comparison.quarter_bound`），`comparison.within_quarter=true` 且有账目或逐章模型支撑；输出保留账目 sha256 以便复算。
- 预算与停止边界：任何付费动作前写死 `max_calls`/`max_tokens`/`max_cost`，`core/controlled_run.py` 在预算不成立时零调用拒绝并退出 1。
- 无未授权付费调用；达标后才允许整书盲评。
