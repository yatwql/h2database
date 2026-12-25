# 第3章 bolt｜Tx、TxStats：基础支撑

> **本章导读**：本章解释 bolt 包中 Tx 与 TxStats 如何为基础支撑提供事务状态与统计记录。阅读时需沿 Tx 的字段与调用关系追踪数据与控制流，并留意 TxStats 的字段更新约束与设计取舍。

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

在 bolt 包中，事务支撑由 Tx（声明于 tx.go:24）与 TxStats（声明于 tx.go:627）共同构成。前者承载一次读写或只读会话的全部状态，后者以 PageCount、PageAlloc、CursorCount、
NodeCount、NodeDeref、Rebalance、RebalanceTime、Split、Spill、SpillTime、Write、WriteTime 十二个字段记录页分配、节点重平衡、溢出与落盘开销。
Tx 的字段包括 writable、managed、db、meta、root、pages、stats、commitHandlers 与 WriteFlag。
其中 WriteFlag 用于指定 WriteTo 等写相关方法打开数据库文件时采用的标志。事务标识 txid（tx.go:14）是 uint64 的别名。

Tx.init（tx.go:44）在初始化时执行 tx.db = db、tx.pages = nil、tx.meta = &meta{}。随后通过 db.meta（db.go:803）复制元页，
再执行 tx.root = newBucket(tx)（bucket.go:62）与 tx.root.bucket = &bucket{}。把 tx.meta.root 拷入根桶；
仅当 tx.writable 成立时才建立页缓存并执行 tx.meta.txid += txid(1)。从而保证只读事务不推进事务号。tx.go:20 的不变量要求事务用毕必须提交或回滚。
tx.go:239 进一步规定只读事务只能回滚而不能提交。提交路径以 Commit（tx.go:144）为机制入口。

先以 _assert(!tx.managed, "managed tx commit not allowed")（db.go:1025）拒绝托管事务，
再依次检查 tx.db == nil 返回 ErrTxClosed!tx.writable 返回 ErrTxNotWritable。主干从 tx.root.rebalance（bucket.go:633）开始。
若 tx.stats.Rebalance > 0 则累加 tx.stats.RebalanceTime += time.Since(startTime)；接着调用 tx.root.spill 把脏节点落到页上。
失败即 tx.rollback 并返回错误，成功后累加 tx.stats.SpillTime += time.Since(startTime)。随后执行 tx.meta.root.root = tx.root.root 记录新根。

保存旧高水位 opgid := tx.meta.pgid。用 tx.db.freelist.free（freelist.go:111）释放旧空闲表页，
再以 tx.allocate 按 tx.db.freelist.size / tx.db.pageSize + 1 申请新页。
tx.db.freelist.write 写回空闲表后执行 tx.meta.freelist = p.id；若 tx.meta.pgid > opgid 则调用 tx.db.grow 扩展文件。
脏页由 tx.write 落盘。
若 tx.db.StrictMode 成立则调用 tx.Check 收集错误并在 len(errs) > 0 时 panic("check fail: " + strings.Join(errs, "\n"))。

最后 tx.writeMeta 写出元页。累加 tx.stats.WriteTime += time.Since(startTime)。调用 tx.close 收尾，
再依次执行 tx.commitHandlers 中由 Tx.OnCommit 通过 tx.commitHandlers = append(tx.commitHandlers, fn) 注册的回调。
上述任一失败点都以 tx.rollback 恢复：可写事务先调用 tx.db.freelist.rollback 清除本次 pending 页，
再以 tx.db.freelist.reload 重载空闲表。最后 tx.close 释放资源。

Tx.Rollback 以 _assert(!tx.managed, "managed tx rollback not allowed") 拒绝托管事务后转入 tx.rollback。
页分配与写盘细节由 Tx.allocate、Tx.write、Tx.writeMeta 与 Tx.WriteTo 分担。Tx.allocate 调用 tx.db.allocate。
成功后执行 tx.pages[p.id] = p、tx.stats.PageCount ++ 与 tx.stats.PageAlloc += count * tx.db.pageSize。失败返回 nil, err；
底层 freelist.allocate 在 f.ids 中寻找连续区间并同步清理 f.cache。

Tx.write 先执行 tx.pages = make(map[pgid]*page)。经 sort.Sort 排序后累加 tx.stats.Write ++，并在缓冲区尾部执行 buf[i] = 0；
当 !tx.db.NoSync || IgnoreNoSync 成立时调用 fdatasync。Tx.writeMeta 通过 tx.db.pageInBuffer 构造元页缓冲、
tx.meta.write 序列化、tx.db.ops.writeAt 写入。同样在 !tx.db.NoSync || IgnoreNoSync 下 fdatasync。成功后 tx.stats.Write ++。
Tx.WriteTo 以 os.OpenFile 打开目标。

