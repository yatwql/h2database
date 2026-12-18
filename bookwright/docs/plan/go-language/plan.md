# Go 语言实施计划：真实源码树验收

> **状态：已完成**——分析器、注册表、后缀表与夹具在仓库里；
> Boltdb 真实树已跑通 digest → outline → chapters，索引/术语表已补齐，`structure.py` 30/30，快照复跑脚本已接入。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**Go 语言的动作与判据**——现有能力、还差的那一段、命令与回退。

---

## 1. 现状

- 分析器：`src/python/ingest/languages/go.py`（后缀 `.go`），已登记在 `ANALYZERS`。
- 夹具与单测：`src/test/fixtures/mini-go`；仅覆盖分析器契约，未跑成书流水线。
- 本仓库只带被分析的 Java 树，缺一棵真实 Go 工程作为 `[sources].src_main` 的输入。

## 2. 待做：真实源码树验收

### 动作

1. 取一棵结构清晰的 Go 项目，把 `base.json [sources]` 指向它，跑
   `digest.py → outline.py → chapters.py`。
2. `book.toml [chapters.packages]` 按包到章的映射填好，跑 `make.py check`。

### 通过条件

- `digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与该树的目录结构一致；
- `outline.py` 无异常且每个包有章归属；`structure.py`、`source_refs.py` 绿；
- 手稿里至少 20 处 `.go:` 坐标通过核验。

### 前置

没有真实 Go 树时这一步无法开始：`digest.py` 换树要先有 `[sources].src_main` 指向的 Go 工程。

## 4. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/make.py test          # 分析器与用例
bookwright/.venv/bin/python bookwright/src/python/make.py check         # 全部门禁
bookwright/.venv/bin/python bookwright/src/python/ingest/digest.py      # 真实树：抽 inventory
bookwright/.venv/bin/python bookwright/src/python/ingest/outline.py     # 真实树：包 → 章
```


## 验收记录

- Boltdb 真实 Go 树（srcref 下的 Boltdb 克隆目录）：`digest` 34 文件 / 12,460 行（扫描 34 文件 / 12,426 行，差值为首行计数口径），3 包；`outline` 3 包均归属首章；`source_refs` 74/74 通过；`structure.py` 仅余骨架稿索引/术语表内容量待补。
- 解析加强后重验：`bolt` 包摘要为 `doc.go` 的包文档（不再误取 `bolt_386.go` 的 `maxMapSize…`），49 个单元按声明上方注释得到各自摘要；具名类型/别名（如 `pgid`、`txid`）进入单元；`panic` 原因取恐慌消息中的字符串（含 rune 字面量场景）。
- 补充：导出 `const`/`var` 与分组 `type`/`const`/`var` 入单元，`bolt` 包 73 个单元；可证跨类型调用行接入路径链路；`bolt` 书索引 866 行、术语表 145 条，`structure.py` 30/30 通过，`source_refs` 74/74 通过。
- 快照复跑：`scripts/check-realtree.sh --book books/boltdb-source-code-analysis` 首次记录归一化 digest（`c8421561d76cfa2a`），重跑报一致；字段变化列出叶子路径差异。
