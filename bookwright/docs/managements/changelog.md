# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.8-dev]

### 新增

- 主菜单的四个写操作（`3`–`6`）确认缺省为 Y：按了那个键已经表过态，提示变 `[Y/n]`，回车即开工；`n` 或 Ctrl+C 仍然是否，`2` 的 LLM 重写提示照旧缺省 N。

- 基线文件自报读数：`gate` 改为 `gate.reading`（`readability.warnings`／`readability.edge_alignment`、`content_contract.figure_refs`／`figure_citations`），写入方同步；`manuscript/baselines.py --check` 增三条断言——名字唯一、点名的读者真的读、目录里没有没人认领的文件；另加一条「同一个量被两个文件记录」的重叠报告（只报不判红）。
- 图的三句话可派生：`manuscript/figures.py --derive <图号>` 从围栏的 `示意：`／`源：` 行给出图注、引用句、簇桥接句三份草案，每份先用对应门禁的谓词判过再打印；作图侧写声明行时打印同一个建议图注。
- `ch11-12` 的二十块「本节速览」空壳全部换成本节内容的图，`baselines/placeholders.json` 清空。
- 图注全部定锚：89 张里 81 张改写为它真正拥有的图体（`captions` 0 违规、`TOPIC` 0，基线 604 → 450 键）；余 6 张是图体画错了节，转缺陷项按画图修。
- 两个算法章落到真实符号上：`ch6-2` 符号/千行 11.0 → 21.4、坐标 5.4 → 15.7；`ch6-3` 13.9 → 22.0、11.2 → 17.4；代码占比反降，`[evidence]` 下限按新的最弱章上调到 16.5／6.5。
- 框线列对齐成了命令：`manuscript/align_boxes.py` 只搬空白（墙差一列时把空格从格内搬到墙外），`--check` 与 `readability` 逐文件一致，每文件棘轮只许降。
- 批量改写成了命令：`manuscript/rewrite.py` 一条命令四个子任务（拆句、裸引用、图注派生、占位定位），每个子任务声明「改完要重跑的门禁」并打印出来。
- 写前校验有了第一处接线：`lib/write_checks.py` 的 `Check(name, judge)` 注册表提供「落盘前判形状、不通过不写并给行号」，`manuscript/rewrite.py` 的 `--write` 走它；其余写手（`figure_provenance`、`diagram_assets`、`apply_proposal`）仍直接写盘，接进来留给后续。起草侧段落不带事实包里的符号或 `file:line` 即丢弃。
- 三条书内声明成一条门禁：`audit/check_architecture.py` 的 `BOOKLITERAL` 判章节名、模板句、图号，值全部取自 `book.toml` 与手稿，占位符 `ch1-topic.md`／`图 X-Y` 是唯一允许的写法；判据与它读的三份声明搬进 `lib/_bookdecl.py`，门禁只留调用。
- 棘轮判定只剩一处：`placeholders`／`asset_orphans`／`unfenced_samples` 三份逐字相同的 `judged()` 收进 `lib/_baseline`；`baselines --check` 的 `KNOWN` 登记新基线 `figure-orphans.json`。
- 四份判据回到一处：正文块解析、引用形式、模板词组、图注长度与动词表从 `manuscript/rewrite.py` 搬进 `lib`，`rewrite --check` 与对应门禁读同一个定义，不再各存一份默认值。
- 产物读数按新版重记：标准版 `CJK_SPACING` 0.028 → 0.033、印刷版 0.019 → 0.022、`stability` 的 EPUB 字符与 PDF 每页行数按新产物重记（都是内容增长，不是版式退化；配置上限 `pdf_cjk_spacing_max` 未动）。

