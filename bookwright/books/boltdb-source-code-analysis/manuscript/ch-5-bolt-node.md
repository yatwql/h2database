# 第5章 bolt｜node、page：基础支撑

> **本章导读**：第5章围绕《bolt｜node、page：基础支撑》的机制与边界展开，覆盖 1 个包中的 11 个核心单元（2 个文件、601 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第5章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第5章 `bolt` 中本章 11 个单元的职责边界（2 个文件、601 行实现）
> - 说清第5章 `node` 的 0 个公开入口（495 行实现）与它在 `bolt` 里的位置
> - 说清第5章 `page` 的 0 个公开入口（45 行实现）与它在 `bolt` 里的位置

先从 `bolt` 的 `pgids` 入口看起：

```go
// page.go:139-139
func (s pgids) Len() int           { return len(s) }
```

## 5.1 机制总览


第5章《bolt｜node、page：基础支撑》围绕 1 个包中的 11 个核心单元（2 个文件、601 行）展开。承载状态的核心类型包括 `node`（`node.go:11`，495 行、0 个公开入口），
是 495 行的包内类型声明（0 个公开方法）；node 作为字段与参数引用的内部类型，不构成对外 API 入口；共 9 个字段，如 `bucket`: *Bucket、`isLeaf`: bool、`unbalanced`: bool；
`spilled`: bool、`key`: []byte、`pgid`: pgid；`page`（`page.go:30`，45 行、0 个公开入口），是 45 行的包内类型声明（0 个公开方法）；page 作为字段与参数引用的内部类型，
不构成对外 API 入口；共 5 个字段，如 `id`: pgid、`flags`: uint16、`count`: uint16；

`overflow`: uint32、`ptr`: uintptr；`pgids`（`page.go:137`，16 行、3 个公开入口）。

第5章口径：调用路径记录数指所选源码文件内记录的入口→落点行数（含静态解析中断）。跳指跨函数调用边数；主干指入口顶层语句的调用步骤（实参求值单列）；分支指条件头与失败分支；落点指路径终点。

数据与控制流沿机制档案展开：机制 `rebalance`（`node.go:409`）覆盖 14 个同簇入口；落点分布在 `_assert`（独立入口）；`node` 的 `pageElementSize`等 7 个方法；
`freelist` 的 `free`；另有 3 个落点（2 个实现单元）；入口→落点路径统计见 §5.8.5，主干步骤与失败分支见 §5.5.2。机制 `merge`（`page.go:144`）覆盖 1 个同簇入口；
落点分布在 `mergepgids`（独立入口）；入口→落点路径统计见 §5.8.5，主干步骤与失败分支见 §5.5.2。

风险侧不变量示例见 `node.go:358`：「The first node will always be n.」（原文列于 §5.8.6 不变量表）；失败入口示例 `node.go:118`：
「pgid (%d) above high water mark (%d)」（原文列于 §5.8.4 失败路径表）。


<!-- generated:architecture-map -->

如图 5-1 所示，本章 1 个源码包按职责分层。箭头标注包间依赖或文件间协作方向，先据此建立第5章的系统地图。

**图 5-1: 标注系统位置、协作方向与依赖边界**

```text
<!-- 围栏 ch-5:5-1 -->
系统地图与协作边界：
基础层 · 包 bolt（23 文件 · 4,541 行（本章 601 行））
  ┌──────────┐
  │ db.go    │
  │ 1,037 行 │
  └──────────┘
  ┌───────────┐
  │ bucket.go │
  │ 777 行    │
  └───────────┘
  ┌──────────┐
  │ tx.go    │
  │ 686 行   │
  └──────────┘
  ┌───────────────────────────────────┐
  │ node.go                           │
  │ 4 个单元 · 604 行 · 公开入口 3 个 │
  │ node、nodes、inode、inodes        │
  └───────────────────────────────────┘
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
  node.go ──11 条路径──▶ db.go：dereference → _assert（node.go:528）
  node.go ──4 条路径──▶ page.go：read → page.branchPageElement（node.go:174）
  bucket.go ──3 条路径──▶ node.go：dereference → node.root（bucket.go:695）
  cursor.go ──2 条路径──▶ page.go：searchPage → page.branchPageElements（cursor.go:296）
  node.go ──2 条路径──▶ freelist.go：free → freelist.free（node.go:556）
入向依赖 · 包 cmd/bolt（项目内调用方，依赖 `bolt`）
外部依赖见前文章节图示。

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：包行下缩进的方框为节选的源码文件（按行数排序），标注行数与核心单元；未列出的文件数见图内说明；
文件间箭头为跨文件协作（按调用路径聚合，数字为路径条数），包外箭头为项目内包依赖（数字为引用次数）

源码参考：bucket.go:695、cursor.go:296、node.go:174 等 5 处
<!-- 示意：系统地图与协作边界（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:data-model -->

如图 5-2 所示，8 个核心类型按调用协作关系排列。标注规模与公开入口数，帮助定位第5章的状态承载者。

**图 5-2: 梳理核心类型与协作关系**

```text
<!-- 围栏 ch-5:5-2 -->
核心类型与协作关系：
包 bolt（8）
┌───────────────────────┐  ┌──────────────────────┐  ┌─────────────────────┐
│ node                  │  │ pgids                │  │ nodes               │
│ 495 行 · 0 个公开入口 │  │ 16 行 · 3 个公开入口 │  │ 4 行 · 3 个公开入口 │
│ node.go:11            │  │ page.go:137          │  │ node.go:588         │
└───────────────────────┘  └──────────────────────┘  └─────────────────────┘
┌─────────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐  ┌─────────────────────┐
│ pages               │  │ page                 │  │ leafPageElement      │  │ branchPageElement   │
│ 4 行 · 3 个公开入口 │  │ 45 行 · 0 个公开入口 │  │ 14 行 · 0 个公开入口 │  │ 9 行 · 0 个公开入口 │
│ page.go:90          │  │ page.go:30           │  │ page.go:110          │  │ page.go:97          │
└─────────────────────┘  └──────────────────────┘  └──────────────────────┘  └─────────────────────┘
┌─────────────────────┐
│ PageInfo            │
│ 6 行 · 0 个公开入口 │
│ page.go:130         │
└─────────────────────┘
字段引用类型：bucket: *Bucket（node.go:12）、key: []byte（node.go:16）、pgid: pgid（node.go:17）
  parent: *node（node.go:18）
  children: nodes（node.go:19）、inodes: inodes（node.go:20）、id: pgid（page.go:31）
  pgid: pgid（page.go:100）
调用协作者：freelist（freelist.go:11）

类型协作（箭头为可证源码调用点与字段类型边）：
  ├─   branchPageElement ──字段 pgid──▶ pgid（page.go:100）
  ├─   node ──字段 bucket──▶ Bucket（node.go:12）
  ├─   node ──方法调用──▶ Bucket（node.go:77）
  ├─   node ──方法调用──▶ freelist（node.go:556）
  ├─   node ──字段 inodes──▶ inodes（node.go:20）
  ├─   node ──字段 children──▶ nodes（node.go:19）
  ├─   node ──方法调用──▶ page（node.go:169）
  └─   node ──字段 pgid──▶ pgid（node.go:17）
图例：字段＝字段类型边；方法调用＝可证调用点；方法引用＝调用协作者
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 5-3 所示，1 条关键调用路径按起止顺序列出。箭头区分主干步骤与条件分支，坐标可回查第5章源码。

**图 5-3: 梳理 rebalance 主路径与条件分支**

