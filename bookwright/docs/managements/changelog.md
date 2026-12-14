# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **快照屏把「成对」提到第 1 行**：`1 成对（手稿 + 产物，同批）`、`2 只冻结产物`、`3 只冻结手稿`，字母跟着种类走不跟位置走（`B`＝成对、`D`＝产物、`M`＝手稿），所以 `1/B`、`2/D`、`3/M`。成对是最常用的一种：它让手稿与产物互相记关联、共享同批，单边快照只在确需冻结一侧时才用。

- **生成块按章声明**（`plan-75`）：`chapters.py --insert-markers` 以前是「骨架给什么就插什么」——一次给 4 个章各插 11–12 块，带来 46 张表、407 处源码坐标、954 处行内代码，而正文只涨 2.0%，附录也会被建议插包表与入口表。`book.toml` 新增 `[chapters.generated_blocks]`：列出的章只插这里点名的块，空列表＝该章不插（附录 A／B 声明为空：包表与入口表是主责章节正文的重复），没列出的章不声明、沿用骨架全量；声明了骨架没有的块名以 2 拒绝。

- **重复句判据也读合并稿**（`rf-385`）：`style.py` 的重复句按手稿读，一句在单个文件里重复、或重复的是生成块为每张图重写的表头与说明句时都不算，而读者拿到的是 PDF 里的合并稿。`audit/book_quality.py` 新增 `merged_duplicates()`：同一份读数（同一去重键、同一 `prose.dup_bad` 上限），合并稿的重复句比进 `merged_duplicate_ratio` 一项，超限即判红并在报文里点名合并稿与句数；没构建过的书没有合并稿，那一项按「缺读数」跳过，不当成干净的 0。

- **摘录重定位从原跨度出发**（`rf-386`）：`manuscript/excerpt.py --repair` 以前从文件头贪心找第一处匹配，一处 12 行的摘录能被改成跨四百多行的引用，改完还得人工再摸一遍行号。现在它先只在原跨度前后 `NEAR_WINDOW` 行里找候选、找不到才通读文件，且候选跨度与旧跨度行数必须相等；一处修不动时进程退 1（那一处不改，其余摘录照旧重定位）。

- **重记产物基线必须写理由**（`rf-387`）：`stability --update-baseline` 把容差带重新画一次是评审动作，但门禁分不清「有意的形变」与「被放过的退化」。现在它要求同时给 `--reason`（写明这次形变来自哪次内容决定），理由连同评审人、时间、提交号写进基线的 `reviewed` 块；缺理由退 2 且不改文件，只给 `--reason` 也不写（它只有一个去处），漂移时的处置行直接给出带理由的完整命令。

- **9 个正文文件的标记补齐，1-1 从此覆盖全书**：`ch1-2`、`ch9`、`ch10`、`ch11-12` 各插 11–12 个块，`ch3`／`ch6-1`／`ch7` 原有标记保留（`ch6-2`／`ch6-3` 是第 6 章的续写文件、不拥有 H1，附录按设计不插）。源码屏第 4 行「预览事实块标记怎么补」**撤掉**：标记补齐是一次性维护，`1-1` 的报文已经点名「哪一章没有标记、事实无从插入」，低频动作留在 `chapters.py --insert-markers --apply`，不再占一行菜单。

- **源码屏第 4 行：预览事实块标记怎么补**（`plan-74`）：13 个正文文件里只有 5 个带 `<!-- generated:* -->`，其余 8 个在源码变更后无法被 `--refresh-facts` 刷新，而唯一的出路是 `--force` 整篇重写。能力其实一直在 `ingest/chapters.py --insert-markers` 里（落点由 `factblocks.suggest_anchor()` 按小节标题算，写入前备份），缺的是入口：现在源码屏第 4 行（`k`）跑的就是它的**预览**，逐章给出「标记 n/m｜缺哪些」与每个块的落点；`--apply` 仍只在 CLI 上逐章、逐块应用——附录里插包表没有意义，一次按键写 4 块是错的。

