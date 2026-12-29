# 配置指南

> 维度：**配置——改哪个文件、改了生效在哪里、改错会怎样**
> 软件：bookwright — 源码分析成书工具 v0.10-dev

所有可调项都在 `bookwright/data/` 下的配置文件里，程序只通过配置取值，改配置不需要改代码。
配置分**两种身份**，这是本文的主轴：

- **书籍配置**（`books/<书标识>/meta/*.toml`）——这份稿子**是什么**：书名、版本、章节顺序、读哪棵源码树、
  封面行名、编辑风格档、书级 LLM 开关。换一本书，整份替换。
- **基础配置**（`data/config/base.json`）——工具链**按什么口径跑**：语言后缀、基线路径、
  门禁阈值与预算、版式与字体、并发与超时、日志与归档。换一本书通常原样照用。

风格与文案另有三处：`style.json`（写作与质量阈值）、`data/language/<code>.json`（骨架名与提示语）、
`data/templates/templates.toml`（叙述模板）。**阈值与策略进配置，身份与结构进书**，两者不混写。

## 0. 先看：键属于哪个文件

| 文件 | 管什么 | 换一本书 | 谁判它 |
| ---- | ------ | -------- | ------ |
| `books/<书标识>/meta/book.toml` | 身份、路径、源码树与分析口径（语言、包前缀）、禁用词表、章节结构、H1 编号、包归属、封面行名、版本、编辑风格档、书级 LLM 开关与契约 | 整份替换 | `config_schema.py`、`version_consistency.py` |
| `books/<书标识>/meta/case-studies.toml`、`glossary.toml`（可选） | 案例流水线与附录开篇、术语中英别名 | 按需 | `structure.py`、`content_depth.py` |
| `data/config/base.json` | 语言后缀表、基线路径、门禁阈值与预算、版式与字体、并发与超时、日志/归档/报告保留期 | 通常照用 | `config_schema.py`、各门禁 |
| `data/config/style.json` | 写作与质量阈值、图注词表、生成容量、文件长度预算 | 通常照用，可调 | `style_schema.py`、各门禁 |
| `data/language/<code>.json` | 章节骨架名、练习提示语、术语提示行 | 按语种换 | `structure.py` |
| `data/templates/templates.toml` | 叙述模板（引言、深读要点、学习目标行） | 按书调文案 | 文档门禁、生成器 |
| `data/config/llm_*.json` | provider、路由、生成参数、单价 | 通常照用 | `llm_policy.py` |

**三处跨文件的合并**，只有这三处：

1. `[sources]`：`base.json [sources]` 与 `book.toml [sources]` 合并，**书里的同名键覆盖前者**。
   读哪棵树（`src_main`、`roots`、`repo`、`version`）与分析口径（`languages`、`package_prefix`）
   都是这本书的事实，放书籍配置；`suffixes`（哪种后缀算哪种语言）是工具链知识，留基础配置。
2. 阈值：风格阈值读 `style.json`，工具链阈值读 `base.json [toolchain]`；同一键两边都写时
   `style.json` 覆盖。`book.toml` 只承载书级区间类声明（如 `[quality] chapter_lines`，见 §1.14），
   其余阈值不写在这里——写了会被 `config_schema` 判为未登记。
3. 禁用词表：`book.toml [toolchain] book_vocabulary` 整份覆盖 `base.json [toolchain]` 的同名列表，
   列表不合并；书里没写才用树级缺省。

**键的存在性不靠读代码确认**：`lib/_defaults/config-schema.json` 为每个键登记「文件 → 键 → 读者」，
`audit/config_schema.py` 判三种问题——配了没人认识的键、登记行没有读者、同一键在 `book.toml` 与
`base.json` 各写一遍。开放表（`chapters.*`、`baselines`、`style_rules` 等）在登记表的 `open_tables`
里，可自由增删子键。新增一个键时，代码与登记行放进同一个 diff。

本文解释每个键的**含义与后果**；「有没有这个键、谁在用」由登记表与 `config_schema.py` 判，
两边不重复。

## 1. 书籍配置（`books/<书标识>/meta/book.toml`）

书身份文件两种布局等价：`<书根>/books/<书标识>/meta/book.toml` 与 `<书根>/book.toml`；判定只看能否读到
`book.toml`，`[paths]` 一律相对**书根**解析。

### 1.1 `[book]` 身份

| 键 | 决定什么 | 不写或改错会怎样 |
| --- | --- | --- |
| `title` | 书名，进合并稿标题、封面、页眉 | 缺省时报配置问题，产物标题为空 |
| `version` | **书籍版本**（不是工具链版本），封面版本行回写自它 | 缺省时封面版本行留空；`versions` 门禁比对三者 |
| `merged_name` | 产物文件名前缀：`dist/<merged_name>.md/.html/.pdf/.epub` | 改它等于换产物名，旧的 `dist/` 文件不会自动清理 |
| `defaults` | `true` 时，缺失的键逐键取包内默认值（`lib/_defaults/`），新书可以只写差异 | 默认 `false`：不写 `defaults` 时缺键就按缺省常量走，不读包内默认文件 |
| `diagram_form` | 图的形态：`ascii` 或 `image`；同一张图可同时带图片引用与 `<!-- ascii-fallback -->` 之后的 ASCII 围栏，此键决定哪个进合并稿；`ascii` 下没有回退的图片照原样保留并在构建输出里点名计数 | 缺省 `ascii`；这是书籍的事，工具链不设树级默认 |

```toml
[book]
title = "某系统源码剖析"
version = "1.0"
merged_name = "code-analysis"
```

### 1.2 `[project]` 展示文案

渲染器读这一表；`style_schema.py` 明确拒绝把这些文案塞进 `style.json`。

| 键 | 出现在 | 谁读 |
| --- | --- | --- |
| `display_title_zh` / `display_title_en` | 封面、HTML `<title>`、EPUB 元数据；缺省回退 `[book].title`（`display_title_zh` 与书名同义时不必重复写） | `manuscript/cover.py`、`render/to_html.py`、`render/to_epub.py` |
| `author` | 封面作者行、EPUB `dc:creator` | `audit/content_volume.py` |
| `email` | 封面联系行（缺省则不印） | `audit/check_architecture.py` |
| `publisher` | 版权页与 EPUB `dc:publisher` | `audit/version_consistency.py` |
| `running_head` | PDF 页眉的跑标题条；缺省回退 `[book].title`（要短标题时才写） | `render/to_pdf.py`、`audit/version_consistency.py` |
| `breadcrumb_root` | HTML 面包屑的根名 | `render/to_html.py` |
| `description` | EPUB 简介、合并稿摘要 | `render/to_epub.py` |
| `source_upstream` | 被分析项目的短名，供前言「与未来版本的兼容性」一段使用（模板里的 `{source_upstream}`） | `lib/_facts.py` |

### 1.3 `[paths]` 目录

所有路径相对书根；`data/` 的上一级就是书根。

| 键 | 默认 | 存什么 |
| --- | --- | --- |
| `manuscript` | `books/<书标识>/manuscript` | 手稿（唯一可编辑的内容源） |
| `dist` | `dist` | 产物（生成物，可删可重建） |
| `docs` | `docs` | 文档目录 |
| `tmp` | `books/<书标识>/tmp` | 一次性脚本、`--force` 备份（随时可清空） |
| `cache` | `books/<书标识>/cache` | 字体索引、HTML 分片（可重建但有成本） |
| `srcref` | `books/<书标识>/srcref` | 被分析源码的 git 克隆目录（`[sources].repo` 时由 `fetch_source.py` 写入） |
| `state` | `books/<书标识>/state` | 派生状态，ingest 每次重建（不入库） |
| `templates` | `data/templates` | 叙述模板 |
| `diagrams` | `assets/diagrams` | 图片型图源的资产目录（相对手稿树）。引用写相对路径；`links.py` 缺文件即判红，`to_html` 找不到就在页面上写明「缺图：…」而不是渲染成坏图 |
| `book` | `books/<书标识>/meta` | 本书专属文件（book.toml / case-studies / glossary） |
| `baselines` | `books/<书标识>/baselines` | 已评审存量的账本目录 |
| `library` | `..`（书根的父目录） | 其他书所在目录；多书切换时用它列出候选 |
| `cover_image` | 空 | 可选封面图（书根下的相对路径），留空则不生成 |

### 1.4 `[sources]` 读哪棵树

**这一节属于书身份**：同一套工具链分析不同的树，换的是这里。

```toml
[sources]
src_main = "../src/main"       # 单根；路径相对书根，可以指向书外
pom_root = "../pom.xml"        # 可选：清单文件（版本与依赖来源）
test_root = "../src/test"      # 可选：测试树，只为封面「测试文件数/行数」
version = "2.5.259-SNAPSHOT"   # 可选：清单解析不到时用
# roots = [{ label = "main", path = "../src/main" }, { label = "fuzz", path = "../fuzz" }]
repo = "https://github.com/owner/project"   # 可选：从 git 克隆到 books/<书标识>/srcref/
ref = "main"                                # 可选：分支/标签/提交
```