- 两个新判据：`audit/asset_orphans.py`（没有任何图片行或基线认领的图源）、`audit/unfenced_samples.py`（围栏外会印成正文的样例块）。
- 占位空壳成门禁：`audit/placeholders.py` 按两条路径判——书内可声明模板句，否则看结构指纹（有 `│`、无 `┴├┤┼`、每行≥2 格须有箭头、格内标签 ≤6 字且 ≤8 个、画行之后无无框内容行、格内无标识符与 `path:line`）；存量进 `baselines/placeholders.json` 只减不增。
- 相邻标点成判据：`style_rules` 的 `PUNCT` 规则判 `：。`／`。。`／`！！`／`？？`／`，，`／`；，`／`：，`，`……` 合法；`：。` 单独一条消息，因为那正是「拆句拆到一半」的形状。
- 图注多一票：`captions` 把图注与它所在 `###` 小节标题比词，判据成了「邻图为否 + 本图体或标题至少一方为否」；`[captions] topic_section_min` 可配，标题这一票在词表不相交时休眠。字面的「三选二」在这本书上会误报 44–65 次。
- `tmp` 有了保留期：`[tmp] retention_days`（缺省取归档的 45 天），构建开始时清两处 `tmp`，只删普通文件与本次清空的目录，`dist/`／`state/`／手稿／`cache/` 永不进入；`weld` 按「写入与读取取晚」判龄，命中即续命。
- 书目录归属成门禁：`audit/book_layout.py`（`book_layout` 步骤，toolchain 类）按每本书自己的
  `book.toml [paths]` 判它根下的顶层条目，解析到书根之外的条目不授予白名单；运行日志归树，
  书目录里出现 `logs/` 一类未声明条目即判红并列出允许集。

- 图注与图体必须同指一张图：`audit/captions.py` 增 `TOPIC` 判据，比图注与本张图体、
  以及相邻两张图体的词语重合（阈值 `[captions] topic_min_overlap` / `topic_margin`），
  图注写给邻图的判红；存量 121 张进该书的 `baselines/captions.json` 只减不增。
- 代码密度成门禁：`audit/code_density.py` 复用 `evidence.py` 的量具，判每章符号/坐标密度棘轮
  （只许升）与代码块占比上限（`[toolchain] code_share_max_pct`），基线记 12 章。
- 印刷版宽块按块自缩：`layout_print_fit_blocks` 让超宽的清单/表格在 `@media print` 里取一个
  刚好放进栏宽的字号（清单按字形量宽，表格另计单元格内边距），不再整章被 Chromium 缩小；
  缩到可读下限仍放不下的块在构建日志里点名。
- 摘录头可写方法名：`content_depth` 认 `路径:方法` 头并按方法体逐段比对，附录类摘录因此
  进入漂移检查与读者侧解释率（附录 A 由 0/0 变为 8/8）。
- 分片缩放有了下界：`audit/pdf_part_scale.py` 读 `state/pdf-part-scale.json`（渲染时从页面变换量出的
  每个 chapter part 的缩放），逐个 part 判它有没有掉到 `base.json [toolchain] pdf_part_scale_min`
  （打包默认 `0.95`）以下；低于下界的 part 按 `baselines/pdf-part-scale.json` 的**每手稿文件**
  `worst` 棘轮——记过的深度通过，没记过或比记过的更深的判红，失败行点出 part、读数和该看的元素类
  （表格是唯一会把整章缩下去的一类）。`--update-baseline` 只许收紧：更深的读数整份拒绝写入，不再缩的
  文件从基线里删掉；本书当前的存量是 7 个 part（第2章 0.772、第3章 0.9971、第6章 0.7801、第7章
  0.6667、第11章 0.9232、附录 A 0.7899、附录 B 0.8793，其中第3章与第11章已在下界之上）。前置件
  （封面与印刷目录）不是章节正文，只报读数不判；本书还没交付过时这一步跳过并说明。
