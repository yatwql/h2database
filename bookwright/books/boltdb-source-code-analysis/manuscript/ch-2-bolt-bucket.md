# 第2章 bolt｜Bucket、BucketStats：基础支撑

> **本章导读**：第2章围绕《bolt｜Bucket、BucketStats：基础支撑》的机制与边界展开。覆盖 1 个包中的 3 个核心单元（2 个文件、656 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第2章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第2章 `bolt` 中本章 3 个单元的职责边界（2 个文件、656 行实现）
> - 说清第2章 `Bucket` 的入口与它在 `bolt` 里的位置
> - 说清第2章 `BucketStats` 的入口与它在 `bolt` 里的位置

先从 `bolt` 的 `Bucket` 入口看起：

```go
// bucket.go:72-74
func (b *Bucket) Tx() *Tx {
	return b.tx
}
```

## 2.1 机制总览

第2章先按机制解释 1 个包（bolt）的职责与数据、控制流，再给出不变量、风险与设计取舍；包表、类型表与入口坐标作为支撑附录列在后面。

第2章《bolt｜Bucket、BucketStats：基础支撑》围绕 1 个包中的 3 个核心单元（2 个文件、656 行）展开。承载状态的核心类型包括 `Bucket`（`bucket.go:36`，593 行、16 个公开入口）；
共 7 个字段，如 `bucket`: *bucket、`tx`: *Tx、`buckets`: map[string]*Bucket、`page`（第5章）: *page、
`rootNode`: *node、`nodes`: map[pgid]*node；`BucketStats`（`bucket.go:730`，40 行、1 个公开入口）；共 13 个字段，如 `BranchPageN`: int、
`BranchOverflowN`: int、`LeafPageN`: int、`LeafOverflowN`: int、`KeyN`: int、`Depth`: int；

`bucket`（`bucket.go:56`，4 行、0 个公开入口），是 4 行的包内类型声明（0 个公开方法）；bucket 作为字段与参数引用的内部类型，不构成对外 API 入口；共 2 个字段，如 `root`: pgid、
`sequence`: uint64。


数据与控制流沿机制档案展开：机制 `Stats`（`bucket.go:398`）聚合 41 条可解析路径与 21 个同簇入口。可证主干共 2 步，从 `b.forEachPage` 起依次推进。
末步 `s.Add`（bucket.go:475） 为收束调用，位于所有写入之后。源码注释给出的阶段理由是：`Add`（`bucket.go:474`）「Add the stats for all sub-buckets」。
条件阶段（仅条件成立时执行）不计入主干：`p.leafPageElement`（`bucket.go:421` ）、`p.leafPageElement`（`bucket.go:438` ）、
`subStats.Add`（`bucket.go:442` ）、`b.openBucket`（`bucket.go:442` ）、`e.value`（`bucket.go:442` ）。

期间写入 `s.BucketN` 等 14 处状态（bucket.go:401）。条件/失败分支由 `p.leafPageElement`（`bucket.go:421`）、
`p.leafPageElement`（`bucket.go:438`） 等承接，不并入主干序列。同簇入口还包括 `CreateBucket`、`Put`、`DeleteBucket` 等。


风险侧不变量示例见 `bucket.go:382`：「The provided function must not modify the bucket; this will result in undefined behavior.」；
失败入口示例 `bucket.go:710`：「inline bucket non-zero page access(2): %d != 0」；本章共记录不变量 4 条、失败入口 5 条。

以下三张图共同说明第2章的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。

<!-- generated:architecture-map -->

如图 2-1 所示，本章 1 个源码包按职责分层。箭头标注包依赖方向，先据此建立第2章的系统地图。

**图 2-1: 标注模块分层与依赖方向**