| 键 | 决定什么 | 改错会怎样 |
| --- | --- | --- |
| `src_main` | 被分析的源码树根（单根时用它） | 路径不存在时 ingest 报「找不到源码树」；`source_refs` 的坐标全部失效 |
| `roots` | 多棵树：每项 `{label, path}`，`label` 必填且唯一 | 与 `src_main` 二选一；重复 `label` 直接报配置错误（清单、坐标、日志都按 label 键） |
| `repo` / `ref` | 源码在 git 仓库里时，先克隆到 `books/<书标识>/srcref/<owner>__<name>/` 再分析 | 声明 `repo` 但还没克隆时，`source_tree()` 报错并给出要执行的命令；`--update` 会 fetch + checkout 到 `ref` |
| `pom_root` | 版本与依赖清单的位置（Java 用 `pom.xml`） | 缺省时按语言适配器探测；探不到则 `[sources].version` 兜底 |
| `test_root` | 测试树，仅用于封面「测试文件数/测试行数」 | 缺省时这两行留空 |
| `version` | 被分析源码的版本，清单解析失败时的兜底 | 影响封面版本行与 `versions` 门禁的「源码版本」一项 |
| `languages` | 分析哪些语言（`java` / `python` / `rust` / `kotlin` / `go` / `c`，可多选） | 多语言时 inventory 的包键加语言前缀（`java:<包前缀>`）；写不支持的语言直接报错 |
| `package_prefix` | 包前缀：坐标、包归属、`<包前缀>` 匹配都以它为基准 | 改它等于换一棵树的口径；`doc_drift` 也会按它判文档里的包名 |

`languages` 与 `package_prefix` 是分析口径中属于书的那一半，和「读哪棵树」一样写在这里；`suffixes`
属于工具链知识，见 §2.1，书里写同名键仍会覆盖它。

### 1.5 `[chapters]` 章节结构与 H1

| 键 | 决定什么 | 判据 |
| --- | --- | --- |
| `files` | 阅读顺序（数组即顺序）；`cover.md` 是合并稿的前件 | `structure.py` 要求每个文件恰好一个 h1，且顺序与这里一致 |
| `front_glob` / `back_glob` | 前件（序、版权、阅读指南）与后件（术语表、索引、参考）的通配 | 只影响合并，不进章节编号 |
| `titles` | 每个文件贡献的 H1 标题，`["总体架构"]` 一项一个 H1 | 与手稿 H1 文本比对 |
| `numbering` | H1 编号，跨文件唯一 | **必须唯一**；`ingest/` 与 `manuscript/renumber.py` 都读它，门禁比对 |
| `coverage` | 该文件覆盖书中的哪些章（**允许重复**） | 用于篇幅均衡度量（`audit/balance.py`） |
| `packages` | 单主责：每个源码包只归一章 | **必须唯一**；否则 `gate_trace`、`check_architecture` 报「包归属冲突」 |
| `blurbs` | 前言「内容概要」表的一行一章：键是章号 `"1"` 或附录字母 `"A"` | 表在 `<!-- generated:contents -->` 之间，由 `render/merge.py` 合并时经 `lib/_facts.py` 生成/替换，`version_consistency` 判 |
| `generated_blocks` | 按章声明要插入哪些生成块：一张「章文件 → 块名列表」的表（块名为骨架给的名字，如 `packages`、`api`）。空列表＝该章不插任何生成块；未声明的章沿用骨架全量（与现行行为一致） | `ingest/factblocks.py`：列出的章只插点名的块（`--block` 只能收窄、不能放宽），声明了骨架没有的块即以 2 拒绝 |
| `ladder` | 本书四层阅读阶梯的层名列表；`audit/book_quality.py` 逐章数每个 `## N.X <层名>` 是否齐全，空列表表示该判据不适用 | 空列表时报告记 `n/a`，不把缺层算成 `0/4` |

```toml
[chapters]
files = ["cover.md", "ch1-<主题>.md", "appendix-a-<主题>.md"]
front_glob = "front/*.md"
back_glob = "back/*.md"

[chapters.titles]
"ch1-<主题>.md" = ["总体架构"]

[chapters.numbering]
"ch1-<主题>.md" = [1]

[chapters.coverage]
"ch1-<主题>.md" = [1]

[chapters.packages]
"ch1-<主题>.md" = ["org.example", "org.example.core"]

[chapters.blurbs]
"1" = "发展历史、核心特性、与其他嵌入式数据库的对比"
"A" = "一条 SELECT 全链路、一次事务 COMMIT、一次崩溃恢复"

[chapters.generated_blocks]
"ch1-<主题>.md" = ["packages", "api"]
"appendix-a-<主题>.md" = []
```

### 1.6 `[sections]` 必备小节

书决定「欠哪几段」，语言包决定「叫什么」：

```toml
[sections]
per_chapter = ["guide", "summary", "pitfalls", "exercises", "further"]
```

键名来自 `data/language/<code>.json` 的 `sections`（§4）。键不在包里时 `make.py check` 直接报错
并列出可用键，不会出现「检查静默跳过」。

### 1.7 `[cover]` 封面「源代码信息」表

数值不写在配置里：`manuscript/cover.py` 从源清单与两棵树测量后写回，这里只给**行名**。
换一本书只改行名，不改脚本。

| 键 | 行内容 |
| --- | --- |
| `version_row` | 被分析源码的版本 |
| `files_row` / `lines_row` | 源文件数 / 源码行数 |
| `test_files_row` / `test_lines_row` | 测试文件数 / 测试行数（需 `[sources].test_root`） |
| `total_row` | 代码总规模 |
| `changed_row` | 源码变更：默认写「清单刷新日期」，`changed_note` 可覆盖这一行的措辞 |

### 1.8 令牌：手稿里不手抄版本号

封面与前置页（`books/<书标识>/manuscript/front/*.md`）写令牌，合并时由 `lib/_facts.py` 回填。
`version_consistency` 判两件事：前置页不得出现手写版本号，合并稿不得残留未回填的令牌。

| 令牌 | 取值 |
| --- | --- |
| `{{book_version}}` | `[book].version` |
| `{{book_date}}` | 手稿最后更新日期（git 日期，否则 mtime） |
| `{{display_title_en}}` / `{{display_title_zh}}` | `[project]` 的两个标题（封面 H1 与 H2 由这里给） |
| `{{source_version}}` | 被分析树的版本（源清单优先，其次 `[sources].version` / 清单文件） |
| `{{source_files}}` / `{{source_lines}}` | 源码树的文件数与行数（源清单的 `totals`，没有清单时现场量树） |
| `{{test_files}}` / `{{test_lines}}` | 测试树的文件数与行数（需 `[sources].test_root`） |
| `{{source_total}}` | 上两者之和，`N 个文件 · N 行` |
| `{{source_changed}}` | 源清单刷新日期，`[cover].changed_note` 可覆盖措辞 |
| `{{ack_toolchain}}` / `{{ack_reviewers}}` / `{{source_compat}}` / `{{disclaimer}}` | 整段通稿：文字在 `data/templates/templates.toml [tokens]`；段内 `{tool}`／`{tool_zh}` 取自 `lib/_version.py`，`{source_upstream}` 取自 `book.toml [project].source_upstream`，`{source_checker}` 是工具链自带的坐标核验脚本 |

封面的「源代码信息」表也走这条路：`cover.md` 只写令牌，`cover.py` 把值写进
`tmp/build/cover-facts.json`（构建中间物，不是交付产物），合并时回填——构建不写手稿。量不到的值（例如新书还没配源码树）保持令牌，
`version_consistency` 会把「合并稿残留令牌」判红，而不是填 0。

### 1.9 `[editions]` 版本

不声明即单版本，目录与产物名都不变：

```toml
default_edition = "main"     # 多于一个版本时必填
[editions]
main = "主版本"
[editions.abridged]          # 版本也可以是表：display / merged_name / chapters 覆盖
display = "删节版"
```

| 形态 | 含义 |
| --- | --- |
| `name = "显示名"` | 只给显示名，其余与主版本相同 |
| `[editions.<name>] display` | 显示名 |
| `[editions.<name>] merged_name` | 该版本的产物名前缀 |
| `[editions.<name>] chapters` | 该版本的章节表（覆盖 `[chapters]`） |

### 1.10 `[editing]` 编辑风格档

`[editing.profile].name` 选一档——`manual`（手册型）、`tutorial`（教程型）、`hands-on`（实战型），
预设写在 `lib/_editorial.py`；`[editing.elements.<名>]` 只写要覆盖的键。

| 元素 | 判什么 | 可覆盖的键 |
| --- | --- | --- |
| `learning_goals` | 每章开头「章节要点」块的条目数 | `enabled`、`heading`、`section`、`min_items` |
| `key_points` | 每处「本章小结」小节的条目数 | 同上 |
| `pitfalls` | 每个手稿文件的「常见误区」条目合计（多章文件累加） | 同上 |
| `code_listings` | 代码清单数：围栏语言是 `[sources].languages` 之一且正文是源码，或围栏里带 `文件:行号` 坐标的摘录；画出来的图（框线、箭头、树线）不算 | `enabled`、`section`、`min_items` |
| `term_pairs` | 术语英文原名数：`中文（English）` 形态，以及术语表 `[aliases]` 里中英两侧都出现过的条目（按英文原名去重，大小写归一） | 同上 |
| `callouts` | 提示区块数：引用块，或以粗体标签起行且标签以某个标记词开头 | `enabled`、`section`、`min_items`、`markers`（默认 `注意` / `提示` / `警告`） |
| `table_density` | 每千行表格张数 | `enabled`、`section`、`min_per_1000_lines` |