- 图的宽判据成门禁：`audit/figure_members.py --wide` 把围栏里的词按两条读法并起来查源码树的词表
  （词表与文件后缀都读 `[sources]`，换一门语言的书不改代码）：其一是带内大写、不是全大写的词（反引
  号与否、是不是调用都算；`MVCC`、`ACTIVE` 这类是图的用词，不是名字）；其二是前缀读数——围栏里任一个
  ≥5 字符、树不拼写却恰好是树里某个标识符开头、且紧贴框墙的词（完整标签不算），`Colle` 切自 `Collection`、`Isolat` 切自
  `Isolation` 这种没有内层大写的残片只有它看得见。减去树里已有的词后分两类：树中有标识符以它开头
  的记 `truncated`（盒子比名字窄，读者看到源码里不存在的名字），其余记 `absent`；读数按
  `baselines/figure-wide.json` 的每文件 `{wide, truncated}` 棘轮，两项都只许降，`--wide --gate`
  任一上涨即判红（`figure_wide` 步骤进内容门禁，`--wide --update-baseline` 写回；两个开关都要
  `--wide` 同行，且不能同时给；读不到源码树时不判——空词表会把图上每个名字都报成不存在）。
  这本书重记后的读数是宽 21 个、其中被盒宽切断 12 个。
- 修框不再造出半个名字：`manuscript/repair_boxes.py` 的候选列遇到词内列改取整词边界（`_cuts_word`，
  取该列之后第一个不落在任何一行名字内部的词尾），会切断标识符的那种“修边”找不到可站列时不写回，
  并在 `--json` 的 `refused` 里报出来。
- 架构门禁看得见注释里的源码树文件名：`check_architecture` 的 `SOURCEFILE` 判据扫
  `src/python` 全部注释与 docstring，命中带 `[sources].suffixes` 字面文件名的行即判红（后缀只算书
  声明的语种，只有 `ingest/languages/` 的适配器例外；本仓库自己的文件不算——按模块自身位置取
  `src/`、`scripts/`、`.githooks/`，测试用的样本树仍是别人的树，不在此列）。
- 图的重生成：`manuscript/diagram_assets.py --regenerate [--target] [--form svg|ascii]`，两种形态共用
  `lib/_mdfigures.owned_fence(caption)` 定位围栏；ascii 侧把图重锚回图注之下并保留图片行与兜底标记，
  改动一次生成器即可整批重写，跳过项带原因（`plan-42`）。
- 图的出处：`audit/figure_facts.py` 按 `<!-- 源：file:start-end -->` 逐成员核对图与源码——声明的
  字段与方法要么在图里，要么在该图的 `省略：` 行上；`--require-provenance` 依
  `book.toml [figures].provenance_required` 逐章收紧（清单为空 = 没有章被判，已有出处的图照常
  核对）。`manuscript/figure_provenance.py --report|--propose|--apply` 数出处、列每张图能推出的
  候选、只写唯一的那些；候选只读图注、图注上方那段与图注下的导语（`plan-45`）。
- 交付的图不再多一行注释：出处/省略/示意声明行在 merge 的唯一一处剥掉
  （`lib/_mdfigures.strip_statement_rows`），图形资产与印刷版由同一判据决定哪些行是图；
  图注下方的围栏判定只剩 `FIGURE_FENCE` + `drawing_fence()` 一处。
- 图的出处工具不再写到书里没打开的文件（`chapters()` 只取章节），`--target` 零匹配报出模式并
  退出非零，`--paths` 从动作变成 SVG 写法的选项并补上空图拒不落盘的边界。
- 围栏的稳定身份：每块 `text` 围栏在围栏内携带一行 id，有图注的用图号，没有图注的用按内容算出的
  slug（`lib/fenceids.py`）；`manuscript/fence_ids.py --check|--write|--move` 写入、校验、按 id 搬动，
  搬动只改位置、拒绝会改变 id 集合或图注归属的操作，重编图号时 id 行随图号一起改写。手稿已整批盖章，
  这道检查作为 `fence_ids` 步骤进内容门禁（`rf-264`）。

### 修复

- 印刷版的表格不再缩字号，改为在单元格里断行：`render/html_shell.py` 的 `@media print` 给 `th, td` 加
  `overflow-wrap: anywhere`，`render/to_html.py` 不再给表算 `--print-fit`（清单的按块自缩不变，
  `lib/_mdtable.py` 的 `fit_cells`／`fit_box_px` 随之删除），列宽份额改为「先按上限冻结、再把低于下限的
  列抬起来」，`style.json [quality] table_fixed_from_cols` 从 5 回到 3 —— 上次 5 → 3 涨的那 11% 页是
  等分份额造成的：现在第7章那张 4 列的调用链表份额是 36/36/8/20（原来是 25/25/25/25）、附录 B 的
  3 列表是 10.5/45/44.5，两张表都落在栏内（`lib/layout.py` 的 `print_text_fit_overflows` 对表格改按
  最宽不可断段判超宽，`lib/_mdutil.widest_run` 是那一处的唯一读法）；页数是否下降待构建复核（`plan-59` 动作②）。