- **源码屏换成「以重算为缺省」**：`1 重算表格与坐标（正文不动）`（`r`，回车即执行）、`2 补齐缺失章节（已有正文不动）`（`g`）、`3 用 LLM 润色导读与小结`（`l`）。源码仓库更新时要做的是第一行——它只换 `<!-- generated:* -->` 块、不会凭空写出一章；`2` 独有的是「章节文件缺失时生成骨架」，只在书稿结构变了（`book.toml [chapters].files` 新增/拆分章）才用得上。

- **文档跟上一轮的菜单与归档改动**（`plan-73` 结项）：`DESIGN-TUI.md` 的菜单树按现状重写（主菜单 7 行、字母键 A/M/E/F/B/C/T、源码屏 G/R/L、质量屏四行、书籍管理多出归档一行），`how-to-use-tui.md` 补归档两屏的按键，`how-to-use-cli.md` 补五个 `archive-*` 动作，并把 `analyze` 的说明改准：默认是「缺文件的章写骨架、已有文件的标记块就地重算」，`--refresh-facts` 才是「只重算、缺文件跳过」。

- **归档副本可列可删了，三个入口都有**（`plan-73`）：`data/archive/<书>/<日期>/` 是每天构建留下的一份手稿与产物副本（gitignored、45 天自动清理），此前只能去文件管理器里数。现在：`bookctl archive-list` 列出日期、含手稿还是产物、文件数、占用与保留天数，`archive-delete --archive-date 2026-12-07` 把一份移进`<archive>/.trash/<日期>-<时间>/`（移而不是删，手动 mv 即可恢复）；TUI 在「书籍管理 › 归档副本」（`5 › 4`）一屏一行、`x` 删除并先问一次；Web 页新增「归档副本」表与同一个删除按钮（`GET /api/archives`、`POST /api/archives/delete`），删掉的副本等在 `<archive>/.trash/` 里，另一个 `.trash` 与快照的回收站**不是同一处**（一个在 `data/archive`、一个在 `data/snapshots`）。归档回收站也自己管：`archive-trash-list` 列出目录名与原日期、`archive-restore --archive-date <目录名>` 按原日期放回（日期已被占用就拒绝）、`archive-empty-trash` 彻底删除；TUI 的归档屏多一行「回收站：恢复 / 清空」，进去 Enter 恢复、`x` 清空；Web 三个接口同形。目录与策略的走读在新模块 `lib/_archive.py`，写方 `manuscript/archive.py`与管理方 `core/archives.py` 分属两层、共用这一份。

- **主菜单去掉「手稿 → 印刷版 PDF」一行**：`4 一次出全部` 本来就包含印刷版，单列一行只是让同一次运行出现两个入口；单独重建印刷版仍走 `bookctl print`（交付流程里 `deliver`／`print` 两个动作不变）。主菜单因此是 7 行：源码成书 1–4、书籍管理 5、配置与管理 6–7，字母键 A/M/E/F/B/C/T。

- **主菜单重排：「源码 → 手稿」收成一屏**：`analyze`／`analyze-llm`／`analyze-refresh` 三条跑的是同一条流水线（digest → outline → chapters），差别只在能覆盖什么，所以合成主菜单 `1 源码 → 手稿`，进去再选「生成骨架（不动已有正文）／重算表格与坐标（正文不动）／用 LLM 润色（会重写已有正文）」。原先挂在配置屏的 `analyze-refresh` 归位——它写手稿，不是配置动作。主菜单因此回到 8 行：源码成书 1–5、书籍管理 6、配置与管理 7–8；字母键随之改为 A/M/E/P/F/B/C/T，源码屏是 G/R/L。

- **质量屏第 4 行：与快照比对**：比对出的是读数，不是新副本，所以它是这一屏唯一借自快照的动作；选哪一份仍由快照屏那几行决定，这一行只把人送过去（`x` 之类的删除键因此不在质量屏出现）。

