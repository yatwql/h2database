# 第3章 bolt｜Tx、TxStats：基础支撑

> **本章导读**：本章解释 bolt 中 Tx 与 TxStats 如何作为事务执行的基础支撑。前者承载事务状态与操作入口，后者记录事务统计信息；阅读时需关注二者之间的数据与控制流、统计更新的约束条件。以及为降低开销而采取的设计取舍。

> **术语参考**: 第3章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第3章 `bolt` 中本章 3 个单元的职责边界（1 个文件、573 行实现）
> - 说清第3章 `Tx` 的入口与它在 `bolt` 里的位置
> - 说清第3章 `TxStats` 的入口与它在 `bolt` 里的位置

先从 `bolt` 的 `Tx` 入口看起：

```go
// tx.go:65-67
func (tx *Tx) ID() int {
	return int(tx.meta.txid)
}
```

## 3.1 机制总览

第3章先按机制解释 1 个包（bolt）的职责与数据、控制流，再给出不变量、风险与设计取舍；包表、类型表与入口坐标作为支撑附录列在后面。

在 bolt 包中，Tx（tx.go:24）承载事务状态与页缓存。TxStats（tx.go:627）记录页分配、节点重平衡、溢出与写盘耗时。txid（tx.go:14）标识事务序号。
Tx.init（tx.go:44）执行 tx.db = db、tx.pages = nil。以 tx.meta = &meta{} 复制 db.meta() 的元页，
再以 tx.root = newBucket(tx) 与 tx.root.bucket = &bucket{} 承接 tx.meta.root；仅当 tx.writable 成立时，
才建立页缓存并执行 tx.meta.txid += txid(1)。Tx.OnCommit（tx.go:137）通过 tx.commitHandlers = append(tx.commitHandlers, fn) 追加提交回调。

Tx.allocate（tx.go:457）调用 tx.db.allocate。成功后写入 tx.pages[p.id] = p、
tx.stats.PageCount ++ 与 tx.stats.PageAlloc += count * tx.db.pageSize。失败则 return nil, err。
Tx.page（tx.go:571）在 tx.pages != nil 时查缓存。否则落到 tx.db.page（db.go:792）。提交入口 Commit 声明于 tx.go:144。
先断言 _assert(!tx.managed, "managed tx commit not allowed")（tx.go:145）。随后在 tx.db == nil 时 return ErrTxClosed、
在 !tx.writable 时 return ErrTxNotWritable。

主干先执行 tx.root.rebalance（tx.go:156）。
若 tx.stats.Rebalance > 0 则累加 tx.stats.RebalanceTime += time.Since(startTime)（tx.go:158）；接着 tx.root.spill（tx.go:163）。
其 err != nil 时调用 tx.rollback 并 return err（tx.go:164）。成功后累加 tx.stats.SpillTime += time.Since(startTime)（tx.go:167），
并写入 tx.meta.root.root = tx.root.root（tx.go:170）。随后以 tx.db.page 与 tx.db.freelist.free（tx.go:176）释放旧根页。

按 tx.db.freelist.size 调 tx.allocate（tx.go:177），
再经 tx.db.freelist.write（tx.go:182）落盘空闲列表并置 tx.meta.freelist = p.id（tx.go:186）。
若 tx.meta.pgid > opgid 则调用 tx.db.grow（tx.go:190）。其 err != nil 时调用 tx.rollback 并 return err（tx.go:191）。
之后 tx.write（tx.go:198）失败时调用 tx.rollback 并 return err（tx.go:199）。
tx.writeMeta（tx.go:221）失败时调用 tx.rollback 并 return err（tx.go:222）；在 tx.db.StrictMode 成立时调用 tx.Check（tx.go:206）。

若 len(errs) > 0 则 panic("check fail: " + strings.Join(errs, "\n"))（tx.go:216）。
写盘完成后累加 tx.stats.WriteTime += time.Since(startTime)（tx.go:225）。最后 tx.close（tx.go:228）清理。
Tx.write（tx.go:474）先 tx.pages = make(map[pgid]*page)（tx.go:481）并 sort.Sort。逐页写出时 tx.stats.Write ++（tx.go:505）。
缓冲清零 buf[i] = 0（tx.go:538）。在 !tx.db.NoSync || IgnoreNoSync 时调用 fdatasync（tx.go:521）。
其 err != nil 时 return err（tx.go:522）。

Tx.writeMeta（tx.go:547）经 tx.db.pageInBuffer 与 tx.meta.write 后 tx.db.ops.writeAt（tx.go:554）。
其 err != nil 时 return err（tx.go:555）；同样按 !tx.db.NoSync || IgnoreNoSync 调 fdatasync（tx.go:558）。
其 err != nil 时 return err（tx.go:559），并 tx.stats.Write ++（tx.go:564）。
回滚路径由 Tx.Rollback（tx.go:240）进入 Tx.rollback（tx.go:249）：tx.db == nil 直接返回；

tx.writable 成立时调用 tx.db.freelist.rollback（tx.go:254）并以 tx.db.freelist.reload(tx.db.page(tx.db.meta().freelist)) 重载空闲列表。
随后 tx.close（tx.go:257）。Tx.close（tx.go:260）在 tx.db == nil 时返回；可写事务先取 tx.db.freelist.free_count、
tx.db.freelist.pending_count、tx.db.freelist.size。

置 tx.db.rwtx = nil 并 tx.db.rwlock.Unlock，再在 tx.db.statlock.Lock 下写 tx.db.stats.FreePageN = freelistFreeN、
tx.db.stats.PendingPageN = freelistPendingN、tx.db.stats.FreeAlloc = (freelistFreeN + freelistPendingN) * tx.db.pageSize、
tx.db.stats.FreelistInuse = freelistAlloc 并 tx.db.stats.TxStats.add(&tx.stats)，最后解锁；只读分支则调用 tx.db.removeTx（tx.go:283）。
收尾统一置 tx.db = nil、tx.meta = nil、tx.root = Bucket{tx: tx}、tx.pages = nil。

校验与复制路径中，Tx.Check（tx.go:377）转调 Tx.check（tx.go:383）。
后者经 tx.db.freelist.count 与 tx.db.freelist.copyall 标记 freed[id] = true（tx.go:392）。建立 reachable[0] = tx.page(0)、
reachable[1] = tx.page(1) 与 reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)（tx.go:400），
再调 tx.checkBucket（tx.go:404）；Tx.checkBucket（tx.go:418）在 b.root == 0 时跳过。
否则经 b.tx.forEachPage 记录 reachable[id] = p（tx.go:436）并递归 b.ForEach。

Tx.forEachPage（tx.go:584）在 (p.flags & branchPageFlag) != 0 时沿 p.branchPageElement 递归。
Tx.WriteTo（tx.go:304）以 os.OpenFile 打开目标。置 page.flags = metaPageFlag（tx.go:315）与 page.id = 0（tx.go:319）写出元页，
再 f.Seek 并以 Tx.Size（tx.go:75）配合 io.CopyN 复制数据页，最终 f.Close；Tx.Copy（tx.go:297）只是转调 Tx.WriteTo。统计侧，
TxStats.Sub（tx.go:671）逐字段做差。

包括 diff.RebalanceTime = s.RebalanceTime - other.RebalanceTime（tx.go:679）与 diff.SpillTime = s.SpillTime - other.SpillTime（tx.go:682）；TxStats.add（tx.go:653）逐字段累加。
被 db.go:947 的 Sub、db.go:961 的 add 与 db.go:545 的 removeTx 跨单元调用。不变量要求事务结束后必须提交或回滚（tx.go:20）。

以下三张图共同说明第3章的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。

<!-- generated:architecture-map -->

如图 3-1 所示，本章 1 个源码包按职责分层。箭头标注包依赖方向，先据此建立第3章的系统地图。

**图 3-1: 标注模块分层与依赖方向**

