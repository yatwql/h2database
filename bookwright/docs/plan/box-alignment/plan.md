# 框线列对齐工具与棘轮：实施计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；设计取舍见同目录的 `design.md`，台账条目是 `plan-55`

## 现状

全书「墙体错列」读数 0 行；维持这个 0 的是一次性驱动脚本，不在工具链里，检查侧只有读数没有棘轮。

## 动作

1. `manuscript/align_boxes.py`：`--check` / `--write` / `--chapter`，重排逻辑与现有驱动一致（顶边定列、
   只动空白、CJK 记 2）。与 `_mdfigures` 的围栏判定共用一处，不另写围栏解析。
2. `readability` 的该读数接进 `books/<书标识>/baselines/`（每文件计数，只许降），并接进内容档位。

## 验收

- `align_boxes.py --check` 的读数与 `readability` 一致；`--write` 后该章读数为 0 且 `git diff -w` 为空
- 棘轮在读数上涨时判红、下降时提示收紧
- 用例：只动空白、格宽不足的围栏被跳过并列出、重复运行幂等
