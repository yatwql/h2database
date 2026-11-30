# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.3
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 104`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-103，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

---

## 当前待处理问题

当前无待处理条目：本版本解决的问题都在下面的「已解决」表里。分档表（H1/H2/H3）只列在办项，
因此在办为空时三张表都是空的；出现新问题时按风险入相应档，并先取 `rf-next` 编号。

## 已解决

按编号递增排列；「处理与证据」写的是落地了什么、以什么为准，不再需要回看对话。

| # | 问题 | 处理与证据 |
| --- | --- | --- |
| rf-76 | 第 6 章跨三个文件出现同号小节 | 三个文件改为跨文件连续编号 6.1–6.22（ch6-1 6.1–6.7、ch6-2 6.8–6.15、ch6-3 6.16–6.22），全书 `§6.x` 引用与区间引用同步改写；校验脚本确认无重号、所有引用都指向存在的小节 |
| rf-77 | `manuscript_files()` 在 `audit/content_volume.py` 与 `lib/_volume.py` 各有一份几乎相同的实现；把审计侧改为委托后，用例在整套运行时变红——`lib/_volume` 持有导入期的 `_config`，被前一用例换过书后仍指向旧根 | 审计侧只留一行委托，测量归 `lib/_volume`；根因是夹具只丢 `lib._config`、不丢 `lib._volume`（以及裸名 `_volume`），旧模块仍绑着旧 `_config`，现于 `_fixture.refresh_config()` 一并丢弃并清掉 `lib._volume` 属性 |
| rf-78 | 「这一行是代码还是正文」在二十余处各写一遍状态机：`captions` / `figure_clusters` / `exercises` 三处整函数重复，`claims` / `evidence` 各自重定义 `FENCE_RE`，`style.py` 一家十三遍 | `lib/_mdutil.fence_mask()` 给出唯一定义，十一个模块的逐行扫描改取掩码，三处重复函数与两处 `FENCE_RE` 删除；重构前后十个审计的 `--json` 输出逐字节相同 |
| rf-79 | 封面「源代码信息」表是手写的：源树已换到 2.5.259-SNAPSHOT，首页仍写 2.4.249-SNAPSHOT、229,575 行、测试 344 个/99,396 行；`cover_stats` 只刷新「版本 v6.6 · 日期 · 行数」那行，`version_consistency` 的 COVER 也只比对那行，于是 PDF/HTML/EPUB 首页一直展示错的源码版本 | `cover.py` 从源清单（`source-inventory.json`）与两棵树测量后写回这几行，行名由 `book.toml [cover]` 声明、测试树由 `[sources].test_root` 声明；版本解析与门禁共用 `lib/_source_state.source_version()`；COVER 增加「表里的版本/文件数/行数必须等于清单」的判据 |
| rf-80 | 试验台丢模块只丢 `sys.modules`，不删 `lib` 包上的同名属性，于是 `from lib import _source_state` 拿到绑定旧书的副本；rf-77 的 `lib._volume` 是同一根因的第一个受害者，这次在 `_source_state` 上再犯一次 | `_fixture.refresh_config()` 按丢掉的模块名统一清理 `lib` 上的属性，不再逐个列举；新增 `_source_state` 也自动生效 |
| rf-81 | 封面表修好后，前置页仍是手抄的版本：`front/copyright.md` 写 v5.6 · 2026-06-15 / 2.4.249-SNAPSHOT，`front/preface.md` 与附录 B 同；脚本与门禁都只管封面表那一处 | 手稿改为令牌 `{{source_version}}` / `{{book_version}}` / `{{book_date}}`，合并时由 `lib/_facts.py` 回填；`version_consistency` 新增两条判据——前置页不得出现手写版本号、合并稿不得残留未回填令牌。分析期间的历史版本窗口从前言移进附录 B（历史归变更说明） |
| rf-82 | 前言的章节/附录表是手写的（「共 12 章 + 5 附录」+ 17 行），而 `[chapters.numbering]` 从第 6 章起整体偏移：ch6-2/ch6-3 声明 [7]/[8] 却没有任何 H1，ch7..ch11-12 依次声明成 [9]..[13,14]；`[chapters.titles]` 里两个附录的标题也与正文 H1 不同。两处都无判据，且 numbering 是 `ingest/` 与 `renumber.py` 的输入 | 表改由 `_facts.contents_block()` 从章节 H1 + `book.toml [chapters.blurbs]` 生成，前言只留 `<!-- generated:contents -->` 块；numbering 按 H1 校正（ch6-2/ch6-3 不再声明章节号），附录标题改成 H1 原文；`version_consistency` 新增「块与 H1 一致」「numbering 与 H1 一致」两条判据 |
| rf-83 | `render/to_html.py` 没有正文表格渲染器：正文里 700 多行表格在 HTML/PDF/EPUB 里全部作为 ` | a |
| rf-84 | 为了给中文标题真粗体，把 `.ttc` 里的 SC 面抽成子集用 `@font-face` 注入；Chromium 只嵌入 TrueType 轮廓，CFF/`.otf` 一律描成 Type3——`verify_pdf` 报 473（电子）/ 3,999（打印）/ 10,051 个 Type3，交付直接失败 | 撤销注入路线，把规则写成显式的字体策略——印刷栈 `print_stack()` 只命名单面 TrueType 族，屏幕与 EPUB 保留完整候选；中文粗体不作为目标（本机没有单面 TrueType 的粗体中文字体） |
| rf-85 | `@media print` 里的 `font-family: var(--font-print-*)` 一度在 `:root` 里没有定义（注入点没匹配上），未定义变量让 Chromium 退回无法嵌入的默认字体，Type3 反而从 473 涨到 3,999 | `apply_font_stacks()` 一次写入四个角色变量，并有测试断言生成物里四个变量齐全 |
| rf-86 | 字体配置只写了键名（`font_stack_sans` / `font_stack_mono`），没写它住在哪个文件；操作者要改字体时得翻代码才知道是 `data/config/base.json [toolchain]`，而 `make.py doctor` 也不显示生效的栈 | `how-to-config.md` 补文件位置、JSON 示例、生效顺序与三条确认命令；`doctor` 增 `font/screen`、`font/print`、`font/code` 三行；`technical.md` 的字体策略段落点明配置文件 |
| rf-88 | 新书脚手架与「脚本写事实」脱节：`COVER_MD` 没有「源代码信息」表（`cover_stats` 对新书是空操作），模板里也没有 `[cover]` 行名与 `[chapters.blurbs]` 样例；`cover.py` 在没有 `[sources]` 的新书上会抛 `ConfigError` 崩溃；`version_consistency` 同样崩而不是给出一条可执行提示；`_base_config` 还在写已删除的 `file_suffix` | 模板补表、`[cover]` 行名与 blurb 样例；`cover.py` 在源未配置时保留占位行；`version_consistency` 把 `[sources]` 缺失报成一条判据；`_base_config` 只留 `suffixes`；`how-to-new-book.md` 增「新书默认带什么」（封面表、内容概要、提示语、字体） |
| rf-89 | 配置键没有登记表：`style_schema.py` 只验 `style.json` 的顶层键，`base.json`／`book.toml` 的键既无白名单也无读者声明，于是六个死键（`sources.language`、`file_suffix`、`defaults.retries`、`policy.deterministic`、`pacing.max_concurrency`、`headers.*.figure_*`）与一处「同一旋钮两个值」能长期存在，只靠人工审计才发现 | 新增登记表 `lib/_defaults/config-schema.json`（167 行：文件 → 键 → 读者）与门禁 `audit/config_schema.py`，判 `UNREGISTERED`（配了没人认识的键）、`READERLESS`（登记了没写读者）、`DUPLICATE`（同键两文件）；开放表（章节键、provider、style_rules 等）显式声明；规则写在 `docs/managements/configuration.md` |
| rf-90 | 章末必备段落名在 `book.toml [sections].per_chapter` 里写成中文名字面量，语言包里另有一份同样的名字：换语言或改名时两边各自漂移，而 `structure.py` 只认 `per_chapter` 里的字面名 | `per_chapter` 改写成语言包的**键**（`guide`/`summary`/`pitfalls`/`exercises`/`further`），`_config.required_sections()` 解析成显示名，键未知即报配置错误并列出可用键；`how-to-config`、`how-to-write` §7、`technical.md` 同步说明「书决定欠哪几段、语言包决定叫什么」 |
| rf-91 | 质量比对每次都要现写一次性脚本：手稿侧与产物侧的计数口径散在临时脚本里，换一本书或换一个快照就得重写，报告也无法留存比对 | 新增 `lib/metrics.py`（手稿结构/引用/密度/逐章 + PDF/EPUB/HTML/MD 产物度量，形状取自 `_mdutil` 与 `[sources].suffixes`，不含书名）与 `audit/compare.py`（按快照名比对两个状态，`--write` 把 Markdown + JSON 写进 `[reports].dir`）；登记为报告类工具，不进 `make.py check` |
| rf-92 | 全量自查发现两类债：①「符号/类名/中文范围」三种形状在 `claims`/`evidence`/`source_refs`/`check_architecture` 与新的 `lib/metrics` 里各写一遍（`CJK_RE` 两处范围还不同）；② 20 个模块级常量声明后再无人引用 （`index_xrefs` 的五个 `*_ENTRY_RE`、`readability` 的三个角标集合、`fonts` 的 `DEFAULT_CJK`/`COLLECTION_SUFFIXES` 等） | 三个形状统一到 `lib/_mdutil`（与图注、坐标、围栏同一处），五个调用方改为引用；20 个死常量删除，测试里引用 `DEFAULT_CJK` 的那条随之调整 |
| rf-93 | 交叉评审 `core/review_paragraph.py` 一轮，共十二处：①`--weakest` 按 H1 打分却只返回文件路径，接着评审的是该文件的**第一个** H1（同一文件装多章时评审错章），`draft_paragraph.py` 同一缺陷；②「挑最弱章」与「取小节范围」在三个工具里各写一遍；③`draft_paragraph.py` 的报错打印首行（`os.path.basename(lines[0])`）而非文件名；④`--chapter` 可指到手稿目录之外；⑤findings 因引文对不上被丢弃时，台账仍记 `accepted`；⑥`parse_findings` 的 dict 分支不可达、被围栏包住的数组读不出；⑦引文比对不容忍空白差异；⑧评审提示语写死在代码里；⑨`_entries.REPORT_MARKERS` 有一条永远不生效的登记；⑩手册里该工具两行且说法不一；⑪`--json` 在失败路径上只打印中文句子；⑫`--section`、缺文件、对象回稿、截断、弱章判别都没有用例 | 选章下沉到 `lib/reader.chapter_target()`（返回文件**与章标题**，按 H1 取最弱章），小节范围下沉到 `_mdutil.section_span()`，三个工具共用；用法错误统一 `ToolError(msg, 2)`，`apply_proposal` 落稿闸门的旧路径也改走同一守卫；提示语进语言包 `prompts.review`（另加英文兜底），并删去提示语里重复的门禁清单；台账在丢弃引文时记 `problems`，`accepted` 不再为真；`--json` 失败也输出 `{"findings": null, "reason": …}`；手册只留按需表一行，`design.md` 接受规则与已实现的取舍一致 |
| rf-94 | 交叉评审再走一轮 `core/review_paragraph.py` 与同批两个工具，共十处：①`apply_proposal.chapter_rates` 按 `lines[start-1]` 的文本判断归属章——段落前一行多半是空行，而每个章块都含空行，于是多 H1 文件的第二段起一律按**第一章**复测（MEASURE 闸门对 ch1-2、ch4-5、ch9-10、ch11-12 形同虚设），无 H1 文件还会 `IndexError`；②同一处收口让多 H1 文件的名字访问失效：`chapter_target` 只给第一个 H1 的标题，`--section` 又只在这一章里找，四个章再也点不到；③引文校验拿整个文件比对，兄弟章的一句话也算逐字命中；④回稿是 `[1,2,3]` 这类「非对象数组」时记成「零 findings 且接受」；⑤`_mdutil.section_span` 没有直接用例（多 H1 边界、无正文、无匹配）；⑥起草端「按章」的行为没有判别用例；⑦`apply_proposal` 的用法错误仍退 1，另两个工具同类退 2；⑧`--chapter X --weakest` 静默忽略 `--weakest`；⑨语言包 `prompts.review` 的占位符填充没有用例，花括号转义无人守；⑩起草端 facts/anchors 按整文件算、`facts.title` 写的是小节名，与提示语的「本章」不符；另有两处文档错位（`--section` 的默认值说明、`plan.md` 的 findings 字段表） | 章归属改按范围判断——`lib/reader.chapter_span()` 给出 (标题, start, end)，`chapter_at()` 按行号取所属章（越界取末章，无 H1 退整文件不崩），`apply_proposal` 与起草端改用它，`chapter_blocks()` 由同一份范围派生；`--section` 恢复全文件解析，由 `reader.section_target()` 带回所属章标题，三个工具共用，`--weakest` 语义不变；引文只对该章正文校验，截断后仍按整章比对；非空且无对象的数组按「回稿不可用」退 1 并记 provider problem，空数组仍是合法答案；`section_span` 补多 H1 边界、无正文、无匹配三例；起草端补两 H1 用例（提案小节归弱章、`facts.title` 是章名、`facts.lines` 是章行数）与缺文件/越界退 2 的用例；用法错误三个工具统一退 2，docstring 写明 1 的含义；`--chapter` 与 `--weakest` 同时给出即退 2（在 `chapter_target` 一处判）；`prompts.review` 增加渲染用例（六个事实填满、无残留占位符）；起草端 facts/anchors 改取选中章的块、`facts.title` 改章名；`--section` 帮助与 `plan.md` 字段表随实现改正 |
| rf-95 | 交叉评审 `core/review_merge.py`（脚本判红项与模型 findings 的合并视图）两轮，共两类：①合并按调用者选定的章，而评审可能读的是同文件里的另一个 H1——多章文件上必修清单会静默清空；②修复后「评审声明的章不存在」仍静默回退，以及一份报告按文件名覆盖（多章互相覆盖）、`--weakest` 与评审声明章不一致时无提示 | **已解决**：合并改用评审自已声明的章（该章不存在即 `ToolError(…, 2)`，不再回退）；多章「elsewhere」、`resolve_section` 模糊匹配、真实门禁输出缝合、`content_depth` 截断说明都补了测试或文档；按文件覆盖与 `--weakest` 不一致两点留在 plan-25 现状里作为已知边界 |
| rf-97 | plan-15 试点上块后：①表里四行「职责」全是「无包注释，按主类型归纳」，而四个包都带 `package-info.java` 注释——根因是 `DOC_RE` 把 Javadoc 锚在文件末尾，一个都抽不到，生成器又把「没抽到」写成关于源码的断言；②表是孤岛：上方无引导、无表题，且被 `suggest_anchor` 落进章首正文之前；③试点移动的基线没重记；④plan-15 现状自相矛盾、未点名 `types`/`coords`；⑤标记注释在 HTML 里渲染成空 `<p>` | **已解决**：包注释改从 `package-info.java` 抽（`DOC_RE` 去掉 `\s*$` 锚、`module_doc_file` 声明），抽不到渲染 `—` 而不是断言源码；表移进 §7.1 首，前后各一句正文（在标记之外）；基线按实测重记；plan-15 与迭代计划的现状、命令、遗留项改写；`render_body` 跳过纯注释行，产物不再有空 `<p>` |
| rf-98 | 包注释抽取修好后又暴露下一层：`DOC_RE` 去锚后取「文件里第一块 Javadoc」，而常量/字段的注释常在类型声明之前——`ParserUtil`（695 行）的摘要变成「A keyword.」、`FileLockMethod` 变成某个枚举常量的注释，等于把成员的注释当成类型的注释，写进清单并会随 `outline`/`chapters`/`api_sections` 进正文。同一轮还有两处：缺摘要时 `chapters.py` 与 `api_sections.py` 仍各写一种「按方法名归纳」，与 `—` 并存；plan-15 的动作给了一条不加 `--apply` 的命令（只预览不写盘） | **已解决**：`own_doc()` 按文件角色取注释——`package-info.java` 取第一块，其余取类型声明之前的最后一块，没有类型注释就返回空并渲染 `—`；三处「缺摘要」统一成 `—`；命令补上 `--apply` 并注明预览/备份；`own_doc` 的定位改用首个任意可见性的类型声明（否则包私有顶层类型会让内嵌公有类型的注释顶替它）；`--apply` 写入前真的备份；三条缺摘要写法共用一个常量 |
| rf-96 | 编辑要素三个新元素落地后的复核，共十二处：①代码清单把任何 `java` 围栏和带坐标的 `text` 围栏都算成清单，图与坐标索引因此计入（ch6-1 记的 7 条实际是 1 条）；②`--update-baseline` 能把已记录的必选元素计数记低，棘轮可逐次下移；③三档预设又把手稿小节名（`学习目标` / `本章小结` / `常见误区`）写回代码，与语言包两份；④`fenced_blocks` 在同一文件族里重写了围栏状态机；⑤术语表别名那一半没有判别用例，正文写法与术语表不同时会重复计数；⑥`config-schema.json` 的 `editing.profile` 读者写成 `lib/fonts.py`、三个新行指向不判键的模块，`markers` / `min_items` 可覆盖却未登记；⑦`scripts-and-reference.md`、`manuscript/baselines.py` 与 `plan.md` 仍说四个要素；⑧报告里另有一份手抄的元素清单；⑨新元素没有基线读数时只剩零下限；⑩`table_count` 是第五份「Markdown 表格」定义且比渲染器宽松；⑪`section_items` 的标题规则与它的说明不符；⑫`os` / `sys` 各有两个名字 | 代码清单改为「围栏正文是源码，或正文带 `文件:行号` 的摘录」，画的正文由 `_mdutil.draws_figure()` 判定（框线/箭头/树线，注释尾先剥掉），`fenced_blocks` 改用 `_mdutil.fence_mask()` 并删掉本地状态机；`--update-baseline` 对已记录的必选元素计数下降即退 1，加 `--accept-shrink --reason` 才记，理由写进基线的 `accepted_shrinks`，基线无读数的必选元素按「还没有棘轮」跳过低限与回落并由报告说明（与 `regressions` 的局部基线守卫同一口径）；三档预设改为携带语言包 `[sections]` 的键（`goals` / `summary` / `pitfalls`），`label()` 仍先认书里的 `heading` 覆盖；术语对照两侧 `casefold` 后去重，别名只在正文里找；表格形态上收到 `lib/_mdutil.py`（`TABLE_ROW_RE` / `TABLE_SEP_RE` / `table_start()`），`render/to_html.py` 与审计同读一份，审计里没用到的 `TABLE_ROW_RE` 删除；`section_items` 的小节边界改用 `_mdutil.heading_lines()`，说明随之对齐；报告的元素列由 `ELEMENTS` 派生；`config-schema.json` 的 `[editing]` 行指向真正读键的模块（`profile` / `heading` → `lib/_editorial.py`，`enabled` / `min_items` / `min_per_1000_lines` / `markers` → `audit/editorial.py`）并补登四个可覆盖键；`scripts-and-reference.md`、`manuscript/baselines.py`、`plan.md` 改说七个要素（本书三个只报数）；`os` / `sys` 各留一个名字（`_os` / `_sys`）；基线按新口径重记，用例补四例（图的 `java` 围栏不算清单、重记拒降、别名大小写、基线无读数不判下限） |
| rf-99 | plan-25 现状里留的两条边界：①评审文件与合并报告都按手稿文件名落盘，多章合一的文件里第二章覆盖第一章的评审与报告，`audit/scorecard.py` 只数得到其中一章；②`--weakest`/`--chapter` 选出的章与评审声明的章不一致时，合并静默改用评审的章，摘要与报告都不说 | **已解决**：两处落盘名改为「文件 + 章」（`<文件>.<章>.json`、`<文件>.<章>.merged.json`，章名取 `_mdutil.slugify` 的标题 slug），无 H1 的文件仍用原名；`scorecard.semantic_review()` 按 (文件, 章) 汇总，旧的无章名报告与同章替换件并存时取较新的一份，`--json` 的行改为 `file` + `chapter` 两个字段；`reviewed_chapter()` 同时交回章与来源，选章与评审不一致时摘要打一行点明两者、报告新增 `chapter_source`（`review`/`requested`）与 `requested`。用例补四类：一文件两章各留一份报告与评审、错章提示的摘要与字段、同文件两章在 scorecard 分计、旧报告与替换件只计一次；两个模块 55 条用例通过。plan-25 仍留一条：本书还没有一次成功的真机评审（账本里三次尝试没有 findings），交集未在本书上读过 |
| rf-100 | 事实块与两处计划文本里的断言与事实不符，共十处：①ch3 §3.1 的引导句说「两个包里规模最大的类型列在下面」，而 `types-1` 只有 `org.h2.api` 的四个类型，`org.h2.schema` 的 `Schema`（848 行）连一行都没有；②ch4-5 §5.1 的引导句说「第5章的每条流程都从 `org.h2.command` 里发起」，而 §5.7、§5.8、§5.9 三条分别起于后台整理、housekeeping 与事务映射；③plan-15 现状写「验收差一条」，而按 `docs/plan/evidence-and-claims/plan.md` 的阶段划分，`failure`/`invariants` 与 `paths` 两块都未落地，差两条；④plan-25 现状给的收口办法（「再跑一次」）不成立——账本里三次 `review` 尝试的 `stop_reason` 是 `max_tokens`，思考把 1200 的额度用完、正文一个字没出；⑤同一处写「未上块的五处」，后面却点了七个文件；⑥同一处的「（同上一次记录）」是悬空指针；⑦「两轮交叉评审修掉 22 处问题」读起来像在评审本书，实际评审的是两个工具自己的 diff；⑧ch6-1 的 `coords` 块按 20 行封顶，20 行全被 `org.h2.value` 占满、`org.h2.result`（该篇第二个主责包）一行不进表，导语只说「取前若干条」；⑨`content-volume` 与 `editorial` 基线记的是插块前的读数（ch3 2313 行对 2337、总量 40,481 对 40,570）；⑩生成的坐标单元格用第四种路径写法（`h2/src/main/org/h2/value/Value.java:929`），与正文的 `MVMap.java:1786`／FR-03 的 `org/h2/...` 都不同 | **已解决**：①③⑤⑥⑦⑨ 改文本——ch3 的引导句改为「下表只列 `org.h2.api` 里规模最大的四个类型」；plan-15 现状改「验收差两条」并点明第二条指本迭代新增的 `failure`/`invariants`、已有的三类块不在其中，「未上块的七处」按文件逐个对齐，`ch6-2`/`ch6-3` 的理由就地写成「`[chapters.numbering]` 里没有章号，插块通路按章号表遍历」；plan-25 改「对这两个工具自己的改动跑了两轮交叉评审」；两个基线按门禁自己的 `--update-baseline` 重记。②在 ch4-5 就地重写为三条不经命令层的起点（后台写线程 `FileStore.writeInBackground()` → `MVStore.compactFile()`、`RandomAccessStore.doHousekeeping()`、`TransactionMap.get()`），先量后改：首句长度与四个术语的首现段同时被读者侧判据盯住，改完 `comprehension.py --check` 回到记录值以上。④换成真配方：把 `llm_settings.json` 的 `scenarios.review.max_tokens`（1200）抬到够用，再依次跑 `core/review_paragraph.py --weakest` 与 `core/review_merge.py --weakest`，判据是两份证据（评审文件的 quote 逐字过校验、合并报告的交集被逐条读过）。⑧⑩改生成器而不是手稿：`ingest/api_sections.py` 的 `coords` 导语带出封顶行数与两边的包归属（「只列出 `org.h2.value`（20 条），其余 47 条（…、`org.h2.result`（35 条））不在表内」），`_coord_rows` 把包名随行一起交出去；坐标路径在 `ingest/languages/_base.py` 的 `coordinate_path()` 一处归一到分析根（`org/h2/value/Value.java`），清单、骨架态与块体同源，`--refresh-facts` 二次运行字节不变；两侧各补用例（`coordinate_path` 归一与越界各一例，`coords` 导语的封顶与未封顶各一例），重跑两个模块 54 条用例通过 |
| rf-101 | plan-14 的收口陈述与仓库事实不符，共六处：①「七个要素全部开判」被读成三档全绿，实际本书内容只达到教程档下限，`manual`/`hands-on` 只验证了判据行为；②该项移入待归档时，迭代计划仍把形态回灌 `chapters.py` 骨架与起草契约列为未做；③变更日志的实测数字与邻条对不上（38,852 → 39,183 行 vs 邻条 40,587/40,498；摘录头 76 → 89 vs 仓库记的摘录 44 条）；④编辑档设计开头说「七项判据均在实现里」，而 §3 的「判据」一列有半数没有实现；⑤迭代计划把元素名当判据名与命令名写（`learning_goals`、`pitfalls`、`table_density`），`make.py check --only <新判据名>` 也跑不起来；⑥基线记着一个档位的数字，判据却按当前档的下限比——换档后可能拿一档的内容去判另一档的下限 | **已解决**：①③ 改文本并按 `lib/metrics.manuscript_tree` 前后各量一遍重写（40,587 → 40,918 行、围栏 1,046 → 1,059、表格行 820 → 932、坐标 347 → 360、图 599 张不变），对不上的「摘录头」一项删掉，待归档行写明只达到教程档下限并列出实战档缺口（十个章文件里代码清单五个、表格密度五个、常见误区一个）；②新立计划项与主题目录，把骨架与起草契约两步写进去，已归档的那一项只说手稿侧；④设计开头与 §3 末段改为「七个要素只有计数是门禁在判的」，编号连续、与小节一一对应、误区两条结构、清单被引用、实战链路五类要求写明归评审侧；⑤命令逐条跑过（`make.py check --only editorial`、`audit/editorial.py`、`--update-baseline`），元素名不再当命令名；⑥`audit/editorial.py` 新增 `profile_mismatch()`，基线 `profile` 与当前档不一致即判红、下限与棘轮都不做，`--json` 增 `baseline_profile` 与 `profile_mismatch`，跨档须 `--update-baseline` 重记，补两条用例（跨档拒绝后重记、`--json` 报出原档） | 