- **「配置与状态」屏六行也改成同一句式**：`查看书籍、配置与 LLM 状态`、`向 LLM 提一个问题（计入用量）`、`修改配置项（书名、目录、日志级别）`、`LLM provider：先用哪一家`、`检查依赖与环境`、`重算手稿里的表格与坐标（正文不动）`。原来两行是名词堆（「书籍 / 配置 / LLM 状态」「依赖与环境」），一行用「provider」当主语（「用配置的 provider 提问」），一行把内部名「事实块」摆在标题上。`how-to-use-tui.md` 的菜单树同步重写——它原来还写着「质量 1 check 2 test」，与实际三个入口都不符。

## [0.9-dev]

- **长句比只留一处判据，并且真的会跑**（`rf-382`）：`prose.chapter_long_ratio_max`（全局 64%）与逐章记录值（`baselines/prose_chapters.json`）判同一件事，而松的那个说了算——实测最差章 23.2%，上限要到 2.8 倍才响；两个执行点又都不在 `make.py` 的步骤表里（记分板只读 `composite`、不看退出码），于是 ch3 的长句比从记录 14.7% 漂到 14.9% 也没人知道。上限删掉（三处：`style.json`、`lib/_defaults/style.json`、`config-schema.json`），`prose_quality.py` 新增 `--ratchet` 只判逐章记录，`make.py` 的 verify 组新增 `prose_ratchet` 步；综合分仍归记分板。ch3 的一处长句用 `manuscript/split_long.py` 切开，比值 14.6%（≤ 记录 14.7%）。

- **内容体积的下限只认配置**（`rf-383`）：门禁用 `base.json [toolchain] content_floor_ratio`，界面读数却读基线文件里的同一份快照，两边可以静默分叉；同块的 `page_ratio`/`size_ratio` 记了从没被读回。现在 `_volume.py` 与 `content_volume.compare()` 都读配置，两条写基线的路径不再落 `thresholds`，旧基线里的这个块按遗留忽略。

- **`book.toml` 两段注释改成实际规则**（`rf-384`）：`[chapters.packages]` 不再声称「每个源包恰好一章」——只描述被分析的包，匹配是精确包名、不向前缀继承（所以 `org.h2.store` 归第 10 章、`org.h2.store.fs` 归第 9 章互不牵扯）；`[quality] chapter_lines` 不再写死实测区间，指到 `book_quality` 的运行打印。`style.json` 的 `thresholds`/`limits` 各加一句 `_note` 说明这些数是本书尺度、打包默认在 `lib/_defaults/`。

- **「质量」屏三行改成同一句式**（对象 + 判什么 + 代价）：`检查手稿中图的编号与引用`、`检查手稿中全文内容`、`核对产物是否过期（不重建）`。原来的「内容自查」/「内容门禁」/「产物判据」读起来像三个同义词：第一行实际只跑 `content_contract` 一步（图的四件事＋引用），第二行才是内容判据全集，第三行判的是现成产物与当前正文是否同版。CLI `--help` 的同一句也跟着改。

- **快照屏的三种建法各有字母**：`7 › 3` 那一屏里 1/2/3 同时吃 `M`（只冻结手稿）／`D`（只冻结产物）／`B`（成对），行上直接显示成 `1/M`；列表会随快照增删重新编号，字母不会。`d` 原来是「把光标那一行移进回收站」，与本行的 `D` 撞车，删除改到 `x`（与回收站屏的清空键同一套肌肉记忆），提示行跟着改。

- **文档漂移判据补齐两处看得见的空洞**（`rf-380`、`rf-381`）：`doc_drift` 比的是管理目录里的文件集合与测试套件的文件名，比不到「`folder.md` 自己写的用例总数」与「`src/python/` 的模块有没有行」——实测前者写着 244／9 而实际 294／8，后者有 17 个模块（`audit/placeholders.py`、`lib/_mdfigures.py`、`manuscript/rewrite.py` 等）没有行。新增 `SUITE_COUNT` 与 `MODULE_MAP` 两条判据（`audit/doc_registry.py`，由 `doc_drift` 汇总）：总数与实测不符即判红并同时点名两侧（没有总数不判），每个模块必须在文件夹地图里被点名（裸名或带目录前缀都算）。`folder.md` 的 17 行已补，总数改为 294／8。

