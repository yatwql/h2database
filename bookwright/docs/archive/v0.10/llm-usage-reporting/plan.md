# LLM 用量与费用：调用汇总、会话累计与退出日志（plan-110）

> **状态：已完成**——每次 LLM 动作都汇报本次 token 与费用；TUI/Web 显示启动以来累计；应用退出时把启动到结束的用量写入日志末行。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**LLM 用量与费用汇报的设计与判据**——动作汇总、会话累计、账本游标与退出日志。

## 现状
LLM 调用只在 `analyze`/`replan-chapters`/`llm-ask` 的部分路径输出用量，`plan-chapters` 没有汇总；TUI/Web 只显示今日花费，看不到本次启动累计；退出时日志没有整场会话的用量行。

## 动作
`actions.run` 为 LLM 用量动作（`LLM_USAGE_ACTIONS`：显式 LLM 动作加可能经 `ingest_prose` 花费 token 的 `analyze`；UI 徽标仍只标 `LLM_ACTIONS`）在选中书的上下文内取用量游标，返回文本末尾追加 `summary_rows` 汇总（已有 `LLM：` 行则不重复）；`lib/_llm.py` 提供 `session_start/session_track/session_rows/session_totals/session_compact/session_summary/log_session_usage`，按本次活动触达的每本书 `llm-usage.jsonl` 游标累计（切书或 Web 按请求选书时登记新账本）并包含子进程调用，配置缺失安全降级；`settings.summary` 暴露 `llm_session` 供 TUI 头部显示；Web 页面与服务端初始文本、`GET /api/usage`（compact/full/totals）及 JS 刷新展示会话累计；TUI/Web/CLI 在选书后调用 `session_start()`，退出 `finally` 调用 `log_session_usage()` 追加含 token（入/出）与估算费用的 INFO 日志行。

## 验收
`plan-chapters` 等 LLM 动作输出以 token 与费用汇总行结尾且不重复；TUI 头部与 Web 页/接口显示 `本次启动` 累计；TUI/Web/CLI 退出后日志末行含 `LLM 本次应用启动到结束：…`（0 次调用也含 0 token 与费用）；相关测试、`ruff`、架构/计划覆盖/文档门禁通过。

## 事实位
`docs/archive/v0.10/llm-usage-reporting/`；实现见 `src/python/lib/_llm.py`、`src/python/core/actions.py`、`src/python/core/settings.py`、`src/python/app/tui.py`、`src/python/app/web.py`、`src/python/app/cli.py`。