设置 page.flags = metaPageFlag 与 page.id = 0 写出元页 0，再写出元页 1。f.Seek 后以 io.CopyN 复制 Tx.Size 字节，最后 f.Close；
Tx.Copy 与 CopyFile 均经此路径导出整库。一致性校验与统计归并构成收尾环节。Tx.Check 转入 Tx.check。
先经 freelist.count 与 freelist.free_count 统计空闲页。

用 tx.db.freelist.copyall 复制后置 freed[id] = true，再标记 reachable[0] = tx.page(0)、
reachable[1] = tx.page(1) 与 reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)。
随后由 tx.checkBucket 递归遍历：b.root == 0 时直接返回。
否则经 b.tx.forEachPage 在 (p.flags & branchPageFlag) != 0 时展开分支页。置 reachable[id] = p，
并对子桶调用 b.ForEach 与 tx.checkBucket。Tx.page 在 tx.pages != nil 时优先读缓存。否则落到 DB.page。

Tx.close 在可写分支先取 freelist.free_count、freelist.pending_count 与 freelist.size。置 tx.db.rwtx = nil 并 tx.db.rwlock.Unlock，
再在 tx.db.statlock.Lock 保护下写入 tx.db.stats.FreePageN = freelistFreeN、tx.db.stats.PendingPageN = freelistPendingN、
tx.db.stats.FreeAlloc = (freelistFreeN + freelistPendingN) * tx.db.pageSize、tx.db.stats.FreelistInuse = freelistAlloc，
并以 tx.db.stats.TxStats.add 累加十二项统计；只读分支则调用 tx.db.removeTx。

最后清空引用：tx.db = nil、tx.meta = nil、tx.root = Bucket{tx: tx}、tx.pages = nil。TxStats.Sub 以逐字段相减生成差值快照。
供 db.go:947 的 Sub 与 db.go:961 的 add 跨单元调用。使事务级开销可被精确归集到数据库统计中。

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
  Tx ──方法调用──▶ Bucket（tx.go:115）
  Tx ──方法调用──▶ DB（tx.go:580）
  Tx ──方法调用──▶ TxStats（tx.go:280）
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

第3章涉及 1 个包中的 3 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `Tx` 为主干（`tx.go:24`，517 行、19 个公开入口）。`TxStats` 为下一级支撑（`tx.go:627`，55 行、1 个公开入口）。

`Tx`（`tx.go:24`）的字段模型：`writable`: bool（`tx.go:25`）、`managed`: bool（`tx.go:26`）、
`db`: *DB（`tx.go:27`）、`meta`: *meta（`tx.go:28`）、`root`: Bucket（`tx.go:29`）、`pages`（第5章）: map[pgid]*page（`tx.go:30`）；
共 9 项，其余见数据模型表。

`TxStats`（`tx.go:627`）的字段模型：`PageCount`: int（`tx.go:629`）、`PageAlloc`: int（`tx.go:630`）、`CursorCount`: int（`tx.go:633`）、
`NodeCount`: int（`tx.go:636`）、`NodeDeref`: int（`tx.go:637`）、`Rebalance`: int（`tx.go:640`）；共 12 项，其余见数据模型表。

关键流程从 `Commit`（`tx.go:144`）经 3 跳到 `freelist.allocate`（`freelist.go:67`）。路径明细见 §3.3.2。

约束示例见 `tx.go:20`：「IMPORTANT: You must commit or rollback transactions when you are done with them」；失败示例见 `tx.go:145`：
「managed tx commit not allowed」；第3章共记录不变量 2 条、失败入口 3 条。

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

第3章先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 3.3.1 机制综述

<!-- longform:flows -->

bolt@Tx（tx.go:24）是数据库读写事务的载体。Tx.Commit（tx.go:144）是写事务把内存改动落到磁盘的入口。TxStats（tx.go:627）记录事务内的页分配、节点重平衡、spill 与写盘耗时。
txid（tx.go:14）标识事务编号。Tx.init（tx.go:44）把 tx.db 指向所属 DB。复制 db.meta() 到 tx.meta，
用 newBucket(tx) 建立 tx.root 并复制 tx.meta.root。写事务再建立 tx.pages 并把 tx.meta.txid 加一；
Tx.Bucket（tx.go:100）经 Bucket.Bucket（bucket.go:103）进入 Bucket.Cursor（bucket.go:89）。

Tx.Cursor（tx.go:88）、Tx.ForEach（tx.go:127）、Tx.CreateBucket（tx.go:107）、Tx.CreateBucketIfNotExists（tx.go:114）、
Tx.DeleteBucket（tx.go:120）都以 tx.root 为起点转发到 Bucket 的方法。Tx.OnCommit（tx.go:137）把回调追加到 tx.commitHandlers。
Commit（tx.go:144）先断言 !tx.managed（tx.go:145，失败入口“managed tx commit not allowed”），再在 tx.db == nil 时返回 ErrTxClosed、
在 !tx.writable 时返回 ErrTxNotWritable。

