# 配置指南

> 维度：**配置——改哪个文件、改了生效在哪里、改错会怎样**
> 软件：bookwright — 源码分析成书工具 v0.5

所有可调项都来自 `bookwright/data/`，程序只通过配置文件取值，改配置不需要改代码。
三个主文件各有分工：`book.toml` 决定这本书**是什么、怎么组织**，`base.json` 决定
**跑在哪、依据什么**，`style.json` 决定**怎么写、写成什么样**。改完跑一次 `make.py check` 验证。

| 层 | 文件 | 管什么 |
| ---- | ------ | -------- |
| 数据组织 | `data/book/book.toml` | 书名、版本、路径、章节清单、章节标题、H1 编号、覆盖归属、章节→包映射 |
| 基础配置 | `data/config/base.json` | 源码树、语言、文件后缀、包前缀、状态与基线路径、工具链预算、日志 |
| 风格配置 | `data/config/style.json` | 展示文案、章节骨架、图注词表、写作与质量阈值、生成能力与模板 |
| 语言包 | `data/language/<code>.json` | 章节骨架名、练习提示语、术语提示行 |
| LLM | `data/config/llm_provider.json`、`llm_settings.json`、`llm_pricing.json` | provider、路由、生成参数与单价 |

## 1. 数据组织（book.toml）

```toml
[book]
defaults = false                    # true：缺的键取包内默认值（新书可只写差异）
title = "某系统源码剖析"
version = "1.0"
merged_name = "code-analysis"      # 产物文件名前缀

[paths]
manuscript = "data/manuscript"     # 手稿目录
dist = "dist"                      # 产物目录
docs = "docs"
tmp = "data/tmp"                   # 临时目录：一次性脚本、--force 备份（随时可清空）
cache = "data/cache"               # 缓存：字体索引、HTML 分片（可重建但有成本）
state = "data/state"               # 派生状态：ingest 每次重建（已 gitignore）
templates = "data/templates"       # 叙述模板（templates.toml）
book = "data/book"                 # 本书专属文件（book.toml / case-studies.toml / glossary.toml）
library = ".."                     # 其他书所在的目录（缺省＝本书的父目录）
baselines = "data/baselines"       # 已评审存量的账本目录
cover_image = ""                   # 可选：封面图，留空则不生成

[chapters]
files = ["cover.md", "ch1-<主题>.md", "appendix-a-<主题>.md"]  # 阅读顺序
front_glob = "front/*.md"          # 前件
back_glob = "back/*.md"            # 后件（术语表/索引/参考）

[chapters.titles]                  # 每个文件贡献的 H1 标题
"ch1-<主题>.md" = ["总体架构"]

[chapters.numbering]               # H1 编号，跨文件唯一
"ch1-<主题>.md" = [1]

[chapters.coverage]                # 该文件覆盖书中的哪些章（可重复）
"ch1-<主题>.md" = [1]

[chapters.packages]                # 单主责：每个源码包只归一章
"ch1-<主题>.md" = ["org.example", "org.example.core"]
```

`[sources]` 声明**这本书读哪棵树**（属于书的身份，不是工具链策略）：

```toml
[sources]
src_main = "../src/main"           # 单根；路径相对书根，可以指向书外（示例）
pom_root = "../pom.xml"            # 可选：清单文件位置（示例）
version = "2.5.259-SNAPSHOT"       # 可选：逐一解析不到时用
# roots = [{ label = "main", path = "../src/main" }]     # 多根时用这个，label 必填且唯一
repo = "https://github.com/owner/project"   # 可选：源码在 git 仓库里时，克隆到 data/srcref/
ref = "main"                               # 可选：分支/标签/提交
test_root = "../src/test"          # 可选：测试树，只为封面「测试文件数/行数」测量
```

封面的「源代码信息」表由 `cover.py` 写回：数值来自源清单（`data/state/source-inventory.json`）
与上面两棵树，行名由 `[cover]` 声明——换一本书只改行名，不改脚本。

```toml
[cover]
version_row = "H2 版本"            # 「| H2 版本 | 2.5.259-SNAPSHOT |」这一行
files_row = "源文件数"
lines_row = "源码行数"
test_files_row = "测试文件数"
test_lines_row = "测试行数"
total_row = "代码总规模"
changed_row = "源码变更"           # 默认写「清单刷新日期」；changed_note 可覆盖
```

封面与前置页（`data/manuscript/front/*.md`）里不要手抄版本号，写令牌，合并时由
`lib/_facts.py` 回填——手稿留引用，产物才有值；`version_consistency` 判「前置页不得出现
手写版本号」与「合并稿里不得残留未回填的令牌」。

| 令牌 | 取值 |
| --- | --- |
| `{{book_version}}` | `book.toml [book].version` |
| `{{book_date}}` | 手稿最后更新日期（git 日期，否则 mtime） |
| `{{source_version}}` | 被分析树的版本（源清单优先，其次 `[sources].version` / 清单文件） |

