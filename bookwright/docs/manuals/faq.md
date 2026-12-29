# 常见问题

> 维度：**排障——出了问题按症状查原因与处理动作**
> 软件：bookwright — 源码分析成书工具 v0.10-dev

## 运行环境

**Q：`pandoc`/`chromium` 没装，能跑吗？**
能。核心链路（digest → outline → chapters → 结构门禁）只依赖标准库；缺
`pypdf`/`playwright`/`pandoc` 时相关脚本以退出码 2 报错并给出安装提示，
`make.py check` 不受影响。

**Q：能不能不写 python 路径？**
可以。用 `bookwright/scripts/bookctl <动作>`（Windows：`bookctl.ps1`），它与 `launch`/`scripts/python`
共用 `scripts/_python.sh`（Windows 用 `_python.ps1`）：`$PYTHON` 覆盖 → `.venv` 优先 → 自动 bootstrap →
带提示回落系统解释器；`bookctl make …` 透传 `make.py`。

**Q：为什么启动器找不到 Python？**
首次运行 `bookwright/scripts/launch.sh`、`bookctl` 或 `scripts/python`（Windows：对应的 `.ps1` 包装）会自动运行 `bootstrap` 创建 `bookwright/.venv`；也可手动执行 `bookwright/scripts/bootstrap.sh`（Windows：`bootstrap.ps1`）。`.venv` 建不成时，只要系统有 `python3` 就会带 `info:` 提示回落到它（`BOOK_NO_AUTO_BOOTSTRAP=1` 可关自动 bootstrap，`BOOK_ALLOW_SYSTEM_PYTHON=1` 跳过 bootstrap 直接用系统解释器）；连 `python3` 都没有才报错。别的解释器上的依赖版本不同，跑出来的结论说的不是这棵树，看到回落提示时先修好 `.venv`。

**Q：`BOOK_ROOT` 是什么？**
`lib/_config.py` 用它把整条链路指向另一份书籍目录（测试与多书场景用）。
不设时从当前目录向上找最近的书或容器；多书容器读 `books/.active`，只有唯一书时直接用它，多本且无选择时报错。
`bookwright/` 只是工具链树目录，不是书根的保证。

## 配置

**Q：改书名/章节顺序要改代码吗？**
不用。书名、章节清单、标题、H1 编号、章节→包映射都在 `books/<书标识>/meta/book.toml`；
见 `how-to-config.md`。

**Q：我改了配置，但好像没生效？**
先看键有没有被认领：`python bookwright/src/python/audit/config_schema.py`。它报三类问题——
键拼错或没人读（`UNREGISTERED`）、登记表有行但没写读者（`READERLESS`）、同一个键在
`book.toml` 与 `base.json` 各写了一遍（`DUPLICATE`，合并顺序决定谁赢）。登记表本体是
`bookwright/src/python/lib/_defaults/config-schema.json`。

**Q：阈值/预算/词表在哪改？**
`data/config/style.json`（风格与质量阈值）与 `data/config/base.json`（门禁预算、版式、日志保留期）。
**读哪棵源码树、分析哪些语言、包前缀是什么不在这里**——那是书的身份，写 `book.toml [sources]`；
书级禁用词表写 `book.toml [toolchain]`。
改完跑 `make.py check`。

**Q：新增一门语言要改哪里？**
`ingest/languages/` 里加一个分析器模块并在 `__init__.py` 注册，然后在
`book.toml [sources].languages` 加上它。其余阶段无需改动。

## 质量门禁

**Q：`make.py check` 报了 `doc_drift`，怎么修？**
文档里引用的路径/脚本/章节名/版本号与仓库不一致。按报告里的位置改成实际路径，
或把过时文字删掉；`--json` 可拿到结构化列表。

**Q：`gate_trace` 说某道门禁没有登记？**
每个检查步骤都要在质量计划里登记一行（编号、判据、级别、脚本）。加门禁时补上这一行，
门禁与文档才能双向对上；漏登记等于这道门禁对外不存在。

**Q：测试红了，怎么知道挂了哪几条？**
跑 `python bookwright/src/python/test_report.py run`，再用 `test_report.py last`：它列出失败用例
与断言首行，并给出 `python -m pytest bookwright/src/test/<模块>.py -q` 的只重跑命令；不要动辄重跑全量。

