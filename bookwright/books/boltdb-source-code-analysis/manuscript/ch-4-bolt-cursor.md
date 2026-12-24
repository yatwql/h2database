# 第4章 bolt｜Cursor、elemRef：基础支撑

> **本章导读**：第4章围绕《bolt｜Cursor、elemRef：基础支撑》的机制与边界展开。覆盖 1 个包中的 2 个核心单元（1 个文件、331 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第4章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第4章 `bolt` 中本章 2 个单元的职责边界（1 个文件、331 行实现）
> - 说清第4章 `Cursor` 的入口与它在 `bolt` 里的位置
> - 说清第4章 `elemRef` 的入口与它在 `bolt` 里的位置

先从 `bolt` 的 `Cursor` 入口看起：

```go
// cursor.go:24-26
func (c *Cursor) Bucket() *Bucket {
	return c.bucket
}
```

## 4.1 机制总览

第4章先按机制解释 1 个包（bolt）的职责与数据、控制流，再给出不变量、风险与设计取舍；包表、类型表与入口坐标作为支撑附录列在后面。

第4章《bolt｜Cursor、elemRef：基础支撑》围绕 1 个包中的 2 个核心单元（1 个文件、331 行）展开。承载状态的核心类型包括 `Cursor`（`cursor.go:18`，314 行、7 个公开入口）；
共 2 个字段，
如 `bucket`: *Bucket、`stack`: []elemRef；`elemRef`（`cursor.go:380`
，17 行、0 个公开入口），是 17 行的包内类型声明（0 个公开方法）；elemRef 作为字段与参数引用的内部类型，不构成对外 API 入口；共 3 个字段，如 `page`: *page、`node`（第5章）: *node、
`index`: int。


数据与控制流沿机制档案展开：机制 `Last`（`cursor.go:55`）聚合 40 条可解析路径与 14 个同簇入口。可证主干共 4 步，从 `c.bucket.pageNode` 起依次推进。
末步 `c.keyValue`（cursor.go:63） 为收束调用，位于所有写入之后。期间写入 `c.stack` 等 2 处状态（cursor.go:57）。同簇入口还包括 `First`、`Prev`、`Next` 等。


风险侧不变量示例见 `cursor.go:16`：「You must reposition your cursor after mutating data.」；失败入口示例 `cursor.go:359`：
「accessing a node with a zero-length cursor stack」；本章共记录不变量 1 条、失败入口 9 条。

以下三张图共同说明第4章的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。

<!-- generated:architecture-map -->

如图 4-1 所示，本章 1 个源码包按职责分层。箭头标注包依赖方向，先据此建立第4章的系统地图。

**图 4-1: 标注模块分层与依赖方向**

```text
<!-- 围栏 ch-4:4-1 -->
模块分层与依赖方向：
基础层（1）
┌───────────────────────────────────┐
│ bolt                              │
│ 23 文件 · 4,541 行（本章 331 行） │
└───────────────────────────────────┘
入向依赖（1）
┌───────────────────────────┐
│ cmd/bolt                  │
│ 项目内调用方，依赖 `bolt` │
└───────────────────────────┘

内部单元分组（按源码文件）：
  cursor.go：2 个单元 · 331 行 · 公开入口 7 个
┌────────────────────────────┐  ┌───────────────────────────┐
│ Cursor                     │  │ elemRef                   │
│ 类型 · 314 行 · 7 公开入口 │  │ 类型 · 17 行 · 0 公开入口 │
└────────────────────────────┘  └───────────────────────────┘

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：分组框为职责层；箭头为项目内包依赖（数字为引用次数，未记录次数时标“入向”）
<!-- 示意：模块分层与依赖方向（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:data-model -->

如图 4-2 所示，2 个核心类型按调用协作关系排列。标注规模与公开入口数，帮助定位第4章的状态承载者。

**图 4-2: 梳理核心类型与协作关系**

```text
<!-- 围栏 ch-4:4-2 -->
核心类型与协作关系：
包 bolt（2）
┌───────────────────────┐  ┌──────────────────────┐
│ Cursor                │  │ elemRef              │
│ 314 行 · 7 个公开入口 │  │ 17 行 · 0 个公开入口 │
│ cursor.go:18          │  │ cursor.go:380        │
└───────────────────────┘  └──────────────────────┘
字段引用类型：Bucket（cursor.go:19）

类型协作（箭头为可证调用点）：
  Cursor ──字段调用──▶ Bucket（cursor.go:187）
  Cursor ──调用──▶ elemRef（cursor.go:60）
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 4-3 所示，1 条关键调用路径按起止顺序列出。箭头区分可证主干与条件分支，坐标可回查第4章源码。

**图 4-3: 梳理 Last 主路径与条件分支**

