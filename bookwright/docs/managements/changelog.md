# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

---

## [0.6] - 开发中（未发布）

### 变更

- 正文里的行内代码是字面量：`` `ArrayList<Table>` `` 这类含尖括号的片段不再被浏览器当成标签吞掉，HTML／EPUB／PDF 三处都会印出完整字符（`rf-179`）。

- 交付前少了两项检查也不会变绿了：`verify_pdf` 的 DENSITY 与 TEXT_LAYER 只在导入真的缺失时跳过，运行期错误照常判红（`rf-166`）。
- 一本书的配置文件只在一处被找到：五个入口不再各自拼 `data/book/book.toml`，扁平布局现在真的能读（`rf-167`）。
- 手册教人写的配置键都能通过登记表：`[editions]`、`[paths] cache/srcref`、`[cover] changed_note`、`base.json [sources]` 等十一处补齐（`rf-168`）。

- 手稿快照与产物快照可以互相认领了：`snapshot.py link <标签> <标签>…` 把同一次定稿的几份快照记成互助关联，`verify` 会核对它是否双向、伙伴是否还在；两份仍各自保留一个时刻的冻结（`rf-165`）。

- `dist/` 只留可交付物：封面统计这类「本次构建给合并稿的中间值」改到 `data/tmp/build/cover-facts.json`，构建之间可随时清空，深度清理不再需要从交付目录里挑出非交付文件（`rf-164`）。

- 台账 H2 的 `rf-163`：`weld` 阶段的一半不是焊接，是那两次全文抽取。`render/pdf_split.render_parts` 为了判断哪些面读者会翻过去，本来就读了每份分卷的每一页文本；这份文本现在随 `parts` 一起交到 `merge`（按写入时的页序），`merge_fonts(pdf_path, tables, before_texts)` 因此不必再抽一次合并件——只对改写稿抽一次，那是「改写没动字符」的证据。合并只搬页面对象，同一页在分卷里与在合并件里读回同一串（新用例钉住），所以这个「之前」侧是等价的。采用的判据同时抽成 `adoption_problem()`（页数、逐页文本、更小），抽取失败的空读法按页数不符拒绝。实测同一棵树同一份 HTML 各一次 `deliver --only to_pdf`：`weld` **53.45s → 33.15s（−20.30s）**、`to_pdf` 134.73s → 113.19s；产物 848 页、6,157,631 B，两份构建逐页文本逐字符相同，`verify_pdf` 的 `TEXT_LAYER` 仍绿、`CJK_SPACING` 0.028 不变。开关关着时（`pdf_font_merge` 缺省关）这条路径一步不走。

- 台账 H2 的两条收口（`rf-161`、`rf-162`）：①`rf-161` 的前提被证伪——`merge_fonts` 全仓只有一个调用点，日志里 `复用上次焊接 …` 与 `字体合并 …` 是同一次焊接的两行（相距 36s 的是取回程序之后的逐页内容流改写、整档重存与两端抽文本），不是两次；改的是读法：命中数成了收尾行的括号（`… 逐页文本相同（6/6 面直接取自 data/tmp/weld）`），一次交付每份 PDF 只有一行。实测 `--no-weld-cache` 138.69s／6,159,960 B 对命中 136.40s／6,157,631 B（`weld` 57.22 → 51.85s），与 `rf-160` 的 9.97s 同量级，「少 ≥50s」与「与强制重焊逐字节相同」两条验收按实测不成立。②阶段读数进日志：`lib/_stages.announce()` 一行同做三件事（打 stdout、`log.info("stage <步骤>.<阶段> %.2fs")`、放进 perf 的 sink），`stage_table()` 在命令收尾给一行逐步汇总，`logs/bookwright.log` 里因此有与 stdout 同值的 `stage to_pdf.*` 十行。