```text
<!-- 围栏 ch-3:3-1 -->
模块分层与依赖方向：
基础层（1）
┌───────────────────────────────────┐
│ bolt                              │
│ 23 文件 · 4,541 行（本章 573 行） │
└───────────────────────────────────┘
入向依赖（1）
┌───────────────────────────┐
│ cmd/bolt                  │
│ 项目内调用方，依赖 `bolt` │
└───────────────────────────┘

内部单元分组（按源码文件）：
  tx.go：3 个单元 · 573 行 · 公开入口 20 个
┌─────────────────────────────┐  ┌───────────────────────────┐  ┌──────────────────────────┐
│ Tx                          │  │ TxStats                   │  │ txid                     │
│ 类型 · 517 行 · 19 公开入口 │  │ 类型 · 55 行 · 1 公开入口 │  │ 类型 · 1 行 · 0 公开入口 │
└─────────────────────────────┘  └───────────────────────────┘  └──────────────────────────┘

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：分组框为职责层；箭头为项目内包依赖（数字为引用次数，未记录次数时标“入向”）
<!-- 示意：模块分层与依赖方向（由源码清单生成，示意画法，不渲染单一源码声明） -->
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
字段引用类型：Bucket（tx.go:29）、DB（tx.go:27）

类型协作（箭头为可证调用点）：
  Tx ──字段调用──▶ Bucket（tx.go:115）
  Tx ──字段调用──▶ DB（tx.go:580）
  Tx ──调用──▶ TxStats（tx.go:280）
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
  │ 实参求值
  ▼ [实参求值] tx.db.page（tx.go:176）
  │ 顺序调用
  ▼ [第 3 步] tx.db.freelist.free（tx.go:176）
  │ 实参求值
  ▼ [实参求值] tx.db.freelist.size（tx.go:177）
  │ 顺序调用
  ▼ [第 4 步] tx.allocate（tx.go:177）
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
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:163）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:178）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:182）
  ├─ [仅条件或失败路径进入：tx.meta.pgid > opgid] tx.db.grow（tx.go:189）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:190）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:198）
  ├─ [仅条件或失败路径进入：tx.db.StrictMode；调用 `tx.Check`、`err.Error`] tx.Check（tx.go:205）
  ├─ [仅条件路径进入（无调用）：len(errs) > 0] len(errs) > 0（tx.go:215）
  ├─ [仅条件或失败路径进入：err != nil] tx.rollback（tx.go:221）
<!-- 示意：Commit 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 3.2 经典设计与风险要点

### 3.2.1 证据约束综述

<!-- longform:architecture -->

本章位于 bolt 基础层，围绕 Tx（tx.go:24）与 TxStats（tx.go:627）两个类型。解决事务生命周期内的读写视图、提交落盘与统计归集问题。Tx 持有 db、meta、root、pages、
stats 与 commitHandlers 等字段。Tx.init（tx.go:44）在事务建立时复制 meta 页、用 newBucket 构造根桶，并在 tx.writable 成立时建立 tx.pages 映射、
把 tx.meta.txid 递增；Tx.Bucket（tx.go:100）与 Tx.Cursor（tx.go:88）等入口把桶操作转发到 Bucket 侧。
Tx.OnCommit（tx.go:137）把回调追加进 tx.commitHandlers。

TxStats 则以 PageCount、RebalanceTime、SpillTime、WriteTime 等字段记录事务动作，并由 TxStats.Sub（tx.go:671）逐字段求差、
由 TxStats.add（tx.go:653）逐字段累加。主路径集中在 Commit（tx.go:144）。它先以 _assert(!tx.managed, "managed tx commit not allowed") 拒绝托管事务，
再对 tx.db == nil 返回 ErrTxClosed、对 !tx.writable 返回 ErrTxNotWritable。随后主干依次调用 tx.root.rebalance、tx.root.spill。
在 tx.stats.Rebalance > 0 时把耗时累加到 tx.stats.RebalanceTime。在溢出后把耗时累加到 tx.stats.SpillTime；

接着写入 tx.meta.root.root = tx.root.root。经 tx.db.freelist.free 释放旧空闲页、经 tx.allocate 为新空闲页分配空间，
再调用 tx.db.freelist.write 并把 tx.meta.freelist = p.id 收束到 meta。之后 tx.write 落数据页、tx.writeMeta 落元数据页。
最后把耗时累加到 tx.stats.WriteTime 并调用 tx.close。tx.writeMeta（tx.go:547）经 tx.db.pageInBuffer 与 tx.meta.write 生成元数据页。
用 tx.db.ops.writeAt 写出，在 !tx.db.NoSync || IgnoreNoSync 成立时调用 fdatasync，并递增 tx.stats.Write；

tx.write（tx.go:474）重建 tx.pages、排序后写出并在 tx.stats.Write ++ 处计数。tx.allocate（tx.go:457）调用 tx.db.allocate。
把新页记入 tx.pages[p.id] 并累加 tx.stats.PageCount 与 tx.stats.PageAlloc。Commit 在 tx.root.spill、tx.db.freelist.write、tx.db.grow、
tx.write、tx.writeMeta 等步骤的 err != nil 分支调用 tx.rollback 并返回该错误；在 tx.db.StrictMode 成立时调用 tx.Check。
若 len(errs) > 0 则 panic("check fail: " + strings.Join(errs, "\n"))。回滚与关闭构成另一条收束路径。

Tx.Rollback（tx.go:240）经 Tx.rollback（tx.go:249）处理：tx.db == nil 时直接返回。
tx.writable 成立时调用 tx.db.freelist.rollback(tx.meta.txid) 并以 tx.db.freelist.reload(tx.db.page(tx.db.meta().freelist))
 重载空闲页。随后调用 tx.close。Tx.close（tx.go:260）在可写事务下取 freelist.free_count、freelist.pending_count、freelist.size 三个统计量。
清空 tx.db.rwtx、解锁 tx.db.rwlock。

在 tx.db.statlock 保护下写入 tx.db.stats.FreePageN、PendingPageN、FreeAlloc、
FreelistInuse 并调用 tx.db.stats.TxStats.add(&tx.stats)；只读事务则调用 tx.db.removeTx(tx)。最后 tx.close 把 tx.db、tx.meta、
tx.pages 置空并把 tx.root 重置为 Bucket{tx: tx}。
Tx.Check（tx.go:377）经 Tx.check（tx.go:383）调用 tx.db.freelist.count 与 tx.db.freelist.copyall。把空闲页记入 freed，把页 0、
页 1 与 tx.meta.freelist 记入 reachable，再经 tx.checkBucket（tx.go:418）与 tx.forEachPage（tx.go:584）遍历校验；

Tx.Page（tx.go:601）则经 freelist.freed 判断页是否空闲。跨组件调用把上述机制接到 DB、freelist 与 Bucket 侧。
Check（tx.go:377）经 Tx.check 到 freelist.count（freelist.go:36）再到 freelist.free_count（freelist.go:41，3 跳）；
Commit（tx.go:144）经 tx.allocate 到 freelist.allocate（freelist.go:67，3 跳）；
CopyFile（tx.go:355）经 Tx.Copy（tx.go:297）与 Tx.WriteTo（tx.go:304）到 Tx.Size（tx.go:75，3 跳）；

CreateBucketIfNotExists（tx.go:114）经 Bucket.CreateBucketIfNotExists 与 Bucket.CreateBucket 到 Bucket.Cursor（bucket.go:89，3 跳）；
checkBucket（tx.go:418）经 tx.forEachPage 与 tx.page 到 DB.page（db.go:792，3 跳）；
rollback（tx.go:249）经 freelist.rollback 到 freelist.reindex（freelist.go:242，3 跳）。Tx.WriteTo（tx.go:304）生成 meta 页、
写 meta 0 与较低事务号的 meta 1，再 f.Seek 并用 io.CopyN 复制 Tx.Size 字节；Tx.Copy（tx.go:297）转发到 Tx.WriteTo。

TxStats.Sub 与 TxStats.add 被 db.go 侧调用。把事务统计并入数据库统计。不变量与风险由注释和断言给出：tx.go:20 要求事务结束时必须提交或回滚。tx.go:239 要求只读事务回滚而非提交；
_assert 在 tx.go:145 与 tx.go:241 分别拒绝托管事务的提交与回滚。tx.go:216 在严格模式校验失败时 panic。设计取舍上，tx.go:37 说明 WriteFlag 默认不设以适配内存型负载、
大库可设 syscall.O_DIRECT 避免冲刷页缓存；tx.go:48 说明复制 meta 页是因为写者可能改动它；tx.go:84 说明游标仅在事务打开期间有效；tx.go:174 说明释放并重分配空闲页会高估其大小但不会低估；
tx.go:312 与 tx.go:327 说明两个 meta 页复用同一页数据并让 meta 1 带较低事务号；

tx.go:352 说明 CopyFile 在复制期间维持读事务以保证数据库可继续使用。

<!-- /longform:architecture -->

### 3.2.2 核心类型与证据坐标

- `Tx`（`bolt`）。517 行、19 个公开入口，坐标 `tx.go:24`。
- `TxStats`（`bolt`）。55 行、1 个公开入口，坐标 `tx.go:627`。
- `txid`（`bolt`）。1 行、0 个公开入口，坐标 `tx.go:14`；包内类型/标识符声明，无公开入口。

### 3.2.3 关键协作路径

- `Check`（`tx.go:377`）→ `freelist.free_count`（`freelist.go:41`），3 跳。
- `Commit`（`tx.go:144`）→ `freelist.allocate`（`freelist.go:67`），3 跳。
- `CopyFile`（`tx.go:355`）→ `Tx.Size`（`tx.go:75`），3 跳。
- 清单共记录 63 条可解析路径；其余路径的入口与落点见 §3.8.5，该节在表前说明列出条数与未列条数。

<!-- generated:design-risks -->

### 3.2.4 设计约束与风险要点

- **依赖角色**：第3章`bolt`（基础层，被项目内包依赖 1 处）。
- **不变量**：第3章共 2 条，位于 `tx.go:20`、`tx.go:239`。设计约束以这些条目为前提。
- **失败入口**：第3章共 3 条，位于 `tx.go:145`、`tx.go:216`、`tx.go:241`。写路径的取舍围绕这些入口展开。
<!-- /generated -->

### 3.2.5 源码摘录

以下摘录对应 `tx.go:100-102`，用于核对实现与注释摘要是否一致：

```go
// tx.go:100-102
func (tx *Tx) Bucket(name []byte) *Bucket {
	return tx.root.Bucket(name)
}
```

该摘录来自 `Tx` 的主入口附近，阅读时先对照上文的职责判断，再沿调用路径核对参数与返回值。

## 3.3 关键流程与协作机制

本节先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 3.3.1 机制综述

<!-- longform:flows -->

bolt 包中的 Tx（tx.go:24）表示数据库上的只读或读写事务。TxStats（tx.go:627）记录事务动作的统计。txid（tx.go:14）表示内部事务标识。
Tx.init（tx.go:44）把 tx.db 设为传入的 db。把 tx.pages 置为 nil，从 db.meta() 复制元数据到 tx.meta。
用 newBucket(tx) 建立 tx.root 并把 tx.root.bucket 指向新的 bucket；当 tx.writable 成立时，Tx.init 为 tx.pages 建立 map[pgid]*page，
并执行 tx.meta.txid += txid(1)。Tx.Bucket（tx.go:100）把名称转交给 tx.root.Bucket(name)。
Tx.Cursor（tx.go:88）转交给 Bucket.Cursor（bucket.go:89）。

Tx.CreateBucket（tx.go:107）、Tx.CreateBucketIfNotExists（tx.go:114）、
Tx.DeleteBucket（tx.go:120）和 Tx.ForEach（tx.go:127）同样把工作交给根桶的对应方法；
这些入口的落点集中在 Bucket.Cursor（bucket.go:89）与 Bucket.Writable（bucket.go:82）。写事务的主路径由 Commit（tx.go:144）承担。
Commit 先以 _assert(!tx.managed, "managed tx commit not allowed")（tx.go:145）拒绝托管事务提交，
再在 tx.db == nil 时返回 ErrTxClosed（tx.go:147）。在 !tx.writable 时返回 ErrTxNotWritable（tx.go:149）。

随后 Commit 调用 tx.root.rebalance（tx.go:156）。
在 tx.stats.Rebalance > 0 时执行 tx.stats.RebalanceTime += time.Since(startTime)（tx.go:158）；接着调用 tx.root.spill（tx.go:163）。
把耗时累加到 tx.stats.SpillTime（tx.go:167），并写入 tx.meta.root.root = tx.root.root（tx.go:170）。
Commit 通过 tx.db.page 与 tx.db.freelist.free（tx.go:176）释放旧空闲页。

用 tx.db.freelist.size 求尺寸后调用 tx.allocate（tx.go:177），
再由 tx.db.freelist.write（tx.go:182）写出空闲页并记录 tx.meta.freelist = p.id（tx.go:186）；
当 tx.meta.pgid > opgid 时 Commit 调用 tx.db.grow（tx.go:190）。Commit 依次调用 tx.write（tx.go:198）与 tx.writeMeta（tx.go:221）。
把 tx.stats.WriteTime += time.Since(startTime)（tx.go:225）记入统计。最后调用 tx.close（tx.go:228）。
tx.writeMeta（tx.go:547）用 tx.db.pageInBuffer 取得缓冲区页。

调用 tx.meta.write 后经 tx.db.ops.writeAt 写入文件。在 !tx.db.NoSync || IgnoreNoSync 成立时调用 fdatasync（bolt_linux.go:8），
并执行 tx.stats.Write ++（tx.go:564）。tx.write（tx.go:474）先执行 tx.pages = make(map[pgid]*page)（tx.go:481）。
经 sort.Sort 排序后执行 tx.stats.Write ++（tx.go:505），并在 !tx.db.NoSync || IgnoreNoSync 成立时调用 fdatasync（tx.go:521）。
tx.allocate（tx.go:457）调用 tx.db.allocate（tx.go:458）。

把返回页记入 tx.pages[p.id] = p（tx.go:464），
并累加 tx.stats.PageCount ++（tx.go:467）与 tx.stats.PageAlloc += count * tx.db.pageSize（tx.go:468）。失败与清理由具体分支决定。
Commit 在 tx.root.spill 返回 err != nil（tx.go:163）时调用 tx.rollback（tx.go:164）并返回 err；
在 tx.db.freelist.write 返回 err != nil（tx.go:182）时调用 tx.rollback（tx.go:183）并返回 err；
在 tx.db.grow 返回 err != nil（tx.go:190）时调用 tx.rollback（tx.go:191）并返回 err；

在 tx.write 返回 err != nil（tx.go:198）时调用 tx.rollback（tx.go:199）并返回 err；
在 tx.writeMeta 返回 err != nil（tx.go:221）时调用 tx.rollback（tx.go:222）并返回 err。当 tx.db.StrictMode 成立时，
Commit 调用 tx.Check（tx.go:206），并在 len(errs) > 0 时以 panic("check fail: " + strings.Join(errs, "\n"))（tx.go:216）中止。
Tx.rollback（tx.go:249）在 tx.db == nil 时直接返回。

在 tx.writable 成立时调用 tx.db.freelist.rollback（tx.go:254）并用 tx.db.freelist.reload(tx.db.page(tx.db.meta().freelist))
（tx.go:255）重载空闲页。随后调用 tx.close（tx.go:257）。Tx.close（tx.go:260）在 tx.db == nil 时直接返回；
在 tx.writable 成立时读取 tx.db.freelist.free_count、tx.db.freelist.pending_count 与 tx.db.freelist.size。
把 tx.db.rwtx 置为 nil 并调用 tx.db.rwlock.Unlock。

在 tx.db.statlock.Lock 与 tx.db.statlock.Unlock 之间写入 tx.db.stats.FreePageN、tx.db.stats.PendingPageN、tx.db.stats.FreeAlloc、
tx.db.stats.FreelistInuse 并调用 tx.db.stats.TxStats.add(&tx.stats)；否则调用 tx.db.removeTx(tx)（tx.go:283）。Tx.close 最后把 tx.db、
tx.meta、tx.pages 置为 nil，并把 tx.root 置为 Bucket{tx: tx}。
Tx.Rollback（tx.go:240）以 _assert(!tx.managed, "managed tx rollback not allowed")（tx.go:241）拒绝托管事务回滚，
再调用 tx.rollback（tx.go:245）。

不变量 tx.go:20 要求事务用完后必须提交或回滚。tx.go:239 要求只读事务必须回滚而不能提交。Tx.Check（tx.go:377）调用 Tx.check（tx.go:383）。
后者先经 freelist.count（freelist.go:36）与 freelist.free_count（freelist.go:41）取得空闲页数量，
再调用 tx.db.freelist.copyall（tx.go:387）并把空闲页记入 freed[id] = true（tx.go:392）。
随后用 tx.page 建立 reachable[0] = tx.page(0)（tx.go:397）、
reachable[1] = tx.page(1)（tx.go:398）与 reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)（tx.go:400）。

最后调用 tx.checkBucket（tx.go:404）。tx.checkBucket（tx.go:418）在 b.root == 0 时返回。
经 b.tx.forEachPage（tx.go:425）遍历页并写入 reachable[id] = p（tx.go:436），再经 b.ForEach（tx.go:448）递归调用 tx.checkBucket（tx.go:450）。
tx.forEachPage（tx.go:584）通过 tx.page（tx.go:585）取页。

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
- **依赖协作**：第3章共 16 条（项目内 0 条、外部 16 条）。示例 `bolt` → `unsafe`，外部（标准库/第三方），11 次。
- **不变量**：第3章共记录 2 条，坐标 `tx.go:20`、`tx.go:239`。
- **失败入口**：第3章共记录 3 条，坐标 `tx.go:145`、`tx.go:216`、`tx.go:241`。
<!-- /generated -->

### 3.3.3 源码摘录

**`tx.go:671-686`**

```go
// tx.go:671-686
func (s *TxStats) Sub(other *TxStats) TxStats {
	var diff TxStats
	diff.PageCount = s.PageCount - other.PageCount
	diff.PageAlloc = s.PageAlloc - other.PageAlloc
	diff.CursorCount = s.CursorCount - other.CursorCount
	diff.NodeCount = s.NodeCount - other.NodeCount
	diff.NodeDeref = s.NodeDeref - other.NodeDeref
	diff.Rebalance = s.Rebalance - other.Rebalance
	diff.RebalanceTime = s.RebalanceTime - other.RebalanceTime
	diff.Split = s.Split - other.Split
	diff.Spill = s.Spill - other.Spill
	diff.SpillTime = s.SpillTime - other.SpillTime
	diff.Write = s.Write - other.Write
	diff.WriteTime = s.WriteTime - other.WriteTime
	return diff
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

第3章围绕 3 个核心单元与 16 条依赖关系。归纳机制链背后的经典设计选择、约束、代价与适用边界。

### 3.4.1 设计取舍综述

<!-- longform:tradeoffs -->

bolt 包在 573 行实现中把事务状态、统计与空闲页管理收拢到 Tx、TxStats、txid 三个单元。Tx 声明于 tx.go:24，TxStats 声明于 tx.go:627。txid 声明于 tx.go:14。
设计选择所处的约束是：事务必须显式结束（tx.go:20 注释要求提交或回滚）。只读事务必须回滚而非提交（tx.go:239），且写事务需要把根桶、空闲页与元数据按顺序落到文件。Tx 以 writable、managed、db、meta、
root、pages、stats、commitHandlers 字段承载这些状态。Tx.init（tx.go:44）复制 db.meta() 到 tx.meta、用 newBucket(tx) 建立 tx.root，
并在 tx.writable 成立时执行 tx.meta.txid += txid(1)；

Tx.Bucket（tx.go:100）只是把根桶查询转发给 Bucket.Bucket。Tx.Cursor（tx.go:88）转发给 Bucket.Cursor（bucket.go:89）。
Tx.CreateBucketIfNotExists（tx.go:114）经 Bucket.CreateBucketIfNotExists 到 Bucket.CreateBucket 再到 Bucket.Cursor。
Tx.ForEach（tx.go:127）经 Bucket.ForEach 到 Bucket.Cursor。
Tx.DeleteBucket（tx.go:120）经 Bucket.DeleteBucket 到 Bucket.Writable（bucket.go:82）。这些入口把桶操作委托给 Bucket，自身只保留事务边界。
Commit（tx.go:144）是核心机制入口。

先以 _assert(!tx.managed, "managed tx commit not allowed")（tx.go:145）拒绝托管事务，再在 tx.db == nil 时返回 ErrTxClosed（tx.go:147）、
在 !tx.writable 时返回 ErrTxNotWritable（tx.go:149）。
主干顺序为 tx.root.rebalance（tx.go:156）后写 tx.stats.RebalanceTime += time.Since(startTime)（tx.go:158）。
tx.root.spill（tx.go:163）后写 tx.stats.SpillTime += time.Since(startTime)（tx.go:167）。
随后 tx.meta.root.root = tx.root.root（tx.go:170）；

接着 tx.db.freelist.free（tx.go:176）与 tx.allocate（tx.go:177）分配空闲页。
tx.db.freelist.write（tx.go:182）后写 tx.meta.freelist = p.id（tx.go:186），再经 tx.write（tx.go:198）与 tx.writeMeta（tx.go:221）落盘。
最后写 tx.stats.WriteTime += time.Since(startTime)（tx.go:225）并调用 tx.close（tx.go:228）。失败处理是分步的：
tx.root.spill 返回 err != nil 时调用 tx.rollback（tx.go:164）并返回 err（tx.go:165）。
tx.db.freelist.write 失败时调用 tx.rollback（tx.go:179）。

tx.write 失败时调用 tx.rollback（tx.go:183）。
tx.meta.pgid > opgid 时调用 tx.db.grow（tx.go:190）并在其 err != nil 时调用 tx.rollback（tx.go:191）。
tx.writeMeta 失败时调用 tx.rollback（tx.go:199）。tx.db.StrictMode 成立时调用 tx.Check（tx.go:206）。
len(errs) > 0 时 panic("check fail: " + strings.Join(errs, "\n"))（tx.go:216）。
tx.writeMeta 之后 err != nil 时调用 tx.rollback（tx.go:222）。Tx.rollback（tx.go:249）在 tx.db == nil 时直接返回。

在 tx.writable 成立时调用 tx.db.freelist.rollback(tx.meta.txid)（tx.go:254）与 tx.db.freelist.reload(tx.db.page(tx.db.meta().freelist))（tx.go:255）。
然后调用 tx.close（tx.go:257）；Tx.Rollback（tx.go:240）经 Tx.rollback 到 freelist.rollback（freelist.go:147）。
freelist.rollback 从 f.pending[txid] 删除 f.cache 条目并删除该 txid 的 pending 列表。

Tx.close（tx.go:260）在 tx.writable 成立时取 freelist.free_count()（freelist.go:41，返回 len(f.ids)）、
freelist.pending_count()（freelist.go:46）与 freelist.size()。置 tx.db.rwtx = nil（tx.go:271）、
解锁 tx.db.rwlock.Unlock（tx.go:272）。在 tx.db.statlock.Lock 后写 tx.db.stats.FreePageN、PendingPageN、FreeAlloc、
FreelistInuse 并调用 tx.db.stats.TxStats.add(&tx.stats)（tx.go:280）。否则调用 tx.db.removeTx(tx)（tx.go:283）。最后清空 tx.db、tx.meta、
tx.root、tx.pages。

Tx.allocate（tx.go:457）经 tx.db.allocate（tx.go:458）取页。失败返回 nil, err（tx.go:460）。成功写 tx.pages[p.id] = p（tx.go:464）、
tx.stats.PageCount ++（tx.go:467）与 tx.stats.PageAlloc += count * tx.db.pageSize（tx.go:468）；
Tx.writeMeta（tx.go:547）经 tx.db.pageInBuffer（tx.go:550）与 tx.meta.write（tx.go:551）后 tx.db.ops.writeAt（tx.go:554）。
在 !tx.db.NoSync || IgnoreNoSync 时调用 fdatasync（bolt_linux.go:8，tx.go:558），并写 tx.stats.Write ++（tx.go:564）；

Tx.write（tx.go:474）重建 tx.pages = make(map[pgid]*page)（tx.go:481）、sort.Sort（tx.go:482）、
写 tx.stats.Write ++（tx.go:505）与 buf[i] = 0（tx.go:538），并在 !tx.db.NoSync || IgnoreNoSync 时调用 fdatasync（tx.go:521）。
Tx.OnCommit（tx.go:137）只做 tx.commitHandlers = append(tx.commitHandlers, fn)（tx.go:138）。
Tx.Check（tx.go:377）经 Tx.check（tx.go:383）到 freelist.count（freelist.go:36）再到 freelist.free_count（freelist.go:41）。

Tx.check 先取 tx.db.freelist.count（tx.go:386）与 tx.db.freelist.copyall（tx.go:387）。写 freed[id] = true（tx.go:392），
再写 reachable[0] = tx.page(0)（tx.go:397）、
reachable[1] = tx.page(1)（tx.go:398）与 reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)（tx.go:400）。
最后调用 tx.checkBucket（tx.go:404）；Tx.checkBucket（tx.go:418）在 b.root == 0 时返回。

