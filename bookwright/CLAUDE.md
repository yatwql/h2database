# CLAUDE.md

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：工具链目录的工作约定；版本事实位为 `src/python/lib/_version.py` 的 `TOOL_VERSION`

本目录的工作约定。**只放三种东西**：这一层才知道的判断（仓库范围、验证花费、委派节奏、边界）、
“去哪读”的索引、文档里没有的机制。命令、参数、流程步骤、门禁判据以
`docs/managements/testplan.md` 为准，这里不复述。

## 与用户沟通

- **时间一律按北京时间（UTC+8，`Asia/Shanghai`）**：日志/CI/提交里的 UTC 先换算再报，并写明“北京时间”；
  不写“刚刚”“3 小时前”。命令行用 `TZ=Asia/Shanghai date`。

## 仓库范围与边界

- 上游源码树只是输入，不是工具链的一部分：路径、包前缀与语言由
  `books/<书标识>/meta/book.toml [sources]` 与 `data/config/base.json [sources]` 决定。
- 本目录是**通用成书工具链**，外加当前正在服务的那本书；语言适配器在
  `src/python/ingest/languages/`，按 `base.json` 的 `suffixes` 选，新书用 `bookctl new <目录>` 生成。
- **工具链不认识具体书/源码树**：`src/python/` 不得出现书籍专名、章节名、包前缀或源码仓专名
  （词表由 `book.toml [toolchain] book_vocabulary` 声明，`check_architecture.py` 判红）；
  读源码只经 `src/python/ingest/` 与 `book.toml [sources]`。
- 判据归属见 `testplan.md` §2.1.1，版本命名见 `technical.md` 的「通用性」与 §9.x。
  本文件只留结论：门禁阈值只来自 `book.toml` 书级声明（区间类优先）/`base.json`/`style.json`/
  `books/<书标识>/baselines/` 记录值；版本只认 `TOOL_VERSION`，书与源码版本只作上下文、不参与命名。

### 门禁归属

- **工具链门禁**（`--category toolchain`）判工具链自己：架构、配置登记、脚本契约、版本一致、类型、
  可移植性、文档漂移、计划台账；CI（`.github/workflows/bookwright.yml`）只跑这一组。
- **书的检查**（`content` 类）判某本书的手稿与产物：图号与图源、图注、术语、可读性、论断有据、
  图中字段与方法是否仍等于源码声明；由 `scripts/check-book.sh` 与该书自己的
  workflow（`book-<id>-content.yml`）跑。
- 两组合流只在本地 `make.py check` 全集，CI 永不混跑；往工具链 CI 塞内容判定即越界。
- **形状通过 ≠ 内容正确**：`figure_facts` 校验带出处的图内成员，缺成员判红，`省略：` 行是可评审的明示省略。

## 去哪里读

| 要做什么 | 读哪里 |
| --- | --- |
| 跑命令（日常 / 验证 / 交付） | `README.md`；档位与命令见 `docs/managements/testplan.md` §1 |
| 按顺序完成一件事（动笔 → 交付） | `docs/manuals/how-to-use.md` |
| 门禁判据与级别 | `docs/managements/testplan.md` §2 |
| 目录结构与文件归属 | `docs/managements/folder.md` |
| 写作与格式约定 | `docs/manuals/how-to-write.md` |
| 内容组织（章节、图号、包映射） | `books/<书标识>/meta/book.toml` |
| 工具链策略（阈值、预算、基线） | `data/config/base.json`、`data/config/style.json` |
| 单项迭代的设计与计划 | `docs/plan/<topic>/`（`design.md`、`plan.md`） |

## 验证花费

命令一律用 `bookwright/.venv/bin/python` 或 `scripts/python`（同一解析规则；本机没有 `python`，
`python3` 是系统解释器，版本与依赖不同；封装脚本已由 `scripts/_python.sh` 统一解析）。

- 提交与推送的钩子都跑 `--mode auto`，按 diff 类别挑档；想指定时用 `scripts/check.sh <档位>`。
  档位定义与三类顺序纪律（便宜先跑、昂贵构建只跑一次、台账先校验形状）见 `testplan.md` §1.2/§1.3。
- **先量再跑**：`src/python/check_runner.py --estimate` 给出各档最近实测秒数；一轮只跑一个重活；
  同一 `HEAD`、干净工作区、窗口内已通过的档会被复用，`--force` 才重跑。
- **不手工等长命令**：超过单条命令上限（60 秒）的验证一律经 `scripts/run-long.sh start <标签> -- <命令>`
  后台执行，`status` 一次收结论；不 `sleep` 轮询、不给命令套 `timeout=`（由 `check_architecture` 的
  `WAIT` 判据兜底：`timeout=` 必须是命名常量或配置，`time.sleep` 只允许限速一处）。
- **失败只重跑那一条**：`test_report.py last` 给出只含失败模块的 rerun 命令。
- **格式 churn 先清再动手**：`scripts/check-churn.sh` 列出的文件（空白差异或 `.py` 语法树逐字相等）逐个
  `git checkout --` 复原，不带进提交，也不为它重跑验证。
- **提交按域拆开**：六个域与路径见 `testplan.md` §1.2 表；`core/commit_domain.py` 在 `pre-commit`
  按同表判暂存路径，跨域即拒绝；变更日志与文件夹地图可随域同行。书籍域永远单独成条，不与工具链混提交。

