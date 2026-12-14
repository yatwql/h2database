# CLAUDE.md

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：工具链目录的工作约定；版本与其它文档同源，由 `src/python/lib/_version.py` 的 `TOOL_VERSION` 决定

`bookwright/` 目录（通用成书工具链 + 它正在服务的这本书）的工作约定。**只放三种东西**：这一层才知道的判断
（仓库范围、验证花费、委派节奏、边界），"去哪读"的索引，以及文档里没有的机制。
命令、参数、流程步骤、门禁判据一律不在这里复述——验证命令与判据的唯一权威是
`docs/managements/testplan.md`，本文件只补一句"多大改动配多大花费"。

## 与用户沟通

- **时间一律按北京时间（UTC+8，`Asia/Shanghai`）说**：日志、CI、提交里多是 UTC，转成北京时间再报，
  并写清楚是北京时间；不写「刚刚」「3 小时前」这类相对说法。命令行取时间用 `TZ=Asia/Shanghai date`。

## 仓库范围

1. 上游源码树 —— 被分析的那棵树，与工具链目录平级，只是输入、不是工具链的一部分。
   它的路径、包前缀与分析哪些语言由 `books/<书标识>/meta/book.toml [sources]` 指明，文件后缀表由
   `data/config/base.json [sources]` 指明：本文件不记它的名字，换一本书就是把这份配置指向另一棵树，
   这里没有一行需要改。
2. 本目录 —— **通用的源码分析成书工具链**，外加它当前正在服务的那本书。
   语言适配器在 `src/python/ingest/languages/`，
   这门书用哪一个由 `base.json` 的 `suffixes` 决定；新书用 `bookctl new <目录>` 由脚手架生成。

### 边界：通用工具链，不绑定任何一本书、任何一棵源码树

- **工具链不认识具体书**。`src/python/` 里不得出现书籍专名、章节名、包前缀或源码仓专名：
  这些只是当前配置的值。词表由 `book.toml [toolchain] book_vocabulary` 声明，`check_architecture.py`
  按它逐文件判红；新增一句书名或包前缀的硬编码就是把通用工具链降级成一次性脚本。
- **工具链不认识具体源码树**。读取源码只经 `src/python/ingest/` 与 `book.toml [sources]`；
  换一本书 = 改配置 + `bookctl new`，不改代码。任何「因为上游是 X 所以特判」都算越界。
- 判据三层与三个版本各有权威：归属见 `docs/managements/testplan.md` §2.1.1，
  版本事实位与命名规则见 `docs/managements/technical.md` 的「通用性」与 §9.x。
  本文件只留两条结论：门禁阈值只能来自 `book.toml` 的书级声明（区间类优先）/ `base.json` / `style.json` /
  `books/<书标识>/baselines/` 的记录值，
  版本只认 `src/python/lib/_version.py` 的 `TOOL_VERSION`，书与源码的版本只作上下文、不参与命名。

### 门禁归属：书的检查是书的，工具链的门禁是工具链的

`make.py check` 的分组不是目录分类，是**责任边界**：

- **工具链门禁**（`--category toolchain`）：判的是这套通用工具链自己——架构约束、配置登记、
  脚本契约、版本一致、类型、可移植性、文档漂移、计划台账。工具链的 CI
  （`.github/workflows/bookwright.yml`）只跑这一组。
- **书的检查**（`content` 类）：判的是某一本书的手稿与产物——图号与图源、图注、术语、
  可读性、论断是否有据、图里的内容是否还等于它声称的源码声明。它们由这本书自己的
  入口跑：`scripts/check-book.sh` 与这本书自己的 workflow（`book-<id>-content.yml`）。
- **两组的唯一交汇点是 `make.py check` 的全集**，供本地一次跑完；CI 里永不混跑。
  往工具链 CI 里塞一条内容判定，等于让工具链对某一本书的正文负责——这正是本目录要避免的绑定。
- **形状通过 ≠ 内容正确**：图号、图注配对、引用齐全只证明图摆在合适的位置。图里的字段、方法、
  注解是否还在，由带出处标记的 `figure_facts` 判（缺成员判红，`省略：` 行是可评审的明示省略），
  它属 `content` 类，跟着书走。