经 b.tx.forEachPage（tx.go:425）写 reachable[id] = p（tx.go:436），再经 b.ForEach（tx.go:448）递归 tx.checkBucket（tx.go:450）。

<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 3.4.2 核心设计证据

- `Tx`（`bolt`，type）。调用关联 1 条，517 行、19 个公开入口。坐标 `tx.go:24`。
- `TxStats`（`bolt`，type）。调用关联 1 条，55 行、1 个公开入口，坐标 `tx.go:627`。
- `txid`（`bolt`，type）。调用关联 0 条，1 行、0 个公开入口，坐标 `tx.go:14`。

### 3.4.3 权衡与约束要点

- **核心单元**：`Tx`（`tx.go:24`，调用关联 1 条）
- **依赖方向**：第3章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）
- **不变量约束**：第3章共 2 条，写在 `tx.go:20`、`tx.go:239`。设计取舍以这些边界为前提
- `tx.go:20`「IMPORTANT: You must commit or rollback transactions when you are done with them.」
- `tx.go:239`「Read-only transactions must be rolled back and not committed.」
- **注释级取舍依据**：`tx.go:37`「By default, the flag is unset, which works well for mostly in-memory workloads.」；
  `tx.go:48`「Copy the meta page since it can be changed by the writer.」；
  `tx.go:84`「Cursor creates a cursor associated with the root bucket.」。