判据是双向的：必选元素低于下限、或**必选元素**的计数低于 `books/<书标识>/baselines/editorial.json` 记的数，
都会失败；未启用的元素只报数、不判红——没约定下限就不该凭空失败。

基线跟档位绑在一起：基线里记着它是在哪一档量的，改了 `[profile].name` 先跑
`audit/editorial.py --update-baseline` 重记，否则判据直接退 1——一档的读数不能拿去比另一档的下限。
`--update-baseline` 不许把**已记录的必选元素**计数记低；确属有意（例如判据定义收紧）时加
`--accept-shrink --reason "<理由>"`，理由写进基线的 `accepted_shrinks`。

```bash
python bookwright/src/python/audit/editorial.py                    # 逐章计数 + 必选元素是否达标
python bookwright/src/python/audit/editorial.py --update-baseline  # 审过之后记账（只许升）
```

### 1.11 `[llm]` 与 `[llm_tasks]`（书级）

| 键 | 决定什么 | 缺省 |
| --- | --- | --- |
| `[llm].ingest_prose` | ingest 是否让 LLM 起草**导读**、**小结**、深读要点下的源码精读（`section`）、经典设计综述（`architecture`）、关键流程与协作（`flows`）与经典设计权衡（`tradeoffs`）等叙述文字 | `false`（`--llm` 只在直接运行 `ingest/chapters.py` / `ingest/chapter_plan.py` 时有效，只影响本次运行；经 `bookctl`/`app/cli.py` 用 `analyze-llm` 动作） |
| `[llm].longform_review` | LLM 模式（`analyze-llm` 与 `replan-chapters`）生成/重写章节后是否自动做一轮有界长文审稿与修复（只读报告 `state/longform-report.json`，不改手稿）；独立 `longform-review` 动作不受此开关限制 | `true`（缺键旧书按 `true`） |
| `[llm].longform_rounds` | 自动长文审稿的起草/审稿/修复轮数，取值钳到 `1..3`；每轮调用数随轮数增加 | `1`（缺键旧书按 `1`） |
| `[llm.prompts]` | 书级提示语，按任务名覆盖：`lead` / `summary` / `section` / `architecture` / `flows` / `tradeoffs` / `plan` / `review` / `review_technical` / `review_structure`，占位符见 `lib/_llm_prompts.py` 的内置兜底 | 语言包的 `prompts` → 内置英文兜底 |
| `[llm_tasks.default]` | 起草契约的默认档：`min_chars` / `max_chars` / `single_paragraph` / `allow_unknown_digits` | 代码内置值 |
| `[llm_tasks.tasks.<名>]` | 按任务的契约覆盖，判据在 `lib/_llm_contract.py`；`flows`/`tradeoffs`/`mechanism` 默认 400–4000 字，可由书覆盖 | 继承 `default` |

生成后置长文审稿随 `[llm].longform_review` 开启，只审前 3 章、每章最多 3 个长文任务、总计 6 个任务（默认 1 轮），失败只追加一行 `LLM 长文审稿：未完成…`，不改变生成动作退出码、不写手稿与基线。

事实、源码坐标、表格、练习、交叉索引**永远确定性**，开关只影响那两段叙述文字；provider 不可用时
自动回退到确定性文本并在 stderr 打一行警告，不会中断 ingest。provider 与路由见 §5。

### 1.12 书级数据文件（按书可选）

| 文件 | 内容 | 读它的门禁 |
| --- | --- | --- |
| `books/<书标识>/meta/glossary.toml` | 术语中英别名与「不算术语」词表 | `content_depth.py`、`manuscript/terms.py` |
| `books/<书标识>/meta/case-studies.toml` | 案例流水线（`scenario -> steps`）、附录标题/开篇、思考题 | `structure.py`、`audit/exercises.py` |

`[headers.<scenario>]` 可以只给部分键；缺的键回落到语言包。

### 1.13 `[toolchain]` 本书的禁用词表与模板版本

```toml
[toolchain]
template_version = 12
book_vocabulary = ["<类型名>", "<组件名>", "<书名>"]
```

只在本书语境里才有意义的词（类型名、组件名、产品名、书名）不得出现在 `src/python/` 的代码里，
`audit/check_architecture.py` 按这张表判。词表是书的事实：一首清单一个文件，两本书各写各的；整份
覆盖 `base.json [toolchain]` 的同名列表（列表不合并），不写的书才用树级缺省。

`template_version` 是本书已同步到的打包默认模板包版本（正整数）：新书脚手架自动写入当前版本，
缺失该键的既有书按版本 0 处理。`bookctl sync-templates`（或直接运行 `core/template_sync.py`）
会补齐 `base.json`/`style.json` 缺失键、`templates.toml` 与语言包缺失键、缺失基线种子，并只改写这一项；
`bookctl sync-templates --force` 另用打包默认覆盖 `templates.toml` 与语言包中默认管理的键，
始终保留书自己的配置值、章节、sources 与已有基线。预览用 `template_sync.py --check` 或 `--dry-run`。
需要彻底按打包默认重建当前书时用 `bookctl rebuild-book --force`（TUI 书籍管理屏 `5`，Web 同名按钮）：
只保留书名、目录名、`[sources]` 的 `repo`/`src_main`/`languages` 与 `srcref/` 克隆，其余配置、模板、语言包、
基线、状态、缓存、产物与占位手稿重新生成，版本回到 0.1，随后按 TUI `1-1` 用 LLM 生成新书。

### 1.14 `[quality]` 与 `[figures]` 书级判据声明

| 键 | 决定什么 | 缺省 / 读法 |
| --- | --- | --- |
| `[quality].chapter_lines` | 正文每个文件（按文件非空行计，不按章）的章长区间 `[下限, 上限]` | 未声明时回落 `style.json [quality] min_chapter_lines/max_chapter_lines`，`audit/book_quality.py` 在报文里写明「默认值：书未声明」 |
| `[figures].provenance_required` | 要求图带出处标记的章文件列表 | 空列表表示不额外要求；已有出处的图仍逐张核对；清单列了不存在的章判红 |
| `[figures].template_phrases` | 本书图体空壳判定的模板句列表 | `audit/placeholders.py` 先用它判图体是否只有模板框；未命中再走结构判据 |

## 2. 基础配置（`data/config/base.json`）

容器书可在本书 `meta/config/{base,style}.json` 与 `meta/templates/templates.toml` 保留自己的副本，
存在时优先于树级 `data/config` 与 `data/templates`，未保留时回退树级文件；`llm_*.json` 始终读树级配置。

这一份是**工具链口径**：同一份配置可以服务不同的书（`[sources]` 里的后缀表、阈值、版式、并发、
保留期都在这里）。本书的 `[toolchain]` 只写与打包默认值不同的键。

```json
{
  "paths": {"snapshots": "data/snapshots"},
  "sources": {"suffixes": {"java": ".java"}},
  "baselines": {"coverage": "coverage.json"},
  "toolchain": {"coverage_fail_under": 100, "pdf_max_mb": 12, "epub_max_mb": 10},
  "logging": {"level": "INFO", "dir": "logs", "retention_days": 14},
  "archive": {"dir": "data/archive", "retention_days": 45},
  "reports": {"dir": "test-reports", "retention_days": 30},
  "tmp": {"retention_days": 45}
}
```

### 2.1 `[sources]` 语言后缀

| 键 | 决定什么 | 改错会怎样 |
| --- | --- | --- |
| `suffixes` | 语言 → 文件后缀，**唯一来源**（开放表，可加自定后缀） | 缺一门语言的后缀时适配器挑不到文件，清单为 0 |

「读哪棵树」与分析口径（`languages`、`package_prefix`）是书的事实，见 §1.4；两边同名时书里覆盖这里。

### 2.2 `[baselines]` 基线路径

键是**门禁名**，值是基线文件名（如 `claims.json`），实际文件落在本书 `[paths].baselines` 下（有 edition 时再分目录）；缺某个键时回退 `<门禁名>.json`。开放表。

```json
"baselines": {"ascii": "diagrams.json",
              "coverage": "coverage.json",
              "claims": "claims.json"}
```

`manuscript/baselines.py --check` 会报空账本、无法读取、无门禁认领的旧文件名。基线是**棘轮**：
记录已评审的存量，只许收紧，重记要过审（各门禁的 `--update-baseline` 或 `--record`）。

### 2.3 `[paths]`、`[logging]`、`[archive]`、`[reports]`

