# CLAUDE.md

本仓库中 Claude Code 的工作约定。**只放两种东西**：这一层才知道的判断（仓库范围、工作节奏、
编辑边界、版本约定），以及“去哪读”的索引。命令、参数、流程步骤一律不在这里复述——正文在 `bookwright/`，
改了那边也不必回来同步；能写成脚本判断的（churn、重复跑门禁）已经写成脚本，规则只说脚本名。

## 仓库范围

1. `h2/` —— 当前被分析的上游源码树（H2 v2.x）。它只是输入，不是工具链的一部分：
   换一本书就把 `base.json [sources]` 指向另一棵源码树。
2. `bookwright/` —— **通用的源码分析成书工具链**，外加它正在服务的这本书（H2 内部实现分析，中文）。
   源码树、包前缀、文件后缀在 `base.json [sources]`；语言适配器在 `ingest/languages/`
   （java / python / rust / kotlin / go）；新书用 `bookctl new <目录>` 由脚手架生成。

### 边界：通用工具链，不绑定任何一本书、任何一棵源码树

- **工具链不认识具体书**。`bookwright/src/python/` 里不得出现任何书籍专名、章节名、包前缀或源码仓专名：
  这些只是当前配置的值。词表由 `base.json [toolchain] book_vocabulary` 声明，`check_architecture.py`
  按它逐文件判红；新增一句「本书」「H2」「org.h2」之类的硬编码就是把通用工具链降级成一次性脚本。
- **工具链不认识具体源码树**。读取源码只经 `ingest/` 与 `base.json [sources]`；换一本书 = 改配置 +
  `bookctl new`，不改代码。任何「因为上游是 X 所以特判」都算越界。
- **判据分三层，别混**（表见 `bookwright/docs/managements/testplan.md` §2.1.1）：工具链测试在 `bookwright/src/test/`
  只用夹具书与 mock，需要真实书的用例必须 `skipUnless` 并在用例里说明多证了什么；产物门禁在 `audit/*`
  读当前书是契约，但阈值只能来自 `base.json`/`style.json`/`data/baselines/`；某本书的内容档案属于书目录。
  发布前的内容质量对比属于书的一层，报告优先、不进门禁。
- **三个版本是三件事**（三个事实位与命名规则见 `bookwright/docs/managements/technical.md`
  的「通用性」与「分支与版本」两节，本文件只留结论）：
  工具链 `TOOL_VERSION`（`bookwright/src/python/lib/_version.py`，唯一事实位）、
  书籍版本（`bookwright/data/book/book.toml`）、被分析源码版本（ingest 读源码树）。
  发布、清单名、标签、变更日志段**只按工具链版本**；书与源码的版本只能作为上下文记录，
  不得参与命名。

## 去哪里读

| 要做什么 | 读哪里 |
| --- | --- |
| 跑命令（日常 / 验证） | `bookwright/README.md`；验证命令见 `bookwright/docs/managements/testplan.md` §1 |
| 按顺序完成一件事（动笔 → 交付） | `bookwright/docs/manuals/how-to-use.md` |
| 门禁判据与级别 | `bookwright/docs/managements/testplan.md` §2 |
| 目录结构与文件归属 | `bookwright/docs/managements/folder.md` |
| 写作与格式约定 | `bookwright/docs/manuals/how-to-write.md` |
| 内容组织（章节、图号、包映射） | `bookwright/data/book/book.toml` |
| 工具链策略（阈值、预算、基线） | `bookwright/data/config/base.json`、`style.json` |
| 单项迭代的设计与计划 | `bookwright/docs/plan/<topic>/`（`design.md`、`plan.md`） |

## 工作节奏（这一层的事，文档里没有）

**验证的花费要与改动相称。** 一次编辑的验证是秒级，不是分钟级；下面这张表就是选择依据，
不要拿全套代替它。跑之前先看表，不凭习惯。

| 改了什么 | 验证命令 | 实测 |
| --- | --- | --- |
| 一个模块/一个测试文件 | `bookwright/.venv/bin/python bookwright/src/python/check_runner.py --print-tests` 拿测试路径，再 `pytest <那些文件>` | 1–3 秒 |
| 手稿/文档 | `bookwright/scripts/check-docs.sh` | <1 秒 |
| 工具链源码 | `bookwright/scripts/check-code.sh` | 2.5–13 秒 |
| 正改着、想看当前 diff 能坏什么 | `bookwright/scripts/check-quick.sh` | ~3 秒 |
| **提交前** | `bookwright/scripts/check-fast.sh`，或让 pre-commit 钩子替你跑（p0：lint + 快门禁 + 单测） | ~80 秒 |
| **一个切片收尾** | `bookwright/scripts/check-full.sh`（= p1） | ~95 秒 |