- 让 CI 在 `dev` 上真正跑起来（`rf-154`）：触发器加 `dev`；`.ps1` 包装器统一设 UTF-8（`PYTHONUTF8`／`PYTHONIOENCODING`），不再因打印 ❌ 抛 `UnicodeEncodeError`；`WAIT` 判据的 `SLEEP_HOME` 改成常量正斜杠（Windows 上 `os.path.join` 拼出的 `lib\_llm.py` 永不匹配，把合法 `time.sleep` 误判）；`file_length` 的排除目录改为两侧 `normcase(abspath())` 后比较（快照目录在 Windows 上被当成手稿扫）。另：`test_print_pdf` 的两个 `main()` 用例按「浏览器能否启动」跳过，CI 的 fast job 本来就只装包不装浏览器。

- 台账 H2 的四条收口（`rf-159`、`rf-158`、`rf-160`、`rf-157`）：①`render/verify_pdf.py` 的五段（`inputs`／`outline`／`toc-links`／`geometry`／`fonts`／`text-layer`）进 `lib/_stages`，一次 `deliver` 实测合计 11.99s 对步骤 12.17s，`perf.json` 由此拿到 `deliver.verify_pdf.*` 的中位与 p90；②交付末尾多一行阅读侧结论（`EPUB 阅读侧：已校验…`／`跳过（<原因>）——本次交付没有阅读侧读数`），因为子进程的 `[skip]` 行此前被 `make.py` 连同 stdout 一起丢掉，「没检查」才读成了「检查通过」；`scripts/bootstrap.sh --with-epubcheck`（或 `BOOK_EPUBCHECK=1`）可选把 jar 下到 `data/tmp/epubcheck/` 并打印 `EPUBCHECK_JAR`，`--dry-run` 只打印计划，缺省不装、缺工具不失败；③焊好的字体程序按「模板 + 各分卷程序摘要 + 码表」做键缓存在 `data/tmp/weld/`，命中时在收尾行里注明 `（6/6 面直接取自 data/tmp/weld）`，`--no-weld-cache` 强制重焊——实测 `to_pdf` 143.53s（强制重焊）→ 133.56s（命中），**只省 9.97s 而不是验收要求的 50s**，因为 `weld` 的大头是逐页改写内容流与两端整本抽取文本，不是 fontTools 造程序（该条的验收方向待定）；④perf 历史的每行多一个 `context`（`load1`／`load5`／`cpus`／`other_builds`），基线 note 带最新一次读数，于是「慢机器」与「慢构建」可以分开看。`rf-154`（Windows CI job）仍待处理。

- 通用性再收一道：新增 C-08，代码里不得出现派生自被分析树目录名的标识符（`h2_version`／`h2Version` 这类），名字由 `[sources]` 推导，因此不再需要把各种写法逐个列进 `book_vocabulary`（那两条已移除）。`H2_RE` 这种标题级别写法不算证据，裸名不判。另按 TUI 那次交付的日志与产物立项三条改进：`rf-158`（EPUB 阅读侧在本机永远跳过）、`rf-159`（两个校验步骤没有阶段读数）、`rf-160`（字体焊接每次重跑）。

- 通用性核查：删掉 `audit/source_refs.py` 里以源码库短名键的死回落（`h2_version`）与同名参数；`doc_drift` 的路径前缀不再写死 `h2`，改由 `[sources]` 的根目录推导；`_config.source_languages()`／`source_suffixes()` 不再回落 Java，脚手架与打包默认也不再假定语言——新书必须自己声明 `languages`，夹具随之显式声明；`book_vocabulary` 增 `h2_version`／`h2Version` 两种形态。

- `plan-37` 收口：逐章证据密度判断后不补内容（`ch9-10` 4.7、`ch6-2` 5.6 都是格式/算法叙述为主），改为把 `style.json [evidence]` 的下限从 0.4/8.0 抬到 **4.0/11.0** 作棘轮（今日最弱一章之下），段落依据率仍为 0；判断与理由写进 `docs/plan/evidence-density/`。

- `plan-38` 第二批通稿进模板：评审者致谢段与「与未来版本的兼容性」段搬进 `templates.toml [tokens]`（后者用新增的 `book.toml [project].source_upstream` 与工具自带的坐标核验脚本名，书里不再写死项目名）。至此四段通稿都由令牌产出，手稿只留 `{{ack_toolchain}}`／`{{ack_reviewers}}`／`{{source_compat}}`／`{{disclaimer}}`。手稿字节数因此下降，`content_volume` 基线按该提交重记（接受 11 项收缩，合并稿体积不变）。

