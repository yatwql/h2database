# 第1章 bolt｜DB、freelist：基础支撑

> **本章导读**：第1章围绕《bolt｜DB、freelist：基础支撑》的机制与边界展开。覆盖 1 个包中的 8 个核心单元（2 个文件、1,038 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第1章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第1章 `bolt` 中本章 8 个单元的职责边界（2 个文件、1,038 行实现）
> - 说清第1章 `DB` 的入口与它在 `bolt` 里的位置
> - 说清第1章 `freelist` 的入口与它在 `bolt` 里的位置

先从 `bolt` 的 `DB` 入口看起：

```go
// db.go:133-135
func (db *DB) Path() string {
	return db.path
}
```

## 1.1 机制总览

第1章先按机制解释 1 个包（bolt）的职责与数据、控制流，再给出不变量、风险与设计取舍；包表、类型表与入口坐标作为支撑附录列在后面。

第1章《bolt｜DB、freelist：基础支撑》围绕 1 个包中的 8 个核心单元（2 个文件、1,038 行）展开。从组件职责看，`bolt` 属基础层（被项目内包依赖 1 处）。
承载状态的核心类型包括 `DB`（`db.go:45`，570 行、12 个公开入口）；共 30 个字段，如 `StrictMode`: bool、`NoSync`: bool、`NoGrowSync`: bool、
`MmapFlags`: int、`MaxBatchSize`: int、`MaxBatchDelay`: time.Duration；`freelist`（`freelist.go:11`，201 行、0 个公开入口），
是 201 行的包内类型声明（0 个公开方法）；freelist 作为字段与参数引用的内部类型。不构成对外 API 入口；

共 3 个字段，如 `ids`: []pgid、`pending`: map[txid][]pgid、`cache`: map[pgid]bool；`Open`（`db.go:150`，92 行、1 个公开入口）。

口径：可解析路径指源码清单记录的入口→落点调用路径；同簇入口指同一机制聚合的入口；跳指跨函数调用边数；主干指入口顶层语句的调用步骤（实参求值单列）；分支指条件头与失败分支；落点指路径终点。

数据与控制流沿机制档案展开：机制 `Open`（`db.go:150`）聚合 46 条可解析路径与 19 个同簇入口。可证主干共 4 步，从 `os.OpenFile` 起依次推进。
末步 `db.freelist.read`（db.go:237） 为收束调用，位于所有写入之后。源码注释给出的阶段理由是：
`OpenFile`（`db.go:171`）「Open data file and separate sync handler for metadata writes.」；
`Stat`（`db.go:194`）「Initialize the database if it doesn't exist.」；`mmap`（`db.go:229`）「Memory map the data file.」；
`read`（`db.go:235`）「Read in the freelist.」。

条件阶段（仅条件成立时执行）不计入主干：`db.close`（`db.go:175` 条件 `err != nil`）、`db.close`（`db.go:187` 条件 `err != nil`）、
`info.Size`（`db.go:197` 条件 `info.Size() == 0`）、`db.init`（`db.go:199` 条件 `info.Size() == 0`）、
`db.file.ReadAt`（`db.go:205` 条件 `else`）、`db.pageInBuffer`（`db.go:206` 条件 `else`）、`m.validate`（`db.go:207` 条件 `else`）、
`os.Getpagesize`（`db.go:215` 条件 `else`）、`db.close`（`db.go:231` 条件 `err != nil`）。

期间写入 `db.NoGrowSync` 等 11 处状态（db.go:157）。条件/失败分支由 `db.close`（`db.go:175`，条件 `err != nil`）、
`db.close`（`db.go:187`，条件 `err != nil`） 等承接，不并入主干序列。失败分支 `db.go:175`（共 3 处）在返回前调用 `db.close`。先撤销本步写入的状态再返回错误，避免半完成状态残留。
同簇入口还包括 `Batch`、`Update`、`View` 等。机制 `write`（`freelist.go:191`）聚合 11 条可解析路径与 6 个同簇入口。可证主干共 1 步，从 `f.count` 起依次推进。
末步 `f.count`（freelist.go:199） 为收束调用，位于所有写入之后。

源码注释给出的阶段理由是：
`count`（`freelist.go:197`
）
「The page.count can only hold up to 64k elements so if we overflow that number then we handle it by putting the size in the first element.」。条件阶段（仅条件成立时执行）不计入主干：
`f.copyall`（`freelist.go:204` 条件 `lenids < 0xFFFF`）。期间写入 `p.flags` 等 2 处状态（freelist.go:195）。
条件/失败分支由 `f.copyall`（`freelist.go:204`，条件 `lenids < 0xFFFF`）、`pgid`（第5章）（`freelist.go:207`，条件 `else`） 等承接，不并入主干序列。

同簇入口还包括 `copyall`、`count`、`reload` 等。

设计选择、约束与代价的源码依据见后文经典设计一节；本节先给出机制、数据与控制流证据。

风险侧不变量示例见 `db.go:457`：
「IMPORTANT: You must close read-only transactions after you are finished or else the database will not reclaim old pages.」；失败入口示例 `db.go:1002`：
「root bucket pgid (%d) above high water mark (%d)」；本章共记录不变量 8 条、失败入口 7 条。

以下三张图共同说明第1章的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。

<!-- generated:architecture-map -->

如图 1-1 所示，本章 1 个源码包按职责分层。箭头标注包依赖方向，先据此建立第1章的系统地图。

**图 1-1: 标注模块分层与依赖方向**