## 去哪里读

| 要做什么 | 读哪里 |
| --- | --- |
| 跑命令（日常 / 验证 / 交付） | `README.md`；验证命令与档位见 `docs/managements/testplan.md` §1 |
| 按顺序完成一件事（动笔 → 交付） | `docs/manuals/how-to-use.md` |
| 门禁判据与级别 | `docs/managements/testplan.md` §2 |
| 目录结构与文件归属 | `docs/managements/folder.md` |
| 写作与格式约定 | `docs/manuals/how-to-write.md` |
| 内容组织（章节、图号、包映射） | `books/<书标识>/meta/book.toml` |
| 工具链策略（阈值、预算、基线） | `data/config/base.json`、`data/config/style.json` |
| 单项迭代的设计与计划 | `docs/plan/<topic>/`（`design.md`、`plan.md`） |

## 验证花费（这一层的事，文档里没有）

跑之前先算预算，别拿全套代替一次编辑。档位的选择依据在 testplan §1.2，这里只补纪律。

提交与推送都不必自己选档：两个钩子都跑 `--mode auto`（提交时只看暂存区），按 diff 的类别（文档 / 书籍内容 / 配置 /
测试 / 工具链 / 混合）挑那一档。手稿改动只跑内容门禁，不跑单元套件；改工具链代码才跑 p0，
混合或基础设施退回 p1。想指定档位时用 `scripts/check.sh <档位>`，档位名与每档跑哪些步骤以
`src/python/check_runner.py` 的 `MODES` 表为准，什么时候选哪一档见 `docs/managements/testplan.md` §1.2。

- **先量再跑**：`.venv/bin/python src/python/check_runner.py --estimate` 给出各档最近一次实测秒数，
  加一遍就是这一轮的预算。一轮只跑一个重活；同一 `HEAD`、干净工作区、窗口内已通过的档会被复用，
  `--force` 才重跑。
- **不手工等长命令**：超过单条命令上限（60 秒，全局交互纪律）的验证一律经
  `scripts/run-long.sh start <标签> -- <命令>` 起后台，`status` 一次收结论，不 `sleep` 轮询、
  不给命令套 `timeout=`。这条由 `check_architecture` 的 `WAIT` 判据兜住：`subprocess` 的 `timeout=`
  必须是命名常量或配置，`time.sleep` 只允许限速那一处。
- **失败只重跑那一条**：`test_report.py last` 给出只含失败模块的 rerun 命令；整套重跑不给新信息。
- **格式 churn 先清再动手**：`scripts/check-churn.sh` 列出的文件（空白差异，以及 `.py` 语法树逐字相等——
  引号归一化也算）逐个 `git checkout --` 复原，不带进提交，也不为它重跑验证。

## 发现问题就立项

发现的每件事都要落到台账上，按性质分两处，**不要只在对话里说过**：

| 性质 | 落在哪 | 编号 |
| --- | --- | --- |
| 新功能、新能力、要改设计的东西 | `docs/managements/plan.md` | `plan-N` |
| 缺陷、自审发现、文档与代码不一致、性能回退 | `docs/managements/review-findings.md` | `rf-N` |

两份文件各自规定状态词与验收怎么写，本文件不复述；这里只定归属：**先立项，再动手**（同一次改动里
先写条目、后改代码也算），做完把结论与证据写回同一条。跨性质的不拆成两条——一个缺陷带出来的
新能力，主条记在缺陷那边，能力本身在 plan 里另开一条并互相引用。

### 内容改动要回头看工具链

改手稿、书籍内容或呈现方式（图、图注、表格、章节结构、版面选择）时，**同一次改动里**再问两个问题，
并把答案写进台账：

1. **生成侧**：这类缺陷能不能在写的时候就避免？图里的名字、出处行、声明行、编号、宽度预算，凡是
   生成器能算出来的，就不该由人写对、再由门禁事后抓住。
2. **检查侧**：这类缺陷现在有没有门禁判得到？判不到就补判据；判得到但没人跑，就是门禁没接进档位。

结论只有两种落法，都要留痕：确实有缺口，按性质立 `plan-N`（生成能力）或 `rf-N`（判据缺陷）；
核对后认为不需要加强，在对应条目里写明「已核对：生成侧／检查侧无需加强，理由……」，不写等于没做。
手稿改动不改工具链是允许的，**想不起这个问题**不允许。