主路径依次是：tx.root.rebalance() 后若 tx.stats.Rebalance > 0 则累加 tx.stats.RebalanceTime（tx.go:158）；
tx.root.spill() 后累加 tx.stats.SpillTime（tx.go:167）。spill 出错时调用 tx.rollback 并返回 err；
把 tx.meta.root.root = tx.root.root（tx.go:170）写回元数据；记录 opgid 后经 tx.db.freelist.free 释放旧 freelist 页。
用 tx.allocate 按 tx.db.freelist.size()/tx.db.pageSize + 1 分配新页，
再 tx.db.freelist.write(p) 并置 tx.meta.freelist = p.id（tx.go:186）；

若 tx.meta.pgid > opgid 则调用 tx.db.grow；随后 tx.write() 写脏页，tx.writeMeta() 写元数据页。
最后累加 tx.stats.WriteTime（tx.go:225）并 tx.close()，再依次执行 tx.commitHandlers。
tx.writeMeta（tx.go:547）经 tx.db.pageInBuffer 与 tx.meta.write 生成元数据页。用 tx.db.ops.writeAt 写出，
在 !tx.db.NoSync || IgnoreNoSync 时调用 fdatasync（bolt_linux.go:8），并递增 tx.stats.Write。tx.write（tx.go:474）重建 tx.pages、排序后写页。
同样在非 NoSync 条件下 fdatasync。

tx.allocate（tx.go:457）经 tx.db.allocate 取页。把页记入 tx.pages，并累加 tx.stats.PageCount 与 tx.stats.PageAlloc。
tx.close（tx.go:260）在写事务下读取 freelist.free_count、freelist.pending_count、freelist.size。清 tx.db.rwtx、解锁 tx.db.rwlock。
在 tx.db.statlock 下更新 tx.db.stats 的 FreePageN、PendingPageN、FreeAlloc、FreelistInuse 并调用 TxStats.add（tx.go:653）。
只读事务则调用 tx.db.removeTx，最后清空 tx.db、tx.meta、tx.root、tx.pages。

Commit 在 tx.db.StrictMode 下调用 tx.Check（tx.go:377）收集错误。len(errs) > 0 时 panic("check fail: " + strings.Join(errs, "\n"))
（tx.go:216）。Tx.Check 转 Tx.check。后者经 freelist.count 到 freelist.free_count 取空闲页数。用 freelist.copyall 复制空闲页集合。把 reachable[0]、
reachable[1] 与 tx.meta.freelist 对应页标为可达，再调用 tx.checkBucket 遍历桶页；checkBucket 经 b.tx.forEachPage 递归。forEachPage 经 tx.page 取页。
tx.page 在 tx.pages != nil 时查 tx.pages。

Tx.Rollback 断言 !tx.managed（tx.go:241，“managed tx rollback not allowed”）后调用 tx.rollback；tx.rollback 在 tx.db == nil 时直接返回。
写事务下调用 tx.db.freelist.rollback(tx.meta.txid) 与 tx.db.freelist.reload(tx.db.page(tx.db.meta().freelist))。随后 tx.close。
Tx.Copy 转 Tx.WriteTo。Tx.WriteTo 打开文件、生成元数据页并写出两份元数据，再 f.Seek 后按 Tx.Size 用 io.CopyN 复制数据页；
CopyFile 经 Tx.Copy 到 Tx.WriteTo 再到 Tx.Size。

TxStats.Sub 对 PageCount、PageAlloc、CursorCount、NodeCount、NodeDeref、Rebalance、RebalanceTime、Split、Spill、SpillTime、Write、
WriteTime 逐字段求差。流程约束来自不变量：tx.go:20 要求事务用完后必须 commit 或 rollback。tx.go:239 要求只读事务必须 rollback 而不能 commit；
Commit 的 _assert 与 Rollback 的 _assert 分别拒绝托管事务的提交与回滚。Commit 在 spill、分配、freelist 写、grow、tx.write、
tx.writeMeta 出错时调用 tx.rollback 并返回 err，而 tx.db == nil!tx.writable 与 StrictMode 检查失败则直接返回或 panic。

bolt 包对外依赖 unsafe、fmt、os、sort、syscall、time、bytes、errors 等标准库/第三方包，项目内无出边依赖。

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

本章的经典设计取舍围绕 `Tx`、`TxStats`、`txid` 展开。依据来自源码注释与失败分支。

第3章以下先按机制主干与源码注释归纳设计依据，再列注释层面的权衡：

机制 `Commit`（`tx.go:144`）按源码顺序的可证主干依次调用：
`tx.root.rebalance` → `tx.root.spill` → `tx.db.freelist.free` → `tx.allocate` → `tx.db.freelist.write` → `tx.write` →
`tx.writeMeta` → `tx.close`（共 8 个阶段）。条件调用（仅条件成立时执行）`tx.db.grow`、`tx.Check` 不计入这 8 个阶段。

