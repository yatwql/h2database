# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 407`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-406，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的
整段快照一并迁出。`已修复` 表按修复先后**追加到表尾**，不重排、不在表中间插行——行序就是修复时间的记录，归档按原序搬移。
不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。
`进行中` 有义务：状态栏各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档。

待处理 0 项（H2 0 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H3 — 持续监控：兼容残留

> 空表 = 没有兼容残留。判据与口径只在 `technical.md` §3.1：**旧产物能让当前行为不正确**才算，
> 「旧文件还能读」不算。复查时按旧配置项／配置文件／数据文件／数据结构／缓存结构／内部 API 逐类比对。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记贴预算、需要预留拆分方向的存量文件：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/manuscript/diagram_assets.py` 893 行 | 占比 80%，三类动作挤在一处：围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 780 行 | 占比 78%，正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/lib/_config.py` 906 行 | 占比 89%；已把书目发现与策略加载拆到 `lib/_config_load.py`，余下为 `Config` 本体、活动书门面与转发 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-396 | **新建书籍被建在当前书的 `meta/` 下，且 TUI 未询问目录名与编程语言**：`create_book` 默认 base 取 `book_dir()` 而非书库 `library_dir()`，容器布局 `rel_paths` 仍写 `book/`；TUI 只问书名与源码，编程语言无从选择，失败时还会在原书 `meta/` 留下嵌套目录 | 默认落在书库同级 `books/<目录名>/meta/book.toml`；目录名默认由书名派生并可覆盖；编程语言按注册表列表必填选择（编号或名称）并写入 `[sources].languages`；更新容器布局与文档 | `src/python/core/scaffold.py`、`src/python/app/tui.py`、`docs/managements/DESIGN-TUI.md` 与相关回归测试 | 已修复 · `create_book`/`rel_paths`/`new_book` 已改；失败输入给出中文可读提示并清理目标目录；新书 `[paths]` 补齐 srcref、state、tmp、cache、baselines 且克隆落在书根 `srcref`；180 项相关测试与门禁通过（`b4`、`110a95df40` 推送） |

| rf-397 | **新书首次 `analyze-refresh` 无包可归、占位章节无标记被跳过；封面模板写死占位文案**：`outline` 映射为空时章节 0 包，`chapters --refresh-facts` 无标记跳过，封面未用占位符导致 `versions` 判未就绪 | 首次 ingest 把发现包归到首章并生成带标记骨架，封面模板改 `{{source_version}}` 等占位符并在首次分析刷新 | `ingest/outline.py`、`core/actions.py`、`core/scaffold.py` 与 `test_ingest_outline`/`test_core_scaffold_branches` | 已修复／已核销 · Boltdb `ch1-overview.md` 428 行 12 标记、`--refresh-facts` 0 跳过（`f166646bf8`、`1b661e07fe`） |
| rf-398 | **克隆 Git 源树版本显示 `unknown`**：`source_version` 只查 Maven/PyPI/Cargo 清单，Go 等仓库无版本可读 | 清单都无匹配时用 `git describe --tags --always` 回退（沿父目录找 `.git`） | `lib/_book_versions.py` | 已修复／已核销 · Boltdb 显示 `fd01fc7`、更新 `2026-12-17`（`f166646bf8`） |
| rf-399 | **多书容器 `file_length` 把邻书手稿按 `docs` 1200 行预算判红**：全局扫描 `**/*.md` 未排除其他书根 | 扫描时跳过容器内除活动书外的其他书根 | `audit/file_length.py` | 已修复／已核销 · 活动 Boltdb 时文件长度预算通过（`1b661e07fe`） |
| rf-400 | **架构检查把克隆源名 `srcref` 与通用占位章节名当成本书硬编码**：`source_names` 取路径首段 `srcref`，`ch1-overview.md` 例子被活动书章节名命中 | 源名跳过书内克隆目录首段；占位示例统一为 `ch1-topic.md` | `audit/check_architecture.py`、`ingest/figureblocks.py`、`audit/source_refs.py` | 已修复／已核销 · 活动 Boltdb 下架构约束通过（`d64ad184ad`） |

