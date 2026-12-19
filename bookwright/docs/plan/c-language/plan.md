# C 语言实施计划：源码解析与成书

> **状态：进行中**——C 分析器能力与真实 C 树 `data/tmp/c` 的确定性成书验收已完成（2 章、745 非空行、45 小节、6 图、7 表、277 坐标、覆盖 100%、`book_score` 100、门禁 10/10）；调用边抽取、单文件跨单元分章与私有类型展示等仍开放。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**C 语言的动作与判据**——现有能力、真实树读数、仍开缺口与命令。设计理由看同目录 `design.md`，门禁与阈值归属看 `managements/testplan.md`。

---

## 1. 前提

- 分析器契约已定（`ingest/languages/_base.py`）：新增语言 = 一个模块 + 一行注册，流水线其余部分不动。
- 判据取后缀一律走 `_config.source_suffixes()`；不新增第二份语言清单。
- 先让分析器产出正确的 inventory，再改判据里的 `.java:` 字面量。

## 2. 现有能力

`src/python/ingest/languages/c.py`：`name = 'c'`、`suffixes = ('.c', '.h')`，`analyze(root)` 按 `design.md` §3、§4 映射填 inventory；`ingest/languages/__init__.py` 注册 `'c': CAnalyzer`；`data/config/base.json [sources].suffixes` 含 `"c": ".c"`，`languages` 由书的作者切换；`core/scaffold.py` 的 `suffixes` 模板含 `.c`。

- **类型单元**：`struct`/`union`/`enum` 标签定义、`typedef` 别名、头文件函数原型统一进 `classes`，`kind` 取 `struct`/`union`/`enum`/`typedef`/`function`；`lines` 取声明跨度（花括号体或到顶层 `;`），不再复制整文件行数。
- **函数单元**：`.c` 顶层函数定义成为 `function` 单元——非 `static` 定义按外部链接公开并带自 API 与定义行号，`static` 辅助函数为私有单元且不进 API；头文件原型与同名 `.c` 定义共存时由头文件原型单元独占（摘要、行号取声明处），不因文件发现顺序重复。
- **依赖与 public**：`#include "…"` → 本树内包级 `depends_on`，`#include <…>` 丢弃，同包不计；头文件声明过的类型/原型与非 `static` `.c` 顶层函数定义算 public，`static` 函数与只在 `.c` 里定义的类型算私有；`api` 取头文件顶层函数原型（头文件只有原型时由单一 `header` 单元承载），公开 `.c` 函数以自身名为 API；`api_lines` 填声明/定义行号；文件级摘要只取首个代码前的首部注释，取不到为空串。
- **夹具与单测**：`src/test/fixtures/<mini-c>/`（`include/common.h`、`widget.h`、`widget.c`、`run.c` 分属 `include/`、`src/`、`tools/`，含块注释、无注释文件、`static` 函数、引号/尖括号 include 各一）；`src/test/test_languages.py` 覆盖包归属、include→依赖、public/私有、无注释文件摘要为空串、`.h`/`.c` 同包、声明跨度、导出/static、头文件原型独占、首部注释与注释忽略；`src/test/test_ingest_chapters_sections.py` 覆盖私有单元不得回退进公开索引。
- **坐标字面量去 Java 化**：`manuscript/cover.py`、`audit/balance.py`、`audit/book_quality.py`、`audit/prose_quality.py`（`COORD_RE`）、`audit/smart.py`、`manuscript/terms.py` 均按 `sources.suffixes` 取值。

## 3. 真实 C 树读数（`data/tmp/c`）

验证树：`data/tmp/c`（git 仓库，提交 `b128c0faaf1a657d09238b7cda1c2a80ad599909`，工作区脏；3 个 `.c`、0 个 `.h`，`wc -l` 3,148 行，3 个包；未入库）。解析读数：`source` 包 106 个单元（15 类型 + 90 公开函数 + 1 `static` 私有函数），`source.network` 11 个单元（1 类型 + 8 公开函数 + 2 `static` 私有函数），`source.mysqlHelper` 0 单元（0 字节文件）；两处 `exit` 失败入口、两条 `assert` 不变量。

确定性基准（临时书跑完即删）：2/2 章、745 非空行（叙述 525 / 代码 145）、45 小节、6 图、7 表（36 表行）、277 坐标（`source_refs` 273/273 有效，满足 ≥20 处 `.c:` 坐标）、覆盖 100.0%（3 包 / 98 单元 / 98 API）、`book_score` 100.0、门禁 10/10（含 `source_refs`）；平均句长 107.2、练习 4/章、章长 253–492、术语 0（生成书 `glossary.md` 为空骨架，作为质量缺口记录）。0 字节文件生成的空包并入相关 `source` 章（`_fold_empty_packages`，未破坏两章及跨章引用）。

## 4. 仍开放

- C `calls` 仍为空，归 `plan-91` 语言无关调用边模型。
- 同一文件内 101 个单元因共享文件聚类仍只成 1 章；大单文件仓会过长。
- 0 字节 `.c` 包在模块版图里仍以 `—` 职责占位一行。
- 私有类型被公开函数挤出前 6 后不在正文单列。
- 本树无 `.h`，头文件原型路径仅由夹具覆盖；预处理分支与宏生成声明不解析。

## 5. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/make.py test
bookwright/.venv/bin/python bookwright/src/python/make.py check
bookwright/.venv/bin/python bookwright/src/python/make.py cover
bookwright/.venv/bin/python bookwright/src/python/ingest/digest.py      # 真实树：抽 inventory
bookwright/.venv/bin/python bookwright/src/python/ingest/outline.py     # 真实树：包 → 章
bookwright/.venv/bin/python bookwright/src/python/core/book_benchmark.py \
  --scaffold --source data/tmp/c --slug c-det --language c --generate deterministic
```

## 6. 事实位

`docs/plan/c-language/`；分析器 `ingest/languages/c.py`、`ingest/languages/__init__.py`；黄金锁 `src/test/fixtures/golden/c-inventory.json`；后缀表 `data/config/base.json [sources]`；坐标核验 `audit/source_refs.py`；门禁 `docs/managements/testplan.md`。
