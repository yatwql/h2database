# C 语言实施计划：源码解析与成书

> **状态：阶段 1–4 已交付，阶段 5 待执行**——分析器、注册表、后缀表与夹具在仓库里；
> 尚未用一棵真实 C 树跑完整流水线。
>
> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**C 语言的动作与判据**——已交付的判据、还差的那一段、命令与回退。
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

## 2. 已交付的判据（阶段 1–4）

### 包与单元的抽取

`src/python/ingest/languages/c.py`：`name = 'c'`、`suffixes = ('.c', '.h')`，`analyze(root)`
按 `design.md` §3、§4 的映射填 inventory；`ingest/languages/__init__.py` 注册 `'c': CAnalyzer`
（`detect()` 自动跟着变）；`data/config/base.json [sources]` 的 `suffixes` 有 `"c": ".c"`，
`languages` 由书的作者按书切换，模板不改；`core/scaffold.py` 的 `suffixes` 模板含 `.c`。

**通过条件**：`languages.get('c')` 可用；`languages.detect()` 对 C 夹具返回 `c`；
单元数、包名、行数与手工数一致（夹具里 1 个 `.h` + 2 个 `.c`，含 `struct`、`enum`、`typedef`、
`static` 函数各一）。

### 依赖方向与 public 判定

`#include "…"` → 本树内包级 `depends_on`，`#include <…>` 丢弃，同包不计；在**同名 `.h`** 中
声明过的类型与原型算 public，只在 `.c` 里定义（含 `static`）算私有；`api` 取头文件顶层函数原型，
`api_lines` 填行号。

**通过条件**：夹具里 `driver/` 引用 `core/` 时 `depends_on['core']` 出现、系统头不出现；
`static` 函数不在 `api` 里，头文件原型在 `api` 里且行号可定位到源码行。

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

## 3. 待做：阶段 5（真实 C 树验收）

### 动作

1. 取一棵结构清晰的 C 项目（自带 `Makefile`、头文件与实现分目录），把 `base.json` 的
   `[sources]` 指向它，跑 `digest.py → outline.py → chapters.py`。
2. `book.toml [chapters.packages]` 按包到章的映射填好，跑 `make.py check`。

### 通过条件

- `digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与该树的目录结构一致；
- `outline.py` 无异常且每个包有章归属；`structure.py`、`source_refs.py` 绿；
- 手稿里至少 20 处 `.c:` 坐标通过核验。

### 前置

没有真实 C 树时这一步无法开始：本仓库只带被分析的那棵 Java 树，`digest.py` 换树要先有
`[sources].src_main` 指向的 C 工程。

---

## 4. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/make.py test          # 分析器与用例
bookwright/.venv/bin/python bookwright/src/python/make.py check         # 全部门禁
bookwright/.venv/bin/python bookwright/src/python/make.py cover         # 覆盖率棘轮
bookwright/.venv/bin/python bookwright/src/python/ingest/digest.py      # 真实树：抽 inventory
bookwright/.venv/bin/python bookwright/src/python/ingest/outline.py     # 真实树：包 → 章
```

## 5. 回退

- 分析器与注册表行是新增文件与新增行：删掉即恢复原状。
- 配置只动 `sources.suffixes` 一项：删掉该键后其它语言行为不变。
- 坐标判据的改动以"Java 书结论逐条不变"为通过条件，任一门禁结论变化即回退该处改动。