写盘顺序：`tx.write`（`tx.go:198`）在 `tx.writeMeta`（`tx.go:221`）之前。写盘前，源码已更新 `tx.meta.root.root`（`tx.go:170`）、
`tx.meta.freelist`（`tx.go:186`） 等 meta 字段。`tx.write` 的注释是「Write dirty pages to disk.」；
`tx.writeMeta` 的注释是「Write meta to disk.」。先写数据页、最后由 `tx.writeMeta` 写 meta；因此 meta 页在落盘时指向已经写出的数据页。

持久化边界：`Commit` 的主干写盘阶段依次为 `tx.write` → `tx.writeMeta`。`tx.write`在 `tx.go:521` 调用 `fdatasync`。
受条件 `!tx.db.NoSync || IgnoreNoSync`（`tx.go:520`） 控制。`tx.writeMeta`在 `tx.go:558` 调用 `fdatasync`。
受条件 `!tx.db.NoSync || IgnoreNoSync`（`tx.go:557`） 控制。两者之间夹着 `tx.Check`（`tx.go:206`）（条件 `tx.db.StrictMode`，`tx.go:205`）。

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

脏页缓存：字段 `pages`（第5章）（`tx.go:30`） 记录本事务分配过的页；`Tx.allocate` 中写 `tx.pages[p.id]` = `p`（`tx.go:464`）。
`Tx.write` 中写 `tx.pages` = `make(map[pgid]*page)`（`tx.go:481`）。`Tx.close` 中写 `tx.pages` = `nil`（`tx.go:290`）。
`Tx.page` 先检查条件 `tx.pages != nil`（`tx.go:573`），命中缓存直接返回；未命中才调用 `tx.db.page`（`tx.go:580`） 读取页数据。

锁契约：`Tx.close` 在条件 `tx.writable` 下调用 `tx.db.rwlock.Unlock`（`tx.go:272`）；
`DB.removeTx` 调用 `db.mmaplock.RUnlock`（`db.go:547`）。写事务与只读事务分别在关闭路径释放写锁与 mmap 读锁；漏掉收束会让后续写事务或 mmap 重映射被阻塞。

第3章以下按结论与理由归纳源码注释写明的设计取向：

- **取舍结论**（`tx.go:37`）：结论：默认不启用该标志，按负载需要再显式设置；理由：默认不设置标志，适合以内存为主的负载；数据库远大于可用内存时改用 O_DIRECT，避免冲刷操作系统页缓存。

- **取舍结论**（`tx.go:174`）：结论：按偏大的上界估算并分配所需页数；理由：高估只会多占一些空间，低估会破坏后续页分配安全，后果更坏。

- **取舍结论**（`tx.go:352`）：结论：复制整库期间保持一个读事务；理由：使复制进行期间数据库仍可被安全继续使用。

- **取舍结论**（`tx.go:372`）：结论：写事务上可并发执行该检查；理由：大库或子桶很多时会因缓存产生较高开销；只读事务可移除该开销，但代价是不能同时运行其他写事务。

第3章共记录不变量 2 条、失败入口 3 条，约束与失败边界的坐标见相应事实表。

<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 3.4.2 核心设计证据

- `Tx`（`bolt`，type）。调用关联见类型协作图，517 行、19 个公开入口。坐标 `tx.go:24`。
- `TxStats`（`bolt`，type）。调用关联见类型协作图，55 行、1 个公开入口。坐标 `tx.go:627`。
- `txid`（`bolt`，type）。调用关联见类型协作图，1 行、0 个公开入口，坐标 `tx.go:14`。

### 3.4.3 权衡与约束要点

- **核心单元**：`Tx`（`tx.go:24`），调用关联见类型协作图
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
- 主单元 `Tx` 有 19 个公开入口，调用关联见类型协作图。

### 3.5.1 源码精读

Tx 位于 bolt 包，代表数据库上的只读或读写事务。公开方法 19 个，实现 517 行；事务通过 Tx.Bucket（tx.go:100）等入口访问桶，而 Commit 是读写事务把改动落盘的控制路径。
Commit 首先检查 tx.managed 为假、tx.db 非空且 tx.writable 为真。否则分别返回 ErrTxClosed 或 ErrTxNotWritable。因此只读事务与已关闭事务在进入写路径前即被拒绝。
随后 tx.root.rebalance() 处理发生过删除的节点。tx.root.spill() 把数据溢出到脏页。任一 spill 错误会调用 tx.rollback() 并返回该错误；
tx.meta.root.root 被赋为 tx.root.root，旧根桶随之释放。空闲列表的旧页由 tx.db.freelist.free 释放。

