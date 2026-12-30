# 第1章 bolt｜DB、freelist：基础支撑

> **本章导读**：第1章围绕《bolt｜DB、freelist：基础支撑》的机制与边界展开，覆盖 1 个包中的 15 个核心单元（2 个文件、1,038 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第1章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第1章 `bolt` 中本章 15 个单元的职责边界（2 个文件、1,038 行实现）
> - 说清第1章 `DB` 的 12 个公开入口（570 行实现）与它在 `bolt` 里的位置
> - 说清第1章 `freelist` 的 0 个公开入口（201 行实现）与它在 `bolt` 里的位置

先从 `bolt` 的 `DB` 入口看起：

```go
// db.go:133-135
func (db *DB) Path() string {
	return db.path
}
```

## 1.1 机制总览

本章围绕 1 个包（bolt）说明组件职责、数据与控制流、关键不变量与设计取舍；依赖、类型与入口坐标表分节列在后续章节。

第1章《bolt｜DB、freelist：基础支撑》围绕 1 个包中的 15 个核心单元（2 个文件、1,038 行）展开。从组件职责看，`bolt` 属基础层（被项目内包依赖 1 处）。
承载状态的核心类型包括 `DB`（`db.go:45`，570 行、12 个公开入口）；共 30 个字段，如 `StrictMode`: bool、`NoSync`: bool、`NoGrowSync`: bool；
`MmapFlags`: int、`MaxBatchSize`: int；`MaxBatchDelay`: time.Duration；`freelist`（`freelist.go:11`，201 行、0 个公开入口），
是 201 行的包内类型声明（0 个公开方法）；freelist 作为字段与参数引用的内部类型。不构成对外 API 入口；

共 3 个字段，如 `ids`: []pgid、`pending`: map[txid][]pgid；`cache`: map[pgid]bool；`Open`（`db.go:150`，92 行、1 个公开入口）。

第1章口径：调用路径记录数指所选源码文件内记录的入口→落点行数（含静态解析中断）。可解析指其中静态解析未中断的行，保留指再按入口→落点去重并剔除异常工厂/纯工具终点后的可读表行；
同簇入口指同一机制聚合的入口（可含内部入口，公开入口清单另见关键 API 与源码坐标）；跳指跨函数调用边数；主干指入口顶层语句的调用步骤（实参求值单列）；分支指条件头与失败分支；落点指路径终点。

数据与控制流沿机制档案展开：机制 `Open`（`db.go:150`）覆盖 19 个同簇入口；落点分布在 `DB` 的 `meta`等 5 个方法；`meta` 的 `sum64`等 2 个方法；
`TxStats`（第3章） 的 `add`等 2 个方法；另有 11 个落点（5 个实现单元）；入口→落点路径统计见 §1.8.5，主干步骤与失败分支见 §1.5.2。机制 `write`（`freelist.go:191`）覆盖 6 个同簇入口；
落点分布在 `freelist` 的 `pending_count`等 3 个方法；`mergepgids`（独立入口）；入口→落点路径统计见 §1.8.5，主干步骤与失败分支见 §1.5.2。

风险侧不变量示例见 `db.go:457`：
「IMPORTANT: You must close read-only transactions after you are finished or else the database will not reclaim old pages.」（原文列于 §1.8.6 不变量表）；
失败入口示例 `db.go:1002`：「root bucket pgid (%d) above high water mark (%d)」（原文列于 §1.8.4 失败路径表）。

以下三张图共同说明的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。

<!-- generated:architecture-map -->

如图 1-1 所示，本章 1 个源码包按职责分层。箭头标注包间依赖或文件间协作方向，先据此建立第1章的系统地图。

**图 1-1: 标注系统位置、协作方向与依赖边界**

```text
<!-- 围栏 ch-1:1-1 -->
系统地图与协作边界：
基础层 · 包 bolt（23 文件 · 4,541 行（本章 1,038 行））
  ┌───────────────────────────────────────┐
  │ db.go                                 │
  │ 14 个单元 · 1,037 行 · 公开入口 14 个 │
  │ DB、Open、meta、Stats、batch、Options │
  └───────────────────────────────────────┘
  ┌───────────┐
  │ bucket.go │
  │ 777 行    │
  └───────────┘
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
  ┌───────────────────────────────────┐
  │ freelist.go                       │
  │ 1 个单元 · 252 行 · 公开入口 0 个 │
  │ freelist                          │
  └───────────────────────────────────┘
  另 17 个文件未列出（共 23 个文件）
  跨文件协作（按调用路径聚合，箭头为调用方向，数字为路径条数）：
  cursor.go ──25 条路径──▶ db.go：First → _assert（cursor.go:32）
  tx.go ──18 条路径──▶ freelist.go：Commit → freelist.free（tx.go:176）
  tx.go ──16 条路径──▶ db.go：Commit → DB.grow（tx.go:190）
  node.go ──11 条路径──▶ db.go：dereference → _assert（node.go:528）
  bucket.go ──10 条路径──▶ db.go：node → _assert（bucket.go:644）
入向依赖 · 包 cmd/bolt（项目内调用方，依赖 `bolt`）
外部依赖（引用次数）：unsafe（11）、fmt（10）、os（6）、sort（5）、syscall（5）、time（5），另 10 个

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt

读图：包行下缩进的方框为节选的源码文件（按行数排序），标注行数与核心单元；未列出的文件数见图内说明；
文件间箭头为跨文件协作（按调用路径聚合，数字为路径条数），包外箭头为项目内包依赖（数字为引用次数）

源码参考：bucket.go:644、cursor.go:32、node.go:528 等 5 处
<!-- 示意：系统地图与协作边界（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:data-model -->

如图 1-2 所示，8 个核心类型按调用协作关系排列。标注规模与公开入口数，帮助定位第1章的状态承载者。

**图 1-2: 梳理核心类型与协作关系**

```text
<!-- 围栏 ch-1:1-2 -->
核心类型与协作关系：
包 bolt（8）
┌────────────────────────┐  ┌───────────────────────┐  ┌──────────────────────┐
│ DB                     │  │ freelist              │  │ Open                 │
│ 570 行 · 12 个公开入口 │  │ 201 行 · 0 个公开入口 │  │ 92 行 · 1 个公开入口 │
│ db.go:45               │  │ freelist.go:11        │  │ db.go:150            │
└────────────────────────┘  └───────────────────────┘  └──────────────────────┘
┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐
│ meta                 │  │ Stats                │  │ batch                │
│ 45 行 · 0 个公开入口 │  │ 29 行 · 1 个公开入口 │  │ 50 行 · 0 个公开入口 │
│ db.go:970            │  │ db.go:930            │  │ db.go:690            │
└──────────────────────┘  └──────────────────────┘  └──────────────────────┘
┌──────────────────────┐  ┌─────────────────────┐
│ Options              │  │ panicked            │
│ 26 行 · 0 个公开入口 │  │ 9 行 · 1 个公开入口 │
│ db.go:895            │  │ db.go:751           │
└──────────────────────┘  └─────────────────────┘
字段引用类型：MaxBatchDelay: time.Duration（db.go:90）、file: *os.File（db.go:98）
  lockfile: *os.File（db.go:99）
  dataref: []byte（db.go:100）、data: *[maxMapSize]byte（db.go:101）、meta0: *meta（db.go:104）
  meta1: *meta（db.go:105）
  rwtx: *Tx（db.go:108）、txs: []*Tx（db.go:109）、freelist: *freelist（db.go:110）
  stats: Stats（db.go:111）
  pagePool: sync.Pool（db.go:113）、batchMu: sync.Mutex（db.go:115）、batch: *batch（db.go:116）
  rwlock: sync.Mutex（db.go:118）
  metalock: sync.Mutex（db.go:119）、mmaplock: sync.RWMutex（db.go:120）
  statlock: sync.RWMutex（db.go:121）
  ids: []pgid（freelist.go:12）、pending: map[txid][]pgid（freelist.go:13）
  cache: map[pgid]bool（freelist.go:14）
  root: bucket（db.go:975）、freelist: pgid（db.go:976）、pgid: pgid（db.go:977）
  txid: txid（db.go:978）
  TxStats: TxStats（db.go:941）、db: *DB（db.go:691）、timer: *time.Timer（db.go:692）
  start: sync.Once（db.go:693）
  calls: []call（db.go:694）、Timeout: time.Duration（db.go:899）
调用协作者：Bucket（bucket.go:36）、page（page.go:30）

类型协作（箭头为可证源码调用点与字段类型边）：
  ├─   DB ──方法调用──▶ Bucket（db.go:268）
  ├─   DB ──字段 MaxBatchDelay──▶ Duration（db.go:90）
  ├─   DB ──字段 file──▶ File（db.go:98）
  ├─   DB ──字段 batchMu──▶ Mutex（db.go:115）
  ├─   DB ──字段 pagePool──▶ Pool（db.go:113）
  ├─   DB ──字段 mmaplock──▶ RWMutex（db.go:120）
  ├─   DB ──字段 stats──▶ Stats（db.go:111）
  └─   DB ──字段 rwtx──▶ Tx（db.go:108）
图例：字段＝字段类型边；方法调用＝可证调用点；方法引用＝调用协作者
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 1-3 所示，1 条关键调用路径按起止顺序列出。箭头区分主干步骤与条件分支，坐标可回查第1章源码。

**图 1-3: 梳理 Open 主路径与条件分支**