- **失败处理**：第3章共 3 条，位于 `tx.go:145`、`tx.go:216`、`tx.go:241`。写路径的取舍围绕这些失败边界展开
<!-- /generated -->

### 3.4.4 源码摘录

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
- 主单元 `Tx` 有 19 个公开入口、调用关联 1 条。

### 3.5.1 源码精读

Tx 在包 bolt 中表示数据库上的只读或读写事务，是事务层对外暴露的组件。其公开方法构成调用方操作事务的入口集合。在关键路径上，Bucket 接收名称参数 name。把该参数直接传给 tx.root 的 Bucket 方法，
并返回其结果；因此名称到桶的查找由 tx.root 承担，Tx.Bucket 自身不改变状态。只把调用转发给 tx.root。Tx 的职责边界由这一转发关系体现：事务对象持有 root 字段。桶的获取经由 root 完成，
调用顺序是 Tx.Bucket 先接收 name，再调用 tx.root.Bucket(name)。最后把返回值交回调用方。就这一路径而言，输入是桶名称，输出是 *Bucket。
状态变化发生在 tx.root 一侧而非 Tx.Bucket 内部。设计取舍上，注释把 Tx 定位为数据库上的只读或读写事务，而 Bucket 保持为对 tx.root.Bucket 的直接转发。

