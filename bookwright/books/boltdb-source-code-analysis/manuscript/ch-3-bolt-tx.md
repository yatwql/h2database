# 第3章 bolt｜Tx、TxStats：基础支撑

> **本章导读**：第3章围绕《bolt｜Tx、TxStats：基础支撑》的机制与边界展开，覆盖 1 个包中的 3 个核心单元（1 个文件、573 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第3章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第3章 `bolt` 中本章 3 个单元的职责边界（1 个文件、573 行实现）
> - 说清第3章 `Tx` 的 19 个公开入口（517 行实现）与它在 `bolt` 里的位置
> - 说清第3章 `TxStats` 的 1 个公开入口（55 行实现）与它在 `bolt` 里的位置

先从 `bolt` 的 `Tx` 入口看起：

```go
// tx.go:65-67
func (tx *Tx) ID() int {
	return int(tx.meta.txid)
}
```

## 3.1 机制总览


第3章《bolt｜Tx、TxStats：基础支撑》围绕 1 个包中的 3 个核心单元（1 个文件、573 行）展开。承载状态的核心类型包括 `Tx`（`tx.go:24`，517 行、19 个公开入口）；共 9 个字段，
如 `writable`: bool、`managed`: bool、`db`: *DB、`meta`: *meta；`root`: Bucket、`pages`: map[pgid]*page；
`TxStats`（`tx.go:627`，55 行、1 个公开入口）；共 12 个字段，如 `PageCount`: int、`PageAlloc`: int、`CursorCount`: int；`NodeCount`: int、
`NodeDeref`: int、`Rebalance`: int；`txid`（`tx.go:14`，1 行、0 个公开入口），是 1 行的包内类型声明（0 个公开方法）；

txid 作为字段与参数引用的内部类型，不构成对外 API 入口。

第3章口径：调用路径记录数指所选源码文件内记录的入口→落点行数（含静态解析中断）。跳指跨函数调用边数；主干指入口顶层语句的调用步骤（实参求值单列）；分支指条件头与失败分支；落点指路径终点。

数据与控制流沿机制档案展开：机制 `Commit`（`tx.go:144`）覆盖 23 个同簇入口；落点分布在 `DB` 的 `page`等 4 个方法；`freelist` 的 `free_count`等 7 个方法；
`Bucket` 的 `Cursor`等 3 个方法；另有 6 个落点（4 个实现单元）；入口→落点路径统计见 §3.8.5，主干步骤与失败分支见 §3.5.2。

风险侧不变量示例见 `tx.go:20`：
「IMPORTANT: You must commit or rollback transactions when you are done with them.」（原文列于 §3.8.6 不变量表）；失败入口示例 `tx.go:241`：
「managed tx rollback not allowed」（原文列于 §3.8.4 失败路径表）。


<!-- generated:architecture-map -->

如图 3-1 所示，本章 1 个源码包按职责分层。箭头标注包间依赖或文件间协作方向，先据此建立第3章的系统地图。

**图 3-1: 标注系统位置、协作方向与依赖边界**

```text
<!-- 围栏 ch-3:3-1 -->
系统地图与协作边界：
基础层 · 包 bolt（23 文件 · 4,541 行（本章 573 行））
  ┌──────────┐
  │ db.go    │
  │ 1,037 行 │
  └──────────┘
  ┌───────────┐
  │ bucket.go │
  │ 777 行    │
  └───────────┘
  ┌────────────────────────────────────┐
  │ tx.go                              │
  │ 3 个单元 · 686 行 · 公开入口 20 个 │
  │ Tx、TxStats、txid                  │
  └────────────────────────────────────┘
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
  tx.go ──18 条路径──▶ freelist.go：Commit → freelist.free（tx.go:176）
  tx.go ──16 条路径──▶ db.go：Commit → DB.grow（tx.go:190）
  tx.go ──10 条路径──▶ bucket.go：Commit → Bucket.rebalance（tx.go:156）
  db.go ──3 条路径──▶ tx.go：Sub → TxStats.Sub（db.go:957）
  tx.go ──3 条路径──▶ bolt_linux.go：write → fdatasync（tx.go:521）
入向依赖 · 包 cmd/bolt（项目内调用方，依赖 `bolt`）
外部依赖见前文章节图示。

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：包行下缩进的方框为节选的源码文件（按行数排序），标注行数与核心单元；未列出的文件数见图内说明；
文件间箭头为跨文件协作（按调用路径聚合，数字为路径条数），包外箭头为项目内包依赖（数字为引用次数）

源码参考：db.go:957、tx.go:156、tx.go:176 等 5 处
<!-- 示意：系统地图与协作边界（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:data-model -->

如图 3-2 所示，3 个核心类型按调用协作关系排列。标注规模与公开入口数，帮助定位第3章的状态承载者。

**图 3-2: 梳理核心类型与协作关系**

```text
<!-- 围栏 ch-3:3-2 -->
核心类型与协作关系：
包 bolt（3）
┌────────────────────────┐  ┌──────────────────────┐  ┌─────────────────────┐
│ Tx                     │  │ TxStats              │  │ txid                │
│ 517 行 · 19 个公开入口 │  │ 55 行 · 1 个公开入口 │  │ 1 行 · 0 个公开入口 │
│ tx.go:24               │  │ tx.go:627            │  │ tx.go:14            │
└────────────────────────┘  └──────────────────────┘  └─────────────────────┘
字段引用类型：db: *DB（tx.go:27）、meta: *meta（tx.go:28）、root: Bucket（tx.go:29）
  pages: map[pgid]*page（tx.go:30）
  stats: TxStats（tx.go:31）、commitHandlers: []func()（tx.go:32）
  RebalanceTime: time.Duration（tx.go:641）
  SpillTime: time.Duration（tx.go:646）、WriteTime: time.Duration（tx.go:650）
调用协作者：freelist（freelist.go:11）

类型协作（箭头为可证源码调用点与字段类型边）：
  ├─   Tx ──方法调用──▶ Bucket（tx.go:115）
  ├─   Tx ──字段 root──▶ Bucket（tx.go:29）
  ├─   Tx ──字段 db──▶ DB（tx.go:27）
  ├─   Tx ──方法调用──▶ DB（tx.go:580）
  ├─   Tx ──方法调用──▶ TxStats（tx.go:280）
  ├─   Tx ──字段 stats──▶ TxStats（tx.go:31）
  ├─   Tx ──方法调用──▶ freelist（tx.go:386）
  └─   Tx ──字段 meta──▶ meta（tx.go:28）
图例：字段＝字段类型边；方法调用＝可证调用点；方法引用＝调用协作者
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 3-3 所示，1 条关键调用路径按起止顺序列出。箭头区分主干步骤与条件分支，坐标可回查第3章源码。

**图 3-3: 梳理 Commit 主路径与条件分支**