```text
<!-- 围栏 ch-4:4-3 -->
Last 主路径与条件分支：
入口：Last（cursor.go:55）
  │ 顺序调用
  ▼ [第 1 步] c.bucket.pageNode（cursor.go:58）
  │ 顺序调用
  ▼ [第 2 步] ref.count（cursor.go:60）
  │ 顺序调用
  ▼ [第 3 步] c.last（cursor.go:62）
  │ 顺序调用
  ▼ [第 4 步] c.keyValue（cursor.go:63）

条件/失败分支（不进入主干）：共 1 处
  ├─ [仅条件路径进入（无调用）：(flags & uint32(bucketLeafFlag)) != 0] (flags & uint32(
bucketLeafFlag)) != 0（cursor.go:64）
<!-- 示意：Last 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 4.2 经典设计与风险要点

### 4.2.1 证据约束综述

<!-- longform:architecture -->
本章涉及 1 个包中的 2 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `Cursor` 为主干（`cursor.go:18`，314 行、7 个公开入口）。`elemRef` 为下一级支撑（`cursor.go:380`，17 行、0 个公开入口）。

`Cursor`（`cursor.go:18`）的字段模型：`bucket`: *Bucket（`cursor.go:19`）、`stack`: []elemRef（`cursor.go:20`）。

`elemRef`（`cursor.go:380`）的字段模型：`page`: *page（`cursor.go:381`）、`node`（第5章）: *node（`cursor.go:382`）、
`index`: int（`cursor.go:383`）。

关键流程从 `Next`（`cursor.go:73`）经 5 跳到 `DB.page`（`db.go:792`）。路径明细见 §4.3.2。

约束示例见 `cursor.go:16`：「You must reposition your cursor after mutating data」；失败示例见 `cursor.go:32`：「tx closed」；
第4章共记录不变量 1 条、失败入口 9 条。
<!-- /longform:architecture -->

### 4.2.2 核心类型与证据坐标

- `Cursor`（`bolt`）。314 行、7 个公开入口，坐标 `cursor.go:18`。
- `elemRef`（`bolt`）。17 行、0 个公开入口，坐标 `cursor.go:380`；包内类型/标识符声明，无公开入口。

### 4.2.3 关键协作路径

- `Next`（`cursor.go:73`）→ `DB.page`（`db.go:792`），5 跳。
- `Seek`（`cursor.go:117`）→ `DB.page`（`db.go:792`），5 跳。
- `Prev`（`cursor.go:85`）→ `DB.page`（`db.go:792`），4 跳。
- 清单共记录 40 条可解析路径；其余路径的入口与落点见 §4.8.5，该节在表前说明列出条数与未列条数。

<!-- generated:design-risks -->

### 4.2.4 设计约束与风险要点

- **依赖角色**：第4章`bolt`（基础层，被项目内包依赖 1 处）。
- **不变量**：第4章共 1 条，位于 `cursor.go:16`。设计约束以这些条目为前提。
- **失败入口**：第4章共 9 条，位于 `cursor.go:32`、`cursor.go:56`、`cursor.go:74`。写路径的取舍围绕这些入口展开。
<!-- /generated -->

## 4.3 关键流程与协作机制


### 4.3.1 机制综述

<!-- longform:flows -->
机制 `Last`（`cursor.go:55`）先以断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:56`） 拒绝不合法调用，把校验放在主干之前。
它随后可证主干共 4 步，从 `c.bucket.pageNode` 起依次推进。末步 `c.keyValue`（cursor.go:63） 为收束调用，位于所有写入之后。
期间写入 `c.stack` 等 2 处状态（cursor.go:57）。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §4.3.2；清单共记录 40 条可解析路径，入口与落点见 §4.8.5。调用方从这些入口进入 `Cursor` 所在实现单元。

不变量共 1 条（注释 1 条），示例 `cursor.go:16`：「You must reposition your cursor after mutating data」。失败入口共 9 条（断言 8 条、panic 1 条）。
示例 `cursor.go:32`：「tx closed」。
<!-- /longform:flows -->

### 4.3.2 调用链与依赖证据

<!-- generated:flows-evidence -->

**代表性调用路径**

- `Next`（`cursor.go:73`） → `Cursor.next` → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），5 跳
- `Seek`（`cursor.go:117`） → `Cursor.next` → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），5 跳
- `Prev`（`cursor.go:85`） → `Cursor.last` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `next`（`cursor.go:218`） → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `searchNode`（`cursor.go:274`） → `Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `searchPage`（`cursor.go:294`） → `Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `seek`（`cursor.go:154`） → `Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `First`（`cursor.go:31`） → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），3 跳

**第4章机制调用链**

- 机制 `Last`（`cursor.go:55`）：14 个同簇入口。落点包括 `DB` 的 `page`（`db.go:792`）；`_assert`（`db.go:1025`）（独立入口）；`Cursor` 的 `keyValue`等 2 个方法（`cursor.go:340`）；另有 4 个落点（3 个实现单元）。

**依赖协作关系**（第4章）

第4章记录的包级依赖与第1章所列相同，共 16 条（项目内 0 条、外部 16 条）；

**流程约束与失败点**

- **调用路径**：第4章共 40 条，示例 `Next` → `DB.page`（5 跳，`cursor.go:73` → `db.go:792`）。
- **依赖协作**：第4章共 16 条（项目内 0 条、外部 16 条）。
- **不变量**：第4章共记录 1 条，坐标 `cursor.go:16`。
- **失败入口**：第4章共记录 9 条，坐标 `cursor.go:32`、`cursor.go:56`、`cursor.go:74`。
<!-- /generated -->

### 4.3.3 源码摘录

以下摘录对应 `Last（cursor.go:55-68）`。用于核对实现与职责摘要是否一致：

```go
// cursor.go:55-68
func (c *Cursor) Last() (key []byte, value []byte) {
	_assert(c.bucket.tx.db != nil, "tx closed")
	c.stack = c.stack[:0]
	p, n := c.bucket.pageNode(c.bucket.root)
	ref := elemRef{page: p, node: n}
	ref.index = ref.count() - 1
	c.stack = append(c.stack, ref)
	c.last()
	k, v, flags := c.keyValue()
	if (flags & uint32(bucketLeafFlag)) != 0 {
		return k, nil
	}
	return k, v
}
```

## 4.4 经典设计与权衡

第4章围绕 2 个核心单元与 16 条依赖关系。

### 4.4.1 设计取舍综述

<!-- longform:tradeoffs -->
本章的经典设计取舍围绕 `Cursor`、`elemRef` 展开。依据来自源码注释与失败分支。


机制 `Last`（`cursor.go:55`）按源码顺序的可证主干依次调用：`c.bucket.pageNode` → `ref.count` → `c.last` → `c.keyValue`（共 4 个阶段）。

`Last`先以断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:56`） 直接拒绝无效调用。