```text
<!-- 围栏 ch-2:2-1 -->
模块分层与依赖方向：
基础层（1）
┌───────────────────────────────────┐
│ bolt                              │
│ 23 文件 · 4,541 行（本章 656 行） │
└───────────────────────────────────┘
入向依赖（1）
┌───────────────────────────┐
│ cmd/bolt                  │
│ 项目内调用方，依赖 `bolt` │
└───────────────────────────┘

内部单元分组（按源码文件）：
  bucket.go：3 个单元 · 637 行 · 公开入口 17 个
┌─────────────────────────────┐  ┌───────────────────────────┐  ┌──────────────────────────┐
│ Bucket                      │  │ BucketStats               │  │ bucket                   │
│ 类型 · 593 行 · 16 公开入口 │  │ 类型 · 40 行 · 1 公开入口 │  │ 类型 · 4 行 · 0 公开入口 │
└─────────────────────────────┘  └───────────────────────────┘  └──────────────────────────┘

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：分组框为职责层；箭头为项目内包依赖（数字为引用次数，未记录次数时标“入向”）
<!-- 示意：模块分层与依赖方向（由源码清单生成，示意画法，不渲染单一源码声明） -->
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
字段引用类型：Tx（bucket.go:38）

类型协作（箭头为可证调用点）：
  Bucket ──调用──▶ BucketStats（bucket.go:442）
  Bucket ──字段调用──▶ Tx（bucket.go:488）
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 2-3 所示，1 条关键调用路径按起止顺序列出。箭头区分可证主干与条件分支，坐标可回查第2章源码。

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
本章涉及 1 个包中的 3 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `Bucket` 为主干（`bucket.go:36`，593 行、16 个公开入口）。`BucketStats` 为下一级支撑（`bucket.go:730`，40 行、1 个公开入口）。

`Bucket`（`bucket.go:36`）的字段模型：`bucket`: *bucket（`bucket.go:37`）、`tx`: *Tx（`bucket.go:38`）、
`buckets`: map[string]*Bucket（`bucket.go:39`）、`page`（第5章）: *page（`bucket.go:40`）、
`rootNode`: *node（`bucket.go:41`）、`nodes`: map[pgid]*node（`bucket.go:42`）；共 7 项，其余见数据模型表。

`BucketStats`（`bucket.go:730`）的字段模型：`BranchPageN`: int（`bucket.go:732`）、`BranchOverflowN`: int（`bucket.go:733`）、
`LeafPageN`: int（`bucket.go:734`）、`LeafOverflowN`: int（`bucket.go:735`）、`KeyN`: int（`bucket.go:738`）、
`Depth`: int（`bucket.go:739`）；共 13 项，其余见数据模型表。

`bucket`（`bucket.go:56`）的字段模型：`root`: pgid（`bucket.go:57`）、`sequence`: uint64（`bucket.go:58`）。

关键流程从 `Stats`（`bucket.go:398`）经 4 跳到 `DB.page`（`db.go:792`）。路径明细见 §2.3.2。

约束示例见 `bucket.go:48`：「This is non-persisted across transactions so it must be set in every Tx」；失败示例见 `bucket.go:556`：
「misplaced bucket header: %x -> %x」；第2章共记录不变量 4 条、失败入口 5 条。
<!-- /longform:architecture -->

### 2.2.2 核心类型与证据坐标

- `Bucket`（`bolt`）。593 行、16 个公开入口，坐标 `bucket.go:36`。
- `BucketStats`（`bolt`）。40 行、1 个公开入口，坐标 `bucket.go:730`。
- `bucket`（`bolt`）。4 行、0 个公开入口，坐标 `bucket.go:56`；包内类型/标识符声明，无公开入口。

### 2.2.3 关键协作路径

- `free`（`bucket.go:676`）→ `DB.page`（`db.go:792`），5 跳。
- `Stats`（`bucket.go:398`）→ `DB.page`（`db.go:792`），4 跳。
- `forEachPageNode`（`bucket.go:493`）→ `DB.page`（`db.go:792`），4 跳。
- 清单共记录 41 条可解析路径；其余路径的入口与落点见 §2.8.5，该节在表前说明列出条数与未列条数。

<!-- generated:design-risks -->

### 2.2.4 设计约束与风险要点

- **依赖角色**：第2章`bolt`（基础层，被项目内包依赖 1 处）。
- **不变量**：第2章共 4 条，位于 `bucket.go:48`、`bucket.go:283`、`bucket.go:382`。设计约束以这些条目为前提。
- **失败入口**：第2章共 5 条，位于 `bucket.go:556`、`bucket.go:559`、`bucket.go:577`。写路径的取舍围绕这些入口展开。
<!-- /generated -->

### 2.2.5 源码摘录

以下摘录对应 `bucket.go:103-117`。用于核对实现与注释摘要是否一致：

```go
// bucket.go:103-117
func (b *Bucket) Bucket(name []byte) *Bucket {
	if b.buckets != nil {
		if child := b.buckets[string(name)]; child != nil {
			return child
		}
	}

	// Move cursor to key.
	c := b.Cursor()
	k, v, flags := c.seek(name)

	// Return nil if the key doesn't exist or it is not a bucket.
	if !bytes.Equal(name, k) || (flags&bucketLeafFlag) == 0 {
		return nil
	}
// ... 省略：其余 8 行未展示（完整块 bucket.go:103-126）
```

该摘录来自 `Bucket` 的主入口附近，阅读时先对照上文的职责判断，再沿调用路径核对参数与返回值。

## 2.3 关键流程与协作机制


### 2.3.1 机制综述

<!-- longform:flows -->
机制 `Stats`（`bucket.go:398`）再检查 `b.root == 0`（`bucket.go:402`）。不满足即返回，把校验放在主干之前。它随后可证主干共 2 步，从 `b.forEachPage` 起依次推进。
末步 `s.Add`（bucket.go:475） 为收束调用，位于所有写入之后。期间写入 `s.BucketN` 等 14 处状态（bucket.go:401）。
条件/失败分支由 `p.leafPageElement`（`bucket.go:421`）、`p.leafPageElement`（`bucket.go:438`） 等承接，不并入主干序列。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §2.3.2；清单共记录 41 条可解析路径，入口与落点见 §2.8.5。调用方从这些入口进入 `Bucket` 所在实现单元。

不变量共 4 条（注释 4 条），示例 `bucket.go:48`：「This is non-persisted across transactions so it must be set in every Tx」。
失败入口共 5 条（panic 4 条、断言 1 条）。示例 `bucket.go:556`：「misplaced bucket header: %x -> %x」。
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

- **调用路径**：第2章共 41 条，示例 `free` → `DB.page`（5 跳，`bucket.go:676` → `db.go:792`）。
- **依赖协作**：第2章共 16 条（项目内 0 条、外部 16 条）。
- **不变量**：第2章共记录 4 条，坐标 `bucket.go:48`、`bucket.go:283`、`bucket.go:382`。
- **失败入口**：第2章共记录 5 条，坐标 `bucket.go:556`、`bucket.go:559`、`bucket.go:577`。
<!-- /generated -->

### 2.3.3 源码摘录

**`bucket.go:753-768`**

```go
// bucket.go:753-768
func (s *BucketStats) Add(other BucketStats) {
	s.BranchPageN += other.BranchPageN
	s.BranchOverflowN += other.BranchOverflowN
	s.LeafPageN += other.LeafPageN
	s.LeafOverflowN += other.LeafOverflowN
	s.KeyN += other.KeyN
	if s.Depth < other.Depth {
		s.Depth = other.Depth
	}
	s.BranchAlloc += other.BranchAlloc
	s.BranchInuse += other.BranchInuse
	s.LeafAlloc += other.LeafAlloc
	s.LeafInuse += other.LeafInuse

	s.BucketN += other.BucketN
	s.InlineBucketN += other.InlineBucketN
// ... 省略：其余 2 行未展示（完整块 bucket.go:753-770）
```

### 2.3.4 机制源码摘录

**`Stats（bucket.go:398-477）`**

```go
// bucket.go:398-477
func (b *Bucket) Stats() BucketStats {
	var s, subStats BucketStats
	pageSize := b.tx.db.pageSize
	s.BucketN += 1
	if b.root == 0 {
		s.InlineBucketN += 1
	}
	b.forEachPage(func(p *page, depth int) {
		if (p.flags & leafPageFlag) != 0 {
			s.KeyN += int(p.count)

			// used totals the used bytes for the page
			used := pageHeaderSize

			if p.count != 0 {
				// If page has any elements, add all element headers.
				used += leafPageElementSize * int(p.count-1)

				// Add all element key, value sizes.
				// The computation takes advantage of the fact that the position
				// of the last element's key/value equals to the total of the sizes
				// of all previous elements' keys and values.
				// It also includes the last element's header.
				lastElement := p.leafPageElement(p.count - 1)
				used += int(lastElement.pos + lastElement.ksize + lastElement.vsize)
			}

			if b.root == 0 {
				// For inlined bucket just update the inline stats
				s.InlineBucketInuse += used
			} else {
				// For non-inlined bucket update all the leaf stats
				s.LeafPageN++
				s.LeafInuse += used
				s.LeafOverflowN += int(p.overflow)

				// Collect stats from sub-buckets.
				// Do that by iterating over all element headers
				// looking for the ones with the bucketLeafFlag.
				for i := uint16(0); i < p.count; i++ {
					e := p.leafPageElement(i)
					if (e.flags & bucketLeafFlag) != 0 {
						// For any bucket element, open the element value
						// and recursively call Stats on the contained bucket.
						subStats.Add(b.openBucket(e.value()).Stats())
					}
				}
			}
		} else if (p.flags & branchPageFlag) != 0 {
			s.BranchPageN++
			lastElement := p.branchPageElement(p.count - 1)

			// used totals the used bytes for the page
			// Add header and all element headers.
			used := pageHeaderSize + (branchPageElementSize * int(p.count-1))

			// Add size of all keys and values.
			// Again, use the fact that last element's position equals to
			// the total of key, value sizes of all previous elements.
			used += int(lastElement.pos + lastElement.ksize)
			s.BranchInuse += used
			s.BranchOverflowN += int(p.overflow)
		}

		// Keep track of maximum page depth.
		if depth+1 > s.Depth {
			s.Depth = (depth + 1)
		}
	})

	// Alloc stats can be computed from page counts and pageSize.
	s.BranchAlloc = (s.BranchPageN + s.BranchOverflowN) * pageSize
	s.LeafAlloc = (s.LeafPageN + s.LeafOverflowN) * pageSize

	// Add the max depth of sub-buckets to get total nested depth.
	s.Depth += subStats.Depth
	// Add the stats for all sub-buckets
	s.Add(subStats)
	return s
}
```

## 2.4 经典设计与权衡

第2章围绕 3 个核心单元与 16 条依赖关系。

### 2.4.1 设计取舍综述

<!-- longform:tradeoffs -->
本章的经典设计取舍围绕 `Bucket`、`BucketStats`、`bucket` 展开。依据来自源码注释与失败分支。


机制 `Stats`（`bucket.go:398`）按源码顺序的可证主干依次调用：`b.forEachPage` → `s.Add`（共 2 个阶段）。条件调用（仅条件成立时执行）`p.leafPageElement`、
`p.leafPageElement`、`subStats.Add`、`b.openBucket`、`e.value` 不计入这 2 个阶段。

`Stats`把条件 `b.root == 0`（bucket.go:402）作为进入主干前的边界检查。

失败入口的 1 条断言围绕字段 `nodes`（第5章）：`bucket.go:644`「nodes map expected」。在调用入口处直接以断言拒绝。

受管标记：字段 `bucket`（`bucket.go:37`） 在入口断言中被检查。`Cursor.seek` 的断言据此直接拒绝该调用；该标记由外层托管路径设置，事务自身不再执行被禁止的提交或回滚。

脏页缓存：字段 `buckets`（`bucket.go:39`） 记录本事务分配过的页；
`Bucket.DeleteBucket` 中写 `b.buckets` delete() delete(b.buckets. string(key))（`bucket.go:250`）。
`Bucket.Bucket` 中写 `b.buckets[string(name)]` = `child`（`bucket.go:122`）。
`Bucket.Bucket` 先检查条件 `b.buckets != nil`（`bucket.go:104`），命中缓存直接返回；未命中才调用 `b.Cursor`（`bucket.go:111`） 读取页数据。


- **取舍结论**（`bucket.go:44`）：结论：Sets the threshold for filling nodes when they split。

- **约束注释**（`bucket.go:119`）：源码注释写明「Otherwise create a bucket and cache it.」。

- **约束注释**（`bucket.go:350`）：
  源码注释写明「Materialize the root node if it hasn't been already so that the bucket will be saved during commit.」。

- **约束注释**（`bucket.go:703`）：
  源码注释写明「pageNode returns the in-memory node, if it exists. Otherwise returns the underlying page.」。

第2章共记录不变量 4 条、失败入口 5 条，约束与失败边界的坐标见相应事实表。
<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 2.4.2 核心设计证据

- `Bucket`（`bolt`，type）。调用关联 1 条，593 行、16 个公开入口。坐标 `bucket.go:36`。
- `BucketStats`（`bolt`，type）。调用关联 1 条，40 行、1 个公开入口，坐标 `bucket.go:730`。
- `bucket`（`bolt`，type）。调用关联 0 条，4 行、0 个公开入口，坐标 `bucket.go:56`。

### 2.4.3 权衡与约束要点

- **核心单元**：`Bucket`（`bucket.go:36`，调用关联 1 条）。
- **依赖方向**：第2章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）。
- **不变量约束**：第2章共 4 条，写在 `bucket.go:48`、`bucket.go:283`、`bucket.go:382`。设计取舍以这些边界为前提。
- **失败处理**：第2章共 5 条，位于 `bucket.go:556`、`bucket.go:559`、`bucket.go:577`。写路径的取舍围绕这些失败边界展开。
<!-- /generated -->

### 2.4.4 源码摘录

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

## 2.5 深读要点

- `bolt` 占本章 100% 的包实现行数，公开单元 2 个；入口坐标见 §2.8。
- 第2章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `Bucket` 有 16 个公开入口、调用关联 1 条。

### 2.5.1 源码精读

`Bucket` 是类型，声明于 `bucket.go:36`。源码跨度 593 行，公开入口 16 个。源码记录的代表入口包括 `Bucket`、`CreateBucket`、
`CreateBucketIfNotExists` 等 16 个。

`BucketStats` 是类型，声明于 `bucket.go:730`。源码跨度 40 行，公开入口 1 个。源码记录的代表入口包括 `Add`。

`bucket` 是类型，声明于 `bucket.go:56`。源码跨度 4 行，公开入口 0 个。bucket 是 4 行的包内类型/标识符声明（0 个公开方法）。

### 2.5.2 核心机制事实

`Bucket.spill`（`bucket.go:526`）的输入侧无参数；读取字段 `b.buckets`、`child.bucket`、`child.rootNode`、
`b.rootNode.pgid`（共 5 个，节选前 4 个）。主干上步骤 1 调用 `b.rootNode.spill`（见 `bucket.go:570`）；
步骤 2 调用 `b.rootNode.root`（见 `bucket.go:573`）。状态变化写入 `b.rootNode` = `b.rootNode.root()`（`bucket.go:573`）；
再写 `b.root` = b.rootNode.pgid。条件 `b.rootNode == nil`（见 `bucket.go:565`）；
条件 `b.rootNode.pgid >= b.tx.meta.pgid` 成立时调用 `fmt.Sprintf`；

节选 2/6 个分支条件，完整见下表。`Bucket.spill` 落点为 `node.split`；另及 `Bucket.Cursor`；另及 `node.root`。路径 1：`node.spill` → `node.split`；
路径 2：`Bucket.Cursor`（`Bucket.spill` 条件分支直达）；路径 3：`node.root`（`Bucket.spill` 条件分支直达）；`Bucket.spill` 的可解析路径有 3 条经过该入口或落点。
`Bucket.spill` 代价与边界：主干 2 步、分支 6 个、2 写入、1 循环。

`BucketStats.Add` 输入侧接收参数 `other`（起于 `bucket.go:753`）；读取字段 `other.BranchPageN`、`other.BranchOverflowN`、
`other.LeafPageN`、`other.LeafOverflowN`（共 14 个，节选前 4 个）。`BucketStats.Add`（`bucket.go:753`）无主干调用。
状态变化写入 `s.BranchPageN` += other.BranchPageN（`bucket.go:754`）；再写 `s.BranchOverflowN` += other.BranchOverflowN；
再写 `s.LeafPageN` += other.LeafPageN；节选 3/13 项写入，完整见下表。条件 `s.Depth < other.Depth`（见 `bucket.go:759`）。

`BucketStats.Add` 代价与边界：主干 0 步、分支 1 个、13 写入、无循环。

`Bucket.free`（`bucket.go:676`）的输入侧无参数；读取字段 `b.tx`、`tx.meta.txid`。主干上步骤 1 调用 `b.forEachPageNode`（见 `bucket.go:682`）。
状态变化写入 `b.root` = 0（`bucket.go:689`）。条件 `b.root == 0`（见 `bucket.go:677`）；分支调用 `tx.db.freelist.free`；分支调用 `n.free`。
`Bucket.free` 代价与边界：主干 1 步、分支 1 个、1 写入、无循环。

`Bucket.rebalance`（`bucket.go:633`）的输入侧无参数；读取字段 `b.nodes`、`b.buckets`。`Bucket.rebalance` 落点为 `Bucket.rebalance`。
`Bucket.rebalance` 的可解析路径有 1 条经过该入口或落点。`Bucket.rebalance` 代价与边界：主干 0 步、分支 0 个、0 写入、2 循环。

`Bucket.write`（`bucket.go:616`）的输入侧无参数；读取字段 `b.rootNode`、`b.bucket`。主干上实参求值 `n.size`（不计入步序）（见 `bucket.go:619`）；
步骤 1 调用 `n.write`（见 `bucket.go:627`）。`Bucket.write` 落点为 `Bucket.write`。`Bucket.write` 的可解析路径有 1 条经过该入口或落点。
`Bucket.write` 代价与边界：主干 1 步、分支 0 个、0 写入、无循环。

`Bucket.DeleteBucket` 输入侧接收参数 `key`（起于 `bucket.go:217`）；读取字段 `b.tx.db`。主干上步骤 1 调用 `b.Cursor`（见 `bucket.go:225`）；
步骤 2 调用 `c.seek`（见 `bucket.go:226`）；步骤 3 调用 `b.Bucket`；步骤 4 调用 `child.ForEach`；节选 4/6 步，完整见下表。
状态变化写入 `b.buckets` delete() `delete(b.buckets, string(key))`（`bucket.go:250`）；再写 `child.nodes` = nil；
再写 `child.rootNode` = nil。条件 `b.tx.db == nil`（见 `bucket.go:218`）；条件 `!b.Writable()` 成立时调用 `b.Writable`；

条件 `!bytes.Equal(key, k)` 成立时调用 `bytes.Equal`；节选 2/6 个分支条件，完整见下表。`Bucket.DeleteBucket` 落点为 `Bucket.Cursor`；
另及 `Bucket.Writable`。路径 1：`Bucket.Bucket` → `Bucket.Cursor`；路径 2：`Bucket.Writable`（`Bucket.DeleteBucket` 条件分支直达）；
`Bucket.DeleteBucket` 的可解析路径有 3 条经过该入口或落点。`Bucket.DeleteBucket` 代价与边界：主干 6 步、分支 6 个、3 写入、无循环。

`Bucket.Delete` 输入侧接收参数 `key`（起于 `bucket.go:317`）；读取字段 `b.tx.db`。主干上步骤 1 调用 `b.Cursor`（见 `bucket.go:325`）；
步骤 2 调用 `c.seek`（见 `bucket.go:326`）；步骤 3 调用 `c.node`。条件 `b.tx.db == nil`（见 `bucket.go:318`）；节选 2/3 个分支条件，完整见下表。
`Bucket.Delete` 落点为 `Bucket.Writable`；另及 `Bucket.Cursor`。路径 1：`Bucket.Writable`（`Bucket.Delete` 条件分支直达）；路径 2：
`Bucket.Cursor`（`Bucket.Delete` 条件分支直达）；`Bucket.Delete` 的可解析路径有 2 条经过该入口或落点。

`Bucket.Delete` 代价与边界：主干 3 步、分支 3 个、0 写入、无循环。

`Bucket.Put` 输入侧接收参数 `key`、`value`（起于 `bucket.go:285`）；读取字段 `b.tx.db`。主干上步骤 1 调用 `b.Cursor`（见 `bucket.go:299`）；
步骤 2 调用 `c.seek`（见 `bucket.go:300`）；步骤 3 调用 `c.node`。条件 `b.tx.db == nil`（见 `bucket.go:286`）；
条件 `bytes.Equal(key, k) && (flags&bucketLeafFlag) != 0` 成立时调用 `bytes.Equal`；节选 2/6 个分支条件，完整见下表。
`Bucket.Put` 落点为 `Bucket.Writable`；另及 `Bucket.Cursor`；另及 `cloneBytes`。路径 1：`Bucket.Writable`（`Bucket.Put` 条件分支直达）；

路径 2：`Bucket.Cursor`（`Bucket.Put` 条件分支直达）；路径 3：`cloneBytes`（`Bucket.Put` 条件分支直达）；`Bucket.Put` 的可解析路径有 3 条经过该入口或落点。
`Bucket.Put` 代价与边界：主干 3 步、分支 6 个、0 写入、无循环。

`Bucket.NextSequence`（`bucket.go:362`）的输入侧无参数；读取字段 `b.tx.db`、`b.rootNode`、`b.root`。
状态变化写入 `b.bucket.sequence` ++（`bucket.go:376`）。条件 `b.tx.db == nil`（见 `bucket.go:363`）；
条件 `b.rootNode == nil` 成立时调用 `b.node`；节选 2/3 个分支条件，完整见下表。`Bucket.NextSequence` 落点为 `_assert`；另及 `Bucket.Writable`。路径 1：
`Bucket.node` → `_assert`；路径 2：`Bucket.Writable`（`Bucket.NextSequence` 条件分支直达）；
`Bucket.NextSequence` 的可解析路径有 2 条经过该入口或落点。

`Bucket.NextSequence` 代价与边界：主干 0 步、分支 3 个、1 写入、无循环。

`Bucket.openBucket` 输入侧接收参数 `value`（起于 `bucket.go:130`）；读取字段 `b.tx`、`b.tx.writable`、`child.root`。
状态变化写入 `child.bucket` = `&bucket{}`（`bucket.go:144`）；
再写 `child.page` = `(*page)(unsafe.Pointer(&value[bucketHeaderSize]))`。条件 `unaligned`（见 `bucket.go:137`）；
该条件下调用 `cloneBytes`；节选 2/4 个分支条件，完整见下表。`Bucket.openBucket` 落点为 `newBucket`；另及 `cloneBytes`。路径 1：
`newBucket`（`Bucket.openBucket` 条件分支直达）；

路径 2：`cloneBytes`（`Bucket.openBucket` 条件分支直达）；`Bucket.openBucket` 的可解析路径有 2 条经过该入口或落点。`Bucket.openBucket` 代价与边界：主干 0 步、
分支 4 个、2 写入、无循环。

| 类型 | 声明坐标 | 字段（名称: 类型，坐标，注释） |
| --- | --- | --- |
| `Bucket` | `bucket.go:36` | `bucket`: *bucket（`bucket.go:37`）；`tx`: *Tx（`bucket.go:38`），the associated transaction；`buckets`: map[string]*Bucket（`bucket.go:39`），subbucket cache；`page`（第5章）: *page（`bucket.go:40`），inline page reference；`rootNode`: *node（`bucket.go:41`），materialized node for the root page.；`nodes`: map[pgid]*node（`bucket.go:42`），node cache；`FillPercent`: float64（`bucket.go:49`），Sets the threshold for filling nodes when they split. By default, the bucket will fill to 50% but it can be useful to increase this amount if you know that your write workloads are mostly append-only. This is non-persisted across transactions so it must be set in every Tx. |
| `BucketStats` | `bucket.go:730` | `BranchPageN`: int（`bucket.go:732`），number of logical branch pages；`BranchOverflowN`: int（`bucket.go:733`），number of physical branch overflow pages；`LeafPageN`: int（`bucket.go:734`），number of logical leaf pages；`LeafOverflowN`: int（`bucket.go:735`），number of physical leaf overflow pages；`KeyN`: int（`bucket.go:738`），number of keys/value pairs；`Depth`: int（`bucket.go:739`），number of levels in B+tree；`BranchAlloc`: int（`bucket.go:742`），bytes allocated for physical branch pages；`BranchInuse`: int（`bucket.go:743`），bytes actually used for branch data；`LeafAlloc`: int（`bucket.go:744`），bytes allocated for physical leaf pages；`LeafInuse`: int（`bucket.go:745`），bytes actually used for leaf data；`BucketN`: int（`bucket.go:748`），total number of buckets including the top bucket；`InlineBucketN`: int（`bucket.go:749`），total number on inlined buckets；`InlineBucketInuse`: int（`bucket.go:750`），bytes used for inlined buckets (also accounted for in LeafInuse) |
| `bucket` | `bucket.go:56` | `root`: pgid（`bucket.go:57`），page id of the bucket's root-level page；`sequence`: uint64（`bucket.go:58`），monotonically incrementing, used by NextSequence() |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Stats` | `bucket.go:398` | 条件分支：Stats: 条件 `b.root == 0`（bucket.go:402）；Stats: 嵌套块内调用 `p.leafPageElement`（bucket.go:421）；Stats: 嵌套块内调用 `p.leafPageElement`（bucket.go:438）；Stats: 嵌套块内调用 `subStats.Add`（bucket.go:442）；Stats: 嵌套块内调用 `b.openBucket`（bucket.go:442）；Stats: 嵌套块内调用 `e.value`（bucket.go:442）；Stats: 嵌套块内调用 `p.branchPageElement`（bucket.go:448） |
| `Stats` | `bucket.go:398` | 循环：Stats: 循环 `for i := uint16(0); i < p.count; i++ {`（bucket.go:437） |
| `Stats` | `bucket.go:398` | 源码顺序：[状态写入] `s.BucketN += 1`（bucket.go:401） → [状态写入] `s.InlineBucketN += 1`（bucket.go:403） → [主干] `b.forEachPage`（bucket.go:405） → [状态写入] `s.KeyN += int(p.count)`（bucket.go:407） → [状态写入] `s.InlineBucketInuse += used`（bucket.go:427） → [状态写入] `s.LeafPageN ++`（bucket.go:430） → [状态写入] `s.LeafInuse += used`（bucket.go:431） → [状态写入] `s.LeafOverflowN += int(p.overflow)`（bucket.go:432） |
| `Stats` | `bucket.go:398` | 源码顺序（续）：[状态写入] `s.BranchPageN ++`（bucket.go:447） → [状态写入] `s.BranchInuse += used`（bucket.go:458） → [状态写入] `s.BranchOverflowN += int(p.overflow)`（bucket.go:459） → [状态写入] `s.Depth = (depth + 1)`（bucket.go:464） → [状态写入] `s.BranchAlloc = (s.BranchPageN + s.BranchOverflowN) * pageSize`（bucket.go:469） → [状态写入] `s.LeafAlloc = (s.LeafPageN + s.LeafOverflowN) * pageSize`（bucket.go:470） → [状态写入] `s.Depth += subStats.Depth`（bucket.go:473） → [主干] `s.Add`（bucket.go:475） |
| `Bucket.spill` | `bucket.go:526` | 条件分支：Bucket.spill: 条件 `err != nil`（bucket.go:537）；Bucket.spill: 条件 `!bytes.Equal([]byte(name), k)`（bucket.go:555）；Bucket.spill: 条件 `flags&bucketLeafFlag == 0`（bucket.go:558）；Bucket.spill: 条件 `b.rootNode == nil`（bucket.go:565）；Bucket.spill: 条件 `err != nil`（bucket.go:570）；Bucket.spill: 条件 `b.rootNode.pgid >= b.tx.meta.pgid`（bucket.go:576）；成立时调用 `fmt.Sprintf`（bucket.go:577） |
| `Bucket.spill` | `bucket.go:526` | 循环：Bucket.spill: 循环 `for name, child := range b.buckets`（bucket.go:528） |
| `Bucket.spill` | `bucket.go:526` | 失败路径：Bucket.spill: 失败返回 `return err`（bucket.go:538）；Bucket.spill: 失败返回 `panic(fmt.Sprintf("misplaced bucket header: %x -> %x", []byte(name), k))`（bucket.go:556）；Bucket.spill: 失败返回 `panic(fmt.Sprintf("unexpected bucket header flag: %x", flags))`（bucket.go:559）；Bucket.spill: 失败返回 `return err`（bucket.go:571）；Bucket.spill: 失败返回 `panic(fmt.Sprintf("pgid (%d) above high water mark (%d)", b.rootNode.pgid, b.tx.meta.pgid))`（bucket.go:577） |
| `Bucket.spill` | `bucket.go:526` | 源码顺序：[持久化] `b.rootNode.spill`（bucket.go:570） → [主干] `b.rootNode.root`（bucket.go:573） → [状态写入] `b.rootNode = b.rootNode.root()`（bucket.go:573） → [状态写入] `b.root = b.rootNode.pgid`（bucket.go:579） |
| `BucketStats.Add` | `bucket.go:753` | 条件分支：BucketStats.Add: 条件 `s.Depth < other.Depth`（bucket.go:759） |
| `BucketStats.Add` | `bucket.go:753` | 源码顺序：[状态写入] `s.BranchPageN += other.BranchPageN`（bucket.go:754） → [状态写入] `s.BranchOverflowN += other.BranchOverflowN`（bucket.go:755） → [状态写入] `s.LeafPageN += other.LeafPageN`（bucket.go:756） → [状态写入] `s.LeafOverflowN += other.LeafOverflowN`（bucket.go:757） → [状态写入] `s.KeyN += other.KeyN`（bucket.go:758） → [状态写入] `s.Depth = other.Depth`（bucket.go:760） → [状态写入] `s.BranchAlloc += other.BranchAlloc`（bucket.go:762） → [状态写入] `s.BranchInuse += other.BranchInuse`（bucket.go:763） |
| `BucketStats.Add` | `bucket.go:753` | 源码顺序（续）：[状态写入] `s.LeafAlloc += other.LeafAlloc`（bucket.go:764） → [状态写入] `s.LeafInuse += other.LeafInuse`（bucket.go:765） → [状态写入] `s.BucketN += other.BucketN`（bucket.go:767） → [状态写入] `s.InlineBucketN += other.InlineBucketN`（bucket.go:768） → [状态写入] `s.InlineBucketInuse += other.InlineBucketInuse`（bucket.go:769） |
| `Bucket.free` | `bucket.go:676` | 条件分支：Bucket.free: 条件 `b.root == 0`（bucket.go:677）；Bucket.free: 嵌套块内调用 `tx.db.freelist.free`（bucket.go:684）；Bucket.free: 嵌套块内调用 `n.free`（bucket.go:686） |
| `Bucket.free` | `bucket.go:676` | 恢复/清理：Bucket.free: 恢复/清理 分支调用 `tx.db.freelist.free`（bucket.go:684）；Bucket.free: 恢复/清理 分支调用 `n.free`（bucket.go:686） |
| `Bucket.free` | `bucket.go:676` | 源码顺序：[主干] `b.forEachPageNode`（bucket.go:682） → [状态写入] `b.root = 0`（bucket.go:689） |
| `Bucket.rebalance` | `bucket.go:633` | 循环：Bucket.rebalance: 循环 `for _, n := range b.nodes`（bucket.go:634）；Bucket.rebalance: 循环 `for _, child := range b.buckets`（bucket.go:637） |
| `Bucket.write` | `bucket.go:616` | 源码顺序：[实参求值] `n.size`（bucket.go:619） → [持久化] `n.write`（bucket.go:627） |
| `Bucket.DeleteBucket` | `bucket.go:217` | 条件分支：Bucket.DeleteBucket: 条件 `b.tx.db == nil`（bucket.go:218）；Bucket.DeleteBucket: 条件 `!b.Writable()`（bucket.go:220）；成立时调用 `b.Writable`（bucket.go:220）；Bucket.DeleteBucket: 条件 `!bytes.Equal(key, k)`（bucket.go:229）；成立时调用 `bytes.Equal`（bucket.go:229）；Bucket.DeleteBucket: 条件 `(flags & bucketLeafFlag) == 0`（bucket.go:231）；Bucket.DeleteBucket: 条件 `err != nil`（bucket.go:239）；Bucket.DeleteBucket: 条件 `err != nil`（bucket.go:245）；Bucket.DeleteBucket: 嵌套块内调用 `child.DeleteBucket`（bucket.go:239） |
| `Bucket.DeleteBucket` | `bucket.go:217` | 失败路径：Bucket.DeleteBucket: 失败返回 `return ErrTxClosed`（bucket.go:219）；Bucket.DeleteBucket: 失败返回 `return ErrTxNotWritable`（bucket.go:221）；Bucket.DeleteBucket: 失败返回 `return ErrBucketNotFound`（bucket.go:230）；Bucket.DeleteBucket: 失败返回 `return ErrIncompatibleValue`（bucket.go:232）；Bucket.DeleteBucket: 失败返回 `return fmt.Errorf("delete bucket: %s", err)`（bucket.go:240）；Bucket.DeleteBucket: 失败返回 `return err`（bucket.go:246） |
| `Bucket.DeleteBucket` | `bucket.go:217` | 源码顺序：[主干] `b.Cursor`（bucket.go:225） → [主干] `c.seek`（bucket.go:226） → [主干] `b.Bucket`（bucket.go:236） → [主干] `child.ForEach`（bucket.go:237） → [状态写入] `b.buckets delete() delete(b.buckets, string(key))`（bucket.go:250） → [状态写入] `child.nodes = nil`（bucket.go:253） → [状态写入] `child.rootNode = nil`（bucket.go:254） → [主干] `child.free`（bucket.go:255） |
| `Bucket.DeleteBucket` | `bucket.go:217` | 源码顺序（续）：[主干] `c.node`（bucket.go:258） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Bucket.Delete` | `bucket.go:317` | 条件分支：Bucket.Delete: 条件 `b.tx.db == nil`（bucket.go:318）；Bucket.Delete: 条件 `!b.Writable()`（bucket.go:320）；成立时调用 `b.Writable`（bucket.go:320）；Bucket.Delete: 条件 `(flags & bucketLeafFlag) != 0`（bucket.go:329） |
| `Bucket.Delete` | `bucket.go:317` | 失败路径：Bucket.Delete: 失败返回 `return ErrTxClosed`（bucket.go:319）；Bucket.Delete: 失败返回 `return ErrTxNotWritable`（bucket.go:321）；Bucket.Delete: 失败返回 `return ErrIncompatibleValue`（bucket.go:330） |
| `Bucket.Delete` | `bucket.go:317` | 源码顺序：[主干] `b.Cursor`（bucket.go:325） → [主干] `c.seek`（bucket.go:326） → [主干] `c.node`（bucket.go:334） |
| `Bucket.Put` | `bucket.go:285` | 条件分支：Bucket.Put: 条件 `b.tx.db == nil`（bucket.go:286）；Bucket.Put: 条件 `!b.Writable()`（bucket.go:288）；成立时调用 `b.Writable`（bucket.go:288）；Bucket.Put: 条件 `len(key) == 0`（bucket.go:290）；Bucket.Put: 条件 `len(key) > MaxKeySize`（bucket.go:292）；Bucket.Put: 条件 `int64(len(value)) > MaxValueSize`（bucket.go:294）；Bucket.Put: 条件 `bytes.Equal(key, k) && (flags&bucketLeafFlag) != 0`（bucket.go:303）；成立时调用 `bytes.Equal`（bucket.go:303） |
| `Bucket.Put` | `bucket.go:285` | 失败路径：Bucket.Put: 失败返回 `return ErrTxClosed`（bucket.go:287）；Bucket.Put: 失败返回 `return ErrTxNotWritable`（bucket.go:289）；Bucket.Put: 失败返回 `return ErrKeyRequired`（bucket.go:291）；Bucket.Put: 失败返回 `return ErrKeyTooLarge`（bucket.go:293）；Bucket.Put: 失败返回 `return ErrValueTooLarge`（bucket.go:295）；Bucket.Put: 失败返回 `return ErrIncompatibleValue`（bucket.go:304） |
| `Bucket.Put` | `bucket.go:285` | 源码顺序：[主干] `b.Cursor`（bucket.go:299） → [主干] `c.seek`（bucket.go:300） → [主干] `c.node`（bucket.go:309） |
| `Bucket.NextSequence` | `bucket.go:362` | 条件分支：Bucket.NextSequence: 条件 `b.tx.db == nil`（bucket.go:363）；Bucket.NextSequence: 条件 `!b.Writable()`（bucket.go:365）；成立时调用 `b.Writable`（bucket.go:365）；Bucket.NextSequence: 条件 `b.rootNode == nil`（bucket.go:371）；成立时调用 `b.node`（bucket.go:372） |
| `Bucket.NextSequence` | `bucket.go:362` | 失败路径：Bucket.NextSequence: 失败返回 `return 0, ErrTxClosed`（bucket.go:364）；Bucket.NextSequence: 失败返回 `return 0, ErrTxNotWritable`（bucket.go:366） |
| `Bucket.NextSequence` | `bucket.go:362` | 源码顺序：[状态写入] `b.bucket.sequence ++`（bucket.go:376） |
| `Bucket.openBucket` | `bucket.go:130` | 条件分支：Bucket.openBucket: 条件 `unaligned`（bucket.go:137）；成立时调用 `cloneBytes`（bucket.go:138）；Bucket.openBucket: 条件 `b.tx.writable && !unaligned`（bucket.go:143）；Bucket.openBucket: 条件 `else`（bucket.go:146）；Bucket.openBucket: 条件 `child.root == 0`（bucket.go:151） |
| `Bucket.openBucket` | `bucket.go:130` | 源码顺序：[状态写入] `child.bucket = &bucket{}`（bucket.go:144） → [状态写入] `child.page = (*page)(unsafe.Pointer(&value[bucketHeaderSize]))`（bucket.go:152） |
| `Bucket.Get` | `bucket.go:266` | 条件分支：Bucket.Get: 条件 `(flags & bucketLeafFlag) != 0`（bucket.go:270）；Bucket.Get: 条件 `!bytes.Equal(key, k)`（bucket.go:275）；成立时调用 `bytes.Equal`（bucket.go:275） |
| `Bucket.Get` | `bucket.go:266` | 源码顺序：[主干] `b.Cursor`（bucket.go:267） |
| `Bucket.Cursor` | `bucket.go:89` | 源码顺序：[状态写入] `b.tx.stats.CursorCount ++`（bucket.go:91） |
| `Bucket.forEachPageNode` | `bucket.go:493` | 条件分支：Bucket.forEachPageNode: 条件 `b.page != nil`（bucket.go:495）；成立时调用 `fn`（bucket.go:496） |
| `Bucket.forEachPageNode` | `bucket.go:493` | 源码顺序：[主干] `b._forEachPageNode`（bucket.go:499） |
| `Bucket.Bucket` | `bucket.go:103` | 条件分支：Bucket.Bucket: 条件 `b.buckets != nil`（bucket.go:104）；Bucket.Bucket: 条件 `!bytes.Equal(name, k) \|\| (flags&bucketLeafFlag) == 0`（bucket.go:115）；成立时调用 `bytes.Equal`（bucket.go:115）；Bucket.Bucket: 条件 `b.buckets != nil`（bucket.go:121） |
| `Bucket.Bucket` | `bucket.go:103` | 源码顺序：[主干] `b.Cursor`（bucket.go:111） → [主干] `c.seek`（bucket.go:112） → [主干] `b.openBucket`（bucket.go:120） → [状态写入] `b.buckets[string(name)] = child`（bucket.go:122） |
| `Bucket.node` | `bucket.go:643` | 条件分支：Bucket.node: 条件 `n != nil`（bucket.go:647）；Bucket.node: 条件 `parent == nil`（bucket.go:653）；Bucket.node: 条件 `else`（bucket.go:655）；Bucket.node: 条件 `p == nil`（bucket.go:661）；成立时调用 `b.tx.page`（bucket.go:662） |
| `Bucket.node` | `bucket.go:643` | 失败路径：Bucket.node: 断言 `_assert(b.nodes != nil, "nodes map expected")`（bucket.go:644） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Bucket.node` | `bucket.go:643` | 源码顺序：[状态写入] `b.rootNode = n`（bucket.go:654） → [状态写入] `parent.children = append(parent.children, n)`（bucket.go:656） → [主干] `n.read`（bucket.go:666） → [状态写入] `b.nodes[pgid] = n`（bucket.go:667） → [状态写入] `b.tx.stats.NodeCount ++`（bucket.go:670） |
| `Bucket._forEachPageNode` | `bucket.go:502` | 条件分支：Bucket._forEachPageNode: 条件 `p != nil`（bucket.go:509）；成立时调用 `p.branchPageElement`（bucket.go:512）、`b._forEachPageNode`（bucket.go:513）；Bucket._forEachPageNode: 条件 `else`（bucket.go:516）；成立时调用 `b._forEachPageNode`（bucket.go:519） |
| `Bucket._forEachPageNode` | `bucket.go:502` | 循环：Bucket._forEachPageNode: 循环 `for i := 0; i < int(p.count); i++ {`（bucket.go:511）；Bucket._forEachPageNode: 循环 `for _, inode := range n.inodes {`（bucket.go:518） |
| `Bucket._forEachPageNode` | `bucket.go:502` | 源码顺序：[主干] `b.pageNode`（bucket.go:503） |
| `Bucket.pageNode` | `bucket.go:705` | 条件分支：Bucket.pageNode: 条件 `b.root == 0`（bucket.go:708）；成立时调用 `fmt.Sprintf`（bucket.go:710）；Bucket.pageNode: 条件 `id != 0`（bucket.go:709）；Bucket.pageNode: 条件 `b.nodes != nil`（bucket.go:719） |
| `Bucket.pageNode` | `bucket.go:705` | 失败路径：Bucket.pageNode: 失败返回 `panic(fmt.Sprintf("inline bucket non-zero page access(2): %d != 0", id))`（bucket.go:710） |
| `Bucket.pageNode` | `bucket.go:705` | 源码顺序：[主干] `b.tx.page`（bucket.go:726） |

### 2.5.3 源码摘录

**`bucket.go:36-50`**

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

## 2.6 模块版图

第2章覆盖 1 个包（bolt）中的 3 个核心单元、656 行实现；所在包规模是 `bolt`（4,541 行）。

核心单元集中在 `Bucket`、`BucketStats`、`bucket`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；第2章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 2.7 核心类型

下表按规模列出 `bolt` 的前 3 个类型（第2章）。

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

## 2.8 关键 API 与源码坐标

<!-- generated:api -->

本章范围内共 17 个公开入口，分布在 2 个类型或函数中（全章 6 个单元，其中 4 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §2.8.3。

- `Bucket.Bucket()` — `bucket.go:103`
- `Bucket.CreateBucket()` — `bucket.go:161`
- `Bucket.CreateBucketIfNotExists()` — `bucket.go:205`
- `Bucket.Cursor()` — `bucket.go:89`
- `Bucket.Delete()` — `bucket.go:317`
- `Bucket.DeleteBucket()` — `bucket.go:217`
<!-- /generated -->

### 2.8.1 公开单元分类

<!-- generated:type-list -->

下表按核心单元种类分开计数（类型 / 函数 / 常量）；公开入口数列与 §2.8.3 的入口清单一致。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 3 | 0 | 3 | 17 |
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

本章公开的实质单元共 2 个，逐项列出名称与源码坐标。

```text
<!-- 围栏 ch-2:Bucket-fcac93ef -->
`Bucket`（`bolt`，type） — `bucket.go:36`
`BucketStats`（`bolt`，type） — `bucket.go:730`
```
<!-- /generated -->

### 2.8.4 失败路径

<!-- generated:failure -->

本章源码切片来自 `bolt` 1 个包共 5 条失败入口（panic 4 条、assert 1 条）。可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `panic` | panic | misplaced bucket header: %x -> %x | `bucket.go:556` |
| `panic` | panic | unexpected bucket header flag: %x | `bucket.go:559` |
| `panic` | panic | pgid (%d) above high water mark (%d) | `bucket.go:577` |
| `assert` | assert | nodes map expected | `bucket.go:644` |
| `panic` | panic | inline bucket non-zero page access(2): %d != 0 | `bucket.go:710` |
<!-- /generated -->

### 2.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 41 条可解析路径；按入口→落点去重并剔除异常工厂与纯工具类终点后为 37 条，实际列出 20 条。
按跳数降序下表最多列出 20 行，其余 17 条不在表内。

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
| `node`（第5章） · `bucket.go:643` | `DB.page` · `db.go:792` | 2 | `db.go:792` | `Tx.page`（`bucket.go:662`） |
| `node`（第5章） · `bucket.go:643` | `page.leafPageElement` · `page.go:58` | 2 | `page.go:58` | `node.read`（`bucket.go:666`） |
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


1. 先读 `bolt` 的包入口说明与 `Bucket`，建立第2章的职责边界。
2. 再读 `Bucket` 的 16 个公开入口。确认它对标准库/外部包 `unsafe` 的调用与失败返回边界。
3. 最后按 §2.8 的坐标表补读 `bolt` 的其余实现，关注容量与失败路径。

第2章跨章衔接详见第3章《bolt｜Tx、TxStats：基础支撑》。

## 2.10 依赖方向

第2章覆盖包的包级依赖与第1章所列相同，详见第1章。

## 2.11 常见误区

- **误区**（第2章）：误把第2章记录的 5 个失败入口当成 `bolt` 的全部失败面。
**为什么**：`bucket.go:556` 的 panic 触发条件是「misplaced bucket header: %x -> %x」；其余入口是否失败要沿 §2.8 的调用表核对。

- **误区**（第2章）：误把第2章 4 条注释/断言型不变量当成 `bolt` 的全部约束。
**为什么**：清单只收录源码中可直接定位的线索。例如 `bucket.go:48` 的「This is non-persisted across transactions so it must be set in every Tx」；
`Bucket` 的参数前置条件不会全部出现在表里。

## 2.12 术语对照

第2章出现的专业术语与书末术语表的对应关系：

- **bolt**（第2章）：第 1、2、3、4、5 章主责源码包。包含 23 个生产文件、4,541 行实现，清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Bucket**（第2章）：第2章涉及的类型 `Bucket`。定义于 `bucket.go:36`，源码跨度 593 行（[术语表](back/glossary.md)）。
- **bucket**（第2章）：第2章涉及的类型 `bucket`。定义于 `bucket.go:56`，源码跨度 4 行（[术语表](back/glossary.md)）。
- **BucketStats**（第2章）：第2章涉及的类型 `BucketStats`。定义于 `bucket.go:730`，源码跨度 40 行。公开入口 1 个（如 `Add`）（[术语表](back/glossary.md)）。
- **DefaultFillPercent**（第2章）：第2章涉及的常量 `DefaultFillPercent`。定义于 `bucket.go:33`，源码跨度 1 行（[术语表](back/glossary.md)）。
- **ErrBucketExists**（第2章）：第2章涉及的常量 `ErrBucketExists`。定义于 `errors.go:53`，源码跨度 1 行（[术语表](back/glossary.md)）。
- **ErrBucketNameRequired**（第2章）：第2章涉及的常量 `ErrBucketNameRequired`。定义于 `errors.go:56`，源码跨度 1 行（[术语表](back/glossary.md)）。
- **ErrBucketNotFound**（第2章）：第2章涉及的常量 `ErrBucketNotFound`。定义于 `errors.go:50`，源码跨度 1 行（[术语表](back/glossary.md)）。

## 2.13 回顾与导航

### 2.13.1 本章小结

本章覆盖 1 个包中的 3 个核心单元（2 个文件、656 行），主干为 `bolt`；核心单元包括 `Bucket`（type，16 个公开入口）、`BucketStats`（type，1 个公开入口）、
`bucket`（包内 type，无公开入口）；主路径围绕机制 `Stats`（`bucket.go:398`） 展开。
规模上，所属包 `bolt` 共 23 个生产文件、4,541 行，与 `Bucket`（16 个公开入口） 构成本章主干范围；记录项目内依赖 0 个、标准库/第三方导入 16 个。
- 关键入口与源码坐标见 §2.8；本章记录不变量 4 条、失败入口 5 条。
- 单元规模与源码注释职责在 §2.7 表格列出。

### 2.13.2 延伸思考

**1. 🟢★ 在 `bolt` 的失败入口 `bucket.go:556`（panic：misplaced bucket header: %x -> %x）上：说明触发条件与调用方如何得到失败结果。**

> 提示：失败路径表在 §2.8；对照 `bucket.go:556` 所在方法的分支。确认失败前哪些状态已经改变。
> 回顾：§2.8 的失败路径表

**2. 🟢★★ 围绕 `bucket.go:48` 记录的注释「This is non-persisted across transactions so it must be set in every Tx」：`Bucket` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §2.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§2.8 的不变量表

**3. 🔵★★★ 沿 `free`（`bucket.go:676`）到 `DB.page`（`db.go:792`）的 5 跳调用：标出每一跳改变了哪个状态。**

> 提示：调用路径表在 §2.8；从 ``bucket.go:676`` 出发逐步核对调用点与落点坐标。
> 回顾：§2.8 的调用路径表

**4. 🟠★★★★ `bucket` 有 4 行、0 个公开入口（bucket.go:56）：结合声明行与类型表说明：它是包内类型/标识符声明，为何只被字段与参数引用、不作为对外 API 入口？**

> 提示：在 §2.7 找到 `bucket` 的声明行与职责列，再对照 §2.8 的入口表。确认它作为包内类型/标识符的边界。
> 回顾：§2.7 的 `bucket` 行

### 2.13.3 阅读检查清单

第2章给出 5 条自查项，逐条确认后再进入下一章。

1. 围绕 `Bucket` 核对 §2.8 的坐标：清单记录失败入口 5 个（如 `bucket.go:556`）与不变量 4 条（如 `bucket.go:48`）。能否各举一例，并分别指出它们在源码中的位置？

2. 在 `bolt` 的 23 个生产文件中定位 `Bucket`（593 行）的声明处，并说明它和所在文件 `bucket.go`（777 行）其余实现的分工。

3. 对照 `BucketStats`、`bucket`、`DefaultFillPercent`：结合 §2.7 的类型表说明 `Bucket` 的公开入口与这些单元之间的职责边界。

4. `bucket` 有 4 行、0 个公开入口；结合 §2.7 的声明行与类型表说明它作为包内类型/标识符的角色，并说明第2章调用路径表未收录它的原因。

5. 沿 `free`（`bucket.go:676`）到 `DB.page`（`db.go:792`）的 5 跳调用：指出哪一跳最容易越过 §2.8 的入口边界？

### 2.13.4 跨章索引

<!-- generated:cross-index -->

第2章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 2.13.5 延展阅读

- 第2章延伸阅读：详见第3章《bolt｜Tx、TxStats：基础支撑》。
