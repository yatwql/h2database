# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **归档口径进了脚本**：`core/docs_archive.py` 以前只搬迭代目录、台账一个字不动，于是主文档同时承载「已归档」与「还在办」两种状态。现在 `--topic` 会从该目录自己的文档里收集 `plan-N`／`rf-N`，把台账那一行与点名叫它的变更条目一起迁进 `docs/archive/<版本>/`；`--item` 可点名补迁，`--no-ledger` 保留旧的目录-only 行为。口径写在 `docs/archive/README.md`，`CLAUDE.md` 只留一句。

- **长句比棘轮加了噪声带**：`base.json [toolchain] prose_ratio_tolerance`（默认 0.5 个百分点）。逐章长句比仍只许降，但允许在带内抖动——0.1 个百分点的句子级变化不该拦提交；超带才红，报文写明容差。手册的工具链键表补了这一行。

- **需求与技术文档对齐到现状**：`requirements.md` 重排到 51 条（新增 FR-20…FR-25：快照、归档副本、产物同版、改动集合覆盖率、文风棘轮、生成块白名单；FR-18 补「重定位不得改变引用行数」），`testplan.md` 补六条判据行；`technical.md` 修五处内部冲突（两个 `§3.1` 重号、`§3.2` 层级、「阈值不得内联」与兜底值现状、`_excerpt` 缺重定位不变量、缺白名单／容差带／重记理由三处归属）。

- **testplan 的结构修整**：CI 说明被粘在代码围栏收尾符上（那段文字此前渲染成代码）、`1.2` 与 `2.3` 用 h2 混在 h3 编号里、§1 缺 `1.1`、「五个域各有一档」与 6 行表矛盾。现补 `1.1`、统一层级，并写明基础设施退回 `p1`。

- **用户手册补三处**：`how-to-config.md` 的 `[chapters]` 键表补 `chapters.generated_blocks`、工具链键表补 `prose_ratio_tolerance`；`how-to-use.md` 的「三个入口」段落补归档副本的五个动作；`how-to-write.md` 说明重复句上限按合并后的全文算（跨章重复会被 `book_quality` 判红）。

- **网页契约有了对账门禁**（`rf-388`）：`DESIGN-WEB.md` 的路由表只列三条，而 `app/web.py` 已服务十四条（books、快照六条、归档五条）——漏登 12 条没人发现。新增 `audit/web_routes.py`（`web_routes` 步）从实现抽路由、从契约抽表项逐条比，缺一侧即红；路由表补成完整 16 行，`/` 与 `/index.html` 算一条。

- **快照屏把「成对」提到第 1 行**：`1 成对（手稿 + 产物，同批）`、`2 只冻结产物`、`3 只冻结手稿`，字母跟着种类走不跟位置走（`B`＝成对、`D`＝产物、`M`＝手稿），所以 `1/B`、`2/D`、`3/M`。成对是最常用的一种：它让手稿与产物互相记关联、共享同批，单边快照只在确需冻结一侧时才用。

- **9 个正文文件的标记补齐，1-1 从此覆盖全书**：`ch1-2`、`ch9`、`ch10`、`ch11-12` 各插 11–12 个块，`ch3`／`ch6-1`／`ch7` 原有标记保留（`ch6-2`／`ch6-3` 是第 6 章的续写文件、不拥有 H1，附录按设计不插）。源码屏第 4 行「预览事实块标记怎么补」**撤掉**：标记补齐是一次性维护，`1-1` 的报文已经点名「哪一章没有标记、事实无从插入」，低频动作留在 `chapters.py --insert-markers --apply`，不再占一行菜单。

- **源码屏换成「以重算为缺省」**：`1 重算表格与坐标（正文不动）`（`r`，回车即执行）、`2 补齐缺失章节（已有正文不动）`（`g`）、`3 用 LLM 润色导读与小结`（`l`）。源码仓库更新时要做的是第一行——它只换 `<!-- generated:* -->` 块、不会凭空写出一章；`2` 独有的是「章节文件缺失时生成骨架」，只在书稿结构变了（`book.toml [chapters].files` 新增/拆分章）才用得上。

- **主菜单去掉「手稿 → 印刷版 PDF」一行**：`4 一次出全部` 本来就包含印刷版，单列一行只是让同一次运行出现两个入口；单独重建印刷版仍走 `bookctl print`（交付流程里 `deliver`／`print` 两个动作不变）。主菜单因此是 7 行：源码成书 1–4、书籍管理 5、配置与管理 6–7，字母键 A/M/E/F/B/C/T。

- **主菜单重排：「源码 → 手稿」收成一屏**：`analyze`／`analyze-llm`／`analyze-refresh` 三条跑的是同一条流水线（digest → outline → chapters），差别只在能覆盖什么，所以合成主菜单 `1 源码 → 手稿`，进去再选「生成骨架（不动已有正文）／重算表格与坐标（正文不动）／用 LLM 润色（会重写已有正文）」。原先挂在配置屏的 `analyze-refresh` 归位——它写手稿，不是配置动作。主菜单因此回到 8 行：源码成书 1–5、书籍管理 6、配置与管理 7–8；字母键随之改为 A/M/E/P/F/B/C/T，源码屏是 G/R/L。

- **质量屏第 4 行：与快照比对**：比对出的是读数，不是新副本，所以它是这一屏唯一借自快照的动作；选哪一份仍由快照屏那几行决定，这一行只把人送过去（`x` 之类的删除键因此不在质量屏出现）。

- **「配置与状态」屏六行也改成同一句式**：`查看书籍、配置与 LLM 状态`、`向 LLM 提一个问题（计入用量）`、`修改配置项（书名、目录、日志级别）`、`LLM provider：先用哪一家`、`检查依赖与环境`、`重算手稿里的表格与坐标（正文不动）`。原来两行是名词堆（「书籍 / 配置 / LLM 状态」「依赖与环境」），一行用「provider」当主语（「用配置的 provider 提问」），一行把内部名「事实块」摆在标题上。`how-to-use-tui.md` 的菜单树同步重写——它原来还写着「质量 1 check 2 test」，与实际三个入口都不符。

## [0.9-dev]

- **「质量」屏三行改成同一句式**（对象 + 判什么 + 代价）：`检查手稿中图的编号与引用`、`检查手稿中全文内容`、`核对产物是否过期（不重建）`。原来的「内容自查」/「内容门禁」/「产物判据」读起来像三个同义词：第一行实际只跑 `content_contract` 一步（图的四件事＋引用），第二行才是内容判据全集，第三行判的是现成产物与当前正文是否同版。CLI `--help` 的同一句也跟着改。

- **快照屏的三种建法各有字母**：`7 › 3` 那一屏里 1/2/3 同时吃 `M`（只冻结手稿）／`D`（只冻结产物）／`B`（成对），行上直接显示成 `1/M`；列表会随快照增删重新编号，字母不会。`d` 原来是「把光标那一行移进回收站」，与本行的 `D` 撞车，删除改到 `x`（与回收站屏的清空键同一套肌肉记忆），提示行跟着改。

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
