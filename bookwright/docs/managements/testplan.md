# 质量标准与测试计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**判据与验证命令的唯一权威**——每道门禁判什么、到什么级别、怎么跑；
> 不写实现结构（看 `technical.md`），也不写写作规则（看 `../manuals/how-to-write.md`）。

## 1. 权威验证流程

### 1.1 入口与命令

日常只用一个入口，不靠手工按顺序调用脚本：

```bash
python bookwright/src/python/make.py check      # 全部门禁（不写产物）
python bookwright/src/python/make.py build      # cover 统计 + 合并 md + HTML + 当日归档
python bookwright/src/python/make.py test       # 工具链单元测试（bookwright/src/test）
python bookwright/src/python/make.py doctor     # 可选依赖检查（pandoc / playwright / pypdf）
```

常用参数：`--only NAME[,NAME]`、`--skip NAME[,NAME]`、`--timings`（总计行）、`--keep-going`；每步结束都会打印 `ok 名称（耗时s）`。

最终交付 PDF / EPUB 时：

```bash
python bookwright/src/python/make.py deliver    # 逐步骤跑交付组；成员见 make.py 的 GROUPS、次序见 STEPS
python bookwright/src/python/make.py print      # print_pdf（渲染 + 写回目录链接目标）+ verify_print（同一套 PDF 判据）
```

PDF 生成较慢；日常编辑只要求 `make.py check` + `make.py build` 通过。

需要留下证据时用报告器（不走 `make.py`，它自带保留窗口）：

```bash
python bookwright/src/python/test_report.py run     # 跑快档并写 bookwright/test-reports/<时间戳>/
python bookwright/src/python/test_report.py last    # 解出最新报告的失败用例 + 只重跑这些模块的命令
python bookwright/src/python/test_report.py perf    # 各步骤近期耗时与回退提示
```

CI（`.github/workflows/bookwright.yml`）自动执行 lint、单元测试、工具链门禁、慢档与交付构建：
`lint` 跑 ruff 与 `fast-gates`，`fast` 在两个 Python 版本上跑 `tier_fast` 全集，`gates` 在 `master`
与 `v*` 标签上 `make.py build` 后跑 `--category toolchain`，`slow` 与 `deliver` 只在 `master`／标签上跑；
workflow 按分支与标签条件挑 job，不调用 `check_runner.auto_mode()`。`dev` 推送也触发
lint／fast／windows 三个 job（重活仍在 master 与标签上）；另有一个 `windows-latest` job
实跑 `scripts/bookctl.ps1`、`scripts/launch.ps1` 与 `scripts/check.ps1 p0`——`.ps1` 包装器不执行就没有证据，它与
`.sh` 的等价性只能靠这一步验。

### 1.2 交付分档

同一套门禁按"什么时候跑"分档：本地 pre-commit / pre-push 钩子经 `check_runner` 的 `MODES` 选档并执行；
CI（`.github/workflows/bookwright.yml`）用静态 job 与分支/标签条件执行同一批命令，不调用 `auto_mode()`。
**每档跑哪些步骤只写在 src/python/check_runner.py 的 `MODES` 表里**，`ALIASES` 表只给它起别名
（映射见 `technical.md` §4.6）；本节记的是什么时候选它、怎么调用，不复述步骤清单——改档位就是改那一张表。
档位与 §2.1 的**门禁级别**是两个轴：档位决定跑多少；是否阻塞由 `make.py check` 的 `verify` 组与脚本
退出码决定（见 §2.1）。

| 档 | 触发 | 本地命令 |
| --- | --- | --- |
| `p0` | 提交工具链代码（`pre-commit` 按 `--mode auto --staged` 选到它） | `scripts/check.sh p0` |
| `p1` | 合入 master / 发布前 | `scripts/check.sh p1` |
| `p2` | 打版本标签 | `scripts/check.sh p2`（含 `cover` 一步：量一次覆盖率并渲染 `test-coverage.md`） |

各档实测秒数用 `--estimate` 取（src/python/check_runner.py）：它读耗时历史里每一档最近一次的实际耗时（该档从头跑到尾的秒数），不是各步耗时之和。`quick` 另有单步上限 300 秒：比它慢的一步在 `quick` 下会超时而失败、在 `p1` 下能过——那是等待上限，不是判据放宽。

**五个域各有专属档（代码域落到 `p0`），第六个域（基础设施）退回 `p1`；提交与推送同一套判断**：`pre-commit` 与 `pre-push` 都调 `--mode auto`，提交时只看**暂存区**（`--staged`）。域到模式的对应在 check_runner.py 的 `path_scopes()`／`auto_mode()`／`domain_mode()` 里，下表写的是这套映射读出来是什么；**量级不写在这里**，各档实测秒数唯一来源是 `--estimate`（它读每一档最近一次从头跑到尾的秒数，不是各步之和）：

> 推送时每步限时默认 3600 秒（`BOOK_PUSH_TIMEOUT_S` 可覆盖）；提交门禁仍是 1800 秒。用例里起的运行器（`BOOK_TEST_MODE=1`）与已在覆盖率里的运行不再追加 `cover-changed`。**覆盖率在推送默认关**：只有 `BOOK_COVERAGE_PUSH=1` 或 `check_runner --coverage` 才在推送时量；一旦开启就与 `tests` 合并为一次带覆盖率+junit 的量测（`cover-changed` 只判已有数据，`make.py cover --changed --judge-only`）。发版档的 `cover` 步始终执行。`p1`/`mixed` 的只读门禁与量测套件按相位并行（相位表由运行器加载）。

| 域 | 路径 | 档位（`--mode` 的取值） |
| --- | --- | --- |
| 工具链代码 | `src/python/`、`scripts/`、`.githooks/` | `--mode p0` |
| 工具链测试 | `src/test/` | `--mode tests` |
| 工具链配置 | `data/config/`、`data/language/`、`data/templates/`、`src/python/lib/_defaults/` | `--mode config` |
| 工具链文档 | `docs/`、`README.md`、`CLAUDE.md` | `--mode docs` |
| 书籍 | `books/<书标识>/`（手稿、`meta/`、`baselines/`、`state/`）、`data/snapshots/` | `--mode manuscript` |
| 基础设施 | `.github/`、依赖清单 | 退回 `--mode p1`（非专属域） |

推送时由 `--mode auto` 按**变更类别**选档：单个域走该域窄档，多个已知域按域取步骤并集（代码域用 `p0`，按步骤名去重；提交时的暂存区跨域由 `pre-commit` 直接拒绝，多域退回 `p1`），认不出含基础设施/未知域就退回 `p1`。每条改动集能拆到哪个域、那个域在提交时该跑哪几步，写在 §1.3；不要在这里再列一份「跑什么」，否则它和 `MODES` 只会有时差。

### 1.3 按域的质量控制

一次提交只落在一个域里（`core/commit_domain.py` 在 `pre-commit` 里判，只看暂存路径），
每个域跑自己的那一档，不替别的域付钱：

| 域 | 提交前必跑 | 不必跑 |
| --- | --- | --- |
| 工具链代码 | `--mode auto` 落到 `p0`：`lint`（ruff 全量 `src/python` + `src/test`）、`fast-gates`（architecture、script_contract、style_schema、llm_policy、versions、file_length、traces、portability）、`tests`（整条 `tier_fast` 套件）；推送开启覆盖率时另加 `cover-changed`（提交时 `--staged` 不跑） | 内容门禁、成书产物；文档漂移、归档、计划覆盖与交付产物门禁 |
| 工具链测试 | `lint-changed`（改动 `.py` 的 ruff）与 `tests-changed`（改动测试文件对应的 pytest 模块，`tier_fast` 过滤；`test_check_runner_flow` 在排除表 `SPAWNING_TESTS` 里不随 scoped 跑） | 结构门禁全集；`test_meta_taxonomy` 只随整条 `tier_fast` 套件（`p0`／`p1`）跑 |
| 工具链配置 | `lint-changed`（仅改到 `.py` 时）与 `fast-gates` 八项；`gates-changed` 按路径并集：`data/config/` → style_schema、style_rules、content_volume；`data/language/`、`data/templates/`、`src/python/lib/_defaults/` → config_schema、style_schema | 内容门禁全集、交付产物门禁 |
| 工具链文档 | `gates-changed` 按路径并集：`docs/` → doc_drift、doc_archive、plan_coverage、requirement_trace、traces、audit_links；`CLAUDE.md` → doc_drift、traces、versions、plan_coverage；`README.md` → doc_drift、traces、versions；`lint-changed` 只在改到 `.py` 时跑 | 代码与测试、内容门禁；`judgement_map` 只在 `make.py check`／`--category toolchain` 里跑，不在文档域的 scoped 表 |
| 书籍 | `lint-changed`（仅改到 `.py` 时）与 `gates-changed`：手稿目录 → structure、content_contract、captions、editorial、content_volume、audit_exercises、content_depth、style_rules；只改 `meta/`、`baselines/`、`state/` 时路径表不给门禁，`gates-changed` 跳过 | 工具链门禁、成书产物；书自己的完整入口 `scripts/check-book.sh` 不在自动域步骤表里，需要时单独跑（改稿四问顺序见 `meta/content-process.md`） |
| 基础设施 | 退回 `p1`：build、lint、gates（变更集不含书根路径时 `gates` 只跑 `--category toolchain`）、artifact-gates、tests | 内容门禁（`gates` 走工具链类别时）、慢档与交付产物生成 |

域分别对应哪些路径、选中哪一档，只在 §1.2 的表里；这张表只说一个域该跑哪几步。书的完整内容检查入口仍是 `scripts/check-book.sh` 与 `book-<id>-content.yml`；`check_runner` 的自动域只跑上面列出的 scoped 门禁。

五条纪律把这张表变成省时间的：

1. **跨域就拆提交**，`pre-commit` 直接拒绝——不是提醒，是拦住，因为混提交之后每个档都得跑满。
2. **同一输入内容（整档/步骤指纹）、窗口内已通过的整档与步骤会被复用**（`check_record`/`check_runner` 的复用；旧记录退回同一 `HEAD` + 干净工作区），
   所以改一个域只跑一次，已绿的步骤不会被重复跑；产物依赖步骤与没有 junit 报告的 `tests` 不复用。
