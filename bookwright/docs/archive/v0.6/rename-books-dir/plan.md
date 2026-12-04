# 工具链目录更名 `books/` → `bookwright/`

> 定位：本主题**已落地**。结论与验收摘要只在 `../../managements/plan.md` 的「已完成」表；
> 本文只留可复用的执行口径。

## 现状

工具链目录名 `books/` 已改为 `bookwright/`：`git mv` 之后统一替换了代码字面量、脚本相对路、
配置、钩子与 CI、全部管理文档；`bookctl new` 在新建树下可构建，门禁在新路径下全绿。
归档目录（`docs/archive/`）是日期副本，不参与更名。

## 复核口径（换目录名时照此执行）

1. 先只做 `git mv`，让 `git status --short` 是纯重命名条目，`git log --follow` 仍能追到旧文件。
2. 再改路径解析入口：`lib/_config.py` 的书目发现、`scripts/bookctl` 的脚手架目标、`run-long.sh` 与 `check*.sh` 的相对路。
3. 最后全仓替换其余引用，`grep -rIl '<旧名>/'` 只应命中归档与 `.git`。
4. 逐道门禁复核，并跑一次 `bookctl new`：新书必须能在新树下构建。

## 回退

`git mv` 是纯重命名，回退即反向 `git mv` + 恢复替换前的引用；不涉及数据迁移。