```text
<!-- 围栏 ch-5:5-3 -->
rebalance 主路径与条件分支：
入口：rebalance（node.go:409）
  │ 顺序调用
  ▼ [第 1 步] n.parent.rebalance（node.go:507）
     步骤注记：实参求值 n.parent.numChildren（node.go:460）
     步骤注记：实参求值 n.parent.childIndex（node.go:464）

条件/失败分支（不进入主干）：共 8 处
  ├─ [仅条件路径进入（无调用）：!n.unbalanced] !n.unbalanced（node.go:410）
  ├─ [仅条件或失败路径进入：n.size() > threshold && len(n.inodes) > n.minKeys()；调用 `n.size`、
`n.minKeys`] n.size（node.go:420）
  ├─ [仅条件或失败路径进入：n.parent == nil；调用 `n.bucket.node`、`child.free`] n.bucket.node（
node.go:429）
  ├─ [仅条件或失败路径进入：n.numChildren() == 0；调用 `n.numChildren`、`n.parent.del`、
`n.parent.removeChild`、`n.free`、`n.parent.rebalance`] n.numChildren（node.go:451）
  ├─ [仅条件或失败路径进入：useNextSibling] n.nextSibling（node.go:466）
  ├─ [仅条件或失败路径进入：else] n.prevSibling（node.go:468）
  ├─ [仅条件或失败路径进入：useNextSibling；调用 `child.parent.removeChild`、`n.parent.del`、
`n.parent.removeChild`、`target.free`] child.parent.removeChild（node.go:476）
  ├─ [仅条件或失败路径进入：else；调用 `child.parent.removeChild`、`n.parent.del`、
`n.parent.removeChild`、`n.free`] child.parent.removeChild（node.go:492）
<!-- 示意：rebalance 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 5.2 经典设计与风险要点

### 5.2.1 证据约束综述

<!-- longform:architecture -->

第5章涉及 1 个包中的 11 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `node` 为主干（`node.go:11`，495 行、0 个公开入口）。`page` 为下一级支撑（`page.go:30`，45 行、0 个公开入口）。

`node`（`node.go:11`）的字段模型：
`bucket`: *Bucket（`node.go:12`）；`isLeaf`: bool（`node.go:13`）；`unbalanced`: bool（`node.go:14`）；`spilled`: bool（
`node.go:15`）；`key`: []byte（`node.go:16`）；`pgid`: pgid（`node.go:17`）；共 9 项，其余见数据模型表；类型分布 bool 3 项、*Bucket 1 项、*node 1 项。
[]byte 1 项、inodes 1 项、nodes 1 项。pgid 1 项。

`page`（`page.go:30`）的字段模型：`id`: pgid（`page.go:31`）；`flags`: uint16（`page.go:32`）；`count`: uint16（`page.go:33`）；
`overflow`: uint32（`page.go:34`）；`ptr`: uintptr（`page.go:35`）；类型分布 uint16 2 项、pgid 1 项、uint32 1 项。uintptr 1 项。

`leafPageElement`（`page.go:110`）的字段模型：`flags`: uint32（`page.go:111`）；`pos`: uint32（`page.go:112`）；
`ksize`: uint32（`page.go:113`）；`vsize`: uint32（`page.go:114`）。

关键流程从 `rebalance`（`node.go:409`）经 2 跳到 `freelist.free`（`freelist.go:111`）。路径明细见 §5.3.2。

约束示例见 `node.go:358`：「The first node will always be n」；失败示例见 `node.go:75`：「invalid childAt(%d) on a leaf node」；
第5章共记录不变量 1 条、失败入口 16 条。

<!-- /longform:architecture -->

### 5.2.2 核心类型与证据坐标

- `node`（`bolt`，type）：声明坐标 `node.go:11`。规模与公开入口见 §5.7 表；包内类型/标识符声明，无公开入口。
- `page`（`bolt`，type）：声明坐标 `page.go:30`。规模与公开入口见 §5.7 表；包内类型/标识符声明，无公开入口。
- `pgids`（`bolt`，type）：声明坐标 `page.go:137`。规模与公开入口见 §5.7 表。
- `leafPageElement`（`bolt`，type）：声明坐标 `page.go:110`。规模与公开入口见 §5.7 表；包内类型/标识符声明，无公开入口。
- `branchPageElement`（`bolt`，type）：声明坐标 `page.go:97`。规模与公开入口见 §5.7 表；包内类型/标识符声明，无公开入口。
- `PageInfo`（`bolt`，type）：声明坐标 `page.go:130`。规模与公开入口见 §5.7 表；包内类型/标识符声明，无公开入口。

### 5.2.3 关键协作路径

- `nextSibling`（`node.go:92`）→ `_assert`（`db.go:1025`），3 跳。
- `prevSibling`（`node.go:104`）→ `_assert`（`db.go:1025`），3 跳。
- `childAt`（`node.go:73`）→ `_assert`（`db.go:1025`），2 跳。
- 其余路径的入口与落点见 §5.8.5，该节在表前核对总条数与未列条数。

<!-- generated:design-risks -->

### 5.2.4 设计约束与风险要点

- **依赖角色**：第5章`bolt`（基础层，被项目内包依赖 1 处）。
- **关键不变量**：坐标 `node.go:358`（见 §5.2.1）。
- **失败边界**：共 16 条，坐标 `node.go:75`、`node.go:118`、`node.go:120`。
<!-- /generated -->

### 5.2.5 源码摘录

以下摘录对应 `node.go:11-21`，用于核对实现与注释摘要是否一致：

`node` 的`struct` 处如下：

```go
// node.go:11-21
type node struct {
	bucket     *Bucket
	isLeaf     bool
	unbalanced bool
	spilled    bool
	key        []byte
	pgid       pgid
	parent     *node
	children   nodes
	inodes     inodes
}
```

**`page.go:30-36`**

```go
// page.go:30-36
type page struct {
	id       pgid
	flags    uint16
	count    uint16
	overflow uint32
	ptr      uintptr
}
```

**`page.go:137-139`**

```go
// page.go:137-139
type pgids []pgid

func (s pgids) Len() int           { return len(s) }
```

## 5.3 关键流程与协作机制

第5章先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 5.3.1 机制综述

<!-- longform:flows -->

机制 `rebalance`（`node.go:409`）再检查 条件 `!n.unbalanced`（`node.go:410`）源码未记录成立时的显式返回或调用；
条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`（`node.go:420`）成立时调用 `n.size`、`n.minKeys`，入口判断在主干之前。
主干步序与条件分支已在 §5.5.2 按源码顺序列出（见本章调用路径表），本节只补顺序因果。机制 `rebalance`（`node.go:409`）的源码解析路径样本为 `rebalance`（`node.go:409`）；
→ `node.nextSibling`；→ `node.childIndex`（`node.go:81`）。

机制 `merge`（`page.go:144`）再检查 条件 `len(a) == 0`（`page.go:146`）源码未记录成立时的显式返回或调用；
条件 `len(b) == 0`（`page.go:149`）源码未记录成立时的显式返回或调用，入口判断在主干之前。主干步序与条件分支已在 §5.5.2 按源码顺序列出（见本章调用路径表），本节只补顺序因果。
机制 `merge`（`page.go:144`）的源码解析路径样本为 `merge`（`page.go:144`）；→ `mergepgids`（`page.go:159`）。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §5.3.2；清单共记录 46 条调用路径，入口与落点见 §5.8.5。调用方从这些入口进入 `node` 所在实现单元。

不变量示例，见 §5.2.1 与 §5.8.6 不变量表（坐标 `node.go:358`）。失败入口，
见 §5.2.1 与 §5.8.4 失败路径表（坐标 `node.go:75`、`node.go:118`、`node.go:120`）。

<!-- /longform:flows -->

### 5.3.2 调用链与依赖证据

<!-- generated:flows-evidence -->

**代表性调用路径**

- `nextSibling`（`node.go:92`） → `node.childAt` → `Bucket.node` → `_assert`（终点坐标 `db.go:1025`），3 跳
- `prevSibling`（`node.go:104`） → `node.childAt` → `Bucket.node` → `_assert`（终点坐标 `db.go:1025`），3 跳
- `childAt`（`node.go:73`） → `Bucket.node` → `_assert`（终点坐标 `db.go:1025`），2 跳
- `free`（`node.go:554`） → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），2 跳
- `rebalance`（`node.go:409`） → `node.free` → `freelist.free`（终点坐标 `freelist.go:111`），2 跳
- `rebalance`（`node.go:409`） → `node.size` → `node.pageElementSize`（终点坐标 `node.go:65`），2 跳
- `splitTwo`（`node.go:273`） → `node.sizeLessThan` → `node.pageElementSize`（终点坐标 `node.go:65`），2 跳
- `dereference`（`node.go:523`） → `_assert`（终点坐标 `db.go:1025`），1 跳

**跨单元被调证据**（第5章）