```text
<!-- 围栏 ch-1:1-1 -->
模块分层与依赖方向：
基础层（1）
┌─────────────────────────────────────┐
│ bolt                                │
│ 23 文件 · 4,541 行（本章 1,038 行） │
└─────────────────────────────────────┘
入向依赖（1）
┌───────────────────────────┐
│ cmd/bolt                  │
│ 项目内调用方，依赖 `bolt` │
└───────────────────────────┘

内部单元分组（按源码文件）：
  db.go：7 个单元 · 821 行 · 公开入口 15 个
┌─────────────────────────────┐  ┌───────────────────────────┐  ┌───────────────────────────┐
│ DB                          │  │ Open                      │  │ meta                      │
│ 类型 · 570 行 · 12 公开入口 │  │ 函数 · 92 行 · 1 公开入口 │  │ 类型 · 45 行 · 0 公开入口 │
└─────────────────────────────┘  └───────────────────────────┘  └───────────────────────────┘
┌───────────────────────────┐  ┌───────────────────────────┐  ┌───────────────────────────┐
│ Stats                     │  │ batch                     │  │ Options                   │
│ 类型 · 29 行 · 1 公开入口 │  │ 类型 · 50 行 · 0 公开入口 │  │ 类型 · 26 行 · 0 公开入口 │
└───────────────────────────┘  └───────────────────────────┘  └───────────────────────────┘
  freelist.go：1 个单元 · 201 行 · 公开入口 0 个
┌────────────────────────────┐
│ freelist                   │
│ 类型 · 201 行 · 0 公开入口 │
└────────────────────────────┘

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt

读图：分组框为职责层；箭头为项目内包依赖（数字为引用次数，未记录次数时标“入向”）
<!-- 示意：模块分层与依赖方向（由源码清单生成，示意画法，不渲染单一源码声明） -->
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
字段引用类型：Tx（db.go:108）、TxStats（db.go:941）

类型协作（箭头为可证调用点）：
  DB ──字段调用──▶ Tx（db.go:527）
  DB ──字段调用──▶ TxStats（db.go:570）
  DB ──调用──▶ batch（db.go:674）
  DB ──调用──▶ freelist（db.go:538）
  DB ──调用──▶ meta（db.go:288）
  Open ──调用──▶ DB（db.go:175）
  Open ──调用──▶ freelist（db.go:237）
  Stats ──字段调用──▶ TxStats（db.go:957）
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 1-3 所示，1 条关键调用路径按起止顺序列出。箭头区分可证主干与条件分支，坐标可回查第1章源码。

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
  │ 实参求值
  ▼ [实参求值] db.page（db.go:237）
  │ 实参求值
  ▼ [实参求值] db.meta（db.go:237）
  │ 顺序调用
  ▼ [第 4 步] db.freelist.read（db.go:237）

条件/失败分支（不进入主干）：共 9 处
  ├─ [仅条件路径进入（无调用）：options == nil] options == nil（db.go:154）
  ├─ [仅条件路径进入（无调用）：options.ReadOnly] options.ReadOnly（db.go:166）
  ├─ [仅条件或失败路径进入：err != nil] db.close（db.go:174）
  ├─ [仅条件或失败路径进入：err != nil] db.close（db.go:186）
  ├─ [仅条件路径进入（无调用）：err != nil] err != nil（db.go:195）
  ├─ [仅条件或失败路径进入：info.Size() == 0；调用 `info.Size`、`db.init`] info.Size（db.go:197）
  ├─ [仅条件路径进入（无调用）：err != nil] err != nil（db.go:199）
  ├─ [仅条件或失败路径进入：else；调用 `db.file.ReadAt`、`db.pageInBuffer`、`m.validate`、
`os.Getpagesize`] db.file.ReadAt（db.go:205）
  ├─ [仅条件或失败路径进入：err != nil] db.close（db.go:230）
<!-- 示意：Open 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 1.2 经典设计与风险要点

### 1.2.1 证据约束综述

<!-- longform:architecture -->
本章涉及 1 个包中的 8 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `DB` 为主干（`db.go:45`，570 行、12 个公开入口）。`freelist` 为下一级支撑（`freelist.go:11`，201 行、0 个公开入口）。

`DB`（`db.go:45`）的字段模型：`StrictMode`: bool（`db.go:50`）、`NoSync`: bool（`db.go:62`）、`NoGrowSync`: bool（`db.go:70`）、
`MmapFlags`: int（`db.go:74`）、`MaxBatchSize`: int（`db.go:82`）、`MaxBatchDelay`: time.Duration（`db.go:90`）；共 30 项，其余见数据模型表。

`freelist`（`freelist.go:11`）的字段模型：`ids`: []pgid（`freelist.go:12`）、`pending`: map[txid][]pgid（`freelist.go:13`）、
`cache`: map[pgid]bool（`freelist.go:14`）。

`batch`（`db.go:690`）的字段模型：`db`: *DB（`db.go:691`）、`timer`: *time.Timer（`db.go:692`）、`start`: sync.Once（`db.go:693`）、
`calls`: []call（`db.go:694`）。

关键流程从 `Open`（`db.go:150`）经 2 跳到 `DB.mmapSize`（`db.go:308`）。路径明细见 §1.3.2。

约束示例见 `db.go:29`：「do not have a unified buffer cache (UBC) and writes must be synchronized using the msync(2) syscall」；
失败示例见 `db.go:823`：「bolt.DB.meta(): invalid meta pages」；第1章共记录不变量 8 条、失败入口 7 条。
<!-- /longform:architecture -->

### 1.2.2 核心类型与证据坐标

- `DB`（`bolt`）。570 行、12 个公开入口，坐标 `db.go:45`。
- `freelist`（`bolt`）。201 行、0 个公开入口，坐标 `freelist.go:11`；包内类型/标识符声明，无公开入口。
- `Open`（`bolt`）。92 行、1 个公开入口，坐标 `db.go:150`。
- `meta`（`bolt`）。45 行、0 个公开入口，坐标 `db.go:970`；包内类型/标识符声明，无公开入口。
- `Stats`（`bolt`）。29 行、1 个公开入口，坐标 `db.go:930`。
- `batch`（`bolt`）。50 行、0 个公开入口，坐标 `db.go:690`；包内类型/标识符声明，无公开入口。

### 1.2.3 关键协作路径

- `Batch`（`db.go:660`）→ `DB.meta`（`db.go:803`），5 跳。
- `run`（`db.go:704`）→ `DB.meta`（`db.go:803`），5 跳。
- `Update`（`db.go:581`）→ `DB.meta`（`db.go:803`），4 跳。
- 清单共记录 57 条可解析路径；其余路径的入口与落点见 §1.8.5，该节在表前说明列出条数与未列条数。

<!-- generated:design-risks -->

### 1.2.4 设计约束与风险要点

- **依赖角色**：第1章`bolt`（基础层，被项目内包依赖 1 处）。
- **不变量**：第1章共 8 条，位于 `db.go:29`、`db.go:328`、`db.go:390`。设计约束以这些条目为前提。
- **失败入口**：第1章共 7 条，位于 `db.go:823`、`db.go:1002`、`db.go:1004`。写路径的取舍围绕这些入口展开。
<!-- /generated -->

### 1.2.5 源码摘录

以下摘录对应 `db.go:660-675`，用于核对实现与注释摘要是否一致：

```go
// db.go:660-675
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
// ... 省略：其余 8 行未展示（完整块 db.go:660-683）
```

该摘录来自 `DB` 的主入口附近，阅读时先对照上文的职责判断，再沿调用路径核对参数与返回值。

## 1.3 关键流程与协作机制

本节先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 1.3.1 机制综述

<!-- longform:flows -->
机制 `Open`（`db.go:150`）再检查 `options == nil`、`options.ReadOnly`（`db.go:154`、`db.go:166`）。不满足即返回，把校验放在主干之前。它随后可证主干共 4 步，
从 `os.OpenFile` 起依次推进。末步 `db.freelist.read`（db.go:237） 为收束调用，位于所有写入之后。期间写入 `db.NoGrowSync` 等 11 处状态（db.go:157）。
条件/失败分支由 `db.close`（`db.go:175`，条件 `err != nil`）、`db.close`（`db.go:187`，条件 `err != nil`） 等承接，不并入主干序列。
失败分支 `db.go:175`（共 3 处）在返回前调用 `db.close`。

机制 `write`（`freelist.go:191`）的可证主干共 1 步。从 `f.count` 起依次推进，末步 `f.count`（freelist.go:199） 为收束调用，位于所有写入之后。
期间写入 `p.flags` 等 2 处状态（freelist.go:195）。条件/失败分支由 `f.copyall`（`freelist.go:204`，条件 `lenids < 0xFFFF`）、
`pgid`（第5章）（`freelist.go:207`，条件 `else`） 等承接，不并入主干序列。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §1.3.2；清单共记录 57 条可解析路径，入口与落点见 §1.8.5。调用方从这些入口进入 `DB` 所在实现单元。

不变量共 8 条（注释 8 条），示例 `db.go:29`：
「do not have a unified buffer cache (UBC) and writes must be synchronized using the msync(2) syscall」。
失败入口共 7 条（panic 7 条），示例 `db.go:823`：「bolt.DB.meta(): invalid meta pages」。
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
- **依赖协作**：第1章共 16 条（项目内 0 条、外部 16 条）。示例 `bolt` → `unsafe`，外部（标准库/第三方），11 次。
- **不变量**：第1章共记录 8 条，坐标 `db.go:29`、`db.go:328`、`db.go:390`。
- **失败入口**：第1章共记录 7 条，坐标 `db.go:823`、`db.go:1002`、`db.go:1004`。
<!-- /generated -->

### 1.3.3 源码摘录

**`db.go:150-165`**

```go
// db.go:150-165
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
// ... 省略：其余 76 行未展示（完整块 db.go:150-241）
```

### 1.3.4 机制源码摘录

**`Open（db.go:150-241）`**

```go
// db.go:150-241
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

	// Lock file so that other processes using Bolt in read-write mode cannot
	// use the database  at the same time. This would cause corruption since
	// the two processes would write meta pages and free pages separately.
	// The database file is locked exclusively (only one process can grab the lock)
	// if !options.ReadOnly.
	// The database file is locked using the shared lock (more than one process may
	// hold a lock at the same time) otherwise (options.ReadOnly is set).
	if err := flock(db, mode, !db.readOnly, options.Timeout); err != nil {
		_ = db.close()
		return nil, err
	}

	// Default values for test hooks
	db.ops.writeAt = db.file.WriteAt

	// Initialize the database if it doesn't exist.
	if info, err := db.file.Stat(); err != nil {
		return nil, err
	} else if info.Size() == 0 {
		// Initialize new files with meta pages.
		if err := db.init(); err != nil {
			return nil, err
		}
	} else {
		// Read the first meta page to determine the page size.
		var buf [0x1000]byte
		if _, err := db.file.ReadAt(buf[:], 0); err == nil {
			m := db.pageInBuffer(buf[:], 0).meta()
			if err := m.validate(); err != nil {
				// If we can't read the page size, we can assume it's the same
				// as the OS -- since that's how the page size was chosen in the
				// first place.
				//
				// If the first page is invalid and this OS uses a different
				// page size than what the database was created with then we
				// are out of luck and cannot access the database.
				db.pageSize = os.Getpagesize()
			} else {
				db.pageSize = int(m.pageSize)
			}
		}
	}

	// Initialize page pool.
	db.pagePool = sync.Pool{
		New: func() interface{} {
			return make([]byte, db.pageSize)
		},
	}

	// Memory map the data file.
	if err := db.mmap(options.InitialMmapSize); err != nil {
		_ = db.close()
		return nil, err
	}

	// Read in the freelist.
	db.freelist = newFreelist()
	db.freelist.read(db.page(db.meta().freelist))

	// Mark the database as opened and return.
	return db, nil
}
```

## 1.4 经典设计与权衡

第1章围绕 6 个核心单元与 16 条依赖关系。归纳机制链背后的经典设计选择、约束、代价与适用边界。

### 1.4.1 设计取舍综述

<!-- longform:tradeoffs -->
本章的经典设计取舍围绕 `DB`、`freelist`、`Open` 展开。依据来自源码注释与失败分支。

以下先按机制主干与源码注释归纳设计依据，再列注释层面的权衡：

机制 `Open`（`db.go:150`）按源码顺序的可证主干依次调用：`os.OpenFile` → `db.file.Stat` → `db.mmap` → `db.freelist.read`（共 4 个阶段）。
条件调用（仅条件成立时执行）`db.close`、`db.close`、`info.Size`、`db.init`、`db.file.ReadAt`、`db.pageInBuffer`、`m.validate`、
`os.Getpagesize`、`db.close` 不计入这 4 个阶段。

`Open`把条件 `options == nil`（db.go:154）作为进入主干前的边界检查。进入写路径后，3 处失败返回都先调用 `db.close`（如 `db.go:175`）再返回错误。

脏页缓存：字段 `data`（`db.go:101`） 记录本事务分配过的页。`DB.allocate` 先检查条件 `minsz >= db.datasz`（`db.go:846`），命中缓存直接返回；
未命中才调用 `db.freelist.allocate`（`db.go:839`） 读取页数据。

锁契约：`DB.beginTx` 在条件 `!db.opened` 下调用 `db.mmaplock.RUnlock`（`db.go:479`）；
`DB.beginRWTx` 在条件 `!db.opened` 下调用 `db.rwlock.Unlock`（`db.go:521`）。写事务与只读事务分别在关闭路径释放写锁与 mmap 读锁；
漏掉收束会让后续写事务或 mmap 重映射被阻塞。

以下按结论与理由归纳源码注释写明的设计取向：

- **约束注释**（`db.go:448`）：
  源码注释写明「Transactions should not be dependent on one another. Opening a read transaction and a write transaction in the same goroutine can cause the writer to deadlock because the database periodically needs to re-mmap itself as it grows and it cannot do that while a read transaction is open.」。

- **取舍结论**（`db.go:453`）：结论：
  If a long running read transaction (for example, a snapshot transaction) is needed. you might want to set DB.InitialMmapSize to a large enough value to avoid potential blocking of write transaction。

- **约束注释**（`db.go:514`）：
  源码注释写明「Once we have the writer lock then we can lock the meta pages so that we can set up the transaction.」。

- **取舍结论**（`db.go:728`）：结论：take the failing transaction out of the batch；理由：
  it's safe to shorten b.calls here because db.batch no longer points to us. and we hold the mutex anyway。

第1章共记录不变量 8 条、失败入口 7 条，约束与失败边界的坐标见相应事实表。
<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 1.4.2 核心设计证据

- `DB`（`bolt`，type）。调用关联 4 条，570 行、12 个公开入口。坐标 `db.go:45`。
- `freelist`（`bolt`，type）。调用关联 2 条，201 行、0 个公开入口，坐标 `freelist.go:11`。
- `Open`（`bolt`，function）。调用关联 2 条，92 行、1 个公开入口，坐标 `db.go:150`。
- `meta`（`bolt`，type）。调用关联 1 条，45 行、0 个公开入口，坐标 `db.go:970`。
- `Stats`（`bolt`，type）。调用关联 0 条，29 行、1 个公开入口，坐标 `db.go:930`。
- `batch`（`bolt`，type）。调用关联 1 条，50 行、0 个公开入口，坐标 `db.go:690`。

### 1.4.3 权衡与约束要点

- **核心单元**：`DB`（`db.go:45`，调用关联 4 条）。
- **依赖方向**：第1章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）。
- **不变量约束**：第1章共 8 条，写在 `db.go:29`、`db.go:328`、`db.go:390`。设计取舍以这些边界为前提。
- **失败处理**：第1章共 7 条，位于 `db.go:823`、`db.go:1002`、`db.go:1004`。写路径的取舍围绕这些失败边界展开。
<!-- /generated -->

### 1.4.4 源码摘录

**`db.go:947-959`**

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

### 1.4.5 机制源码摘录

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

## 1.5 深读要点

- `bolt` 占本章 100% 的包实现行数，公开单元 4 个；入口坐标见 §1.8。
- 第1章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `DB` 有 12 个公开入口、调用关联 4 条。

### 1.5.1 源码精读

`DB` 是类型，声明于 `db.go:45`。源码跨度 570 行，公开入口 12 个。源码记录的代表入口包括 `Batch`、`Begin`、`Close` 等 12 个。

`freelist` 是类型，声明于 `freelist.go:11`。源码跨度 201 行，公开入口 0 个。freelist 是 201 行的包内类型/标识符声明（0 个公开方法）。只作为字段与参数的内部类型使用，
不构成对外 API 入口。

`Open` 是函数，声明于 `db.go:150`。源码跨度 92 行，公开入口 1 个。源码记录的代表入口包括 `Open`。

`meta` 是类型，声明于 `db.go:970`。源码跨度 45 行，公开入口 0 个。meta 是 45 行的包内类型/标识符声明（0 个公开方法）。

`Stats` 是类型，声明于 `db.go:930`。源码跨度 29 行，公开入口 1 个。源码记录的代表入口包括 `Sub`。

`batch` 是类型，声明于 `db.go:690`。源码跨度 50 行，公开入口 0 个。batch 是 50 行的包内类型/标识符声明（0 个公开方法）。

### 1.5.2 核心机制事实

`DB.IsReadOnly`（`db.go:890`）的输入侧无参数；读取字段 `db.readOnly`。`DB.IsReadOnly`（`db.go:890`）无主干调用。`DB.IsReadOnly` 代价与边界：主干 0 步、
分支 0 个、0 写入、无循环。

`Open.Open` 输入侧接收参数 `path`、`mode`、`options`（起于 `db.go:150`）；读取字段 `options.NoGrowSync`、`options.MmapFlags`、
`options.ReadOnly`、`db.file`（共 8 个，节选前 4 个）。主干上步骤 1 调用 `os.OpenFile`（见 `db.go:174`）；
步骤 2 调用 `db.file.Stat`（见 `db.go:195`）；步骤 3 调用 `db.mmap`；步骤 4 调用 `db.freelist.read`。
状态变化写入 `db.NoGrowSync` = options.NoGrowSync（`db.go:157`）；再写 `db.MmapFlags` = options.MmapFlags；
再写 `db.MaxBatchSize` = DefaultMaxBatchSize；

节选 3/11 项写入，完整见下表。条件 `options == nil`（见 `db.go:154`）；条件 `err != nil` 成立时调用 `db.close`；条件 `err != nil` 成立时调用 `db.close`；
节选 2/9 个分支条件，完整见下表。`Open.Open` 落点为 `DB.munmap`；另及 `DB.pageInBuffer`；另及 `DB.mmapSize`。路径 1：`DB.close` → `DB.munmap`；路径 2：
`DB.init` → `DB.pageInBuffer`；路径 3：`DB.mmap` → `DB.mmapSize`；路径 4：`freelist.read` → `freelist.reindex`；
`Open.Open` 的可解析路径有 11 条经过该入口或落点。`Open.Open` 代价与边界：主干 4 步、分支 9 个、11 写入、无循环。

`Stats.Sub` 输入侧接收参数 `other`（起于 `db.go:947`）；读取字段 `s.FreePageN`、`s.PendingPageN`、`s.FreeAlloc`、
`s.FreelistInuse`（共 7 个，节选前 4 个）。主干上步骤 1 调用 `s.TxStats.Sub`（见 `db.go:957`）。
状态变化写入 `diff.FreePageN` = s.FreePageN（`db.go:952`）；再写 `diff.PendingPageN` = s.PendingPageN；
再写 `diff.FreeAlloc` = s.FreeAlloc；节选 3/6 项写入，完整见下表。条件 `other == nil`（见 `db.go:948`）。解析路径：`Stats.Sub` → `TxStats.Sub`。
`Stats.Sub` 代价与边界：主干 1 步、分支 1 个、6 写入、无循环。

`batch.run`（`db.go:704`）的输入侧无参数；读取字段 `c.fn`、`c.err`。主干上步骤 1 调用 `b.db.batchMu.Lock`（见 `db.go:705`）；
步骤 2 调用 `b.timer.Stop`（见 `db.go:706`）；步骤 3 调用 `b.db.batchMu.Unlock`。状态变化写入 `b.db.batch` = nil（`db.go:710`）；
再写 `b.calls` = `b.calls[len(b.calls)-1], b.calls[:len(b.calls)-1]`。条件 `b.db.batch == b`（见 `db.go:709`）。路径 1：
`DB.Update` → `DB.Begin` → `DB.beginRWTx` → `Tx.init` → `DB.meta`；路径 2：`safelyCall`（`batch.run` 条件分支直达）。

`batch.run` 代价与边界：主干 3 步、分支 2 个、2 写入、1 循环。

`freelist.rollback` 输入侧接收参数 `txid`（第3章）（起于 `freelist.go:147`）。`freelist.rollback`（`freelist.go:147`）无主干调用。
状态变化写入 `f.cache` delete() `delete(f.cache, id)`（`freelist.go:150`）；再写 `f.pending` delete() `delete(f.pending, txid)`。
`freelist.rollback` 落点为 `freelist.rollback`。路径 1：`Tx.rollback` → `freelist.rollback`；路径 2：
`freelist.rollback`（`freelist.rollback` 条件分支直达）；`freelist.rollback` 的可解析路径有 8 条经过该入口或落点。

`freelist.rollback` 代价与边界：主干 0 步、分支 0 个、2 写入、1 循环。

`freelist.write` 输入侧接收参数 `p`（起于 `freelist.go:191`）；读取字段 `p.ptr`。主干上步骤 1 调用 `f.count`（见 `freelist.go:199`）。
状态变化写入 `p.flags` |= freelistPageFlag（`freelist.go:195`）；再写 `p.count` = `uint16(lenids)`。
条件 `lenids == 0`（见 `freelist.go:200`）；条件 `lenids < 0xFFFF` 成立时调用 `f.copyall`；条件 `else` 成立时调用 `pgid`（第5章）；节选 2/3 个分支条件，完整见下表。
`freelist.write` 落点为 `freelist.free_count`；另及 `freelist.pending_count`。

路径 1：`freelist.count` → `freelist.free_count`；路径 2：`freelist.copyall` → `freelist.pending_count`；
`freelist.write` 的可解析路径有 3 条经过该入口或落点。`freelist.write` 代价与边界：主干 1 步、分支 3 个、2 写入、无循环。

`panicked.Error`（`db.go:755`）的输入侧无参数；读取字段 `p.reason`。主干上步骤 1 调用 `fmt.Sprintf`（见 `db.go:759`）。条件 `ok`（见 `db.go:756`）；
该条件下调用 `err.Error`。`panicked.Error` 代价与边界：主干 1 步、分支 1 个、0 写入、无循环。

`DB.allocate` 输入侧接收参数 `count`（起于 `db.go:827`）；读取字段 `db.pageSize`、`db.datasz`。
主干上步骤 1 调用 `db.freelist.allocate`（见 `db.go:839`）。状态变化写入 `p.overflow` = `uint32(count - 1)`（`db.go:836`）；
再写 `p.id` = `db.freelist.allocate(count); p.id != 0 {`；再写 `db.rwtx.meta.pgid` += `pgid(count)`。
条件 `count == 1`（见 `db.go:830`）；该条件下调用 `db.pagePool.Get`；条件 `minsz >= db.datasz` 成立时调用 `db.mmap`；节选 2/5 个分支条件，完整见下表。

`DB.allocate` 代价与边界：主干 1 步、分支 5 个、3 写入、无循环。

`freelist.free_count`（`freelist.go:41`）的输入侧无参数；读取字段 `f.ids`。`freelist.free_count`（`freelist.go:41`）无主干调用。
`freelist.free_count` 落点为 `freelist.free_count`。路径 1：`Tx.Check` → `Tx.check` → `freelist.count` → `freelist.free_count`；
路径 2：`Tx.check` → `freelist.count` → `freelist.free_count`；路径 3：
`freelist.size` → `freelist.count` → `freelist.free_count`；路径 4：`freelist.count` → `freelist.free_count`；

`freelist.free_count` 的可解析路径有 12 条经过该入口或落点。`freelist.free_count` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。

`meta.copy` 输入侧接收参数 `dest`（起于 `db.go:995`）。`meta.copy`（`db.go:995`）无主干调用。`meta.copy` 落点为 `meta.copy`。
`meta.copy` 的可解析路径有 1 条经过该入口或落点。`meta.copy` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。

| 类型 | 声明坐标 | 字段（名称: 类型，坐标，注释） |
| --- | --- | --- |
| `DB` | `db.go:45` | `StrictMode`: bool（`db.go:50`），When enabled, the database will perform a Check() after every commit. A panic is issued if the database is in an inconsistent state. This flag has a large performance impact so it should only be used for debugging purposes.；`NoSync`: bool（`db.go:62`），Setting the NoSync flag will cause the database to skip fsync() calls after each commit. This can be useful when bulk loading data into a database and you can restart the bulk load in the event of a system failure or database corruption. Do not set this flag for normal use. If the package global IgnoreNoSync constant is true, this value is ignored. See the comment on that constant for more details. THIS IS UNSAFE. PLEASE USE WITH CAUTION.；`NoGrowSync`: bool（`db.go:70`），When true, skips the truncate call when growing the database. Setting this to true is only safe on non-ext3/ext4 systems. Skipping truncation avoids preallocation of hard drive space and bypasses a truncate() and fsync() syscall on remapping. https://github.com/boltdb/bolt/issues/284；`MmapFlags`: int（`db.go:74`），If you want to read the entire database fast, you can set MmapFlag to syscall.MAP_POPULATE on Linux 2.6.23+ for sequential read-ahead.；`MaxBatchSize`: int（`db.go:82`），MaxBatchSize is the maximum size of a batch. Default value is copied from DefaultMaxBatchSize in Open. If <=0, disables batching. Do not change concurrently with calls to Batch.；`MaxBatchDelay`: time.Duration（`db.go:90`），MaxBatchDelay is the maximum delay before a batch starts. Default value is copied from DefaultMaxBatchDelay in Open. If <=0, effectively disables batching. Do not change concurrently with calls to Batch.；`AllocSize`: int（`db.go:95`），AllocSize is the amount of space allocated when the database needs to create new pages. This is done to amortize the cost of truncate() and fsync() when growing the data file.；`path`: string（`db.go:97`）；`file`: *os.File（`db.go:98`）；`lockfile`: *os.File（`db.go:99`），windows only；`dataref`: []byte（`db.go:100`），mmap'ed readonly, write throws SEGV；`data`: *[maxMapSize]byte（`db.go:101`）；`datasz`: int（`db.go:102`）；`filesz`: int（`db.go:103`），current on disk file size；`meta0`: *meta（`db.go:104`）；`meta1`: *meta（`db.go:105`）；`pageSize`: int（`db.go:106`）；`opened`: bool（`db.go:107`）；`rwtx`: *Tx（`db.go:108`）；`txs`: []*Tx（`db.go:109`）；`freelist`: *freelist（`db.go:110`）；`stats`: Stats（`db.go:111`）；`pagePool`: sync.Pool（`db.go:113`）；`batchMu`: sync.Mutex（`db.go:115`）；`batch`: *batch（`db.go:116`）；`rwlock`: sync.Mutex（`db.go:118`），Allows only one writer at a time.；`metalock`: sync.Mutex（`db.go:119`），Protects meta page access.；`mmaplock`: sync.RWMutex（`db.go:120`），Protects mmap access during remapping.；`statlock`: sync.RWMutex（`db.go:121`），Protects stats access.；`readOnly`: bool（`db.go:129`），Read only mode. When true, Update() and Begin(true) return ErrDatabaseReadOnly immediately. |
| `freelist` | `freelist.go:11` | `ids`: []pgid（`freelist.go:12`），all free and available free page ids.；`pending`: map[txid][]pgid（`freelist.go:13`），mapping of soon-to-be free page ids by tx.；`cache`: map[pgid]bool（`freelist.go:14`），fast lookup of all free and pending page ids. |
| `batch` | `db.go:690` | `db`: *DB（`db.go:691`）；`timer`: *time.Timer（`db.go:692`）；`start`: sync.Once（`db.go:693`）；`calls`: []call（`db.go:694`） |
| `meta` | `db.go:970` | `magic`: uint32（`db.go:971`）；`version`: uint32（`db.go:972`）；`pageSize`: uint32（`db.go:973`）；`flags`: uint32（`db.go:974`）；`root`: bucket（`db.go:975`）；`freelist`: pgid（`db.go:976`）；`pgid`（第5章）: pgid（`db.go:977`）；`txid`（第3章）: txid（`db.go:978`）；`checksum`: uint64（`db.go:979`） |
| `Stats` | `db.go:930` | `FreePageN`: int（`db.go:932`），total number of free pages on the freelist；`PendingPageN`: int（`db.go:933`），total number of pending pages on the freelist；`FreeAlloc`: int（`db.go:934`），total bytes allocated in free pages；`FreelistInuse`: int（`db.go:935`），total bytes used by the freelist；`TxN`: int（`db.go:938`），total number of started read transactions；`OpenTxN`: int（`db.go:939`），number of currently open read transactions；`TxStats`（第3章）: TxStats（`db.go:941`），global, ongoing stats. |
| `Options` | `db.go:895` | `Timeout`: time.Duration（`db.go:899`），Timeout is the amount of time to wait to obtain a file lock. When set to zero it will wait indefinitely. This option is only available on Darwin and Linux.；`NoGrowSync`: bool（`db.go:902`），Sets the DB.NoGrowSync flag before memory mapping the file.；`ReadOnly`: bool（`db.go:906`），Open database in read-only mode. Uses flock(..., LOCK_SH \|LOCK_NB) to grab a shared lock (UNIX).；`MmapFlags`: int（`db.go:909`），Sets the DB.MmapFlags flag before memory mapping the file.；`InitialMmapSize`: int（`db.go:919`），InitialMmapSize is the initial mmap size of the database in bytes. Read transactions won't block write transaction if the InitialMmapSize is large enough to hold database mmap size. (See DB.Begin for more information) If <=0, the initial map size is 0. If initialMmapSize is smaller than the previous database size, it takes no effect. |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Open` | `db.go:150` | 条件分支：Open: 条件 `options == nil`（db.go:154）；Open: 条件 `options.ReadOnly`（db.go:166）；Open: 条件 `err != nil`（db.go:174）；成立时调用 `db.close`（db.go:175）；Open: 条件 `err != nil`（db.go:186）；成立时调用 `db.close`（db.go:187）；Open: 条件 `err != nil`（db.go:195）；Open: 条件 `info.Size() == 0`（db.go:197）；成立时调用 `info.Size`（db.go:197）、`db.init`（db.go:199）；Open: 条件 `err != nil`（db.go:199）；Open: 条件 `else`（db.go:202）；成立时调用 `db.file.ReadAt`（db.go:205）、`db.pageInBuffer`（db.go:206）、`m.validate`（db.go:207）、`os.Getpagesize`（db.go:215） |
| `Open` | `db.go:150` | 条件分支（续）：Open: 条件 `err != nil`（db.go:230）；成立时调用 `db.close`（db.go:231） |
| `Open` | `db.go:150` | 失败路径：Open: 失败返回 `return nil, err`（db.go:176）；Open: 失败返回 `return nil, err`（db.go:188）；Open: 失败返回 `return nil, err`（db.go:196）；Open: 失败返回 `return nil, err`（db.go:200）；Open: 失败返回 `return nil, err`（db.go:232） |
| `Open` | `db.go:150` | 恢复/清理：Open: 恢复/清理 条件 `err != nil` 下调用 `db.close`（db.go:175）；Open: 恢复/清理 条件 `err != nil` 下调用 `db.close`（db.go:187）；Open: 恢复/清理 条件 `err != nil` 下调用 `db.close`（db.go:231） |
| `Open` | `db.go:150` | 源码顺序：[状态写入] `db.NoGrowSync = options.NoGrowSync`（db.go:157） → [状态写入] `db.MmapFlags = options.MmapFlags`（db.go:158） → [状态写入] `db.MaxBatchSize = DefaultMaxBatchSize`（db.go:161） → [状态写入] `db.MaxBatchDelay = DefaultMaxBatchDelay`（db.go:162） → [状态写入] `db.AllocSize = DefaultAllocSize`（db.go:163） → [状态写入] `db.readOnly = true`（db.go:168） → [状态写入] `db.path = path`（db.go:172） → [主干] `os.OpenFile`（db.go:174） |
| `Open` | `db.go:150` | 源码顺序（续）：[状态写入] `db.ops.writeAt = db.file.WriteAt`（db.go:192） → [主干] `db.file.Stat`（db.go:195） → [状态写入] `db.pageSize = os.Getpagesize()`（db.go:215） → [状态写入] `db.pagePool = sync.Pool{`（db.go:223） → [持久化] `db.mmap`（db.go:230） → [状态写入] `db.freelist = newFreelist()`（db.go:236） → [实参求值] `db.page`（db.go:237） → [实参求值] `db.meta`（db.go:237） |
| `Open` | `db.go:150` | 源码顺序（续）：[主干] `db.freelist.read`（db.go:237） |
| `write` | `freelist.go:191` | 条件分支：write: 条件 `lenids == 0`（freelist.go:200）；write: 条件 `lenids < 0xFFFF`（freelist.go:202）；成立时调用 `f.copyall`（freelist.go:204）；write: 条件 `else`（freelist.go:205）；成立时调用 `pgid`（第5章）（freelist.go:207）、`f.copyall`（freelist.go:208） |
| `write` | `freelist.go:191` | 源码顺序：[状态写入] `p.flags \|= freelistPageFlag`（freelist.go:195） → [主干] `f.count`（freelist.go:199） → [状态写入] `p.count = uint16(lenids)`（freelist.go:201） |
| `Stats.Sub` | `db.go:947` | 条件分支：Stats.Sub: 条件 `other == nil`（db.go:948） |
| `Stats.Sub` | `db.go:947` | 源码顺序：[状态写入] `diff.FreePageN = s.FreePageN`（db.go:952） → [状态写入] `diff.PendingPageN = s.PendingPageN`（db.go:953） → [状态写入] `diff.FreeAlloc = s.FreeAlloc`（db.go:954） → [状态写入] `diff.FreelistInuse = s.FreelistInuse`（db.go:955） → [状态写入] `diff.TxN = s.TxN - other.TxN`（db.go:956） → [主干] `s.TxStats.Sub`（db.go:957） → [状态写入] `diff.TxStats = s.TxStats.Sub(&other.TxStats)`（db.go:957） |
| `batch.run` | `db.go:704` | 条件分支：batch.run: 条件 `b.db.batch == b`（db.go:709）；batch.run: 条件 `err != nil`（db.go:719） |
| `batch.run` | `db.go:704` | 循环：batch.run: 循环 `for len(b.calls) > 0`（db.go:715） |
| `batch.run` | `db.go:704` | 失败路径：batch.run: 失败返回 `return err`（db.go:721） |
| `batch.run` | `db.go:704` | 源码顺序：[主干] `b.db.batchMu.Lock`（db.go:705） → [主干] `b.timer.Stop`（db.go:706） → [状态写入] `b.db.batch = nil`（db.go:710） → [清理] `b.db.batchMu.Unlock`（db.go:712） → [状态写入] `b.calls = b.calls[len(b.calls)-1], b.calls[:len(b.calls)-1]`（db.go:732） |
| `freelist.rollback` | `freelist.go:147` | 循环：freelist.rollback: 循环 `for _, id := range f.pending[txid]`（freelist.go:149） |
| `freelist.rollback` | `freelist.go:147` | 源码顺序：[状态写入] `f.cache delete() delete(f.cache, id)`（freelist.go:150） → [状态写入] `f.pending delete() delete(f.pending, txid)`（freelist.go:154） |
| `panicked.Error` | `db.go:755` | 条件分支：panicked.Error: 条件 `ok`（db.go:756）；成立时调用 `err.Error`（db.go:757） |
| `panicked.Error` | `db.go:755` | 失败路径：panicked.Error: 失败返回 `func (p panicked) Error() string {`（db.go:755）；panicked.Error: 失败返回 `return err.Error()`（db.go:757）；panicked.Error: 失败返回 `return fmt.Sprintf("panic: %v", p.reason)`（db.go:759） |
| `panicked.Error` | `db.go:755` | 源码顺序：[主干] `fmt.Sprintf`（db.go:759） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `DB.allocate` | `db.go:827` | 条件分支：DB.allocate: 条件 `count == 1`（db.go:830）；成立时调用 `db.pagePool.Get`（db.go:831）；DB.allocate: 条件 `else`（db.go:832）；DB.allocate: 条件 `p.id != 0`（db.go:839）；DB.allocate: 条件 `minsz >= db.datasz`（db.go:846）；成立时调用 `db.mmap`（db.go:847）；DB.allocate: 条件 `err != nil`（db.go:847） |
| `DB.allocate` | `db.go:827` | 失败路径：DB.allocate: 失败返回 `return nil, fmt.Errorf("mmap allocate error: %s", err)`（db.go:848） |
| `DB.allocate` | `db.go:827` | 源码顺序：[状态写入] `p.overflow = uint32(count - 1)`（db.go:836） → [主干] `db.freelist.allocate`（db.go:839） → [状态写入] `p.id = db.freelist.allocate(count); p.id != 0 {`（db.go:839） → [状态写入] `db.rwtx.meta.pgid += pgid(count)`（db.go:853） |
| `freelist.free` | `freelist.go:111` | 条件分支：freelist.free: 条件 `p.id <= 1`（freelist.go:112）；成立时调用 `fmt.Sprintf`（freelist.go:113）；freelist.free: 条件 `f.cache[id]`（freelist.go:120） |
| `freelist.free` | `freelist.go:111` | 循环：freelist.free: 循环 `for id := p.id; id <= p.id+pgid(p.overflow); id++`（freelist.go:118） |
| `freelist.free` | `freelist.go:111` | 失败路径：freelist.free: 失败返回 `panic(fmt.Sprintf("cannot free page 0 or 1: %d", p.id))`（freelist.go:113）；freelist.free: 失败返回 `panic(fmt.Sprintf("page %d already freed", id))`（freelist.go:121） |
| `freelist.free` | `freelist.go:111` | 源码顺序：[状态写入] `f.cache[id] = true`（freelist.go:126） → [状态写入] `f.pending[txid] = ids`（freelist.go:128） |
| `freelist.reload` | `freelist.go:215` | 循环：freelist.reload: 循环 `for _, pendingIDs := range f.pending`（freelist.go:220）；freelist.reload: 循环 `for _, id := range f.ids`（freelist.go:229） |
| `freelist.reload` | `freelist.go:215` | 源码顺序：[主干] `f.read`（freelist.go:216） → [状态写入] `pcache[pendingID] = true`（freelist.go:222） → [状态写入] `f.ids = a`（freelist.go:234） → [主干] `f.reindex`（freelist.go:238） |
| `freelist.read` | `freelist.go:163` | 条件分支：freelist.read: 条件 `count == 0xFFFF`（freelist.go:167）；freelist.read: 条件 `count == 0`（freelist.go:173）；freelist.read: 条件 `else`（freelist.go:175）；成立时调用 `sort.Sort`（freelist.go:181）、`pgids`（第5章）（freelist.go:181） |
| `freelist.read` | `freelist.go:163` | 源码顺序：[状态写入] `f.ids = nil`（freelist.go:174） → [主干] `f.reindex`（freelist.go:185） |
| `DB.mmap` | `db.go:245` | 条件分支：DB.mmap: 条件 `err != nil`（db.go:250）；DB.mmap: 条件 `int(info.Size()) < db.pageSize*2`（db.go:252）；成立时调用 `info.Size`（db.go:252）；DB.mmap: 条件 `size < minsz`（db.go:258）；DB.mmap: 条件 `err != nil`（db.go:262）；DB.mmap: 条件 `db.rwtx != nil`（db.go:267）；成立时调用 `db.rwtx.root.dereference`（db.go:268）；DB.mmap: 条件 `err != nil`（db.go:272）；DB.mmap: 条件 `err != nil`（db.go:277）；DB.mmap: 条件 `err0 != nil && err1 != nil`（db.go:290） |
| `DB.mmap` | `db.go:245` | 失败路径：DB.mmap: 失败返回 `return fmt.Errorf("mmap stat error: %s", err)`（db.go:251）；DB.mmap: 失败返回 `return fmt.Errorf("file size too small")`（db.go:253）；DB.mmap: 失败返回 `return err`（db.go:263）；DB.mmap: 失败返回 `return err`（db.go:273）；DB.mmap: 失败返回 `return err`（db.go:278）；DB.mmap: 失败返回 `return err0`（db.go:291） |
| `DB.mmap` | `db.go:245` | 源码顺序：[主干] `db.mmaplock.Lock`（db.go:246） → [主干] `db.file.Stat`（db.go:249） → [实参求值] `info.Size`（db.go:257） → [持久化] `db.mmapSize`（db.go:261） → [主干] `db.munmap`（db.go:272） → [主干] `db.page`（db.go:282） → [状态写入] `db.meta0 = db.page(0).meta()`（db.go:282） → [状态写入] `db.meta1 = db.page(1).meta()`（db.go:283） |
| `DB.mmap` | `db.go:245` | 源码顺序（续）：[校验] `db.meta0.validate`（db.go:288） → [校验] `db.meta1.validate`（db.go:289） |
| `DB.Update` | `db.go:581` | 条件分支：DB.Update: 条件 `err != nil`（db.go:583）；DB.Update: 条件 `err != nil`（db.go:600）；成立时调用 `t.Rollback`（db.go:601）；DB.Update: 嵌套块内调用 `t.rollback`（db.go:590） |
| `DB.Update` | `db.go:581` | 失败路径：DB.Update: 失败返回 `return err`（db.go:584）；DB.Update: 失败返回 `return err`（db.go:602） |
| `DB.Update` | `db.go:581` | 恢复/清理：DB.Update: 恢复/清理 分支调用 `t.rollback`（db.go:590）；DB.Update: 恢复/清理 条件 `err != nil` 下调用 `t.Rollback`（db.go:601） |
| `DB.Update` | `db.go:581` | 源码顺序：[主干] `db.Begin`（db.go:582） → [状态写入] `t.managed = true`（db.go:595） → [持久化] `t.Commit`（db.go:605） |
| `freelist.count` | `freelist.go:36` | 源码顺序：[主干] `f.free_count`（freelist.go:37） → [主干] `f.pending_count`（freelist.go:37） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `freelist.reindex` | `freelist.go:242` | 循环：freelist.reindex: 循环 `for _, id := range f.ids`（freelist.go:244）；freelist.reindex: 循环 `for _, pendingIDs := range f.pending`（freelist.go:247） |
| `freelist.reindex` | `freelist.go:242` | 源码顺序：[状态写入] `f.cache = make(map[pgid]bool, len(f.ids))`（freelist.go:243） → [状态写入] `f.cache[id] = true`（freelist.go:245） → [状态写入] `f.cache[pendingID] = true`（freelist.go:249） |
| `batch.safelyCall` | `db.go:762` | 条件分支：batch.safelyCall: 条件 `p != nil`（db.go:764） |
| `batch.safelyCall` | `db.go:762` | 失败路径：batch.safelyCall: 失败返回 `err = panicked{p}`（db.go:765） |
| `freelist.copyall` | `freelist.go:56` | 循环：freelist.copyall: 循环 `for _, list := range f.pending`（freelist.go:58） |
| `freelist.copyall` | `freelist.go:56` | 源码顺序：[实参求值] `f.pending_count`（freelist.go:57） → [主干] `sort.Sort`（freelist.go:61） |
| `DB.meta` | `db.go:803` | 条件分支：DB.meta: 条件 `db.meta1.txid > db.meta0.txid`（db.go:809）；DB.meta: 条件 `err == nil`（db.go:815）；DB.meta: 条件 `err == nil`（db.go:817） |
| `DB.meta` | `db.go:803` | 失败路径：DB.meta: 失败返回 `panic("bolt.DB.meta(): invalid meta pages")`（db.go:823） |
| `DB.meta` | `db.go:803` | 源码顺序：[校验] `metaA.validate`（db.go:815） → [校验] `metaB.validate`（db.go:817） |
| `DB.close` | `db.go:404` | 条件分支：DB.close: 条件 `!db.opened`（db.go:405）；DB.close: 条件 `err != nil`（db.go:417）；DB.close: 条件 `db.file != nil`（db.go:422）；成立时调用 `funlock`（db.go:426）、`log.Printf`（db.go:427）、`db.file.Close`（db.go:432）；DB.close: 条件 `err != nil`（db.go:432） |
| `DB.close` | `db.go:404` | 失败路径：DB.close: 失败返回 `return err`（db.go:418）；DB.close: 失败返回 `return fmt.Errorf("db file close: %s", err)`（db.go:433） |
| `DB.close` | `db.go:404` | 恢复/清理：DB.close: 恢复/清理 条件 `db.file != nil` 下调用 `db.file.Close`（db.go:432） |
| `DB.close` | `db.go:404` | 源码顺序：[状态写入] `db.opened = false`（db.go:409） → [状态写入] `db.freelist = nil`（db.go:411） → [状态写入] `db.ops.writeAt = nil`（db.go:414） → [主干] `db.munmap`（db.go:417） → [状态写入] `db.file = nil`（db.go:435） → [状态写入] `db.path =`（db.go:438） |
| `DB.init` | `db.go:343` | 条件分支：DB.init: 条件 `err != nil`（db.go:379）；DB.init: 条件 `err != nil`（db.go:382） |
| `DB.init` | `db.go:343` | 循环：DB.init: 循环 `for i := 0; i < 2; i++`（db.go:349） |
| `DB.init` | `db.go:343` | 失败路径：DB.init: 失败返回 `return err`（db.go:380）；DB.init: 失败返回 `return err`（db.go:383） |
| `DB.init` | `db.go:343` | 源码顺序：[主干] `os.Getpagesize`（db.go:345） → [状态写入] `db.pageSize = os.Getpagesize()`（db.go:345） → [状态写入] `p.id = pgid(i)`（db.go:351） → [状态写入] `p.flags = metaPageFlag`（db.go:352） → [状态写入] `m.magic = magic`（db.go:356） → [状态写入] `m.version = version`（db.go:357） → [状态写入] `m.pageSize = uint32(db.pageSize)`（db.go:358） → [状态写入] `m.freelist = 2`（db.go:359） |
| `DB.init` | `db.go:343` | 源码顺序（续）：[状态写入] `m.root = bucket{root: 3}`（db.go:360） → [状态写入] `m.pgid = 4`（db.go:361） → [状态写入] `m.txid = txid(i)`（db.go:362） → [状态写入] `m.checksum = m.sum64()`（db.go:363） → [主干] `db.pageInBuffer`（db.go:367） → [状态写入] `p.count = 0`（db.go:370） → [持久化] `db.ops.writeAt`（db.go:379） |
| `meta.validate` | `db.go:983` | 条件分支：meta.validate: 条件 `m.magic != magic`（db.go:984）；meta.validate: 条件 `m.version != version`（db.go:986）；meta.validate: 条件 `m.checksum != 0 && m.checksum != m.sum64()`（db.go:988）；成立时调用 `m.sum64`（db.go:988） |
| `meta.validate` | `db.go:983` | 失败路径：meta.validate: 失败返回 `return ErrInvalid`（db.go:985）；meta.validate: 失败返回 `return ErrVersionMismatch`（db.go:987）；meta.validate: 失败返回 `return ErrChecksum`（db.go:989） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `DB.mmapSize` | `db.go:308` | 条件分支：DB.mmapSize: 条件 `size > maxMapSize`（db.go:317）；DB.mmapSize: 条件 `remainder > 0`（db.go:323）；DB.mmapSize: 条件 `(sz % pageSize) != 0`（db.go:330）；DB.mmapSize: 条件 `sz > maxMapSize`（db.go:335） |
| `DB.mmapSize` | `db.go:308` | 循环：DB.mmapSize: 循环 `for i := uint(15); i <= 30; i++`（db.go:310） |
| `DB.mmapSize` | `db.go:308` | 失败路径：DB.mmapSize: 失败返回 `return 0, fmt.Errorf("mmap too large")`（db.go:318） |
| `DB.Begin` | `db.go:459` | 条件分支：DB.Begin: 条件 `writable`（db.go:460）；成立时调用 `db.beginRWTx`（db.go:461） |
| `DB.Begin` | `db.go:459` | 源码顺序：[主干] `db.beginTx`（db.go:463） |
| `freelist.pending_count` | `freelist.go:46` | 循环：freelist.pending_count: 循环 `for _, list := range f.pending`（freelist.go:48） |
| `DB.munmap` | `db.go:298` | 条件分支：DB.munmap: 条件 `err != nil`（db.go:299）；成立时调用 `err.Error`（db.go:300） |
| `DB.munmap` | `db.go:298` | 失败路径：DB.munmap: 失败返回 `return fmt.Errorf("unmap error: " + err.Error())`（db.go:300） |
| `meta.sum64` | `db.go:1018` | 源码顺序：[主干] `fnv.New64a`（db.go:1019） → [实参求值] `unsafe.Offsetof`（db.go:1020） → [持久化] `h.Write`（db.go:1020） → [校验] `h.Sum64`（db.go:1021） |
| `DB.beginTx` | `db.go:466` | 条件分支：DB.beginTx: 条件 `!db.opened`（db.go:478）；成立时调用 `db.mmaplock.RUnlock`（db.go:479）、`db.metalock.Unlock`（db.go:480） |
| `DB.beginTx` | `db.go:466` | 失败路径：DB.beginTx: 失败返回 `return nil, ErrDatabaseNotOpen`（db.go:481） |
| `DB.beginTx` | `db.go:466` | 恢复/清理：DB.beginTx: 恢复/清理 条件 `!db.opened` 下调用 `db.mmaplock.RUnlock`（db.go:479）；DB.beginTx: 恢复/清理 条件 `!db.opened` 下调用 `db.metalock.Unlock`（db.go:480） |
| `DB.beginTx` | `db.go:466` | 源码顺序：[主干] `db.metalock.Lock`（db.go:470） → [主干] `db.mmaplock.RLock`（db.go:475） → [主干] `t.init`（db.go:486） → [状态写入] `db.txs = append(db.txs, t)`（db.go:489） → [清理] `db.metalock.Unlock`（db.go:493） → [主干] `db.statlock.Lock`（db.go:496） → [状态写入] `db.stats.TxN ++`（db.go:497） → [状态写入] `db.stats.OpenTxN = n`（db.go:498） |
| `DB.beginTx` | `db.go:466` | 源码顺序（续）：[清理] `db.statlock.Unlock`（db.go:499） |
| `DB.beginRWTx` | `db.go:504` | 条件分支：DB.beginRWTx: 条件 `db.readOnly`（db.go:506）；DB.beginRWTx: 条件 `!db.opened`（db.go:520）；成立时调用 `db.rwlock.Unlock`（db.go:521）；DB.beginRWTx: 条件 `minid > 0`（db.go:537）；成立时调用 `db.freelist.release`（db.go:538） |
| `DB.beginRWTx` | `db.go:504` | 循环：DB.beginRWTx: 循环 `for _, t := range db.txs`（db.go:532） |
| `DB.beginRWTx` | `db.go:504` | 失败路径：DB.beginRWTx: 失败返回 `return nil, ErrDatabaseReadOnly`（db.go:507）；DB.beginRWTx: 失败返回 `return nil, ErrDatabaseNotOpen`（db.go:522） |
| `DB.beginRWTx` | `db.go:504` | 恢复/清理：DB.beginRWTx: 恢复/清理 条件 `!db.opened` 下调用 `db.rwlock.Unlock`（db.go:521）；DB.beginRWTx: 恢复/清理 条件 `minid > 0` 下调用 `db.freelist.release`（db.go:538） |
| `DB.beginRWTx` | `db.go:504` | 源码顺序：[主干] `db.rwlock.Lock`（db.go:512） → [主干] `db.metalock.Lock`（db.go:516） → [主干] `t.init`（db.go:527） → [状态写入] `db.rwtx = t`（db.go:528） |

### 1.5.3 源码摘录

**`db.go:45-60`**

```go
// db.go:45-60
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
// ... 省略：其余 70 行未展示（完整块 db.go:45-130）
```

## 1.6 模块版图

第1章覆盖 1 个包（bolt）中的 8 个核心单元、1,038 行实现；所在包规模是 `bolt`（4,541 行）。

从职责边界看，`bolt` 是本章的阅读主轴，属基础层：它包含 23 个生产文件、4,541 行实现。核心单元集中在 `DB`、`freelist`、`Open`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；
第1章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 1.7 核心类型

下表按规模列出 `bolt` 的前 5 个类型（第1章）。

### 1.7.1 `bolt`

`bolt` 的类型与函数混合以 `DB`、`freelist` 为先导；下表按规模列出候选类型，行数与公开入口数用于安排阅读顺序。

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

## 1.8 关键 API 与源码坐标

<!-- generated:api -->

本章范围内共 14 个公开入口，分布在 3 个类型或函数中（全章 6 个单元，其中 3 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §1.8.3。

- `DB.Batch()` — `db.go:660`
- `DB.Begin()` — `db.go:459`
- `DB.Close()` — `db.go:391`
- `DB.GoString()` — `db.go:138`
- `DB.Info()` — `db.go:787`
- `DB.IsReadOnly()` — `db.go:890`
<!-- /generated -->

### 1.8.1 公开单元分类

<!-- generated:type-list -->

下表按核心单元种类分开计数（类型 / 函数 / 常量）；公开入口数列与 §1.8.3 的入口清单一致。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 5 | 1 | 0 | 14 |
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

本章公开的实质单元共 5 个，逐项列出名称与源码坐标。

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

本章源码切片来自 `bolt` 1 个包共 7 条失败入口（panic 7 条）。失败入口只统计适配器记录的显式终止点（panic / 断言 / throw 等）；可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `panic` | panic | bolt.DB.meta(): invalid meta pages | `db.go:823` |
| `panic` | panic | root bucket pgid (%d) above high water mark (%d) | `db.go:1002` |
| `panic` | panic | freelist pgid (%d) above high water mark (%d) | `db.go:1004` |
| `panic` | panic | assertion failed: | `db.go:1027` |
| `panic` | panic | invalid page allocation: %d | `freelist.go:75` |
| `panic` | panic | cannot free page 0 or 1: %d | `freelist.go:113` |
| `panic` | panic | page %d already freed | `freelist.go:121` |
<!-- /generated -->

### 1.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 57 条可解析路径；按入口→落点去重并剔除异常工厂与纯工具类终点后为 47 条，实际列出 20 条。
按跳数降序下表最多列出 20 行，其余 27 条不在表内。每一跳都在源码里，断链处标为静态解析中断，不猜目标。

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

1. 先读 `bolt` 的包入口说明与 `DB`，建立第1章的职责边界。
2. 再读 `DB` 的 12 个公开入口，确认它对标准库/外部包 `unsafe` 的调用与失败返回边界。
3. 最后按 §1.8 的坐标表补读 `bolt` 的其余实现，关注容量与失败路径。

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
- **失败入口主题**：共 40 条（assert 20 条、panic 20 条）；例 `bucket.go:556`
<!-- /generated -->

## 1.12 常见误区

- **误区**（第1章）：将 `bolt` 的 0 个项目内依赖理解成 `DB` 没有外部边界。
**为什么**：第1章清单仍记录 16 个标准库/第三方导入（首项 `unsafe`）；入口仍通过 import 与运行库耦合。

- **误区**（第1章）：将第1章记录的 7 个失败入口当成 `bolt` 的全部失败面。
**为什么**：`db.go:823` 的 panic 触发条件是「bolt.DB.meta(): invalid meta pages」；其余入口是否失败要沿 §1.8 的调用表核对。

## 1.13 术语对照

第1章出现的专业术语与书末术语表的对应关系：

- **batch**（第1章）：第1章涉及的类型 `batch`。定义于 `db.go:690`，源码跨度 50 行；源码未附注释，按声明为类型，50 行、0 个公开入口（[术语表](back/glossary.md)）。
- **bolt**（第1章）：第 1、2、3、4、5 章主责源码包。包含 23 个生产文件、4,541 行实现，清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Bucket**（第1章）：第2章涉及的类型 `Bucket`。定义于 `bucket.go:36`，源码跨度 593 行（[术语表](back/glossary.md)）。
- **bucket**（第1章）：第2章涉及的类型 `bucket`。定义于 `bucket.go:56`，源码跨度 4 行（[术语表](back/glossary.md)）。
- **DB**（第1章）：第1章涉及的类型 `DB`。定义于 `db.go:45`，源码跨度 570 行。公开入口 12 个（如 `Batch`、`Begin`、`Close`、`GoString`）（[术语表](back/glossary.md)）。
- **freelist**（第1章）：第1章涉及的类型 `freelist`。定义于 `freelist.go:11`，源码跨度 201 行（[术语表](back/glossary.md)）。
- **meta**（第1章）：第1章涉及的类型 `meta`。定义于 `db.go:970`，源码跨度 45 行；源码未附注释，按声明为类型，45 行、0 个公开入口（[术语表](back/glossary.md)）。
- **Open**（第1章）：第1章涉及的函数 `Open`。定义于 `db.go:150`，源码跨度 92 行。公开入口 1 个（如 `Open`）（[术语表](back/glossary.md)）。

## 1.14 回顾与导航

### 1.14.1 本章小结

本章覆盖 1 个包中的 8 个核心单元（2 个文件、1,038 行），主干为 `bolt`；核心单元包括 `DB`（type，12 个公开入口）、`freelist`（包内 type，无公开入口）、
`Open`（function，1 个公开入口）；主路径围绕机制 `Open`（`db.go:150`） 展开。
规模上，所属包 `bolt` 共 23 个生产文件、4,541 行，与 `DB`（12 个公开入口） 构成本章主干范围；记录项目内依赖 0 个、标准库/第三方导入 16 个。
- 关键入口与源码坐标见 §1.8；本章记录不变量 8 条、失败入口 7 条。
- 单元规模与源码注释职责在 §1.7 表格列出。

### 1.14.2 延伸思考

**1. 🟢★ `DB` 的入口包括 `Batch`、`Begin`、`Close`、`GoString`：挑一个入口沿 `bolt` 的调用路径说明它读取和写回哪些状态。**

> 提示：入口坐标列在 §1.8；先确认 `DB` 的声明行，再沿调用路径核对状态变化。
> 回顾：§1.8 的 `DB` 入口

**2. 🟢★★ 在 `bolt` 的失败入口 `db.go:823`（panic：bolt.DB.meta(): invalid meta pages）上：说明触发条件与调用方如何得到失败结果。**

> 提示：失败路径表在 §1.8；对照 `db.go:823` 所在方法的分支，确认失败前哪些状态已经改变。
> 回顾：§1.8 的失败路径表

**3. 🔵★★★ 围绕 `db.go:29` 记录的注释「do not have a unified buffer cache (UBC) and writes must be synchronized using the msync(2) syscall」：`DB` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §1.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§1.8 的不变量表

**4. 🟠★★★★ 沿 `Batch`（`db.go:660`）到 `DB.meta`（`db.go:803`）的 5 跳调用：标出每一跳改变了哪个状态。**

> 提示：调用路径表在 §1.8；从 ``db.go:660`` 出发逐步核对调用点与落点坐标。
> 回顾：§1.8 的调用路径表

### 1.14.3 阅读检查清单

第1章给出 5 条自查项，逐条确认后再进入下一章。

1. `bolt` 有 0 个项目内依赖、16 个外部/标准库导入（首项 `unsafe`）；改动 `DB` 的公开入口时，为什么外部导入仍要单列核对？

2. 围绕 `DB` 核对 §1.8 的坐标：清单记录失败入口 7 个（如 `db.go:823`）与不变量 8 条（如 `db.go:29`）。能否各举一例，并分别指出它们在源码中的位置？

3. 在 `bolt` 的 23 个生产文件中定位 `DB`（570 行）的声明处，并说明它和所在文件 `db.go`（1,037 行）其余实现的分工。

4. 对照 `freelist`、`Open`、`meta`：结合 §1.7 的类型表说明 `DB` 的公开入口与这些单元之间的职责边界。

5. `freelist` 有 201 行、0 个公开入口；它为什么仍出现在第1章的调用路径里，承担了哪些内部协作？

### 1.14.4 跨章索引

<!-- generated:cross-index -->

第1章引用或共享的包如下；同一包拆成多章时列出全部主责章节（含本章），按章号顺序阅读。

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 1.14.5 延展阅读

- 第1章延伸阅读：详见第2章《bolt｜Bucket、BucketStats：基础支撑》。