## 减少返工（生成器整改纪律）

- 每批改动先在上一轮稿件副本上离线回放，检查删句数、步骤缺失、图表数字变化；diff 不过关不进付费重建。
- 一轮只改一类（去重 / 图示 / 模板事实分开），避免分数回退无法归因。
- 把评审 Top 缺陷逐条落成确定性判据与回归，让门禁先红再改代码。
- 每批单独按域提交并留 change manifest（文件、预期影响、验证命令）；manifest 记在提交说明或临时笔记，
  不写进文档与代码注释；回退只 revert 单批。
- 付费重建只在确定性门禁、定向回归、旧稿回放三项全绿后启动。

## 发现问题就立项

发现的每件事都要落到台账，不要只在对话里说过：新功能/能力/设计改动记 `docs/managements/plan.md`
的 `plan-N`；缺陷/自审发现/文档与代码不一致/性能回退记 `docs/managements/review-findings.md` 的 `rf-N`。
两份文件各自规定状态词与验收，本文件不复述。**先立项，再动手**（同一次改动里先写条目后改代码也算），
做完把结论与证据写回同一条。一个缺陷带出的新能力以缺陷为主条，能力另开 plan 并互相引用。

### 内容改动要回头看工具链

改手稿、书籍内容或呈现方式（图、图注、表格、章节结构、版面选择）时，**同一次改动里**回答并把答案写进台账：

1. **生成侧**：这类缺陷能否在生成时避免？图里的名字、出处行、声明行、编号、宽度预算，凡是生成器能算出
   的，不该由人写对再由门禁事后抓。
2. **检查侧**：现有门禁判不判得到？判不到就补判据；判得到但没人跑，就是门禁没接进档位。

有缺口按性质立 `plan-N`（生成能力）或 `rf-N`（判据缺陷）；认为无需加强，在对应条目写明
「已核对：生成侧／检查侧无需加强，理由……」，不写等于没做。手稿改动不改工具链可以，**想不起这个问题**不行。

## 委派与收尾

- 委派切片要小：一个子代理一批不超过 3 条改动，每多一条就多一轮它自己的全套验证。
- **归档跟着台账走**：`plan-N`／`rf-N` 结项时，迭代目录、台账那一行、变更日志里点名叫它的条目同一次迁进
  `docs/archive/v<版本>/`（`core/docs_archive.py --topic <目录>` 默认如此，口径见
  `docs/archive/README.md`）。主文档只留在办项；`changelog.md` 当前段近乎空是正常状态，发布时从归档汇编。
- **做完先改状态，再提交**：修完的 `rf-N` 从待处理移进「已修复」，证据写「已修复／已核销」；完成的
  `plan-N` 从待办移进「已完成」，迭代目录状态行同步，概述「在办 N 项」与分档数字跟着改。
  `plan_coverage` 会拦在待处理写「已修复」、已移进却无证据、重排或中插已完成行；已完成／已修复行只追加到表尾，
  归档按原序搬移。
- 改动做完自行按域提交并写入 `docs/managements/changelog.md`（说明“为什么”）；**推送合并分批**，
  不默认每次提交都推送，避免重复 pre-push 门禁。

## 硬性规则（编辑边界）

- 配置只存在于 `books/<书标识>/meta/book.toml`、`data/config/base.json`、`data/config/style.json`、
  `data/language/*.json`，脚本一律经 `_config` 读取。手稿只在 `books/<书标识>/manuscript/`，
  产物只在 `books/<书标识>/dist/`（生成物，手改即失效）。
- 工具链只放 `src/python/`（薄封装可放 `scripts/`），测试只放 `src/test/`；临时产物按归属放：
- **测试、调试、脚手架、回放与评估一律不得写入或创建 `books/` 下任何目录/文件**（包括临时书、`books/<新书>` 脚手架、手稿、基线与产物）；一切隔离副本、回放与评估证据只放 `data/tmp/` 或系统临时目录，书籍自身写入只由正式 `build/analyze` 执行。测试进程由 `BOOK_TEST_GUARD` 写守卫与 `conftest` 对 `books/` 全树的会话快照强制作出限制并检测；污染生产即阻断提交。
  工具链/树级进 `data/tmp/`，书籍专属进 `books/<书标识>/tmp/`，逐项以 `docs/managements/folder.md` 为准；
  运行工具的会话数据目录不主动写入。
- 文档与代码注释不留过程痕迹（评审过程、批次编号、带日期计划、完成清单）；版本历史只写
  `docs/managements/changelog.md`；追踪编号（`rf-N`、`plan-N`）只属于 `review-findings.md` 与 `plan.md`。
  本文件同受 `audit/traces.py` 与 `audit/doc_drift.py` 管辖。

## 分支与版本

- `dev` 是开发分支，日常提交落在这里；`master` 只接发布合并（发布时合并、打标签）。
- 版本号只认 `src/python/lib/_version.py` 的 `TOOL_VERSION`，清单名与标签随它走；本文件版本头与其它文档由
  `versions` 门禁比对。变更日志按「完成即归档」走：当前段只留在办，已完成条目随台账行迁进
  `docs/archive/v<版本>/`，发布时从归档汇编本版变更段（口径见 `docs/archive/README.md`）。