- **重活一轮只跑一个，且先算预算。** 调用方给的超时（常见 900 秒）是**整轮回复**的上限，不是单条命令的：
  `bookwright/.venv/bin/python bookwright/src/python/check_runner.py --estimate` 给出各模式最近一次实测秒数
  （`p0` ~80、`p1` ~95、`cover` ~95、`test` 2、`docs` 0），开工前把它加一遍。钩子（p0 + p1）自己就算两个重活，
  所以同一轮里不得再叠全量或 `make.py cover`；全量（`check-full.sh`）只在一个切片收尾跑一次，迭代中途
  跑模块级用例（1–3 秒）就能给出同一个结论。**预计超过 2 分钟的一律经 `bookwright/scripts/run-long.sh`**：
  `start <标签> -- <命令>` 起一个带日志与 pid 的后台步骤并立刻返回，`status` 读结论、`stop` 收人；
  不 `sleep` 轮询、也不给命令套 `timeout`。这件事已由机制兜住，不靠记性：`check_architecture` 的
  `WAIT` 判据拦两类——`subprocess` 的 `timeout=` 必须是命名常量或配置（写死字面量判红），`time.sleep`
  只允许 `lib/_llm.py` 的限速；`check_runner.run()` 还会复用同一 `HEAD`、干净工作区、10 分钟内已通过的
  同一模式（除非 `--force`）。
- **CI 是独立任务。** 推完就回到手头的工作，本地门禁才是判据；除非操作者专门问 CI，否则不轮询。
- **红了一个用例就先重跑那一条**，不要重跑整套；`test_report.py last` 会给出只重跑失败模块的 `rerun` 命令。
- **格式 churn 先清，再动手。** 外部格式化器会改写工作区（双引号、多行展开）并把文件推过行数上限；
  见到就 `bookwright/scripts/check-churn.sh`（`git diff -w` 后差异消失的文件就是它）逐个 `git checkout --` 复原，
  不要把它带进提交，也不要为它重跑验证。
- **委派切片要小。** 一个子代理一批不超过 3 条改动；每多一条就多一轮它自己的全套验证，
  13 条一批的活单次跑到 20–30 分钟。
- **CI 是独立任务。** 推完就回到手头的工作，本地门禁才是判据；除非操作者专门问 CI，否则不轮询。
- **汇报一律用北京时间（UTC+8），写成 `HH:MM`。** 工具与子代理自己的时间戳多是 UTC ISO，引用前先换算
  （例如 `2026-11-29T06:38Z` 是北京时间 14:38），不要原样贴；跨日的要带上日期。耗时按分钟报，不报相对描述。
- **改动做完就自己发出去。** 除非另有要求：写进 `changelog.md`、用说明"为什么"的信息提交、推送。

## 硬性规则（编辑边界）

- 配置只存在于 `book.toml`、`base.json`、`style.json`、`data/language/*.json`；脚本一律经 `_config` 读取。
- 手稿只存在于 `bookwright/data/manuscript/`；产物只存在于 `bookwright/dist/`（已 gitignore，可再生）。
- 工具链只放 `bookwright/src/python/`（薄封装可放 `bookwright/scripts/`）；测试只放 `bookwright/src/test/`。
- 会话产物放 `bookwright/data/tmp/`（已 gitignore）。`.claude/` 属于运行工具的运行时数据，不主动写入。
- 证据目录（`bookwright/test-reports/`、`bookwright/data/archive/`）是日期副本，不是正文：已 gitignore，
  并由 `_config.excluded_dirs()` 从门禁排除，不得当手稿或文档判。
- 文档与代码注释不留过程痕迹（评审过程、批次编号、带日期的计划、完成清单）；版本历史只写
  `changelog.md`。追踪编号（`rf-N`、`plan-N`）只属于 `review-findings.md` 与 `plan.md`：
  其他文档与注释不得引用，标识符与文件名不得编码这些编号。`audit/traces.py` 与
  `audit/doc_drift.py` 共同保证这条，以及路径、脚本、章节、版本的漂移检查。

## 分支与版本

- `dev` 是开发分支：日常提交都落在这里；`master` 只接发布合并（发布时合并、打标签）。
- **版本号只认 `bookwright/src/python/lib/_version.py` 的 `TOOL_VERSION`**，本文件不写具体数字（写一次就多一处漂移）；
  变更日志的当前段写成 `## [<版本>] - 开发中（未发布）`，发布时由 `bookwright/src/python/core/docs_archive.py` 迁出。
  是否带 `-dev` 后缀由发布流程决定，不由本文件规定。