前言里的「内容概要」表同样是生成的（`cover_stats` 写、`version_consistency` 判）：

```toml
[chapters.blurbs]
# 一行一章；键是章号（"1".."12"）或附录字母（"A".."E"）
"1" = "发展历史、核心特性、与其他嵌入式数据库的对比"
"A" = "一条 SELECT 全链路、一次事务 COMMIT、一次崩溃恢复"
```

表放在 `<!-- generated:contents -->` … `<!-- /generated -->` 之间：章节/附录标签与标题取自手稿 H1，
第三列取 `blurbs`，所以「共 N 章 + M 附录」与行集不可能与书本身不符。`[chapters.numbering]`
必须与章节 H1 的编号一致——它同时是 `ingest/` 与 `renumber.py` 的输入，门禁会比对。

`repo` 声明后，`core/fetch_source.py` 把仓库克隆到 `bookwright/data/srcref/<owner>__<name>/`
（目录不入库），分析读那份副本；还未克隆时 `source_tree()` 直接报错并给出要执行的命令。
`--update` 会 fetch + checkout 到 `ref`，已存在的目录不会被覆盖。

分析口径（`languages`、`suffixes`、`package_prefix`）仍在 `data/config/base.json [sources]`，
书级同名键覆盖它。

`[editions]` 声明手稿版本（不声明即单版本，目录与产物名都不变）：

```toml
default_edition = "main"           # 多于一个版本时必填
[editions]
main = "主版本"
[editions.abridged]                # 版本也可以是表：display / merged_name / chapters 覆盖
display = "删节版"
```

书身份文件两种布局等价：`<书根>/data/book/book.toml` 与 `<书根>/book.toml`；判定只看能否
读到 `book.toml`，`[paths]` 一律相对**书根**解析。

要点：`numbering` 必须唯一（决定 H1 顺序），`coverage` 允许重复（用于均衡度量），
`packages` 必须唯一（否则 `gate_trace`/`check_architecture` 会报）。

## 2. 基础配置（base.json）

```json
{
  "sources": {
    "src_main": "../src/main",        // 源码树根（示例）
    "pom_root": "../pom.xml",         // 版本来源（可缺省，示例）
    "languages": ["java"],            // 支持 java / python / rust / kotlin / go / c，可多选
    "suffixes": {"java": ".java"},    // 语言 → 后缀，唯一来源
    "package_prefix": "<包前缀>"
  },
  "baselines": {"ascii": "data/baselines/diagrams.json"},
  "toolchain": {"coverage_fail_under": 90, "pdf_max_mb": 12, "epub_max_mb": 10},
  "logging": {"level": "INFO", "dir": "logs", "retention_days": 14}
}
```

### 编辑风格档（`book.toml [editing]`）

`[profile].name` 选一档（`manual` 手册型、`tutorial` 教程型、`hands-on` 实战型），预设写在
`lib/_editorial.py`；`[elements.<名>]` 只写你要覆盖的键：

| 元素 | 判什么 | 可覆盖的键 |
| --- | --- | --- |
| `learning_goals` | 每章开头「章节要点」块的条目数 | `enabled`、`heading`（本书用 `章节要点`）、`min_items` |
| `key_points` | 每处「本章小结」小节的条目数 | `enabled`、`heading`、`min_items` |
| `pitfalls` | 每个手稿文件的「常见误区」条目合计（多章文件累加） | `enabled`、`heading`、`min_items` |
| `code_listings` | 代码清单数：围栏语言是 `[sources].languages` 之一且正文是源码，或围栏里带 `文件:行号` 坐标的摘录；画出来的图（框线、箭头、树线）不算 | `enabled`、`min_items` |
| `term_pairs` | 术语英文原名数：`中文（English）` 的形态，以及术语表 `[aliases]` 里中英两侧都出现过的条目（按英文原名去重，两侧大小写归一） | `enabled`、`min_items` |
| `callouts` | 提示区块数：引用块、或以粗体标签起行，且标签以某个标记词开头 | `enabled`、`min_items`、`markers`（默认 `注意` / `提示` / `警告`） |
| `table_density` | 每千行表格张数 | `enabled`、`min_per_1000_lines` |

未启用的元素只报数、不判红——没约定下限就不该凭空失败。改动后看结果：

```bash
python bookwright/src/python/audit/editorial.py            # 逐章计数 + 必选元素是否达标
python bookwright/src/python/audit/editorial.py --update-baseline   # 审过之后记账（只许升）
```

判据是双向的：必选元素低于下限、或**必选元素**的计数低于 `data/baselines/editorial.json` 记的数，都会失败；未启用的元素只报数，不判红。

基线跟档位绑在一起：`data/baselines/editorial.json` 里记着它是在哪一档量的，改了 `[profile].name`
之后先跑 `--update-baseline` 重记，否则判据直接退 1——一档的读数不能拿去比另一档的下限。