- `mmap`（`db.go:245`）→ `node.root`（`node.go:24`）。2 跳，调用点 `bucket.go:695`（跨单元被调）
- `node`（`bucket.go:643`）→ `page.leafPageElement`（`page.go:58`）。2 跳，调用点 `node.go:169`（跨单元被调）
- `search`（`cursor.go:253`）→ `page.branchPageElements`（`page.go:77`）。2 跳，调用点 `cursor.go:296`（跨单元被调）
- `spill`（`bucket.go:526`）→ `node.split`（`node.go:250`）。2 跳，调用点 `node.go:359`（跨单元被调）
- `copyall`（`freelist.go:56`）→ `mergepgids`（`page.go:159`）。1 跳，调用点 `freelist.go:62`（跨单元被调）
- `dereference`（`bucket.go:693`）→ `node.root`（`node.go:24`）。1 跳，调用点 `bucket.go:695`（跨单元被调）

**第5章机制调用链**

- 机制 `rebalance`（`node.go:409`）：14 个同簇入口。落点包括 `_assert`（`db.go:1025`）（独立入口）；`node` 的 `pageElementSize`等 7 个方法（`node.go:65`）；`freelist` 的 `free`（`freelist.go:111`）；另有 3 个落点（2 个实现单元）。
- 机制 `merge`（`page.go:144`）：1 个同簇入口。落点包括 `mergepgids`（`page.go:159`）（独立入口）。

**依赖协作关系**（第5章）

第5章记录的包级依赖与第1章所列相同，共 16 条（项目内 0 条、外部 16 条）；

**流程约束与失败点**

- **调用路径**：第5章共 46 条，示例 `nextSibling` → `_assert`（3 跳，`node.go:92` → `db.go:1025`）
- **依赖协作**：第5章的依赖方向见“依赖方向”一节；
- **不变量**：第5章共记录 1 条，坐标 `node.go:358`
- **失败入口**：第5章共记录 16 条，坐标 `node.go:75`、`node.go:118`、`node.go:120`
<!-- /generated -->

### 5.3.3 源码摘录

**`page.go:110-115`**

```go
// page.go:110-115
type leafPageElement struct {
	flags uint32
	pos   uint32
	ksize uint32
	vsize uint32
}
```

**`page.go:97-101`**

```go
// page.go:97-101
type branchPageElement struct {
	pos   uint32
	ksize uint32
	pgid  pgid
}
```

**`page.go:130-135`**

```go
// page.go:130-135
type PageInfo struct {
	ID            int
	Type          string
	Count         int
	OverflowCount int
}
```

### 5.3.4 机制源码摘录

**`rebalance（node.go:409-424）`**

```go
// node.go:409-424
func (n *node) rebalance() {
	if !n.unbalanced {
		return
	}
	n.unbalanced = false

	// Update statistics.
	n.bucket.tx.stats.Rebalance++

	// Ignore if node is above threshold (25%) and has enough keys.
	var threshold = n.bucket.tx.db.pageSize / 4
	if n.size() > threshold && len(n.inodes) > n.minKeys() {
		return
	}

	// Root node has special handling.
// ... 省略：其余 84 行未展示（完整块 node.go:409-508）
```

**`free（node.go:554-559）`**

```go
// node.go:554-559
func (n *node) free() {
	if n.pgid != 0 {
		n.bucket.tx.db.freelist.free(n.bucket.tx.meta.txid, n.bucket.tx.page(n.pgid))
		n.pgid = 0
	}
}
```

**`node.pageElementSize（node.go:65-70）`**

```go
// node.go:65-70
func (n *node) pageElementSize() int {
	if n.isLeaf {
		return leafPageElementSize
	}
	return branchPageElementSize
}
```

## 5.4 经典设计与权衡

第5章围绕 6 个核心单元归纳机制链背后的经典设计选择、约束、代价与适用边界；依赖计数见“依赖方向”一节。

### 5.4.1 设计取舍综述

<!-- longform:tradeoffs -->

本章的经典设计取舍围绕 `node`、`page`、`pgids` 展开。依据来自源码注释与失败分支。

`rebalance` 要解决的是入口边界条件决定调用是否进入主干写入或收束流程。做法是把条件 `!n.unbalanced`（node.go:410）作为进入主干前的边界检查；坐标：`node.go:410`。

失败入口的 6 条断言围绕字段 `key`：`node.go:140`「put: zero-length inode key」、`node.go:178`「read: zero-length inode key」、
`node.go:184`「read: zero-length node key」 等。在调用入口处直接以断言拒绝。失败入口的 1 条断言围绕字段 `parent`：
`node.go:460`「parent must have at least 2 children」。在调用入口处直接以断言拒绝。

- **取舍结论**（`node.go:49`）：结论：sizeLessThan returns true if the node is less than a given size；理由：
This is an optimization to avoid calculating a large node when we only need to know if it fits inside a certain page size。

  

- **约束注释**（`node.go:274`）：源码注释写明「Ignore the split if the page doesn't have at least enough nodes for two pages or if the nodes can fit in a single page.」；该注释紧邻条件 `len(n.inodes) <= (minKeysPerPage*2) || n.sizeLessThan(pageSize)`（`node.go:276`） 与调用 `n.sizeLessThan`（`node.go:276`）：条件成立时才执行该调用。

- **约束注释**（`node.go:355`）：源码注释写明「We no longer need the child list because it's only used for spill tracking.」。