失败入口的 1 条断言围绕字段 `stack`：`cursor.go:359`「accessing a node with a zero-length cursor stack」。在调用入口处直接以断言拒绝。
失败入口的 3 条断言围绕字段 `node`（第5章）：`cursor.go:359`「accessing a node with a zero-length cursor stack」、
`cursor.go:372`「expected branch node」、`cursor.go:375`「expected leaf node」。在调用入口处直接以断言拒绝。

受管标记：字段 `bucket`（`cursor.go:19`） 在入口断言中被检查。`Cursor.First`、`Cursor.Last` 的断言据此直接拒绝该调用；


- **约束注释**（`cursor.go:237`）：
  源码注释写明「Otherwise start from where we left off in the stack and find the first element of the first leaf page.」。

第4章共记录不变量 1 条、失败入口 9 条，约束与失败边界的坐标见相应事实表。
<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 4.4.2 核心设计证据

- `Cursor`（`bolt`，type）。调用关联 1 条，314 行、7 个公开入口，坐标 `cursor.go:18`。
- `elemRef`（`bolt`，type）。调用关联 1 条，17 行、0 个公开入口，坐标 `cursor.go:380`。

### 4.4.3 权衡与约束要点

- **核心单元**：`Cursor`（`cursor.go:18`，调用关联 1 条）。
- **依赖方向**：第4章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）。
- **不变量约束**：第4章共 1 条，写在 `cursor.go:16`。设计取舍以这些边界为前提。
- **失败处理**：第4章共 9 条，位于 `cursor.go:32`、`cursor.go:56`、`cursor.go:74`。写路径的取舍围绕这些失败边界展开。
<!-- /generated -->

### 4.4.4 源码摘录

**`elemRef.count（cursor.go:395-400）`**

```go
// cursor.go:395-400
func (r *elemRef) count() int {
	if r.node != nil {
		return len(r.node.inodes)
	}
	return int(r.page.count)
}
```

## 4.5 深读要点

- `bolt` 占本章 100% 的包实现行数，公开单元 1 个；入口坐标见 §4.8。
- 第4章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `Cursor` 有 7 个公开入口、调用关联 1 条。

### 4.5.1 源码精读

`Cursor` 是类型，声明于 `cursor.go:18`。源码跨度 314 行，公开入口 7 个。源码记录的代表入口包括 `Bucket`、`Delete`、`First` 等 7 个。

`elemRef` 是类型，声明于 `cursor.go:380`。源码跨度 17 行，公开入口 0 个。elemRef 是 17 行的包内类型/标识符声明（0 个公开方法）。

### 4.5.2 核心机制事实

`Cursor.First`（`cursor.go:31`）的输入侧无参数；读取字段 `c.bucket.tx.db`、`c.bucket.root`。
主干上步骤 1 调用 `c.bucket.pageNode`（见 `cursor.go:34`）；步骤 2 调用 `c.first`（见 `cursor.go:36`）；步骤 3 调用 `c.keyValue`。
状态变化写入 `c.stack` = `c.stack[:0]`（`cursor.go:33`）。条件 `c.stack[len(c.stack)-1].count() == 0`（见 `cursor.go:40`）；
该条件下调用 `c.next`。`Cursor.First` 落点为 `DB.page`；另及 `_assert`；另及 `Cursor.keyValue`。

路径 1：`Cursor.next` → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：`_assert`（`Cursor.First` 条件分支直达）；
路径 3：`Cursor.keyValue`（`Cursor.First` 条件分支直达）；`Cursor.First` 的可解析路径有 5 条经过该入口或落点。`Cursor.First` 代价与边界：主干 3 步、
分支 2 个、1 写入、无循环。

`elemRef.count`（`cursor.go:395`）的输入侧无参数；读取字段 `r.node`、`r.node.inodes`、`r.page.count`。
`elemRef.count`（`cursor.go:395`）无主干调用。条件 `r.node != nil`（见 `cursor.go:396`）。`elemRef.count` 代价与边界：主干 0 步、
分支 1 个、0 写入、无循环。

`Cursor.Last`（`cursor.go:55`）的输入侧无参数；主干上步骤 1 调用 `c.bucket.pageNode`（见 `cursor.go:58`）；
步骤 2 调用 `ref.count`（见 `cursor.go:60`）；步骤 3 调用 `c.last`；步骤 4 调用 `c.keyValue`。
状态变化写入 `c.stack` = `c.stack[:0]`（`cursor.go:57`）；再写 `ref.index` = `ref.count() - 1`。
条件 `(flags & uint32(bucketLeafFlag)) != 0`（见 `cursor.go:64`）。`Cursor.Last` 落点为 `DB.page`；另及 `_assert`；
另及 `elemRef.count`。

路径 1：`Cursor.last` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：`_assert`（`Cursor.Last` 条件分支直达）；路径 3：
`elemRef.count`（`Cursor.Last` 条件分支直达）；路径 4：`Cursor.keyValue`（`Cursor.Last` 条件分支直达）；`Cursor.Last` 的可解析路径有 5 条经过该入口或落点。
`Cursor.Last` 代价与边界：主干 4 步、分支 1 个、2 写入、无循环。