- **格式 churn 的判据改成按语法判**（`rf-378`）：`scripts/check-churn.sh` 原来只认 `git diff -w` 前后同一路径——一次格式化同时会把单引号改成双引号、把实参拆行，`-w` 仍报这处差异，于是这类 churn 一个都点不出来。新增 `lib/_churn.py`：`.py` 在空白判据之外再问一句「两版语法树是否逐字相等」（`ast.dump`），相等就是格式化、没有人做过决定；Markdown 仍走空白判据。判据从 `check_runner.py` 抽出（该文件由 1000 行、正好等于 `style.json [limits] sources` 上限回到 979 行）。抽出后当场在工作区点名了 8 个 AST 等价文件，已按 `git checkout --` 复原。

- **兜底阈值不得与打包默认值分歧**（`rf-379`）：`_config.THRESHOLDS.get(key, n)` 的第二个参数是同一事实的第二份声明，而「一本书什么都不声明时得到什么」只在 `lib/_defaults/` 一处。`chapters_min_cross_refs` 已分歧（默认 2、兜底 1）：声明键缺失时门禁会静默按更松的数判。兜底值已对齐（今日判定零变化），`style_schema.py` 新增 `COPIES` 判据：源码里的 `THRESHOLDS.get(键, 数字)` 必须等于打包默认值，分歧即判红并点名两侧；打包默认里没有的键是代码自己的量纲默认值，不在判据范围。比对基准是 `lib/_defaults/` 而不是检出自己的 `data/config/style.json`——后者是这本书的覆盖，拿它当基准会把这本书的尺度焐进通用工具链。

- **与快照比对：选哪一份就比它承载的那一侧**（`plan-72`）：`core/snapshot_compare.py` 从快照自己的形态定侧——手稿快照只比手稿、产物快照只比产物、成对的两侧都比——量测仍是 `audit/compare.py` 的，落盘仍是 `make.py compare` 的，没有第二份读数。`make.py compare` 增 `--side`（只量一侧，两侧都没读数时以 2 拒绝并点名哪一侧）与 `--report`（默认 `compare-<标签>.md`，重跑覆盖同一份，不再按分钟散落多份）。动作表加 `compare-snapshot`（`--snapshot-label`）；TUI 快照屏每行 Enter 即比对，整份报告进上下滚动的查看器并回报保存路径；Web `POST /api/snapshots/compare` 同页返回报告正文与 `report` 路径（拒绝答 409）。

- **快照在三个入口都能列、建、删了**（`plan-71` 第二片，收口）：TUI 新增「快照」屏——列当前书的快照并标「手稿／产物」「成对／单边」「同批／不同批」与文件字节，三种建法各一行（同名被拒时问要不要覆盖），`d` 把光标那一份移进回收站，`t` 进「快照回收站」屏（恢复 / 清空，清空问一次）。`core/snapshots.py` 新增 `find()`，标签→快照的匹配（完整标签优先、`june` 认 `2026-12-15-june`、多义即拒绝）从此只有一处，删除也走它；「成对／单边」「同批」用词的唯一定义也在这一层，动作表与 TUI 都从这里取。`app/web.py` 的快照类型表改读 `core/menu.SNAPSHOT_KINDS`，页面上的 kind 与 CLI 动作不再各写一份。
- **快照能列、能建、能删了**（`plan-71` 第一片）：`core/snapshots.py` 负责全部逻辑——列出当前书的快照并标明「成对／单边」「两半是否同一个 batch」，只建手稿、只建产物、成对建，删除只移进 `data/snapshots/.trash/<标签>-<时间>/`（可恢复，不 `rmtree`）。同名标签默认拒绝，`--force` 覆盖（旧的先进 `.trash`）、`--suffix` 取 `<标签>-2`。`app/{cli,tui,web}` 只解析参数与渲染，判断一律在 core；核心不允许 `input()`，非交互环境不阻塞。