- **约束注释**（`node.go:418`）：源码注释写明「Ignore if node is above threshold (25%) and has enough keys.」；该注释紧邻条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`（`node.go:420`） 与调用 `n.size`（`node.go:420`）：条件成立时才执行该调用。


<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 5.4.2 权衡与约束要点

- **核心单元**：`node`（`node.go:11`）
- **依赖方向**：第5章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）
- **注释级取舍依据**：`node.go:49`「sizeLessThan returns true if the node is less than a given size.」；
`node.go:274`
「Ignore the split if the page doesn't have at least enough nodes for two pages or if the nodes can fit in a」；
`node.go:355`「We no longer need the child list because it's only used for spill tracking.」。
- **关键不变量**：共 1 条，坐标 `node.go:358`。不变量表见 §5.8.6 不变量表
- **失败入口**：共 16 条，坐标 `node.go:75`、`node.go:118`、`node.go:120`
<!-- /generated -->

### 5.4.3 源码摘录

**`node.removeChild（node.go:512-519）`**

```go
// node.go:512-519
func (n *node) removeChild(target *node) {
	for i, child := range n.children {
		if child == target {
			n.children = append(n.children[:i], n.children[i+1:]...)
			return
		}
	}
}
```

**`node.minKeys（node.go:32-37）`**

```go
// node.go:32-37
func (n *node) minKeys() int {
	if n.isLeaf {
		return 1
	}
	return 2
}
```

**`node.split（node.go:250-269）`**

```go
// node.go:250-269
func (n *node) split(pageSize int) []*node {
	var nodes []*node

	node := n
	for {
		// Split node into two.
		a, b := node.splitTwo(pageSize)
		nodes = append(nodes, a)

		// If we can't split then exit the loop.
		if b == nil {
			break
		}

		// Set node to b so it gets split on the next iteration.
		node = b
	}

	return nodes
}
```

## 5.5 深读要点

- 入口坐标见 §5.8。
- 第5章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `node` 有 0 个公开入口。

### 5.5.1 源码精读

`node` 是类型，声明于 `node.go:11`。实现行 495 行（不含注释与空行），公开入口 0 个。字段共 9 项，按声明类型分布为 bool 3 项、*Bucket 1 项、*node 1 项。pgid 1 项。
node 是 495 行的包内类型/标识符声明（0 个公开方法）。

`page` 是类型，声明于 `page.go:30`。实现行 45 行（不含注释与空行），公开入口 0 个。字段共 5 项，按声明类型分布为 uint16 2 项、pgid 1 项、uint32 1 项。uintptr 1 项。
page 是 45 行的包内类型/标识符声明（0 个公开方法）。

`pgids` 是类型，声明于 `page.go:137`。实现行 16 行（不含注释与空行），公开入口 3 个。源码记录的代表入口包括 `Len`、`Less`、`Swap`。`pgids` 未附职责注释；以上声明位置、
公开入口与调用关联均来自源码清单。

只读观测：共 2 项：`pgids.Len`（`page.go:139`）语义为 “返回 `int`”；`pgids.Less`（`page.go:141`）语义为 “返回 `bool`”。

其余公开入口的行为边界如下（共 3 个）：`pgids.Len`（`page.go:139`）：返回 `int`。`pgids.Less`（`page.go:141`）：参数 `i`、`j`，返回 `bool`。
`pgids.Swap`（`page.go:140`）：参数 `i`、`j`。状态写入 1 处（`s[j]`）。

`leafPageElement` 是类型，声明于 `page.go:110`。实现行 14 行（不含注释与空行），公开入口 0 个。leafPageElement 是 14 行的包内类型/标识符声明（0 个公开方法）。

`branchPageElement` 是类型。声明于 `page.go:97`，实现行 9 行（不含注释与空行），公开入口 0 个。字段共 3 项，按声明类型分布为 uint32 2 项、pgid 1 项。
branchPageElement 是 9 行的包内类型/标识符声明（0 个公开方法）。

`PageInfo` 是类型，声明于 `page.go:130`。实现行 6 行（不含注释与空行），公开入口 0 个。字段共 4 项，按声明类型分布为 int 3 项、string 1 项。
PageInfo 是 6 行的包内类型/标识符声明（0 个公开方法）。

### 5.5.2 核心机制事实

`leafPageElement.key`（`page.go:118`）的输入侧无参数；读取字段 `n.pos`、`n.ksize`。`leafPageElement.key`（`page.go:118`）无主干调用。
`leafPageElement.key` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。
步骤 1 返回 `(*[maxAllocSize]byte)(unsafe.Pointer(&buf[n.pos]))[:n.ksize:n.ksize]`（见 `page.go:120`）。

`node.rebalance`（`node.go:409`）的输入侧无参数；读取字段 `n.bucket.tx.db.pageSize`、`n.parent`、`child.isLeaf`、
`child.inodes`（共 11 个，节选前 4 个）。主干上实参求值 `n.parent.numChildren`（不计入步序）（见 `node.go:460`）；
实参求值 `n.parent.childIndex`(n)（不计入步序）（见 `node.go:464`）；步骤 1 调用 `n.parent.rebalance`。
状态变化写入 `n.unbalanced` = false（`node.go:413`）；再写 `n.bucket.tx.stats.Rebalance` ++；
再写 `n.isLeaf` = child.isLeaf；节选 3/9 项写入。

条件 `!n.unbalanced`（见 `node.go:410`）；条件 `n.size() > threshold && len(n.inodes) > n.minKeys()` 成立时调用 `n.size`；
节选 2/8 个分支条件。未列出的 6 项写入、6 个分支条件见核心机制事实表 `node.go:409` 行。
`node.rebalance` 落点为 `node.pageElementSize`（另及 `_assert`、`freelist.free`）。同簇入口相关路径：路径 1：
`node.size` → `node.pageElementSize`；路径 2：`Bucket.node` → `_assert`；路径 3：`node.free` → `freelist.free`；路径 4：
`node.nextSibling` → `node.childIndex`；

`node.rebalance` 的可解析路径有 18 条经过该入口或落点。`node.rebalance` 代价与边界：主干 1 步、分支 8 个、9 写入、3 循环。

`nodes.Len`（`node.go:590`）的输入侧无参数。`nodes.Len`（`node.go:590`）无主干调用。`nodes.Len` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。
步骤 1 返回 `len(s)`（见 `node.go:590`）。

`page.branchPageElement` 输入侧接收参数 `index`（起于 `page.go:72`）；读取字段 `p.ptr`。`page.branchPageElement`（`page.go:72`）无主干调用。
`page.branchPageElement` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。
步骤 1 返回 `&((*[0x7FFFFFF]branchPageElement)(unsafe.Pointer(&p.ptr)))[index]`（见 `page.go:73`）。

`pgids.merge` 输入侧接收参数 `b`（起于 `page.go:144`）。条件 `len(a) == 0`（见 `page.go:146`）。`pgids.merge` 落点为 `mergepgids`。同簇入口相关路径：
解析路径：`pgids.merge` → `mergepgids`；`pgids.merge` 的可解析路径有 1 条经过该入口或落点。`pgids.merge` 代价与边界：主干 0 步、分支 2 个、0 写入、无循环。

`node.free`（`node.go:554`）的输入侧无参数；读取字段 `n.bucket.tx.meta.txid`。状态变化写入 `n.pgid` = 0（`node.go:557`）。
条件 `n.pgid != 0`（见 `node.go:555`）成立时调用 `n.bucket.tx.db.freelist.free`(n.bucket.tx.meta.txid, n.bucket.tx.page(n.pgid))、
`n.bucket.tx.page`(n.pgid)。`node.free` 代价与边界：主干 0 步、分支 1 个、1 写入、无循环。

`node.write` 输入侧接收参数 `p`（起于 `node.go:191`）；读取字段 `n.isLeaf`、`n.inodes`、`p.id`、`p.ptr`（共 8 个，节选前 4 个）。
主干上步骤 1 调用 `n.pageElementSize`（见 `node.go:210`）。状态变化写入 `p.flags` |= leafPageFlag（`node.go:194`）；
再写 `p.count` = `uint16(len(n.inodes))`；
再写 `elem.pos` = `uint32(uintptr(unsafe.Pointer(&b[0])) - uintptr(unsafe.Pointer(elem)))`；节选 3/7 项写入。
条件 `n.isLeaf`（见 `node.go:193`）；节选 2/8 个分支条件。

未列出的 4 项写入、6 个分支条件见核心机制事实表 `node.go:191` 行。`node.write` 落点为 `node.pageElementSize`（另及 `_assert`、`page.leafPageElement`）。
同簇入口相关路径：路径 1：`node.pageElementSize`（`node.write` 条件分支直达）；路径 2：`_assert`（`node.write` 条件分支直达）；路径 3：
`page.leafPageElement`（`node.write` 条件分支直达）；路径 4：`page.branchPageElement`（`node.write` 条件分支直达）；
`node.write` 的可解析路径有 5 条经过该入口或落点。`node.write` 代价与边界：主干 1 步、分支 8 个、7 写入、1 循环。

`node.read` 输入侧接收参数 `p`（起于 `node.go:161`）；读取字段 `p.id`、`p.flags`、`p.count`、`elem.flags`（共 5 个，节选前 4 个）。
状态变化写入 `n.pgid` = p.id（`node.go:162`）；再写 `n.isLeaf` = `((p.flags & leafPageFlag) != 0)`；
再写 `n.inodes` = `make(inodes, int(p.count))`；节选 3/8 项写入。
条件 `n.isLeaf`（见 `node.go:168`）成立时调用 `p.leafPageElement`(uint16(i))；节选 2/5 个分支条件。未列出的 5 项写入、
3 个分支条件见核心机制事实表 `node.go:161` 行。

`node.read` 落点为 `page.leafPageElement`（另及 `page.branchPageElement`、`_assert`）。同簇入口相关路径：路径 1：
`page.leafPageElement`（`node.read` 条件分支直达）；路径 2：`page.branchPageElement`（`node.read` 条件分支直达）；路径 3：
`_assert`（`node.read` 条件分支直达）；`node.read` 的可解析路径有 4 条经过该入口或落点。`node.read` 代价与边界：主干 0 步、分支 5 个、8 写入、1 循环。

`node.spill`（`node.go:339`）的输入侧无参数；读取字段 `n.bucket.tx`、`n.spilled`、`tx.db.pageSize`、`tx.meta.txid`（共 10 个，节选前 4 个）。
主干上步骤 1 调用 `sort.Sort`(n.children)（见 `node.go:348`）；步骤 2 调用 `n.split`(tx.db.pageSize)（见 `node.go:359`）。
状态变化写入 `n.children` = nil（`node.go:356`）；再写 `node.pgid` = 0；再写 `node.spilled` = true；节选 3/5 项写入。
条件 `n.spilled`（见 `node.go:341`）；条件 `err != nil` 成立时返回 `err`；节选 2/8 个分支条件。

未列出的 2 项写入、6 个分支条件见核心机制事实表 `node.go:339` 行。`node.spill` 落点为 `node.split`（另及 `_assert`）。同簇入口相关路径：路径 1：
`node.split`（`node.spill` 条件分支直达）；路径 2：`_assert`（`node.spill` 条件分支直达）；`node.spill` 的可解析路径有 2 条经过该入口或落点。
`node.spill` 代价与边界：主干 2 步、分支 8 个、5 写入、2 循环。

`node.split` 输入侧接收参数 `pageSize`（起于 `node.go:250`）。条件 `b == nil`（见 `node.go:260`）。`node.split` 落点为 `node.split`。路径 2：
`node.split`（`node.split` 条件分支直达）；`node.split` 的可解析路径有 2 条经过该入口或落点。`node.split` 代价与边界：主干 0 步、分支 1 个、0 写入、1 循环。

| 类型 | 声明坐标 | 字段 | 类型 | 字段坐标 | 注释摘要 |
| --- | --- | --- | --- | --- | --- |
| `node` | `node.go:11` | `bucket` | `*Bucket` | `node.go:12` | — |
| `node` | `node.go:11` | `isLeaf` | `bool` | `node.go:13` | — |
| `node` | `node.go:11` | `unbalanced` | `bool` | `node.go:14` | — |
| `node` | `node.go:11` | `spilled` | `bool` | `node.go:15` | — |
| `node` | `node.go:11` | `key` | `[]byte` | `node.go:16` | — |
| `node` | `node.go:11` | `pgid` | `pgid` | `node.go:17` | — |
| `node` | `node.go:11` | `parent` | `*node` | `node.go:18` | — |
| `node` | `node.go:11` | `children` | `nodes` | `node.go:19` | — |
| `node` | `node.go:11` | `inodes` | `inodes` | `node.go:20` | — |
| `page` | `page.go:30` | `id` | `pgid` | `page.go:31` | — |
| `page` | `page.go:30` | `flags` | `uint16` | `page.go:32` | — |
| `page` | `page.go:30` | `count` | `uint16` | `page.go:33` | — |
| `page` | `page.go:30` | `overflow` | `uint32` | `page.go:34` | — |
| `page` | `page.go:30` | `ptr` | `uintptr` | `page.go:35` | — |
| `leafPageElement` | `page.go:110` | `flags` | `uint32` | `page.go:111` | — |
| `leafPageElement` | `page.go:110` | `pos` | `uint32` | `page.go:112` | — |
| `leafPageElement` | `page.go:110` | `ksize` | `uint32` | `page.go:113` | — |
| `leafPageElement` | `page.go:110` | `vsize` | `uint32` | `page.go:114` | — |
| `branchPageElement` | `page.go:97` | `pos` | `uint32` | `page.go:98` | — |
| `branchPageElement` | `page.go:97` | `ksize` | `uint32` | `page.go:99` | — |
| `branchPageElement` | `page.go:97` | `pgid` | `pgid` | `page.go:100` | — |
| `PageInfo` | `page.go:130` | `ID` | `int` | `page.go:131` | — |
| `PageInfo` | `page.go:130` | `Type` | `string` | `page.go:132` | — |
| `PageInfo` | `page.go:130` | `Count` | `int` | `page.go:133` | — |
| `PageInfo` | `page.go:130` | `OverflowCount` | `int` | `page.go:134` | — |
| `inode` | `node.go:597` | `flags` | `uint32` | `node.go:598` | — |
| `inode` | `node.go:597` | `pgid` | `pgid` | `node.go:599` | — |
| `inode` | `node.go:597` | `key` | `[]byte` | `node.go:600` | — |
| `inode` | `node.go:597` | `value` | `[]byte` | `node.go:601` | — |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `rebalance` | `node.go:409` | 条件分支：<br>条件 `!n.unbalanced`（node.go:410）；<br>条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`（node.go:420）；成立时调用 `n.size`（node.go:420）、`n.minKeys`（node.go:420）；<br>条件 `n.parent == nil`（node.go:425）；成立时调用 `n.bucket.node`(n.inodes[0].pgid, n)（node.go:429）、`child.free`（node.go:444）；<br>条件 `n.numChildren() == 0`（node.go:451）；成立时调用 `n.numChildren`（node.go:451）、`n.parent.del`(n.key)（node.go:452）、`n.parent.removeChild`(n)（node.go:453）、`n.free`（node.go:455）、`n.parent.rebalance`（node.go:456）；<br>条件 `useNextSibling`（node.go:465）；成立时调用 `n.nextSibling`（node.go:466）；<br>条件 `else`（node.go:467）；成立时调用 `n.prevSibling`（node.go:468）；<br>条件 `useNextSibling`（node.go:472）；成立时调用 `child.parent.removeChild`(child)（node.go:476）、`n.parent.del`(target.key)（node.go:484）、`n.parent.removeChild`(target)（node.go:485）、`target.free`（node.go:487）；<br>条件 `else`（node.go:488）；成立时调用 `child.parent.removeChild`(child)（node.go:492）、`n.parent.del`(n.key)（node.go:500）、`n.parent.removeChild`(n)（node.go:501）、`n.free`（node.go:503）；<br>循环：<br>`for _, inode := range n.inodes {`（node.go:435、node.go:490）；<br>`for _, inode := range target.inodes {`（node.go:474）；<br>失败路径：<br>断言 `_assert(n.parent.numChildren() > 1, "parent must have at least 2 children")`（node.go:460）；<br>恢复/清理：<br>当 `n.parent == nil` 成立时，调用 `child.free`（node.go:444）；<br>当 `n.numChildren() == 0` 成立时，调用 `n.parent.removeChild`(n)（node.go:453）；<br>当 `n.numChildren() == 0` 成立时，调用 `n.free`（node.go:455）；<br>当 `useNextSibling` 成立时，调用 `child.parent.removeChild`(child)（node.go:476）；<br>当 `useNextSibling` 成立时，调用 `n.parent.removeChild`(target)（node.go:485）；<br>当 `useNextSibling` 成立时，调用 `target.free`（node.go:487）；<br>当 `else` 成立时，调用 `child.parent.removeChild`(child)（node.go:492）；<br>当 `else` 成立时，调用 `n.parent.removeChild`(n)（node.go:501）；<br>当 `else` 成立时，调用 `n.free`（node.go:503）；<br>源码顺序：<br>[状态写入] `n.unbalanced = false`（node.go:413） →<br>[状态写入] `n.bucket.tx.stats.Rebalance ++`（node.go:416） →<br>[状态写入] `n.isLeaf = child.isLeaf`（node.go:430） →<br>[状态写入] `n.inodes = child.inodes[:]`（node.go:431） →<br>[状态写入] `n.children = child.children`（node.go:432） →<br>[状态写入] `child.parent = n`（node.go:437） →<br>[状态写入] `n.bucket.nodes delete() delete(n.bucket.nodes, child.pgid)`（node.go:443） →<br>[实参求值] `n.parent.numChildren`（node.go:460） →<br>[实参求值] `n.parent.childIndex`(n)（node.go:464） →<br>[状态写入] `child.parent.children = append(child.parent.children, child)`（node.go:478） →<br>[状态写入] `target.inodes = append(target.inodes, n.inodes...)`（node.go:499） →<br>[主干] `n.parent.rebalance`（node.go:507） |
| `merge` | `page.go:144` | 条件分支：<br>条件 `len(a) == 0`（page.go:146）；<br>条件 `len(b) == 0`（page.go:149）； |
| `node.free` | `node.go:554` | 条件分支：<br>条件 `n.pgid != 0`（node.go:555）；成立时调用 `n.bucket.tx.db.freelist.free`(n.bucket.tx.meta.txid, n.bucket.tx.page(n.pgid))（node.go:556）、`n.bucket.tx.page`(n.pgid)（node.go:556）；<br>恢复/清理：<br>当 `n.pgid != 0` 成立时，调用 `n.bucket.tx.db.freelist.free`(n.bucket.tx.meta.txid, n.bucket.tx.page(n.pgid))（node.go:556）；<br>源码顺序：<br>[状态写入] `n.pgid = 0`（node.go:557） |
| `node.write` | `node.go:191` | 条件分支：<br>条件 `n.isLeaf`（node.go:193）；<br>条件 `else`（node.go:195）；<br>条件 `len(n.inodes) >= 0xFFFF`（node.go:199）；成立时调用 `fmt.Sprintf`("inode overflow: %d (pgid=%d)", len(n.inodes), p.id)（node.go:200）、`d`(pgid=%d)（node.go:200）；<br>条件 `p.count == 0`（node.go:205）；<br>条件 `i, item := range n.inodes`（node.go:211）；<br>条件 `n.isLeaf`（node.go:215）；成立时调用 `p.leafPageElement`(uint16(i))（node.go:216）；<br>条件 `else`（node.go:221）；成立时调用 `_assert`(elem.pgid != p.id, "write: circular dependency …")（node.go:226）、`p.branchPageElement`(uint16(i))（node.go:222）；<br>条件 `len(b) < klen+vlen`（node.go:234）；<br>循环：<br>`for i, item := range n.inodes`（node.go:211）；<br>失败路径：<br>失败返回 `panic(fmt.Sprintf("inode overflow: %d (pgid=%d)", len(n.inodes), p.id))`（node.go:200）；<br>断言 `_assert(len(item.key) > 0, "write: zero-length inode key")`（node.go:212）；<br>断言 `_assert(elem.pgid != p.id, "write: circular dependency occurred")`（node.go:226）；<br>源码顺序：<br>[状态写入] `p.flags \|= leafPageFlag`（node.go:194） →<br>[状态写入] `p.count = uint16(len(n.inodes))`（node.go:202） →<br>[主干] `n.pageElementSize`（node.go:210） →<br>[状态写入] `elem.pos = uint32(uintptr(unsafe.Pointer(&b[0])) - uintptr(unsafe.Pointer(elem)))`（node.go:217） →<br>[状态写入] `elem.flags = item.flags`（node.go:218） →<br>[状态写入] `elem.ksize = uint32(len(item.key))`（node.go:219） →<br>[状态写入] `elem.vsize = uint32(len(item.value))`（node.go:220） →<br>[状态写入] `elem.pgid = item.pgid`（node.go:225） |
| `node.read` | `node.go:161` | 条件分支：<br>条件 `i := 0; i < int(p.count); i++`（node.go:166）；<br>条件 `n.isLeaf`（node.go:168）；成立时调用 `p.leafPageElement`(uint16(i))（node.go:169）、`elem.key`（node.go:171）、`elem.value`（node.go:172）；<br>条件 `else`（node.go:173）；成立时调用 `p.branchPageElement`(uint16(i))（node.go:174）、`elem.key`（node.go:176）；<br>条件 `len(n.inodes) > 0`（node.go:182）；成立时调用 `_assert`(len(n.key) > 0, "read: zero-length node key")（node.go:184）；<br>条件 `else`（node.go:185）；<br>循环：<br>`for i := 0; i < int(p.count); i++`（node.go:166）；<br>失败路径：<br>断言 `_assert(len(inode.key) > 0, "read: zero-length inode key")`（node.go:178）；<br>断言 `_assert(len(n.key) > 0, "read: zero-length node key")`（node.go:184）；<br>源码顺序：<br>[状态写入] `n.pgid = p.id`（node.go:162） →<br>[状态写入] `n.isLeaf = ((p.flags & leafPageFlag) != 0)`（node.go:163） →<br>[状态写入] `n.inodes = make(inodes, int(p.count))`（node.go:164） →<br>[状态写入] `inode.flags = elem.flags`（node.go:170） →<br>[状态写入] `inode.key = elem.key()`（node.go:171） →<br>[状态写入] `inode.value = elem.value()`（node.go:172） →<br>[状态写入] `inode.pgid = elem.pgid`（node.go:175） →<br>[状态写入] `n.key = n.inodes[0].key`（node.go:183） |
| `node.spill` | `node.go:339` | 条件分支：<br>条件 `n.spilled`（node.go:341）；<br>条件 `err != nil`（node.go:350）；<br>条件 `node.pgid > 0`（node.go:362）；成立时调用 `tx.db.freelist.free`(tx.meta.txid, tx.page(node.pgid))（node.go:363）、`tx.page`(node.pgid)（node.go:363）；<br>条件 `err != nil`（node.go:369）；<br>条件 `p.id >= tx.meta.pgid`（node.go:374）；成立时调用 `fmt.Sprintf`("pgid (%d) above high water …", p.id, tx.meta.pgid)（node.go:375）、`pgid`(%d)（node.go:375）；<br>条件 `node.parent != nil`（node.go:382）；成立时调用 `_assert`(len(node.key) > 0, "spill: zero-length node key")（node.go:390）、`node.parent.put`(key, node.inodes[0].key, nil, node.pgid, 0)（node.go:388）；<br>条件 `key == nil`（node.go:384）；<br>条件 `n.parent != nil && n.parent.pgid == 0`（node.go:399）；成立时调用 `n.parent.spill`（node.go:401）；<br>循环：<br>`for i := 0; i < len(n.children); i++`（node.go:349）；<br>`for _, node := range nodes`（node.go:360）；<br>失败路径：<br>失败返回 `return err`（node.go:351、node.go:370）；<br>失败返回 `panic(fmt.Sprintf("pgid (%d) above high water mark (%d)", p.id, tx.meta.pgid))`（node.go:375）；<br>断言 `_assert(len(node.key) > 0, "spill: zero-length node key")`（node.go:390）；<br>恢复/清理：<br>当 `node.pgid > 0` 成立时，调用 `tx.db.freelist.free`(tx.meta.txid, tx.page(node.pgid))（node.go:363）；<br>源码顺序：<br>[主干] `sort.Sort`(n.children)（node.go:348） →<br>[状态写入] `n.children = nil`（node.go:356） →<br>[主干] `n.split`(tx.db.pageSize)（node.go:359） →<br>[状态写入] `node.pgid = 0`（node.go:364） →<br>[状态写入] `node.spilled = true`（node.go:379） →<br>[状态写入] `node.key = node.inodes[0].key`（node.go:389） →<br>[状态写入] `tx.stats.Spill ++`（node.go:394） |
| `node.split` | `node.go:250` | 条件分支：<br>条件 `b == nil`（node.go:260）；<br>循环：<br>`for`（node.go:254）； |
| `node.put` | `node.go:116` | 条件分支：<br>条件 `pgid >= n.bucket.tx.meta.pgid`（node.go:117）；成立时调用 `fmt.Sprintf`("pgid (%d) above high water …", pgid, n.bucket.tx.meta.pgid)（node.go:118）、`pgid`(%d)（node.go:118）；<br>条件 `len(oldKey) <= 0`（node.go:119）；<br>条件 `len(newKey) <= 0`（node.go:121）；<br>条件 `!exact`（node.go:130）；<br>失败路径：<br>失败返回 `panic(fmt.Sprintf("pgid (%d) above high water mark (%d)", pgid, n.bucket.tx.meta.pgid))`（node.go:118）；<br>失败返回 `panic("put: zero-length old key")`（node.go:120）；<br>失败返回 `panic("put: zero-length new key")`（node.go:122）；<br>断言 `_assert(len(inode.key) > 0, "put: zero-length inode key")`（node.go:140）；<br>源码顺序：<br>[实参求值] `bytes.Compare`(n.inodes[i].key, oldKey)（node.go:126） →<br>[主干] `sort.Search`(len(n.inodes), func(i int) bool { return bytes.Compare(n.inodes[i].key, oldKey) != -1 })（node.go:126） →<br>[实参求值] `bytes.Equal`(n.inodes[index].key, oldKey)（node.go:129） →<br>[状态写入] `n.inodes = append(n.inodes, inode{})`（node.go:131） →<br>[状态写入] `inode.flags = flags`（node.go:136） →<br>[状态写入] `inode.key = newKey`（node.go:137） →<br>[状态写入] `inode.value = value`（node.go:138） →<br>[状态写入] `inode.pgid = pgid`（node.go:139） |
| `node.nextSibling` | `node.go:92` | 条件分支：<br>条件 `n.parent == nil`（node.go:93）；<br>条件 `index >= n.parent.numChildren()-1`（node.go:97）；成立时调用 `n.parent.numChildren`（node.go:97）；<br>源码顺序：<br>[主干] `n.parent.childIndex`(n)（node.go:96） →<br>[主干] `n.parent.childAt`(index + 1)（node.go:100） |
| `node.size` | `node.go:40` | 循环：<br>`for i := 0; i < len(n.inodes); i++`（node.go:42）；<br>源码顺序：<br>[主干] `n.pageElementSize`（node.go:41） |
| `node.pageElementSize` | `node.go:65` | 条件分支：<br>条件 `n.isLeaf`（node.go:66）； |
| `node.splitTwo` | `node.go:273` | 条件分支：<br>条件 `len(n.inodes) <= (minKeysPerPage*2) \|\| n.sizeLessThan(pageSize)`（node.go:276）；成立时调用 `n.sizeLessThan`(pageSize)（node.go:276）；<br>条件 `fillPercent < minFillPercent`（node.go:282）；<br>条件 `fillPercent > maxFillPercent`（node.go:284）；<br>条件 `n.parent == nil`（node.go:294）；<br>源码顺序：<br>[主干] `n.splitIndex`(threshold)（node.go:290） →<br>[状态写入] `n.parent = &node{bucket: n.bucket, children: []*node{n}}`（node.go:295） →<br>[状态写入] `n.parent.children = append(n.parent.children, next)`（node.go:300） →<br>[状态写入] `next.inodes = n.inodes[splitIndex:]`（node.go:303） →<br>[状态写入] `n.inodes = n.inodes[:splitIndex]`（node.go:304） →<br>[状态写入] `n.bucket.tx.stats.Split ++`（node.go:307） |
| `node.minKeys` | `node.go:32` | 条件分支：<br>条件 `n.isLeaf`（node.go:33）； |
| `node.prevSibling` | `node.go:104` | 条件分支：<br>条件 `n.parent == nil`（node.go:105）；<br>条件 `index == 0`（node.go:109）；<br>源码顺序：<br>[主干] `n.parent.childIndex`(n)（node.go:108） →<br>[主干] `n.parent.childAt`(index - 1)（node.go:112） |
| `node.splitIndex` | `node.go:315` | 条件分支：<br>条件 `i >= minKeysPerPage && sz+elsize > threshold`（node.go:326）；<br>循环：<br>`for i := 0; i < len(n.inodes)-minKeysPerPage; i++`（node.go:319）； |
| `node.sizeLessThan` | `node.go:52` | 条件分支：<br>条件 `sz >= v`（node.go:57）；<br>循环：<br>`for i := 0; i < len(n.inodes); i++`（node.go:54）；<br>失败路径：<br>失败返回 `return false`（node.go:58）；<br>源码顺序：<br>[主干] `n.pageElementSize`（node.go:53） |