缺 `profile` 字段的旧基线（记在这种记录方式之前）没有声明它量的是哪一档，按当前档比较，不当成冲突。

`--update-baseline` 不许把**已记录的必选元素**计数记低：降了就退 1 并列出哪几项往低走。
确认是有意的（例如判据的定义收紧了）之后，再加 `--accept-shrink --reason "<理由>"` 重记，
理由会写进基线文件的 `accepted_shrinks`。新增元素在没有读数时同样不判：基线里没有它的计数，
报告会写一行「基线还没有读数」，重记之后才开始判下限与回落。

每个元素都是同一个形态：`enabled` 决定判不判，下限是**每章**的数（`min_items` 条，或 `table_density` 的每千行张数）；缺省的那张表表示「本档不要求」，现有手稿不用改就能过。计数取的是形态，不是好坏：清单数不判编号与引用，术语数不判译名对不对，提示块数不判内容有没有用——那三件事仍需人看。

### 版式与字体（`toolchain.layout_*`、`font_stack_*`）

这些键都写在**这本书的** `data/config/base.json` 的 `[toolchain]` 表里（不是 `book.toml`：
版式与字体是排版策略，换一本书可以完全不同）。暗色示例——只写想指定的族，没写的键用内置缺省：

```json
{
  "toolchain": {
    "font_stack_sans": ["Noto Sans CJK SC", "DejaVu Sans", "Droid Sans Fallback"],
    "font_stack_mono": ["JetBrains Mono", "DejaVu Sans Mono", "Droid Sans Fallback"]
  }
}
```

生效顺序：**书里写的候选** → 生成机上真的装了才保留 → 内置缺省补位；未安装的族静默跳过，
不会让构建失败。印刷时再过滤一次：CFF/`.ttc` 族在这里被剔除（见下表最后一行）。

确认实际用了什么：

```bash
python bookwright/src/python/make.py doctor        # font/screen、font/print、font/code 三行就是生效的栈
python bookwright/src/python/audit/font_coverage.py   # 指定字体是否覆盖本书的全部字符（缺哪些字）
python bookwright/src/python/render/verify_pdf.py     # 交付后看 FONTS：是否全部嵌入、Type3 是否超限
```

密度只在一处配置，PDF、HTML、EPUB 共用同一套解析。缺省不是写在代码里的数字，而是命名档位：
`lib/_defaults/layout.json` 给出两档，`[toolchain] layout_profile` 选一档（不写即 `reading`）。
**生效顺序：档位 → `base.json [toolchain]` 的同名键 → `style.json [thresholds]` 的同名键**，
逐键覆盖；档位名不在表里算配置问题（构建日志里报出并回落默认档位），不会静默当成默认。
改一个数就写那个键，不必把一整档抄一遍。

键的清单只有一份，就是那个文件：`audit/config_schema.py` 由它生成登记行（写任何一个键都不会判
`UNREGISTERED`），`audit/doc_drift.py` 检查它里的每个键在下面这张表里都有解释。表本身只解释，
不是另一份清单；书里想写多少就写多少，与档位相同的键不必抄。

| 档位 | 密度 |
| ---- | ---- |
| `reading`（默认） | 每行 40em，正文落在 14–16px（A4 上解出 16px＝12pt），本工具链自己的密度 |
| `compact` | 每行 45em，正文落在 13–14px（A4 上解出 14px），同页容纳更多字，代价是字号更小 |

两档只有上面三类键不同，其余逐键相同；下表就是这些键本身。

