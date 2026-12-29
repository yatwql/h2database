# 单章成本与规模达标（plan-149）

> **状态：已完成**

拆解单章调用/token 成本，与整书同口径可复算对比，证明 ≤1/4 后才交回 plan-128/135。

## 验收绑定

- 同架构/同配置/同计价口径：`audit/cost_audit.py` 比对两侧账目的 provider、model、display_currency 一致且无未定价调用，才标记 `comparison.comparable=true`。
- 成本门槛：单章成本 ≤ 整书成本 × 1/4（`comparison.quarter_bound`），`comparison.within_quarter=true` 且有账目或逐章模型支撑；输出保留账目 sha256 以便复算。
- 预算与停止边界：任何付费动作前写死 `max_calls`/`max_tokens`/`max_cost`，`core/controlled_run.py` 在预算不成立时零调用拒绝并退出 1。
- 无未授权付费调用；达标后才允许整书盲评。

## 当前证据

同口径复算入口（`--report` 读受控运行报告、`--whole-book-ledger` 读整书账目、`--budget` 核预算、`--out` 落证据 JSON；全项通过退出 0，否则退出 1）：

    python src/python/audit/cost_audit.py --report data/tmp/plan148-recheck83/report.json \
      --whole-book-ledger data/tmp/benchmarks/plan135-llm-a-usage.jsonl \
      --budget data/tmp/rf476-baseline/budget-1cny.json \
      --out data/tmp/plan149-cost/evidence-whole-book-run.json

第二个整书口径用同一条命令，只把 `--whole-book-ledger` 换成同书全量账目、`--out` 另存为 `data/tmp/plan149-cost/evidence-same-book-ledger.json`：

    python src/python/audit/cost_audit.py --report data/tmp/plan148-recheck83/report.json \
      --whole-book-ledger data/tmp/rf490-baseline/books/boltdb-source-code-analysis/state/llm-usage.jsonl \
      --budget data/tmp/rf476-baseline/budget-1cny.json \
      --out data/tmp/plan149-cost/evidence-same-book-ledger.json

- 单章账目：`data/tmp/plan148-recheck83/ledger.jsonl`（sha256 `412ae38c901d7d8bf52165bb848fe746b4268ecd2dda77e2263c2b971fd87aeb`），20 次调用、33,367 token、0.734857 CNY，provider `deepseek-main`、model `deepseek-v4-flash`、display_currency `CNY`、未定价 0；`data/tmp/plan148-recheck83/report.json`（sha256 `f15f96650ea17c4e01dffed87eccd51be3856226e3dd51016d8a58f16753ef0c`）`outcome=ok`、12/12 门禁、五项 acceptance 全真、零拒收草稿、零拒绝、`paid_calls=20`。
- 整书账目 A（整书单次 LLM 运行快照）：`data/tmp/benchmarks/plan135-llm-a-usage.jsonl`（sha256 `a14945c23826354b497f53b9a48d1db6743e27008009b6386573102f7a098c3a`），81 次调用、285,680 token、3.529318 CNY，同 provider/model/CNY、未定价 0；`quarter_bound=0.882329`、`ratio=0.2082`、`within_quarter=true`；规模比 `calls_ratio=0.2469`、`tokens_ratio=0.1168`。
- 整书账目 B（同书全量账目快照）：`data/tmp/rf490-baseline/books/boltdb-source-code-analysis/state/llm-usage.jsonl`（sha256 `13df8d00611643c374bd93327a94c9de35c3efbdcec3940c38100018b7eb3ded`），1,276 次调用、2,874,190 token、50.219997 CNY，同 provider/model/CNY、未定价 0；`quarter_bound=12.554999`、`ratio=0.0146`、`within_quarter=true`。
- 预算：`data/tmp/rf476-baseline/budget-1cny.json`（sha256 `d8b6864eed021af9a8343460e62c6a669de4fbe38e6f93421b5dc5f6a85e7e6f`）上限 `max_cost=1.0`、`max_calls=40`；实际 20 次、0.734857 CNY，未触限。
- 评估报告已写入每轮预算/调用/回滚条件（`core/book_eval.py --budget`，`src/python/lib/_evalpolicy.py`）；成本证明与预算闸门满足，可交回 `plan-128/135` 在离线基线修复后申请整书盲评。