### 5.5.3 源码摘录

**`node.go:597-602`**

```go
// node.go:597-602
type inode struct {
	flags uint32
	pgid  pgid
	key   []byte
	value []byte
}
```

**`node.go:588-590`**

```go
// node.go:588-590
type nodes []*node

func (s nodes) Len() int           { return len(s) }
```

**`page.go:90-92`**

```go
// page.go:90-92
type pages []*page

func (s pages) Len() int           { return len(s) }
```

## 5.6 模块版图

第5章覆盖 1 个包（bolt）中的 11 个核心单元、601 行实现；所在包规模是 `bolt`（4,541 行）。（所选单元所在 2 个文件共 801 行；所选单元的实现行合计 601，不含注释与空行，逐单元行数见类型表。）

核心单元集中在 `node`、`page`、`pgids`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；第5章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 5.7 核心类型

下表按行数列出本章选入的 6 个类型，规模按所选单元计（第5章）。

### 5.7.1 `bolt`

`bolt` 的类型族以 `node`、`page` 为先导；

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `node` | 495 | 0 | node represents an in-memory, deserialized page. |
| `page` | 45 | 0 | 源码未附注释，按声明为类型，45 行、0 个公开入口 |
| `pgids` | 16 | 3 | 源码未附注释，按声明为类型，16 行、3 个公开入口，对外入口包括 `Len`、`Less`、`Swap` |
| `leafPageElement` | 14 | 0 | leafPageElement represents a node on a leaf page. |
| `branchPageElement` | 9 | 0 | branchPageElement represents a node on a branch page. |
| `PageInfo` | 6 | 0 | PageInfo represents human readable information about a page. |
<!-- /generated -->