| 键 | 作用 |
| --- | --- |
| `layout_profile` | 选哪一档缺省（默认 `reading`）；写它等于换一整组缺省，之后再逐键覆盖 |
| `layout_chars_per_line` | 每行容纳的 `em` 数（阅读度量，默认 40）；栏宽由它 × 正文字号得出；正文字号没显式配置时，反过来也是它决定字号（见下一行） |
| `layout_chars_per_line_min` / `_max` | 阅读区间（默认 36–46）；栏宽或度量落在区间外，`verify_pdf` 的 `COLUMN` 项判失败 |
| `layout_column_px` | 栏宽覆盖；写 `0`（默认）表示由度量推导，屏幕与纸面同一规则 |
| `layout_body_px` | 正文字号；写 `0`（默认）表示推导：**可印宽度 ÷ 阅读度量**（可印宽度 = 纸宽 − 2×`layout_print_margin_min_mm`），**向下取整**，所以推导出的栏宽永远不超出纸面。改纸张或改度量，字号自己跟着走；显式写数字则直接生效 |
| `layout_body_min_ratio` | 正文可读下限（默认 0.8）：推导出的字号不得低于「这张纸按阅读区间**最长**行（`layout_chars_per_line_max`）能给出的字号」的这个比例；窄纸配长度量时由它撑住，不再静默印出 5–6px 的字。它**抬升**字号但不得把栏宽推出纸面——两者冲突时纸面优先，度量诊断会报出那处冲突；显式写了 `layout_column_px` 的布局不套用它（栏宽是书自己给的输入） |
| `layout_body_min_px` / `layout_body_max_px` | 推导出的正文字号的上下限（默认 14–16px）；推导结果先夹进这个区间，再受纸面约束 |
| `layout_page_size` / `layout_page_margin` | 纸面尺寸与页边距：竖边距用于 `@page`，左右边距由栏宽反推 |
| `layout_print_margin_min_mm` | 纸面最小左右边距（默认 16mm）；栏宽放不下时裁到它，不侵占页边 |
| `layout_print_code_min_px` / `layout_print_mono_advance` | 代码可读下限与等宽字符步距（按 `ascii_max_cols` 反推印刷代码字号） |
| `layout_code_min_ratio` | 印刷代码字号不得低于正文字号的这个比例（默认 0.55）；低于它就不缩字号，改为换行 |
| `layout_print_cells` | 几何解算的目标每行字符数（默认 60）：正文字号由可印宽度 ÷（平均字宽 × 这个数）解出，不看稿件内容 |
| `layout_print_wrap` | 超长代码行换行（默认 `0` 关）；开启后用换行而非继续缩字号 |
| `layout_code_px` / `layout_code_line_height` | 代码块字号与行距；行距写 `0` 表示「与正文一致」 |
| `layout_prose_line_height` | 正文行距系数（默认 1.6）；`DENSITY` 判的就是它：正文行距÷字号须在 1.15–1.75 |
| `layout_lead_ratio` | 代码清单行距增量（`1 + ratio`，默认 0.23）；`CODE_LEAD` 只要求 ≥ 1.0 |
| `layout_print_chars_per_line` | 纸面阅读度量（默认 22），单位是**正文每行字符数**（中文算 1 个，实测约 18–19）；自适应印刷据此解算纸面正文字号；合理区间 10–40，越界时保留默认 22 并记为配置问题 |
| `layout_print_adaptive` | 印刷版是否默认开自适应（打包默认 `false`）：按 `layout_print_chars_per_line` 解算纸面字号；`print_pdf.py --adaptive` / `--no-adaptive` 可临时覆盖 |
| `layout_print_lead_target` / `layout_print_code_lead_target` | 纸面正文与代码清单的行距增量（`1 + target`）；正文默认 0.4，代码默认跟随正文。两者分开是因为清单占页面大部分，`DENSITY` 与 `CODE_LEAD` 分别判它们 |
| `layout_epub_code_em` / `layout_epub_line_height` | 重排版面的相对字号与行高（`em`，读者可缩放） |
| `layout_spacing_scale` | 全部纵向间距的统一倍数（默认 1.0）：下面五个键写的是基准值，实际值 = 基准 × 倍数，所以调一处就换整页的呼吸感 |
| `layout_para_gap_em` / `layout_heading_gap_before_em` / `layout_heading_gap_after_em` / `layout_list_gap_em` / `layout_table_gap_em` | 段距、标题上距、标题下距、列表距、表距的基准值（`em`，乘 `layout_spacing_scale`）；标题的上下距是两个键，因为章首标题与节间标题的留白本来不同 |
| `font_stack_sans` / `font_stack_mono` | 候选字体族（逗号分隔或数组）。字体来源三层：内置缺省 → 生成机实际扫描 → 这里的书级覆盖；覆盖里的族必须生成机真的装了，否则自动跳过。屏幕侧按候选顺序全开；**印刷侧只接受能嵌入的族**（Chromium 只能嵌入单面 TrueType，CFF/`.ttc` 会被描成 Type3），同一份列表自动过滤，不需要另配一份 |

阈值只住在两处：`base.json [toolchain]` 与 `style.json` 的各表（合并顺序是后者覆盖前者，逐键）；**`book.toml` 里不写阈值**——那里放书的身份与章节结构，写了也不会被读取。

`pdf_split_by_chapter`、`pdf_bytes_per_page`、`pdf_type3_max`、`pdf_leading_ratio_min/max`
控制 PDF 侧判据：按章分页渲染、体积预算随页数增长、Type3 字体上限、行距松紧区间。

文本层的汉字间距另有一个上限，判的是读者复制出来的正文：

| 键 | 默认 | 判什么 | 什么时候该动 |
| --- | --- | --- | --- |
| `pdf_cjk_spacing_max` | 未配置（只报数） | 整份文本层里「相邻两个汉字之间读出空格」的对数占比上限（`verify_pdf` 的 `CJK_SPACING`），超过即判失败。它量的是**复制正文会不会夹空格**，不是版面上的字距——字距由版式决定 | 换字体之后：比值从千分之几跳到一成量级，说明字形被逐字定位、提取器在补空格；改字体或打开 `pdf_optimize` 后先看这一项。本书写 `0.05` |