- 同一判断不再写两份：`align_boxes.nearest()` 只向 `lib/boxgraph.nearest_wall()` 取下标，墙的判断只剩一处；桥接句词表由 `write_checks.bridge_hints` 按 `[clusters].min_figures` 生成，量词与动词各只定义一次，写出侧任何张数下的句子都会被判定读作桥接；`manuscript/figures.py` 的 CLI 按 `check_wiring` 的判据登记为按需工具。
- 配置登记表跟上搬动后的读者：`toolchain.book_vocabulary` 与 `figures.template_phrases` 指向 `lib/_bookdecl.py`；`audit/asset_orphans.py` 的注释不再声称 `links.py` 有一条它没有的规则（`.svg` 是本门禁自己的范围）。
- `stability` 的 `chars`／`cjk` 口径写清：逐字符计渲染后全文、围栏内（图与代码块）在内，判「正文是否变长」改看 `prose_chars`；`audit/stability.py` 的重记文案同步成同一句，避免下次 `--update-baseline` 把口径写回旧文。
- 四份中文标点集合归语言包：句末／子句／行末三类收进 `data/language/*.json` 的 `punctuation` 段，`lib/_mdutil` 提供唯一读法，原先五个站点七个调用成书与门禁都改读它；判为「不是标点集合」的四处（正文行尾、断句边界、图注折行点、可读性）保留并写明理由。
- 印刷版整章缩放开始点名成因：`pdf_part_scale` 对每个低于下限的 part 列出仍超宽的块（种类、行号、几倍栏宽），无块时写明「块级适配已到顶」；`pdf_split` 的告警不再只说「几个分部未计入」，而是逐条点名并给出原因（空分部／变换读不出）。
- 产物的棘轮失败时给出下一步：`verify_pdf` 的 `CJK_SPACING` 失败行现在附带「本次判的是哪次构建的哪一版产物」与可直接复制的 `--record-cjk` 命令（print 版自动带 `--print`）；`stability` 漂移时同样打印 `--update-baseline`。命令里的解释器与脚本路径取自当前进程，不写死任何书或仓库。
- 六张「图体画错节」的图归位：附录 A 的两处互换解开并让 §A.3.8 取到 `A-20`，`5-30` 的正逆序对照回到自己名下，`6-78` 改画策略优劣对照（原流程的 `N≤10/20` 与源码 `MAX_BRUTE_FORCE_FILTERS=7` 矛盾）。
- `图 A-17` 不再点名树里不存在的 `parseKeyValue`：改为描述读取 footer 四个键值，并补 `示意：` 行。
- 打包默认跟上这本书：补 9 个键（三处 caption 主题阈值、历史与形状阈值、两个门限），并把新书的 `captions` 容差从 30 收到 0（新书没有历史存量）。
- `captions` 基线重记：450 → 444 条，`TOPIC` 8 → 4——搬图后已经同指的那 4 条不再挂账。
- 配置里同一个量不再有两个键：段长只留 `style_rules.max_paragraph_chars`、句长只留 `prose.avg_sentence_bad`，另一侧改读幸存键；`baselines/content-volume.json` 的阈值副本删掉，指向 `base.json [toolchain]`。
- `captions` 的 `fail_at` 从 30 收到 0：此前 8 条真实错位靠容差通行，现在存量都在基线里记账。
- `ch4-5` 的代码占比压回 73.3%（记录 73.6%）：围栏内的说明行搬进正文、同属一块的相邻短围栏合并，坐标与符号未减。
- `check-book.sh --no-build` 不再把「合并稿落后于手稿」报成结构不符：`structure` 认出这种落后后打警告并只跳过行数比对。
- `ch9-10` 的 26 块「本节速览」空壳清零（17 块本节已有真图故删除、9 块重画），43 处 `：。（如图 …）` 修好，图 `10-35` 补上它自己的 ACID 矩阵，11 条图注重锚。
- 书籍目录不再被日志重建：测试夹具把 `BOOK_LOG_DIR` 指到 `<书>/logs` 并传给子进程，
  子进程不是测试进程，`_log.log_dir()` 把这份覆盖当显式决定照用，`makedirs` 于是
  重建 `books/<书标识>/logs/`。现在解析到本仓某本书根下的覆盖一律不采纳——测试进程
  退回自己的会话目录，生产进程退回树级 `logs/`；`audit/book_layout.py` 做兜底判据。
