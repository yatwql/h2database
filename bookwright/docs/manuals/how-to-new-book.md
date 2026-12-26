# 新建一本书（含翻译版）

> 维度：**换项目——用同一套工具做另一本书或另一个语言版本**
> 软件：bookwright — 源码分析成书工具 v0.10-dev

一条命令搭好骨架，再按五份文件的职责分别填内容。

```bash
bookwright/scripts/bookctl new ../my-book --title "我的书"
bookwright/scripts/bookctl new ../my-book-en --lang en --title "My Book"
bookwright/scripts/bookctl new ../copy --title "副本" --from-manuscript   # 连章节一起复制
```

脚手架会生成下面这些文件，**它们职责不同、不能互相顶替**：

| 文件 | 回答的问题 | 内容 | 新建/翻译时怎么改 |
| ------ | ----------- | ------ | ------------------ |
| `book.toml` | 这本书**是什么、怎么组织** | 书名/版本/产物名、展示文案、分析口径（源码树、`languages`、`package_prefix`）、禁用词表、目录、章节清单与顺序、每条 H1 标题、H1 编号、覆盖归属、包→章节映射 | 保留结构，把 `titles`、`[project]` 换成新语言；`version` 从 0.1 起 |
| `templates.toml` | 这本书**怎么表述** | 章节文案模板：版图/类型/入口/路径引言、架构/调用路径/类型协作三张生成图的导语（`architecture_intro`/`flow_intro`/`data_model_intro`）、深读要点、章首「学习目标」条目、源码围栏导语、术语对照行；`types_intro_single` 用于单包章、`types_intro` 用于多包章，`deep_dive` 的包前缀由 `{scope}` 填入；`[tokens]` 表另放整段通稿（致谢工具署名、文末免责声明） | 逐条翻译；**占位符（`{num} {pkgs} {top} {dep} {share} {pkg} {files} {cls} {term} {scope} {figure} {paths} {units}` 等）必须原样保留** |
| `language/<code>.json` | 章节与练习的**名词与提示语** | 本章导读/小结/延伸思考/延展阅读的名字、`提示`/`回顾` 前缀、术语行 | 翻译成目标语言；用 `BOOK_LANGUAGE=en` 选中 |
| `config/style.json` | **判定规则与阈值** | 图注词表与预设、图示标记、质量/文风阈值、禁用语、篇幅预算、生成数量上限 | 一般整份复用；目标语言不同时只调整词表与阈值 |
| `config/base.json` | **工具链按什么口径跑** | 语言后缀表（`suffixes`）、基线路径、门禁阈值与预算、版式与字体、并发与超时、日志保留期 | 整份复用；换语言体系时改 `suffixes`，换源码树或换语言时**不改这里**（那些是 `book.toml [sources]`） |

一句话记法：**结构看 `book.toml`，说法看 `templates.toml`，名词看语言包，判分看 `style.json`，
口径看 `base.json`。** 前两份加语言包属于这本书，后两份是工具链策略——换书只换前三份。
拷错方向会被门禁拦下：`style_schema.py` 拒绝 `style.json` 里出现叙述模板或展示文案。

## 生成

```bash
bookwright/scripts/new-book.sh ../my-book --title "My Book"
bookwright/scripts/new-book.sh ../translation --lang en --title "My Book (EN)"
bookwright/scripts/new-book.sh ../copy --from-manuscript   # 连章节一起复制
```

`style.json` 不是原样复制：结构（键、章节骨架）沿用当前书的 schema，保证
`style_schema` 门禁直接通过；**内容按目标语言重新派生**——句长锚点按 CJK / 拉丁
字系取不同值，术语表同义词、禁用链接文案、图注动词表、`glossary_ignore` 与逐书
`limits` 全部清空，避免把上一本书的词表带进新书。

## 新建书的默认结构

TUI「新增书籍」在书库（`books/<目录名>/`）建书；CLI `bookctl new <目标目录>` 建在给定目标目录（示例里的 `../my-book` 就是目标目录）。容器布局下生成的结构是：

```text
books/<目录名>/
  meta/book.toml                 # 身份、[paths]、[sources]（含所选编程语言）
  meta/content-process.md        # 本书的内容整改流程骨架
  manuscript/cover.md            # 封面（含源代码信息表）
  manuscript/ch1-topic.md     # 第一章骨架
  manuscript/front/.keep
  manuscript/back/glossary.md    # 术语表骨架
  manuscript/back/index.md       # 索引骨架
  baselines/                   # 打包默认基线种子（空账本，可通过 baselines.py --check）
  state/ tmp/ cache/ dist/ srcref/   # 书内目录（默认空目录，路径已写入 book.toml）
```

`book.toml [paths]` 指向这些目录；`docs`、`templates`、`data/config`、`data/language` 留在树根由多本书共享。
新书的 `book.toml [toolchain]` 写入当前打包模板包版本 `template_version`（取自
`lib/_defaults/template-version.json`）；打包默认后续更新时用 `bookctl sync-templates` 补齐缺失项并更新该版本。
要把一本已有的书恢复成打包默认的占位状态，用 `bookctl rebuild-book --book <书标识> --force`（或 TUI 书籍管理屏
第 5 项）：只保留书名、目录名、`[sources]` 的源码仓库/路径与语言以及 `srcref/` 克隆，版本回到 0.1，
之后用 `analyze-llm`（TUI `1-1`）重新生成。