- 台账 H2 的六条收口（`rf-149`、`rf-150`、`rf-151`、`rf-152`、`rf-153`、`rf-155`，各有用例或实测）：`render/epubcheck.py` 的读数不再跨交付生效——`record()` 先删旧摘要，摘要里记下 EPUB 的 `mtime`+`size`，`judge()` 拿摘要自己的文件名去同一交付目录比对，于是「没跑过」与「跑了但描述的是另一份文件」分开报；`lib/_stages.py` 的阶段名必须是单个不含空白的词，写错当场 `ValueError`（此前那一行被 `parse` 静默丢弃），并删掉无人调用的 `Timer.total()`、给 `paused()` 补上脚本化时钟的用例；`audit/version_consistency.artifact_text()` 与其四条用例删除；`ingest/languages/java.py` 的 import 前缀改由 `[sources].package_prefix` 推导，`check_architecture` 增一条「适配器不得写出所分析树的名字」（`com.example`／`com\.example`／`com/example` 三种写法都判）——此前词表按整词匹配，转义写法正是这样漏过去的。`rf-155` 只出结论：三次 `to_pdf` 137.84／143.96／142.94 s，方差随 load average（0.76 → 2.09）落在 `weld` 与 `render-parts` 两段，不改代码。
- 评审与本轮核对里「已知未认领」的事项全部立项：`rf-149`（`dist/epubcheck.json` 不随 EPUB 失效）、`rf-150`（阶段名含空格被静默丢弃）、`rf-151`（`_stages` 的死代码与测试缺口）、`rf-152`（`artifact_text()` 成死代码）、`rf-153`（适配器里的书名字面量，既有问题）、`rf-154`（Windows CI job 从未执行）、`rf-155`（`to_pdf` 方差有读数未解释）。

- `templates.toml` 增 `[tokens]`：整段通稿（致谢的工具署名、文末免责声明）从手稿搬进模板，手稿只留 `{{ack_toolchain}}`／`{{disclaimer}}`，段内 `{tool}`／`{tool_zh}` 取自 `lib/_version.py`。这样「书里不出现工具名」与「致谢里署名」不再冲突，换语言只改模板；模板缺项时合并稿残留令牌并判红。`plan-38` 记后续候选（兼容性段、阅读指南开篇、评审者致谢段）。

- `to_pdf`／`print_pdf` 按阶段计时：`lib/_stages.py` 定义 `stage <name> <s>s` 行与 `Timer`，各阶段收尾打一行，`make.py` 读回并以 `deliver.to_pdf.<stage>` 写进 perf 窗口。本书一次实测：browser 18.98／render-parts 35.27／merge 0.35／**weld 61.51**／outline 23.98／toc-links 3.52／text-layer 7.45／compress 1.12（合计 152.18s 对步骤 152.91s）——方差第一次可归因。
- `pdf_cjk_spacing_max` 从 0.05 收到 **0.042**（实测 0.028 × 1.5），`--record-cjk` 拒绝高于上限的值；印刷版仍按「记录值与上限中更紧的一条」判。
- EPUB 增加阅读侧验收：`render/epubcheck.py` 把 `epubcheck` 的结论写成 `dist/epubcheck.json`（只对 `error` 判红），`make.py` 新增 `epub_check` 步骤；缺工具时报一行跳过、不失败。
- 版本门禁的「书里不得出现工具名」放宽到只禁正文与封面：致谢里的一次署名是常规做法，门禁改为跳过 `## 致谢` 一节（封面仍严格）。

- 比对结论立项：`rf-146`（`to_pdf` 方差无阶段读数：同一 HTML 四次 80/134/161/187s）、`rf-147`（CJK 空格比棘轮未按实测收紧，0.028 对 0.05 上限）、`rf-148`（EPUB 无阅读侧验收，未接 `epubcheck`）；`plan-37` 逐章证据密度对齐（坐标密度差近 8 倍，`[evidence]` 三项下限仍是 0），带 `docs/plan/evidence-density/` 的设计与步骤。减表与印刷版页数已由 `plan-35`／`plan-36` 覆盖，不重复立项。

