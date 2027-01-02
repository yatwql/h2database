# 技术设计

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**系统怎么划分与约束**——分层、依赖矩阵、配置合并、关键决策、扩展点；
> 不写使用步骤（看 `docs/manuals/`），也不写写作规则（看 `../manuals/how-to-write.md`）。

本文件是工程的第二步：由需求文档推出**技术设计**——系统怎么划分、各部件承担什么、
彼此如何依赖、哪些约束不可违反。它自成体系：读完即可理解实现结构，不需要参考其他
文档。它不描述使用者的操作步骤，也不引用任何面向用户的文档。

编号约定：`C-xx` 架构约束，`D-xx` 关键设计决策。

## 1. 从需求到设计

需求只说要什么；每一条需求都要落到某个机制上，否则就是空话。主要映射如下：

| 需求 | 设计回应 |
| --- | --- |
| 书声明的章节槽 + 附录文件、章末必备段落 | 章节清单由配置给出（阅读顺序与内容覆盖两张表各司其职）；章末必备段落由书的 `[sections] per_chapter` 声明，`audit/structure.py` 判齐备、`audit/exercises.py` 判先后；章首引导块（含「章节要点」引用块）由 `audit/editorial.py` 判 |
| 图号、图注、图簇桥接 | 编号与形态由脚本判定；措辞由人或模型改写，改完仍需过脚本 |
| 源码坐标可核对 | 手稿中的 `Class.method` 断言对到源码树，漂移进基线 |
| 三种输出格式 | `render/` 三条独立管线，各有自己的校验器 |
| 内容不得静默塌陷 | `audit/content_volume.py`：逐章体积与交付页数设下限 |
| 可复现 | 渲染全链路确定性；构建幂等由 `src/test/test_pipeline_build.py` 的幂等用例比对连续两次构建的 HTML |
| 环境唯一 | 依赖全量 pin，入口拒绝非项目解释器 |
| 分档检查 | `check_runner.py` 的模式表：按改动域选步骤；每档跑哪些步骤以 `MODES` 表为准 |
| 无过程痕迹 | `audit/traces.py` 扫描文档、注释、脚本、钩子与配置备注 |

## 2. 总体架构

### 2.1 系统边界与数据流

```text
   被分析的源码树 (可配置的外部输入)
            │  ingest
            ▼
   books/<书标识>/state/*.json  ──►  books/<书标识>/manuscript/*.md  ◄── 人工撰写
            │                      │
            │  audit/*（只读）      │  render/merge
            ▼                      ▼
   books/<书标识>/baselines/*       dist/<book>.md ──► .html
                                   ├──────► .pdf  (to_pdf，含 TOC 链接 → verify)
                                   └──────► .epub (to_epub → verify → archive)
```

```text
+-------------------------- 工具链（不依赖任何书 / 源码仓库 / 编程语言） -----------------------+
|  app: cli / tui / web（渠道只做呈现）                                                           |
|        | 动作                                                                                   |
|        v                                                                                        |
|  core: actions / book_choice / scaffold / settings                                              |
|        |                          |                                                             |
|        v                          v                                                             |
|  ingest: digest/outline/chapters   manuscript / render / audit                                |
|  ingest/languages/<lang>.py + 注册表（唯一语言实现处）                                          |
+-------------------------------------------------------------------------------------------------+
       ^ 只读配置与输入                      | 只写本书目录
       |                                      v
+-----------------------------+    +-----------------------------------------------+
| 书配置: books/<id>/meta/    |    | 本书目录: books/<id>/manuscript, state,        |
| book.toml [sources]/[paths] |    | baselines, cache, tmp, dist, srcref            |
+--------------+--------------+    +-----------------------------------------------+
               | [sources].src_main + languages
               v
+-----------------------------+
| 被分析源码树（外部输入）    |
+-----------------------------+
```

三条不变量决定了整张图：

1. **手稿是唯一可编辑的内容源**。状态、基线、产物都由它派生，改动只能发生在手稿。
2. **门禁只读**。任何门禁只读输入、只写自己的基线，绝不修改手稿或产物。
3. **产物可再生**。`dist/` 随时可以删除重建；不可再生的只有手稿与基线。

### 2.2 分层结构

| 层 | 职责 | 可写 | 可导入 |
| --- | --- | --- | --- |
| `lib/` | 配置读取、文件读写原语、日志、版本、LLM 客户端、基线存储、字体解析（`fonts`）、版式参数（`layout`）、封面与正文切分（`frontmatter`） | 由调用方决定 | 仅标准库 |
| `core/` | 领域动作：`actions`、可改配置 `settings`、菜单模型 `menu`、新书脚手架 `scaffold`、模板同步 `template_sync`、当前书重建 `rebuild_book` | 经由 `actions` | `lib` |
| `ops/` | 长跑编排：`run_long`、`chapter_loop`、`chapter_digest`、`chapter_supervisor` | 批次 `--out` 与 `logs/run` | `lib`、`core` |
| `ingest/` | 源码 → 手稿：扫描源码树、切分章节、语言适配 | `books/<书标识>/state`、手稿 | `lib` |
| `manuscript/` | 手稿维护：封面统计、术语、索引、案例、快照 | 手稿、`books/<书标识>/state`、`data/snapshots` | `lib` |
| `audit/` | 质量门禁：判定、统计、报告、复核包、快照校验（基线除外不写文件） | `books/<书标识>/baselines` | `lib` |
| `render/` | 交付渲染：合并、HTML、PDF、EPUB 及各自校验 | `dist/` | `lib` |
| `app/` | 渠道：`cli`、`tui`、`web`、`keys` | 不写 | `lib`、`core`、`app` |

### 2.3 依赖矩阵（唯一权威）

| 从 \ 到 | lib | core | ops | ingest | manuscript | audit | render | app |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| lib | – | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| core | ✓ | – | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| ops | ✓ | ✓ | – | ✗ | ✗ | ✗ | ✗ | ✗ |
| ingest | ✓ | ✗ | ✗ | – | ✗ | ✗ | ✗ | ✗ |
| manuscript | ✓ | ✗ | ✗ | ✗ | – | ✗ | ✗ | ✗ |
| audit | ✓ | ✗ | ✗ | ✗ | ✗ | – | ✗ | ✗ |
| render | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | – | ✗ |
| app | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |

同层不互相导入；上行边只有 `app → core` 与 `ops → core`。矩阵的代码形态是
`audit/check_architecture.py::DEPENDENCY_MATRIX`，新增边必须先改矩阵再改代码。

```text
        app ──► core ──► lib
         │                ▲
         └────────────────┘
  ingest · manuscript · audit · render ──► lib   （四层平级，彼此不导入）
```

三条最容易踩的线，各由矩阵的一格守着：`render` 不得导入 `audit`（渲染不能顺便判质量）、
`audit` 不得导入 `render`（判定不能依赖产物实现）、`core` 不得导入 `app`（领域动作不认识渠道）。
依赖方向一变，替换与测试隔离就同时失效——这是把矩阵写成数据而不是写成注释的原因。

### 2.4 通用性：不绑定某一本书，也不绑定某一棵源码树

工具链交付的是**通用方案**，任何一本技术书、任何一棵被分析源码树都只是它的输入。两条硬约束：

| 约束 | 含义 | 机检 |
| --- | --- | --- |
| 不依赖具体书籍 | 书名、章节名、术语、案例、图注词表、提示词表一律只存在于 `books/<书标识>/meta/`、`data/config/`、`data/language/`；代码里出现本书专有词即为违规。**测试不是代码**：`src/test` 里的用例可以写本书专名，它们是夹具 | `check_architecture.py` 的 `book_vocabulary` 检查：词表由书在 `book.toml [toolchain] book_vocabulary` 声明（缺键时退回 `base.json [toolchain]`），命中即报 |
| 不依赖具体源码仓库 | 仓库路径、包前缀、语言与后缀只从该书 `[sources]` 读；代码不出现仓库名、目录名或包前缀字面量；换树只改书配置 | 路径字面量检查 + 依赖矩阵 + `source_names()` 从配置推导（克隆源的 `srcref` 目录不进入项目名）+ 坐标形状单一实现（`lib/_mdutil.source_ref_re`） |
| 书与源码编程语言松耦合 | 书籍只声明 `[sources].languages`、`package_prefix` 与树级 `suffixes`；语言实现只在 `ingest/languages/<lang>.py` + 注册表一行；章节组织、门禁、渲染与语言无关 | 打包默认后缀表（`lib/_defaults/base.json`，脚手架从它派生新书）与适配器注册表一致性测试（`test_source_suffix_registry.py`，注册新适配器即红）+ 黄金锁/契约测试 |
| 多书松耦合与渠道一致 | 书与书只共享树级 `data/config`、`data/language`、`data/templates`、`data/snapshots`、`data/archive` 与文档树；每本书的配置、手稿、state/baselines/cache/tmp/dist/srcref 独立；选书由 `core/book_choice.py` 统一，CLI/TUI/Web 只做呈现 | `lib/_books.py` 与 `_config` 的容器目录判定 + 两书路径/词表隔离测试 + `test_app_cli_flags`/`test_app_tui_interaction`/`test_app_web` 三渠道回归 |

```text
   工具链代码（无书名、仓库名、包前缀、章节名硬编码）
        |  只读书级配置
        v
   books/<书标识>/meta/book.toml
        |-- [sources].languages ----> ingest/languages/<lang>.py + 注册表
        |-- [sources].src_main -----> 被分析源码树（任意仓库）
        |-- [chapters]/[paths] ------> 本书章节与目录布局
        `-- 与树共享 data/config（阈值）、data/language（词表）、data/templates（文案）
```

判据的取向是「换一本就换配置」：书级内容缺失时按「未配置」处理并报告，不静默套用另一本书的东西；
让这两条失效的唯一方式是有人把书的内容写进代码，而那正是机检要拦的。

数值阈值同样按这条走，而且分三档：**书声明的区间 > `style.json` 的默认值 > 书自己的记录值**。
`book_quality` 的章长判据是这一档的样板——区间由 `book.toml [quality] chapter_lines` 声明，
工具链只带一个「短书」的默认值并在报文里说明用的是它：把默认值放大到最近一本大书的尺度，
下一本小书就会被同一条判据放过，那不是通用，是让阈值跟着最近一本书漂。

两条边界写在这里，因为它们决定这条判据能判什么：

- **量的是文件的非空行数，不是章数**。一个文件常装两章（`ch1-2`、`ch4-5`），按章数写的界
  没人能核；单位取非空行是为了与 `code_density`、`content_volume` 同口径，读数可以互相比。
- **定宽区间看不见增长**：一个因为书的体量本来就长的文件，在任何宽到容得下它的区间里都是绿的。
  所以区间只判「腰斩与暴涨」，增长由 `baselines/chapter-lines.json` 的记录值判（只许长
  `max_chapter_growth_pct`）。放宽区间与不判增长是同一件事的两面，补上棘轮才是把判据补齐，
  不是把阈值换个地方放宽。附录不参与：附录是查表，篇幅不随章节体量走。

### 2.5 目录与数据布局

书的身份有三种形态，由 `lib/_books.py` 一处判定：标准布局（书根下 `books/<书标识>/meta/book.toml`）、
铺平布局（书根下 `book.toml`）、以及**容器布局**（树根下 `books/<书标识>/meta/book.toml`）。
容器里 `data/config/`、`data/language/`、`data/templates/` 属于树（多本书共用一份策略、语言包与模板），
`[paths]` 的每个键相对于**书根**（`books/<书标识>`）；书之间不共享 `state/`、`baselines/`、`cache/`、`tmp/`、`dist/`、`srcref/` 与派生报告。
选择优先级由 `lib/_config_load.discover_root()` 与 `core/book_choice.py` 统一：`--book <书标识|路径>`（导入前由参数预解析）> `BOOK_ROOT` > 容器内 `books/.active` 记录的最近选择 > 仅一本时直接使用；仍有多本则报错并列出目录名与书名。
TUI 选书屏（`app/book_picker.py`）与切换书籍写入 `.active`，CLI 无选择时列出书目并要求 `--book`，Web 启动绑定书并提供页面书单；渠道只负责呈现，不各自发明选择规则。`.active` 只记录目录名，不携带或合并任何一本书的配置。

```text
启动 / 任意入口
  |
  |-- [1] 命令行 --book <目录名|路径> --有效?--> 打开该书
  |        \ 否
  |-- [2] 环境变量 BOOK_ROOT --------有效?---> 打开该书
  |        \ 否
  |-- [3] books/.active 记录的书 ----有效?---> 打开该书
  |        \ 否
  |-- [4] 容器内恰好只有一本书 ------> 打开该书
  |        \ 否
  `-- [5] 多本且无选择 --> 交互终端: 选书屏；非交互: 列出书名+目录名并报错
```

每本书的隔离边界：

```text
books/<书标识>/
  meta/                本书身份、[sources]、章节、[paths]（只属于本书）
  manuscript/          只属于本书的手稿
  state/ baselines/ cache/ tmp/ dist/ srcref/   均为本书私有，不跨书共享
data/config/ data/language/ data/templates/     树级共享策略、语言包、模板
```

目录树、文件归属与清理规则只有一处：`folder.md`。本节只说明设计上依赖它的两个事实——
`data/` 下同名文件按书解析（`_config` 的路径层），`dist/` 与 `books/<书标识>/cache/` 可再生、
`books/<书标识>/manuscript/` 与 `books/<书标识>/baselines/` 不可再生。

