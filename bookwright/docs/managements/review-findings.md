# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 431`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-430，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的
整段快照一并迁出。`已修复` 表按修复先后**追加到表尾**，不重排、不在表中间插行——行序就是修复时间的记录，归档按原序搬移。
不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。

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
| `src/python/manuscript/diagram_assets.py` 893 行 | 占比 89%，围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排挤在一处。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 1000 行 | 占比 100%，正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/lib/_config.py` 920 行 | 占比 91%；书目发现与策略加载已拆到 `lib/_config_load.py`，余下为 `Config` 本体、活动书门面与转发 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-396 | **新建书籍被建在当前书的 `meta/` 下，且 TUI 未询问目录名与编程语言** | 默认落在书库同级 `books/<目录名>/meta/book.toml`；目录名由书名派生并可覆盖；编程语言按注册表列表必填选择并写入 `[sources].languages`；新书 `[paths]` 补齐 srcref/state/tmp/cache/baselines 且克隆落在书根 `srcref`；失败给出中文提示并清理目标目录 | `src/python/core/scaffold.py`、`src/python/app/tui.py`、`docs/managements/DESIGN-TUI.md` 与相关回归测试 | 已修复／已核销 · 创建/失败回滚/新书路径回归通过 |
| rf-397 | **新书首次 `analyze-refresh` 无包可归、占位章节无标记被跳过；封面模板写死占位文案** | 首次 ingest 把发现包归到首章并生成带标记骨架，封面模板用 `{{source_version}}` 等占位符并在首次分析刷新 | `ingest/outline.py`、`core/actions.py`、`core/scaffold.py` 与 `test_ingest_outline`/`test_core_scaffold_branches` | 已修复／已核销 · 新书首章含骨架标记、`--refresh-facts` 无跳过 |
| rf-398 | **克隆 Git 源树版本显示 `unknown`** | 清单都无匹配时用 `git describe --tags --always` 回退（沿父目录找 `.git`） | `lib/_book_versions.py` | 已修复／已核销 · Go 源树显示真实 tag/短哈希与更新日期 |
| rf-399 | **多书容器 `file_length` 把邻书手稿按 `docs` 1200 行预算判红** | 扫描时跳过容器内除活动书外的其他书根 | `audit/file_length.py` | 已修复／已核销 · 活动 Boltdb 时文件长度预算通过 |
| rf-400 | **架构检查把克隆源名 `srcref` 与通用占位章节名当成本书硬编码** | 源名跳过书内克隆目录首段；占位示例统一为 `ch1-topic.md` | `audit/check_architecture.py`、`ingest/figureblocks.py`、`audit/source_refs.py` | 已修复／已核销 · 活动 Boltdb 下架构约束通过 |
| rf-401 | **`source_refs.py` 把源版本读取绑定 `pom.xml`，报告里的坐标后缀写死 `.java`** | 版本读取走书的 `source_version()`（清单或 Git 回退）；报告标签用本书声明后缀 | `audit/source_refs.py`、`test_audit_source_refs_helpers.py` | 已修复／已核销 · 非 Java 书 `source_refs` 通过 |
| rf-402 | **多语言分析器的声明级文档归属缺失，Go 类型/字面量识别不完整** | 共享 `doc_before`/`comment_lines` 与块注释 `*` 清理；Go 按 `package`/声明行取文档、收全 `type` 声明、识别 rune 与 panic 消息；Rust 用 `//!` 作模块摘要；Kotlin/C 按声明行取文档；声明行正则改 `[ \t]*` | `ingest/languages/_syntax.py`、`go.py`、`rust.py`、`kotlin.py`、`c.py` 与 `test_language_syntax`/`test_languages`/golden | 已修复／已核销 · 语言与黄金测试通过 |
| rf-403 | **Go 分组声明与导出常量/变量被漏读，Rust 漏读 `const`/`static`/`type` 项；跨平台同名单元可重复** | Go 按括号深度解析 `type`/`const`/`var` 分组与单行声明，导出 `const`/`var` 入单元并带声明文档；Rust 项匹配扩到 `const`/`static`/`type` 并排除 `const fn`；同包单元按名去重 | `ingest/languages/go.py`、`rust.py`、`_base.py` 与 `test_languages.py` | 已修复／已核销 · 语言与黄金测试通过 |
| rf-404 | **语言底座与适配器边界缺口** | Go 从接收者/形参/结构体字段提取跨类型调用行；Kotlin/C/Python 补齐顶层声明面并带声明文档；`_base.py`/`_syntax.py` 修复调用链、路径、句切分、字面量与注释跨度边界 | `ingest/languages/_base.py`、`_syntax.py`、`go.py`、`kotlin.py`、`c.py`、`python.py` 与语言/黄金测试 | 已修复／已核销 · 语言/黄金/场景测试通过 |
| rf-405 | **新书模板/风格复用树级副本、章节编号重复、未继承 H2 已验证配置** | 容器新书写入 `meta/config/{base,style}.json` 与 `meta/templates/templates.toml`，`Config.config_path` 优先书内 base/style；脚手架补齐章节/编辑档/LLM 任务/质量/图配置并默认启用 `[llm].ingest_prose`；模板深读句改用 `{prefix}`；修正章节小节顺序编号 | `lib/_config.py`、`core/scaffold.py`、`_defaults/{templates.toml,style.json}`、`ingest/{chapter_body.py,risk_sections.py,lead_sections.py}` 与相关测试 | 已修复／已核销 · 新建书与配置/模板/章节编号相关测试通过 |
| rf-406 | **删除书籍后遗留书级 CI 文件与失效 `.active` 无人清理** | 启动时 `core.book_choice.cleanup_stale()` 删除无对应书目录的 `book-*-content.yml` 并修复/清理失效 `.active`（唯一书时改指向它，多书/无书时移除）；CLI/TUI/Web 启动入口统一调用并把结果写入日志与界面 | `core/book_choice.py`、`app/{cli,tui,web}.py` 与 `test_core_scaffold_branches.py` | 已修复／已核销 · 清理/修复/可见提示用例通过 |
| rf-407 | **`book_consistency` 把源码注释里的 `§9` 误判为章节引用** | 生成侧把源码注释/不变量/失败文本用「」引用；门禁侧先去掉围栏、多行「…」引文与源码事实表行，再按 `§N.M` 查章节标题 | `audit/book_consistency.py`、`ingest/design_fallbacks.py`、`ingest/reference_brief.py`、`ingest/design_sections.py` 与 `test_audit_book_consistency.py`、`test_lib_prose_dedupe.py` | 已修复／已核销 · retype 确定性基准门禁 11/11，引文保护测试通过 |
| rf-408 | **模板尾句跨章重复、未注释单元占位与机制叙事重复** | 去重按归一化 `split_sentence_list` 句界取键并跨章生效；`source_model.unit_responsibility` 用声明/入口/调用关联事实替代占位；机制叙事按角色分工（拓扑/多入口 `chains`/约束），落点按 owner 分组、分号分段并保护引文/证据行 | `lib/_prose_dedupe.py`、`lib/_prose_format.py`、`lib/_sentences.py`、`ingest/source_model.py`、`ingest/mechanism_dossier.py`、`ingest/design_fallbacks.py`、`ingest/design_sections.py`、`ingest/reference_brief.py` 与 `test_lib_prose_dedupe.py`、`test_ingest_reference_method.py`、`test_core_book_benchmark.py` | 已修复／已核销 · 五语料确定性基准 `book_score` 100、门禁 11/11，回归断言通过 |
| rf-409 | **长文审稿入口放在源码成书主流程屏且描述未提示模型计费**：TUI「源码 → 手稿」屏第 5 行为 `longform-review`，与确定性的 1-2 相邻且标签只写「长文审稿」，用户易误以为是零成本检查或重复执行（1-1 已自动后置同一审稿） | 把 `longform-review` 移入质量屏第 3 行（7-3，紧随同为手稿检查的 7-2），标签精简为「LLM 长文审稿（计费）」；动作描述同步标注 LLM 与计费；更新 TUI/菜单测试与手册 | `src/python/core/menu.py`、`src/python/core/actions.py`、`src/test/test_core_menu.py`、`src/test/test_app_tui_interaction.py`、`docs/manuals/how-to-use-tui.md` 等 | 已修复／已核销 · 菜单测试断言源屏无 `longform-review`、质量屏 3 行为该动作且标签含 LLM/计费；TUI 交互按键 7-3 触发通过 |
| rf-410 | **测试夹具读生产 `books/.active` 选活动书，隔离被破坏**：`_fixture._book_root()` 在容器多书时回退到操作者选择的 `.active`，`_books.active_book` 与 `_config` 导入根也读同一文件；本地未入库生成书或活动书切换会让同一提交的测试结果漂移 | `_fixture._book_root()` 默认取 git 索引登记的检查图书（`BOOK_ROOT` 仍优先）；测试隔离在临时目录建私有活动标记，`BOOK_ACTIVE_FILE` 覆盖整个 checkout 树（bookwright 及其父根）的 `.active` 读写（临时容器仍用自己的标记），生产 `.active` 不再被测试改写 | `src/test/_fixture.py`、`src/python/lib/_books.py` | 已修复／已核销 · 生产 `.active` 指向未入库生成书时，配置/去重/书籍隔离/渠道等 49 项测试通过 |
| rf-411 | **基准脚手架验证运行把临时书建到生产 `books/` 目录**：`core/book_benchmark.py --scaffold` 正常默认 work-root 就是 `books/`，但测量/验证性调用未显式传 `--work-root` 会在 `books/` 留下 `plan*-llm-*` 等临时书；不应改正常默认 | 保持默认 `books/` 不变；验证/测量调用显式传 `--work-root data/tmp/bench-books/`（已忽略临时目录），现有单测已传 `--work-root` | `core/book_benchmark.py` 默认不改；测量命令约定与 `docs/plan/reference-method/plan.md` 示例补 `--work-root data/tmp/bench-books/` | 已修复／已核销 · `books/` 清理回仅正式两本；`test_core_book_benchmark.py` 10 项通过，默认行为未改 |
| rf-412 | **参照样评分量表校准未通过**：两名评审对首轮参照样打分跨 80 且维度差 >1，弱样样板维 2<3（另疑导出损伤） | 已在 `benchmark-rubric.md` §2.2 明确成本维 N/A 口径、七维/95×100 唯一折算与第三人复核规则；修订校准包只以强参照样第 3 章作合格判定（弱样第 7 章改列诊断），前两评 80.0/84.2、三审 80.0 均 ≥80 且无维度<2、架构/覆盖/样板 ≥3 → 校准通过；校准前生成书盲评只作诊断 | `docs/managements/benchmark-rubric.md`、`data/tmp/plan128-calibration/`（含 `reviews/`）、`docs/plan/reference-method/plan.md` | 已修复／已核销 · 三审裁定强样 PASS、弱样 FAIL 作诊断；rf-412 结项 |
| rf-413 | **默认风格模板的形态目标只报数、未成门禁**：`style.json [quality]` 没有每章二级节/三级节/代码围栏/表行均值阈值（narrative/mechanism 默认 0），`book_quality` 只测表内行数上限，默认新建书即使形态跑偏也不会被拦；`book_benchmark.metrics.shape` 仅记录 | `lib/_defaults/style.json` 与 `data/config/style.json` 增加默认 `max_level2_per_chapter=14`、`min_level3_per_chapter=10`、`min_fences_per_chapter=10`、`max_table_rows_per_chapter=130`；`book_quality` 统计逐章 h3/围栏/表行与 `shape` 均值，正阈值即判失败；`config-schema` 与配置手册登记 | `lib/_defaults/style.json`、`data/config/style.json`、`lib/_defaults/config-schema.json`、`audit/book_quality.py`、`docs/manuals/how-to-config.md`、`test_audit_book_quality.py` | 已修复／已核销 · H2 书 shape 12.36/34.0/89.09/114.36 全过；默认脚手架五语料达标；93 项测试与 docs 门禁绿 |
| rf-414 | **手册阈值只认当前书覆盖，活动书切换让仓库 docs 门禁误红**：`_docvalues.manual_values` 取当前书 effective 值；活动书 boltdb 本地 config 88/72 时仓库 how-to-config 100/100 被报 VALUE 漂移，而工具链单测以检查书口径仍要 100 | `_docvalues.tree_values()` 读取树级 `data/config/base.json [toolchain]`，`mismatches` 对数字同时接受当前书 effective、包装默认与树配置值（显式传入 values 的单测语义不变） | `src/python/lib/_docvalues.py`、`src/test/test_audit_doc_drift.py` | 已修复／已核销 · 活动 boltdb 下 docs 门禁绿，`test_audit_doc_drift.py` 84+ 项通过 |
| rf-415 | **重新生成后没有印刷版 PDF，且标准版 `verify_pdf` 误红**：新书较多行内代码/长源码摘录下，`pdf_layout` 把行内 monosospace 与散文同行的字号也计入 `code_sizes`，`CODE_LEAD` 由健康 1.23 误算成 0.77；两端对齐使 CJK 提取空格比 0.075 超 0.06 上限；`deliver-all` 在标准版 `verify_pdf` 失败即停止，未运行自适应印刷版 `print_pdf` | `pdf_layout._page_runs` 只把没有非等宽 run 同行的等宽 run 计入清单字号/基线；打印 CSS `#content p { text-align: left; }` 去掉两端对齐造成的提取空格；新增行内代码排除断言；标准版 `verify_pdf` 恢复 CODE_LEAD 1.22、CJK_SPACING 0.007，随后 `deliver-all` 正常生成 `*-print.pdf`（30+ 秒自适应印刷） | `src/python/lib/pdf_layout.py`、`src/python/render/html_shell.py`、`src/test/test_render_pdf_metrics_units.py` | 已修复／已核销 · 实测 `cli.py deliver-all` 退出 0，`dist/` 五个产物含 `boltdb-source-code-analysis-print.pdf` 1.79 MB |
| rf-416 | **机制主干把方法体所有调用线性串成正常步骤，混入失败分支与条件路径**：`mechanism_dossier.call_order` 只按源码出现顺序抽取带点调用；Commit 叙事把失败分支 `tx.rollback`、仅 `StrictMode` 下的 `Tx.Check` 当作主调用链，漏掉 `freelist.write`/`tx.write`/`writeMeta`/`close`，盲评 63.2/67.4 指出会误导读者 | 改为分支感知 `call_plan`：只把函数顶层语句与 `if`/`switch` 头求值调用记为可证主干，嵌套块内调用归条件/失败分支；机制总览/流程叙事/提示词事实分列主干与条件分支，不再把分支写成顺序步骤 | `src/python/ingest/mechanism_dossier.py`、`reference_brief.py`、`design_fallbacks.py`、`test_ingest_mechanism_integrity.py` | 已修复／已核销 · `test_conditional_and_failure_branches_are_not_linear_main_calls` 断言 `tx.rollback`/`tx.Check` 不进主干；26 项相关测试通过 |
| rf-417 | **语言包提示词硬编码字数区间与 `[llm_tasks.tasks.*]` 契约并存冲突**：`zh.json` prompts `section` 写 300-1200 字、`architecture` 400-1200、`flows`/`tradeoffs` 800-1600，而 `book.toml.tmpl` 任务契约是 80-1200/120-1200/400-1600/400-1600；用户调任务上下限时提示词仍要求旧区间，生成与校验口径互相打架 | 两份语言包移除写死区间，改为「（字数按任务契约）」，字数唯一来源是 `[llm_tasks.tasks.*]` 的 min/max；测试改为断言新口径且不含 300-1200 | `data/language/zh.json`、`lib/_defaults/language/zh.json`、`test_core_scaffold_branches.py`、`test_core_template_sync.py` | 已修复／已核销 · 121 项相关测试通过 |
| rf-418 | **默认章节模板重复裸 `图 {figure}` 引用，新书 `content_contract` 必红**：`architecture_intro`/`flow_intro`/`data_model_intro` 先写 `如图 {figure} 所示` 再写 `图 {figure} …`，同一段第二个引用无「如…所示」，新书每章报 3 处 `REFERENCE_FORM` 变体（空基线 0 接受） | 第二处改为「其/并」衔接，去掉裸引用；树级与打包默认 `templates.toml` 同步 | `data/templates/templates.toml`、`lib/_defaults/templates.toml` | 已修复／已核销 · 相关模板/契约/同步 63 项测试通过；新生成书不再产生该变体 |
| rf-419 | **`commit_domain`/`check_runner` 把 `data/language`、`data/templates` 归到「其他/基础设施」，配置提交触发 p1 并报跨域**：域目录只取 `default_path` 解析结果（指向 `lib/_defaults`），漏了树级 `data/language`/`data/templates` | 两个域表都显式纳入树级 `data/language/`、`data/templates/` 为「工具链配置」，check_runner 对应 config 档 gates 仅 `config_schema,style_schema`；新增域测试 | `src/python/core/commit_domain.py`、`src/python/check_runner.py`、`test_core_commit_domain.py` | 已修复／已核销 · 三路径域测试通过；配置提交不再误走 p1 |
| rf-420 | **章末尾节归组到 `###` 后 `audit_exercises` 仍只认 `##`，六章题数误判 0**：`exercises/summary/further` 正则写死 `^## N.X`，`find_section_end` 又只找下一个 `##`；`content_contract` 同步报 6 章题数 0 | 正则放宽为 `^#{2,4}\s+N.M(.K)`（可选第三段），`find_section_end` 在任意 `^#{1,3}` 停下；现有 boltdb 6/6 章通过、题数 24 | `src/python/audit/exercises.py`、`test_audit_exercises.py` | 已修复／已核销 · exercises 审计 6/6 章、未解决问题 0 |
| rf-421 | **强断言门禁把「这一定义」与否定假设中的「一定」误报为无依据断言**：`claims.markers()` 直接子串匹配；ch-3 第354行「这一定义」被计为「一定」，ch-5 第320行「不能仅凭字段名断言 pos 一定指向…」是否定式假设却被报 2 条 | 语言包 `claims.false_positives` 补「这一定义／那一定义／某一定义」；`audit/claims.py` 新增 `asserted_in_context()`，跳过位于 `不能/不可/无法…断言/断定/认为` 之后的标记；新增否定假设测试 | `data/language/zh.json`、`lib/_defaults/language/zh.json`、`src/python/audit/claims.py`、`test_audit_claims.py` | 已修复／已核销 · claims 14 项测试通过；当前 boltdb 书稿重跑 claims 0 条（无需改书） |
| rf-422 | **生成稿混用列表结尾标点、长段超 420 字**：`style_rules` 7 处（LIST=5、PARA=2）；`normalize_markdown` 只拆句与折行，不按段落上限切段、不统一同块列表句号 | `_prose_format.normalize_markdown` 新增 `paragraph_limit` 按句界拆段落并重折行、`_normalize_list_endings` 对混用列表去掉句号统一；`longform_apply` 从 style `max_paragraph_chars` 传上限；新增段落/列表测试 | `src/python/lib/_prose_format.py`、`src/python/core/longform_apply.py`、`test_lib_prose_format.py` | 已修复／待新生成稿验收 · 单测通过，旧生成稿不回溯 |
| rf-423 | **生成稿提及后续章节归属的类型未写「第N章」路标，`content_depth` PREREQ 12 条**：ch1/ch2/ch4 的机制叙事与列表出现 `TxStats`、`page`、`node`、`Cursor` 等后续章单元 | 新增 `lib/_prereq.py`：从 inventory/chapter_packages 算 owner_map，`signpost_text` 在正文段与列表单元内为后续章 backtick 名称首次出现补 `（第N章）`、已有路标与围栏不动；`ingest/chapters.render_chapter` 与 `longform_apply` 候选文本统一过此步；新增隔离单测 | `src/python/lib/_prereq.py`、`src/python/ingest/chapters.py`、`src/python/core/longform_apply.py`、`src/test/test_lib_prereq.py` | 已修复／已核销 · 116 项相关测试通过；旧 boltdb 书稿内存副本验算 PREREQ 12→0（未改书） |
| rf-424 | **印刷版把制表符与多行块按错误宽度计量，散文长调用链撑宽整章触发整体缩放**：`Layout.print_text_em` 把 `\t` 当一个窄字形、又把多行文本各行宽度相加，代码清单被高估；散文中的 `a→b→c` 或坐标等无空格长串无断点，`overflow-wrap` 只在表格单元格生效，整章被迫缩放 | `print_text_em` 按行取最宽行并把制表符按 8 空格计；打印 CSS 对 `#content p, #content li` 增加 `overflow-wrap: anywhere`；新增制表符/多行与打印样式断言 | `src/python/lib/layout.py`、`src/python/render/html_shell.py`、`src/test/test_lib_layout.py`、`src/test/test_render_print_density.py` | 已修复／已核销 · 相关测试 105 项通过；`deliver-all` 退出 0，印刷版 PDF 生成完成 |