`Cursor.Delete`（`cursor.go:135`）的输入侧无参数；读取字段 `c.bucket.tx.db`。主干上步骤 1 调用 `c.keyValue`（见 `cursor.go:142`）；
步骤 2 调用 `c.node`（见 `cursor.go:147`）。条件 `c.bucket.tx.db == nil`（见 `cursor.go:136`）；
条件 `!c.bucket.Writable()` 成立时调用 `c.bucket.Writable`；节选 2/3 个分支条件，完整见下表。`Cursor.Delete` 落点为 `_assert`；
另及 `Bucket.Writable`；另及 `Cursor.keyValue`。路径 1：`Cursor.node` → `_assert`；路径 2：`Bucket.Writable`（`Cursor.Delete` 条件分支直达）；

路径 3：`Cursor.keyValue`（`Cursor.Delete` 条件分支直达）；`Cursor.Delete` 的可解析路径有 3 条经过该入口或落点。`Cursor.Delete` 代价与边界：主干 2 步、
分支 3 个、0 写入、无循环。

`Cursor.Prev`（`cursor.go:85`）的输入侧无参数；读取字段 `c.bucket.tx.db`。主干上步骤 1 调用 `c.last`（见 `cursor.go:105`）；
步骤 2 调用 `c.keyValue`（见 `cursor.go:106`）。状态变化写入 `elem.index` --（`cursor.go:93`）；再写 `c.stack` = `c.stack[:i]`。
条件 `len(c.stack) == 0`（见 `cursor.go:100`）。`Cursor.Prev` 落点为 `DB.page`；另及 `_assert`；另及 `Cursor.keyValue`。路径 2：
`_assert`（`Cursor.Prev` 条件分支直达）；路径 3：`Cursor.keyValue`（`Cursor.Prev` 条件分支直达）；

`Cursor.Prev` 的可解析路径有 3 条经过该入口或落点。`Cursor.Prev` 代价与边界：主干 2 步、分支 2 个、2 写入、1 循环。

`Cursor.seek` 输入侧接收参数 `seek`（起于 `cursor.go:154`）；读取字段 `c.bucket.tx.db`、`c.bucket.root`、`ref.index`。
主干上步骤 1 调用 `c.search`（见 `cursor.go:159`）；步骤 2 调用 `c.keyValue`（见 `cursor.go:168`）。
状态变化写入 `c.stack` = `c.stack[:0]`（`cursor.go:158`）。条件 `ref.index >= ref.count()`（见 `cursor.go:163`）；该条件下调用 `ref.count`。
`Cursor.seek` 落点为 `DB.page`；另及 `_assert`；另及 `Cursor.keyValue`。

路径 1：`Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：`_assert`（`Cursor.seek` 条件分支直达）；路径 3：
`Cursor.keyValue`（`Cursor.seek` 条件分支直达）；`Cursor.seek` 的可解析路径有 3 条经过该入口或落点。`Cursor.seek` 代价与边界：主干 2 步、分支 1 个、1 写入、无循环。

`Cursor.Next`（`cursor.go:73`）的输入侧无参数；读取字段 `c.bucket.tx.db`。主干上步骤 1 调用 `c.next`（见 `cursor.go:75`）。
条件 `(flags & uint32(bucketLeafFlag)) != 0`（见 `cursor.go:76`）。`Cursor.Next` 落点为 `DB.page`；另及 `_assert`。路径 2：
`_assert`（`Cursor.Next` 条件分支直达）；`Cursor.Next` 的可解析路径有 2 条经过该入口或落点。`Cursor.Next` 代价与边界：主干 1 步、分支 1 个、0 写入、无循环。

`Cursor.Seek` 输入侧接收参数 `seek`（起于 `cursor.go:117`）；读取字段 `c.stack`、`ref.index`。主干上步骤 1 调用 `c.seek`（见 `cursor.go:118`）。
条件 `ref.index >= ref.count()`（见 `cursor.go:121`）；该条件下调用 `ref.count`；该条件下调用 `c.next`；节选 2/3 个分支条件，完整见下表。
`Cursor.Seek` 落点为 `DB.page`；另及 `_assert`。路径 2：`Cursor.seek` → `_assert`；`Cursor.Seek` 的可解析路径有 2 条经过该入口或落点。
`Cursor.Seek` 代价与边界：主干 1 步、分支 3 个、0 写入、无循环。

`Cursor.last`（`cursor.go:193`）的输入侧无参数；读取字段 `ref.node`、`ref.node.inodes`、`ref.index`。
状态变化写入 `nextRef.index` = `nextRef.count() - 1`（`cursor.go:211`）；再写 `c.stack` = `append(c.stack, nextRef)`。
`Cursor.last` 落点为 `DB.page`；另及 `elemRef.count`。路径 1：`Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：
`elemRef.count`（`Cursor.last` 条件分支直达）；`Cursor.last` 的可解析路径有 2 条经过该入口或落点。`Cursor.last` 代价与边界：主干 0 步、分支 0 个、2 写入、1 循环。

