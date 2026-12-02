# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

---

## [0.5] - 2026-12-02

### 变更

- 版式默认值从代码搬进数据：`lib/_defaults/layout.json` 用命名档位（`reading`／`compact`）给出全部 `layout_*` 键的缺省，书用 `[toolchain] layout_profile` 选档位、再逐键覆盖，未知档位按配置问题报出而不是静默回落；`reading` 与原先的取值逐键相同，本书两份产物一个数都没动。
- 测试档提速：`tests` 步按机器自适应并行（pytest 按文件分派到 `min(CPU−1, 4)` 个进程），没装 `pytest-xdist`、可用 CPU 不足 4 个或 `test_workers` 写 1 时发出的仍是原来那条串行命令；新键 `test_workers`（`0` 自适应）。本书快档实测 103s → 29s（3,337 条用例，四轮全绿）。`order` 两遍保持串行：它量的是同一进程里的顺序依赖。
- 发布链路提速约一半（570s → 276s，`--force` 全量）：`p2` 的独立步骤改为分相位并行（`build` → `{lint, gates}` ∥ `{tests, order}` ∥ `{slow}` → `deliver`）；`order` 复用 `tests` 写下的 junit，只跑逆序一遍；同 HEAD 干净树上通过的 `p1` 可顶替 `p2` 的 `lint`/`gates`/`tests`。
- 复用窗口必须自证：运行记录写明产出了哪些产物，缓存只在文件仍在且不早于那次运行时生效；`write_manifest` 遇到缺产物抛错（退出码 2）而不是静默跳过。
- 门禁档位：`build` 移到 `p1`/`p2` 头部——读 `dist/` 的门禁过去判的是上一次交付，全新克隆直接判红；`fast-gates` 退出这两档（它是 `gates` 的真子集，并由用例钉住该包含关系）。
- 引擎拆分：`check_runner.py` 按「策略 / 执行 / 运行记录」拆成三个模块（新增 `check_record.py`、`check_lanes.py`），入口行为不变。
- 版式：正文字号改为由**版面几何**推导（纸宽 − 2×最小边距 ÷ 每行字数，向下取整），新增可读下限 `layout_body_min_ratio`；同时修掉「推导从未生效」的两处——`body_size_px()` 与 `column()` 互为输入、样式表缺 `body { font-size }` 一行。本书标准版 849 → 826 页。
- 体积：新增 `render/pdf_size.py`，用 pikepdf 只重写文件结构（对象流、xref 流、内容流再压），字体程序原样搬运；本书 `pdf_optimize` 关闭（ghostscript 会重建 CJK 的 `/ToUnicode`），标准版 9.66 → 9.03 MB。
- 字体：`verify_pdf` 增 `FONT_SWAP`——字体集与 `data/baselines/pdf-fonts.json` 不一致时提醒重测 gs 安全性，只提醒不判红；`--record-fonts` 记录当前字体集。
- 基线清点：`manuscript/baselines.py --check` 恢复全绿——体积账本按嵌套的 `manuscript.files` 计数，本就该为空的三个棘轮不再被建议删除，`stability.json` 与 `coverage.json` 补上统一信封。

## [0.4] - 2026-12-01

### 变更

