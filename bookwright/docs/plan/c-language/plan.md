# C 语言实施计划：源码解析与成书

> **状态：进行中——阶段 5 已在真实 C 树（`data/tmp/c`，`b128c0f`）完成确定性成书验证并修复适配器缺口，最新复跑 `c-r7` 两次独立脚手架一致：2 章/745 非空行/45 小节/6 图/7 表/277 坐标/覆盖 100%/`book_score` 100/门禁 10/10（含 `source_refs`），0 字节文件产生的空包已并入相关章；**
> 调用边抽取、单文件跨单元分章与私有类型展示等仍开放。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**C 语言的动作与判据**——现有判据、还差的那一段、命令与回退。
> 设计理由看同目录 `design.md`，门禁与阈值归属看 `managements/testplan.md`。

---

## 1. 前提

- 分析器契约已定（`ingest/languages/_base.py`）：新增语言 = 一个模块 + 一行注册，
  流水线其余部分不动。
- 判据取后缀一律走 `_config.source_suffixes()`；不新增第二个"语言清单"，
  否则配置与代码会各说一套。
- 先让分析器产出正确的 inventory，再改判据里的 `.java:` 字面量：顺序反了会把
  "没有坐标"错判成"坐标过期"。

---

## 2. 现有判据

### 包与单元的抽取

`src/python/ingest/languages/c.py`：`name = 'c'`、`suffixes = ('.c', '.h')`，`analyze(root)`
按 `design.md` §3、§4 的映射填 inventory；`ingest/languages/__init__.py` 注册 `'c': CAnalyzer`
（`detect()` 自动跟着变）；`data/config/base.json [sources]` 的 `suffixes` 有 `"c": ".c"`，
`languages` 由书的作者按书切换，模板不改；`core/scaffold.py` 的 `suffixes` 模板含 `.c`。

- 类型单元：`struct` / `union` / `enum` 标签定义、`typedef` 别名、头文件函数原型统一进 `classes`，
  `kind` 取 `struct` / `union` / `enum` / `typedef` / `function`；`lines` 取声明跨度（花括号体或
  到顶层 `;`），不再复制整文件行数。
- 函数单元：`.c` 顶层函数定义成为 `function` 单元——非 `static` 定义按外部链接公开并带自 API
  与定义行号，`static` 辅助函数为私有单元且不进 API；头文件原型与同名 `.c` 定义共存时由头文件原型
  单元独占（摘要、行号取声明处），不因文件发现顺序重复。

**通过条件**：`languages.get('c')` 可用；`languages.detect()` 对 C 夹具返回 `c`；
单元数、包名、行数与手工数一致（夹具里 1 个 `.h` + 2 个 `.c`，含 `struct`、`enum`、`typedef`、
`static` 函数各一；真实树 `data/tmp/c` 三包 3/.c 与手工目录一致）。

### 依赖方向与 public 判定

`#include "…"` → 本树内包级 `depends_on`，`#include <…>` 丢弃，同包不计；头文件里声明过的类型/原型
与非 `static` 的 `.c` 顶层函数定义算 public，`static` 函数与只在 `.c` 里定义的类型算私有；`api`
取头文件顶层函数原型（头文件只有原型时由单一 `header` 单元承载），公开 `.c` 函数以自身名为 API；
`api_lines` 填声明/定义行号；文件级摘要只取首个代码前的首部注释，取不到就空串。

**通过条件**：夹具里 `driver/` 引用 `core/` 时 `depends_on['core']` 出现、系统头不出现；
`static` 函数不在 `api` 里且作为私有 `function` 单元存在，头文件原型在 `api` 里且行号可定位到源码行；
真实树 `source` 包出现 90 个公开函数（91 个定义中 1 个 `static`）与 15 个私有类型。

### 夹具与用例

`src/test/fixtures/<mini-c>/`：`include/common.h`、`widget.h`、`widget.c`、`run.c`（分属
`include/`、`src/`、`tools/`，含块注释、无注释文件、`static` 函数、引号/尖括号 include 各一）；
`src/test/test_languages.py` 覆盖包归属、include→依赖、public/私有、无注释文件摘要为空串、
`.h`/`.c` 同包。

**通过条件**：`make.py test` 绿；新增分析器无未覆盖的可达分支（分支覆盖不低于单文件地板
`base.json [quality] coverage_min_per_file`）。

### 坐标字面量去 Java 化

按后缀写死的匹配改为按 `sources.suffixes` 取值：`manuscript/cover.py`（引用计数）、
`audit/balance.py`（密度）、`audit/book_quality.py` 与 `audit/prose_quality.py`（`COORD_RE`）、
`audit/smart.py`（摘录计数）、`manuscript/terms.py`（术语过滤）。

**通过条件**：设 `languages: ["c"]` 时 `source_refs.py` 认可 `foo.c:12` 并能对过期坐标报红；
设 `languages: ["java"]` 时 `make.py check` 的结论与改动前逐门禁一致。

---

## 3. 阶段 5（真实 C 树验收）——已在本验证树完成

### 验证对象与证据

- 验证树：`data/tmp/c`（git 仓库，提交 `b128c0faaf1a657d09238b7cda1c2a80ad599909`，工作区脏；
  3 个 `.c` 文件、0 个 `.h`，`wc -l` 3,148 行 / 分析器按换行+1计 3,151 行，3 个包；未入库）。