本章 `bolt` 共记录 11 个单元（类型 11、函数 0、常量 0）；表内列出前 6 个，其余 5 个为 `nodes`、`pages`、`inode`、`inodes`、`pgid`。

## 5.8 关键 API 与源码坐标

<!-- generated:api -->

把 1 个包的关键入口与源码位置对应起来，共 9 条坐标（第5章），供按需跳转核对。

- `pgids.Len()` — `page.go:139`
- `pgids.Less()` — `page.go:141`
- `pgids.Swap()` — `page.go:140`
- `nodes.Len()` — `node.go:590`
- `nodes.Less()` — `node.go:592`
- `nodes.Swap()` — `node.go:591`
<!-- /generated -->

### 5.8.1 公开单元分类

<!-- generated:type-list -->

公开入口数列与 §5.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 11 | 0 | 0 | 9 |
<!-- /generated -->

### 5.8.2 逐类导读

第5章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。

开始逐类阅读前，先看第5章的包级依赖方向。同包相邻类型可顺带对照。

- **`node`**（类型，`bolt`）。规模：495 行、0 个公开方法，占包实现 11%，本章规模第 1。
- **`page`**（类型，`bolt`）。规模：45 行、0 个公开方法，占包实现 1%，本章规模第 2。
- **`pgids`**（类型，`bolt`）。规模：16 行、3 个公开方法，占包实现 0%，本章规模第 3。
- **`leafPageElement`**（类型，`bolt`）。规模：14 行、0 个公开方法，占包实现 0%，本章规模第 4。
- **`branchPageElement`**（类型，`bolt`）。规模：9 行、0 个公开方法，占包实现 0%，本章规模第 5。
- **`PageInfo`**（类型，`bolt`）。规模：6 行、0 个公开方法，占包实现 0%，本章规模第 6。
- **`inode`**（类型，`bolt`）。规模：6 行、0 个公开方法，占包实现 0%，本章规模第 7。
- **`nodes`**（类型，`bolt`）。规模：4 行、3 个公开方法，占包实现 0%，本章规模第 8。