- 版式：正文字号改为由**版面几何**推导（纸宽 − 2×最小边距，除以每行字数，向下取整），新增可读下限 `layout_body_min_ratio`；同时修掉两处「配置从未生效」——`body_size_px()` 与 `column()` 互为输入（都取默认值时递归），以及样式表里缺 `body { font-size }` 这一行导致推导出的字号从未写进页面。本书标准版正文 12pt → 10.5pt、849 → 826 页，两份 PDF 校验通过。
- 门禁档位：`build` 移到 `p1`/`p2` 头部——读 `dist/` 的门禁过去判的是上一次交付，全新克隆直接判红；`fast-gates` 退出这两档（它是 `gates` 的真子集，并在用例里钉住这个包含关系）；`tests`/`slow` 输出 `--durations=10`。
- 发布：清单与标签只按 `TOOL_VERSION` 命名（`release-<TOOL_VERSION>.json` / `v<TOOL_VERSION>`），书籍与源码版本降级为 `context`；发布档的 `tests` 与 `slow` 拆成互不重叠的两半，同一套用例不再跑三遍。
- 基线清点：`manuscript/baselines.py --check` 恢复全绿——体积账本按嵌套的 `manuscript.files` 计数（原先永远读到 0），本就该为空的三个棘轮（`coverage` / `order` / `source-symbols`）不再被建议删除，`stability.json` 与 `coverage.json` 补上统一的基线信封。
- 产物稳定性：新增 `audit/stability.py`，按产物种类记录页数/字节/字数/中文字的基线，越出容差即报「产物漂移」；印刷版标定改为按版面与字体配置缓存（`data/state/print-calibration.json`），同一配置重建得到同一组字号，`--recalibrate` 才重解。
- 排版标定：印刷版代码列的可读下限改为与正文成比例（`layout_code_min_ratio`），不足即换行；`verify_pdf` 的密度判据从「每页正文行数」改为「总行距样本数」，代码密集的书不再整版跳过判定（标准版正文行距 1.38、印刷版 1.45，均判绿）；比对报告的排版表增「正文行距」一行。
- 排版：印刷版的加宽代码列不再「缩到看不清」——代码字号的可读下限改成与正文成比例（`layout_code_min_ratio`，默认 0.55），低于这个下限就折行而不继续缩；折行只发生在打印渲染时，手稿里引用的源码保持与源树逐字一致。
- HTML：锚点在同一文档内去重（`render/html_anchors.py`）。术语表与索引各有一套 A–Z 字母标题，过去与附录同名、24 个 id 重复，目录与侧栏一律落到第一个同名锚点；现在合并稿的 666 个 id 全部唯一，两个导航块按位置重链（各 657 条链接逐条指向同名标题）。
- PDF：`verify_pdf` 增 `FONT_SWAP`——把当前字体集（去掉子集前缀的族名）与 `data/baselines/pdf-fonts.json` 的记录比，变了就提醒「重测 gs 安全性」并给出具体动作；它只提醒不判红，因为是否允许 gs 重画页面取决于字体程序能否重建 `/ToUnicode`。`--record-fonts` 记录当前字体集（按标准版/印刷版分开）。
- PDF：新增 `render/pdf_size.py`——pikepdf（qpdf 绑定）只重写文件**结构**（对象流、xref 流、内容流再 deflate），不碰任何字体程序，所以可检索文本层不受影响；改写只在「更小且页数不变」时采用，缺模块时报告「未安装」而不是静默跳过。实测标准版 9.66 → 9.03 MB（−6.5%）、印刷版 9.74 → 9.11 MB（−6.4%），约 1s/份，文本层逐字不变。开关 `pdf_shrink`（默认开）与 `pdf_optimize` 是两个问题：前者问能不能压结构，后者问能不能让 gs 重画页面。
- PDF：每份产物只压一次，且只由最后一个写入者做——合并、写大纲、写回目录链接都不再压，它们会被下一次重写抹掉；决定点是 `render/pdf_split.py` 的 `compress_artifact`（文本层修过就跳过）。同时实测推翻了「压缩无害」这个前提：破坏 CJK `/ToUnicode` 的是 ghostscript 本身，干净的标准版过一遍 gs 就出 `昀×838` 错位，`/printer`、`/prepress`、`/default` 与加减 `-dSubsetFonts/-dCompressFonts` 全部得到同样损坏的 8.47 MB；因此本书 `pdf_optimize` 关闭，交付文本层即 Chromium 真值，每版省掉两趟、各约 15s（体积 8.63 → 9.21 MiB，已入问题台账）。
- 手稿：4 段被误包在代码围栏里的正文改回正文（围栏里是整段分析，不是代码），2 张手绘 ASCII 表**保持原样**（试过转 Markdown，转换打乱了围栏配对、`readability` 判红，已回滚），超出 `ascii_max_cols` 的非引文块收行；引文块保持原样，不因版心宽度改写引用的源码。`audit/figures.py` 的引用判据改为「任何 `图 X-Y` 提法都算」，并按全书解析图号——跨章引用不再报成悬空。
- PDF 文本层：Chromium 给 CJK 子集生成 `/ToUnicode` 时会把码位映射到相邻码位（本行最→昀、区→刺、升→則），字形对、检索错。新增 `render/pdf_text_layer.py`：以合并稿为基准，用「多余字符 ↔ 缺字计数相等」和「±0x100 位移」两条证据改写 CMap，证据不足的只报告不改写；`verify_pdf` 增 `TEXT_LAYER` 检查，文本层缺字或混入源文没有的字直接判红；判红门槛是 `pdf_text_layer_min_hits`（默认 100 次），当前印刷版已知残留 `父×78`、`挑×4`、`挪×3`——这三个错成的字本身是书里的合法字，靠计数无法指认具体 CMap 条目，故记录在案而不判红。
- 渲染：列表与引用块过去被当作普通段落输出，`- ` 与 `> ` 原样出现在页面上（全书 751 段、392 段）。`to_html` 现在按块解析成 `<ul>`/`<ol>`/`<blockquote>`，引用里的项目符号保持列表；分页随之改善。
- 分卷：无字纸不再逐卷重写——分章渲染只记录每卷要保留的页号（复用已抽的页文本），合并时按页号跳过，整份只写一次，省掉十六份分卷的读+写（每份都要重新序列化字体）。
- 分页：渲染部分不再保留无字纸——无字页的判定覆盖任意位置，不再只裁首尾，页码偏移按裁剪后的页数重算；表格允许跨页并重复表头，不再因整表推走而留下只写标题的一页；面包屑与章节导航等屏幕专用元素不参与打印。
- HTML 片段缓存：指纹改为整个渲染器源文件（原先只哈希 `md_to_html` 与 `render_body`，改任何辅助函数都会命中旧片段）。
- 质量比对报告按产物分组：MD / HTML / EPUB / PDF / 印刷版各自一张维度表（规模、语篇、表格、样式与脚本、导航与锚点、分卷、页面与版心、文本层、字体、排版、交互），手稿侧补「语篇形态与版面预算」。旧报告把三十多个键平铺成一张表，读的人分不清「密度」「文本层」「排版」。
- `lib/metrics.py` 新增可度量的维度：表格数/列数不齐、代码块宽度预算（`ascii_max_cols` 列，中文两列）、重复句、提示块与行内代码、HTML 锚点重复/失效内部链接/侧栏条目/目录页码/可达性、EPUB 分卷与单 h1 校验、PDF 汉字间插空格比/空白页/链接注解/大纲层级/字体对象。
- PDF 排版读数（正文字号、行距、每页行数、每行字符、文本宽度）统一到 `lib/pdf_layout.py`，由 `render/pdf_metrics.py` 与比对报告共用；同一条判据不再写两份。

## 归档

- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — v0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — v0.2（2026-11-27 发布）
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — v0.3（2026-11-30 发布）