**Q：`prose_quality` 分数不够？**
按报告里最低的维度改生成器或配置（句长、列表占比、小节深度等），阈值在
`style.json [prose]`；不要为凑分放水阈值。

**Q：`source_refs` 报 NEW 漂移？**
上游源码变了。跑 `source_refs.py --suggest` 看改名建议，复核后用
`--update-baseline` 记账（基线在 `books/<书标识>/baselines/`）。

**Q：`editorial` 报某章学习目标/要点不够？**
它按 `book.toml [editing]` 的风格档判：必选元素低于下限、或计数比 `books/<书标识>/baselines/editorial.json`
记的少都会红。先补内容（条目化小结、加「常见误区」），确属本档不该要求的元素就关掉它
（`[elements.<名>].enabled = false`），理由写进提交信息——「本档未启用」不报错。

**Q：怎么保留旧版稿、并和现在的稿子比？**
用快照，不要塞回 `books/<书标识>/manuscript/`：`snapshot.py import <zip 或目录> <标签> --date <日期>` 冻结，
`snapshot.py list` 看清每份属于哪本书、哪棵源树，`snapshot.py diff <a> <b>` 比对（跨书默认拒绝，
`--cross` 才放行）。细节见[使用手册](how-to-use.md) §4.1。

**Q：日志在哪、留多久？**
`bookwright/logs/bookwright.log` 按天滚动，保留 `logging.retention_days` 天（默认 14）；同目录还有
`check-<档位>-<日期>.{log,jsonl}` 记载每次门禁的步骤、耗时与退出码，按同一保留期整日清理。
TUI 里每步会实时打印「产物：开始／完成」，超过 10 秒补一行「仍在进行」，完整过程以日志为准。

**Q：想做删节版/精简版？**
在 `book.toml` 声明 edition 后用 `--edition <名>`：产物名带后缀、派生状态与基线按 edition 分目录，
互不覆盖；`bookctl deliver --edition abridged` 出这一版的产物。指向未声明的版本会退出码 2 并列出可选值。

## 版本

**Q：三个版本分别在哪改？**
工具版本在 `lib/_version.py`（semver，改工具时 bump）；源码版本自动取
`[sources].version` 或源码清单（pom/pyproject/Cargo），也可显式覆盖；书籍版本在
`book.toml [book].version`。三者由 `version_consistency.py` 校验，`bookctl status`
与 TUI 顶部都会显示 `工具 / 源码 / 文档`。

## 交付

**Q：产物在哪？为什么 `git status` 看不到？**
`<书标识>/dist/`（HTML/PDF/EPUB/合并 Markdown 的部分文件）与 `bookwright/logs/` 是
生成物，已 gitignore；需要时用 `make.py build|deliver` 重新生成。

**Q：PDF 校验失败说 outline 数量不对？**
PDF 是旧稿。重新 `make.py build` 后再 `to_pdf`（或 `make.py deliver`）。

**Q：PDF 体积变大 / 要不要打开 `pdf_optimize`？**
体积来自内容，不来自「没压」。`pdf_shrink`（pikepdf）只重写文件结构、不碰字体程序，默认开；`pdf_optimize` 会让 ghostscript 重画页面，对 CJK 子集字体会重建 `/ToUnicode`（有文本层错位风险），所以本书关闭。换过字体之后值得重测一次：打开 `pdf_optimize` 构建，看 `verify_pdf` 的 `TEXT_LAYER` 是否仍绿、文本层修复计划了几条映射；`FONT_SWAP` 会在字体集变化时提醒，记录用 `verify_pdf.py --record-fonts`（印刷版加 `--print`）。

**Q：`verify_pdf` 报 `FONTS` 失败（Type3 字体过多）？**
说明正文里用的字体没法被嵌入：常见是命中了 `.ttc` 字体集合，或配置里写了本机不存在的族名。
`python bookwright/src/python/audit/font_coverage.py` 会列出候选字体实际解析到哪个文件、能否嵌入、
缺哪些字符；改 `font_stack_sans` / `font_stack_mono` 即可，不需要改代码。