命令一律用 `bookwright/.venv/bin/python`，或 `scripts/python`（同一解析规则，专给临时命令用）：
本机没有 `python` 这个名字；`.venv` 是 3.11，`python3` 是系统解释器（版本与依赖都可能不同），
同一个脚本会给出不同答案而输出里看不出来；`make.py` 存在 `.venv` 时也会拒绝它。
封装脚本已由 `scripts/_python.sh` 统一解析，不要在脚本里另写一套。

## 委派与收尾

- 委派切片要小：一个子代理一批不超过 3 条改动，每多一条就多一轮它自己的全套验证。
- **归档跟着台账走**：`plan-N`／`rf-N` 结项时，迭代目录、台账那一行、变更日志里点名叫它的条目
  同一次迁进 `docs/archive/v<版本>/`（`core/docs_archive.py --topic <目录>` 默认就这么做，
  口径见 `docs/archive/README.md`）。主文档只留在办的东西——`changelog.md` 当前段近乎空是正常状态，
  发布时从归档汇编本版变更段。
- **做完先改状态，再提交**：修完的 `rf-N` 从 `review-findings.md` 的待处理移进「已修复」，证据栏写「已修复／已核销」；
  完成的 `plan-N` 从 `plan.md` 的待办移进「已完成」，其迭代目录在 `docs/plan/<主题>/` 里的状态行同步；
  概述的「在办 N 项」与分档数字跟着改。`plan_coverage` 判红两种漏更新：在待处理里写「已修复」、已移进已修复却没有证据。
- 改动做完就自己发出去：写进 `docs/managements/changelog.md`、用说明"为什么"的信息提交、推送。

## 硬性规则（编辑边界）

- 配置只存在于 `books/<书标识>/meta/book.toml`、`data/config/base.json`、`data/config/style.json`、
  `data/language/*.json`；脚本一律经 `_config` 读取。手稿只在 `books/<书标识>/manuscript/`，
  产物只在 `books/<书标识>/dist/`（两者都是生成物，手改即失效）。
- 工具链只放 `src/python/`（薄封装可放 `scripts/`）；测试只放 `src/test/`；会话产物放 `data/tmp/`。
  逐项归属以 `docs/managements/folder.md` 为准；运行工具的会话数据目录不主动写入。
- 文档与代码注释不留过程痕迹（评审过程、批次编号、带日期的计划、完成清单）；版本历史只写
  `docs/managements/changelog.md`。追踪编号（`rf-N`、`plan-N`）只属于 `docs/managements/review-findings.md`
  与 `docs/managements/plan.md`。本文件同受 `audit/traces.py` 与 `audit/doc_drift.py` 管辖。

## 提交按域拆开

一次提交只落在一个域里：工具链代码（`src/python/`、`scripts/`、`.githooks/`）、工具链测试（`src/test/`）、
工具链配置（`data/config/`、`data/language/`、`data/templates/`、`lib/_defaults/`）、工具链文档（`docs/`、
`README.md`、本文件）、书籍（`books/<书标识>/`）、基础设施（`.github/`、依赖清单）。
`core/commit_domain.py` 在 `pre-commit` 里按暂存路径判，跨域即拒绝；变更日志与文件夹地图随任何域同行。

**每个域跑哪一档、能跳过什么，唯一权威是 `docs/managements/testplan.md` §1.3**——那里还有三条顺序纪律（便宜先跑、昂贵构建只跑一次、台账改完先校验形状）——本文件只留这一条规则。
书籍域永远单独成条：改稿、重记这本书的基线、改这本书的流程，都不与工具链改动混在同一次提交里。

## 分支与版本

- `dev` 是开发分支：日常提交都落在这里；`master` 只接发布合并（发布时合并、打标签）。
- 版本号只认 `src/python/lib/_version.py` 的 `TOOL_VERSION`；清单名与标签随它走，本文件的版本头与
  其它文档一样由 `versions` 门禁比对（写错即红，不靠人记）。变更日志的当前段写正在开发的下一版，
  发布时按它的号迁出。