- 文档补齐并加门禁：`folder.md` 补 5 个新用例模块与 `lib/_mdtable.py`、`dist/preview/`；`scripts-and-reference.md` 补 6 个此前只存在于磁盘的脚本（`check-quick`／`check-code`／`check-docs`／`check-tests`／`check-churn`／`run-long`）；`testplan.md` 的「产物稳定性」补上每页行数／正文 pt／行距系数三项读数、「交付速度」补上 `p90`。`test_meta_taxonomy.py` 增两条守卫：每个用例模块必须出现在 `folder.md`，每个 `scripts/*.sh` 必须出现在参考表。

- `--preview` 每次写之前清掉上一份（`_clear_preview()`）：交付目录有人按保留期清，预览目录此前没人管，两天积到 15 MB。`perf_baseline` 的读数增加 `p90`（每步一条）并写进基线——同一份 HTML 的 `to_pdf` 实测在 161–187s 之间摆动，只记中位看不出尾部。两项分别补了用例。
- 台账新增两项计划（`plan-35` 减表、`plan-36` 印刷版页数与密度的取舍），各自带 `docs/plan/<主题>/` 的设计与步骤；`rf` 侧两项（`rf-144` 预览目录无保留期、`rf-145` 交付耗时方差不可见）在同一次提交内立项并修复。

- 环境变量有了登记表（`technical.md` §3.4）与门禁（`test_env_registry.py`）：代码里读到的每个 `BOOK_*` 都必须在表里，新增一个而没登记即判红——此前 `BOOK_DIST_SUBDIR`／`BOOK_PDF_FONT_MERGE` 这类新开关无人登记。
- 用例自审：修掉三处同义反复的断言（`_stamp` 与自身、`sha256` 与自身、缓存指纹与自身），改成对常量/摘要的断言；`_fixture.test_env` 改名 `child_env`（它是夹具helper，不是用例）；补 `pdf_font_merge.enabled()` 的四个用例（配置与 `BOOK_PDF_FONT_MERGE` 的优先级），顺带把该文件的覆盖率拉回基线之上。

- 交付的两个一次性开关：`make.py deliver|print --no-font-merge` 跳过本轮的字体焊接（`BOOK_PDF_FONT_MERGE` 传到子进程），`--preview` 把产物写到 `dist/preview/`（`_config.dist()` 认 `BOOK_DIST_SUBDIR`），因此不进 `versions`／`stability`／`content_volume`。实测：`--preview --no-font-merge` 94.3s / 8.62 MB，带焊接 204.9s / 5.88 MB，页数同为 849。

- `CLAUDE.md` 增「发现问题就立项」：新功能/新能力进 `plan.md`（`plan-N`），缺陷、自审发现、文档与代码不一致、性能回退进 `review-findings.md`（`rf-N`），先立项再动手，做完把结论写回同一条；同节记下命令一律用 `bookwright/.venv/bin/python` 的理由（本机无 `python`，`python3` 是系统解释器，`make.py` 存在 `.venv` 时会拒绝它）。

- 发布清单从 `dist/` 移到 `data/releases/release-<版本>.json` 并入库：它是发布证据（版本、书/源码上下文、commit、五份产物的字节与 SHA-256），而 `dist/` 可再生、`logs/` 会按保留期滚动删除——放在前者会被 `rm -rf dist` 丢掉，放在后者会被当成垃圾清掉。`manifest_path()` 只算路径，目录由 `write_manifest()` 在写入前创建。

- 表格列宽可自适应（`lib/_mdtable.py`，默认**关闭**）：按「每列最宽单元格的显示宽度」算占比（中文记两列），夹在 `style.json [quality]` 的 `table_col_min_pct`／`table_col_max_pct` 之间再归一到 100%，列数与区间冲突时按列数撑开或收窄；列数达到 `table_fixed_from_cols` 才输出 `<colgroup>` + `table-layout: fixed`，且折行规则只作用于固定列宽的表。**实测代价**：本书开启后标准版 849 → 965 页（+13.7%）、印刷版 831 → 858 页，因此保持关闭——想用的书要先量自己的页数。另：印刷版渲染用的 staging HTML 从 `dist/` 移到 `data/tmp/`，被强杀的构建不再往交付目录里留文件。

