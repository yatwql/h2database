# 第2章 bolt｜Bucket、BucketStats：基础支撑

> **本章导读**：第2章围绕《bolt｜Bucket、BucketStats：基础支撑》的机制与边界展开，覆盖 1 个包中的 22 个核心单元（2 个文件、656 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第2章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第2章 `bolt` 中本章 22 个单元的职责边界（2 个文件、656 行实现）
> - 说清第2章 `Bucket` 的 16 个公开入口（593 行实现）与它在 `bolt` 里的位置
> - 说清第2章 `BucketStats` 的 1 个公开入口（40 行实现）与它在 `bolt` 里的位置

先从 `bolt` 的 `Bucket` 入口看起：

```go
// bucket.go:72-74
func (b *Bucket) Tx() *Tx {
	return b.tx
}
```

## 2.1 机制总览


第2章《bolt｜Bucket、BucketStats：基础支撑》围绕 1 个包中的 22 个核心单元（2 个文件、656 行）展开。承载状态的核心类型包括 `Bucket`（`bucket.go:36`，593 行、16 个公开入口）；
共 7 个字段，如 `bucket`: *bucket、`tx`: *Tx、`buckets`: map[string]*Bucket；`page`: *page、
`rootNode`: *node、`nodes`: map[pgid]*node；`BucketStats`（`bucket.go:730`，40 行、1 个公开入口）；共 13 个字段，如 `BranchPageN`: int、
`BranchOverflowN`: int、`LeafPageN`: int；`LeafOverflowN`: int、`KeyN`: int、`Depth`: int；

`bucket`（`bucket.go:56`，4 行、0 个公开入口），是 4 行的包内类型声明（0 个公开方法）；bucket 作为字段与参数引用的内部类型，不构成对外 API 入口；共 2 个字段，如 `root`: pgid、
`sequence`: uint64。

第2章口径：调用路径记录数指所选源码文件内记录的入口→落点行数（含静态解析中断）。跳指跨函数调用边数；主干指入口顶层语句的调用步骤（实参求值单列）；分支指条件头与失败分支；落点指路径终点。

数据与控制流沿机制档案展开：机制 `Stats`（`bucket.go:398`）覆盖 21 个同簇入口；落点分布在 `Bucket` 的 `Cursor`等 4 个方法；`DB` 的 `page`；`_assert`（独立入口）；
另有 4 个落点（3 个实现单元）；入口→落点路径统计见 §2.8.5，主干步骤与失败分支见 §2.5.2。

风险侧不变量示例见 `bucket.go:382`：
「The provided function must not modify the bucket; this will result in undefined behavior.」（原文列于 §2.8.6 不变量表）；
失败入口示例 `bucket.go:710`：「inline bucket non-zero page access(2): %d != 0」（原文列于 §2.8.4 失败路径表）。


<!-- generated:architecture-map -->

如图 2-1 所示，本章 1 个源码包按职责分层。箭头标注包间依赖或文件间协作方向，先据此建立第2章的系统地图。

**图 2-1: 标注系统位置、协作方向与依赖边界**

```text
<!-- 围栏 ch-2:2-1 -->
系统地图与协作边界：
基础层 · 包 bolt（23 文件 · 4,541 行（本章 656 行））
  ┌──────────┐
  │ db.go    │
  │ 1,037 行 │
  └──────────┘
  ┌───────────────────────────────────────────────────────────────────────────┐
  │ bucket.go                                                                 │
  │ 6 个单元 · 777 行 · 公开入口 17 个                                        │
  │ Bucket、BucketStats、bucket、DefaultFillPercent、MaxKeySize、MaxValueSize │
  └───────────────────────────────────────────────────────────────────────────┘
  ┌──────────┐
  │ tx.go    │
  │ 686 行   │
  └──────────┘
  ┌──────────┐
  │ node.go  │
  │ 604 行   │
  └──────────┘
  ┌───────────┐
  │ cursor.go │
  │ 400 行    │
  └───────────┘
  ┌─────────────┐
  │ freelist.go │
  │ 252 行      │
  └─────────────┘
  另 17 个文件未列出（共 23 个文件）
  跨文件协作（按调用路径聚合，箭头为调用方向，数字为路径条数）：
  bucket.go ──10 条路径──▶ db.go：node → _assert（bucket.go:644）
  tx.go ──10 条路径──▶ bucket.go：Commit → Bucket.rebalance（tx.go:156）
  bucket.go ──3 条路径──▶ node.go：dereference → node.root（bucket.go:695）
  bucket.go ──1──▶ page.go：node → page.leafPageElement
  cursor.go ──1 条路径──▶ bucket.go：Delete → Bucket.Writable（cursor.go:138）
入向依赖 · 包 cmd/bolt（项目内调用方，依赖 `bolt`）
外部依赖见前文章节图示。

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：包行下缩进的方框为节选的源码文件（按行数排序），标注行数与核心单元；未列出的文件数见图内说明；
文件间箭头为跨文件协作（按调用路径聚合，数字为路径条数），包外箭头为项目内包依赖（数字为引用次数）

源码参考：bucket.go:644、bucket.go:695、cursor.go:138 等 4 处
<!-- 示意：系统地图与协作边界（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:data-model -->

如图 2-2 所示，3 个核心类型按调用协作关系排列。标注规模与公开入口数，帮助定位第2章的状态承载者。

**图 2-2: 梳理核心类型与协作关系**

```text
<!-- 围栏 ch-2:2-2 -->
核心类型与协作关系：
包 bolt（3）
┌────────────────────────┐  ┌──────────────────────┐  ┌─────────────────────┐
│ Bucket                 │  │ BucketStats          │  │ bucket              │
│ 593 行 · 16 个公开入口 │  │ 40 行 · 1 个公开入口 │  │ 4 行 · 0 个公开入口 │
│ bucket.go:36           │  │ bucket.go:730        │  │ bucket.go:56        │
└────────────────────────┘  └──────────────────────┘  └─────────────────────┘
字段引用类型：bucket: *bucket（bucket.go:37）、tx: *Tx（bucket.go:38）
  buckets: map[string]*Bucket（bucket.go:39）
  page: *page（bucket.go:40）、rootNode: *node（bucket.go:41）
  nodes: map[pgid]*node（bucket.go:42）
  root: pgid（bucket.go:57）

类型协作（箭头为可证源码调用点与字段类型边）：
  ├─   Bucket ──方法调用──▶ BucketStats（bucket.go:442）
  ├─   Bucket ──字段 tx──▶ Tx（bucket.go:38）
  ├─   Bucket ──方法调用──▶ Tx（bucket.go:488）
  ├─   Bucket ──字段 bucket──▶ bucket（bucket.go:37）
  ├─   Bucket ──字段 rootNode──▶ node（bucket.go:41）
  ├─   Bucket ──方法调用──▶ node（bucket.go:570）
  ├─   Bucket ──字段 page──▶ page（bucket.go:40）
  └─   Bucket ──字段 nodes──▶ pgid（bucket.go:42）
图例：字段＝字段类型边；方法调用＝可证调用点；方法引用＝调用协作者
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 2-3 所示，1 条关键调用路径按起止顺序列出。箭头区分主干步骤与条件分支，坐标可回查第2章源码。

**图 2-3: 梳理 Stats 主路径与条件分支**