### 2.6 两段式流水线

```text
  外部源码树 ──digest──► state/source-inventory.json
        │        └─outline──► state/outline.json ──chapters──► 手稿骨架
        └── audit/*（只读）   手稿 books/<书标识>/manuscript ◄── 人工撰写
                                       │
                     merge ─► dist/<book>.md ─► .html ─► .pdf / .epub
```

阶段 1 的产物只有「事实」（清单、大纲、骨架与事实块），阶段 2 的输入只有手稿与配置。
两段之间不共享内存状态，也不通过环境变量传递结果：重跑渲染不读源码树，重跑抽取不覆盖已写正文。

| 阶段 | 环节 | 输入 → 输出 |
| --- | --- | --- |
| 1 | `ingest/digest.py` | 源码树（含可选 Git 最近提交活跃度）→ `books/<书标识>/state/source-inventory.json` |
| 1 | `ingest/chapter_plan.py` | 清单 → `book.toml` 章节映射（首次分析的确定性或 LLM 规划；`--dry-run` 只预览） |
| 1 | `ingest/outline.py` | 清单 + 章节映射 → `books/<书标识>/state/outline.json`（含覆盖矩阵、归属冲突与全书 `overview`） |
| 1 | `ingest/chapters.py` | 大纲 + 模板 → `books/<书标识>/manuscript/*.md` |
| 2 | `render/*` | 手稿 → 合并 Markdown / HTML / PDF / EPUB |
| 全程 | `audit/*` | 质量判定与事实核验（只读） |

阶段之间有硬边界：阶段 1 只产出结构与骨架，阶段 2 只消费手稿。因此重跑渲染不会
触碰源码，重跑抽取也不会覆盖已写好的正文。

### 2.7 章节与包：单主责

`book.toml [chapters.packages]` 中每个源码包只归属一个章节。非主责章节通过跨章
指向主责章节，不重复描述同一个包。归属冲突在大纲阶段就报出，不留到成书之后。

## 3. 配置设计

### 3.1 四层配置与合并规则

| 文件 | 管什么 | 谁读 |
| --- | --- | --- |
| `books/<书标识>/meta/book.toml`（或书根的 `book.toml`，扁平布局） | 这本书的身份：标题、版本、路径、源码树与分析口径、禁用词表、章节清单、包归属、必备段落 | `lib/_config.py` 直接解析 |
| `data/config/base.json` | 基础设施与工具链知识：语言后缀表、路径映射、基线路径、工具链预算、日志 | 合并进 `POLICY`；`[sources]` 与书级的同名键合并，书级优先 |
| `data/config/style.json` | 写作与形态规则：阈值、词表、图注规则、篇幅预算、语言骨架 | 合并进 `POLICY` |
| `data/language/zh.json` | 语言资源：章节骨架名、练习提示语、术语行 | `_config.language()` |
| `data/config/llm_pricing.json` | 各模型单价（每百万 token，provider 货币）；缺表即“未定价” | `_llm.pricing()` |

```text
  book.toml（身份/章节/包归属/源码口径）─┐
  base.json（后缀表/预算）      ─┼─► Config(root) ─┬─► POLICY/thresholds ─► 各层脚本
  style.json（写作/形态规则）  ─┤                 └─► 路径解析
  language/<语种>.json（文案）  ─┘                      state/cache/tmp/dist/baselines
  同名键：base.json < style.json；书级 [sources] 与 [toolchain] 覆盖 base.json
```

合并顺序固定：`base.json` → `style.json`，同名字典逐键覆盖；`toolchain` 段的预算
额外以 `thresholds` 别名暴露，供门禁统一读取。若两个 JSON 都不存在，退化为读取
`data/config/` 下的单文件 `config.json`（兼容形态，仓库不带）。解析失败一律抛
`ConfigError` 并指明文件，不允许静默降级。

版式默认值也在这条链上，只是缺省不再是代码里的字面量：`lib/_defaults/layout.json`
按命名档位（`reading`、`compact`）给出全部 `layout_*` 键的缺省，书在
`[toolchain] layout_profile` 选档位，档位之上再按上面的顺序逐键覆盖。档位名未知是
配置问题（`Layout.from_mapping` 与其余坏值一并收集并报出），不静默回落。

配置按书解析成对象：`_config.Config(root)` 读的是那一本书自己的四个文件与
配置在**动作运行时**读取，不在导入期读取：模块级的 `X = _config.Y` 会把第一本书的值
钉死，破坏 `use(cfg)` 与安装形态。这条只对控制台入口的导入闭包强制——`app/`、`core/`
与它们传递依赖的模块不得有模块级配置读取，由
`test_audit_check_architecture.py::ImportTimeConfigReadTest` 判定；以子进程执行的脚本
模块不在闭包内，按需再逐个收敛（台账在 `review-findings.md`）。唯一例外是 `core/scaffold.py`：建书时必须先报
自己那份 `invalid base config`，早于 `_config` 可能抛出的 `ConfigError`。

`data/language/`，`root` 缺省取 `BOOK_ROOT` 或工具链所在 checkout。模块级名字
（`_config.BOOK_ROOT`、`_config.state_path(...)`、`_config.POLICY`）不再是一次算
死的常量，而是转发到当前活动书的属性与方法——`with _config.use(cfg):` 期间切换，
退出即还原，异常也不漏。同一进程要读多本书时用 `Config(root)` 或 `for_root(root)`，
不要改环境变量再重导入。

### 3.2 阈值归属

阈值的**唯一事实源是配置**：代码里读它一律经 `_config.THRESHOLDS` / `STYLE_POLICY`，不带自有数值。读方可以带一个兜底值，但兜底必须等于 `lib/_defaults/` 里声明的那个数——`style_schema` 的 `COPIES` 判据逐处比对，分歧即判红；打包默认里没有的键属于代码自己的量纲，不在该判据内。已知归属：

- 内容体量与交付下限：`base.json [toolchain]` 的 `content_floor_ratio`、`pdf_page_ratio`、`epub_size_ratio`、`pdf_max_mb`、`epub_max_mb`、`ascii_max_cols`。
- 质量下限：`style.json [thresholds]`（练习题量、索引总数与每章条数、索引主/子/see-also 条数、术语条数、每章跨章引用数）；`base.json [toolchain]` 与其同名键合并后作为 `THRESHOLDS`，逐键由 style 覆盖。练习题量只有一个键，判据（`exercises.py`、`book_quality.py`）都读它，生成器的值不得低于它。
- 写作规则：`style.json [content_depth]`（如 `glossary_min_uses`、`excerpt_lines`）、`[captions]`、`[style_rules]`、`[limits]`。
- 篇幅预算：`style.json [limits]` 的 `sources`/`tests`/`docs`/`manuscript` 四档；`file_length` 要求四档都显式声明，不靠默认值。函数长度不在这四档里：`base.json [toolchain] function_length_warn` 仍是提醒线，判的是每文件达到或超过它的函数个数相对 `books/<书标识>/baselines/function-length.json` 的记录值只许降（`file_length.py --update-baseline` 重记，属评审动作）。
- 图表与图簇：`style.json [quality]` 的 `min_figures_per_section`、`min_figure_coverage_pct`，`[clusters]` 的 `min_figures`、`window_lines`——`smart.py`、`figure_clusters.py`、`structure.py` 共用这一处，不再各自内联。
- 页面几何：`base.json [toolchain]` 的 `pdf_page_width`、`pdf_page_height`、`pdf_page_tolerance`（`verify_pdf.py` 按此判定 A4）。
- PDF 判据的四个读数：`base.json [toolchain]` 的 `pdf_leading_ratio_min`／`pdf_leading_ratio_max`（折行正文行距 ÷ 字号的区间，`DENSITY` 用）、`pdf_type3_max`（`FONTS` 的 Type3 上限）、`pdf_shrink`（结构压缩开关）。四个键原先只在代码里有回退值：配置里无值，`config_schema` 因此看不见它们；现在书里写明值、登记表有行，值也在打包默认（`lib/_defaults/base.json`）里各有一份，代码里则只留一处回退，给没写这四个键的书用。
- 生成块白名单：`book.toml [chapters].generated_blocks`（章文件 → 块名列表）。空列表＝该章不插任何生成块，未声明＝按骨架全量插入；声明了骨架没有的块名即退出 2。读者是 `Config.chapter_generated_blocks()`，消费点只有 `ingest/chapters.py` → `factblocks.marker_mode(declared_blocks=…)`。
- 文风棘轮容差：`base.json [toolchain] prose_ratio_tolerance`（默认 0.5 个百分点）。逐章长句比只许降，但允许在容差带内抖动——0.1 个百分点的句子级变化不该拦提交；超带才判红，报文里写明容差。
- 章节骨架与必备段落：只在 `book.toml [sections]`（`style.json` 不再接受 `sections`，重复声明会被 `style_schema` 判为未知键）。`per_chapter` 写语言包 `sections` 的**键**，显示名由语言包给（`_config.required_sections()` 解析；键未知即配置错误）。
- 书目目录：`--books-dir`／`BOOKS_DIR` > `book.toml [paths] library` > 书的父目录；
  `books_in()` 列出该目录下的书，`candidate_books()` 在其下找
  `books/<书标识>/meta/book.toml`——「其他书放在哪」是配置事实，不是目录约定；
- 临时目录：`book.toml [paths] tmp`（缺省 `books/<书标识>/tmp/…`，读 `_config.tmp_dir()`），
  放本书专属一次性脚本、`--force` 备份与渲染中间值，随时可清空；工具链/树级、不针对某本书的
  会话临时文件归 `data/tmp/`（不经过 `_config.tmp_dir()`，在 `.gitignore` 与 `excluded_dirs()` 里）；
- 缓存目录：`book.toml [paths] cache`（缺省 `books/<书标识>/cache`，读 `_config.cache_dir()`），
  放字体索引与 HTML 分片缓存——可重建但有重建成本；不可写时退回临时目录。
  `tmp/pdf-pages` 页文本缓存按 PDF 路径固定一份、文件版本变化时覆盖原条目，不随构建累积；
  两者都 gitignore，并由 `_config.excluded_dirs()` 从门禁扫描中排除。
- 派生状态：`book.toml [paths] state`（缺省 `books/<书标识>/state`，读 `_config.state_dir()` /
  `state_path(name)`）；ingest 每次重建，不入库。
- 文档目录：`book.toml [paths] docs`（读 `_config.DOCS_DIR` / `Config.docs_dir`）是文档树的唯一声明处：
  管理文档、用户手册、归档、迭代设计与台账都走到它下面，文档门禁（`doc_drift`、`doc_archive`、
  `requirement_trace`、`version_consistency`、`traces`、`core/docs_archive`、`lib/_file_length`）
  一律经这个读取方解析，不再自己拼 `docs/`——拼一次就等于多一个「文档在哪」的答案。
- 归档与报告：`base.json [archive]` 的 `dir`、`retention_days`（默认 45 天，读 `archive.settings()`）；
  `base.json [reports]` 的 `dir`、`retention_days`（默认 30 天，读 `test_report.settings()`）。

临时目录的保留期：`base.json [tmp]` 的 `retention_days`（缺省取 `[archive].retention_days`，读 `lib/_fsutil.tmp_retention_days()`）。构建开始时由 `_run_steps` 调 `expire_scratch()` 清 `books/<书标识>/tmp/` 与树级 `data/tmp/`：只删普通文件与本次清空的目录，`dist/`／`state/`／手稿／`cache/` 不在其列，符号链接不跟随；`weld` 这类按摘要复用的缓存在读取时续命，避免删掉还在用的条目。
  两者都是“只进不出”的证据目录，已 gitignore。
- 文本层：`base.json [toolchain]` 的 `pdf_text_layer_min_hits`（可读出的最少命中）与 `pdf_cjk_spacing_max`（相邻汉字读出空格的占比上限）；
  两者分工：`pdf_cjk_spacing_max` 是**读者底线**（一个绝对数，刻意高于每一版的当前读数），`baselines/cjk-spacing.json` 按版记「已接受值」是**日常判据**（只许降），判定取两者中更紧的一条；两者相等时棘轮在该版上失效、余量只剩噪声带，也会让合法抬高无处可记——所以上限不得取成当前读物。`--record-cjk` 重记，记录值高于配置上限时拒绝写入（上限是「不许被记录批准」的那条线）；记录值之上还留一条噪声带 `pdf_cjk_spacing_tolerance`（绝对份额），因为该比值是对整份文件的读数，分页重排本身就会挪动它，带内只标注「噪聲帶內」不判红。