- 构建不再改手稿：封面两张标题、五格源码统计与「源码变更」都成了令牌（`{{display_title_en/zh}}`、`{{source_version}}`、`{{source_files}}`、`{{source_lines}}`、`{{test_files}}`、`{{test_lines}}`、`{{source_total}}`、`{{source_changed}}`），`cover.py` 只把值写进 `dist/cover-facts.json`，`render/merge.py` 合并时先重建内容概要块再回填令牌；前言概要也不再由 `cover.py` 写回。`version_consistency` 比较前先解析令牌，量不到的值保持令牌并因此判红（不填 0）。
- 文本层只提取一次：`lib/pdf_pages.cached_page_texts()` 按「路径 + mtime + size」缓存整本页文本，`lib/metrics.pdf()` 与 `render/pdf_text_layer` 共用它，文本层修复／`verify_pdf`／`verify_print` 因此读到同一份数据；文件被重写即换键，坏缓存重算，只读检出仍能测。
- `CJK_SPACING` 加棘轮：`data/baselines/cjk-spacing.json` 按版记已接受值（`pdf` 0.028、`pdf-print` 0.019），上限取「配置上限」与「本版已接受值」中更紧的一条并写明是哪条在判，`--record-cjk` 重记。此前焊接把该值从 0.017 抬到 0.028，仍在 0.05 的线内，没有棘轮就无人察觉。

- 交付速度进基线：`lib/_perfhistory.record()` 成为滚动窗口的唯一写入者，`make.py` 把一次 `deliver`／`print` 的逐步耗时写进同一份日志（键名带命令，`deliver.to_pdf` 与 `print.print_pdf` 不共键），`perf_baseline` 委托它写入、TOTAL 改为按模式取中位。此前 `perf.json` 只记 `lint`／`fast-gates`／`gates`／`tests`，一次把交付时间翻倍的改动在门禁上完全隐形。
- `audit/stability.py` 的产物读数增加排版三项：每页行数、正文 pt、行距系数（PDF 行取 `lib/pdf_layout.measure()`，容差 5%，比较改浮点），基线按当前产物重记——印刷版 831 页 / 9.7pt / 1.46、标准版 849 / 12.0 / 1.375，页数一动就能指到是字号还是行距。