| 键 | 默认 | 作用 |
| --- | --- | --- |
| `paths.snapshots` | `data/snapshots` | 手稿快照目录（只读对照点，入库） |
| `logging.level` | `INFO` | 日志级别；`BOOK_LOG_LEVEL` 环境变量优先 |
| `logging.dir` | `logs` | 日志目录（按天滚动，不入库） |
| `logging.retention_days` | `14` | 运行日志保留天数 |
| `archive.dir` | `data/archive` | 手稿与产物的日期归档根（`build` / `deliver` 结束时各存一份） |
| `archive.retention_days` | `45` | 归档保留天数 |
| `reports.dir` | `test-reports` | 测试报告目录（`test_report.py run` 写） |
| `reports.retention_days` | `30` | 报告保留天数 |
| `tmp.retention_days` | `45` | 临时目录里的文件保留天数：`books/<书标识>/tmp/` 与树级 `data/tmp/`，构建开始时按 mtime 清；缺省取 `archive.retention_days` |

这三类目录只进不出、不参与构建，全部不入库。`tmp` 相反：它是草稿区，随时可清空，按上面的窗口按龄删除，不删 `dist/`、`state/`、手稿与 `cache/`，也不跟随符号链接；判据与实现见 `technical.md` §「临时目录的保留期」。

跑测试不会写这里的 `tmp/`、`cache/`、`state/`、`dist/`，也不写树级 `data/tmp/` 与 `logs/`：测试日志、产物与临时文件只落会话私有临时目录；清理 `tmp/` 不影响测试隔离。

### 2.4 `[toolchain]` 门禁阈值与预算

| 键 | 默认 | 判什么 | 改错会怎样 |
| --- | --- | --- | --- |
| `coverage_fail_under` | `100` | 全仓分支覆盖率红线（`make.py cover`）：本书快档已满覆盖，禁止新增未覆盖行 | 调高前先看 `--estimate` 与 `report health` 的最薄模块 |
| `coverage_min_per_file` | `100` | **未登记**文件的逐文件下限：新模块必须全测 | 已登记在 `books/<书标识>/baselines/coverage.json` 的文件改按自己的数字棘轮，不再套这个下限 |
| `function_length_warn` | `60` | 超长函数的提醒线；线本身不判红，判的是每文件超线函数个数相对 `books/<书标识>/baselines/function-length.json` 的记录值只许降 | 调低会让更多函数落到线上；基线重记是评审动作，不是跑一遍 |
| `coverage_file_tolerance` | `2.5` | 已登记文件覆盖率与记录值的噪声带（百分点）：跨环境差异在带内只标注 | 换解释器/依赖版本后先看 `report health` 再动它 |
| `code_share_max_pct` | `85` | 一章里代码块行数占全章行数的上限（`audit/code_density.py`）：提高符号密度不能靠贴代码 | 以代码清单为主的章会顶到线上；真要放宽，先看该章 `符号/千行` 是否真的低 |
| `provenance_omit_ratio_max` | `1.5` | `figure_provenance --propose` 的第一道否决：`省略：` 成员数超过图上点名数的这个倍数就不算候选 | 调大等于接受「一条出处什么也没说」的区间；与下一项一起调 |
| `provenance_span_stretch_max` | `10` | `--propose` 的第二道否决：外壳宽度超过被点名数量的这个倍数就不算候选（防止整文件区间） | 同上；两项任一命中都退回 `示意：` |
| `long_line_chars` | `160` | 手稿里多长的一行算「超长行」（`audit/book_quality.py` 的读数按它计数） | 换字号或版心宽度后重调；改小会把表格行也算进来 |
| `baseline_drift_pct` | `20` | 记录值与实测相差多少百分比时，`audit/prose_quality.py` 在报告里点名「复核」 | 只提示不判红：记录值是评审结论，重记仍要人跑 `--update-baseline` |
| `long_sentence_chars` | `60` | 多长的一句算「长句」（`audit/prose_quality.py` 的长句比按它计数） | 英文书要比中文书宽松；与 `[prose] long_ratio_good/_bad` 的评分档位配套看 |
| `thin_section_chars` | `200` | h2/h3 小节**自身的正文**多短算「单薄」（`lib/metrics.py` 的 `thin_sections` 读数；`audit/compare.py` 的两版对比表按它印出数字） | 换版心宽度或章节粒度后重调；调大只改判定，不改读数口径——列表、表格、围栏都不计进小节正文 |
| `step_timeout_s` | `900` | `make.py` 单个步骤的超时 | 写死字面量会被 `check_architecture` 的 `WAIT` 判据拦住 |
| `test_timeout_s` | `900` | 单个测试进程的超时 | 同上 |
| `pdf_max_mb` / `epub_max_mb` | `12` / `10` | 交付产物的体积上限 | 超出即失败；改版式或加内容后先看体积 |
| `pdf_bytes_per_page` | `30000` | 体积预算随页数增长的上限（每页字节） | 与上一项是一对：大书按页放宽 |
| `pdf_split_by_chapter` | `true` | 按章分卷渲染（章前分页的前提） | 关掉会改变分页与分卷字体程序的数量 |
| `pdf_page_width` / `pdf_page_height` / `pdf_page_tolerance` | `595` / `842` / `2` | A4 判定（单位：PDF point） | 换纸张尺寸改这里，`verify_pdf` 的 `PAGE` 项按它判 |
| `pdf_text_layer_min_hits` | `100` | 文本层至少要能读出多少条（低于即失败） | 防止「PDF 只有图没有文字」 |
| `pdf_leading_ratio_min` / `_max` | `1.15` / `1.75` | 折行正文行距 ÷ 字号的区间（`DENSITY`，只量同一段折行正文的基线间距，表格/块间距不计） | 版式调完先看这项 |
| `content_floor_ratio` | `0.95` | 正文内容量相对基线的下限 | 与 `[baselines].content_volume` 配套 |
| `content_profile` | `baseline` | 内容量以哪一档口径比对 | 换档等于换一把尺子，先重记基线 |
| `pdf_page_ratio` / `epub_size_ratio` | `0.9` / `0.85` | 页数与体积相对基线的比例下限 | 只报不判还是判红，看各门禁的级别 |
| `ascii_max_cols` | `100` | ASCII 图宽度上限（CJK 记 2 列） | 超宽即失败（`audit/diagrams.py`） |
| `pdf_part_scale_min` | `0.95` | 一个 chapter part 在交付 PDF 里被印到的最低缩放比例（`audit/pdf_part_scale.py` 读 `state/pdf-part-scale.json`）；低于它又没记在 `books/<书标识>/baselines/pdf-part-scale.json` 里即失败。一条读数只对写它的那一版 PDF 有效：state 里的 `size`/`mtime_ns` 与 `dist/` 里当前文件不符时整条不判并说明原因（`_stages._describes`）；每版还会报「记了 N 页 / 全 M 页 · 未归属 K 页」，K 页是 1:1 印或变换读不出的页，本门禁不判 | 调高要求更多章节重排（表格是唯一会把整章缩下去的元素类）；调低等于放宽已接受的排版缺陷，棘轮不认。缺省只写在打包的 `base.json [toolchain]` 里，代码不留第二份字面量 |

### 2.5 `[toolchain]` PDF 侧开关

问的是不同的事，别混：

| 键 | 默认 | 做什么 | 什么时候该动 |
| --- | --- | --- | --- |
| `pdf_shrink` | 开 | 用 pikepdf（qpdf）只重写文件**结构**：对象流、交叉引用、内容流再压一遍，字体程序原样搬运；只在「更小且页数不变」时采用 | 几乎不用动；缺 pikepdf 时打印「未安装」而不改写 |
| `pdf_optimize` | 关 | 允许 ghostscript **重画页面**后再压。它对 CJK 子集字体会重建 `/ToUnicode`、带来文本层错位风险，任何参数档都躲不掉 | 换字体之后才考虑：打开构建一次，看 `TEXT_LAYER` 是否仍绿；安全则留着开，否则关回去 |
| `pdf_font_merge` | 开 | 合并期把各分卷的字体程序**焊成每面一份**（`render/pdf_font_merge.py`），并把每页内容流改写到统一码位空间；只在「页数不变、逐页文本逐字符相同、文件更小」三条同时成立时替换交付文件 | 看日志里的「字体合并」行：报「未采用」就是文本或体积那条没过，文件仍是未合并的那份，关掉即回到未合并的字节。码位超出该部分字形程序的字符会被跳过并计数，不会让整轮失败 |
| `pdf_type3_max` | `50` | 允许的 Type3 字体数上限（Type3 意味着字形被描成过程、未被嵌入） | 字体栈换过之后；超过即意味着有族没嵌进去 |
| `pdf_cjk_spacing_max` | `0.06` | 文本层里「相邻两个汉字之间读出空格」的对数占比上限（`CJK_SPACING`）。量的是**复制正文会不会夹空格**，不是版面上的字距 | 换字体之后：比值从千分之几跳到一成量级，说明字形被逐字定位。本书写 `0.06`（与默认一致）。另有棘轮：`books/<书标识>/baselines/cjk-spacing.json` 按版记「已接受值」，判定取它与上限中更紧的一条；`render/verify_pdf.py --record-cjk` 重记，记录值高于上限会被拒绝 |
| `prose_ratio_tolerance` | `0.5` | 逐章长句比棘轮的噪声带，单位是**百分点**：记录值与实测之差在这个范围内只标不判，超出才红。一次编辑让比值动 0.1 属正常，句子级抖动不该拦提交 | 容差太大等于放行变难读，太小等于每改一句都要切句；改它要连同 `baselines/prose_chapters.json` 的记录值一起评审 |
| `pdf_cjk_spacing_tolerance` | `0.002` | `cjk-spacing` 棘轮的噪声带：记录值与本版读数之差在带内只标注 | 换字体后重记（`--record-cjk`）时一并复核 |