体积另有两个开关，问的是两件不同的事：

| 键 | 默认 | 做什么 | 什么时候该动 |
| --- | --- | --- | --- |
| `pdf_shrink` | 开 | 用 pikepdf（qpdf）只重写文件**结构**：对象流、交叉引用流、内容流再压一遍，字体程序原样搬运。改写只在「更小且页数不变」时采用 | 几乎不用动；缺 pikepdf 时会打印「未安装」而不改写 |
| `pdf_optimize` | 本书关 | 允许 ghostscript **重画页面**后再压。它对 CJK 子集字体会重建 `/ToUnicode`：实测干净的标准版过一遍就出现 `昀×838` 错位，任何参数档都躲不掉 | 换字体之后才考虑：打开构建一次，看 `TEXT_LAYER` 是否仍绿、文本层修复计划了几条映射；安全则留着开，否则关回去。`verify_pdf` 的 `FONT_SWAP` 会在字体集变化时提醒这件事，`--record-fonts` 记录当前字体集 |
| `pdf_font_merge` | 开 | 允许合并期把各分卷的字体程序**焊成每面一份**（`render/pdf_font_merge.py`），并把每页内容流改写到统一码位空间；只在「页数不变、逐页文本逐字符相同、文件更小」三条同时成立时替换交付文件，否则留合并原样并各报一行原因。不重画字形、不裁字符集；码位 0x20 只给 `/ToUnicode` 是空格的字符（缺了空格字符的面会被阅读器把 0x20 当空格计宽） | 看日志里的「字体合并」行：本书双版实测程序 152 → 6、整档各减 2.74 MiB，逐页文本逐字符相同；若报「未采用」就是文本或体积那条没过，文件仍是未合并的那份，关掉即回到未合并的字节 |

多语言时 `languages` 写多个，inventory 的包键会加语言前缀（`java:<包前缀>`、`python:<包前缀>`）。

读整本 PDF 文本层（文本层修复与 `verify_pdf` 的 `TEXT_LAYER`）是一页一页的纯 CPU 活，
页与页之间没有依赖，所以它可以分给多个进程——但页序必须原样回来，否则合并结果与判据都会漂。

| 键 | 默认 | 做什么 | 什么时候该动 |
| --- | --- | --- | --- |
| `pdf_page_workers` | `0`（自适应） | 读整本 PDF 文本层时用几个进程（`lib/pdf_pages.py`）。`0` 自适应：可用 CPU 少于 4 个时为 1，否则 `min(CPU−1, 4)`；每 80 页才拆一个进程，页数少时仍是 1（进程的启动比它省下的那点提取更贵） | 机器弱、或构建时还有别的事在抢 CPU，写 `1` 退回串行——取 `1` 时不建进程池，走的就是原来那条路，产物逐字节一致；写正数是「就这么多个」 |

跑测试也是同一类问题：用几个 pytest 进程由同一个公式（`lib/_parallel.py`）决定。

| 键 | 默认 | 做什么 | 什么时候该动 |
| --- | --- | --- | --- |
| `test_workers` | `0`（自适应） | `check_runner.py` 的 `tests` 步（fast/full/release 三档共用）用几个 pytest 进程。`0` 自适应：可用 CPU 少于 4 个时为 1，否则 `min(CPU−1, 4)`；按文件分派（`--dist loadfile`），一个文件只在一个进程里按原顺序跑。没装 `pytest-xdist` 时不加 `-n`，命令与串行时逐字相同 | 机器弱、或同时还有别的事在抢 CPU，写 `1` 退回串行；写正数是「就这么多个」（上限 4）。可用 CPU 少于 4 个时自适应也得到 1——两个进程都要先把解释器与工具链 import 一遍，开销比省下的多 |
`toolchain` 段里另有页面几何（`pdf_page_width`/`pdf_page_height`/`pdf_page_tolerance`），
`verify_pdf.py` 按它判定 A4；换纸张尺寸改这里，不改代码。

## 键的登记与判据

配置键的**存在性**不靠读代码确认：`lib/_defaults/config-schema.json` 为每个键登记「文件 → 键 → 读者」，`audit/config_schema.py` 判三种问题——配了没人认识的键、登记行没有读者、同一键在 `book.toml` 与 `base.json` 各写一遍。开放表清单在登记表的 `open_tables` 里；新增一个键时，代码与登记行放在同一个 diff 里。

## 3. 风格配置（style.json）

```json
{
  "captions": {"leading_verbs": ["展示", "对比"], "vague_trailing": ["过程"],
               "presets": {"strict": {"min_chars": 8, "max_chars": 30, "fail_at": 0}}},
  "quality": {"min_coords_per_chapter": 15, "min_chapter_lines": 150, "max_table_rows": 20},
  "prose": {"avg_sentence_good": 28, "min_composite": 80},
  "generation": {"max_packages_per_table": 12, "exercises_per_chapter": 4},
  "limits": {"sources": {"limit": 1000, "warn": 700}}
}
```