## 脚手架之后

1. 指源码树：`[sources].src_main` 写在 `books/<书标识>/meta/book.toml`（书身份，当前这本书就是这样）；
   同一张表里也写 `languages`（`java|python|rust|kotlin|go|c`）与 `package_prefix`。`data/config/base.json [sources]`
   只留与书无关的后缀表 `suffixes`。两处同名键以 book.toml 为准。
   在此之前 `version_consistency` 会报一条 `[sources] is not configured`（干净的可执行提示，不是崩溃）。
2. `bookctl analyze` 生成版图与章节；`bookctl check` 跑全部门禁。
3. 手写正文仍是人最值钱的部分：`books/<书标识>/manuscript/ch*.md`。
4. 可选的书级文件按需添加：`books/<书标识>/meta/glossary.toml`（术语别名）、`case-studies.toml`（案例流水线）；
   编辑风格档与 LLM 起草契约是 `book.toml` 里的 `[editing]` / `[llm_tasks]` 表，缺表即按默认档。
5. 第一次 `bookctl check` 若报 `editorial` 或体量/基线类问题，按[使用手册](how-to-use.md) §6.1 判断
   「先改内容还是先记账」。

## 新书默认带什么

- **默认包**：`base.json`／`style.json` 来自打包默认，`templates.toml`、语言包与 `baselines/` 种子同源；
  配置键、风格与基线检查在脚手架阶段即成立。
- **封面**：`books/<书标识>/manuscript/cover.md` 自带 `## 源代码信息` 表，行名由 `book.toml [cover]` 声明；
  表里先写 `{{source_version}}` 等令牌，配好源树后每次构建由 `cover.py`
  从源清单与源码/测试两棵树测量并写入 `tmp/build/cover-facts.json`，合并时回填版本、文件数、行数、测试规模。**不要手抄这些数字**。
- **内容概要**：前言里的章节表由 `render/merge.py` 合并时经 `lib/_facts.py` 生成（章节 H1 + `book.toml [chapters.blurbs]`），
  新书自带一条 `"1" = "…"` 示例，按章补齐要点即可。
- **LLM 提示语**：模板**不写** `[llm.prompts]`，所以开箱即用语言包里的缺省提示（中文书走
  `data/language/zh.json → prompts`，其它语言走内置英文兜底）。要改措辞再加 `[llm.prompts]`，
  解析顺序是 书 → 语言包 → 内置英文。
- **字体**：不写任何字体配置就能跑——候选顺序是「内置缺省 → 生成机实际扫描 → `[toolchain] font_stack_*` 覆盖」，
  印刷侧只命名单面 TrueType 族（`make.py doctor` 会打印实际生效的三个栈）。

- **架构图示**：`bookctl analyze` 生成的章节在模块版图、核心类型与阅读路径小节自带三张确定性 ASCII 图（多包分层依赖或单包单元分组+外部依赖、核心类型协作、关键调用路径），带 `**图 X-Y: …**` 图注、`如图 X-Y 所示` 引用与 `示意：` 来源行，随 `--refresh-facts` 刷新；图宽不超过 `[toolchain] ascii_max_cols`，中文按两列计。
- **章首三块**：新生成的一章自带「学习目标」条目块、一条按清单坐标从源码树取真实行的源码围栏、
  术语表别名支撑的 `中文（English）` 对照。三样都只写清单里已有的事实，所以教程档的三项下限
  （学习目标、代码清单、术语对照）从第一章起就成立；`glossary.toml` 补 `[aliases]` 能让对照更完整。
  **怎么写**（条数、句式、出处格式）见 `how-to-write.md` §7.1–§7.2，这里只说生成器替你带了什么。
- **围栏只放两类东西**：能核验的源码摘录，和 ASCII 图／格式示意。表格写 Markdown 表格，
  算法步骤写编号步骤——不要画进 `text` 围栏，判据不数围栏里的行。

## 如果要做翻译版

- 复制同一份 `book.toml` 结构，只翻译 `titles` 与 `[project]`；
- `templates.toml` 与语言包整体翻译（占位符不动）；
- 术语表与索引要跟着翻译，但**索引的 `§X.Y` 锚点不改**——它们指向章节编号。

## 范例：本仓库里的那份分析

工具链与内容没有绑定关系，本仓库自带的示例分析（`books/<书标识>/meta/` 与 `books/<书标识>/manuscript/`）可以直接当模板对照着看：

| 想看什么 | 看哪里 |
| --- | --- |
| 书的身份、章节顺序、包归属 | `books/<书标识>/meta/book.toml`（`[book]`、`[chapters]`） |
| 分析口径（源码树、包前缀、语言） | `books/<书标识>/meta/book.toml`（`[sources]`） |
| 已写成的手稿：章节、附录、前件后件 | `books/<书标识>/manuscript/` |
| 交付产物长什么样 | `<工具链目录>/dist/<书标识>.{md,html,pdf,epub}` 与 `-print.pdf` |

这一份是**示例**，不是工具链的依赖：删掉它、换一棵源码树，命令与检查都不变。