3. **失败只重跑那一条**：`test_report.py last` 给出只含失败模块的 rerun 命令，整套重跑不给新信息。
4. **便宜的先跑，昂贵的只跑一次**：单章/单用例 → 四问 → 内容门禁全集；`make.py deliver`、`make.py print`各要两三分钟的渲染，只在前面都绿之后跑一次。改了步骤表先跑 `--only architecture,script_contract` 与 `test_toolchain_contract`——组没同步这类错，静态判据一秒就抓到，不必等一次全链路。
5. **台账改完先校验形状**：`audit/plan_coverage.py` 会比对每行单元格数与表头，一行把内容挪进隔壁列即报；手写或脚本改 `review-findings.md`／`plan.md` 之后跑一次。

判据取向：**跑这份 diff 能弄坏的最宽一档，不多跑一档**；认不出或混了就退回 p1——
几分钟门禁远比猜错工具链便宜。分类只有一处（`check_runner.auto_mode()`），本地 pre-commit 与 pre-push 钩子共用；CI 的作业选择由 workflow 的分支与标签条件决定。

内容改动的两条通用口径：**判据读什么先看表**（`technical.md` §4.5，由 `audit/judgement_map.py` 生成）——按行读的门禁会被拆行影响，认某个字符为标记的门禁会被「把那个字符改成别的标点」影响；**回归改原文，不重记基线**——只有口径本身变了才重记，并在台账写明是哪一种，`lib/_baseline.drift()` 会在记录值偏离实测 20% 以上时提醒复核。一本书自己的整改顺序写在 `books/<书标识>/meta/content-process.md`，不写在工具链文档里。

### 1.4 只能上 Windows 才能验的事

本机是 Linux，平台分支写了、单测在 Linux 上也过，但**行为差异只有 Windows runner 能证明**。
`Windows wrappers` 作业（`.github/workflows/bookwright.yml`）现在跑四步，前三步各对应一条判据：

| 项 | 期望 | 作业里的判据 |
| --- | --- | --- |
| p0 的门禁在 Windows 上不挂起 | `check.ps1 p0 --only "lint,fast-gates"` 在超时内给出结论 | 第二步的门禁日志 |
| 套件不交给 xdist | `tests_command()` 拼出的命令行里没有 `-n` | 第三步直接断言命令内容并打印出来 |
| 平台分支的用例通过 | `test_lib_proc`、`test_lib_pdf_pages`、`test_check_runner_units` 全绿 | 第四步的 pytest 输出 |
| PDF 文本层串行（**尚未覆盖**） | `pdf_pages.page_workers()` 返回 1、`verify_pdf` 读得出文字层 | 作业不构建产物，这一条没有 Windows 证据 |

**一次性证据**：`Windows full suite (evidence)`（`.github/workflows/windows-full-suite.yml`，`workflow_dispatch`）在 `windows-latest` 上串行跑整套 `tier_fast`，先断言命令行没有 `-n`，再记录总耗时。它不进推送路径（一次约半小时），读的是「能不能跑完、要多久」，不是回归判据；跑一次把两个数字记进台账的相应条目即可。

整套单测仍不在 Windows 上跑：那是三十分钟串行 pytest，`fast` 作业已在两个 Python 版本上跑过全集。
Linux 全绿只说明平台分支没碰坏 POSIX，不得当成上表任何一条的证据。

取正文读数的门禁（句长、文风、图引用、图被引导）一律在「正文视图」上取数：围栏、图注、图片行、
标题都不算正文。理由是一个真缺陷——图注与图片行本身各写一次 `图 N-M`，按全文计数时它们替一张
没被正文提过的图做了引用，读数恒为 0。`src/test/test_audit_prose_view_selfcheck.py` 用「只有结构、
没有正文」的样本把这条钉住：四个读数必须同时看到「什么都没有」。

`tests` 步（三档共用）按机器自适应并行：可用 CPU 4 个以上、装了 `pytest-xdist`、且
`test_workers` 没有把它钉成 1 时，pytest 按**文件**分派到 `min(CPU−1, 4)` 个进程
（`-n` + `--dist loadfile`）；三条里任一条不成立就退回单进程串行，发出的命令与串行时逐字相同。
分派只改「谁跑」，不改「跑什么」：同一 marker、同一批用例，一个文件只落在一个进程里按原顺序执行。
顺序依赖探测（`order`）的两遍都不分派——它量的是同一个进程里前面的模块留下什么，
切成 N 个进程之后，反序那一遍比的已经不是同一件事了。

测试模块用 `src/test/_tags.py` 的两维标签分类：每个模块的 `TAGS` 必须声明恰好一个
`layer:<lib|core|ingest|manuscript|audit|render|app|pipeline|infra>` 与一个 `tier:<fast|slow>`，
`tier:fast` 不拉起浏览器、pandoc 或网络，`tier:slow` 需要这些工具或启动整条流水线。
测试模块 test_meta_taxonomy.py 判声明合法与命名规则（优先 `test_<层>_<对象>.py`，legacy 文件名以 `TAGS` 为准）；
测试目录 conftest.py 把标签映射成 pytest marker，`coverage_report.py` 把按层/按档的套件分布写进 `test-coverage.md`，
`test_report.py collect` 按同一份 `TAGS` 统计 fast/slow 用例。

度量类走 `make.py report`（六维评分）与 `make.py cover`（覆盖率棘轮），不再为度量
另设 `eval-` 包装。分档只决定"跑到哪一步"，判据本身不分档。

`release` 档的两处加速不改变上面那张表的内容：同一 `HEAD` 上刚通过的 `p1` 已经答过的
步骤直接认下（`deliver` 仍必跑：`p1` 不出产物），互不依赖的步骤并行执行。

门禁按“读什么”分两步：读交付产物（PDF / EPUB）的 `versions`、`stability`、`content_volume`
单独成步 `artifact-gates`，排在 `deliver` 之后，判的是本次交付；其余门禁只读 `build`
写出的合并稿与 HTML，跟 `build` 之后的并行阶段一起跑。两个步骤用 `--skip` / `--only`
分工，合起来仍是 `make.py check` 的全集。并行与复用的边界写在档位实现的阶段表（`PHASES`）
与跨档表（`SUBSUMES`）上，这里不重复。

## 2. 质量门禁

### 2.1 门禁分级

§2.2 的「级别」列使用下列级别词与非级别标签：

| 级别 / 标签 | 含义 | 阻塞口径（`make.py check`） |
| --- | --- | --- |
| **P0** | 基础完整性 + 渲染正确性 | 阻塞：`verify` 组任一步退出码非 0 即整轮失败 |
| **P1** | 内容质量 + 工具可用性 | 阻塞：同上 |
| **P2** | "叙事质量"门禁，按 P2 口径运行 | `structure.py` 的 P2 段与 `style.py` 只报告；其余 P2 门禁按各自的阈值、下限或基线棘轮阻塞（见下） |
| **P3** | 基线清单维护 | 不进 `make.py check`（基线清单步骤在 `make.py` 属 `report` 组） |
| **内容** | 书内容类门禁 | 阻塞：按各自阈值或基线棘轮退出 |
| **报告类（不计级别）** | 评分与度量读数 | 不进 `make.py check`，由 `make.py report` 读取 |

`structure.py` 自身仍按 `--gate-level` 在 P0 / P1 / P2 三档之间切换：

```bash
python bookwright/src/python/audit/structure.py                  # 默认 p2 = 全量
python bookwright/src/python/audit/structure.py --gate-level p1  # p0 + p1
python bookwright/src/python/audit/structure.py --gate-level p0  # 仅 p0
```

级别只在 §2.1 的分级表与 §2.2 的检查项表里声明，别处不重复。新增检查从 P2 起步，误报率与
修复成本可接受后升 P1；级别是来源与分类，是否阻塞看 `verify` 组与脚本退出码，不能只看级别列。

「P2 只报告」只在两处成立：`structure.py` 把 P2 段的结果记进 advisories 并打印 `WARN`，不进
它的退出码；`style.py` 只打印 WARN、进程恒以 0 退出。其余 P2 门禁在 `make.py check` 的 `verify`
组里按各自规则阻塞：`captions.py` 用默认 `normal` 预设对基线差集后的新增违规判 `fail_at`
（当前配置为 0，新增即退 1）；`evidence.py` 只对正数下限判红（0 表示只报数）；
`comprehension.py --check` 对下限与逐章记录值违反退 1；`editorial.py` 对缺基线时的下限、回归与
同形句超限退 1；`balance.py` 对 `max/min` 超目标退 1。只看读数而不判时单独跑对应脚本
（`comprehension.py` 不带 `--check`、`balance.py --json`、`evidence.py` 把下限置 0、
`structure.py --gate-level p1` 跳过 P2 段）。

### 2.1.1 三类判据的归属

工具链是通用方案，书是它的输入与产物；判据因此分三层，混在一起就会让「工具链的测试」绑死某一本书。

| 类别 | 在哪 | 判据从哪来 | 能不能碰具体书 |
| --- | --- | --- | --- |
| 工具链测试 | `bookwright/src/test/` | 夹具书与 mock | **不碰**。需要真实书的用例必须 `skipUnless` 真实书在、并在用例里写明它多证了什么 |
| 产物门禁 | `audit/*`，即 §2.2 的表 | 阈值只来自 `base.json` / `style.json` / `books/<书标识>/baselines/` | 读当前书是它的契约；把某本书的数字写进代码才是违规 |
| 书籍内容档案 | 书目录下的 `books/<书标识>/baselines/`、快照 | 该书自己的基线与阈值 | 只属于这本书 |

发布前的内容质量对比属于第三层：由配置开启、报告优先、不进门禁——一份跨四个产物的对比要跑分钟级，
把它塞进发布档等于用交付速度换一张表，而表是给人看的，不是给门禁判的。

### 2.2 各检查项及其级别