**Q：`DENSITY` 失败，或换机器后页数明显变了？**
判据比的是折行正文的行距÷字号（`prose_pitch_ratio`，只取同一段折行正文的基线间距，
表格行与块间距不计），与具体页数无关。想调松紧改 `layout_prose_line_height`（正文行高）、
`layout_lead_ratio`（代码清单行距增量）或 `layout_spacing_scale`（段距/标题距），
再用 `render/pdf_metrics.py --compare` 与参照版比对确认。字号可写 `layout_body_px: 0`
让它按「栏宽 ÷ 每行字数」推导，这样换纸张或换字体不会把版面撑开。

**Q：`verify_epub` 报 `CHAPTERS` 失败？**
说明某个正文文件里 `h1` 不是恰好一个：没有是丢了标题，有两个是按错误标题切开了
（图注被当成标题是典型）。查 `to_epub.py` 输出的「Headings normalised」行，确认章节分隔是否符合预期。

**Q：手稿与产物的历史副本在哪？**
`bookwright/data/archive/<书>/<日期>/{manuscript,dist}/`，由 `make.py build` 与 `deliver` 各存一份；
保留窗口取 `base.json [archive] retention_days`（缺省 45 天），过期目录自动清理。

## 日志

**Q：日志在哪、怎么更详细？**
`bookwright/logs/bookwright.log`，每天回滚、默认保留 14 天。要更详细：
`BOOK_LOG_LEVEL=DEBUG`（或改 `base.json [logging].level`）。控制台只打印
WARNING 以上，避免刷屏。

## LLM

**Q：没有 API key 能跑吗？**
能。加一个 `{"kind": "mock"}` provider 并把它设为默认即可离线返回确定性文本；真实 provider 的密钥只从
`api_key_env` 指定的环境变量读取，不落盘。

**Q：怎么让某一章用不同 provider？**
在 `llm_provider.json` 的 `routing.chapter` 里按章节文件名指定；优先级
`chapter > book > scenario > default_provider`。

## 只改一章并付一次模型费用，怎么做？

`src/python/core/controlled_run.py --book books/<书标识> --chapter <章节文件>`：先离线付费闸门（章作用域、预算与失败前置，拒绝时零调用），再只对目标章跑模型，随后核对 12/12 基准门禁、生成自包含单章评审包（目标章 + 术语表 + 被引用章节快照 + 书级目录 + 坐标源码），并写报告与追加式账目。报告里的 `acceptance`（零未解决拒收、12/12 门禁、零作用域泄漏、评审包完整、零拒绝）任一不满足即失败退出；成本拆解与 ≤1/4 判定看 `src/python/audit/cost_audit.py`。长时间运行用 `scripts/run-long.sh start <标签> -- ...` 后台启动、`status` 一次取结论。

## 生成出来的章节有低级错误，怎么在写盘前拦住？

生成与检查共用一份缺陷契约 `src/python/lib/chapter_defects.py`：写盘前由 `ingest/chapters.py` 校验（不过即报错并给行号），`src/python/audit/book_quality.py` 用同一组检测器出报告，`src/python/audit/quality_defects.py` 是审计侧入口。覆盖分层图缺边、表头计数不符、小节编号断号、术语占位句、跨节重复模板句、类型注释重复与字段/分支计数不符等硬零项。

## 一套工具链能同时管几本书吗？

能。每本书是一个**书根**（目录里有 `book.toml`），互不共享 `dist/`、`books/<书标识>/manuscript/`、
`books/<书标识>/state/` 与体量基线。切换方式：`--book <书标识>`（或书目录）、`BOOK_ROOT`，或在 TUI 主菜单按
`5` 进入「书籍管理」再按 `1`（或 `S`）、在 Web 顶部下拉框选择（候选来自 `book.toml [paths].library` 指定的目录）。

## `books/<书标识>/meta/` 下有两个 toml，哪个才算「这本书」？

`book.toml`。它是身份文件（标题、路径、章节表、源树、版本表），`case-studies.toml` 只是
它的一份内容数据（附录 A 的案例流水线），缺了不影响这本书成立。

## 被分析的源码路径在哪配？换书会不会换源？

在 `books/<书标识>/meta/book.toml [sources]`（`src_main` 或 `roots[]`），路径相对书根、可以指向书外。
换书就换源——「读哪棵树」属于书的身份；`languages` 与 `package_prefix` 这类分析口径也写在 `book.toml [sources]`，
`base.json [sources]` 只留后缀表 `suffixes`。