- 产物形变的重记：`stability.py --update-baseline` 必须带 `--reason "…"`，理由与 `by`/`at`/`commit` 一起写进基线的 `reviewed` 块——一次批量内容变更（例如插入生成块）让页数与字符一起跳时，重记是评审动作，不是调容差；首次自动记录（还没有基线时）不需要理由。
- 基线评审：每条基线记录 `reviewed.by`（承接责任的人）与可选的 `generated_by`（`worker`／`ci` 等自动化）。判据在 `lib/_baseline.reviewer_problem()` 一处：空值、机器名与 `*[bot]` 一律拒绝——机器照常跑、照常写数，但「接受这个数」必须落到一个人。
- 覆盖率红线：`base.json [toolchain] coverage_fail_under`（**分支覆盖**口径：`--cov-branch` 的总百分比；量测由 `pytest-cov` 按 `tests` 同一规则分派到 xdist worker，会话结束合并为一份数据）与 `coverage_min_per_file`（**未登记**文件的逐文件下限：登记在 `baselines.coverage` 里的文件改按自己的数字棘轮，不再套固定下限——剩下的行只有真浏览器或真 PDF 走得到，硬要就是写不出单测也走不过的门禁）。
- 步骤超时：`base.json [toolchain]` 的 `step_timeout_s`（普通步骤）与 `test_timeout_s`（测试与覆盖率步骤）；`make.py` 按步骤名取值。覆盖率门禁自己不带上限，上限由 `make.py cover` 交过去，两半各一个：**快档**就是 `test_timeout_s`（快档实测并行约 2 分钟，同一台机器串行约 5 分钟；数字随机器与 worker 数变）；**满档**（`--full` 或 `BOOK_SLOW=1`）连慢档一起量（快档并行约 2 分钟，慢档另量一次），那个键盖不住它，因此取校验运行器的每步上限 `check_runner.DEFAULT_STEP_TIMEOUT_S`（1800 秒）——`cover --full` 本来就是运行器里的一个步骤，取那一层的数，不为它另立一个数。超时按 124 记为步骤失败（覆盖率门禁自报超时则退 2）；跑套件的子进程由 `lib/_proc.run_in_own_group` 自建 session，超时按进程组 SIGKILL，xdist worker 与 chromium 不会留在机器上。取值是“谨注定能跑完”的上限而非预算。校验运行器（`check_runner.py`）另有自己的每步上限（`--timeout`，默认 1800 秒）：那是步骤之外的一层，只有满档覆盖率与它同值，因为那是同一件事。

判据文档（`testplan.md`）只说“不低于配置下限”，不引用这里的键名：键名与取值属于本节，`doc_drift` 的 `THRESHOLD` 检查守着这条边界。

### 3.3 语言与模板

`data/language/zh.json` 提供章节骨架名、练习提示语与**图号标签**（`figures`：图注/引用里的`图`、可接受的分隔符、引用标签），`_config.language()` 负责读取；语种由 `BOOK_LANGUAGE` 环境变量或配置决定。`lib/_mdutil.figure_patterns()` 由这份声明拼出图注/前缀/引用的正则，纯函数、可单测；模块级常量在导入时按当时的书解析一次，换语种需要重载该模块（夹具与命令行都是这样做的）。模板（章节引言、深读要点、架构/调用路径/类型协作图示导语）放在
`data/templates/templates.toml`，占位符由渲染层填充，模板本身不含判定逻辑；旧书缺少新模板键时 `chapter_body` 用内置兜底、`style_schema` 只校验其取值（不拒绝缺键）。其中的 `[tokens]` 表放
**整段通稿**（致谢的工具署名、文末免责声明）：手稿只留 `{{ack_toolchain}}` 这类令牌，
`lib/_facts.template_facts()` 在合并时把文字填回去，段内的 `{tool}`／`{tool_zh}` 取自 `lib/_version.py`——
书里因此不出现工具名，换语言或换工具只改模板。

打包默认包 `lib/_defaults/` 是统一默认源：`book.toml.tmpl`、配置/风格/布局、模板、语言包与
`baselines/manifest.json` 基线种子清单都在这里，脚手架只从它生成新书；模板包本身有显式版本：`lib/_defaults/template-version.json` 的 `version` 由
`_config.template_version()` 读取；新书脚手架把它写入 `book.toml [toolchain] template_version`，
缺失该键的既有书按版本 0 处理。`core/template_sync.py` 是既有书的同步入口（`bookctl sync-templates`、
TUI 配置屏、Web 按钮共用）：路径经 `_config.Config` 解析（容器书落 `meta/config` 与
`meta/templates`，树布局落树级配置目录），`base.json`/`style.json` 只补缺失键并保留书的
sources、paths、logging、budgets、阈值、术语、limits 与自定义值（`book.toml` 已声明的键不复制入 JSON），
`templates.toml` 与 `language/<code>.json` 补缺失键并报告书的覆盖值，`baselines/` 只补缺失种子且不覆盖已有账本，
`book.toml` 只增改 `[toolchain] template_version`。`--check`/`--dry-run` 不写盘，`--force` 只覆盖
`templates.toml` 与语言包中由打包默认管理的键（保留书独有键、配置、章节与已有基线），二次运行无变更。

### 3.4 环境变量

环境变量只有两类：**选书与运行开关**（人会设）和**门禁/测试的注入点**（只有编排器与测试设）。
它们是配置之外的第二入口，所以同样登记——`src/test/test_env_registry.py` 要求代码里出现的每个
`BOOK_*` 都在下表里，新增一个而没登记即判红（与 `config_schema` 管配置键是同一个道理）。

| 变量 | 谁设 | 作用 |
| --- | --- | --- |
| `BOOK_ROOT` | 人 / 编排器 | 选中一本书（缺省取 checkout 里最近的 `books/<书标识>/meta/book.toml`） |
| `BOOK_EDITION` | 人 | 选中手稿版本（等价 `--edition`） |
| `BOOK_LANGUAGE` | 人 | 选语言包（缺省 `zh`） |
| `BOOK_LOG_LEVEL` | 人 | 日志级别，压过配置 |
| `BOOK_SLOW` | 人 / `--full` | 让 `test`、`cover` 跑 `tier_slow` 用例 |
| `BOOK_LLM_INGEST=1` | 人 | 让源码成书那一步用 LLM 起草导读/小结（等价 `--llm`，只影响本次运行） |
| `BOOK_LLM_OFFLINE=1` | 人 / 编排器 | 离线保护：拒绝真实网络 provider 调用，必须使用 mock/replay provider 或确定性文本 |
| `BOOK_PDF_FONT_MERGE=0/1` | 人 / `make.py --no-font-merge` | 本次是否焊接字体程序：关掉省约 1 分钟/版，代价是体积大 31% |
| `BOOK_WELD_CACHE=0` | 人 / `make.py --no-weld-cache` | 本次不用上次的焊接结果，从头焊一遍（对照组用）。命中时不重焊，直接取回上次焊出的程序字节；整档会重新写一次，逐字节不保证相同（等价性由合并期自检保证：页数不变 + 逐页文本逐字符相同） |
| `BOOK_DIST_SUBDIR` | 人 / `make.py --preview` | 交付产物整体下沉一级（`dist/preview/`），产物门禁读 `dist/` 根，因此看不见预览 |
| `BOOK_ALLOW_SYSTEM_PYTHON=1` | 人（调试）/ CI | 放行「不是 `.venv` 里的解释器」，交付流程不用 |
| `BOOKS_DIR` | 人 / `--books-dir` | 换一批候选书所在的目录（多书切换） |
| `EPUBCHECK_JAR` | 人 | 指定 epubcheck 的 jar（用 PATH 上的 `java` 跑）；不设则用 PATH 上的 `epubcheck`，两者都没有则跳过阅读侧校验。`scripts/bootstrap.sh --with-epubcheck` 把它下到书的 `books/<书标识>/tmp/epubcheck/` 并打印这一行 |
| `BOOK_EPUBCHECK=1` | 人 / CI | 等同于 `bootstrap.sh --with-epubcheck`：可选装上阅读侧工具。缺省不装，也不因装了没装而失败 |
| `BOOK_EPUBCHECK_VERSION` | 人 / CI | 覆盖 bootstrap 下载的 epubcheck 版本（缺省 `5.1.0`） |
| `BOOK_POLICY` | 编排器 / 测试 | 换一份策略文件（替代 `data/config/base.json`） |
| `BOOK_TEST_WORKERS` | 编排器 / 测试 | 本次运行的 pytest 并行数（覆盖 `[toolchain] test_workers`；Windows CI 用 `1` 绕开 xdist 死锁） |
| `BOOK_COVERAGE_PUSH` | 人 / `check_runner --coverage` | 推送时覆盖率开关（默认关；`1` 时 `tests` 与 `cover-changed` 合并为一次量测） |
| `BOOK_LOG_DIR` | 编排器 / 测试 | 日志目录覆盖（门禁把日志写进会话目录） |
| `BOOK_TEST_GUARD` | 测试 | 隔离守卫：指向工具链根，测试不得写生产树任何目录（含书内 `tmp/cache/state/dist`、树 `data/tmp`、`logs`） |
| `BOOK_TEST_REDIRECT` | 测试 | 会话镜像根：测试读写的生产书派生目录与门禁日志落到这里，不碰真实目录 |
| `BOOK_TEST_MODE` | 测试 | 让日志走会话目录，不碰真实 `logs/` |
| `BOOK_ACTIVE_FILE` | 测试 | 会话私有活动书标记：仅对 `BOOK_TEST_GUARD` 指的那棵树生效，测试不再读写生产 `books/.active` |

### 3.5 修一次，进工具：缺陷的处理方式

一个缺陷修完之后，要问一句「这条判断是谁做的」。如果它来自对文本、产物或配置的**可测量性质**，那它就是工具的能力，不是当次操作的技巧——把判据、阈值与动作一起放进工具链，让下一次由工具自动判定：

| 当次做法 | 应收敛成 |
| --- | --- |
| 人工扫 PDF 找出缺字形的字符 | `verify_pdf` 的 `FONTS` 判据点名码位 |
| 手工统计「还剩多少张图没配图」 | `diagram_assets.py --gaps/--decide/--audit` + `figure-manifest.json` |
| 逐张判断哪张图值得重画 | `--plan` 的 `B = V − (K + k·E)` 与本书 p95 阈值 |
| 手工改 ⑪…⑳ 让焊接不再放弃 | 缺字形即判红，并把码位写进报告 |

阈值一律取自配置或本书自身分布（`base.json`／`style.json`／`baselines/`），不写死在脚本里；判据只读文本、产物与配置，不出现书名、章节名或包前缀——这样换一本书、换一棵源码树，能力仍在。

## 4. 分项设计

### 4.1 `lib/` 基础层