使事务层不必在自身重复桶查找逻辑，代价是桶相关行为与 tx.root 的实现绑定。Tx.Bucket 的语义随 tx.root.Bucket 的语义而定。

TxStats 位于 bolt 包中，注释说明其表示事务所执行动作的统计信息。因此它在系统中承担事务动作计数的承载职责。TxStats 的公开入口是 Sub，源码坐标 tx.go:671。它接收另一个 *TxStats 作为输入，
返回一个 TxStats 值。Sub 的关键路径是逐字段做减法：对 PageCount、PageAlloc、CursorCount、NodeCount、NodeDeref、Rebalance、RebalanceTime、Split、
Spill、SpillTime、Write、WriteTime 这十二个字段。分别用接收者 s 的对应字段减去 other 的对应字段。把差值写入局部变量 diff 的同名字段，最后返回 diff。
状态变化体现在 diff 的每个字段被赋为两个 TxStats 对应字段之差，而接收者 s 与参数 other 本身不被修改。Sub 只产出新的差值快照。

该方法不包含分支、循环或错误返回，其行为完全由字段减法决定；由于各字段直接相减，结果的正负取决于 s 与 other 的相对大小。调用方需自行保证传入的 other 与 s 处于可比较的统计基准。Sub 本身不校验这一点。从设计取舍看，
Sub 以值返回 TxStats 而非就地修改接收者。使差值成为独立对象，代价是每次调用都要构造并复制一份完整的 TxStats 值；这种按字段逐一相减的写法把差值计算集中在单一入口。字段增减时需同步维护该入口的减法列表。

在 bolt 包中，txid 位于 tx.go:14。其定义为 type txid uint64，注释说明它代表内部事务标识符。该组件在系统中承担事务标识的职责，以无符号 64 位整数承载标识值。关键路径上，
txid 作为类型定义本身不包含方法或字段。其状态变化体现为 uint64 数值的赋值与传递。调用方通过该类型区分不同事务的内部标识。由于 txid 是基础类型别名而非结构体，它不维护额外状态。也不涉及失败分支或清理逻辑。设计取舍上，
以 uint64 作为底层类型使标识具备固定宽度。代价是标识空间受该宽度约束，注释将其定位为内部标识符。表明其用途限于包内事务区分。

### 3.5.2 核心机制事实

