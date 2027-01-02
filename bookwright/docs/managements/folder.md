# 目录结构（bookwright/）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**目录与文件归属的唯一说明**——哪里放什么、什么不入库；不重复命令清单（看
> `testplan.md` §1）、不重复配置合并规则（看 `technical.md` §3.1）。`CLAUDE.md` 只保留指向本文的链接，
> 结构与归属变更时只改这一份。

## 1. 顶层结构

仓库是**容器布局**：工具链树 `bookwright/` 通用，每本书在 `books/<书标识>/meta/book.toml` 下有自己的一份目录；三种书根布局的判定见 §3，`[paths]` 均相对书根解析。下面以本书为例；铺平布局仍被接受，但不是本仓库的布局。

```text
bookwright/                      # 工具链树：通用代码 + 树共享配置 + 文档
  books/<书标识>/                 # 一本书自己的目录（只放本书的东西，由 book.toml [paths] 声明）
    meta/                        # 书专属配置：book.toml（身份/路径/[sources]/章节）、case-studies.toml、glossary.toml、content-process.md、figure-manifest.json
    manuscript/                  # 手稿（唯一可编辑的内容源）：cover.md、front/、ch<章号>-<主题>.md、appendix-<字母>-*.md、back/
    baselines/                   # 机器维护的已知问题账本（<gate>.json，入库）；只许降或升，方向见各文件 note
    state/                       # 派生状态：ingest/build 重建（gitignored）——source-inventory.json、outline.json、artifacts.json、file-length.json、pdf-font-merge.json、pdf-part-scale.json、llm-ledger.jsonl…
    srcref/                      # 克隆的被分析源码（gitignored；仅 README.md 入库）
    dist/                        # 交付产物（生成物，gitignored）：<book>.md/.html/.pdf/.epub、<book>-print.pdf、preview/
    cache/ tmp/                  # 可重建缓存（字体索引、HTML 分片）/ 本书专属临时（weld/、build/、pdf-pages/、generated-backup/、epubcheck/）；均 gitignored
  data/                          # 树共享输入（多本书共用，不属于某一本书）
    config/                      # 工具链策略：base.json、style.json、llm_provider.json、llm_settings.json、llm_pricing.json、llm_key.example.json（llm_key.json 不入库）
    language/zh.json             # 语言包：骨架名、提示语、图注/引用句式、术语行
    templates/templates.toml     # 章节文案模板（引言、图示导语、深读要点、章首三形态、术语对照）
    releases/                    # 发布清单 release-<工具链版本>.json（证据，入库）
    snapshots/                   # 只读历史快照（入库）：<书 slug>/<日期>-<标签>/{manifest.json,manuscript/}
    archive/                     # 手稿与 dist 产物的滚动副本（自动、保留窗口取配置、gitignored）
    tmp/                         # 树级（工具链）临时目录：不针对某本书的脚本与临时文件（gitignored）
  scripts/                       # 薄封装：bookctl、launch、check、check-book、check-content-edit、check-churn、check-realtree、new-book、bootstrap、run-long、run-chapter-loop、run-chapter-supervisor、install-hooks、release、python、_python（除 python 外均有 .ps1 孪生）
  src/python/                    # 工具链：lib/ core/ ops/ ingest/ manuscript/ audit/ render/ app/ + make.py（单入口）、check_runner.py（档位编排）、release.py
  src/test/                      # unittest 测试套件（单元 + 集成 + 真实书稿回归）
  docs/                          # 文档树（本书 book.toml [paths].docs 指向这里）
    managements/                 # 管理与规范文档（见 §2）
    manuals/                     # 使用手册（任务流水线、CLI/TUI/Web、配置、新建书、写作手法、脚本清单、FAQ）
    plan/                        # 单项迭代设计与计划（<主题>/design.md + plan.md）
    archive/                     # 已关闭版本：v<major>.<minor>/ 下三份归档台账 + 已完成迭代目录
  logs/                          # 唯一运行日志树（按天回滚，gitignored）：bookwright.log、gate/、run/、perf-history.jsonl
  test-reports/                  # 测试报告（每次一份日期目录 + latest.json，gitignored）
```

## 2. 管理文档

```text
bookwright/docs/managements/        # 管理文档；总索引在 bookwright/README.md「文档总索引」
  requirements.md            # 当前范围与交付物
  plan.md                    # 计划项清单（plan-N，按 P1–P4 分档，每项现状/动作/验收/事实位）
  review-findings.md         # 问题记录（rf-N，待处理 / 已修摘要 / 文件膨胀登记）
  testplan.md                # 质量门禁与验证命令（验证的唯一权威；门禁级别只在 §2.1/§2.2 声明）
  test-coverage.md           # 测试覆盖率的读数与分解（由 `make.py cover` 生成；发布档必跑）
  benchmark-rubric.md        # 陌生仓库成书质量基准：盲测协议、人工评分维度、通过阈值与记录模板
  content-quality-policy.md  # 内容质量方针（判定分工、三种起点、基线生命周期、成本）
  content-standard.md        # 内容标准（跨项目复用；见 README「文档总索引」的轴分工）
  changelog.md               # 版本历史
  configuration.md           # 配置键登记表与三条判据（哪个键属于哪个文件、谁读它）
  folder.md                  # 本文件：目录结构
  technical.md               # 工具链架构约束（可机检部分由 check_architecture 守卫）
  DESIGN.md                  # 设计契约总纲（三处呈现面共有规则）
  DESIGN-TUI.md              # 终端交互契约
  DESIGN-WEB.md              # 网页控制台契约
```

## 2.1 配置分四层

四个文件各管一段，**合并顺序、读取入口与别名在 `technical.md` §3.1**，本文只记归属：
`books/<书标识>/meta/book.toml`（数据组织、本书读哪棵源树与分析口径）、`data/config/base.json`（基础配置与语言后缀表）、
`data/config/style.json`（书籍风格）、`data/language/zh.json`（语言资源）。

## 2.2 `src/python/` 逐文件

每个文件的目的取它自己的模块 docstring 首行——文档不另写一份，免得两处漂移。

### `src/python/app` 

| 文件 | 作用 |
| --- | --- |
| `__init__.py` |  |
| `cli.py` | Command-line entry point for the books toolchain. |
| `keys.py` | Single-key terminal input for the interactive menu. |
| `tui.py` | Terminal UI: two menu levels, live configuration and a compact dashboard. |
| `book_picker.py` | TUI 选书屏：把 `core.book_choice` 的书目渲染为 ↑↓/数字/Enter/q 菜单并记忆选择。 |
| `tui_snapshots.py` | 快照屏的三块：三种建法各一行、当前书的快照列表、以及回收站里的恢复／清空；动作与路径判定都在 `core/snapshots.py`，这里只排字。 |
| `tui_archives.py` | 归档屏的行：一份日期目录一行，`x` 作用于光标那一行的日期；删除时不再自己判断，交给 `core/archives.py`。 |
| `web.py` | Web entry point: a single page plus a JSON API over the shared actions. |

### `src/python/audit` 