新页经 tx.allocate 按 tx.db.freelist.size() / tx.db.pageSize 加一分配并由 tx.db.freelist.write 写入。tx.meta.freelist 更新为新页 id。
分配或写入失败同样走 tx.rollback() 并返回错误。若 tx.meta.pgid 高于提交前的 opgid。tx.db.grow 按 (tx.meta.pgid+1) * tx.db.pageSize 扩展数据库，
失败时回滚并返回。脏页由 tx.write() 写盘，失败时回滚并返回；tx.db.StrictMode 为真时通过 tx.Check() 收集一致性错误。存在错误则 panic。元数据由 tx.writeMeta() 写入，
失败时回滚并返回。tx.stats.WriteTime 累加该阶段耗时。

最后 tx.close() 结束事务，并在锁移除后依次执行 tx.commitHandlers 中的回调。该路径把节点重平衡、脏页溢出、空闲列表重建、数据库增长、脏页写盘与元数据写入串成有序提交序列。
各阶段以 tx.rollback() 作为错误出口，而 StrictMode 以 panic 暴露一致性检查失败。构成提交正确性与运行代价之间的取舍。

TxStats 位于 bolt 包中，注释说明它表示事务所执行动作的统计信息。承担在事务层面汇总各类动作计数的职责。其公开入口 TxStats.Sub 定义于 tx.go:671。接收另一个 *TxStats 并返回 TxStats 值。
用于对两组统计做逐字段相减。关键路径上，Sub 先声明一个局部 TxStats 变量 diff，再依次把接收者与参数 other 的 PageCount、PageAlloc、CursorCount、NodeCount、NodeDeref、
Rebalance、RebalanceTime、Split、Spill、SpillTime、Write、WriteTime 各自相减。将差值写入 diff 的对应字段，最后返回 diff；整个过程中接收者与 other 的字段只被读取。
状态变化仅发生在局部 diff 上，调用方得到的是新的统计值而非对原对象的修改。

该方法不包含分支或提前返回，其行为完全由逐字段减法决定。因此结果依赖调用方传入的两组统计在语义上可比较；若传入的 other 在某个字段上大于接收者，对应差值即为负数。方法本身不做截断或校验。
这种以值返回差值的设计使调用方可以在不改变已有统计对象的前提下取得区间增量。代价是每次调用都要复制一份 TxStats 并逐字段计算，且正确性取决于调用方保证两组统计来自可相减的上下文。

txid 在 bolt 包中承担内部事务标识的职责。其定义位于 tx.go:14，源码形式为 type txid uint64，即一个以 uint64 为底层类型的具名类型。该组件在系统中的位置是事务标识层：
它把内部事务标识表示为单一整数值，而不是结构体或复合记录。因此标识本身不携带字段、方法或额外状态。关键路径上的数据形态是：uint64 值经 txid 类型承载。作为内部事务标识参与事务相关的标识比较与传递；由于该类型没有公开方法，
标识的生成、比较与使用由所在包内其他代码直接以底层整数值语义完成。状态变化仅体现为标识值本身的赋值与传递，不涉及该类型自身的内部状态迁移。不变量方面，txid 的底层表示固定为 uint64。类型层面的约束仅是具名类型区分，
不附加取值范围或唯一性校验。失败边界上，该类型不定义方法，因此不存在由 txid 自身触发的失败分支；边界由使用该标识的调用方承担。

经典设计取舍在于以单值具名类型表达内部事务标识：代价是标识语义完全依赖包内约定。类型本身不提供校验或行为；收益是表示紧凑、比较直接，并与外部事务标识在类型层面区分开。

### 3.5.2 核心机制事实