- **三个图表链路模块补到近满覆盖**：`lib/svgfigures.py` 71%→100%、`manuscript/diagram_assets.py` 74%→100%、`render/pdf_text_layer.py` 65%→99%；四处确认不可达的分支加了带理由的 `# pragma: no cover`。

- **章节标题不得写呈现方式**：`structure.py` 新增 Heading Wording 判据（H2/H3 里出现 `ASCII`／`SVG`／`Mermaid`／`围栏`／`代码块` 即报），`流程图`／`示意图` 不在名单里。`books/*/manuscript` 当前零命中。

- **`docs` 域补跑 `requirement_trace`**：`path_scopes()` 的文档行原来不含它，改 `testplan.md` 把需求载体写错也能绿，只有 `--category toolchain` 才抓得到。

- **`diagram_form = image` 的两个洞补上**：引用了 pandoc 取不到的图，`to_epub` 原来只告警并把指空的路径写进章节、还返回 0，现在硬失败并点名；`verify_epub` 新增 `PAGE_IMAGES`，逐页读 `<img src>`，必须既在包里又在 manifest 里声明。HTML 侧仍是 data URI 内联，`dist/*.html` 自包含。两图合成夹具端到端钉住。

- **分卷探针不再像丢页**：`pdf_split` 的 `没有保留任何页` 改成分部不含正文页的读数。

- **第 3 章术语首现定义率 76.1% → 100%**：9 个段落里 16 个术语补「即……」定义，跨章的 `PlanItem`／`StringUtils` 各带「详见第 8／10 章」。

- **手册清掉复盘叙述**：`how-to-config` 与 `how-to-write` 里「试过…又回退」「批量重定位 20 处、只能整体回退」这类探查过程删掉，保留仍然成立的测量依据。

- **章节标题不再写实现手段**：ch7 7.5「全链路 ASCII 序列图」→「全链路调用序列」，ch8 8.7「ASCII 优化流程图」→「优化全流程」，第 5 章九个同名「流程图」小节各按图注改写，两章的本章结构与回顾句同步；`ASCII` 是画法，不是那一节的主题。写作规则写进 `how-to-write.md` §3.4，缺的标题判据记为 `rf-373`。

- **归档不再要求版本已发布**：`core/docs_archive.py` 原来 `--version` 必填，按项归档只能手工 `git mv`——任何 `--topic` 调用都会连带迁走活文档的 `[0.9]` 变更段与「本版本已修复（0.9）」整节。现在只给 `--topic` 就是开发中的日常形状：迭代目录迁进当前版本目录（缺省版本取 `TOOL_VERSION` 去掉 `-dev`，`0.9-dev` → `v0.9`），三份台账一个字不动，只刷新「## 归档」索引；`--version` 单独仍是整版归档（`--dry-run` 的动作清单与改前逐字相同），`--version --topic` 照旧。帮助文案、模块说明、`docs/archive/README.md` 的用法块与两处脚本表改成这个口径；归档侧没有、也不加「版本必须已发布」的判据（`rf-371`）。

- **档位→步骤集合也有判据了**：`audit/gate_trace.py` 除了「门禁表与 `make.py` 步骤名一一对应」，还从 `check_runner.py` 的 `MODES` 读每个档位的步骤集合：档位点了一个没人能跑的步骤（`make.py` 的步骤或 `check_runner._command` 认的步骤都不是）即判红并点名档位与步骤；testplan §1 里 `--mode` 点到的档位必须在 `MODES`／`ALIASES` 里，给某档列出的 `--only`／`--skip` 步骤集合必须是 `MODES` 给那一档的，两处不符都点名档位、文档所述与代码的集合。档位之间不判包含：`p0` 有意不是 `p1` 的子集（`fast-gates` 在 `gates` 里），`quick` 是并集，这两条由代码自己的用例钉住。`MODES` 是源文本读的，不 import——import `check_runner` 会开当日运行日志。顺带把 `MODE_DOMAINS` 上方那张与实际表相反的注释改成表说的那样（`docs`／`manuscript`／`config` 各占一行）。