`Cursor.next`（`cursor.go:218`）的输入侧无参数。状态变化写入 `elem.index` ++（`cursor.go:226`）；再写 `c.stack` = `c.stack[:i+1]`。
`Cursor.next` 落点为 `DB.page`；另及 `Cursor.keyValue`。路径 1：`Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：
`Cursor.keyValue`（`Cursor.next` 条件分支直达）；`Cursor.next` 的可解析路径有 2 条经过该入口或落点。`Cursor.next` 代价与边界：主干 0 步、分支 0 个、2 写入、1 循环。

| 类型 | 声明坐标 | 字段（名称: 类型，坐标，注释） |
| --- | --- | --- |
| `Cursor` | `cursor.go:18` | `bucket`: *Bucket（`cursor.go:19`）；`stack`: []elemRef（`cursor.go:20`） |
| `elemRef` | `cursor.go:380` | `page`: *page（`cursor.go:381`）；`node`（第5章）: *node（`cursor.go:382`）；`index`: int（`cursor.go:383`） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Last` | `cursor.go:55` | 条件分支：Last: 条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:64） |
| `Last` | `cursor.go:55` | 失败路径：Last: 断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:56） |
| `Last` | `cursor.go:55` | 源码顺序：[状态写入] `c.stack = c.stack[:0]`（cursor.go:57） → [主干] `c.bucket.pageNode`（cursor.go:58） → [主干] `ref.count`（cursor.go:60） → [状态写入] `ref.index = ref.count() - 1`（cursor.go:60） → [主干] `c.last`（cursor.go:62） → [主干] `c.keyValue`（cursor.go:63） |
| `Cursor.First` | `cursor.go:31` | 条件分支：Cursor.First: 条件 `c.stack[len(c.stack)-1].count() == 0`（cursor.go:40）；成立时调用 `c.next`（cursor.go:41）；Cursor.First: 条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:45） |
| `Cursor.First` | `cursor.go:31` | 失败路径：Cursor.First: 断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:32） |
| `Cursor.First` | `cursor.go:31` | 源码顺序：[状态写入] `c.stack = c.stack[:0]`（cursor.go:33） → [主干] `c.bucket.pageNode`（cursor.go:34） → [主干] `c.first`（cursor.go:36） → [主干] `c.keyValue`（cursor.go:44） |
| `elemRef.count` | `cursor.go:395` | 条件分支：elemRef.count: 条件 `r.node != nil`（cursor.go:396） |
| `Cursor.Delete` | `cursor.go:135` | 条件分支：Cursor.Delete: 条件 `c.bucket.tx.db == nil`（cursor.go:136）；Cursor.Delete: 条件 `!c.bucket.Writable()`（cursor.go:138）；成立时调用 `c.bucket.Writable`（cursor.go:138）；Cursor.Delete: 条件 `(flags & bucketLeafFlag) != 0`（cursor.go:144） |
| `Cursor.Delete` | `cursor.go:135` | 失败路径：Cursor.Delete: 失败返回 `return ErrTxClosed`（cursor.go:137）；Cursor.Delete: 失败返回 `return ErrTxNotWritable`（cursor.go:139）；Cursor.Delete: 失败返回 `return ErrIncompatibleValue`（cursor.go:145） |
| `Cursor.Delete` | `cursor.go:135` | 源码顺序：[主干] `c.keyValue`（cursor.go:142） → [主干] `c.node`（cursor.go:147） |
| `Cursor.Prev` | `cursor.go:85` | 条件分支：Cursor.Prev: 条件 `len(c.stack) == 0`（cursor.go:100）；Cursor.Prev: 条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:107） |
| `Cursor.Prev` | `cursor.go:85` | 循环：Cursor.Prev: 循环 `for i := len(c.stack) - 1; i >= 0; i--`（cursor.go:90） |
| `Cursor.Prev` | `cursor.go:85` | 失败路径：Cursor.Prev: 断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:86） |
| `Cursor.Prev` | `cursor.go:85` | 源码顺序：[状态写入] `elem.index --`（cursor.go:93） → [状态写入] `c.stack = c.stack[:i]`（cursor.go:96） → [主干] `c.last`（cursor.go:105） → [主干] `c.keyValue`（cursor.go:106） |
| `Cursor.seek` | `cursor.go:154` | 条件分支：Cursor.seek: 条件 `ref.index >= ref.count()`（cursor.go:163）；成立时调用 `ref.count`（cursor.go:163） |
| `Cursor.seek` | `cursor.go:154` | 失败路径：Cursor.seek: 断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:155） |
| `Cursor.seek` | `cursor.go:154` | 源码顺序：[状态写入] `c.stack = c.stack[:0]`（cursor.go:158） → [主干] `c.search`（cursor.go:159） → [主干] `c.keyValue`（cursor.go:168） |
| `Cursor.Next` | `cursor.go:73` | 条件分支：Cursor.Next: 条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:76） |
| `Cursor.Next` | `cursor.go:73` | 失败路径：Cursor.Next: 断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:74） |
| `Cursor.Next` | `cursor.go:73` | 源码顺序：[主干] `c.next`（cursor.go:75） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Cursor.keyValue` | `cursor.go:340` | 条件分支：Cursor.keyValue: 条件 `ref.count() == 0 \|\| ref.index >= ref.count()`（cursor.go:342）；成立时调用 `ref.count`（cursor.go:342）；Cursor.keyValue: 条件 `ref.node != nil`（cursor.go:347） |
| `Cursor.keyValue` | `cursor.go:340` | 源码顺序：[主干] `ref.page.leafPageElement`（cursor.go:353） → [主干] `elem.key`（cursor.go:354） → [主干] `elem.value`（cursor.go:354） |
| `Cursor.search` | `cursor.go:253` | 条件分支：Cursor.search: 条件 `p != nil && (p.flags&(branchPageFlag\|leafPageFlag)) == 0`（cursor.go:255）；成立时调用 `fmt.Sprintf`（cursor.go:256）；Cursor.search: 条件 `e.isLeaf()`（cursor.go:262）；成立时调用 `e.isLeaf`（cursor.go:262）、`c.nsearch`（cursor.go:263）；Cursor.search: 条件 `n != nil`（cursor.go:267）；成立时调用 `c.searchNode`（cursor.go:268） |
| `Cursor.search` | `cursor.go:253` | 失败路径：Cursor.search: 失败返回 `panic(fmt.Sprintf("invalid page type: %d: %x", p.id, p.flags))`（cursor.go:256） |
| `Cursor.search` | `cursor.go:253` | 源码顺序：[主干] `c.bucket.pageNode`（cursor.go:254） → [状态写入] `c.stack = append(c.stack, e)`（cursor.go:259） → [主干] `c.searchPage`（cursor.go:271） |
| `Cursor.node` | `cursor.go:358` | 条件分支：Cursor.node: 条件 `ref.node != nil && ref.isLeaf()`（cursor.go:362）；成立时调用 `ref.isLeaf`（cursor.go:362）；Cursor.node: 条件 `n == nil`（cursor.go:368）；成立时调用 `c.bucket.node`（cursor.go:369）；Cursor.node: 条件 `_, ref := range c.stack[:len(c.stack)-1]`（cursor.go:371） |
| `Cursor.node` | `cursor.go:358` | 循环：Cursor.node: 循环 `for _, ref := range c.stack[:len(c.stack)-1]`（cursor.go:371） |
| `Cursor.node` | `cursor.go:358` | 失败路径：Cursor.node: 断言 `_assert(len(c.stack) > 0, "accessing a node with a zero-length cursor stack")`（cursor.go:359）；Cursor.node: 断言 `_assert(!n.isLeaf, "expected branch node")`（cursor.go:372）；Cursor.node: 断言 `_assert(n.isLeaf, "expected leaf node")`（cursor.go:375） |
| `Cursor.searchPage` | `cursor.go:294` | 条件分支：Cursor.searchPage: 条件 `!exact && index > 0`（cursor.go:308）；Cursor.searchPage: 嵌套块内调用 `bytes.Compare`（cursor.go:302） |
| `Cursor.searchPage` | `cursor.go:294` | 源码顺序：[主干] `p.branchPageElements`（cursor.go:296） → [主干] `sort.Search`（cursor.go:299） → [状态写入] `c.stack[len(c.stack)-1].index = index`（cursor.go:311） → [主干] `c.search`（cursor.go:314） |
| `Cursor.nsearch` | `cursor.go:318` | 条件分支：Cursor.nsearch: 条件 `n != nil`（cursor.go:323）；成立时调用 `sort.Search`（cursor.go:324）、`bytes.Compare`（cursor.go:325）；Cursor.nsearch: 嵌套块内调用 `bytes.Compare`（cursor.go:334） |
| `Cursor.nsearch` | `cursor.go:318` | 源码顺序：[状态写入] `e.index = index`（cursor.go:327） → [主干] `p.leafPageElements`（cursor.go:332） → [主干] `sort.Search`（cursor.go:333） |
| `Cursor.searchNode` | `cursor.go:274` | 条件分支：Cursor.searchNode: 条件 `!exact && index > 0`（cursor.go:285）；Cursor.searchNode: 嵌套块内调用 `bytes.Compare`（cursor.go:279） |
| `Cursor.searchNode` | `cursor.go:274` | 源码顺序：[主干] `sort.Search`（cursor.go:276） → [状态写入] `c.stack[len(c.stack)-1].index = index`（cursor.go:288） → [主干] `c.search`（cursor.go:291） |

### 4.5.3 源码摘录

**`cursor.go:18-21`**

```go
// cursor.go:18-21
type Cursor struct {
	bucket *Bucket
	stack  []elemRef
}
```

## 4.6 模块版图

第4章覆盖 1 个包（bolt）中的 2 个核心单元、331 行实现；所在包规模是 `bolt`（4,541 行）。

核心单元集中在 `Cursor`、`elemRef`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；第4章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 4.7 核心类型

下表按规模列出 `bolt` 的前 2 个类型（第4章）。

### 4.7.1 `bolt`

`bolt` 的类型族以 `Cursor`、`elemRef` 为先导；

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `Cursor` | 314 | 7 | Cursor represents an iterator that can traverse over all key/value pairs in a bucket in sorted order. |
| `elemRef` | 17 | 0 | elemRef represents a reference to an element on a given page/node. |
<!-- /generated -->

## 4.8 关键 API 与源码坐标

<!-- generated:api -->

本章范围内共 7 个公开入口，分布在 1 个类型或函数中（全章 2 个单元，其中 1 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §4.8.3。

- `Cursor.Bucket()` — `cursor.go:24`
- `Cursor.Delete()` — `cursor.go:135`
- `Cursor.First()` — `cursor.go:31`
- `Cursor.Last()` — `cursor.go:55`
- `Cursor.Next()` — `cursor.go:73`
- `Cursor.Prev()` — `cursor.go:85`
<!-- /generated -->

### 4.8.1 公开单元分类

<!-- generated:type-list -->

下表按核心单元种类分开计数（类型 / 函数 / 常量）；公开入口数列与 §4.8.3 的入口清单一致。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 2 | 0 | 0 | 7 |
<!-- /generated -->

### 4.8.2 逐类导读

第4章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。

开始逐类阅读前，先看第4章的包级依赖方向。同包相邻类型可顺带对照。

- **`Cursor`**（类型，`bolt`）。规模：314 行、7 个公开方法，占包实现 7%，本章规模第 1。
- **`elemRef`**（类型，`bolt`）。规模：17 行、0 个公开方法，占包实现 0%，本章规模第 2。

### 4.8.3 源码坐标明细

<!-- generated:coords -->

本章范围内共 7 个公开入口，下表全部列出 7 项入口与源码坐标。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `Cursor.Bucket()` | `cursor.go:24` | Bucket returns the bucket that this cursor was created from |
| `Cursor.Delete()` | `cursor.go:135` | Delete removes the current key/value under the cursor from the bucket |
| `Cursor.First()` | `cursor.go:31` | First moves the cursor to the first item in the bucket and returns its key and value |
| `Cursor.Last()` | `cursor.go:55` | Last moves the cursor to the last item in the bucket and returns its key and value |
| `Cursor.Next()` | `cursor.go:73` | Next moves the cursor to the next item in the bucket and returns its key and value |
| `Cursor.Prev()` | `cursor.go:85` | Prev moves the cursor to the previous item in the bucket and returns its key and value |
| `Cursor.Seek()` | `cursor.go:117` | Seek moves the cursor to a given key and returns it |
<!-- /generated -->

#### 4.8.3.1 实质单元索引

<!-- generated:units -->

本章公开的实质单元共 1 个，逐项列出名称与源码坐标。

```text
<!-- 围栏 ch-4:Cursor-e133768c -->
`Cursor`（`bolt`，type） — `cursor.go:18`
```
<!-- /generated -->

### 4.8.4 失败路径

<!-- generated:failure -->

本章源码切片来自 `bolt` 1 个包共 9 条失败入口（panic 1 条、assert 8 条）。可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `assert` | assert | tx closed | `cursor.go:32` |
| `assert` | assert | tx closed | `cursor.go:56` |
| `assert` | assert | tx closed | `cursor.go:74` |
| `assert` | assert | tx closed | `cursor.go:86` |
| `assert` | assert | tx closed | `cursor.go:155` |
| `panic` | panic | invalid page type: %d: %x | `cursor.go:256` |
| `assert` | assert | accessing a node with a zero-length cursor stack | `cursor.go:359` |
| `assert` | assert | expected branch node | `cursor.go:372` |
| `assert` | assert | expected leaf node | `cursor.go:375` |
<!-- /generated -->

### 4.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 40 条可解析路径；按入口→落点去重并剔除异常工厂与纯工具类终点后为 33 条，实际列出 20 条。
按跳数降序下表最多列出 20 行，其余 13 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `Next` · `cursor.go:73` | `DB.page` · `db.go:792` | 5 | `db.go:792` | `Cursor.next`（`cursor.go:75`） → `Cursor.first`（`cursor.go:240`） → `Bucket.pageNode`（`cursor.go:187`） |
| `Seek` · `cursor.go:117` | `DB.page` · `db.go:792` | 5 | `db.go:792` | `Cursor.next`（`cursor.go:122`） → `Cursor.first`（`cursor.go:240`） → `Bucket.pageNode`（`cursor.go:187`） |
| `Prev` · `cursor.go:85` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.last`（`cursor.go:105`） → `Bucket.pageNode`（`cursor.go:208`） → `Tx.page`（`bucket.go:726`） |
| `next` · `cursor.go:218` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.first`（`cursor.go:240`） → `Bucket.pageNode`（`cursor.go:187`） → `Tx.page`（`bucket.go:726`） |
| `searchNode` · `cursor.go:274` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.search`（`cursor.go:291`） → `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `searchPage` · `cursor.go:294` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.search`（`cursor.go:314`） → `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `seek` · `cursor.go:154` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.search`（`cursor.go:159`） → `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `First` · `cursor.go:31` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:34`） → `Tx.page`（`bucket.go:726`） |
| `search` · `cursor.go:253` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `Last` · `cursor.go:55` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:58`） → `Tx.page`（`bucket.go:726`） |
| `first` · `cursor.go:172` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:187`） → `Tx.page`（`bucket.go:726`） |
| `last` · `cursor.go:193` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:208`） → `Tx.page`（`bucket.go:726`） |
| `Delete` · `cursor.go:135` | `_assert` · `db.go:1025` | 2 | `db.go:1025` | `Cursor.node`（`cursor.go:147`） |
| `Seek` · `cursor.go:117` | `_assert` · `db.go:1025` | 2 | `db.go:1025` | `Cursor.seek`（`cursor.go:118`） |
| `search` · `cursor.go:253` | `page.branchPageElements` · `page.go:77` | 2 | `page.go:77` | `Cursor.searchPage`（`cursor.go:271`） |
| `node`（第5章） · `cursor.go:358` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `Delete` · `cursor.go:135` | `Bucket.Writable` · `bucket.go:82` | 1 | `bucket.go:82` | — |
| `Delete` · `cursor.go:135` | `Cursor.keyValue` · `cursor.go:340` | 1 | `cursor.go:340` | — |
| `First` · `cursor.go:31` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `First` · `cursor.go:31` | `Cursor.keyValue` · `cursor.go:340` | 1 | `cursor.go:340` | — |
<!-- /generated -->

### 4.8.6 不变量

<!-- generated:invariants -->

本章源码切片来自 `bolt` 1 个包共 1 条不变量（注释 1 条）。注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`cursor.go:16` 是命中的一例）：
第4章下表只列检测到的条目，并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `You must reposition your cursor after mutating data.` | `cursor.go:16` |
<!-- /generated -->

## 4.9 阅读路径


1. 先读 `bolt` 的包入口说明与 `Cursor`，建立第4章的职责边界。
2. 再读 `Cursor` 的 7 个公开入口。确认它对标准库/外部包 `unsafe` 的调用与失败返回边界。
3. 最后按 §4.8 的坐标表补读 `bolt` 的其余实现，关注容量与失败路径。

第4章跨章衔接详见第5章《bolt｜node、page：基础支撑》。

## 4.10 依赖方向

第4章覆盖包的包级依赖与第1章所列相同，详见第1章。

## 4.11 常见误区

- **误区**（第4章）：把 0 个公开入口的 `elemRef` 当成没有实现的占位单元。
**为什么**：`elemRef` 仍有 17 行、声明于 cursor.go:380；第4章的类型表与调用路径表共 3 处引用它，它承担的是包内协作而非对外 API。

- **误区**（第4章）：把 `bolt` 的 4,541 行当成 `Cursor` 一个单元的实现量。
**为什么**：`Cursor` 只占包行数的 7%（314 行）；第4章另有 1 个候选单元，全包共 23 个生产文件。最大文件 `db.go` 为 1,037 行。

## 4.12 术语对照

第4章出现的专业术语与书末术语表的对应关系：

- **bolt**（第4章）：第 1、2、3、4、5 章主责源码包。包含 23 个生产文件、4,541 行实现，清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Bucket**（第4章）：第2章涉及的类型 `Bucket`。定义于 `bucket.go:36`，源码跨度 593 行（[术语表](back/glossary.md)）。
- **bucket**（第4章）：第2章涉及的类型 `bucket`。定义于 `bucket.go:56`，源码跨度 4 行（[术语表](back/glossary.md)）。
- **Cursor**（第4章）：第4章涉及的类型 `Cursor`。定义于 `cursor.go:18`，源码跨度 314 行（[术语表](back/glossary.md)）。
- **elemRef**（第4章）：第4章涉及的类型 `elemRef`。定义于 `cursor.go:380`，源码跨度 17 行（[术语表](back/glossary.md)）。
- **node**（第4章）：第5章涉及的类型 `node`。定义于 `node.go:11`，源码跨度 495 行（[术语表](back/glossary.md)）。
- **page**（第4章）：第5章涉及的类型 `page`。定义于 `page.go:30`，源码跨度 45 行；源码未附注释，按声明为类型，45 行、0 个公开入口（[术语表](back/glossary.md)）。
- **branchPageElement**（第4章）：第5章涉及的类型 `branchPageElement`。定义于 `page.go:97`，源码跨度 9 行（[术语表](back/glossary.md)）。

## 4.13 回顾与导航

### 4.13.1 本章小结

本章覆盖 1 个包中的 2 个核心单元（1 个文件、331 行），主干为 `bolt`；核心单元包括 `Cursor`（type，7 个公开入口）、`elemRef`（包内 type，无公开入口）；
主路径围绕机制 `Last`（`cursor.go:55`） 展开。
规模上，所属包 `bolt` 共 23 个生产文件、4,541 行，与 `Cursor`（7 个公开入口） 构成本章主干范围；记录项目内依赖 0 个、标准库/第三方导入 16 个。
- 关键入口与源码坐标见 §4.8；本章记录不变量 1 条、失败入口 9 条。
- 单元规模与源码注释职责在 §4.7 表格列出。

### 4.13.2 延伸思考

**1. 🟢★ 沿 `Next`（`cursor.go:73`）到 `DB.page`（`db.go:792`）的 5 跳调用：标出每一跳改变了哪个状态。**

> 提示：调用路径表在 §4.8；从 ``cursor.go:73`` 出发逐步核对调用点与落点坐标。
> 回顾：§4.8 的调用路径表

**2. 🟢★★ `elemRef` 有 17 行、0 个公开入口（cursor.go:380）：它从 `Cursor` 的哪些路径被调用，又为什么不算公开 API？**

> 提示：在 §4.7 找到 `elemRef` 的声明行与职责列，再对照 §4.8 的入口表。确认它作为包内类型/标识符的边界。
> 回顾：§4.7 的 `elemRef` 行

**3. 🔵★★★ `Cursor` 有 314 行，占它所在文件 `cursor.go`（400 行）的 78%：同文件其余实现承担什么职责？**

> 提示：对照 §4.7 的单元规模，再打开 `cursor.go` 核对同文件其余代码与 `Cursor` 的分工。
> 回顾：§4.7 的规模列

**4. 🟠★★★★ 以 `Cursor`（cursor.go:18，314 行、7 个公开入口）为入口：说明它与 `elemRef`（cursor.go:380，17 行）在 `bolt` 中各自负责什么，并给出调用方向。**

> 提示：先对照第4章 §4.7 中这两行的公开入口数差，再打开 cursor.go:18 核对谁调用谁。
> 回顾：§4.7 的 `Cursor` 行

### 4.13.3 阅读检查清单

第4章给出 5 条自查项，逐条确认后再进入下一章。

1. 对照 `elemRef`：结合 §4.7 的类型表说明 `Cursor` 的公开入口与这些单元之间的职责边界。

2. `elemRef` 有 17 行、0 个公开入口；它为什么仍出现在第4章的调用路径里，承担了哪些内部协作？

3. 沿 `Next`（`cursor.go:73`）到 `DB.page`（`db.go:792`）的 5 跳调用：指出哪一跳最容易越过 §4.8 的入口边界？

4. 能否说清 `Cursor`（cursor.go:18）的 7 个公开入口各自落在 `bolt` 的哪条源码路径上？

5. `bolt` 有 0 个项目内依赖、16 个外部/标准库导入（首项 `unsafe`）；改动 `Cursor` 的公开入口时，为什么外部导入仍要单列核对？

### 4.13.4 跨章索引

<!-- generated:cross-index -->

第4章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 4.13.5 延展阅读

- 第4章延伸阅读：详见第5章《bolt｜node、page：基础支撑》。
