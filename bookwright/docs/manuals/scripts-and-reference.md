# 脚本与命令参考

> 维度：**参考——全部可执行入口与参数的字典**
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> **定位**：按用途分类的脚本字典——日常封装、编排与报告、单入口、渠道、领域、生成、手稿、门禁、交付，
> 每条写清「干什么、怎么跑、判什么」。**怎么用这本书**见 `how-to-use.md`，**配置怎么改**见 `how-to-config.md`；
> 本文件只回答「某个命令干什么」。
> 全部可执行入口的唯一清单。日常优先用 `bookwright/scripts/` 下的封装脚本，不必直接和 Python 解释器打交道；
> 需要细粒度控制时再用 `make.py` 或分层脚本。

## 目录

- [命名约定](#1-命名约定)
- [一览](#一览)
- [日常封装脚本](#2-日常封装脚本bookwrightscripts)
- [单入口 `make.py`](#3-单入口-srcpythonmakepy)
- [渠道入口](#4-渠道入口-srcpythonapp)
- [领域层](#5-领域层-srcpythoncore)
- [源码 → 手稿](#6-源码--手稿-srcpythoningest)
- [手稿维护](#7-手稿维护-srcpythonmanuscript)
- [质量门禁](#8-质量门禁-srcpythonaudit)
- [交付渲染](#9-交付渲染-srcpythonrender)
- [公共库](#10-公共库-srcpythonlib不是入口)
- [该用哪个](#11-该用哪个)
- [按需执行的工具脚本](#按需执行的工具脚本)

## 一览

| 命令 | 分类 | 一句话 |
| --- | --- | --- |
| `scripts/bookctl` | 封装 | 统一分发器，`<action>` 转发到 `app/cli.py` |
| `scripts/launch.sh` | 封装 | 交互入口：默认 TUI，`cli <action>` / `web` 切渠道 |
| `scripts/bootstrap.sh` | 封装 | 建 `.venv`、装 `requirements*.txt`；`--with-epubcheck` 另装阅读侧校验工具 |
| `scripts/python` | 封装 | 一次性的项目解释器命令，避免落到系统 `python3` |
| `scripts/check.sh` / `.ps1` | 封装 | 唯一档位入口：`p0/p1/p2`（或 `fast/full/release`）与 `docs`、`manuscript`、`config`、`tests`、`code`、`quick`，其余参数透传给 `check_runner`（`--json` 机读） |
| `scripts/_python.sh` / `.ps1` | 封装 | 解释器解析（`$PYTHON` 覆盖 → `.venv` 优先 → 自动 bootstrap → 带提示回落），被上述脚本引用 |
| `scripts/new-book.sh` | 封装 | 脚手架：新书或翻译版的五份文档侧配置 + 派生 `style.json` 与基线种子 |
| `scripts/check-book.sh` / `.ps1` | 封装 | 一本书的内容门禁：先 `build`，再 `make.py check --category content`；`--no-build` 复用现有合并稿。每本书的 CI 作业跑的就是它 |
| `scripts/check-content-edit.sh` / `.ps1` | 封装 | 改手稿后、提交前跑的四问：`compare_prose`（事实没丢）、`comprehension`（术语定义没被拆走）、`content_contract`、`claims`；任一红则非零退出 |
| `scripts/check-churn.sh` | 封装 | 列出格式 churn（空白差异，或 `.py` 语法树相等）的文件，提交前复原 |
| `scripts/check-realtree.sh` / `.ps1` | 封装 | 真实树 digest 快照：首次记录归一化 inventory 与哈希，之后比对并列出字段级差异（`--book` / `--root` / `--snapshot` / `--update`） |
| `scripts/run-long.sh` | 封装 | 长命令后台化：`start` / `status` / `stop` |
| `scripts/run-chapter-loop.sh` | 封装 | 无人值守章节批次：隔离副本里循环写作→门禁→评审包→双盲评→修订，`--out` 落状态与产物，可断点续跑 |
| `scripts/run-chapter-supervisor.sh` | 封装 | agent-in-the-loop 章节监督：循环停滞→缺陷摘要→`pi -p` 调查修复→重启下一轮，`--max-cycles` 限制修复轮数 |
| `scripts/release.sh` | 封装 | 发布：`status` / `gate` / `publish` / `manifest` |
| `scripts/install-hooks.sh` | 封装 | 把 `core.hooksPath` 指到 `.githooks/`（pre-commit=P0，pre-push=P1） |
| `src/python/check_runner.py` | 编排 | 档位编排器，本地与 CI 共用；日记与 JSON 摘要 |
| `src/python/test_report.py` | 报告 | 测试报告：跑、重跑失败项、收集、耗时对比、清理 |
| `src/python/release.py` | 发布 | 工具链发布清单与标签（只认 `TOOL_VERSION`） |
| `src/python/audit/failure_extract.py` | 报告 | 从长日志收出「哪个用例、什么原因」 |
| `src/python/make.py` | 单入口 | 按组串起下层脚本：`check`／`build`／`test`／`cover`／`report`／`deliver`／`doctor` |
| `src/python/app/cli.py` | 渠道 | 单次执行动作 |
| `src/python/app/tui.py` | 渠道 | 交互菜单；`--once <action>` 脚本化 |
| `src/python/app/web.py` | 渠道 | 本机 Web 控制台 |
| `src/python/core/actions.py` | 领域 | 动作执行的唯一实现，三个渠道共用 |
| `src/python/core/menu.py` | 领域 | 菜单模型、确认策略、运行回报 |
| `src/python/core/settings.py` | 领域 | 可改配置项的读写与校验 |
| `src/python/core/scaffold.py` | 领域 | 新书脚手架（`new-book.sh` 的实现） |
| `src/python/core/book_benchmark.py` | 领域 | 陌生仓库成书质量基准：可选脚手架/重建/模板同步/确定性或 LLM 分析，跑现有门禁并写 `data/tmp/benchmarks/` JSON 报告与摘要；`--chapter` 限定单章并记录作用域与受影响文件 |
| `src/python/core/book_eval.py` | 领域 | 固定语料统一离线评估：按 manifest 两次确定性运行并比对指标/门禁，条目可声明 `generate` 覆盖默认模式，校验黄金夹具与 LLM 用量零变化，报告落 `data/tmp/eval/` |
| `src/python/core/controlled_run.py` | 领域 | 受控单章批次：离线付费闸门→单章 LLM 基准→12/12 门禁检查→评审包→报告/账目（`data/tmp/controlled-runs/`），`run-long` 兼容 |
| `src/python/core/draft_paragraph.py` | 领域 | 按读者侧读数挑最弱章节，起草一段并写成提案 |
| `src/python/core/apply_proposal.py` | 领域 | 提案落稿闸门（契约 + 事实位 + 读者侧不降） |
| `src/python/core/author_chapter.py` | 领域 | 结构化章节作者工作流：组装提示词、多轮写作/修复、校验拒收与确定性回退，产物只落 `--out` |
| `src/python/ops/chapter_loop.py` | 领域 | 无人值守章节循环：隔离副本→作者→门禁→评审包→双盲评→反馈修订，状态/预算/断点任务落 `--out` |
| `src/python/ingest/digest.py` | 生成 | 源码树 → `state/source-inventory.json` |
| `src/python/ingest/outline.py` | 生成 | 清单 → 章节大纲 |
| `src/python/ingest/chapters.py` | 生成 | 大纲 → 手稿（`--force` 覆盖正文） |
| `src/python/ingest/figureblocks.py` | 生成 | 依赖图 / 调用链写进 `generated:figure` 块 |
| `src/python/manuscript/cover.py` | 手稿 | 量封面统计与「源代码信息」表，写成令牌的事实 |
| `src/python/manuscript/glossary.py` | 手稿 | 术语表生成、覆盖率、章节引用校验 |
| `src/python/manuscript/index.py` | 手稿 | 索引生成与层级检查 |
| `src/python/manuscript/snapshot.py` | 手稿 | 历史稿/产物冻结为只读快照，`verify`／`link`／`diff` |
| `src/python/manuscript/excerpt.py` | 手稿 | 源码摘录工具：粘贴块、核对、按源码重定位 |
| `src/python/lib/_archive.py` | 库 | 归档副本的目录与策略走读（写方 `manuscript/archive.py` 与管理方 `core/archives.py` 共用） |
| `src/python/core/archives.py` | 领域 | 归档副本：列、移进 `.trash`、回收站列表／按原日期恢复／清空 |
| `src/python/app/tui_archives.py` | 入口 | 归档屏与归档回收站屏的行（一日期一行，`x` 删、`Enter` 恢复） |
| `src/python/manuscript/baselines.py` | 手稿 | 基线账本：列出形态与归属门禁 |
| `src/python/audit/*.py` | 门禁 | 全部门禁与报告脚本（含覆盖矩阵 `source_coverage.py` 与评分 `book_score.py`），逐条见 §8 |
| `src/python/render/merge.py` | 交付 | 章节 → 合并 Markdown |
| `src/python/render/to_html.py` | 交付 | 合并 Markdown → HTML |
| `src/python/render/to_pdf.py` | 交付 | HTML → 标准 PDF（大纲、TOC 页码、文本层） |
| `src/python/render/print_pdf.py` | 交付 | 印刷版 PDF（章首横幅、点线目录） |
| `src/python/render/to_epub.py` | 交付 | HTML → EPUB |
| `src/python/render/verify_pdf.py` | 交付 | PDF 判据（两版同一套规则） |
| `src/python/render/verify_epub.py` | 交付 | EPUB 结构判据 |
| `src/python/render/epubcheck.py` | 交付 | EPUB 阅读侧校验（缺工具即跳过并说明） |
| `src/python/render/pdf_size.py` | 交付 | 体积步骤：只重写文件结构，字体不动 |
| `src/python/lib/*.py` | 公共库 | 不是入口，见 §10 |

门禁逐条不在这里再列一遍：§8 是它们唯一的表（同一件事不写两处）。

## 1. 命名约定

| 位置 | 约定 | 例 |
| --- | --- | --- |
| `bookwright/scripts/` | 薄封装：`bookctl` / `launch` / `check` / `new-book` / `bootstrap` 等固定入口；同功能的多个档位收进 `check.sh <mode>` | `check.sh`、`new-book.sh` |
| `src/python/<层>/` | 目录定类别、文件名写对象，不加动词前缀 | `audit/links.py`、`render/to_pdf.py` |
| `src/python/lib/` | 内部模块用下划线前缀 | `lib/_config.py` |
| `src/python/mutation_smoke.py` | 变异抽查（评审用）：把工具链与测试复制到临时目录，逐条施加条件/布尔变异并跑该模块的用例，列出存活的变异 | `python src/python/mutation_smoke.py --module audit/content_volume.py --tests test_audit_content_volume_branches.py` |

`bookwright/scripts/` 的文件名由 `audit/check_architecture.py` 机检：只允许下列前缀：
`bookctl`、`launch`、`bootstrap`、`check`、`new`、`release`、`run`、`install`
（可用后缀区分对象，如 `check-book.sh`、`check-content-edit.sh`）。

## 2. 日常封装脚本（`bookwright/scripts/`）

| 脚本 | 作用 |
| --- | --- |
| `bookctl` / `bookctl.ps1` | 统一分发器：`bookctl <action>` 转发到 `app/cli.py`；解释器走 `scripts/_python.sh`（Windows 走 `_python.ps1`，与 `launch`/`python` 同规则）（`bookctl new` 转发到 `core/scaffold.py`，`bookctl make` 转发到 `make.py`） |
| `launch.sh` / `launch.ps1` | 交互入口：默认进 TUI，`launch.sh cli <action>` / `launch.sh web` 切渠道 |
| `bootstrap.sh` / `bootstrap.ps1` | 建 `.venv`、装 `requirements*.txt`（首次使用由 `launch` 自动调用，也可手动跑一次）；`--with-epubcheck`（或 `BOOK_EPUBCHECK=1`）另把 `epubcheck` 下到书的 `books/<书标识>/tmp/epubcheck/`，EPUB 的阅读侧校验才有读数 |
| `python` | 临时命令用项目解释器：`bookwright/scripts/python - <<'PY'`。解析规则同 `_python.sh`（`.venv` 优先，缺失时自动 bootstrap，仍不可用则带提示回落系统 `python3`），免得一次性片段跑到系统的 `python3` 上——两者的依赖版本不同，同一个脚本会给出不同答案而输出里看不出来 |
| `_python.sh` / `_python.ps1` | 解释器解析（被上列包装引用）：`.venv/bin/python`（Windows `.venv\Scripts\python.exe`）优先，可用 `$PYTHON`（Windows `$env:PYTHON`）显式覆盖；`.venv` 缺失时先自动跑 `bootstrap.sh`/`bootstrap.ps1`（`BOOK_NO_AUTO_BOOTSTRAP=1` 可关），仍不可用且系统有 `python3`/`python` 就带提示回落，连解释器都没有才报错。`BOOK_ALLOW_SYSTEM_PYTHON=1` 跳过自动 bootstrap 直接用系统解释器（给 CI 调试用，交付流程不用） |
| `new-book.sh` / `.ps1` | 脚手架：生成新书（或翻译版）的五份文档侧配置 + 按目标语言派生的 `style.json` 与打包默认基线种子 |
| `check-churn.sh` / `.ps1` | 列出被格式化器改过、没有人做过决定的文件，用于提交前复原：空白差异，以及 `.py` 两版语法树逐字相等（引号归一化也算） |
| `check-content-edit.sh` / `.ps1` | 改手稿后提交前的四问：事实没丢、术语定义没被拆走、图与引用一致、没有新增无据断言 |
| `run-long.sh` / `.ps1` | 长命令后台化：`start <标签> -- <命令>` 起一个带日志与 pid 的步骤，`status` 读结论、`stop` 停进程组 |
| `run-chapter-supervisor.sh` | agent-in-the-loop 监督：`--book <目录> --chapter <章文件> --out <批次目录> [--max-cycles 5] [--stall-patience 5] [--agent-command 'pi']`；循环返回 `stalled-score`(5) 后调用 `pi -p` 读 `defect_digest.json/md` 并按 pipeline/llm/mixed 改代码/提示，运行定向测试后自动重启循环；状态写 `<out>/supervisor_status.json`、agent 日志写 `<out>/agent-cycle-N.log` |
| `run-chapter-loop.sh` | 无人值守章节批次：`--book <目录> --chapter <章文件> --out <批次目录> [--max-iterations N] [--max-cost CN] [--max-calls N] [--stall-patience N]`；每轮隔离副本作者→一致性/质量门禁→单章评审包→2 名独立盲评→反馈修订，状态写 `<out>/status.json`、通过写 `<out>/PASSED`，重复运行从下一轮续跑；连续 `--stall-patience`（默认 5，0=关闭）轮无最佳分提升时写 `defect_digest.json/md` 并以 `stalled-score` 停机等 agent 介入；不含预算/调用上限时默认不限；建议用 `nohup`/tmux 脱离对话运行 |
| `check.sh` / `check.ps1` | 唯一档位入口：`p0`、`p1`、`p2`（或 `fast`、`full`、`release`）与 `docs`、`manuscript`、`config`、`tests`、`code`、`quick`，其余参数透传 |
| `release.sh` / `.ps1` | 发布流程：`status` / `gate`（P2）/ `publish --title`（P2 + 写发布清单）/ `manifest` |
| `install-hooks.sh` / `.ps1` | 把 `core.hooksPath` 指到仓库内的 `.githooks/`（pre-commit=P0，pre-push=P1） |

全部支持 `PYTHON=/path/to/python`（Windows `$env:PYTHON`）覆盖解释器。

### 测试报告与归档

| 脚本 | 作用 |
| --- | --- |
| `src/python/test_report.py run` | 跑测试并把报告写进 `bookwright/test-reports/<时间戳>/`（`report.json`、`report.md`、`report.html`、`junit.xml`、`pytest.log`），更新 `latest.json`，按保留窗口清理旧报告 |
| `src/python/test_report.py last` | 解出最新报告里的失败用例（跳过不计），并给出只重跑这些模块的命令 |
| `src/python/test_report.py collect` | 只收集不执行：按模块的 `TAGS` 统计 fast/slow/未分层用例数，写一份快照 |
| `src/python/test_report.py perf` | 最近一次运行的各步骤耗时 vs 前几次中位数，标出回退（判定仍由 `audit/perf_baseline.py` 做） |
| `src/python/test_report.py list` / `prune` | 列出报告目录 / 按窗口清理（`--dry-run` 只报告） |
| `src/python/manuscript/archive.py` | 把手稿与 `dist/` 产物按日期归档到 `data/archive/<书>/<日期>/`，并按 `base.json [archive]` 的 `retention_days` 清理过期副本 |
| `bookctl archive-list` / `archive-delete --archive-date` | 列出归档副本（日期、含手稿还是产物、文件数、占用、保留天数）／把一份移进 `<archive>/.trash/`（可恢复） |
| `bookctl archive-trash-list` / `archive-restore --archive-date` / `archive-empty-trash` | 归档回收站：列出、按原日期放回（日期被占用即拒绝）、彻底删除 |
| TUI「书籍管理 › 书籍归档文件管理」（`5` → `4`）／Web「归档副本」表 | 同一批动作的三个入口；`x` 移进回收站，`t` 进回收站屏 |

### 档位编排器 `src/python/check_runner.py`

`check.sh` 只是它的薄封装；本地与 CI 共用同一份编排。

```bash
python bookwright/src/python/check_runner.py --mode p0            # 提交门禁；实测耗时分档见 --estimate
python bookwright/src/python/check_runner.py --mode p1 --json     # 合入门禁，机读输出
python bookwright/src/python/check_runner.py --mode p2 --only gates,tests
python bookwright/src/python/check_runner.py --mode p0 --skip slow --timeout 600
python bookwright/src/python/check_runner.py --mode p1 --coverage   # 推送时覆盖率（默认关）
```

- 每次运行追加到当天的日记：`bookwright/logs/check-<模式>-<YYYY-MM-DD>.log`（各步完整输出）
  与同名的 `.jsonl`（每行一次运行）。摘要里除退出码与耗时外还有：`git{commit,dirty}`
  （判的是哪棵树）、`started_at`、每步 `argv`、pytest 的 `counts`（passed/failed/skipped）、
  以及 `log_offset/log_len`（直接跳到该次运行在日记里的那一段）
- `.json` 里带 `machine` 段（python/平台/CPU/locale/仓库路径），排查"本机能过 CI 不能过"先看它
- `--only` / `--skip` 选步骤，`--timeout` 是每步超时（默认 1800 秒，推送钩子传 3600 秒，可用 `BOOK_PUSH_TIMEOUT_S` 覆盖；超时记为 124）；它是运行器
- 推送侧覆盖率默认关，`--coverage` 或 `BOOK_COVERAGE_PUSH=1` 打开；打开时 `tests` 直接跑成带覆盖率+junit 的一次量测，`cover-changed` 只判数据（`make.py cover --changed --judge-only`）
  自己的上限，比工具链的 `step_timeout_s`／`test_timeout_s` 宽一层（那两个管步骤内部）
- 测试步骤按档位自动带 marker：P0=`tier_fast`、P1=`not tier_slow`、P2=全量；
  `--marker "<expr>"` 可覆盖，环境缺 pytest 时退回 `make.py test`
- 测试步骤自适应并行：几进程由 `base.json [toolchain].test_workers`（默认 `0` 自适应）
  决定——可用 CPU 4 个以上且装了 `pytest-xdist` 时按文件分派到 `min(CPU−1, 4)` 个进程，
  否则就是串行那条命令；`order` 两遍不分派（它量的是同一进程里的顺序依赖）

### 发布 `src/python/release.py`

```bash
bookwright/scripts/release.sh status                 # 三个版本 + 产物是否存在
bookwright/scripts/release.sh gate                   # 跑 P2 档
bookwright/scripts/release.sh publish --title "0.4 发布"   # 发布工具链
bookwright/scripts/release.sh manifest               # 按当前产物重写清单
```

发布的是**工具链**，名字只取 `TOOL_VERSION`：清单 `data/releases/release-<TOOL_VERSION>.json`、标签
`v<TOOL_VERSION>`。被当成练习对象的那本书与源码树不是身份，只是上下文——清单里记在
`context`（工具链 / 书籍 / 源码三个版本），记录名、标题、标签都不随它们变。清单写到
`books/<书标识>/dist/`：release_version、context、commit、产物字节数与 SHA-256。`publish` 只写清单并
提示 `git tag`，不代替你打标签。

### 失败提取（CI 日志）

```bash
python bookwright/src/python/audit/failure_extract.py bookwright/logs/check-p0-*.log
python bookwright/src/python/audit/failure_extract.py --json < log.txt
```

把长日志收敛成"哪个用例、什么原因"的清单，`--summary` 只列用例名。

### Git 钩子

```bash
bookwright/scripts/install-hooks.sh     # core.hooksPath=.githooks
```

- 两个钩子都跑 `--mode auto`：提交只看暂存区（`--staged`），按域选档——文档档秒级、测试档 `lint-changed`、代码才付 `p0`；推送按推送范围选档（各档实测耗时见 `check_runner.py --estimate`）
- 临时绕过：`git commit --no-verify` / `git push --no-verify`
- 钩子里的档位与 `src/python/check_runner.py` 同源，由 `bookwright/src/test/test_release_and_runner.py` 守住不漂移

## 3. 单入口 `src/python/make.py`

日常默认走这里，它按组串起下层脚本：

| 命令 | 内容 |
| --- | --- |
| `check` | 全部门禁（只读，不写产物；清单见本文 §8，登记一致性由 `gate_trace.py` 校验） |
| `build` | 构建组（产物化）；成员见 `make.py` 的 `GROUPS`、次序见 `STEPS` |
| `verify` | `check` 的语义别名 |
| `test` | 单元套件；`--full` 加慢档，`--timings` 出耗时 |
| `cover` | 覆盖率 + 棘轮；跑完再生成覆盖率报告（`--full` 连慢档一起量，按校验运行器的每步上限计时） |
| `report` | 六维评分（功能/稳定/交互/代码/文档风格/文档质量），`--json` 出机读 |
| `deliver` | 交付组；成员见 `make.py` 的 `GROUPS`、次序见 `STEPS` |
| `print` | 印刷版 PDF 的渲染与校验两步 |
| `compare` / `draft` | 两状态全维度比对 / 按读者侧读数起草提案 |
| `ledger` / `snapshot` | 写回文件长度台账 / 冻结当前手稿与产物为成对快照 |
| `mutation` | 变异抽查（评审用，`--mutation-limit`、`--mutation-strict`） |
| `doctor` | 可选依赖与环境自检 |

参数：`--only NAME[,NAME]`、`--skip NAME[,NAME]`、`--timings`、`--keep-going`、
`--full`。退出码：`0` 通过、`1` 失败、`2` 用法/环境错误、`3` 解释器不是项目 `.venv`（`BOOK_ALLOW_SYSTEM_PYTHON=1` 可放行）。

## 4. 渠道入口 `src/python/app/`

| 脚本 | 作用 |
| --- | --- |
| `app/cli.py <action>` | 单次执行动作；`llm-ask` 支持 `--scenario` |
| `app/tui.py` | 交互菜单（方向键 + 单键）；`--once <action>` 脚本化 |
| `app/web.py --port N` | 本机 Web 控制台；`GET /`、`/index.html`、`/api/{status,usage,books,snapshots,archives}` 与 `POST /api/run`、`/api/reports/content`、`/api/snapshots*`、`/api/archives*`（完整表见 `how-to-use-web.md`） |
| `app/keys.py` | 键位层（库模块，不是入口） |

三个渠道共用 `core/actions.py`，行为一致。

## 5. 领域层 `src/python/core/`

| 模块 | 作用 |
| --- | --- |
| `core/actions.py` | 动作执行（库）；`analyze(use_llm=…)` 等 |
| `core/menu.py` | 菜单模型、确认策略、运行回报（库） |
| `core/commit_domain.py` | 提交域判定：按暂存路径判工具链代码／测试／配置／文档、书籍、基础设施六个域，跨域即拒绝（`pre-commit` 调用，秒级） |
| `core/settings.py` | 可改配置项的读写与校验（库） |
| `core/scaffold.py <目标目录>` | 新书脚手架：五份文档侧配置 + 派生 `style.json` 与打包默认基线种子；`--lang`、`--title`、`--from-manuscript` |
| `core/book_benchmark.py --book <书> [--out <JSON>] [--generate none\|deterministic\|llm] [--chapter <章节文件>] [--json]` | 陌生仓库成书质量基准：按指定书或 `--scaffold --source <源码树>` 新建临时书，可选模板同步/重建，跑门禁并写 `metrics`、`gates`、`gaps`、`runtime`、`llm` 与长文报告到 `data/tmp/benchmarks/` |
| `core/book_eval.py [--manifest <JSON>] [--out-dir <目录>] [--generate none\|deterministic] [--budget <JSON>] [--json]` | 固定语料统一离线评估：读 manifest（默认 `data/tmp/bench-corpora/eval-manifest.json`），校验条目 id/路径与 sha256，条目可用 `generate`（`none`/`deterministic`）覆盖 `--generate` 默认值（书条目只允许 `none`），每项同配置跑两次 `book_benchmark` 并严格比对 metrics/gates/failures/gaps/outcome/scope/ledger，校验语言黄金夹具与 LLM 用量零变化；报告记录每轮预算/调用/token/费用、条目 usage 与回滚条件及触发结果（预算从 `llm_settings.json [budget]` 或 `--budget` 读）；报告、diff 与原始运行写 `--out-dir`（默认 `data/tmp/eval/`）；不写书、不调用模型，退出码 0 一致、1 有差异或检查失败、2 用法/manifest/环境错误 |
| `core/controlled_run.py --book <书> --chapter <章节文件> [--budget <JSON>] [--out-dir <目录>] [--round N] [--prior <JSON>] [--gate-timeout S] [--json]` | 受控单章批次：先跑 `audit/paid_gate.py --chapter`（章作用域过滤、预算/失败前置；拒绝时零调用），再经 `core/book_benchmark.py --chapter --generate llm` 只改目标章，检查 12/12 基准门禁、生成 `audit/review_packet.py --chapter` 自包含评审包，写 `report.json` 与追加式 `ledger.jsonl` 到 `data/tmp/controlled-runs/`；报告里的 `acceptance`（零未解决拒收、12/12 门禁、零作用域泄漏、评审包完整、零拒绝）任一不满足即退出 1；预算从 `llm_settings.json [budget]` 或 `--budget` 读，单次失败不自动重试；长跑经 `scripts/run-long.sh start <标签> -- ...` 启动、一次 `status` 收结论 |
| `core/review_rounds.py [--chapter <文件>] [--lens technical,structure,reader] [--rounds N] [--dry-run] [--json]` | 多轮审稿：按三视角与各轮调用模型，逐字引用过滤后跨视角/各轮去重，报告写 `state/review-report.json`，不写手稿或基线 |
| `core/longform_rounds.py [--chapter <文件>] [--section <种类或标题>] [--rounds N] [--dry-run] [--json]` | 长文起草—审稿—修复编排：经 `ingest/longform_evidence.py` 取章节证据上下文，用 `architecture`/`flows`/`tradeoffs`/`section` 提示词与契约起草（证据外坐标拒收并回退确定性文本），三视角逐字引用审校后带 findings 有界修复重试并按指定键去重，报告写 `state/longform-report.json`；默认只读不写手稿、基线与门禁结论；`bounded_review`/`post_generation_files` 供生成后置审稿使用（前 3 章、每章最多 3 个长文任务、总计 6 个任务） |
| `core/ingest_report.py` | 生成后报告与长文后置审稿：体量判定行、`LLM 长文审稿：…` 摘要与报告路径、`book.toml [llm]` 开关/轮数读取、异常非致命；`longform-review` 独立动作也走它（库模块） |
| `core/template_sync.py [--check\|--dry-run] [--force] [--json]` | 版本化模板同步：补齐 config/templates/language/基线种子并更新 `book.toml [toolchain] template_version`，保留书的配置值与章节 |
| `core/rebuild_book.py --force [--json]` | 当前活动书按打包默认重建为占位书（保留书名/目录/源码与 `srcref` 克隆，失败回滚） |
| `core/draft_paragraph.py --weakest \| --chapter <文件> [--section <标题>] [--task lead\|summary]` | 按读者侧读数挑最弱的一章（或指定章/小节），把事实交给模型起草一段，回稿过 `[llm_tasks]` 契约后写成提案，不碰手稿；下一步用 `apply_proposal.py` 过闸 |
| `core/apply_proposal.py <提案.json> [--dry-run] [--json]` | LLM 起草的落稿闸门：`[llm_tasks]` 契约、事实位（坐标或符号）、读者侧读数不降，三闸都过才写手稿（只替换一段），并备份到 `books/<书标识>/tmp/proposal-backup/`；`--dry-run` 只打印替换 |
| `core/author_chapter.py --chapter <章节文件> [--out <目录>] [--rounds N] [--max-calls N] [--feedback <文件>] [--dry-run] [--json]` | 结构化章节作者工作流：经 `ingest/chapter_author.py` 子进程取得章节事实上下文，多轮写作/修复并逐轮校验拒收，校验全过才出结构化稿与渲染章，失败回退确定性稿；不改正式手稿，产物落 `--out`（默认书 `tmp/author/<stem>/`） |
| `ops/chapter_loop.py --book <书目录> --chapter <章节文件> --out <批次目录> [--max-iterations N] [--max-cost CN] [--max-calls N] [--rounds N]` | 无人值守章节批次：复制隔离书，循环写作→一致性/质量门禁→自包含评审包→2 名独立盲评→反馈修订；状态、预算、每轮草稿/评审/摘要落 `--out`，通过写 `PASSED`，重复执行从下一轮续跑；不改源书，不替人做发布判定；默认迭代/费用/调用上限均为 0（不限），显式传参才启用上限 |
| `fetch_source.py` | 按 `[sources] repo` 克隆/更新被分析仓库（`--update`、`--all`、`--branch`、`--ref`、`--depth`、`--ff-only`、`--prune`、`--tags`、`--dir`、`--dry-run`、`--json`） |

## 6. 源码 → 手稿 `src/python/ingest/`

| 脚本 | 作用 |
| --- | --- |
| `ingest/digest.py` | 源码树 → `books/<书标识>/state/source-inventory.json`（`--json`） |
| `ingest/outline.py` | 清单 → 章节大纲 `books/<书标识>/state/outline.json`（`--json`） |
| `ingest/chapter_plan.py` | 首次分析规划 `book.toml` 章节映射（确定性或 `--llm`），按包/单元规模缩放章数、小仓库保持下限，`--dry-run` 只预览 |
| `ingest/chapter_author.py --chapter <文件> \| --context <JSON> [--validate] [--draft <JSON>] [--fallback] [--render] [--render-chapter] [--json]` | 结构化章节稿契约与渲染缝：构建章节事实上下文、校验草稿（坐标/数字/符号/机制深度与覆盖、空壳节/重复段/表列表堆叠）并回退确定性稿；`--render-chapter` 把结构化稿渲染为含模型生成的图/表/坐标/练习的完整候选章 |
| `ingest/chapter_author_context.py` | 章节作者上下文（库）：从大纲与源码证据派生允许坐标/符号/数字、完整核心方法源码摘录、公开接口/字段与机制需求，供作者提示词与校验共用 |
| `ingest/chapter_author_prose.py` | 章节稿文风与重复校验（库）：句子形态、重复句、坐标去重与取舍尾句模板检查 |
| `ingest/longform_evidence.py --chapter <文件> [--json]` | 长文编排的证据上下文缝：读 outline（或由清单只读构建）并经 `design_sections` 输出任务提示词事实、确定性回退、符号/坐标与草稿任务 |
| `ingest/chapters.py` | 大纲 → 手稿；`--only FILE`、`--dry-run`、`--llm`（导读/小结/源码精读交给 LLM）、`--force`（覆盖已有正文；默认跳过）。正文的装配在 `ingest/chapter_body.py`（库，不单独运行） |
| `ingest/source_model.py` | 语言无关 Source Model（库）：包/单元节点、调用与依赖边、测试分类与确定性重要性排序 |
| `ingest/languages/{java,python,rust,kotlin,go,c}.py` | 语言分析器（库），由 digest 按 `[sources]` 选择 |
| `figureblocks.py --chapter <文件> [--kind deps\|chain] [--section <标题>] [--write] [--json]` | `deps`：由 `depends_on` 与 `[chapters.packages]` 归属画依赖图；`chain`：把带出处的摘录里本项目的 `Class.method(` 串成调用链（无出处、非本项目类不入链）。写进 `<!-- generated:figure:<kind> -->` 块，`--write` 才落盘，重复运行字节一致 |

## 7. 手稿维护 `src/python/manuscript/`

| 脚本 | 作用 |
| --- | --- |
| `cover.py` | 测量 `cover.md` 的行数、图数、引用数并写入 `tmp/build/cover-facts.json`（构建中间物，不是交付产物；封面的 `{{book_lines}}` 等占位符由 `merge.py` 回填，手稿不留数字），以及「源代码信息」表（版本、源文件/行数、测试规模由源清单与两棵树测量；行名见 `book.toml [cover]`） |
| `glossary.py` | 术语表：默认按章文件生成草稿、`--coverage` 覆盖率、`--validate` 章节引用 |
| `index.py` | 索引：生成与层级检查 |
| `terms.py` | 给每章导读块补术语表引用；`--check` 只报告 |
| `wrap_lines.py` | 正文长行折行：只在「，」「、」之后断，避开行内代码／粗体／链接／列表项／图注，写完逐字复核；`--write` 落盘 |
| `split_long.py` | 拆长句：按段落合并后在子句边界把「，」「、」「；」改成句号，冒号不切，每条只改一个字 |
| `case_studies.py` | 案例研究章节大纲 |
| `excerpt.py` | 源码摘录工具：`--file <路径> --lines <起>-<止>` 从源码打印可直接粘贴的摘录块（含出处头与围栏）；`--check <手稿>` 报告与出处不符的摘录；`--repair <手稿>` 按源码重定位出处并补 `// ...`（不改代码），修不动的摘录不改并以 1 退出。校验规则与 `audit/content_depth.py` 一致 |
| `baselines.py` | 基线账本：列出现有基线、形态与归属门禁（`--check` 报空账本/读不出/无门禁认领，`--json`） |
| `renumber_figures.py [--write]` | 图号按阅读顺序重排：默认只报会改多少（图号/引用/围栏引子/资产名），`--write` 先自校验（1…N、引用可解析）再写。 |
| `diagram_assets.py --chapter <文件> --figure "图 N-M"` 配 `--svg` 或 `--apply`（两者互斥），或单用 `--check` | 图片型图源：从图注下的 ASCII 围栏生成 SVG 资产；在该图注下插入图片行与 `<!-- ascii-fallback -->` 标记（alt 走同一个清洗函数，见 `alt_text()`）；或逐个核对资产是否仍等于它那张围栏（`--check --json`） |
| `snapshot.py` | 历史稿只读快照：`import <zip 或目录> <label> --date`（目录来源无需重新打包）、`list`、`verify <label>`、`link <label>…`（把属于同一次定稿的几份快照记成互助关联）、`adopt <label>`（给旧快照补身份并归位）、`diff <a> <b> [--cross]`。快照落在 `data/snapshots/<书 slug>/<日期>-<标签>/`，`manifest.json` 自带身份段与逐文件 bytes/lines/hash，体积下限由 `content_volume.py --from-snapshot` 直接读它 |

## 8. 质量门禁 `src/python/audit/`

默认只读；带 `--update-baseline` 的脚本仅在显式传参时写 `books/<书标识>/baselines/`。
`--json` 表示机读输出（下表 `●` 为支持）。

| 门禁 | 检查什么 | `--json` |
| --- | --- | --- |
| `structure.py` | 图号、跨章引用、代码围栏、标题层级、必需小节、合并稿一致性 | ● |
| `links.py` | 链接与锚点是否可解析 | ● |
| `crossrefs.py` | `详见第X章《...》` 是否指向真实章节 | ● |
| `diagrams.py` | ```text 围栏内 ASCII 图的宽度与闭合 | ● |
| `readability.py` | 可读性：围栏、宽度、图块闭合 | ● |
| `smart.py` | 图表覆盖与子章节密度 | ● |
| `captions.py` | 图注动词开头、长度、含糊后缀；`TOPIC` 比较图注与自身/相邻图体（邻图证据），`BODY` 要求图注与图体至少共有一个实词（`--threshold`、`--target`、`--diff`、`--update-baseline`） | ● |
| `figures.py` | 图号格式与正文引用（`--strict`） | ● |
| `figure_clusters.py` | 图簇与桥接句（`--min`/`--window` 默认取 `style.json [clusters]`） | ● |
| `pdf_part_scale.py` | 交付 PDF 里每个 chapter part 的实测缩放不低于 `[toolchain] pdf_part_scale_min`（`--update-baseline`） | ● |
| `balance.py` | 章间体量分布（行数/图数/坐标数） | ● |
| `exercises.py` | 延伸思考的数量、难度、提示、锚点 | ● |
| `index_xrefs.py` | 索引条目、see-also 解析、层级 | ● |
| `glossary.py`（manuscript） | 术语覆盖（见第 7 节） | – |
| `style.py` | 写作风格：句长、重复、表格规模（收尾行 `=== Detailed warnings: N WARN + M INFO ===` 是 `structure.py` 读的读数；拿不到收尾行即「没跑」，不记通过） | ● |
| `style_rules.py` | `style.json [style_rules]`：术语、空格、标题、列表标点 | ● |
| `style_schema.py` | `style.json` 结构合法性（文档/配置分离） | ● |
| `config_schema.py` | 配置键登记（未登记键、无读者行、同键两文件） | ● |
| `content_depth.py` | 前向引用、术语覆盖、摘录新鲜度、练习指向 | ● |
| `content_contract.py` | 手稿契约：图号顺序、图注与图源、引用形式（只认 `如图 X-M 所示`）与引用覆盖 | ● |
| `content_volume.py` | 内容量与交付体积下限，按基线棘轮（`--update-baseline`） | ● |
| `figure_facts.py` | 图的内容保真：声明的成员在图内或 `省略：` 行、区间与图相关（`--require-provenance`、`--update-baseline`） | ● |
| `figure_members.py` | 图里点名的标识符在源码树里存在吗：窄判据默认只报；`--wide --gate` 是宽判据棘轮（`--update-baseline`） | ● |
| `comprehension.py` | 读者侧代理指标与棘轮（`--check`、`--update-baseline`） | ● |
| `stability.py` | 产物形状（页数/字节/字数/汉字数）与上次接受的构建比对（重记基线须带 `--reason`，理由写进基线） | ● |
| `prose_quality.py --ratchet` | 逐章长句比对着 `baselines/prose_chapters.json` 只许降（容差 0.5 个百分点，`prose_ratio_tolerance`）；综合分仍归记分板 | ● |
| `artifact_manifest.py --check` | 产物是不是这一版正文生成的（正文摘要与交付记录比对） | ● |
| `doc_registry.py` | 每个 `src/python/` 模块都在文件夹地图里被点名；地图写的用例总数等于实测 | ● |
| `plan_coverage.py` | 计划项齐备、编号唯一、「在办」数字与实际一致、台账状态不矛盾、已完成／已修复表只许尾追加 | ● |
| `doc_archive.py` | 已发布版本的归档布局与索引 | ● |
| `source_refs.py` | 源码坐标与符号是否仍然有效（`--suggest`、`--update-baseline`、`--baseline`） | ● |
| `version_consistency.py` | 工具/源码/文档三版本一致 | ● |
| `check_architecture.py` | 分层、依赖矩阵、渠道纯净、命名、docstring | ● |
| `script_contract.py` | 每个脚本的 docstring / `main()` / 退出码 / `--json` 契约 | ● |
| `llm_policy.py` | LLM 只在允许的层与场景使用；密钥文件不入库 | ● |
| `traces.py` | 过程/历史痕迹：`--kind docs`（文档）、`--kind code`（代码注释）、`--kind all`（默认） | ● |
| `claims.py` | 强断言是否带依据（`--json`、`--list`、`--update-baseline`） | ● |
| `evidence.py` | 每章坐标/符号密度与段落依据率（`--json`） | ● |
| `code_density.py` | 每章符号/坐标密度棘轮（只许升）与代码块占比上限（`--update-baseline`） | ● |
| `editorial.py` | 七个编辑要素（学习目标、要点回顾、常见误区、代码清单、术语对照、提示区块、表格密度）逐章计数（`--json`、`--update-baseline`、`--accept-shrink`） | ● |
| `requirement_trace.py` | 每条需求是否有判据载体（`--json`） | ● |
| `health.py` | 测试健康：无断言/被整份覆盖/命名遮蔽等（`--json`） | – |
| `doc_drift.py` | 文档提到的路径/脚本/章节是否仍存在 | ● |
| `file_length.py` | 文件行数预算（只判不写；台账写回是 `make.py ledger`） | ● |
| `gate_trace.py` | 质量计划登记与 `make.py` 判定步骤可追溯（判定步骤必须在表里，表里点的脚本必须接线） | ● |
| `typecheck.py` | pyright 静态检查（可选依赖，缺失时跳过） | ● |
| `portability.py` | 移植性：`open()` 必须显式 encoding；`LC_ALL=C` + ASCII 输出下入口不得崩 | ● |
| `test_redundancy.py` | 测试卫生：重复用例体 / 整份被子集覆盖的套件 / 无断言 / 非 TestCase 的 test_* / 同名遮蔽 | ● |
| `perf_baseline.py` | 交付速度：每步耗时对比评审基线，超阈值提示；`--update-baseline --reviewed-by --reason` 固化基线，`--strict` 变成失败 | ● |
| `order_dependence.py` | 顺序依赖：正序/逆序两跑对比（P2 档自动执行，也可直接跑 `audit/order_dependence.py`） | ● |
| `placeholders.py` | 图体空壳：按声明的模板句与结构指纹判画出来的框有没有内容（`--update-baseline`） | ● |
| `unfenced_samples.py` | 围栏外的键值/表格样例块（`--update-baseline`） | ● |
| `asset_orphans.py` | 孤儿图片资产：图片行无人认领的文件（`--update-baseline`） | ● |
| `book_layout.py` | 书目录顶层条目都在书的 `[paths]` 里 | ● |
| `web_routes.py` | `DESIGN-WEB.md` 路由表与 `app/web.py` 路由集合逐条对账 | ● |
| `coverage_report.py` | 把已量测的覆盖率数据渲染成树级覆盖率报告（`test-coverage.md`） | ● |
| `chapter_kpi.py` | 逐章 KPI 台账（密度、练习、术语定义率、均句） | ● |
| `judgement_map.py` | 判据读物表：各门禁 `READS` 声明汇成 `technical.md` §4.5 的表 | ● |

报告类不是门禁，不进 `make.py check`：`scorecard.py`（六维评分汇总）、
`prose_quality.py`（文风度量）、`book_quality.py`（质量度量）、`content_report.py`
（产物与手稿全维度分析报告：读数来自 `lib/metrics.py`，与快照比对同一套维度；CLI/Web/TUI
共用 Markdown——TUI 传终端列数走 `--width N` 的竖排折行模式，Agent 与 Web 用 `--json`）、`review_packet.py`
（失败集合；`--chapter <章节文件>` 生成自包含单章评审包，`--json` 输出输入清单）、`failure_extract.py`（从日志提取失败项）、`compare.py`（两版对比）、
`pdf_invariants.py`（PDF 不变式读数）、`epub_diff.py`（EPUB 对比）、
`font_coverage.py`（候选字体覆盖）、`pdf_metrics.py`（版式度量）、`paid_gate.py`（付费闸门：`--round`/`--prior`/`--chapter`/`--budget`/`--ledger`，`--json` 给出决定与作用域/预算账目）、`cost_audit.py`（同配置成本拆解与 ≤1/4 判定；`--report` + `--whole-book-ledger` + `--budget` + `--out` 复算证据并核预算，不可比/超限/缺项退出 1）、`quality_defects.py`（生成章节缺陷判据的审计侧入口，共享契约在 `lib/chapter_defects.py`）。只读判定工具另含：
`source_coverage.py`（覆盖矩阵：公开包/实质单元/关键 API 对章节映射与正文证据；`--report-only` 只报不判，无源码清单写明 `no-inventory` 退出 0）与 `book_score.py`
（确定性 0–100 分：覆盖/跨章引用/空壳图/测试污染/章节深度，`--json`）。

## 9. 交付渲染 `src/python/render/`

| 脚本 | 作用 |
| --- | --- |
| `merge.py` | 章节 → 合并 Markdown（写版本清单注释） |
| `to_html.py` | 合并 Markdown → HTML（侧边栏 TOC、锚点、样式） |
| `to_pdf.py` | HTML → 标准 PDF（Chromium 打印 + 大纲 + 页内目录页码） |
| `pdf_toc_links.py` | 给印刷版 TOC 加可点击链接（按位置映射，重名标题安全） |
| `print_pdf.py` | 印刷版 PDF：与标准版同一分章渲染（同一页框/栏宽/字号），只额外注入 `print_profile` 的章首横幅与点线目录；渲染后写回目录链接目标（`pdf_toc_links`），否则分章拼接的目录只剩无目标矩形；`--html`、`--pdf`、`--skip-html`、`--adaptive`（按交付 PDF 的实测解算更密的纸面字号，实验性） |
| `verify_pdf.py --print` | 判定印刷版 PDF：与标准版同一套规则（`DENSITY`、`TOC_LINKS`、字体、页框、`FONT_SWAP`），`make.py print` 的第二步；`--record-fonts` 把该版的字体集记成下次比对的基线 |
| `pdf_size.py` | 体积步骤：pikepdf（qpdf）只重写文件结构（对象流、xref 流、内容流再压），字体程序不动；「更小且页数不变」才替换，缺 pikepdf 时报告而未改写（开关 `pdf_shrink`） |
| `pdf_from_html.py` | 不重建 HTML，直接出 PDF；`--html`、`--pdf` |
| `to_epub.py` | HTML → EPUB（pandoc） |
| `pdf_metrics.py` | 版式测量与比对：`--compare 参照.pdf 构建.pdf` 逐项列差异；`--target pages=<目标页数>,chars_per_page=<目标字符数>` 与数字比；`--write-back knob=value` 把标定结果写回 `base.json` |
| `verify_pdf.py` | PDF 交付校验：页数、大纲、目录链接、A4、旋转、字体嵌入（`FONTS`，Type3 上限）、字体集变化提醒（`FONT_SWAP`：与 `books/<书标识>/baselines/pdf-fonts.json` 比族名，变了就提示重测 gs 安全性，永不判红）、密度（`DENSITY`：折行正文行距÷字号 `prose_pitch_ratio`，只量同一段折行正文，表格/块间距不计；清单行距另判 `CODE_LEAD`）、文本层（`TEXT_LAYER`：与合并稿比字符集，缺字或混入源文没有的字判红，门槛 `pdf_text_layer_min_hits`）；`render/pdf_text_layer.py` 在比对到明确证据时改写 `/ToUnicode`；`--record-fonts` 记录当前字体集（`--json`） |
| `verify_epub.py` | EPUB 结构校验，含 `CHAPTERS`（每个正文文件恰好一个 `h1`）（`--json`） |
| `epubcheck.py` | EPUB 的阅读侧校验：`--record` 在交付后跑 `epubcheck` 并把摘要写进 `dist/epubcheck.json`（总数、按严重度计数、前若干条）；不带参数时读这份摘要，只对 `error`／`fatal` 判红；摘要里记着它所描述那份 EPUB 的 mtime+size，与当前文件不符（或是一份遗留的摘要、没有对应的读数）即按「没有读数」跳过并说明；`EPUBCHECK_JAR` 指 jar（用 `java` 跑），否则用 PATH 上的 `epubcheck`，两者都没有即跳过。`make.py deliver` 的一步（跑在 `to_epub` 之后） |

## 10. 公共库 `src/python/lib/`（不是入口）

`src/python/lib/` 不是可执行入口，是各层共用的基础设施：配置与路径、读写原语、日志、Markdown 工具、
LLM 客户端、版式与字体、基线与快照的存储。脚本一律经 `_config` 取路径，不写死仓库路径。
逐个文件的名字与职责属于仓库内部结构，见目录归属表。

## 11. 该用哪个

| 场景 | 命令 |
| --- | --- |
| 日常提交前 | `bookwright/scripts/check.sh p0` |
| 合入前 | `bookwright/scripts/check.sh p1` |
| 想看看质量分数 | `bookctl make report` |
| 想让模型起草一节 | `bookctl make draft --weakest --task lead`，再用 `apply_proposal.py --dry-run` 过闸 |
| 想比对两个状态的质量 | `bookctl make compare`（缺省与最新快照比，报告写到 `[reports].dir`） |
| 发布前 | `bookwright/scripts/check.sh p2` |
| 改了源码树 | `bookctl analyze`（确定性）或 `bookctl analyze-llm`（导读/小结用 LLM） |
| 只重建文档 | `bookctl build` |
| 单独查某个问题 | `make.py check --only <step>`，或直接跑对应 `audit/*.py --json` |
| 新建一本书 / 翻译版 | `bookwright/scripts/new-book.sh ../new-book --title "…"`（翻译加 `--lang en`） |
| 补齐既有书的默认项/模板/基线种子 | `bookctl sync-templates`（预览用 `--check`/`--dry-run`；`--force` 覆盖默认管理的模板与语言包键） |
| 把当前活动书按打包默认重建 | `bookctl rebuild-book --book <书标识> --force` |
| 看公开包/单元/API 的章节覆盖与正文证据 | `bookctl make report` 之外单跑 `audit/source_coverage.py`（`--report-only` 只报不判） |
| 给整本书打质量分 | `audit/book_score.py [--json]` |
| 跑陌生仓库成书质量基准并出报告 | `src/python/core/book_benchmark.py --book books/<书标识> --out data/tmp/benchmarks/<名>.json`；从源码树新建临时书并确定性生成用 `--scaffold --source <源码树> --slug <名> --generate deterministic`；`--chapter <章节文件>` 限定单章生成并记录作用域与受影响文件；人工评分按基准评分表逐维记录 |
| 跑固定语料统一离线评估（两次确定性对照） | `src/python/core/book_eval.py [--manifest <JSON>] [--out-dir <目录>] [--json]`（默认读 `data/tmp/bench-corpora/eval-manifest.json`，报告写 `data/tmp/eval/`；不写书、不调用模型） |
| 受控单章付费运行与账目 | `src/python/core/controlled_run.py --book books/<书标识> --chapter <章节文件>`（先离线闸门与预算检查，再单章运行/12/12 检查/评审包/报告账目，`acceptance` 任一项不满足即失败退出）；`scripts/run-long.sh start <标签> -- ...` 后台启动，`status` 一次取结论 |
| 三视角多轮审稿 | `core/review_rounds.py [--chapter <文件>] [--lens technical,structure,reader] [--rounds N]` |
| 长文起草、审稿与有界修复 | `bookctl longform-review`（CLI/TUI 质量屏 `3`/Web 按钮同源；LLM 计费动作），或 `core/longform_rounds.py [--chapter <文件>] [--section <种类或标题>] [--rounds N] [--dry-run] [--json]`（只读报告） |

## 按需执行的工具脚本

不是 `make.py` 的一步，需要时手工调用；都不改写判定口径。

| 脚本 | 何时用 |
| --- | --- |
| `core/docs_archive.py --topic <迭代目录>… [--item plan-N/rf-N] [--dry-run]` | 开发中归档：迭代目录、台账行与点名的变更条目一起迁进 `docs/archive/<版本>/`（`--no-ledger` 只迁目录） |
| `core/docs_archive.py --version X.Y [--topic …] [--dry-run]` | 发版归档：把还留在主文档的整段（变更段、已修复表、已完成表快照）收口进 `docs/archive/` 下以版本命名的目录，再打标签；`--dry-run` 先看动作，重复执行无副作用 |
| `manuscript/snapshot.py import <zip或目录> <标签> --date YYYY-MM-DD` | 把历史手稿冻结为只读快照，供体量基线与对照使用 |
| `manuscript/snapshot.py link <标签> <标签>…` | 把同一次定稿的手稿快照与产物快照记成互助关联（两边的 `manifest.json` 各写一份），`verify` 会校验它是否双向、是否存在 |
| `manuscript/snapshot.py import-artifacts <目录> <标签> --date YYYY-MM-DD` | 手稿已丢失时冻结**成品**（HTML/Markdown/EPUB/PDF）；只按哈希校验，不解码二进制 |
| `manuscript/renumber.py --write/--apply` | 声明了 `[editions]` 且章号有变化时，算映射并改写 `详见第X章《…》` 一类引用 |
| `audit/doc_archive.py`、`audit/plan_coverage.py` | 归档布局与计划覆盖的门禁，已包含在 `make.py check` 里，可单独运行排查 |
| `audit/comprehension.py [--json] [--target <glob>] [--explain]` | 读者侧度量（报告类，不判红）：每章六项代理指标——首句结论率、摘录解释率、图示引用率、术语首现定义率、段落单一主题率、前置知识点名率，并列出最弱三项；`--explain` 按章打印术语的首现段落与是否带定义标记，用于定位比率下降 |
| `core/review_paragraph.py --chapter <文件> \| --weakest [--section <标题>] [--json]` | 只读交叉评审：脚本判「有没有、够不够」，模型判「说不说得通」。把目标章节（或指定小节）正文与该章读者侧读数交给模型；提示语要求它只报语义问题（论证跳跃、无据断言、例子不达意、术语裸奔、衔接断裂）并说明脚本已在管的属性不归它管，但**取舍只看引用**——逐字出现在正文里就保留，与模型是否越界无关，引用不到即丢弃。结论写 `books/<书标识>/tmp/llm/review/<文件>.<章>.json`（一章一份，同文件多章不互相覆盖），供人读，不改手稿也不改任何门禁结论 |
| `core/review_merge.py --chapter <文件> \| --weakest [--review <评审.json>] [--json]` | 只读合并：把上一行的评审结论与脚本判红项并排。两条按行定位的判据（`claims.py`、`content_depth.py`）以子进程跑 `--json`，findings 的行号映射到所在小节；评审的 findings 按章重新校验引用，引用不到即丢弃。两边都点名的节是**交集（必修）**，只有一边的是**差集（语义判断或计数属性，只作建议）**；结论写 `books/<书标识>/tmp/llm/review/<文件>.<章>.merged.json`（一章一份；旧的无章名报告仍可被 `audit/scorecard.py` 读到）；评审声明的章与选章时的章不一致时，摘要点明两者、报告里 `chapter_source` 记下是谁定的，手稿、基线、门禁退出码都不动 |
| `make.py ledger [--dry-run]` | 把 `review-findings.md` 里登记的源文件行数写回为实测值，并记下基线（`books/<书标识>/state/file-length.json`）。测量在 `lib/_file_length.py`、判定在 `audit/file_length.py`，写文档这一步归 `core/ledger.py`——门禁不写管理文档 |
| `make.py deliver\|print [--no-font-merge] [--no-weld-cache] [--preview]` | 一次运行的三个开关：`--no-font-merge` 跳过字体焊接（每版约半分钟，换来 31% 的体积）；`--no-weld-cache` 本次不用上次的焊接结果（对照组用；命中缓存实测只省 2–10 秒——这一阶段贵在逐页改写与全文抽取，不在焊字）；`--preview` 把产物写到 `dist/preview/`，不进 `versions`／`stability`／`content_volume` 三项产物门禁 |
| `make.py compare [--manuscript <快照>] [--artifacts <快照>] [--between <前> <后>]` | 同一本书两个状态的质量比对：手稿侧（规模/结构/坐标/密度/逐章/语篇形态与版面预算），产物侧按产物分组——MD（规模、正文与语篇、列表与标记、表格、图示与代码宽度、可核验性）、HTML（样式与脚本、导航与锚点、表格与代码、媒体与可达性）、EPUB（分卷、样式与字体、内容）、PDF（页面与版心、正文、文本层、字体、排版、交互）；缺省取最新快照，报告与 JSON 写到 `[reports].dir`。`--between <前> <后>` 是另一个问题：两份快照之间的四项增量（HTML 字节、标准版与印刷版页数、EPUB 字节），即一批改动的验收读数，只打印不写报告；配 `--json` 印出同一份读数的结构（人看的表由它渲染，`batch` 段即表里的四行）。底层 `audit/compare.py` 只测量并打印（`--json` 出结构），不写文件；测量在 `lib/metrics.py`，PDF 排版读数来自 `lib/pdf_layout.py`（与 `render/pdf_metrics.py` 同一套判据） |
| `make.py snapshot [--snapshot-date <date>] [--snapshot-label <label>]` | 冻结这一版：手稿与产物各存一份快照，`link` 写同一个 `batch` 块（手稿摘要 + 合并稿摘要 + id），两侧各自 `verify`；任一步失败即停并报步骤名 |
| `audit/pdf_invariants.py <PDF> [--merged <合并稿>] [--json]` | 不依赖参照版本的 PDF 不变量：文字越界、Type3 超限、大纲条目与前 N 级标题数是否相等 |
| `audit/epub_diff.py --compare 旧.epub 新.epub` / `--check 新.epub --merged 合并稿` | EPUB 比对与自检：体积、章节文件数、字符数、位图、字体栈/字号/行高；只比「首位字体族」，回退候选增加不算漂移 |
| `audit/font_coverage.py` | 候选字体是否覆盖本书字符（缺哪些字），换字体前先问它 |
