# 目录更名 `bookwright/` → `bookwright/`：计划

> 定位：`plan-34` 的执行计划。现状与验收在 `../../managements/plan.md`；本文只记怎么落地、按什么顺序验。

## 为什么是单独一片

更名是机械改动，但覆盖面广：269 个文件里出现 `bookwright/`（261 个在目录内），203 处在 Python 里，
另有 `.githooks/`、`.github/workflows/`、`pyrightconfig.json`、`.gitignore`、`CLAUDE.md` 与全部管理文档。
任何一处漏改都不会立刻报错——它会在下一次钩子、下一次 CI、或 `bookctl new` 生成的新书上才炸。

## 步骤

1. `git mv books bookwright`，先只做这一步，让 `git status` 显示为纯重命名（便于回滚与 review）。
2. 改路径解析入口：`lib/_config.py` 的书目发现、`scripts/bookctl` 的脚手架目标、`run-long.sh`/`check*.sh` 的相对路。
3. 全仓替换其余引用（代码字面量、配置相对路径、文档、钩子、CI、pyright、gitignore）。
4. 逐道门禁复核，最后跑一次 `release.py status` 与 `bookctl new`（新书要在新目录树下构建成功）。

## 每步怎么验

- 第 1 步：`git status --short` 只有重命名条目；`git log --follow` 仍能追到旧文件。
- 第 2–3 步：`grep -rIl 'bookwright/'` 只应命中历史归档与 `.git`（归档是日期副本，不改）。
- 第 4 步：两次 `make.py build` 无改动、`check-code`/`check-docs`/`check_architecture`/`doc_drift`/`file_length` 绿、
  `.githooks/pre-commit` 与 `pre-push` 正常触发、CI 三个 job 路径正确。