| rf-102 | plan-15 阶段 2 的两块事实块落地后，抽取与陈述共十三处：①`throw`/`throws` 扫描不剥注释，注释掉的代码也成行；②长度封顶从词中间截断、没有省略号也无处交代，单元格可能停在半个词上；③`assert` 记的是「`assert` 之后到行尾」，条件与消息粘在一格；④跨行写的 `throw` 调用丢掉 `ErrorCode`（precedence 退到工厂名 `get`）；⑤注释不变量按物理行记，一条跨行规则变成几行半句（ch6-1 的 19 格里 6 格是半句，一格还反了意）；⑥ch7 的 `failure` 块挂在 §7.1「JDBC 层入口」下却没有一行 JDBC，可见 20 行是 `org.h2.expression.function` 的字母序切片；⑦ch6-1 的收束句说断言在 6.3 的 MVCC 路径上兑现，而该节没有一句碰到断言；⑧「19 条不变量…全部列出」是关键词表给不出的完备性；⑨可见 20 行是一个包的切片，导语不说怎么挑的；⑩ch6-1 的生成导语写「本章主责包」，而第 6 章是三个文件、该文件只占两个包；⑪§3.3/§3.4 比同级小节低一级；⑫`chapters.py` 解析 1.5 MB 清单、`outline.json` 又重复同一批行；⑬新抽取没有单元测试 | **已解决**：①②③④⑤⑬ 改抽取（`ingest/languages/java.py`）——注释先由一个新状态机（字符串字面量与字符字面量都跳过）整段抹成空格、行号不动，两处扫描都读剥好的代码；跨行写的调用按逻辑语句合拢（括号未闭合就续行，行号取首行），封顶改为按词截断并补 `…`；`assert` 按「顶层、无待配对三元组」的 `:` 分开条件与消息，消息只在含文字的字符串字面量时保留；注释按「只隔空白的相邻注释」收成一块，块尾的 `@param` 一类标签连描述一起丢弃，一条规则一行。⑥⑦⑧⑨⑩ 改生成器与正文：`risk_sections.py` 的封顶改为按包轮流取行并在导语里点名每包占几行、其余几条不在表内，`_package_count()` 直接点名行来自哪几个包（不再说「本章主责包」），elision 与词表各占一句（词表经 `Analyzer.invariant_words` → 清单 → 大纲进生成器）；ch7 §7.1 的前后两句改成「清单开在这里是因为它按包横跨全章」与「表里是哪四个包、抛出点在哪两节」，ch6-1 的收束句改成该节能支持的说法（断言是结果集对自身形状的自查、注释记的是写在代码旁边的约束）。⑪ 两块标题改为 `## {章}.3.3` / `## {章}.3.4`，与 `api_sections` 的 `## {章}.3.x` 同级。⑫ `chapters.py` 只读 `data/state/outline.json`（`outline.py` 是清单的唯一读者，两个模块的 docstring 写明取舍），删掉只写不读的 `_INVENTORY`。抽取侧补六条用例（注释掉的 `throw`、跨行调用保住 `ErrorCode`、条件与消息分开、跨行注释收成一块、超长单元格按词截断、空文件），生成侧补三条（按包轮流取行的封顶、词表与省略号两句、`## 3.3` 的标题级）。实测全书失败入口 3,646 → 3,641 条、不变量 584 → 543 条（`assert` 224 条不变、注释行 360 → 319），实存 `get` 触发点 25 → 4（剩下四处源码里确实没有 `ErrorCode`），手稿 40,981 → 40,988 行（含术语表新增 `NULL` 一条，起因是整块计行让 `NULL` 越过 `content_depth` 的 60 次线）、表格行 975 → 974、坐标 399 不变 |