| 类别 | 通过标准 | 验证方式 | 级别 |
| --- | --- | --- | --- |
| 章节结构 | 内容覆盖表的章节槽 + 附录文件齐全，H1/H2/H3/H4 层级连续；**H2/H3 标题不写呈现方式**——标题里出现 `ASCII`／`SVG`／`Mermaid`／`围栏`／`代码块`（不分大小写）即判红并报 `文件:行号` 与该词的原写法：标题说的是这一节讲什么，不是它用什么画的（写作侧规矩见 `how-to-write.md` §3.4）。`流程图`／`示意图` 是内容名词，不判；H1、H4、正文、围栏内的行与图注都不是标题，不看；配置的必备段落齐备 | `structure.py`（heading hierarchy / heading wording / required sections；逐章统计按内容覆盖表取章号） | P0 |
| 图号与图引用 | 每章图号唯一且完整；正文图号引用可解析；允许历史补号导致非严格位置顺序。`figures.py` 数的是**全书图注**，并按三类分开打印——章内 1…N 序列、字母变体（`图 6-72b` 这类插在已有号码之后的）、附录的字母序列（`图 A-3`）；三类之和就是它报的总数，其中第一类才是 `content_contract` 判的那一个数 | `structure.py`（figure numbering）、`figures.py` | P0 |
| 图表覆盖 | 每个内容 `###` 小节的图数达配置的每节图数下限（附录小节不计） | `smart.py` | P0 |
| 代码围栏与合并稿 | 所有围栏成对；源文件总行数与合并稿一致（合并稿 mtime 落后于手稿时不判：那不是结构缺陷，只报「先 build」并跳过这一项比对）；合并顺序与前后件齐备 | `structure.py`（code fence balance / Merged Doc）、`render/merge.py` | P0 |
| 跨章引用 | 章节互引 ≥ 1，且 `详见第X章《…》` 与真实 H1 一致 | `structure.py`（cross-references）、`crossrefs.py` | P0 |
| HTML 目录与渲染钩子 | TOC 与内容标题 1:1、零断链；标题锚点与侧边栏/印刷目录齐备；样式与锚点钩子齐备（清单见 `technical.md` §4.4） | `structure.py`（HTML TOC / style hooks）、`render/to_html.py` | P0 |
| 编码 | 合并稿与 HTML 均为有效 UTF-8 | `structure.py`（UTF-8 encoding） | P0 |
| 链接与锚点 | 所有相对链接指向存在的文件；`#anchor` 命中真实标题；代码围栏内不检查 | `links.py` | P0 |
| 配置结构 | `book.toml` 各章节键都在阅读顺序里、列出的章节都存在且无重复；`style.json` 只含已知顶层键、阈值区间合理；每个键在登记表（`lib/_defaults/config-schema.json`）里都有读者，且不在两个文件里重复声明；`THRESHOLDS.get(键, 数字)` 的兜底值等于 `lib/_defaults/` 的打包默认；`book.toml [toolchain] template_version` 记录已同步的打包模板包版本（新书脚手架与 `rebuild-book` 重建写当前值，缺失按 0 供模板同步补齐） | `config_schema.py`、`doc_drift.py`（CONFIG）、`style_schema.py`、`test_config` 用例 | P0 |
| 构建幂等 | 连续两次 `make.py build` 的 HTML 逐字节一致（夹具用例跑两次 merge+to_html 比对；CI 的 `gates` job 只构建一次，不另跑二次构建） | `src/test/test_pipeline_build.py` | P0 |
| 索引完整性 | 索引条目总数、每章条数、主条目/子条目/see-also 各自有下限（取值见配置）；条目与 see-also 全部可解析；子条目章节 ∈ 配置声明的章节范围 | `structure.py`、`index_xrefs.py` | P1 |
| 术语完整性 | 术语条数达下限（取值见配置）；每条有对应章节引用；引用章节号 ∈ 配置声明的章节范围 | `structure.py`（glossary content） | P1 |
| 图注动宾结构 | 全书图注以批准动词起首；长度 ∈ [8, 30] 字；无模糊后缀；**图注行闭合加粗之后不得再有正文**（尾随文字既不在长度/动词判定里，也不在图号检查的跨度内）；**图注还要与它所在 `###` 小节的标题比词**：邻图证据（相邻图体比本图体更像图注所写）为否、且本图体或所在小节标题至少一方为否即判红——图注写的是另一节题目、图体画的是本节这一类由此不再靠「图注与本图体词重合够」侥幸过关；本书的图注点标识符、标题点小节主题，两者本就不重合时这条只作旁证、不单独判红（阈值取 `[captions]` 里的三条比例）；**另有一条绝对读法 `BODY`**：图注标题与图体的词表必须至少共有一个实词——图体的词取围栏里读者看得到的标签行、图自己的 `示意：` 行、以及该图 SVG 的`<text>`，不含 `源：`／`省略：`／围栏 id（那是出处，不是图说的话，图注只与它对得上正是图注没跟图一起搬的那种错位）；一个实词都不共有即判红。口径为什么取这一档：本书的图注写主题、图体标标识符，「半数实词命中」会判红 351/507 张图、「每个标识符命中」会判红 40 张，都是判据不懂这本书而不是书有错；门禁按 normal 区间跑，strict 只用来量差距（实测 66 条，都是长度带与缺动词，存量基线按 normal 的条目记） | `captions.py`（默认阈值） | P2 |
| 图体空壳 | 每块 `text` 围栏问一句「画的是图，还是只有模板的框」：①书自己声明的模板句（`book.toml [figures].template_phrases`）出现在围栏体里即判空壳，判定到此为止——这一条排在结构判断之前，模板把框画成表、画成 `┴├┤┼` 交汇也还是模板；②没有命中模板句时按结构判——先把围栏体分成「画的」（带绘图字符的行）与「说的」（图题、`示意：`、`源：`、`省略：`、围栏 id），带 `示意：` 行的围栏体不走结构判（示意画本来就没有源里的名字可写；这句声明是作者下的判断，图源审计会逐条数出并审，取巧要留下可评审的痕迹）；画的部分有竖墙、没有 `┴├┤┼` 交汇（不是表也不是树）、并排两块以上内容的行都带箭头（不是摆成两列）、每格都是标签（≤ 6 字、≤ 8 块），且整段没有标识符也没有 `路径:行号` 坐标（整格只有数字的框只在被箭头串起来时算内容，`│ 1 │ → │ 2 │ → │ 3 │` 是流水线，脱钩的数字格仍是碎片），即判空壳。判据本身与书无关，模板句是书的配置。存量按 `books/<书标识>/baselines/placeholders.json` 的每文件计数棘轮：只许降，任一文件上涨即判红；记过账之后基线里没有的文件按 0 判 | `audit/placeholders.py` | 内容 |
| 图簇桥接 | 连续出现的多张图构成"图簇"时，前置一句桥接叙事点名所有图（张数与行距取配置） | `figure_clusters.py`（`--needs-bridge` 应输出空清单）、`structure.py`（图簇小节） | P2 |
| 延伸思考 | 全部章含 `## N.X 延伸思考`；每章与全书的题量达下限（取值见配置）；每题含难度/题型 emoji + 提示行 + 含锚点的回顾行 | `structure.py`、`exercises.py` | P2 |
| 写作风格 | 每章 WARN 计数为 0 | `style.py` | P2 |
| 版本一致 | 工具/源码/书籍三版本可解析且各有唯一事实位；管理文档头齐全且取软件版本、标题不再另写一份版本；封面版本回写自 `book.toml`；合并稿 manifest 与三者一致 | `version_consistency.py`、`manuscript/cover.py` | P0 |
| 手稿契约 | 图号在每章内按阅读顺序 1…N（本判据只数**章内 1…N 序列**的图注：附录的字母序列与 `图 6-72b` 这类字母变体自成序列、不在内，全书图注数与三类分解由 `figures.py` 打印，两个数不等是设计而不是分歧）；图注的图源不得引用另一张图；引用必须指向存在的图；**图源与图注的距离**受约束——图可先于注也可后于注，但不得被正文或表格隔开，相邻图注共用下方同一张图；每条图有正文引用（advisory）；正文图引用只认 `如图 X-M 所示` 一种写法，枚举（`图 3-20、图 3-21 所示`）也算变体——这一项按 `baselines/figure-refs.json` 的每文件已接受数棘轮，只许降，升高即判红 | `content_contract.py` | P2 |
| 围栏身份 | 每块 `text` 围栏在围栏内携带一行稳定 id：有图注的用图号，没有图注的用内容寻址 slug；每个 id 恰好出现一次，且与按图号或按内容推导的应该值一致（改写围栏内容或重编图号后未重写即判红）；搬动以 id 表达，源与目标都可寻址，且不改变 id 集合与图注归属 | `fence_ids.py`（`manuscript/fence_ids.py --check`） | P2 |
| 图内容 | 带出处标记的图，其声明的字段与方法必须出现在图内或该图的「省略」行里；没有出处标记的图记为「未标注」，只有 `book.toml [figures].provenance_required` 列出的章在 `--require-provenance` 时判红——清单为空（或没有 `[figures]` 表）时没有章被判，已有出处的图仍逐张核对；清单里列了不存在的章判红（棘轮指着没人读的章）；图里丢了声明成员不看清单，任何时候都判红；`源：` 区间与图无关（区间里没有一个图里点到的成员，或图画的是两个以上不同文件里的类型却只声明一个文件的区间）判 `UNRELATED_RANGE`，跨类型的图应写 `示意：`——这一项按 `baselines/figure-ranges.json` 的每文件已接受数棘轮，只许降；带 `示意：` 的图不判 | `audit/figure_facts.py` | 内容 |
| 宽判据：盒宽切断 | 围栏里的词按两条读法合并取并集：其一为**带内大写**（反引号与否、是否调用都算；**全大写词不算**——那是图在陈述的词，不是树的声明；**三个字符及以下不算**——那不是标识符），其二为**前缀读数**——围栏里任一个 **≥5 字符**、树不拼写、且**紧贴着框墙**的词（词后除空格外第一个字符是框线；`FOOTER 字节缺失)`、`Fletcher-32`、`Alter*` 这类完整标签因此不算），若树里有一个标识符以它开头，它就是被盒宽切断的残片（`Colle` 切自 `Collection`，这类残片没有内层大写，只有这条读法看得见）。并集减去树里已有的词之后分两类：树中有标识符以它开头的记「被切断」（盒子比名字窄，读者看到源码里不存在的名字），其余记「不存在」；`示意：` 的图不判；两类计数按 `books/<书标识符>/baselines/figure-wide.json` 的每文件已接受数棘轮，只许降，任一上涨即判红；**没有可读源码树（一个名字也没读出来）时 exit 0、不判**——那时的读数说的是这棵树，不是这张图 | `figure_members.py`（`--wide --gate`；单给 `--wide` 只报读数，有名字即退 1） | 内容 |

图可以声明自己是示意，而不是某段源码的渲染：围栏里写 `<!-- 示意：… -->`。这类图不要求
`源：`，也不参与「点名了树里不存在的标识符」的判据——判据问的是「这张图的声明对不对」，
而示意根本不作那样的声明。

