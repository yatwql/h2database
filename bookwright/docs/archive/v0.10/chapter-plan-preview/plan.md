# 章节规划预览与确认（plan-107）

> **状态：已完成**——`chapter_plan.py --dry-run` 只打印方案不写入；新增 `plan-chapters` 动作在 CLI/Web/TUI 可预览，Web 重规划按钮先弹确认。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**章节规划预览与确认的设计与判据**——`--dry-run` 只打印方案，三渠道预览与重规划确认。

## 现状
规划结果直接写回 `book.toml`，用户写入前看不到将生成哪些章。

## 动作
`--dry-run` 打印章数与每章归属；`core.actions` 与 `web`/`menu`/`tui` 增加预览入口；已有书重规划在 TUI/Web 走确认。

## 验收
预览不修改 `book.toml`；预览/重规划入口在测试中可触发。

## 事实位
`docs/archive/v0.10/chapter-plan-preview/`。