### 2.6 `[toolchain]` 版式与字体

这些键写在**这本书的** `base.json [toolchain]` 里（不是 `book.toml`：版式与字体是排版策略，
换一本书可以完全不同）。只写想指定的，没写的键用档位缺省。

**生效顺序：档位 → `base.json [toolchain]` 的同名键 → `style.json` 的同名键**，逐键覆盖。
缺省不是写在代码里的数字，而是命名档位：`lib/_defaults/layout.json` 给出两档，
`[toolchain] layout_profile` 选一档（不写即 `reading`）。档位名不在表里算配置问题
（构建日志报出并回落默认档位），不会静默当成默认。改一个数就写那个键，不必把一整档抄一遍。

键的清单只有一份，就是那个文件：`audit/config_schema.py` 由它生成登记行，`audit/doc_drift.py`
检查它里每个键在这张表里都有解释。下表只解释，不是第二份清单。

| 档位 | 密度 |
| ---- | ---- |
| `reading`（默认） | 每行 40em，正文落在 14–16px（A4 上解出 16px＝12pt），本工具链自己的密度 |
| `compact` | 每行 45em，正文落在 13–14px（A4 上解出 14px），同页容纳更多字，代价是字号更小 |

| 键 | 作用 |
| --- | --- |
| `layout_profile` | 选哪一档缺省（默认 `reading`）；写它等于换一整组缺省，之后再逐键覆盖 |
| `layout_chars_per_line` | 每行容纳的 `em` 数（阅读度量，默认 40）；栏宽由它 × 正文字号得出；正文字号没显式配置时，反过来也是它决定字号 |
| `layout_chars_per_line_min` | 阅读区间下限（默认 36）；度量落在区间外，`verify_pdf` 的 `COLUMN` 项判失败 |
| `layout_chars_per_line_max` | 阅读区间上限（默认 46）；它同时是 `layout_body_min_ratio` 的参照行宽 |
| `layout_column_px` | 栏宽覆盖；写 `0`（默认）表示由度量推导，屏幕与纸面同一规则 |
| `layout_body_px` | 正文字号；写 `0`（默认）表示推导：**可印宽度 ÷ 阅读度量**（可印宽度 = 纸宽 − 2×`layout_print_margin_min_mm`），**向下取整**，所以推导出的栏宽永远不超出纸面；显式写数字则直接生效 |
| `layout_body_min_ratio` | 正文可读下限（默认 0.8）：推导出的字号不得低于「这张纸按阅读区间**最长**行能给出的字号」的这个比例；它**抬升**字号但不得把栏宽推出纸面，两者冲突时纸面优先，度量诊断会报出那处冲突；显式写了 `layout_column_px` 的布局不套用它 |
| `layout_body_min_px` / `layout_body_max_px` | 推导出的正文字号的上下限（默认 14–16px）；先夹进这个区间，再受纸面约束 |
| `layout_page_size` / `layout_page_margin` | 纸面尺寸与页边距：竖边距用于 `@page`，左右边距由栏宽反推 |
| `layout_print_margin_min_mm` | 纸面最小左右边距（默认 16mm）；栏宽放不下时裁到它，不侵占页边 |
| `layout_print_code_min_px` / `layout_print_mono_advance` | 代码可读下限与等宽字符步距（按 `ascii_max_cols` 反推印刷代码字号）；该下限也是**按块自缩的地板**：算出来的字号低于它就封底，超宽的那一块按地板印刷，并在构建日志里以「Print fit clamped to the readable floor」点名。缺省只写一份（`lib/_defaults/layout.json` 的 `print` 块），本书在 `base.json [toolchain]` 里写同一个数，两者不一致由测试抓 |
| `layout_code_min_ratio` | 印刷代码字号不得低于正文字号的这个比例（默认 0.55）；低于它就不缩字号，改为换行 |
| `layout_print_cells` | 几何解算的目标每行字符数（默认 60）：正文字号由可印宽度 ÷（平均字宽 × 这个数）解出，不看稿件内容 |
| `layout_print_fit_blocks` | 超宽块按印刷列自缩（打包默认 `false`）：渲染器为每个清单与每张带 colgroup 的表算出「块宽 × 字号 + 固定盒 ≤ 印刷栏宽」的字号，以内联 `--print-fit` 交给`@media print`，屏幕侧的字号与横向滚动不变；只缩超宽的那一块，散文与整章保持原字号，不折行、不断词，到 `layout_print_code_min_px` 就封底（封底后仍超宽的那一块记在构建日志里，不静默）。清单按**字形**量（`lib/_mdutil.py` 的 `print_width_counts`：框线、箭头、CJK 一个 `em`，ASCII 一个等宽步距），不按 `display_width` 的列数——等宽字体没有这些字形，回退字体把它们画成一个 `em` 宽，按列数量会把一张 97 格的图算成 582px 而纸上有 970px。表在字形之外还要交出**每列的单元格左右内边距与边框**（`th, td` 的 `padding: 8px 12px` 加 1px 边框，共 26px，取值来自 `render/html_shell.py` 的 `TABLE_CELL_*` 常量并按该列所占份额换算到整表宽度）——不交这笔，文字刚好填满栏宽的表仍会被自己的内边距顶出纸面。本书写 `1`（页数与缩放读数随重建变化，以构建日志为准） |
| `layout_print_wrap` | 超宽块换行（默认 `0` 关）：开启后清单按印刷列折行（`pre-wrap`），`#content` 上的 `overflow-wrap: anywhere` 让散文里的不可断行、表格单元格与内联名也向内断。本书写 `0`：换行可把分片缩放压到 0，但部分页的字形会断在词中间，而字形不该为版式让步；按块自缩（`layout_print_fit_blocks`）拿得到宽清单与带 colgroup 的表，拿不到的只剩 auto 布局的表与散文里的长串，本键仍留作清单宽到缩不下去时的退路 |
| `layout_code_px` / `layout_code_line_height` | 代码块字号与行距；行距写 `0` 表示「与正文一致」 |
| `layout_prose_line_height` | 正文行距系数（默认 1.6）；`DENSITY` 判的就是它，取数只用折行正文（`prose_pitch_ratio`） |
| `layout_lead_ratio` | 代码清单行距增量（`1 + ratio`，默认 0.23）；`CODE_LEAD` 只要求 ≥ 1.0 |
| `layout_print_chars_per_line` | 纸面阅读度量（默认 22），单位是**正文每行字符数**（中文算 1 个，实测约 18–19）；合理区间 10–40，越界时保留默认并记为配置问题 |
| `layout_print_adaptive` | 印刷版是否默认开自适应（打包默认 `false`）：按 `layout_print_chars_per_line` 解算纸面字号；`print_pdf.py --adaptive` / `--no-adaptive` 可临时覆盖 |
| `layout_print_lead_target` / `layout_print_code_lead_target` | 纸面正文与代码清单的行距增量（`1 + target`）；正文默认 0.4，代码默认跟随正文。两者分开是因为清单占页面大部分，`DENSITY` 与 `CODE_LEAD` 分别判它们 |
| `layout_epub_code_em` / `layout_epub_line_height` | 重排版面的相对字号与行高（`em`，读者可缩放） |
| `layout_spacing_scale` | 全部纵向间距的统一倍数（默认 1.0）：下面五个键写的是基准值，实际值 = 基准 × 倍数 |
| `layout_para_gap_em` / `layout_heading_gap_before_em` / `layout_heading_gap_after_em` / `layout_list_gap_em` / `layout_table_gap_em` | 段距、标题上距、标题下距、列表距、表距的基准值（`em`）；标题的上下距是两个键，因为章首标题与节间标题的留白本来不同 |
| `font_stack_sans` / `font_stack_mono` | 候选字体族（逗号分隔的字符串或数组）。字体来源三层：内置缺省 → 生成机实际扫描 → 这里的书级覆盖；覆盖里的族必须生成机真的装了，否则自动跳过。屏幕侧按候选顺序全开；**印刷侧只接受能嵌入的族**（Chromium 只能嵌入单面 TrueType，CFF/`.ttc` 会被描成 Type3），同一份列表自动过滤，不需要另配一份 |

本书选定的印刷档：`layout_print_lead_target = 0.34`、`layout_print_chars_per_line = 18`，两个键都写在 `base.json [toolchain]` 里覆盖档位默认值。另一档是 `0.40 / 22`（更松的版式）；两档都在 `DENSITY` 的 1.15–1.75 区间内，选紧的一档是把纸张成本压下来而不牺牲可读性判据。页数与字节随内容变化，当前值看 `books/<书标识>/baselines/stability.json`（`verify_pdf --print` 的读数写在那里）。`DENSITY` 的正文行距按 `prose_pitch_ratio` 取数：只量同一段折行正文的基线间距（连续行、同 x、同字号、非多栏、上一行不以句末标点收尾），表格行、块间距与段末行不计入。

```json
{"toolchain": {
  "font_stack_sans": ["Noto Sans CJK SC", "DejaVu Sans", "Droid Sans Fallback"],
  "font_stack_mono": ["JetBrains Mono", "DejaVu Sans Mono", "Droid Sans Fallback"]
}}
```