| 类型 | 声明坐标 | 字段（名称: 类型，坐标，注释） |
| --- | --- | --- |
| `Tx` | `tx.go:24` | `writable`: bool（`tx.go:25`）；`managed`: bool（`tx.go:26`）；`db`: *DB（`tx.go:27`）；`meta`: *meta（`tx.go:28`）；`root`: Bucket（`tx.go:29`）；`pages`（第5章）: map[pgid]*page（`tx.go:30`）；`stats`: TxStats（`tx.go:31`）；`commitHandlers`: []func()（`tx.go:32`）；`WriteFlag`: int（`tx.go:40`），WriteFlag specifies the flag for write-related methods like WriteTo(). Tx opens the database file with the specified flag to copy the data. By default, the flag is unset, which works well for mostly in-memory workloads. For databases that are much larger than available RAM, set the flag to syscall.O_DIRECT to avoid trashing the page cache. |
| `TxStats` | `tx.go:627` | `PageCount`: int（`tx.go:629`），number of page allocations；`PageAlloc`: int（`tx.go:630`），total bytes allocated；`CursorCount`: int（`tx.go:633`），number of cursors created；`NodeCount`: int（`tx.go:636`），number of node allocations；`NodeDeref`: int（`tx.go:637`），number of node dereferences；`Rebalance`: int（`tx.go:640`），number of node rebalances；`RebalanceTime`: time.Duration（`tx.go:641`），total time spent rebalancing；`Split`: int（`tx.go:644`），number of nodes split；`Spill`: int（`tx.go:645`），number of nodes spilled；`SpillTime`: time.Duration（`tx.go:646`），total time spent spilling；`Write`: int（`tx.go:649`），number of writes performed；`WriteTime`: time.Duration（`tx.go:650`），total time spent writing to disk |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Commit` | `tx.go:144` | 条件分支：Commit: 条件 `tx.db == nil`（tx.go:146）；Commit: 条件 `!tx.writable`（tx.go:148）；Commit: 条件 `tx.stats.Rebalance > 0`（tx.go:157）；Commit: 条件 `err != nil`（tx.go:163）；成立时调用 `tx.rollback`（tx.go:164）；Commit: 条件 `err != nil`（tx.go:178）；成立时调用 `tx.rollback`（tx.go:179）；Commit: 条件 `err != nil`（tx.go:182）；成立时调用 `tx.rollback`（tx.go:183）；Commit: 条件 `tx.meta.pgid > opgid`（tx.go:189）；成立时调用 `tx.db.grow`（tx.go:190）；Commit: 条件 `err != nil`（tx.go:190）；成立时调用 `tx.rollback`（tx.go:191） |
| `Commit` | `tx.go:144` | 条件分支（续）：Commit: 条件 `err != nil`（tx.go:198）；成立时调用 `tx.rollback`（tx.go:199）；Commit: 条件 `tx.db.StrictMode`（tx.go:205）；成立时调用 `tx.Check`（tx.go:206）、`err.Error`（tx.go:213）；Commit: 条件 `len(errs) > 0`（tx.go:215）；Commit: 条件 `err != nil`（tx.go:221）；成立时调用 `tx.rollback`（tx.go:222） |
| `Commit` | `tx.go:144` | 循环：Commit: 循环 `for _, fn := range tx.commitHandlers`（tx.go:231） |
| `Commit` | `tx.go:144` | 失败路径：Commit: 断言 `_assert(!tx.managed, "managed tx commit not allowed")`（tx.go:145）；Commit: 失败返回 `return ErrTxClosed`（tx.go:147）；Commit: 失败返回 `return ErrTxNotWritable`（tx.go:149）；Commit: 失败返回 `return err`（tx.go:165）；Commit: 失败返回 `return err`（tx.go:180）；Commit: 失败返回 `return err`（tx.go:184）；Commit: 失败返回 `return err`（tx.go:192）；Commit: 失败返回 `return err`（tx.go:200） |
| `Commit` | `tx.go:144` | 失败路径（续）：Commit: 失败返回 `panic("check fail: " + strings.Join(errs, "\n"))`（tx.go:216）；Commit: 失败返回 `return err`（tx.go:223） |
| `Commit` | `tx.go:144` | 恢复/清理：Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:164）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:179）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:183）；Commit: 恢复/清理 条件 `tx.meta.pgid > opgid` 下调用 `tx.rollback`（tx.go:191）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:199）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:222） |
| `Commit` | `tx.go:144` | 源码顺序：[主干] `tx.root.rebalance`（tx.go:156） → [状态写入] `tx.stats.RebalanceTime += time.Since(startTime)`（tx.go:158） → [持久化] `tx.root.spill`（tx.go:163） → [状态写入] `tx.stats.SpillTime += time.Since(startTime)`（tx.go:167） → [状态写入] `tx.meta.root.root = tx.root.root`（tx.go:170） → [实参求值] `tx.db.page`（tx.go:176） → [主干] `tx.db.freelist.free`（tx.go:176） → [实参求值] `tx.db.freelist.size`（tx.go:177） |
| `Commit` | `tx.go:144` | 源码顺序（续）：[主干] `tx.allocate`（tx.go:177） → [持久化] `tx.db.freelist.write`（tx.go:182） → [状态写入] `tx.meta.freelist = p.id`（tx.go:186） → [持久化] `tx.write`（tx.go:198） → [持久化] `tx.writeMeta`（tx.go:221） → [状态写入] `tx.stats.WriteTime += time.Since(startTime)`（tx.go:225） → [清理] `tx.close`（tx.go:228） |
| `TxStats.Sub` | `tx.go:671` | 源码顺序：[状态写入] `diff.PageCount = s.PageCount - other.PageCount`（tx.go:673） → [状态写入] `diff.PageAlloc = s.PageAlloc - other.PageAlloc`（tx.go:674） → [状态写入] `diff.CursorCount = s.CursorCount - other.CursorCount`（tx.go:675） → [状态写入] `diff.NodeCount = s.NodeCount - other.NodeCount`（tx.go:676） → [状态写入] `diff.NodeDeref = s.NodeDeref - other.NodeDeref`（tx.go:677） → [状态写入] `diff.Rebalance = s.Rebalance - other.Rebalance`（tx.go:678） → [状态写入] `diff.RebalanceTime = s.RebalanceTime - other.RebalanceTime`（tx.go:679） → [状态写入] `diff.Split = s.Split - other.Split`（tx.go:680） |
| `TxStats.Sub` | `tx.go:671` | 源码顺序（续）：[状态写入] `diff.Spill = s.Spill - other.Spill`（tx.go:681） → [状态写入] `diff.SpillTime = s.SpillTime - other.SpillTime`（tx.go:682） → [状态写入] `diff.Write = s.Write - other.Write`（tx.go:683） → [状态写入] `diff.WriteTime = s.WriteTime - other.WriteTime`（tx.go:684） |
| `Tx.rollback` | `tx.go:249` | 条件分支：Tx.rollback: 条件 `tx.db == nil`（tx.go:250）；Tx.rollback: 条件 `tx.writable`（tx.go:253）；成立时调用 `tx.db.freelist.rollback`（tx.go:254）、`tx.db.freelist.reload`（tx.go:255）、`tx.db.page`（tx.go:255）、`tx.db.meta`（tx.go:255） |
| `Tx.rollback` | `tx.go:249` | 恢复/清理：Tx.rollback: 恢复/清理 条件 `tx.writable` 下调用 `tx.db.freelist.rollback`（tx.go:254） |
| `Tx.rollback` | `tx.go:249` | 源码顺序：[清理] `tx.close`（tx.go:257） |
| `Tx.allocate` | `tx.go:457` | 条件分支：Tx.allocate: 条件 `err != nil`（tx.go:459） |
| `Tx.allocate` | `tx.go:457` | 失败路径：Tx.allocate: 失败返回 `return nil, err`（tx.go:460） |
| `Tx.allocate` | `tx.go:457` | 源码顺序：[主干] `tx.db.allocate`（tx.go:458） → [状态写入] `tx.pages[p.id] = p`（tx.go:464） → [状态写入] `tx.stats.PageCount ++`（tx.go:467） → [状态写入] `tx.stats.PageAlloc += count * tx.db.pageSize`（tx.go:468） |
| `Tx.writeMeta` | `tx.go:547` | 条件分支：Tx.writeMeta: 条件 `err != nil`（tx.go:554）；Tx.writeMeta: 条件 `!tx.db.NoSync \|\| IgnoreNoSync`（tx.go:557）；成立时调用 `fdatasync`（tx.go:558）；Tx.writeMeta: 条件 `err != nil`（tx.go:558） |
| `Tx.writeMeta` | `tx.go:547` | 失败路径：Tx.writeMeta: 失败返回 `return err`（tx.go:555）；Tx.writeMeta: 失败返回 `return err`（tx.go:559） |
| `Tx.writeMeta` | `tx.go:547` | 源码顺序：[主干] `tx.db.pageInBuffer`（tx.go:550） → [持久化] `tx.meta.write`（tx.go:551） → [持久化] `tx.db.ops.writeAt`（tx.go:554） → [状态写入] `tx.stats.Write ++`（tx.go:564） |
| `Tx.WriteTo` | `tx.go:304` | 条件分支：Tx.WriteTo: 条件 `err != nil`（tx.go:307）；Tx.WriteTo: 条件 `err != nil`（tx.go:323）；Tx.WriteTo: 条件 `err != nil`（tx.go:333）；Tx.WriteTo: 条件 `err != nil`（tx.go:338）；Tx.WriteTo: 条件 `err != nil`（tx.go:345） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Tx.WriteTo` | `tx.go:304` | 失败路径：Tx.WriteTo: 失败返回 `return 0, err`（tx.go:308）；Tx.WriteTo: 失败返回 `return n, fmt.Errorf("meta 0 copy: %s", err)`（tx.go:324）；Tx.WriteTo: 失败返回 `return n, fmt.Errorf("meta 1 copy: %s", err)`（tx.go:334）；Tx.WriteTo: 失败返回 `return n, fmt.Errorf("seek: %s", err)`（tx.go:339）；Tx.WriteTo: 失败返回 `return n, err`（tx.go:346） |
| `Tx.WriteTo` | `tx.go:304` | 源码顺序：[主干] `os.OpenFile`（tx.go:306） → [状态写入] `page.flags = metaPageFlag`（tx.go:315） → [主干] `page.meta`（tx.go:316） → [状态写入] `page.id = 0`（tx.go:319） → [持久化] `w.Write`（tx.go:321） → [主干] `f.Seek`（tx.go:338） → [实参求值] `tx.Size`（tx.go:343） → [主干] `io.CopyN`（tx.go:343） |
| `Tx.WriteTo` | `tx.go:304` | 源码顺序（续）：[清理] `f.Close`（tx.go:349） |
| `Tx.write` | `tx.go:474` | 条件分支：Tx.write: 条件 `err != nil`（tx.go:500）；Tx.write: 条件 `!tx.db.NoSync \|\| IgnoreNoSync`（tx.go:520）；成立时调用 `fdatasync`（tx.go:521）；Tx.write: 条件 `err != nil`（tx.go:521） |
| `Tx.write` | `tx.go:474` | 循环：Tx.write: 循环 `for _, p := range tx.pages`（tx.go:477）；Tx.write: 循环 `for _, p := range pages`（tx.go:485）；Tx.write: 循环 `for _, p := range pages`（tx.go:527） |
| `Tx.write` | `tx.go:474` | 失败路径：Tx.write: 失败返回 `return err`（tx.go:501）；Tx.write: 失败返回 `return err`（tx.go:522） |
| `Tx.write` | `tx.go:474` | 源码顺序：[状态写入] `tx.pages = make(map[pgid]*page)`（tx.go:481） → [主干] `sort.Sort`（tx.go:482） → [状态写入] `tx.stats.Write ++`（tx.go:505） → [状态写入] `buf[i] = 0`（tx.go:538） |
| `Tx.OnCommit` | `tx.go:137` | 源码顺序：[状态写入] `tx.commitHandlers = append(tx.commitHandlers, fn)`（tx.go:138） |
| `Tx.check` | `tx.go:383` | 循环：Tx.check: 循环 `for _, id := range all`（tx.go:388）；Tx.check: 循环 `for i := uint32(0); i <= tx.page(tx.meta.freelist).overflow; i++`（tx.go:399）；Tx.check: 循环 `for i := pgid(0); i < tx.meta.pgid; i++`（tx.go:407） |
| `Tx.check` | `tx.go:383` | 源码顺序：[实参求值] `tx.db.freelist.count`（tx.go:386） → [主干] `tx.db.freelist.copyall`（tx.go:387） → [状态写入] `freed[id] = true`（tx.go:392） → [主干] `tx.page`（tx.go:397） → [状态写入] `reachable[0] = tx.page(0)`（tx.go:397） → [状态写入] `reachable[1] = tx.page(1)`（tx.go:398） → [状态写入] `reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)`（tx.go:400） → [校验] `tx.checkBucket`（tx.go:404） |
| `Tx.close` | `tx.go:260` | 条件分支：Tx.close: 条件 `tx.db == nil`（tx.go:261）；Tx.close: 条件 `tx.writable`（tx.go:264）；成立时调用 `tx.db.freelist.free_count`（tx.go:266）、`tx.db.freelist.pending_count`（tx.go:267）、`tx.db.freelist.size`（tx.go:268）、`tx.db.rwlock.Unlock`（tx.go:272）、`tx.db.statlock.Lock`（tx.go:275）、`tx.db.stats.TxStats.add`（tx.go:280）、`tx.db.statlock.Unlock`（tx.go:281）；Tx.close: 条件 `else`（tx.go:282）；成立时调用 `tx.db.removeTx`（tx.go:283） |
| `Tx.close` | `tx.go:260` | 恢复/清理：Tx.close: 恢复/清理 条件 `tx.writable` 下调用 `tx.db.freelist.free_count`（tx.go:266）；Tx.close: 恢复/清理 条件 `tx.writable` 下调用 `tx.db.rwlock.Unlock`（tx.go:272）；Tx.close: 恢复/清理 条件 `tx.writable` 下调用 `tx.db.statlock.Unlock`（tx.go:281）；Tx.close: 恢复/清理 条件 `else` 下调用 `tx.db.removeTx`（tx.go:283） |
| `Tx.close` | `tx.go:260` | 源码顺序：[状态写入] `tx.db.rwtx = nil`（tx.go:271） → [状态写入] `tx.db.stats.FreePageN = freelistFreeN`（tx.go:276） → [状态写入] `tx.db.stats.PendingPageN = freelistPendingN`（tx.go:277） → [状态写入] `tx.db.stats.FreeAlloc = (freelistFreeN + freelistPendingN) * tx.db.pageSize`（tx.go:278） → [状态写入] `tx.db.stats.FreelistInuse = freelistAlloc`（tx.go:279） → [状态写入] `tx.db = nil`（tx.go:287） → [状态写入] `tx.meta = nil`（tx.go:288） → [状态写入] `tx.root = Bucket{tx: tx}`（tx.go:289） |
| `Tx.close` | `tx.go:260` | 源码顺序（续）：[状态写入] `tx.pages = nil`（tx.go:290） |
| `Tx.init` | `tx.go:44` | 条件分支：Tx.init: 条件 `tx.writable`（tx.go:58）；成立时调用 `txid`（tx.go:60） |
| `Tx.init` | `tx.go:44` | 源码顺序：[状态写入] `tx.db = db`（tx.go:45） → [状态写入] `tx.pages = nil`（tx.go:46） → [状态写入] `tx.meta = &meta{}`（tx.go:49） → [主干] `db.meta`（tx.go:50） → [状态写入] `tx.root = newBucket(tx)`（tx.go:53） → [状态写入] `tx.root.bucket = &bucket{}`（tx.go:54） → [状态写入] `tx.meta.txid += txid(1)`（tx.go:60） |
| `Tx.Copy` | `tx.go:297` | 失败路径：Tx.Copy: 失败返回 `return err`（tx.go:299） |
| `Tx.Copy` | `tx.go:297` | 源码顺序：[持久化] `tx.WriteTo`（tx.go:298） |
| `Tx.page` | `tx.go:571` | 条件分支：Tx.page: 条件 `tx.pages != nil`（tx.go:573） |
| `Tx.page` | `tx.go:571` | 源码顺序：[主干] `tx.db.page`（tx.go:580） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `TxStats.add` | `tx.go:653` | 源码顺序：[状态写入] `s.PageCount += other.PageCount`（tx.go:654） → [状态写入] `s.PageAlloc += other.PageAlloc`（tx.go:655） → [状态写入] `s.CursorCount += other.CursorCount`（tx.go:656） → [状态写入] `s.NodeCount += other.NodeCount`（tx.go:657） → [状态写入] `s.NodeDeref += other.NodeDeref`（tx.go:658） → [状态写入] `s.Rebalance += other.Rebalance`（tx.go:659） → [状态写入] `s.RebalanceTime += other.RebalanceTime`（tx.go:660） → [状态写入] `s.Split += other.Split`（tx.go:661） |
| `TxStats.add` | `tx.go:653` | 源码顺序（续）：[状态写入] `s.Spill += other.Spill`（tx.go:662） → [状态写入] `s.SpillTime += other.SpillTime`（tx.go:663） → [状态写入] `s.Write += other.Write`（tx.go:664） → [状态写入] `s.WriteTime += other.WriteTime`（tx.go:665） |
| `Tx.checkBucket` | `tx.go:418` | 条件分支：Tx.checkBucket: 条件 `b.root == 0`（tx.go:420）；Tx.checkBucket: 嵌套块内调用 `pgid`（第5章）（tx.go:431）；Tx.checkBucket: 嵌套块内调用 `p.typ`（tx.go:443）；Tx.checkBucket: 嵌套块内调用 `b.Bucket`（tx.go:449）；Tx.checkBucket: 嵌套块内调用 `tx.checkBucket`（tx.go:450） |
| `Tx.checkBucket` | `tx.go:418` | 循环：Tx.checkBucket: 循环 `for i := pgid(0); i <= pgid(p.overflow); i++ {`（tx.go:431） |
| `Tx.checkBucket` | `tx.go:418` | 源码顺序：[主干] `b.tx.forEachPage`（tx.go:425） → [状态写入] `reachable[id] = p`（tx.go:436） → [主干] `b.ForEach`（tx.go:448） |
| `Tx.forEachPage` | `tx.go:584` | 条件分支：Tx.forEachPage: 条件 `(p.flags & branchPageFlag) != 0`（tx.go:591）；成立时调用 `p.branchPageElement`（tx.go:593）、`tx.forEachPage`（tx.go:594） |
| `Tx.forEachPage` | `tx.go:584` | 循环：Tx.forEachPage: 循环 `for i := 0; i < int(p.count); i++ {`（tx.go:592） |
| `Tx.forEachPage` | `tx.go:584` | 源码顺序：[主干] `tx.page`（tx.go:585） |

