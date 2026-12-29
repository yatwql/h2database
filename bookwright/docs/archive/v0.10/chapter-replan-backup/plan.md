# 重规划章节映射备份（plan-106）

> **状态：已完成**——`chapter_plan` 写回 `book.toml` 前把旧文件复制到 `tmp/generated-backup/<时间>/book.toml`，旧章节文件仍按原有备份机制保留。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**重规划章节映射备份的设计与判据**——写回前备份旧 `book.toml`，失败告警不阻断。

## 现状
重规划只备份旧章节文件，`[chapters*]` 映射被直接覆盖，误操作无法回滚。

## 动作
`ingest/chapter_plan.py` 在 `write_plan` 前备份 `book.toml` 到书内临时备份目录；备份失败给出警告但不阻断写入。

## 验收
重规划后存在旧 `book.toml` 备份；测试覆盖备份路径与 `--dry-run` 不写文件。

## 事实位
`docs/archive/v0.10/chapter-replan-backup/`。