- **手册写出的阈值现在有判据**：`audit/doc_drift.py` 的 `check_manual_values` 把 `docs/manuals/` 里为某个配置键写出的数值与配置解析出的值逐键比对（读法与跳过规则在 `lib/_docvalues.py`），不一致即判红并点名两侧（`file:line key=epub_size_ratio doc=0.9 config=0.85`）。数值只在两种位置算「写出」：表格里整格只有代码字体数字的值列（与键列按位置配对），和 `（默认 N）` 括号；带单位的超时、区间、公式操作数与没有数值的提及都跳过。打包缺省与书的覆盖各算一侧，手册标「默认」时可等于打包缺省，所以盖掉缺省的键不必改手册。一次全局 `0.9`→`0.9-dev` 替换曾把 `epub_size_ratio` 写成 `0.9-dev5`、把 `layout_body_min_ratio` 写成 `0.9-dev`，两条当时都是绿的，现在各有用例判红（`rf-372`）。

- **一条事实只留一处**：档位→步骤、`deliver` 的步骤、章末必备段落三件事各归代码那一处（`check_runner.MODES`、`make.py` 的 `GROUPS`／`STEPS`、书的 `[sections] per_chapter` 与 `audit/exercises.py` 的先后判定），`testplan.md`、`technical.md`、`requirements.md`、`CLAUDE.md`、`content-standard.md` 与手册里复述的清单改成引用。顺带修掉三处让人做错事的说法：`technical.md` 的档位表把 `docs` 档写成「文档/手稿/配置」一档、手册把「补链接」当成交付的一个步骤（它写在 `to_pdf` 里）、`technical.md` 的 `GROUPS` 少了 `print` 组；`content-standard.md` 说章末必备段落「不编号」，与判据相反（`exercises.py` 按 `N.x` 锚定）——改成「编号接着本章小节序号续排」。归档口径按「已完成内容可随时迁入当前版本目录，发布时再把剩余整段迁出」重写（`docs/archive/README.md` 与两份台账的状态词）；归档的回归用例仍未补，留在 `review-findings.md` 的 H1 表。

- **基线陈旧可见**：`manuscript/baselines.py --measure` 只读地标出哪些记录早于手稿或自己门禁的最近改动，表下逐条点名；`--json` 同步。

- **测试用例不再被继承重跑**：`repair_boxes` 套件的夹具抽成没有用例的基类，那 12 条端到端用例由跑 3 遍降为 1 遍（48 → 24 条：那 12 条由跑 3 遍降为 1 遍）。

- **覆盖率门禁拒绝嵌套**：`coverage` 会给自己启动的进程设 `COVERAGE_RUN`，推送侧据此不再追加 `cover-changed` 步，一次覆盖运行不会从用例里再起一整套；相关用例也不再依赖检出本身的 git 状态。

- **章级 KPI 台账**：`audit/chapter_kpi.py` 一章一行列出坐标/千行、图/千行、练习数、术语首现定义率、均句，逐列标明来源；偏低只看前四列、低于跨章均值 50% 才标记，规则随表打印。
- **函数长度棘轮**：`file_length.py` 按文件记「≥60 行的函数个数」，只许降，变多即判红并点名；`report health` 与它共用同一处读数。

- **CJK 空格比的两个上限分开职责**：`pdf_cjk_spacing_max` 0.042 → 0.06，成为读者底线（高于每一版读数）；日常判据回到 `baselines/cjk-spacing.json` 的每版记录值 + 噪声带。判定结论零变化（`verify_pdf` 改前改后逐字相同）。
- **`to_pdf` 套件的断言改读产物**：大纲与 TOC 断言取自被写出的 PDF 与引擎实参，「断言注入值」的三处已消除。