| 模块 | 职责 | 关键约定 |
| --- | --- | --- |
| `_config` | 每本书一个 `Config`：TOML/JSON 三层配置、路径解析、章节清单、语言与模板读取 | `Config(root)` 解析一本书；模块属性转发到活动书（`use()` 切换）；`excluded_dirs()` 给出产物与快照目录 |
| `_fsutil` | 读写原语：`read_text`、`read_lines`、`write_text`、`load_json`、`ensure_dir`、`pin_stdout_utf8` | 统一 UTF-8；失败抛 `ToolError`（消息与退出码同源） |
| `_errors` | 失败的唯一载体：`ToolError`（派生 `SystemExit`，`str(exc)` 是消息、`exit_code` 是状态）与入口处的 `run()` | 内层只管抛，转换只在入口发生一次；`raise … from` 保留原始异常 |
| `_log` | 按天滚动的文件日志 + 控制台摘要 | 级别取 `BOOK_LOG_LEVEL` > 配置 > INFO；每个动作记 `action … start` / `done rc=… (in 1 分 40 秒)`，步骤行行缓冲（管道下也即时可见） |
| `_changes` | 改动分类的输入：索引／工作区／推送范围三份路径，以及工具链的 `repo_root()`。 | 提交钩子只读索引（`--staged`），推送读 upstream..HEAD；两个读者因此互不污染。 |
| `_mdutil` | Markdown 结构解析：标题、围栏、图注、坐标形状；摘录行与范围的比对规则 | 围栏内的内容不参与结构判定，`fence_mask()` 是「这一行是代码还是正文」的唯一答案；摘录规则只有这一份，`content_depth` 与 `excerpt.py` 都调它 |
| `_sentences` | 句子怎么切：句末边界（按语言包）、散文归约、段内折行先接回去；四个量句子的地方（`audit/prose_quality`、`audit/book_quality`、`manuscript/compare_prose`、`lib/metrics`）读同一份 | 折行是排版不是正文，`prose_sentences()` 因此先把一段的行接成一句再切，同一段折与不折给同一个读数 |
| `core/docs_archive.py` | 把已完成的内容移进 `docs/archive/`：只给 `--topic` 时只迁迭代目录，`--version` 整版归档 | 纯文本变换 + 目录搬迁；幂等，`--dry-run` 只打印动作 |
| `core/rebuild_book.py` | 当前书籍按打包默认重建：保留书名、目录名、`[sources]` 的 `repo`/`src_main`/`languages` 与 `srcref/` 克隆，其余内容经 `core/scaffold.py` 重新生成 | 需 `force` 且仅当前活动书；失败先把旧书与克隆放回原位；不写 `.github` 工作流、不碰 `books/.active` |
| `audit/doc_archive.py` | 归档布局门禁 | 版本目录名、三份台账与头行、索引可打开、已归档版本不得留在主文档 |
| `audit/plan_coverage.py` | 计划覆盖门禁 | 每个 `docs/plan/<主题>/` 恰好一个所有者；计划项四段齐备；编号与概述一致；已完成／已修复表相对 `HEAD` 只许移除或尾追加 |
| `manuscript/renumber.py` | 版本重编号与引用改写 | 由书级/版本 `[chapters.numbering]` 之差算映射，写 `state/<edition>/renumber.json` |
| `_docfiles` | 文档门禁判的那一组文件：`docs/` 下的活文档 + 仓库根的 `README.md`／`CLAUDE.md`，`docs/archive/` 除外 | `audit/doc_drift.py` 与 `audit/traces.py` 判的是同一组，两个兄弟层互不导入，所以实现只有这一份（各持一个 `doc_files` 引用） |
| `_version` | 工具链语义化版本（唯一定义处） | 与书籍版本（`book.toml`）、被分析源码版本三向分离 |
| `_llm` | LLM 客户端：provider 路由、密钥只读环境变量、按每本触达书的用量日志游标累计本次应用启动用量（含子进程调用与分币种保留）；provider 可用 `headers` 模板（`{session_id}`/`{provider}`）注入会话头，`supports_thinking: false` 或 thinking-only `max_tokens` 响应会降级为禁用 thinking 并记住，错误包（无 `usage`）以 `ok:false`/`billed:false` 零 token/零费用记账 | 只有 `app` 与 ingest 散文场景可导入；错误包不计入 token/费用/今日上限，真实响应带 `usage` 的失败仍按报告值记账 |
| `_prose_dedupe` | 生成散文的确定性去重：段内重复句、相邻小节与共享 `seen` 的跨章重复句只保留首次出现 | 标题/表格/围栏/图注/结构引用块不动；跨章引用与源码坐标句默认保护，避免删掉章节唯一导航或证据 |
| `pdf_layout` | 从 PDF 量版式：正文字号、行距、栏宽、运行正文行距 `prose_pitch_ratio` 与清单行距 `code_pitch_ratio`；`prose_pitch_ratio` 只取同一段折行正文的基线间距（连续行、同 x、同字号、非多栏、上一行不以句末标点收尾），表格行与块间距不计 | `DENSITY` 判 `prose_pitch_ratio`，`CODE_LEAD` 判 `code_pitch_ratio`；`audit/compare.py` 与 `render/pdf_metrics.py` 共用 |
| `_baseline` | 已评审问题清单的读写与差集；统一信封（`schema/gate/kind/keyed_by`）只在 `save_at` 拼一次 | 键由调用方定义；新增即失败，消失即提示收缩；文件按门禁命名，由 `base.json [baselines]` 声明；`render/verify_pdf.py` 的 CJK 空格比与字体记录也走它（读旧体 → 写自己的 `editions` 键 → `load_at`/`save_at`），信封不再有第二份 |
| `figurekit` | 图形排版：依赖图（`depends_on` 边 + 计数）、调用链（带出处）、块封装 | 纯函数、排序固定 → 字节一致；宽度用 `_mdutil.display_width`，与检查侧同一把尺 |
| `metrics` | 度量：手稿结构/引用/密度/图注长度带与前置动词/图片形态，产物（PDF/EPUB/HTML/MD）的页数、字体、版式、文本层、图片、链接、表格 | 两侧同一套计数，形状取自 `_mdutil` 与 `[sources].suffixes`，不含任何书名；`audit/compare.py` 只差值与排版，`audit/content_report.py` 只聚合与呈现，Agent 用 `--json` 读同一结构 |
| `pdf_fonts` | PDF 字体字典的唯一读取方：字体族、嵌入标识、Type3 字形 | `render/verify_pdf.py` 的交付判据与 `metrics.pdf()` 共用；新增或改字体判定只改这一处 |
| `_config_schema` | 配置键登记表：文件 → 键 → 读者；开放表与忽略键 | `docs/managements/configuration.md` 是规则，`_defaults/config-schema.json` 是登记本体；`audit/config_schema.py` 判未登记/无读者/重复 |
| `_facts` | 身份事实：书籍版本、更新日期、被分析树的版本；内容概要表（章节/附录行）；`fill()` 回填 `{{token}}` | 手稿只写引用（封面与前置页），合并稿与产物才有值；概要用章节 H1 + `[chapters.blurbs]` 生成，行名与标题不再手抄 |
| `_volume` | 手稿离体积下限有多远：书序文件清单、当前行数、`headroom()` | 测量归这里，判定归 `audit/content_volume.py`；按书序去重的手稿清单只有这一份，门禁只做委托 |
| `_snapshot` | 快照目录、manifest 与体积累计的唯一读取方 | 平铺旧目录与按书分层两种布局都认 |
| `_source_state` | 被分析树的两次清单比对：新增/移除的包、包/文件/行增减、上次分析日期 | 路径由调用方传入，模块自己不绑定配置（否则换书后读到上一本的状态） |
| `reader` | 读者侧度量：首句结论率、摘录解释率、图示引用率等六项，按章返回读数 | 度量归这里、判定归 `audit/comprehension.py`；提案阀门接受改写前用同一套函数复测 |
| `_excerpt` | 源码摘录块的唯一构造：定位文件、按行取出内容、生成 `// 文件:起-止` 头行与围栏；重定位（`excerpt.py --repair`）先在原跨度 ±40 行内找、找不到才全文件搜，且**新跨度行数必须等于旧跨度行数**，不满足就报「无法在不改变跨度的前提下重定位」并返回 1（文件不动） | 围栏语言取自 `[sources].suffixes`，内置表只作回退；`manuscript/excerpt.py` 与 `ingest/lead_sections.py` 共用 |
| `_glossary` | `glossary.toml [aliases]` 的唯一读法：中文 → 英文原名 | 起草侧写 `中文（English）` 与 `audit/editorial.py` 数这对括号，读的是同一张表 |
| `_browser` | 渲染用的无头浏览器启动点 | core 上限归零、`TMPDIR` 指到书内临时目录；Playwright 不接受 `cwd`/`preexec_fn`，只能用这两条 |

`lib` 只依赖标准库，保证任何一层都能在最小环境下运行。

### 4.2 `ingest/` 输入层

把外部源码树变成可写作的手稿骨架与状态：

1. 读取源码位置（`book.toml [sources] src_main` 等），扫描包与文件，落 `books/<书标识>/state/source-inventory.json`。
2. 按章节的包归属（`book.toml [chapters.packages]`）切分主题，落 `books/<书标识>/state/outline.json`。
3. 语言适配器（`ingest/languages/`）提供按语言解析符号的能力：每个适配器声明
   `Capabilities` 行（包/可见性/依赖/失败/不变量/调用/文档七个维度），
   `languages.capability_matrix()` 从注册表汇总；新增一门语言＝加一个声明了矩阵的模块 +
   注册表一行，`detect()` 的后缀映射从注册表推导，测试按注册表自动发现并核对矩阵
   （语言清单与结果见 `docs/archive/v0.10/adapter-matrix/plan.md`）。
   C 没有包声明，包按目录切（头文件与同名 `.c` 同包），只有引号形式 `#include` 成为包级依赖，
   头文件声明过的类型/原型及 `.c` 中非 `static` 的顶层函数定义（外部链接）算 public，`static` 函数与
   `.c` 专有类型算私有；类型/typedef/原型/函数单元的 `lines` 取声明跨度，文件摘要只取首个代码前的
   首部注释。Go 适配器按声明体实际跨度（含跨行签名）计量单元行数，
   并忽略 `DO NOT EDIT`/`Copied from` 样板注释；测试包、测试文件与测试单元由 `source_model.py` 统一分类并从实质单元中排除。

该层只写 `books/<书标识>/state` 与手稿骨架，不参与质量判定：判定属于 `audit/`。

语言无关的 `ingest/source_model.py` 把清单收成包/单元节点、调用与依赖边、失败/不变量计数与测试分类，并按规模、公开 API、调用度、依赖扇入与文档覆盖计算确定性重要性分数；依赖解析按包名与声明路径做路径段前后缀匹配（完整模块路径如 `github.com/…/bolt` 能落到相对键 `bolt` 或 `cmd/bolt`），测试包不作为依赖源、测试文件导入不进入生产依赖；语言适配器的单元带声明行 `line`，`evidence_for_unit` 与架构要点优先把类型锚点指向声明行而不是首个 API 行，`digest.py` 在分析根是 Git 工作树时为包节点补可选的最近提交数与最后变更日期（命令缺失或非仓库时静默省略）。`chapter_plan.py`、`outline.py` 与 `chapter_body.py` 经它选择实质单元、排除测试单元，并生成标题/简介与精读证据坐标。章节规划（`chapter_plan.py`）给 LLM 的证据含角色、公开 API 数量与 API 名、单元摘要/坐标/调用关联、代表性调用路径、依赖目标角色与不变量/失败计数；`plan` 提示词按架构叙事分组（总览/核心组件/数据模型/关键流程/权衡）并要求标题与简介引用证据，确定性回退用前两个实质单元、摘要与角色生成解释性标题/简介。拆分与分章预算按规模缩放而不是固定上限：多包规划目标章数为 `max(4, min(12, ceil(substantive_units / 6)))`（`substantive_units` 为跨包实质单元总数，无单元时以包数为底），单包/主导包拆分为 `max(4, min(8, ceil(substantive_units / 8)))`，两者再受 `ceil(总行数 / 40)` 约束（`MIN_CHAPTER_LINES=40`）以免极小包或极短单元产生空壳章；常量与除数即代码中的预算配置（`package_chapter_budget`/`unit_chapter_budget`），小仓库维持旧下限，大仓库按规模增加架构/领域章。多包章标题与简介汇总组内前两个实质单元及其摘要与角色，并在截断后仍保证标题唯一。

长文起草的审稿修复编排在 `core/longform_rounds.py`（核心层不导入 ingest，经 `ingest/longform_evidence.py` 子进程缝取得与 `chapter_body`/`design_sections` 同源的证据上下文：`architecture`/`flows`/`tradeoffs` 与顶部 `section` 任务的提示词事实、确定性回退与允许的符号/坐标）。它对每个任务先用配置语言包提示词起草并过 `_llm_contract` 契约（长度/段落/未知数字/至少一个事实引用）与坐标白名单校验（证据外的 `file:line` 拒收并回退确定性文本），再以 `review_technical`/`review_structure`/`review` 三视角审校草稿（逐字引用校验），按 `(file, chapter, section, quote, reason)` 跨视角与各轮去重，发现未清时带 findings 做有界修复重试（最多 `--rounds - 1` 次，修复稿重过同一契约并再审），最后把确定性报告写到 `state/longform-report.json`。`--dry-run` 只打印任务与调用上界；默认只读，不写手稿、基线与门禁结论。

混合作者原型在 `ingest/chapter_author.py` 与 `ingest/chapter_author_context.py`：从 outline/RepoModel 证据派生允许坐标/符号/数字、完整核心方法源码摘录、公开接口/字段与机制需求，校验结构化章节稿（引用可回溯、无未知坐标/数字/符号、无空壳节/重复段/表列表堆叠、机制入口与核心方法须有具体状态/分支/步骤证据），失败后可回退确定性稿；`core/author_chapter.py` 经子进程缝调用，多轮起草/按校验缺陷修复并记录账本，输出结构化稿、候选章与报告到 `--out`，不改正式手稿；候选章由 `render-hybrid-chapter` 同源拼接模型叙事与程序渲染的图/表/坐标/练习。`ops/chapter_loop.py`（`scripts/run-chapter-loop.sh` 封装）在隔离书副本里串起作者→一致性/质量门禁→单章评审包→2 名独立盲评→反馈修订，状态与断点落 `--out`，不修改源书。

生成后的自动接入在 `core/ingest_report.py`（由 `core/actions.py` 的 `analyze(use_llm=True)` 与 `replan_chapters()` 在 `ingest/chapters.py` 报出已写入章节后调用）：开关 `book.toml [llm].longform_review`（缺键默认 `true`）与轮数 `[llm].longform_rounds`（缺键默认 `1`，钳到 `1..MAX_ROUNDS=3`）控制；`longform_rounds.post_generation_files()` 取前 `POST_CHAPTER_LIMIT=3` 个现有章节，`bounded_review()` 调 `run_rounds(..., max_tasks=POST_TASK_LIMIT=6, max_per_chapter=POST_TASKS_PER_CHAPTER=3)`，按章轮转只保留 `architecture`/`flows`/`tradeoffs` 任务（默认 1 轮时最多 6×4=24 次模型调用）。输出追加 `LLM 长文审稿：N 章，X 发现，修复 Y，Z 次调用（只读报告，不改手稿）` 与报告路径；无章节、关闭开关、provider/证据失败都只追加一行说明，不改变生成动作返回码，且不写手稿、基线或门禁结论。确定性 `analyze`、`analyze-refresh`、`analyze-markers` 不触发；独立动作 `longform-review` 在 CLI/TUI 源屏第 5 行/Web 按钮共用同一有界只读审稿。

两条硬规则：**骨架可重建，正文不可重建**——`chapters.py` 对已有章节默认**只刷新事实块**
（标记块之外一字不动），无标记块时跳过并报出行数；只有显式 `--force` 才整篇重写（重写前先把旧文件
备份到 `books/<书标识>/tmp/`），`--refresh-facts` 是只刷块的显式形态。阶段开始时它先说一句源码清单是否
与上次一致（`digest.py` 保留 `source-inventory.prev.json`），结束时由 `core/actions.analyze`
调用 `audit/content_volume.py` 做一次基线比对，把"这次 ingest 有没有让稿子变薄"放进
同一次运行的结果里，而不是留给之后的门禁。

夹在这两条之间的第三种情形是**事实块**：包表、类型表、源码坐标与依赖方向随源码变化，
却不属于正文。渲染器把它们写在 `<!-- generated:<块名> -->` … `<!-- /generated -->` 之间，
`--refresh-facts` 只替换这些标记块，块外一字不动；文件里没有标记块时退化为“跳过并提示”。
`--force` 覆盖前把旧文件备份到 `books/<书标识>/tmp/generated-backup/<时间戳>/`，并先打印 `-a/+b`
行数，让“整篇重写”的代价在执行前可见。

