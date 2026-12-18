# 重规划章节映射备份（plan-106）

> **状态：已完成**——`chapter_plan` 写回 `book.toml` 前把旧文件复制到 `tmp/generated-backup/<时间>/book.toml`，旧章节文件仍按原有备份机制保留。

## 现状
重规划只备份旧章节文件，`[chapters*]` 映射被直接覆盖，误操作无法回滚。

## 动作
`ingest/chapter_plan.py` 在 `write_plan` 前备份 `book.toml` 到书内临时备份目录；备份失败给出警告但不阻断写入。

## 验收
重规划后存在旧 `book.toml` 备份；测试覆盖备份路径与 `--dry-run` 不写文件。

## 事实位
`docs/plan/chapter-replan-backup/`。