确认实际用了什么：

```bash
python bookwright/src/python/make.py doctor            # font/screen、font/print、font/code 三行就是生效的栈
python bookwright/src/python/audit/font_coverage.py    # 指定字体是否覆盖本书的全部字符（缺哪些字）
python bookwright/src/python/render/verify_pdf.py      # 交付后看 FONTS：是否全部嵌入、Type3 是否超限
```

### 2.7 `[toolchain]` 并发与超时

读整本 PDF 文本层、跑测试都是「页与页之间没有依赖」的纯 CPU 活，可以分给多个进程——
但页序必须原样回来，否则合并结果与判据都会漂。

| 键 | 默认 | 做什么 | 什么时候该动 |
| --- | --- | --- | --- |
| `pdf_page_workers` | `0`（自适应） | 读整本 PDF 文本层时用几个进程（`lib/pdf_pages.py`）。`0` 自适应：可用 CPU 少于 4 个时为 1，否则 `min(CPU−1, 4)`；每 80 页才拆一个进程 | 机器弱或还有别的事在抢 CPU 时写 `1` 退回串行——取 `1` 时不建进程池，走原来那条路，产物逐字节一致 |
| `test_workers` | `0`（自适应） | `check_runner.py` 的 `tests` 步（三档共用）用几个 pytest 进程；按文件分派（`--dist loadfile`），一个文件只在一个进程里按原顺序跑；没装 `pytest-xdist` 时不加 `-n` | 同上；写正数是「就这么多个」（上限 4） |
| `step_timeout_s` / `test_timeout_s` | `900` / `900` | 单步与单测试进程的超时秒数 | 见 §2.4；不要写成代码里的字面量 |

### 2.8 `[toolchain]` 本书专有的几项

| 键 | 作用 | 注意 |
| --- | --- | --- |
| `book_vocabulary` | 树级缺省词表（类名、包名、产品名）：书里没写 `[toolchain] book_vocabulary` 时用它（`audit/check_architecture.py`） | 书的词表整份覆盖它，不合并；两本书各自写自己的，两边互不影响（§1.13） |
| `balance_max_min_ratio` | 正文各章节文件篇幅比上限（`audit/balance.py` 超限即失败） | 与 `[chapters.coverage]` 的重复覆盖配合使用 |
| `optional_imports` | 允许延迟导入的可选依赖（`audit/typecheck.py` 据此放过） | 只登记真的可选、缺席时自动降级的包 |
| `pdf_shrink` / `pdf_optimize` / `pdf_font_merge` | 见 §2.5 | 体积三件事，各管各的 |

## 3. 风格配置（`data/config/style.json`）

```json
{
  "captions": {"leading_verbs": ["展示", "对比"], "vague_trailing": ["过程"],
               "presets": {"strict": {"min_chars": 8, "max_chars": 30, "fail_at": 0}},
               "topic_min_overlap": 0.3, "topic_margin": 0.15,
               "topic_section_min": 0.2},
  "quality": {"min_coords_per_chapter": 15, "min_chapter_lines": 150, "max_table_rows": 20},
  "prose": {"avg_sentence_good": 28, "min_composite": 80},
  "generation": {"max_packages_per_table": 12, "exercises_per_chapter": 4},
  "limits": {"sources": {"limit": 1000, "warn": 700}}
}
```

阈值只在这里改（与 `base.json [toolchain]` 的同名键冲突时这里优先）；
`min_composite`、`dup_bad` 等是棘轮，收紧前先清账。

### 3.1 style.json 键一览

键名即参考；每个键的语义只有这一处说明，管理文档只写"归属哪个文件"。

| 段 | 键 | 作用 |
| ---- | ---- | ------ |
| `captions` | `leading_verbs`、`vague_trailing`、`presets`、`topic_min_overlap`、`topic_margin`、`topic_section_min` | 图注动宾词表、含糊尾词、三档预设（`strict`/`normal`/`loose`，各含 `min_chars` < `max_chars`、`fail_at`）；`topic_min_overlap` 是图注与自身图体必须重合的词语比例（默认 0.3，低者判 `TOPIC`），`topic_margin` 是与相邻图体重合的领先量（默认 0.15，超过即说明图注写给了别的图），`topic_section_min` 是图注与它所在 `###` 小节标题必须重合的词语比例（默认 0.2）——它是标题那一票的阈值，只作旁证：本书的图注点标识符、标题点小节主题，两者本就不重合时这一票休眠，判据仍是「邻图为否 + 体或标题至少一方为否」 |
| `clusters` | `min_figures`、`window_lines` | 图簇的张数下限与判定行距（`figure_clusters.py` 与 `structure.py` 共用） |
| `quality` | `max_avg_sentence`、`max_long_lines`、`min_coords_per_chapter`、`min_chapter_lines`、`max_chapter_lines`、`max_chapter_growth_pct`、`max_table_rows`、`min_terms_per_chapter`、`min_figures_per_section`、`min_figure_coverage_pct`、`narrative_ratio_min`、`mechanism_sections_min`、`max_duplicate_excerpts`、`min_mechanism_keyword_pct`、`min_mechanism_depth_pct`、`max_level2_per_chapter`、`min_level3_per_chapter`、`min_fences_per_chapter`、`max_table_rows_per_chapter`、`min_fact_sentence_chars`、`max_repeated_fact_sentences_per_chapter`、`min_public_entry_coverage_pct`、`max_dangling_pointers`、`max_duplicate_diagrams_per_chapter`、`perf_history_runs`、`table_col_min_pct`、`table_col_max_pct`、`table_fixed_from_cols` | 质量门禁阈值（重复句比的上限只有一处：`prose.dup_bad`）；`min/max_chapter_lines` 是书未声明 `[quality] chapter_lines` 时用的默认章长区间（按文件的非空行计）、`max_chapter_growth_pct` 是章长相对 `baselines/chapter-lines.json` 记录值的允许涨幅；`narrative_ratio_min` 与 `mechanism_sections_min` 是机制优先叙事的书级下限（默认 `0` = 只报数，正数低于即失败）；`max_duplicate_excerpts` 是全书重复源码围栏（含跨章）允许的超出条数（默认 `0`），`min_mechanism_keyword_pct` 是各章机制入口关键词在正文的覆盖率下限（默认 `80`，按 `state/outline.json` 每章路径入口前三名计）；`min_mechanism_depth_pct` 是各章核心机制方法在正文带状态/分支动作解释的覆盖率下限（默认 `80`，按 `state/outline.json` 的核心类型入口与路径方法计）；`max_template_line_ratio`、`max_cross_chapter_template_lines`、`max_reader_markers` 是模板行占比、跨章重复模板行与读者视图内部标记的上限（默认 `20`/`0`/`0`，键存在才判）；`max_title_chars` 是章节标题长度上限（默认 `32`，标题模板取 `templates.toml` 的 `chapter_title_*`），`min_diagrams_per_chapter` 是每章图注数量下限（默认 `3`），`max_coordinates_per_prose_section` 是单个叙述小节正文坐标数上限（默认 `90`，按 LLM 写的机制总览段实测分布上沿取值、仍拦住上百坐标的坐标墙，不计表格/围栏/标题），`max_bare_diagrams` 是只有名字方框、没有关系箭头的图围栏上限（默认 `0`），`min_fact_sentence_chars` 是事实句最短长度（默认 `12`），`max_repeated_fact_sentences_per_chapter` 是单章重复事实句上限（默认 `0`），`min_public_entry_coverage_pct` 是公开入口覆盖下限（默认 `80`），`max_dangling_pointers` 是悬空指针条数上限（默认 `0`），`max_duplicate_diagrams_per_chapter` 是单章重复图上限（默认 `0`）；`perf_history_runs` 是耗时读数保留的窗口次数；`table_*` 三项是表格列宽策略（见下）；`max_level2_per_chapter`、`min_level3_per_chapter`、`min_fences_per_chapter`、`max_table_rows_per_chapter` 是各章二级节、三级节、代码围栏、表行的章均形态阈值（正数即判失败，默认 14/10/10/130；与 `book_benchmark` 的 `metrics.shape` 同口径，另附录不计） |
| `generation` | `max_packages_per_table`、`max_classes_per_package`、`max_api_rows`、`exercises_per_chapter`、`checklist_items`、`max_walkthrough_units`、`max_data_structures`、`max_flow_paths`、`max_mechanism_dossiers`、`max_mechanism_overviews`、`max_section_excerpts`、`max_excerpt_lines` | 生成器的容量上限（文案见 `templates.toml`）；`max_walkthrough_units` 是每章 LLM 源码精读段与证据上下文的数量上限（默认 6），`max_data_structures` 是每章数据结构清单的数量上限（默认 8），`max_flow_paths` 是每章「关键流程与协作机制」证据上下文保留的代表性调用路径数上限（默认 8），`max_mechanism_dossiers` 是每章证据上下文构造的机制档案数量上限（默认 5），`max_mechanism_overviews` 是章首「机制总览」展开的机制档案数上限（默认 3），`max_section_excerpts` 是每个叙事小节附带的完整源码摘录数量上限（默认 1），`max_excerpt_lines` 是单段方法/单元摘录的最大行数（默认 16，超过时在合法起始区间截断并标注省略） |
| `thresholds` | `exercises_min_total`、`index_total_min`、`index_per_chapter_min`、`index_main_min`、`index_sub_min`、`index_see_also_min`、`chapters_min_cross_refs`、`glossary_min_entries`、`exercises_min_per_chapter`、`ledger_growth` | 内容完整性下限（练习题量的唯一下限：`exercises.py` 与 `book_quality.py` 读同一个键，生成器的 `generation.exercises_per_chapter` 不得低于它）；`index_*` 是索引各层条目数下限；`chapters_min_cross_refs` 是每章「详见第X章《…》」引用数下限；`index_*` 一族是棘轮：登记在实测值之下约一成，只许升不许降；`ledger_growth` 是文件长度台账允许增长的行数 |
| `prose` | `avg_sentence_good`/`avg_sentence_bad`、`long_ratio_good`/`long_ratio_bad`、（逐章长句比由 `baselines/prose_chapters.json` 的逐章记录只许降守住，没有第二个全局上限）、`paragraph_good_min`/`paragraph_good_max`、`bullet_good`/`bullet_bad`、`coords_good`/`coords_bad`、`h3_good`/`h3_bad`、`dup_good`/`dup_bad`、`table_good`/`table_bad`、`min_composite`、`forbid_phrases`、`sections` | 文风评分的好/坏锚点（`good` 应不劣于 `bad`）、禁用语、分节覆盖（`sections.body`/`exercise`；图注长度只在 `captions.presets` 一处） |
| `comprehension` | `first_sentence_rate`、`excerpt_explained_rate`、`figure_referenced_rate`、`summary_sentence_chars` | 读者侧三项下限（百分比）；`0` 表示只报数，正数表示低于即失败；`summary_sentence_chars` 是「首句算结论」的资格线（打包默认 40，引用出处与符号不计入）：不超过它才计入「首句结论率」；它与 `[toolchain] long_sentence_chars`（60，超过按长句计）是两条线，当前树级 `data/config/style.json` 覆盖为 70（比 60 宽 10 字）——结论句可以略微长一点，但仍然计入长句比 |
| `evidence` | `min_coords_per_1000_chars`、`min_symbols_per_1000_chars`、`min_paragraph_coverage_pct` | 按章的「可核验依据」下限，单位是每千字符（折行不影响读数）；`0` 表示只报数，正数表示低于即失败（`audit/evidence.py`） |
| `claims` | `markers` | 强断言词表：句中命中且没有任何依据（`path:行号`、`Class.method(`、反引号类名）即计为「未带依据的强断言」，按章计数并走基线棘轮（`audit/claims.py`） |
| `claims` | `false_positives` | **追加**到语言包的假阳性复合词（如这本书特有的 `从不同`、`不一定`）：匹配前掩掉，避免普通措辞被要求补依据（`audit/claims.py`）。语言本身的复合词由语言包 `data/language/<code>.json` 的 `claims.false_positives` 承载——换语言时那张表跟着语言走，不跟书走 |
| `style_rules` | `terminology`、`banned_link_text`、`heading`、`cjk_latin_spacing`、`list_punctuation`、`max_paragraph_chars`、`min_paragraph_chars` | 术语一致性、链接文字、标题尾标点、中英间距、列表标点、段落长度上下限（`style_rules.py`；`min_paragraph_chars` 默认 `0` = 关闭，开启后「如图 X 所示。」这类独句短段在写作时就会被点出来） |
| `content_depth` | `glossary_min_uses`、`glossary_ignore`、`excerpt_lines` | 术语覆盖下限与白名单、代码摘录比对行数（`content_depth.py`） |
| `figures` | `source_max_gap` | 图源与图注的距离上限（行）：图可先于注也可后于注，但不得被正文或表格隔开；相邻图注共用下方同一张图（`audit/content_contract.py`，默认 6）。**书自己的判据**：换一本书可以给不同的值 |
| `repetition` | `max_same_shape` | 同形句上限：把图号、标识符、代码片段与数字遮掉后，**独句段落**的形状在全书出现超过该次数即判为模板句（`audit/editorial.py`，默认 20） |
| `limits` | `sources`、`tests`、`docs`、`manuscript` 各自的 `limit`/`warn` | 文件长度预算（四档都要显式声明） |
| `proxy` | `overall_min`、`dimension_min`、`architecture_min`、`coverage_min`、`boilerplate_min`、`consistency_violations_max`、`quality_problems_max`、`placeholders_max`、`reader_markers_max`、`coverage_percent_min`、`book_score_min`、`weight_architecture`、`weight_coverage`、`weight_diagrams`、`weight_traceability`、`weight_depth`、`weight_readability`、`weight_boilerplate` | 离线七维代理分（`audit/book_proxy.py`）的阈值、维度下限与权重：总分与各维门槛、离线门禁上限、七维权重（合计 `95`）；与 `benchmark-rubric.md` 的人工口径一致，付费复跑闸门（`audit/paid_gate.py`）在代理分或任一离线门禁未达标时拒绝执行 |
| `_note` | — | 说明性键，列在登记表的 `ignored` 里、不参与判据；其余未知顶层键由 `style_schema.py` 判红 |