标记只属于渲染器产出的骨架：人手写的章节不插标记，`--refresh-facts` 对其跳过并报数，
这是正确降级而非缺陷。手写章节的源码坐标多嵌在正文句子里（而非表格），本就不在块级
刷新的射程内，维护方式仍是随上游升级逐处改（由 `source_refs.py` 判定）。

`chapters.py` 只负责章节骨架；附录的坐标表与练习由 `ingest/appendix.py` 渲染，
表格排版共用 `lib/_mdutil.table()`。

章节体的装配在 `ingest/chapter_body.py`：九组小节按顺序拼成正文，`render_chapter` 是唯一入口；单包章节的类型表文案取模板 `types_intro_single`，多包章节取 `types_intro`。渲染结果经 `lib/_prose_dedupe` 去掉相邻小节及共享 `seen` 下的跨章重复句（标题、表格、围栏、图注与块引用保持原样；含 `第N章`/`详见` 或源码坐标的导航与证据句受保护）。

生成前后共用一份缺陷契约：`lib/chapter_defects.py` 持有分层图缺边、表头计数不符、小节编号断号、术语占位句、跨节重复模板句、类型注释重复、字段/分支计数不符等检测器与期望计数；`ingest/chapters.py` 在写盘前用它校验本章（不通过即报错并给行号），`audit/book_quality.py` 用同一组检测器出报告，`audit/quality_defects.py` 是审计侧入口。生成器与检查器因此不再各自解释一遍「什么算缺陷」，新模板或新生成句必须先通过同一份契约。
其中三组小节各有自己的模块，装配只调用它们：`ingest/api_sections.py`（§3 关键 API 与坐标）、
`ingest/risk_sections.py`（§3.4 失败路径、§3.5 不变量、§3.6 调用路径）、`ingest/lead_sections.py`
（章首三形态与术语对照）。拆开的理由与门禁一致：这些小节全是「按清单拼表」，不读正文。

架构图由 `ingest/architecture.py` 与 `ingest/narrative_figures.py` 从章内包、单元与调用路径生成：多包画分层框与依赖箭头，单包画内部单元分组、章外依赖节点与入向调用方（`章外依赖`/`入向依赖` 分组不计入本章包数），另出关键调用路径图与核心类型协作图；所有行按显示列宽裁剪（CJK 记两列），含读图说明与 `<!-- 示意：… -->` 来源行（跨包/跨文件不渲染单一源码区间，按图源门禁约定写作示意而非虚假的 `源：` 区间）。`chapter_body` 把它们写进 `architecture-map`/`data-model`/`call-flow` 生成块，导语取 `architecture_intro`/`data_model_intro`/`flow_intro` 模板，图号按章 `1…N` 递增并带 `如图 X-Y 所示` 引用；生成块随 `--refresh-facts` 刷新。

全书面貌走同一条清单投影：`outline.py` 在 `outline.json` 里附 `overview`（非测试包的汇总/依赖与分层角色、全局排序的实质单元、跨包代表性生产调用路径、不变量/失败计数与主题示例，并标注单元/路径的归属章）；`ingest/overview_sections.py` 在首章生成 `全书架构总览` 小节，依次写入 `overview-packages` 模块责任表、`overview-architecture-map`/`overview-data-model`/`overview-call-flow` 三张全书级图示（按既有图号/示意图/围栏约定）与 `overview-highlights` 架构要点（核心包、核心类型、调用主线、风险主题）；跨章类型按归属章写「第 N 章」指路。单包、单章与空清单分别退化为内部单元分组+外部依赖框、首章单节与一句安全说明。

章节级设计叙事由 `ingest/design_sections.py`（配套 `design_fallbacks.py`、`design_rationale.py`、`design_comment_rationale.py`、`design_causal.py`、`design_lifecycle.py`、`design_bullets.py`、`design_evidence.py`）从同一章的证据上下文（前若干实质单元的摘要/API/坐标与源码摘录、代表性调用路径、依赖边与目标角色、不变量/失败行、包依赖角色；单元拆分章按所选单元文件收窄路径）生成三节：`经典设计与风险要点`（`architecture` 任务）、`关键流程与协作机制`（`flows` 任务）与 `经典设计与权衡`（`tradeoffs` 任务）。LLM 打开时各任务以语言包提示词起草（契约确认至少引用给定符号或 `file:line`，默认 `section` 300–1200 字、`architecture` 120–1200 字、`flows`/`tradeoffs` 400–1600 字，可由书 `[llm_tasks.tasks.*]` 覆盖），关闭或失败时用确定性综述/流程/权衡叙述、证据表、路径/依赖表、约束与风险要点及源码摘录；`chapter_body` 保留 `design-risks`、`flows-evidence`、`tradeoffs-evidence` 生成块，默认 `generation.max_walkthrough_units=6`、`generation.max_flow_paths=8`，模板提供 `flows_intro`/`tradeoffs_intro`。

新生成的一章自带编辑要素档要求的三样东西，否则新书一开始就低于教程档下限：章首「学习目标」
条目块（标签取语言包 `sections.goals`，一条一个包，包不够时用类型补到 3 条）、一条由
`lib/_excerpt.py` 按清单坐标取真实行的源码围栏（取不到就不放，不手抄）、以及术语表别名支撑的
`中文（English）` 对照。三者都只写清单里已有的事实，没有证据就不写。

起草契约的形态也在这里收口：`[llm_tasks]` 的任务可以声明 `single_paragraph = false`，`prose()`
据此保留 `- ` 起行（列表稿不许带标题与围栏），单段任务照旧压平——条目化的小结因此能落进手稿。

字体有三层来源，判定都在 `lib/fonts.py`，与具体书和源码仓库无关：内置缺省列表（`DEFAULT_SANS` / `DEFAULT_MONO`）→ 生成机的字体索引（fontconfig / 字体目录扫描）→ 可选配置 `[toolchain] font_stack_sans` / `font_stack_mono` 的覆盖（登记在 `lib/_defaults/config-schema.json`，读树级 `data/config/base.json` 或书的 `meta/config/base.json`；两份 `base.json` 当前都不带这两个键，未配置时使用内置缺省列表）。解析时先排**单面文件**的族，集合字体（`.ttc`）与未安装的族靠后。印刷再收紧一档：Chromium 只能嵌入 TrueType 轮廓，CFF/`.otf` 与集合字体在 PDF 里会变成 Type3（不可检索、不可子集），所以 `print_stack()` 只命名单面 TrueType 族，`html_shell` 用 `--font-print-sans` / `--font-print-mono` 在 `@media print` 里绑定；屏幕与 EPUB 用完整候选列表。

### 4.3 `manuscript/` 手稿维护层

- `cover.py`：统计行数、图数、源码引用数并从 `book.toml` 取版本与日期，是"统计数字唯一来源"；数字写入
  `books/<书标识>/tmp/build/cover-facts.json`，手稿封面只留 `{{book_lines}}` 这类占位符，由合并稿回填——构建不写手稿。封面
  「源代码信息」表的版本、源文件/行数、测试规模也由它从源清单与两棵树测量，但**只写进
  `books/<书标识>/tmp/build/cover-facts.json`**：手稿里是令牌，合并时回填，构建不改手稿。
- `glossary.py`、`index.py`、`terms.py`：术语表、索引与术语标注的生成与校验。
- `case_studies.py`：附录 A 的案例骨架，按 `books/<书标识>/meta/case-studies.toml` 展开。
- `snapshot.py`：把历史稿导入只读快照（见第 7 节）。

生成器只产出骨架与派生内容，正文语义由人负责。三处细节决定了这一层能反复运行：

- **统计只有一个来源**：封面数字由 `cover.py` 从手稿算——写进 `dist/` 的派生事实文件，不写回手稿，
  手稿的 `{{book_lines}}` / `{{book_figures}}` / `{{book_refs}}` 由合并稿回填；任何文档不得自己再统计一遍——
  两处统计必然漂移，读者会先发现矛盾再发现正文。
- **生成物可识别**：生成器写的段落带 `<!-- generated:… -->` 标记；`--refresh-facts` 只替换
  标记块，人能分清「机器写的」与「我写的」。
- **快照只读**：`snapshot.py` 导入的稿子不被构建读取，也不进任何门禁的扫描面（`excluded_dirs()`），
  只用于比对与取基线。

### 4.4 `render/` 交付层

| 步骤 | 输入 → 输出 | 设计要点 |
| --- | --- | --- |
| `merge.py` | 手稿 → `dist/<book>.md` | 顺序来自 `book.toml`；前件、后件按 glob 展开；投递稿里把练习类型 emoji 与圈号换成文字（`【理解】`、`(1)`），手稿不动——这两类字形没有可嵌入字体覆盖，落到浏览器的末位兜底就会写成 Type3 描边 |
| `to_html.py` | 合并稿 → `dist/<book>.html` | 单一 HTML：侧边栏目录 + 印刷目录 + 锚点；正文按章缓存。**段落边界取 `_mdutil.prose_paragraphs()`**：连续的非空正文行合成一个 `<p>`（两侧都不是宽字形、且前一行不以 `、，。：；！？）)」』】”’` 结尾时用空格连接），空行／标题／围栏／表格／列表／引述／图注／图片行断开——手稿是硬折行的，按行分段会在成书里多出一堆段落距 |
| `inline_md.py` | 一行正文 → 内联 HTML | 行内标记的唯一实现：图片与 `data:` 内联、链接、行内代码（转义）、强调；从 `to_html.py` 拆出以守住模块行数预算，片段缓存的指纹要带上它自己的文件 |
| `html_shell.py` | `to_html.py` 的样式表 | CSS 单列一份；搬动它不得改动产物一个字节（以构建哈希为验收） |
| `to_pdf.py` | HTML → PDF | 无头浏览器渲染；随后用 pypdf 写入大纲 |
| `pdf_split.py` | HTML → PDF | 按 H1 逐章渲染再合并（每章 1:1，不受整页 fit-to-scale 影响）；marker 注入、大纲条目与 gs 压缩的唯一入口 |
| `pdf_metrics.py` | PDF | 版式测量：正文字号、行距、每页行数/字符数（ 80 页抽样，不做全本提取）、比对与标定 |
| `verify_pdf.py` | PDF 交付校验 | 只读；判 A4/旋转/字体嵌入/密度/文本层，以及文字层里是否还留着构建用的标题标记（`MARKER`），并比 `books/<书标识>/baselines/pdf-fonts.json` 里按版别记下的字体集（`FONT_SWAP`）。字体集变了只提醒：是否允许 gs 重画页面取决于字体程序能否重建 `/ToUnicode`，所以提醒里直接给「打开开关跑一次、看 `TEXT_LAYER` 与修复映射条数」的动作；`--record-fonts` 记录当前字体集 |
| `pdf_size.py` | PDF | 唯一的体积步骤：pikepdf（qpdf 绑定，无需外部二进制）只重写结构（对象流 / xref 流 / 内容流再 deflate），不动字体程序与页面内容；「更小且页数不变」才替换，缺模块时报告而未改写（开关 `pdf_shrink`） |
| `pdf_marker_text.py` | PDF | 大纲与印刷目录链接写完后，把 `__hdr_N__`／`__CONTENT__` 从每页文字层里剥掉：按 `/ToUnicode` 解码文字串（解析器只有 `pdf_font_map.cmap_text` 一处），marker 的码点换成该字体的空格码（保字宽，后续字形不位移），无空格码则删除；无 `/ToUnicode` 的字体保持原样并计数。幂等，无 marker 的文件不改写 |
| `pdf_toc_links.py` | PDF | 按目录条目与大纲的**位置对应关系**补链接注释，不靠标题文本匹配；由 `to_pdf.py` 在同一个进程里调用，只写链接、不压缩（压缩归管线末尾的那一次） |
| `pdf_font_map.py` / `pdf_font_plan.py` / `pdf_font_program.py` / `pdf_font_merge.py` | 分卷 PDF + 合并后的 PDF | 采集期记下每份分卷每个码位画的是什么字形（轮廓摘要）、宽度与字符；合并期按「轮廓 + 宽度 + 字符」取并集、给每面焊一份程序（字形字节从分卷自己的程序里搬，不重新子集化），并改写每页内容流与 `/W`、`/CIDToGIDMap`、`/ToUnicode`。焊好的程序按「各分卷程序摘要 + 模板摘要」做键存在 `books/<书标识>/tmp/weld/`，命中即取回、失配则重焊写回（`BOOK_WELD_CACHE=0` 强制重焊）；缓存坏掉（不像 sfnt）按没命中处理。只在「页数不变 + 逐页文本逐字符相同 + 更小」时替换（判据 `adoption_problem()`），否则留原样并报告原因（开关 `pdf_font_merge`：`data/config/base.json` 与打包默认 `lib/_defaults/base.json` 都为 `true`，缺键时代码回退关）。逐页文本的「之前」取自分卷渲染时已读的那份页文本（合并只搬页面对象，读回同一串），「之后」只对改写稿抽一次——那是改写没动字符的证据。码位 0x20 只给 `/ToUnicode` 是空格的字符：面的字符集里没有空格时，阅读器把「空格码」回落成 `0x20` 并按自己的空格宽而非 `/W` 计宽该字形，逐字定位的文本就会在字后被补一个空格；其余字形跳过该码，程序里留 `.notdef` 占位 |
| `toc_pages.py` | HTML | 把印刷目录的页码写回 `#toc-page-nav`：按锚点精确替换，写盘前自检 `#content` 不变、标签成对，不满足即放弃 |
| `print_pdf.py` | HTML → 印刷版 PDF | 与标准版同一分章渲染器与同一页框，只额外注入 `print_profile`（章首横幅、点线目录）；渲染后用暂存 HTML 写回目录链接目标（分章拼接会让跨部分锚点只剩无目标矩形），无 playwright 时降级为警告；不带自己的边距/缩放 |
| `print_profile.py` | 印刷版专属样式 | 全部长度用 `em`、颜色取书目的主色；只影响 `@media print`，不改磁盘上供屏幕阅读的那份 HTML |
| `pdf_from_html.py` | 现成 HTML → PDF | 不重建 HTML 的旁路；独立工具，不进 `deliver` 组 |
| `verify_pdf.py` | PDF + HTML | 校验页数、A4、旋转、字体嵌入、体积、大纲与标题一一对应、目录链接落点、以及 `COLUMN`（每行 em 数在阅读区间内、栏宽 ≤ 可印宽度） |
| `to_epub.py` | 合并稿 → EPUB | pandoc 生成，元数据经 `--metadata-file` 传入；写完 EPUB 后调用 `epubcheck`（有 jar 或可执行文件时）把阅读侧读数写进 `dist/epubcheck.json`，缺工具只说一句不判红 |
| `epubcheck.py` | EPUB | 阅读侧校验的两半：`record()` 交付时跑工具并写 `dist/epubcheck.json`（消息总数、按严重度计数、前若干条），`judge()` 是 `deliver` 组的一步（跑在 EPUB 产出之后），只对 `error`/`fatal` 判红；`EPUBCHECK_JAR` 指向 jar（用 PATH 上的 `java` 跑），否则用 PATH 上的 `epubcheck`；读数不存在、或读数记录的 EPUB 指纹（`mtime`+`size`）与目录里那份不符即跳过——一次旧交付的读数不能算作本次交付的证据 |
| `archive.py` | 手稿 + `dist/` → `data/archive/<书>/<日期>/` | 只进不出、不入构建；保留窗口取 `base.json [archive] retention_days`（默认 45 天） |
| `verify_epub.py` | EPUB | 校验 mimetype 首条未压缩、容器与 OPF 可解析、清单与阅读顺序、导航可达、体积 |