base.json 的 `[toolchain]` 段另有两类键：`balance_max_min_ratio`（正文各章节文件篇幅比上限，
`audit/balance.py` 超限即失败）与 `book_vocabulary`（本书专有词表，工具链代码里出现即失败，
`audit/check_architecture.py`）；`layout_*` 一族见上一节。

阈值只在这里改；`min_composite`、`max_duplicate_ratio` 等是棘轮，收紧前先清账。

### style.json 键一览

键名即参考；每个键的语义只有这一处说明，管理文档只写"归属哪个文件"。

| 段 | 键 | 作用 |
| ---- | ---- | ------ |
| `captions` | `leading_verbs`、`vague_trailing`、`presets` | 图注动宾词表、含糊尾词、三档预设（`strict`/`normal`/`loose`，各含 `min_chars` < `max_chars`、`fail_at`） |
| `clusters` | `min_figures`、`window_lines` | 图簇的张数下限与判定行距（`figure_clusters.py` 与 `structure.py` 共用） |
| `quality` | `max_duplicate_ratio`、`max_avg_sentence`、`max_long_lines`、`min_coords_per_chapter`、`min_chapter_lines`、`max_chapter_lines`、`max_table_rows`、`min_terms_per_chapter`、`min_figures_per_section`、`min_figure_coverage_pct`、`perf_history_runs` | 质量门禁阈值；最后一项是耗时读数保留的窗口次数 |
| `generation` | `max_packages_per_table`、`max_classes_per_package`、`max_api_rows`、`exercises_per_chapter`、`checklist_items` | 生成器的容量上限（文案见 `templates.toml`） |
| `thresholds` | `exercises_min_total`、`index_total_min`、`index_per_chapter_min`、`index_main_min`、`index_sub_min`、`index_see_also_min`、`chapters_min_cross_refs`、`glossary_min_entries`、`exercises_min_per_chapter`、`ledger_growth` | 内容完整性下限（练习题量的唯一下限：`exercises.py` 与 `book_quality.py` 读同一个键，生成器的 `generation.exercises_per_chapter` 不得低于它，`style_schema.py` 判）；`index_*` 是索引各层条目数下限（`manuscript/index.py` 与 `structure.py` 读同一组键），`chapters_min_cross_refs` 是每章「详见第X章《…》」引用数下限（`audit/crossrefs.py`）；`index_*` 一族是棘轮：登记在实测值之下约一成，只许升不许降，`ledger_growth` 是文件长度台账允许增长的行数 |
| `prose` | `avg_sentence_good`/`avg_sentence_bad`、`long_ratio_good`/`long_ratio_bad`、`paragraph_good_min`/`paragraph_good_max`、`bullet_good`/`bullet_bad`、`coords_good`/`coords_bad`、`h3_good`/`h3_bad`、`dup_good`/`dup_bad`、`table_good`/`table_bad`、`min_composite`、`forbid_phrases`、`tone`、`audience`、`sections` | 文风评分的好/坏锚点（`good` 应不劣于 `bad`）、禁用语、语气与读者定位、分节覆盖（`sections.body`/`caption`/`exercise`） |
| `comprehension` | `first_sentence_rate`、`excerpt_explained_rate`、`figure_referenced_rate`、`summary_sentence_chars` | 读者侧三项下限（百分比）；`0` 表示只报数，正数表示低于即失败，取值应取当前实测值作棘轮；`summary_sentence_chars` 是「首句算结论」的字数上限（默认 40，引用出处不计入） |
| `evidence` | `min_coords_per_1000_lines`、`min_symbols_per_1000_lines`、`min_paragraph_coverage_pct` | 按章的「可核验依据」下限；`0` 表示只报数（当前状态），正数表示低于即失败（`audit/evidence.py`） |
| `claims` | `markers` | 强断言词表：句中命中且没有任何依据（`path:行号`、`Class.method(`、反引号类名）即计为「未带依据的强断言」，按章计数并走基线棘轮（`audit/claims.py`） |
| `style_rules` | `terminology`、`banned_link_text`、`heading`、`cjk_latin_spacing`、`list_punctuation`、`max_paragraph_chars` | 术语一致性、链接文字、标题尾标点、中英间距、列表标点、段落长度（`style_rules.py`） |
| `content_depth` | `glossary_min_uses`、`glossary_ignore`、`excerpt_lines` | 术语覆盖下限与白名单、代码摘录比对行数（`content_depth.py`） |
| `limits` | `sources`、`tests`、`docs`、`manuscript` 各自的 `limit`/`warn` | 文件长度预算（四档都要显式声明） |
| `_schema` / `_note` | — | 结构版本与说明；`_schema` 由 `style_schema.py` 校验，未知键即失败 |