### 5.8.3 源码坐标明细

<!-- generated:coords -->

本章主责包中 9 个公开入口的坐标全部列出，按类聚簇，可直接跳转阅读。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `pgids.Len()` | `page.go:139` | 公开入口（源码未附职责注释） |
| `pgids.Less()` | `page.go:141` | 公开入口（源码未附职责注释） |
| `pgids.Swap()` | `page.go:140` | 公开入口（源码未附职责注释） |
| `nodes.Len()` | `node.go:590` | 公开入口（源码未附职责注释） |
| `nodes.Less()` | `node.go:592` | 公开入口（源码未附职责注释） |
| `nodes.Swap()` | `node.go:591` | 公开入口（源码未附职责注释） |
| `pages.Len()` | `page.go:92` | 公开入口（源码未附职责注释） |
| `pages.Less()` | `page.go:94` | 公开入口（源码未附职责注释） |
| `pages.Swap()` | `page.go:93` | 公开入口（源码未附职责注释） |
<!-- /generated -->

#### 5.8.3.1 实质单元索引

<!-- generated:units -->

第5章公开的实质单元共 1 个，逐项列出名称与源码坐标。

```text
<!-- 围栏 ch-5:PageInfo-b5c37fab -->
`PageInfo`（`bolt`，type） — `page.go:130`
```
<!-- /generated -->

### 5.8.4 失败路径

<!-- generated:failure -->

本章源码切片来自 `bolt` 1 个包共 16 条失败入口（panic 7 条、assert 9 条）。可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `panic` | panic | invalid childAt(%d) on a leaf node | `node.go:75` |
| `panic` | panic | pgid (%d) above high water mark (%d) | `node.go:118` |
| `panic` | panic | put: zero-length old key | `node.go:120` |
| `panic` | panic | put: zero-length new key | `node.go:122` |
| `assert` | assert | put: zero-length inode key | `node.go:140` |
| `assert` | assert | read: zero-length inode key | `node.go:178` |
| `assert` | assert | read: zero-length node key | `node.go:184` |
| `panic` | panic | inode overflow: %d (pgid=%d) | `node.go:200` |
| `assert` | assert | write: zero-length inode key | `node.go:212` |
| `assert` | assert | write: circular dependency occurred | `node.go:226` |
| `panic` | panic | pgid (%d) above high water mark (%d) | `node.go:375` |
| `assert` | assert | spill: zero-length node key | `node.go:390` |
| `assert` | assert | parent must have at least 2 children | `node.go:460` |
| `assert` | assert | dereference: | `node.go:528` |
| `assert` | assert | dereference: zero-length inode key | `node.go:537` |
| `panic` | panic | mergepgids bad len %d < %d + %d | `page.go:161` |
<!-- /generated -->