#### 4.4.1 PDF 交付链：谁写、谁压、谁判

```text
  dist/<book>.html
        │ to_pdf：pdf_split 按 H1 切章 → 逐章 1:1 渲染 → 合并 → 写大纲（不压缩）
        ▼
  dist/<book>.pdf ──toc_pages──► HTML 印刷目录补页码（自检不过则放弃）
        │ （to_pdf 内）按 outline 位置补链接注释（一次全量重写）
        ▼
  dist/<book>.pdf ──文本层修复（有补丁即整档重写）──► 唯一的 gs 压缩（本书关闭）──► verify_pdf（只读）
  印刷版：print_profile 注入 + 同一分章渲染 + 结尾同样一次压缩
```

这条链上每个阶段自己打一行耗时（`lib/_stages`：`stage <名字> <秒数>s`）。子进程的 stdout 被
`make.py` 读回，加上步骤名前缀后按 `<命令>.<步骤>.<阶段>` 记进同一个性能窗口
（`deliver.to_pdf.weld`、`print.print_pdf.shared-forms`…），并且每条行都写进 `logs/bookwright.log`；
命令收尾再打一行逐步汇总（`_stages.stage_table`，一步一行）。子进程的 stdout 只属于当次终端，
事后分析一次交付只能读日志。一次 `to_pdf` 因此能分开看
渲染分卷、附件合并、字体焊接、大纲、目录链接、文本层与压缩各占多少：同一份 HTML 的
`to_pdf` 实测在 80s 到 187s 之间摆动，步骤中位数看不见尾部，只有阶段读数能指出是哪一段在抖。
阶段行是渲染器与运行器之间唯一的接口：格式写在 `lib/_stages`，两侧都不另写一份解析规则；
名字必须是单个不含空白的词，写错的那个阶段名由 `Timer.step` 当场抛错——`parse` 分不出阶段行与普通句子，只会把整行丢掉。

压缩只由**最后一个写入者**做：pypdf 的每次重写都会让已有压缩失效，提前压缩不产生收益。
但文本层修复一旦改写 CMap，它自己就是最后一个写入者：gs 按字形的 Unicode 重建
`/ToUnicode`，过一遍就把修复还原（实测 30 条映射全部回到错字，`TEXT_LAYER` 判红），
所以打过补丁的那一份不压缩（`pdf_split.compress_artifact`）。
更值得注意的是：干净的标准版（Chromium 自己的 CMap）过一遍 gs 也会出 `昀×838` 错位，
`/printer`、`/prepress`、`/default` 与加减 `-dSubsetFonts/-dCompressFonts` 全部一样——
破坏来自 gs 按字形重建 `/ToUnicode` 这个做法本身，不是某一档参数。因此本书把
`pdf_optimize` 设为 false，gs 不进交付路径，文本层就是 Chromium 的真值；体积代价（+6.7%）
作为新的待办进了问题台账，不把「压得小」当成必须满足的条件。
gs 的临时文件是同目录的隐藏名（`.＜pdf＞.gs.tmp`），中断不会在 `dist/` 留下半截 PDF。
体积另有一条不做任何重绘的路：`render/pdf_size.py` 用 pikepdf（qpdf）重写对象图与交叉引用流、只再 deflate 内容流，
字体程序原样搬运，所以与 `/ToUnicode` 无关；它同样只在「更小且页数不变」时替换交付文件。

#### 4.4.2 版式：一组推导出来的数

```text
  纸张宽 210mm（A4）− 2 × 最小边距 16mm = 可印宽 672px
        ÷ 阅读度量 45em ──► 正文字号 14px（向下取整，栏宽永不超出纸面）
        ▼
  栏宽 = 45em × 14px = 630px
  左右边距 = max(下限 16mm, (纸宽 − 栏宽)/2) = 21.66mm ──► 可印宽度 ≥ 栏宽
  COLUMN 判据：每行 em 在区间内、栏宽 ≤ 可印宽度（放不下则裁到可印宽度并报错）
  可读下限 `layout_body_min_ratio`：推导出的字号不低于「同一张纸按区间最长行能给出的字号」
  的这个比例；它抬升字号，但不得把栏宽推出纸面——两者冲突时纸面优先，冲突由度量诊断报告
  代码：ascii_max_cols × 等宽步距 × 字号 ≤ 可印宽度 → 印刷代码字号
        低于可读下限则改换行（layout_print_wrap），或按块自缩到与栏宽相等
        （layout_print_fit_blocks：超宽的那一块交给 @media print 的 --print-fit；
        清单按字形量，框线与 CJK 是一个 em，ASCII 是一个等宽步距；表还要额外交出
        每列的单元格左右内边距与边框——它们是固定像素、不随字号缩小，从
        render/html_shell.py 的 TABLE_CELL_* 常量读进算式）；缩到
        layout_print_code_min_px 就封底，仍超宽的那一块在构建日志里点名报出
```

没有一个是手填的：改字号、改字数、换纸张都只改一个入参，其余跟着走。`em` 是字体自己的单位，
所以同一组数字在另一套字体、另一个系统上仍然表示「每行这么多字」。

渲染链的确定性由两点保证：输入只有手稿与配置；渲染器不引入随机与时间戳。

```text
  合并稿 ──按 H1 切片──► 每章一片 ──哈希(内容 + 渲染器)──► books/<书标识>/cache/html-cache/
                                                  命中：直接拼接（字节不变）
                                                  未命中：渲染后写回
  --full 忽略缓存；缓存被删或损坏只影响速度
```

正文渲染按 H1 章节切片缓存（`render/html_cache.py`）：目录、锚点与章编号在切片前已定稿，
一片只依赖自己的 markdown 与渲染器源码，所以复用旧片不会改一个字节（缓存键就是内容哈希，
`--full` 可强制全量）。缓存落在 `books/<书标识>/cache/html-cache/`（已 gitignore），被删或损坏只是
重新渲染，不会影响产物。合并步不缓存——它只是纯拼接。

### 4.5 `audit/` 门禁层

**判据读什么，写在一处**：每条判手稿正文的门禁在模块顶部声明 `READS`（读的单位、认作标记的字符、
记录值基线、重记写入器），`audit/judgement_map.py` 把它汇成下表并进 `make.py check`；表由模块生成，
不会与代码漂移。改一稿之前先看这张表：按行读的门禁会被拆行影响，按段落读的不会，而认「：」为定义标记的
门禁会被「：→。」的改动整章拉低。

<!-- judgement-map:start -->
| 判据 | 读的单位 | 认作标记的字符 | 记录值基线 | 重记写入器 |
| --- | --- | --- | --- | --- |
| `audit/book_quality.py` | line / sentence | — | chapter-lines | --update-baseline |
| `audit/claims.py` | line | 。！？ | claims | --update-baseline |
| `audit/code_density.py` | chapter | — | code-density | --update-baseline |
| `audit/comprehension.py` | paragraph | ：是指指的是即 | comprehension | --update-baseline |
| `audit/content_contract.py` | paragraph | 图 X-Y | figure-refs / figure-citations | （无写入器） |
| `audit/prose_quality.py` | paragraph / line | 。！？ | prose_chapters | --update-baseline |
| `audit/readability.py` | line | — | readability_box / box-alignment | --update-baseline |
| `audit/style_rules.py` | line / list item | 。，； | style-rules | --update-baseline |
<!-- judgement-map:end -->

门禁按"判什么"分组，全部只读；每条的判据与级别由编排层统一登记。

**分组即责任边界**：`toolchain` 类判这套通用工具链自己（架构、契约、配置、版本、文档、台账），
工具链 CI 只跑这一类；`content` 类判某一本书的手稿与产物（图号与图源、图注、术语、可读性、
论断、图内容保真），由这本书自己的入口跑——`scripts/check-book.sh` 与 `book-<id>-content.yml`。
两者只在本地一次跑全集的 `make.py check` 里交汇，CI 永不混跑：往工具链 CI 加一条内容判定，
等于让工具链对某一本书的正文负责，正是本仓库的通用性约束要排除的绑定。

| 组 | 门禁 | 判据要点 |
| --- | --- | --- |
| 结构 | `structure.py` | 章节齐全、标题层级连续、图号唯一、围栏配对、合并稿行数一致、TOC 与标题一一对应 |
| 体量 | `content_volume.py`、`balance.py` | 逐章字节/行数下限、手稿总量、交付页数与体积下限；章间体量分布 |
| 引用 | `links.py`、`crossrefs.py`、`figures.py`、`index_xrefs.py` | 相对链接与锚点可解析、章间互引真实存在、图号引用可解析、索引条目指向真实章节 |
| 事实 | `source_refs.py`、`content_depth.py`、`code_density.py` | 源码坐标可解析（扫描面含章节与附录）、代码摘录与源码一致（摘录头可写行号区间或方法名，方法头按方法体逐段比对）、每章的符号/坐标密度不低于记录值且代码块占比不超上限、前向引用需点名主责章节 |
| 形态 | `captions.py`、`figure_clusters.py`、`diagrams.py`、`style_rules.py`、`style.py`、`exercises.py`、`smart.py`、`readability.py`、`style_schema.py` | 图注结构、图注与图体是否同说一张图、图簇桥接、ASCII 图宽度与行尾、术语与排版规则、章末练习结构、图表覆盖密度、可读性、配置结构 |
| 工程 | `check_architecture.py`、`config_schema.py`、`script_contract.py`、`file_length.py`、`traces.py`、`doc_drift.py`、`version_consistency.py`、`llm_policy.py`、`portability.py`、`typecheck.py`、`test_redundancy.py`、`perf_baseline.py`、`gate_trace.py`、`order_dependence.py` | 依赖方向、入口契约、文件长度预算与超长函数棘轮、过程痕迹、文档与仓库一致、三版本一致、LLM 边界、跨平台、类型、测试质量、性能基线、门禁登记、顺序依赖（慢档） |
| 产物 | `pdf_part_scale.py` | 每一章的分片在交付 PDF 里被印到多小：读数从产物自己的页面变换量出（不是渲染前的预测），低于 `[toolchain] pdf_part_scale_min` 且不在逐文件基线里即失败；状态文件与当前 PDF 的 `size`/`mtime` 不符时整条不判并说明 |
| 读者 | `comprehension.py` | 读者侧代理指标（首句结论/摘录解释/图示引用/术语首现/段落单一主题/前置知识），只报数 |
| 比对 | `compare.py` | 两个状态的手稿与产物全维度比对（度量，不判定）；两侧都由 `lib/metrics.py` 测量，与内容报告同一批维度 |
| 起草 | `core/draft_paragraph.py` | 按读者侧读数挑章，把事实交给模型，回稿过契约后写成提案（不写手稿） |
| 落稿 | `core/apply_proposal.py` | LLM 起草的提案经三道闸（契约、事实位、读者侧复测）后才写手稿；替换粒度是**一段**，不整节 |
| 评审 | `core/review_paragraph.py` | 只读：把一节正文与该章读者侧读数交给模型；提示语要求只报语义 findings（论证跳跃、无据断言、例子不达意、术语裸奔、衔接断裂），取舍只看引用——逐字在正文里就保留，引用不到即丢弃；结论写 `books/<书标识>/tmp/llm/review/`，不碰手稿与判据 |
| 多轮评审 | `core/review_rounds.py` | 只读：按 technical/structure/reader 三个视角对章节与各轮调用模型，提示词取语言包 `review_technical`/`review_structure`/`review`；每条 finding 须逐字引用正文，按 `(file/chapter/section/quote/reason)` 跨视角与各轮去重，结论写 `state/review-report.json`，不碰手稿与基线 |
| 覆盖矩阵 | `audit/source_coverage.py` | 只读：从 `state/source-inventory.json`、章节映射（`book.toml` 或 `state/outline.json`）与手稿构建公开包、实质单元与关键 API 的确定性矩阵，逐项报章节映射与正文证据（选择器/名称/API/坐标）；`--report-only` 只报不判，无源码清单时写明 `no-inventory` 退出 0 |
| 评分 | `audit/book_score.py` | 只读：汇总覆盖矩阵、跨章引用、空壳图、测试污染与章节深度为确定性 0–100 分，输出 JSON/文本；无清单/无手稿时降级，不改退出码 |
| 合并 | `core/review_merge.py` | 只读：把评审 findings 与按行定位的判据（`claims.py`、`content_depth.py`）并排，两边都点名的节是交集（必修），只有一边的是差集（只作建议）；判据以子进程 `--json` 接入，`core` 不 import `audit` |
| 复核 | `review_packet.py`、`scorecard.py`、`prose_quality.py`、`failure_extract.py` | 只输出失败集合与上下文；`--chapter` 输出白名单输入的自包含单章评审包（目标章/术语表/被引用章节/书级目录/坐标源码）；六维评分与文风度量作为整改视图；失败日志收敛 |
| 评估 | `core/book_benchmark.py`、`core/book_eval.py` | `book_benchmark` 按指定书或脚手架生成书串联门禁、评分、覆盖与 LLM 用量报告；`book_eval` 读固定语料清单，对每个条目同配置运行两次并对规范化投影严格比对，校验语言黄金夹具与 LLM 用量零变化，报告与 diff 落 `data/tmp/eval/`；两者只读报告、不进 `make.py check` |

