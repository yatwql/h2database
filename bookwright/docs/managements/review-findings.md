# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 371`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-370，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，发布时整节归档）、`归档`（`docs/archive/`
下的历史台账）。不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。
`进行中` 有义务：状态栏各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

---

## 处理顺序

同一时刻只有一个写者，在办项按下面的顺序推进；每项后面是它的进入条件，条件未满足就停在原地，
不在两件互相依赖的事之间反复横跳。

1. `rf-283`——图注与图体逐张定锚；判据已在，剩的是内容。

不在上表的事项（`plan-*`）由 `plan.md` 排期；两套编号不互相排队。

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档；在办为空时三张
分档表都是空的。

在办 0 项：H1／H2／H3 均无在办；**rf-186** 暂不排期（缺 java 与 epubcheck）。
H3 空。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | 纯 Python 的 `pyepubcheck`（0.1.0，无 Java，读展开目录/OPF/XHTML/CSS/NCX，出 JSON）可作本机代理判据，但作者自陈「尚不是 Java 版的完整替代」——用它做本机日常、把真实 epubcheck 留在 CI 作权威；CI 一侧已装：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（取 5.1.0 的 zip、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`）。本机仍缺 jar 与 java 运行时：`scripts/bootstrap.sh --with-epubcheck` 卡在下载（外网受限），本机的验收条件是装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 | `deliver` 后无 `dist/epubcheck.json`；CI 侧步骤见工作流，本机缺 java 运行时 | 待处理 |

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
| rf-370 | **覆盖率门禁会自我嵌套**：`check_runner.run()` 在非 `--staged` 且改动集含 `src/python/**` 时会真的跑 `make.py cover --changed`；用例若没 mock `covers_source`，一份覆盖运行里就会再起一整套、再触发同一条用例，自复制到把机器拖死 | 入口拒绝嵌套 + 用例不依赖运行环境的 git 状态 | 已修复／已核销 · `_coverage.coverage()` 在 `COVERAGE_RUN` 已置位时直接返回 2 并说明（`coverage` 会给它启动的进程设这个变量），并有用例钉住；`test_check_runner_branches.py` 的 `LanesTest`／`CrossTierReuseTest`／`ModesAndSummaryTest` 显式把 `covers_source` 置 False。修复前该文件单跑 45 秒超时（rc=124，并在跑衍生出 `make.py cover --changed` 子进程），修复后 66 passed in 0.48s；整套 `tier_fast` 恢复可跑完 |
| rf-360 | **`pdf_cjk_spacing_max` 正好等于当前读数**：上限与 `baselines/cjk-spacing.json` 的交付版记录值同为 0.042，棘轮在该版失效、余量只剩噪声带 0.002，合法抬高无处可记 | 分开两个职责：上限是读者底线且高于每一版读数，记录值是日常棘轮 | 已修复／已核销 · 上限 0.042 → 0.06，记录值 0.042／0.029 不动；`verify_pdf` 改前改后逐字相同（交付版 `0.042 of CJK pairs come back space-separated (recorded 0.042, ratchet)`、印刷版 `(recorded 0.029, ratchet)`），即零行为变更；分工写进 `technical.md` 与 baseline 的 `note`，`spacing_limit`／`record_spacing` 的注释说明两者必须分开 |
| rf-368 | **`to_pdf` 套件的三处断言证明的是注入值**：`30` 就是用例传给 stub 的参数，`FakePage.pdf` 只用 `path`，删掉页眉页脚那段仍绿 | 断言读被写出的产物与引擎实参 | 已修复／已核销 · `FakePage.pdf` 记实参并断言 `display_header_footer`、页眉模板含本书 `running_head`、页脚含页码占位；大纲改从 `PdfReader(...).outline` 读出条目、页号与父子层级；TOC 断言 stub 实参的标题序列与页号逐条等于文件大纲。三处变异实测均红：删页眉页脚赋值、只给 level-1 写大纲、`parent=None` |
| rf-369 | **`TJ` 里的 `null` 操作数会让交付崩掉**：`rf-365` 的判据把 `str`/`bytes`/`int`/`float`/`Decimal` 列为「不是文字串」，而 pikepdf 把 PDF `null` 解码成 `None`，落到 `_strip_run` 的 `bytes(item)` 抛 `TypeError`，`_strip_page`、`strip` 与 `to_pdf.py:444` 都没有守卫 | 判据改成「只有 `pikepdf.Object` 才进文字路径」，其余标量原样放行 | 已修复／已核销 · `render/pdf_marker_text.py` 新增 `_is_text`（`isinstance(item, pikepdf.Object)`，pikepdf 懒导入），`_strip_run` 的非文字分支改为 `if not _is_text(item)`，`from decimal import Decimal` 随之删掉；`str`／`bytes` 不进文字路径：「本仓指令形状里的文字」没有用例撑着（`_strip_run` 只有两条用例，操作数全是 pikepdf 解码后的 `String`／`Decimal`），放进文字路径会改变现有行为（纯 `str` 会进 `bytes()` 报错）。用例 `test_render_pdf_marker_text.py` 的 `test_a_null_operand_is_carried_through_and_the_marker_still_goes`：`[<marker> null <AB>] TJ` 走完整 `strip`，不抛、标记被剥、`AB` 仍在、`None` 仍在第 2 项；把该文件回退到 `ac5b512b51` 后此用例以 `TypeError: cannot convert 'NoneType' object to bytes` 失败，该套件 21 条全绿 |
| rf-367 | **测试夹具各写一套**：`test_manuscript_figures.py` 有三处近乎逐字的临时目录 + `build_book` + `write` + `refresh_config` 样板，并自造 `_figures_module()` 绕开 `_fixture.load_module`（`resolve_script` 先搜 `audit/`，同名的 `audit/figures.py` 会先命中）；`test_render_to_pdf.py` 的 `ToPdfCase` 又手写了 `_cases.Base` 已有的生命周期 | 夹具抽一个无 `test_` 的基类共用；`_fixture.resolve_script` 增加按目录限定的入口；`ToPdfCase` 改继承 `_cases.Base` | 已修复／已核销 · `test_manuscript_figures.py` 新增 `ManuscriptCase`（无 `test_` 方法，持有 `setUp`／`script()`／`run_script()`／`write()`／`lines()`／`figures_module()`），`DerivedSentenceTest`、`DraftPredicateTest`、`CommandLineTest` 同它派生、各自只留自己的章节与断言，`_figures_module()` 已删；`_fixture.resolve_script(script, sub=None)` 按目录限定搜索、`load_module(root, name, sub=None)` 透传，`figures_module()` 即 `load_module(root, "figures", sub="manuscript")`，其余 60 余处既有调用按默认值不变；`test_render_to_pdf.py` 的 `ToPdfCase` 改继承 `_cases.Base`，`setUp` 只留「写 `data/config/base.json` + `refresh_config`」，本地 `TOOLS_DIR` 与 `sys.path` 插入删除，方法更名 `run_to_pdf`（原名 `run_script` 会与 `Base.run_script` 的参数签名冲突，pyright 判不兼容覆写）。三个套件全绿：24／9／21 条 |
| rf-366 | **用例经继承被重复执行**：`MoveTest` 与 `BottomRebuildTest` 只借 `RepairTest` 的 `setUp`，却把它的 12 条端到端用例各跑一遍 | 抽一个只有 `setUp` 的 `RepairCase`，三个类都从它派生 | 已修复／已核销 · `test_manuscript_repair_boxes.py` 的 `RepairCase` 无 `test_` 方法，`RepairTest`／`MoveTest`／`BottomRebuildTest` 同它派生；该套件用例数 36 → 24（那 12 条只跑一遍），全绿 |
| rf-364 | **覆盖率基线与门禁不是同一档**：`0d34e8e35c` 用 `make.py cover --full --update-baseline` 记录基线，而默认只跑 `tier_fast`，`coverage_ratchet` 拿本次实测去比记录值，note 又硬写「fast tier」——默认 `make.py cover` 在 HEAD 退出 1，10 条读数 `< baseline`（book_quality 93.5<98.3、content_depth 90.7<98.8、prose_quality 92.9<97.6、`_mdutil` 96.4<99.6、`_proc` 93.3<100.0、`manuscript/baselines` 96.2<100.0、pdf_font_map 83.6<87.1、pdf_shared_forms 83.6<88.4、pdf_split 94.3<100.0、pdf_text_layer 64.5<70.5） | 记录与比较用同一档：note 记下记录时的档位、基线按门禁实际使用的那一档重记 | 已修复／已核销 · `src/python/lib/_coverage.py` 的 `coverage_ratchet(tier=…)` 把档位写进 `note`（`slow_tier()` 给出的 `fast`／`fast + slow`，「只有一处说这一档」）；`.venv/bin/python src/python/make.py cover --update-baseline`（默认即快档）重记 `books/<书标识>/baselines/coverage.json`，`note` 现为 “of the fast tier”，172 条 → 203 条（上次记录之后新增的模块从此按自身数棘轮，不再只判下限）；重记后默认 `make.py cover` 退出 0，门禁 PASS、无 `< baseline` 行。用例 `test_lib_coverage_scope.NarrowedJudgingTest` 两条钉住「note 记实际档位」 |
| rf-365 | **`TJ` 数组里的标记从未被剥离**：旧判据 `not hasattr(item, "get_object")` 对每个 `TJ` 操作数都为真（pikepdf 的操作数是 `pikepdf.Object` 但不是 PDF 字典，POD `int`／`Decimal` 又没有 `get_object`），于是每一项都被当成 kerning 数字放行，`SHOW_MANY` 分支既不剥离也从不计数；紧接着按类型认的判据 `isinstance(item, (str, bytes, int, float))` 又漏掉了 pikepdf 10.18.2 解 PDF real 得到的 `decimal.Decimal`，`bytes(Decimal('-0.5'))` 抛 `TypeError`，`to_pdf.py` 的调用点无守卫，带小数的 `TJ` 调整会让整次交付崩掉 | 判据改成「不是文字串」时把 pikepdf 能给出的标量全列上（含 `Decimal`）：取反 `isinstance(item, pikepdf.Object)` 不成立——kerning 数字回来的是纯 `int`／`Decimal`，取反会把它们当文字串 | 已修复／已核销 · `src/python/render/pdf_marker_text.py` 的 `_strip_run`：`isinstance(item, (str, bytes, int, float, Decimal))`，判据的由来写成三行注释；用例 `test_render_pdf_marker_text.py` 的 `test_a_real_valued_kerning_is_not_read_as_text`（`-0.5` 的 `TJ` 走完整趟 `strip`，标记剥离、`AB` 仍在、kerning 仍是 `Decimal('-0.5')`），另有 `test_a_tj_array_is_rewritten_item_by_item` 与 `test_a_page_that_draws_with_tj_is_stripped_as_well` 钉住逐项改写。 |
| rf-359 | **114 条显式配置等于出厂默认值**：`data/config/base.json`／`style.json` 把默认值抄了一份（`paths.books`、`sources.suffixes.*`、`toolchain.pdf_max_mb`、`toolchain.ascii_max_cols` 等），默认值一改书仍停在旧值，也看不出哪些覆盖是有意的 | 删掉与默认相同的条目，只留真正不同的；默认可加一条用例钉住「配置里不写等于默认」 | 已核销（决定：维持现状）· `[book].defaults` 不开启，`data/config` 两份文件就是全部真相，134 条与出厂值相同的条目**保留**——实测删掉任一条会让读者读到 `None`。若要改成「不写=用默认」，需要连带三处契约变更：模板合并的 TOML 读取器（已修：`_config._read_toml`，此前用 JSON 读 `.toml`，一开 defaults 必炸）、`style_schema` 改为校验合并后的策略、`config_schema` 允许「文件里没有、默认里有」。这不是债务清理，未排期。 |
| rf-358 | **图注长度预算有两处定义，其中一处没有读者**：真正生效的是 `style.captions.presets.{strict,normal,loose}.max_chars`（30／35／45，`lib/write_checks.caption_preset()` 读）；`style.prose.sections.caption.max_chars`（30）只被 `audit/style_schema.py` 验形状，没有任何判据读它——改它不会有任何效果，却看起来像权威配置 | 删掉 `prose.sections.caption.max_chars`（或让它成为 presets 的唯一来源并让 presets 读它），schema 只保留一处 | 已修复／已核销 · 删掉 `prose.sections.caption.max_chars`（两份 style.json 与 `style_schema` 的必需键），schema 现在要求 `sections` 恰好是 `body`/`exercise`；图注长度只有 `captions.presets.*.max_chars` 一处。 |
| rf-363 | **工具链的存量技术债务**：`src/python` 里 14 处 `except …: pass` 无理由、`audit/compare.report` 单函数 165 行、88 处 `noqa` 未复核；另有 56 个函数超过 60 行的提醒线 | ①静默 except 各补一行理由；②按段拆 `report`；③复核 `noqa` | 已修复／已核销（部分）· ①14 处全部有理由（10 处补注释，4 处原有行内注释）；②`report` 拆成 7 个段构造器（`_scale_section`／`_verifiability_section`／`_density_section`／`_shape_section`／`_chapter_section`／`_reading_notes`／`_table`），对同一份快照重跑，报告正文**逐字一致**（只差生成日期）；③`noqa` 复核结论：**88 条全部有效**——`ruff --select RUF100` 报的 35 条「未使用」是假象（`--select` 会顶掉项目配置，使除 RUF100 外的规则失效），照它删会连带删掉 `E402` 这类真需要的抑制，故一条未删。仍留：56 个 >60 行的函数（提醒线，未越 1000 行上限）。 |
| rf-362 | **（书籍侧配置，不属工具链债务）`book.toml [chapters].files` 漏了 ch8**：`files` 列 13 个文件但没有 `ch8-query-optimizer.md`，而 `[chapters.numbering]`、`[chapters.packages]`、`titles` 都有它；构建走过另一条读取路径（`all_manuscript_files()`）所以成书里有第 8 章，`versions` 却按 `files` 读 H1，判「配置 1…12 与手稿 1…7,9…12 不一致」 | 把 ch8 补进 `files` | 已修复／已核销 · `files` 补入 `ch8-query-optimizer.md`（ch7 之后），`versions` 转绿；同一件事说明「哪些章」有两个读者，`files` 与 `all_manuscript_files()` 应同源，已在此记一笔。 |
| rf-361 | **书籍配置的三处重复定义**：① 重复句比有两套阈值——`style [quality].max_duplicate_ratio`（`book_quality` 判红）与 `[prose].dup_good / dup_bad`（评分档）；② `book.toml [quality] chapter_lines 1500–5000` 与 `style [quality] min/max_chapter_lines 150/450` 并存，数字差十倍且没有一处写明谁优先；③ `[figures].provenance_required` 只列 10/13 章，ch8 的 66 张图与附录 B 都没进来 | ①只留 `prose.dup_bad`；②在 `style.json [quality]._note` 写明「书声明优先，这里是未声明的书的回退值」；③按实测加入合规的章 | 已修复／已核销 · ①`book_quality` 改读 `prose.dup_bad`（`_duplicate_limit()`），`max_duplicate_ratio` 从两份 style.json、`style_schema` 的必需键与 `config-schema.json` 登记里一并删除；②`_note` 已写；③ch8 实测仍有 **2 张**「多类型出处」图（已接受 1 张），所以**没有**加进棘轮——加进去会让 `figure_facts` 判红，先如实记在这里；附录 B 有 0 张图，加了是空操作。另修：`baselines/block-length.json` 未登记进 `manuscript/baselines.py` 的 catalog，`--check` 报「没人认领」。 |
| rf-357 | **提交钩子不按域选档，工具链树还被归成 `infra`**：`pre-commit` 固定跑 `p0`（改一行文档也付整条单测套件）；`path_scopes()` 用书根路径，工具链自己的 `src/python`、`src/test`、`scripts`、`.githooks` 不在表里，一律落 `infra`，于是 `auto` 连推送也一直选 `p1`；`lib/_defaults` 与书的 `baselines/`、`meta/`、`state/` 也各自落错域 | 五个域各补前缀，`--mode auto` 支持只读暂存区（`--staged`），两个钩子都用它 | 已修复／已核销 · `path_scopes()` 的域表现在与提交域一致：代码／测试／配置／文档／书籍，剩下的是基础设施；`check_runner --mode auto --staged` 只读索引。读数：文档提交 **2.3s**（原 50s）、工具链代码 → `p0`、书籍 → `manuscript`。用例 `test_check_runner_units.CommitTierTest` 五条。 |
| rf-356 | **一批用例断言过松**：13 条用例用 `assertIn(code, (0, 1))` 接受两种退出码，其中 JSON 输出类与「被报告即失败」类本该是确定的 0／1 | 按语义逐条收紧 | 已修复／已核销 · JSON 6 条断言 0、`reported` 7 条断言 1；`doctor`／`archive --json` 的「无失败返回 None」契约保持原样。`test_redundancy` 与 `test_meta_taxonomy` 复核干净，跨文件同名 36 组分属不同模块。 |
| rf-355 | **（复核后不成立）曾记为「测试会重建生产产物」**：`p0` 跑完 `dist/*.md`、`*.html` 的 mtime 变化曾被当成测试写的 | 复现后再定性 | 已核销（误判）· 整套 `p0` 与「按 6 块分跑全部测试文件」都不改动 `dist/`；mtime 变化来自同期另一次构建/交付，不是测试。 |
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