- 标题标记不再活到成品里：`render/pdf_markers.py` 把 `__hdr_N__`／`__CONTENT__` 写成 3px 白字塞进每个标题，
  用来把「标题落在第几页」从文字层读回来——纸上看不见，复制、搜索与朗读读得到（当前主版 858 页里 514 页带标记，
  读者粘一段就看到 `__hdr_9__路径 E：…`）。新增 `render/pdf_marker_text.py`：大纲与印刷目录链接写完后、
  压缩之前，逐页解析内容流，按字体 `/ToUnicode` 解码每条文字串（解析器只有 `pdf_font_map.cmap_text` 一处），
  把 marker 的码点换成该字体的空格码（字宽不变，后续字形不位移），字体没有空格码则删除；无 `/ToUnicode`
  的字体保持原样并计数上报。两个版别都走 `pdf_split` 的分章渲染后再各自写大纲/目录/文本层，所以剥离在
  `render/to_pdf.py` 与 `render/print_pdf.py` 的同一处各调一次；`render/verify_pdf.py` 增加 `MARKER` 判据
  （任一页文字层还有标记即判红，并报命中页数），下次换书换配置也拦得住。

- 附录类摘录重新进入判据：`lib/_mdutil` 的摘录头接受「路径 + 方法名」（严格行号形状逐字节不变），
  `audit/content_depth.py` 据此解析方法体并逐段比对，读者侧摘录解释率也把它们计入；
  附录 A 的解释率由 0/0 变为 8/8，并在同一判据下暴露六处正文漂移（记入存量，另立条目）。

- 交付版 PDF 的分片缩放读数改为在最后一次写盘后盖章：`render/pdf_split` 记的是合并后那个文件的
  `size`/`mtime_ns`，而 `render/to_pdf` 之后还要写四次（大纲、目录链接、文本层修复、压缩），指纹因此
  永远对不上 `dist/` 里的 PDF，`audit/pdf_part_scale.py` 把整版报成「未判」，主交付版里 7 个被缩的 part
  一个也没判过。现在 `render/to_pdf.py` 在最后一次写盘之后、与印刷版同一处调用
  `lib/_stages.restamp_part_scales()` 重打指纹（判定后再无写入者），`test_to_pdf_part_scale` 用注入的
  流水线钉住这一点：记完读数再被追写一个字节时，条目仍要描述最终那个文件。

- 按块自缩把单元格的固定盒也算了进去：表的内边距与边框是像素、不随字号缩小，原来只算文字，
  所以文字刚好填满栏宽的表仍被自己的 `padding: 8px 12px` 与 1px 边框顶出纸面。盒值从
  `render/html_shell.py` 的 `TABLE_CELL_*` 常量（与 `th, td` 规则同一处）读进
  `_mdtable.fit_box_px`，按决定拟合的那一列所占份额换算到整表宽度，再由
  `Layout.print_block_fit` 从栏宽里先扣掉。
- 自缩有了地板且不再静默：算出的字号低于 `layout_print_code_min_px` 就封底，封底后仍超宽的那一块
  按地板印刷并在构建日志里以 `Print fit clamped to the readable floor` 点名（清单取最宽行前 32 字，
  表取列数）；行为写在 `Layout.print_fit_for_em`/`print_fit_overflows` 的 docstring 与
  `how-to-config.md` 里。该键的缺省只剩一份（`lib/_defaults/layout.json` 的 `print` 块），本书在
  `base.json [toolchain]` 写同一个数，两条不一致由测试抓。