> **边界（两条，都硬性）**：其一，**书的检查不进工具链**——`content` 类的每一条判定（图号、图注、
> 术语、可读性、论断、图内容保真）只由这本书自己的入口跑：`scripts/check-book.sh` 与
> `book-<id>-content.yml`；工具链的 CI 只跑 `--category toolchain`。往工具链 CI 里加一条内容判定，
> 等于让工具链对某一本书的正文负责，这就是本仓库要避免的绑定。
> 其二，手稿内容（图号顺序、图注与图源是否配对、有没有图没人引用）由**内容门禁**判定，
> 不写进 `src/test/`——工具链的单测只回答「工具对不对」，一本书的正文状态不该让工具链的套件变红。
> 检查器本身有单测，且都跑在夹具手稿上（见 `folder.md` 的测试清单）：检查器对不对是工具的事，
> 本书的图号是多少是内容的事。
| 计划覆盖 | 每个 `docs/plan/<主题>/` 恰好被一个计划项或待归档行认领；计划项齐备现状/动作/验收/事实位；`plan-N` 唯一且 `plan-next` 递增；概述的在办项数与分档数字与实际一致；`review-findings.md` 里「待处理」的行不得自称已修复、「已修复」的行必须写明证据；已完成／已修复表的行序相对 `HEAD` 只许移除或尾部追加（重排与中间插行判红） | `plan_coverage.py` | P1 |
| 版本归档 | 已发布版本的台账与完成的迭代设计只在版本目录里：三份归档文件与头行齐备、主文档索引可打开、已归档版本不再留在主文档；迭代目录名不含追踪编号 | `doc_archive.py` | P1 |
| 跨节一致性 | 统一口径的统计与引用在章节、图表、总览、术语表与索引之间不矛盾：生产包/文件/行数、项目内与外部依赖数、公开入口数（未导出方法不计）、章节归属与跨章索引、`§` 节号、术语表公开入口计数、索引重复条目，以及路径表存在时不得声称未记录可解析调用路径 | `book_consistency.py` | 内容 |
| 源码坐标 | `Class.java:行号` 或 `path/Class.java:行号` 可解析（先按源码根相对路径精确匹配，重复基名再按路径后缀消歧，`mod.rs` 等同名文件不再一律算歧义）、行号在文件长度内、方法存在；`ambiguous` 与 `missing`/`offset`/新增符号漂移都进 JSON 并阻塞退出；摘录头有两种写法，都核对：按 `文件:起-止` 时逐行核（有 `// ...` 时按顺序子序列核，跳过行未标注即漂移），按 `文件.后缀:方法名` 时先把方法体从树里解出来，第一段须落在该方法体内、`// ...` 之后的每一段按源序往后接（头点的方法不存在即判红）；已知漂移进基线，仅"新增漂移"阻塞 | `source_refs.py`、`content_depth.py`、`bookwright/books/<书标识>/baselines/source-symbols.json` | P1 |
| PDF 渲染与 TOC 链接注入 | HTML → PDF 成功、页面数据可读；每个印刷 TOC 条目在对应页上加一条 link annotation，目标页按 outline 位置映射（链接由 `to_pdf` 在渲染末尾调用，不单独成步） | `render/to_pdf.py` | P1 |
| PDF 交付 | PDF 重新生成自当前 HTML；页面为 A4（尺寸与容差取配置）、无旋转；字体全部嵌入且 Type3 不超过 `pdf_type3_max`（`FONTS`）、字体集与 `books/<书标识>/baselines/pdf-fonts.json` 的记录逐族一致（`FONT_SWAP`，只提醒不判红：字体变了就要重测 gs 安全性）；outline 与 HTML 标题逐一对应；印刷 TOC 链接按序且在页内；体积不超过配置的 PDF 预算（随页数增长）；正文行距÷字号落在配置区间（`DENSITY`，只判同一段折行正文的基线间距，表格/块间距不计，判定用按字体分开的测量 `prose_pitch_ratio`）、清单行距不低于 1.0（`CODE_LEAD`，清单字号由栏宽决定，故不套用正文区间）；页面文字填充不足时只报「样本不足」并跳过、不当作通过；文本层读出的相邻汉字间空格比不超过配置的上限（`CJK_SPACING`：复制正文不能夹空格；上限取「配置上限」与「本版已接受值」中更紧的一条，已接受值按版各一条、记在 `books/<书标识>/baselines/cjk-spacing.json`，`--record-cjk` 重记且拒绝记录高于配置上限的值——棘轮只许收紧，放宽要先评审改配置；记录值之上留一条噪声带，分页重排造成的漂移在带内只标注不判红；配置上限两版共用，所以印刷版由它自己更紧的那条记录判）；文字层里不残留构建用的标题标记（`MARKER`：`__hdr_N__`／`__CONTENT__` 只是把标题所在页读回来的手段，3px 白字在纸上看不见，复制、搜索与朗读读得到，任一页命中即判红并报命中页数） | `render/verify_pdf.py`（`--require-toc-links`） | P1 |
| PDF 分片缩放 | 交付的每一版 PDF 里，每个 chapter part 的缩放（渲染时由 `pdf_split` 从页面变换量出，记在 `books/<书标识>/state/pdf-part-scale.json`）不低于 `base.json [toolchain] pdf_part_scale_min`；低于下限的 part 按 `books/<书标识>/baselines/pdf-part-scale.json` 的每手稿文件 `worst` 棘轮——记过的深度通过，未记过或比记过的更深的判红；`--update-baseline` 只许收紧（更深的读数整份拒绝写入），不再缩的文件从基线里删掉，好转的读数当场提示收紧；没有 state 文件时跳过并说明（只报「没有交付读数」，不声称本书没交付过）；前置件（封面与印刷目录）不是章节正文，只报读数不判；读数只对写它的那一版有效——state 里该版的 `size`/`mtime_ns` 与 `dist/` 里当前 PDF 不符时整条不判（`_stages._describes`），跳过行说明「本门禁没判」而不声称健康；每版另报「记了 N 页 / 全 M 页 · 未归属 K 页」，K=PDF 页数−读数页数之和（1:1 印或变换读不出的页，不判）；首行标题被两份手稿同时声明时该读数只报不判并点名两个文件；`--update-baseline` 在一条也没量到时拒绝写入空棘轮 | `audit/pdf_part_scale.py` | 内容 |
| EPUB 结构 | mimetype 首条且未压缩；container/OPF/manifest/spine/nav 全部可解析、导航链接全部命中；元数据齐备；每个正文文件恰好一个 `h1`（`CHAPTERS`，图注被当成标题时当场报警）；体积不超过配置的 EPUB 预算 | `render/verify_epub.py` | P1 |
| EPUB 生成 | pandoc 可用时由 `to_epub.py` 生成 EPUB（在 `deliver` 组内，生成后由 `verify_epub.py` 校验） | `render/to_epub.py` | P1 |
| EPUB 阅读侧（`deliver` 组，跑在 `to_epub` 之后） | `dist/epubcheck.json` 里 `error`（含 `fatal`）为 0：warning 只记录，不阻塞；`epubcheck` 未安装或本次交付没有产出读数时跳过并说明（工具可选，缺失不判红） | `render/epubcheck.py` | P1（条件式：装了 `epubcheck` 时才成立；未装按 `[skip]` 记录，不成 P1） |
| 可读性 | 长句、宽 ASCII 图、图注质量；框线闭合按文件记账（`books/<书标识>/baselines/readability.json`）：某文件条数上涨或出现基线外的文件即失败，下降提示收紧记录 | `readability.py` | P1 |
| 框墙列对齐 | 每个闭合框逐行比墙列（按显示列计，CJK 记 2 列）：一行只有在两侧都紧邻该框的墙时才算这个框的行，兄弟框、嵌套格、连接行、树形行因此不参与判定。读数取自 `boxgraph.wall_rows`，`readability.py` 打印 `READ:` 与 `--json` 的 `edge_alignment`，并按文件记进 `books/<书标识>/baselines/box-alignment.json`（每个手稿文件一条，0 也写明）：某文件行数上涨即判红，下降提示收紧记录。把它放回去的命令是 `manuscript/align_boxes.py`——整框按顶边的两列重铺每一行，只增删空白（一个非空白字符都不插入、不删除，也不折行），重铺后 `wall_rows` 必须为空才落盘。两类不动、只列的行各有自己的名字：`格内文字比顶边宽`（一个字符都省不掉，属于加宽批法，本命令不加宽框）、`墙边借不到空白`；`--check` 只在「本命令能修而还没修」的行上判红（红即跑 `--write`），跳过类只列不判 | `readability.py`（`check_edge_alignment`）、`manuscript/align_boxes.py`（`--check` 判、`--write` 落盘、`--chapter` 单章） | P1 |
| 术语与排版规则 | 同一概念不混用两种写法；标题无尾标点；链接文字可读；中英之间留空格；列表标点一致；相邻句读标点不并列（`：。`／`。。`／`！！`／`？？`／`，，`／`；，`／`：，` 判红，`：。` 另有单独报语——那是句子拆了一半的形状；`……` 是写两次的同一个省略号，不算）；段落 ≤ 上限（已知项走基线） | `style_rules.py` | P1 |
| 内容深度 | 前向引用须点名主责章节；高频类型须入术语表；练习题须指向本章类型或 §锚点 | `content_depth.py` | P1 |
| ASCII 图质量 | 图宽不超过配置的列数上限（CJK 记 2 列）；无行尾空格/制表符；单图不混用框线与 ASCII 边框；已知项走基线 | `diagrams.py`、`bookwright/books/<书标识>/baselines/diagrams.json` | P1 |
| LLM 边界 | LLM 只用于散文生成/评审场景；门禁与事实链路不得调用；密钥文件不入库 | `llm_policy.py` | P1 |
| 发布评分 | 六维评分（功能/稳定/交互/代码/文档风格/文档质量）作为整改视图；测试与结构健康视图给出覆盖率读数、低于基线的文件、半分支 Top-N、松散断言数与超长函数清单 | `make.py report`、`make.py report health` | 报告类（不计级别） |
| 历史快照完整性 | 快照文件与 manifest 记录的哈希一致；快照不参与构建、不被门禁扫描 | `manuscript/snapshot.py verify` | P1 |
| 归档可用 | 每次构建与交付各存一份手稿与产物的日期副本；保留窗口取自配置（默认 45 天），过期目录被清理；归档只进不进、不被构建读取 | `manuscript/archive.py` | P2 |
| 架构约束 | 分层依赖方向、门禁只读、不硬编码路径、命名不遮蔽标准库、入口脚本均接入 make.py 步骤、语言适配器不得出现 `[sources]` 之外的标识符（含 `com.example`／`com\\.example`／`com/example` 三种写法，前缀取自配置）；控制台入口的导入闭包内不得有模块级配置读取（由架构层的用例钉住）；代码里不得出现本书专有词（词表由 `book.toml [toolchain] book_vocabulary` 声明）；注释与 docstring 里不得出现被分析源码树的文件名（后缀取自 `[sources].suffixes` 且只算书声明的语种，只有 `ingest/languages/` 的适配器可以出现；仓库自己持有的同名文件不算——那是在说自己） | `check_architecture.py` | P0 |
| 章节均衡 | 正文各章节文件的行数/图数/坐标分布（比值超目标即失败） | `balance.py` | P2 |
| 产物稳定性 | 每份产物的页数/字节/字数/汉字数，以及 PDF 的每页行数/正文 pt/行距系数（排版读数，5% 容差），与上一次被接受的构建记录逐项比较，落在配置比例之外即报告（页数是派生量，小幅变动正常，同一手稿落到六十页之外却是没人做过的决定） | `audit/stability.py`、`bookwright/books/<书标识>/baselines/stability.json` | P1 |
| 基线清单 | `books/<书标识>/baselines/` 每个文件的形态、条数、更新时间、归属门禁；`--check` 报空账本、无法读取、无门禁认领 | `manuscript/baselines.py` | P3 |
| 断言依据 | 强断言（总是/绝不/唯一…）句内必须带依据：`path:行号`、`Class.method(` 或反引号类名；按章计数走基线棘轮，新增即失败 | `audit/claims.py` | P1 |
| 依据密度 | 按章算坐标/千字符、符号/千字符、段落依据率；阈值取自 `style.json [evidence]`，0 表示只报数，正数表示低于即失败 | `audit/evidence.py` | P2 |
| 代码密度 | 每章的符号/千字符与坐标/千字符不得低于 `baselines/code-density.json` 的记录值（只许升），代码块占比不得高于 `[toolchain] code_share_max_pct`；两条读数与占比逐章打印 | `audit/code_density.py` | P2 |
| 章长 | 正文每个文件的**非空行数**落在书声明的区间内（`book.toml [quality] chapter_lines`；书未声明时退回 `style.json [quality] min/max_chapter_lines`，报文写明「默认值：书未声明」）；并相对 `baselines/chapter-lines.json` 的记录值只许长 `style.json [quality] max_chapter_growth_pct`（默认 10），基线里没有的文件按 0 判。**量的是文件的非空行数，不是章数**——一个文件常装两章，按章数写的界没人能核；也不判「这一章写得够不够」，那是内容评审判的。区间是**正常范围而非最优范围**，只把腰斩与暴涨挡在外面；定宽区间看不见的「还在界内但一夜翻倍」由棘轮判，两者缺一不可。附录不在两条判据内：附录是查表，多十行是编辑不是章跑长了 | `audit/book_quality.py`、`bookwright/books/<书标识>/baselines/chapter-lines.json` | 报告类（不计级别） |
| 合并稿重复句 | 合并稿（构建写出的那一份 `.md`）里的重复句比：同一去重键、同一上限（`style.json [prose] dup_bad`）——重复句数 / 去重后句数。这一面单独判，因为手稿侧的读数只见单个文件内部：「为每张图重写一次的表头与说明句」在单文件里数不到，而读者拿到的 PDF 里每一句都在。超限记入问题并点名合并稿文件名、句数与比值（独立运行 `audit/book_quality.py` 时未达标退 1，`--warn-only` 强制 0；`make.py check` 不调用它）；合并稿尚未构建时只报「缺读数」并跳过，不当成干净的 0 | `audit/book_quality.py`（`merged_duplicates()`、`merged_duplicate_ratio`） | 报告类（不计级别；由 `make.py report` 的 `scorecard` 步经 `--json` 读取，不进 `make.py check`） |
| 生成章缺陷 | 五类读者可见的生成缺陷统计（硬零口径，不设配置容差、不记基线）：①`architecture_figure_edges`：架构图在 outline 记录到项目内包依赖（出向或入向）却没有依赖箭头，出向的章外目标也须画成节点与边，单卡空壳图归「图体空壳」那一行；②`table_heading_count`：表引导句写「前 N 个」而表头下数据行数不符（上限措辞按不超过上限判）；③`subsection_numbering`：编号 `###` 小节缺号；④`placeholder_glossary_lines`：术语行只有「详见术语表」没有定义；⑤`cross_section_template_lines`：同一章两个及以上小节间逐字重复的模板子句（按分句归一化后计数，含跨章引用（`第N章`／`详见`／`§`）或源码坐标的分句不算）。空壳图判定归 `audit/placeholders.py`，模板重复句读数归 `book_claims` 模块，`audit/book_quality.py` 只汇总 | `audit/book_quality.py`（报告读数） | 报告类（不计级别；`audit/book_quality.py` 是报告工具，由 `make.py report` 的 `scorecard` 步经 `--json` 读取；不进 `make.py check`／`make.py check --category content` 与 `scripts/check-book.sh`，不是自动门禁） |
| 图片资产 | 每个图片资产的墨色亮度 ≤0.55、线宽 ≥1.2px、字号 ≥11pt；`ascii` 形态不留下配了围栏的图片、`image` 形态不丢一张图片；`meta/figure-manifest.json` 上一次记录的形态必须是 `book.toml` 的形态（清单由本步重写，换过形态后第一次判红） | `manuscript/diagram_assets.py`（`--gate`） | P2 |
| 读者侧 | 三项代理指标不低于 `style.json [comprehension]` 的下限，且任一章不低于记录值：首句结论率、摘录解释率、图示引用率；其余三项只报数 | `comprehension.py` | P2 |
| 编辑要素 | 学习目标、要点回顾、常见误区、代码清单、术语中英对照、提示类区块、表格密度按风格档判定：必选元素低于下限、或必选元素的计数低于记录基线、或记录基线是在另一档下量的（先 `--update-baseline` 重记）即失败；未启用的元素只报告；另有**同形句**判定——把号码、标识符、代码片段与数字遮掉之后，独句段落的形状在全书出现超过配置阈值即失败（模板句的痕迹） | `audit/editorial.py` | P2 |
| 类型检查 | pyright 可用时检查工具链类型（缺失则跳过） | `typecheck.py` | P1 |
| 门禁追溯 | `make.py` 里每个判定步骤（`verify` 组）在 testplan 有登记；testplan 点名的脚本存在且已接线；build/deliver/report 组是流水线里的位置，不要求登记（顺序归 `technical.md`）；`check_runner.MODES` 里每个档位点的步骤都真的能跑（`make.py` 的步骤或 `check_runner` 自己的步骤），testplan §1 点名的档位都存在、且给某档列出的步骤集合就是 `MODES` 给那一档的 | `gate_trace.py` | P0 |
| 需求追溯 | `requirements.md` 的每条 FR/IR/NFR 在 §2.4 有且只有一条判据行，判据点名的载体在仓库里存在 | `requirement_trace.py` | P0 |
| 内容体积 | 每个章节的字节数与行数不低于基线比例、手稿总量不缩水、交付页数与 EPUB 体积不低于基线比例（比例取值见配置）；新增文件允许，删除须同步 `book.toml` 并重设基线；重设基线须稿子已提交、评审人具名、不得降低下限，收缩须显式接受并记理由 | `content_volume.py`、`bookwright/books/<书标识>/baselines/content-volume.json` | P0 |
| 文件长度 | 源码/测试/文档/手稿四档行数均不超过各自预算；四档预算须在配置里显式声明（不靠默认值）；手稿正文与附录同档 | `file_length.py` | P0 |
| 脚本契约 | 每个入口脚本有模块说明、可执行入口、必要时说明退出码与 `--json` | `script_contract.py` | P0 |
| 文档一致性 | 文档与配置的引用对象存在（路径、脚本、章节名、管理目录与目录树、编号源）；同一事实只声明一次（章节键、门禁级别）；管理文档头部必须有一行 `> 定位：`；`src/python/` 的每个模块都在文件夹地图里点名（裸名或带目录前缀都算）；`folder.md` 写的用例总数等于 `src/test/` 的实测数；跨项目的内容标准只能指向 `../manuals/how-to-write.md`；引用的交付链路与脚本名前缀清单等于 `make.py` / `check_architecture.py` 里的声明；`docs/manuals/` 里为某个配置键写出的数值等于配置解析出的值（打包缺省与书的覆盖各算一侧，手册标「默认」的可等于打包缺省；没写数值、带单位的超时、区间与公式里的数字不判） | `doc_drift.py`（VALUE、MODULE、TOTAL） | P0 |
| 测试隔离 | 全程零出站：`_netguard` 只允许回环，任何真实建连（含 LLM provider）立即失败；写入生产树任何位置一律被守卫拒绝（`BOOK_TEST_GUARD` 覆盖整个 `books/` 树、书内 `manuscript/baselines/state/tmp/cache/dist`、树 `data/tmp`、`logs`、`dist`，会话开始/结束对 `books/` 全树做快照差异检查，本进程与 Python 子进程的 audit hook 同时拦截直接 `open`/`os.replace`/`remove`/`mkdir`；脚手架/调试/回放的隔离副本只能放 `data/tmp/` 或系统临时目录，禁止在 `books/` 创建新书目录）；夹具书自建在临时目录，测试读写的生产书派生目录与 `check_runner` 日志/journal 经 `BOOK_TEST_REDIRECT` 落到会话镜像，测试日志默认指向会话临时目录；`lib._config` 跨代重绑定，旧模块不会解析到已删除的夹具；LLM 用例一律 mock，Playwright 用假引擎 | `src/test/_netguard.py`、`src/test/test_network_isolation.py`、`src/test/test_isolation.py` | P0 |
| 失败语义 | 工具层失败一律抛同一类异常并携带消息与退出码，入口只做一次转换；仓库内不存在“先打印再 `sys.exit(1)`”的失败路径，退出码与消息由用例成对断言 | `src/test/test_lib_errors.py`、`audit/script_contract.py` | P1 |
| 覆盖率 | 分支覆盖率不低于配置的红线；两个逐文件判据分工——**登记在 `books/<书标识>/baselines/coverage.json` 的文件只许涨不许跌**，**没登记的文件（新模块）必须达到配置里的逐文件下限**。红线对两档一样，快档每次提交量，带 chromium/pandoc 的完整档另量一次，避免“只有慢档才走到的路径”被当成无人可达。只登记过一次的文件不再向它要固定下限：剩下的行只有真浏览器或真 PDF 才走得到，那是写单测付不掉的债，硬要就会变成一跑就红的门禁。重记基线是评审动作：`make.py cover --update-baseline`（登记时跳过下限判定，否则永远记不上）。**分母不算 CLI 壳**：`pyproject.toml [tool.coverage.report] exclude_lines` 排除整段模块级 `main()` 与 `if __name__ == "__main__":` 守卫及其体，量的是模块的逻辑而不是 `argparse` 的参数表；**推送只判改动文件且默认关**：`make.py cover --only <路径>`／`--changed` 只收窄「逐文件下限与棘轮看哪些文件」，量测仍是整条快档套件（切片的读数不是读数）；推送侧只有 `BOOK_COVERAGE_PUSH=1` 或 `check_runner --coverage` 才量，开启时与 `tests` 合并为一次带覆盖率+junit 的量测、`cover-changed` 只判已有数据（`make.py cover --changed --judge-only`），发版档的 `cover` 步始终执行——一次完整量测是分钟级，放进每次提交门禁会推翻 `check_runner` 的分档设计。**量测本身与 `tests` 同一并行规则**：装了 `pytest-cov` 时套件按 `-n --dist loadfile` 分到各 worker，会话结束合并成一份覆盖率数据，逐文件读数与串行一致；没装时退回串行的 `coverage run`。`--changed` 的改动集为空时明确跳过并说明理由，不算失败 | `make.py cover`（快档）、`make.py cover --full`（含慢档）、推送侧的 `check_runner` 的 `cover-changed` 步（`make.py cover --changed`） | P1 |
| 历史痕迹 | 文档、代码注释、脚本/钩子/CI 注释与配置 `_note` 只描述当前状态：判**过程标签**（「第 N 轮」「第 N 批」、日期迭代）与**过程叙事**（尝试句按否定收尾、草稿叙事、带历史标记的回退、改了之前与之后成对的读数、台账证据栏里以连接词起头的承接）；不判的是单次读数（`long_lines 336 → 41`）、描述今天行为分支的回退（`缺失时回退到默认值`）、成段散文里的「另外，…」、`changelog.md`（版本历史归它）与 `plan.md`／`review-findings.md` 的 `rf-N`／`plan-N` 编号（编号归它们） | `traces.py`（`--kind docs\|code\|all`） | P0 |
| 多入口一致 | CLI/TUI/Web 三个渠道共用 `core/actions.py`，`status` 与 `llm-ask` 均可运行 | `src/test/test_llm.py` | P1 |
| LLM 配置 | provider 路由按 章节>书籍>场景 优先级解析；密钥只读环境变量；默认 mock 离线可跑 | `src/test/test_llm.py`、`data/config/llm_*.json` | P1 |
| 运行日志 | 日志写 `bookwright/logs/`，按天回滚；级别 `BOOK_LOG_LEVEL` > 配置 > INFO | `src/test/test_logging.py` | P1 |
| 书目录归属 | 每本书根下的顶层条目都在它自己的 `book.toml [paths]` 里：运行日志归树（`logs/`），树共享的目录用 `../../` 指向；出现未声明的目录或文件即判红，解析到书根之外的 `[paths]` 不授予任何白名单 | `audit/book_layout.py` | P1 |
| 工具链测试 | 单元 + 集成测试全绿：`make.py test` | `bookwright/src/test/` | P0 |
| 孤儿图片资产 | 图源目录里每个文件要么有正文图片行认领，要么在 `baselines/figure-orphans.json` 里记下一条写明了为何留的例外；两条都没有的文件逐个报出，并按「怎么修」分三种：`PAIRED_FENCE`（字节仍是某块围栏的渲染——图片行丢过一次，插回即可）、`LOST`（带生成标记的字节全书找不到对应围栏，这张图已没有源）、`HAND_DRAWN`（无生成标记，手工图无从比对）；「资产字节与它配对的那块围栏是否一致」仍归 `figure_assets`（`baselines/figure-assets.json`），本步不重判。存量按每资产计数棘轮：只许降，出现记录之外的孤儿即判红；记过账的资产不再是孤儿时提示收紧记录、不判红 | `audit/asset_orphans.py` | 内容 |
| 围栏外样例块 | 列 0、不在围栏内、连续 ≥2 行、以 `键:值`／`键=值` 开头或带框线字符（U+2500–U+257F）或带 ≥3 空格的列间空白、且不以中文句读收尾的行块，按「疑似未围栏样例」逐块报出（行号与块长）；列表项、表格行、标题、图片行、围栏标记、图注、HTML 注释、`**加粗标签**` 与缩进行都不算。存量按 `baselines/unfenced-samples.json` 的每手稿文件计数棘轮：只许降，任一文件上涨即判红，下降提示收紧记录。修法是把这段样例放回 `text` 围栏并按 `fence_ids` 的规则给它稳定 id | `audit/unfenced_samples.py` | 内容 |