| 类型 | 声明坐标 | 字段 | 类型 | 字段坐标 | 注释摘要 |
| --- | --- | --- | --- | --- | --- |
| `Tx` | `tx.go:24` | `writable` | `bool` | `tx.go:25` | — |
| `Tx` | `tx.go:24` | `managed` | `bool` | `tx.go:26` | — |
| `Tx` | `tx.go:24` | `db` | `*DB` | `tx.go:27` | — |
| `Tx` | `tx.go:24` | `meta` | `*meta` | `tx.go:28` | — |
| `Tx` | `tx.go:24` | `root` | `Bucket` | `tx.go:29` | — |
| `Tx` | `tx.go:24` | `pages`（第5章） | `map[pgid]*page` | `tx.go:30` | — |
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
| `Commit` | `tx.go:144` | 条件分支：Commit: 条件 `tx.db == nil`（tx.go:146）；Commit: 条件 `!tx.writable`（tx.go:148）；Commit: 条件 `tx.stats.Rebalance > 0`（tx.go:157）；Commit: 条件 `err != nil`（tx.go:163）；成立时调用 `tx.rollback`（tx.go:164）；Commit: 条件 `err != nil`（tx.go:178）；成立时调用 `tx.rollback`（tx.go:179）；Commit: 条件 `err != nil`（tx.go:182）；成立时调用 `tx.rollback`（tx.go:183）；Commit: 条件 `tx.meta.pgid > opgid`（tx.go:189）；成立时调用 `tx.db.grow`（tx.go:190）；Commit: 条件 `err != nil`（tx.go:190）；成立时调用 `tx.rollback`（tx.go:191）；Commit: 条件 `err != nil`（tx.go:198）；成立时调用 `tx.rollback`（tx.go:199）；Commit: 条件 `tx.db.StrictMode`（tx.go:205）；成立时调用 `tx.Check`（tx.go:206）、`err.Error`（tx.go:213）；Commit: 条件 `len(errs) > 0`（tx.go:215）；Commit: 条件 `err != nil`（tx.go:221）；成立时调用 `tx.rollback`（tx.go:222） |
| `Commit` | `tx.go:144` | 循环：Commit: 循环 `for _, fn := range tx.commitHandlers`（tx.go:231） |
| `Commit` | `tx.go:144` | 失败路径：Commit: 断言 `_assert(!tx.managed, "managed tx commit not allowed")`（tx.go:145）；Commit: 失败返回 `return ErrTxClosed`（tx.go:147）；Commit: 失败返回 `return ErrTxNotWritable`（tx.go:149）；Commit: 失败返回 `return err`（tx.go:165）；Commit: 失败返回 `return err`（tx.go:180）；Commit: 失败返回 `return err`（tx.go:184）；Commit: 失败返回 `return err`（tx.go:192）；Commit: 失败返回 `return err`（tx.go:200）；Commit: 失败返回 `panic("check fail: " + strings.Join(errs, "\n"))`（tx.go:216）；Commit: 失败返回 `return err`（tx.go:223） |
| `Commit` | `tx.go:144` | 恢复/清理：Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:164）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:179）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:183）；Commit: 恢复/清理 条件 `tx.meta.pgid > opgid` 下调用 `tx.rollback`（tx.go:191）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:199）；Commit: 恢复/清理 条件 `err != nil` 下调用 `tx.rollback`（tx.go:222） |
| `Commit` | `tx.go:144` | 源码顺序：[主干] `tx.root.rebalance`（tx.go:156） → [状态写入] `tx.stats.RebalanceTime += time.Since(startTime)`（tx.go:158） → [持久化] `tx.root.spill`（tx.go:163） → [状态写入] `tx.stats.SpillTime += time.Since(startTime)`（tx.go:167） → [状态写入] `tx.meta.root.root = tx.root.root`（tx.go:170） → [实参求值] `tx.db.page`（tx.go:176） → [主干] `tx.db.freelist.free`（tx.go:176） → [实参求值] `tx.db.freelist.size`（tx.go:177） → [主干] `tx.allocate`（tx.go:177） → [持久化] `tx.db.freelist.write`（tx.go:182） → [状态写入] `tx.meta.freelist = p.id`（tx.go:186） → [持久化] `tx.write`（tx.go:198） → [持久化] `tx.writeMeta`（tx.go:221） → [状态写入] `tx.stats.WriteTime += time.Since(startTime)`（tx.go:225） → [清理] `tx.close`（tx.go:228） |
| `TxStats.Sub` | `tx.go:671` | 源码顺序：[状态写入] `diff.PageCount = s.PageCount - other.PageCount`（tx.go:673） → [状态写入] `diff.PageAlloc = s.PageAlloc - other.PageAlloc`（tx.go:674） → [状态写入] `diff.CursorCount = s.CursorCount - other.CursorCount`（tx.go:675） → [状态写入] `diff.NodeCount = s.NodeCount - other.NodeCount`（tx.go:676） → [状态写入] `diff.NodeDeref = s.NodeDeref - other.NodeDeref`（tx.go:677） → [状态写入] `diff.Rebalance = s.Rebalance - other.Rebalance`（tx.go:678） → [状态写入] `diff.RebalanceTime = s.RebalanceTime - other.RebalanceTime`（tx.go:679） → [状态写入] `diff.Split = s.Split - other.Split`（tx.go:680） → [状态写入] `diff.Spill = s.Spill - other.Spill`（tx.go:681） → [状态写入] `diff.SpillTime = s.SpillTime - other.SpillTime`（tx.go:682） → [状态写入] `diff.Write = s.Write - other.Write`（tx.go:683） → [状态写入] `diff.WriteTime = s.WriteTime - other.WriteTime`（tx.go:684） |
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
| `Tx.WriteTo` | `tx.go:304` | 失败路径：Tx.WriteTo: 失败返回 `return 0, err`（tx.go:308）；Tx.WriteTo: 失败返回 `return n, fmt.Errorf("meta 0 copy: %s", err)`（tx.go:324）；Tx.WriteTo: 失败返回 `return n, fmt.Errorf("meta 1 copy: %s", err)`（tx.go:334）；Tx.WriteTo: 失败返回 `return n, fmt.Errorf("seek: %s", err)`（tx.go:339）；Tx.WriteTo: 失败返回 `return n, err`（tx.go:346） |
| `Tx.WriteTo` | `tx.go:304` | 源码顺序：[主干] `os.OpenFile`（tx.go:306） → [状态写入] `page.flags = metaPageFlag`（tx.go:315） → [主干] `page.meta`（tx.go:316） → [状态写入] `page.id = 0`（tx.go:319） → [持久化] `w.Write`（tx.go:321） → [主干] `f.Seek`（tx.go:338） → [实参求值] `tx.Size`（tx.go:343） → [主干] `io.CopyN`（tx.go:343） → [清理] `f.Close`（tx.go:349） |
| `Tx.write` | `tx.go:474` | 条件分支：Tx.write: 条件 `err != nil`（tx.go:500）；Tx.write: 条件 `!tx.db.NoSync \|\| IgnoreNoSync`（tx.go:520）；成立时调用 `fdatasync`（tx.go:521）；Tx.write: 条件 `err != nil`（tx.go:521） |
| `Tx.write` | `tx.go:474` | 循环：Tx.write: 循环 `for _, p := range tx.pages`（tx.go:477）；Tx.write: 循环 `for _, p := range pages`（tx.go:485）；Tx.write: 循环 `for _, p := range pages`（tx.go:527） |
| `Tx.write` | `tx.go:474` | 失败路径：Tx.write: 失败返回 `return err`（tx.go:501）；Tx.write: 失败返回 `return err`（tx.go:522） |
| `Tx.write` | `tx.go:474` | 源码顺序：[状态写入] `tx.pages = make(map[pgid]*page)`（tx.go:481） → [主干] `sort.Sort`（tx.go:482） → [状态写入] `tx.stats.Write ++`（tx.go:505） → [状态写入] `buf[i] = 0`（tx.go:538） |
| `Tx.OnCommit` | `tx.go:137` | 源码顺序：[状态写入] `tx.commitHandlers = append(tx.commitHandlers, fn)`（tx.go:138） |
| `Tx.check` | `tx.go:383` | 循环：Tx.check: 循环 `for _, id := range all`（tx.go:388）；Tx.check: 循环 `for i := uint32(0); i <= tx.page(tx.meta.freelist).overflow; i++`（tx.go:399）；Tx.check: 循环 `for i := pgid(0); i < tx.meta.pgid; i++`（tx.go:407） |
| `Tx.check` | `tx.go:383` | 源码顺序：[实参求值] `tx.db.freelist.count`（tx.go:386） → [主干] `tx.db.freelist.copyall`（tx.go:387） → [状态写入] `freed[id] = true`（tx.go:392） → [主干] `tx.page`（tx.go:397） → [状态写入] `reachable[0] = tx.page(0)`（tx.go:397） → [状态写入] `reachable[1] = tx.page(1)`（tx.go:398） → [状态写入] `reachable[tx.meta.freelist+pgid(i)] = tx.page(tx.meta.freelist)`（tx.go:400） → [校验] `tx.checkBucket`（tx.go:404） |
| `Tx.close` | `tx.go:260` | 条件分支：Tx.close: 条件 `tx.db == nil`（tx.go:261）；Tx.close: 条件 `tx.writable`（tx.go:264）；成立时调用 `tx.db.freelist.free_count`（tx.go:266）、`tx.db.freelist.pending_count`（tx.go:267）、`tx.db.freelist.size`（tx.go:268）、`tx.db.rwlock.Unlock`（tx.go:272）、`tx.db.statlock.Lock`（tx.go:275）、`tx.db.stats.TxStats.add`（tx.go:280）、`tx.db.statlock.Unlock`（tx.go:281）；Tx.close: 条件 `else`（tx.go:282）；成立时调用 `tx.db.removeTx`（tx.go:283） |
| `Tx.close` | `tx.go:260` | 恢复/清理：Tx.close: 恢复/清理 条件 `tx.writable` 下调用 `tx.db.freelist.free_count`（tx.go:266）；Tx.close: 恢复/清理 条件 `tx.writable` 下调用 `tx.db.rwlock.Unlock`（tx.go:272）；Tx.close: 恢复/清理 条件 `tx.writable` 下调用 `tx.db.statlock.Unlock`（tx.go:281）；Tx.close: 恢复/清理 条件 `else` 下调用 `tx.db.removeTx`（tx.go:283） |
| `Tx.close` | `tx.go:260` | 源码顺序：[状态写入] `tx.db.rwtx = nil`（tx.go:271） → [状态写入] `tx.db.stats.FreePageN = freelistFreeN`（tx.go:276） → [状态写入] `tx.db.stats.PendingPageN = freelistPendingN`（tx.go:277） → [状态写入] `tx.db.stats.FreeAlloc = (freelistFreeN + freelistPendingN) * tx.db.pageSize`（tx.go:278） → [状态写入] `tx.db.stats.FreelistInuse = freelistAlloc`（tx.go:279） → [状态写入] `tx.db = nil`（tx.go:287） → [状态写入] `tx.meta = nil`（tx.go:288） → [状态写入] `tx.root = Bucket{tx: tx}`（tx.go:289） → [状态写入] `tx.pages = nil`（tx.go:290） |
| `Tx.init` | `tx.go:44` | 条件分支：Tx.init: 条件 `tx.writable`（tx.go:58）；成立时调用 `txid`（tx.go:60） |
| `Tx.init` | `tx.go:44` | 源码顺序：[状态写入] `tx.db = db`（tx.go:45） → [状态写入] `tx.pages = nil`（tx.go:46） → [状态写入] `tx.meta = &meta{}`（tx.go:49） → [主干] `db.meta`（tx.go:50） → [状态写入] `tx.root = newBucket(tx)`（tx.go:53） → [状态写入] `tx.root.bucket = &bucket{}`（tx.go:54） → [状态写入] `tx.meta.txid += txid(1)`（tx.go:60） |
| `Tx.Copy` | `tx.go:297` | 失败路径：Tx.Copy: 失败返回 `return err`（tx.go:299） |
| `Tx.Copy` | `tx.go:297` | 源码顺序：[持久化] `tx.WriteTo`（tx.go:298） |
| `Tx.page` | `tx.go:571` | 条件分支：Tx.page: 条件 `tx.pages != nil`（tx.go:573） |
| `Tx.page` | `tx.go:571` | 源码顺序：[主干] `tx.db.page`（tx.go:580） |
| `TxStats.add` | `tx.go:653` | 源码顺序：[状态写入] `s.PageCount += other.PageCount`（tx.go:654） → [状态写入] `s.PageAlloc += other.PageAlloc`（tx.go:655） → [状态写入] `s.CursorCount += other.CursorCount`（tx.go:656） → [状态写入] `s.NodeCount += other.NodeCount`（tx.go:657） → [状态写入] `s.NodeDeref += other.NodeDeref`（tx.go:658） → [状态写入] `s.Rebalance += other.Rebalance`（tx.go:659） → [状态写入] `s.RebalanceTime += other.RebalanceTime`（tx.go:660） → [状态写入] `s.Split += other.Split`（tx.go:661） → [状态写入] `s.Spill += other.Spill`（tx.go:662） → [状态写入] `s.SpillTime += other.SpillTime`（tx.go:663） → [状态写入] `s.Write += other.Write`（tx.go:664） → [状态写入] `s.WriteTime += other.WriteTime`（tx.go:665） |
| `Tx.checkBucket` | `tx.go:418` | 条件分支：Tx.checkBucket: 条件 `b.root == 0`（tx.go:420）；Tx.checkBucket: 嵌套块内调用 `pgid`（第5章）（tx.go:431）；Tx.checkBucket: 嵌套块内调用 `p.typ`（tx.go:443）；Tx.checkBucket: 嵌套块内调用 `b.Bucket`（tx.go:449）；Tx.checkBucket: 嵌套块内调用 `tx.checkBucket`（tx.go:450） |
| `Tx.checkBucket` | `tx.go:418` | 循环：Tx.checkBucket: 循环 `for i := pgid(0); i <= pgid(p.overflow); i++ {`（tx.go:431） |
| `Tx.checkBucket` | `tx.go:418` | 源码顺序：[主干] `b.tx.forEachPage`（tx.go:425） → [状态写入] `reachable[id] = p`（tx.go:436） → [主干] `b.ForEach`（tx.go:448） |
| `Tx.forEachPage` | `tx.go:584` | 条件分支：Tx.forEachPage: 条件 `(p.flags & branchPageFlag) != 0`（tx.go:591）；成立时调用 `p.branchPageElement`（tx.go:593）、`tx.forEachPage`（tx.go:594） |
| `Tx.forEachPage` | `tx.go:584` | 循环：Tx.forEachPage: 循环 `for i := 0; i < int(p.count); i++ {`（tx.go:592） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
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

本章源码清单共记录 63 条可解析路径；按入口→落点去重并剔除异常工厂与纯工具类终点后为 47 条，实际列出 20 条。
第3章按跳数降序下表最多列出 20 行，其余 27 条不在表内。每一跳都在源码里，断链处标为静态解析中断，不猜目标。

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

- `bolt`：项目内出边 0 条（无）；外部导入 16 条（`unsafe`、`fmt`、`os`、`sort`、`syscall`、`time`…）。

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

- 本章以 Tx 与 TxStats 为基础支撑单元。围绕 txid 标识与统计信息组织事务相关状态。为 bolt 包提供底层数据结构与访问入口。设计上以轻量结构承载标识与统计职责，避免将事务处理逻辑耦合进基础类型。
  从而保持包内职责边界清晰。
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

**3. 🔵★★★ `Tx` 的声明跨度 517 行，占它所在文件 `tx.go`（686 行）的 75%（按声明首尾计，不含同文件内章内其他单元的方法）：同文件其余实现承担什么职责？**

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

- 读完第3章后，详见第4章《bolt｜Cursor、elemRef：基础支撑》。对照本章的调用落点查看下一层的实现与边界。
