# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **新书规划四项补齐（plan-106～109）**：重规划前备份旧 `book.toml`；`chapter_plan --dry-run` 与 `plan-chapters` 入口提供只预览不写入，Web 重规划前弹确认；单包/主导包拆分按调用路径与同文件聚类、多包按 `depends_on` 聚类后均衡打包；全部单元（含函数/常量）参与聚类，小单元跟随所属文件不单独成章。复审加固：备份失败仅告警仍写入；聚类分量超过章数上限时按同文件拆分且不塌缩为单章；调用路径解析兼容真实 `entry_rel`/`sink_rel` 行；`plan-chapters` 计入 LLM 动作；同步打包默认配置与语言包（工具链预算、基线文件名、中文标签/图号/断言词表），新书脚手架直接继承最新默认值。

- **TUI 源码→手稿菜单文案简化**：`1/L` LLM 增强（新书规划生成；旧书确认重写）、`2/R` 更新书稿（事实块 + 补缺章，正文不动）、`3/P` 重规划章节（LLM 重写映射与骨架，先备份）；`3/P` 与 `1/L` 同样带琥珀色 `LLM` 徽标。

- **多章规划与单包拆分（plan-105 补全）**：`chapter_plan` 支持单包或占比过半的大包按类单元拆成最多 4 章（`包@单元` 选择器），小包保持整包一章；`outline` 过滤所选类的 `key_classes`/行数并判定全包与选择器重叠冲突，`content_depth`/`figureblocks`/`chapter_body` 兼容选择器；新增 `replan-chapters` 动作（digest → chapter_plan --llm → outline → chapters --llm --force → cover → volume），TUI 源屏第 3 行（`p`，需确认）与 Web 按钮、CLI 动作均可对已有书重规划并备份旧章节。

- **新书多章规划（plan-105）**：新增 `ingest/chapter_plan.py`，首次分析在 digest 后按源码清单规划非测试包分章；启用 LLM 时用 `plan` 提示词生成章节标题/简介/包归属并校验唯一归属，失败回退确定性分组；重写 `book.toml [chapters*]` 并清理旧占位章节，随后由既有 outline/chapters 生成多章手稿。

- **小节级 LLM 源码精读与用量审计（plan-104）**：章节深读要点下新增每类源码精读段，按类取源码节选、符号与坐标交给 LLM 起草，`[llm_tasks.tasks.section]` 约束 60–900 字且必须引用给定符号/坐标；修正父进程读不到子进程 LLM 用量的审计缺陷（改为读 `llm-usage.jsonl` 增量），不再误报“本轮没有生成或重写章节”。

- **源码 → 手稿菜单合并为两档**：移除「重算表格」与「补齐章节」的区分，保留 `1` LLM 增强（默认，首次生成占位书直接走生成+润色、不弹覆盖确认）与 `2` 确定性更新（事实块与补缺章，正文不动）；占位书首次分析无论哪一档都按首建骨架处理，避免 LLM 模式误判“无新章”而空跑。

- **启动自清理遗留书级 CI 与失效选书记录（rf-406）**：CLI/TUI/Web 启动时调用 `book_choice.cleanup_stale()`，删除没有对应书目录的 `.github/workflows/book-*-content.yml`；`books/.active` 指向已删目录时，单书容器改指向唯一书、多书或空库时移除标记；清理结果写入启动日志并在界面提示（CLI stderr、TUI 状态行、Web 页首）。

- **新建书模板、风格与配置隔离（rf-405）**：脚手架补齐 H2 验证过的 `[sections]`、`[editing.profile]/[editing.elements]`、`[llm_tasks]`、`[quality]`、`[figures]` 与默认 `[llm].ingest_prose = true`；容器书把 `base.json`/`style.json`/`templates.toml` 落到书内 `meta/config` 与 `meta/templates`，`Config.config_path` 书内优先、未保留时回退树级；默认模板同步完整章节叙事项并去掉 `org.h2` 硬编码（深读句用 `{prefix}`）；修正章节内小节编号重复（调用路径/不变量、术语对照/知识点清单/小结顺序）。

- **真实树 digest 快照复跑（plan-87 结项）**：新增 `ingest/realtree.py` 与 `scripts/check-realtree.sh`/`.ps1`（`--book` / `--root` / `--language` / `--snapshot` / `--update`），归一化去掉绝对根与版本/时间戳字段，首次记录归一化 inventory 哈希到书内临时目录，重跑比对哈希并列出字段级差异；Boltdb 真实 Go 树首次 digest `c8421561d76cfa2a`、重跑一致，快照不含绝对路径。

- **Go 调用链与多语言声明面补齐，底座边界加固（plan-87）**：Go 适配器从接收者/形参/结构体字段可证类型提取跨类型调用行，接入 `resolve_paths` 路径链路（不猜未知接收者、不记包选择器调用）；Kotlin 顶层 `val`/`const val`/`typealias` 与 C 头文件函数原型成为带声明文档的单元，Python 模块级常量入单元；共享底座修复 `resolve_paths` 自调用/环/同名调用取最早行/声明行匹配、`coordinate_path` 根内 `..` 目录、`first_sentence` CJK 与引号/缩写切分、`scan` 双反斜杠续行/转义换行/嵌套块注释跨度与 `first_quoted` 转义引号。Java 夹具与黄金锁未改动，Java 相关测试 36 项通过。