### 3.5.3 源码摘录

**`tx.go:24-39`**

```go
// tx.go:24-39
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
// ... 省略：其余 2 行未展示（完整块 tx.go:24-41）
```

## 3.6 模块版图

第3章覆盖 1 个包（bolt）中的 3 个核心单元、573 行实现；所在包规模是 `bolt`（4,541 行）。（所选单元所在 1 个文件共 686 行，573 行为单元声明跨度。）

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

本章公开的实质单元共 2 个，逐项列出名称与源码坐标。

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

本章源码清单共记录 63 条可解析路径；按入口→落点去重并剔除异常工厂与纯工具类终点后为 47 条，实际列出 20 条。
按跳数降序下表最多列出 20 行，其余 27 条不在表内。每一跳都在源码里，断链处标为静态解析中断，不猜目标。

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

1. 先读 `bolt` 的包入口说明与 `Tx`，建立第3章的职责边界。
2. 再读 `Tx` 的 19 个公开入口，确认它对标准库/外部包 `unsafe` 的调用与失败返回边界。
3. 最后按 §3.8 的坐标表补读 `bolt` 的其余实现，关注容量与失败路径。

第3章跨章衔接详见第4章《bolt｜Cursor、elemRef：基础支撑》。

## 3.10 依赖方向

第3章覆盖包的包级依赖与第1章所列相同，详见第1章。