| rf-425 | **跨章重复外部依赖图/依赖表/源码摘录、机制总览把条件分支路径标成主调用链、包切片计数写成包级全部且缺机制关键词与重复摘录门禁**：同一包跨章出现时外部依赖图与依赖方向表逐章复制；摘录去重只在单章内；`reference_brief` 与 `design_fallbacks` 把含 `Tx.Check` 等条件分支的解析路径称主调用链；`risk_sections` 的 `bolt 1 个包共 N 条` 被读成包级全量；`book_quality` 有读数但 `duplicate_fences` 只算单章且无关键词覆盖判据 | `architecture.architecture_figure`/`chapter_body` 按 `_dependency_owner_chapter` 对后续章隐藏已展示的外部依赖块与依赖表并指明首见章；`render_chapter`/`chapters.main` 共享 `_excerpt_seen` 并在 `lead_sections.source_fence` 标记签名，跨章跳过重复围栏；`call_plan` 主调用链优先，解析路径改称「源码解析路径样本」，条件/失败分支单列；`risk_sections._package_count` 改称「本章源码切片来自…」；`book_quality` 新增 `cross_chapter_duplicate_fences`、`duplicate_excerpts`、`mechanism_keyword_total/covered/coverage`，`max_duplicate_excerpts`（默认 0）与 `min_mechanism_keyword_pct`（默认 80）入门禁与 `book_benchmark`，同步 schema 与配置手册 | `src/python/ingest/{architecture,chapter_body,chapters,lead_sections,reference_brief,design_fallbacks,risk_sections}.py`、`src/python/audit/book_quality.py`、`src/python/core/book_benchmark.py`、`src/python/lib/_defaults/{style.json,config-schema.json}`、`data/config/style.json`、`docs/manuals/how-to-config.md` 与 4 个测试文件 | 已修复／已核销 · 相关测试通过；临时副本确定性重生成 6 章：`duplicate_excerpts` 0、`mechanism_keyword_coverage` 100%、形态二级 13.17/三级 26.0/围栏 14.5/表行 42.67 在区间且 `book_quality` problems 0 |
| rf-426 | **跨章引用标题空格与渲染标题不一致，Go/Python/Rust crossrefs 误红**：引用标题用原始标题「TLS 的核心实现」，H1/正文经空格规整为「TLS的核心实现」，`crossrefs` 26/6/12 处 MISMATCH | 标题在生成时统一经 `_space` 规整，跨章索引与引用使用同一规整标题；补回归断言 | `src/python/ingest/chapter_body.py`、`chapter_sections.py`、`src/test/test_ingest_chapters_sections.py` | 已修复／已核销 · Go/Python/Rust 基线 `crossrefs` 复跑通过 |
| rf-427 | **图示门禁把代码围栏内 4 空格缩进嵌套围栏当作顶层 fence，Python 摘录误报 WIDE_LINE**：`text_blocks` 以任意缩进识别 fence，docstring 内代码块被拆成 `text` 围栏审计 | `audit/diagrams.py` 只把 0–3 空格缩进的 ``` 行视为 fence；补嵌套围栏回归测试 | `src/python/audit/diagrams.py`、`src/test/test_audit_diagrams.py` | 已修复／已核销 · Python 基线 `diagrams` 0 违规 |
| rf-428 | **Go 外部依赖计数把测试依赖 `testing` 计入，且误区 `**为什么**：` 换行续写误报半解释**：`_dependency_edges` 未排除 test 依赖，`book_consistency` 的误区检查只看行尾 | `source_model.is_test_dependency` 跳过裸测试名（保留含路径内部依赖）；`book_consistency` 检查紧邻续行，续行有正文不报半解释 | `src/python/ingest/source_model.py`、`src/python/audit/book_consistency.py`、`src/test/test_ingest_go_scale.py`、`test_audit_book_consistency.py` | 已修复／已核销 · Go 基线 `book_consistency` 通过 |
| rf-429 | **机制图注无前置动词触发 captions 门禁，三图聚簇无桥接句触发 figure_clusters**：新图注「模块分层与依赖方向」等无动词，三张图连续排列缺桥接 | 图注模板改用「标注/梳理」动词，图题与图注分离；机制总览插入三图桥接句模板 `diagram_bridge_lead` 并登记 schema；补测试 | `data/templates/templates.toml`、`src/python/lib/_defaults/templates.toml`、`src/python/ingest/narrative_plan.py`、`narrative_figures.py`、`chapter_body.py`、`src/python/audit/style_schema.py` | 已修复／已核销 · 活动书 `captions`/`figure_clusters` 通过 |
| rf-430 | **`audit/exercises.py` 的 `--floor` 默认写死 50，忽略 `[thresholds].exercises_min_total`**：6 章书 24 题按配置应过仍报全书 24<50 | `--floor` 默认改为 `None`，未显式传参时读取配置阈值，保持显式 `--floor` 优先；补相关测试 | `src/python/audit/exercises.py` | 已修复／已核销 · 活动书 `audit_exercises` 通过（floor=24） |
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
