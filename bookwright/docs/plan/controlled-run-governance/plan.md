# 受控单章运行与批次预算治理（plan-144）

> **状态：进行中**
>
> 版本：v0.10-dev
> 定位：不靠人工逐次确认，也不靠付费整书试错；一次授权、单章调用、失败即停、账目可查。

## 现状

- `book_benchmark`/`paid_gate`/LLM 调用守卫支持通用 `--chapter` 作用域与预算/失败账目；超预算或失败前置零调用，单次失败不自动重试并记账。
- `core/controlled_run.py` 提供批次脚本：离线门禁→受控单章运行→12/12 门禁检查→自包含评审包→报告/账目落盘，支持 `run-long` 后台一次收结论。
- 当前阻塞点：授权单章运行实测 12 次调用、97,274 token、0.986 元、12/12 门禁、只改目标章、零作用域泄漏，仍有 5 份草稿契约拒收；成本约为整书基线 2.007 元的 49%，未达 ≤1/4，零拒收切片与成本比分别由 `plan-147/149` 验收。

## 动作

1. `book_benchmark`/`paid_gate` 的通用 `--chapter` 章作用域只允许目标章产生 LLM 调用，其余章节保持原稿或确定性快照；报告显式记录作用域与受影响文件。
2. 预算闸门按 token/金额/调用次数设上限（配置/JSON，不写死书），超限拒绝；单次失败不自动重试；需要新授权时给出明确账目和失败原因。
3. 批次脚本一条命令完成离线门禁→受控目标章运行→12/12 门禁检查→评审包生成→报告落盘；支持 `run-long` 后台运行与一次 status 收结论，不 sleep 轮询。
4. 每次调用记录作用域、章节、token、金额、耗时、拒收草稿和门禁结果到 `data/tmp/` 报告；测试覆盖拒绝路径不触发付费调用。

## 验收

- 单章运行只改变目标章，成本显著低于整书（目标 ≤ 整书的 1/4，实测记录）；超预算/失败前置时 `paid_gate` 拒绝且零调用。
- 批次脚本在临时树副本可重复执行，报告、评审包、退出码与账目一致；相关单测、`ruff`、架构/文件长度/文档/计划门禁通过。
- 文档登记 `testplan.md`/参数参考；本项本身不产生未经授权的付费运行。

## 前置

`plan-142`（单章生成能力）、`plan-143`（评审包协议）；复用 `plan-141` replay 闸门。

## 事实位

`docs/plan/controlled-run-governance/`、`src/python/core/book_benchmark.py`、`src/python/audit/paid_gate.py`、`src/python/core/controlled_run.py`、`src/python/core/run_long.py`、`docs/managements/testplan.md`、`data/tmp/benchmarks/`。