改完运行 `python bookwright/src/python/make.py check`：`style_schema.py` 会先校验结构
（未知键、缺字段、区间不合理都会失败），再由各门禁按新阈值执行。

### 风格相关文件的归属（文档是文档，配置是配置）

| 关注点 | 文件 | 属于 |
| -------- | ------ | ------ |
| 判定规则与阈值（图注词表、质量/文风阈值、篇幅预算、必备段落名） | `data/config/style.json` | 配置 |
| 文体文案（章节引言、深读要点、章首「学习目标」条目、源码围栏导语、术语对照行） | `data/templates/templates.toml` | 文档 |
| 名称与提示语（章节骨架名、练习提示/回顾前缀、术语行） | `data/language/zh.json` | 文档 |
| 术语中英别名与「不算术语」词表 | `data/book/glossary.toml`（按书可选） | 文档 |
| 案例流水线、附录标题/开篇、思考题 | `data/book/case-studies.toml`（按书可选，`[headers.<scenario>]` 可只给部分键） | 文档 |
| 编辑风格档（哪些要素必选、下限多少） | `book.toml [editing]`（可缺省；`[editing.profile].name` 三选一：`manual`/`tutorial`/`hands-on`，`[editing.elements.<名>]` 逐项覆盖） | 文档 |
| LLM 提示语 | `book.toml [llm.prompts]`（`lead`／`summary`，占位符 `{pkgs}` `{lines}` `{title}` `{top}`）；不写则用语言包的 `prompts`，语言包也没有时用内置英文兜底 | 文档 |
| LLM 起草契约 | `book.toml [llm_tasks]`（可缺省；`[llm_tasks.default]` 与 `[llm_tasks.tasks.<名>]` 给 `min_chars`/`max_chars`/`single_paragraph`/`allow_unknown_digits`，判据在 `lib/_llm_contract.py`） | 文档 |
| 书籍身份与展示文案（书名、作者、页眉、产物名） | `data/book/book.toml [book]/[project]` | 文档 |

`style_schema.py` 会拒绝把叙述模板塞回 `style.json`（`generation.templates`）
或把展示文案放进配置（`project`），保证两边不串味。

## 3.5 归档与测试报告（base.json）

```json
"archive": {"dir": "data/archive", "retention_days": 45},
"reports": {"dir": "test-reports", "retention_days": 30}
```

- `archive.dir`：手稿与产物的日期归档根目录；`retention_days` 缺省 45 天（只保留最近 45 天）。
- `reports.dir`：测试报告目录；`retention_days` 缺省 30 天。
- 两者都只进不出、不参与构建，已在 `.gitignore` 里。

## 4. 语言包（language/zh.json）

```json
{"code": "zh",
 "sections": {"guide": "本章导读", "summary": "本章小结",
              "exercises": "延伸思考", "further": "延展阅读"},
 "exercise": {"hint_prefix": "提示", "review_prefix": "回顾"},
 "terms": {"reference_line": "术语参考", "glossary_title": "术语表",
           "glossary_link": "back/glossary.md"}}
```

换语言 = 换一份 JSON；审计脚本按包里写的名字匹配手稿。

`book.toml [sections].per_chapter` 写的是这里的**键**，不是名字：

```toml
[sections]
per_chapter = ["guide", "summary", "pitfalls", "exercises", "further"]
```

书决定「欠哪几段」，语言包决定「叫什么」。键不在包里时 `make.py check` 直接报错并列出可用键，
不会出现「检查静默跳过」。

## 5. LLM 配置

### 源码 → 手稿是否用 LLM

`book.toml` 的开关决定 ingest 阶段要不要让 LLM 起草**导读**与**小结**两段散文：

```toml
[llm]
ingest_prose = false   # 默认关；开则走 chapter-draft / summary 场景
```

事实、源码坐标、表格、练习、交叉索引**永远确定性**，开关只影响这两段叙述文字；
provider 不可用时自动回退到确定性文本并在 stderr 打一行警告，不会中断 ingest。
命令行另有 `--llm`（只影响本次运行），TUI 里是菜单下方单独的 `l` 键（菜单项 `1)` 跑的是确定性路径）。

`llm_provider.json` 定义 provider 与路由，`llm_settings.json` 定义生成参数：

```json
{
  "providers": {
    "deepseek-main": {
      "kind": "anthropic",
      "base_url": "https://api.deepseek.com/anthropic",
      "credentials_ref": "deepseek-main",
      "api_key_env": "DEEPSEEK_MAIN_API_KEY",
      "models": ["deepseek-v4-flash"]
    }
  },
  "default_provider": "deepseek-main",
  "routing": {"scenario": {"summary": "deepseek-main"}, "book": {}, "chapter": {}}
}
```

优先级：`chapter` > `book` > `scenario` > `default_provider`。