- 分片缩放的读数与产物、覆盖绑在一起：`state/pdf-part-scale.json` 的每条要用 `_stages._describes`
  对上 `dist/` 里当前 PDF 的 `size`/`mtime_ns` 才参与判定，对不上就整条不判并说明原因（原来是旧读数
  替另一次构建通过或失败）；每版还报「记了 N 页 / 全 M 页 · 未归属 K 页」，K 由 PDF 自己的页数算出。
  跳过行不再把「没有读数」写成「本书还没交付过」或任何健康结论；首行标题被两份手稿同时声明时点出
  两个文件而不是静默丢章；`--update-baseline` 一条也没量到时拒绝写空棘轮；`pdf_part_scale_min` 的
  缺省只剩打包 `base.json` 那一份，代码里的字面量已删。

- 印刷版的超宽块改为**按块自缩**，换行退回可选：`layout_print_fit_blocks`（打包默认 `false`，
  本书 `1`）让 `render/to_html.py` 为每个清单与每张带 colgroup 的表算出「块宽 × 字号 ≤ 印刷栏宽」
  的字号（`lib/layout.py` 的 `print_fit_for_text`/`print_block_fit`、`lib/_mdtable.py` 的
  `shares_for`/`fit_cells`、`lib/_mdutil.py` 的 `print_width_counts`/`unbreakable_width`），写成内联
  `--print-fit`，由 `render/html_shell.py` 的 `PRINT_FIT_CSS` 在 `@media print` 内读取——屏幕侧的
  字号与横向滚动不变。清单**按字形**计宽：框线、箭头、CJK 是一个 `em`（等宽字体没有这些字形，回退
  字体把它们画满一格），ASCII 是一个等宽步距；按 `display_width` 的列数计会把 97 格的图算成 582px，
  而纸上是 970px，`--print-fit` 于是永不触发。`layout_print_wrap` 本书写 `0`：它带来的 951 页里有
  105 页字形断在词中间（`Embedde|d`、`DECIMA|L`）。实测（856 页 / 6.15 MB、265 个清单与 2 张表
  带 fit 字号 6.32–11.16px）：词中断行（断片能拼回手稿里的一个词）主 PDF **2 处**、印刷版 0 处；
  分片缩放 7 个 part 未降（32+62+183+54+29+32+7 = 399 页被缩），但第7章 0.463 → 0.667、第11章
  0.922 → 0.923，印刷版从 1 行变 2 行（817 页、`前置` 0.8277、第7章 0.6667）——剩下的成因不是清单，
  而是没有 colgroup 的 auto 布局表（第3章那张 2 列键值表 642.8px、附录 A 811.5px、附录 B 729px，
  第6/7章 821.7/1383.3px 的是 3–4 列表），见 `rf-274`。
- 表格列宽策略的覆盖范围留在 **5 列**：`style.json [quality] table_fixed_from_cols` 试过 5 → 3
  （3 列与 4 列的表共 92 张从 auto 改为固定列宽，主 PDF 854 → 948 页、行距 1.375 → 1.56、每页
  57 → 55 行，分片缩放 7 → 3 个 part），但页数 +11%、行距漂出 `stability` 的 5% 容差，因此回到 `5`
  （本书 144 张表里 8 张带 colgroup）。散文里手画的 60 个 `=` 已换成 `---`（真的 `<hr>`，不会溢出）。
  列数下限的代价与范围记在 `rf-274`。


- 框墙错列有了读数：`lib/boxgraph.py` 的 `wall_rows` 以顶边两角的显示列为准，逐行比闭合框的墙列，并先定**这一行属于哪个框**——一行只有两侧都紧邻该框的墙（±1 列）时才算它的行，兄弟框、嵌套格、连接行、树形行因此不进判定。`readability.py` 把它印成 `READ:` 读数并进 `--json` 的 `edge_alignment`，不进失败判定、不设棘轮（本书实测 4488 行、917 个框、11 个文件）。
- 图簇的桥接句从建议变成判据：`figure_clusters.py` 增 `--gate`，`make.py` 的该步骤按待桥接非零退 1；
  全书 8 处缺桥接的图簇各补了一句（只认 `如图 X-M 所示` 形式），19 簇全部已桥接。