| rf-401 | **`source_refs.py` 把源版本读取绑定 `pom.xml`，报告里的坐标后缀写死 `.java`**：非 Java 书缺 `pom_root` 时 `get_project_version()` 抛 `ConfigError`（plan-87 用 Boltdb Go 树暴露），失败/缺失引用提示会显示 `.java:` | 版本读取改走书的 `source_version()`（清单或 Git 回退）；报告标签用本书声明后缀 | `audit/source_refs.py`、`test_audit_source_refs_helpers.py` | 已修复／已核销 · Boltdb 树 `source_refs` 74/74 通过；测试 54 项通过 |
| rf-402 | **多语言分析器的声明级文档归属缺失，Go 类型/字面量识别不完整**：Go/Kotlin/Rust/C 把文件首段注释挂给所有单元（Boltdb `bolt` 包摘要误成 `maxMapSize…`），Rust 模块摘要取首个 `///` 而非 `//!`；Go 漏 `type X uint64`/别名/函数类型，`GO_SPEC` 不识别 rune 字面量致 `'"'` 后 `panic` 被吞、panic 原因取首个双引号内容；缩进正则的 `\s*` 跨行导致声明行号偏移 | 新增共享 `doc_before`/`comment_lines` 与块注释 `*` 清理；Go 按 `package`/声明行取文档、收全 `type` 声明、识别 rune 与 panic 消息；Rust 用 `//!` 作模块摘要；Kotlin/C 按声明行取文档；声明行正则改 `[ \t]*` | `ingest/languages/_syntax.py`、`go.py`、`rust.py`、`kotlin.py`、`c.py` 与 `test_language_syntax`/`test_languages`/golden | 已修复／已核销 · 语言与黄金测试 126 项通过；Boltdb `bolt` 包摘要为真实包文档、49 个单元带各自文档 |
| rf-403 | **Go 分组声明与导出常量/变量被漏读，Rust 漏读 `const`/`static`/`type` 项；跨平台同名单元可重复**：Boltdb `bolt` 包只收录 49 个类型/函数，errors.go 的 `Err*` 与导出常量不在 API 面；多文件同名声明会让 inventory 单元名重复 | Go 按括号深度解析 `type`/`const`/`var` 分组与单行声明，导出 `const`/`var` 入单元并带声明文档；Rust 项匹配扩到 `const`/`static`/`type` 并排除 `const fn`；共享 `analyze` 同包单元按名去重，保留首个 | `ingest/languages/go.py`、`rust.py`、`_base.py` 与 `test_languages.py` | 已修复／已核销 · Boltdb `bolt` 包 73 个单元（28 类型/21 函数/7 常量/17 变量）；语言与黄金测试 132 项通过 |
| rf-404 | **语言底座与适配器边界缺口**：Go 无跨类型调用行导致路径块为空；Kotlin 顶层 `val`/`const val`/`typealias`、C 头文件函数原型、Python 模块级常量未成单元/API；`resolve_paths` 对自调用/环/同名多调用取最早行/声明行匹配处理不足，`coordinate_path` 对根内 `..` 目录误判，`first_sentence` 对 CJK 句号与引号/缩写切分有误，`scan` 在双反斜杠续行、转义换行、嵌套块注释跨行与 `first_quoted` 转义引号上出错 | Go 从接收者/形参/结构体字段可证类型提取跨类型调用行；Kotlin/C/Python 补齐上述声明并带声明文档；`_base.py`/`_syntax.py` 修复调用链、路径、句切分、字面量与注释跨度边界 | `ingest/languages/_base.py`、`_syntax.py`、`go.py`、`kotlin.py`、`c.py`、`python.py` 与 `test_ingest_go_calls.py`、`test_language_extra.py`、`test_language_base_extra.py` | 已修复／已核销 · 语言/黄金/场景测试 161 项通过；Java 夹具与黄金锁未改动且 Java 相关测试 36 项通过 |
| rf-405 | **新书模板/风格复用树级副本、章节编号重复**：容器书把共享模板/风格路径写进 `[paths]`，脚手架写入被现有文件跳过，新书继承 H2 的 `org.h2` 模板、阈值与术语表；生成章节的 `3.5/3.6` 与 `8/9` 标题编号重复；新建书未声明 H2 已验证的 `[sections]/[editing]/[llm_tasks]` 与 LLM 默认 | 容器新书写入 `meta/config/{base,style}.json` 与 `meta/templates/templates.toml`，`Config.config_path` 优先书内 base/style；脚手架补齐章节/编辑档/LLM 任务/质量/图配置并默认启用 `[llm].ingest_prose`；模板深读句改用 `{prefix}`；修正章节小节顺序编号（含知识点/术语/小结） | `lib/_config.py`、`core/scaffold.py`、`_defaults/{templates.toml,style.json}`、`ingest/{chapter_body.py,risk_sections.py,lead_sections.py}` 与相关测试 | 已修复／已核销 · 新建书与配置/模板/章节编号相关测试 219+88 项通过 |
| rf-406 | **删除书籍后遗留书级 CI 文件与失效 `.active` 无人清理**：已删书目录对应的 `book-<slug>-content.yml` 仍在共享路径变更时触发，`.active` 指向不存在目录时启动路径依赖隐式回退 | 启动时在 `core.book_choice.cleanup_stale()` 删除无对应书目录的 `book-*-content.yml` 并修复/清理失效 `.active`（唯一书时改指向它，多书/无书时移除），CLI/TUI/Web 启动入口统一调用并把结果写入日志与界面（CLI stderr、TUI 状态行、Web 页首提示） | `core/book_choice.py`、`app/{cli,tui,web}.py` 与 `test_core_scaffold_branches.py` | 已修复／已核销 · 清理/修复/可见提示用例通过 |

本版本的已修复条目已归档：见 [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md)。

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
- [`archived_review-findings.0.8.md`](../archive/v0.8/archived_review-findings.0.8.md) — 0.8
- [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md) — 0.9