`audit/style.py` 保持单文件：13 个检测器共用一份 `chapter_stats` 与 `warn()`；拆开要把状态对象
穿透每个调用点，风险大于收益。它不返回判据，所以 `audit/structure.py` 的 Style Check 只判一件事：
**它跑完了没有**——拿不到收尾行 `=== Detailed warnings: N WARN + M INFO ===` 或退出码非零，就记
`did not run`，不记通过（跑完时那个数字是报告，不是判据）。

图注与图号的形状只定义一次：`lib/_mdutil.py` 的 `FIGURE_*` 形状与
`figure_caption()` 助手，七个 audit 模块与 `manuscript/cover.py` 只引用不重写；`SYMBOL_RE`（`Class.method(`）、`CLASS_RE`（反引号类名）与 `CJK_RE`（中文范围）同样只有 `_mdutil` 一份，`claims`/`evidence`/`source_refs`/`check_architecture`/`lib/metrics` 都读它；章节范围由
`book.toml [chapters.coverage]` 推导。「这一行是代码还是正文」同样只定义一次：
`fence_mask()` 给出逐行掩码，需要逐行扫描的门禁取掩码，只保留自己的散文逻辑。

**报表上的「图」各数哪一类**也只有一个读数：`lib/figurenumbers.caption_kind()` 把图注分成
章内 1…N 序列、字母变体（`图 6-72b` 插在已有号码之后）与附录的字母序列（`图 A-3`）三类。
`figures.py` 数全书图注、把三类分开打印；`content_contract` 判的是其中**章内序列**那类（图号 1…N、
图注与图源、引用），所以两个数本来就不该相等。差别必须有名字——两个数都绿时，读者要知道哪个是
本在用的口径；现在 `figures.py` 的总数后面跟着三类分解，`content_contract` 的首行点名自己数的是哪一类，
两边因此对得上：总数 = 序列数 + 字母变体 + 附录，这条等式由
`test_audit_content_contract` 的 `FigureCountParityTest` 钉住。

「哪一份是印刷版」与「一张图注有没有自己的图」也各只有一个出处：
`lib/_artifacts.py` 的 `artifact_kind()` 是唯一写 `-print` 后缀的地方，产物列表、批次对比、形状基线都向它取结论；
`lib/figurequality.py` 承担图的判据（状态机、块长阈值、印刷可读性、两形态可切换），
`manuscript/diagram_assets.py` 只保留 CLI 与调度——用 `--gate` 一次跑完，归 content 类别，
工具链 CI 不读这本书的手稿。

图注与它旁边那张图有两处判据，一处相对、一处绝对。相对的那处是 `lib/write_checks` 的
`topic_drifts`（邻图证据为否、且本图体或所在小节标题至少一方为否），问的是「这条图注是不是写给
了隔壁那张图」，所以要先有一张更贴合的邻图它才开口。绝对的那处是 `audit/captions.py` 的
`body_violations`，只问一件事：图注与图体有没有一个共同的实词。图体的词取围栏里读者看得到的
标签行、图自己的 `示意：` 行、以及从围栏画出来的 SVG 里的 `<text>`；`源：`、`省略：` 与围栏 id
不算——那是出处，图注只跟出处对得上，正是图注没跟图一起搬的那种错位。它不判图注措辞是否准确，
不判图体画得对不对，也不要求图注的每个词都出现在图里：本书图注写主题、图体标标识符，「半数实词
命中」会把 351/507 张正确的图判红，「每个标识符都要命中」会把 40 张判红，取交集非空才是这本书的
规矩。

**文件长度的保留理由**（越 700 行提醒线但不再拆的五个，其余按台账拆分）：
`lib/_config.py` 是配置的唯一入口——书的标识、路径、阈值、语言包都从这一处解析，拆开会让“配置从哪来”出现第二个答案；
`audit/doc_drift.py` 是一张规则表加一个比对循环，行数来自条目数量而不是逻辑分支，拆表反而把同一规则分到两处；
`render/verify_pdf.py` 的每一项校验都要读同一份 PDF 与同一份 HTML，拆文件会把这两次昂贵的读取复制成多次；`render/to_html.py` 是单趟 markdown 走查，块、表格、图与内联代码共用一个游标与一段状态；`manuscript/diagram_assets.py` 里围栏定位、两种形态的写法与批处理编排围着同一个 `item` 转，拆开就要把定位结论再过一次手；拆分方向登记在台账的「文件膨胀」表里。

**基线机制**：可枚举的存量问题允许登记（`books/<书标识>/baselines/*.json`），登记项不判失败，
但同类别的新问题必须失败；登记项消失时报告 `stale`，提示收缩。基线键按内容而非
行号生成，插入小节不会把旧账重算成新账。图注基线的键进一步换成图注自己的身份
（`audit/captions.py` 的 `caption_identity`：标题去空白后取摘要，同名图注按读序加序号，再加违规类型）：
图号是位置，一章的图重排一次，旧键就落到另一条没人评审过的图注上，已接受的旧账跟着位置跑到别人身上。

```text
  输入（只读）                     判定                       输出
  手稿 / state/*.json ──┐
  源码树（核坐标时）  ──┼─► 门禁（纯函数）─┬─► 退出码 0/1 ─► 编排层
  baselines/*.json   ──┘                 └─► 报告（人读 + --json）
                                          └─► 基线差集：存量 pass、新增 fail
```

三个约定让门禁可以独立运行、也可以被编排：

- **纯函数形状**：读文件、算、返回退出码；除自身基线外不写任何东西（`check_architecture`
  扫描写操作调用守着这条）。
- **失败可定位**：输出必须给出文件与行号，或给出可执行待办；`--json` 给机器消费。
- **基线只记「已评审存量」**：键按内容生成，插入小节不会把旧账重算成新账；新问题一律失败。

**判定与生成分离**：门禁不做语义判断；语义判断交给人与模型，模型产出的修改必须再过
门禁。`audit/llm_policy.py` 用导入关系在结构上锁定这条边界。

### 4.6 编排层

`make.py` 是唯一入口，持有步骤表：

```text
STEPS  = [(名称, 脚本, 额外参数, 分组)]       # 分组 ∈ build | verify | deliver | print | report
GROUPS = {build, verify, deliver, print, check, test, cover, report}
```

- `check` = `verify` 全集；`build` 只产物化。`deliver` 与 `print` 两组有哪些成员、以什么次序跑，
  成员见 `GROUPS`、次序见 `STEPS`（都在 `make.py` 里；`build`／`deliver`／`print` 的成员是手写的元组，
  只加进 `STEPS` 的步骤跑不到；`verify` 的成员由 `STEPS` 的分组派生），本节不复述。
  两个归档步骤共用 `manuscript/archive.py`，把当天的手稿与产物存进 `data/archive/<书>/<日期>/`。
- 命令行支持 `--only`、`--skip`、`--keep-going`、`--timings`；每一步结束都打印 `ok 名称（耗时s）`——调用方（TUI、CI、人）靠这一行知道步骤结束了，`--timings` 只是再加一行总计；失败时打印该步骤输出的末 30 行。
- 入口先校验解释器：不是项目虚拟环境即拒绝执行（`BOOK_ALLOW_SYSTEM_PYTHON=1` 可临时放行，交付流程不使用）。

`check_runner.py` 负责"什么时候跑什么"：

lint 的规则集只在书的 `pyproject.toml` 声明（`line-length`、`select`、`external`），编排器显式传
`--config`：ruff 默认从工作目录找配置，而编排器在仓库根执行，不传就会静默回退到 ruff 的默认规则，
让判据随安装的版本漂。

档位清单与每档的步骤集合同样只有一处：`check_runner.py` 的 `MODES` 表，`ALIASES` 表给它区别名
（`fast`/`full`/`release` 是 `p0`/`p1`/`p2`，`d`/`m`/`cfg`/`c`/`t` 是各域档，`q` 是并集档 `quick`），本节不复述步骤清单。形状是两类：
五个按改动域取范围的模式（`docs`、`manuscript`、`config`、`code`、`tests`）与一个并集档 `quick`，
让本地只付这份 diff 能弄坏的那部分；三个交付档按提交、合并、发布排开，后一档涵盖前一档的步骤——
`p0` 的 `fast-gates` 不单列进 `p1`，它那批快档门禁在 `p1` 的 `gates` 里。

```text
  改动文件 ──path_scopes──► 域（docs、manuscript、config、code、tests）──► 门禁 + 同名测试
                              │
                   --mode ────┴──► 步骤序列（p0 提交档 / p1 合并档 / p2 再加慢档与交付）
  分档只改「跑多少」，不改「怎么算过」
```

领域与门禁的映射塌在一张表里：`path_scopes()` 给出「路径片段 → 域 → 门禁」，分类器与
门禁选择从同一份数据派生（两张表会在目录搬迁时失配），路径片段由配置推导，不用字面量。
档位只改现在跑哪些步骤，不改每一步的判据；`p0`／`p1` 也不像域档那样被改动集收窄，跑什么只由 `MODES` 决定。

### 4.7 渠道层

渠道层只呈现与转发：选书规则、`.active` 记忆与书目解析统一由 `core.book_choice` 提供，TUI/CLI/Web 的差异只在交互形态（选书屏/列表提示/页面书单），不各自实现选择逻辑；任何渠道都不得写另一本书的配置或状态。

```text
  +-------+     +-------+     +-------+        +---------------------+
  |  CLI  |     |  TUI  |     |  Web  |        |  core.book_choice   |
  +---+---+     +---+---+     +---+---+        | list / resolve /    |
      |  列表提示    | 选书屏      | 页面书单      | remember(.active)   |
      +-------------+-------------+----------> +----------+----------+
                                                          | 选定书根
                                                          v
                                                  core.actions --> 本书状态与产物
```


三个渠道共用 `core/actions.py`（动作执行）、`core/menu.py`（菜单模型与回报）、
`core/settings.py`（可改配置与校验）、`core/template_sync.py`（`sync-templates` 补齐默认项）与 `core/rebuild_book.py`（`rebuild-book` 重建当前书；CLI 需 `--force`，TUI/Web 先确认再转发 `force`）。参数也只在一处定义：会改写手稿的 `analyze` 类动作
接受 `refresh` / `force`，CLI 用 `--refresh-facts` / `--force`，TUI 用配置屏的
「刷新事实块」项，Web 用 `{"action":"analyze","refresh":true}`，三者都落到
`actions.run()` 的同一分支。终端交互的细节契约（键位、反馈、确认、光标）
是本章的子设计，单独成文以便频繁修订。渠道内禁止：导入下层业务层、驱动编排层、
出现子进程或写文件调用、持有业务规则。由此 CLI、TUI、Web 的状态与结果天然一致。

## 5. 架构约束

每条约束给出动机与强制方式；"强制"一栏写的是会让违规变红的机制。