### 5.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 46 条调用路径（其中可解析 46 条）：按入口→落点去重并剔除异常工厂与纯工具类终点后保留 32 条（剔除 14 条，含重复组合与静态解析中断）；下表按跳数降序列出 20 条，另有 12 条未列。
第5章按跳数降序下表最多列出 20 行，其余 12 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `nextSibling` · `node.go:92` | `_assert` · `db.go:1025` | 3 | `db.go:1025` | `node.childAt`（`node.go:100`） → `Bucket.node`（`node.go:77`） |
| `prevSibling` · `node.go:104` | `_assert` · `db.go:1025` | 3 | `db.go:1025` | `node.childAt`（`node.go:112`） → `Bucket.node`（`node.go:77`） |
| `childAt` · `node.go:73` | `_assert` · `db.go:1025` | 2 | `db.go:1025` | `Bucket.node`（`node.go:77`） |
| `free` · `node.go:554` | `DB.page` · `db.go:792` | 2 | `db.go:792` | `Tx.page`（`node.go:556`） |
| `rebalance` · `node.go:409` | `node.pageElementSize` · `node.go:65` | 2 | `node.go:65` | `node.size`（`node.go:420`） |
| `rebalance` · `node.go:409` | `freelist.free` · `freelist.go:111` | 2 | `freelist.go:111` | `node.free`（`node.go:455`） |
| `splitTwo` · `node.go:273` | `node.pageElementSize` · `node.go:65` | 2 | `node.go:65` | `node.sizeLessThan`（`node.go:276`） |
| `rebalance` · `node.go:409` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `rebalance` · `node.go:409` | `node.childIndex` · `node.go:81` | 1 | `node.go:81` | — |
| `dereference` · `node.go:523` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `free` · `node.go:554` | `freelist.free` · `freelist.go:111` | 1 | `freelist.go:111` | — |
| `nextSibling` · `node.go:92` | `node.childIndex` · `node.go:81` | 1 | `node.go:81` | — |
| `nextSibling` · `node.go:92` | `node.numChildren` · `node.go:87` | 1 | `node.go:87` | — |
| `prevSibling` · `node.go:104` | `node.childIndex` · `node.go:81` | 1 | `node.go:81` | — |
| `put` · `node.go:116` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `read` · `node.go:161` | `page.leafPageElement` · `page.go:58` | 1 | `page.go:58` | — |
| `read` · `node.go:161` | `page.branchPageElement` · `page.go:72` | 1 | `page.go:72` | — |
| `read` · `node.go:161` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `rebalance` · `node.go:409` | `node.minKeys` · `node.go:32` | 1 | `node.go:32` | — |
| `rebalance` · `node.go:409` | `node.numChildren` · `node.go:87` | 1 | `node.go:87` | — |
<!-- /generated -->

### 5.8.6 不变量

<!-- generated:invariants -->

注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`node.go:358` 是命中的一例）：第5章下表只列检测到的条目，并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `The first node will always be n.` | `node.go:358` |
<!-- /generated -->

## 5.9 阅读路径


1. 先读 `bolt` 的包入口说明与 `node`，建立第5章的职责边界。2. 再读 `node` 的内部实现，确认字段职责、参数约束与项目内/外部依赖边界。
  3. 最后按 §5.7 的类型表与后续章节补读 `bolt` 的其余实现，关注容量与失败路径。

第5章跨章衔接详见第6章《cmd/bolt：PageCommand 的入口路由》。

## 5.10 依赖方向

第5章覆盖包的包级依赖清单与第1章一致；第5章涉及的包依赖如下：

- 第5章 `bolt`：项目内出边 0 条（无）；

## 5.11 常见误区

- **误区**（第5章）：将 `bolt` 的 4,541 行当成 `node` 一个单元的实现量。
**为什么**：`node` 只占包行数的 11%（495 行）；第5章另有 7 个候选单元，全包共 23 个生产文件。最大文件 `db.go` 为 1,037 行。

- **误区**（第5章）：将 `bolt` 的 0 个项目内依赖理解成 `node` 没有外部边界。
**为什么**：第5章清单仍记录 16 个标准库/第三方导入（首项 `unsafe`）；入口仍通过 import 与运行库耦合。

## 5.12 术语对照

第5章出现的专业术语与书末术语表的对应关系：

- **bolt**（第5章）：第 1、2、3、4、5 章主责源码包，包含 23 个生产文件、4,541 行实现。清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **branchPageElement**（第5章）：第5章涉及的类型 `branchPageElement`。定义于 `page.go:97`，实现行 9 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **leafPageElement**（第5章）：第5章涉及的类型 `leafPageElement`。定义于 `page.go:110`，实现行 14 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **node**（第5章）：第5章涉及的类型 `node`。定义于 `node.go:11`，实现行 495 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **nodes**（第5章）：第5章涉及的类型 `nodes`。定义于 `node.go:588`，实现行 4 行（不含注释与空行）。公开入口 3 个（如 `Len`、`Less`、`Swap`）（[术语表](back/glossary.md)）。
- **page**（第5章）：第5章涉及的类型 `page`。定义于 `page.go:30`，实现行 45 行（不含注释与空行）；源码未附注释，按声明为类型，45 行、0 个公开入口（[术语表](back/glossary.md)）。
- **PageInfo**（第5章）：第5章涉及的类型 `PageInfo`。定义于 `page.go:130`，实现行 6 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **pages**（第5章）：第5章涉及的类型 `pages`。定义于 `page.go:90`，实现行 4 行（不含注释与空行）。公开入口 3 个（如 `Len`、`Less`、`Swap`）（[术语表](back/glossary.md)）。

## 5.13 回顾与导航

### 5.13.1 本章小结

本章覆盖 1 个包中的 11 个核心单元，主干为 `bolt`；核心单元包括 `node`（包内 type）、`page`（包内 type）、`pgids`（type）；
主路径围绕机制 `rebalance`（`node.go:409`） 展开。规模上，所属包 `bolt` 的规模与 `node` 的实现行见 §5.7；主机制 `rebalance` 的入口、主干与落点见关键流程节。
依赖与入口坐标见 §5.8。

### 5.13.2 延伸思考

**1. 🟢★ 同文件 `node.go` 中 `node` 与 `nodes` 的行数与公开方法列在 §5.7 类型表：说明它们各自承担的职责，并举一个入口说明两者的调用关系（给出坐标）。**

> 提示：对照 §5.7 类型表的行数、公开方法与职责列，再打开 `node.go` 核对 `node` 与 `nodes` 的入口坐标。
> 回顾：§5.7 类型表的行数、公开方法与职责列

**2. 🟢★★ 以 `node`（node.go:11）与 `pgids`（page.go:137）为对照：对照 §5.7 类型表的行数、公开方法与职责列，说明它们在 `bolt` 中各自负责什么，并用一个调用点给出调用方向。**

> 提示：先看 §5.7 类型表这两行的公开方法与职责列，再打开 node.go:11 核对谁调用谁。
> 回顾：§5.7 的 `node` 行

**3. 🔵★★★ 在 `bolt` 的失败入口 `node.go:75`（panic：invalid childAt(%d) on a leaf node）上：说明触发条件与调用方如何得到失败结果。**

> 提示：失败路径表在 §5.8；对照 `node.go:75` 所在方法的分支。确认失败前哪些状态已经改变。
> 回顾：§5.8 的失败路径表

**4. 🟠★★★★ 围绕 `node.go:358` 记录的注释「The first node will always be n」：`node` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §5.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§5.8 的不变量表

### 5.13.3 阅读检查清单

第5章给出 5 条自查项，逐条确认后再进入下一章。

1. 对照 §5.8 的调用路径表：沿 `nextSibling`（`node.go:92`）到 `_assert`（`db.go:1025`）的 3 跳调用。写出每一跳的调用点坐标，并指出哪一跳是调用终点。

2. `pgids` 没有源码注释：§5.7 类型表的职责列标为 —；请从声明与入口清单中读出它的职责。

3. `node`（node.go:11）的公开方法列为 0；沿 `bolt` 的调用路径说明它承担的内部协作，并给出一个调用点坐标。

4. `bolt` 没有项目内依赖，外部/标准库导入（如 `unsafe`）在 §5.10 依赖方向一节单列。改动 `node` 的内部调用入口时，为什么外部导入仍要核对？请指出 §5.10 依赖方向一节中的一个外部包，
  并说明它不参与反向依赖统计。

5. 对照 §5.8 的失败路径与不变量附录，各举一例：写出失败入口与不变量的坐标，说明二者是否来自 `node` 的同一个公开入口。

### 5.13.4 跨章索引

<!-- generated:cross-index -->

第5章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 5.13.5 延展阅读

- 读完第5章后，详见第6章《cmd/bolt：PageCommand 的入口路由》。对照本章的调用终点查看下一层的实现与边界。
