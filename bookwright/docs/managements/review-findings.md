# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 378`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-377，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的
整段快照一并迁出。不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。
`进行中` 有义务：状态栏各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档。

待处理 0 项（H1–H3 三张表都空）。「登记」一表只留拆分方向，不阻塞。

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
| `src/python/manuscript/diagram_assets.py` 890 行 | 占比 80%，三类动作挤在一处：围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 78%，正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/lib/_config.py` 998 行 | 占比 99%，**余量只有 14 行，不得整文件重排**：一次格式化就能越过上限。版本与最后改动日期在 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变）。拆分方向是「书目发现／配置加载」与「路径与策略」两段；三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入 |

## 已修复

| # | 问题 | 修复方向 | 证据 |
| --- | --- | --- | --- |
| rf-373 | **章节标题里写实现手段没有判据**：`ASCII`／`SVG`／`Mermaid`／`围栏` 是本文的呈现方式，不该出现在章节标题里；ch7 7.5「全链路 ASCII 序列图」与 ch8 8.7「ASCII 优化流程图」已改，下次写标题没人拦 | 补一条标题判据：H2/H3 标题里出现呈现手段词即报告；写作侧规则见 `docs/manuals/how-to-write.md` §3.4 | 已修复／已核销 · `audit/structure.py` 新增 Heading Wording（p0）：`^#{2,3}` 标题里出现 `ascii`／`svg`／`mermaid`／`围栏`／`代码块`（不分大小写，围栏内跳过）即报 `manuscript_rel:line「词」标题`；`流程图`／`示意图` 不在名单。用例 `test_a_title_that_names_the_presentation_method_is_reported` 与 `test_a_title_that_names_what_the_picture_is_about_is_allowed`；`books/*/manuscript` 当前零命中 |
| rf-374 | **分卷缩放探针对没有页的分部报「0 页，没有保留任何页」，读起来像丢页**（初判「印刷版丢了 128 页」已复核不成立） | 把告警措辞改成「该分部不含正文页，无可读变换」并注明它在整册里的位置；可选补一条判据：整册页数必须等于各分卷页数之和 | 已修复／已核销 · `render/pdf_split.py` 的 `UNREAD_NO_SHEETS` 从「没有保留任何页」改成「分部不含正文页」的读数，并补「整册页数 = 各分卷页数之和」的不변量；用例在 `test_render_part_scale_coverage.py`。复核依据：`lib/pdf_pages` 实测交付版 954 页、印刷版 826 页，印刷版 12 章 + 5 附录齐全、字符量多 3.1%（每页 2132 vs 1788），少的是排得密不是丢页 |
| rf-375 | **docs 域从不跑 `requirement_trace`，需求载体断了也绿**：`path_scopes()` 的文档行只列 `doc_drift,doc_archive,plan_coverage,traces,audit_links` 与 `doc_drift,traces,versions,plan_coverage` | 把 `requirement_trace` 加进文档域的门禁清单，并补一条用例钉住「改 `docs/` 至少跑 requirement_trace」 | 已修复／已核销 · `check_runner.path_scopes()` 的 `DOCS_DIR` 行改为 `doc_drift,doc_archive,plan_coverage,requirement_trace,traces,audit_links`；用例在 `test_check_runner_units.py`。`CLAUDE.md`／`README.md`／书籍 `data/` 行有意不动——`requirement_trace` 只读需求表，不适用 |
| rf-376 | **EPUB 与 HTML 里没有任何图片资源**：EPUB 29 条目、0 张图，HTML `<img>` 与 `<svg>` 都是 0——因为 `diagram_form = "ascii"`，358 个 SVG 不进合并稿 | 切 `image` 之前先给 EPUB／HTML 补图片管道与体积预算（EPUB 预算在 `book_quality`），并把这件事写进 `plan-43`／`plan-50` 的前置条 | 已修复／已核销（立项前提一半不成立）· `image` 形态原有三条链路本就通（`merge.apply_diagram_form` 留图片行、`inline_md` 把 SVG 内联成 data URI、`to_epub --resource-path` 打包进 `EPUB/media/` 并声明 OPF）。真正补的两处：`to_epub.py` 对 pandoc 取不到的图硬失败并点名（原来只告警、把指空的路径写进章节还返回 0）；`verify_epub.py` 新增 `PAGE_IMAGES`，逐页读 `<img src>` 要求既在包里又在 manifest 声明。端到端夹具 `test_render_image_form_pipeline.py`，`PageImageTest` 五例；本书配置仍是 `ascii`，未改动 |
| rf-377 | **章级读数有三处偏科**：第 3 章术语首现定义率 76.1%（均值 84.8%）、第 6 章图密度 7.2/千行（均值 15.0）、第 11 章坐标密度 62.1/千行（均值 19.7） | 第 3 章补术语首现定义；第 6 章补图或说明密度口径；第 11 章是导读章，在 `chapter_kpi` 的口径里注明这类章不按同一均值判 | 已修复／已核销（第 6、11 章判为章节性质）· 第 3 章 9 个段落里 16 个术语补「即……」定义，跨章的 `PlanItem`／`StringUtils` 各带「详见第 8／10 章」，`chapter_kpi` 术语首现定义率 76.1% → 100%（67 个术语），`content_depth` 绿。第 6 章图 7.2/千行、第 11 章坐标 62.1/千行 属算法章与导读章的性质，按现状保留、不按均值判 |
| rf-186 | **EPUB 阅读侧判据在本机从未执行**：`deliver` 后没有 `dist/epubcheck.json`，日志里也没有 `[skip]` 行 | 保持「工具可选、缺失不判红」，只把级别写成条件式；本机装上 `java` 与 `EPUBCHECK_JAR`（或 `scripts/bootstrap.sh --with-epubcheck`）后 `deliver` 产出该摘要 | 已核销（决定：环境依赖）· `make.py:265` 把 `epub_check` 归在 `deliver` 组，而 `p1` 不跑 `deliver`，所以日志里没有 `[skip]` 只说明这次没跑到那一步，不是跳过没被记录；`render/epubcheck.py` 缺工具时打印 `[skip] epubcheck 未安装…` 并以 0 退出（工具可选，缺失不判红）。`testplan.md` §2.2 该行级别改成条件式；CI 已装（`.github/workflows/bookwright.yml` 的 slow job），本机仍缺 java 与 jar |
| rf-371 | **归档被写成「发布时整表迁移」，与「开发中随时归档已完成内容」的正常流程相反**：`docs/archive/README.md` 与 `core/docs_archive.py` 的模块说明、`--version` 帮助都是发布口径；更硬的一条是 `--version` 必填——任何 `--topic` 调用都会连带迁走活文档的 `[0.9]` 变更段与「本版本已修复（0.9）」整节，按项迁只能手工 | 帮助与文档改成「已完成内容可随时迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时把剩余整段迁出」；`core/docs_archive.py` 补 topics-only 形状；补用例钉住开发中归档被接受、且 topics-only 不动活台账 | 已修复／已核销 · `core/docs_archive.py` 的 `ArchivePlan.cut_ledgers`／`build_plan(..., cut_ledgers=False)` 是 topics-only 形状：只给 `--topic` 时迁迭代目录并刷新索引，三段台账步骤整段跳过，版本目录取 `current_version()`（`_config.tool_version()` 去 `-dev`，`0.9-dev` → `0.9`）；`--version` 单独仍是整版归档，`--version 0.9 --dry-run` 的动作清单与改前逐字相同。用例 `test_core_docs_archive.DocsArchiveInFlightTest` 六条：`test_archiving_the_in_development_version_is_accepted`（`0.9-dev` → `v0.9`，归档头写 `> 涵盖版本：0.9`，未带版本号的 `## 已修复`／`## 已完成` 节按 `_cut_section()` 迁出）、`test_a_topics_only_run_leaves_the_live_ledgers_alone`（三份台账逐字不变）、`test_a_topics_only_plan_names_only_the_iteration_directory`（dry-run 动作里没有台账步骤）、`test_the_cli_archives_topics_without_a_version`、`test_the_cli_needs_a_version_or_a_topic`、`test_the_current_version_drops_the_development_suffix`；`test_audit_doc_archive.ArchiveGateTest.test_an_unreleased_version_with_a_filed_iteration_is_green` 钉住「未发布版本的归档目录 + 活文档仍写开发段」是绿的 |
| rf-372 | **手册里的阈值是手写的数字，没有判据与配置比对**：`docs/manuals/how-to-config.md` 把 `[toolchain]` 的阈值写成散文里的一个数，真正的取值在 `data/config/base.json`；一次全局的 `0.9`→`0.9-dev` 替换吃掉了两处（`epub_size_ratio` 记成 `0.9-dev5`、`layout_body_min_ratio` 记成 `0.9-dev`，实际是 `0.85` 与 `0.8`），全部门禁仍绿——读者按手册的数字判断「体积不得低于基线的多少」会算错，再错一次也不会有人发现 | 补一条判据：手册阈值表里写出数值的键与配置解析出的值逐键比对，不一致判红并点名两侧；文字里没写数值的键跳过，不要求手册写出每一个默认值 | 已修复／已核销 · `audit/doc_drift.py` 的 `check_manual_values`（kind `VALUE`）比对手册写出的数值与配置，读法与跳过规则在 `lib/_docvalues.py`（`doc_drift` 已 952 行，机器另置一处以免越 1000 行源码预算；不新增 `make.py` 步骤、不改门禁级别）：值写在表格的值列（整格只有代码字体数字，与键列按位置配对）或 `（默认 N）` 括号里，其余数字一律跳过（不带数值、公式操作数、带单位、区间、约数）；打包缺省与书的生效值各算一侧，手册明写「默认」时允许等于打包缺省。`0.9-dev5`／`0.9-dev` 按前导数字读成 0.9 并与 0.85／0.8 判红。用例 `test_audit_doc_drift.ManualValueTest`（13 条），其中 `test_the_epub_ratio_a_version_sweep_corrupted_is_reported` 断言 `key=epub_size_ratio doc=0.9 config=0.85`、`test_the_layout_ratio_a_version_sweep_corrupted_is_reported` 断言 `key=layout_body_min_ratio doc=0.9 config=0.8`；`test_the_repository_manuals_match_the_configuration` 钉住当前手册无漂移 |
| rf-370 | 覆盖率门禁会自我嵌套：非 `--staged` 时可能真的起第二套整套量测 | 入口拒绝嵌套，用例不依赖检出的 git 状态 | 已修复／已核销 · `check_runner.run()` 在 `COVERAGE_RUN` 已置位时不加 `cover-changed` 步（该变量由 `coverage` 写进它启动的进程；判据须落在这里——放进 `_coverage.coverage()` 会让每一次 `cover --changed` 自己的套件里 14 条量测用例失败）；`test_check_runner_branches.py` 三个类把 `covers_source` 置假，两处各有用例钉住 |
| rf-360 | `pdf_cjk_spacing_max` 与交付版记录值同为 0.042，棘轮在该版失效 | 上限与记录值分开职责 | 已修复／已核销 · 上限 0.06、记录值不动；`verify_pdf` 的 CJK_SPACING 结论与 detail 逐字不变（只改了说明文字） |
| rf-368 | `to_pdf` 套件的三处断言证明的是注入值 | 断言读被写出的产物与引擎实参 | 已修复／已核销 · `FakePage.pdf` 记实参，大纲取自 `PdfReader(...).outline`，三处变异均红 |
| rf-369 | `TJ` 里的 `null` 操作数让交付崩掉 | 文字判据改正向 | 已修复／已核销 · `render/pdf_marker_text._is_text()` 只认 `pikepdf.Object`，`null` 用例钉住 |
| rf-367 | 测试夹具各写一套，同名的 `figures.py` 抢解析 | 共用基类，脚本按目录解析 | 已修复／已核销 · `_fixture.resolve_script/load_module` 加 `sub`；`ManuscriptCase`；`ToPdfCase` 继承 `_cases.Base` |
| rf-366 | 用例经继承被跑三遍 | 抽只有 `setUp` 的基类 | 已修复／已核销 · `RepairCase` 无用例，那 12 条由跑 3 遍降为 1 遍，该套件 48 → 24 条 |
| rf-364 | 覆盖率基线与门禁不是同一档 | 记录与比较同档 | 已修复／已核销 · 172 条按默认档重记，`_coverage._note` 写实际档位，默认 `make.py cover` 退出 0 |
| rf-365 | `TJ` 数组里的标记从未被剥离 | 判据改为正向 | 已修复／已核销 · `_strip_run` 逐项改写，`-120` 与 `-0.5` 各有用例 |
| rf-359 | **114 条显式配置等于出厂默认值**：`data/config/base.json`／`style.json` 把默认值抄了一份（`paths.books`、`sources.suffixes.*`、`toolchain.pdf_max_mb`、`toolchain.ascii_max_cols` 等），默认值一改书仍停在旧值，也看不出哪些覆盖是有意的 | 删掉与默认相同的条目，只留真正不同的；默认可加一条用例钉住「配置里不写等于默认」 | 已核销（决定：维持现状）· `[book].defaults` 不开启，`data/config` 两份文件就是全部真相，134 条与出厂值相同的条目**保留**——实测删掉任一条会让读者读到 `None`。若要改成「不写=用默认」，需要连带三处契约变更：模板合并的 TOML 读取器、`style_schema` 改为校验合并后的策略、`config_schema` 允许「文件里没有、默认里有」。这不是债务清理，未排期。 |
| rf-358 | **图注长度预算有两处定义，其中一处没有读者**：真正生效的是 `style.captions.presets.{strict,normal,loose}.max_chars`（30／35／45，`lib/write_checks.caption_preset()` 读）；`style.prose.sections.caption.max_chars`（30）只被 `audit/style_schema.py` 验形状，没有任何判据读它——改它不会有任何效果，却看起来像权威配置 | 删掉 `prose.sections.caption.max_chars`（或让它成为 presets 的唯一来源并让 presets 读它），schema 只保留一处 | 已修复／已核销 · 删掉 `prose.sections.caption.max_chars`（两份 style.json 与 `style_schema` 的必需键），schema 现在要求 `sections` 恰好是 `body`/`exercise`；图注长度只有 `captions.presets.*.max_chars` 一处。 |
| rf-363 | **工具链的存量技术债务**：`src/python` 里 14 处 `except …: pass` 无理由、`audit/compare.report` 单函数 165 行、88 处 `noqa` 未复核；另有 58 个函数达到或超过 60 行的提醒线 | ①静默 except 各补一行理由；②按段拆 `report`；③复核 `noqa` | 已修复／已核销（部分）· ①14 处全部有理由（10 处补注释，4 处原有行内注释）；②`report` 拆成 7 个段构造器（`_scale_section`／`_verifiability_section`／`_density_section`／`_shape_section`／`_chapter_section`／`_reading_notes`／`_table`），对同一份快照重跑，报告正文**逐字一致**（只差生成日期）；③`noqa` 复核结论：**88 条全部有效**——`ruff --select RUF100` 报的 35 条「未使用」是假象（`--select` 会顶掉项目配置，使除 RUF100 外的规则失效），照它删会连带删掉 `E402` 这类真需要的抑制，故一条未删。仍留：56 个 >60 行的函数（提醒线，未越 1000 行上限）。 |
| rf-362 | **（书籍侧配置，不属工具链债务）`book.toml [chapters].files` 漏了 ch8**：`files` 列 13 个文件但没有 `ch8-query-optimizer.md`，而 `[chapters.numbering]`、`[chapters.packages]`、`titles` 都有它；构建走过另一条读取路径（`all_manuscript_files()`）所以成书里有第 8 章，`versions` 却按 `files` 读 H1，判「配置 1…12 与手稿 1…7,9…12 不一致」 | 把 ch8 补进 `files` | 已修复／已核销 · `files` 补入 `ch8-query-optimizer.md`（ch7 之后），`versions` 转绿；同一件事说明「哪些章」有两个读者，`files` 与 `all_manuscript_files()` 应同源，已在此记一笔。 |
| rf-361 | **书籍配置的三处重复定义**：① 重复句比有两套阈值——`style [quality].max_duplicate_ratio`（`book_quality` 判红）与 `[prose].dup_good / dup_bad`（评分档）；② `book.toml [quality] chapter_lines 1500–5000` 与 `style [quality] min/max_chapter_lines 150/450` 并存，数字差十倍且没有一处写明谁优先；③ `[figures].provenance_required` 只列 10/13 章，ch8 的 66 张图与附录 B 都没进来 | ①只留 `prose.dup_bad`；②在 `style.json [quality]._note` 写明「书声明优先，这里是未声明的书的回退值」；③按实测加入合规的章 | 已修复／已核销 · ①`book_quality` 改读 `prose.dup_bad`（`_duplicate_limit()`），`max_duplicate_ratio` 从两份 style.json、`style_schema` 的必需键与 `config-schema.json` 登记里一并删除；②`_note` 已写；③ch8 实测仍有 **2 张**「多类型出处」图（已接受 1 张），所以**没有**加进棘轮——加进去会让 `figure_facts` 判红，先如实记在这里；附录 B 有 0 张图，加了是空操作。另修：`baselines/block-length.json` 未登记进 `manuscript/baselines.py` 的 catalog，`--check` 报「没人认领」。 |
| rf-357 | **提交钩子不按域选档，工具链树还被归成 `infra`**：`pre-commit` 固定跑 `p0`（改一行文档也付整条单测套件）；`path_scopes()` 用书根路径，工具链自己的 `src/python`、`src/test`、`scripts`、`.githooks` 不在表里，一律落 `infra`，于是 `auto` 连推送也一直选 `p1`；`lib/_defaults` 与书的 `baselines/`、`meta/`、`state/` 也各自落错域 | 五个域各补前缀，`--mode auto` 支持只读暂存区（`--staged`），两个钩子都用它 | 已修复／已核销 · `path_scopes()` 的域表现在与提交域一致：代码／测试／配置／文档／书籍，剩下的是基础设施；`check_runner --mode auto --staged` 只读索引。读数：文档提交 **2.3s**（原 50s）、工具链代码 → `p0`、书籍 → `manuscript`。用例 `test_check_runner_units.CommitTierTest` 五条。 |
| rf-356 | **一批用例断言过松**：13 条用例用 `assertIn(code, (0, 1))` 接受两种退出码，其中 JSON 输出类与「被报告即失败」类本该是确定的 0／1 | 按语义逐条收紧 | 已修复／已核销 · JSON 6 条断言 0、`reported` 7 条断言 1；`doctor`／`archive --json` 的「无失败返回 None」契约保持原样。`test_redundancy` 与 `test_meta_taxonomy` 复核干净，跨文件同名 36 组分属不同模块。 |
| rf-355 | **测试会重建生产产物（复核后不成立）**：`p0` 跑完 `dist/*.md`、`*.html` 的 mtime 会变 | 复现后再定性 | 已核销（误判）· 整套 `p0` 与「按 6 块分跑全部测试文件」都不改动 `dist/`；mtime 变化来自同期另一次构建/交付，不是测试。 |
| rf-354 | **`os.path.relpath` 在 Windows 上跨盘抛 `ValueError`**：`check_runner` 五处把路径折成「相对检出」，`D:` 相对 `C:` 无法相对化 | 统一走 `repo_relative()`，跨盘返回自身 | 已修复／已核销 · `check_runner.repo_relative()` 覆盖五处调用点；并行相关单测显式钉 POSIX 口径，`_proc` 的进程组用例在 Windows 上带理由跳过。用例 `RepoRelativeTest` 两条。 |
| rf-353 | **鲜度判据跑在印刷版之前**：`artifact_freshness` 在 deliver 组末尾，印刷版重建之后没有一步再核「记录与磁盘一致」 | 判据排到两组末尾 | 已修复／已核销 · 执行顺序取自 `STEPS` 声明次序（`GROUPS` 元组只管成员）；解析出的顺序是 deliver 八步、print 四步，两组都以 `artifact_manifest → artifact_freshness` 收尾。用例 `test_toolchain_contract` 的 `test_the_delivery_record_closes_every_group_that_writes_artifacts`。 |
| rf-352 | **Windows 作业不跑测试**：`Windows wrappers` 只执行 `p0 --only "lint,fast-gates"`，平台分支的用例从未在 Windows 上执行 | 作业补两步：命令行无 `-n` 的断言、三个平台敏感模块的 pytest | 已修复／已核销 · 作业现有四步；run `48983870635` 的 `Windows wrappers` = success（`test_lib_proc`／`test_lib_pdf_pages`／`test_check_runner_units` 全绿）。整套串行的一次性证据由 `windows-full-suite.yml` 提供。 |
| rf-351 | **交付记录写在印刷版之前**：`artifact_manifest` 排在 deliver 组末尾，记录描述的印刷版早于随后重建的那一份 | 记录排在印刷版之后，鲜度判据一并比字节数 | 已修复／已核销 · `STEPS` 里 `print_pdf → verify_print → artifact_manifest`，记录与磁盘字节一致；`artifact_freshness` 比对记录里的产物大小。用例 `test_render_artifact_manifest.SizeTest` 两条。 |
| rf-350 | **`pipe_rows` 把折行的表格碎片各算一行**：文本层里 ≥3 竖线的行全部计入，围栏内的 ASCII 表一折行就多出若干行 | 只数两端都是竖线的整行 | 已修复／已核销 · `lib/metrics._complete_rows()`；同一口径下当前 8（交付版）／6（印刷版），折行碎片不再计入；`compare.py` 标签改为「整行表格行（文本层）」。用例 `test_lib_metrics.PipeRowTest` 三条。 |
| rf-349 | **目录页码只在交付那一刻存在**：`to_pdf` 把页码写进 HTML 的 `#toc-page-nav`，映射不落盘，之后任何一次 `to_html` 重建都会冲掉它 | 页码映射落盘，`to_html` 重建时按记录重新盖章 | 已修复／已核销 · `render/toc_pages` 的 `save_map()`／`reapply()` 把 keys、pages 与合并稿摘要写进 `state/toc-pages.json`，摘要不符则不盖；HTML 现有 660 处 `toc-page-num`。用例 `test_render_toc_pages.PageMapTest` 四条。 |
| --- | --- | --- | --- |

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