- `structure.py` 的 P2 段改成真正的「只报告」：结果记进 advise 列表、打印 `WARN`、不进退出码。此前它按 `results` 计入退出码，`make.py check` 默认跑全量（`--gate-level p2`），于是一条 P2 建议就能让整步失败——与 `testplan.md` §2.1「P0/P1 阻塞，P2 只报告」和 `content-quality-policy.md` 的分级相反。判据没变，变的是「建议」与「阻塞」的边界；`--json` 输出多一个 `advisories` 字段，汇总行多一行 P2 读数。
- 用户文档内部对齐四处：`how-to-use-cli.md` 把「启动器**优先**使用 `.venv`」改成「只用」（与 `faq.md`／`scripts-and-reference.md` 一致，并且它指向的 `how-to-config.md §6` 已不是依赖安装那一节）；`faq.md` 把「阈值/预算/词表在 base.json（**源码树**…）」里的源码树挪回 `book.toml [sources]`；`how-to-use-tui.md` 删掉「`bookctl` 等价于 `launch.sh tui`」——`bookctl` 是动作分发器，不带动作时打印用法，TUI 只由 `launch.sh` / `launch.ps1` 起。
- `how-to-config.md` 按**两种身份**重排：§1 书籍配置（`book.toml`：身份、路径、读哪棵树、章节结构与 H1、必备小节、封面行名、令牌、版本、编辑风格档、书级 LLM、书级数据文件）与 §2 基础配置（`base.json`：分析口径、基线路径、门禁阈值与预算、PDF 侧开关、版式与字体、并发与超时、本书专有项）分开成两章，每项都写「决定什么 / 不写或改错会怎样」；`style.json`、语言包、LLM、验证、三版本顺延为 §3–§7，`folder.md` 与 `how-to-write.md` 的 `§3` 引用随之改指新节号。`how-to-new-book.md` 的四份文件表补上 `base.json` 并说明换书只换前三份。
- `config-schema.json` 补登记三个真的被读、此前却会被判 `UNREGISTERED` 的键：`toolchain.font_stack_sans`、`toolchain.font_stack_mono`（`render/html_shell.py`）、`toolchain.pdf_type3_max`（`render/verify_pdf.py`）——手册让读者改字体栈，登记表却不认这个键。
- 管理/用户文档按代码现状校一遍：`plan.md` 里已完成的两项（目录更名、字体子集合并）从待办移到「已完成」，概述的项数与分档跟着改；`[sources].src_main` 归位到 `book.toml`（`base.json [sources]` 只留分析口径）；`DESIGN-TUI.md` 的脚本化示例改成 `launch.sh`（`bookctl` 没有 `tui` 动作）；「约 100 秒」这类硬数字换成 `check_runner --estimate` 的实测（P0 现值与旧文案差约四倍）；`technical.md` 与 `CLAUDE.md` 关于「变更日志段随 TOOL_VERSION」的说法改为实际流程——当前段写正在开发的下一版，发布时迁出。
- 覆盖率门禁此前两档都过不去：`coverage_min_per_file`（90%）对每个文件都生效，而 `stability.py`、`pdf_text_layer.py`、`pdf_size.py`、`pdf_font_merge.py` 这些模块余下的行只有真跑浏览器或 PDF 才走得到，单测写不出来；`data/baselines/coverage.json` 又是空的，棘轮那半从未生效。两个判据现在分工：登记过的文件只许涨不许跌，没登记的文件（新模块）必须达到固定下限；`--update-baseline` 登记时跳过下限判定，否则基线永远记不上。快档与 `--full` 现在都绿。
- CI 增加 `windows-latest` job：跑 `bookctl.ps1 help` 与 `check.ps1 p0`，用 `BOOK_ALLOW_SYSTEM_PYTHON=1` 走严格解析的显式出口。`.ps1` 包装器此前只有「与 `.sh` 成对」的静态断言，从没被真正执行过；这一步把 P0 档在 Windows 上的可运行性变成证据。
- `audit/doc_drift.py` 的 `deliver_steps()` 一直返回空表：它找的是 `'deliver': (...)`（单引号），`make.py` 的 `GROUPS` 早已改成双引号，正则再也匹配不上，于是「文档引用的交付流水线要与编排器一致」这道检查空转。正则改成接受两种引号，现在读出 `to_pdf, verify_pdf, to_epub, verify_epub, archive_release` 五项，文档侧无一漂移。
- `test_scripts_cross_platform` 的两个包装器清单跳过 `_` 前缀（共享代码不是包装器），与新加入的 `_python.sh` / `_python.ps1` 一致。
- 解释器解析收成一处：`scripts/_python.sh` / `_python.ps1` 被九个 `.sh`、九个 `.ps1` 引用，`.venv` 优先、`$PYTHON` 可显式覆盖；两者都没有就报错并提示 `bootstrap`，只有 `BOOK_ALLOW_SYSTEM_PYTHON=1` 才退回 `python3`。此前每个封装脚本各自 `[ -x ] || python3`，`.venv` 缺失时静默换到另一个解释器——它的依赖版本不同，跑出来的门禁结论说的不是这棵树；本机 `src/python/` 里积下的 355 个 `cpython-313.pyc` 就是这么来的，已清掉。`audit/check_architecture.py` 的脚本命名规则随之放行 `_` 前缀（共享代码，不是入口）。
  PowerShell 侧同规则，但本机无 `pwsh`，未在 Windows 上实跑过。
