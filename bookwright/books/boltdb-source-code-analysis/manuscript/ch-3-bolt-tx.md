# 第3章 bolt｜Tx、TxStats：基础支撑

> **本章导读**：本章围绕 Tx 与 TxStats 两个组件。说明 Tx 如何承载事务的基础状态与操作入口。以及 TxStats 如何记录事务相关的统计信息；阅读时应关注二者之间的数据与控制流，
> 以及为支撑上层事务机制所做的职责划分与设计取舍。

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

第3章先按机制解释 1 个包（bolt）的职责与数据、控制流，再给出不变量、风险与设计取舍；包表、类型表与入口坐标作为支撑附录列在后面。

在 bolt 包中，Tx（tx.go:24）是事务状态与页面缓存的载体。TxStats（tx.go:627）记录页分配、节点重平衡、溢出与写盘耗时。txid（tx.go:14）标识事务编号；
三者共同支撑 Commit（tx.go:144，func (tx *Tx) Commit() error）这一核心机制。事务初始化由 Tx.init（tx.go:44）完成：先置 tx.db = db、tx.pages = nil，再令 tx.meta = &meta{} 并调用 db.meta（db.go:803）复制元数据。随后 tx.root = newBucket(tx)（bucket.go:62）、tx.root.bucket = &bucket{}、*tx.root.bucket = tx.meta.root；

仅当 tx.writable 成立时才执行 tx.pages = make(map[pgid]*page) 与 tx.meta.txid += txid(1)。Tx 的字段包括 writable、managed、db、meta、root、
pages、stats、commitHandlers 与 WriteFlag（tx.go:40）。其中 WriteFlag 供 WriteTo 等写相关方法指定打开数据库文件的标志。默认未设置，
对远大于可用内存的数据库可设为 syscall.O_DIRECT 以避免冲刷页缓存。

Commit 的入口先以 _assert(!tx.managed, "managed tx commit not allowed")（tx.go:145，_assert 位于 db.go:1025）拒绝托管事务提交，
再检查 tx.db == nil 返回 ErrTxClosed，若 !tx.writable 返回 ErrTxNotWritable。主干顺序为：tx.root.rebalance（tx.go:156）后，
若 tx.stats.Rebalance > 0 则执行 tx.stats.RebalanceTime += time.Since(startTime)；接着 tx.root.spill。失败即 tx.rollback 并返回 err。
成功后执行 tx.stats.SpillTime += time.Since(startTime)；

随后写入 tx.meta.root.root = tx.root.root。记录 opgid := tx.meta.pgid。
调用 tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))
（tx.go:176，freelist.free 位于 freelist.go:111，DB.page 位于 db.go:792），
并以 tx.allocate((tx.db.freelist.size() / tx.db.pageSize) + 1)为新空闲列表分配页面。失败则 tx.rollback 返回 err；
tx.db.freelist.write(p)失败同样 tx.rollback 返回 err。成功后置 tx.meta.freelist = p.id。

若 tx.meta.pgid > opgid，则调用 tx.db.grow(int(tx.meta.pgid+1) * tx.db.pageSize)。失败即 tx.rollback 返回 err。
之后 tx.write 失败即 tx.rollback 返回 err；若 tx.db.StrictMode 成立，则通过 tx.Check 收集错误。
len(errs) > 0 时 panic("check fail: " + strings.Join(errs, "\n"))。最后 tx.writeMeta 失败即 tx.rollback 返回 err。
成功后执行 tx.stats.WriteTime += time.Since(startTime)。

调用 tx.close 收尾，再依次执行 tx.commitHandlers 中的 fn，返回 nil。
Tx.OnCommit 通过 tx.commitHandlers = append(tx.commitHandlers, fn)登记这些回调。页面分配与写盘由若干协作方法完成。
Tx.allocate 调用 tx.db.allocate(count)。失败返回 nil, err，成功后置 tx.pages[p.id] = p、
tx.stats.PageCount ++与 tx.stats.PageAlloc += count * tx.db.pageSize。

Tx.write 先置 tx.pages = make(map[pgid]*page)并 sort.Sort(pages)。写页失败返回 err，随后 tx.stats.Write ++。
在 !tx.db.NoSync || IgnoreNoSync 时调用 fdatasync(tx.db)。失败返回 err，并在 buf[i] = 0 处清零缓冲。

Tx.writeMeta 以 tx.db.pageInBuffer(buf, 0)取得页、tx.meta.write(p)写入元数据，
再 tx.db.ops.writeAt(buf, int64(p.id)*int64(tx.db.pageSize))，失败返回 err；
在 !tx.db.NoSync || IgnoreNoSync 时调用 fdatasync(tx.db)，失败返回 err；最后 tx.stats.Write ++。Tx.page 在 tx.pages != nil 时查缓存。
否则回落到 tx.db.page(id)。回滚与关闭构成失败恢复路径。

Tx.Rollback 先以 _assert(!tx.managed, "managed tx rollback not allowed")拒绝托管事务。tx.db == nil 时返回 ErrTxClosed。
否则调用 tx.rollback。Tx.rollback 在 tx.db == nil 时直接返回；若 tx.writable 成立，
则调用 tx.db.freelist.rollback(tx.meta.txid)（tx.go:254，freelist.rollback 位于 freelist.go:147）并 tx.db.freelist.reload(tx.db.page(tx.db.meta().freelist))。随后 tx.close。
Tx.close 在 tx.db == nil 时返回；

若 tx.writable 成立，先取 tx.db.freelist.free_count()、tx.db.freelist.pending_count()与 tx.db.freelist.size()。
置 tx.db.rwtx = nil 并 tx.db.rwlock.Unlock，再在 tx.db.statlock.Lock 下写入 tx.db.stats.FreePageN = freelistFreeN、
tx.db.stats.PendingPageN = freelistPendingN、tx.db.stats.FreeAlloc = (freelistFreeN + freelistPendingN) * tx.db.pageSize、
tx.db.stats.FreelistInuse = freelistAlloc 并 tx.db.stats.TxStats.add(&tx.stats)。

然后 tx.db.statlock.Unlock；否则调用 tx.db.removeTx(tx)。最后清空引用：tx.db = nil、tx.meta = nil、tx.root = Bucket{tx: tx}、
tx.pages = nil。统计与校验支撑事务可观测性。TxStats 的字段包括 PageCount、PageAlloc、CursorCount、NodeCount、NodeDeref、Rebalance、RebalanceTime、
Split、Spill、SpillTime、Write、WriteTime。TxStats.add 逐项累加。TxStats.Sub 逐项求差。
例如 diff.PageCount = s.PageCount - other.PageCount 直至 diff.WriteTime = s.WriteTime - other.WriteTime；db.go:947 的 Sub 与 db.

以下三张图共同说明第3章的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。

<!-- generated:architecture-map -->

如图 3-1 所示，本章 1 个源码包按职责分层。箭头标注包依赖方向，先据此建立第3章的系统地图。

**图 3-1: 标注单包职责与核心类型**