| 文件 | 作用 |
| --- | --- |
| `llm_corpus.py` | 从书的 `state/llm-ledger.jsonl` 与已保存响应导出离线 replay 语料。 |
| `llm_replay_sim.py` | 在临时书副本上通过 replay fixture 跑 `analyze-llm`/基准全链路离线仿真，不写原书。 |
| `arch_wiring.py` | Wiring and script-name checks for `check_architecture`. |
| `content_checks.py` | 内容层质量读数助手（重复句上限/键、段落坐标密度、图示计数与内容缺陷阈值判定），从 `book_quality.py` 拆出。 |
| `quality_defects.py` | 生成章节缺陷判据的审计侧入口（实现与生成前校验共享契约在 `lib/chapter_defects.py`）：分层图缺边、表头计数不符、缺小节编号、术语占位句、跨节重复模板句等。 |
| `balance.py` | Balance metrics for the manuscript: how evenly the body files divide. |
| `asset_orphans.py` | 孤儿图片资产：资产目录里没有任何图片行认领的文件。 |
| `book_quality.py` | Book-level quality metrics for a generated manuscript. |
| `book_proxy.py` | 离线七维代理分：无 LLM 计算架构/覆盖/图示/引用/深度/可读/样板读数、阈值与离线门禁，供付费复跑闸门使用。 |
| `book_layout.py` | 一本书的目录只放这本书自己的文件，别的东西一律点名。 |
| `captions.py` | Figure caption audit. |
| `check_architecture.py` | Enforce the toolchain architecture constraints from docs/managements/technical.md. |
| `chapter_kpi.py` | One row per chapter: the densities, exercises, term-definition rate and average sentence, each from the reading that owns it. |
| `claims.py` | Strong assertions must carry evidence. |
| `code_density.py` | 代码密度：一章的分析是否落在真实符号上，以及有没有用代码块凑数。 |
| `compare.py` | Compare a manuscript and its artifacts against an earlier snapshot — content and page. |
| `comprehension.py` | Reader-side gate: the rates that say a section can be followed, judged with a ratchet. |
| `config_schema.py` | Configuration registry gate: every key has a home and a reader. |
| `content_depth.py` | Content-depth checks that structure and prose metrics cannot see. |
| `content_contract.py` | 手稿自己的契约：图号、图源、引文与一种拼法，互相之间不许打架。 |
| `content_volume.py` | Content-volume gate: the manuscript may grow, never silently shrink. |
| `crossrefs.py` | Audit cross-references: every `详见第X章《...》` resolves, and no chapter is thin. |
| `diagrams.py` | Audit ASCII diagrams inside ```text fenced blocks. |
| `doc_archive.py` | Archive layout gate: one directory per released version, three ledgers inside. |
| `doc_registry.py` | 文件夹地图与源码树对账：`src/python/` 的每个模块都在地图里被点名（`MODULE`），地图自己写的用例总数等于 `src/test/` 的实测数（`TOTAL`）。 |
| `doc_drift.py` | Detect drift between documentation, configuration and the repository. |
| `web_routes.py` | `DESIGN-WEB.md` 的路由表与 `app/web.py` 的路由集合逐条比对：契约写了没实现、实现了没写都判红 |
| `coverage_report.py` | 把 `coverage run` 留下的数据渲染成 `docs/managements/test-coverage.md`：总览、按层、逐文件（未满 100%，最差在前）、与逐文件下限的差、套件按层/档的分布；不重跑用例 |
| `editorial.py` | Editorial profile audit: does the manuscript actually carry the agreed elements? |
| `epub_diff.py` | Compare two EPUB builds, or check one build on its own. |
| `evidence.py` | Evidence density: how much of a chapter a reader can check against the source. |
| `exercises.py` | 延伸思考 / chapter exercises audit (v5.6 / U17). |
| `failure_extract.py` | Turn a unittest/pytest log into a compact failure list. |
| `figure_clusters.py` | Figure cluster detector. |
| `figures.py` | Audit figure caption format and inline citations. |
| `file_length.py` | Enforce file-length budgets so files stay reviewable. |
| `font_coverage.py` | Check whether a candidate font actually covers the book's characters. |
| `gate_trace.py` | Traceability between the gate table in testplan.md and make.py. |
| `index_xrefs.py` | Index cross-reference audit (v6.0). |
| `links.py` | Link and anchor audit for the manuscript. |
| `llm_policy.py` | Enforce where the LLM may be used ("用在刀刃上"). |
| `order_dependence.py` | Find tests that only pass in one order: run the suite twice, compare. |
| `pdf_invariants.py` | Check the built PDF against invariants that must hold for any book. |
| `pdf_part_scale.py` | 印刷时这一章被压到 1:1 以下多少才装得下：逐章读数，按记录值棘轮。 |
| `perf_baseline.py` | Delivery-speed baseline: keep step timings and flag regressions. |
| `plan_coverage.py` | Plan coverage gate: no design directory without an owner, no item without a design. |
| `placeholders.py` | 图体空壳：`text` 围栏画的是图，还是一个没填内容的模板框；`--json` 在空基线种子下也返回合法机器读数。 |
| `portability.py` | Portability probes: the toolchain must survive a non-UTF-8 environment. |
| `prose_quality.py` | Prose-level quality scoring for a technical book. |
| `readability.py` | Readability checks for the manuscript; box closure is a gate, row-level wall columns are a reading. |
| `requirement_trace.py` | Trace each requirement to the check that proves it. |
| `review_packet.py` | Build a scoped review packet: failure context, or `--chapter` self-contained single-chapter packet (target chapter, glossary, referenced snapshots, book map, cited source) reading only whitelisted input. |
| `scorecard.py` | Six-dimension release scorecard. |
| `content_gaps.py` | 通用内容缺口报告：按包/章节聚合覆盖缺口、重复源码摘录位置，供任何书只读诊断（JSON/文本）。 |
| `content_report.py` | 产物与手稿全维度分析报告：读数全部来自 `lib/metrics.py`（与快照比对同一套维度），只做聚合与呈现——总览、产物总览/逐产物详情、逐章手稿质量、图注与图例状态、日志与发现；Markdown/JSON 两形（CLI/Web/TUI/Agent 共用）。 |
| `script_contract.py` | Verify every tool script honours the shared CLI contract. |
| `smart.py` | Smart audit: count diagrams per ### sub-chapter, aggregating from #### children. |
| `source_refs.py` | Source freshness check — detect stale `ClassName.java:lineno` references; exact root-relative paths and path suffixes disambiguate duplicate stems, and ambiguous/missing/offset issues fail the gate. |
| `source_coverage.py` | Coverage matrix: public packages, substantive units and key APIs against chapters and prose. |
| `book_consistency.py` | Cross-section consistency gate: stats, dependency split, public counts, ownership, § refs, glossary and index. |
| `paid_gate.py` | 付费复跑闸门：离线门禁与七维代理分未达标时拒绝 LLM 复跑，并检查已有报告的自动门禁、契约拒收与长文错误；`--chapter` 限定单章作用域，预算/账目上限或失败前置拒绝且零调用。 |
| `book_score.py` | Deterministic 0-100 book quality score from coverage, crossrefs, placeholders, test contamination and chapter depth. |
| `stability.py` | Artifact stability: did any output move without the content explaining it? |
| `structure.py` | Comprehensive final delivery check for the manuscript in this book. |
| `style.py` | Writing style checker for the manuscript in this book. |
| `style_rules.py` | Terminology, spacing and heading rules from style.json [style_rules]. |
| `style_schema.py` | Validate data/config/style.json before it can silently misconfigure the book. |
| `health.py` | Test and structure health: the numbers behind the coverage ratchet. |
| `test_redundancy.py` | Test-suite hygiene: redundant, assertion-free and shadowed test cases. |
| `traces.py` | Reject process/history traces in documentation and code comments. |
| `unfenced_samples.py` | 围栏之外的样例块：本该在 `text` 围栏里的键值／表格样例被排成了正文。 |
| `typecheck.py` | Run the static type checker over the toolchain (optional gate). |
| `version_consistency.py` | Keep the three versions coherent: tool, analyzed source, document. |
| `cost_audit.py` | 离线成本账目审计：按 scenario 拆调用/Token/成本，对比同 provider/币种的整书账目（含无 `kind` 的 usage 快照），输出可比性与 ≤1/4 判定；`--report`/`--budget`/`--out` 复算验收与预算证据。 |
| `failure_taxonomy.py` | 离线失败特征化：读取受控运行账目与 book 状态账目，把拒收问题分类并识别 provider 计费 Token 远大于返回文本的短文本/截断信号。 |
| `figure_facts.py` | 图里的字段／方法／注解是否还等于它声称的源码声明（缺成员判红，`省略：` 行是可评审的明示省略）。 |
| `figure_members.py` | 图点名的标识符在源码树里存在吗：默认读 `name(`、`Type.member`、八字符以上的驼峰名，逐个查树的标识符词表并按章计数（排行工具）；`--wide` 换成宽判据——围栏里任一驼峰词（反引号与否、是不是调用都算），树里没有的分成「树中有标识符以它开头」（盒子比名字窄，`truncated`）与「不存在」（`absent`）两类，按 `baselines/figure-wide.json` 每文件棘轮，是内容门禁 `figure_wide` |
| `judgement_map.py` | 判据读物表：每条判手稿正文的门禁在模块顶部声明 `READS`（读的单位、认作标记的字符、记录值基线、重记写入器），本模块汇成 `technical.md` §4.5 的表；缺声明或表与代码不一致即红。 |

### `src/python/core` 

| 文件 | 作用 |
| --- | --- |
| `actions_dispatch.py` | `core.actions` 内部动作分发助手（build/snapshot 路由），拆出以守住 `file_length`。 |
| `__init__.py` |  |
| `archives.py` | 归档副本的两个动词：`list_archives()`（日期、含手稿还是产物、文件、字节、保留天数）与 `delete(date)`（移进 `.trash`，日期不存在就报错）。三个入口都调它，谁都不自己拼路径。 |
| `actions.py` | Shared actions for the CLI, TUI and Web entry points; LLM ingest modes end with the bounded longform review pass and expose `longform-review`. |
| `source_sync.py` | 源码更新后的手稿同步后置阶段：摘录重定位、图 `源：/省略：` 应用、术语表刷新与 `figure_facts`/`content_depth`/`source_refs` 汇总，无源码树跳过，未决项统一报告。 |
| `book_choice.py` | 多书发现/选择核心：列出书库条目、解析名称/路径、记忆 `.active` 与判定是否需要选择。 |
| `bootstrap.py` | Create `.venv`, install pinned requirements, optionally fetch epubcheck — standard library only, run before the venv exists; `scripts/bootstrap.*` are thin wrappers. |
| `check_book.py` | One book's content gates: build unless `--no-build`, then the content category, streaming through `actions._make`; `scripts/check-book.*` are thin wrappers. |
| `check_content_edit.py` | Manuscript-edit check before commit: `compare_prose` then the reader/figure/claims gates, via `actions._run`; `scripts/check-content-edit.*` are thin wrappers. |
| `install_hooks.py` | Point git at `.githooks` (`core.hooksPath`), print or install; `scripts/install-hooks.*` are thin wrappers. |
| `apply_proposal.py` | Apply a drafted paragraph only after three checks pass — the valve for LLM output. |
| `author_chapter.py` | 结构化章节作者工作流：从章节事实上下文组装提示词，多轮起草/校验修复并保留确定性回退；产物只落 `--out`，不改正式手稿。 |
| `commit_domain.py` | 一次提交只落在一个域里：跨域即拒绝并点名两侧的文件。 |
| `docs_archive.py` | Move finished material into ``docs/archive``: while it finishes, or whole. |
| `draft_paragraph.py` | Draft one paragraph with the model and leave it as a proposal — never as manuscript. |
| `fetch_source.py` | Clone the configured source repository into ``books/<书标识>/srcref/``. |
| `ledger.py` | Write the file-length ledger: the numbers a person should not be transcribing. |
| `progress.py` | 三端共享的构建进度格式化：统一「构建产物」词汇、产物总步数与当前步骤描述、多步骤完成合并，并把 make 原始输出转成 CLI/Web/TUI 共用文本。 |
| `menu.py` | Menu model and run reporting for the interactive channels. |
| `review_merge.py` | Put the model's findings next to the gates' findings for one chapter. |
| `review_paragraph.py` | Cross-review one written section with the model, and keep only findings it can prove. |
| `review_rounds.py` | Multi-round manuscript review over technical, structural and reader lenses. |
| `longform_rounds.py` | Longform draft→review→repair orchestration: evidence contexts via `ingest/longform_evidence.py`, contract-checked drafts, three review lenses, bounded repair with findings, deduped report; bounded post-generation pass capped by chapters/tasks/rounds; `--apply` delegates to `longform_apply.py`. |
| `proxy_report.py` | 运行离线七维代理分并把报告写到声明路径（`book_proxy.build_report` 只算不写）。 |
| `longform_apply.py` | Safe `--apply` for accepted longform drafts: re-validates contract/citations, locates the marked or headed section, backs up originals deterministically, runs citation/crossref gates and rolls back on failure. |
| `book_benchmark.py` | 陌生仓库成书质量基准：可选脚手架/重建/模板同步/确定性或 LLM 分析，串联现有门禁并采集手稿结构、覆盖、评分、`book_quality` 分项读数与 problems、LLM 用量、长文报告与耗时，输出 `data/tmp/benchmarks/` JSON 报告；`--chapter` 记录作用域与受影响文件，LLM 章运行只改目标章。 |
| `book_eval.py` | 固定语料统一离线评估入口：校验 manifest 路径/去重并记录 sha256，条目可用 `generate`（`none`/`deterministic`）覆盖命令行默认模式（书条目只允许 `none`），同配置两次运行 `book_benchmark` 后规范化投影严格比对指标/门禁/失败/差距/作用域/账目，校验语言黄金夹具与 LLM 用量零变化，记录每轮预算/调用/费用与回滚条件，输出 diffs、哈希与全量报告到 `data/tmp/eval/`。 |
| `controlled_run.py` | 受控单章批次：离线付费闸门→单章 LLM 基准→12/12 门禁检查→自包含评审包→报告与账目落盘（`data/tmp/controlled-runs/`），拒绝前置零调用，支持 `run-long` 后台一次取结论。 |
| `ingest_report.py` | Post-ingest report lines: volume verdict and the bounded longform review pass appended after LLM generation (refreshes config after chapter_plan rewrites book.toml, config toggle/rounds, non-fatal failures, standalone `longform-review` action). |
| `llm_session.py` | Channel-facing facade over `lib._llm` session usage helpers (`session_start/track`, `log_session_usage`, `session_compact/summary/totals`) so `app/` keeps the `app -> core -> lib` edge. |
| `scaffold.py` | Scaffold a new book (or a translation) from the current one's structure. |
| `template_sync.py` | Versioned template sync for existing books: conservative missing-key merge for base/style/templates/language, missing baseline seeds, `book.toml [toolchain] template_version` update; `--check`/`--dry-run`/`--force`/`--json` and importable `sync_book`/`render_summary`. |
| `rebuild_book.py` | 当前书按打包默认重建：只保留书名、目录名、`[sources]` 的 repo/src_main/languages 与 `srcref/` 克隆，其余配置/模板/语言包/基线/手稿/state/tmp/cache/dist 经脚手架重新生成（版本 0.1、当前模板版本、占位稿）；需 `force`，失败回滚原书。 |
| `settings.py` | Safe, validated edits of the handful of settings users change often. |
| `snapshots.py` | Snapshot service for the current book: list, create (three kinds), delete into the trash, list the trash, restore from it, empty it. Every surface calls these; none of them decides a path or a name. |
| `snapshot_compare.py` | Compare the current book with one snapshot, on the side that snapshot carries: a manuscript snapshot on its manuscript, an artifacts one on its artifacts, a pair on both. |

### `src/python/ops`

| 文件 | 作用 |
| --- | --- |
| `run_long.py` | Detached long step (`start/status/stop`) with pid/log/verdict under `logs/run/`; process creation and group stop reuse `lib._proc`; `scripts/run-long.*` are thin wrappers. |
| `chapter_loop.py` | 无人值守章节批次：隔离副本作者→门禁→评审包→双盲评→反馈修订循环，状态/预算/断点落 `--out`，连续无提升自动停机并产出缺陷摘要。 |
| `chapter_digest.py` | 章节循环停滞进度与缺陷摘要：记录最佳分/连续无提升次数，按 pipeline/llm/mixed 分类缺陷并写 `defect_digest.json/md` 供 agent 介入。 |
| `chapter_supervisor.py` | agent-in-the-loop 章节监督：运行循环→停滞读摘要→调用 `pi -p` 调查修复→重启下一轮，状态写 `supervisor_status.json`。 |

### `src/python/ingest` 

| 文件 | 作用 |
| --- | --- |
| `chapter_facts.py` | 每章单元事实名录：统一读取 `chapter_units`/`key_classes`，按类型/函数/常量分组并供序言、类型表、分类计数、导读、数据模型、索引与术语表共用。 |
| `chapter_author.py` | 结构化章节作者缝：章节草稿契约、校验与 CLI，导出回退与混合渲染入口。 |
| `chapter_author_context.py` | 章节作者事实上下文：从大纲与源码证据派生约束、完整源码摘录、公开接口/字段、机制需求与渲染输入。 |
| `chapter_author_fallback.py` | 章节作者确定性回退稿：只用源码证据与坐标生成可通过校验的结构化草稿。 |
| `chapter_author_prose.py` | 章节稿文风与重复校验：句子形态、跨节/跨段重复句、坐标集合去重与取舍模板尾句检查。 |
| `chapter_author_render.py` | 章节混合渲染：将结构化稿渲染为自然叙事与模型生成的图/表/坐标/练习。 |
| `chapter_body_tail.py` | `chapter_body` 拆出的深读与本章小结/Tail 小节构造器。 |
| `chapter_model.py` | 每章唯一事实模型：由 `chapter_facts`/`api_surface`/路径统计导出单元、文件公开入口、路径与主单元，供渲染与门禁共用。 |
| `chapter_map.py` | `chapter_body` 拆出的模块版图与核心类型两个表格式附录：包表（行数封顶与尾部一行）、按包类型/函数/常量分表与规模排序。 |
| `chapter_reading.py` | `chapter_body` 拆出的阅读路径与依赖方向附录：阅读步骤、跨章指引、共享依赖提示与项目内/外部依赖表。 |
| `design_bullets.py` | `design_sections` 的流程、权衡与风险要点列表，确定性装配且只读章节证据。 |
| `design_excerpts.py` | `design_sections` 与章节渲染共用的有界源码摘录（16 行封顶、去重键与摘录块）。 |
| `outline_targets.py` | 提纲章节的核心机制目标选择与白名单派生。 |
| `api_sections.py` | §3 of a chapter body: the API table, the type list, the per-class guide, the complete public-API coordinate index from `api_surface` and the complete public substantive unit index from `unit_surface`. |
| `back_glossary.py` | Deterministic bounded glossary generation from outline package/unit/API evidence and chapter text: Chinese factual definitions (kind/declaration/span/public entries/summary), `Type.method` terms, per-chapter floor satisfied from `glossary_min_entries`, merging without clobbering user-authored entries. |
| `back_index.py` | Deterministic hierarchical `back/index.md` generation from chapter headings and outline packages/units/APIs: letter-grouped main entries, API sub-entries, resolving `参见：` links, idempotent marker block preserving user-authored entries. |
| `appendix.py` | Appendix rendering: verified source coordinates plus exercises. |
| `architecture.py` | Deterministic architecture figures from chapter/book facts: layered package/module diagram (or unit groups plus external dependencies for one package), key call-flow paths, core-type collaboration, whole-book overview figures and architecture highlights. |
| `chapter_path_refs.py` | Source-unit and call-path reference helpers split from `chapter_sections.py`. |
| `chapter_index.py` | Cross-chapter package-to-chapter navigation index split out of `chapter_sections.py`. |
| `chapter_sections.py` | Chapter prose sections split from `chapter_body.py`: dependency split helpers, trade-off/misreading prose, chapter angle, reading checklist, exercise block and cross-chapter navigation, all evidence-derived. |
| `chapter_body.py` | The chapter body itself: every section, the exercise and glossary blocks, `render_chapter`; mechanism-first section order driven by `reference_brief` (narrative sections lead, tables/diagrams follow as supporting appendices). |
| `chapter_groups.py` | Dependency-component clustering, balanced packing and thin/non-substantive bucket merging for chapter planning. |
| `type_index.py` | 维护每章公开类型的源码范围索引（按 `[chapters.packages]` 归属，只列未在正文出现的公开类型与精确源码范围）。 |
| `chapter_plan.py` | Plan a fresh book's chapters from its source inventory (LLM or deterministic), writing the `[chapters]` tables: path-aware production package filtering, scale-bounded chapter budgets, dominant-package/unit titles, bounded architecture evidence (roles, public APIs, unit summaries/anchors, call paths, dependency roles, fact counts) and selector-covering LLM validation. |
| `chapters.py` | Decide what to build: which chapter, when to rewrite, what to report (stage 1 -> manuscript). |
| `design_comment_rationale.py` | Evidence-grounded trade-off notes from recorded source comments: verbatim paragraph quotes, substantive-rationale detection, source-sentence role labels and plain constraint notes for procedural comments. |
| `design_causal.py` | Causal design notes grounded in mechanism order, sibling-file source notes and call contracts: commit write order, dual meta-page rotation and channel-returning API semantics. |
| `design_evidence.py` | Design evidence extraction helpers: normalised anchors, test/auxiliary path filtering, representative paths, fact lists and project-internal versus external dependency edges. |
| `design_fallbacks.py` | Deterministic fallback prose and prompt-fact formatting for design sections: synthesis/flows/trade-offs fallbacks (including mechanism dossier narratives) and `_prompt_facts`. |
| `design_choice.py` | Problem/choice/invariant/consequence/coordinate design paragraphs and lock-release motivation split from `design_rationale.py`. |
| `design_rationale.py` | Causal sentences for deterministic mechanism/design narratives derived from failure-branch recovery calls and recorded invariants. |
| `design_lifecycle.py` | Lifecycle, lock and dirty-cache notes derived from the evidence bodies (`design_rationale.py` split-out): close-path ordering, managed flag, page cache read path and lock release semantics. |
| `design_walkthrough.py` | Walkthrough/delegation paragraph generation, prompt facts and method comment summaries split from `design_sections.py`. |
| `design_behavior.py` | Per-public-entry behavior paragraphs (inputs, outcome, failure/boundary, coordinates) split from `design_walkthrough.py`. |
| `design_sections.py` | Evidence context (top units with API/anchors/excerpts, call paths with intermediate steps, mechanism dossiers, dependency edges/roles, invariants/failures) and the `经典设计与风险要点`, `关键流程与协作机制`, `经典设计与权衡` sections: `architecture`/`flows`/`tradeoffs` LLM prompts with deterministic evidence and fallbacks. |
| `mechanism_call_plan.py` | Method-body call plan and branch sites: main versus conditional/failure calls, deferred cleanup, conditions, condition-to-call attachment and backward-compatible call order. |
| `mechanism_dossier.py` | Generic mechanism/state-machine dossiers from resolved multi-hop/private call paths: connected call-symbol/type-owner families, longest chains, all sinks, related invariants/failures and complete method excerpts for prompts and deterministic flow sections. |
| `mechanism_body.py` | Line-level method-body analysis shared by mechanism dossiers and facts: state-write scanning with complete total when capped, conditional calls and failure branches paired with their in-branch recovery calls. |
| `mechanism_facts.py` | Complete mechanism facts for prompts and deterministic evidence tables: full state assignments, conditions/branches, failure/recovery, ordered persistence/verification/cleanup steps, declaration coordinates, one count source and required-fact tokens; also unit-selector file scoping. |
| `narrative_plan.py` | `NarrativePlan`/`DiagramSpec` extraction from existing facts: concise chapter/title slots, mechanism plans (main/conditional calls, state effects, anchors) and structured `layers`/`structure`/`flow` diagrams with source anchors for rendering. |
| `narrative_structure.py` | `narrative_plan` 拆出的核心类型协作图：字段类型引用（`Tx —字段 db→ DB`）与点分调用协作者（`Tx —方法调用→ freelist`）从声明类型解析，字段类型记号剔除包限定词与未声明类型。 |
| `narrative_figures.py` | Render `NarrativePlan` `DiagramSpec`s as deterministic ASCII figures: layered modules, core-type collaboration and entry-to-main/conditional flow with captions, legends and source evidence rows. |
| `reference_brief.py` | Reference-calibrated chapter target: prioritized mechanism/domain outline (mechanisms, data structures, key flows, classic designs, risks), the narrative-first `expected_sections` skeleton and `diagram_types`, plus the deterministic mechanism-overview narrative and plan-prompt brief. |
| `digest.py` | Digest a source tree into a machine-readable inventory. |
| `factblocks.py` | Marked fact blocks: the parts of a chapter that are re-derived from source. |
| `figureblocks.py` | Write a generated diagram into a chapter, or print it. |
| `lead_sections.py` | What a chapter's lead owes the reader before the first section (goals, one listing, terms), plus the grounded module/type narrative paragraphs. |
| `lead_terms.py` | Glossary definition/anchor lookup and term-line rendering for the per-chapter term block. |
| `map_tables.py` | Module-map core-type selection and actual-row heading count for the type tables. |
| `narrative_layers.py` | Layered architecture diagram: package nodes, dependency and inbound edges, shared anchor/template helpers, single-package internal unit groups. |
| `longform_evidence.py` | Evidence context seam for `core/longform_rounds.py`: chapter outline → `design_sections` facts, deterministic fallbacks, symbols/anchors and draft tasks as JSON. |
| `outline.py` | Plan the manuscript outline from the source inventory (stage 1), including the whole-book `overview` projection (packages, ranked units, representative paths, fact counts, chapter ownership) and each package/unit selection's `unit_surface` (all public substantive production units) and `api_surface` (public production APIs only). |
| `overview_sections.py` | Render the first chapter's `全书架构总览` section: module responsibility table, whole-book architecture/data-model/call-flow figures and architecture highlights. |
| `realtree.py` | Snapshot and diff a real source tree's normalized digest. |
| `risk_sections.py` | §3.4 and §3.5 of a chapter body: what the packages raise, and what must hold. |
| `source_activity.py` | Recency scoring from source-inventory activity metadata for the source model. |
| `source_units.py` | Unit classification, public-API counting and call-path resolution helpers split from `source_model.py`. |
| `source_model.py` | Language-agnostic source model: package/unit nodes, call and dependency edges, path-aware test/example/scaffold package and unit classification, and deterministic importance ranking. |
| `unit_summary_refs.py` | Chapter-level first-occurrence references for unit source summaries (mechanism overview vs core-type evidence), shared by prose sections and the repetition gate. |

### `src/python/ingest/languages` 

| 文件 | 作用 |
| --- | --- |
| `_java_lex.py` | Java 源码词法扫描、注释/javadoc 与断言提取助手。 |
| `_rust_calls.py` | Rust 调用边与声明提取助手：路径/实例方法/裸函数调用、接收者推断。 |
| `__init__.py` | Language analyzers: one module per supported source language. |
| `_base.py` | Language-agnostic contract for source digests. |
| `_syntax.py` | Shared lexical building blocks for the language analyzers. |
| `c.py` | C analyzer: packages from directories, units from headers, quoted includes. |
| `go.py` | Go analyzer: packages from `package` clauses, exported types, `import` deps; type API surface lists exported methods only (unexported helpers still count toward type size). |
| `java.py` | Java analyzer: package structure, Javadoc summaries, public API surface. |
| `kotlin.py` | Kotlin analyzer: packages from `package` lines, public types, `import` deps. |
| `python.py` | Python analyzer: AST-based modules, classes/functions, docstrings, imports. |
| `rust.py` | Rust analyzer: depth-0 items with declaration spans and per-item API, `#[cfg(test)]` masking, module-path `use` dependency resolution and module-doc summary preference. |

### `src/python/lib` 

| 文件 | 作用 |
| --- | --- |
| `_llm_golden.py` | LLM 起草契约黄金语料：真实接受/拒收形状的最小离线回归，付费前由 `paid_gate` 强制校验。 |
| `_llm_replay.py` | 付费复跑前离线回放已知 LLM 失败样本的硬闸门，校验契约仍能拦截。 |
| `_prose_rules.py` | 草稿契约与手稿审计共用的句级残句规则（无主语残句、半句动作截断）。 |
| `_mechanism_depth.py` | 核心机制方法需求清单与正文机制深度判定。 |
| `__init__.py` | Shared infrastructure for the books toolchain. |
| `svgfigures.py` | 图的第二个渲染器：把 ASCII 图渲染成自足的 SVG 文本（一行一个 `<text>` 运行，CJK 记两格）。 |
| `_paths.py` | `[paths]` 的解析与越界判定（书根内或树内），`PathPlan` 由 `Config` 继承。 |
| `consistency_checks.py` | 章节结构一致性辅助判据：模板字段槽位错配、Markdown 表格列数不齐。 |
| `_path_counts.py` | 章节路径计数单一来源：按选中文件统计记录数、可解析数，供 outline、章节散文与一致性门禁共用。 |
| `figurekit.py` | 确定性图示文本：由测量值画出 ASCII 框线与节点，可 diff、可门禁。 |
| `boxgraph.py` | 把图读成盒子而不是读取角字符：位置、宽度与包含关系都在这一层。 |
| `figurequality.py` | 图片判据：图注状态、块长阈值、印刷可读性、两形态可切换，以及手稿的图注/围栏配对；`manuscript/diagram_assets.py` 只是它们的命令。 |
| `fenceids.py` | 每块 `text` 围栏的稳定 id：有图注的用图号，没有图注的用内容寻址 slug；写入、校验、随图号同步、按 id 搬动，搬动不改变 id 集合与图注归属。 |
| `pdf_layout.py` | 从 PDF 量版式：正文字号、行距、栏宽与密度，与产出方无关。 |
| `reader.py` | 读者侧度量：每章六个「读得下去吗」的代理指标，回答存在性门禁回答不了的问题。 |
| `status.py` | 一次运行的人类可读小结：哪一步、多久、产出了什么。 |
| `_artifacts.py` | 产物种类从文件名读：哪一份是印刷版只在这里判（`-print` 后缀），artifact 块、对比报告与稳定性门禁共用。 |
| `_changes.py` | 一次改动碰了哪些路径：索引（`staged_files`）、工作区（`changed_files`）、推送范围（`pushed_files`），以及工具链的 `repo_root()`；提交钩子只看索引，所以未暂存的改动不会把这一条提交拖进更宽的档。 |
| `_push_hint.py` | 推送按域分批的提示：用 `check_runner.domain_of` 归类推送范围，混合了至少两个可拆分的域时打印各域对应的窄档，单域或只有基础设施域时不出声。 |
| `_churn.py` | 格式 churn：整个 diff 只是格式化器的产物——空白差异（`git diff -w`）之外，`.py` 再问一句两版语法树是否逐字相等（`ast.dump`），于是引号归化也算 churn；手改、换导入、改数字都会破相等。`check_runner --churn` 与 `scripts/check-churn.sh` 只用它。 |
| `_archive.py` | 一本书的归档副本在哪、一份里有什么：`data/archive/<书>/<日期>/{manuscript,dist}` 的策略与目录走读；写方 `manuscript/archive.py` 与管理方 `core/archives.py` 分属两层、互不导入，所以共用这一份。删除只把日期目录移进同级的 `.trash/<日期>-<时间>/`。 |
| `_baseline.py` | Reviewed acceptances for a gate's known findings. |
| `_bookdecl.py` | 一本书声明的三样东西（章节名、模板句、图号）及各自的配置读法；架构门禁与改写工具经它判，不各写一份。 |
| `_sourceclass.py` | 跨层的生产/辅助路径判定：按包名或声明路径里的 test/tests/examples/docs_src/docs/benchmarks/spec/fixtures/demo/samples/scripts 段排除测试与脚手架包，并跳过 target/build/generated/out/venv/node_modules 等产物目录；ingest 与 audit 共用这一份。 |
| `_book_versions.py` | The book's versions and the dates its parts last changed. |
| `_mdtable.py` | Table column widths: shares weighted by the widest cell in each column, clamped to the band `style.json [quality]` declares, emitted as `<colgroup>` (off by default; `to_html` calls it). |
| `lib/_defaults/content-process.md` | 新书的**内容整改流程**模板：`bookctl new` 把它写成 `<书>/meta/content-process.md`，那份文件归书自己改（先跑哪几步、跑哪些门禁），工具链文档不再替某本书规定顺序。 |
| `lib/_defaults/book.toml.tmpl` | 新书的 `book.toml` 模板：`core/scaffold.py` 从默认包读取并填入书名、路径、语言与当前 `template_version`，不再在代码里嵌入大段字符串。 |
| `lib/_defaults/template-version.json` | 模板包版本声明（`version` 正整数）：`_config.template_version()` 读取，脚手架写入新书，`core/template_sync.py` 据此判断书是否过期。 |
| `lib/_defaults/baselines/manifest.json` | 默认基线种子清单：schema、gate、kind、keyed_by 与空数据，脚手架与模板同步据此生成新书的基线模板文件，不继承任何具体书。 |
| `_docvalues.py` | 手册里写出的配置数值：从 `docs/manuals/` 的表格单元格与「（默认 N）」括号里读出键与值，键的规范名与跳过规则也在这里；`doc_drift` 的 `check_manual_values` 用它逐键比对。 |
| `_source_digest.py` | 被分析源码树的内容身份：逐文件 `<相对路径>:<字节数>:<sha256>` 排序后再取哈希，声明版本相同不等于字节相同，读数靠它认。 |
| `figurenames.py` | 图里点名的名字与回答它的源码树：成员存在性、图注 `源：` 行要核的那些类型、以及写图之前先查一遍——三处问的是同一棵树。 |
| `figurenumbers.py` | 一章的图作为一个序列的编号，以及引用它们的正文：插入／删除一张图会挪动后面每一个号，所以改号与改正又引是同一越。 |
| `_sentences.py` | Sentence reading: the boundary from the language pack, the prose reduction (`_mdutil.prose_line`), and the paragraph rejoin `prose_sentences()` applies before splitting — one reading for every gate that measures sentences. |
| `_browser.py` | One place that launches the browser the renderers need. |
| `book_claims.py` | 跨节事实声明检查：路径/公开入口计数、章节归属、自指/断词/括号/逻辑题、图示坐标符号与类型文件校验，以及读者视图和模板行读数。 |
| `chapter_defects.py` | 生成章节缺陷判据的共享契约：生成前预写校验（`validate_generated_chapter`）与 `book_quality` 门禁共用同一组检测器与期望计数。 |
| `content_defects.py` | 内容层章节检测器（跨节重复事实句、公开入口叙事覆盖率、悬空指向、重复图示），从 `chapter_defects.py` 拆出。 |
| `_gateclient.py` | 基准编排器调用离线代理/付费闸门子进程的薄客户端：统一超时、JSONL 读取、代理报告写出与协议字段。 |
| `_config.py` | Single source of truth for one book's layout and toolchain policy. |
| `_config_load.py` | 书目发现（根解析、容器书目、checkout 回落）与策略文件加载/合并；`_config.py` 转出这些名字并保留 `Config` 与活动书门面。 |
| `_config_schema.py` | The configuration registry: which key belongs to which file, and who reads it. |
| `_books.py` | 书根判据（标准/铺平/容器三种布局）、容器里的书目发现与「唯一一本书」的选取。 |
| `_coverage.py` | The coverage gate: measure the fast suite, then ratchet every file's own number. |
| `_asciilayout.py` | Width-bounded ASCII text layout for generated figures: wrap, boxes, cards. |
| `_benchcoverage.py` | Normalise a source-coverage payload into the benchmark's coverage metric. |
| `_benchmetrics.py` | 基准从书状态文件读取的用量与长文读数：聚合 `llm-usage.jsonl`、`llm-ledger.jsonl` 与 `longform-report.json`，拆出以守住 `file_length`。 |
| `_evalpolicy.py` | 离线评估报告的每轮预算/调用/费用核算与回滚条件判定：读取两次运行的账目用量、聚合每轮 calls/tokens/cost、按预算上限报问题并计算回滚触发项，拆出以守住 `file_length`。 |
| `_clip.py` | Clip text to a complete clause/sentence boundary without unclosed brackets. |
| `_deps.py` | Generic dependency-target resolution shared by ingest and audit layers. |
| `_docfiles.py` | The document set the document gates judge, read from the book in force at call time. |
| `_docs_meta.py` | The shapes a management document and its archive share. |
| `_editorial.py` | Editorial profile: which elements a book must carry, and how densely. |
| `_entries.py` | Entry points that are not `make.py` steps, and which of them measure rather than gate. |
| `_epub.py` | The one shape an EPUB reader needs: which document inside the archive is a chapter. |
| `_errors.py` | One place where a toolchain failure becomes an exit code. |
| `_excerpt.py` | One source-excerpt block, built from the tree instead of from memory. |
| `_facts.py` | The identity facts a page may quote without copying them by hand. |
| `_file_length.py` | File-length measurement and the growth ledger's shape. |
| `_fsutil.py` | Filesystem helpers for the delivery toolchain. |
| `_glossary.py` | The book's term aliases: `中文 -> English`, from `books/<书标识>/meta/glossary.toml [aliases]`. |
| `_layers.py` | The toolchain's own layering, named once. |
| `_lazy.py` | The one lazy `lib._config` binding: attribute access reads the book in force now. |
| `_llm.py` | LLM access layer: configuration, provider routing (provider headers/session placeholders, `supports_thinking` and thinking-only retry), controlled-run scope/budget guard and zero-cost recording of error envelopes. |
| `_llm_status.py` | LLM 配置的非敏感摘要（路由、可用 provider、密钥文件是否存在），供 CLI/Web 调用。 |
| `_llm_wire.py` | Pure provider wire helpers: session/header expansion, thinking switch, response usage/error/text parsing and safe numeric coercions. |
| `_llm_contract.py` | The contract a drafted paragraph must satisfy, and the ledger that makes runs auditable. |
| `_llm_prompts.py` | The prompt a drafting task uses: the book's, else its language's, else built in. |
| `_prose_dedupe.py` | Deterministic sentence-level dedupe for generated prose paragraphs and markdown lines; keeps the first copy and leaves headings, tables, fences, captions and structural blockquotes untouched. |
| `_prereq.py` | Forward-reference signposts for generated prose: `owner_map()` derives unit→chapter ownership from inventory/chapter packages, `signpost_text()` adds `（第N章）` after the first backticked forward unit in prose/list units without touching fences or existing signposts. |
| `_prose_format.py` | Deterministic prose sentence splitting and paragraph wrapping for generated text; protects tables, fences, headings, captions, inline spans, citations and chapter cross-reference titles, and shares the reference-row/long-line predicates with `_mdutil`. |
| `_log.py` | Logging setup for the books toolchain. |
| `_mdutil.py` | Markdown helpers shared by the HTML generator and the link audit. |
| `_num.py` | Coercions with a documented default. |
| `_parallel.py` | How many workers this machine may be asked for. |
| `_perfhistory.py` | The per-run timing history: one JSON line per run, newest last. |
| `_proc.py` | Run one child in its own session, so a wall-clock bound takes its children with it. |
| `_snapshot.py` | Where snapshots live and what a snapshot holds — one reader for every layer. |
| `_source_state.py` | What moved in the analyzed source tree since the last digest. |
| `_stages.py` | Stage timings inside one step: printed for a person, read back by the step runner. |
| `_version.py` | Identity of the toolchain itself. |
| `_runscope.py` | 受控运行的作用域、预算与账目：章作用域拒绝域外调用、按调用/token/金额上限前置检查、跨进程 JSONL 账目与报告汇总，供基准、付费闸门与 LLM 客户端共用。 |
| `_volume.py` | Read-only view of the manuscript's distance from its volume baseline. |
| `fonts.py` | Resolve a font stack from the fonts this machine actually has. |
| `frontmatter.py` | Split the merged manuscript into its cover block and its body. |
| `layout.py` | Layout parameters as one validated object. |
| `metrics.py` | 快照比对与内容报告共用的维度层：手稿（结构、句长、图注长度/动词/图片形态、坐标、密度）与产物（页数、字体、版式、文本层、图片、链接、表格）各一份读数，两边引用同一批键。 |
| `_compare.py` | 比对命令本体：量一份快照、打印、再落一份报告。 |
| `pdf_pages.py` | Every page's text layer, in page order, from as many processes as fit. |
| `pdf_fonts.py` | Font dictionaries of one PDF: families, embedded flags, Type3 glyphs — read once, by the delivery judge and the content report together. |
| `_mdfigures.py` | 一张图只有一个图源：图片行，或它背后的 ASCII 兜底。 |
| `write_checks.py` | 一次手稿写入必须满足的形状，以及唯一那个执行这些形状的入口。 |

### `src/python/manuscript` 

| 文件 | 作用 |
| --- | --- |
| `archive.py` | Archive the generated manuscript and the delivered book, and age them out. |
| `align_boxes.py` | 把每一行框线放回它自己那条框的列上：整框按顶边重铺、只增删空白，`--check` 只在可修的行上判红，`--write` 落盘，`--chapter` 单章；格子比顶边宽、墙边借不到空白的行另立名字只列不判。 |
| `baselines.py` | Inventory the accepted-state baselines: what each one records, and whether it is stale. |
| `case_studies.py` | Case-study outline generator. |
| `cover.py` | Measure the cover's numbers and leave them for the render. |
| `excerpt.py` | Print, check and repair source excerpts. |
| `glossary.py` | Glossary builder: scans the book's chapter files for bold terms. |
| `index.py` | Index builder: scans the book's chapter files for index entries. |
| `renumber.py` | Renumber an edition's chapters and keep the cross-references in step. |
| `figure_provenance.py` | 图出处的战役工具：`--report` 逐章数有/无出处，`--propose` 列出能从图注/导语/小节推出的候选，`--apply` 只写唯一的那些（多候选留给人），`--check`/`--write` 核并重写台账里的图注行/围栏行号 |
| `fence_ids.py` | 写入、校验、搬动每块 `text` 围栏的稳定 id：`--check` 判每块恰好一次，`--write` 按图号或内容重写 id 行，`--move <ID> --before/--after <ID> --chapter` 按 id 搬动（不碰内容，拒绝会改变 id 集合的搬动）。 |
| `renumber_figures.py` | 图号按阅读顺序重排：默认只报计划（图号/引用/围栏引子/资产名），`--write` 先自校验再落盘，校验不过不写。 |
| `diagram_assets.py` | 图片型图源的写入与对账：`--chapter --figure --svg` 从围栏生成资产，`--check` 报告缺资产或与围栏不一致；`--regenerate --form ascii` 写声明行时同源打印建议图注。 |
| `figures.py` | 图的三句话从声明行派生：`--derive <图号>` 读围栏的 `示意：`／`源：` 行与小节标题，打印图注、引用句、图簇桥接句草案，每份先过对应门禁的同一条谓词；只派生，不写手稿，没有声明行就说明理由拒绝。 |
| `wrap_lines.py` | 正文长行折行：只在「，」「、」之后断，断点避开行内代码、粗体/斜体、链接、列表项与图注；`--check` 报告，`--write` 写盘，写完按「去掉换行后与原文逐字相同」复核，不同就拒绝写入。 |
| `split_long.py` | 拆长句：把一个段落按判据的接法合起来，在子句边界处把「，」「、」「；」改成句号，每句只改一个字；冒号不切（`comprehension` 认它是定义标记），术语首现句不切，列表项／图注／围栏不动。 |
| `snapshot.py` | Manage read-only historical manuscript snapshots. |
| `compare_prose.py` | 证明一次改动没有让书损失它本来有的东西。 |
| `repair_boxes.py` | 把画歪的框线边推回它自己的墙，别的不动。 |
| `rewrite.py` | 一次命令背后的四类手稿改写，各自带写后必须过的门禁。 |
| `terms.py` | Add glossary reference note to each chapter's guide block. |

### `src/python/render` 

| 文件 | 作用 |
| --- | --- |
| `artifact_manifest.py` | 交付记录与新鲜度判据：交付时把正文摘要与每份产物写进 `state/artifacts.json`，`--check` 比对摘要，产物来自别的正文或记录缺失即点名；`dist/` 里没有产物就没有可判的东西，不算失败。 |
| `epub_source.py` | Markdown fixes an EPUB needs before pandoc splits it into chapter files. |
| `epubcheck.py` | Reading-side validation of the delivered EPUB: what epubcheck says about it. |
| `html_anchors.py` | Unique ids in the assembled HTML, and links that reach the definition they name. |
| `html_cache.py` | Per-chapter HTML fragments: re-render only the chapters that changed. |
| `html_shell.py` | HTML shell pieces for the single-file renderer: the stylesheet first. |
| `merge.py` | Rebuild the merged Markdown from chapter files. |
| `pdf_font_map.py` | Read every part's font space while the split renderer writes it. |
| `pdf_font_merge.py` | Spend the weld on the document: one Type0 dictionary per face, every page re-spelled, and the verdict recorded beside the artifact. |
| `pdf_font_plan.py` | Which old font code becomes which new code: one plan per face, before any program exists. |
| `pdf_font_program.py` | Weld the parts' font subsets into one program per face, and cache it by its inputs. |
| `pdf_from_html.py` | Generate the PDF from the existing HTML (no HTML rebuild). |
| `pdf_marker_text.py` | Take the heading markers back out of the delivered text layer. |
| `pdf_markers.py` | The invisible markers that map a rendered PDF back to its headings. |
| `pdf_metrics.py` | Report the layout metrics of a built PDF, and compare two of them. |
| `pdf_shared_forms.py` | Draw one repeated Form XObject once, and have every page reference that copy. |
| `pdf_size.py` | Shrink a finished PDF's structure without redrawing anything on the page. |
| `pdf_split.py` | Render the PDF one H1 chapter at a time, then merge. |
| `pdf_text_layer.py` | Repair the PDF text layer against the text the build actually wrote. |
| `pdf_toc_links.py` | Add clickable printed-TOC links to the generated PDF. |
| `print_pdf.py` | The print edition: the delivery renderer plus `print_profile`'s typography. |
| `print_profile.py` | The print edition's own typography: chapter banners and TOC dot leaders. |
| `to_epub.py` | Generate the **EPUB** delivery from the merged HTML. |
| `to_html.py` | Robust markdown to HTML converter - handles paired fences correctly. |
| `inline_md.py` | 行内的 markdown → HTML：图、链接、行内代码、强调；围栏／表格／列表／引用与段落的 `<p>` 仍归 `to_html.py`，这里不判断结构。 |
| `to_pdf.py` | Generate the PDF delivery from the merged HTML using Playwright/Chromium. |
| `toc_pages.py` | Write the printed page numbers back into the HTML table of contents. |
| `verify_epub.py` | Structural verification of the generated EPUB. |
| `verify_pdf.py` | Verify the generated PDF against the HTML it was rendered from. |

### `src/python/` 根

| 文件 | 作用 |
| --- | --- |
| `check_lanes.py` | Run one tier's lanes at the same time without mixing up their evidence. |
| `check_phases.py` | The tier phase tables: lanes that run at the same time, phases in order; `check_runner` re-exports `PHASES`/`phases_for`. |
| `check_record.py` | What a finished check run leaves behind, and what the next run may reuse. |
| `check_runner.py` | One entry point that runs the delivery tiers (P0 / P1 / P2). |
| `make.py` | Single entry point for the book toolchain. |
| `mutation_smoke.py` | Mutation smoke: do the tests notice when the code stops being right? |
| `release.py` | Release flow: check the tree, build the artifacts, record what shipped. |
| `test_report.py` | Run the test suite with a saved report, and pull the last failure back out. |

## 2.3 `src/test/` 逐文件

夹具与工具以 `_` 开头，其余是测试模块；目的取模块 docstring 首行。

共 374 个测试模块、8 个夹具/工具模块。每个测试模块的 `TAGS` 声明两维分类：`layer:<lib|core|ingest|manuscript|audit|render|app|pipeline|infra>` 与 `tier:<fast|slow>`（取值见 `_tags.py`，声明合法与命名规则由 `test_meta_taxonomy.py` 判）；按层/按档的套件分布写进 `test-coverage.md`，`tier:fast` 不拉起浏览器、pandoc 或网络。

### 夹具与工具

| 文件 | 作用 |
| --- | --- |
| `_bootstrap.py` | Test bootstrap: make bookwright/src/python importable from the test modules. |
| `_cases.py` | Shared test bases: a fixture book, and a runner for scripts in-process. |
| `_fixture.py` | Build a miniature but structurally complete book for integration tests. |
| `_isolation.py` | What the suite may not change: a snapshot of the production directories. |
| `_make_cases.py` | Shared seams for the `make.py` suites: the toolchain path, the gates, a finished child. |
| `_netguard.py` | Block every non-loopback network call for the whole test session. |
| `_tags.py` | Test taxonomy: every suite declares what it covers and how expensive it is. |
| `__init__.py` | Example package used by the language-analyzer tests. |
| `__init__.py` | Core engine of the example package. |

### 测试模块

| 文件 | 覆盖什么 |
| --- | --- |
| `conftest.py` | Make the unittest suite collectable by pytest, with markers from TAGS. |
| `engine.py` | Engine that drives widgets. |
| `widget.py` | Widget helpers. |
| `test_env_registry.py` | Every `BOOK_*` the code reads is registered in `technical.md` §3.4. |
| `test_app_cli_flags.py` | CLI channel: the ingest switches reach `actions.run` and nothing else. |
| `test_render_pdf_font_merge_switch.py` | The weld's switch: the book decides, `BOOK_PDF_FONT_MERGE` overrides one run. |
| `test_render_pdf_spacing_ratchet.py` | `CJK_SPACING`: the configured ceiling against the ratio accepted per edition. |
| `test_render_to_html_figures.py` | 图片型图源：内联成一张自足的 `<img>`，缺图在页面上点名而不是渲染成坏图，资产查找只认手稿内的相对引用。 |
| `test_lib_paths_plan.py` | `[paths]` 的规则：必填键无值是错误、有默认的用默认、绝对路径照用、离开树即拒绝；并行数的三种愿望。 |
| `test_lib_svgfigures.py` | 图片生成器：同一份 ASCII 源与同一份字节、每串一个 `<text>`、无时间戳/外部引用；资产与围栏对账。 |
| `test_render_merge.py` | 合并稿的图源形态：一张图两种写法（图片 + ASCII 回退）由书的 `book.toml [book] diagram_form` 选一个。 |
| `test_render_pdf_toc_links.py` | The TOC-link pass replaces its own annotations instead of stacking a second copy. |
| `test_render_table_widths.py` | Table column shares: weighted by the widest cell, clamped to the configured band. |
| `test_app_tui_interaction.py` | Interactive menu: arrows navigate, one key runs, every run reports back. |
| `test_app_tui_content_report.py` | TUI 全维度报告入口：质量屏菜单行、完整报告进入可滚动查看器、失败码处理。 |
| `test_app_tui_keys.py` | Key decoding: one press per event, arrows recognised, line mode for pipes. |
| `test_app_tui_keys_platform.py` | Platform key readers: POSIX cbreak path and the Windows msvcrt path. |
| `test_app_tui_reporting.py` | Progress and timing: the stage lines a run streams, and the wait the menu promises. |
| `test_app_tui_settings.py` | The settings prompt: values and provider order change, or are refused without raising. |
| `test_app_tui_snapshots.py` | The snapshot screens: the listing, the three creations, delete under the cursor, the report viewer and the trash. |
| `test_app_tui_archives.py` | 归档屏的行与三个键：一份日期一行、回收站行给出份数、读不出时不崩、不是归档副本的行拒绝删除／恢复，删除与清空都先问一次。 |
| `test_app_web.py` | The Web console: the page, the JSON API and the bind/shutdown path. |
| `test_app_web_content_report.py` | Web 内容报告接口与页面按钮：响应形状、失败分支与页面控件。 |
| `test_audit_balance.py` | Balance audit helpers and the JSON/baseline/diff CLI modes. |
| `test_audit_book_quality.py` | Book quality gate: the manuscript metrics and the thresholds they feed. |
| `test_audit_book_proxy.py` | 离线七维代理分、报告写出与付费复跑闸门：阈值/维度口径、缺项拒绝、历史报告检查与 `book_benchmark --generate llm` 拒跑。 |
| `test_audit_book_layout.py` | Book layout gate: a book's top-level entries must come from its own `[paths]`. |
| `test_audit_chapter_kpi.py` | The chapter KPI ledger: every column from its owning reading, the low mark in both directions, and the column it never judges. |
| `test_audit_content_gaps.py` | 内容缺口报告的章节/包优先级聚合与重复摘录定位。 |
| `test_audit_content_report.py` | 产物与手稿全维度报告的构建、Markdown/JSON 渲染与缺失文件降级。 |
| `test_audit_placeholders.py` | Placeholder gate: a fence body that draws nothing of its own, by declared phrase or structural fingerprint. |
| `test_audit_review_packet.py` | 单章评审包：目标章、术语表、被引用章节快照、书级目录与坐标源码齐备；白名单隔离不泄露报告/自动分/他评；两次生成输入一致；未知章拒绝。 |
| `test_audit_structure_merged_freshness.py` | Stale merge is a warning, not a structure failure. |
| `test_lib_tmp_retention.py` | Scratch retention: what expires, what never does, and idempotence. |
| `test_audit_captions_baseline.py` | Captions gate: JSON output, baseline diff and the failure threshold. |
| `test_audit_captions_body.py` | The `BODY` reading: a caption has to share a word with the figure beside it. |
| `test_audit_captions_classifier.py` | Tests for the markdown parsers the audits rely on. |
| `test_audit_captions_topic.py` | Caption/drawing topic check: a caption that echoes a neighbouring figure instead of its own is flagged. |
| `test_audit_check_architecture.py` | Architecture gate: each rule is proven with a synthetic source tree. |
| `test_audit_claims.py` | The claims gate: a strong assertion must point at something checkable. |
| `test_audit_cost_audit.py` | 成本账目审计：同配置对比、≤1/4 判定、无 kind 整书 usage 账目、report/budget 证据复算与 provider/币种不可比拒绝。 |
| `test_audit_compare.py` | The comparison report: two states of one book, content and page, in numbers. |
| `test_audit_failure_taxonomy.py` | 失败特征化：真实拒收样本分类、短文本/截断诊断与分流。 |
| `test_audit_comprehension.py` | Reader-side metrics: proxies for "can a reader follow this", measured per chapter. |
| `test_audit_config_schema.py` | The configuration registry: one home per key, one reader per row, no duplicates. |
| `test_audit_content.py` | End-to-end content audits on a fixture book: crossrefs, captions, style, balance, exercises and figure citations. |
| `test_audit_content_depth_excerpt.py` | Content depth: code excerpts must still match the source they cite. |
| `test_audit_content_parsers.py` | Branch coverage for the audit/report paths. |
| `test_audit_content_volume_baseline.py` | The volume baseline: who may record one, what counts as a shrink, and how an |
| `test_audit_content_volume_branches.py` | content_volume: what it reads, what it refuses, and how it reports. |
| `test_manuscript_renumber_figures.py` | 图号重排工具：按阅读顺序改正图号与引用、不碰图形里的数字、校验不过就不写。 |
| `test_manuscript_fence_ids_cli.py` | `fence_ids` 命令的三条路：check 报出未盖章的围栏、write 盖完再 check 转绿、move 的四种参数拒绝与一次成功搬动；另有 `--json` 的报文。 |
| `test_manuscript_fence_ids.py` | 围栏稳定 id：每块恰好一行、第二遍为空操作、缺行／过期／同 id 两处各报一类、重复内容编号区分、重编图号同步 id、按 id 搬动（图注随行，自搬与不明 id 被拒）、命令行在夹具书上判绿判红。 |
| `test_manuscript_diagram_assets.py` | 图片资产的判断本身：alt 里不能有括号、墨色亮度对印刷阈值、结构图保真要够、块长阈值取自本书。 |
| `test_manuscript_diagram_readings.py` | 只读的几条路：`normalise` 把导语搬到它指的一侧（向后搬到围栏之后、超长块不动）、`--gaps`／`--decide`／`--plan` 的分类与排序、`--audit` 只报不写、`--apply` 的两条拒绝、`gate` 印出紧邻的图注、写不回的章节让整批判红、手画的资产不算漂移。 |
| `test_manuscript_figures.py` | 图的三句话派生：派生出的图注／引用句／桥接句拿去问门禁的同一条谓词都通过，故意错位的句子不通过，没有声明行的围栏被拒绝并说明理由；派生判定逐条覆盖（无策略、缺动词／长度、括号未闭合、声明行的三种命名、说不出话题的行），命令行的四条拒绝出口各一条（缺图号、图号不在手稿、图注无围栏、图号重复）加一条文本报告。 |
| `test_manuscript_figure_provenance.py` | 出处战役工具：唯一候选才写、第二遍写 0、多候选不动、章节内只改能推的图；台账 `--check` 报行号不对与 `--write` 重写两出口、形状坏掉的台账被拒而不写，五个 action 各有用例，其中 `--report`／`--propose`／`--apply` 的输出行首逐条点名，以及以 `__main__` 跑时的退出码。 |
| `test_audit_content_contract.py` | 手稿契约检查器本身：交织图号、图源引用别的图、重复图注没有图源、无人引用——用夹具手稿，不碰本书。 |
| `test_audit_diagrams.py` | ASCII diagram audit: scan scope, width and box warnings, baselines and image figures. |
| `test_audit_diagrams_layout.py` | Diagram layout helpers: display width, text-block selection and mixed box borders. |
| `test_audit_doc_archive.py` | Docs archive gate: layout, headers, index and stale live sections. |
| `test_audit_doc_drift.py` | Doc drift: paths, script names, chapter names, config keys and levels. |
| `test_audit_coverage_report.py` | 覆盖率报告：读数从数据文件来不重跑用例；总览/按层/逐文件/与记录值的差/套件分布五节都读得到；无数据时写明而不是给 0。 |
| `test_audit_coverage_edges.py` | 审计层的边缘分支：坏输入、缺文件与回退值。 |
| `test_branch_edges.py` | 渲染、runner 与 ingest 的剩余分支边缘：跳过项、空集与直接对象。 |
| `test_audit_web_routes.py` | Web 路由对账：两边同名即绿、只有一侧有即点名、`/` 与 `/index.html` 算一条路由。 |
| `test_audit_doc_drift_paths.py` | doc_drift.py: the paths a document is allowed to take and the ledgers it may name. |
| `test_audit_editorial.py` | Tests for the editorial profile audit and its preset table. |
| `test_audit_epub_diff.py` | The EPUB comparison reads its numbers out of the container, and judging is separate. |
| `test_audit_evidence.py` | Evidence density: the three per-chapter numbers and the floor they are judged against. |
| `test_audit_exercises.py` | Exercise gate edge cases: missing exercises, grouped subheadings and caption bounds. |
| `test_audit_exercises_parser.py` | Tests for the markdown parsers the audits rely on. |
| `test_audit_exercises_parsing.py` | Exercises gate: chapter-slot parsing and the per-file audit. |
| `test_audit_failure_extract.py` | Failure extraction: a long run log becomes a short failure list. |
| `test_audit_figure_clusters.py` | Unit tests for the helper functions behind the audits. |
| `test_audit_figure_clusters_modes.py` | Figure clusters: cluster detection, bridging and the report modes. |
| `test_audit_prose_view_selfcheck.py` | 「结构不算内容」的自我检查：只有图注、图片行与围栏、没有正文的夹具手稿上，四个取正文读数的门禁必须同时看到「什么都没有」。 |
| `test_audit_figure_facts.py` | 图内容门禁：逐章棘轮（`[figures].provenance_required`）只判列出的章、清单外的章豁免、清单指向不存在的章判红、空清单仍核对已有出处。 |
| `test_audit_figure_members_inproc.py` | 盒宽判据在本进程跑（子进程不计入覆盖率）：两种计数、示意行豁免、棘轮升降、`ends_at_wall`／`prefix_cuts` 两个纯函数、窄读法不认切断名、`--gate` 需要 `--wide`。 |
| `test_audit_figure_members.py` | 图点名的名字查树：`name(`、`Type.member` 算声明断言，概念图不误判，树的词表来自它自己拼过的标识符；宽判据另有一组：盒宽切断的词只在宽形状里看得见、`truncated` 与 `absent` 分家、棘轮涨红跌绿、示意图不判。 |
| `test_audit_figures_audit.py` | Diagram source file audit: wide lines, tabs, trailing whitespace and mixed borders. |
| `test_audit_file_length.py` | The file-length budget gate and the ledger writer it points at: budgets, growth rows, |
| `test_audit_gate_trace.py` | Gate trace: the testplan and make.py must name the same gates. |
| `test_audit_index_xrefs.py` | Index cross-reference gate: parser fixtures, edge branches and CLI output. |
| `test_audit_links.py` | Link and anchor audit on a fixture book: target resolution, anchors and broken references. |
| `test_audit_llm_policy_branches.py` | llm_policy: the branches behind the report (git, the example key file, --json). |
| `test_audit_llm_policy_units.py` | LLM policy: allowed layers, secret-file hygiene and the CLI. |
| `test_audit_order_dependence.py` | Order-dependence probe: the comparison logic and a real two-order run. |
| `test_audit_order_dependence_units.py` | Unit tests for the order-dependence helpers. |
| `test_audit_pdf_invariants.py` | The PDF invariants judge a build without a reference edition. |
| `test_audit_perf_baseline.py` | Perf baseline: record runs, compare with the median, flag regressions. |
| `test_audit_plan_coverage.py` | Plan coverage gate: every design directory has exactly one owner. |
| `test_audit_portability.py` | Portability gate: encoding-explicit IO and an ASCII-locale probe. |
| `test_audit_prose_quality.py` | Prose-quality score: the anchors, the table reader and the two verdict exits. |
| `test_audit_readability_blocks.py` | 长块棘轮：超过阅读预算的块按文件计数、预算内的不记、记录可写入可读回。 |
| `test_render_artifact_manifest.py` | 交付记录：正文摘要随正文变、没有记录时报「未知」、记录来自别的正文时点名、同版时无话。 |
| `test_audit_readability.py` | Branch coverage for the audit/report paths. |
| `test_audit_readability_rules.py` | readability: box closure, caption quality, fences and the HTML check. |
| `test_audit_requirement_trace.py` | Requirement trace: every requirement has one judgement row, carriers exist. |
| `test_audit_script_contract.py` | Script contract: docstring, entry point, guard and --json rules. |
| `test_audit_scripts.py` | In-process smoke + behaviour tests for every delivery script. |
| `test_audit_small_gates.py` | Small gates: log setup, health readings, plan parsing, content depth, versions. |
| `test_audit_smart.py` | Unit tests for the helper functions behind the audits. |
| `test_audit_smart_branches.py` | Branch coverage for the audit/report paths. |
| `test_audit_smart_reports.py` | The smart audit's full report path (helper-level, no fixture book). |
| `test_audit_source_refs_branches.py` | Branch coverage for the audit/report paths. |
| `test_audit_source_refs_helpers.py` | Unit tests for the helper functions behind the audits. |
| `test_audit_source_refs_report.py` | Source refs: the report body for every verification status. |
| `test_audit_source_coverage.py` | Source coverage matrix: packages, substantive units and APIs against mappings and prose. |
| `test_audit_book_consistency.py` | Cross-section consistency gate: stats, boundaries, ownership, glossary and index. |
| `test_audit_book_score.py` | Book quality score: high/low synthetic manuscripts, determinism, graceful empty inputs and small/large repo shapes. |
| `test_audit_stability.py` | Artifact stability: a metric that leaves its band is reported, a small move is not. |
| `test_audit_structure_gate_paths.py` | structure.py: the report paths of the advisory sub-checks. |
| `test_audit_structure_levels.py` | Structure gate: gate levels, appendix-free branches and degraded inputs. |
| `test_audit_structure_mutations.py` | Structure gate: each invariant is proven by mutating a healthy book. |
| `test_audit_structure_subchecks.py` | structure.py: the branches a healthy build never takes. |
| `test_audit_style_detectors.py` | The style detectors, one row per rule: a line that must trip it, a line that must not. |
| `test_audit_style_monotony.py` | Style gate: monotonous sentence openings are reported per paragraph. |
| `test_audit_style_rules_units.py` | Style rules gate: terminology, spacing, headings, list punctuation. |
| `test_audit_style_schema.py` | style.json schema: every rejection rule is proven by one mutation; threshold fallbacks are compared against the packaged defaults. |
| `test_audit_health.py` | The health view reads the same numbers the gates read, and nothing else. |
| `test_audit_test_redundancy.py` | Test-hygiene gate: duplicate bodies, missing assertions, dead cases. |
| `test_audit_traces_units.py` | Traces gate: both scopes, pattern classes, exemptions and CLI. |
| `test_audit_version_consistency.py` | Version consistency: doc headers, the merged manifest and unset versions. |
| `test_audit_version_consistency_branches.py` | version_consistency: the name and version rules that only fire on drift. |
| `test_book_channels.py` | One action, one book, three channels: the same conclusion from each. |
| `test_check_runner_branches.py` | Branch coverage for the check runner: step selection, scoping and reporting. |
| `test_check_runner_flow.py` | Tier runner: step commands, failure reporting and main's flags. |
| `test_check_runner_units.py` | Tier runner: step selection, timeouts, machine info and report files. |
| `test_config.py` | Tests for the book's single source of truth (books/<书标识>/meta/book.toml + _config). |
| `test_content_depth.py` | Tests for the content-depth checks (prereq / glossary / excerpt / exercise). |
| `test_core_actions_dispatch.py` | Core actions: dispatch, unknown actions, settings, the LLM bridge and the LLM-mode longform post-pass (toggle/rounds, non-fatal failures, standalone action). |
| `test_core_content_report_action.py` | `content-report` 动作与 CLI `--json` 接线、分发和失败码透传。 |
| `test_core_archives.py` | 归档副本：清单的内容与大小、`.trash` 不算日期目录、删除移而不删、日期不存在报错而不是静默。 |
| `test_core_apply_proposal.py` | The proposal valve: contract, fact anchor and re-measurement decide what gets written. |
| `test_core_docs_archive.py` | Docs archive: mechanical moves into docs/archive. |
| `test_core_docs_archive_items.py` | 归档口径：`plan-N` 的已完成行、`rf-N` 的已修复行与点名叫它们的变更条目随迭代目录一起迁；点名的条目留在当前段；重复执行不变。 |
| `test_core_draft_paragraph.py` | Drafting a paragraph: facts go in, a proposal comes out, nothing touches the manuscript. |
| `test_core_fetch_source.py` | Cloning the configured source repository: commands, targets, refusal to overwrite. |
| `test_core_fetch_source_branches.py` | fetch_source: command shapes, the dry run, git failures and the refusals. |
| `test_core_menu.py` | The menu model decides keys, screens and estimates; none of that needs a terminal. |
| `test_core_review_merge.py` | Merging a review with the gates: what both sides flag is the must-fix list. |
| `test_core_review_paragraph.py` | Reviewing a section: findings need a quote from the text, and the manuscript stays put. |
| `test_core_review_rounds.py` | Multi-round review: lenses, verbatim quotes, cross-lens dedupe and the report contract. |
| `test_core_longform_rounds.py` | Longform orchestration: citation/contract rejection, bounded repair retry, review-lens aggregation/dedupe, bounded post-generation caps, dry-run, deterministic report and clean error paths. |
| `test_core_book_benchmark.py` | Unfamiliar-repository benchmark protocol: metrics, gates, LLM usage, longform report, exit codes, missing artifacts, no-source graceful behavior and scaffold/deterministic generation. |
| `test_core_book_eval.py` | 统一离线评估入口：manifest 校验与 sha256、一致/不一致 diff 与哈希、缺失条目与报告、黄金夹具失败、LLM 用量零变化与 JSON 输出。 |
| `test_core_controlled_run.py` | 受控单章运行：章作用域与预算/失败前置拒绝零调用、单次失败不重试、作用域/受影响文件记录、批次报告/评审包/账目/退出码一致与可重复。 |
| `test_core_chapter_digest.py` | 章节循环停滞：最佳分/无提升次数统计、缺陷分流摘要与 agent 恢复入口。 |
| `test_core_longform_integration.py` | LLM ingest post-pass integration: 1-1 placeholder/confirm and 1-3 paths, deterministic modes unaffected, toggle/rounds, non-fatal failures, standalone `longform-review` action. |
| `test_core_wrappers.py` | The core modules behind the thin wrappers: bootstrap plan/install/epubcheck, long-run start/status/stop, content-edit and check-book gates, hook installer, detached-process helpers. |
| `test_core_scaffold.py` | Core scaffold generator: generated files, derived style, sources block and CLI output. |
| `test_core_source_sync.py` | 源码更新后的手稿同步：摘录重定位、图来源/省略项、术语刷新、未决项报告与幂等。 |
| `test_core_scaffold_branches.py` | Scaffolding a new book: refusals, source line, document-side files and created book. |
| `test_core_template_sync.py` | Versioned template sync: conservative missing-key merge, preserved book values and chapters, idempotent second run, dry-run/check/force, missing and malformed config, scaffold version and gates, action dispatch. |
| `test_core_rebuild_book.py` | Rebuild the current book from packaged defaults: preserved title/dir/repo/src_main/languages/srcref clone, refreshed config/templates/language/baselines/placeholder, fresh placeholder flag, local source path, refusal without force or for another book, failure rollback, repeated rebuild and container layout. |
| `test_core_snapshot_compare.py` | Comparing with a snapshot: the side it carries, the arguments, the report file and the refusal. |
| `test_core_snapshots.py` | Snapshot service: list, the three kinds of creation, the name rules, delete into the trash, and trash list/restore/empty. |
| `test_docs_root_contract.py` | Every document gate reads its tree from `book.toml [paths] docs`, not from a spelled-out `docs/`. |
| `test_edge_cases.py` | Edge inputs: empty, zero-byte, BOM, CRLF, long lines, awkward paths. |
| `test_failure_matrix.py` | The failure matrix: every entry refuses the same way, with a reason. |
| `test_source_suffix_registry.py` | The `[sources].suffixes` tables follow the adapter registry: registering an analyzer makes a missing suffix red. |
| `test_fsutil.py` | Tests for src/python/lib/_fsutil.py (filesystem helpers with clean exits). |
| `test_gate_entrypoints.py` | Exercise every gate's command-line surface (argparse, output, exit codes). |
| `test_gate_error_branches.py` | Error and edge branches of the volume, settings and version gates. |
| `test_gate_structural_branches.py` | Branches of the structure and source-reference gates that a healthy book skips. |
| `test_generic_source.py` | Genericity regression: stage 1 must work on a source tree the book does not name. |
| `test_ingest_architecture.py` | Architecture figures: multi/single/empty/tiny inputs, call paths, type collaboration, whole-book overview figures/highlights, determinism, display-width bound, gate-shaped block and generic vocabulary. |
| `test_ingest_chapters_appendix.py` | Appendix rendering: coordinates table, exercises and summary from the inventory. |
| `test_ingest_chapters_cli.py` | The ingest run as the operator drives it: dry runs over marked files, the |
| `test_ingest_chapters_helpers.py` | Chapter-rendering helpers: the small rules that decide what a rendered page says. |
| `test_ingest_chapters_prose.py` | Chapter prose: deterministic by default, LLM-drafted only on request; flows/tradeoffs task scenarios and prompt citations. |
| `test_ingest_chapters_refresh.py` | Fact-block refresh: only the marked blocks move, prose stays byte-identical. |
| `test_ingest_chapter_author.py` | 章节作者缝：事实约束上下文、结构化稿校验/确定性回退与渲染输出。 |
| `test_ingest_chapter_facts.py` | 章节单元名册同源：完整 `chapter_units`、类型表封顶余项、分类计数、API 行与索引/术语表集合一致。 |
| `test_ingest_chapter_consistency.py` | Chapter consistency: separate type/function/constant tables, no placeholder wording, chapter-specific misreading text, global dependency roles/reverse deps in evidence and generated chapters. |
| `test_ingest_chapter_path_refs.py` | Re-export contract for the source-unit and call-path reference helpers. |
| `test_ingest_go_scale.py` | Go inventory scale: `*_test.go` exclusion into `test_totals`, real `file_lines` in figures, method vs declaration anchors, and global dependency roles/reverse edges. |
| `test_ingest_chapters_figures_surface.py` | Chapter body/figure surface splits: rendered figures, surface rows and template interactions. |
| `test_ingest_chapters_sections.py` | Section rendering above the single-package case: truncated maps, empty type |
| `test_ingest_longform_evidence.py` | Longform evidence carries mechanism dossier anchors and symbols into its tasks and keeps citations inside the evidence whitelist. |
| `test_ingest_causal_notes.py` | Causal mechanism notes: write/meta ordering, dual meta-page rotation, channel contract and verbatim rationale framing. |
| `test_ingest_longform_sections.py` | Longform evidence sections: deterministic flows/collaboration and classic-design/trade-off sections, generated blocks, citation facts and empty-chapter fallbacks. |
| `test_ingest_design_choice.py` | Design-choice paragraphs: problem/choice/invariant/consequence/coordinate narrative and single-source facts. |
| `test_ingest_longform_rationale.py` | Rationale bullets, coordinate trim and step-dedupe regression tests split from `test_ingest_longform_sections.py`. |
| `test_ingest_digest_and_archive_cli.py` | The inventory merge and the docs-archive CLI: the two paths nothing drove. |
| `test_ingest_factblocks_markers.py` | Marker planning: put generated blocks into a chapter that was written first. |
| `test_ingest_factblocks_whitelist.py` | Per-chapter whitelist of generated blocks: only the blocks a chapter declares reach it. |
| `test_ingest_excerpt_dedupe.py` | Excerpt dedupe by symbol identity across capped and full citation spans. |
| `test_ingest_fact_sentence_dedupe.py` | Repeated generated fact sentences keep their condition, mechanism and coordinate across sections and entries. |
| `test_ingest_figureblocks.py` | Placing a generated diagram: one block, refreshed in place, nothing else touched. |
| `test_ingest_go_calls.py` | Go analyzer: conservative cross-type call rows from proved receiver types. |
| `test_ingest_language_python.py` | Python analyzer: modules from directories, units from the AST. |
| `test_ingest_back_glossary.py` | Deterministic glossary generation: grounded bounded entries, per-chapter term coverage, Chinese factual definitions, public entry terms, idempotent regeneration and preservation of user-authored entries. |
| `test_ingest_back_index.py` | Deterministic hierarchical index generation: main/sub/see-also entries, chapter refs, xref parsing, idempotence and user-entry preservation. |
| `test_ingest_type_index.py` | 公开类型源码范围索引的渲染与幂等合并。 |
| `test_ingest_chapter_plan.py` | Fresh-book chapter planning: deterministic grouping and explanatory titles/blurbs, bounded architecture evidence in the LLM prompt, plan validation and TOML write. |
| `test_ingest_chapter_plan_scale.py` | Scale-aware chapter planning: heavy dependency components split for balanced chapters, thin buckets merged in multi-chapter books, connected books split into readable chapters. |
| `test_ingest_outline.py` | Outline: inventory -> chapter plan, conflicts, missing packages, whole-book overview projection and CLI. |
| `test_ingest_mechanism_claims.py` | 机制事实与叙述主张回归：失败/恢复、计数、路径与取舍叙述。 |
| `test_ingest_mechanism_regressions.py` | Mechanism fact dedupe and depth regression tests split from the large ingest suites. |
| `test_ingest_mechanism_integrity.py` | Multi-hop mechanism paths, domain chapter grouping and generated-text integrity. |
| `test_ingest_mechanism_facts_edges.py` | Mechanism fact edge cases: parsing, deduplication and summary prompt facts. |
| `test_ingest_mechanism_source_facts.py` | Mechanism source facts: call expressions, signatures, type distribution and coordinate provenance. |
| `test_ingest_narrative_anchors.py` | Narrative diagram collaborator declaration anchors and wrapped field entries. |
| `test_ingest_narrative_plan.py` | Narrative/diagram plan contract: reusable facts become titles, mechanism plans and structured layers/structure/flow diagrams with source anchors; conditional branches stay out of the main path. |
| `test_ingest_narrative_ownership.py` | Narrative ownership regressions: field references add collaboration edges and condition-only guards stay single branch nodes. |
| `test_ingest_design_delegation.py` | Deterministic delegation/observation facts and public-method prompt summaries. |
| `test_ingest_reference_method.py` | Reference-calibrated mechanism-first chapter generation: brief fields/order, mechanism overview narrative with symbols/coordinates, narrative-before-appendix ordering, narrative/table balance and readiness metrics, plan evidence, zero LLM calls. |
| `test_ingest_source_units.py` | The moved unit helpers stay reachable through `source_model` under the same names. |
| `test_source_model.py` | The language-agnostic source model: nodes, edges, ranking, tests and evidence. |
| `test_ingest_realtree.py` | Real-tree digest snapshot replay: normalization, hash and field-level diff. |
| `test_isolation.py` | The suite runs offline and never touches the checked-out book. |
| `test_language_base_extra.py` | Edge cases for the shared language base and its lexical helpers. |
| `test_language_extra.py` | Declaration coverage and per-declaration doc attribution for language extras. |
| `test_language_fact_contract.py` | Shared fact-row schema/truncation, doc-summary shape, doc present/missing goldens and multi-language fact matrix assertions. |
| `test_language_inventory_golden.py` | Golden lock for every language analyzer's inventory. |
| `test_language_syntax.py` | Shared lexical scanner and rule-comment helpers used by the analyzers. |
| `test_languages_branches.py` | Multi-language adapter branch coverage: Java/Rust/Go/Python/C edge paths. |
| `test_languages.py` | Tests for the language analyzers and multi-language digest. |
| `test_language_call_boundaries.py` | Language adapter call-boundary regressions for Python/Rust/Java/C. |
| `test_lib_artifacts.py` | 产物种类只有一个答案：两个 lib 读者、对比报告与稳定性门禁对同一批名字给出同一结论，含「名字里带 print 但不是印刷版」。 |
| `test_lib_baseline.py` | Baseline plumbing: path resolution, tolerant loading, save and split. |
| `test_lib_write_checks.py` | Write-time checks: the shape registry and a write that must not land. |
| `test_lib_write_checks_bridges.py` | 桥接句词表从 `[clusters].min_figures` 生成，与写出侧共用一处定义：计数词与量词只定义一次，任意张数下写出侧发的句子都被判定读作桥接。 |
| `test_lib_bookdecl.py` | 一本书声明的三样东西（章节名、模板句、图号）各判一类问题，占位符不判红，`is_self` 恒为空；三份读法在配置缺失时返回空而不抛。 |
| `test_lib_book_claims.py` | Cross-section claim matching in lib.book_claims: list-scoped unit public counts and quoted evidence template exclusions. |
| `test_lib_baselines.py` | Baseline files: the configured path, the edition scope, and the fallback. |
| `test_lib_book_editions.py` | Two editions of one book: separate state, mappings and archives. |
| `test_lib_book_isolation.py` | Two books with identically named files: nothing leaks between them. |
| `test_lib_browser.py` | Browser launches: inside the book's tmp directory, and without core dumps. |
| `test_lib_coverage_edges.py` | 共享库的边缘分支：错误路径、坏输入与回退值。 |
| `test_lib_config_books.py` | The configuration is one object per book, not one process-wide singleton. |
| `test_lib_config_edges.py` | lib._config: the answers a book either does not give or gives badly. |
| `test_lib_errors.py` | A toolchain failure carries its message and its exit code together. |
| `test_launcher_compat.py` | Launcher compatibility: one interpreter rule, Windows twins, and book selection. |
| `test_lib_facts.py` | Identity facts: the tokens a page may use instead of copying a version by hand. |
| `test_lib_figurekit.py` | Generated diagrams: fixed order, fixed width, and the same bytes on every run. |
| `test_lib_fonts.py` | Font resolution judges files by their content and stacks by script. |
| `test_lib_fonts_policy.py` | The font policy: built-in defaults, host scan, configuration, and the print rule. |
| `test_lib_frontmatter.py` | The cover/body split is shared, so the renderer and the outline check agree. |
| `test_lib_layout.py` | The layout object is the single place density numbers are read and checked. |
| `test_lib_excerpt_complete.py` | Complete source excerpts: full brace/indentation spans, fenced blocks, and no fragment for unclosed braces or missing files. |
| `test_lib_llm_golden.py` | LLM 契约黄金语料与付费前闸门拒绝回归。 |
| `test_lib_llm_metadata.py` | LLM 用量账目记录 stop_reason/response_bytes/content_types 诊断元数据。 |
| `test_lib_llm_contract.py` | Tests for the drafting contract and the call ledger, including unknown-identifier, unbalanced-bracket, sentence-boundary, missing-excerpt and complete-sentence truncation checks. |
| `test_lib_llm_guards.py` | lib._llm: the configurations and provider answers that must not be trusted. |
| `test_lib_llm_prompts.py` | Prompt resolution: the book's prompt, else its language's, else the built-in default. |
| `test_lib_prose_dedupe.py` | Generated prose dedupe: adjacent sections, cross-chapter seen sets, protected cross-references/coordinates, structural lines, list items and `clean_reply`. |
| `test_lib_prereq.py` | Forward-reference signposts: `_prereq.signpost_text` inserts owning chapter tags after first forward backticked unit in prose/list units, skips fences and existing signposts, and is idempotent. |
| `test_lib_prose_format.py` | Generated prose formatting: clause-based sentence splitting, Latin/CJK punctuation, protected spans and cross-references, line wrapping, reference-list sentences and clean-reply anchors. |
| `test_lib_mdutil.py` | Markdown/HTML helpers: heading parsing and plain-text extraction. |
| `test_lib_punctuation.py` | 四份中文标点集合归语言包：句末／子句／行末三类都从 `punctuation` 段读，换一份语言包取值跟着变；站点与判据读同一个来源。 |
| `test_lib_metrics.py` | Measurements that a quality comparison quotes: one manuscript, one artifact. |
| `test_lib_coverage_scope.py` | 覆盖率门禁的收窄判定：`cover --only`／`--changed` 只收窄逐文件下限与棘轮看哪些文件，量测仍是整条快档套件；三种路径写法归同一键、空改动集明确跳过、重记基线写全树、note 记实际档位。 |
| `test_lib_num_and_mdfigures.py` | 数值强制的默认值，以及「一条图源只属于一条图注」的取舍：ascii 丢图片行保留中间正文、image 丢围栏保留图片、非图引用不动。 |
| `test_lib_boxgraph.py` | 把围栏读成框而不是角字：同一行多个框、三上两下、嵌套、缺底边、底边错列、底边偏窄、无框图形，以及行墙错列（按显示列判、先定归属：兄弟框/嵌套/连接行/树形行不算这个框的行）。 |
| `test_manuscript_repair_boxes.py` | 把歪掉的框边推回它自己的墙列：短了补、长了收、角后内容不被吃掉、墙列不一致时留给人、干净图无动作；词内列不作候选（两行同名取更长者），会切断名字的边改取整词边界；`--apply` 把修好的围栏写回手稿（第二遍无动作、只报拒修的围栏），文本报告逐条点名它改了什么。 |
| `test_manuscript_align_boxes.py` | 行墙放回框列：错列被读出来且与 `readability` 同数、`--write` 修到 0 且第二遍无动作、格子比顶边宽只列不改、CJK 记 2 列、干净图无动作、单章限定。 |
| `test_manuscript_compare_prose.py` | 改写前后的比对：拆句不掉标识符、丢对冲词与限定词算损失、段落少句算损失、代码围栏不参与比对、读数与门禁同口径，以及比对跑不起来时不报通过（版本不存在、根目录不是书、书不在仓库里）。 |
| `test_manuscript_wrap_lines.py` | 折行工具的四个不变量：去掉换行后与原文逐字相同、每片不超宽、续行顶格、断点只落在「，」「、」之后且不在行内代码／粗体／链接里；句号不作断点，列表项与表格／围栏／图注交给写作者。 |
| `test_lib_changes.py` | 改动分类的三份输入：索引、工作区（含未跟踪）、推送范围；git 失败或缺 git 时返回空，不把「读不到」当成「没有改动」。 |
| `test_lib_push_hint.py` | 混合推送的窄档提示：文案点出可拆分的域与对应 `--mode`，单域／基础设施／空范围不出声，各域档位与 `check_runner.auto_mode()` 钉在一起，钩子先提示再调 `--mode auto`。 |
| `test_lib_churn.py` | 格式 churn 的两道判据：空白差异，与 Python 语法树逐字相等（引号归一化算 churn、真实改动不算、新文件不算、非 Python 仍走空白判据）。 |
| `test_core_commit_domain.py` | 提交域：代码／测试／配置／文档四个域各归各位、`_defaults` 算配置、书自成一域、未知路径点名为「其他」、两个域被拒且点名文件、变更日志与文件夹地图可随行。 |
| `test_audit_judgement_map.py` | 判据读物表：每个判正文的门禁都声明了 `READS`、表里能查到 gate 与单位、文档里的表与模块一致、没有声明的模块读作缺口、声明在不导入模块的情况下读得出。 |
| `test_manuscript_split_long.py` | 拆句工具：只改一个分句标点、冒号不作切点、术语不被切开、无可切标点时不动、围栏与表格零改动、列表项不参与。 |
| `test_manuscript_rewrite.py` | 四种改写各一条子命令：拆句提案在子句边界上切、跨行／从句／受保护片段各报自己的理由、`--take` 才落盘且第二遍无动作；裸图号改回唯一写法且与 `content_contract` 读同一批变体、枚举引用与断掉的图片行各报一类；图注只在图的门禁不认它时才由声明行推出，合规则的图注不动；模板围栏只定位不落笔；四条子命令声明的门禁都是 `make.py` 的真步骤。 |
| `test_manuscript_rewrite_parity.py` | 同夹具同答案：正文块的切法与 `content_contract` 的段落解析一致，图注形状与 `captions` 的四条规则同结论。 |
| `test_lib_pdf_pages.py` | The whole-document page walk: same text, same order, from more than one process. |
| `test_lib_pdf_fonts.py` | Font dictionaries: embedded programs (direct and descendant), Type3 fonts and their glyphs, subset prefixes stripped from families. |
| `test_lib_perfhistory.py` | The timing history is a file format: one JSON line per run, newest last. |
| `test_lib_proc.py` | One bounded child run: the group is started, and a timeout takes the grandchildren too. |
| `test_lib_stages.py` | Stage lines: the renderer prints them, the step runner reads and sums them back. |
| `test_render_epubcheck.py` | The reading-side EPUB gate: what epubcheck reported, and whether it blocks delivery. |
| `test_lib_reader_edges.py` | Reader-side helpers at their edges: no chapter, no section, no sources, no glossary. |
| `test_lib_snapshot.py` | The one reader for snapshots: layout, manifest and volume facts. |
| `test_lib_source_state.py` | Source-change reporting: did the analyzed tree move, and what moved in it. |
| `test_lib_status.py` | Status lines degrade instead of raising: a missing file must never break a report. |
| `test_links.py` | Tests for the shared markdown helpers and the link/anchor audit. |
| `test_llm.py` | Tests for the LLM configuration layer and provider routing. |
| `test_llm_chain.py` | Priority chain, fallback and endpoint pacing (no network, no real sleeping). |
| `test_llm_offline.py` | LLM providers offline: key resolution, mock provider and the Messages API. |
| `test_logging.py` | Tests for the logging layer: level control, file output, rotation config. |
| `test_make_stages.py` | The runner's stage and switch plumbing: timings, skip notes, per-run switches. |
| `test_make.py` | The make.py driver: step selection, `run_step`, doctor, the coverage gate, dispatch. |
| `test_make_commands.py` | The make.py sub-commands: the stale build before delivery, compare, forwarded tools. |
| `test_make_entrypoint.py` | End-to-end tests: run the delivery scripts against a fixture book. |
| `test_make_failure_paths.py` | The make.py driver's failure paths: timeouts, the bound a run gets, drift, ratchet drops. |
| `test_manuscript_archive.py` | Archive: one dated copy per run, and old copies aged out. |
| `test_manuscript_baselines.py` | The baseline inventory: what each accepted-state file records, and what is stale. |
| `test_manuscript_builders.py` | Glossary and index builders: parsing, validation and generated output. |
| `test_manuscript_case_studies.py` | Case-study outline and cover statistics against the fixture book. |
| `test_manuscript_cover_source_rows.py` | cover.py: the source-info table is measured, not transcribed. |
| `test_manuscript_excerpt.py` | The excerpt tool: print a block from the tree, check it, repair its citation. |
| `test_manuscript_glossary_builder.py` | Unit tests for the helper functions behind the audits. |
| `test_manuscript_glossary_modes.py` | Branch coverage for the audit/report paths. |
| `test_manuscript_glossary_parser.py` | Tests for the markdown parsers the audits rely on. |
| `test_manuscript_index.py` | Index and style gates: subsection numbering, hierarchy floors, coverage and script paths. |
| `test_manuscript_index_builder.py` | Branch coverage for the audit/report paths. |
| `test_manuscript_renumber.py` | Chapter renumbering: the mapping and the reference rewrite it drives. |
| `test_manuscript_snapshot_artifacts.py` | An artifact snapshot freezes built files, which are mostly binary. |
| `test_manuscript_snapshot_flow.py` | Snapshot flow: import an archive, verify it, and record its volume ledger. |
| `test_manuscript_snapshot_identity.py` | Snapshot identity: which book and which source tree a snapshot belongs to. |
| `test_manuscript_snapshot_label.py` | Snapshot label resolution: the bare label, the dated name, and the report for an |
| `test_manuscript_terms.py` | Branch coverage for the audit/report paths. |
| `test_manuscript_terms_parser_paths.py` | manuscript.terms: the parse shapes a clean glossary never produces. |
| `test_meta_taxonomy.py` | Meta: every suite declares a valid layer/tier and follows the naming rule. |
| `test_mutation_smoke.py` | The mutation smoke tool itself: its operators and one end-to-end run. |
| `test_network_isolation.py` | The socket guard: non-loopback destinations are refused during tests. |
| `test_audit_pdf_part_scale.py` | 分片缩放门禁：每章实测缩放对 floor 判定、已接受存量放行、改善后提示收紧；读数是否描述当前 PDF（size/mtime）、页数覆盖与未归属页、首行标题重名、空棘轮拒写、无状态文件时跳过。 |
| `test_audit_code_density.py` | 代码密度棘轮：记录后可涨不可跌，贴代码凑数被占比判红，改善不报错。 |
| `test_render_to_pdf_part_scale.py` | 主版渲染末尾的分片缩放戳：最后一次改写后戳描述当前文件，钝化后再戳才失效。 |
| `test_render_to_pdf.py` | `to_pdf` 的大纲起点与解析：标记缺失时按匹配密度定内容页、单分片 `page.pdf` 分支、标题过长的前缀回退，以及引擎缺失／HTML 未生成／标题找不到时的退出码与消息。 |
| `test_pdf_build.py` | Tests for the HTML->PDF step, with a fake Chromium engine. |
| `test_pdf_tools.py` | Tests for the PDF verification helpers, using synthetic PDFs. |
| `test_pipeline_build.py` | End-to-end tests: run the delivery scripts against a fixture book. |
| `test_pipeline_delivery.py` | In-process smoke + behaviour tests for every delivery script. |
| `test_pipeline_invariants.py` | Invariants: parsing is stable, numbering is idempotent, output is deterministic. |
| `test_print_pdf.py` | The print edition is the delivery renderer plus one print-only stylesheet. |
| `test_real_book.py` | In-process runs against the real book. |
| `test_release_and_runner.py` | Tier runner and release flow: modes, reports, manifest, hook wiring. |
| `test_release_branches.py` | release.py: the four subcommands, the dirty-tree refusal, the manifest. |
| `test_render_build_scripts.py` | In-process smoke + behaviour tests for every delivery script. |
| `test_render_epub_and_refs.py` | EPUB verify, source refs and figure clusters: the remaining audit tails. |
| `test_render_epub_pandoc.py` | The EPUB build against a real pandoc: the only place that needs one. |
| `test_render_epub_source.py` | The two Markdown fixes an EPUB needs, tested without running pandoc. |
| `test_render_html_anchors.py` | Anchor uniqueness in the assembled document, and which definition a repeated link names. |
| `test_render_html_cache.py` | Chapter-fragment cache: only changed chapters re-render, bytes never change. |
| `test_render_image_form_pipeline.py` | 书的 `diagram_form = "image"` 整条链路：合并稿留图片行、HTML 把 SVG 内联成 data URI、EPUB 打包进 `EPUB/media/` 并在 OPF 声明、章节页的 `<img src>` 指得到真资源。 |
| `test_render_pdf_font_map.py` | The per-part font tables: every face described, and the part's bytes left alone. |
| `test_render_part_scale.py` | 分片缩放读音：从产物 PDF 的页变换实测每章缩放、只报实测行、旧格式行丢弃、`pages` 只数被缩的页。 |
| `test_render_part_scale_coverage.py` | 每个分部要么有读数、要么被点名并带原因：空分部、读不出变换的分部各报自己的原因，个别页不可读时不把整个分部丢掉。 |
| `test_render_pdf_font_merge.py` | The weld's rewrite: one dictionary per face, the text it reads back, the verdict. |
| `test_render_pdf_font_program.py` | The weld's plan and its program: the new code space, and the cache keyed by its inputs. |
| `test_render_pdf_metrics_units.py` | Measurement, comparison and calibration are arithmetic: test them without a book. |
| `test_render_pdf_shared_forms.py` | One repeated Form XObject, referenced by every page that draws it. |
| `test_render_pdf_size.py` | The structure pass: a compactor may shrink the file, never change the document. |
| `test_render_pdf_marker_text.py` | The markers leave the text layer, a space code keeps the advance, an undecodable face stays and is counted; the `TJ` array path is rewritten item by item, and a real-valued kerning decodes to `Decimal` — a number, never a run. |
| `test_render_pdf_text_layer.py` | The PDF text layer: wrong characters are found by comparing with the source text. |
| `test_render_pdf_toolchain.py` | In-process smoke + behaviour tests for every delivery script. |
| `test_render_prerequisites.py` | Delivery prerequisites: missing tools, missing inputs and the real print-grade build. |
| `test_render_print_density.py` | The printed edition is fitted to the sheet, and the fit is decided by numbers. |
| `test_render_script_branches.py` | Branches of the delivery scripts: the paths a healthy build never takes. |
| `test_render_second_book_end_to_end.py` | A second book is a configuration and a manuscript — no code change. |
| `test_render_to_epub_branches.py` | to_epub in-process: the fallbacks and failures around the pandoc call. |
| `test_render_to_epub_inproc.py` | to_epub in-process: metadata extraction and the pandoc invocation. |
| `test_render_to_epub_paths.py` | to_epub: pandoc present (stubbed) and pandoc missing. |
| `test_render_to_epub_pictures.py` | to_epub 的图片预检：树里缺的图硬失败并点名，`https://`／`data:` 引用算跳过不拦。 |
| `test_render_to_html.py` | Branch coverage for the audit/report paths. |
| `test_render_to_html_variants.py` | to_html: markdown and cover variants the real book relies on. |
| `test_render_toc_pages.py` | The TOC page-number stamp must never damage the document it writes into. |
| `test_render_verify_epub.py` | EPUB archive verification: mimetype, navigation file and missing artifacts. |
| `test_render_verify_epub_chapters.py` | A chapter file must carry exactly one h1 — that is what made it a file. |
| `test_render_verify_epub_failures.py` | Unit tests for the helper functions behind the audits. |
| `test_render_verify_epub_synthetic.py` | verify_epub: synthetic EPUB packages for every check it performs. |
| `test_render_verify_pdf_branches.py` | PDF verification and TOC-link injection, driven by synthetic PDFs. |
| `test_render_verify_pdf_cli.py` | verify_pdf's command line: the two output modes and the strict TOC switch. |
| `test_render_verify_pdf_errors.py` | verify_pdf error paths and TOC-link success cases. |
| `test_render_verify_pdf_synthetic.py` | Unit tests for the helper functions behind the audits. |
| `test_render_verify_pdf_tools.py` | PDF verification helpers: heading extraction, annotation rectangles, print target and missing files. |
| `test_scenarios_matrix.py` | Scenario matrix: the same pipeline under combinations of inputs. |
| `test_scorecard.py` | Tests for the release scorecard dimensions (subprocess-free). |
| `test_script_entrypoints.py` | In-process smoke + behaviour tests for every delivery script. |
| `test_script_launch_smoke.py` | Launch every entry point the way a user does: as a separate process. |
| `test_scripts_cross_platform.py` | Cross-platform parity: every shell wrapper has a PowerShell twin. |
| `test_settings.py` | Tests for the writable settings layer and the TUI/CLI surfaces on top of it. |
| `test_source_refs.py` | Coverage for source_refs: parsing, resolution, drift and the CLI. |
| `test_source_symbols.py` | Tests for the symbol-drift baseline logic in source_freshness_check. |
| `test_stability.py` | Stability: same input → same output, repeated runs → same verdict. |
| `test_test_report.py` | Test reports: what a run writes, what pruning keeps, what `last` pulls out. |
| `test_test_report_tools.py` | test_report: collection without execution, the perf window, prune, last report. |
| `test_threshold_boundaries.py` | Every threshold is a boundary: one under the line fails, one over it passes. |
| `test_toolchain_contract.py` | Contract tests for the delivery pipeline and the dependency single source. |
| `test_versions.py` | Tests for the three-version model and its consistency gate. |
| `test_audit_asset_orphans.py` | 孤儿图片资产：有图片行认领的不判、没人认领的判红、记过账的通过且第二遍不改基线、三类孤儿（`PAIRED_FENCE`／`LOST`／`HAND_DRAWN`）分得开、涨过记录即拒绝重记。 |
| `test_audit_unfenced_samples.py` | 围栏外样例块：列 0 上的键值块判红、同一块放进围栏即通过、列表／表格／正文断行／单行不成块、记过账后第二遍无动作、涨过记录即拒绝重记。 |

## 2.4 文档目录

### `docs/managements/`

| 文件 | 说明 |
| --- | --- |
| `DESIGN-TUI.md` | **终端界面的唯一判据**，作用于 `app/tui.py` 与其键位层 `app/keys.py`。 |
| `DESIGN-WEB.md` | **网页控制台（`app/web.py`）的唯一判据**。共有规则见 `DESIGN.md`；本文规定 |
| `benchmark-rubric.md` | 陌生仓库成书质量基准的人工评分维度、盲测协议、通过阈值与记录模板；不定义门禁判据。 |
| `DESIGN.md` | **呈现面的共同契约**。它规定三处呈现面共享的视觉与语义规则，以及各自的 |
| `changelog.md` | 写“变了什么”；问题编号与修复细节见 |
| `configuration.md` | 哪个键属于哪个文件、谁读它、哪些键可以自由命名。 |
| `content-quality-policy.md` | 内容质量由谁判、什么时候判、基线怎么记、代价多少。它不管"内容必须有什么"（那是 `content-standard.md`） |
| `content-standard.md` | 一本"读源码 → 出文档"的书，内容上必须满足什么（跨项目可复用的标准）。与语言、 |
| `folder.md` | 哪里放什么、什么不入库；不重复命令清单（看 |
| `plan.md` | 每项现状 / 动作 / 验收 / 事实位只在这里； |
| `requirements.md` | 需求只说可观察的结果；不定义怎么做（看 |
| `review-findings.md` | 发现了什么、怎么修、修到哪；不记设计决策（看 |
| `technical.md` | 分层、依赖矩阵、配置合并、关键决策、扩展点； |
| `testplan.md` | 每道门禁判什么、到什么级别、怎么跑； |
| `test-coverage.md` | 覆盖率的读数与分解（由 `make.py cover` 生成，发布时必跑）：总览、按层、逐文件、与记录值的差、套件分布 |

### `docs/manuals/`

| 文件 | 说明 |
| --- | --- |
| `faq.md` | 排障：出了问题按症状查原因与处理动作。 |
| `how-to-config.md` | 配置：书籍配置（`book.toml`，这份稿子是什么）与基础配置（`base.json`，工具链按什么口径跑）分开，逐个键讲含义、后果与改错的样子；风格配置、语言包、LLM 同在这里。 |
| `how-to-new-book.md` | 换项目：脚手架命令、五份配置文件的职责、脚手架之后要做的事、新书默认带什么。 |
| `how-to-use-cli.md` | 命令行：入口、参数、退出码与组合用法。 |
| `how-to-use-tui.md` | 终端界面：屏幕分区、按键与状态回报。 |
| `how-to-use-web.md` | 网页控制台：页面操作与 JSON 接口。 |
| `how-to-use.md` | 任务流水线：从动笔到交付，每一步做什么、做完怎么确认。 |
| `how-to-write.md` | 写作手法：句式、段落、图注、题目、引用、标点的写法，以及每条写法由哪个门禁判定。 |
| `scripts-and-reference.md` | 参考：全部可执行入口与参数的唯一清单。 |

### `docs/plan/`

| 文件 | 说明 |
| --- | --- |
| `adapter-boundaries/plan.md` | 多语言适配器边界补齐（进行中） |
| `adapter-matrix/plan.md` | 多语言适配器能力矩阵与注册表治理（已完成） |
| `blind-review-remediation/plan.md` | 盲评缺口整改：机制深度、图示与自洽性（进行中） |
| `c-language/plan.md` | C 语言分析器与真实树验收（阶段 5 已验证，剩余缺口见计划） |
| `cost-scale/plan.md` | 单章成本与规模达标（进行中） |
| `diagram-upgrade/plan.md` | 图示升级：ASCII → 结构化图（待办） |
| `doc-architecture/plan.md` | 工具链文档的松耦合约束与架构说明 |
| `fact-contract/plan.md` | 通用文档块与事实语义契约（待办） |
| `figure-design/plan.md` | 图的版式与字体（待办，不排期） |
| `generator-structure/plan.md` | 生成器结构整改：跨节去重、图示协作者与计数单一来源（进行中） |
| `general-pipeline/plan.md` | 通用多语言多书流水线与可复现评估体系 |
| `hidden-image-refs/plan.md` | 移出隐藏图片引用（待办，不排期） |
| `java-foundation/plan.md` | Java 解析保障与共享词法基座 |
| `kotlin-language/plan.md` | Kotlin 语言真实源码树验收 |
| `language-pack/plan.md` | 第二语种与判据解耦（待办） |
| `launcher-compat/plan.md` | 启动器与渠道使用习惯兼容 |
| `quality-benchmark/plan.md` | 陌生仓库成书质量基准与迭代打磨 |
| `reference-method/plan.md` | 参照标定的机制优先成书方法重置（进行中） |
| `review-quality-loop/plan.md` | 单章评审与质量闭环（进行中） |
| `self-corpus-fixes/plan.md` | 工具链自身语料自审缺陷整改（进行中） |
| `skywalking-validation/plan.md` | SkyWalking 大型 Java 语料复验（待办） |

部分主题目录另含 `design.md`（如 `c-language/`、`diagram-upgrade/`、`figure-design/`、`hidden-image-refs/`、`language-pack/`），命名与允许文件由 `doc_drift.py` 的 `PLANNAME` 检查把守。

### `docs/archive/`

已发布版本的历史台账快照与已完成迭代目录，一版一个 `v<major>.<minor>/` 目录（`v0.1` … `v0.10`）：

| 文件 | 说明 |
| --- | --- |
| `README.md` | 归档口径：什么迁进来、何时迁、`core/docs_archive.py` 的用法 |
| `v<版本>/archived_changelog.<版本>.md` | 该版本已归档的变更段（发布时从各版本汇编） |
| `v<版本>/archived_plan.<版本>.md` | 该版本已完成的计划项快照 |
| `v<版本>/archived_review-findings.<版本>.md` | 该版本已修复的问题清单 |
| `v<版本>/<主题>/{design.md,plan.md,README.md}` | 该版本结项的迭代设计与计划（主题名用小写连字符语义名） |

## 3. 归属规则

- **文档与配置分离**：判定规则/阈值在 `style.json`，叙述模板在 `templates.toml`，
  名称与提示语在 `language/`，书籍身份与展示文案在 `book.toml`。
- **书身份文件三种布局都认**：`<书根>/data/book/book.toml`（标准）、`<书根>/book.toml`
  （扁平）、`<树根>/books/<书标识>/meta/book.toml`（容器）。判定「这里是一本书」只看能否
  读到 `book.toml`，判据在 `lib/_books.py` 一处；三种布局下 `[paths]` 都相对**书根**解析。
- **容器布局：一本书的目录只放它自己的东西**：`books/<书标识>/` 下是 `meta/`、
  `manuscript/`、`baselines/`、`state/`、`srcref/`、`dist/`、`cache/`、`tmp/`；
  `data/config/`、`data/language/`、`data/templates/`、`data/snapshots/`、`data/archive/`
  留在树根由多本书共用（`Config.tree_root` 是这条边界）。`state/`、`cache/`、`tmp/`、
  `dist/`、`srcref/`（README 除外）均不入库；`docs/` 由 `book.toml [paths].docs` 指到树根共享文档树。容器里只有一本
  书时它就是那本，多本时必须 `--book <书标识>` 或 `BOOK_ROOT`，两者都没有时取容器内 `.active` 记录的最近选择（TUI 选书屏与切换书籍会写入，gitignored）——TUI／Web 的书目列表与
  `bookctl new` 都按同一条规则走：列表来自 `candidate_books()`，新建的书落在
  `books/<书标识>/`。
- **配置分四层**：内容组织 `books/<书标识>/meta/book.toml`、基础设施 `data/config/base.json`、
  写作规则 `data/config/style.json`、语言资源 `data/language/zh.json`。合并规则只在
  `technical.md` §3.1 定义；脚本统一通过 `_config` 读取，禁止硬编码。
- **基线与状态归 data**：`books/<书标识>/baselines/` 存放机器维护的已知问题记账，不放人写文档。
- **手稿只在 `books/<书标识>/manuscript/`**：`dist/` 里的合并 Markdown 是生成物，不手改。
- **产物只在 `dist/`**：`*.html`、`*.pdf`、`*.epub`、`*.log` 全部 gitignored，
  由 `make.py build` / `make.py deliver` 重新生成。
- **被分析的源码是外部输入，但归书声明**：书读哪棵源树写在 `books/<书标识>/meta/book.toml [sources]`
  （`src_main`/`pom_root`/`roots[]`/`version`）——换一本书就是换一棵树，这是书的身份而非工具链
  策略；分析口径里的 `languages` 与 `package_prefix` 同样写在 `[sources]`，留在 `base.json [sources]`
  的只有后缀表 `suffixes`，两处按书级覆盖共享合并。书级禁用词表同理，写 `book.toml [toolchain]`。
  源码本身仍在书根之外，仓库里不需要它。
- **工具链只在 `src/python/`**：正式交付脚本；临时脚本不得入库。
- **测试只在 `src/test/`**：`make.py test` 跑全部；`make.py cover` 带覆盖率棘轮。
  共享的 fixture 基类（`Base`、`ScriptTestBase`、`FixtureCase`、`TempFile`）只在 `_cases.py`，
  夹具书与进程内脚本运行器在 `_fixture.py`，`make.py` 各 suite 共用的门禁接缝与成品子进程在
  `_make_cases.py`——各 suite 不再自带副本。
- **管理文档只在 `docs/managements/`**：要求、判定、做法各一份，互不重复；总索引在
  `bookwright/README.md` 的「文档总索引」，本文只管位置。
- **怎么用、怎么写只在 `docs/manuals/`**：每份手册声明自己的「维度」，不引用管理文档；
  配置键的含义也在这边（`how-to-config.md` §1 书籍配置、§2 基础配置、§3 风格配置），管理文档只写"归属哪个文件"。
- **单项迭代的设计与计划只在 `docs/plan/<主题>/`**：一个主题一个目录，里面放
  `design.md`（迭代设计）与 `plan.md`（实施计划），可附 `README.md`。目录名与文件名
  一律用小写连字符的语义名（如 `diagram-upgrade/`），**不得把 `plan-N`、`rf-N` 等编号
  写进目录名或文件名**——编号属于 `docs/managements/plan.md` 的计划项与
  `review-findings.md` 的问题项，是追踪键，不是文件名。两条入口都适用：`plan.md` 新开
  一项需要详设时放这里，`review-findings.md` 里某项需要专文时也放这里。
  `doc_drift.py` 的 `PLANNAME` 检查搂住这条规则（目录必须含 `plan.md`、只允许
  `design.md`/`plan.md`/`README.md`、不得含编号）。

## 3.1 两份稿子副本的分界

仓库里有两处按日期存手稿的地方，形态相似、职责不同，不得互相代替：

| | `data/archive/<书>/<日期>/` | `data/snapshots/<书 slug>/<日期>-<标签>/` |
| --- | --- | --- |
| 谁写 | `make.py build` / `deliver` 自动写入 | 人手动 `snapshot.py import` |
| 存什么 | 本书手稿 **+ `dist/` 里的产物** | 只存手稿 |
| 存多久 | 滚动，默认保留 45 天（`base.json [archive] retention_days`） | 永久，人工删除 |
| 入不入库 | gitignored | 入库，作为可引用的证据 |
| 谁读它 | 不读，纯回滚用 | `content_volume --from-snapshot` 取来当体量基线；`snapshot.py verify` 校哈希 |
| 门禁 | `_config.excluded_dirs()` 排除，不当正文扫 | 同左 |

用法边界：

- `archive` 只管“刚才那一版还能拿回来”。它会被窗口自动删掉，所以**不能当长期对照点**。
- 真正要被基线引用的版本，用
  `python bookwright/src/python/manuscript/snapshot.py import data/archive/<书>/<日期>/manuscript <标签>`
  固化进 `snapshots/`。`import` 同时接受 zip 与目录，目录来源不必重新打包（manifest 用内容摘要代替 zip 哈希）。
- 快照只读：`verify` 只比对哈希不改文件；过期快照由人删除，没有自动清理。
- 两种快照：`import` 存手稿（后续构建的来源），`import-artifacts` 存**成品**（HTML/Markdown/EPUB/PDF）。
  只剩成品、手稿已丢的版本也能留下对照：成品只按哈希校验，不解码文本，`kind: "artifacts"` 标明其身份。

## 4. 常用入口

入口清单只有两份：使用者看 [`bookwright/README.md`](../../README.md) 的「快速开始」与「文档总索引」，
验证命令看 [`testplan.md`](testplan.md) §1。本文不重复命令。

## 5. 不入库的临时产物

临时修复脚本、压缩包、`__pycache__`、过程性产物一律不入库：正式脚本只进
`src/python/`。**临时产物按归属分两处**——工具链/树级的一次性脚本与会话临时文件进
`data/tmp/`（`bookwright/data/tmp/`），书籍专属的临时对照、构建中间值、生成备份等进
`books/<书标识>/tmp/`；两处都已 gitignore，不混放。

`books/<书标识>/tmp/` 与 `books/<书标识>/cache/` 是两种不同的承诺，不要混放：

| 目录 | 承诺 | 放什么 |
| --- | --- | --- |
| `books/<书标识>/tmp/` | 随时可被清空 | 书籍专属一次性脚本/临时对照、本次构建给合并稿的中间值（`build/`）、字体焊接缓存与按路径单条的页文本缓存（`weld/`、`pdf-pages/`）、`generated-backup/`、`epubcheck/` |
| `books/<书标识>/cache/` | 可重建但有重建成本 | 字体索引（扫描全机字体）、HTML 分片缓存 |

两者都由 `_config.excluded_dirs()` 排除、都在 `.gitignore` 里；`cache` 不可写时自动退回 `tmp`，
只读检出也能构建。树级的 `data/tmp/` 同样 gitignored 并被 `excluded_dirs()` 排除，留给工具链自己的会话产物。
测试运行时生产树由 `BOOK_TEST_GUARD` 拒写（本进程与 Python 子进程的 audit hook），书内派生目录与门禁日志
经 `BOOK_TEST_REDIRECT` 重定向到会话镜像；测试日志、产物与临时文件不落入生产目录。

历史手稿不进 `books/<书标识>/manuscript/`：用 `src/python/manuscript/snapshot.py` 导入到
`data/snapshots/<书 slug>/<日期>-<标签>/`。每份快照的 `manifest.json` 自带身份段（书 slug 与版本、
源树根与源版本、工具版本、配置指纹、语种）与逐文件 bytes/lines/hash，体积下限直接读它：
`content_volume.py --from-snapshot <标签>`。`snapshot.py list` 一行给出「名称／书／源版本／工具／配置／文件／字节」，
`snapshot.py diff A B` 跨书或跨源默认拒绝（`--cross` 才比，并声明不是退化）。快照只读，门禁不扫描它。