## 3.11 常见误区

- **误区**（第3章）：容易把第3章 2 条注释/断言型不变量当成 `bolt` 的全部约束。
**为什么**：清单只收录源码中可直接定位的线索。
例如 `tx.go:20` 的「IMPORTANT: You must commit or rollback transactions when you are done with them」；`Tx` 的参数前置条件不会全部出现在表里。

- **误区**（第3章）：容易把 `bolt` 的 4,541 行当成 `Tx` 一个单元的实现量。
**为什么**：`Tx` 只占包行数的 11%（517 行）；第3章另有 2 个候选单元，全包共 23 个生产文件。最大文件 `db.go` 为 1,037 行。

## 3.12 术语对照

第3章出现的专业术语与书末术语表的对应关系：

- **bolt**（第3章）：第 1、2、3、4、5 章主责源码包。包含 23 个生产文件、4,541 行实现，清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Stats**（第3章）：第1章涉及的类型 `Stats`。定义于 `db.go:930`，源码跨度 29 行。公开入口 1 个（如 `Sub`）（[术语表](back/glossary.md)）。
- **Tx**（第3章）：第3章涉及的类型 `Tx`。定义于 `tx.go:24`，源码跨度 517 行。
  公开入口 19 个（如 `Bucket`、`Check`、`Commit`、`Copy`）（[术语表](back/glossary.md)）。
- **txid**（第3章）：第3章涉及的类型 `txid`。定义于 `tx.go:14`，源码跨度 1 行（[术语表](back/glossary.md)）。
- **TxStats**（第3章）：第3章涉及的类型 `TxStats`。定义于 `tx.go:627`，源码跨度 55 行。公开入口 1 个（如 `Sub`）（[术语表](back/glossary.md)）。
- **branchPageElement**（第3章）：第5章涉及的类型 `branchPageElement`。定义于 `page.go:97`，源码跨度 9 行（[术语表](back/glossary.md)）。
- **Bucket**（第3章）：第2章涉及的类型 `Bucket`。定义于 `bucket.go:36`，源码跨度 593 行（[术语表](back/glossary.md)）。
- **bucket**（第3章）：第2章涉及的类型 `bucket`。定义于 `bucket.go:56`，源码跨度 4 行（[术语表](back/glossary.md)）。

## 3.13 回顾与导航

### 3.13.1 本章小结

- Tx 与 TxStats 在 bolt 包中构成交易的基础支撑。txid 作为交易标识贯穿其中；本章通过 573 行代码确立了交易对象与统计信息之间的基本关系。为后续交易处理机制提供稳定的数据基础。
规模上，所属包 `bolt` 共 23 个生产文件、4,541 行，与 `Tx`（19 个公开入口） 构成本章主干范围；记录项目内依赖 0 个、标准库/第三方导入 16 个。
- 关键入口与源码坐标见 §3.8；本章记录不变量 2 条、失败入口 3 条。
- 单元规模与源码注释职责在 §3.7 表格列出。

### 3.13.2 延伸思考

**1. 🟢★ 围绕 `tx.go:20` 记录的注释「IMPORTANT: You must commit or rollback transactions when you are done with them」：`Tx` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §3.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§3.8 的不变量表

**2. 🟢★★ 沿 `Check`（`tx.go:377`）到 `freelist.free_count`（`freelist.go:41`）的 3 跳调用：标出每一跳改变了哪个状态。**

> 提示：调用路径表在 §3.8；从 ``tx.go:377`` 出发逐步核对调用点与落点坐标。
> 回顾：§3.8 的调用路径表

**3. 🔵★★★ `Tx` 有 517 行，占它所在文件 `tx.go`（686 行）的 75%：同文件其余实现承担什么职责？**

> 提示：对照 §3.7 的单元规模，再打开 `tx.go` 核对同文件其余代码与 `Tx` 的分工。
> 回顾：§3.7 的规模列

**4. 🟠★★★★ 以 `Tx`（tx.go:24，517 行、19 个公开入口）为入口：说明它与 `TxStats`（tx.go:627，55 行）在 `bolt` 中各自负责什么，并给出调用方向。**

> 提示：先对照第3章 §3.7 中这两行的公开入口数差，再打开 tx.go:24 核对谁调用谁。
> 回顾：§3.7 的 `Tx` 行

### 3.13.3 阅读检查清单

第3章给出 5 条自查项，逐条确认后再进入下一章。

1. 在 `bolt` 的 23 个生产文件中定位 `Tx`（517 行）的声明处，并说明它和所在文件 `tx.go`（686 行）其余实现的分工。

2. 对照 `TxStats`、`txid`：结合 §3.7 的类型表说明 `Tx` 的公开入口与这些单元之间的职责边界。

3. 沿 `Check`（`tx.go:377`）到 `freelist.free_count`（`freelist.go:41`）的 3 跳调用：指出哪一跳最容易越过 §3.8 的入口边界？

4. 能否说清 `Tx`（tx.go:24）的 19 个公开入口各自落在 `bolt` 的哪条源码路径上？

5. `bolt` 有 0 个项目内依赖、16 个外部/标准库导入（首项 `unsafe`）；改动 `Tx` 的公开入口时，为什么外部导入仍要单列核对？

### 3.13.4 跨章索引

<!-- generated:cross-index -->

第3章引用或共享的包如下；同一包拆成多章时列出全部主责章节（含本章），按章号顺序阅读。

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 3.13.5 延展阅读

- 第3章延伸阅读：详见第4章《bolt｜Cursor、elemRef：基础支撑》。
