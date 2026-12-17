# Kotlin 语言实施计划：真实源码树验收

> **状态：分析器已具备，真实源码树验收待执行**——分析器、注册表、后缀表与夹具在仓库里；
> 尚未用一棵真实 Kotlin 树跑完整流水线。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**Kotlin 语言的动作与判据**——现有能力、还差的那一段、命令与回退。

---

## 1. 现状

- 分析器：`src/python/ingest/languages/kotlin.py`（后缀 `.kt`），已登记在 `ANALYZERS`。
- 夹具与单测：`src/test/fixtures/mini-kotlin`；仅覆盖分析器契约，未跑成书流水线。
- 本仓库只带被分析的 Java 树，缺一棵真实 Kotlin 工程作为 `[sources].src_main` 的输入。

## 2. 待做：真实源码树验收

### 动作

1. 取一棵结构清晰的 Kotlin 项目，把 `base.json [sources]` 指向它，跑
   `digest.py → outline.py → chapters.py`。
2. `book.toml [chapters.packages]` 按包到章的映射填好，跑 `make.py check`。

### 通过条件

- `digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与该树的目录结构一致；
- `outline.py` 无异常且每个包有章归属；`structure.py`、`source_refs.py` 绿；
- 手稿里至少 20 处 `.kt:` 坐标通过核验。

### 前置

没有真实 Kotlin 树时这一步无法开始：`digest.py` 换树要先有 `[sources].src_main` 指向的 Kotlin 工程。

## 4. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/make.py test          # 分析器与用例
bookwright/.venv/bin/python bookwright/src/python/make.py check         # 全部门禁
bookwright/.venv/bin/python bookwright/src/python/ingest/digest.py      # 真实树：抽 inventory
bookwright/.venv/bin/python bookwright/src/python/ingest/outline.py     # 真实树：包 → 章
```