```text
<!-- 围栏 ch-2:2-3 -->
Stats 主路径与条件分支：
入口：Stats（bucket.go:398）
  │ 顺序调用
  ▼ [第 1 步] b.forEachPage（bucket.go:405）
  │ 顺序调用
  ▼ [第 2 步] s.Add（bucket.go:475）

条件/失败分支（不进入主干）：共 1 处
  ├─ [仅条件路径进入（无调用）：b.root == 0] b.root == 0（bucket.go:402）
<!-- 示意：Stats 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 2.2 经典设计与风险要点

### 2.2.1 证据约束综述

<!-- longform:architecture -->

第2章涉及 1 个包中的 22 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `Bucket` 为主干（`bucket.go:36`，593 行、16 个公开入口）。`BucketStats` 为下一级支撑（`bucket.go:730`，40 行、1 个公开入口）。

`Bucket`（`bucket.go:36`）的字段模型：`bucket`: *bucket（`bucket.go:37`）；`tx`: *Tx（`bucket.go:38`）；
`buckets`: map[string]*Bucket（`bucket.go:39`）；`page`: *page（`bucket.go:40`）；
`rootNode`: *node（`bucket.go:41`）；`nodes`: map[pgid]*node（`bucket.go:42`）；共 7 项，其余见数据模型表；类型分布 *Tx 1 项、*bucket 1 项、
*node 1 项。*page 1 项、float64 1 项。map[pgid]*node 1 项。map[string]*Bucket 1 项。

`BucketStats`（`bucket.go:730`）的字段模型：`BranchPageN`: int（`bucket.go:732`）；`BranchOverflowN`: int（`bucket.go:733`）；
`LeafPageN`: int（`bucket.go:734`）；`LeafOverflowN`: int（`bucket.go:735`）；`KeyN`: int（`bucket.go:738`）；
`Depth`: int（`bucket.go:739`）；共 13 项，其余见数据模型表。

`bucket`（`bucket.go:56`）的字段模型：`root`: pgid（`bucket.go:57`）；`sequence`: uint64（`bucket.go:58`）；类型分布 pgid 1 项、uint64 1 项。

关键流程从 `Stats`（`bucket.go:398`）经 4 跳到 `DB.page`（`db.go:792`）。路径明细见 §2.3.2。

约束示例见 `bucket.go:48`：「This is non-persisted across transactions so it must be set in every Tx」；失败示例见 `bucket.go:219`：
「ErrTxClosed」；第2章共记录不变量 4 条、失败入口 21 条。

<!-- /longform:architecture -->

### 2.2.2 核心类型与证据坐标

- `Bucket`（`bolt`，type）：声明坐标 `bucket.go:36`。规模与公开入口见 §2.7 表。
- `BucketStats`（`bolt`，type）：声明坐标 `bucket.go:730`。规模与公开入口见 §2.7 表。
- `bucket`（`bolt`，type）：声明坐标 `bucket.go:56`。规模与公开入口见 §2.7 表；包内类型/标识符声明，无公开入口。

### 2.2.3 关键协作路径

- `free`（`bucket.go:676`）→ `DB.page`（`db.go:792`），5 跳。
- `Stats`（`bucket.go:398`）→ `DB.page`（`db.go:792`），4 跳。
- `forEachPageNode`（`bucket.go:493`）→ `DB.page`（`db.go:792`），4 跳。
- 其余路径的入口与落点见 §2.8.5，该节在表前核对总条数与未列条数。

<!-- generated:design-risks -->

### 2.2.4 设计约束与风险要点

- **依赖角色**：第2章`bolt`（基础层，被项目内包依赖 1 处）。
- **关键不变量**：坐标 `bucket.go:48`、`bucket.go:283`、`bucket.go:382`（见 §2.2.1）。
- **失败边界**：共 21 条，坐标 `bucket.go:219`、`bucket.go:221`、`bucket.go:230`。
<!-- /generated -->

### 2.2.5 源码摘录

以下摘录对应 `bucket.go:36-50`，用于核对实现与注释摘要是否一致：

`Bucket` 的`struct` 处如下：

```go
// bucket.go:36-50
type Bucket struct {
	*bucket
	tx       *Tx                // the associated transaction
	buckets  map[string]*Bucket // subbucket cache
	page     *page              // inline page reference
	rootNode *node              // materialized node for the root page.
	nodes    map[pgid]*node     // node cache

	// Sets the threshold for filling nodes when they split. By default,
	// the bucket will fill to 50% but it can be useful to increase this
	// amount if you know that your write workloads are mostly append-only.
	//
	// This is non-persisted across transactions so it must be set in every Tx.
	FillPercent float64
}
```

**`bucket.go:730-751`**

```go
// bucket.go:730-751
type BucketStats struct {
	// Page count statistics.
	BranchPageN     int // number of logical branch pages
	BranchOverflowN int // number of physical branch overflow pages
	LeafPageN       int // number of logical leaf pages
	LeafOverflowN   int // number of physical leaf overflow pages

	// Tree statistics.
	KeyN  int // number of keys/value pairs
	Depth int // number of levels in B+tree

	// Page size utilization.
	BranchAlloc int // bytes allocated for physical branch pages
	BranchInuse int // bytes actually used for branch data
	LeafAlloc   int // bytes allocated for physical leaf pages
	LeafInuse   int // bytes actually used for leaf data

	// Bucket statistics
	BucketN           int // total number of buckets including the top bucket
	InlineBucketN     int // total number on inlined buckets
	InlineBucketInuse int // bytes used for inlined buckets (also accounted for in LeafInuse)
}
```

**`bucket.go:56-59`**

```go
// bucket.go:56-59
type bucket struct {
	root     pgid   // page id of the bucket's root-level page
	sequence uint64 // monotonically incrementing, used by NextSequence()
}
```

## 2.3 关键流程与协作机制

第2章先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 2.3.1 机制综述

<!-- longform:flows -->

机制 `Stats`（`bucket.go:398`）再检查 条件 `b.root == 0`（`bucket.go:402`）源码未记录成立时的显式返回或调用，入口判断在主干之前。
主干步序与条件分支已在 §2.5.2 按源码顺序列出（见本章调用路径表），本节只补顺序因果。机制 `Stats`（`bucket.go:398`）的源码解析路径样本为 `Stats`（`bucket.go:398`）；
→ `Bucket.forEachPage`；→ `Tx.forEachPage`；→ `Tx.page`；→ `DB.page`（`db.go:792`）。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §2.3.2；清单共记录 41 条调用路径，入口与落点见 §2.8.5。调用方从这些入口进入 `Bucket` 所在实现单元。

不变量示例，见 §2.2.1 与 §2.8.6 不变量表（坐标 `bucket.go:48`、`bucket.go:283`、`bucket.go:382`）。失败入口，
见 §2.2.1 与 §2.8.4 失败路径表（坐标 `bucket.go:219`、`bucket.go:221`、`bucket.go:230`）。

<!-- /longform:flows -->

### 2.3.2 调用链与依赖证据

<!-- generated:flows-evidence -->

**代表性调用路径**

- `free`（`bucket.go:676`） → `Bucket.forEachPageNode` → `Bucket._forEachPageNode` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），5 跳
- `Stats`（`bucket.go:398`） → `Bucket.forEachPage` → `Tx.forEachPage` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `forEachPageNode`（`bucket.go:493`） → `Bucket._forEachPageNode` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `_forEachPageNode`（`bucket.go:502`） → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），3 跳
- `forEachPage`（`bucket.go:480`） → `Tx.forEachPage` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），3 跳
- `Bucket`（`bucket.go:103`） → `Bucket.openBucket` → `newBucket`（终点坐标 `bucket.go:62`），2 跳
- `CreateBucketIfNotExists`（`bucket.go:205`） → `Bucket.CreateBucket` → `Bucket.Cursor`（终点坐标 `bucket.go:89`），2 跳
- `NextSequence`（`bucket.go:362`） → `Bucket.node` → `_assert`（终点坐标 `db.go:1025`），2 跳

**跨单元被调证据**（第2章）

- `CreateBucketIfNotExists`（`tx.go:114`）→ `Bucket.Cursor`（`bucket.go:89`）。3 跳，调用点 `bucket.go:171`（跨单元被调）
- `Bucket`（`tx.go:100`）→ `Bucket.Cursor`（`bucket.go:89`）。2 跳，调用点 `bucket.go:111`（跨单元被调）
- `Commit`（`tx.go:144`）→ `Bucket.Cursor`（`bucket.go:89`）。2 跳，调用点 `bucket.go:553`（跨单元被调）
- `CreateBucket`（`tx.go:107`）→ `Bucket.Cursor`（`bucket.go:89`）。2 跳，调用点 `bucket.go:171`（跨单元被调）
- `DeleteBucket`（`tx.go:120`）→ `Bucket.Writable`（`bucket.go:82`）。2 跳，调用点 `bucket.go:220`（跨单元被调）
- `ForEach`（`tx.go:127`）→ `Bucket.Cursor`（`bucket.go:89`）。2 跳，调用点 `bucket.go:388`（跨单元被调）

**第2章机制调用链**

- 机制 `Stats`（`bucket.go:398`）：21 个同簇入口。落点包括 `Bucket` 的 `Cursor`等 4 个方法（`bucket.go:89`）；`DB` 的 `page`（`db.go:792`）；`_assert`（`db.go:1025`）（独立入口）；另有 4 个落点（3 个实现单元）。

**依赖协作关系**（第2章）

第2章记录的包级依赖与第1章所列相同，共 16 条（项目内 0 条、外部 16 条）；其中引用次数最高的是 `bolt` → `unsafe`。外部（标准库/第三方），11 次。

**流程约束与失败点**

- **调用路径**：第2章共 41 条，示例 `free` → `DB.page`（5 跳，`bucket.go:676` → `db.go:792`）
- **依赖协作**：第2章的依赖方向见“依赖方向”一节；
- **不变量**：第2章共记录 4 条，坐标 `bucket.go:48`、`bucket.go:283`、`bucket.go:382`
- **失败入口**：第2章共记录 21 条，坐标 `bucket.go:219`、`bucket.go:221`、`bucket.go:230`
<!-- /generated -->

### 2.3.3 源码摘录

**`Stats（bucket.go:398-404）`**

```go
// bucket.go:398-404
func (b *Bucket) Stats() BucketStats {
	var s, subStats BucketStats
	pageSize := b.tx.db.pageSize
	s.BucketN += 1
	if b.root == 0 {
		s.InlineBucketN += 1
	}
// ... 省略：其余 73 行未展示（完整块 bucket.go:398-477）
```

**`inlineable（bucket.go:586-608）`**

```go
// bucket.go:586-608
func (b *Bucket) inlineable() bool {
	var n = b.rootNode

	// Bucket must only contain a single leaf node.
	if n == nil || !n.isLeaf {
		return false
	}

	// Bucket is not inlineable if it contains subbuckets or if it goes beyond
	// our threshold for inline bucket size.
	var size = pageHeaderSize
	for _, inode := range n.inodes {
		size += leafPageElementSize + len(inode.key) + len(inode.value)

		if inode.flags&bucketLeafFlag != 0 {
			return false
		} else if size > b.maxInlineBucketSize() {
			return false
		}
	}

	return true
}
```

**`Bucket.Cursor（bucket.go:89-98）`**

```go
// bucket.go:89-98
func (b *Bucket) Cursor() *Cursor {
	// Update transaction statistics.
	b.tx.stats.CursorCount++

	// Allocate and return a cursor.
	return &Cursor{
		bucket: b,
		stack:  make([]elemRef, 0),
	}
}
```

## 2.4 经典设计与权衡

第2章围绕 3 个核心单元归纳机制链背后的经典设计选择、约束、代价与适用边界；依赖计数见“依赖方向”一节。

### 2.4.1 设计取舍综述

<!-- longform:tradeoffs -->

本章的经典设计取舍围绕 `Bucket`、`BucketStats`、`bucket` 展开。依据来自源码注释与失败分支。

`Stats` 要解决的是入口边界条件决定调用是否进入主干写入或收束流程。做法是把条件 `b.root == 0`（bucket.go:402）作为进入主干前的边界检查；必须满足的不变量是边界条件先于主干写入判断，命中时直接返回、
不进入主路径。否则缺少边界判断，本应提前返回的调用会继续写入或收束。坐标：`bucket.go:402`。

失败入口的 1 条断言围绕字段 `nodes`：`bucket.go:644`「nodes map expected」。在调用入口处直接以断言拒绝。

- **取舍结论**（`bucket.go:44`）：结论：Sets the threshold for filling nodes when they split。

- **约束注释**（`bucket.go:119`）：源码注释写明「Otherwise create a bucket and cache it.」。

- **约束注释**（`bucket.go:350`）：
源码注释写明「Materialize the root node if it hasn't been already so that the bucket will be saved during commit.」。

- **约束注释**（`bucket.go:703`）：
源码注释写明「pageNode returns the in-memory node, if it exists. Otherwise returns the underlying page.」。


<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 2.4.2 权衡与约束要点

- **核心单元**：`Bucket`（`bucket.go:36`）
- **依赖方向**：第2章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）
- **注释级取舍依据**：`bucket.go:44`「Sets the threshold for filling nodes when they split.」；
`bucket.go:119`「Otherwise create a bucket and cache it.」；
`bucket.go:194`
「Since subbuckets are not allowed on inline buckets, we need to dereference the inline page, if it exists.」。
- **关键不变量**：共 4 条，坐标 `bucket.go:48`、`bucket.go:283`、`bucket.go:382`。不变量表见 §2.8.6 不变量表
- **失败入口**：共 21 条，坐标 `bucket.go:219`、`bucket.go:221`、`bucket.go:230`
<!-- /generated -->

### 2.4.3 源码摘录

**`Bucket.Writable（bucket.go:82-84）`**

```go
// bucket.go:82-84
func (b *Bucket) Writable() bool {
	return b.tx.writable
}
```

**`Bucket.maxInlineBucketSize（bucket.go:611-613）`**

```go
// bucket.go:611-613
func (b *Bucket) maxInlineBucketSize() int {
	return b.tx.db.pageSize / 4
}
```

**`Bucket.write（bucket.go:616-630）`**

```go
// bucket.go:616-630
func (b *Bucket) write() []byte {
	// Allocate the appropriate size.
	var n = b.rootNode
	var value = make([]byte, bucketHeaderSize+n.size())

	// Write a bucket header.
	var bucket = (*bucket)(unsafe.Pointer(&value[0]))
	*bucket = *b.bucket

	// Convert byte slice to a fake page and write the root node.
	var p = (*page)(unsafe.Pointer(&value[bucketHeaderSize]))
	n.write(p)

	return value
}
```

## 2.5 深读要点

- `bolt` 占本章 100% 的包实现行数，公开单元 2 个；入口坐标见 §2.8。
- 第2章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `BucketStats` 有 1 个公开入口。

### 2.5.1 源码精读

`Bucket` 是类型，声明于 `bucket.go:36`。实现行 593 行（不含注释与空行），公开入口 16 个。源码记录的代表入口包括 `Bucket`、`CreateBucket`、
`CreateBucketIfNotExists` 等 16 个。字段共 7 项，按声明类型分布为 *Tx 1 项、*bucket 1 项、*node 1 项。
核心入口 `Stats` 的步骤链与条件分支已在 §2.5.2 展开（见本章调用路径表）；本节只保留单元级增量。

只读观测：限制与分支：`Get`（`bucket.go:263-265`）：“Returns a nil value if the key does not exist or if the key is a nested bucket.”；
“The returned value is only valid for the life of the transaction.”。共 6 项：
`Bucket.CreateBucketIfNotExists`（`bucket.go:205`
）语义为 “CreateBucketIfNotExists creates a new bucket if it doesn't already exist and returns a reference to it.”；

`Bucket.Get`（`bucket.go:266`）语义为 “Get retrieves the value for a key in the bucket.”；
`Bucket.Root`（`bucket.go:77`）语义为 “Root returns the root of the bucket.”；
`Bucket.Sequence`（`bucket.go:340`）语义为 “Sequence returns the current integer for the bucket without incrementing it.”；
`Bucket.Tx`（`bucket.go:72`）语义为 “Tx returns the tx of the bucket.”；

`Bucket.Writable`（`bucket.go:82`）语义为 “Writable returns whether the bucket is writable.”。

除核心入口外，其余公开入口行为见下（`Bucket` 共 16 个公开入口）。核心入口 `Bucket.Stats` 已在机制流程与事实表展开。这里只补充其余入口的边界。`Bucket.Bucket`（`bucket.go:103`）：
职责：Bucket retrieves a nested bucket by name.；参数 `name`，状态写入 1 处（`b.buckets[string(name)]`）。返回 `*Bucket`；失败/边界：
条件 `b.buckets != nil` 时返回 `child`（`bucket.go:104-106`）；
注释边界「Returns nil if the bucket does not exist.…」（`bucket.go:101`）。

`Bucket.CreateBucket`（`bucket.go:161`）：职责：
CreateBucket creates a new bucket at the given key and returns the new bucket.；参数 `key`，状态写入 1 处（`b.page`）。返回 `*Bucket`、
`error`；失败/边界：条件 `b.tx.db == nil` 时返回 `nil, ErrTxClosed`（`bucket.go:162-163`）；
条件 `!b.tx.writable` 时返回 `nil, ErrTxNotWritable`（`bucket.go:164-165`） 等 5 个失败/边界分支；
注释边界「Returns an error if the key already exists, if the bucket name is blank,…」（`bucket.go:159`）。

`Bucket.CreateBucketIfNotExists`（`bucket.go:205`）：职责：
CreateBucketIfNotExists creates a new bucket if it doesn't already exist and returns a reference to it.；参数 `key`，
返回 `*Bucket`、`error`；失败/边界：条件 `err != nil` 时返回 `nil, err`（`bucket.go:210`）；
注释边界「Returns an error if the bucket name is blank, or if the bucket name is too long.…」（`bucket.go:203`）。

`Bucket.Cursor`（`bucket.go:89`）：职责：Cursor creates a cursor associated with the bucket.；
状态写入 1 处（`b.tx.stats.CursorCount`）。返回 `*Cursor`；失败/边界：
注释边界「The cursor is only valid as long as the transaction is open.…」（`bucket.go:87`）。`Bucket.Delete`（`bucket.go:317`）：职责：
Delete removes a key from the bucket.；参数 `key`，返回 `error`；失败/边界：
条件 `b.tx.db == nil` 时返回 `ErrTxClosed`（`bucket.go:318-319`）；

条件 `!b.Writable()` 时返回 `ErrTxNotWritable`（`bucket.go:320-321`） 等 3 个失败/边界分支；
注释边界「If the key does not exist then nothing is done and a nil error is returned.…」（`bucket.go:315`）。
`Bucket.DeleteBucket`（`bucket.go:217`）：职责：DeleteBucket deletes a bucket at the given key.；参数 `key`，
状态写入 3 处（`b.buckets`、`child.nodes` 等），返回 `error`；失败/边界：条件 `b.tx.db == nil` 时返回 `ErrTxClosed`（`bucket.go:218-219`）；

条件 `!b.Writable()` 时返回 `ErrTxNotWritable`（`bucket.go:220-221`） 等 6 个失败/边界分支；
注释边界「Returns an error if the bucket does not exists,…」（`bucket.go:216`）。`Bucket.ForEach`（`bucket.go:384`）：职责：
ForEach executes a function for each key/value pair in a bucket.；参数 `fn`，返回 `error`；失败/边界：
条件 `b.tx.db == nil` 时返回 `ErrTxClosed`（`bucket.go:385-386`）；条件 `err != nil` 时返回 `err`（`bucket.go:391`）；

注释边界「If the provided function returns an error then the iteration is stopped and the…」（`bucket.go:381`）。
`Bucket.Get`（`bucket.go:266`）：职责：Get retrieves the value for a key in the bucket.；参数 `key`，返回 `[]byte`；失败/边界：
注释边界「Returns a nil value if the key does not exist or if the key is a nested bucket.…」（`bucket.go:264`）。

`Bucket.NextSequence`（`bucket.go:362`）：职责：NextSequence returns an autoincrementing integer for the bucket.；
状态写入 1 处（`b.bucket.sequence`）。返回 `uint64`、`error`；失败/边界：条件 `b.tx.db == nil` 时返回 `0, ErrTxClosed`（`bucket.go:363-364`）；
条件 `!b.Writable()` 时返回 `0, ErrTxNotWritable`（`bucket.go:365-366`）。`Bucket.Put`（`bucket.go:285`）：职责：
Put sets the value for a key in the bucket.；参数 `key`、`value`，返回 `error`；

失败/边界：条件 `b.tx.db == nil` 时返回 `ErrTxClosed`（`bucket.go:286-287`）；
条件 `!b.Writable()` 时返回 `ErrTxNotWritable`（`bucket.go:288-289`） 等 6 个失败/边界分支；
注释边界「If the key exist then its previous value will be overwritten.…」（`bucket.go:282`）。`Bucket.Root`（`bucket.go:77`）：职责：
Root returns the root of the bucket.；返回 `pgid`。

`Bucket.Sequence`（`bucket.go:340`）：职责：Sequence returns the current integer for the bucket without incrementing it.；
返回 `uint64`。`Bucket.SetSequence`（`bucket.go:343`）：职责：SetSequence updates the sequence number for the bucket.；参数 `v`，
状态写入 1 处（`b.bucket.sequence`），返回 `error`；失败/边界：条件 `b.tx.db == nil` 时返回 `ErrTxClosed`（`bucket.go:344-345`）；
条件 `!b.Writable()` 时返回 `ErrTxNotWritable`（`bucket.go:346-347`）。

`Bucket.Tx`（`bucket.go:72`）：职责：Tx returns the tx of the bucket.；返回 `*Tx`。`Bucket.Writable`（`bucket.go:82`）：职责：
Writable returns whether the bucket is writable.；返回 `bool`。

`BucketStats` 是类型，声明于 `bucket.go:730`。实现行 40 行（不含注释与空行），公开入口 1 个。源码记录的代表入口包括 `Add`。

其余公开入口的行为边界如下（共 1 个）：`BucketStats.Add`（`bucket.go:753`）：参数 `other`。状态写入 13 处（`s.BranchPageN`、`s.BranchOverflowN` 等）。

`bucket` 是类型，声明于 `bucket.go:56`。实现行 4 行（不含注释与空行），公开入口 0 个。字段共 2 项，按声明类型分布为 pgid 1 项、uint64 1 项。
bucket 是 4 行的包内类型/标识符声明（0 个公开方法）。

### 2.5.2 核心机制事实

`Bucket.spill`（`bucket.go:526`）的输入侧无参数；读取字段 `b.buckets`、`child.bucket`、`child.rootNode`、
`b.rootNode.pgid`（共 5 个，节选前 4 个）。主干上步骤 1 调用 `child.spill`（见 `bucket.go:537`）；
步骤 2 调用 `b.rootNode.spill`（见 `bucket.go:570`）；步骤 3 调用 `b.rootNode.root`。
状态变化写入 `*bucket` = *child.bucket（`bucket.go:544`）；再写 `b.rootNode` = `b.rootNode.root()`；再写 `b.root` = b.rootNode.pgid。

条件 `child.inlineable()`（见 `bucket.go:533`）成立时调用 `child.inlineable`、`child.free`；节选 2/9 个分支条件。
未列出的 7 个分支条件见核心机制事实表 `bucket.go:526` 行。`Bucket.spill` 落点为 `node.split`（另及 `Bucket.Cursor`、`node.root`）。同簇入口相关路径：路径 1：
`node.spill` → `node.split`；路径 2：`Bucket.Cursor`（`Bucket.spill` 条件分支直达）；路径 3：`node.root`（`Bucket.spill` 条件分支直达）；
`Bucket.spill` 的可解析路径有 3 条经过该入口或落点。`Bucket.spill` 代价与边界：主干 3 步、分支 9 个、3 写入、1 循环。

`BucketStats.Add` 输入侧接收参数 `other`（起于 `bucket.go:753`）；读取字段 `other.BranchPageN`、`other.BranchOverflowN`、
`other.LeafPageN`、`other.LeafOverflowN`（共 14 个，节选前 4 个）。状态变化写入 `s.BranchPageN` += other.BranchPageN（`bucket.go:754`）；
再写 `s.BranchOverflowN` += other.BranchOverflowN；再写 `s.LeafPageN` += other.LeafPageN；节选 3/13 项写入。
条件 `s.Depth < other.Depth`（见 `bucket.go:759`）。未列出的 10 项写入见核心机制事实表 `bucket.go:753` 行。

`BucketStats.Add` 代价与边界：主干 0 步、分支 1 个、13 写入、无循环。

`Bucket.free`（`bucket.go:676`）的输入侧无参数；读取字段 `b.tx`、`tx.meta.txid`。主干上步骤 1 调用 `b.forEachPageNode`（见 `bucket.go:682`）。
状态变化写入 `b.root` = 0（`bucket.go:689`）。条件 `b.root == 0`（见 `bucket.go:677`）。`Bucket.free` 代价与边界：主干 1 步、分支 1 个、1 写入、无循环。

`Bucket.rebalance`（`bucket.go:633`）的输入侧无参数；读取字段 `b.nodes`、`b.buckets`。`Bucket.rebalance`（`bucket.go:633`）无主干调用。
循环 `for _, n := range b.nodes` 时依次调用 `n.rebalance`（见 `bucket.go:635`）；
循环 `for _, child := range b.buckets` 时依次调用 `child.rebalance`（见 `bucket.go:638`）。
`Bucket.rebalance` 落点为 `Bucket.rebalance`。`Bucket.rebalance` 的可解析路径有 1 条经过该入口或落点。`Bucket.rebalance` 代价与边界：主干 0 步、
分支 0 个、0 写入、2 循环。

`Bucket.write`（`bucket.go:616`）的输入侧无参数；读取字段 `b.rootNode`、`b.bucket`。主干上实参求值 `n.size`（不计入步序）（见 `bucket.go:619`）；
步骤 1 调用 `n.write`(p)（见 `bucket.go:627`）。状态变化写入 `*bucket` = *b.bucket（`bucket.go:623`）。`Bucket.write` 落点为 `Bucket.write`。
`Bucket.write` 的可解析路径有 1 条经过该入口或落点。`Bucket.write` 代价与边界：主干 1 步、分支 0 个、1 写入、无循环。

`Bucket.DeleteBucket` 输入侧接收参数 `key`（起于 `bucket.go:217`）；读取字段 `b.tx.db`。主干上步骤 1 调用 `b.Cursor`（见 `bucket.go:225`）；
步骤 2 调用 `c.seek`(key)（见 `bucket.go:226`）；步骤 3 调用 `b.Bucket`(key)；步骤 4 调用 `child.ForEach`；节选 4/6 步。
状态变化写入 `b.buckets` delete() `delete(b.buckets, string(key))`（`bucket.go:250`）；再写 `child.nodes` = nil；
再写 `child.rootNode` = nil。条件 `b.tx.db == nil`（见 `bucket.go:218`）成立时返回 `ErrTxClosed`；

条件 `!b.Writable()` 成立时调用 `b.Writable`；节选 2/6 个分支条件。未列出的 2 步、4 个分支条件见核心机制事实表 `bucket.go:217` 行。
`Bucket.DeleteBucket` 落点为 `Bucket.Cursor`（另及 `Bucket.Writable`）。同簇入口相关路径：路径 1：`Bucket.Bucket` → `Bucket.Cursor`；路径 2：
`Bucket.Writable`（`Bucket.DeleteBucket` 条件分支直达）；`Bucket.DeleteBucket` 的可解析路径有 3 条经过该入口或落点。`Bucket.DeleteBucket` 代价与边界：
主干 6 步、分支 6 个、3 写入、无循环。

`Bucket.Delete` 输入侧接收参数 `key`（起于 `bucket.go:317`）；读取字段 `b.tx.db`。主干上步骤 1 调用 `b.Cursor`（见 `bucket.go:325`）；
步骤 2 调用 `c.seek`(key)（见 `bucket.go:326`）；步骤 3 调用 `c.node`。条件 `b.tx.db == nil`（见 `bucket.go:318`）成立时返回 `ErrTxClosed`；
节选 2/3 个分支条件。未列出的 1 个分支条件见核心机制事实表 `bucket.go:317` 行。`Bucket.Delete` 落点为 `Bucket.Writable`（另及 `Bucket.Cursor`）。同簇入口相关路径：
路径 1：`Bucket.Writable`（`Bucket.Delete` 条件分支直达）；

路径 2：`Bucket.Cursor`（`Bucket.Delete` 条件分支直达）；`Bucket.Delete` 的可解析路径有 2 条经过该入口或落点。`Bucket.Delete` 代价与边界：主干 3 步、
分支 3 个、0 写入、无循环。

`Bucket.Put` 输入侧接收参数 `key`、`value`（起于 `bucket.go:285`）；读取字段 `b.tx.db`。主干上步骤 1 调用 `b.Cursor`（见 `bucket.go:299`）；
步骤 2 调用 `c.seek`(key)（见 `bucket.go:300`）；步骤 3 调用 `c.node`。条件 `b.tx.db == nil`（见 `bucket.go:286`）成立时返回 `ErrTxClosed`；
节选 2/6 个分支条件。未列出的 4 个分支条件见核心机制事实表 `bucket.go:285` 行。`Bucket.Put` 落点为 `Bucket.Writable`（另及 `Bucket.Cursor`、`cloneBytes`）。
同簇入口相关路径：路径 1：`Bucket.Writable`（`Bucket.Put` 条件分支直达）；

路径 2：`Bucket.Cursor`（`Bucket.Put` 条件分支直达）；路径 3：`cloneBytes`（`Bucket.Put` 条件分支直达）；`Bucket.Put` 的可解析路径有 3 条经过该入口或落点。
`Bucket.Put` 代价与边界：主干 3 步、分支 6 个、0 写入、无循环。

`Bucket.NextSequence`（`bucket.go:362`）的输入侧无参数；读取字段 `b.tx.db`、`b.rootNode`、`b.root`。
状态变化写入 `b.bucket.sequence` ++（`bucket.go:376`）。条件 `b.tx.db == nil`（见 `bucket.go:363`）成立时返回 `0, ErrTxClosed`；
节选 2/3 个分支条件。未列出的 1 个分支条件见核心机制事实表 `bucket.go:362` 行。`Bucket.NextSequence` 落点为 `_assert`（另及 `Bucket.Writable`）。同簇入口相关路径：
路径 1：`Bucket.node` → `_assert`；路径 2：`Bucket.Writable`（`Bucket.NextSequence` 条件分支直达）；

`Bucket.NextSequence` 的可解析路径有 2 条经过该入口或落点。`Bucket.NextSequence` 代价与边界：主干 0 步、分支 3 个、1 写入、无循环。

`Bucket.openBucket` 输入侧接收参数 `value`（起于 `bucket.go:130`）；读取字段 `b.tx`、`b.tx.writable`、`child.root`。
状态变化写入 `child.bucket` = `&bucket{}`（`bucket.go:144`）；
再写 `*child.bucket` = `*(*bucket)(unsafe.Pointer(&value[0]))`；再写 `child.page` = 
`(*page)(unsafe.Pointer(&value[bucketHeaderSize]))`。条件 `unaligned`（见 `bucket.go:137`）成立时调用 `cloneBytes`(value)；
节选 2/4 个分支条件。未列出的 2 个分支条件见核心机制事实表 `bucket.go:130` 行。

`Bucket.openBucket` 落点为 `newBucket`（另及 `cloneBytes`）。同簇入口相关路径：路径 1：`newBucket`（`Bucket.openBucket` 条件分支直达）；路径 2：
`cloneBytes`（`Bucket.openBucket` 条件分支直达）；`Bucket.openBucket` 的可解析路径有 2 条经过该入口或落点。`Bucket.openBucket` 代价与边界：主干 0 步、
分支 4 个、3 写入、无循环。

| 类型 | 声明坐标 | 字段 | 类型 | 字段坐标 | 注释摘要 |
| --- | --- | --- | --- | --- | --- |
| `Bucket` | `bucket.go:36` | `bucket` | `*bucket` | `bucket.go:37` | — |
| `Bucket` | `bucket.go:36` | `tx` | `*Tx` | `bucket.go:38` | the associated transaction |
| `Bucket` | `bucket.go:36` | `buckets` | `map[string]*Bucket` | `bucket.go:39` | subbucket cache |
| `Bucket` | `bucket.go:36` | `page` | `*page` | `bucket.go:40` | inline page reference |
| `Bucket` | `bucket.go:36` | `rootNode` | `*node` | `bucket.go:41` | materialized node for the root page. |
| `Bucket` | `bucket.go:36` | `nodes` | `map[pgid]*node` | `bucket.go:42` | node cache |
| `Bucket` | `bucket.go:36` | `FillPercent` | `float64` | `bucket.go:49` | Sets the threshold for filling nodes when they split. By def |
| `BucketStats` | `bucket.go:730` | `BranchPageN` | `int` | `bucket.go:732` | number of logical branch pages |
| `BucketStats` | `bucket.go:730` | `BranchOverflowN` | `int` | `bucket.go:733` | number of physical branch overflow pages |
| `BucketStats` | `bucket.go:730` | `LeafPageN` | `int` | `bucket.go:734` | number of logical leaf pages |
| `BucketStats` | `bucket.go:730` | `LeafOverflowN` | `int` | `bucket.go:735` | number of physical leaf overflow pages |
| `BucketStats` | `bucket.go:730` | `KeyN` | `int` | `bucket.go:738` | number of keys/value pairs |
| `BucketStats` | `bucket.go:730` | `Depth` | `int` | `bucket.go:739` | number of levels in B+tree |
| `BucketStats` | `bucket.go:730` | `BranchAlloc` | `int` | `bucket.go:742` | bytes allocated for physical branch pages |
| `BucketStats` | `bucket.go:730` | `BranchInuse` | `int` | `bucket.go:743` | bytes actually used for branch data |
| `BucketStats` | `bucket.go:730` | `LeafAlloc` | `int` | `bucket.go:744` | bytes allocated for physical leaf pages |
| `BucketStats` | `bucket.go:730` | `LeafInuse` | `int` | `bucket.go:745` | bytes actually used for leaf data |
| `BucketStats` | `bucket.go:730` | `BucketN` | `int` | `bucket.go:748` | total number of buckets including the top bucket |
| `BucketStats` | `bucket.go:730` | `InlineBucketN` | `int` | `bucket.go:749` | total number on inlined buckets |
| `BucketStats` | `bucket.go:730` | `InlineBucketInuse` | `int` | `bucket.go:750` | bytes used for inlined buckets (also accounted for in LeafIn |
| `bucket` | `bucket.go:56` | `root` | `pgid` | `bucket.go:57` | page id of the bucket's root-level page |
| `bucket` | `bucket.go:56` | `sequence` | `uint64` | `bucket.go:58` | monotonically incrementing, used by NextSequence() |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Stats` | `bucket.go:398` | 条件分支：<br>条件 `b.root == 0`（bucket.go:402）；<br>嵌套块内调用 `p.leafPageElement`（bucket.go:421）；<br>嵌套块内调用 `p.leafPageElement`（bucket.go:438）；<br>嵌套块内调用 `subStats.Add`（bucket.go:442）；<br>嵌套块内调用 `b.openBucket`（bucket.go:442）；<br>嵌套块内调用 `e.value`（bucket.go:442）；<br>嵌套块内调用 `p.branchPageElement`（bucket.go:448）；<br>循环：<br>`for i := uint16(0); i < p.count; i++ {`（bucket.go:437）；<br>源码顺序：<br>[状态写入] `s.BucketN += 1`（bucket.go:401） →<br>[状态写入] `s.InlineBucketN += 1`（bucket.go:403） →<br>[主干] `b.forEachPage`（bucket.go:405） →<br>[状态写入] `s.KeyN += int(p.count)`（bucket.go:407） →<br>[状态写入] `s.InlineBucketInuse += used`（bucket.go:427） →<br>[状态写入] `s.LeafPageN ++`（bucket.go:430） →<br>[状态写入] `s.LeafInuse += used`（bucket.go:431） →<br>[状态写入] `s.LeafOverflowN += int(p.overflow)`（bucket.go:432） →<br>[状态写入] `s.BranchPageN ++`（bucket.go:447） →<br>[状态写入] `s.BranchInuse += used`（bucket.go:458） →<br>[状态写入] `s.BranchOverflowN += int(p.overflow)`（bucket.go:459） →<br>[状态写入] `s.Depth = (depth + 1)`（bucket.go:464） →<br>[状态写入] `s.BranchAlloc = (s.BranchPageN + s.BranchOverflowN) * pageSize`（bucket.go:469） →<br>[状态写入] `s.LeafAlloc = (s.LeafPageN + s.LeafOverflowN) * pageSize`（bucket.go:470） →<br>[状态写入] `s.Depth += subStats.Depth`（bucket.go:473） →<br>[主干] `s.Add`(subStats)（bucket.go:475） |
| `Bucket.spill` | `bucket.go:526` | 条件分支：<br>条件 `child.inlineable()`（bucket.go:533）；成立时调用 `child.inlineable`（bucket.go:533）、`child.free`（bucket.go:534）、`child.write`（bucket.go:535）；<br>条件 `else`（bucket.go:536）；成立时调用 `unsafe.Sizeof`(bucket{})（bucket.go:542）；<br>条件 `err != nil`（bucket.go:537）；<br>条件 `child.rootNode == nil`（bucket.go:548）；<br>条件 `!bytes.Equal([]byte(name), k)`（bucket.go:555）；成立时调用 `bytes.Equal`([]byte(name), k)（bucket.go:555）、`fmt.Sprintf`("misplaced bucket header: %x…", []byte(name), k)（bucket.go:556）；<br>条件 `flags&bucketLeafFlag == 0`（bucket.go:558）；成立时调用 `fmt.Sprintf`("unexpected bucket header fl…", flags)（bucket.go:559）；<br>条件 `b.rootNode == nil`（bucket.go:565）；<br>条件 `err != nil`（bucket.go:570）；<br>条件 `b.rootNode.pgid >= b.tx.meta.pgid`（bucket.go:576）；成立时调用 `fmt.Sprintf`("pgid (%d) above high water …", b.rootNode.pgid, b.tx.meta.pgid)（bucket.go:577）、`pgid`(%d)（bucket.go:577）；<br>循环：<br>`for name, child := range b.buckets`（bucket.go:528）；<br>失败路径：<br>失败返回 `return err`（bucket.go:538、bucket.go:571）；<br>失败返回 `panic(fmt.Sprintf("misplaced bucket header: %x -> %x", []byte(name), k))`（bucket.go:556）；<br>失败返回 `panic(fmt.Sprintf("unexpected bucket header flag: %x", flags))`（bucket.go:559）；<br>失败返回 `panic(fmt.Sprintf("pgid (%d) above high water mark (%d)", b.rootNode.pgid, b.tx.meta.pgid))`（bucket.go:577）；<br>恢复/清理：<br>当 `child.inlineable()` 成立时，调用 `child.free`（bucket.go:534）；<br>源码顺序：<br>[持久化] `child.spill`（bucket.go:537） →<br>[状态写入] `*bucket = *child.bucket`（bucket.go:544） →<br>[持久化] `b.rootNode.spill`（bucket.go:570） →<br>[主干] `b.rootNode.root`（bucket.go:573） →<br>[状态写入] `b.rootNode = b.rootNode.root()`（bucket.go:573） →<br>[状态写入] `b.root = b.rootNode.pgid`（bucket.go:579） |
| `BucketStats.Add` | `bucket.go:753` | 条件分支：<br>条件 `s.Depth < other.Depth`（bucket.go:759）；<br>源码顺序：<br>[状态写入] `s.BranchPageN += other.BranchPageN`（bucket.go:754） →<br>[状态写入] `s.BranchOverflowN += other.BranchOverflowN`（bucket.go:755） →<br>[状态写入] `s.LeafPageN += other.LeafPageN`（bucket.go:756） →<br>[状态写入] `s.LeafOverflowN += other.LeafOverflowN`（bucket.go:757） →<br>[状态写入] `s.KeyN += other.KeyN`（bucket.go:758） →<br>[状态写入] `s.Depth = other.Depth`（bucket.go:760） →<br>概要：对 7 个字段逐项累加（`bucket.go:762-769`），模式为 `s.<字段> += other.<字段>`（7 项状态写入合并） |
| `Bucket.free` | `bucket.go:676` | 条件分支：<br>条件 `b.root == 0`（bucket.go:677）；<br>嵌套块内调用 `tx.db.freelist.free`（bucket.go:684）；<br>嵌套块内调用 `n.free`（bucket.go:686）；<br>恢复/清理：<br>分支内调用 `tx.db.freelist.free`(tx.meta.txid, p)（bucket.go:684）；<br>分支内调用 `n.free`（bucket.go:686）；<br>源码顺序：<br>[主干] `b.forEachPageNode`（bucket.go:682） →<br>[状态写入] `b.root = 0`（bucket.go:689） |
| `Bucket.rebalance` | `bucket.go:633` | 循环：<br>`for _, n := range b.nodes`（bucket.go:634）；<br>`for _, child := range b.buckets`（bucket.go:637）； |
| `Bucket.write` | `bucket.go:616` | 源码顺序：<br>[实参求值] `n.size`（bucket.go:619） →<br>[状态写入] `*bucket = *b.bucket`（bucket.go:623） →<br>[持久化] `n.write`(p)（bucket.go:627） |
| `Bucket.DeleteBucket` | `bucket.go:217` | 条件分支：<br>条件 `b.tx.db == nil`（bucket.go:218）；<br>条件 `!b.Writable()`（bucket.go:220）；成立时调用 `b.Writable`（bucket.go:220）；<br>条件 `!bytes.Equal(key, k)`（bucket.go:229）；成立时调用 `bytes.Equal`(key, k)（bucket.go:229）；<br>条件 `(flags & bucketLeafFlag) == 0`（bucket.go:231）；<br>条件 `err != nil`（bucket.go:239）；<br>条件 `err != nil`（bucket.go:245）；<br>嵌套块内调用 `child.DeleteBucket`（bucket.go:239）；<br>失败路径：<br>失败返回 `return ErrTxClosed`（bucket.go:219）；<br>失败返回 `return ErrTxNotWritable`（bucket.go:221）；<br>失败返回 `return ErrBucketNotFound`（bucket.go:230）；<br>失败返回 `return ErrIncompatibleValue`（bucket.go:232）；<br>失败返回 `return fmt.Errorf("delete bucket: %s", err)`（bucket.go:240）；<br>失败返回 `return err`（bucket.go:246）；<br>源码顺序：<br>[主干] `b.Cursor`（bucket.go:225） →<br>[主干] `c.seek`(key)（bucket.go:226） →<br>[主干] `b.Bucket`(key)（bucket.go:236） →<br>[主干] `child.ForEach`（bucket.go:237） →<br>[状态写入] `b.buckets delete() delete(b.buckets, string(key))`（bucket.go:250） →<br>[状态写入] `child.nodes = nil`（bucket.go:253） →<br>[状态写入] `child.rootNode = nil`（bucket.go:254） →<br>[主干] `child.free`（bucket.go:255） →<br>[主干] `c.node`（bucket.go:258） |
| `Bucket.Delete` | `bucket.go:317` | 条件分支：<br>条件 `b.tx.db == nil`（bucket.go:318）；<br>条件 `!b.Writable()`（bucket.go:320）；成立时调用 `b.Writable`（bucket.go:320）；<br>条件 `(flags & bucketLeafFlag) != 0`（bucket.go:329）；<br>失败路径：<br>失败返回 `return ErrTxClosed`（bucket.go:319）；<br>失败返回 `return ErrTxNotWritable`（bucket.go:321）；<br>失败返回 `return ErrIncompatibleValue`（bucket.go:330）；<br>源码顺序：<br>[主干] `b.Cursor`（bucket.go:325） →<br>[主干] `c.seek`(key)（bucket.go:326） →<br>[主干] `c.node`（bucket.go:334） |
| `Bucket.Put` | `bucket.go:285` | 条件分支：<br>条件 `b.tx.db == nil`（bucket.go:286）；<br>条件 `!b.Writable()`（bucket.go:288）；成立时调用 `b.Writable`（bucket.go:288）；<br>条件 `len(key) == 0`（bucket.go:290）；<br>条件 `len(key) > MaxKeySize`（bucket.go:292）；<br>条件 `int64(len(value)) > MaxValueSize`（bucket.go:294）；<br>条件 `bytes.Equal(key, k) && (flags&bucketLeafFlag) != 0`（bucket.go:303）；成立时调用 `bytes.Equal`(key, k)（bucket.go:303）；<br>失败路径：<br>失败返回 `return ErrTxClosed`（bucket.go:287）；<br>失败返回 `return ErrTxNotWritable`（bucket.go:289）；<br>失败返回 `return ErrKeyRequired`（bucket.go:291）；<br>失败返回 `return ErrKeyTooLarge`（bucket.go:293）；<br>失败返回 `return ErrValueTooLarge`（bucket.go:295）；<br>失败返回 `return ErrIncompatibleValue`（bucket.go:304）；<br>源码顺序：<br>[主干] `b.Cursor`（bucket.go:299） →<br>[主干] `c.seek`(key)（bucket.go:300） →<br>[主干] `c.node`（bucket.go:309） |
| `Bucket.NextSequence` | `bucket.go:362` | 条件分支：<br>条件 `b.tx.db == nil`（bucket.go:363）；<br>条件 `!b.Writable()`（bucket.go:365）；成立时调用 `b.Writable`（bucket.go:365）；<br>条件 `b.rootNode == nil`（bucket.go:371）；成立时调用 `b.node`(b.root, nil)（bucket.go:372）；<br>失败路径：<br>失败返回 `return 0, ErrTxClosed`（bucket.go:364）；<br>失败返回 `return 0, ErrTxNotWritable`（bucket.go:366）；<br>源码顺序：<br>[状态写入] `b.bucket.sequence ++`（bucket.go:376） |
| `Bucket.openBucket` | `bucket.go:130` | 条件分支：<br>条件 `unaligned`（bucket.go:137）；成立时调用 `cloneBytes`(value)（bucket.go:138）；<br>条件 `b.tx.writable && !unaligned`（bucket.go:143）；<br>条件 `else`（bucket.go:146）；<br>条件 `child.root == 0`（bucket.go:151）；<br>源码顺序：<br>[状态写入] `child.bucket = &bucket{}`（bucket.go:144） →<br>[状态写入] `*child.bucket = *(*bucket)(unsafe.Pointer(&value[0]))`（bucket.go:145） →<br>[状态写入] `child.page = (*page)(unsafe.Pointer(&value[bucketHeaderSize]))`（bucket.go:152） |
| `Bucket.Get` | `bucket.go:266` | 条件分支：<br>条件 `(flags & bucketLeafFlag) != 0`（bucket.go:270）；<br>条件 `!bytes.Equal(key, k)`（bucket.go:275）；成立时调用 `bytes.Equal`(key, k)（bucket.go:275）；<br>源码顺序：<br>[主干] `b.Cursor`（bucket.go:267） |
| `Bucket.Cursor` | `bucket.go:89` | 源码顺序：<br>[状态写入] `b.tx.stats.CursorCount ++`（bucket.go:91） |
| `Bucket.forEachPageNode` | `bucket.go:493` | 条件分支：<br>条件 `b.page != nil`（bucket.go:495）；成立时调用 `fn`(b.page, nil, 0)（bucket.go:496）；<br>源码顺序：<br>[主干] `b._forEachPageNode`(b.root, 0, fn)（bucket.go:499） |
| `Bucket.Bucket` | `bucket.go:103` | 条件分支：<br>条件 `b.buckets != nil`（bucket.go:104）；<br>条件 `!bytes.Equal(name, k) \|\| (flags&bucketLeafFlag) == 0`（bucket.go:115）；成立时调用 `bytes.Equal`(name, k)（bucket.go:115）；<br>条件 `b.buckets != nil`（bucket.go:121）；<br>源码顺序：<br>[主干] `b.Cursor`（bucket.go:111） →<br>[主干] `c.seek`(name)（bucket.go:112） →<br>[主干] `b.openBucket`(v)（bucket.go:120） →<br>[状态写入] `b.buckets[string(name)] = child`（bucket.go:122） |
| `Bucket.node` | `bucket.go:643` | 条件分支：<br>条件 `n != nil`（bucket.go:647）；<br>条件 `parent == nil`（bucket.go:653）；<br>条件 `else`（bucket.go:655）；<br>条件 `p == nil`（bucket.go:661）；成立时调用 `b.tx.page`(pgid)（bucket.go:662）；<br>失败路径：<br>断言 `_assert(b.nodes != nil, "nodes map expected")`（bucket.go:644）；<br>源码顺序：<br>[状态写入] `b.rootNode = n`（bucket.go:654） →<br>[状态写入] `parent.children = append(parent.children, n)`（bucket.go:656） →<br>[主干] `n.read`(p)（bucket.go:666） →<br>[状态写入] `b.nodes[pgid] = n`（bucket.go:667） →<br>[状态写入] `b.tx.stats.NodeCount ++`（bucket.go:670） |
| `Bucket._forEachPageNode` | `bucket.go:502` | 条件分支：<br>条件 `p != nil`（bucket.go:509）；成立时调用 `p.branchPageElement`(uint16(i))（bucket.go:512）、`b._forEachPageNode`(elem.pgid, depth+1, fn)（bucket.go:513）；<br>条件 `else`（bucket.go:516）；成立时调用 `b._forEachPageNode`(inode.pgid, depth+1, fn)（bucket.go:519）；<br>循环：<br>`for i := 0; i < int(p.count); i++ {`（bucket.go:511）；<br>`for _, inode := range n.inodes {`（bucket.go:518）；<br>源码顺序：<br>[主干] `b.pageNode`(pgid)（bucket.go:503） |
| `Bucket.pageNode` | `bucket.go:705` | 条件分支：<br>条件 `b.root == 0`（bucket.go:708）；成立时调用 `fmt.Sprintf`("inline bucket non-zero page…", id)（bucket.go:710）；<br>条件 `id != 0`（bucket.go:709）；<br>条件 `b.nodes != nil`（bucket.go:719）；<br>失败路径：<br>失败返回 `panic(fmt.Sprintf("inline bucket non-zero page access(2): %d != 0", id))`（bucket.go:710）；<br>源码顺序：<br>[主干] `b.tx.page`(id)（bucket.go:726） |

## 2.6 模块版图

第2章覆盖 1 个包（bolt）中的 22 个核心单元、656 行实现；所在包规模是 `bolt`（4,541 行）。（所选单元所在 2 个文件共 848 行；所选单元的实现行合计 656，不含注释与空行，逐单元行数见类型表。）

核心单元集中在 `Bucket`、`BucketStats`、`bucket`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；第2章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 2.7 核心类型

下表按行数列出本章选入的 3 个类型，规模按所选单元计（第2章）。

### 2.7.1 `bolt`

`bolt` 的类型族以 `Bucket`、`BucketStats` 为先导；

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `Bucket` | 593 | 16 | Bucket represents a collection of key/value pairs inside the database. |
| `BucketStats` | 40 | 1 | BucketStats records statistics about resources used by a bucket. |
| `bucket` | 4 | 0 | bucket represents the on-file representation of a bucket. |
<!-- /generated -->

<!-- generated:constants-1 -->

| 常量/错误变量 | 行数 | 职责 |
| --- | --- | --- |
| `DefaultFillPercent` | 1 | DefaultFillPercent is the percentage that split pages are filled. |
| `ErrBucketExists` | 1 | ErrBucketExists is returned when creating a bucket that already exists. |
| `ErrBucketNameRequired` | 1 | ErrBucketNameRequired is returned when creating a bucket with a blank name. |
<!-- /generated -->

本章 `bolt` 共记录 22 个单元（类型 3、函数 0、常量 19）；表内列出前 6 个，其余 16 个为 `ErrBucketNotFound`、`ErrChecksum`、`ErrDatabaseNotOpen`、
`ErrDatabaseOpen`、`ErrDatabaseReadOnly`、`ErrIncompatibleValue`、`ErrInvalid` 等 16 个。

## 2.8 关键 API 与源码坐标

<!-- generated:api -->

本章范围内共 17 个公开入口，分布在 2 个类型或函数中（全章 22 个单元，其中 20 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §2.8.3。

- `Bucket.Bucket()` — `bucket.go:103`
- `Bucket.CreateBucket()` — `bucket.go:161`
- `Bucket.CreateBucketIfNotExists()` — `bucket.go:205`
- `Bucket.Cursor()` — `bucket.go:89`
- `Bucket.Delete()` — `bucket.go:317`
- `Bucket.DeleteBucket()` — `bucket.go:217`
<!-- /generated -->

### 2.8.1 公开单元分类

<!-- generated:type-list -->

公开入口数列与 §2.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 3 | 0 | 19 | 17 |
<!-- /generated -->

### 2.8.2 逐类导读

第2章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。

开始逐类阅读前，先看第2章的包级依赖方向。同包相邻类型可顺带对照。

- **`Bucket`**（类型，`bolt`）。规模：593 行、16 个公开方法，占包实现 13%，本章规模第 1。
- **`BucketStats`**（类型，`bolt`）。规模：40 行、1 个公开方法，占包实现 1%，本章规模第 2。
- **`bucket`**（类型，`bolt`）。规模：4 行、0 个公开方法，占包实现 0%，本章规模第 3。
- **`DefaultFillPercent`**（常量，`bolt`）。规模：1 行、0 个公开入口，占包实现 0%，本章规模第 4。
- **`ErrBucketExists`**（常量，`bolt`）。规模：1 行、0 个公开入口，占包实现 0%，本章规模第 5。
- **`ErrBucketNameRequired`**（常量，`bolt`）。规模：1 行、0 个公开入口，占包实现 0%，本章规模第 6。
- **`ErrBucketNotFound`**（常量，`bolt`）。规模：1 行、0 个公开入口，占包实现 0%，本章规模第 7。
- **`ErrChecksum`**（常量，`bolt`）。规模：1 行、0 个公开入口，占包实现 0%，本章规模第 8。

### 2.8.3 源码坐标明细

<!-- generated:coords -->

本章范围内共 17 个公开入口，下表全部列出 17 项入口与源码坐标。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `Bucket.Bucket()` | `bucket.go:103` | Bucket retrieves a nested bucket by name |
| `Bucket.CreateBucket()` | `bucket.go:161` | CreateBucket creates a new bucket at the given key and returns the new bucket |
| `Bucket.CreateBucketIfNotExists()` | `bucket.go:205` | CreateBucketIfNotExists creates a new bucket if it doesn't already exist and returns a… |
| `Bucket.Cursor()` | `bucket.go:89` | Cursor creates a cursor associated with the bucket |
| `Bucket.Delete()` | `bucket.go:317` | Delete removes a key from the bucket |
| `Bucket.DeleteBucket()` | `bucket.go:217` | DeleteBucket deletes a bucket at the given key |
| `Bucket.ForEach()` | `bucket.go:384` | ForEach executes a function for each key/value pair in a bucket |
| `Bucket.Get()` | `bucket.go:266` | Get retrieves the value for a key in the bucket |
| `Bucket.NextSequence()` | `bucket.go:362` | NextSequence returns an autoincrementing integer for the bucket |
| `Bucket.Put()` | `bucket.go:285` | Put sets the value for a key in the bucket |
| `Bucket.Root()` | `bucket.go:77` | Root returns the root of the bucket |
| `Bucket.Sequence()` | `bucket.go:340` | Sequence returns the current integer for the bucket without incrementing it |
| `Bucket.SetSequence()` | `bucket.go:343` | SetSequence updates the sequence number for the bucket |
| `Bucket.Stats()` | `bucket.go:398` | Stat returns stats on a bucket |
| `Bucket.Tx()` | `bucket.go:72` | Tx returns the tx of the bucket |
| `Bucket.Writable()` | `bucket.go:82` | Writable returns whether the bucket is writable |
| `BucketStats.Add()` | `bucket.go:753` | 公开入口（源码未附职责注释） |
<!-- /generated -->

#### 2.8.3.1 实质单元索引

<!-- generated:units -->

第2章公开的实质单元共 2 个，逐项列出名称与源码坐标。

```text
<!-- 围栏 ch-2:Bucket-fcac93ef -->
`Bucket`（`bolt`，type） — `bucket.go:36`
`BucketStats`（`bolt`，type） — `bucket.go:730`
```
<!-- /generated -->

### 2.8.4 失败路径

<!-- generated:failure -->

本章源码切片来自 `bolt` 1 个包共 21 条失败入口（panic 4 条、assert 1 条、error 16 条）。可恢复的错误返回见机制事实表。下表最多列出 20 行、按包轮流取行（包内按源码顺序）。
`bolt`（20 条）；其余 1 条不在表内。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `error` | error | ErrTxClosed | `bucket.go:219` |
| `error` | error | ErrTxNotWritable | `bucket.go:221` |
| `error` | error | ErrBucketNotFound | `bucket.go:230` |
| `error` | error | ErrIncompatibleValue | `bucket.go:232` |
| `error` | error | ErrTxClosed | `bucket.go:287` |
| `error` | error | ErrTxNotWritable | `bucket.go:289` |
| `error` | error | ErrKeyRequired | `bucket.go:291` |
| `error` | error | ErrKeyTooLarge | `bucket.go:293` |
| `error` | error | ErrValueTooLarge | `bucket.go:295` |
| `error` | error | ErrIncompatibleValue | `bucket.go:304` |
| `error` | error | ErrTxClosed | `bucket.go:319` |
| `error` | error | ErrTxNotWritable | `bucket.go:321` |
| `error` | error | ErrIncompatibleValue | `bucket.go:330` |
| `error` | error | ErrTxClosed | `bucket.go:345` |
| `error` | error | ErrTxNotWritable | `bucket.go:347` |
| `error` | error | ErrTxClosed | `bucket.go:386` |
| `panic` | panic | misplaced bucket header: %x -> %x | `bucket.go:556` |
| `panic` | panic | unexpected bucket header flag: %x | `bucket.go:559` |
| `panic` | panic | pgid (%d) above high water mark (%d) | `bucket.go:577` |
| `assert` | assert | nodes map expected | `bucket.go:644` |
<!-- /generated -->

### 2.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 41 条调用路径（其中可解析 41 条）：按入口→落点去重并剔除异常工厂与纯工具类终点后保留 37 条（剔除 4 条，含重复组合与静态解析中断）；下表按跳数降序列出 20 条，另有 17 条未列。
第2章按跳数降序下表最多列出 20 行，其余 17 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `free` · `bucket.go:676` | `DB.page` · `db.go:792` | 5 | `db.go:792` | `Bucket.forEachPageNode`（`bucket.go:682`） → `Bucket._forEachPageNode`（`bucket.go:499`） → `Bucket.pageNode`（`bucket.go:503`） |
| `Stats` · `bucket.go:398` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Bucket.forEachPage`（`bucket.go:405`） → `Tx.forEachPage`（`bucket.go:488`） → `Tx.page`（`tx.go:585`） |
| `forEachPageNode` · `bucket.go:493` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Bucket._forEachPageNode`（`bucket.go:499`） → `Bucket.pageNode`（`bucket.go:503`） → `Tx.page`（`bucket.go:726`） |
| `_forEachPageNode` · `bucket.go:502` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`bucket.go:503`） → `Tx.page`（`bucket.go:726`） |
| `forEachPage` · `bucket.go:480` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Tx.forEachPage`（`bucket.go:488`） → `Tx.page`（`tx.go:585`） |
| `Bucket` · `bucket.go:103` | `newBucket` · `bucket.go:62` | 2 | `bucket.go:62` | `Bucket.openBucket`（`bucket.go:120`） |
| `CreateBucketIfNotExists` · `bucket.go:205` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.CreateBucket`（`bucket.go:206`） |
| `NextSequence` · `bucket.go:362` | `_assert` · `db.go:1025` | 2 | `db.go:1025` | `Bucket.node`（`bucket.go:372`） |
| `SetSequence` · `bucket.go:343` | `_assert` · `db.go:1025` | 2 | `db.go:1025` | `Bucket.node`（`bucket.go:353`） |
| `Stats` · `bucket.go:398` | `newBucket` · `bucket.go:62` | 2 | `bucket.go:62` | `Bucket.openBucket`（`bucket.go:442`） |
| `node` · `bucket.go:643` | `DB.page` · `db.go:792` | 2 | `db.go:792` | `Tx.page`（`bucket.go:662`） |
| `node` · `bucket.go:643` | `page.leafPageElement` · `page.go:58` | 2 | `page.go:58` | `node.read`（`bucket.go:666`） |
| `pageNode` · `bucket.go:705` | `DB.page` · `db.go:792` | 2 | `db.go:792` | `Tx.page`（`bucket.go:726`） |
| `spill` · `bucket.go:526` | `node.split` · `node.go:250` | 2 | `node.go:250` | `node.spill`（`bucket.go:570`） |
| `CreateBucket` · `bucket.go:161` | `Bucket.Cursor` · `bucket.go:89` | 1 | `bucket.go:89` | — |
| `DeleteBucket` · `bucket.go:217` | `Bucket.Cursor` · `bucket.go:89` | 1 | `bucket.go:89` | — |
| `Bucket` · `bucket.go:103` | `Bucket.Cursor` · `bucket.go:89` | 1 | `bucket.go:89` | — |
| `CreateBucket` · `bucket.go:161` | `Bucket.write` · `bucket.go:616` | 1 | `bucket.go:616` | — |
| `CreateBucket` · `bucket.go:161` | `cloneBytes` · `bucket.go:773` | 1 | `bucket.go:773` | — |
| `Delete` · `bucket.go:317` | `Bucket.Writable` · `bucket.go:82` | 1 | `bucket.go:82` | — |
<!-- /generated -->

### 2.8.6 不变量

<!-- generated:invariants -->

本章源码切片来自 `bolt` 1 个包共 4 条不变量（注释 4 条）。注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`bucket.go:48` 是命中的一例）：
第2章下表只列检测到的条目，并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `This is non-persisted across transactions so it must be set in every Tx.` | `bucket.go:48` |
| 注释 | `Supplied value must remain valid for the life of the transaction.` | `bucket.go:283` |
| 注释 | `The provided function must not modify the bucket; this will result in undefined behavior.` | `bucket.go:382` |
| 注释 | `Bucket must only contain a single leaf node.` | `bucket.go:589` |
<!-- /generated -->

## 2.9 阅读路径


1. 先读 `bolt` 的包入口说明与 `BucketStats`，建立第2章的职责边界。2. 再读 `BucketStats` 的 1 个公开入口。确认它的参数约束、返回值与项目内/外部依赖边界（依赖明细见依赖方向一节）。
  3. 最后按 §2.7 的类型表与后续章节补读 `bolt` 的其余实现，关注容量与失败路径。

第2章跨章衔接详见第3章《bolt｜Tx、TxStats：基础支撑》。

## 2.10 依赖方向

第2章覆盖包的包级依赖清单与第1章一致；第2章涉及的包依赖如下：

- 第2章 `bolt`：项目内出边 0 条（无）；外部导入 16 条（`unsafe`、`fmt`、`os`、`sort`、`syscall`、`time`…）。

## 2.11 常见误区

- **误区**（第2章）：误把第2章记录的 21 个失败入口当成 `bolt` 的全部失败面。
**为什么**：`bucket.go:219` 的 error 触发条件是「ErrTxClosed」；其余入口是否失败要沿 §2.8 的调用表核对。

- **误区**（第2章）：误把第2章 4 条注释型不变量当成 `bolt` 的全部约束。
**为什么**：清单只收录源码中可直接定位的线索。例如 `bucket.go:48` 的「This is non-persisted across transactions so it must be set in every Tx」；
`BucketStats` 的参数前置条件不会全部出现在表里。

## 2.12 术语对照

第2章出现的专业术语与书末术语表的对应关系：

- **bolt**（第2章）：第 1、2、3、4、5 章主责源码包，包含 23 个生产文件、4,541 行实现。清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Bucket**（第2章）：第2章涉及的类型 `Bucket`。定义于 `bucket.go:36`，实现行 593 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **bucket**（第2章）：第2章涉及的类型 `bucket`。定义于 `bucket.go:56`，实现行 4 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **BucketStats**（第2章）：第2章涉及的类型 `BucketStats`。定义于 `bucket.go:730`，实现行 40 行（不含注释与空行）。公开入口 1 个（如 `Add`）（[术语表](back/glossary.md)）。
- **DefaultFillPercent**（第2章）：第2章涉及的常量 `DefaultFillPercent`。定义于 `bucket.go:33`，实现行 1 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **ErrBucketExists**（第2章）：第2章涉及的常量 `ErrBucketExists`。定义于 `errors.go:53`，实现行 1 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **ErrBucketNameRequired**（第2章）：第2章涉及的常量 `ErrBucketNameRequired`。定义于 `errors.go:56`，实现行 1 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **ErrBucketNotFound**（第2章）：第2章涉及的常量 `ErrBucketNotFound`。定义于 `errors.go:50`，实现行 1 行（不含注释与空行）（[术语表](back/glossary.md)）。

## 2.13 回顾与导航

### 2.13.1 本章小结

本章覆盖 1 个包中的 22 个核心单元，主干为 `bolt`；核心单元包括 `Bucket`（type）、`BucketStats`（type）、`bucket`（包内 type）；
主路径围绕机制 `Stats`（`bucket.go:398`） 展开。规模上，所属包 `bolt` 的规模与 `BucketStats` 的实现行见 §2.7；主机制 `Stats` 的入口、主干与落点见关键流程节。
依赖与入口坐标见 §2.8。

### 2.13.2 延伸思考

**1. 🟢★ 在 `bolt` 的失败入口 `bucket.go:219`（error：ErrTxClosed）上：说明触发条件与调用方如何得到失败结果。**

> 提示：失败路径表在 §2.8；对照 `bucket.go:219` 所在方法的分支。确认失败前哪些状态已经改变。
> 回顾：§2.8 的失败路径表

**2. 🟢★★ 围绕 `bucket.go:48` 记录的注释「This is non-persisted across transactions so it must be set in every Tx」：`Bucket` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §2.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§2.8 的不变量表

**3. 🔵★★★ 沿 `free`（`bucket.go:676`）到 `DB.page`（`db.go:792`）的调用：写出每一跳的调用点与调用终点坐标，并指出哪一跳改变了状态或进入了条件分支。**

> 提示：先打开 `bucket.go:676`。逐步核对每跳调用点是否伴随赋值或条件判断。
> 回顾：§2.8 的调用路径表

**4. 🟠★★★★ `bucket` 的公开方法列为 0（bucket.go:56）：结合声明坐标与类型表说明：它是包内类型/标识符声明，为何只被字段与参数引用、不作为对外 API 入口？**

> 提示：在 §2.7 类型表找到 `bucket` 的职责列（公开方法列为 0）。打开声明坐标 bucket.go:56，再对照 §2.8 的入口表确认它作为包内类型/标识符的边界。
> 回顾：§2.7 的 `bucket` 行

### 2.13.3 阅读检查清单

第2章给出 5 条自查项，逐条确认后再进入下一章。

1. 对照 §2.8 的失败路径与不变量附录，各举一例：写出失败入口与不变量的坐标，说明二者是否来自 `BucketStats` 的同一个公开入口。

2. 在 `bolt` 中定位 `BucketStats` 的声明处（声明坐标 bucket.go:730；类型与职责列在 §2.7 类型表），并说明它与同文件 `bucket.go` 中 `Bucket`、`bucket`、`DefaultFillPercent` 的职责分工。

3. 对照 §2.7 类型表的公开方法列与 §2.8 的入口坐标表：从 `BucketStats`（bucket.go:730）的公开入口（如 `Add`）中选一个。写出它在 §2.8 入口坐标表中的源码坐标，并说明它是否改变状态；
  其余入口的源码坐标同见 §2.8。

4. `bolt` 没有项目内依赖，外部/标准库导入（如 `unsafe`）在 §2.10 依赖方向一节单列。改动 `BucketStats` 的公开入口时，为什么外部导入仍要核对？请指出 §2.10 依赖方向一节中的一个外部包，
  并说明它不参与反向依赖统计。

5. 在 `Bucket`（bucket.go:36）的入口 `Bucket` 处。对照 §2.8 的入口坐标表写出它的源码坐标，并指出它是否改变状态。

### 2.13.4 跨章索引

<!-- generated:cross-index -->

第2章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 2.13.5 延展阅读

- 读完第2章后，详见第3章《bolt｜Tx、TxStats：基础支撑》。对照本章的调用终点查看下一层的实现与边界。
