# 版本归档

> 一版一个目录：`v<major>.<minor>/`，如 `v0.1/`。这里是**已完成内容**的存放处：开发中随时可以把
> 已完成的行／节与迭代设计迁进当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的
> 整段快照一并迁出；主文档只留当前开发段与索引。

## 目录内容

```text
v0.1/
  archived_changelog.0.1.md        # 该版本的变更段（从 changelog.md 迁出）
  archived_plan.0.1.md             # 该版本的计划（迁移那一刻 plan.md 的快照）
  archived_review-findings.0.1.md  # 该版本「已修复」表（从台账迁出）
  <迭代主题>/                       # 已完成的迭代设计，整目录移入
    design.md
    plan.md
```

前三份由 `core/docs_archive.py` 迁出，迁移是机械动作、可重复执行、幂等；**哪些迭代算完成
由人指定**（`--topic`），脚本不替你判断。

**归档口径：归档跟着台账走。** 一个 `plan-N`／`rf-N` 结项时，三样东西同一次迁出——它所在的
迭代目录、它在台账里那一行、以及变更日志里点名叫它的条目。所以主文档永远只剩**还在办**的东西：
`plan.md` 的「已完成」表、`review-findings.md` 的「已修复」表、`changelog.md` 的当前段，空着就说明
没有未归档的收尾工作。反过来说，只迁目录而把行留在主文档里，等于让主文档同时承载两种状态——
这正是这条口径要消掉的歧义。

对 `changelog.md` 的推论：**已完成的内容离开当前段**，当前段只留还在做的变更；
发布时按 `TOOL_VERSION` 从归档台账汇编本版变更段。所以「当前段几乎是空的」
是正常状态，不是漏记。第四类目录只放 `design.md`、`plan.md`、`README.md`；
版本目录顶层除三份台账外，还允许随它们一起归档的历史快照（`.md`），其余文件视为多余。

## 规则

1. 每份归档文件头部有两行自述：`> 涵盖版本：X.Y` 与 `> 归档时间：YYYY-MM-DD`；`归档时间` 由 `core/docs_archive.py` 在每次迁入时自动写为当天（北京时间），归档内容只经脚本迁入，不手工改归档头。
2. 主文档 `changelog.md`、`plan.md`、`review-findings.md` 各有一个 `## 归档` 小节，逐版一行，
   只链接**本账本自己**在该版本目录里的归档文件（不交叉链接另外两本），链接必须能打开。
3. 已发布的版本不得再以 `## [X.Y]` 或「本版本已修复（X.Y）」形式留在主文档；当前开发版本的目录可以先有。

### 两种归档，各管一段

| | 开发中归档 | 发版归档 |
| --- | --- | --- |
| 什么时候 | 一项做完就做，可一天多次 | 打版本标签之前，一次 |
| 搬什么 | 该迭代目录 + 台账那一行（`plan-N`／`rf-N`）+ 点名叫它的变更条目 | 还留在主文档的整段：[X.Y] 变更段、本版本已修复表、已完成表快照 |
| 入口 | `--topic <目录>`（编号从目录自己的文档里收集，`--item` 可点名补迁） | `--version X.Y`（可再带 `--topic` 收尾） |
| 不搬什么 | 直接改代码、没编号的条目（`--no-ledger` 时连行都不搬） | 迭代目录（除非同一次给了 `--topic`） |
| 结果 | 主文档只剩在办；归档目录里按项累积，可以一会儿多几条 | 该版本在归档里收口：三份台账各一份、迭代目录各一个 |

两种归档写同一个目录，所以发版时不再「搬一次」——它做的是**收口**：把还没归档的整段迁出、
刷新三份主文档的 `## 归档` 索引，然后打标签。本版变更段在发版前已经由开发中归档分批累积在
`archived_changelog.<版本>.md` 里，**发布时从归档汇编**，不从当前段拷。
4. 迭代目录名一律小写连字符语义名，不含 `plan-N`、`rf-N` 等追踪编号。
5. 布局由 `audit/doc_archive.py` 机检（`make.py check` 的一步），空归档视为通过；它没有「归档版本
   必须已发布」这类判据，也不要加。

## 用法

```bash
# 开发中：迁一个已完成的迭代，台账行与变更条目一起走（编号从该目录自己的文档里收集）
python bookwright/src/python/core/docs_archive.py --topic <迭代目录> --dry-run
python bookwright/src/python/core/docs_archive.py --topic <迭代目录>

# 目录外的收尾：点名要迁哪几行（可重复）
python bookwright/src/python/core/docs_archive.py --topic <迭代目录> --item rf-385 --item rf-386

# 只迁目录，台账与变更日志一个字不动（目录里没有可搬的编号时才用）
python bookwright/src/python/core/docs_archive.py --topic <迭代目录> --no-ledger

# 整版归档：三份台账的整段一起迁出（发布时用）
python bookwright/src/python/core/docs_archive.py --version 0.1 --dry-run
python bookwright/src/python/core/docs_archive.py --version 0.1 --topic <迭代目录>
```

两种形状：**只给 `--topic`** 是开发中的日常——迭代目录迁进当前版本目录（`0.9-dev` →
`docs/archive/v0.9/`），三份台账一个字不动，只把「## 归档」索引补齐；**给 `--version`** 是整版
归档：那个版本自己的变更段与「本版本已修复」表离开主文档、计划落一份快照，同一次里 `--topic`
指定的迭代目录一并迁入。`--dry-run` 把要跑的步骤逐条列出，哪一步会动台账一眼能看出来。