- **Go 分组声明与 API 面补齐，Rust 项类型扩展，同包单元去重（plan-87）**：Go 按括号深度解析 `type`/`const`/`var` 单行与分组声明，导出常量/变量进入单元并带声明文档，导出 `const fn` 不被误认；Rust 项匹配补 `const`/`static`/`type` 并排除 `const fn`；共享 `Analyzer.analyze` 同包同名单元保留首个。Boltdb `bolt` 包单元从 49 增至 73（28 类型/21 函数/7 常量/17 变量），语言与黄金测试 132 项通过。

- **语言分析器文档归属与字面量边界补齐（plan-87）**：共享底座新增 `doc_before`（取声明上方注释块，跳过 `//go:build` 等指令行、剥离 Rust `///`/`//!` 标记）与 `comment_lines`，块注释合并时清理前导 `*`；Go 适配器改为从 `package` 上方取包文档、按 `type`/`func` 声明行取单元摘要，收全具名类型与别名，`GO_SPEC` 识别 rune 字面量，panic 原因取恐慌消息字符串；Rust 以 `//!` 作模块摘要，Kotlin/C 按声明行归属文档；声明行正则改 `[ \t]*` 避免跨行漂移。Boltdb `bolt` 包摘要恢复为真实包文档，黄金夹具同步重记。

- **语言分析器底座抽象与 Java 保障**：新增 `ingest/languages/_syntax.py` 作为共享词法基础能力（注释/字面量扫描、规则注释块归并与不变量行构造、首个字面量提取、不变量词表匹配），由 `LexicalSpec` 按语言配置注释标记、单/多行字面量与转义规则，Go/Kotlin/Python/Rust/C 适配器复用该底座，Java 解析接入共享不变量词表与规则判定并保持输出逐字节不变；新增 `java-edge` 夹具与黄金锁覆盖 Javadoc/包文档/throws/assert/注释忽略，`test_language_syntax.py` 覆盖扫描器、`literal_end` 钩子与规则行归并。

- **多书默认选择持久化**：`books/.active`（gitignored）记录 TUI 选书屏/切换书籍的最后选择；非交互命令与 git hook 在多书中未给 `--book`/`BOOK_ROOT` 时按它解析一本，不存在时才拒绝并列出书目；选书只影响选择，不把任一本书的配置带入另一本。
- **`--book` 在导入前生效**：`make.py`/`cli.py`/`tui.py`/`web.py` 的 `--book <目录或目录名>` 在加载 `_config` 前写入 `BOOK_ROOT`，多书容器里无需依赖环境变量；直接带 `--book` 不再触发多书拒绝。
- **新书首次分析自动生成骨架**：章节映射为空时 `outline.py` 把发现到的包归到首个章节；首次 ingest 的 `analyze --refresh` 把占位章节写成带标记的骨架并刷新封面占位符，后续刷新可正常重算表格与坐标。
- **新建书克隆后回填源路径**：TUI 克隆 `[sources].repo` 成功后将书内相对路径写入 `[sources].src_main`；未配置源树的书在版本摘要中显示空源版本而不是抛 `missing [sources].src_main`，可正常进入 TUI。
- **多书选择核心化**：书籍发现、名称/路径解析、`.active` 记忆与歧义判定集中在 `core/book_choice.py`；导入 `_config` 不再因多书抛异常；TUI 启动时自绘选书屏，CLI 无选择时列出书名+目录名并要求 `--book`，Web 启动时绑定书并保留页面书单；各渠道仅区分表现形式。
- **修复新建书籍布局与输入**：`bookctl new`/TUI 新建书默认落在当前书库的同级 `books/<目录名>/meta/book.toml`，不再嵌套进当前书的 `meta/` 下；TUI 依次询问书名、目录名（默认由书名派生）、编程语言（必填，按最新语言列表编号或名称选择）与源码，书级 `[sources].languages` 按所选语言写入；非法字符或目录冲突给出中文提示，创建失败清理目标目录；新书按标准容器结构生成 `meta/manuscript/baselines/state/tmp/cache/dist/srcref` 目录并在 `[paths]` 声明 srcref、state、tmp、cache、baselines、docs、templates、library，克隆源码落书根 `srcref/`；菜单绘制以换行收尾，输入提示不再叠在帮助行后面。
- **多语言分析能力增强**：Go 把包级函数与接收者方法分开成单元（不再把文件内所有方法挂到每个类型）；Kotlin 列出文件中全部顶层类型；Rust 列出全部项并按项判定 `pub`（不再因存在 public 项丢掉 private 项）；C 的 include/类型/原型解析改在去注释代码上进行并支持跨行原型；Python 语法错误文件仍统计行数。
- **词法边界补齐（plan-94 起步）**：Java 文本块 `"""` 不再被当成空字符串拆开（`java-edge` 黄金夹具锁定），Kotlin 支持嵌套块注释，C 支持行尾反斜杠续行注释；`LexicalSpec` 增加对应开关，共享底座单测覆盖。
- **多语言分析器补齐事实提取**：Go/Kotlin/Python/Rust/C 适配器按各自语法提取 failures/invariants/calls（Go/C 无类限定调用，calls 明确留空）；C 分析器收回基类 `analyze` 循环，改以 `tree_context`/`adapt` 钩子处理头文件面与 include；修正 `python.py` 私有方法泄漏进 `api_lines` 与顶层函数 `api` 为空；包 `path` 与 C 单元 `rel` 统一相对分析根目录，消除 cwd 依赖；`digest.py` 文档改为指向注册表与书级 `[sources]`。
- **语言分析器黄金锁与契约测试**：新增 `test_language_inventory_golden.py`、`fixtures/golden/*` 与 `java-rules` 夹具，锁定各语言 inventory 形状与事实种类；`test_scenarios_matrix` 覆盖六语言 digest；补登 `plan-87`～`plan-90` 真实树验收条目。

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
