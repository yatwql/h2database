# Python 语言实施计划：真实源码树验收

> **状态：已完成**——Python 分析器、共享产物的目录修剪、相对/绝对导入解析与调用接收者修复已在真实 Python 工程 `data/tmp/python`（retype）上完成 `digest → outline → chapters → check` 与确定性基准验证（2 章、1,155 非空行、563 坐标、覆盖 100%、`book_score` 96.2、门禁 10/10）；与 `plan-88`（Kotlin 真实源码树验收）无关。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**Python 语言的能力、真实树读数与仍开缺口**。

---

## 1. 能力与真实树

- 分析器：`src/python/ingest/languages/python.py`（后缀 `.py`，AST 提取类/函数/常量、raise failures、assert/注释 invariants 与跨类 calls），已登记在 `ANALYZERS`。
- 夹具与单测：`src/test/fixtures/mini-python` 与 `test_ingest_language_python.py`、`test_language_inventory_golden.py`（黄金锁 `python-inventory.json`）。
- 真实验证树：`data/tmp/python`（本地只读快照，**未入库**；来源 `git@github.com:yatwql/ImageProcessing.git`，提交 `1dee748b575f1955af6cf3c0db44001794b1237e` 2026-11-20，工作区脏 7 项；MIT；`src/` 下 139 个 `.py` 文件——60 个生产文件 9,772 行、78 个测试文件 10,097 行，测试占比 50.8%；`wc -l` 共 19,870 行；本地含 `.venv`、`build/lib` 副本与 `*.egg-info`）。来源、提交与文件数记入 `docs/managements/benchmark-rubric.md` §1.1 与 `docs/plan/quality-benchmark/plan.md`。

已实现：`lib/_sourceclass.is_artifact_dir` 统一隐藏目录与 `venv/node_modules/vendor/build/dist/target/__pycache__/site-packages/egg-info` 等产物判定，接入 `Analyzer.discover`、`languages.detect`、`core/book_benchmark.detect_languages` 与 `audit/source_refs.build_class_index`，清单修剪为 20 包 / 139 文件 / 20,009 行（`wc -l` 19,870 + 每文件换行计数），无 `unparsed` 包；`PythonAnalyzer.tree_context` 生成全局项目包映射，`adapt` 将相对导入与绝对导入解析到最长项目包键并去掉包内自依赖，外部依赖保留首段名；调用接收者只把 PascalCase（首字母大写、含小写、无下划线）视为类型调用，忽略 `CONF_DIR`/`KEYMAP` 等常量；20 包共 753 单元（752 公开）、1,183 个 API 名；61 条 failures（`CoreError` 17、`AssertionError` 16、`SystemExit` 8、`ValueError` 6 等）、41 条 invariants（assert 31、comment 10）；声明行锚点 `line` 与全部黄金锁一致。

## 2. 确定性基准读数

7 个生产包（`src`、`src.python`、`src.python.cli`、`src.python.core`、`src.python.tools`、`src.python.tools.guards`、`src.python.tui`）/ 231 单元 / 249 API；覆盖 100.0%（487/487），门禁 10/10（含 `source_refs` 561/561 有效）。`book_score` 96.2/100：覆盖 40/40、跨章引用 20/20、空壳图 15/15、测试污染 11.25/15（1 处 `src.test`：来自 `src` 包的 `__init__.py` 摘要“`src.test` 为测试用例”的引用，非章节正文污染）、深度 10/10。手稿 2/2 章、1,155 非空行（叙述 833 / 代码 133）、48 小节、5 图、14 表（136 表行）、563 坐标；平均句长 157.7、练习 4/章、章长 127–1,028、术语 0（生成书 `glossary.md` 为空骨架）、坐标最少 0（`src` 包装章），并写入 `gaps` 作为质量缺口。

## 3. 仍开缺口

- 章规划把互相依赖的 6 个生产包作为一个连通分量放进第 1 章（1,028 非空行），只把 0 单元、2 行的 `src` 包装包单独成第 2 章（127 非空行）；`_fold_empty_packages` 在单章会丢掉跨章引用的情况下保留该包装章，章预算下限与连通分量整包成章策略仍需人工复核（归 plan-118 超大仓章节复核）。
- `src.test` 出现在 `src` 包摘要里被 `book_score` 判为测试污染（-3.75 分）；测试污染判据对「摘要/表格中提及测试包」的边界需在人工评分中确认。
- `src.python.tools` 被 `_sourceclass` 视为生产包（`tools` 不在辅助包段表内）；是否归为开发工具辅助面需按项目实际角色决定，不在工具链里按仓特判。
- Python 调用提取只覆盖跨类 PascalCase 接收者，项目内 `self.*`/模块函数调用链与外部调用断链仍缺（归 plan-91）；`PYTHONPATH`/命名空间包与项目根探测仅按目录与包映射处理。
- 工具链自身 `src/python`（commit `1eaf1ff`，工作区脏，258 `.py` / 85,452 行）确定性基准：9 包/1,781 单元/1,862 API、覆盖 100%、1/1 章/4,334 非空行/3,776 坐标、`book_score` 92.0、门禁 9/10（`crossrefs` 单章失败）；暴露全生产包单一连通分量塌缩单章、`src/python` 根下顶层包名不含 `src.python` 前缀与 `package_prefix` 为空，`check_architecture.source_names` 首段 `src` 误报、`test_report.py`/`audit/test_redundancy.py` 被当测试文件、`Unit.as_dict` API 24 条上限与 `__future__` 外部依赖等待修项（见 `quality-benchmark/plan.md`）。

## 4. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/make.py test
bookwright/.venv/bin/python bookwright/src/python/audit/source_refs.py --json
bookwright/.venv/bin/python bookwright/src/python/core/book_benchmark.py \
  --scaffold --source data/tmp/python --slug python-retype --language python --generate deterministic
```

## 5. 事实位

`docs/plan/python-language/`；分析器 `ingest/languages/python.py`；黄金锁 `src/test/fixtures/golden/python-inventory.json`；语料口径 `docs/managements/benchmark-rubric.md` §1.1。