```text
<!-- 围栏 ch-3:3-1 -->
单包内部单元与依赖关系：
基础层 · 包 bolt（23 文件 · 4,541 行（本章 573 行））
  核心类型（tx.go · 3 个单元 · 573 行 · 公开入口 20 个）：
  ┌─────────────────────────────┐  ┌───────────────────────────┐  ┌──────────────────────────┐
  │ Tx                          │  │ TxStats                   │  │ txid                     │
  │ 类型 · 517 行 · 19 公开入口 │  │ 类型 · 55 行 · 1 公开入口 │  │ 类型 · 1 行 · 0 公开入口 │
  └─────────────────────────────┘  └───────────────────────────┘  └──────────────────────────┘
入向依赖 · 包 cmd/bolt（项目内调用方，依赖 `bolt`）
外部依赖（引用次数）：unsafe（11）、fmt（10）、os（6）、sort（5）、syscall（5）、time（5），另 10 个

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt

读图：包行下拆出该源码文件的核心类型节点，标注类型、行数与公开入口；外部依赖单列引用次数；
箭头为项目内包依赖（数字为引用次数）
<!-- 示意：单包内部单元与依赖关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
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
pages: map[pgid]*page（tx.go:30）、stats: TxStats（tx.go:31）、commitHandlers: []func()（tx.go:32）
RebalanceTime: time.Duration（tx.go:641）、SpillTime: time.Duration（tx.go:646）
WriteTime: time.Duration（tx.go:650）
方法调用协作者：freelist（tx.go:386）

类型协作（箭头为可证源码调用点与字段类型边）：
  ├─   Tx ──方法调用──▶ Bucket（tx.go:115）
  ├─   Tx ──字段 root──▶ Bucket（tx.go:29）
  ├─   Tx ──字段 db──▶ DB（tx.go:27）
  ├─   Tx ──方法调用──▶ DB（tx.go:580）
  ├─   Tx ──方法调用──▶ TxStats（tx.go:280）
  ├─   Tx ──字段 stats──▶ TxStats（tx.go:31）
  └─   Tx ──方法调用──▶ freelist（tx.go:386）
  └─   TxStats ──字段 RebalanceTime──▶ Duration（tx.go:641）
图例：字段＝字段类型边；方法调用＝可证调用点；方法引用＝调用协作者
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 3-3 所示，1 条关键调用路径按起止顺序列出。箭头区分可证主干与条件分支，坐标可回查第3章源码。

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
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（条件 tx.go:163，调用 tx.go:164）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（条件 tx.go:178，调用 tx.go:179）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（条件 tx.go:182，调用 tx.go:183）
  ├─ [仅条件或失败路径进入：tx.meta.pgid > opgid] tx.db.grow（条件 tx.go:189，调用 tx.go:190）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（条件 tx.go:190，调用 tx.go:191）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（条件 tx.go:198，调用 tx.go:199）
  ├─ [仅条件或失败路径进入：tx.db.StrictMode；调用 `tx.Check`、`err.Error`] tx.Check（条件
tx.go:205，调用 tx.go:206）
  ├─ [仅条件路径进入（无调用）：len(errs) > 0] len(errs) > 0（tx.go:215）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（条件 tx.go:221，调用 tx.go:222）
<!-- 示意：Commit 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 3.2 经典设计与风险要点

### 3.2.1 证据约束综述

<!-- longform:architecture -->

第3章涉及 1 个包中的 3 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `Tx` 为主干（`tx.go:24`）。`TxStats` 为下一级支撑（`tx.go:627`）。

`Tx`（`tx.go:24`）的字段模型：`writable`: bool（`tx.go:25`）、`managed`: bool（`tx.go:26`）、
`db`: *DB（`tx.go:27`）、`meta`: *meta（`tx.go:28`）、`root`: Bucket（`tx.go:29`）、
`pages`: map[pgid]*page（`tx.go:30`）；共 9 项，其余见数据模型表；类型分布 bool 2 项、*DB 1 项、
*meta 1 项、Bucket 1 项、TxStats 1 项、[]func() 1 项、int 1 项、map[pgid]*page 1 项。

`TxStats`（`tx.go:627`）的字段模型：`PageCount`: int（`tx.go:629`）、`PageAlloc`: int（`tx.go:630`）、`CursorCount`: int（`tx.go:633`）、
`NodeCount`: int（`tx.go:636`）、`NodeDeref`: int（`tx.go:637`）、`Rebalance`: int（`tx.go:640`）；共 12 项，其余见数据模型表；类型分布 int 9 项、
time.Duration 3 项。

关键流程从 `Commit`（`tx.go:144`）经 3 跳到 `freelist.allocate`（`freelist.go:67`）。路径明细见 §3.3.2。

约束示例见 `tx.go:20`：「IMPORTANT: You must commit or rollback transactions when you are done with them」；失败示例见 `tx.go:145`：
「managed tx commit not allowed」；第3章共记录不变量 2 条、失败入口 3 条。

<!-- /longform:architecture -->

### 3.2.2 核心类型与证据坐标

- `Tx`（`bolt`，type）：声明坐标 `tx.go:24`。规模与公开入口见 §3.7 表。
- `TxStats`（`bolt`，type）：声明坐标 `tx.go:627`。规模与公开入口见 §3.7 表。
- `txid`（`bolt`，type）：声明坐标 `tx.go:14`。规模与公开入口见 §3.7 表；包内类型/标识符声明，无公开入口。

### 3.2.3 关键协作路径

- `Check`（`tx.go:377`）→ `freelist.free_count`（`freelist.go:41`），3 跳。
- `Commit`（`tx.go:144`）→ `freelist.allocate`（`freelist.go:67`），3 跳。
- `CopyFile`（`tx.go:355`）→ `Tx.Size`（`tx.go:75`），3 跳。
- 清单共记录 63 条可解析路径；其余路径的入口与落点见 §3.8.5。

<!-- generated:design-risks -->

### 3.2.4 设计约束与风险要点

- **依赖角色**：第3章`bolt`（基础层，被项目内包依赖 1 处）。
<!-- /generated -->

### 3.2.5 源码摘录

以下摘录对应 `tx.go:24-41`，用于核对实现与注释摘要是否一致：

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

该摘录取自 `Tx` 的`struct` 处，先对照上文的职责判断，再沿调用路径核对参数与返回值。

## 3.3 关键流程与协作机制

第3章先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 3.3.1 机制综述

<!-- longform:flows -->

把 tx.meta 复制为 meta 的副本，用 newBucket 构造 tx.root 并把 tx.meta.root 复制进 tx.root.bucket；当 tx.writable 成立时，
Tx.init 建立 tx.pages 映射并把 tx.meta.txid 加一。它先以 _assert(!tx.managed, "managed tx commit not allowed") 拒绝托管事务提交，
再在 tx.db == nil 时返回 ErrTxClosed、在 !tx.writable 时返回 ErrTxNotWritable。提交主路径依次执行 tx.root.rebalance、tx.root.spill、
释放旧 freelist 页并调用 tx.allocate 为新 freelist 分配页、tx.db.freelist.write、tx.write、tx.writeMeta。

最后 tx.close 并执行 tx.commitHandlers。状态变化在提交过程中逐步收束：
tx.stats.RebalanceTime += time.Since(startTime) 只在 tx.stats.Rebalance > 0 时累加。
tx.stats.SpillTime += time.Since(startTime) 在 spill 成功后累加。tx.meta.root.root = tx.root.root 把根桶页号写回元数据。
tx.meta.freelist = p.id 记录新 freelist 页号。tx.stats.WriteTime += time.Since(startTime) 在 tx.writeMeta 成功后累加。
用 tx.db.ops.writeAt 写入，并在 !tx.db.NoSync || IgnoreNoSync 时调用 fdatasync。

随后 tx.stats.Write ++。同样在需要时调用 fdatasync。提交中的失败分支各自调用 tx.rollback 后返回错误：tx.root.spill 失败、tx.allocate 失败、
tx.db.freelist.write 失败、tx.db.grow 失败、tx.write 失败与 tx.writeMeta 失败都走这一路径；当 tx.db.StrictMode 成立时，Commit 调用 tx.Check 收集错误。
len(errs) > 0 时以 panic("check fail: " + strings.Join(errs, "\n")) 终止。tx.rollback（tx.go:249）在 tx.db == nil 时直接返回。

Tx.Rollback（tx.go:240）以 _assert(!tx.managed, "managed tx rollback not allowed") 拒绝托管事务回滚。
tx.close（tx.go:260）在 tx.writable 成立时读取 freelist.free_count、freelist.pending_count 与 freelist.size。清空 tx.db.rwtx、
释放 tx.db.rwlock。

只读事务走 tx.db.removeTx(tx) 分支；TxStats.Sub（tx.go:671）逐字段计算两个统计集的差值。TxStats.add（tx.go:653）逐字段累加。二者在 db.go 的 Sub、
add 与 removeTx 中被跨单元调用。
Tx.Check（tx.go:377）经 tx.check（tx.go:383）调用 freelist.count（freelist.go:36）与 freelist.free_count（freelist.go:41）。

把已释放页记入 freed、把页 0、页 1 与 freelist 页记入 reachable，再调用 tx.checkBucket（tx.go:418）遍历桶；
Commit 经 tx.allocate 落到 freelist.allocate（freelist.go:67）。Tx.WriteTo（tx.go:304）打开数据库文件、生成两个元数据页并写入，
再经 f.Seek 与 io.CopyN 复制剩余内容。其中调用 Tx.Size（tx.go:75）；Tx.Copy（tx.go:297）与 Tx.CopyFile（tx.go:355）都经 Tx.WriteTo 落到 Tx.Size。

Tx.Bucket（tx.go:100）、Tx.CreateBucket（tx.go:107）、Tx.CreateBucketIfNotExists（tx.go:114）、Tx.DeleteBucket、
Tx.ForEach 与 Tx.Cursor 都把操作转发到 Bucket 的对应方法。其中 CreateBucketIfNotExists 经 Bucket.CreateBucket 落到 Bucket.Cursor。
Tx.Page 经 freelist.freed 判断页是否空闲。Tx.OnCommit 把处理函数追加到 tx.commitHandlers。这些函数在 tx.close 之后执行。
Tx.rollback 经 freelist.rollback 与 freelist.reload 恢复 freelist 状态。相关路径还落到 freelist.reindex。不变量要求事务结束时必须提交或回滚。
只读事务必须回滚而不能提交；

Tx.WriteFlag 的注释说明默认不设标志适用于主要驻留内存的负载。数据库远大于可用内存时可设为 syscall.O_DIRECT 以避免冲刷页缓存。bolt 包依赖 unsafe、fmt、os、sort、syscall、time、
bytes、errors 等外部标准库或第三方包，项目内无出边依赖。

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

第3章记录的包级依赖与第1章所列相同，共 16 条（项目内 0 条、外部 16 条）；其中引用次数最高的是 `bolt` → `unsafe`。外部（标准库/第三方），11 次。

**流程约束与失败点**

- **调用路径**：第3章共 63 条，示例 `Check` → `freelist.free_count`（3 跳，`tx.go:377` → `freelist.go:41`）。
- **依赖协作**：第3章的依赖方向见“依赖方向”一节；示例 `bolt` → `unsafe`，外部（标准库/第三方），11 次。
- **不变量**：第3章共记录 2 条，坐标 `tx.go:20`、`tx.go:239`。
- **失败入口**：第3章共记录 3 条，坐标 `tx.go:145`、`tx.go:216`、`tx.go:241`。
<!-- /generated -->

### 3.3.3 源码摘录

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

### 3.3.4 机制源码摘录

**`Commit（tx.go:144-236）`**

```go
// tx.go:144-236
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

	opgid := tx.meta.pgid

	// Free the freelist and allocate new pages for it. This will overestimate
	// the size of the freelist but not underestimate the size (which would be bad).
	tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))
	p, err := tx.allocate((tx.db.freelist.size() / tx.db.pageSize) + 1)
	if err != nil {
		tx.rollback()
		return err
	}
	if err := tx.db.freelist.write(p); err != nil {
		tx.rollback()
		return err
	}
	tx.meta.freelist = p.id

	// If the high water mark has moved up then attempt to grow the database.
	if tx.meta.pgid > opgid {
		if err := tx.db.grow(int(tx.meta.pgid+1) * tx.db.pageSize); err != nil {
			tx.rollback()
			return err
		}
	}

	// Write dirty pages to disk.
	startTime = time.Now()
	if err := tx.write(); err != nil {
		tx.rollback()
		return err
	}

	// If strict mode is enabled then perform a consistency check.
	// Only the first consistency error is reported in the panic.
	if tx.db.StrictMode {
		ch := tx.Check()
		var errs []string
		for {
			err, ok := <-ch
			if !ok {
				break
			}
			errs = append(errs, err.Error())
		}
		if len(errs) > 0 {
			panic("check fail: " + strings.Join(errs, "\n"))
		}
	}

	// Write meta to disk.
	if err := tx.writeMeta(); err != nil {
		tx.rollback()
		return err
	}
	tx.stats.WriteTime += time.Since(startTime)

	// Finalize the transaction.
	tx.close()

	// Execute commit handlers now that the locks have been removed.
	for _, fn := range tx.commitHandlers {
		fn()
	}

	return nil
}
```

## 3.4 经典设计与权衡

第3章围绕 3 个核心单元归纳机制链背后的经典设计选择、约束、代价与适用边界；依赖计数见“依赖方向”一节。

### 3.4.1 设计取舍综述

<!-- longform:tradeoffs -->

本章的经典设计取舍围绕 `Tx`、`TxStats`、`txid` 展开。依据来自源码注释与失败分支。

机制 `Commit`（`tx.go:144`）按源码顺序的可证主干依次调用：
`tx.root.rebalance` → `tx.root.spill` → `tx.db.freelist.free` → `tx.allocate` → `tx.db.freelist.write` → `tx.write` →
`tx.writeMeta` → `tx.close`（共 8 个阶段）。条件调用（仅条件成立时执行）`tx.db.grow`、`tx.Check` 不计入这 8 个阶段。

写盘顺序：`tx.write`（`tx.go:198`）在 `tx.writeMeta`（`tx.go:221`）之前。写盘前，源码已更新 `tx.meta.root.root`（`tx.go:170`）、
`tx.meta.freelist`（`tx.go:186`） 等 meta 字段。`tx.write` 的注释是「Write dirty pages to disk.」；
`tx.writeMeta` 的注释是「Write meta to disk.」。先写数据页、最后由 `tx.writeMeta` 写 meta；因此 meta 页在落盘时指向已经写出的数据页。

`tx.write`在 `tx.go:521` 调用 `fdatasync`。受条件 `!tx.db.NoSync || IgnoreNoSync`（`tx.go:520`） 控制。
`tx.writeMeta`在 `tx.go:558` 调用 `fdatasync`。受条件 `!tx.db.NoSync || IgnoreNoSync`（`tx.go:557`） 控制。
两者之间夹着 `tx.Check`（`tx.go:206`）（条件 `tx.db.StrictMode`，`tx.go:205`）。

双 meta 页轮换：`meta.write` 把 `p.id` 设为 `pgid(m.txid % 2)`（`db.go:1008`）；
`DB.meta` 的注释写明「We have to return the meta with the highest txid which doesn't fail validation.」（`db.go:804`）。

并发契约：`Tx.Check` 返回 `<-chan error`。入口在 `tx.go:378` 创建 channel 并以 `go tx.check` 在 goroutine 中运行（`tx.go:379`）。
随后把 channel 返回给调用方。`Commit` 在条件 `tx.db.StrictMode`（`tx.go:205`） 成立时从该 channel 逐条读取错误直到 channel 关闭，并在有错时 panic 终止提交；
注释称只报告首个错误，但实际实现（`tx.go:213-216`）收集全部错误并拼接后 `panic("check fail: " + strings.Join(errs, "\n"))`。注释与实际实现不一致，以代码为准。

`Commit`先以断言 `_assert(!tx.managed, "managed tx commit not allowed")`（`tx.go:145`） 直接拒绝无效调用，再以 `tx.db == nil`、
`!tx.writable`（`tx.go:146`、`tx.go:148`）直接拒绝无效调用。把校验放在首个状态写入之前，避免先改状态再失败。进入写路径后，
6 处失败返回都先调用 `tx.rollback`（如 `tx.go:164`）再返回错误。用一次回滚换取调用方不必处理半完成状态。另有 1 处以 panic 终止流程（`tx.go:216`）。这类失败不再走回滚路径。

失败入口的 2 条断言围绕字段 `managed`：`tx.go:145`「managed tx commit not allowed」、`tx.go:241`「managed tx rollback not allowed」。
在调用入口处直接以断言拒绝。

初始化边界：`Tx.init` 在 `db.meta`（`tx.go:50`）处复制状态（注释「Copy the meta page since it can be changed by the writer.」）；
条件 `tx.writable`（`tx.go:58`）成立时才进入 `txid`（`tx.go:60`）；复制出的副本让不同事务各自持有独立视图，写者之后的修改不会改动已打开事务看到的状态。

收束路径：`Tx.close` 在条件 `tx.writable`（`tx.go:264`）成立时按源码顺序执行 `tx.db.freelist.free_count`、`pending_count`、
`size`（`tx.go:266`）、置 `tx.db.rwtx = nil`（`tx.go:271`）、`tx.db.rwlock.Unlock`（`tx.go:272`）、`tx.db.statlock.Lock`、
写入 `tx.db.stats.FreePageN` 等 4 项状态（`tx.go:276`）、`tx.db.stats.TxStats.add`（`tx.go:280`）、`tx.db.statlock.Unlock`。
另一分支走 `tx.db.removeTx`。收尾清空 `tx.db`、`tx.meta`、`tx.root`、`tx.pages`（`tx.go:287`）。

统计归并：`Tx.Commit` 的 `tx.stats.RebalanceTime`（`tx.go:158`）；
`Tx.allocate` 的 `tx.stats.PageCount`（`tx.go:467`） 等累计写入在 `Tx.close` 内通过 `tx.db.stats.TxStats.add`（`tx.go:280`） 合并。

受管标记：字段 `managed`（`tx.go:26`） 在入口断言中被检查。`Tx.Commit`、`Tx.Rollback` 的断言据此直接拒绝该调用；该标记由外层托管路径设置，事务自身不再执行被禁止的提交或回滚。

脏页缓存：字段 `pages`（`tx.go:30`） 记录本事务分配过的页；`Tx.allocate` 中写 `tx.pages[p.id]` = `p`（`tx.go:464`）。
`Tx.write` 中写 `tx.pages` = `make(map[pgid]*page)`（`tx.go:481`）。`Tx.close` 中写 `tx.pages` = `nil`（`tx.go:290`）。
`Tx.page` 先检查条件 `tx.pages != nil`（`tx.go:573`），命中缓存直接返回；未命中才调用 `tx.db.page`（`tx.go:580`） 读取页数据。

锁契约：`Tx.close` 在条件 `tx.writable` 下调用 `tx.db.rwlock.Unlock`（`tx.go:272`）；
`DB.removeTx` 调用 `db.mmaplock.RUnlock`（`db.go:547`）。写事务与只读事务分别在关闭路径释放写锁与 mmap 读锁；漏掉收束会让后续写事务或 mmap 重映射被阻塞。

- **取舍结论**（`tx.go:37`）：结论：默认不启用该标志，按负载需要再显式设置；理由：默认不设置标志，适合以内存为主的负载；数据库远大于可用内存时改用 O_DIRECT，避免冲刷操作系统页缓存。

- **取舍结论**（`tx.go:174`）：结论：按偏大的上界估算并分配所需页数；理由：高估只会多占一些空间，低估会破坏后续页分配安全，后果更坏。

- **取舍结论**（`tx.go:352`）：结论：复制整库期间保持一个读事务；理由：使复制进行期间数据库仍可被安全继续使用。

- **取舍结论**（`tx.go:372`）：结论：写事务上可并发执行该检查；理由：大库或子桶很多时会因缓存产生较高开销；只读事务可移除该开销，但代价是不能同时运行其他写事务。

约束与失败边界的坐标见相应事实表。

<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 3.4.2 核心设计证据

| 单元 | 类型 | 声明坐标 |
| --- | --- | --- |
| `Tx` | type | `tx.go:24` |
| `TxStats` | type | `tx.go:627` |
| `txid` | type | `tx.go:14` |

### 3.4.3 权衡与约束要点

- **核心单元**：`Tx`（`tx.go:24`）
- **依赖方向**：第3章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）
- **注释级取舍依据**：`tx.go:37`「By default, the flag is unset, which works well for mostly in-memory workloads.」；
`tx.go:48`「Copy the meta page since it can be changed by the writer.」；
`tx.go:84`「Cursor creates a cursor associated with the root bucket.」。
<!-- /generated -->

### 3.4.4 源码摘录

**`tx.go:14-14`**

```go
// tx.go:14-14
type txid uint64
```

### 3.4.5 机制源码摘录

**`DeleteBucket（tx.go:120-122）`**

```go
// tx.go:120-122
func (tx *Tx) DeleteBucket(name []byte) error {
	return tx.root.DeleteBucket(name)
}
```

## 3.5 深读要点

- `bolt` 占本章 100% 的包实现行数，公开单元 2 个；入口坐标见 §3.8。
- 第3章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `Tx` 有 19 个公开入口。

### 3.5.1 源码精读

Tx 位于 bolt 包，注释将其定义为数据库上的只读或读写事务，因此它处在数据库操作中承载一次事务上下文的位置。CopyFile 是 Tx 的公开方法，输入为文件路径 path 与文件模式 mode。
控制流首先以 os.OpenFile(path, os.O_RDWR|os.O_CREATE|os.O_TRUNC, mode) 打开或创建目标文件，若返回错误则直接返回该错误；随后调用 tx.Copy(f) 将事务内容写入该文件，
若 tx.Copy(f) 返回错误，则调用 f.Close() 并返回该错误；若 tx.Copy(f) 成功，则返回 f.Close() 的结果。该路径中目标文件的状态变化由打开时的 os.O_CREATE|os.O_TRUNC 标志决定。
写入动作由 tx.Copy(f) 承担，文件关闭由 f.Close() 完成。失败边界体现在两处具体分支：os.OpenFile 出错时直接返回。

tx.Copy(f) 出错时先关闭文件再返回错误。设计取舍上，CopyFile 把文件打开与关闭留在自身。把事务内容的复制委托给 tx.Copy(f)，使文件生命周期与事务复制逻辑分离。代价是调用方需通过返回值获知打开、
复制或关闭环节的结果。核心入口 `Commit` 的步骤链与条件分支已在 §3.3.1 展开（如图 3-3 所示）；本节只保留单元级增量，完整事实见 §3.5.2。

只读观测：只读观测 10 个：`Bucket`（`tx.go:100`）语义为 “Bucket retrieves a bucket by name.”；
`CreateBucket`（`tx.go:107`）语义为 “CreateBucket creates a new bucket.”；
`CreateBucketIfNotExists`（`tx.go:114`）语义为 “CreateBucketIfNotExists creates a new bucket if it doesn't already exist.”；
`Cursor`（第4章）（`tx.go:88`）语义为 “Cursor creates a cursor associated with the root bucket.”；

`DB`（`tx.go:70`）语义为 “DB returns a reference to the database that created the transaction.”；
`ID`（`tx.go:65`）语义为 “ID returns the transaction id.”；
`Page`（`tx.go:601`）语义为 “Page returns page information for a given page number.”；
`Size`（`tx.go:75`）语义为 “Size returns current database size in bytes as seen by this transaction.”；
`Stats`（`tx.go:93`）语义为 “Stats retrieves a copy of the current transaction statistics.”；

`Writable`（`tx.go:80`）语义为 “Writable returns whether the transaction can perform write operations.”。只读观测限制与分支：
`Bucket`（`tx.go:97-99`）：“Returns nil if the bucket does not exist.”、
“The bucket instance is only valid for the lifetime of the transaction.”；

`Cursor`（第4章）（`tx.go:84-87`）：
“All items in the cursor will return a nil value because all root bucket keys point to buckets.”、
“The cursor is only valid as long as the transaction is open.”、“Do not use a cursor after the transaction is closed.”；
`Page`（`tx.go:599-604`）：“This is only safe for concurrent use when used by a writable transaction.”；

分支 条件 `tx.db == nil` 时返回 `nil, ErrTxClosed`（`tx.go:602-603`）、
条件 `pgid(id) >= tx.meta.pgid` 时返回 `nil, nil`（`tx.go:604-605`）。

TxStats 位于 bolt 包，注释说明它表示事务所执行动作的统计信息。它承载的是一组按动作类别归集的计数与耗时字段，而不是事务本身的状态机；在系统里，它处在事务执行结果与统计消费方之间，供调用方读取事务产生的 PageCount、
PageAlloc、CursorCount、NodeCount、NodeDeref、Rebalance、RebalanceTime、Split、Spill、SpillTime、Write、WriteTime 等观测值。
这些字段的归属是 TxStats 结构体本身，Sub 方法不修改接收者。也不修改传入的 other，而是把逐字段相减的结果写入一个新的 TxStats 值并返回。关键路径集中在 tx.go:671 的 TxStats.Sub：
调用方以两个 TxStats 作为输入。

Sub 依次对 PageCount、PageAlloc、CursorCount、NodeCount、NodeDeref、Rebalance、RebalanceTime、Split、Spill、SpillTime、Write、
WriteTime 做 s 减 other 的差值计算。把每个差值赋给局部变量 diff 的同名字段，最后返回 diff。控制流是直线式的，没有条件分支；状态变化只发生在局部 diff 上，接收者与 other 的字段保持原值。
因此 Sub 的语义是“两个统计快照之间的逐字段差”。调用顺序上先有两侧的 TxStats 值，再经 Sub 得到差值。差值本身可作为新的 TxStats 继续参与后续比较。不变量方面，Sub 对每个字段都执行同一种减法。
字段之间不做交叉校验，也不对负差值做钳制或修正，所以结果字段的取值完全由两侧输入决定；由于返回的是值而非指针，调用方拿到的是独立副本，与输入不存在共享状态。

失败边界上，Sub 内部没有错误返回路径，也没有对 nil 输入做判空。传入 other 为 nil 时会在读取其字段处发生解引用；方法本身不涉及锁、缓存或日志等机制，其代价就是按字段逐一做减法并复制一个 TxStats 值。设计取舍上，
把差值计算收敛为返回新值的 Sub。使调用方能在不破坏原始统计的前提下比较两个快照。代价是每次调用都要构造并返回一份完整副本，且差值语义依赖调用方保证两侧统计来自可比较的同一口径。

在 bolt 包中，txid 位于 tx.go:14。以 type txid uint64 定义，是表示内部事务标识符的类型。该类型承载的是事务标识这一数值状态，其值域由 uint64 的取值决定。
注释摘要说明 txid represents the internal transaction identifier。就所给源码而言，txid 的职责限于以 uint64 形式表示内部事务标识符。源码未展示围绕该类型的其他操作或状态变化。

### 3.5.2 核心机制事实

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
| `TxStats.Sub` | `tx.go:671` | 源码顺序：<br>[状态写入] `diff.PageCount = s.PageCount - other.PageCount`（tx.go:673） →<br>[状态写入] `diff.PageAlloc = s.PageAlloc - other.PageAlloc`（tx.go:674） →<br>[状态写入] `diff.CursorCount = s.CursorCount - other.CursorCount`（tx.go:675） →<br>[状态写入] `diff.NodeCount = s.NodeCount - other.NodeCount`（tx.go:676） →<br>[状态写入] `diff.NodeDeref = s.NodeDeref - other.NodeDeref`（tx.go:677） →<br>[状态写入] `diff.Rebalance = s.Rebalance - other.Rebalance`（tx.go:678） →<br>[状态写入] `diff.RebalanceTime = s.RebalanceTime - other.RebalanceTime`（tx.go:679） →<br>[状态写入] `diff.Split = s.Split - other.Split`（tx.go:680） →<br>[状态写入] `diff.Spill = s.Spill - other.Spill`（tx.go:681） →<br>[状态写入] `diff.SpillTime = s.SpillTime - other.SpillTime`（tx.go:682） →<br>[状态写入] `diff.Write = s.Write - other.Write`（tx.go:683） →<br>[状态写入] `diff.WriteTime = s.WriteTime - other.WriteTime`（tx.go:684） |
| `Tx.rollback` | `tx.go:249` | 条件分支：<br>条件 `tx.db == nil`（tx.go:250）；<br>条件 `tx.writable`（tx.go:253）；成立时调用 `tx.db.freelist.rollback`(tx.meta.txid)（tx.go:254）、`tx.db.freelist.reload`(tx.db.page(tx.db.meta().freelist))（tx.go:255）、`tx.db.page`(tx.db.meta().freelist)（tx.go:255）、`tx.db.meta`（tx.go:255）；<br>恢复/清理：<br>当 `tx.writable` 成立时，调用 `tx.db.freelist.rollback`(tx.meta.txid)（tx.go:254）；<br>源码顺序：<br>[清理] `tx.close`（tx.go:257） |
| `Tx.allocate` | `tx.go:457` | 条件分支：<br>条件 `err != nil`（tx.go:459）；<br>失败路径：<br>失败返回 `return nil, err`（tx.go:460）；<br>源码顺序：<br>[主干] `tx.db.allocate`(count)（tx.go:458） →<br>[状态写入] `tx.pages[p.id] = p`（tx.go:464） →<br>[状态写入] `tx.stats.PageCount ++`（tx.go:467） →<br>[状态写入] `tx.stats.PageAlloc += count * tx.db.pageSize`（tx.go:468） |
| `Tx.writeMeta` | `tx.go:547` | 条件分支：<br>条件 `err != nil`（tx.go:554）；<br>条件 `!tx.db.NoSync \|\| IgnoreNoSync`（tx.go:557）；成立时调用 `fdatasync`(tx.db)（tx.go:558）；<br>条件 `err != nil`（tx.go:558）；<br>失败路径：<br>失败返回 `return err`（tx.go:555、tx.go:559）；<br>源码顺序：<br>[主干] `tx.db.pageInBuffer`(buf, 0)（tx.go:550） →<br>[持久化] `tx.meta.write`(p)（tx.go:551） →<br>[持久化] `tx.db.ops.writeAt`(buf, int64(p.id)*int64(tx.db.pageSize))（tx.go:554） →<br>[状态写入] `tx.stats.Write ++`（tx.go:564） |
| `Tx.Rollback` | `tx.go:240` | 条件分支：<br>条件 `tx.db == nil`（tx.go:242）；<br>失败路径：<br>断言 `_assert(!tx.managed, "managed tx rollback not allowed")`（tx.go:241）；<br>失败返回 `return ErrTxClosed`（tx.go:243）；<br>源码顺序：<br>[清理] `tx.rollback`（tx.go:245） |
| `Tx.WriteTo` | `tx.go:304` | 条件分支：<br>条件 `err != nil`（tx.go:307）；<br>条件 `err != nil`（tx.go:323）；<br>条件 `err != nil`（tx.go:333）；<br>条件 `err != nil`（tx.go:338）；<br>条件 `err != nil`（tx.go:345）；<br>失败路径：<br>失败返回 `return 0, err`（tx.go:308）；<br>失败返回 `return n, fmt.Errorf("meta 0 copy: %s", err)`（tx.go:324）；<br>失败返回 `return n, fmt.Errorf("meta 1 copy: %s", err)`（tx.go:334）；<br>失败返回 `return n, fmt.Errorf("seek: %s", err)`（tx.go:339）；<br>失败返回 `return n, err`（tx.go:346）；<br>源码顺序：<br>[主干] `os.OpenFile`(tx.db.path, os.O_RDONLY\|tx.WriteFlag, 0)（tx.go:306） →<br>[状态写入] `page.flags = metaPageFlag`（tx.go:315） →<br>[主干] `page.meta`（tx.go:316） →<br>[状态写入] `page.id = 0`（tx.go:319） →<br>[持久化] `w.Write`(buf)（tx.go:321） →<br>[状态写入] `page.id = 1`（tx.go:328） →<br>[主干] `f.Seek`(int64(tx.db.pageSize*2), os.SEEK_SET)（tx.go:338） →<br>[实参求值] `tx.Size`（tx.go:343） →<br>[主干] `io.CopyN`(w, f, tx.Size()-int64(tx.db.pageSize*2))（tx.go:343） →<br>[清理] `f.Close`（tx.go:349） |
| `Tx.write` | `tx.go:474` | 条件分支：<br>条件 `err != nil`（tx.go:500）；<br>条件 `!tx.db.NoSync \|\| IgnoreNoSync`（tx.go:520）；成立时调用 `fdatasync`(tx.db)（tx.go:521）；<br>条件 `err != nil`（tx.go:521）；<br>循环：<br>`for _, p := range tx.pages`（tx.go:477）；<br>`for _, p := range pages`（tx.go:485、tx.go:527）；<br>失败路径：<br>失败返回 `return err`（tx.go:501、tx.go:522）；<br>源码顺序：<br>[状态写入] `tx.pages = make(map[pgid]*page)`（tx.go:481） →<br>[主干] `sort.Sort`(pages)（tx.go:482） →<br>[状态写入] `tx.stats.Write ++`（tx.go:505） →<br>[状态写入] `buf[i] = 0`（tx.go:538） |
| `Tx.OnCommit` | `tx.go:137` | 源码顺序：<br>[状态写入] `tx.commitHandlers = append(tx.commitHandlers, fn)`（tx.go:138） |
| `Tx.check` | `tx.go:383` | 循环：<br>`for _, id := range all`（tx.go:388）；<br>`for i := uint32(0); i <= tx.page(tx.meta.freelist).overflow; i++`（tx.go:399）；<br>`for i := pgid(0); i < tx.meta.pgid; i++`（tx.go:407）；<br>源码顺序：<br>[实参求值] `tx.db.freelist.count`（tx.go:386） →<br>[主干] `tx.db.freelist.copyall`(all)（tx.go:387） →<br>[状态写入] `freed[id] = true`（tx.go:392） →<br>[主干] `tx.page`(0)（tx.go:397） →<br>[状态写入] `reachable[0] = tx.page(0)`（tx.go:397） →<br>[状态写入] `reachable[1] = tx.page(1)`（tx.go:398） →<br>[状态写入] `reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)`（tx.go:400） →<br>[校验] `tx.checkBucket`(&tx.root, reachable, freed, ch)（tx.go:404） |
| `Tx.close` | `tx.go:260` | 条件分支：<br>条件 `tx.db == nil`（tx.go:261）；<br>条件 `tx.writable`（tx.go:264）；成立时调用 `tx.db.freelist.free_count`（tx.go:266）、`tx.db.freelist.pending_count`（tx.go:267）、`tx.db.freelist.size`（tx.go:268）、`tx.db.rwlock.Unlock`（tx.go:272）、`tx.db.statlock.Lock`（tx.go:275）、`tx.db.stats.TxStats.add`(&tx.stats)（tx.go:280）、`tx.db.statlock.Unlock`（tx.go:281）；<br>条件 `else`（tx.go:282）；成立时调用 `tx.db.removeTx`(tx)（tx.go:283）；<br>恢复/清理：<br>当 `tx.writable` 成立时，调用 `tx.db.freelist.free_count`（tx.go:266）；<br>当 `tx.writable` 成立时，调用 `tx.db.rwlock.Unlock`（tx.go:272）；<br>当 `tx.writable` 成立时，调用 `tx.db.statlock.Unlock`（tx.go:281）；<br>当 `else` 成立时，调用 `tx.db.removeTx`(tx)（tx.go:283）；<br>源码顺序：<br>[状态写入] `tx.db.rwtx = nil`（tx.go:271） →<br>[状态写入] `tx.db.stats.FreePageN = freelistFreeN`（tx.go:276） →<br>[状态写入] `tx.db.stats.PendingPageN = freelistPendingN`（tx.go:277） →<br>[状态写入] `tx.db.stats.FreeAlloc = (freelistFreeN + freelistPendingN) * tx.db.pageSize`（tx.go:278） →<br>[状态写入] `tx.db.stats.FreelistInuse = freelistAlloc`（tx.go:279） →<br>[状态写入] `tx.db = nil`（tx.go:287） →<br>[状态写入] `tx.meta = nil`（tx.go:288） →<br>[状态写入] `tx.root = Bucket{tx: tx}`（tx.go:289） →<br>[状态写入] `tx.pages = nil`（tx.go:290） |
| `Tx.init` | `tx.go:44` | 条件分支：<br>条件 `tx.writable`（tx.go:58）；成立时调用 `txid`(1)（tx.go:60）；<br>源码顺序：<br>[状态写入] `tx.db = db`（tx.go:45） →<br>[状态写入] `tx.pages = nil`（tx.go:46） →<br>[状态写入] `tx.meta = &meta{}`（tx.go:49） →<br>[主干] `db.meta`（tx.go:50） →<br>[状态写入] `tx.root = newBucket(tx)`（tx.go:53） →<br>[状态写入] `tx.root.bucket = &bucket{}`（tx.go:54） →<br>[状态写入] `*tx.root.bucket = tx.meta.root`（tx.go:55） →<br>[状态写入] `tx.pages = make(map[pgid]*page)`（tx.go:59） →<br>[状态写入] `tx.meta.txid += txid(1)`（tx.go:60） |
| `Tx.Check` | `tx.go:377` | 源码顺序：<br>[校验] `tx.check`(ch)（tx.go:379） |
| `Tx.Copy` | `tx.go:297` | 失败路径：<br>失败返回 `return err`（tx.go:299）；<br>源码顺序：<br>[持久化] `tx.WriteTo`(w)（tx.go:298） |
| `Tx.page` | `tx.go:571` | 条件分支：<br>条件 `tx.pages != nil`（tx.go:573）；<br>源码顺序：<br>[主干] `tx.db.page`(id)（tx.go:580） |
| `TxStats.add` | `tx.go:653` | 源码顺序：<br>[状态写入] `s.PageCount += other.PageCount`（tx.go:654） →<br>[状态写入] `s.PageAlloc += other.PageAlloc`（tx.go:655） →<br>[状态写入] `s.CursorCount += other.CursorCount`（tx.go:656） →<br>[状态写入] `s.NodeCount += other.NodeCount`（tx.go:657） →<br>[状态写入] `s.NodeDeref += other.NodeDeref`（tx.go:658） →<br>[状态写入] `s.Rebalance += other.Rebalance`（tx.go:659） →<br>[状态写入] `s.RebalanceTime += other.RebalanceTime`（tx.go:660） →<br>[状态写入] `s.Split += other.Split`（tx.go:661） →<br>[状态写入] `s.Spill += other.Spill`（tx.go:662） →<br>[状态写入] `s.SpillTime += other.SpillTime`（tx.go:663） →<br>[状态写入] `s.Write += other.Write`（tx.go:664） →<br>[状态写入] `s.WriteTime += other.WriteTime`（tx.go:665） |
| `Tx.checkBucket` | `tx.go:418` | 条件分支：<br>条件 `b.root == 0`（tx.go:420）；<br>嵌套块内调用 `pgid`（tx.go:431）；<br>嵌套块内调用 `p.typ`（tx.go:443）；<br>嵌套块内调用 `b.Bucket`（tx.go:449）；<br>嵌套块内调用 `tx.checkBucket`（tx.go:450）；<br>循环：<br>`for i := pgid(0); i <= pgid(p.overflow); i++ {`（tx.go:431）；<br>源码顺序：<br>[主干] `b.tx.forEachPage`（tx.go:425） →<br>[状态写入] `reachable[id] = p`（tx.go:436） →<br>[主干] `b.ForEach`（tx.go:448） |
| `Tx.forEachPage` | `tx.go:584` | 条件分支：<br>条件 `(p.flags & branchPageFlag) != 0`（tx.go:591）；成立时调用 `p.branchPageElement`(uint16(i))（tx.go:593）、`tx.forEachPage`(elem.pgid, depth+1, fn)（tx.go:594）；<br>循环：<br>`for i := 0; i < int(p.count); i++ {`（tx.go:592）；<br>源码顺序：<br>[主干] `tx.page`(pgid)（tx.go:585） |

## 3.6 模块版图

第3章覆盖 1 个包（bolt）中的 3 个核心单元、573 行实现；所在包规模是 `bolt`（4,541 行）。（所选单元所在 1 个文件共 686 行，573 行为所选单元的实现行（不含注释与空行）。）

从职责边界看，`bolt` 是本章的阅读主轴，属基础层：它包含 23 个生产文件、4,541 行实现。核心单元集中在 `Tx`、`TxStats`、`txid`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；
第3章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 3.7 核心类型

下表按规模列出 `bolt` 的前 3 个类型（第3章）。

### 3.7.1 `bolt`

`bolt` 的类型族以 `Tx`、`TxStats` 为先导；下表按规模列出核心类型，行数与公开入口数用于安排阅读顺序。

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

下表按核心单元种类分开计数（类型 / 函数 / 常量）；公开入口数列与 §3.8.3 的入口清单一致。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 3 | 0 | 0 | 20 |
<!-- /generated -->

### 3.8.2 逐类导读

第3章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。

开始逐类阅读前，先看第3章的包级依赖方向。`bolt` 记录项目内依赖 0 个，被 `cmd/bolt` 依赖 1 处。同包相邻类型可顺带对照。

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

本章源码切片来自 `bolt` 1 个包共 3 条失败入口（panic 1 条、assert 2 条）。失败入口只统计适配器记录的显式终止点（panic / 断言 / throw 等）；可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `assert` | assert | managed tx commit not allowed | `tx.go:145` |
| `panic` | panic | check fail: | `tx.go:216` |
| `assert` | assert | managed tx rollback not allowed | `tx.go:241` |
<!-- /generated -->

### 3.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 63 条可解析路径；按入口→落点去重并剔除异常工厂与纯工具类终点后为 47 条，实际列出 20 条。第3章按跳数降序下表最多列出 20 行，其余 27 条不在表内。每一跳都在源码里，断链处标为静态解析中断，不猜目标。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `Check` · `tx.go:377` | `freelist.free_count` · `freelist.go:41` | 3 | `freelist.go:41` | `Tx.check`（调用点 `tx.go:379`） → `freelist.count`（调用点 `tx.go:386`） |
| `Commit` · `tx.go:144` | `freelist.allocate` · `freelist.go:67` | 3 | `freelist.go:67` | `Tx.allocate`（调用点 `tx.go:177`） → `DB.allocate`（调用点 `tx.go:458`） |
| `CopyFile` · `tx.go:355` | `Tx.Size` · `tx.go:75` | 3 | `tx.go:75` | `Tx.Copy`（调用点 `tx.go:361`） → `Tx.WriteTo`（调用点 `tx.go:298`） |
| `CreateBucketIfNotExists` · `tx.go:114` | `Bucket.Cursor` · `bucket.go:89` | 3 | `bucket.go:89` | `Bucket.CreateBucketIfNotExists`（调用点 `tx.go:115`） → `Bucket.CreateBucket`（调用点 `bucket.go:206`） |
| `checkBucket` · `tx.go:418` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Tx.forEachPage`（调用点 `tx.go:425`） → `Tx.page`（调用点 `tx.go:585`） |
| `rollback` · `tx.go:249` | `freelist.reindex` · `freelist.go:242` | 3 | `freelist.go:242` | `freelist.reload`（调用点 `tx.go:255`） → `freelist.read`（调用点 `freelist.go:216`） |
| `Commit` · `tx.go:144` | `freelist.free_count` · `freelist.go:41` | 2 | `freelist.go:41` | `Tx.close`（调用点 `tx.go:228`） |
| `check` · `tx.go:383` | `DB.page` · `db.go:792` | 2 | `db.go:792` | `Tx.page`（调用点 `tx.go:397`） |
| `Bucket` · `tx.go:100` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.Bucket`（调用点 `tx.go:101`） |
| `Commit` · `tx.go:144` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.spill`（调用点 `tx.go:163`） |
| `Commit` · `tx.go:144` | `freelist.rollback` · `freelist.go:147` | 2 | `freelist.go:147` | `Tx.rollback`（调用点 `tx.go:164`） |
| `Commit` · `tx.go:144` | `fdatasync` · `bolt_linux.go:8` | 2 | `bolt_linux.go:8` | `Tx.write`（调用点 `tx.go:198`） |
| `Commit` · `tx.go:144` | `DB.pageInBuffer` · `db.go:798` | 2 | `db.go:798` | `Tx.writeMeta`（调用点 `tx.go:221`） |
| `Copy` · `tx.go:297` | `Tx.Size` · `tx.go:75` | 2 | `tx.go:75` | `Tx.WriteTo`（调用点 `tx.go:298`） |
| `CreateBucket` · `tx.go:107` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.CreateBucket`（调用点 `tx.go:108`） |
| `DeleteBucket` · `tx.go:120` | `Bucket.Writable` · `bucket.go:82` | 2 | `bucket.go:82` | `Bucket.DeleteBucket`（调用点 `tx.go:121`） |
| `ForEach` · `tx.go:127` | `Bucket.Cursor` · `bucket.go:89` | 2 | `bucket.go:89` | `Bucket.ForEach`（调用点 `tx.go:128`） |
| `Rollback` · `tx.go:240` | `freelist.rollback` · `freelist.go:147` | 2 | `freelist.go:147` | `Tx.rollback`（调用点 `tx.go:245`） |
| `allocate` · `tx.go:457` | `freelist.allocate` · `freelist.go:67` | 2 | `freelist.go:67` | `DB.allocate`（调用点 `tx.go:458`） |
| `check` · `tx.go:383` | `freelist.free_count` · `freelist.go:41` | 2 | `freelist.go:41` | `freelist.count`（调用点 `tx.go:386`） |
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

1. 先读 `bolt` 的包入口说明与 `Tx`，建立第3章的职责边界。2. 再读 `Tx` 的 19 个公开入口，确认它对标准库/外部包 `unsafe` 的调用与失败返回边界。
  3. 最后按 §3.8 的坐标表补读 `bolt` 的其余实现，关注容量与失败路径。

第3章跨章衔接详见第4章《bolt｜Cursor、elemRef：基础支撑》。

## 3.10 依赖方向

第3章覆盖包的依赖表已在第1章列出；下表只补本包的外部导入与反向依赖。

- `bolt`：项目内出边 0 条（无）；被项目内包依赖 1 处（`cmd/bolt`）；外部导入 16 条（`unsafe`、`fmt`、`os`、`sort`、`syscall`、`time`…）。

## 3.11 常见误区

- **误区**（第3章）：容易把第3章 2 条注释型不变量当成 `bolt` 的全部约束。
**为什么**：清单只收录源码中可直接定位的线索。
例如 `tx.go:20` 的「IMPORTANT: You must commit or rollback transactions when you are done with them」；`Tx` 的参数前置条件不会全部出现在表里。

- **误区**（第3章）：容易把 `bolt` 的 4,541 行当成 `Tx` 一个单元的实现量。
**为什么**：`Tx` 只占包行数的 11%（517 行）；第3章另有 2 个候选单元，全包共 23 个生产文件。最大文件 `db.go` 为 1,037 行。

## 3.12 术语对照

第3章出现的专业术语与书末术语表的对应关系：

- **bolt**（第3章）：第 1、2、3、4、5 章主责源码包。包含 23 个生产文件、4,541 行实现，清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Tx**（第3章）：第3章涉及的类型 `Tx`。定义于 `tx.go:24`，源码跨度 517 行。
公开入口 19 个（如 `Bucket`、`Check`、`Commit`、`Copy`）（[术语表](back/glossary.md)）。
- **txid**（第3章）：第3章涉及的类型 `txid`。定义于 `tx.go:14`，源码跨度 1 行（[术语表](back/glossary.md)）。
- **TxStats**（第3章）：第3章涉及的类型 `TxStats`。定义于 `tx.go:627`，源码跨度 55 行。公开入口 1 个（如 `Sub`）（[术语表](back/glossary.md)）。

## 3.13 回顾与导航

### 3.13.1 本章小结

- 本章围绕 bolt 包中的 Tx、TxStats 与 txid 三个核心单元展开。Tx 作为基础支撑结构承载事务相关状态，TxStats 记录统计信息。txid 标识事务身份，三者共同构成 bolt 包中事务处理的基础机制。
规模上，所属包 `bolt` 的规模、`Tx` 的文件与公开入口见 §3.7；项目内依赖与外部导入计数见“依赖方向”一节。
- 关键入口与源码坐标见 §3.8；不变量与失败入口的坐标同见该节。
- 单元规模与源码注释职责在 §3.7 表格列出。

### 3.13.2 延伸思考

**1. 🟢★ 围绕 `tx.go:20` 记录的注释「IMPORTANT: You must commit or rollback transactions when you are done with them」：`Tx` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §3.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§3.8 的不变量表

**2. 🟢★★ 沿 `Check`（`tx.go:377`）到 `freelist.free_count`（`freelist.go:41`）的调用：指出哪一跳改变了状态或进入了条件分支，并说明该跳失败时上游如何感知。**

> 提示：先打开 `tx.go:377`，逐步核对每跳调用点是否伴随赋值或条件判断。
> 回顾：§3.8 的调用路径表

**3. 🔵★★★ 以 `Tx`（tx.go:24）与 `TxStats`（tx.go:627）为对照：说明它们在 `bolt` 中为何分成两个单元、各自承担哪条职责边界，并举一个入口说明两者的调用方向（给出坐标）。**

> 提示：先看 §3.7 这两行的职责差异，再打开 tx.go:24 核对谁调用谁。
> 回顾：§3.7 的 `Tx` 行

**4. 🟠★★★★ `Tx` 的入口包括 `Bucket`、`Check`、`Commit`、`Copy`：挑一个入口沿 `bolt` 的调用路径说明它读取和写回哪些状态。**

> 提示：入口坐标列在 §3.8；先确认 `Tx` 的声明行，再沿调用路径核对状态变化。
> 回顾：§3.8 的 `Tx` 入口

### 3.13.3 阅读检查清单

第3章给出 5 条自查项，逐条确认后再进入下一章。

1. 在 `bolt` 中定位 `Tx` 的声明处（坐标见 §3.7）。对照表确认同文件 `tx.go` 中 `TxStats`、`txid` 的声明行分别落在哪一行。

2. 沿 `Check`（`tx.go:377`）到 `freelist.free_count`（`freelist.go:41`）的 3 跳调用：写出每一跳的调用点坐标，并指出终点落在 §3.8 的哪一行。

3. 对照 §3.7 与 §3.8：从 `Tx`（tx.go:24）的公开入口（如 `Bucket`）中选一个。写出它在 `bolt` 中的调用落点坐标；其余入口的落点同见 §3.8。

4. `bolt` 没有项目内依赖，外部/标准库导入（如 `unsafe`）单列。改动 `Tx` 的公开入口时，为什么外部导入仍要核对？请指出依赖表中一个外部包，并说明它不参与反向依赖统计。

5. 对照 §3.8 的失败路径与不变量附录，各举一例：分别写出一个失败入口与一条不变量的坐标，并说明二者是否来自 `Tx` 的同一个公开入口。

### 3.13.4 跨章索引

<!-- generated:cross-index -->

第3章引用或共享的包如下；同一包拆成多章时列出全部主责章节（含本章），按章号顺序阅读。

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 3.13.5 延展阅读

- 读完第3章后，详见第4章《bolt｜Cursor、elemRef：基础支撑》。对照本章的调用落点查看下一层的实现与边界。