- `ingest/chapters.py` 拆到 900 行以内：章节正文（九组小节、习题与术语块、`render_chapter`）迁到 `ingest/chapter_body.py`，原文件只剩驱动那半；`style.json [limits] sources` 上限随之从 900 调到 1000，`file_length.py` 的缺省值与文档同步。
- 拆出来的模块改用 `lib._lazy` 的配置绑定、章节表按调用读取：此前把 `_spec_table()` 冻结在模块导入时，进程内换书（测试夹具、TUI）读到的是上一本书的章节表与术语表。`lib._lazy` 的注释早已记下这个坑，`audit/check_architecture.py` 也拦同类代理类，这次是拆分把它重新引了进来。
- `render/pdf_font_merge.py`：字的码超出该部分字形程序时不再 IndexError。跳过的码计入结果并写日志——文档承诺「Never raises: a failed pass must not fail a build」，此前一个 CMap 名了程序没画的字就让整轮合并炸掉；`test_render_pdf_font_map` 里两处据此转绿，其中一处原本只在缺 pikepdf 的机器上通过（现在显式关掉焊接开关再比字节）。
- `data/baselines/stability.json` 按当前产物重记：PDF 9.03MB→6.16MB、印刷版 9.11MB→6.24MB，页数 849/831。漂移来自更早的字形焊接生效，基线一直没跟上，不是这一轮的改动。
- `CLAUDE.md` 只留这一层才知道的判断（仓库范围、验证花费、委派节奏、编辑边界），复述 `testplan.md` 的档位与耗时表、`technical.md` 的版本表、`folder.md` 的目录清单改为一行索引；`check-full` 的定位改回 testplan 的「合入前」口径，长命令一律经 `run-long.sh` 起后台，适配器清单补上 `c`。
- 工作约定文件 `CLAUDE.md` 从仓库根迁入工具链目录，正文里的路径换成工具链目录的相对路径（源码树写成与之平级的 `../h2/`）；`audit/traces.py` 与 `audit/doc_drift.py` 读的文档集随之指向新位置，两部门禁对这个文件的路径与脚本检查不再依赖仓库根。
- 类型检查配置 `pyrightconfig.json` 同样迁入工具链目录，键值改成该目录内相对路径；`audit/typecheck.py` 改以工具链目录为工作目录调用 pyright——pyright 只向上找配置，从仓库根跑会看不到目录内的这份。`bookwright/` 因此不再依赖上级目录里的任何配置文件。

- 覆盖率门禁从 `make.py` 搬进 `lib/_coverage.py`，`make.py` 同名再导出：999 行降到 788 行，预算 1000 下留出 212 行余量，后续改动不必先拆文件（`rf-169`）。

- 同一件事只留一个家：覆盖率基线的路径、每步超时预算、代码里的回退值各收敛到单一读取方——`audit/health.py` 不再自拼基线路径（`--edition` 下两种读法读的是同一个文件），超时按「门禁」与「套件」两种含义各一个配置键，三个回退值与打包默认值对齐后只声明一次（`rf-170`／`rf-172`／`rf-173`）。

- 配置键必须读得到、登记得上、真有人读：文档门禁改经 `[paths] docs` 读目录树，四个只在代码里的 `[toolchain]` 阈值写进 `base.json` 并进登记表，`prose.tone`／`prose.audience`／`_schema.version`／`_schema.note` 这些没人读的键删掉，`BOOK_WELD_CACHE` 进环境变量登记（`rf-171`／`rf-175`／`rf-178`）。

- 打包后缀表不再落后于适配器注册表：新用例从 `ANALYZERS` 推出各语言的主动后缀，与打包表、脚手架表逐键比对，注册一个新适配器就让缺项变红——顺带发现打包表漏了 `c`，已补（`rf-174`）。

- 两处重复实现收口：`doc_files()` 移到 `lib/_docfiles.py` 由两个门禁共用，`verify_pdf` 的两份基线信封改走 `_baseline.save_at`（`rf-176`）。

- 子检查崩了不再读成「没问题」：`structure` 的 Style Check 子过程起不来时记成通过、告警数又按一个 `audit/style.py` 从不打印的格式去解析，于是永远报 0；现在子过程失败判红、计数按真实收尾行取，`structure` 目前报 7 条 WARN（`rf-177`）。