改完运行 `python bookwright/src/python/make.py check`：`style_schema.py` 会先校验结构
（未知键、缺字段、区间不合理都会失败），再由各门禁按新阈值执行。

### 3.2 表格列宽（`quality.table_*`）

多列表格默认交给浏览器布局：最宽的那一格拿走大半栏宽，旁边几列被挤到一字一行。
`lib/_mdtable.py` 提供按内容自适应的列宽（边界由配置给），代码里的默认是关的（`0`）。不开的时候宽表按最小内容宽度排，宽度越过印刷列的部分会被浏览器整体缩小——这一条由 `render/pdf_split.py` 实测：渲染完按页读产出 PDF 内容流里的页级变换，`a / (72/96 ÷ 页变换)` 就是这一页的实际缩放（1.0 = 内容正好装进版面），按 part 取最小页写进 `state/pdf-part-scale.json`，并在交付的产物块里逐行列出「缩放：<part> <倍率>（<百分比>，<页数> 页）」——倍率取该 part 的最小页，页数是读数落在该倍率上（±`SHRINK_TOLERANCE`）的页数，不是 part 的总页数；页读不出变换、或 part 一页读数都没有时，日志给一行计数说明有多少页、多少 part 因此未计入。页数代价随列数下限下降（全部表格开启约多一成页数），所以本书的 `style.json` 声明的值是 `3`：3 列及以上的表换固定列宽。列的份额该由这本书自己定，不由某一章的宽度定。

| 键 | 默认 | 作用 |
| --- | --- | --- |
| `table_fixed_from_cols` | `0`（关） | 从这个列数起才给列宽策略；`0` 表示不启用。开启要把页数代价量出来（全部表格开启约多一成页数），本书值为 `3`：3 列及以上的表换固定列宽，2 列键值表保持浏览器 auto 布局、是分片缩放剩下的成因之一 |
| `table_col_min_pct` | `8` | 单列最窄占比：低于它就不给了，宁可让内容换行 |
| `table_col_max_pct` | `45` | 单列最宽占比：一格长文本不能吃掉整页 |

权重按**每列最宽单元格的显示宽度**算（中文记两列），再夹进这个区间并归一到 100%；
列数与区间冲突时（两列各 45% 凑不满 100%）按列数把区间撑开或收窄，配置只约束做得到的表。
产出的 HTML 是 `<colgroup>` + `table-layout: fixed`，对屏幕、PDF、印刷三处同一套比例，
所以换纸张或换栏宽不需要重算。单元格另带 `overflow-wrap: anywhere`：固定列宽下长路径折行，
不会溢出到栏外。

### 3.3 文档与配置的分界

| 关注点 | 文件 | 属于 |
| -------- | ------ | ------ |
| 判定规则与阈值（图注词表、质量/文风阈值、篇幅预算、必备段落名） | `data/config/style.json` | 配置 |
| 文体文案（章节引言、深读要点、章首「学习目标」条目、源码围栏导语、术语对照行） | `data/templates/templates.toml` | 文档 |
| 名称与提示语（章节骨架名、练习提示/回顾前缀、术语行） | `data/language/zh.json` | 文档 |
| 术语中英别名与「不算术语」词表 | `books/<书标识>/meta/glossary.toml`（按书可选） | 文档 |
| 案例流水线、附录标题/开篇、思考题 | `books/<书标识>/meta/case-studies.toml`（按书可选） | 文档 |
| 编辑风格档（哪些要素必选、下限多少） | `book.toml [editing]` | 文档 |
| LLM 提示语 | `book.toml [llm.prompts]` | 文档 |
| LLM 起草契约 | `book.toml [llm_tasks]` | 文档 |
| 书籍身份与展示文案 | `books/<书标识>/meta/book.toml [book]/[project]` | 文档 |

`style_schema.py` 会拒绝把叙述模板塞回 `style.json`（`generation.templates`）
或把展示文案放进配置（`project`），保证两边不串味。

## 4. 语言包（`data/language/<code>.json`）