`kind` 决定协议：`anthropic` 走 Messages 接口（`POST /v1/messages`、`x-api-key`
鉴权），`openai-compatible` 走 `chat/completions`（`Authorization: Bearer`）。
仓库默认只配置真实 provider：`opencode-go`（`default_provider`）与 `deepseek-main`（`review`
场景）；`mock` 仍由代码支持，需要完全离线时临时加一个 `{"kind": "mock"}` 条目即可。

密钥不写进仓库：环境变量（`api_key_env`）优先，其次 `data/config/llm_key.json`
的 `providers.<credentials_ref>.api_key`，该文件被 `.gitignore` 忽略。端点与模型
只有一个事实来源——`llm_provider.json`；密钥块里写 `endpoint` / `model` 仅作临时
覆盖（例如换网关），不写则完全跟配置走。

**优先级与回退**：`providers.<名>.priority` 数值小者靠前。一次调用先走路由
指定的 provider，失败（无密钥、端点报错、响应不可解析）则按 priority 依次回退，
全部失败才抛出聚合错误。`pacing.min_interval` 是端点级节流：请求前按上一笔时间
自动等待，避免超出订阅节奏。

**强度（thinking level）**：路由项可写成对象，按场景指定思考强度：

```json
{"routing": {"scenario": {
   "chapter-draft": {"provider": "deepseek-main", "thinking": "medium"},
   "chapter-polish": {"provider": "deepseek-main", "thinking": "high"},
   "review": {"provider": "opencode-go", "thinking": "high"}}},
 "thinking_levels": ["off", "low", "medium", "high"]}
```

缺省强度来自 `llm_settings.json` 的 `defaults.thinking`（默认 `low`），也可在
`thinking.scenario/book/chapter` 覆盖；越界值直接报错。强度会作为
`reasoning_effort` 传给 openai-compatible provider；`mock` 条目会把它回显出来便于测试。

## 5.1 LLM 的计价、用量与上限

每次 LLM 调用都会记账：token 与费用写在结果的最后一行，明细逐行追加到
`bookwright/logs/llm-usage.jsonl`（gitignored，可以按天/按场景统计）。

单价放在 `data/config/llm_pricing.json`，按**百万 token** 计、用 provider 自己的货币：

```json
{"currency": "USD",
 "models": {"deepseek-v4-flash": {"input_per_mtok": 0.28, "output_per_mtok": 0.42}}}
```

- 表里没有的模型照样能调用，只是费用显示 `未定价`——不猜价格。
- **多币种**：每个模型在自己的货币里记价（`models.<名>.currency`），账本按模型货币累加；
  显示统一换成 `display_currency`（缺省 **CNY**），换算走 `fx` 里“货币 → 人民币”的手工锚点。
  锚点缺失时不硬换，直接显示原币种金额（如 `2.5000 USD`）。
- **价格从哪来**：`models` 现直接取自 investor-review 项目的参考表（该表按其官方定价页核对，
  `_source`/`_fetched` 记来源与日期），共 39 个模型；键名以 `-` 结尾的是**前缀规则**，
  覆盖带日期戳的变体（`claude-sonnet-5-` 命中 `claude-sonnet-5-5-20260928`），精确名优先。
  部分模型还带 `peak` 子段（DeepSeek 峰谷价）——**只记录、未计价**，接入峰谷前不会用到。
- **怎么更新**：按厂商定价页核对后改 `models` 与 `_source`/`_fetched`；项目不做联网取价
  （检查与构建零出站），价格永远是人确认过的快照，而不是抓来的数字。
- 调用前的预估：`入 ~N token`（按 3.5 字符/token 估）+ `出 ≤max_tokens`，给出费用区间；
  预估永远在真正请求之前打印，`llm-ask` 与「源码 → 手稿（LLM）」都有。
- 上限：`llm_settings.json` 加 `"daily_cost_limit": 3.0`（0 或缺省 = 不设限）。今日累计
  达到上限后，结果里会多一行 `⚠ 今日 LLM 花费 … 已达上限 …`；它是提醒，不阻断调用。
- 想知道今天花了多少：`bookwright/scripts/bookctl llm-ask ""` 的预估行末尾就带今日累计，
  或直接看 `bookwright/logs/llm-usage.jsonl` 里 `at` 以今天开头的行。

## 6. 改完怎么验证

```bash
python bookwright/src/python/make.py check    # 配置一致性、门禁全量
python bookwright/src/python/make.py doctor   # 依赖与环境
```

## 7. 三个版本

- **工具版本**：`lib/_version.py`（或被 `base.json [sources].tool_version` 覆盖）。
- **源码版本**：`base.json [sources].version` 优先，否则读源码清单（pom/pyproject/Cargo）。
- **书籍版本**：`book.toml [book].version`；封面版本回写自它。管理文档与用户文档写的是**软件版本**（`lib/_version.py`），两者不混用。

`bookctl status` 会打印 `versions : tool … source … doc …`，合并稿首行写
`<!-- versions: … -->` manifest，`make.py check` 里的 `versions` 门禁负责校验。