- 59 个与围栏不一致的图片资产按围栏重渲（`diagram_assets.py --regenerate --form svg`），
  `--check` 归零——ascii 形态下看不见，切 image 形态前必须清的这一项已清。

- `audit/traces.py` 的注释读数改读 tokenizer 与 AST docstring：docstring 正文整块漏读，工具链里 14 处
  追踪编号因此一直绿着；这 14 处已改写为描述当前状态的句子。

- `audit/figure_facts.py` 会报基线自身的前后矛盾：分章计数与 `figures` 名单合计不等时判红，
  不再让一份重编图后只对一半的账本当绿。
- `lib/fenceids` 按 id 找围栏时删掉一个与 `full_id()` 重复的条件。
- `--propose` 不再拿「整文件区间」充数：一个候选若省略数超过它所点名数量的
  `provenance_omit_ratio_max`（默认 1.5），或外壳宽度超过点名数量的
  `provenance_span_stretch_max`（默认 10）倍，就不算候选，分别报「省略过多」「跨度过宽」，
  由人写 `示意：` 而不是给它一个什么都没说的出处；两个阈值在 `base.json [toolchain]`，
  `--apply` 只写通过的候选（`rf-260`）。
- 按 id 搬动围栏时，「源与目标是同一块」原先比的是两个各自的块对象，永远不会相等；改成比 id，
  自搬会被拒而不是以「目标在源内部」的名义拒绝。
- 正文图引用只剩一种写法：403 处变体（`图 X-M 是…`、`见图 X-M`、`（图 X-M）`、`图 A、图 B 所示`、
  成组列举）逐章改写成 `如图 X-M 所示`，`baselines/figure-refs.json` 的逐章上限随之归零。引用形式是
  这一次唯一动的东西：句子拆开时保留原来的冒号引导，术语首现段落的定义标记因此不变，图号与图注一处未动
  （`plan-48`）。
- 图库的两类内容缺陷按台账收口：`ch7` 的 7-1、7-2 两张图注认回各自上方的图（7-2 不再把 `java` 清单当自己的图），
  6-83、6-87 补 `示意：` 行——两张画的是示例树而非本树成员。
- 限定词表不再把 `节约`「`合约`」尾部的 `约` 当成近似：紧跟在它后面的数量不再凭空多出一个限定词，
  改写掉这类词也不再报「丢了限定词」（`manuscript/compare_prose.py`）。
- `manuscript/diagram_assets.py --gaps` 与配对状态机用同一个窗口判「图注下方多远算它的图」
  （`lib/_mdfigures.FENCE_WINDOW` 与 `owned_fence`）：同一张图不会再在 `--gaps` 里报「没有围栏」
  而在 `--check` 里已经配对；一次能搬多少行散文仍由 `normalise` 自己的上限决定。
- `audit/plan_coverage.py` 也读问题台账的状态栏：行还在待处理表里、状态却写着「已修复」即判红，
  不再只看正文是否以「已修复」开头。
- `readability` 的框线判据量的是「框是否闭合」而不是角字号总数（`lib/boxgraph.py`）：`┌` 与同一行
  闭合它的 `┐` 配对，开出的框要在自己的列上找到 `└…┘`，列宽不一致才计入警告。顶边带 `┴` 的行是
  分支行的肘部，只有当底边闭合它自己转下的列时才算框顶——顶边收竖线、底边却宽出一列的真框照旧
  报出。存量由 923 收到 7 条（3 文件），框线基线的信封补上 `gate`/`kind=counts`/`keyed_by`，
  基线清单不再把它读成「accepted 0 条」。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
- [`archived_changelog.0.7.md`](../archive/v0.7/archived_changelog.0.7.md) — 0.7