- 端到端命令：`book_benchmark.py --scaffold --source data/tmp/c --slug c-det2 --language c --generate deterministic`
  （及 `c-det3` 复跑）；报告落 `data/tmp/benchmarks/c-det2-20261219-054130.json`、
  `c-det3-20261219-054130.json`，两次 `metrics` 逐项一致；临时书已在验证后删除。
- 修复前基线：`c-det-20261219-053827.json`（18 坐标、覆盖 3 包/0 单元/0 API、
  单元行数整文件相加导致 42,930 行）。
- 修复后读数：3/3 章、878 非空行（叙述 628 / 代码 155）、62 小节、7 图、8 表（38 表行）、
  273 坐标（`audit/source_refs.py` 核验 269/269 有效，满足 ≥20 处 `.c:` 坐标）、
  覆盖 100.0%（3 包 / 98 单元 / 98 API，缺口 0）、`book_score` 100.0、
  基准门禁 9/9；`make.py build` 后 `audit/structure.py --gate-level p0` 32/32 通过。
- 最新复跑（`c-r7-a.json` / `c-r7-b.json`，两次独立脚手架 `metrics` 逐项一致）：空包并入相关章后
  2/2 章、745 非空行（叙述 525 / 代码 145）、45 小节、6 图、7 表（36 表行）、277 坐标
  （`source_refs` 273/273 有效）、覆盖 100.0%（3 包 / 98 单元 / 98 API）、`book_score` 100.0、
  门禁 10/10（含 `source_refs`）；`metrics.quality` 新增读数：平均句长 107.2、练习 4/章、章长
  253–492、术语 0（生成书 `glossary.md` 为空骨架，作为质量缺口记录）。
- 解析读数：`source` 包 106 个单元（15 类型 + 90 公开函数 + 1 `static` 私有函数），
  `source.network` 11 个单元（1 类型 + 8 公开函数 + 2 `static` 私有函数），
  `source.mysqlHelper` 0 单元（0 字节文件）；两处 `exit` 失败入口、两条 `assert` 不变量。

### 已修复的适配器缺陷

1. 单元行数改为声明跨度，不再把整文件行数复制给每个类型/函数，拆分章不再把单元行数相加成 42,930。
2. `.c` 顶层函数定义成为 `function` 单元，按 `static` / 外部链接区分私有与导出，公开函数带自 API 行号；
   头文件原型与 `.c` 定义同名时由头文件原型单元独占。
3. 文件级摘要只读首个代码前的首部注释，不再把枚举值/宏行内注释当包职责。
4. 章节 §3.3.1 实质单元索引的旧提纲回退过滤显式 `public=false` 单元，不再把私有单元标成公开。
5. 黄金锁 `c-inventory.json` 同改动重记，`test_languages.py` 补单元跨度、导出/static、头文件原型独占、
   首部注释与注释忽略用例，`test_ingest_chapters_sections.py` 补私有单元不得回退进公开索引用例。

### 仍开放

- C `calls` 仍为空，归 `plan-91` 语言无关调用边模型（`design.md` §1 非目标之外的后续能力）。
- 同一文件内 101 个单元因共享文件聚类仍只成 1 章；本树 2,862 行单章可读，大单文件仓会过长。
- 0 字节 `.c` 文件生成的 0 单元包（`source.mysqlHelper`）已不再单独占章，而是并入相关
  `source` 章（`_fold_empty_packages`，未破坏两章及跨章引用）；它在模块版图里仍以 `—` 职责占位一行。
- 私有类型被公开函数挤出前 6 后不在正文单列。
- 本树无 `.h`，头文件原型路径仅由夹具覆盖；预处理分支与宏生成声明不解析。

### 原定动作（已执行）

1. 取一棵结构清晰的 C 项目（`data/tmp/c`，自带 `build.sh`、`source/` 分目录），把 `base.json` 的
   `[sources]` 指向它，跑 `digest.py → outline.py → chapters.py`。
2. `book.toml [chapters.packages]` 由章节规划写入并覆盖全部 3 包（`source@…` 单元选择器 +
   `source.network`、`source.mysqlHelper`），跑基准门禁、`source_refs.py` 与 `structure.py`。

---

## 4. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/make.py test          # 分析器与用例
bookwright/.venv/bin/python bookwright/src/python/make.py check         # 全部门禁
bookwright/.venv/bin/python bookwright/src/python/make.py cover         # 覆盖率棘轮
bookwright/.venv/bin/python bookwright/src/python/ingest/digest.py      # 真实树：抽 inventory
bookwright/.venv/bin/python bookwright/src/python/ingest/outline.py     # 真实树：包 → 章
bookwright/.venv/bin/python bookwright/src/python/core/book_benchmark.py \
  --scaffold --source data/tmp/c --slug c-det --language c --generate deterministic
```

## 5. 回退

- 分析器与注册表行是新增文件与新增行：删掉即恢复原状。
- 配置只动 `sources.suffixes` 一项：删掉该键后其它语言行为不变。
- 坐标判据的改动以"Java 书结论逐条不变"为通过条件，任一门禁结论变化即回退该处改动。