`structure.py` 默认（`--gate-level p2`）时 P0/P1 硬检查必须全部通过，P2 段只打印 WARN 读数。

### 2.3 一道门禁一个目的

每道门禁只回答一个问题；出现第二个问题时拆新门禁，不叠加。`gate_trace.py`
校验"`make.py` 的判定步骤（`verify` 组）↔ 本节"一致，并要求本节点名过的脚本
都已接线。

| 门禁 | 唯一目的 | 相邻门禁的分界 |
| --- | --- | --- |
| `structure.py` | 章节结构与图号/围栏/标题层级是否成立 | 只管"骨架"，不管文字好坏 |
| `links.py` | 链接与锚点能否解析 | 只验可达性，不验内容 |
| `crossrefs.py` | `详见第X章《…》` 是否指向真实章节 | 只验跨章引用，不验链接语法 |
| `doc_drift.py` | 文档与配置的引用对象存在；同一事实只声明一次；每个模块都在文件夹地图里；用例总数等于实测；手册写出的阈值等于配置的值 | 只验"引用成立、声明唯一、数值相符"，不验可达性；手册里的数值只与 `docs/manuals/` 比，判据表里点名的键留给 `check_threshold_keys` |
| `web_routes.py` | `DESIGN-WEB.md` 的路由表与 `app/web.py` 的路由集合同名同数 | 只管「表与实现一致」，不判响应体形状（那由 web 的用例逐条断言） |
| `index_xrefs.py` | 索引条目/see-also 是否指回真实位置 | 只针对索引文件 |
| `captions.py` | 图注句式（动词开头、长度、含糊后缀）与图注/图体/所在小节标题是否同指一张图 | 图注文字与围栏图体、`###` 小节标题的对应关系 |
| `placeholders.py` | 围着图体的框里有没有这张图自己的内容（空壳模板）；`--json` 在白纸（空基线种子）下也输出合法机器读数 | 只看图体有没有内容；内容对不对、成员在不在归 `figure_facts` / `figure_members` |
| `figures.py` | 图号格式与正文引用是否配对 | 只管编号与引用计数；总数按三类（章内序列 / 字母变体 / 附录）分开打印，第一个数就是 `content_contract` 报的那个序列数 |
| `figure_clusters.py` | 图簇是否需要桥接句 | 只管多图成组的可读性 |
| `diagrams.py` | ASCII 图宽度与边框闭合 | 只管 ```text 图块 |
| `smart.py` | 图表覆盖密度（每章是否有足够图示） | 只出覆盖率，不评判单图 |
| `exercises.py` | 延伸思考的数量/难度/提示/锚点 | 只管练习段 |
| `prose_quality.py` | 逐章长句比对着 `books/<书标识>/baselines/prose_chapters.json` 的记录值只许降（`--ratchet`，门禁只跑这一半）；综合分归 `make.py report` 的记分板 | 不判综合分，不设第二个全局上限 |
| `style.py` | 写作硬规则（重复句、超长段、表格规模） | 只管结构化的文字规则 |
| `style_rules.py` | `style.json [style_rules]` 的词表与排版规则 | 配置驱动，改词表不动代码 |
| `style_schema.py` | `style.json` 结构是否合法、文档/配置是否混放、读方的兜底值是否等于打包默认 | 只验配置形状 |
| `config_schema.py` | 每个配置键都有登记与读者；同一键不得在两个配置文件里各写一遍 | 只管登记，不评判取值 |
| `content_depth.py` | 内容深度（前向引用、术语覆盖、摘录新鲜度、练习指向） | 只管"读者能不能跟上" |
| `source_refs.py` | 源码坐标与符号是否仍然有效（路径后缀消歧，歧义/缺失/越界/符号漂移均阻塞） | 只验坐标，不验内容 |
| `version_consistency.py` | 工具/源码/文档三版本一致 | 只管版本号 |
| `check_architecture.py` | 分层、依赖矩阵、渠道纯净、命名、docstring | 只管结构约束 |
| `script_contract.py` | 每个脚本的入口契约（docstring/main/退出码/`--json`） | 只管脚本外形 |
| `llm_policy.py` | LLM 只允许出现在散文场景与允许的层；密钥文件不入库 | 只管 LLM 边界 |
| `traces.py` | 文档与代码注释不得有过程痕迹（`--kind docs\|code\|all`） | 一个门禁两个范围，一个目的；只判过程标签与过程叙事，单次读数、行为分支式的回退、成段散文里的连接词不判（台账文件只判其证据栏） |
| `file_length.py` | 文件行数预算 | 只管规模；台账写回归 `core/ledger.py`（`make.py ledger`） |
| `gate_trace.py` | 门禁表与实现的可追溯：判定步骤必须在表里、表里点的脚本必须接线；档位的步骤集合必须能跑，且与 testplan §1 所述一致 | 只管登记一致性，不判档位之间谁包含谁 |
| `requirement_trace.py` | 每条需求是否有判据载体 | 只管追溯，不评判据本身是否够强 |
| `portability.py` | 移植性：文本 `open()` 均显式 encoding；ASCII locale 下入口可运行 | 只管环境适配，不评判内容 |
| `test_redundancy.py` | 测试套件卫生：重复用例体、被别处完全覆盖的整个套件（按 AST 追踪 `self.mod.<sym>`/`load_module`/`import_module` 绑定，同一模块的符号集是真子集且不少于四个）、无断言用例、非 TestCase 内的 test_*、同名遮蔽；松散断言（按断言接受的退出码判断，成功与失败都接受即为松散）与被子集覆盖的套件只登记存量（`books/<书标识>/baselines/test-redundancy.json`）、新增即失败 | 只管测试代码，不判业务 |
| `perf_baseline.py` | 交付速度：各步骤耗时对比评审基线（`books/<书标识>/baselines/perf.json`；无基线时退回滚动窗口中位数），超阈值提示（默认 advisory）。基线同时留每步的 `p90`：中位相同而尾部不同时，回退只有 p90 看得出来 | 只管速度退化，不判正确性 |
| 顺序依赖探测（order_dependence，人工触发） | 正序/逆序各跑一次，结果不同即报；不进 `check`，慢档执行 | 只管顺序敏感性，不判正确性 |
| `typecheck.py` | pyright 静态类型检查 | 只管类型 |

合并原则：目的相同且扫描面重叠 → 合并（`traces.py` 用一个脚本覆盖文档与代码两个范围）；
目的不同只是对象相近 → 保持独立（`captions`/`figures`/`diagrams` 都看图，但判据互不重叠）。

报告类（不是门禁，不进 `make.py check`，因此不写入上表）：六维计分卡（`make.py
report`）、`balance` 的计量输出（`--json`），以及计分卡使用的
文档风格度量（prose_quality，句长/列表/坐标密度），它出分不拦截；`make.py
compare`（两个状态的手稿与产物全维度比对，报告写到 `[reports].dir`），以及读者侧度量
（`audit/comprehension.py`：首句、摘录解释、图示引用等六项代理指标，先只报数），
以及只读交叉评审（`core/review_paragraph.py`：模型对已完成小节产出语义 findings，
每条引用必须逐字落在正文里否则丢弃，结论写临时目录，不改手稿、不改任何门禁的退出码），
以及把该评审与按行判红的判据并排的合并视图（`core/review_merge.py`：交集是必修，
只有一边的差集只作建议；计分卡把已合并的章数与交集/差集计数作为「语义评审」一并印出，
不计分、不改变退出码），以及多轮审稿编排（`core/review_rounds.py`：technical/structure/reader
三视角按各轮调用，逐字引用校验后跨视角与各轮去重，报告写 `state/review-report.json`，
不碰手稿与基线），以及长文起草—审稿—修复编排（`core/longform_rounds.py`：经证据上下文缝取章节证据上下文，按 `architecture`/`flows`/`tradeoffs`/`section` 提示词与契约起草，拒收证据外坐标并回退确定性文本，
三视角逐字引用审校后带 findings 有界修复重试，去重后报告写 `state/longform-report.json`，只读不碰手稿与基线；LLM 模式 `analyze-llm`/`replan-chapters` 写章后经 `core/ingest_report.py` 自动跑有界后置审稿，开关/轮数读 `book.toml [llm].longform_review` 与 `longform_rounds`，失败不改生成动作退出码，确定性模式不触发；`longform-review` 动作在 CLI/TUI/Web 共用同一只读审稿），以及生成书质量收口：`ingest/back_glossary` 在章节生成后从 outline 证据与章节文本补全有界术语表（保留人工条目），`lib/_prose_format` 对生成散文与 `clean_reply` 拆短句/折行并保护表格、代码围栏、标题、图注、坐标与跨章引用标题，`lib/_sentences`/`_mdutil.reference_only` 让参考索引行不计作长句/超长行，`ingest/chapter_groups` 拆重依赖分量并合并薄桶，`core/longform_rounds.py --apply` 仅在契约/引用/`source_refs`/`crossrefs` 校验通过并备份后写入手稿（默认只读，失败回滚）；对应读数以 `book_quality` 的 `metrics.quality` 记录在 `docs/archive/v0.10/book-readability/plan.md` 与 `quality-benchmark/plan.md`；以及覆盖矩阵（`audit/source_coverage.py`：公开包、实质单元与关键 API
逐项报是否有章节映射与正文证据，默认严格退出，`--report-only` 只报不判；无源码清单时
写明 `no-inventory` 并退出 0），以及通用书籍评分报告（`audit/book_score.py`：从覆盖矩阵、
跨章引用、空壳图、测试污染与章节深度汇总确定性 0–100 分，支持 `--json`，无清单/无手稿时优雅降级），
以及陌生仓库成书质量基准报告（`core/book_benchmark.py`：可选脚手架/重建/模板同步/确定性或 LLM 分析后串联上述门禁与评分/覆盖/LLM 用量/长文报告，输出 `data/tmp/benchmarks/<slug>-<timestamp>.json`）。基准的盲测协议、人工评分维度、通过阈值、语料放置口径与实验记录模板一律以 `benchmark-rubric.md` 为准，本表不重复；基准报告另采集 `metrics.quality`（`audit/book_quality` 的 `totals`/`readings`：可读性平均句长、重复句比、超长行、术语/练习/章长/坐标逐章读数与 `problems`；`problems` 同时写入报告 `gaps`，不作门禁）。工具链侧与基准相关但不属于基准协议的实现口径：共享源码发现按隐藏目录与 `venv/node_modules/vendor/build/dist/target/generated/out/__pycache__/site-packages/egg-info` 修剪产物目录，Python 适配器按全局项目包映射解析相对/绝对导入并只把 PascalCase 接收者计作类型调用；覆盖矩阵与章节规划按包名和声明路径段（tests/test/examples/docs_src/docs/benchmarks/spec/fixtures/demo/samples/scripts 等）排除测试/示例/脚手架包，章节预算按包数与实质单元数有界缩放并让多包章标题与主导包单元一致；`outline` 的 `unit_surface` 与章节 §3.3.1 索引覆盖全部公开实质单元，覆盖矩阵包含函数自 API 与 Java 接口隐式公开方法；证据匹配使用坐标/Token 缓存索引，大仓门禁需在超时预算内完成；LLM 契约按单条符号/坐标核对并在截断时保留引用，长文审稿后置检查在 `book.toml` 重写后先刷新配置，Anthropic thinking 开关/预算透传且失败响应计入用量账本；渠道层经 `core/llm_session.py` 访问会话用量以守住 `llm_policy` 分层边界。

固定语料统一离线评估入口（`core/book_eval.py`）不是门禁、不进 `make.py check`：读固定语料清单，
条目可用 `generate`（`none`/`deterministic`）声明各自模式并覆盖 `--generate` 默认值（书条目只允许 `none`），
对每个条目以同配置连续运行两次 `core/book_benchmark.py`，严格比对 metrics/gates/failures/gaps/outcome/scope/ledger
的规范化投影，校验语言库存黄金夹具与 LLM 用量零变化，报告与 diff 落 `data/tmp/eval/`；不写书、不调用模型、不改判定步骤。

受控单章运行批次（`core/controlled_run.py`）不是门禁、不进 `make.py check`：先经 `audit/paid_gate.py --chapter` 检查离线门禁、章作用域与预算/失败前置（配置 `llm_settings.json [budget]` 或 `--budget`，缺省不限、显式 `0` 拒绝任何调用；树级 `llm_settings.json` 默认不设 `[budget]`，避免整书付费复跑被默认上限截断；拒绝时零模型调用），再以 `core/book_benchmark.py --chapter --generate llm` 做只改目标章的受控运行，核对 12/12 基准门禁、生成 `audit/review_packet.py --chapter` 自包含评审包，并把作用域、章、token、金额、耗时、拒收草稿与门禁结果写入 `data/tmp/controlled-runs/` 的报告与账目；长时间运行经 `scripts/run-long.sh start` 后台启动、一次 `status` 收结论，不 sleep 轮询。单次模型失败不自动重试，失败与拒记账目可供 `paid_gate --ledger` 在后续运行前置拒绝。批次还记录 `acceptance`（零未解决拒收、12/12 门禁、零作用域泄漏、评审包完整、零拒绝）与同配置成本拆解（`audit.cost_audit`），任一项不满足即退出 1。

生成章节缺陷契约（`lib.chapter_defects`）由生成前写盘校验与 `book_quality` 报告门禁共用：分层图缺边、表头计数不符、小节编号断号、术语占位句、跨节重复模板句、类型注释重复、字段/分支计数不符等硬零项，新模板或新生成句必须先通过同一份契约（`audit.quality_defects` 为审计侧入口）。

### 2.4 需求判据对照

`requirements.md` 声明“要什么”，本表声明“怎么判”。两者用编号对齐且一一对应：
一条需求只有一行，一行只指向一条需求；载体可以是一个门禁、一个测试文件、一个
工作流，也可以写 `人工复核`（无单文能证明）。`requirement_trace.py` 双向比对
两边编号，并确认点名的载体在仓库里真实存在。

| 需求 | 判据要点 | 判据载体 |
| --- | --- | --- |
| FR-01 | 全部章 H1 唯一、顺序稳定、层级连续 | `structure.py` |
| FR-02 | 每小节图数达标，图号唯一且有图注 | `smart.py`、`figures.py` |
| FR-03 | 源码引用写成 `[sources] package_prefix` 之下的路径且可解析 | `source_refs.py` |
| FR-04 | 章间引用指向真实章节 | `crossrefs.py` |
| FR-05 | 术语表覆盖高频术语并有章节指引 | `src/python/manuscript/glossary.py` |
| FR-06 | 索引三档条目均指回真实章节 | `index_xrefs.py` |
| FR-07 | 章末必备段落齐备（哪几段由书的 `[sections] per_chapter` 声明，叫什么由语言包给出；本章小结→延伸思考→延展阅读的先后由 `exercises.py` 判） | `structure.py`、`src/python/audit/exercises.py` |
| FR-08 | 每章题量、难度、提示行、回顾锚点齐备 | `exercises.py` |
| FR-09 | ASCII 图宽度、框线一致、无行尾空白 | `diagrams.py` |
| FR-10 | 图注动宾起首、长度在区间、图簇有桥接句 | `captions.py`、`figure_clusters.py` |
| FR-11 | 附录 A 三条端到端链路可追到源码坐标 | `src/python/manuscript/case_studies.py`、人工复核 |
| FR-12 | 附录 B 说明相邻版本的影响 | 人工复核 |
| FR-13 | HTML 侧边栏与印刷目录两级与标题一一对应 | `structure.py`、`links.py` |
| FR-14 | PDF 为 A4、字体嵌入且 Type3 不超过配置上限、大纲与目录可点击 | `verify_pdf.py` |
| FR-15 | EPUB 容器、清单、阅读顺序、导航齐备 | `verify_epub.py` |
| FR-16 | 封面统计与正文实际内容一致 | `cover.py`、`structure.py` |
| FR-17 | 术语与排版统一，无新增违规 | `style_rules.py` |
| FR-18 | 代码摘录与源码当前版本一致 | `content_depth.py`、`source_refs.py`、`src/python/core/source_sync.py` |
| FR-19 | 换书、换系统、换字体只改配置：字号与行距由栏宽与每行字数推导；纸面字体须存在且可嵌入、屏幕字体只声明不嵌入；判据取 `DENSITY` 与 `CHAPTERS` | `verify_pdf.py`、`verify_epub.py` |
| FR-20 | 历史状态可冻结可回收：列／建（手稿／产物／成对）／删（进回收站、可恢复、可清空）／比对（只比它承载的一侧），三处入口一致 | 人工复核（快照三入口各一遍：命令行、交互界面、网页） |
| FR-21 | 构建副本可管理：按日期列出（日期、内容、文件数、占用、保留天数）、删除进回收站、按原日期恢复（占用即拒绝）、清空 | 人工复核（归档三入口各一遍：命令行、交互界面、网页） |
| FR-22 | 产物与正文同版：交付记录写下正文摘要与产物尺寸，检查判 `dist/` 是否由当前正文生成，不同版即报「重新交付」 | `artifact_manifest.py`（步骤 `artifact_freshness`） |
| FR-23 | 改动集合的覆盖率受约束：逐文件覆盖率不低于该书记录基线；量测用同一条快档套件 | CI 编排（发版 `cover` 步始终量；推送侧 `cover-changed` 默认关、由 `BOOK_COVERAGE_PUSH=1`／`--coverage` 打开并与 `tests` 合并；逐文件基线记在书的基线文件里） |
| FR-24 | 文风读数按章棘轮收敛：逐章长句比只许降（允许在约定容差内抖动）；合并稿重复句比受同一上限约束，超限记入问题并点名 | `prose_quality.py`（步骤 `prose_ratchet`）；合并稿读数在报告类记分板上（`src/python/audit/book_quality.py`，不进 `make.py check`），人工复核 |
| FR-25 | 生成块按章可配置：声明白名单即只插其中的块，空列表＝不插，未声明＝全量，写错块名即退 2 | 人工复核（改书的白名单后跑标记预览，逐章对块数） |
| FR-26 | 产物与手稿全维度分析报告可从 CLI/Web/TUI 触发、Agent 用 `--json` 读；读数与快照比对共用 `src/python/lib/metrics.py`；三端格式一致，TUI 可滚动查看完整报告 | `src/python/audit/content_report.py`、`src/python/lib/metrics.py`、`src/test/test_audit_content_report.py`、`src/test/test_core_content_report_action.py`、`src/test/test_app_web_content_report.py`、`src/test/test_app_tui_content_report.py` |
| FR-27 | 固定语料按清单两次确定性运行，规范化投影逐项一致，语言黄金夹具通过且 LLM 用量零变化，报告与 diff 落盘而不改书 | `src/python/core/book_eval.py`、`src/test/test_core_book_eval.py` |
| IR-01 | 单一入口跑完一次完整检查 | `make.py` |
| IR-02 | 按改动域分档，编辑期窄档单次等待上限 300 秒，耗时读 `perf_baseline.py` | `src/python/check_runner.py`、`perf_baseline.py` |
| IR-10 | 换一本书只换书根：路径、派生状态、基线、产物随之改变，互不覆盖 | `src/test/test_lib_config_books.py` |
| IR-11 | 源随书绑定：换源不会被静默忽略，基线指纹不符时要求复核 | `src/python/audit/content_volume.py` |
| IR-12 | 已发布版本只在归档里：版本目录含三份台账、索引可打开、主文档不再留有已归档版本 | `src/python/audit/doc_archive.py` |
| IR-13 | 多份手稿互不覆盖：状态、基线与产物名按版本分开，单版本行为不变 | `src/python/lib/_config.py` |
| IR-14 | 分析语言由配置声明：新增语言＝适配器 + 注册表一行，后缀与坐标匹配取 `sources.suffixes`；C 按目录切包，头文件声明与非 `static` `.c` 顶层函数定义构成公开面 | `src/python/ingest/languages/__init__.py`、`src/test/test_languages.py` |
| IR-15 | 工具链不依赖具体书籍：书级身份/章节/术语只在书配置，代码出现本书专名即红 | `src/python/audit/check_architecture.py`、`src/test/test_audit_check_architecture.py` |
| IR-16 | 工具链不依赖具体源码仓库：路径/包前缀/版本只从 `[sources]` 读，项目名从配置推导 | `src/python/audit/check_architecture.py`、`src/test/test_source_suffix_registry.py` |
| IR-17 | 书籍与编程语言松耦合：语言实现只在适配器与注册表，书与章节/门禁/渲染不绑定语言 | `src/python/ingest/languages/__init__.py`、`src/test/test_language_inventory_golden.py` |
| IR-18 | 多书互不污染：每书目录与状态独立，`.active` 只记录选择，不携带配置 | `src/test/test_lib_config_books.py`、`src/test/test_app_tui_interaction.py`、`src/test/test_app_web.py` |
| IR-03 | 分档不改判据：只改现在跑哪些步骤，跑到的步骤用同一套判据，不因档位抽样或放宽 | `src/python/check_runner.py` |
| IR-04 | 失败给出文件与行号，退出码非 0 即失败 | `script_contract.py` |
| IR-05 | 检查与构建离线完成 | `src/test/_netguard.py`、`src/test/test_network_isolation.py` |
| IR-06 | 三入口共享同一份动作与状态 | `src/test/test_llm.py`、`src/test/test_app_web.py` |
| IR-07 | 状态摘要一屏，含阶段与最近一次结果 | `src/test/test_app_tui_interaction.py` |
| IR-08 | 耗时步骤打印阶段，失败不吞掉已有结果 | `src/python/check_runner.py`、`src/test/test_logging.py` |
| IR-09 | 已接受问题可读，消失条目提示收缩 | `src/python/lib/_baseline.py` |
| NFR-01 | 逐章体量与交付页数不低于基线 | `content_volume.py` |
| NFR-02 | 连续两次构建的 HTML 逐字节一致（`test_build_is_idempotent`；CI 不另跑二次构建） | `src/test/test_pipeline_build.py` |
| NFR-03 | 依赖版本固定，交付只用项目解释器 | `make.py`、`bootstrap.sh` |
| NFR-04 | 存量入基线，新增同类问题失败 | `src/python/lib/_baseline.py` |
| NFR-05 | 四档耗时在预算内（性能门禁为 advisory：对比评审基线给提示，硬预算由 CI 墙钟记录） | `perf_baseline.py` |
| NFR-06 | PDF 不超过随页数增长的配置预算、EPUB ≤ 10 MB | `verify_pdf.py`、`verify_epub.py` |
| NFR-07 | 历史稿只读，不入构建与扫描 | `src/python/manuscript/snapshot.py` |
| NFR-08 | 阈值与路径全部读配置，不内联 | `check_architecture.py`、`style_schema.py` |
| NFR-09 | 三平台一致：显式编码、无绝对路径 | `portability.py` |
| NFR-10 | 检查与构建阶段零出站连接 | `src/test/test_network_isolation.py` |
| NFR-11 | 源文件与文档长度受预算约束 | `file_length.py` |
| NFR-12 | 文档与注释只描述当前状态 | `traces.py` |
| NFR-13 | 松耦合可机检：换书/换仓库/换语言/换渠道不改工具链，越界由架构与契约门禁判红 | `src/python/audit/check_architecture.py`、`src/test/test_toolchain_contract.py` |

## 3. 格式的判法

体例（怎么写）只归 `../manuals/how-to-write.md`：图注 §6.2/§14、围栏与源码引用 §4.2/§4.3、跨章引用 §5。
本节只登记「格式由谁判、判在什么级别」——级别与判据名称见 §2.2 的对应行：

| 格式面 | 判据载体 |
| --- | --- |
| 图号唯一连续、图注体例与长度 | `structure.py`、`captions.py` |
| 代码围栏成对、语言标注与内容一致 | `structure.py`、`diagrams.py` |
| 源码路径与 `ClassName.java:行号` 可解析、摘录与源码一致 | `source_refs.py`、`content_depth.py` |
| 跨章引用指向真实 H1 | `crossrefs.py` |
| 术语与排版统一、无新增违规 | `style_rules.py` |

## 4. 交付形态专项验收

日常交付只跑 §1 的命令；本节只列「非日常形态」验收什么、谁判。**怎么做不在本文**：命令与流程见
`scripts-and-reference.md`，成书排版规格见 `../manuals/how-to-write.md`，渲染实现见 `technical.md` §4.4。

| 形态 | 验收项 | 载体 |
| --- | --- | --- |
| 标准 PDF | 判据同 §2.2「PDF 渲染与 TOC 链接注入」「PDF 交付」；重跑走同一套交付步骤，顺序由步骤表决定（压缩只发生在最后一个写入者身上一次） | `make.py deliver` 内的 `render/to_pdf.py`（含 TOC 链接）、`render/verify_pdf.py` |
| 印刷版 PDF | 与标准版同一页框与栏宽，只多印刷 profile（章首横幅、点线目录）；`COLUMN`、`PAGE_SIZE`、`FONTS`、`OUTLINE`、`DENSITY` 与 `TOC_LINKS` 的判据与标准版相同。生成与判定都是步骤表里的两步：`make.py print`（`print_pdf` 渲染 → `verify_print` 用 `verify_pdf.py --print` 判定），印刷版目录的链接目标由 `print_pdf` 在渲染后写回（Chromium 分章拼接会把跨部分目录写成无目标矩形） | `render/print_pdf.py`、`render/verify_pdf.py` |
| EPUB | 判据同 §2.2「EPUB 结构」；分卷与目录深度的取值见 `technical.md` §4.4。阅读侧另看两处：`epubcheck` 的 `error` 为 0（§2.2「EPUB 阅读侧」），以及手工抽检——目录条目跳转、脚注回链、代码块横向溢出（阅读器里不折行）、中文字体替换后是否仍可读 | `make.py deliver` 内的 `render/to_epub.py`、`render/verify_epub.py`、`render/epubcheck.py`、人工抽检 |

不进 `make.py` 的形态，其验收就是「把同一个判据跑一遍」：没有自动门禁不等于人工看图。

## 5. 拒绝标准

判据以 §2.2 为准：表中任一阻塞门禁（P0/P1、「内容」，以及按阈值或棘轮判定的 P2）未通过即不得交付，本文不另列一份。额外两条流程性拒绝：

- 缺失核心章节、核心流程或核心算法（规模判断，不是形式判据）。
- 管理文档之间存在版本、路径、流程或职责冲突。

## 6. 维护周期

本文只在判据变化时更新：新增一道门禁补一行（§2.2）、改级别改一处（§2.1）、新增需求补 §2.4
一行。日常与发布的运行节奏见 `docs/manuals/how-to-use.md`；基线的建立与收缩见
`content-quality-policy.md` §4。