| 编号 | 约束 | 动机 | 强制方式 |
| --- | --- | --- | --- |
| C-01 | 依赖只能沿矩阵方向；同层不互相导入 | 分层的唯一价值是替换与测试隔离 | `check_architecture` 的矩阵检查 |
| C-02 | 门禁只读，仅可写自身基线 | 判定与修改混在一起时，事故无法定位 | `check_architecture` 的写操作检查 |
| C-03 | 程序不得内联仓库路径与阈值 | 路径与策略是可配置项，写死即失去可移植性 | `check_architecture` 的字面量检查 + 配置读取审计 |
| C-04 | 每个 CLI 入口必须是编排步骤或显式声明为独立工具 | 脚本写了没人调用等于没写 | `check_architecture::check_wiring` |
| C-05 | 编排分组必须引用真实步骤，且校验排在生产者之后 | 顺序错则门禁验证的是旧产物 | `test_toolchain_contract` 的顺序契约 |
| C-06 | 只有项目虚拟环境可执行交付 | 依赖漂移会让同一命令在不同机器上产生不同结果 | `make.enforce_venv`（入口拒绝） |
| C-07 | 依据预算限制源文件与文档长度 | 单文件过长即失去可审阅性 | `file_length` |
| C-08 | 代码不得派生自被分析源码树的名字：`{name}_xxx`／`{name}Xxx` 这类标识符即违规（名字由 `[sources]` 的根目录推导） | 一个标识符带上一棵树的名字，工具链就只对那棵树成立；词表只能列举已知写法，派生名列不完 | `check_architecture` 的 `derived_identifier_problems`（裸名不算：`H2_RE` 也是标题级别的写法） |
| C-09 | 报告类脚本支持 `--json`，退出码语义固定 | 机器消费与人工阅读都需要稳定契约 | `script_contract`、`check_architecture` |
| C-10 | 文档、注释、脚本、钩子、配置备注不得叙述项目过程 | 过程记录会陈旧并与事实冲突 | `traces`（docs/code 两个范围；判过程标签与过程叙事：尝试与草稿、带历史标记的回退、改了前后成对的读数、台账证据栏里的连接词承接；单次读数与行为分支式的回退不判） |
| C-11 | 文档引用的路径、脚本、版本必须与仓库一致 | 文档漂移比缺文档更有害 | `doc_drift`、`version_consistency` |
| C-12 | 编排层每个判定步骤（`verify` 组）都要在质量清单登记；清单点名的脚本必须在编排层接线 | 未登记的判据等于不存在；build/deliver/report 组是流水线位置，不占质量表 | `gate_trace` |
| C-13 | 注释与 docstring 不得点出被分析源码树的文件名（后缀取自 `[sources]`，只算书声明的语种） | 一句话只对一棵树成立，换一本书就是错的；注释既不进标识符检查也不进词表检查 | `check_architecture` 的 `source_file_problems`（`ingest/languages/` 的适配器除外；仓库自己持有的同名文件不算） |
| C-14 | 模块名不得遮蔽标准库；入口不得以下划线开头 | 导入解析与调用可预期 | `check_architecture` 的命名检查 |

## 6. 关键设计决策

| 编号 | 决策 | 取舍 |
| --- | --- | --- |
| D-01 | 判定用脚本，生成用模型 | 脚本可复现、零成本；模型只做语义与措辞。门禁层禁止导入 LLM 客户端 |
| D-02 | 基线而非静音 | 静音会让问题永久消失；基线让存量可见、新增必红、修复可收缩 |
| D-03 | 单一入口 + 步骤表 | 20 多个脚本的调用顺序不该靠记忆；步骤表让顺序与分组成为数据 |
| D-04 | 手稿是唯一可编辑源，产物可再生 | 产物入版本库只会制造冲突；所有派生物都能重建 |
| D-05 | 历史稿以只读快照存在 | 比对需求真实存在，但历史稿不该进入构建或被门禁扫描 |
| D-06 | 分档只优化等待，不改变标准 | 档位只改跑哪些步骤，不改每一步的判据；交付档跑什么以 `MODES` 为准，不因改动集收窄 |
| D-07 | 版式由一个阅读度量（每行 `em`）推导，屏幕与纸面同一规则 | 手填栏宽会让「屏幕宽、纸面溢出」同时成立；`em` 与字体、系统无关，换书只换一个入参 |
| D-08 | 印刷版与标准版共用同一渲染器，差异只在 `print_profile` | 两套渲染路径会长出两套页框；差异收进一个只作用于 `@media print` 的样式模块，印刷版不再自带边距与缩放 |
| D-09 | 压缩只由最后一个写入者做一次 | 每次重写 PDF 都会让已有压缩失效；顺序写进 `deliver` 步骤表，压缩挂在链尾 |
| D-10 | 耗时判据读评审基线，读数进滚动窗口 | 只增不减的日志既读不动也会被清理移动判据；基线要有人署名，窗口只做样本 |

## 7. 状态与持久化

| 位置 | 内容 | 生命周期 |
| --- | --- | --- |
| `books/<书标识>/state/source-inventory.json` | 被分析源码的快照事实（文件、包、规模） | 每次 ingest 重建 |
| `books/<书标识>/state/outline.json` | 章节与主题的派生大纲 | 每次 ingest 重建 |
| `books/<书标识>/state/review-report.json` | 多轮审稿的确定性报告（三视角按章与各轮，逐字引用过滤后去重） | `core/review_rounds.py` 每次运行写入，不写手稿或基线 |
| `books/<书标识>/baselines/*.json` | 已评审问题清单：`accepted` 数组、生成方式、备注 | 只在评审后重设，收缩优先 |
| `books/<书标识>/baselines/content-volume.json` | 逐章字节/行数、手稿总量、交付页数与体积；`reviewed` 记评审人 / 提交 / 时间 / 理由，`source.snapshot` 记它取自哪份历史快照，`accepted_shrinks` 记每次经批准的收缩 | 定稿评审后重设；要求稿子已提交、有人具名、不降低下限 |
| `data/snapshots/<书 slug>/<日期>-<标签>/` | `manifest.json`（身份段：书/源树/工具/语种 + 逐文件字节/行数/哈希 + `companions` 与 `batch`）+ 只读正文；`batch` 记手稿摘要与合并稿摘要，两半靠它证明出自同一次构建，`verify` 会重算并拒绝指向另一批的伙伴；体积事实直接从它读，不再另存账本 | 只读；`snapshot.py verify` 校验（含 `companions` 的双向记录），`diff` 跨书默认拒绝 |
| `logs/check-<档位>-<YYYY-MM-DD>.{log,jsonl}` | 当天的运行日记（每次追加一段带表头的输出）与同名摘要行（`git{commit,dirty}`、每步 `argv`、pytest 计数、`log_offset/log_len`） | 按 `logging.retention_days` 整日清理 |
| `books/<书标识>/baselines/perf.json` | 评审过的耗时下限：逐步与总计中位数 + `reviewed{by,at,commit,reason,runs}`；`logs/perf-history.jsonl` 只做滚动窗口（`style.json [quality].perf_history_runs`，默认 200） | `perf_baseline.py --update-baseline` 固化 |
| `books/<书标识>/state/pdf-part-scale.json` | 逐版 PDF 里每个 chapter part 被印到多小：`name`/`scale`/`percent`/`pages`/`measured_from`（量自页面变换，不是 DOM 探针的预判），外加该 PDF 的 `size`/`mtime_ns` 指纹。`render/pdf_split.record_part_scales()` 每渲染一版写一条，`lib/_stages.scale_lines()` 拿它在产物块印「缩放：…」一行，`audit/pdf_part_scale.py` 拿它判下界——渲染器与 `lib` 都不能互相 import | 同一版每次渲染重写自己那一条（`lib/_stages.restamp_part_scales()` 在最后一个写入者处重打指纹）；常驻可再生，删掉只丢下一次判据的输入 |
| `books/<书标识>/state/pdf-font-merge.json` | 字体焊接的判决：逐版 PDF 的「是否生效 / 原因 / 用到的 Type3 码位」，外加该 PDF 的 `size`/`mtime_ns` 指纹。`render/pdf_font_merge.record()` 每跑一遍（开关关闭时也一样）写进 `_config.state_path()`，`lib/_stages.weld_lines()` 读它在产物块里打印「焊接：…」一行——焊接跑在渲染步骤里，而产物块在 `lib`，`lib` 又不 import 渲染器，所以判决只能以文件跨层，不做第二次判断。它是证据不是交付物，所以不进 `dist/` | 同一版 PDF 每次交付重写自己那一条，旧条目留着（读取时按产物名取）；常驻可再生，删掉只丢那一行解释 |

```text
  可随时重建 ──► books/<书标识>/state/*、books/<书标识>/cache/*、dist/*、logs/*、test-reports/*
  需评审重设 ──► books/<书标识>/baselines/*（reviewed{by,at,commit}）
  不可再生 ───► books/<书标识>/manuscript/*、data/snapshots/*（只读）、book.toml
```

这条分界的用处只有一个：删 `dist/` 与 `books/<书标识>/cache/` 永远是安全的；动 `books/<书标识>/baselines/` 必须有人署名。

信封里的 `gate` 是这道基线属于哪道门禁。一道门禁有两个读数时写 `gate.reading`：
`readability.warnings`（框闭合告警）与 `readability.edge_alignment`（墙列）是两个文件，
`content_contract.figure_refs` 与 `content_contract.figure_citations` 也是；`(gate, reading)` 在
目录里唯一，由 `manuscript/baselines.py --check` 断言。同一个量被两个文件记录且方向不同
（交付页数与字节：`content-volume` 判下限、`stability` 判容差带）时不合并——下限只该单向、
容差带只该对称——`--check` 只把它列出来，不判红。文件名与门禁名不同的几个走
`base.json [baselines]` 那张旧文件名回退表，表里没有的门禁回落 `<门禁名>.json`。

体积基线的严格度由 `base.json [toolchain] content_profile` 决定：`baseline` 严格、
`rewrite` 严格但允许评审后重设、`cold-start` 仅提示（尚无存量可保护）。

`stability.json` 的 `chars`／`cjk` 是逐字符读数：HTML／EPUB 对渲染后的全文本计数，围栏里的图与
代码块也算在内，所以一批图落地就会推动这两项——体积确实变大了，不是量错；要判「正文是否变长」，
另看 `lib/metrics.py` 的 `markdown()` 给出的 `prose_chars`（只含围栏外的正文行），不改这两项的定义。

## 8. 扩展点

| 目标 | 做法 |
| --- | --- |
| 新增门禁 | 在 `audit/` 写脚本（docstring、`main(argv)`、`--json`）→ 进 `STEPS` 的 `verify` 组 → 在质量清单登记一行 |
| 新增章节 | 写手稿文件 → 加入 `book.toml [chapters] files` → 补包归属 → 章末必备段落按书声明补齐 |
| 新增输出格式 | 在 `render/` 写生成器 + 独立校验器 → 进 `deliver` 组，校验排在生成之后 |
| 新增语言 | 提供 `ingest/languages/<语言>.py` 适配器与 `data/language/<语种>.json` 资源 |
| 新建一本同类书 | `core/scaffold.py` 生成目录骨架与配置，再把内容写进 `books/<书标识>/manuscript/` |
| 接收历史稿 | `manuscript/snapshot.py import` 导入只读快照（源可以是 zip，也可以是 `data/archive/` 下的日期目录，无需重新打包），再生成其体积基线 |

## 9. 失败模式与诊断

| 现象 | 设计上的定位路径 |
| --- | --- |
| 门禁失败 | 输出给出文件与行号，或给出可执行待办；完整输出落 `logs/` |
| 交付失败 | 编排层打印失败步骤的输出末 30 行；报告文件包含每步退出码与耗时 |
| 任何工具层失败 | 一律抛 `lib/_errors.ToolError`（消息 + 退出码），由入口的 `_errors.run()` 打印并返回；判据是「仓库内不再有『先打印再 `sys.exit(1)`』的失败路径」 |
| 版本不一致 | `version_consistency` 列出工具、源码、文档三处版本与不一致项 |
| 依赖漂移 | `make.py doctor` 报告解释器、pin 漂移与可选工具可用性 |
| 测试顺序依赖 | `order_dependence.py` 以正序/逆序两轮比对，`--bisect` 收缩到最小污染前缀 |
| 内容疑似缩水 | `content_volume` 直接指出文件与下限差额，并提示是否需要重设基线 |

## 9.x 分支与版本

- `dev`：开发分支，日常提交在此；工具版本为 `X.Y-dev`。
- `master`：只接收发布合并——`dev` → `master`，版本去掉 `-dev`，打标签；发布流程的机械步骤见
  `core/docs_archive.py`（迁出台账与已完成的迭代设计）。
- 版本唯一定义处是 `lib/_version.py` 的 `TOOL_VERSION`；`versions()` 的另外两项（被分析源码、
  书籍）分别来自 `book.toml [sources]` 与 `[book]`。

**三个版本是三件事，不能互相顶替**：

| 版本 | 事实位 | 谁读它 | 它决定什么 |
| --- | --- | --- | --- |
| 工具链 | `lib/_version.py` 的 `TOOL_VERSION` | 发布、清单名、标签、管理文档头（变更日志的当前段写正在开发的下一版，发布时按它的号迁出） | 工具链发的是第几版 |
| 书籍 | `books/<书标识>/meta/book.toml` | 合并稿清单、封面、归档目录名 | 这本书是第几版 |
| 源码 | ingest 读源码树 | 清单注释、坐标可信度提示 | 分析的是哪一版上游 |

发布流程只认第一项：清单 `data/releases/release-<TOOL_VERSION>.json`（入库）、标签 `v<TOOL_VERSION>`，标题与记录名
都不随书变；书与源码的版本写进清单的 `context`，只作上下文——换了书、换了源码树，工具链的
第 0.4 版仍然叫 0.4。这条与 §2.4 是同一件事的两面：通用工具链不能借书的名字给自己命名，
正如它不能把书的内容写进代码。

## 10. 非目标

- 不做通用静态站点生成器：渲染只服务本书的结构与排版。
- 不追求门禁的语义智能：无法枚举的判断留给人和模型，不写进门禁。
- 不提供多书合一的构建：快照只用于比对，不参与合并。
- 不替代版本控制：基线只记录"已评审的问题"，不记录历史正文。
