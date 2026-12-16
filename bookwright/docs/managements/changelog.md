# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **测试与生产完整隔离**：生产树写入守卫收紧到书内全部目录（含 `tmp/cache/state/dist`）与树 `data/tmp`；增加 Python audit hook 覆盖直接文件写入，Python 子进程通过 `sitecustomize` 继承；测试书派生目录与 `check_runner` 日志/日 journal 经 `BOOK_TEST_REDIRECT` 重定向到会话镜像，测试日志默认落会话临时目录；`lib._config` 跨代重绑定，避免顺序相关用例落到已删除夹具；全量快档与推送 `p1` 验证通过，并清空书籍与工具链 `tmp/`。（`rf-395`）
- **生成期派生文件清理**：`tmp/pdf-pages` 改为每个 PDF 路径一份缓存、版本变化覆盖旧条目，测试隔离缓存目录；删除无读写方的 `state/text-layer.json` 与本地测试污染，修正字体索引缓存的文档位置。（`rf-394`）
- **测试套件去重与归位**：把误归 `layer:ingest` 的 balance CLI 分支套件并入 `test_audit_balance.py`，把误归 `layer:manuscript` 的索引解析套件并入 `test_audit_index_xrefs.py`，将误归 `layer:app` 的 scaffold 基础套件归位为 `test_core_scaffold.py`（`layer:core`）；删除重复的架构规则用例与重复的 scaffold 幂等用例，重命名同文件重名用例并收紧若干弱断言；`test_meta_taxonomy.py` 新增同套件用例名唯一性检查。（`rf-393`）
- **书名单一来源**：本书 `book.toml [project]` 去掉了与 `[book].title` 同值的 `display_title_zh`／`running_head`，PDF 页眉补上 `title` 回退；手册注明展示文案缺省回退与 `[quality].chapter_lines` 覆盖关系。
- **补全书目配置审计与 style_rules 基线信封**：`style_rules.save_baseline` 写入 `gate=style_rules` 与 `keyed_by=manuscript-path::rule::detail`，现有 `style-rules.json` 回填同名信封字段。
- **`diagram_form` 只归书**：移除 `base.json [toolchain].diagram_form`、打包默认与登记行，`structure.py`/`merge.py` 统一经 `figurequality.configured_form()` 读书的 `book.toml [book] diagram_form`（缺省 `ascii`）。同时删去 `llm_settings.json` 里被路由项遮蔽的 `review.thinking=low`，手册说明 thinking 优先级，并校正 provider 文档。
- **会话临时产物按归属分两处**：工具链/树级临时文件归 `bookwright/data/tmp/`，书籍专属临时（构建中间值、生成备份、weld/pdf-pages/epubcheck 等）归 `books/<书标识>/tmp/`；`CLAUDE.md`、`folder.md`、`technical.md` 同步口径。
- **文档口径校正**：`CLAUDE.md` 的会话产物路径改到 `books/<书标识>/tmp/`；TUI 手册示意屏的产物路径改为书 `dist/`、版本号跟当前软件版本。
- **测试覆盖率补齐到 100%，红线从 90 收到 100**：补全 content_report、check_runner、bootstrap、run_long、progress、check_record、_coverage、_push_hint、metrics 与至 100% 的用例；本书 `coverage_fail_under`／`coverage_min_per_file` 调为 `100`（打包默认仍为 88／72，供新书继承），逐文件基线按满覆盖重记。（`rf-391`）
- **交付顺序与进度编号一致**：`deliver` 组先生成/校验 EPUB（3/5）再做标准版 PDF（4/5），与菜单和进度表的产物顺序一致；epubcheck 缺失时仍只跳过阅读侧校验并说明。
- **目录归属校正**：epubcheck 下载到书籍的 `books/<书标识>/tmp/epubcheck/`（不再落工具链 `data/tmp/`）；两份遗留入库的派生状态（`state/source-inventory.json`、`state/outline.json`，含本机绝对路径）移出版本库；`folder.md` 顶层树改写为实际的容器布局（书目录 vs 树共享 `data/`，产物/派生状态/缓存的入库边界）。
- **收敛脚本目录**：删去 `eval-score` / `test-eval-coverage` / `test-eval-order`（分别回到 `make.py report` / `make.py cover` / `order_dependence.py`）与 7 个 `check-*` 档位别名（收进 `check.sh <mode>` / `check.ps1 -Mode`），`scripts/` 从 45 个文件减到 25 个；`new-book` 保留。
- **脚本逻辑下沉到 core 层**：`bootstrap`、`run-long`、`check-content-edit`、`check-book`、`install-hooks` 的跨平台行为移入 `core/*.py`，`scripts/` 只保留解释器解析与转发（各自 `.sh`/`.ps1` 逐字转发）；复用既有 `core.actions` 的 `_run`/`_make` 与 `lib._proc` 的进程组能力，未另造子进程/平台分支。
- **清理重复常量**：`check_runner.py` 改为从 `check_phases.py` 导入 `COVERAGE_STEP`，覆盖率步骤名只剩一处定义。
- **日志文件延迟打开（Windows 临时目录清理失败）**：`lib/_log.py` 的 `TimedRotatingFileHandler` 加 `delay=True`，只在真正写日志时创建文件；Windows CI 不再因句柄占用删不掉夹具的 `logs/bookwright.log` 而红。
- **7-5 全维度报告可读性改进**：TUI 传终端列数、报告新增 `--width` 竖排模式（按显示宽度折行，不拆 ASCII 词/数字）；图注/长度/动词读数改为「基线内 / 外」并映射配对状态中文标签；PDF 补散文正文字号、散文/代码行、抽样页，去掉字符/平方厘米，重命名众数字号与行距；HTML/EPUB/Markdown 补齐全量已有维度（含 EPUB 元数据语言）；正文图引用只数散文行。
- **推送门禁提速与覆盖率解耦**：推送侧覆盖率默认关（`BOOK_COVERAGE_PUSH=1` 或 `check_runner --coverage` 打开），打开时 `tests` 与 `cover-changed` 合并为一次带覆盖率+junit 的量测；`p1`/`mixed` 的只读门禁与量测套件按相位并行；push 每步限时 3600 秒（`BOOK_PUSH_TIMEOUT_S` 可覆盖）。用例里起的运行器与覆盖率子进程不再嵌套触发 `cover-changed`。
- **内容报告与快照比对共用维度层**：报告读数全部来自 `lib/metrics.py`（快照比对同一批键），产物读页数/字体/版式/文本层/图片/链接/表格，手稿读结构/句长/图注长度带与前置动词/图片形态/坐标/密度；`metrics` 补上图注与图片形态维度，快照比对同步得到；字体字典读取下沉 `lib/pdf_fonts.py`，交付判据与报告共用；CLI/Web/TUI 与 Agent 的 `--json` 读同一份结构。（`plan-85`、`rf-392`）
- **内容报告的发现只报基线外的项**：图注长度/前置动词与 `baselines/captions.json` 已接受数对比后再报告，`ascii` 形态的隐藏图片引用不再当作发现；`lib/metrics.py` 的图注读数按 `captions.py` 的判定顺序分类。
- **文档同步**：技术文档与 CLI/TUI/Web 手册补上内容报告的产物与手稿维度、Agent 的 `--json` 入口与 `lib/metrics.py` / `lib/pdf_fonts.py` 的共用关系。

当前其余没有未归档的变更：已完成的内容随其台账行迁进 [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md)，发布时按 `TOOL_VERSION` 从归档汇编本版变更段。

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
- [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md) — 0.9