```json
{"code": "zh",
 "sections": {"guide": "本章导读", "summary": "本章小结",
              "exercises": "延伸思考", "further": "延展阅读", "goals": "学习目标", "pitfalls": "常见误区"},
 "exercise": {"hint_prefix": "提示", "review_prefix": "回顾"},
 "terms": {"reference_line": "术语参考", "glossary_title": "术语表",
           "glossary_link": "back/glossary.md", "see_also_label": "参见"},
 "figures": {"label": "图", "caption_separator": ":：", "reference_label": "图"},
 "prompts": {"lead": "…", "summary": "…", "section": "…", "architecture": "…",
             "flows": "…", "tradeoffs": "…", "plan": "…", "review": "…",
             "review_technical": "…", "review_structure": "…"}}
```

换语言 = 换一份 JSON；审计脚本按包里写的名字匹配手稿。`figures` 决定图号与图注的形状：`label` 是图注/引用里的标签（英文书写 `Figure`），`caption_separator` 是图号与标题之间可接受的分隔符（多字符按字符集解释），`reference_label` 留给「图注与引用写法不同」的语言；图号本身的形状（`X-Y`、附录字母）不进语言包，它是结构不是措辞。`book.toml [sections].per_chapter`
写的是这里的**键**，不是名字（见 §1.6）。`prompts` 按任务名给出语言缺省：`lead`/`summary`/`section`/`architecture`/`flows`/`tradeoffs` 用于正文散文、流程协作与经典设计综述，`plan` 用于章节规划（按架构叙事分组并要求引用证据），`review`（读者视角）、`review_technical`（技术正确性）、`review_structure`（架构连贯性）用于评审；书级 `[llm.prompts]` 按同名键覆盖。语言包还带本语言的标点集合（`punctuation`）、断言假阳性词（`claims.false_positives`）、代码语言标记（`code`）、句末/样式提示（`style`）与字宽标定样本（`calibration_sample`）。语种由 `--lang` / `BOOK_LANGUAGE` 选，缺字段回退可见。

## 5. LLM 配置（`data/config/llm_*.json`）

### 5.1 是否用 LLM

开关在书里（`book.toml [llm].ingest_prose`，见 §1.11）；`--llm` 只在直接运行 `ingest/chapters.py` /
`ingest/chapter_plan.py` 时有效，只影响本次运行，经 `bookctl`/`app/cli.py` 用 `analyze-llm` 动作。
provider、路由、生成参数都在基础配置里：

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

`kind` 决定协议：`anthropic` 走 Messages 接口（`POST /v1/messages`、`x-api-key` 鉴权），
`openai-compatible` 走 `chat/completions`（`Authorization: Bearer`）。仓库默认只配置真实 provider：
`deepseek-main`（`default_provider`，各场景路由）与 `opencode-go`（备用；该端点要求
`x-opencode-session` 头，配置用 `headers` 里的 `{session_id}` 占位符在请求时填入进程级会话 id）；
provider 条目可声明 `supports_thinking: false`，表示该模型不接收显式 thinking 预算；`mock` 仍由代码支持，
需要完全离线时临时加一个 `{"kind": "mock"}` 条目即可。

密钥不写进仓库：环境变量（`api_key_env`）优先，其次 `data/config/llm_key.json` 的
`providers.<credentials_ref>.api_key`，该文件被 `.gitignore` 忽略。端点与模型只有一个事实来源——
`llm_provider.json`；密钥块里写 `endpoint` / `model` 仅作临时覆盖。

**优先级与回退**：`providers.<名>.priority` 数值小者靠前。一次调用先走路由指定的 provider，
失败（无密钥、端点报错、响应不可解析）则按 priority 依次回退，全部失败才抛出聚合错误。
`pacing.min_interval` 是端点级节流：请求前按上一笔时间自动等待。

**强度（thinking level）**：路由项可写成对象，按场景指定思考强度：

```json
{"routing": {"scenario": {
   "chapter-draft": {"provider": "deepseek-main", "thinking": "medium"},
   "chapter-polish": {"provider": "deepseek-main", "thinking": "high"},
   "review": {"provider": "deepseek-main", "thinking": "high"}}},
 "thinking_levels": ["off", "low", "medium", "high"]}
```

强度优先级：路由项的 `thinking` → `llm_settings.json` 的 `thinking.chapter/book/scenario`
→ 场景或 `defaults.thinking`（默认 `low`）；两处都写时以路由项为准，不要在两边重复声明。
越界值直接报错。强度会作为 `reasoning_effort` 传给
openai-compatible provider；`mock` 条目会把它回显出来便于测试。
provider 声明 `supports_thinking: false` 时，Anthropic 请求直接以 `thinking: {"type": "disabled"}` 发出；
若真实响应把 `max_tokens` 全耗在 thinking 块上且没有正文（`stop_reason=max_tokens`），客户端会记下该次
响应并按同一模型/路由记住该限制，自动以禁用 thinking 重试一次，后续调用不再烧思考 token。

### 5.2 LLM 的计价、用量与上限

每次调用都记账：token 与费用写在结果的最后一行，明细逐行追加到
`bookwright/logs/llm-usage.jsonl`（不入库，可按天/按场景统计）。provider 返回错误包（没有 `usage` 块，
例如缺 header 或缺额度的错误 JSON）时只写一条 `ok:false`、`billed:false`、零 token/零费用的记录，
不计入 token、费用与今日上限；真实响应带 `usage` 的失败（如 thinking-only 截断）仍按 provider 报告值记账。
LLM 动作（含 `plan-chapters`，
以及实际调用了 `ingest_prose` 的 `analyze`）在输出末尾追加本次的 token（入/出）与估算费用；
应用启动后累计的调用次数、token 与费用显示在 TUI 头部「本次启动」与 Web 页首，Web 另有
`GET /api/usage`（返回 `compact`/`full`/`totals`）；TUI/Web/CLI 选书后各记自己的账本游标（切书或
按请求选书会登记新账本，含子进程调用），退出时在日志末行追加
`LLM 本次应用启动到结束：…`（0 次调用也写 0 token 与费用）。

单价放在 `data/config/llm_pricing.json`，按**百万 token** 计、用 provider 自己的货币：

```json
{"currency": "USD",
 "models": {"deepseek-v4-flash": {"input_per_mtok": 0.28, "output_per_mtok": 0.42}}}
```

- 表里没有的模型照样能调用，只是费用显示 `未定价`——不猜价格。
- **多币种**：每个模型在自己的货币里记价（`models.<名>.currency`），账本按模型货币累加；
  显示统一换成 `display_currency`（缺省 CNY），换算走 `fx` 里「货币 → 人民币」的手工锚点。
  锚点缺失时不硬换，直接显示原币种金额（如 `2.5000 USD`）。
- **价格从哪来**：`models` 取自 investor-review 项目的参考表（按其官方定价页核对，
  `_source`/`_fetched` 记来源与日期）；键名以 `-` 结尾的是**前缀规则**，覆盖带日期戳的变体，
  精确名优先。部分模型带 `peak` 子段（DeepSeek 峰谷价）——只记录、未计价。
- **怎么更新**：按厂商定价页核对后改 `models` 与 `_source`/`_fetched`；项目不做联网取价
  （检查与构建零出站），价格永远是人确认过的快照。
- 调用前的预估：`入 ~N token`（按 3.5 字符/token 估）+ `出 ≤max_tokens`，给出费用区间；
  预估永远在真正请求之前打印。
- 上限：`llm_settings.json` 的 `daily_cost_limit`（`0` 或缺省 = 不设限）。达到上限后结果里多一行
  `⚠ 今日 LLM 花费 … 已达上限 …`；它是提醒，不阻断调用。
- 受控运行预算：`llm_settings.json` 的 `budget` 表（`max_calls`、`max_tokens`、`max_cost`；树级默认不设该表，整书付费复跑不会被默认上限截断）或 `--budget <JSON>` 覆写；缺省键不限，显式 `0` 拒绝任何调用。`audit/paid_gate.py --chapter` 在任何请求前检查配置与已有账目，`core/controlled_run.py` 在每次模型调用前按最坏 token/金额估算检查；超限、已有失败账目或越出章作用域都直接拒绝，不产生模型调用。

## 6. 改完怎么验证

```bash
python bookwright/src/python/make.py check    # 配置一致性、门禁全量
python bookwright/src/python/make.py doctor   # 依赖与环境
```

配置类门禁各自的判法：`config_schema.py`（键的登记与读者）、`style_schema.py`（结构、区间、读方兜底值是否等于打包默认）、
`version_consistency.py`（版本与令牌）、`editorial.py`（编辑要素）。

## 7. 三个版本

- **工具版本**：`lib/_version.py` 的 `TOOL_VERSION`（可被 `base.json [sources].tool_version` 临时覆盖）。
- **源码版本**：`book.toml [sources].version` 优先，否则读源码清单（pom / pyproject / Cargo）。
- **书籍版本**：`book.toml [book].version`；封面版本行回写自它。

管理文档与用户文档写的是**软件版本**（`lib/_version.py`），与书籍版本不混用。`bookctl status`
打印 `versions : tool … source … doc …`，合并稿首行写 `<!-- versions: … -->` manifest，
`make.py check` 的 `versions` 门禁负责校验。