```text
<!-- 围栏 ch-3:3-3 -->
Commit 主路径与条件分支：
入口：Commit（tx.go:144）
  │ 顺序调用
  ▼ [第 1 步] tx.root.rebalance（tx.go:156）
  │ 顺序调用
  ▼ [第 2 步] tx.root.spill（tx.go:163）
  │ 顺序调用
  ▼ [第 3 步] tx.db.freelist.free（tx.go:176）
     步骤注记：实参求值 tx.db.page（tx.go:176）
  │ 顺序调用
  ▼ [第 4 步] tx.allocate（tx.go:177）
     步骤注记：实参求值 tx.db.freelist.size（tx.go:177）
  │ 顺序调用
  ▼ [第 5 步] tx.db.freelist.write（tx.go:182）
  │ 顺序调用
  ▼ [第 6 步] tx.write（tx.go:198）
  │ 顺序调用
  ▼ [第 7 步] tx.writeMeta（tx.go:221）
  │ 顺序调用
  ▼ [第 8 步] tx.close（tx.go:228）

循环体调用（不进入主干）：共 1 处
  ├─ [循环内调用（不进入主干）] fn（tx.go:232）

条件/失败分支（不进入主干）：共 12 处
  ├─ [仅条件路径进入（无调用）：tx.db == nil] tx.db == nil（tx.go:146）
  ├─ [仅条件路径进入（无调用）：!tx.writable] !tx.writable（tx.go:148）
  ├─ [仅条件路径进入（无调用）：tx.stats.Rebalance > 0] tx.stats.Rebalance > 0（tx.go:157）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:164）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:179）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:183）
  ├─ [仅条件或失败路径进入：tx.meta.pgid > opgid] tx.db.grow（tx.go:190）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:191）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:199）
  ├─ [仅条件或失败路径进入：tx.db.StrictMode；调用 `tx.Check`、`err.Error`] tx.Check（tx.go:206）
  ├─ [仅条件路径进入（无调用）：len(errs) > 0] len(errs) > 0（tx.go:215）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:222）
<!-- 示意：Commit 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 3.2 经典设计与风险要点

### 3.2.1 证据约束综述

<!-- longform:architecture -->

第3章涉及 1 个包中的 3 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `Tx` 为主干（`tx.go:24`，517 行、19 个公开入口）。`TxStats` 为下一级支撑（`tx.go:627`，55 行、1 个公开入口）。

`Tx`（`tx.go:24`）的字段模型：`writable`: bool（`tx.go:25`）；`managed`: bool（`tx.go:26`）；
`db`: *DB（`tx.go:27`）；`meta`: *meta（`tx.go:28`）；`root`: Bucket（`tx.go:29`）；
`pages`: map[pgid]*page（`tx.go:30`）；共 9 项，其余见数据模型表；类型分布 bool 2 项、*DB 1 项、
*meta 1 项。Bucket 1 项、TxStats 1 项、[]func() 1 项。int 1 项、map[pgid]*page 1 项。

`TxStats`（`tx.go:627`）的字段模型：`PageCount`: int（`tx.go:629`）；`PageAlloc`: int（`tx.go:630`）；`CursorCount`: int（`tx.go:633`）；
`NodeCount`: int（`tx.go:636`）；`NodeDeref`: int（`tx.go:637`）；`Rebalance`: int（`tx.go:640`）；共 12 项，其余见数据模型表；类型分布 int 9 项、
time.Duration 3 项。

关键流程从 `Commit`（`tx.go:144`）经 3 跳到 `freelist.allocate`（`freelist.go:67`）。路径明细见 §3.3.2。

约束示例见 `tx.go:20`：「IMPORTANT: You must commit or rollback transactions when you are done with them」；失败示例见 `tx.go:145`：
「managed tx commit not allowed」；第3章共记录不变量 2 条、失败入口 6 条。

<!-- /longform:architecture -->

### 3.2.2 核心类型与证据坐标

- `Tx`（`bolt`，type）：声明坐标 `tx.go:24`。规模与公开入口见 §3.7 表。
- `TxStats`（`bolt`，type）：声明坐标 `tx.go:627`。规模与公开入口见 §3.7 表。
- `txid`（`bolt`，type）：声明坐标 `tx.go:14`。规模与公开入口见 §3.7 表；包内类型/标识符声明，无公开入口。

### 3.2.3 关键协作路径

- `Check`（`tx.go:377`）→ `freelist.free_count`（`freelist.go:41`），3 跳。
- `Commit`（`tx.go:144`）→ `freelist.allocate`（`freelist.go:67`），3 跳。
- `CopyFile`（`tx.go:355`）→ `Tx.Size`（`tx.go:75`），3 跳。
- 其余路径的入口与落点见 §3.8.5，该节在表前核对总条数与未列条数。

<!-- generated:design-risks -->

### 3.2.4 设计约束与风险要点

- **依赖角色**：第3章`bolt`（基础层，被项目内包依赖 1 处）。
- **关键不变量**：坐标 `tx.go:20`、`tx.go:239`（见 §3.2.1）。
- **失败边界**：共 6 条，坐标 `tx.go:145`、`tx.go:147`、`tx.go:149`。
<!-- /generated -->

### 3.2.5 源码摘录

以下摘录对应 `tx.go:24-41`，用于核对实现与注释摘要是否一致：

`Tx` 的`struct` 处如下：

```go
// tx.go:24-41
type Tx struct {
	writable       bool
	managed        bool
	db             *DB
	meta           *meta
	root           Bucket
	pages          map[pgid]*page
	stats          TxStats
	commitHandlers []func()

	// WriteFlag specifies the flag for write-related methods like WriteTo().
	// Tx opens the database file with the specified flag to copy the data.
	//
	// By default, the flag is unset, which works well for mostly in-memory
	// workloads. For databases that are much larger than available RAM,
	// set the flag to syscall.O_DIRECT to avoid trashing the page cache.
	WriteFlag int
}
```

**`tx.go:627-651`**

```go
// tx.go:627-651
type TxStats struct {
	// Page statistics.
	PageCount int // number of page allocations
	PageAlloc int // total bytes allocated

	// Cursor statistics.
	CursorCount int // number of cursors created

	// Node statistics
	NodeCount int // number of node allocations
	NodeDeref int // number of node dereferences

	// Rebalance statistics.
	Rebalance     int           // number of node rebalances
	RebalanceTime time.Duration // total time spent rebalancing

	// Split/Spill statistics.
	Split     int           // number of nodes split
	Spill     int           // number of nodes spilled
	SpillTime time.Duration // total time spent spilling

	// Write statistics.
	Write     int           // number of writes performed
	WriteTime time.Duration // total time spent writing to disk
}
```

**`tx.go:14-14`**

```go
// tx.go:14-14
type txid uint64
```

## 3.3 关键流程与协作机制

第3章先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 3.3.1 机制综述

<!-- longform:flows -->

机制 `Commit`（`tx.go:144`）先以断言 `_assert(!tx.managed, "managed tx commit not allowed")`（`tx.go:145`） 拒绝不合法调用，
再检查 条件 `tx.db == nil`（`tx.go:146`）成立时 `return ErrTxClosed`；条件 `!tx.writable`（`tx.go:148`）成立时 `return ErrTxNotWritable`，
入口判断在主干之前。主干步序与条件分支已在 §3.5.2 按源码顺序列出（见本章调用路径表），本节只补顺序因果。写盘顺序与失败回滚的因果与取舍见 §3.4.1（坐标 `tx.go:198`、`tx.go:221`、`tx.go:170`）。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §3.3.2；清单共记录 63 条调用路径，入口与落点见 §3.8.5。调用方从这些入口进入 `Tx` 所在实现单元。

不变量示例，见 §3.2.1 与 §3.8.6 不变量表（坐标 `tx.go:20`、`tx.go:239`）。失败入口，
见 §3.2.1 与 §3.8.4 失败路径表（坐标 `tx.go:145`、`tx.go:147`、`tx.go:149`）。

<!-- /longform:flows -->

### 3.3.2 调用链与依赖证据

<!-- generated:flows-evidence -->

**代表性调用路径**

- `Check`（`tx.go:377`） → `Tx.check` → `freelist.count` → `freelist.free_count`（终点坐标 `freelist.go:41`），3 跳
- `Commit`（`tx.go:144`） → `Tx.allocate` → `DB.allocate` → `freelist.allocate`（终点坐标 `freelist.go:67`），3 跳
- `CopyFile`（`tx.go:355`） → `Tx.Copy` → `Tx.WriteTo` → `Tx.Size`（终点坐标 `tx.go:75`），3 跳
- `CreateBucketIfNotExists`（`tx.go:114`） → `Bucket.CreateBucketIfNotExists` → `Bucket.CreateBucket` → `Bucket.Cursor`（终点坐标 `bucket.go:89`），3 跳
- `checkBucket`（`tx.go:418`） → `Tx.forEachPage` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），3 跳
- `rollback`（`tx.go:249`） → `freelist.reload` → `freelist.read` → `freelist.reindex`（终点坐标 `freelist.go:242`），3 跳
- `Bucket`（`tx.go:100`） → `Bucket.Bucket` → `Bucket.Cursor`（终点坐标 `bucket.go:89`），2 跳
- `Commit`（`tx.go:144`） → `Bucket.spill` → `Bucket.Cursor`（终点坐标 `bucket.go:89`），2 跳

**跨单元被调证据**（第3章）

- `Sub`（`db.go:947`）→ `TxStats.Sub`（`tx.go:671`）。1 跳，调用点 `db.go:957`（跨单元被调）
- `add`（`db.go:961`）→ `TxStats.add`（`tx.go:653`）。1 跳，调用点 `db.go:962`（跨单元被调）
- `removeTx`（`db.go:545`）→ `TxStats.add`（`tx.go:653`）。1 跳，调用点 `db.go:570`（跨单元被调）

**第3章机制调用链**

- 机制 `Commit`（`tx.go:144`）：23 个同簇入口。落点包括 `DB` 的 `page`等 4 个方法（`db.go:792`）；`freelist` 的 `free_count`等 7 个方法（`freelist.go:41`）；`Bucket` 的 `Cursor`等 3 个方法（`bucket.go:89`）；另有 6 个落点（4 个实现单元）。

**依赖协作关系**（第3章）

第3章记录的包级依赖与第1章所列相同，共 16 条（项目内 0 条、外部 16 条）；

**流程约束与失败点**

- **调用路径**：第3章共 63 条，示例 `Check` → `freelist.free_count`（3 跳，`tx.go:377` → `freelist.go:41`）
- **依赖协作**：第3章的依赖方向见“依赖方向”一节；
- **不变量**：第3章共记录 2 条，坐标 `tx.go:20`、`tx.go:239`
- **失败入口**：第3章共记录 6 条，坐标 `tx.go:145`、`tx.go:147`、`tx.go:149`
<!-- /generated -->

### 3.3.3 源码摘录

**`Commit（tx.go:144-170）`**

```go
// tx.go:144-170
func (tx *Tx) Commit() error {
	_assert(!tx.managed, "managed tx commit not allowed")
	if tx.db == nil {
		return ErrTxClosed
	} else if !tx.writable {
		return ErrTxNotWritable
	}

	// TODO(benbjohnson): Use vectorized I/O to write out dirty pages.

	// Rebalance nodes which have had deletions.
	var startTime = time.Now()
	tx.root.rebalance()
	if tx.stats.Rebalance > 0 {
		tx.stats.RebalanceTime += time.Since(startTime)
	}

	// spill data onto dirty pages.
	startTime = time.Now()
	if err := tx.root.spill(); err != nil {
		tx.rollback()
		return err
	}
	tx.stats.SpillTime += time.Since(startTime)

	// Free the old root bucket.
	tx.meta.root.root = tx.root.root
// ... 省略：其余 65 行未展示（完整块 tx.go:144-236）
```

**`Page（tx.go:601-624）`**

```go
// tx.go:601-624
func (tx *Tx) Page(id int) (*PageInfo, error) {
	if tx.db == nil {
		return nil, ErrTxClosed
	} else if pgid(id) >= tx.meta.pgid {
		return nil, nil
	}

	// Build the page info.
	p := tx.db.page(pgid(id))
	info := &PageInfo{
		ID:            id,
		Count:         int(p.count),
		OverflowCount: int(p.overflow),
	}

	// Determine the type (or if it's free).
	if tx.db.freelist.freed(pgid(id)) {
		info.Type = "free"
	} else {
		info.Type = p.typ()
	}

	return info, nil
}
```

**`writeMeta（tx.go:547-567）`**

```go
// tx.go:547-567
func (tx *Tx) writeMeta() error {
	// Create a temporary buffer for the meta page.
	buf := make([]byte, tx.db.pageSize)
	p := tx.db.pageInBuffer(buf, 0)
	tx.meta.write(p)

	// Write the meta page to file.
	if _, err := tx.db.ops.writeAt(buf, int64(p.id)*int64(tx.db.pageSize)); err != nil {
		return err
	}
	if !tx.db.NoSync || IgnoreNoSync {
		if err := fdatasync(tx.db); err != nil {
			return err
		}
	}

	// Update statistics.
	tx.stats.Write++

	return nil
}
```

## 3.4 经典设计与权衡

第3章围绕 3 个核心单元归纳机制链背后的经典设计选择、约束、代价与适用边界；依赖计数见“依赖方向”一节。

### 3.4.1 设计取舍综述

<!-- longform:tradeoffs -->

本章的经典设计取舍围绕 `Tx`、`TxStats`、`txid` 展开。依据来自源码注释与失败分支。

写盘顺序：要解决的是崩溃恢复时恢复逻辑只能按 meta 页定位已经写出的数据页，因此数据页必须先于 meta 页落盘。做法是`tx.write`（`tx.go:198`）先于 `tx.writeMeta`（`tx.go:221`）执行；
写盘前，源码已更新 `tx.meta.root.root`（`tx.go:170`）、`tx.meta.freelist`（`tx.go:186`） 等 meta 字段；
`tx.write` 调用处注释是「Write dirty pages to disk.」；`tx.writeMeta` 调用处注释是「Write meta to disk.」；
必须满足的不变量是`tx.writeMeta` 落盘时其指向的数据页已经写出：先写数据页、最后由 `tx.writeMeta` 写 meta；因此 meta 页在落盘时指向已经写出的数据页。

否则 meta 页先落盘或中途崩溃，恢复时会按 meta 页读到尚未写出的数据页，留下指向未写完数据的悬空引用。坐标：`tx.go:198`、`tx.go:221`、`tx.go:170`、`tx.go:186`。

持久化边界：`Commit` 的主干写盘阶段依次为 `tx.write` → `tx.writeMeta`。`tx.write`在 `tx.go:521` 调用 `fdatasync`。
受条件 `!tx.db.NoSync || IgnoreNoSync`（`tx.go:520`） 控制。`tx.writeMeta`在 `tx.go:558` 调用 `fdatasync`。
受条件 `!tx.db.NoSync || IgnoreNoSync`（`tx.go:557`） 控制。两者之间夹着 `tx.Check`（`tx.go:206`）（条件 `tx.db.StrictMode`，`tx.go:205`）。

双 meta 页轮换：要解决的是单份 meta 页在写入中途崩溃会失去唯一可用元数据。需要在两份 meta 页之间保留上一版本的可用副本。
做法是`meta.write` 把 `p.id` 设为 `pgid(m.txid % 2)`（`db.go:1008`）。按 txid 在两份 meta 页之间交替选择写入页；
`DB.meta` 的注释写明「We have to return the meta with the highest txid which doesn't fail validation.」（`db.go:804`）；
读取时按条件 `db.meta1.txid > db.meta0.txid`（`db.go:809`）比较两份页的 txid，选更高的一页；再调用 `metaA.validate`（`db.go:815`）、
`metaB.validate`（`db.go:817`） 校验，失败则回退另一页；

必须满足的不变量是每个事务只覆盖两份 meta 页中的一份。另一份保留上一 txid 的可用状态；读取时选 txid 最高且通过校验的一页。否则两页同时被覆盖或跳过校验只取固定页，崩溃后可能丢失上一可用版本，或选中校验失败的半写页。坐标：
`db.go:1008`、`db.go:804`、`db.go:809`、`db.go:815`。

并发契约：`Tx.Check` 返回 `<-chan error`。入口在 `tx.go:378` 创建 channel 并以 `go tx.check` 在 goroutine 中运行（`tx.go:379`）。
随后把 channel 返回给调用方。`Commit` 在条件 `tx.db.StrictMode`（`tx.go:205`） 成立时从该 channel 逐条读取错误直到 channel 关闭，
并在有错时 panic 终止提交（`tx.go:216`）；
注释写明「If strict mode is enabled then perform a consistency check. Only the first consistency error is reported in the panic.」。



`Commit` 要解决的是写路径中途失败会留下半完成状态，调用方不应接手脏状态。
做法是先以断言 `_assert(!tx.managed, "managed tx commit not allowed")`（`tx.go:145`） 直接拒绝无效调用，再以 `tx.db == nil`、
`!tx.writable`（`tx.go:146`、`tx.go:148`）直接拒绝无效调用。把校验放在首个状态写入之前，避免先改状态再失败；进入写路径后，
6 处失败返回都先调用 `tx.rollback`（如 `tx.go:164`）再返回错误。用一次回滚换取调用方不必处理半完成状态；另有 1 处以 panic 终止流程（`tx.go:216`）。这类失败不再走回滚路径；
必须满足的不变量是失败返回前先回滚本步写入，事务结果只保留完整提交或完整回滚。否则失败分支不先回滚，返回错误后仍会留下半完成状态供后续读写使用。

坐标：`tx.go:145`、`tx.go:146`、`tx.go:148`、`tx.go:164`。

回调时机：要解决的是提交回调若在锁仍被持有或事务尚未收束时运行。会重入未释放的锁并看到未完成状态。做法是`Tx.Commit` 的回调在 `tx.close` 之后执行：
先调用 `tx.close`（`tx.go:228`，注释「Finalize the transaction.」）完成收束与锁释放，
再在循环 `for _, fn := range tx.commitHandlers`（`tx.go:232`）中调用回调 `fn`
（注释「Execute commit handlers now that the locks have been removed.」）；必须满足的不变量是回调在 `tx.close` 完成之后执行。此时事务已关闭、锁已释放，
回调可安全发起新的读写。否则把回调放在 `tx.close` 之前，锁尚未释放。回调重入同一存储会被阻塞或死锁，或读到未收束的事务视图。

坐标：`tx.go:228`、`tx.go:227`、`tx.go:232`、`tx.go:230`。

失败入口的 2 条断言围绕字段 `managed`：`tx.go:145`「managed tx commit not allowed」、`tx.go:241`「managed tx rollback not allowed」。
在调用入口处直接以断言拒绝。

初始化边界：要解决的是写者会继续修改其持有的可变状态，而已经打开的事务需要固定在打开时的快照上。
做法是`Tx.init` 在 `db.meta`（`tx.go:50`）处复制状态（注释「Copy the meta page since it can be changed by the writer.」，`tx.go:48`）；
条件 `tx.writable`（`tx.go:58`）成立时才进入 `txid`（`tx.go:60`）；必须满足的不变量是复制出的副本让不同事务各自持有独立视图。写者之后的修改不会改动已打开事务看到的状态，
已读事务的视图不受写者修改影响。否则多个事务共享同一可变对象，写者后续修改会直接改写已打开事务看到的内容。快照隔离与已读事务的稳定性被破坏。坐标：`tx.go:50`、`tx.go:48`、`tx.go:44`、`tx.go:58`。

持有者不释放会阻塞后续请求。做法是`Tx.close` 在条件 `tx.writable` 下调用 `tx.db.rwlock.Unlock`（`tx.go:272`）；
`Tx.close` 在条件 `tx.writable` 下调用 `tx.db.statlock.Unlock`（`tx.go:281`）；
`DB.removeTx` 调用 `db.mmaplock.RUnlock`（`db.go:547`）；`DB.removeTx` 调用 `db.metalock.Unlock`（`db.go:565`）；
`DB.removeTx` 调用 `db.statlock.Unlock`（`db.go:571`）；恢复后续写事务与 mmap 重映射的进入条件。坐标：`tx.go:272`、`tx.go:281`、`db.go:547`、
`db.go:565`。

收束路径：`Tx.close` 在条件 `tx.writable`（`tx.go:264`）成立时按源码顺序执行 `tx.db.freelist.free_count`、`pending_count`、
`size`（`tx.go:266`）；置 `tx.db.rwtx = nil`（`tx.go:271`）；`tx.db.rwlock.Unlock`（`tx.go:272`）；`tx.db.statlock.Lock`；
写入 `tx.db.stats.FreePageN` 等 4 项状态（`tx.go:276`）；`tx.db.stats.TxStats.add`（`tx.go:280`）；`tx.db.statlock.Unlock`。
另一分支走 `tx.db.removeTx`。

收尾清空 `tx.db`、清空 `tx.meta`、重置 `tx.root` 为 `Bucket{tx: tx}`、清空 `tx.pages`（`tx.go:287`）。

统计归并：`Tx.Commit` 的 `tx.stats.RebalanceTime`（`tx.go:158`）；
`Tx.allocate` 的 `tx.stats.PageCount`（`tx.go:467`） 等累计写入在 `Tx.close` 内通过 `tx.db.stats.TxStats.add`（`tx.go:280`） 合并。

受管标记：字段 `managed`（`tx.go:26`） 在入口断言中被检查。`Tx.Commit`、`Tx.Rollback` 的断言据此直接拒绝该调用；该标记由外层托管路径设置，事务自身不再执行被禁止的提交或回滚。

脏页缓存：
字段 `pages`（`tx.go:30`）（`map[pgid]*page`）记录本事务分配过的页；`Tx.allocate` 中写 `tx.pages[p.id]` = `p`（`tx.go:464`）。`Tx.write` 中写
`tx.pages` = `make(map[pgid]*page)`（`tx.go:481`）。`Tx.close` 中写 `tx.pages` = `nil`（`tx.go:290`）。
`Tx.page` 先检查条件 `tx.pages != nil`（`tx.go:573`），命中缓存直接返回；未命中才调用 `tx.db.page`（`tx.go:580`） 读取页数据。

- **取舍结论**（`tx.go:37`）：结论：默认不启用该标志，按负载需要再显式设置；理由：默认不设置标志，适合以内存为主的负载；数据库远大于可用内存时改用 O_DIRECT，避免冲刷操作系统页缓存。

- **取舍结论**（`tx.go:174`）：结论：按偏大的上界估算并分配所需页数；理由：高估只会多占一些空间，低估会破坏后续页分配安全，后果更坏。

- **取舍结论**（`tx.go:352`）：结论：复制整库期间保持一个读事务；理由：使复制进行期间数据库仍可被安全继续使用。

- **取舍结论**（`tx.go:372`）：结论：写事务上可并发执行该检查；理由：大库或子桶很多时会因缓存产生较高开销；只读事务可移除该开销，但代价是不能同时运行其他写事务。


<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 3.4.2 权衡与约束要点

- **核心单元**：`Tx`（`tx.go:24`）
- **依赖方向**：第3章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）
- **注释级取舍依据**：`tx.go:37`「By default, the flag is unset, which works well for mostly in-memory workloads.」；
`tx.go:48`「Copy the meta page since it can be changed by the writer.」；
`tx.go:84`「Cursor creates a cursor associated with the root bucket.」。
- **关键不变量**：共 2 条，坐标 `tx.go:20`、`tx.go:239`。不变量表见 §3.8.6 不变量表
- **失败入口**：共 6 条，坐标 `tx.go:145`、`tx.go:147`、`tx.go:149`
<!-- /generated -->

### 3.4.3 源码摘录

**`init（tx.go:44-62）`**

```go
// tx.go:44-62
func (tx *Tx) init(db *DB) {
	tx.db = db
	tx.pages = nil

	// Copy the meta page since it can be changed by the writer.
	tx.meta = &meta{}
	db.meta().copy(tx.meta)

	// Copy over the root bucket.
	tx.root = newBucket(tx)
	tx.root.bucket = &bucket{}
	*tx.root.bucket = tx.meta.root

	// Increment the transaction id and add a page cache for writable transactions.
	if tx.writable {
		tx.pages = make(map[pgid]*page)
		tx.meta.txid += txid(1)
	}
}
```

**`freelist.rollback（freelist.go:147-155）`**

```go
// freelist.go:147-155
func (f *freelist) rollback(txid txid) {
	// Remove page ids from cache.
	for _, id := range f.pending[txid] {
		delete(f.cache, id)
	}

	// Remove pages from pending list.
	delete(f.pending, txid)
}
```

**`freelist.free（freelist.go:111-129）`**

```go
// freelist.go:111-129
func (f *freelist) free(txid txid, p *page) {
	if p.id <= 1 {
		panic(fmt.Sprintf("cannot free page 0 or 1: %d", p.id))
	}

	// Free page and all its overflow pages.
	var ids = f.pending[txid]
	for id := p.id; id <= p.id+pgid(p.overflow); id++ {
		// Verify that page is not already free.
		if f.cache[id] {
			panic(fmt.Sprintf("page %d already freed", id))
		}

		// Add to the freelist and cache.
		ids = append(ids, id)
		f.cache[id] = true
	}
	f.pending[txid] = ids
}
```

## 3.5 深读要点

- 入口坐标见 §3.8。
- 第3章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `TxStats` 有 1 个公开入口。

### 3.5.1 源码精读

`Tx` 是类型，声明于 `tx.go:24`。实现行 517 行（不含注释与空行），公开入口 19 个。源码记录的代表入口包括 `Bucket`、`Check`、`Commit` 等 19 个。字段共 9 项，
按声明类型分布为 bool 2 项、*DB 1 项、*meta 1 项。核心入口 `Commit` 的步骤链与条件分支已在 §3.5.2 展开（见本章调用路径表）；本节只保留单元级增量。

只读观测：限制与分支：`Bucket`（`tx.go:97-99`）：“Returns nil if the bucket does not exist.”；
“The bucket instance is only valid for the lifetime of the transaction.”；`Cursor`（第4章）（`tx.go:84-87`）：
“All items in the cursor will return a nil value because all root bucket keys point to buckets.”；
“The cursor is only valid as long as the transaction is open.”；“Do not use a cursor after the transaction is closed.”；

`Page`（`tx.go:599-604`）：“This is only safe for concurrent use when used by a writable transaction.”；
分支 条件 `tx.db == nil` 时返回 `nil, ErrTxClosed`（`tx.go:602-603`）；
条件 `pgid(id) >= tx.meta.pgid` 时返回 `nil, nil`（`tx.go:604-605`）。共 10 项：
`Tx.Bucket`（`tx.go:100`）语义为 “Bucket retrieves a bucket by name.”；
`Tx.CreateBucket`（`tx.go:107`）语义为 “CreateBucket creates a new bucket.”；

`Tx.CreateBucketIfNotExists`（`tx.go:114`
）语义为 “CreateBucketIfNotExists creates a new bucket if it doesn't already exist.”；
`Tx.Cursor`（`tx.go:88`）语义为 “Cursor creates a cursor associated with the root bucket.”；
`Tx.DB`（`tx.go:70`）语义为 “DB returns a reference to the database that created the transaction.”；
`Tx.ID`（`tx.go:65`）语义为 “ID returns the transaction id.”；

`Tx.Page`（`tx.go:601`）语义为 “Page returns page information for a given page number.”；
`Tx.Size`（`tx.go:75`）语义为 “Size returns current database size in bytes as seen by this transaction.”；
`Tx.Stats`（`tx.go:93`）语义为 “Stats retrieves a copy of the current transaction statistics.”；
`Tx.Writable`（`tx.go:80`）语义为 “Writable returns whether the transaction can perform write operations.”。

除核心入口外，其余公开入口行为见下（`Tx` 共 19 个公开入口）。核心入口 `Tx.Commit` 已在机制流程与事实表展开。这里只补充其余入口的边界。`Tx.Bucket`（`tx.go:100`）：职责：
Bucket retrieves a bucket by name.；参数 `name`，返回 `*Bucket`；失败/边界：
注释边界「Returns nil if the bucket does not exist.…」（`tx.go:98`）。`Tx.Check`（`tx.go:377`）：职责：
Check performs several consistency checks on the database for this transaction.；返回 `<-chan error`；

失败/边界：注释边界「An error is returned if any inconsistency is found.…」（`tx.go:370`）。`Tx.Copy`（`tx.go:297`）：职责：
Copy writes the entire database to a writer.；参数 `w`，返回 `error`；失败/边界：返回 `err`（`tx.go:299`）；
注释边界「This function exists for backwards compatibility. Deprecated;…」（`tx.go:294`）。`Tx.CopyFile`（`tx.go:355`）：职责：
CopyFile copies the entire database to file at the given path.；参数 `path`、`mode`，返回 `error`；

失败/边界：条件 `err != nil` 时返回 `err`（`tx.go:358`）；失败时清理 `f.Close`（`tx.go:363`）；
注释边界「A reader transaction is maintained during the copy so it is safe to continue…」（`tx.go:353`）。
`Tx.CreateBucket`（`tx.go:107`）：职责：CreateBucket creates a new bucket.；参数 `name`，返回 `*Bucket`、`error`；失败/边界：
注释边界「Returns an error if the bucket already exists, if the bucket name is blank,…」（`tx.go:105`）。

`Tx.CreateBucketIfNotExists`（`tx.go:114`）：职责：CreateBucketIfNotExists creates a new bucket if it doesn't already exist.；
参数 `name`，
返回 `*Bucket`、`error`（`tx.go:114`
）；失败/边界：注释边界「Returns an error if the bucket name is blank, or if the bucket name is too long.…」（`tx.go:112`）。
`Tx.Cursor`（`tx.go:88`）：职责：Cursor creates a cursor associated with the root bucket.；返回 `*Cursor`；

失败/边界：注释边界「All items in the cursor will return a nil value because all root bucket keys…」（`tx.go:85`）。
`Tx.DB`（`tx.go:70`）：职责：DB returns a reference to the database that created the transaction.；返回 `*DB`。
`Tx.DeleteBucket`（`tx.go:120`）：职责：DeleteBucket deletes a bucket.；参数 `name`，返回 `error`；失败/边界：
注释边界「Returns an error if the bucket cannot be found or if the key represents a…」（`tx.go:119`）。

`Tx.ForEach`（`tx.go:127`）：职责：ForEach executes a function for each bucket in the root.；参数 `fn`，返回 `error`；失败/边界：
条件 `err != nil` 时返回 `err`（`tx.go:130`）；
注释边界「If the provided function returns an error then the iteration is stopped and the…」（`tx.go:125`）。`Tx.ID`（`tx.go:65`）：
职责：ID returns the transaction id.；返回 `int`。

`Tx.OnCommit`（`tx.go:137`）：职责：
OnCommit adds a handler function to be executed after the transaction successfully commits.；参数 `fn`，
状态写入 1 处（`tx.commitHandlers`）。`Tx.Page`（`tx.go:601`）：职责：Page returns page information for a given page number.；参数 `id`，
状态写入 1 处（`info.Type`）。返回 `*PageInfo`、`error`；失败/边界：条件 `tx.db == nil` 时返回 `nil, ErrTxClosed`（`tx.go:602-603`）；
条件 `pgid(id) >= tx.meta.pgid` 时返回 `nil, nil`（`tx.go:604-605`）；

注释边界「This is only safe for concurrent use when used by a writable transaction.」（`tx.go:600`）。`Tx.Rollback`（`tx.go:240`）：
职责：Rollback closes the transaction and ignores all previous updates.；返回 `error`；失败/边界：
条件 `tx.db == nil` 时返回 `ErrTxClosed`（`tx.go:242-243`）；
断言 `_assert(!tx.managed, "managed tx rollback not allowed")`（`tx.go:241`）；
注释边界「transactions must be rolled back and not committed.」（`tx.go:239`）。

`Tx.Size`（`tx.go:75`）：职责：Size returns current database size in bytes as seen by this transaction.；返回 `int64`。
`Tx.Stats`（`tx.go:93`）：职责：Stats retrieves a copy of the current transaction statistics.；返回 `TxStats`。
`Tx.Writable`（`tx.go:80`）：职责：Writable returns whether the transaction can perform write operations.；返回 `bool`。
`Tx.WriteTo`（`tx.go:304`）：职责：WriteTo writes the entire database to a writer.；

参数 `w`，状态写入 2 处（`page.flags`、`page.id`）。返回 `int64`、`error`；失败/边界：条件 `err != nil` 时返回 `0, err`（`tx.go:308`）；
条件 `err != nil` 时返回 `n, fmt.Errorf("meta 0 copy: %s", err)`（`tx.go:324`） 等 5 个失败/边界分支；
注释边界「If err == nil then exactly tx.Size() bytes will be written into the writer.」（`tx.go:303`）。

`TxStats` 是类型，声明于 `tx.go:627`。实现行 55 行（不含注释与空行），公开入口 1 个。源码记录的代表入口包括 `Sub`。字段共 12 项，按声明类型分布为 int 9 项、time.Duration 3 项。

其余公开入口的行为边界如下（共 1 个）：`TxStats.Sub`（`tx.go:671`）：职责：
Sub calculates and returns the difference between two sets of transaction stats.；参数 `other`，状态写入：
对 12 个字段逐项求差（`tx.go:673-684`）。返回 `TxStats`；失败/边界：
注释边界「This is useful when obtaining stats at two different points and time and you…」（`tx.go:669`）。

`txid` 是类型，声明于 `tx.go:14`。实现行 1 行（不含注释与空行），公开入口 0 个。txid 是 1 行的包内类型/标识符声明（0 个公开方法）。

### 3.5.2 核心机制事实

`Tx.Commit`（`tx.go:144`）的输入侧无参数；读取字段 `tx.managed`、`tx.db`、`tx.writable`、`tx.stats.Rebalance`（共 11 个，节选前 4 个）。
主干上步骤 1 调用 `tx.root.rebalance`（见 `tx.go:156`）；步骤 2 调用 `tx.root.spill`（见 `tx.go:163`）；
步骤 3 调用 `tx.db.freelist.free`(tx.meta.txid, tx.db.page(tx.meta.freelist))；实参求值 `tx.db.page`(tx.meta.freelist)（不计入步序）；
节选 3/8 步。状态变化写入 `tx.stats.RebalanceTime` += `time.Since(startTime)`（`tx.go:158`）；

再写 `tx.stats.SpillTime` += `time.Since(startTime)`；再写 `tx.meta.root.root` = tx.root.root；节选 3/5 项写入。
条件 `tx.db == nil`（见 `tx.go:146`）成立时返回 `ErrTxClosed`；条件 `!tx.writable` 成立时返回 `ErrTxNotWritable`；节选 2/12 个分支条件。未列出的 5 步、
2 项写入、10 个分支条件见核心机制事实表 `tx.go:144` 行。`Tx.Commit` 落点为 `freelist.free_count`（另及 `freelist.allocate`、`Bucket.Cursor`）。路径 2：
`Tx.allocate` → `DB.allocate` → `freelist.allocate`；

路径 3：`Bucket.spill` → `Bucket.Cursor`；路径 4：`Tx.rollback` → `freelist.rollback`；`Tx.Commit` 的可解析路径有 19 条经过该入口或落点。
`Tx.Commit` 代价与边界：主干 8 步、分支 12 个、5 写入、1 循环。

`TxStats.Sub` 输入侧接收参数 `other`（起于 `tx.go:671`）；读取字段 `s.PageCount`、`other.PageCount`、`s.PageAlloc`、
`other.PageAlloc`（共 24 个，节选前 4 个）。`TxStats.Sub`（`tx.go:671`）无主干调用。状态变化写入：对 12 个字段逐项求差（`tx.go:673-684`）。
模式为 `diff.<字段> = s.<字段> - other.<字段>`；节选 1/12 项写入（逐项赋值从略）。`TxStats.Sub` 代价与边界：主干 0 步、分支 0 个、12 写入、无循环。

`Tx.rollback`（`tx.go:249`）的输入侧无参数；读取字段 `tx.db`、`tx.writable`、`tx.meta.txid`。主干上步骤 1 调用 `tx.close`（见 `tx.go:257`）。
条件 `tx.db == nil`（见 `tx.go:250`）；条件 `tx.writable` 成立时调用 `tx.db.freelist.rollback`(tx.meta.txid)。
`Tx.rollback` 落点为 `freelist.reindex`（另及 `freelist.free_count`、`freelist.rollback`）。同簇入口相关路径：路径 1：
`freelist.reload` → `freelist.read` → `freelist.reindex`；路径 2：`Tx.close` → `freelist.free_count`；

路径 3：`freelist.rollback`（`Tx.rollback` 条件分支直达）；路径 4：`DB.page`（`Tx.rollback` 条件分支直达）；`Tx.rollback` 的可解析路径有 5 条经过该入口或落点。
`Tx.rollback` 代价与边界：主干 1 步、分支 2 个、0 写入、无循环。

`Tx.allocate` 输入侧接收参数 `count`（起于 `tx.go:457`）；读取字段 `tx.pages`、`p.id`、`tx.db.pageSize`。
主干上步骤 1 调用 `tx.db.allocate`(count)（见 `tx.go:458`）。状态变化写入 `tx.pages[p.id]` = p（`tx.go:464`）；再写 `tx.stats.PageCount` ++；
再写 `tx.stats.PageAlloc` += count * tx.db.pageSize。条件 `err != nil`（见 `tx.go:459`）成立时返回 `nil, err`。
`Tx.allocate` 落点为 `freelist.allocate`。同簇入口相关路径：解析路径：`Tx.allocate` → `DB.allocate` → `freelist.allocate`；

`Tx.allocate` 的可解析路径有 1 条经过该入口或落点。`Tx.allocate` 代价与边界：主干 1 步、分支 1 个、3 写入、无循环。

`Tx.writeMeta`（`tx.go:547`）的输入侧无参数；读取字段 `tx.db.pageSize`、`p.id`、`tx.db.NoSync`、`tx.db`。
主干上步骤 1 调用 `tx.db.pageInBuffer`(buf, 0)（见 `tx.go:550`）；步骤 2 调用 `tx.meta.write`(p)（见 `tx.go:551`）；
步骤 3 调用 `tx.db.ops.writeAt`(buf, int64(p.id)*int64(tx.db.pageSize))。状态变化写入 `tx.stats.Write` ++（`tx.go:564`）。
条件 `err != nil`（见 `tx.go:554`）成立时返回 `err`；条件 `!tx.db.NoSync || IgnoreNoSync` 成立时调用 `fdatasync`(tx.db)；节选 2/3 个分支条件。

未列出的 1 个分支条件见核心机制事实表 `tx.go:547` 行。`Tx.writeMeta` 代价与边界：主干 3 步、分支 3 个、1 写入、无循环。

`Tx.Rollback`（`tx.go:240`）的输入侧无参数；读取字段 `tx.managed`、`tx.db`。主干上步骤 1 调用 `tx.rollback`（见 `tx.go:245`）。
条件 `tx.db == nil`（见 `tx.go:242`）成立时返回 `ErrTxClosed`。`Tx.Rollback` 落点为 `freelist.rollback`（另及 `_assert`）。路径 2：
`_assert`（`Tx.Rollback` 条件分支直达）；`Tx.Rollback` 的可解析路径有 2 条经过该入口或落点。`Tx.Rollback` 代价与边界：主干 1 步、分支 1 个、0 写入、无循环。

`Tx.WriteTo` 输入侧接收参数 `w`（起于 `tx.go:304`）；读取字段 `tx.db.path`、`tx.WriteFlag`、`tx.db.pageSize`、`tx.meta`。
主干上步骤 1 调用 `os.OpenFile`(tx.db.path, os.O_RDONLY|tx.WriteFlag, 0)（见 `tx.go:306`）；步骤 2 调用 `page.meta`（见 `tx.go:316`）；
步骤 3 调用 `w.Write`(buf)；步骤 4 调用 `f.Seek`(int64(tx.db.pageSize*2), os.SEEK_SET)；节选 4/6 步。
延迟清理 `f.Close`（tx.go:310） 在函数退出时执行，不计入主干步序。状态变化写入 `page.flags` = metaPageFlag（`tx.go:315`）；再写 `page.id` = 0。

条件 `err != nil`（见 `tx.go:307`）成立时返回 `0, err`、`n, fmt.Errorf("meta 0 copy: %s", err)`；节选 2/5 个分支条件。未列出的 2 步、
3 个分支条件见核心机制事实表 `tx.go:304` 行。`Tx.WriteTo` 落点为 `Tx.Size`。同簇入口相关路径：解析路径：`Tx.WriteTo` → `Tx.Size`；
`Tx.WriteTo` 的可解析路径有 1 条经过该入口或落点。`Tx.WriteTo` 代价与边界：主干 6 步、分支 5 个、2 写入、无循环。

`Tx.write`（`tx.go:474`）的输入侧无参数；读取字段 `p.overflow`、`tx.db.pageSize`、`p.id`、`tx.db.NoSync`（共 5 个，节选前 4 个）。
主干上步骤 1 调用 `sort.Sort`(pages)（见 `tx.go:482`）；步骤 2 调用 `tx.db.ops.writeAt`(buf, offset)（见 `tx.go:500`）。
状态变化写入 `tx.pages` = `make(map[pgid]*page)`（`tx.go:481`）；再写 `tx.stats.Write` ++；再写 `buf[i]` = 0。
条件 `sz > maxAllocSize-1`（见 `tx.go:494`）；条件 `err != nil` 成立时返回 `err`；节选 2/6 个分支条件。未列出的 4 个分支条件见核心机制事实表 `tx.go:474` 行。

`Tx.write` 落点为 `fdatasync`。同簇入口相关路径：解析路径：`Tx.write` → `fdatasync`；`Tx.write` 的可解析路径有 1 条经过该入口或落点。`Tx.write` 代价与边界：
主干 2 步、分支 6 个、3 写入、5 循环。

`Tx.OnCommit` 输入侧接收参数 `fn`（起于 `tx.go:137`）。`Tx.OnCommit`（`tx.go:137`）无主干调用。
状态变化写入 `tx.commitHandlers` = `append(tx.commitHandlers, fn)`（`tx.go:138`）。`Tx.OnCommit` 代价与边界：主干 0 步、分支 0 个、1 写入、无循环。

`Tx.check` 输入侧接收参数 `ch`（起于 `tx.go:383`）；读取字段 `tx.meta.freelist`、`tx.root`、`tx.meta.pgid`。
主干上实参求值 `tx.db.freelist.count`（不计入步序）（见 `tx.go:386`）；步骤 1 调用 `tx.db.freelist.copyall`(all)（见 `tx.go:387`）；
步骤 2 调用 `tx.page`(0)；步骤 3 调用 `tx.checkBucket`(&tx.root, reachable, freed, ch)。状态变化写入 `freed[id]` = true（`tx.go:392`）；
再写 `reachable[0]` = `tx.page(0)`；再写 `reachable[1]` = `tx.page(1)`；节选 3/4 项写入。条件 `freed[id]`（见 `tx.go:389`）。

未列出的 1 项写入见核心机制事实表 `tx.go:383` 行。`Tx.check` 落点为 `DB.page`（另及 `freelist.free_count`、`freelist.pending_count`）。同簇入口相关路径：
路径 1：`Tx.checkBucket` → `Tx.forEachPage` → `Tx.page` → `DB.page`；路径 2：`freelist.count` → `freelist.free_count`；路径 3：
`freelist.copyall` → `freelist.pending_count`；`Tx.check` 的可解析路径有 7 条经过该入口或落点。`Tx.check` 代价与边界：主干 3 步、分支 2 个、4 写入、3 循环。

| 类型 | 声明坐标 | 字段 | 类型 | 字段坐标 | 注释摘要 |
| --- | --- | --- | --- | --- | --- |
| `Tx` | `tx.go:24` | `writable` | `bool` | `tx.go:25` | — |
| `Tx` | `tx.go:24` | `managed` | `bool` | `tx.go:26` | — |
| `Tx` | `tx.go:24` | `db` | `*DB` | `tx.go:27` | — |
| `Tx` | `tx.go:24` | `meta` | `*meta` | `tx.go:28` | — |
| `Tx` | `tx.go:24` | `root` | `Bucket` | `tx.go:29` | — |
| `Tx` | `tx.go:24` | `pages` | `map[pgid]*page` | `tx.go:30` | — |
| `Tx` | `tx.go:24` | `stats` | `TxStats` | `tx.go:31` | — |
| `Tx` | `tx.go:24` | `commitHandlers` | `[]func()` | `tx.go:32` | — |
| `Tx` | `tx.go:24` | `WriteFlag` | `int` | `tx.go:40` | WriteFlag specifies the flag for write-related methods like |
| `TxStats` | `tx.go:627` | `PageCount` | `int` | `tx.go:629` | number of page allocations |
| `TxStats` | `tx.go:627` | `PageAlloc` | `int` | `tx.go:630` | total bytes allocated |
| `TxStats` | `tx.go:627` | `CursorCount` | `int` | `tx.go:633` | number of cursors created |
| `TxStats` | `tx.go:627` | `NodeCount` | `int` | `tx.go:636` | number of node allocations |
| `TxStats` | `tx.go:627` | `NodeDeref` | `int` | `tx.go:637` | number of node dereferences |
| `TxStats` | `tx.go:627` | `Rebalance` | `int` | `tx.go:640` | number of node rebalances |
| `TxStats` | `tx.go:627` | `RebalanceTime` | `time.Duration` | `tx.go:641` | total time spent rebalancing |
| `TxStats` | `tx.go:627` | `Split` | `int` | `tx.go:644` | number of nodes split |
| `TxStats` | `tx.go:627` | `Spill` | `int` | `tx.go:645` | number of nodes spilled |
| `TxStats` | `tx.go:627` | `SpillTime` | `time.Duration` | `tx.go:646` | total time spent spilling |
| `TxStats` | `tx.go:627` | `Write` | `int` | `tx.go:649` | number of writes performed |
| `TxStats` | `tx.go:627` | `WriteTime` | `time.Duration` | `tx.go:650` | total time spent writing to disk |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Commit` | `tx.go:144` | 条件分支：<br>条件 `tx.db == nil`（tx.go:146）；<br>条件 `!tx.writable`（tx.go:148）；<br>条件 `tx.stats.Rebalance > 0`（tx.go:157）；<br>条件 `err != nil`（tx.go:163）；成立时调用 `tx.rollback`（tx.go:164）；<br>条件 `err != nil`（tx.go:178）；成立时调用 `tx.rollback`（tx.go:179）；<br>条件 `err != nil`（tx.go:182）；成立时调用 `tx.rollback`（tx.go:183）；<br>条件 `tx.meta.pgid > opgid`（tx.go:189）；成立时调用 `tx.db.grow`(int(tx.meta.pgid+1) * tx.db.pageSize)（tx.go:190）；<br>条件 `err != nil`（tx.go:190）；成立时调用 `tx.rollback`（tx.go:191）；<br>条件 `err != nil`（tx.go:198）；成立时调用 `tx.rollback`（tx.go:199）；<br>条件 `tx.db.StrictMode`（tx.go:205）；成立时调用 `tx.Check`（tx.go:206）、`err.Error`（tx.go:213）；<br>条件 `len(errs) > 0`（tx.go:215）；<br>条件 `err != nil`（tx.go:221）；成立时调用 `tx.rollback`（tx.go:222）；<br>循环：<br>`for _, fn := range tx.commitHandlers`（tx.go:231）；<br>失败路径：<br>断言 `_assert(!tx.managed, "managed tx commit not allowed")`（tx.go:145）；<br>失败返回 `return ErrTxClosed`（tx.go:147）；<br>失败返回 `return ErrTxNotWritable`（tx.go:149）；<br>失败返回 `return err`（tx.go:165、tx.go:180、tx.go:184、tx.go:192、tx.go:200、tx.go:223）；<br>失败返回 `panic("check fail: " + strings.Join(errs, "\n"))`（tx.go:216）；<br>恢复/清理：<br>当 `err != nil` 成立时，调用 `tx.rollback`（tx.go:164、tx.go:179、tx.go:183、tx.go:191、tx.go:199、tx.go:222）；<br>源码顺序：<br>[主干] `tx.root.rebalance`（tx.go:156） →<br>[状态写入] `tx.stats.RebalanceTime += time.Since(startTime)`（tx.go:158） →<br>[持久化] `tx.root.spill`（tx.go:163） →<br>[状态写入] `tx.stats.SpillTime += time.Since(startTime)`（tx.go:167） →<br>[状态写入] `tx.meta.root.root = tx.root.root`（tx.go:170） →<br>[实参求值] `tx.db.page`(tx.meta.freelist)（tx.go:176） →<br>[主干] `tx.db.freelist.free`(tx.meta.txid, tx.db.page(tx.meta.freelist))（tx.go:176） →<br>[实参求值] `tx.db.freelist.size`（tx.go:177） →<br>[主干] `tx.allocate`((tx.db.freelist.size() / tx.db.pageSize) + 1)（tx.go:177） →<br>[持久化] `tx.db.freelist.write`(p)（tx.go:182） →<br>[状态写入] `tx.meta.freelist = p.id`（tx.go:186） →<br>[持久化] `tx.write`（tx.go:198） →<br>[持久化] `tx.writeMeta`（tx.go:221） →<br>[状态写入] `tx.stats.WriteTime += time.Since(startTime)`（tx.go:225） →<br>[清理] `tx.close`（tx.go:228） |
| `TxStats.Sub` | `tx.go:671` | 源码顺序：<br>概要：对 12 个字段逐项求差（`tx.go:673-684`），模式为 `diff.<字段> = s.<字段> - other.<字段>`（12 项状态写入合并） |
| `Tx.rollback` | `tx.go:249` | 条件分支：<br>条件 `tx.db == nil`（tx.go:250）；<br>条件 `tx.writable`（tx.go:253）；成立时调用 `tx.db.freelist.rollback`(tx.meta.txid)（tx.go:254）、`tx.db.freelist.reload`(tx.db.page(tx.db.meta().freelist))（tx.go:255）、`tx.db.page`(tx.db.meta().freelist)（tx.go:255）、`tx.db.meta`（tx.go:255）；<br>恢复/清理：<br>当 `tx.writable` 成立时，调用 `tx.db.freelist.rollback`(tx.meta.txid)（tx.go:254）；<br>源码顺序：<br>[清理] `tx.close`（tx.go:257） |
| `Tx.allocate` | `tx.go:457` | 条件分支：<br>条件 `err != nil`（tx.go:459）；<br>失败路径：<br>失败返回 `return nil, err`（tx.go:460）；<br>源码顺序：<br>[主干] `tx.db.allocate`(count)（tx.go:458） →<br>[状态写入] `tx.pages[p.id] = p`（tx.go:464） →<br>[状态写入] `tx.stats.PageCount ++`（tx.go:467） →<br>[状态写入] `tx.stats.PageAlloc += count * tx.db.pageSize`（tx.go:468） |
| `Tx.writeMeta` | `tx.go:547` | 条件分支：<br>条件 `err != nil`（tx.go:554）；<br>条件 `!tx.db.NoSync \|\| IgnoreNoSync`（tx.go:557）；成立时调用 `fdatasync`(tx.db)（tx.go:558）；<br>条件 `err != nil`（tx.go:558）；<br>失败路径：<br>失败返回 `return err`（tx.go:555、tx.go:559）；<br>源码顺序：<br>[主干] `tx.db.pageInBuffer`(buf, 0)（tx.go:550） →<br>[持久化] `tx.meta.write`(p)（tx.go:551） →<br>[持久化] `tx.db.ops.writeAt`(buf, int64(p.id)*int64(tx.db.pageSize))（tx.go:554） →<br>[状态写入] `tx.stats.Write ++`（tx.go:564） |
| `Tx.Rollback` | `tx.go:240` | 条件分支：<br>条件 `tx.db == nil`（tx.go:242）；<br>失败路径：<br>断言 `_assert(!tx.managed, "managed tx rollback not allowed")`（tx.go:241）；<br>失败返回 `return ErrTxClosed`（tx.go:243）；<br>源码顺序：<br>[清理] `tx.rollback`（tx.go:245） |
| `Tx.WriteTo` | `tx.go:304` | 条件分支：<br>条件 `err != nil`（tx.go:307）；<br>条件 `err != nil`（tx.go:323）；<br>条件 `err != nil`（tx.go:333）；<br>条件 `err != nil`（tx.go:338）；<br>条件 `err != nil`（tx.go:345）；<br>失败路径：<br>失败返回 `return 0, err`（tx.go:308）；<br>失败返回 `return n, fmt.Errorf("meta 0 copy: %s", err)`（tx.go:324）；<br>失败返回 `return n, fmt.Errorf("meta 1 copy: %s", err)`（tx.go:334）；<br>失败返回 `return n, fmt.Errorf("seek: %s", err)`（tx.go:339）；<br>失败返回 `return n, err`（tx.go:346）；<br>源码顺序：<br>[主干] `os.OpenFile`(tx.db.path, os.O_RDONLY\|tx.WriteFlag, 0)（tx.go:306） →<br>[状态写入] `page.flags = metaPageFlag`（tx.go:315） →<br>[主干] `page.meta`（tx.go:316） →<br>[状态写入] `page.id = 0`（tx.go:319） →<br>[持久化] `w.Write`(buf)（tx.go:321） →<br>[主干] `f.Seek`(int64(tx.db.pageSize*2), os.SEEK_SET)（tx.go:338） →<br>[实参求值] `tx.Size`（tx.go:343） →<br>[主干] `io.CopyN`(w, f, tx.Size()-int64(tx.db.pageSize*2))（tx.go:343） →<br>[清理] `f.Close`（tx.go:349） |
| `Tx.write` | `tx.go:474` | 条件分支：<br>条件 `sz > maxAllocSize-1`（tx.go:494）；<br>条件 `err != nil`（tx.go:500）；<br>条件 `size == 0`（tx.go:509）；<br>条件 `!tx.db.NoSync \|\| IgnoreNoSync`（tx.go:520）；成立时调用 `fdatasync`(tx.db)（tx.go:521）；<br>条件 `err != nil`（tx.go:521）；<br>条件 `int(p.overflow) != 0`（tx.go:530）；<br>循环：<br>`for _, p := range tx.pages`（tx.go:477）；<br>`for _, p := range pages`（tx.go:485、tx.go:527）；<br>`for`（tx.go:491）；<br>`for i := range buf`（tx.go:537）；<br>失败路径：<br>失败返回 `return err`（tx.go:501、tx.go:522）；<br>源码顺序：<br>[状态写入] `tx.pages = make(map[pgid]*page)`（tx.go:481） →<br>[主干] `sort.Sort`(pages)（tx.go:482） →<br>[持久化] `tx.db.ops.writeAt`(buf, offset)（tx.go:500） →<br>[状态写入] `tx.stats.Write ++`（tx.go:505） →<br>[状态写入] `buf[i] = 0`（tx.go:538） |
| `Tx.OnCommit` | `tx.go:137` | 源码顺序：<br>[状态写入] `tx.commitHandlers = append(tx.commitHandlers, fn)`（tx.go:138） |
| `Tx.check` | `tx.go:383` | 条件分支：<br>条件 `freed[id]`（tx.go:389）；<br>条件 `!isReachable && !freed[i]`（tx.go:409）；<br>循环：<br>`for _, id := range all`（tx.go:388）；<br>`for i := uint32(0); i <= tx.page(tx.meta.freelist).overflow; i++`（tx.go:399）；<br>`for i := pgid(0); i < tx.meta.pgid; i++`（tx.go:407）；<br>源码顺序：<br>[实参求值] `tx.db.freelist.count`（tx.go:386） →<br>[主干] `tx.db.freelist.copyall`(all)（tx.go:387） →<br>[状态写入] `freed[id] = true`（tx.go:392） →<br>[主干] `tx.page`(0)（tx.go:397） →<br>[状态写入] `reachable[0] = tx.page(0)`（tx.go:397） →<br>[状态写入] `reachable[1] = tx.page(1)`（tx.go:398） →<br>[状态写入] `reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)`（tx.go:400） →<br>[校验] `tx.checkBucket`(&tx.root, reachable, freed, ch)（tx.go:404） |
| `Tx.close` | `tx.go:260` | 条件分支：<br>条件 `tx.db == nil`（tx.go:261）；<br>条件 `tx.writable`（tx.go:264）；成立时调用 `tx.db.freelist.free_count`（tx.go:266）、`tx.db.freelist.pending_count`（tx.go:267）、`tx.db.freelist.size`（tx.go:268）、`tx.db.rwlock.Unlock`（tx.go:272）、`tx.db.statlock.Lock`（tx.go:275）、`tx.db.stats.TxStats.add`(&tx.stats)（tx.go:280）、`tx.db.statlock.Unlock`（tx.go:281）；<br>条件 `else`（tx.go:282）；成立时调用 `tx.db.removeTx`(tx)（tx.go:283）；<br>恢复/清理：<br>当 `tx.writable` 成立时，调用 `tx.db.freelist.free_count`（tx.go:266）；<br>当 `tx.writable` 成立时，调用 `tx.db.rwlock.Unlock`（tx.go:272）；<br>当 `tx.writable` 成立时，调用 `tx.db.statlock.Unlock`（tx.go:281）；<br>当 `else` 成立时，调用 `tx.db.removeTx`(tx)（tx.go:283）；<br>源码顺序：<br>[状态写入] `tx.db.rwtx = nil`（tx.go:271） →<br>[状态写入] `tx.db.stats.FreePageN = freelistFreeN`（tx.go:276） →<br>[状态写入] `tx.db.stats.PendingPageN = freelistPendingN`（tx.go:277） →<br>[状态写入] `tx.db.stats.FreeAlloc = (freelistFreeN + freelistPendingN) * tx.db.pageSize`（tx.go:278） →<br>[状态写入] `tx.db.stats.FreelistInuse = freelistAlloc`（tx.go:279） →<br>[状态写入] `tx.db = nil`（tx.go:287） →<br>[状态写入] `tx.meta = nil`（tx.go:288） →<br>[状态写入] `tx.root = Bucket{tx: tx}`（tx.go:289） →<br>[状态写入] `tx.pages = nil`（tx.go:290） |
| `Tx.init` | `tx.go:44` | 条件分支：<br>条件 `tx.writable`（tx.go:58）；成立时调用 `txid`(1)（tx.go:60）；<br>源码顺序：<br>[状态写入] `tx.db = db`（tx.go:45） →<br>[状态写入] `tx.pages = nil`（tx.go:46） →<br>[状态写入] `tx.meta = &meta{}`（tx.go:49） →<br>[主干] `db.meta`（tx.go:50） →<br>[状态写入] `tx.root = newBucket(tx)`（tx.go:53） →<br>[状态写入] `tx.root.bucket = &bucket{}`（tx.go:54） →<br>[状态写入] `*tx.root.bucket = tx.meta.root`（tx.go:55） →<br>[状态写入] `tx.meta.txid += txid(1)`（tx.go:60） |
| `Tx.Check` | `tx.go:377` | 源码顺序：<br>[校验] `tx.check`(ch)（tx.go:379） |
| `Tx.Copy` | `tx.go:297` | 失败路径：<br>失败返回 `return err`（tx.go:299）；<br>源码顺序：<br>[持久化] `tx.WriteTo`(w)（tx.go:298） |
| `Tx.page` | `tx.go:571` | 条件分支：<br>条件 `tx.pages != nil`（tx.go:573）；<br>源码顺序：<br>[主干] `tx.db.page`(id)（tx.go:580） |
| `TxStats.add` | `tx.go:653` | 源码顺序：<br>概要：对 12 个字段逐项累加（`tx.go:654-665`），模式为 `s.<字段> += other.<字段>`（12 项状态写入合并） |
| `Tx.checkBucket` | `tx.go:418` | 条件分支：<br>条件 `b.root == 0`（tx.go:420）；<br>嵌套块内调用 `pgid`（tx.go:431）；<br>嵌套块内调用 `p.typ`（tx.go:443）；<br>嵌套块内调用 `b.Bucket`（tx.go:449）；<br>嵌套块内调用 `tx.checkBucket`（tx.go:450）；<br>循环：<br>`for i := pgid(0); i <= pgid(p.overflow); i++ {`（tx.go:431）；<br>源码顺序：<br>[主干] `b.tx.forEachPage`（tx.go:425） →<br>[状态写入] `reachable[id] = p`（tx.go:436） →<br>[主干] `b.ForEach`（tx.go:448） |
| `Tx.forEachPage` | `tx.go:584` | 条件分支：<br>条件 `(p.flags & branchPageFlag) != 0`（tx.go:591）；成立时调用 `p.branchPageElement`(uint16(i))（tx.go:593）、`tx.forEachPage`(elem.pgid, depth+1, fn)（tx.go:594）；<br>循环：<br>`for i := 0; i < int(p.count); i++ {`（tx.go:592）；<br>源码顺序：<br>[主干] `tx.page`(pgid)（tx.go:585） |

## 3.6 模块版图

第3章覆盖 1 个包（bolt）中的 3 个核心单元、573 行实现；所在包规模是 `bolt`（4,541 行）。（所选单元所在 1 个文件共 686 行；所选单元的实现行合计 573，不含注释与空行，逐单元行数见类型表。）

核心单元集中在 `Tx`、`TxStats`、`txid`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；第3章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 3.7 核心类型

下表按行数列出本章选入的 3 个类型，规模按所选单元计（第3章）。

### 3.7.1 `bolt`

`bolt` 的类型族以 `Tx`、`TxStats` 为先导；

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `Tx` | 517 | 19 | Tx represents a read-only or read/write transaction on the database. |
| `TxStats` | 55 | 1 | TxStats represents statistics about the actions performed by the transaction. |
| `txid` | 1 | 0 | txid represents the internal transaction identifier. |
<!-- /generated -->

## 3.8 关键 API 与源码坐标

<!-- generated:api -->

本章范围内共 20 个公开入口，分布在 2 个类型或函数中（全章 3 个单元，其中 1 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §3.8.3。

- `Tx.Bucket()` — `tx.go:100`
- `Tx.Check()` — `tx.go:377`
- `Tx.Commit()` — `tx.go:144`
- `Tx.Copy()` — `tx.go:297`
- `Tx.CopyFile()` — `tx.go:355`
- `Tx.CreateBucket()` — `tx.go:107`
<!-- /generated -->

### 3.8.1 公开单元分类

<!-- generated:type-list -->

公开入口数列与 §3.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 3 | 0 | 0 | 20 |
<!-- /generated -->

### 3.8.2 逐类导读

第3章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。

开始逐类阅读前，先看第3章的包级依赖方向。同包相邻类型可顺带对照。

- **`Tx`**（类型，`bolt`）。规模：517 行、19 个公开方法，占包实现 11%，本章规模第 1。
- **`TxStats`**（类型，`bolt`）。规模：55 行、1 个公开方法，占包实现 1%，本章规模第 2。
- **`txid`**（类型，`bolt`）。规模：1 行、0 个公开方法，占包实现 0%，本章规模第 3。

### 3.8.3 源码坐标明细

<!-- generated:coords -->

本章范围内共 20 个公开入口，下表全部列出 20 项入口与源码坐标。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `Tx.Bucket()` | `tx.go:100` | Bucket retrieves a bucket by name |
| `Tx.Check()` | `tx.go:377` | Check performs several consistency checks on the database for this transaction |
| `Tx.Commit()` | `tx.go:144` | Commit writes all changes to disk and updates the meta page |
| `Tx.Copy()` | `tx.go:297` | Copy writes the entire database to a writer |
| `Tx.CopyFile()` | `tx.go:355` | CopyFile copies the entire database to file at the given path |
| `Tx.CreateBucket()` | `tx.go:107` | CreateBucket creates a new bucket |
| `Tx.CreateBucketIfNotExists()` | `tx.go:114` | CreateBucketIfNotExists creates a new bucket if it doesn't already exist |
| `Tx.Cursor()` | `tx.go:88` | Cursor creates a cursor associated with the root bucket |
| `Tx.DB()` | `tx.go:70` | DB returns a reference to the database that created the transaction |
| `Tx.DeleteBucket()` | `tx.go:120` | DeleteBucket deletes a bucket |
| `Tx.ForEach()` | `tx.go:127` | ForEach executes a function for each bucket in the root |
| `Tx.ID()` | `tx.go:65` | ID returns the transaction id |
| `Tx.OnCommit()` | `tx.go:137` | OnCommit adds a handler function to be executed after the transaction successfully commits |
| `Tx.Page()` | `tx.go:601` | Page returns page information for a given page number |
| `Tx.Rollback()` | `tx.go:240` | Rollback closes the transaction and ignores all previous updates |
| `Tx.Size()` | `tx.go:75` | Size returns current database size in bytes as seen by this transaction |
| `Tx.Stats()` | `tx.go:93` | Stats retrieves a copy of the current transaction statistics |
| `Tx.Writable()` | `tx.go:80` | Writable returns whether the transaction can perform write operations |
| `Tx.WriteTo()` | `tx.go:304` | WriteTo writes the entire database to a writer |
| `TxStats.Sub()` | `tx.go:671` | Sub calculates and returns the difference between two sets of transaction stats |
<!-- /generated -->

#### 3.8.3.1 实质单元索引

<!-- generated:units -->

第3章公开的实质单元共 2 个，逐项列出名称与源码坐标。

```text
<!-- 围栏 ch-3:TxStats-28e5dd45 -->
`Tx`（`bolt`，type） — `tx.go:24`
`TxStats`（`bolt`，type） — `tx.go:627`
```
<!-- /generated -->

### 3.8.4 失败路径

<!-- generated:failure -->

本章源码切片来自 `bolt` 1 个包共 6 条失败入口（panic 1 条、assert 2 条、error 3 条）。可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `assert` | assert | managed tx commit not allowed | `tx.go:145` |
| `error` | error | ErrTxClosed | `tx.go:147` |
| `error` | error | ErrTxNotWritable | `tx.go:149` |
| `panic` | panic | check fail: | `tx.go:216` |
| `assert` | assert | managed tx rollback not allowed | `tx.go:241` |
| `error` | error | ErrTxClosed | `tx.go:243` |
<!-- /generated -->

### 3.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 63 条调用路径（其中可解析 63 条）：按入口→落点去重并剔除异常工厂与纯工具类终点后保留 47 条（剔除 16 条，含重复组合与静态解析中断）；下表按跳数降序列出 20 条，另有 27 条未列。
第3章按跳数降序下表最多列出 20 行，其余 27 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `Check` · `tx.go:377` | `freelist.free_count` · `freelist.go:41` | 3 | `freelist.go:41` | `Tx.check`（`tx.go:379`） → `freelist.count`（`tx.go:386`） |
| `Commit` · `tx.go:144` | `freelist.allocate` · `freelist.go:67` | 3 | `freelist.go:67` | `Tx.allocate`（`tx.go:177`） → `DB.allocate`（`tx.go:458`） |
| `CopyFile` · `tx.go:355` | `Tx.Size` · `tx.go:75` | 3 | `tx.go:75` | `Tx.Copy`（`tx.go:361`） → `Tx.WriteTo`（`tx.go:298`） |
| `CreateBucketIfNotExists` · `tx.go:114` | `Bucket.Cursor` · `bucket.go:89` | 3 | `bucket.go:89` | `Bucket.CreateBucketIfNotExists`（`tx.go:115`） → `Bucket.CreateBucket`（`bucket.go:206`） |
| `checkBucket` · `tx.go:418` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Tx.forEachPage`（`tx.go:425`） → `Tx.page`（`tx.go:585`） |
| `rollback` · `tx.go:249` | `freelist.reindex` · `freelist.go:242` | 3 | `freelist.go:242` | `freelist.reload`（`tx.go:255`） → `freelist.read`（`freelist.go:216`） |
| `Commit` · `tx.go:144` | `freelist.free_count` · `freelist.go:41` | 2 | `freelist.go:41` | `Tx.close`（`tx.go:228`） |
| `check` · `tx.go:383` | `DB.page` · `db.go:792` | 2 | `db.go:792` | `Tx.page`（`tx.go:397`） |
| `Bucket` · `tx.go:100` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.Bucket`（`tx.go:101`） |
| `Commit` · `tx.go:144` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.spill`（`tx.go:163`） |
| `Commit` · `tx.go:144` | `freelist.rollback` · `freelist.go:147` | 2 | `freelist.go:147` | `Tx.rollback`（`tx.go:164`） |
| `Commit` · `tx.go:144` | `fdatasync` · `bolt_linux.go:8` | 2 | `bolt_linux.go:8` | `Tx.write`（`tx.go:198`） |
| `Commit` · `tx.go:144` | `DB.pageInBuffer` · `db.go:798` | 2 | `db.go:798` | `Tx.writeMeta`（`tx.go:221`） |
| `Copy` · `tx.go:297` | `Tx.Size` · `tx.go:75` | 2 | `tx.go:75` | `Tx.WriteTo`（`tx.go:298`） |
| `CreateBucket` · `tx.go:107` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.CreateBucket`（`tx.go:108`） |
| `DeleteBucket` · `tx.go:120` | `Bucket.Writable` · `bucket.go:82` | 2 | `bucket.go:82` | `Bucket.DeleteBucket`（`tx.go:121`） |
| `ForEach` · `tx.go:127` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.ForEach`（`tx.go:128`） |
| `Rollback` · `tx.go:240` | `freelist.rollback` · `freelist.go:147` | 2 | `freelist.go:147` | `Tx.rollback`（`tx.go:245`） |
| `allocate` · `tx.go:457` | `freelist.allocate` · `freelist.go:67` | 2 | `freelist.go:67` | `DB.allocate`（`tx.go:458`） |
| `check` · `tx.go:383` | `freelist.free_count` · `freelist.go:41` | 2 | `freelist.go:41` | `freelist.count`（`tx.go:386`） |
<!-- /generated -->

### 3.8.6 不变量

<!-- generated:invariants -->

本章源码切片来自 `bolt` 1 个包共 2 条不变量（注释 2 条）。注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`tx.go:20` 是命中的一例）：
第3章下表只列检测到的条目，并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `IMPORTANT: You must commit or rollback transactions when you are done with them.` | `tx.go:20` |
| 注释 | `Read-only transactions must be rolled back and not committed.` | `tx.go:239` |
<!-- /generated -->

## 3.9 阅读路径

本章先读 `bolt` 的 1 个源码文件（所在包共 23 个生产文件），再看机制叙事里的主调用链。最后按项目内依赖与调用坐标下钻。

1. 先读 `bolt` 的包入口说明与 `TxStats`，建立第3章的职责边界。2. 再读 `TxStats` 的 1 个公开入口。确认它的参数约束、返回值与项目内/外部依赖边界（依赖明细见依赖方向一节）。
  3. 最后按 §3.7 的类型表与后续章节补读 `bolt` 的其余实现，关注容量与失败路径。

第3章跨章衔接详见第4章《bolt｜Cursor、elemRef：基础支撑》。

## 3.10 依赖方向

第3章覆盖包的包级依赖清单与第1章一致；第3章涉及的包依赖如下：

- 第3章 `bolt`：项目内出边 0 条（无）；

## 3.11 常见误区

- **误区**（第3章）：容易把第3章 2 条注释型不变量当成 `bolt` 的全部约束。
**为什么**：清单只收录源码中可直接定位的线索。
例如 `tx.go:20` 的「IMPORTANT: You must commit or rollback transactions when you are done with them」；
`TxStats` 的参数前置条件不会全部出现在表里。

- **误区**（第3章）：容易把 `bolt` 的 4,541 行当成 `TxStats` 一个单元的实现量。
**为什么**：`TxStats` 只占包行数的 1%（55 行）；第3章另有 2 个候选单元，全包共 23 个生产文件。最大文件 `db.go` 为 1,037 行。

## 3.12 术语对照

第3章出现的专业术语与书末术语表的对应关系：

- **bolt**（第3章）：第 1、2、3、4、5 章主责源码包，包含 23 个生产文件、4,541 行实现。清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Tx**（第3章）：第3章涉及的类型 `Tx`。定义于 `tx.go:24`，实现行 517 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **txid**（第3章）：第3章涉及的类型 `txid`。定义于 `tx.go:14`，实现行 1 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **TxStats**（第3章）：第3章涉及的类型 `TxStats`。定义于 `tx.go:627`，实现行 55 行（不含注释与空行）。公开入口 1 个（如 `Sub`）（[术语表](back/glossary.md)）。
- **branchPageElement**（第3章）：第5章涉及的类型 `branchPageElement`。定义于 `page.go:97`，实现行 9 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **Bucket**（第3章）：第2章涉及的类型 `Bucket`。定义于 `bucket.go:36`，实现行 593 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **bucket**（第3章）：第2章涉及的类型 `bucket`。定义于 `bucket.go:56`，实现行 4 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **Bucket.CreateBucket**（第3章）：`Bucket.CreateBucket` 是 `Bucket` 的公开入口。定义于 `bucket.go:161`（[术语表](back/glossary.md)）。

## 3.13 回顾与导航

### 3.13.1 本章小结

本章覆盖 1 个包中的 3 个核心单元，主干为 `bolt`；核心单元包括 `Tx`（type）、`TxStats`（type）、`txid`（包内 type）；主路径围绕机制 `Commit`（`tx.go:144`） 展开。规模上，
所属包 `bolt` 的规模与 `TxStats` 的实现行见 §3.7；主机制 `Commit` 的入口、主干与落点见关键流程节。依赖与入口坐标见 §3.8。

### 3.13.2 延伸思考

**1. 🟢★ 围绕 `tx.go:20` 记录的注释「IMPORTANT: You must commit or rollback transactions when you are done with them」：`Tx` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §3.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§3.8 的不变量表

**2. 🟢★★ 沿 `Check`（`tx.go:377`）到 `freelist.free_count`（`freelist.go:41`）的调用：写出每一跳的调用点与调用终点坐标，并指出哪一跳改变了状态或进入了条件分支。**

> 提示：先打开 `tx.go:377`，逐步核对每跳调用点是否伴随赋值或条件判断。
> 回顾：§3.8 的调用路径表

**3. 🔵★★★ 以 `Tx`（tx.go:24）与 `TxStats`（tx.go:627）为对照：对照 §3.7 类型表的行数、公开方法与职责列，说明它们在 `bolt` 中各自负责什么，并用一个调用点给出调用方向。**

> 提示：先看 §3.7 类型表这两行的公开方法与职责列，再打开 tx.go:24 核对谁调用谁。
> 回顾：§3.7 的 `Tx` 行

**4. 🟠★★★★ `Tx` 的入口包括 `Bucket`、`Check`、`Commit`、`Copy`：挑一个入口，对照 §3.8 的入口坐标表写出它的源码坐标，并沿调用路径说明它读取和写回哪些状态。**

> 提示：入口坐标列在 §3.8；先确认 `Tx` 的声明行，再沿调用路径核对状态变化。
> 回顾：§3.8 的 `Tx` 入口

### 3.13.3 阅读检查清单

第3章给出 5 条自查项，逐条确认后再进入下一章。

1. 对照 §3.7 类型表的公开方法列与 §3.8 的入口坐标表：从 `TxStats`（tx.go:627）的公开入口（如 `Sub`）中选一个。写出它在 §3.8 入口坐标表中的源码坐标，并说明它是否改变状态；
  其余入口的源码坐标同见 §3.8。

2. `bolt` 没有项目内依赖，外部/标准库导入（如 `unsafe`）在 §3.10 依赖方向一节单列。改动 `TxStats` 的公开入口时，为什么外部导入仍要核对？请指出 §3.10 依赖方向一节中的一个外部包，
  并说明它不参与反向依赖统计。

3. 对照 §3.8 的失败路径与不变量附录，各举一例：写出失败入口与不变量的坐标，说明二者是否来自 `TxStats` 的同一个公开入口。

4. 在 `txid`（tx.go:14）的声明处。对照 §3.7 类型表说明它公开方法列为 0 的职责边界。

5. 在 `tx.go:145` 处对照 §3.8 的失败路径表核对失败入口的触发条件，并指出它由哪个入口传播、返回什么错误。

### 3.13.4 跨章索引

<!-- generated:cross-index -->

第3章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 3.13.5 延展阅读

- 读完第3章后，详见第4章《bolt｜Cursor、elemRef：基础支撑》。对照本章的调用终点查看下一层的实现与边界。