- **测试夹具各写一套改为共用基类**：`test_manuscript_figures.py` 的三处临时目录 + `build_book` + `write` + `refresh_config` 样板收进无 `test_` 方法的 `ManuscriptCase`；自造的 `_figures_module()` 删除，代价是 `_fixture.resolve_script(script, sub=None)`／`load_module(root, name, sub=None)` 多了一个按目录限定的入口——`figures.py` 同时存在于 `audit/` 与 `manuscript/`，按基名搜会先命中审计那个；`test_render_to_pdf.py` 的 `ToPdfCase` 改继承 `_cases.Base`，只留写 `base.json` 那一步（`rf-367`）。

- **`TJ` 里的 `null` 操作数不再让交付崩掉**：`render/pdf_marker_text.py` 的非文字判据由「列出 pikepdf 能给的标量」改成正向的 `isinstance(item, pikepdf.Object)`，pikepdf 把 PDF `null` 解成 `None` 而 `bytes(None)` 抛 `TypeError`；`str`／`bytes` 不进文字路径——没有用例把它们当文字项，放进去反而改变现有行为（`rf-369`）。

- **覆盖率分母不再算 CLI，判定只落在改动文件**：`pyproject.toml` 的 `[tool.coverage.report] exclude_lines` 排除整段模块级 `main()` 与 `if __name__ == "__main__":` 守卫，语句从 30,703 降到 27,895，4 个「只有 CLI 没测」的文件转满分，`fence_ids` 89.9% → 96.6%；`make.py cover` 新增 `--only <路径>`／`--changed`，但**不新开第二种量测**：仍是那一次整条快档套件，只收窄逐文件下限与棘轮看哪些文件，空改动集明确跳过并打印理由。这一步接在**推送**而不是提交：一次完整量测是分钟级，放进提交门禁会推翻 `check_runner` 的分档设计，所以由它在「非 `--staged` 且改动集含 `src/python/**`」时加一步 `cover-changed`（实测 165s），`pre-commit` 不变。基线按门禁实际使用的快档重记，`note` 改由记录时的档位生成，默认 `make.py cover` 现在退出 0（`rf-364`）。`plan-65`。

- **交付记录移出 `dist/`**：`render/artifact_manifest.py` 把正文摘要与产物尺寸写进 `state/artifacts.json`，`dist/` 只剩五份产物（工具可用时另有 `epubcheck.json`）。「还没交付过」的判据改成只看 `delivered()`：记录活在 `state/`、会活过 `rm -rf dist`，再拿记录去判缺产物就会红出一串「交付记录里有 X，dist 里没有」。`plan-68`。

- **覆盖率欠账结项**：`plan-64` 列的 18 个低于门槛的文件全部到线，`make.py cover` 的逐文件下限转 PASS。四个只有 CLI 的工具把判定逻辑提成纯函数、`main()` 只留参数与打印，`figure_provenance` 由 80% 到 100%（五条 action 出口、台账形状的拒绝、源码树索引与候选判定的边界分支各有用例）；计划外的 8 个文件同法补齐。`fence_ids` 89.9%、`pdf_part_scale` 86.7% 记进基线，按各自的数棘轮。默认 `make.py cover` 的棘轮仍报 10 条 `< baseline`——基线是 `--full` 记的，默认只跑快档（`rf-364`，另案）。
- **`TJ` 数组里的页眉标记从未被剥离**：判据先是 `not hasattr(item, "get_object")`（对每个操作数都为真），后是按类型认却漏了 pikepdf 解 PDF real 得到的 `Decimal`（`bytes(Decimal("-0.5"))` 抛 `TypeError`，`to_pdf` 的调用点无守卫，带小数的 `TJ` 调整会让整次交付崩掉）。改成把 pikepdf 能给出的标量全列上，`TJ` 数组的逐项改写由此真正生效（`rf-365`）。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
- [`archived_changelog.0.7.md`](../archive/v0.7/archived_changelog.0.7.md) — 0.7
- [`archived_changelog.0.8.md`](../archive/v0.8/archived_changelog.0.8.md) — 0.8
- [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md) — 0.9