- 台账新登记 `rf-180`：夹具书跑完后 `lib._config` 可能停在一个已删除的临时树上（清理只丢弃模块，导入期就绑定模块的对象仍握着旧 `_ACTIVE`），本轮新用例因此由绿转红过一次，修法待定。

## [0.5] - 2026-12-02

### 变更

- 版式默认值从代码搬进数据：`lib/_defaults/layout.json` 用命名档位（`reading`／`compact`）给出全部 `layout_*` 键的缺省，书用 `[toolchain] layout_profile` 选档位、再逐键覆盖，未知档位按配置问题报出而不是静默回落；`reading` 与原先的取值逐键相同，本书两份产物一个数都没动。
- 测试档提速：`tests` 步按机器自适应并行（pytest 按文件分派到 `min(CPU−1, 4)` 个进程），没装 `pytest-xdist`、可用 CPU 不足 4 个或 `test_workers` 写 1 时发出的仍是原来那条串行命令；新键 `test_workers`（`0` 自适应）。本书快档实测 103s → 29s（3,337 条用例，四轮全绿）。`order` 两遍保持串行：它量的是同一进程里的顺序依赖。
- 发布链路提速约一半（570s → 276s，`--force` 全量）：`p2` 的独立步骤改为分相位并行（`build` → `{lint, gates}` ∥ `{tests, order}` ∥ `{slow}` → `deliver`）；`order` 复用 `tests` 写下的 junit，只跑逆序一遍；同 HEAD 干净树上通过的 `p1` 可顶替 `p2` 的 `lint`/`gates`/`tests`。
- 复用窗口必须自证：运行记录写明产出了哪些产物，缓存只在文件仍在且不早于那次运行时生效；`write_manifest` 遇到缺产物抛错（退出码 2）而不是静默跳过。
- 引擎拆分：`check_runner.py` 按「策略 / 执行 / 运行记录」拆成三个模块（新增 `check_record.py`、`check_lanes.py`），入口行为不变。
- 台账纠正：两份 PDF 的对象账按「从 `/Root` 出发的可达性」重测——印刷版 26 个 Form、标准版 7 个 Form **全部可达**，两文件里唯一不可达的只有对象流、xref 流与 info 字典，因此不新增任何清理步骤（`render/pdf_size.shrink` 已收集真正不可达的对象）；原先「19 个不可达装饰」的判据作废，那 19 个是逐章横幅的渐变软掩码，印刷版比标准版多出的 82 KB 是它自己的版面载荷。统一章首横幅另立一单待审批，本版未实现。
- 印刷版的章首横幅改成一份共享对象：新增 `render/pdf_shared_forms.py`，在交付链末端把「画的是同一件事」的 Form XObject 收成一个、各页资源改指向它（比较前按被引用对象的摘要重命名资源名，`/BBox`、`/Matrix` 或资源不同的不并），本次交付 Form 26 → 11、对象 3,970 → 3,940、9,214,640 → 9,208,964 B，829 页与 657 条大纲不变，`verify_pdf --print` 绿、整份文件逐页栅格逐字节相同。
- 字体子集合并可用：`pdf_font_merge` 打开后，合并期把各分卷的字体程序焊成每面一份，双版各量一次：程序 152 → 6，程序存储各减 2.51 MiB，整档 9,038,744 → 6,161,311 B、9,114,572 → 6,244,827 B（各 −2.74 MiB），页数 849 / 831 与 657 条大纲逐条不变，逐页抽取文本 849/849、831/831 逐字符相同。上一轮唯一卡住它的「任」后多一个空格，根因不是 `/W`：改写给「任」分了码位 0x0020，而一个字符集里没有空格的字体面会被阅读器把 0x20 当成空格计宽（pypdf 的 `space_width=200.0` 回落），越过字距阈值就补一个空格；现在 0x20 只给 `/ToUnicode` 是空格的字符，其余字形跳过该码，焊出的程序里留 `.notdef` 占位。开关在本书的 `base.json` 打开，工具链缺省仍为关。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — v0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — v0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — v0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — v0.4
