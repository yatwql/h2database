# CLAUDE.md

本仓库中 Claude Code 的工作约定。**只放两样东西**：这一层才知道的判断（工作节奏、编辑边界），
以及"去哪读"的索引。命令、参数、流程步骤一律不在这里复述——正文在 `books/`，改了那边也不必回来同步。

## 仓库范围

1. `h2/` —— 当前被分析的上游源码树（H2 v2.x）。它只是输入，不是工具链的一部分：
   换一本书就把 `base.json [sources]` 指向另一棵源码树。
2. `books/` —— **通用的源码分析成书工具链**，外加它正在服务的这本书（H2 内部实现分析，中文）。
   源码树、包前缀、文件后缀在 `base.json [sources]`；语言适配器在 `ingest/languages/`
   （java / python / rust / kotlin / go）；新书用 `bookctl new <目录>` 由脚手架生成。

## 去哪里读

| 要做什么 | 读哪里 |
| --- | --- |
| 跑命令（日常 / 验证） | `books/README.md`；验证命令见 `books/docs/managements/testplan.md` §1 |
| 按顺序完成一件事（动笔 → 交付） | `books/docs/manuals/how-to-use.md` |
| 门禁判据与级别 | `books/docs/managements/testplan.md` §2 |
| 目录结构与文件归属 | `books/docs/managements/folder.md` |
| 写作与格式约定 | `books/docs/manuals/how-to-write.md` |
| 内容组织（章节、图号、包映射） | `books/data/book/book.toml` |
| 工具链策略（阈值、预算、基线） | `books/data/config/base.json`、`style.json` |
| 单项迭代的设计与计划 | `books/docs/plan/<topic>/`（`design.md`、`plan.md`） |

## 工作节奏（这一层的事，文档里没有）

**验证的花费要与改动相称。** 一次编辑的验证是秒级，不是分钟级；下面这张表就是选择依据，
不要拿全套代替它。跑之前先看表，不凭习惯。

| 改了什么 | 验证命令 | 实测 |
| --- | --- | --- |
| 一个模块/一个测试文件 | `books/.venv/bin/python src/python/check_runner.py --print-tests` 拿测试路径，再 `pytest <那些文件>` | 1–3 秒 |
| 手稿/文档 | `books/scripts/check-docs.sh` | <1 秒 |
| 工具链源码 | `books/scripts/check-code.sh` | <1 秒 |
| 正改着、想看当前 diff 能坏什么 | `books/scripts/check-quick.sh` | ~3 秒 |
| **提交前** | pre-commit 钩子（p0：lint + 快门禁 + 单测） | ~90 秒 |
| **一个切片收尾** | `books/scripts/check-full.sh` | ~2 分钟 |

- **全量测试只在一个切片收尾跑一次。** 迭代中途跑 `make.py test` 不算谨慎，算慢：它一次
  90–120 秒，而模块级用例通常 1–3 秒就能给出同一个结论。
- **一轮回复就是一个时长预算。** 调用方给的超时（常见 900 秒）是这一整轮的上限，不是单条命令的：
  同一轮里跑两次全量、或「全量 + pre-commit + pre-push」就已经超了。规则是：**一轮最多一个重活**，
  提交与推送的钩子（p0 ~90 秒、p1 ~90–120 秒）本身就算两个；要跑就跑，同一轮不许再叠全量或
  `make.py cover`。开工前先 `check_runner.py --estimate` 看实测时长（p0/p1/cover 各自的秒数），
  把它加一遍再决定做什么；超预算就先报预计时间、拆到下一轮，不用 `timeout` 赌。
- **红了一个用例就先重跑那一条**，不要重跑整套；`test_report.py last` 会给出只重跑失败模块的命令。
- **同一时刻只跑一个重活。** 预计超过 2 分钟的先说预计时间、放后台、等退出信号，不 `sleep` 轮询；
  被超时杀掉的任务会留下子进程，先 `ps` 清理孤儿再重来。**不给常规命令加自定义 `timeout`**：
  工具自己有默认值，随手 `timeout 300/600` 只会把“哪里慢”藏起来。
- **格式 churn 先清，再动手。** 外部格式化器会改写工作区（双引号、多行展开）并把文件推过行数上限；
  见到就 `git checkout -- <路径>` 复原，不要把它带进提交，也不要为它重跑验证。
- **委派切片要小。** 一个子代理一批不超过 3 条改动；每多一条就多一轮它自己的全套验证，
  13 条一批的活单次跑到 20–30 分钟。
- **CI 是独立任务。** 推完就回到手头的工作，本地门禁才是判据；除非操作者专门问 CI，否则不轮询。
- **汇报一律用北京时间（UTC+8），写成 `HH:MM`。** 工具与子代理自己的时间戳多是 UTC ISO，引用前先换算
  （例如 `2026-11-29T06:38Z` 是北京时间 14:38），不要原样贴；跨日的要带上日期。耗时按分钟报，不报相对描述。
- **改动做完就自己发出去。** 除非另有要求：写进 `changelog.md`、用说明"为什么"的信息提交、推送。

## 硬性规则（编辑边界）

- 配置只存在于 `book.toml`、`base.json`、`style.json`、`data/language/*.json`；脚本一律经 `_config` 读取。
- 手稿只存在于 `books/data/manuscript/`；产物只存在于 `books/dist/`（已 gitignore，可再生）。
- 工具链只放 `books/src/python/`（薄封装可放 `books/scripts/`）；测试只放 `books/src/test/`。
- 会话产物放 `books/data/tmp/`（已 gitignore）。`.claude/` 属于运行工具的运行时数据，不主动写入。
- 证据目录（`books/test-reports/`、`books/data/archive/`）是日期副本，不是正文：已 gitignore，
  并由 `_config.excluded_dirs()` 从门禁排除，不得当手稿或文档判。
- 文档与代码注释不留过程痕迹（评审过程、批次编号、带日期的计划、完成清单）；版本历史只写
  `changelog.md`。追踪编号（`rf-N`、`plan-N`）只属于 `review-findings.md` 与 `plan.md`：
  其他文档与注释不得引用，标识符与文件名不得编码这些编号。`audit/traces.py` 与
  `audit/doc_drift.py` 共同保证这条，以及路径、脚本、章节、版本的漂移检查。

## 分支与版本

- `dev` 是开发分支：日常提交都落在这里，版本号带 `-dev` 后缀（当前 `0.1-dev`）。
- `master` 只接收发布合并：发布时把 `dev` 合并进 `master`，去掉 `-dev`，打标签。
- 版本号的唯一定义处是 `books/src/python/lib/_version.py`；变更日志的当前段写在
  `## [<版本>] - 开发中（未发布）`，发布时由 `books/src/python/core/docs_archive.py` 迁出。