```text
<!-- 围栏 ch-1:1-3 -->
Open 主路径与条件分支：
入口：Open（db.go:150）
  │ 顺序调用
  ▼ [第 1 步] os.OpenFile（db.go:174）
  │ 顺序调用
  ▼ [第 2 步] db.file.Stat（db.go:195）
  │ 顺序调用
  ▼ [第 3 步] db.mmap（db.go:230）
  │ 顺序调用
  ▼ [第 4 步] db.freelist.read（db.go:237）
     步骤注记：实参求值 db.page（db.go:237）
     步骤注记：实参求值 db.meta（db.go:237）

条件/失败分支（不进入主干）：共 9 处
  ├─ [仅条件路径进入（无调用）：options == nil] options == nil（db.go:154）
  ├─ [仅条件路径进入（无调用）：options.ReadOnly] options.ReadOnly（db.go:166）
  ├─ [仅条件或失败路径进入：err != nil] db.close（db.go:175）
  ├─ [仅条件或失败路径进入：err != nil] db.close（db.go:187）
  ├─ [仅条件路径进入（无调用）：err != nil] err != nil（db.go:195）
  ├─ [仅条件或失败路径进入：info.Size() == 0；调用 `info.Size`、`db.init`] info.Size（db.go:197）
  ├─ [仅条件路径进入（无调用）：err != nil] err != nil（db.go:199）
  ├─ [仅条件或失败路径进入：else；调用 `db.file.ReadAt`、`db.pageInBuffer`、`m.validate`、
`os.Getpagesize`] db.file.ReadAt（db.go:205）
  ├─ [仅条件或失败路径进入：err != nil] db.close（db.go:231）
<!-- 示意：Open 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 1.2 经典设计与风险要点

### 1.2.1 证据约束综述

<!-- longform:architecture -->

第1章涉及 1 个包中的 15 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `DB` 为主干（`db.go:45`，570 行、12 个公开入口）。`freelist` 为下一级支撑（`freelist.go:11`，201 行、0 个公开入口）。

`DB`（`db.go:45`）的字段模型：`StrictMode`: bool（`db.go:50`）；`NoSync`: bool（`db.go:62`）；`NoGrowSync`: bool（`db.go:70`）；
`MmapFlags`: int（`db.go:74`）；`MaxBatchSize`: int（`db.go:82`）；`MaxBatchDelay`: time.Duration（`db.go:90`）；共 30 项，其余见数据模型表；
类型分布 int 6 项、bool 5 项、sync.Mutex 3 项。*meta 2 项、*os.File 2 项。sync.RWMutex 2 项、*Tx 1 项。*[maxMapSize]byte 1 项、
*batch 1 项。*freelist 1 项、Stats 1 项、[]*Tx 1 项。[]byte 1 项、string 1 项、sync.Pool 1 项。

time.Duration 1 项。

`freelist`（`freelist.go:11`）的字段模型：`ids`: []pgid（`freelist.go:12`）；`pending`: map[txid][]pgid（`freelist.go:13`）；
`cache`: map[pgid]bool（`freelist.go:14`）；类型分布 []pgid 1 项、map[pgid]bool 1 项。map[txid][]pgid 1 项。

`batch`（`db.go:690`）的字段模型：`db`: *DB（`db.go:691`）；`timer`: *time.Timer（`db.go:692`）；`start`: sync.Once（`db.go:693`）；
`calls`: []call（`db.go:694`）；类型分布 *DB 1 项、*time.Timer 1 项、[]call 1 项。sync.Once 1 项。

关键流程从 `Open`（`db.go:150`）经 2 跳到 `DB.mmapSize`（`db.go:308`）。路径明细见 §1.3.2。

约束示例见 `db.go:29`：「do not have a unified buffer cache (UBC) and writes must be synchronized using the msync(2) syscall」；
失败示例见 `db.go:823`：「bolt.DB.meta(): invalid meta pages」；第1章共记录不变量 8 条、失败入口 10 条。

<!-- /longform:architecture -->

### 1.2.2 核心类型与证据坐标

- `DB`（`bolt`，type）：声明坐标 `db.go:45`。规模与公开入口见 §1.7 表。
- `freelist`（`bolt`，type）：声明坐标 `freelist.go:11`。规模与公开入口见 §1.7 表；包内类型/标识符声明，无公开入口。
- `Open`（`bolt`，function）：声明坐标 `db.go:150`。规模与公开入口见 §1.7 表。
- `batch`（`bolt`，type）：声明坐标 `db.go:690`。规模与公开入口见 §1.7 表；包内类型/标识符声明，无公开入口。
- `meta`（`bolt`，type）：声明坐标 `db.go:970`。规模与公开入口见 §1.7 表；包内类型/标识符声明，无公开入口。
- `Stats`（`bolt`，type）：声明坐标 `db.go:930`。规模与公开入口见 §1.7 表。

### 1.2.3 关键协作路径

- `Batch`（`db.go:660`）→ `DB.meta`（`db.go:803`），5 跳。
- `run`（`db.go:704`）→ `DB.meta`（`db.go:803`），5 跳。
- `Update`（`db.go:581`）→ `DB.meta`（`db.go:803`），4 跳。
- 其余路径的入口与落点见 §1.8.5，该节在表前核对总条数与未列条数。

<!-- generated:design-risks -->

### 1.2.4 设计约束与风险要点

- **依赖角色**：第1章`bolt`（基础层，被项目内包依赖 1 处）。
- **关键不变量**：坐标 `db.go:29`、`db.go:328`、`db.go:390`（见 §1.2.1）。
- **失败边界**：共 10 条，坐标 `db.go:823`、`db.go:985`、`db.go:987`。
<!-- /generated -->

### 1.2.5 源码摘录

以下摘录对应 `db.go:45-72`，用于核对实现与注释摘要是否一致：

`DB` 的`struct` 处如下：

```go
// db.go:45-72
type DB struct {
	// When enabled, the database will perform a Check() after every commit.
	// A panic is issued if the database is in an inconsistent state. This
	// flag has a large performance impact so it should only be used for
	// debugging purposes.
	StrictMode bool

	// Setting the NoSync flag will cause the database to skip fsync()
	// calls after each commit. This can be useful when bulk loading data
	// into a database and you can restart the bulk load in the event of
	// a system failure or database corruption. Do not set this flag for
	// normal use.
	//
	// If the package global IgnoreNoSync constant is true, this value is
	// ignored.  See the comment on that constant for more details.
	//
	// THIS IS UNSAFE. PLEASE USE WITH CAUTION.
	NoSync bool

	// When true, skips the truncate call when growing the database.
	// Setting this to true is only safe on non-ext3/ext4 systems.
	// Skipping truncation avoids preallocation of hard drive space and
	// bypasses a truncate() and fsync() syscall on remapping.
	//
	// https://github.com/boltdb/bolt/issues/284
	NoGrowSync bool

	// If you want to read the entire database fast, you can set MmapFlag to
// ... 省略：其余 58 行未展示（完整块 db.go:45-130）
```

**`freelist.go:11-15`**

```go
// freelist.go:11-15
type freelist struct {
	ids     []pgid          // all free and available free page ids.
	pending map[txid][]pgid // mapping of soon-to-be free page ids by tx.
	cache   map[pgid]bool   // fast lookup of all free and pending page ids.
}
```

**`db.go:150-177`**

```go
// db.go:150-177
func Open(path string, mode os.FileMode, options *Options) (*DB, error) {
	var db = &DB{opened: true}

	// Set default options if no options are provided.
	if options == nil {
		options = DefaultOptions
	}
	db.NoGrowSync = options.NoGrowSync
	db.MmapFlags = options.MmapFlags

	// Set default values for later DB operations.
	db.MaxBatchSize = DefaultMaxBatchSize
	db.MaxBatchDelay = DefaultMaxBatchDelay
	db.AllocSize = DefaultAllocSize

	flag := os.O_RDWR
	if options.ReadOnly {
		flag = os.O_RDONLY
		db.readOnly = true
	}

	// Open data file and separate sync handler for metadata writes.
	db.path = path
	var err error
	if db.file, err = os.OpenFile(db.path, flag|os.O_CREATE, mode); err != nil {
		_ = db.close()
		return nil, err
	}
// ... 省略：其余 64 行未展示（完整块 db.go:150-241）
```

## 1.3 关键流程与协作机制

第1章先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 1.3.1 机制综述

<!-- longform:flows -->

机制 `Open`（`db.go:150`）再检查 条件 `options == nil`（`db.go:154`）源码未记录成立时的显式返回或调用；
条件 `options.ReadOnly`（`db.go:166`）源码未记录成立时的显式返回或调用，入口判断在主干之前。主干步序与条件分支已在 §1.5.2 按源码顺序列出（见本章调用路径表），本节只补顺序因果。
机制 `Open`（`db.go:150`）的源码解析路径样本为 `Open`（`db.go:150`）；→ `freelist.read`；→ `freelist.reindex`（`freelist.go:242`）。

机制 `write`（`freelist.go:191`）主干步序与条件分支已在 §1.5.2 按源码顺序列出（见本章调用路径表），本节只补顺序因果。
机制 `write`（`freelist.go:191`）的源码解析路径样本为 `write`（`freelist.go:191`）；→ `freelist.copyall`；
→ `freelist.pending_count`（`freelist.go:46`）。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §1.3.2；清单共记录 57 条调用路径，入口与落点见 §1.8.5。调用方从这些入口进入 `DB` 所在实现单元。

不变量示例，见 §1.2.1 与 §1.8.6 不变量表（坐标 `db.go:29`、`db.go:328`、`db.go:390`）。失败入口，
见 §1.2.1 与 §1.8.4 失败路径表（坐标 `db.go:823`、`db.go:985`、`db.go:987`）。

<!-- /longform:flows -->

### 1.3.2 调用链与依赖证据

<!-- generated:flows-evidence -->

**代表性调用路径**

- `Batch`（`db.go:660`） → `DB.Update` → `DB.Begin` → `DB.beginRWTx` → `Tx.init` → `DB.meta`（终点坐标 `db.go:803`），5 跳
- `run`（`db.go:704`） → `DB.Update` → `DB.Begin` → `DB.beginRWTx` → `Tx.init` → `DB.meta`（终点坐标 `db.go:803`），5 跳
- `Update`（`db.go:581`） → `DB.Begin` → `DB.beginRWTx` → `Tx.init` → `DB.meta`（终点坐标 `db.go:803`），4 跳
- `View`（`db.go:612`） → `DB.Begin` → `DB.beginRWTx` → `Tx.init` → `DB.meta`（终点坐标 `db.go:803`），4 跳
- `Begin`（`db.go:459`） → `DB.beginRWTx` → `Tx.init` → `DB.meta`（终点坐标 `db.go:803`），3 跳
- `Close`（`db.go:391`） → `DB.close` → `DB.munmap`（终点坐标 `db.go:298`），2 跳
- `Open`（`db.go:150`） → `DB.mmap` → `DB.mmapSize`（终点坐标 `db.go:308`），2 跳
- `Open`（`db.go:150`） → `DB.close` → `DB.munmap`（终点坐标 `db.go:298`），2 跳

**跨单元被调证据**（第1章）

- `First`（`cursor.go:31`）→ `DB.page`（`db.go:792`）。5 跳，调用点 `tx.go:580`（跨单元被调）
- `Next`（`cursor.go:73`）→ `DB.page`（`db.go:792`）。5 跳，调用点 `tx.go:580`（跨单元被调）
- `Seek`（`cursor.go:117`）→ `DB.page`（`db.go:792`）。5 跳，调用点 `tx.go:580`（跨单元被调）
- `free`（`bucket.go:676`）→ `DB.page`（`db.go:792`）。5 跳，调用点 `tx.go:580`（跨单元被调）
- `search`（`cursor.go:253`）→ `DB.page`（`db.go:792`）。5 跳，调用点 `tx.go:580`（跨单元被调）
- `Commit`（`tx.go:144`）→ `freelist.free_count`（`freelist.go:41`）。4 跳，调用点 `freelist.go:37`（跨单元被调）

**第1章机制调用链**

- 机制 `Open`（`db.go:150`）：19 个同簇入口。落点包括 `DB` 的 `meta`等 5 个方法（`db.go:803`）；`meta` 的 `sum64`等 2 个方法（`db.go:1018`）；`TxStats`（第3章） 的 `add`等 2 个方法（`tx.go:653`）；另有 11 个落点（5 个实现单元）。
- 机制 `write`（`freelist.go:191`）：6 个同簇入口。落点包括 `freelist` 的 `pending_count`等 3 个方法（`freelist.go:46`）；`mergepgids`（`page.go:159`）（独立入口）。

**依赖协作关系**（第1章）

第1章记录的包级依赖共 16 条，以下为引用次数最高的 8 条：

- `bolt` → `unsafe`，外部（标准库/第三方），11 次
- `bolt` → `fmt`，外部（标准库/第三方），10 次
- `bolt` → `os`，外部（标准库/第三方），6 次
- `bolt` → `sort`，外部（标准库/第三方），5 次
- `bolt` → `syscall`，外部（标准库/第三方），5 次
- `bolt` → `time`，外部（标准库/第三方），5 次
- `bolt` → `bytes`，外部（标准库/第三方），3 次
- `bolt` → `errors`，外部（标准库/第三方），2 次

**流程约束与失败点**

- **调用路径**：第1章共 57 条，示例 `Batch` → `DB.meta`（5 跳，`db.go:660` → `db.go:803`）。
- **依赖协作**：第1章的依赖方向见“依赖方向”一节；示例 `bolt` → `unsafe`，外部（标准库/第三方），11 次。
- **不变量**：第1章共记录 8 条，坐标 `db.go:29`、`db.go:328`、`db.go:390`。
- **失败入口**：第1章共记录 10 条，坐标 `db.go:823`、`db.go:985`、`db.go:987`。
<!-- /generated -->

### 1.3.3 源码摘录

**`db.go:690-695`**

```go
// db.go:690-695
type batch struct {
	db    *DB
	timer *time.Timer
	start sync.Once
	calls []call
}
```

**`db.go:970-980`**

```go
// db.go:970-980
type meta struct {
	magic    uint32
	version  uint32
	pageSize uint32
	flags    uint32
	root     bucket
	freelist pgid
	pgid     pgid
	txid     txid
	checksum uint64
}
```

**`db.go:930-942`**

```go
// db.go:930-942
type Stats struct {
	// Freelist stats
	FreePageN     int // total number of free pages on the freelist
	PendingPageN  int // total number of pending pages on the freelist
	FreeAlloc     int // total bytes allocated in free pages
	FreelistInuse int // total bytes used by the freelist

	// Transaction stats
	TxN     int // total number of started read transactions
	OpenTxN int // number of currently open read transactions

	TxStats TxStats // global, ongoing stats.
}
```

### 1.3.4 机制源码摘录

**`Batch（db.go:660-683）`**

```go
// db.go:660-683
func (db *DB) Batch(fn func(*Tx) error) error {
	errCh := make(chan error, 1)

	db.batchMu.Lock()
	if (db.batch == nil) || (db.batch != nil && len(db.batch.calls) >= db.MaxBatchSize) {
		// There is no existing batch, or the existing batch is full; start a new one.
		db.batch = &batch{
			db: db,
		}
		db.batch.timer = time.AfterFunc(db.MaxBatchDelay, db.batch.trigger)
	}
	db.batch.calls = append(db.batch.calls, call{fn: fn, err: errCh})
	if len(db.batch.calls) >= db.MaxBatchSize {
		// wake up batch, it's ready to run
		go db.batch.trigger()
	}
	db.batchMu.Unlock()

	err := <-errCh
	if err == trySolo {
		err = db.Update(fn)
	}
	return err
}
```

**`Sub（db.go:947-959）`**

```go
// db.go:947-959
func (s *Stats) Sub(other *Stats) Stats {
	if other == nil {
		return *s
	}
	var diff Stats
	diff.FreePageN = s.FreePageN
	diff.PendingPageN = s.PendingPageN
	diff.FreeAlloc = s.FreeAlloc
	diff.FreelistInuse = s.FreelistInuse
	diff.TxN = s.TxN - other.TxN
	diff.TxStats = s.TxStats.Sub(&other.TxStats)
	return diff
}
```

**`write（db.go:1000-1015）`**

```go
// db.go:1000-1015
func (m *meta) write(p *page) {
	if m.root.root >= m.pgid {
		panic(fmt.Sprintf("root bucket pgid (%d) above high water mark (%d)", m.root.root, m.pgid))
	} else if m.freelist >= m.pgid {
		panic(fmt.Sprintf("freelist pgid (%d) above high water mark (%d)", m.freelist, m.pgid))
	}

	// Page id is either going to be 0 or 1 which we can determine by the transaction ID.
	p.id = pgid(m.txid % 2)
	p.flags |= metaPageFlag

	// Calculate the checksum.
	m.checksum = m.sum64()

	m.copy(p.meta())
}
```

## 1.4 经典设计与权衡

第1章围绕 6 个核心单元归纳机制链背后的经典设计选择、约束、代价与适用边界；依赖计数见“依赖方向”一节。

### 1.4.1 设计取舍综述

<!-- longform:tradeoffs -->

本章的经典设计取舍围绕 `DB`、`freelist`、`Open` 展开。依据来自源码注释与失败分支。

`Open` 要解决的是失败分支在返回错误前需要完成必要的清理动作。做法是把条件 `options == nil`（db.go:154）作为进入主干前的边界检查；进入写路径后，
3 处失败返回都先调用 `db.close`（如 `db.go:175`）再返回错误；必须满足的不变量是错误返回前先执行清理调用，再返回错误。否则跳过这些清理调用，返回错误后资源或临时状态会残留。坐标：`db.go:154`、
`db.go:175`、`db.go:187`、`db.go:231`。

锁契约：要解决的是写事务互斥与 mmap 重映射都依赖锁在事务结束时归还。持有者不释放会阻塞后续请求。做法是`batch.run` 调用 `b.db.batchMu.Unlock`（`db.go:712`）；
`DB.close` 在条件 `db.file != nil` 下调用 `funlock`（`db.go:426`）；`DB.beginTx` 调用 `db.metalock.Unlock`（`db.go:493`）；
`DB.beginTx` 调用 `db.statlock.Unlock`（`db.go:499`）；`DB.beginTx` 在条件 `!db.opened` 下调用 `db.mmaplock.RUnlock`（`db.go:479`）；
`DB.beginRWTx` 在条件 `!db.opened` 下调用 `db.rwlock.Unlock`（`db.go:521`）；

源码注释写明「If we found a contiguous block then remove it and return it.」（`freelist.go:83`）；必须满足的不变量是关闭路径必须释放已获取的写事务写锁、
mmap 访问锁。恢复后续写事务与 mmap 重映射的进入条件。否则漏掉收束会让后续写事务或 mmap 重映射被阻塞。写操作与数据库扩容无法推进。坐标：`db.go:712`、`db.go:426`、`db.go:493`、
`db.go:499`。

- **约束注释**（`db.go:448`）：
源码注释写明「Transactions should not be dependent on one another. Opening a read transaction and a write transaction in the same goroutine can cause the writer to deadlock because the database periodically needs to re-mmap itself as it grows and it cannot do that while a read transaction is open.」。

- **取舍结论**（`db.go:453`）：结论：
If a long running read transaction (for example, a snapshot transaction) is needed. you might want to set DB.InitialMmapSize to a large enough value to avoid potential blocking of write transaction。

- **约束注释**（`db.go:514`）：
源码注释写明「Once we have the writer lock then we can lock the meta pages so that we can set up the transaction.」。

- **取舍结论**（`db.go:728`）：结论：take the failing transaction out of the batch；理由：
it's safe to shorten b.calls here because db.batch no longer points to us. and we hold the mutex anyway。

约束与失败边界的坐标见相应事实表。

<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 1.4.2 权衡与约束要点

- **核心单元**：`DB`（`db.go:45`）
- **依赖方向**：第1章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）
- **注释级取舍依据**：`db.go:61`「THIS IS UNSAFE. PLEASE USE WITH CAUTION.」；
`db.go:64`「When true, skips the truncate call when growing the database.」；
`db.go:81`「Do not change concurrently with calls to Batch.」。
- **关键不变量**：共 8 条，坐标 `db.go:29`、`db.go:328`、`db.go:390`。不变量表见 §1.8.6 不变量表
- **失败入口**：共 10 条，坐标 `db.go:823`、`db.go:985`、`db.go:987`
<!-- /generated -->

### 1.4.3 源码摘录

**`write（freelist.go:191-212）`**

```go
// freelist.go:191-212
func (f *freelist) write(p *page) error {
	// Combine the old free pgids and pgids waiting on an open transaction.

	// Update the header flag.
	p.flags |= freelistPageFlag

	// The page.count can only hold up to 64k elements so if we overflow that
	// number then we handle it by putting the size in the first element.
	lenids := f.count()
	if lenids == 0 {
		p.count = uint16(lenids)
	} else if lenids < 0xFFFF {
		p.count = uint16(lenids)
		f.copyall(((*[maxAllocSize]pgid)(unsafe.Pointer(&p.ptr)))[:])
	} else {
		p.count = 0xFFFF
		((*[maxAllocSize]pgid)(unsafe.Pointer(&p.ptr)))[0] = pgid(lenids)
		f.copyall(((*[maxAllocSize]pgid)(unsafe.Pointer(&p.ptr)))[1:])
	}

	return nil
}
```

**`copyall（freelist.go:56-63）`**

```go
// freelist.go:56-63
func (f *freelist) copyall(dst []pgid) {
	m := make(pgids, 0, f.pending_count())
	for _, list := range f.pending {
		m = append(m, list...)
	}
	sort.Sort(m)
	mergepgids(dst, f.ids, m)
}
```

**`freelist.reindex（freelist.go:242-252）`**

```go
// freelist.go:242-252
func (f *freelist) reindex() {
	f.cache = make(map[pgid]bool, len(f.ids))
	for _, id := range f.ids {
		f.cache[id] = true
	}
	for _, pendingIDs := range f.pending {
		for _, pendingID := range pendingIDs {
			f.cache[pendingID] = true
		}
	}
}
```

## 1.5 深读要点

- `bolt` 占本章 100% 的包实现行数，公开单元 5 个；入口坐标见 §1.8。
- 第1章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `freelist` 有 0 个公开入口。

### 1.5.1 源码精读

`DB` 是类型，声明于 `db.go:45`。实现行 570 行（不含注释与空行），公开入口 12 个。源码记录的代表入口包括 `Batch`、`Begin`、`Close` 等 12 个。

只读观测：限制与分支：`Begin`（`db.go:442-460`）：“Multiple read-only transactions can be used concurrently but only one”；
“write transaction can be used at a time. Starting multiple write transactions”；
“will cause the calls to block and be serialized until the current write”；“transaction finishes.”；
“Transactions should not be dependent on one another. Opening a read”；

“transaction and a write transaction in the same goroutine can cause the”；
“writer to deadlock because the database periodically needs to re-mmap itself”；
“as it grows and it cannot do that while a read transaction is open.”；
“If a long running read transaction (for example, a snapshot transaction) is”；
“needed, you might want to set DB.InitialMmapSize to a large enough value”；

“to avoid potential blocking of write transaction.”；
“IMPORTANT: You must close read-only transactions after you are finished or”；
“else the database will not reclaim old pages.”；分支 条件 `writable` 时返回 `db.beginRWTx()`（`db.go:460-461`）。共 6 项：
`DB.Begin`（`db.go:459`）语义为 “Begin starts a new transaction.”；
`DB.GoString`（`db.go:138`）语义为 “GoString returns the Go string representation of the database.”；

`DB.Info`（`db.go:787`
）语义为 “This is for internal access to the raw data bytes from the C cursor, use carefully, or not at all.”；
`DB.IsReadOnly`（`db.go:890`）语义为 “返回 `bool`”；
`DB.Path`（`db.go:133`）语义为 “Path returns the path to currently open database file.”；
`DB.String`（`db.go:143`）语义为 “String returns the string representation of the database.”。

其余公开入口的行为边界如下（共 12 个）：`DB.Batch`（`db.go:660`）：职责：Batch calls fn as part of a batch.；参数 `fn`，
状态写入 3 处（`db.batch`、`db.batch.timer` 等），返回 `error`；失败/边界：返回 `err`（`db.go:682`）；注释边界「except: 1.…」（`db.go:644`）。
`DB.Begin`（`db.go:459`）：职责：Begin starts a new transaction.；参数 `writable`，返回 `*Tx`、`error`；失败/边界：
条件 `writable` 时返回 `db.beginRWTx()`（`db.go:460-461`）；

注释边界「Multiple read-only transactions can be used concurrently but only one write…」（`db.go:443`）。`DB.Close`（`db.go:391`）：
职责：Close releases all database resources.；返回 `error`；失败/边界：
注释边界「All transactions must be closed before closing the database.」（`db.go:390`）。`DB.GoString`（`db.go:138`）：职责：
GoString returns the Go string representation of the database.；返回 `string`。

`DB.Info`（`db.go:787`）：职责：
This is for internal access to the raw data bytes from the C cursor.use carefully, or not at all.；返回 `*Info`；失败/边界：
注释边界「carefully, or not at all.」（`db.go:786`）。`DB.IsReadOnly`（`db.go:890`）：返回 `bool`。`DB.Path`（`db.go:133`）：职责：
Path returns the path to currently open database file.；返回 `string`（`db.go:133`）。`DB.Stats`（`db.go:779`）：职责：
Stats retrieves ongoing performance stats for the database.；

返回 `Stats`；失败/边界：注释边界「This is only updated when a transaction closes.」（`db.go:778`）。`DB.String`（`db.go:143`）：职责：
String returns the string representation of the database.；返回 `string`（`db.go:143`）。`DB.Sync`（`db.go:775`）：职责：
Sync executes fdatasync() against the database file handle.；返回 `error`（`db.go:775`）；失败/边界：
注释边界「This is not necessary under normal operation, however,…」（`db.go:773`）。

`DB.Update`（`db.go:581`）：职责：Update executes a function within the context of a read-write managed transaction.；参数 `fn`，
状态写入 1 处（`t.managed`），返回 `error`；失败/边界：条件 `err != nil` 时返回 `err`（`db.go:584`）；失败时清理 `t.Rollback`（`db.go:601`）；
注释边界「If no error is returned from the function then the transaction is committed.…」（`db.go:575`）。

`DB.View`（`db.go:612`）：职责：View executes a function within the context of a managed read-only transaction.；参数 `fn`，
状态写入 1 处（`t.managed`）。返回 `error`（`db.go:612`）；失败/边界：条件 `err != nil` 时返回 `err`（`db.go:615`）；
失败时清理 `t.Rollback`（`db.go:632`）；
注释边界「Any error that is returned from the function is returned from the View() method.…」（`db.go:609`）。

`freelist` 是类型，声明于 `freelist.go:11`。实现行 201 行（不含注释与空行），公开入口 0 个。字段共 3 项，按声明类型分布为 []pgid 1 项、map[pgid]bool 1 项。
freelist 是 201 行的包内类型/标识符声明（0 个公开方法）。只作为字段与参数的内部类型使用，不构成对外 API 入口。

`Open` 是函数，声明于 `db.go:150`。实现行 92 行（不含注释与空行），公开入口 1 个。源码记录的代表入口包括 `Open`。

其余公开入口的行为边界如下（共 1 个）：`Open.Open`（`db.go:150`）：职责：Open creates and opens a database at the given path.；参数 `path`、`mode`、
`options`。状态写入 11 处（`db.NoGrowSync`、`db.MmapFlags` 等）。返回 `*DB`、`error`；失败/边界：
条件 `err != nil` 时返回 `nil, err`（`db.go:174-176`）；失败时清理 `db.close`（`db.go:175`）；`db.close`（`db.go:187`）；
注释边界「If the file does not exist then it will be created automatically.…」（`db.go:148`）。

`batch` 是类型，声明于 `db.go:690`。实现行 50 行（不含注释与空行），公开入口 0 个。字段共 4 项，按声明类型分布为 *DB 1 项、*time.Timer 1 项、[]call 1 项。
sync.Once 1 项。batch 是 50 行的包内类型/标识符声明（0 个公开方法）。

`meta` 是类型，声明于 `db.go:970`。实现行 45 行（不含注释与空行），公开入口 0 个。字段共 9 项，按声明类型分布为 uint32 4 项、pgid 2 项、bucket 1 项。txid 1 项、
uint64 1 项。meta 是 45 行的包内类型/标识符声明（0 个公开方法）。

`Stats` 是类型，声明于 `db.go:930`。实现行 29 行（不含注释与空行），公开入口 1 个。源码记录的代表入口包括 `Sub`。字段共 7 项，按声明类型分布为 int 6 项、TxStats 1 项。

只读观测：限制与分支：`Sub`（`db.go:944-948`）：“This is useful when obtaining stats at two different points and time and”；
“you need the performance counters that occurred within that time span.”；分支 条件 `other == nil` 时返回 `*s`（`db.go:948-949`）。
共 1 项：`Stats.Sub`（`db.go:947`）语义为 “Sub calculates and returns the difference between two sets of database stats.”。

其余公开入口的行为边界如下（共 1 个）：`Stats.Sub`（`db.go:947`）：职责：
Sub calculates and returns the difference between two sets of database stats.；参数 `other`，
状态写入 6 处（`diff.FreePageN`、`diff.PendingPageN` 等），返回 `Stats`；失败/边界：条件 `other == nil` 时返回 `*s`（`db.go:948-949`）；
注释边界「This is useful when obtaining stats at two different points and time and you…」（`db.go:945`）。

### 1.5.2 核心机制事实

`DB.IsReadOnly`（`db.go:890`）的输入侧无参数；读取字段 `db.readOnly`。`DB.IsReadOnly`（`db.go:890`）无主干调用。`DB.IsReadOnly` 代价与边界：主干 0 步、
分支 0 个、0 写入、无循环。步骤 1 返回 `db.readOnly`（见 `db.go:891`）。

`Open.Open` 输入侧接收参数 `path`、`mode`、`options`（起于 `db.go:150`）；读取字段 `options.NoGrowSync`、`options.MmapFlags`、
`options.ReadOnly`、`db.file`（共 8 个，节选前 4 个）。主干上步骤 1 调用 `os.OpenFile`(db.path, flag|os.O_CREATE, mode)（见 `db.go:174`）；
步骤 2 调用 `db.file.Stat`（见 `db.go:195`）；步骤 3 调用 `db.mmap`(options.InitialMmapSize)；
步骤 4 调用 `db.freelist.read`(db.page(db.meta().freelist))。状态变化写入 `db.NoGrowSync` = options.NoGrowSync（`db.go:157`）；

再写 `db.MmapFlags` = options.MmapFlags；再写 `db.MaxBatchSize` = DefaultMaxBatchSize；节选 3/11 项写入。
条件 `options == nil`（见 `db.go:154`）；节选 2/9 个分支条件。未列出的 8 项写入、7 个分支条件见核心机制事实表 `db.go:150` 行。
`Open.Open` 落点为 `DB.munmap`（另及 `DB.pageInBuffer`、`DB.mmapSize`）。同簇入口相关路径：路径 1：`DB.close` → `DB.munmap`；路径 2：
`DB.init` → `DB.pageInBuffer`；路径 3：`DB.mmap` → `DB.mmapSize`；路径 4：`freelist.read` → `freelist.reindex`；

`Open.Open` 的可解析路径有 11 条经过该入口或落点。`Open.Open` 代价与边界：主干 4 步、分支 9 个、11 写入、无循环。

`Stats.Sub` 输入侧接收参数 `other`（起于 `db.go:947`）；读取字段 `s.FreePageN`、`s.PendingPageN`、`s.FreeAlloc`、
`s.FreelistInuse`（共 7 个，节选前 4 个）。主干上步骤 1 调用 `s.TxStats.Sub`(&other.TxStats)（见 `db.go:957`）。
状态变化写入 `diff.FreePageN` = s.FreePageN（`db.go:952`）；再写 `diff.PendingPageN` = s.PendingPageN；
再写 `diff.FreeAlloc` = s.FreeAlloc；节选 3/6 项写入。条件 `other == nil`（见 `db.go:948`）。未列出的 3 项写入见核心机制事实表 `db.go:947` 行。

同簇入口相关路径：解析路径：`Stats.Sub` → `TxStats.Sub`。`Stats.Sub` 代价与边界：主干 1 步、分支 1 个、6 写入、无循环。

`batch.run`（`db.go:704`）的输入侧无参数；读取字段 `c.fn`、`c.err`。主干上步骤 1 调用 `b.db.batchMu.Lock`（见 `db.go:705`）；
步骤 2 调用 `b.timer.Stop`（见 `db.go:706`）；步骤 3 调用 `b.db.batchMu.Unlock`。状态变化写入 `b.db.batch` = nil（`db.go:710`）；
再写 `b.calls` = `b.calls[len(b.calls)-1], b.calls[:len(b.calls)-1]`。条件 `b.db.batch == b`（见 `db.go:709`）；
条件 `err != nil` 成立时返回 `err`；节选 2/3 个分支条件。未列出的 1 个分支条件见核心机制事实表 `db.go:704` 行。

同簇入口相关路径：路径 1：`DB.Update` → `DB.Begin` → `DB.beginRWTx` → `Tx.init` → `DB.meta`；路径 2：`safelyCall`（`batch.run` 条件分支直达）。
`batch.run` 代价与边界：主干 3 步、分支 3 个、2 写入、3 循环。

`freelist.rollback` 输入侧接收参数 `txid`（起于 `freelist.go:147`）。`freelist.rollback`（`freelist.go:147`）无主干调用。
状态变化写入 `f.cache` delete() `delete(f.cache, id)`（`freelist.go:150`）；再写 `f.pending` delete() `delete(f.pending, txid)`。
`freelist.rollback` 落点为 `freelist.rollback`。同簇入口相关路径：路径 1：`Tx.rollback` → `freelist.rollback`；路径 2：
`freelist.rollback`（`freelist.rollback` 条件分支直达）；`freelist.rollback` 的可解析路径有 8 条经过该入口或落点。

`freelist.rollback` 代价与边界：主干 0 步、分支 0 个、2 写入、1 循环。

`freelist.write` 输入侧接收参数 `p`（起于 `freelist.go:191`）；读取字段 `p.ptr`。主干上步骤 1 调用 `f.count`（见 `freelist.go:199`）。
状态变化写入 `p.flags` |= freelistPageFlag（`freelist.go:195`）；再写 `p.count` = `uint16(lenids)`。
条件 `lenids == 0`（见 `freelist.go:200`）；
条件 `lenids < 0xFFFF` 成立时调用 `f.copyall`(((*[maxAllocSize]pgid)(unsafe.Pointer(&p.ptr)))[:])；节选 2/3 个分支条件。
未列出的 1 个分支条件见核心机制事实表 `freelist.go:191` 行。

`freelist.write` 落点为 `freelist.free_count`（另及 `freelist.pending_count`）。同簇入口相关路径：路径 1：
`freelist.count` → `freelist.free_count`；路径 2：`freelist.copyall` → `freelist.pending_count`；
`freelist.write` 的可解析路径有 3 条经过该入口或落点。`freelist.write` 代价与边界：主干 1 步、分支 3 个、2 写入、无循环。

`panicked.Error`（`db.go:755`）的输入侧无参数；读取字段 `p.reason`。主干上步骤 1 调用 `fmt.Sprintf`("panic: %v", p.reason)（见 `db.go:759`）。
条件 `ok`（见 `db.go:756`）成立时调用 `err.Error`。`panicked.Error` 代价与边界：主干 1 步、分支 1 个、0 写入、无循环。

`DB.allocate` 输入侧接收参数 `count`（起于 `db.go:827`）；读取字段 `db.pageSize`、`db.datasz`。
主干上步骤 1 调用 `db.freelist.allocate`(count)（见 `db.go:839`）。状态变化写入 `p.overflow` = `uint32(count - 1)`（`db.go:836`）；
再写 `p.id` = `db.freelist.allocate(count); p.id != 0 {`；再写 `db.rwtx.meta.pgid` += `pgid(count)`。
条件 `count == 1`（见 `db.go:830`）成立时调用 `db.pagePool.Get`；节选 2/5 个分支条件。未列出的 3 个分支条件见核心机制事实表 `db.go:827` 行。

`DB.allocate` 代价与边界：主干 1 步、分支 5 个、3 写入、无循环。

`freelist.free_count`（`freelist.go:41`）的输入侧无参数；读取字段 `f.ids`。`freelist.free_count`（`freelist.go:41`）无主干调用。
`freelist.free_count` 落点为 `freelist.free_count`。同簇入口相关路径：路径 1：
`Tx.Check` → `Tx.check` → `freelist.count` → `freelist.free_count`；路径 2：
`Tx.check` → `freelist.count` → `freelist.free_count`；路径 3：`freelist.size` → `freelist.count` → `freelist.free_count`；
路径 4：`freelist.count` → `freelist.free_count`；

`freelist.free_count` 的可解析路径有 12 条经过该入口或落点。`freelist.free_count` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。
步骤 1 返回 `len(f.ids)`（见 `freelist.go:42`）。

`meta.copy` 输入侧接收参数 `dest`（起于 `db.go:995`）。`meta.copy`（`db.go:995`）无主干调用。状态变化写入 `*dest` = *m（`db.go:996`）。
`meta.copy` 落点为 `meta.copy`。`meta.copy` 的可解析路径有 1 条经过该入口或落点。`meta.copy` 代价与边界：主干 0 步、分支 0 个、1 写入、无循环。

| 类型 | 声明坐标 | 字段 | 类型 | 字段坐标 | 注释摘要 |
| --- | --- | --- | --- | --- | --- |
| `DB` | `db.go:45` | `StrictMode` | `bool` | `db.go:50` | When enabled, the database will perform a Check() after ever |
| `DB` | `db.go:45` | `NoSync` | `bool` | `db.go:62` | Setting the NoSync flag will cause the database to skip fsyn |
| `DB` | `db.go:45` | `NoGrowSync` | `bool` | `db.go:70` | When true, skips the truncate call when growing the database |
| `DB` | `db.go:45` | `MmapFlags` | `int` | `db.go:74` | If you want to read the entire database fast, you can set Mm |
| `DB` | `db.go:45` | `MaxBatchSize` | `int` | `db.go:82` | MaxBatchSize is the maximum size of a batch. Default value i |
| `DB` | `db.go:45` | `MaxBatchDelay` | `time.Duration` | `db.go:90` | MaxBatchDelay is the maximum delay before a batch starts. De |
| `DB` | `db.go:45` | `AllocSize` | `int` | `db.go:95` | AllocSize is the amount of space allocated when the database |
| `DB` | `db.go:45` | `path` | `string` | `db.go:97` | — |
| `DB` | `db.go:45` | `file` | `*os.File` | `db.go:98` | — |
| `DB` | `db.go:45` | `lockfile` | `*os.File` | `db.go:99` | windows only |
| `DB` | `db.go:45` | `dataref` | `[]byte` | `db.go:100` | mmap'ed readonly, write throws SEGV |
| `DB` | `db.go:45` | `data` | `*[maxMapSize]byte` | `db.go:101` | — |
| `DB` | `db.go:45` | `datasz` | `int` | `db.go:102` | — |
| `DB` | `db.go:45` | `filesz` | `int` | `db.go:103` | current on disk file size |
| `DB` | `db.go:45` | `meta0` | `*meta` | `db.go:104` | — |
| `DB` | `db.go:45` | `meta1` | `*meta` | `db.go:105` | — |
| `DB` | `db.go:45` | `pageSize` | `int` | `db.go:106` | — |
| `DB` | `db.go:45` | `opened` | `bool` | `db.go:107` | — |
| `DB` | `db.go:45` | `rwtx` | `*Tx` | `db.go:108` | — |
| `DB` | `db.go:45` | `txs` | `[]*Tx` | `db.go:109` | — |
| `DB` | `db.go:45` | `freelist` | `*freelist` | `db.go:110` | — |
| `DB` | `db.go:45` | `stats` | `Stats` | `db.go:111` | — |
| `DB` | `db.go:45` | `pagePool` | `sync.Pool` | `db.go:113` | — |
| `DB` | `db.go:45` | `batchMu` | `sync.Mutex` | `db.go:115` | — |
| `DB` | `db.go:45` | `batch` | `*batch` | `db.go:116` | — |
| `DB` | `db.go:45` | `rwlock` | `sync.Mutex` | `db.go:118` | Allows only one writer at a time. |
| `DB` | `db.go:45` | `metalock` | `sync.Mutex` | `db.go:119` | Protects meta page access. |
| `DB` | `db.go:45` | `mmaplock` | `sync.RWMutex` | `db.go:120` | Protects mmap access during remapping. |
| `DB` | `db.go:45` | `statlock` | `sync.RWMutex` | `db.go:121` | Protects stats access. |
| `DB` | `db.go:45` | `readOnly` | `bool` | `db.go:129` | Read only mode. When true, Update() and Begin(true) return E |
| `freelist` | `freelist.go:11` | `ids` | `[]pgid` | `freelist.go:12` | all free and available free page ids. |
| `freelist` | `freelist.go:11` | `pending` | `map[txid][]pgid` | `freelist.go:13` | mapping of soon-to-be free page ids by tx. |
| `freelist` | `freelist.go:11` | `cache` | `map[pgid]bool` | `freelist.go:14` | fast lookup of all free and pending page ids. |
| `batch` | `db.go:690` | `db` | `*DB` | `db.go:691` | — |
| `batch` | `db.go:690` | `timer` | `*time.Timer` | `db.go:692` | — |
| `batch` | `db.go:690` | `start` | `sync.Once` | `db.go:693` | — |
| `batch` | `db.go:690` | `calls` | `[]call` | `db.go:694` | — |
| `meta` | `db.go:970` | `magic` | `uint32` | `db.go:971` | — |
| `meta` | `db.go:970` | `version` | `uint32` | `db.go:972` | — |
| `meta` | `db.go:970` | `pageSize` | `uint32` | `db.go:973` | — |

| 类型 | 声明坐标 | 字段 | 类型 | 字段坐标 | 注释摘要 |
| --- | --- | --- | --- | --- | --- |
| `meta` | `db.go:970` | `flags` | `uint32` | `db.go:974` | — |
| `meta` | `db.go:970` | `root` | `bucket` | `db.go:975` | — |
| `meta` | `db.go:970` | `freelist` | `pgid` | `db.go:976` | — |
| `meta` | `db.go:970` | `pgid` | `pgid` | `db.go:977` | — |
| `meta` | `db.go:970` | `txid` | `txid` | `db.go:978` | — |
| `meta` | `db.go:970` | `checksum` | `uint64` | `db.go:979` | — |
| `Stats` | `db.go:930` | `FreePageN` | `int` | `db.go:932` | total number of free pages on the freelist |
| `Stats` | `db.go:930` | `PendingPageN` | `int` | `db.go:933` | total number of pending pages on the freelist |
| `Stats` | `db.go:930` | `FreeAlloc` | `int` | `db.go:934` | total bytes allocated in free pages |
| `Stats` | `db.go:930` | `FreelistInuse` | `int` | `db.go:935` | total bytes used by the freelist |
| `Stats` | `db.go:930` | `TxN` | `int` | `db.go:938` | total number of started read transactions |
| `Stats` | `db.go:930` | `OpenTxN` | `int` | `db.go:939` | number of currently open read transactions |
| `Stats` | `db.go:930` | `TxStats`（第3章） | `TxStats` | `db.go:941` | global, ongoing stats. |
| `Options` | `db.go:895` | `Timeout` | `time.Duration` | `db.go:899` | Timeout is the amount of time to wait to obtain a file lock. |
| `Options` | `db.go:895` | `NoGrowSync` | `bool` | `db.go:902` | Sets the DB.NoGrowSync flag before memory mapping the file. |
| `Options` | `db.go:895` | `ReadOnly` | `bool` | `db.go:906` | Open database in read-only mode. Uses flock(..., LOCK_SH \|LO |
| `Options` | `db.go:895` | `MmapFlags` | `int` | `db.go:909` | Sets the DB.MmapFlags flag before memory mapping the file. |
| `Options` | `db.go:895` | `InitialMmapSize` | `int` | `db.go:919` | InitialMmapSize is the initial mmap size of the database in |
| `Info` | `db.go:965` | `Data` | `uintptr` | `db.go:966` | — |
| `Info` | `db.go:965` | `PageSize` | `int` | `db.go:967` | — |
| `call` | `db.go:685` | `fn` | `func(*Tx) error` | `db.go:686` | — |
| `call` | `db.go:685` | `err` | `chan<- error` | `db.go:687` | — |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Open` | `db.go:150` | 条件分支：<br>条件 `options == nil`（db.go:154）；<br>条件 `options.ReadOnly`（db.go:166）；<br>条件 `err != nil`（db.go:174）；成立时调用 `db.close`（db.go:175）；<br>条件 `err != nil`（db.go:186）；成立时调用 `db.close`（db.go:187）；<br>条件 `err != nil`（db.go:195）；<br>条件 `info.Size() == 0`（db.go:197）；成立时调用 `info.Size`（db.go:197）、`db.init`（db.go:199）；<br>条件 `err != nil`（db.go:199）；<br>条件 `else`（db.go:202）；成立时调用 `db.file.ReadAt`(buf[:], 0)（db.go:205）、`db.pageInBuffer`(buf[:], 0)（db.go:206）、`m.validate`（db.go:207）、`os.Getpagesize`（db.go:215）；<br>条件 `err != nil`（db.go:230）；成立时调用 `db.close`（db.go:231）；<br>失败路径：<br>失败返回 `return nil, err`（db.go:176、db.go:188、db.go:196、db.go:200、db.go:232）；<br>恢复/清理：<br>当 `err != nil` 成立时，调用 `db.close`（db.go:175、db.go:187、db.go:231）；<br>源码顺序：<br>[状态写入] `db.NoGrowSync = options.NoGrowSync`（db.go:157） →<br>[状态写入] `db.MmapFlags = options.MmapFlags`（db.go:158） →<br>[状态写入] `db.MaxBatchSize = DefaultMaxBatchSize`（db.go:161） →<br>[状态写入] `db.MaxBatchDelay = DefaultMaxBatchDelay`（db.go:162） →<br>[状态写入] `db.AllocSize = DefaultAllocSize`（db.go:163） →<br>[状态写入] `db.readOnly = true`（db.go:168） →<br>[状态写入] `db.path = path`（db.go:172） →<br>[主干] `os.OpenFile`(db.path, flag\|os.O_CREATE, mode)（db.go:174） →<br>[状态写入] `db.ops.writeAt = db.file.WriteAt`（db.go:192） →<br>[主干] `db.file.Stat`（db.go:195） →<br>[状态写入] `db.pageSize = os.Getpagesize()`（db.go:215） →<br>[状态写入] `db.pagePool = sync.Pool{`（db.go:223） →<br>[持久化] `db.mmap`(options.InitialMmapSize)（db.go:230） →<br>[状态写入] `db.freelist = newFreelist()`（db.go:236） →<br>[实参求值] `db.page`(db.meta().freelist)（db.go:237） →<br>[实参求值] `db.meta`（db.go:237） →<br>[主干] `db.freelist.read`(db.page(db.meta().freelist))（db.go:237） |
| `write` | `freelist.go:191` | 条件分支：<br>条件 `lenids == 0`（freelist.go:200）；<br>条件 `lenids < 0xFFFF`（freelist.go:202）；成立时调用 `f.copyall`(((*[maxAllocSize]pgid)(unsafe.Pointer(&p.ptr)))[:])（freelist.go:204）；<br>条件 `else`（freelist.go:205）；成立时调用 `pgid`(lenids)（freelist.go:207）、`f.copyall`(((*[maxAllocSize]pgid)(unsafe.Pointer(&p.ptr)))[1:])（freelist.go:208）；<br>源码顺序：<br>[状态写入] `p.flags \|= freelistPageFlag`（freelist.go:195） →<br>[主干] `f.count`（freelist.go:199） →<br>[状态写入] `p.count = uint16(lenids)`（freelist.go:201） |
| `Stats.Sub` | `db.go:947` | 条件分支：<br>条件 `other == nil`（db.go:948）；<br>源码顺序：<br>[状态写入] `diff.FreePageN = s.FreePageN`（db.go:952） →<br>[状态写入] `diff.PendingPageN = s.PendingPageN`（db.go:953） →<br>[状态写入] `diff.FreeAlloc = s.FreeAlloc`（db.go:954） →<br>[状态写入] `diff.FreelistInuse = s.FreelistInuse`（db.go:955） →<br>[状态写入] `diff.TxN = s.TxN - other.TxN`（db.go:956） →<br>[主干] `s.TxStats.Sub`(&other.TxStats)（db.go:957） →<br>[状态写入] `diff.TxStats = s.TxStats.Sub(&other.TxStats)`（db.go:957） |
| `batch.run` | `db.go:704` | 条件分支：<br>条件 `b.db.batch == b`（db.go:709）；<br>条件 `err != nil`（db.go:719）；<br>条件 `failIdx >= 0`（db.go:727）；<br>循环：<br>`for len(b.calls) > 0`（db.go:715）；<br>`for i, c := range b.calls`（db.go:718）；<br>`for _, c := range b.calls`（db.go:739）；<br>失败路径：<br>失败返回 `return err`（db.go:721）；<br>源码顺序：<br>[主干] `b.db.batchMu.Lock`（db.go:705） →<br>[主干] `b.timer.Stop`（db.go:706） →<br>[状态写入] `b.db.batch = nil`（db.go:710） →<br>[清理] `b.db.batchMu.Unlock`（db.go:712） →<br>[状态写入] `b.calls = b.calls[len(b.calls)-1], b.calls[:len(b.calls)-1]`（db.go:732） |
| `freelist.rollback` | `freelist.go:147` | 循环：<br>`for _, id := range f.pending[txid]`（freelist.go:149）；<br>源码顺序：<br>[状态写入] `f.cache delete() delete(f.cache, id)`（freelist.go:150） →<br>[状态写入] `f.pending delete() delete(f.pending, txid)`（freelist.go:154） |
| `panicked.Error` | `db.go:755` | 条件分支：<br>条件 `ok`（db.go:756）；成立时调用 `err.Error`（db.go:757）；<br>失败路径：<br>失败返回 `func (p panicked) Error() string {`（db.go:755）；<br>失败返回 `return err.Error()`（db.go:757）；<br>失败返回 `return fmt.Sprintf("panic: %v", p.reason)`（db.go:759）；<br>源码顺序：<br>[主干] `fmt.Sprintf`("panic: %v", p.reason)（db.go:759） |
| `DB.allocate` | `db.go:827` | 条件分支：<br>条件 `count == 1`（db.go:830）；成立时调用 `db.pagePool.Get`（db.go:831）；<br>条件 `else`（db.go:832）；<br>条件 `p.id != 0`（db.go:839）；<br>条件 `minsz >= db.datasz`（db.go:846）；成立时调用 `db.mmap`(minsz)（db.go:847）；<br>条件 `err != nil`（db.go:847）；<br>失败路径：<br>失败返回 `return nil, fmt.Errorf("mmap allocate error: %s", err)`（db.go:848）；<br>源码顺序：<br>[状态写入] `p.overflow = uint32(count - 1)`（db.go:836） →<br>[主干] `db.freelist.allocate`(count)（db.go:839） →<br>[状态写入] `p.id = db.freelist.allocate(count); p.id != 0 {`（db.go:839） →<br>[状态写入] `db.rwtx.meta.pgid += pgid(count)`（db.go:853） |
| `meta.copy` | `db.go:995` | 源码顺序：<br>[状态写入] `*dest = *m`（db.go:996） |
| `freelist.free` | `freelist.go:111` | 条件分支：<br>条件 `p.id <= 1`（freelist.go:112）；成立时调用 `fmt.Sprintf`("cannot free page 0 or 1: %d", p.id)（freelist.go:113）；<br>条件 `f.cache[id]`（freelist.go:120）；成立时调用 `fmt.Sprintf`("page %d already freed", id)（freelist.go:121）；<br>循环：<br>`for id := p.id; id <= p.id+pgid(p.overflow); id++`（freelist.go:118）；<br>失败路径：<br>失败返回 `panic(fmt.Sprintf("cannot free page 0 or 1: %d", p.id))`（freelist.go:113）；<br>失败返回 `panic(fmt.Sprintf("page %d already freed", id))`（freelist.go:121）；<br>源码顺序：<br>[状态写入] `f.cache[id] = true`（freelist.go:126） →<br>[状态写入] `f.pending[txid] = ids`（freelist.go:128） |
| `freelist.allocate` | `freelist.go:67` | 条件分支：<br>条件 `len(f.ids) == 0`（freelist.go:68）；<br>条件 `id <= 1`（freelist.go:74）；成立时调用 `fmt.Sprintf`("invalid page allocation: %d", id)（freelist.go:75）；<br>条件 `previd == 0 \|\| id-previd != 1`（freelist.go:79）；<br>条件 `(id-initial)+1 == pgid(n)`（freelist.go:84）；成立时调用 `pgid`(n)（freelist.go:84）；<br>条件 `(i + 1) == n`（freelist.go:89）；<br>条件 `else`（freelist.go:91）；<br>循环：<br>`for i, id := range f.ids`（freelist.go:73）；<br>`for i := pgid(0); i < pgid(n); i++`（freelist.go:97）；<br>失败路径：<br>失败返回 `panic(fmt.Sprintf("invalid page allocation: %d", id))`（freelist.go:75）；<br>源码顺序：<br>[状态写入] `f.ids = f.ids[i+1:]`（freelist.go:90） →<br>[状态写入] `f.cache delete() delete(f.cache, initial+i)`（freelist.go:98） |
| `freelist.reload` | `freelist.go:215` | 条件分支：<br>条件 `!pcache[id]`（freelist.go:230）；<br>循环：<br>`for _, pendingIDs := range f.pending`（freelist.go:220）；<br>`for _, pendingID := range pendingIDs`（freelist.go:221）；<br>`for _, id := range f.ids`（freelist.go:229）；<br>源码顺序：<br>[主干] `f.read`(p)（freelist.go:216） →<br>[状态写入] `pcache[pendingID] = true`（freelist.go:222） →<br>[状态写入] `f.ids = a`（freelist.go:234） →<br>[主干] `f.reindex`（freelist.go:238） |
| `freelist.read` | `freelist.go:163` | 条件分支：<br>条件 `count == 0xFFFF`（freelist.go:167）；<br>条件 `count == 0`（freelist.go:173）；<br>条件 `else`（freelist.go:175）；成立时调用 `sort.Sort`(pgids(f.ids))（freelist.go:181）、`pgids`(f.ids)（freelist.go:181）；<br>源码顺序：<br>[状态写入] `f.ids = nil`（freelist.go:174） →<br>[主干] `f.reindex`（freelist.go:185） |
| `DB.mmap` | `db.go:245` | 条件分支：<br>条件 `err != nil`（db.go:250）；<br>条件 `int(info.Size()) < db.pageSize*2`（db.go:252）；成立时调用 `info.Size`（db.go:252）；<br>条件 `size < minsz`（db.go:258）；<br>条件 `err != nil`（db.go:262）；<br>条件 `db.rwtx != nil`（db.go:267）；成立时调用 `db.rwtx.root.dereference`（db.go:268）；<br>条件 `err != nil`（db.go:272）；<br>条件 `err != nil`（db.go:277）；<br>条件 `err0 != nil && err1 != nil`（db.go:290）；<br>失败路径：<br>失败返回 `return fmt.Errorf("mmap stat error: %s", err)`（db.go:251）；<br>失败返回 `return fmt.Errorf("file size too small")`（db.go:253）；<br>失败返回 `return err`（db.go:263、db.go:273、db.go:278）；<br>失败返回 `return err0`（db.go:291）；<br>源码顺序：<br>[主干] `db.mmaplock.Lock`（db.go:246） →<br>[主干] `db.file.Stat`（db.go:249） →<br>[实参求值] `info.Size`（db.go:257） →<br>[持久化] `db.mmapSize`(size)（db.go:261） →<br>[主干] `db.munmap`（db.go:272） →<br>[主干] `db.page`(0)（db.go:282） →<br>[状态写入] `db.meta0 = db.page(0).meta()`（db.go:282） →<br>[状态写入] `db.meta1 = db.page(1).meta()`（db.go:283） →<br>[校验] `db.meta0.validate`（db.go:288） →<br>[校验] `db.meta1.validate`（db.go:289） |
| `DB.Update` | `db.go:581` | 条件分支：<br>条件 `err != nil`（db.go:583）；<br>条件 `err != nil`（db.go:600）；成立时调用 `t.Rollback`（db.go:601）；<br>嵌套块内调用 `t.rollback`（db.go:590）；<br>失败路径：<br>失败返回 `return err`（db.go:584、db.go:602）；<br>恢复/清理：<br>分支内调用 `t.rollback`（db.go:590）；<br>当 `err != nil` 成立时，调用 `t.Rollback`（db.go:601）；<br>源码顺序：<br>[主干] `db.Begin`(true)（db.go:582） →<br>[状态写入] `t.managed = true`（db.go:595） →<br>[持久化] `t.Commit`（db.go:605） |
| `freelist.count` | `freelist.go:36` | 源码顺序：<br>[主干] `f.free_count`（freelist.go:37） →<br>[主干] `f.pending_count`（freelist.go:37） |
| `freelist.reindex` | `freelist.go:242` | 循环：<br>`for _, id := range f.ids`（freelist.go:244）；<br>`for _, pendingIDs := range f.pending`（freelist.go:247）；<br>`for _, pendingID := range pendingIDs`（freelist.go:248）；<br>源码顺序：<br>[状态写入] `f.cache = make(map[pgid]bool, len(f.ids))`（freelist.go:243） →<br>[状态写入] `f.cache[id] = true`（freelist.go:245） →<br>[状态写入] `f.cache[pendingID] = true`（freelist.go:249） |
| `freelist.copyall` | `freelist.go:56` | 循环：<br>`for _, list := range f.pending`（freelist.go:58）；<br>源码顺序：<br>[实参求值] `f.pending_count`（freelist.go:57） →<br>[主干] `sort.Sort`(m)（freelist.go:61） |
| `DB.meta` | `db.go:803` | 条件分支：<br>条件 `db.meta1.txid > db.meta0.txid`（db.go:809）；<br>条件 `err == nil`（db.go:815）；<br>条件 `err == nil`（db.go:817）；<br>失败路径：<br>失败返回 `panic("bolt.DB.meta(): invalid meta pages")`（db.go:823）；<br>源码顺序：<br>[校验] `metaA.validate`（db.go:815） →<br>[校验] `metaB.validate`（db.go:817） →<br>[实参求值] `bolt.DB.meta`（db.go:823） |
| `DB.close` | `db.go:404` | 条件分支：<br>条件 `!db.opened`（db.go:405）；<br>条件 `err != nil`（db.go:417）；<br>条件 `db.file != nil`（db.go:422）；成立时调用 `funlock`(db)（db.go:426）、`log.Printf`("bolt.Close(): funlock error…", err)（db.go:427）、`bolt.Close`（db.go:427）、`db.file.Close`（db.go:432）；<br>条件 `err != nil`（db.go:432）；<br>失败路径：<br>失败返回 `return err`（db.go:418）；<br>失败返回 `return fmt.Errorf("db file close: %s", err)`（db.go:433）；<br>恢复/清理：<br>当 `db.file != nil` 成立时，调用 `bolt.Close`（db.go:427）；<br>当 `db.file != nil` 成立时，调用 `db.file.Close`（db.go:432）；<br>源码顺序：<br>[状态写入] `db.opened = false`（db.go:409） →<br>[状态写入] `db.freelist = nil`（db.go:411） →<br>[状态写入] `db.ops.writeAt = nil`（db.go:414） →<br>[主干] `db.munmap`（db.go:417） →<br>[状态写入] `db.file = nil`（db.go:435） →<br>[状态写入] `db.path = ""`（db.go:438） |
| `DB.init` | `db.go:343` | 条件分支：<br>条件 `err != nil`（db.go:379）；<br>条件 `err != nil`（db.go:382）；<br>循环：<br>`for i := 0; i < 2; i++`（db.go:349）；<br>失败路径：<br>失败返回 `return err`（db.go:380、db.go:383）；<br>源码顺序：<br>[主干] `os.Getpagesize`（db.go:345） →<br>[状态写入] `db.pageSize = os.Getpagesize()`（db.go:345） →<br>[状态写入] `p.id = pgid(i)`（db.go:351） →<br>[状态写入] `p.flags = metaPageFlag`（db.go:352） →<br>[状态写入] `m.magic = magic`（db.go:356） →<br>[状态写入] `m.version = version`（db.go:357） →<br>[状态写入] `m.pageSize = uint32(db.pageSize)`（db.go:358） →<br>[状态写入] `m.freelist = 2`（db.go:359） →<br>[状态写入] `m.root = bucket{root: 3}`（db.go:360） →<br>[状态写入] `m.pgid = 4`（db.go:361） →<br>[状态写入] `m.txid = txid(i)`（db.go:362） →<br>[状态写入] `m.checksum = m.sum64()`（db.go:363） →<br>[主干] `db.pageInBuffer`(buf[:], pgid(2))（db.go:367） →<br>[状态写入] `p.count = 0`（db.go:370） →<br>[持久化] `db.ops.writeAt`(buf, 0)（db.go:379） |
| `meta.validate` | `db.go:983` | 条件分支：<br>条件 `m.magic != magic`（db.go:984）；<br>条件 `m.version != version`（db.go:986）；<br>条件 `m.checksum != 0 && m.checksum != m.sum64()`（db.go:988）；成立时调用 `m.sum64`（db.go:988）；<br>失败路径：<br>失败返回 `return ErrInvalid`（db.go:985）；<br>失败返回 `return ErrVersionMismatch`（db.go:987）；<br>失败返回 `return ErrChecksum`（db.go:989）； |
| `DB.mmapSize` | `db.go:308` | 条件分支：<br>条件 `size <= 1<<i`（db.go:311）；<br>条件 `size > maxMapSize`（db.go:317）；<br>条件 `remainder > 0`（db.go:323）；<br>条件 `(sz % pageSize) != 0`（db.go:330）；<br>条件 `sz > maxMapSize`（db.go:335）；<br>循环：<br>`for i := uint(15); i <= 30; i++`（db.go:310）；<br>失败路径：<br>失败返回 `return 0, fmt.Errorf("mmap too large")`（db.go:318）； |
| `DB.Begin` | `db.go:459` | 条件分支：<br>条件 `writable`（db.go:460）；成立时调用 `db.beginRWTx`（db.go:461）；<br>源码顺序：<br>[主干] `db.beginTx`（db.go:463） |
| `freelist.pending_count` | `freelist.go:46` | 循环：<br>`for _, list := range f.pending`（freelist.go:48）； |
| `DB.munmap` | `db.go:298` | 条件分支：<br>条件 `err != nil`（db.go:299）；成立时调用 `err.Error`（db.go:300）；<br>失败路径：<br>失败返回 `return fmt.Errorf("unmap error: " + err.Error())`（db.go:300）； |
| `meta.sum64` | `db.go:1018` | 源码顺序：<br>[主干] `fnv.New64a`（db.go:1019） →<br>[实参求值] `unsafe.Offsetof`(meta{}.checksum)（db.go:1020） →<br>[持久化] `h.Write`((*[unsafe.Offsetof(meta{}.checksum)]byte)(unsafe.Pointer(m))[:])（db.go:1020） →<br>[校验] `h.Sum64`（db.go:1021） |
| `DB.beginTx` | `db.go:466` | 条件分支：<br>条件 `!db.opened`（db.go:478）；成立时调用 `db.mmaplock.RUnlock`（db.go:479）、`db.metalock.Unlock`（db.go:480）；<br>失败路径：<br>失败返回 `return nil, ErrDatabaseNotOpen`（db.go:481）；<br>恢复/清理：<br>当 `!db.opened` 成立时，调用 `db.mmaplock.RUnlock`（db.go:479）；<br>当 `!db.opened` 成立时，调用 `db.metalock.Unlock`（db.go:480）；<br>源码顺序：<br>[主干] `db.metalock.Lock`（db.go:470） →<br>[主干] `db.mmaplock.RLock`（db.go:475） →<br>[主干] `t.init`(db)（db.go:486） →<br>[状态写入] `db.txs = append(db.txs, t)`（db.go:489） →<br>[清理] `db.metalock.Unlock`（db.go:493） →<br>[主干] `db.statlock.Lock`（db.go:496） →<br>[状态写入] `db.stats.TxN ++`（db.go:497） →<br>[状态写入] `db.stats.OpenTxN = n`（db.go:498） →<br>[清理] `db.statlock.Unlock`（db.go:499） |
| `DB.beginRWTx` | `db.go:504` | 条件分支：<br>条件 `db.readOnly`（db.go:506）；<br>条件 `!db.opened`（db.go:520）；成立时调用 `db.rwlock.Unlock`（db.go:521）；<br>条件 `t.meta.txid < minid`（db.go:533）；<br>条件 `minid > 0`（db.go:537）；成立时调用 `db.freelist.release`(minid - 1)（db.go:538）；<br>循环：<br>`for _, t := range db.txs`（db.go:532）；<br>失败路径：<br>失败返回 `return nil, ErrDatabaseReadOnly`（db.go:507）；<br>失败返回 `return nil, ErrDatabaseNotOpen`（db.go:522）；<br>恢复/清理：<br>当 `minid > 0` 成立时，调用 `db.freelist.release`(minid - 1)（db.go:538）；<br>当 `!db.opened` 成立时，调用 `db.rwlock.Unlock`（db.go:521）；<br>源码顺序：<br>[主干] `db.rwlock.Lock`（db.go:512） →<br>[主干] `db.metalock.Lock`（db.go:516） →<br>[主干] `t.init`(db)（db.go:527） →<br>[状态写入] `db.rwtx = t`（db.go:528） |

### 1.5.3 源码摘录

**`db.go:895-920`**

```go
// db.go:895-920
type Options struct {
	// Timeout is the amount of time to wait to obtain a file lock.
	// When set to zero it will wait indefinitely. This option is only
	// available on Darwin and Linux.
	Timeout time.Duration

	// Sets the DB.NoGrowSync flag before memory mapping the file.
	NoGrowSync bool

	// Open database in read-only mode. Uses flock(..., LOCK_SH |LOCK_NB) to
	// grab a shared lock (UNIX).
	ReadOnly bool

	// Sets the DB.MmapFlags flag before memory mapping the file.
	MmapFlags int

	// InitialMmapSize is the initial mmap size of the database
	// in bytes. Read transactions won't block write transaction
	// if the InitialMmapSize is large enough to hold database mmap
	// size. (See DB.Begin for more information)
	//
	// If <=0, the initial map size is 0.
	// If initialMmapSize is smaller than the previous database size,
	// it takes no effect.
	InitialMmapSize int
}
```

**`db.go:751-753`**

```go
// db.go:751-753
type panicked struct {
	reason interface{}
}
```

**`db.go:965-968`**

```go
// db.go:965-968
type Info struct {
	Data     uintptr
	PageSize int
}
```

## 1.6 模块版图

第1章覆盖 1 个包（bolt）中的 15 个核心单元、1,038 行实现；所在包规模是 `bolt`（4,541 行）。（所选单元所在 2 个文件共 1,289 行；所选单元的实现行合计 1,038，不含注释与空行，逐单元行数见类型表。）

从职责边界看，`bolt` 是本章的阅读主轴，属基础层：它包含 23 个生产文件、4,541 行实现。核心单元集中在 `DB`、`freelist`、`Open`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；
第1章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 1.7 核心类型

下表按行数列出本章选入的 5 个类型，规模按所选单元计（第1章）。

### 1.7.1 `bolt`

`bolt` 的类型与函数混合以 `DB`、`freelist` 为先导；下表按行数列出核心类型，行数与公开方法数用于安排阅读顺序。

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `DB` | 570 | 12 | DB represents a collection of buckets persisted to a file on disk. |
| `freelist` | 201 | 0 | freelist represents a list of all pages that are available for allocation. |
| `batch` | 50 | 0 | 源码未附注释，按声明为类型，50 行、0 个公开入口 |
| `meta` | 45 | 0 | 源码未附注释，按声明为类型，45 行、0 个公开入口 |
| `Stats` | 29 | 1 | Stats represents statistics about the database. |
<!-- /generated -->

<!-- generated:functions-1 -->

| 函数 | 行数 | 公开入口 | 职责 |
| --- | --- | --- | --- |
| `Open` | 92 | 1 | Open creates and opens a database at the given path. |
<!-- /generated -->

本章 `bolt` 共记录 15 个单元（类型 9、函数 1、常量 5）；表内列出前 6 个，其余 9 个为 `Options`、`panicked`、`Info`、`call`、`DefaultOptions`、
`IgnoreNoSync`、`DefaultAllocSize`、`DefaultMaxBatchDelay`、`DefaultMaxBatchSize`。

## 1.8 关键 API 与源码坐标

<!-- generated:api -->

本章范围内共 14 个公开入口，分布在 3 个类型或函数中（全章 15 个单元，其中 12 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §1.8.3。

- `DB.Batch()` — `db.go:660`
- `DB.Begin()` — `db.go:459`
- `DB.Close()` — `db.go:391`
- `DB.GoString()` — `db.go:138`
- `DB.Info()` — `db.go:787`
- `DB.IsReadOnly()` — `db.go:890`
<!-- /generated -->

### 1.8.1 公开单元分类

<!-- generated:type-list -->

下表按核心单元种类分开计数（类型 / 函数 / 常量，含包内未导出类型）；公开入口数列与 §1.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 9 | 1 | 5 | 14 |
<!-- /generated -->

### 1.8.2 逐类导读

第1章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。

开始逐类阅读前，先看第1章的包级依赖方向。`bolt` 记录项目内依赖 0 个，被 `cmd/bolt` 依赖 1 处。同包相邻类型可顺带对照。

- **`DB`**（类型，`bolt`）。规模：570 行、12 个公开方法，占包实现 13%，本章规模第 1。
- **`freelist`**（类型，`bolt`）。规模：201 行、0 个公开方法，占包实现 4%，本章规模第 2。
- **`Open`**（函数，`bolt`）。规模：92 行、1 个公开入口，占包实现 2%，本章规模第 3。
- **`batch`**（类型，`bolt`）。规模：50 行、0 个公开方法，占包实现 1%，本章规模第 4。
- **`meta`**（类型，`bolt`）。规模：45 行、0 个公开方法，占包实现 1%，本章规模第 5。
- **`Stats`**（类型，`bolt`）。规模：29 行、1 个公开方法，占包实现 1%，本章规模第 6。
- **`Options`**（类型，`bolt`）。规模：26 行、0 个公开方法，占包实现 1%，本章规模第 7。
- **`panicked`**（类型，`bolt`）。规模：9 行、1 个公开方法，占包实现 0%，本章规模第 8。

### 1.8.3 源码坐标明细

<!-- generated:coords -->

本章范围内共 14 个公开入口，下表全部列出 14 项入口与源码坐标。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `DB.Batch()` | `db.go:660` | Batch calls fn as part of a batch |
| `DB.Begin()` | `db.go:459` | Begin starts a new transaction |
| `DB.Close()` | `db.go:391` | Close releases all database resources |
| `DB.GoString()` | `db.go:138` | GoString returns the Go string representation of the database |
| `DB.Info()` | `db.go:787` | This is for internal access to the raw data bytes from the C cursor, use carefully,… |
| `DB.IsReadOnly()` | `db.go:890` | 公开入口（源码未附职责注释） |
| `DB.Path()` | `db.go:133` | Path returns the path to currently open database file |
| `DB.Stats()` | `db.go:779` | Stats retrieves ongoing performance stats for the database |
| `DB.String()` | `db.go:143` | String returns the string representation of the database |
| `DB.Sync()` | `db.go:775` | Sync executes fdatasync() against the database file handle |
| `DB.Update()` | `db.go:581` | Update executes a function within the context of a read-write managed transaction |
| `DB.View()` | `db.go:612` | View executes a function within the context of a managed read-only transaction |
| `Open()` | `db.go:150` | Open creates and opens a database at the given path |
| `Stats.Sub()` | `db.go:947` | Sub calculates and returns the difference between two sets of database stats |
<!-- /generated -->

#### 1.8.3.1 实质单元索引

<!-- generated:units -->

第1章公开的实质单元共 5 个，逐项列出名称与源码坐标。

```text
<!-- 围栏 ch-1:Open-0a26c271 -->
`DB`（`bolt`，type） — `db.go:45`
`Open`（`bolt`，function） — `db.go:150`
`Stats`（`bolt`，type） — `db.go:930`
`Options`（`bolt`，type） — `db.go:895`
`Info`（`bolt`，type） — `db.go:965`
```
<!-- /generated -->

### 1.8.4 失败路径

<!-- generated:failure -->

本章源码切片来自 `bolt` 1 个包共 10 条失败入口（panic 7 条、error 3 条）。失败入口只统计适配器记录的显式终止点（panic / 断言 / throw 等）；可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `panic` | panic | bolt.DB.meta(): invalid meta pages | `db.go:823` |
| `error` | error | ErrInvalid | `db.go:985` |
| `error` | error | ErrVersionMismatch | `db.go:987` |
| `error` | error | ErrChecksum | `db.go:989` |
| `panic` | panic | root bucket pgid (%d) above high water mark (%d) | `db.go:1002` |
| `panic` | panic | freelist pgid (%d) above high water mark (%d) | `db.go:1004` |
| `panic` | panic | assertion failed: | `db.go:1027` |
| `panic` | panic | invalid page allocation: %d | `freelist.go:75` |
| `panic` | panic | cannot free page 0 or 1: %d | `freelist.go:113` |
| `panic` | panic | page %d already freed | `freelist.go:121` |
<!-- /generated -->

### 1.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 57 条调用路径（其中可解析 57 条）：按入口→落点去重并剔除异常工厂与纯工具类终点后保留 47 条（剔除 10 条，含重复组合与静态解析中断）；下表按跳数降序列出 20 条，另有 27 条未列。
第1章按跳数降序下表最多列出 20 行，其余 27 条不在表内。每一跳都在源码里，断链处标为静态解析中断，不猜目标。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `Batch` · `db.go:660` | `DB.meta` · `db.go:803` | 5 | `db.go:803` | `DB.Update`（`db.go:680`） → `DB.Begin`（`db.go:582`） → `DB.beginRWTx`（`db.go:461`） |
| `run` · `db.go:704` | `DB.meta` · `db.go:803` | 5 | `db.go:803` | `DB.Update`（`db.go:717`） → `DB.Begin`（`db.go:582`） → `DB.beginRWTx`（`db.go:461`） |
| `Update` · `db.go:581` | `DB.meta` · `db.go:803` | 4 | `db.go:803` | `DB.Begin`（`db.go:582`） → `DB.beginRWTx`（`db.go:461`） → `Tx.init`（`db.go:527`） |
| `View` · `db.go:612` | `DB.meta` · `db.go:803` | 4 | `db.go:803` | `DB.Begin`（`db.go:613`） → `DB.beginRWTx`（`db.go:461`） → `Tx.init`（`db.go:527`） |
| `Begin` · `db.go:459` | `DB.meta` · `db.go:803` | 3 | `db.go:803` | `DB.beginRWTx`（`db.go:461`） → `Tx.init`（`db.go:527`） |
| `Close` · `db.go:391` | `DB.munmap` · `db.go:298` | 2 | `db.go:298` | `DB.close`（`db.go:401`） |
| `Open` · `db.go:150` | `DB.munmap` · `db.go:298` | 2 | `db.go:298` | `DB.close`（`db.go:175`） |
| `Open` · `db.go:150` | `DB.mmapSize` · `db.go:308` | 2 | `db.go:308` | `DB.mmap`（`db.go:230`） |
| `Open` · `db.go:150` | `freelist.reindex` · `freelist.go:242` | 2 | `freelist.go:242` | `freelist.read`（`db.go:237`） |
| `allocate` · `db.go:827` | `DB.mmapSize` · `db.go:308` | 2 | `db.go:308` | `DB.mmap`（`db.go:847`） |
| `beginRWTx` · `db.go:504` | `DB.meta` · `db.go:803` | 2 | `db.go:803` | `Tx.init`（`db.go:527`） |
| `beginTx` · `db.go:466` | `DB.meta` · `db.go:803` | 2 | `db.go:803` | `Tx.init`（`db.go:486`） |
| `mmap` · `db.go:245` | `node.root` · `node.go:24` | 2 | `node.go:24` | `Bucket.dereference`（`db.go:268`） |
| `mmap` · `db.go:245` | `meta.sum64` · `db.go:1018` | 2 | `db.go:1018` | `meta.validate`（`db.go:288`） |
| `size` · `freelist.go:26` | `freelist.free_count` · `freelist.go:41` | 2 | `freelist.go:41` | `freelist.count`（`freelist.go:27`） |
| `write` · `freelist.go:191` | `freelist.free_count` · `freelist.go:41` | 2 | `freelist.go:41` | `freelist.count`（`freelist.go:199`） |
| `write` · `freelist.go:191` | `freelist.pending_count` · `freelist.go:46` | 2 | `freelist.go:46` | `freelist.copyall`（`freelist.go:204`） |
| `Open` · `db.go:150` | `DB.pageInBuffer` · `db.go:798` | 1 | `db.go:798` | — |
| `Batch` · `db.go:660` | `batch.trigger` · `db.go:698` | 1 | `db.go:698` | — |
| `Open` · `db.go:150` | `flock` · `bolt_unix.go:14` | 1 | `bolt_unix.go:14` | — |
<!-- /generated -->

### 1.8.6 不变量

<!-- generated:invariants -->

本章源码切片来自 `bolt` 1 个包共 8 条不变量（注释 8 条）。注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`db.go:29` 是命中的一例）：
第1章下表只列检测到的条目，并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `do not have a unified buffer cache (UBC) and writes must be synchronized using the msync(2) syscall.` | `db.go:29` |
| 注释 | `This should always be true since we're incrementing in MBs.` | `db.go:328` |
| 注释 | `All transactions must be closed before closing the database.` | `db.go:390` |
| 注释 | `IMPORTANT: You must close read-only transactions after you are finished or else the database will not reclaim old pages.` | `db.go:457` |
| 注释 | `When the mmap is remapped it will obtain a write lock so all transactions must finish before it can be remapped.` | `db.go:473` |
| 注释 | `This means that Batch function side effects must be idempotent and take permanent effect only after a successful return` | `db.go:652` |
| 注释 | `It should never be seen by callers.` | `db.go:747` |
| 注释 | `This should never be reached, because both meta1 and meta0 were validated on mmap() and we do fsync() on every write.` | `db.go:821` |
<!-- /generated -->

## 1.9 阅读路径

本章先读 `bolt` 的 2 个源码文件（所在包共 23 个生产文件），再看机制叙事里的主调用链。最后按项目内依赖与调用坐标下钻。

1. 先读 `bolt` 的包入口说明与 `freelist`，建立第1章的职责边界。2. 再读 `freelist` 的内部实现，确认字段职责、参数约束与项目内/外部依赖边界。
  3. 最后按 §1.7 的类型表与后续章节补读 `bolt` 的其余实现，关注容量与失败路径。

第1章跨章衔接详见第2章《bolt｜Bucket、BucketStats：基础支撑》。

## 1.10 依赖方向

<!-- generated:deps -->

下表把第1章所在包的项目内包依赖与标准库/第三方导入分开列出：项目内依赖参与反向依赖与改动传播判断。外部导入只说明运行依赖；括号内数字为 import 出现次数。

| 包 | 项目内依赖（前 4） | 外部依赖（前 4，标准库/第三方） |
| --- | --- | --- |
| `bolt` | — | `unsafe`, `fmt`, `os`, `sort` |
<!-- /generated -->

## 1.11 全书架构总览

全书共 2 个包、24 个文件、6,281 行实现；下表按重要性列出各包职责与分层角色。

<!-- generated:overview-packages -->

**模块责任表**

| 包 | 分层 | 文件 | 行数 | 项目内依赖 | 外部依赖 | 职责 |
| --- | --- | --- | --- | --- | --- | --- |
| `bolt` | 基础层 | 23 | 4,541 | 0 | 16 | Package bolt implements a low-level key/value store in pure Go. |
| `cmd/bolt` | 入口层 | 1 | 1,740 | 1 | 17 | — |
<!-- /generated -->

<!-- generated:overview-architecture-map -->

如图 1-4 所示，全书的 2 个源码包按入口、核心与基础分层，箭头标注包依赖方向。

**图 1-4: 展示模块分层与包依赖关系**

```text
<!-- 围栏 ch-1:1-4 -->
模块分层（依赖方向：入口 → 核心 → 基础）：
入口层（1）
┌───────────────────┐
│ cmd/bolt          │
│ 1 文件 · 1,740 行 │
└───────────────────┘
基础层（1）
┌────────────────────┐
│ bolt               │
│ 23 文件 · 4,541 行 │
└────────────────────┘

项目内包依赖（箭头指向被依赖方，数字为引用次数）：
  cmd/bolt ──1──▶ bolt
外部依赖（标准库/第三方，按引用次数列出）：
  bolt ──11──▶ unsafe
  bolt ──10──▶ fmt
  bolt ──6──▶ os
  bolt ──5──▶ sort
  bolt ──5──▶ syscall
  bolt ──5──▶ time
  bolt ──3──▶ bytes
  bolt ──2──▶ errors
  bolt ──2──▶ strings
  bolt ──1──▶ golang.org/x/sys/unix
  bolt ──1──▶ hash/fnv
  bolt ──1──▶ io
  bolt ──1──▶ log
  bolt ──1──▶ runtime
  bolt ──1──▶ runtime/debug
  bolt ──1──▶ sync
  cmd/bolt ──1──▶ bytes
  cmd/bolt ──1──▶ encoding/binary
  cmd/bolt ──1──▶ errors
  cmd/bolt ──1──▶ flag
  cmd/bolt ──1──▶ fmt
  cmd/bolt ──1──▶ io
  cmd/bolt ──1──▶ io/ioutil
  cmd/bolt ──1──▶ math/rand
  cmd/bolt ──1──▶ os
  cmd/bolt ──1──▶ runtime
  cmd/bolt ──1──▶ runtime/pprof
  cmd/bolt ──1──▶ strconv
  cmd/bolt ──1──▶ strings
  cmd/bolt ──1──▶ time
  cmd/bolt ──1──▶ unicode
  cmd/bolt ──1──▶ unicode/utf8
  cmd/bolt ──1──▶ unsafe

读图：方块为源码包（文件数、行数），自上而下按入口、核心、基础与模块分层，箭头为项目内包依赖方向，
数字是引用次数；外部依赖单列。
数据源：源码清单（packages / depends_on / paths）
<!-- 示意：模块分层与包依赖关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:overview-data-model -->

如图 1-5 所示，全书 6 个核心类型按调用协作关系排列，标注规模与公开入口数。

**图 1-5: 展示核心类型与调用协作关系**

```text
<!-- 围栏 ch-1:1-5 -->
核心类型与调用协作（前 6 个单元）：
┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐
│ DB                   │  │ Bucket               │  │ Tx                   │
│ 570 行 · 12 公开入口 │  │ 593 行 · 16 公开入口 │  │ 517 行 · 19 公开入口 │
└──────────────────────┘  └──────────────────────┘  └──────────────────────┘
┌─────────────────────┐  ┌─────────────────────┐  ┌────────────────────┐
│ Cursor              │  │ PageCommand         │  │ Main               │
│ 314 行 · 7 公开入口 │  │ 212 行 · 7 公开入口 │  │ 58 行 · 2 公开入口 │
└─────────────────────┘  └─────────────────────┘  └────────────────────┘

类型协作（箭头指向被调用方，数字为调用路径条数）：
  Cursor ──16──▶ DB
  Tx ──13──▶ DB
  Tx ──12──▶ Bucket
  Bucket ──7──▶ DB
  Cursor ──1──▶ Bucket
  Main ──1──▶ PageCommand

读图：方块为核心类型（行数与公开入口数），箭头为调用协作方向，数字为调用路径条数；
按重要性取前若干实质单元。
数据源：源码清单（packages / depends_on / paths）
<!-- 示意：核心类型与调用协作（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:overview-call-flow -->

如图 1-6 所示，全书 4 条代表性生产调用路径按起止顺序列出。箭头标注跳数与源码坐标。

**图 1-6: 展示关键入口的调用路径**

```text
<!-- 围栏 ch-1:1-6 -->
关键入口的调用路径（入口 → 落点）：
┌────────────────────────────────────────────┐        ┌────────────────────────────────────────────┐
│ Batch                                      │        │ DB.meta                                    │
│ db.go:660                                  │──5跳▶  │ db.go:803                                  │
└────────────────────────────────────────────┘        └────────────────────────────────────────────┘

┌────────────────────────────────────────────┐        ┌────────────────────────────────────────────┐
│ First                                      │        │ DB.page                                    │
│ cursor.go:31                               │──5跳▶  │ db.go:792                                  │
└────────────────────────────────────────────┘        └────────────────────────────────────────────┘

┌────────────────────────────────────────────┐        ┌────────────────────────────────────────────┐
│ Next                                       │        │ DB.page                                    │
│ cursor.go:73                               │──5跳▶  │ db.go:792                                  │
└────────────────────────────────────────────┘        └────────────────────────────────────────────┘

┌────────────────────────────────────────────┐        ┌────────────────────────────────────────────┐
│ Seek                                       │        │ DB.page                                    │
│ cursor.go:117                              │──5跳▶  │ db.go:792                                  │
└────────────────────────────────────────────┘        └────────────────────────────────────────────┘

读图：每条路径从入口（左）指向落点（右），箭头标注调用跳数，框内第二行为源码坐标；
只取生产代码中的代表性路径。
数据源：源码清单（packages / depends_on / paths）
<!-- 示意：关键入口的调用路径（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:overview-highlights -->

**架构要点**

- **核心包**：`bolt`（基础层，23 文件、4,541 行）
- **核心包**：`cmd/bolt`（入口层，1 文件、1,740 行）
- **核心类型**：`DB`（`db.go:45`，570 行、12 个公开入口）
- **核心类型**：`Bucket`（`bucket.go:36`，第2章，593 行、16 个公开入口）
- **核心类型**：`Tx`（`tx.go:24`，第3章，517 行、19 个公开入口）
- **调用主线**：`Batch`（`db.go:660`）→ `batch.trigger`（`db.go:698`，1 跳）
- **调用主线**：`Bucket`（`bucket.go:103`，第2章）→ `Bucket.Cursor`（`bucket.go:89`，第2章，1 跳）
- **调用主线**：`Commit`（`tx.go:144`）→ `Bucket.rebalance`（`bucket.go:633`，第2章，1 跳）
- **不变量主题**：共 16 条（comment 16 条）；例 `bucket.go:48`
- **失败入口主题**：共 96 条（error 56 条、assert 20 条、panic 20 条）；例 `bolt_unix.go:22`
<!-- /generated -->

## 1.12 常见误区

- **误区**（第1章）：将 `bolt` 的 0 个项目内依赖理解成 `freelist` 没有外部边界。
**为什么**：第1章清单仍记录 16 个标准库/第三方导入（首项 `unsafe`）；入口仍通过 import 与运行库耦合。

- **误区**（第1章）：将第1章记录的 10 个失败入口当成 `bolt` 的全部失败面。
**为什么**：`db.go:823` 的 panic 触发条件是「bolt.DB.meta(): invalid meta pages」；其余入口是否失败要沿 §1.8 的调用表核对。

## 1.13 术语对照

第1章出现的专业术语与书末术语表的对应关系：

- **batch**（第1章）：第1章涉及的类型 `batch`。定义于 `db.go:690`，实现行 50 行（不含注释与空行）；源码未附注释，按声明为类型，50 行、0 个公开入口（[术语表](back/glossary.md)）。
- **bolt**（第1章）：第 1、2、3、4、5 章主责源码包，包含 23 个生产文件、4,541 行实现。清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **DB**（第1章）：第1章涉及的类型 `DB`。定义于 `db.go:45`，实现行 570 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **freelist**（第1章）：第1章涉及的类型 `freelist`。定义于 `freelist.go:11`，实现行 201 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **meta**（第1章）：第1章涉及的类型 `meta`。定义于 `db.go:970`，实现行 45 行（不含注释与空行）；源码未附注释，按声明为类型，45 行、0 个公开入口（[术语表](back/glossary.md)）。
- **Open**（第1章）：第1章涉及的函数 `Open`。定义于 `db.go:150`，实现行 92 行（不含注释与空行）。公开入口 1 个（如 `Open`）（[术语表](back/glossary.md)）。
- **Options**（第1章）：第1章涉及的类型 `Options`。定义于 `db.go:895`，实现行 26 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **pages**（第1章）：第5章涉及的类型 `pages`。定义于 `page.go:90`，实现行 4 行（不含注释与空行）。公开入口 3 个（如 `Len`、`Less`、`Swap`）（[术语表](back/glossary.md)）。

## 1.14 回顾与导航

### 1.14.1 本章小结

本章覆盖 1 个包中的 15 个核心单元，主干为 `bolt`；核心单元包括 `DB`（type）、`freelist`（包内 type）、`Open`（function）；主路径围绕机制 `Open`（`db.go:150`） 展开。
规模上，所属包 `bolt` 的规模与 `freelist` 的实现行见 §1.7；主机制 `Open` 的入口、主干与落点见关键流程节。依赖与入口坐标见 §1.8。

### 1.14.2 延伸思考

**1. 🟢★ `DB` 的入口包括 `Batch`、`Begin`、`Close`、`GoString`：挑一个入口，对照 §1.8 的入口坐标表写出它的源码坐标，并沿调用路径说明它读取和写回哪些状态。**

> 提示：入口坐标列在 §1.8；先确认 `DB` 的声明行，再沿调用路径核对状态变化。
> 回顾：§1.8 的 `DB` 入口

**2. 🟢★★ 在 `bolt` 的失败入口 `db.go:823`（panic：bolt.DB.meta(): invalid meta pages）上：说明触发条件与调用方如何得到失败结果。**

> 提示：失败路径表在 §1.8；对照 `db.go:823` 所在方法的分支，确认失败前哪些状态已经改变。
> 回顾：§1.8 的失败路径表

**3. 🔵★★★ 围绕 `db.go:29` 记录的注释「do not have a unified buffer cache (UBC) and writes must be synchronized using the msync(2) syscall」：`DB` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §1.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§1.8 的不变量表

**4. 🟠★★★★ 沿 `Batch`（`db.go:660`）到 `DB.meta`（`db.go:803`）的调用：写出每一跳的调用点与调用终点坐标，并指出哪一跳改变了状态或进入了条件分支。**

> 提示：先打开 `db.go:660`，逐步核对每跳调用点是否伴随赋值或条件判断。
> 回顾：§1.8 的调用路径表

### 1.14.3 阅读检查清单

第1章给出 5 条自查项，逐条确认后再进入下一章。

1. `bolt` 没有项目内依赖，外部/标准库导入（如 `unsafe`）在 §1.10 依赖方向一节单列。改动 `freelist` 的内部调用入口时，为什么外部导入仍要核对？请指出 §1.10 依赖方向一节中的一个外部包，
  并说明它不参与反向依赖统计。

2. 对照 §1.8 的失败路径与不变量附录，各举一例：写出失败入口与不变量的坐标，说明二者是否来自 `freelist` 的同一个公开入口。

3. 在 `bolt` 中定位 `freelist` 的声明处（声明坐标 freelist.go:11；类型与职责列在 §1.7 类型表），并说明本章类型表在该文件 `freelist.go` 中只列出它这一个抽取单元的原因。

4. `freelist` 的公开方法列为 0（见 §1.7 类型表）；它为什么仍出现在第1章的调用路径里，承担了哪些内部协作？

5. `meta` 没有源码注释：§1.7 类型表的职责列标为 —；请从声明与入口清单中读出它的职责。

### 1.14.4 跨章索引

<!-- generated:cross-index -->

第1章引用或共享的包如下；同一包拆成多章时列出全部主责章节（含本章），按章号顺序阅读。

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 1.14.5 延展阅读

- 读完第1章后，详见第2章《bolt｜Bucket、BucketStats：基础支撑》。对照本章的调用终点查看下一层的实现与边界。