## 分档口径

本文件按**风险**分档（H1–H3 + 登记），`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，
引用时带前缀（`rf-N` / `plan-N`）。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 |
| --- | --- | --- |
| rf-103 | 测试隔离：`_fixture.refresh_config()` 只重建 `lib._config`，换书前导入的模块仍持有旧副本；`p2` 的 `order` 步里 32 个用例 `normal=ok reverse=error`，发布门禁因此判红 | **已解决**（归零）：①门禁改用 pytest 驱动（正序/逆序各一次 `pytest`，读 junit 结果比较）——旧的 `unittest` 装载器先把所有模块 import 一遍，冻结了模块级配置绑定，`test_isolation`/`test_logging` 在它下面假红、在 pytest 下全绿，32 个里有 3 个是方法学产物；②`test_core_actions_dispatch` 断言的是环境残留（`child_env()` 只继承 `os.environ`），改为只断言它自己新增的键；③`_config.resolve_book_root()` 不再把不指向任何书的 `BOOK_ROOT` 当作选择（临时夹具书被删后留下的残值）；④门禁自带棘轮 `data/baselines/order.json`（空列表），新增顺序依赖即判红。实测：逆序整跑 3234 passed / 0 failed，门禁输出 `无顺序依赖（normal 0 失败 / reverse 0 失败）` |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 |
| --- | --- | --- |

### H3 — 持续监控：兼容残留

> **本节性质**：这是**已核销的盘点基线**，不是待办清单。下方表格为空 = 当前没有兼容
> 残留需要处理。兼容口径（不保留旧配置名、未登记键不生效）归 `technical.md` §3.1，
> 本文件只留盘点结论。

入选标准：需先确认数据契约再动，当前不影响行为正确性。

**盘点口径**（下次盘点照此执行）：逐类比对「旧配置项 / 旧配置文件 / 旧数据文件 /
旧数据文件结构 / 旧缓存结构 / 旧内部 API」；只有「旧版本产物能让当前版本**行为不正确**」
才算本类待办，仅「旧文件还能读」不算。

**盘点结论**：`book.toml` 缺表即视为未配置（不回落默认值）；`base.json` / `style.json`
缺文件时回落单文件 `config.json` 是显式声明的兼容形态，不是残留；`data/snapshots/`
与 `data/snapshots/` 只读、不参与构建（体积账本已并入各快照的 `manifest.json`）；`data/state/` 每次 ingest 重建，
无兼容面。

| # | 问题 | 修复方向 |
| --- | --- | --- |

### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记达预算 65% 以上、需要预留拆分方向的存量：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/ingest/chapters.py` 880 行 | 占比 97%，章节正文已按小节组拆成模块版图 / 接口坐标 / 阅读路径 / 设计权衡 / 深读要点 / 术语 / 小结 / 视角 / 检查清单九个助手（每章事实只在 `_chapter_context` 算一次），剩余方向是骨架生成与语言适配调用两段（事实块标记与刷新已拆到 `ingest/factblocks.py`） |
| `src/python/audit/style.py` 609 行 | 占比 68%，句式规则已按规则族拆开（单调 / 重复 / 段落各自成函数），行扫描与围栏判定已上提到 `lib/_mdutil`（`fence_mask()`），剩余方向是句切分 |
| `src/python/lib/_config.py` 869 行 | 占比 89%，版本与最后改动日期已抽到 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变），剩余方向是「书目发现 / 配置加载」与「路径与策略」两段。**这个文件贴着 900 行上限，不得整文件重排**：一次格式化就把它从 896 行推到 916 行并判红，抽取后也要留出同样的余量。拆分时的三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入（试过整体抽取，14 个用例导入失败） |

## 归档

- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — v0.1（2026-11-26 发布）
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — v0.2（2026-11-27 发布）
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — v0.3（2026-11-30 发布）
