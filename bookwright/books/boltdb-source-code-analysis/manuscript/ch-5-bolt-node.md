# 第5章 bolt｜node、page：基础支撑

> **本章导读**：第5章围绕《bolt｜node、page：基础支撑》的机制与边界展开。覆盖 1 个包中的 8 个核心单元（2 个文件、601 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第5章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第5章 `bolt` 中本章 8 个单元的职责边界（2 个文件、601 行实现）
> - 说清第5章 `node` 的入口与它在 `bolt` 里的位置
> - 说清第5章 `pgids` 的入口与它在 `bolt` 里的位置

先从 `bolt` 的 `pgids` 入口看起：

```go
// page.go:139-139
func (s pgids) Len() int           { return len(s) }
```

## 5.1 机制总览

第5章先按机制解释 1 个包（bolt）的职责与数据、控制流，再给出不变量、风险与设计取舍；包表、类型表与入口坐标作为支撑附录列在后面。

第5章《bolt｜node、page：基础支撑》围绕 1 个包中的 8 个核心单元（2 个文件、601 行）展开。承载状态的核心类型包括 `node`（`node.go:11`，495 行、0 个公开入口），
是 495 行的包内类型声明（0 个公开方法）；node 作为字段与参数引用的内部类型，不构成对外 API 入口；共 9 个字段，如 `bucket`: *Bucket、`isLeaf`: bool、`unbalanced`: bool、
`spilled`: bool、`key`: []byte、`pgid`: pgid；`pgids`（`page.go:137`，16 行、3 个公开入口）；`nodes`（`node.go:588`，4 行、3 个公开入口）。


数据与控制流沿机制档案展开：机制 `rebalance`（`node.go:409`）聚合 45 条可解析路径与 14 个同簇入口。可证主干共 1 步，从 `n.parent.rebalance` 起依次推进。
末步 `n.parent.rebalance`（node.go:507） 为收束调用，位于所有写入之后。源码注释给出的阶段理由是：
`rebalance`（`node.go:506`）「Either this node or the target node was deleted from the parent so rebalance it.」。

条件阶段（仅条件成立时执行）不计入主干：`n.size`（`node.go:420` 条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`）、
`n.minKeys`（`node.go:420` 条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`）、
`n.bucket.node`（`node.go:429` 条件 `n.parent == nil`）、`child.free`（`node.go:444` 条件 `n.parent == nil`）、
`n.numChildren`（`node.go:451` 条件 `n.numChildren() == 0`）、`n.parent.del`（`node.go:452` 条件 `n.numChildren() == 0`）、
`n.parent.removeChild`（`node.go:453` 条件 `n.numChildren() == 0`）、`n.free`（`node.go:455` 条件 `n.numChildren() == 0`）、
`n.parent.rebalance`（`node.go:456` 条件 `n.numChildren() == 0`）、`n.nextSibling`（`node.go:466` 条件 `useNextSibling`）、
`n.prevSibling`（`node.go:468` 条件 `else`）、`child.parent.removeChild`（`node.go:476` 条件 `useNextSibling`）、
`n.parent.del`（`node.go:484` 条件 `useNextSibling`）、`n.parent.removeChild`（`node.go:485` 条件 `useNextSibling`）、
`target.free`（`node.go:487` 条件 `useNextSibling`）、`child.parent.removeChild`（`node.go:492` 条件 `else`）、
`n.parent.del`（`node.go:500` 条件 `else`）、`n.parent.removeChild`（`node.go:501` 条件 `else`）、
`n.free`（`node.go:503` 条件 `else`）。

期间写入 `n.unbalanced` 等 9 处状态（node.go:413）。
条件/失败分支由 `n.size`（`node.go:420`，条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`）、
`n.minKeys`（`node.go:420`，条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`） 等承接，不并入主干序列。
失败分支 `node.go:460`在返回前调用 `n.parent.numChildren`。同簇入口还包括 `write`、`nextSibling`、`read` 等。
机制 `merge`（`page.go:144`）聚合 1 条可解析路径与 1 个同簇入口。解析路径样本为 `merge`（`page.go:144`）；

→ `mergepgids`（`page.go:159`）。


风险侧不变量示例见 `node.go:358`：「The first node will always be n.」；失败入口示例 `node.go:118`：「pgid (%d) above high water mark (%d)」；
本章共记录不变量 1 条、失败入口 16 条。

以下三张图共同说明第5章的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。

<!-- generated:architecture-map -->

如图 5-1 所示，本章 1 个源码包按职责分层。箭头标注包依赖方向，先据此建立第5章的系统地图。

**图 5-1: 标注模块分层与依赖方向**

```text
<!-- 围栏 ch-5:5-1 -->
模块分层与依赖方向：
基础层（1）
┌───────────────────────────────────┐
│ bolt                              │
│ 23 文件 · 4,541 行（本章 601 行） │
└───────────────────────────────────┘
入向依赖（1）
┌───────────────────────────┐
│ cmd/bolt                  │
│ 项目内调用方，依赖 `bolt` │
└───────────────────────────┘

内部单元分组（按源码文件）：
  node.go：2 个单元 · 499 行 · 公开入口 3 个
┌────────────────────────────┐  ┌──────────────────────────┐
│ node                       │  │ nodes                    │
│ 类型 · 495 行 · 0 公开入口 │  │ 类型 · 4 行 · 3 公开入口 │
└────────────────────────────┘  └──────────────────────────┘
  page.go：6 个单元 · 94 行 · 公开入口 6 个
┌───────────────────────────┐  ┌──────────────────────────┐  ┌───────────────────────────┐
│ pgids                     │  │ pages                    │  │ page                      │
│ 类型 · 16 行 · 3 公开入口 │  │ 类型 · 4 行 · 3 公开入口 │  │ 类型 · 45 行 · 0 公开入口 │
└───────────────────────────┘  └──────────────────────────┘  └───────────────────────────┘
┌───────────────────────────┐  ┌──────────────────────────┐  ┌──────────────────────────┐
│ leafPageElement           │  │ branchPageElement        │  │ PageInfo                 │
│ 类型 · 14 行 · 0 公开入口 │  │ 类型 · 9 行 · 0 公开入口 │  │ 类型 · 6 行 · 0 公开入口 │
└───────────────────────────┘  └──────────────────────────┘  └──────────────────────────┘

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：分组框为职责层；箭头为项目内包依赖（数字为引用次数，未记录次数时标“入向”）
<!-- 示意：模块分层与依赖方向（由源码清单生成，示意画法，不渲染单一源码声明） -->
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
字段引用类型：Bucket（node.go:12）

类型协作（箭头为可证调用点）：
  node ──字段调用──▶ Bucket（node.go:77）
  node ──调用──▶ page（node.go:169）
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 5-3 所示，1 条关键调用路径按起止顺序列出。箭头区分可证主干与条件分支，坐标可回查第5章源码。

**图 5-3: 梳理 rebalance 主路径与条件分支**

```text
<!-- 围栏 ch-5:5-3 -->
rebalance 主路径与条件分支：
入口：rebalance（node.go:409）
  │ 实参求值
  ▼ [实参求值] n.parent.numChildren（node.go:460）
  │ 实参求值
  ▼ [实参求值] n.parent.childIndex（node.go:464）
  │ 顺序调用
  ▼ [第 1 步] n.parent.rebalance（node.go:507）

条件/失败分支（不进入主干）：共 8 处
  ├─ [仅条件路径进入（无调用）：!n.unbalanced] !n.unbalanced（node.go:410）
  ├─ [仅条件或失败路径进入：n.size() > threshold && len(n.inodes) > n.minKeys()；调用 `n.size`、
`n.minKeys`] n.size（node.go:420）
  ├─ [仅条件或失败路径进入：n.parent == nil；调用 `n.bucket.node`、`child.free`] n.bucket.node（
node.go:429）
  ├─ [仅条件或失败路径进入：n.numChildren() == 0；调用 `n.numChildren`、`n.parent.del`、
`n.parent.removeChild`、`n.free`、`n.parent.rebalance`] n.numChildren（node.go:451）
  ├─ [仅条件或失败路径进入：useNextSibling] n.nextSibling（node.go:465）
  ├─ [仅条件或失败路径进入：else] n.prevSibling（node.go:467）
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

数据模型以 `node` 为主干（`node.go:11`，495 行、0 个公开入口）。`pgids` 为下一级支撑（`page.go:137`，16 行、3 个公开入口）。

`node`（`node.go:11`）的字段模型：`bucket`: *Bucket（`node.go:12`）、`isLeaf`: bool（`node.go:13`）、`unbalanced`: bool（`node.go:14`）、
`spilled`: bool（`node.go:15`）、`key`: []byte（`node.go:16`）、`pgid`: pgid（`node.go:17`）；共 9 项，其余见数据模型表。

`page`（`page.go:30`）的字段模型：`id`: pgid（`page.go:31`）、`flags`: uint16（`page.go:32`）、`count`: uint16（`page.go:33`）、
`overflow`: uint32（`page.go:34`）、`ptr`: uintptr（`page.go:35`）。

`leafPageElement`（`page.go:110`）的字段模型：`flags`: uint32（`page.go:111`）、`pos`: uint32（`page.go:112`）、
`ksize`: uint32（`page.go:113`）、`vsize`: uint32（`page.go:114`）。

关键流程从 `rebalance`（`node.go:409`）经 2 跳到 `freelist.free`（`freelist.go:111`）。路径明细见 §5.3.2。

约束示例见 `node.go:358`：「The first node will always be n」；失败示例见 `node.go:75`：「invalid childAt(%d) on a leaf node」；
第5章共记录不变量 1 条、失败入口 16 条。
<!-- /longform:architecture -->

### 5.2.2 核心类型与证据坐标

- `node`（`bolt`）。495 行、0 个公开入口，坐标 `node.go:11`；包内类型/标识符声明，无公开入口。
- `pgids`（`bolt`）。16 行、3 个公开入口，坐标 `page.go:137`。
- `nodes`（`bolt`）。4 行、3 个公开入口，坐标 `node.go:588`。
- `pages`（`bolt`）。4 行、3 个公开入口，坐标 `page.go:90`。
- `page`（`bolt`）。45 行、0 个公开入口，坐标 `page.go:30`；包内类型/标识符声明，无公开入口。
- `leafPageElement`（`bolt`）。14 行、0 个公开入口，坐标 `page.go:110`；包内类型/标识符声明，无公开入口。

### 5.2.3 关键协作路径

- `nextSibling`（`node.go:92`）→ `_assert`（`db.go:1025`），3 跳。
- `prevSibling`（`node.go:104`）→ `_assert`（`db.go:1025`），3 跳。
- `childAt`（`node.go:73`）→ `_assert`（`db.go:1025`），2 跳。
- 清单共记录 46 条可解析路径；其余路径的入口与落点见 §5.8.5，该节在表前说明列出条数与未列条数。

<!-- generated:design-risks -->

### 5.2.4 设计约束与风险要点

- **依赖角色**：第5章`bolt`（基础层，被项目内包依赖 1 处）。
- **不变量**：第5章共 1 条，位于 `node.go:358`。设计约束以这些条目为前提。
- **失败入口**：第5章共 16 条，位于 `node.go:75`、`node.go:118`、`node.go:120`。写路径的取舍围绕这些入口展开。
<!-- /generated -->

### 5.2.5 源码摘录

以下摘录对应 `node.go:590-590`。用于核对实现与注释摘要是否一致：

```go
// node.go:590-590
func (s nodes) Len() int           { return len(s) }
```

该摘录来自 `nodes` 的主入口附近，阅读时先对照上文的职责判断，再沿调用路径核对参数与返回值。

## 5.3 关键流程与协作机制


### 5.3.1 机制综述

<!-- longform:flows -->机制 `rebalance`（`node.go:409`）再检查 `!n.unbalanced`、`n.size() > threshold && len(n.inodes) > n.minKeys()`（`node.go:410`、`node.go:420`）。不满足即返回，把校验放在主干之前。它随后可证主干共 1 步，从 `n.parent.rebalance` 起依次推进。末步 `n.parent.rebalance`（node.go:507） 为收束调用，位于所有写入之后。期间写入 `n.unbalanced` 等 9 处状态（node.go:413）。

条件/失败分支由 `n.size`（`node.go:420`，条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`）、
`n.minKeys`（`node.go:420`，条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`） 等承接，不并入主干序列。
失败分支 `node.go:460`在返回前调用 `n.parent.numChildren`。

机制 `merge`（`page.go:144`）再检查 `len(a) == 0`、`len(b) == 0`（`page.go:146`、`page.go:149`）。不满足即返回，把校验放在主干之前。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §5.3.2；清单共记录 46 条可解析路径，入口与落点见 §5.8.5。调用方从这些入口进入 `node` 所在实现单元。

不变量共 1 条（注释 1 条），示例 `node.go:358`：「The first node will always be n」。失败入口共 16 条（断言 9 条、panic 7 条）。示例 `node.go:75`：
「invalid childAt(%d) on a leaf node」。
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

- **调用路径**：第5章共 46 条，示例 `nextSibling` → `_assert`（3 跳，`node.go:92` → `db.go:1025`）。
- **依赖协作**：第5章共 16 条（项目内 0 条、外部 16 条）。
- **不变量**：第5章共记录 1 条，坐标 `node.go:358`。
- **失败入口**：第5章共记录 16 条，坐标 `node.go:75`、`node.go:118`、`node.go:120`。
<!-- /generated -->

### 5.3.3 源码摘录

**`page.go:92-92`**

```go
// page.go:92-92
func (s pages) Len() int           { return len(s) }
```

### 5.3.4 机制源码摘录

**`rebalance（node.go:409-508）`**

```go
// node.go:409-508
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
	if n.parent == nil {
		// If root node is a branch and only has one node then collapse it.
		if !n.isLeaf && len(n.inodes) == 1 {
			// Move root's child up.
			child := n.bucket.node(n.inodes[0].pgid, n)
			n.isLeaf = child.isLeaf
			n.inodes = child.inodes[:]
			n.children = child.children

			// Reparent all child nodes being moved.
			for _, inode := range n.inodes {
				if child, ok := n.bucket.nodes[inode.pgid]; ok {
					child.parent = n
				}
			}

			// Remove old child.
			child.parent = nil
			delete(n.bucket.nodes, child.pgid)
			child.free()
		}

		return
	}

	// If node has no keys then just remove it.
	if n.numChildren() == 0 {
		n.parent.del(n.key)
		n.parent.removeChild(n)
		delete(n.bucket.nodes, n.pgid)
		n.free()
		n.parent.rebalance()
		return
	}

	_assert(n.parent.numChildren() > 1, "parent must have at least 2 children")

	// Destination node is right sibling if idx == 0, otherwise left sibling.
	var target *node
	var useNextSibling = (n.parent.childIndex(n) == 0)
	if useNextSibling {
		target = n.nextSibling()
	} else {
		target = n.prevSibling()
	}

	// If both this node and the target node are too small then merge them.
	if useNextSibling {
		// Reparent all child nodes being moved.
		for _, inode := range target.inodes {
			if child, ok := n.bucket.nodes[inode.pgid]; ok {
				child.parent.removeChild(child)
				child.parent = n
				child.parent.children = append(child.parent.children, child)
			}
		}

		// Copy over inodes from target and remove target.
		n.inodes = append(n.inodes, target.inodes...)
		n.parent.del(target.key)
		n.parent.removeChild(target)
		delete(n.bucket.nodes, target.pgid)
		target.free()
	} else {
		// Reparent all child nodes being moved.
		for _, inode := range n.inodes {
			if child, ok := n.bucket.nodes[inode.pgid]; ok {
				child.parent.removeChild(child)
				child.parent = target
				child.parent.children = append(child.parent.children, child)
			}
		}

		// Copy over inodes to target and remove node.
		target.inodes = append(target.inodes, n.inodes...)
		n.parent.del(n.key)
		n.parent.removeChild(n)
		delete(n.bucket.nodes, n.pgid)
		n.free()
	}

	// Either this node or the target node was deleted from the parent so rebalance it.
	n.parent.rebalance()
}
```

## 5.4 经典设计与权衡

第5章围绕 6 个核心单元与 16 条依赖关系。

### 5.4.1 设计取舍综述

<!-- longform:tradeoffs -->
本章的经典设计取舍围绕 `node`、`pgids`、`nodes` 展开。依据来自源码注释与失败分支。


机制 `rebalance`（`node.go:409`）按源码顺序的可证主干依次调用：`n.parent.rebalance`（共 1 个阶段）。条件调用（仅条件成立时执行）`n.size`、`n.minKeys`、
`n.bucket.node`、`child.free`、`n.numChildren`、`n.parent.del`、`n.parent.removeChild`、`n.free`、`n.parent.rebalance`、
`n.nextSibling`、`n.prevSibling`、`child.parent.removeChild`、`n.parent.del`、`n.parent.removeChild`、`target.free`、
`child.parent.removeChild`、`n.parent.del`、`n.parent.removeChild`、`n.free` 不计入这 1 个阶段。

`rebalance`把条件 `!n.unbalanced`（node.go:410）作为进入主干前的边界检查。进入写路径后，1 处失败返回都先调用 `n.parent.numChildren`（如 `node.go:460`）再返回错误。

失败入口的 6 条断言围绕字段 `key`：`node.go:140`「put: zero-length inode key」、`node.go:178`「read: zero-length inode key」、
`node.go:184`「read: zero-length node key」。在调用入口处直接以断言拒绝。失败入口的 1 条断言围绕字段 `parent`：
`node.go:460`「parent must have at least 2 children」。在调用入口处直接以断言拒绝。失败入口的 1 条断言围绕字段 `children`：
`node.go:460`「parent must have at least 2 children」。在调用入口处直接以断言拒绝。

受管标记：字段 `bucket`（`node.go:12`） 在入口断言中被检查。`node.put` 的断言据此直接拒绝该调用；


- **取舍结论**（`node.go:49`）：结论：sizeLessThan returns true if the node is less than a given size；理由：
  This is an optimization to avoid calculating a large node when we only need to know if it fits inside a certain page size。
  

- **约束注释**（`node.go:274`）：源码注释写明「Ignore the split if the page doesn't have at least enough nodes for two pages or if the nodes can fit in a single page.」；该注释紧邻条件 `len(n.inodes) <= (minKeysPerPage*2) || n.sizeLessThan(pageSize)`（`node.go:276`） 与调用 `n.sizeLessThan`（`node.go:276`）：条件成立时才执行该调用。

- **约束注释**（`node.go:355`）：源码注释写明「We no longer need the child list because it's only used for spill tracking.」。

- **约束注释**（`node.go:418`）：源码注释写明「Ignore if node is above threshold (25%) and has enough keys.」；该注释紧邻条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`（`node.go:420`） 与调用 `n.size`（`node.go:420`）：条件成立时才执行该调用。

第5章共记录不变量 1 条、失败入口 16 条。约束与失败边界的坐标见相应事实表。
<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 5.4.2 核心设计证据

- `node`（`bolt`，type）。调用关联 1 条，495 行、0 个公开入口，坐标 `node.go:11`。
- `pgids`（`bolt`，type）。调用关联 0 条，16 行、3 个公开入口，坐标 `page.go:137`。
- `nodes`（`bolt`，type）。调用关联 0 条，4 行、3 个公开入口，坐标 `node.go:588`。
- `pages`（`bolt`，type）。调用关联 0 条，4 行、3 个公开入口，坐标 `page.go:90`。
- `page`（`bolt`，type）。调用关联 1 条，45 行、0 个公开入口，坐标 `page.go:30`。
- `leafPageElement`（`bolt`，type）。调用关联 0 条，14 行、0 个公开入口，坐标 `page.go:110`。

### 5.4.3 权衡与约束要点

- **核心单元**：`node`（`node.go:11`，调用关联 1 条）。
- **依赖方向**：第5章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）。
- **不变量约束**：第5章共 1 条，写在 `node.go:358`。设计取舍以这些边界为前提。
- **失败处理**：第5章共 16 条，位于 `node.go:75`、`node.go:118`、`node.go:120`。写路径的取舍围绕这些失败边界展开。
<!-- /generated -->

### 5.4.4 源码摘录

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

## 5.5 深读要点

- 入口坐标见 §5.8。
- 第5章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `node` 有 0 个公开入口、调用关联 1 条。

### 5.5.1 源码精读

`node` 是类型，声明于 `node.go:11`。源码跨度 495 行，公开入口 0 个。node 是 495 行的包内类型/标识符声明（0 个公开方法）。

`pgids` 是类型，声明于 `page.go:137`。源码跨度 16 行，公开入口 3 个。源码记录的代表入口包括 `Len`、`Less`、`Swap`。`pgids` 未附职责注释；以上声明位置、公开入口与调用关联均来自源码清单。

`nodes` 是类型，声明于 `node.go:588`。源码跨度 4 行，公开入口 3 个。`nodes` 未附职责注释；

`pages` 是类型，声明于 `page.go:90`。源码跨度 4 行，公开入口 3 个。`pages` 未附职责注释；

`page` 是类型，声明于 `page.go:30`。源码跨度 45 行，公开入口 0 个。page 是 45 行的包内类型/标识符声明（0 个公开方法）。

`leafPageElement` 是类型，声明于 `page.go:110`。源码跨度 14 行，公开入口 0 个。leafPageElement 是 14 行的包内类型/标识符声明（0 个公开方法）。

### 5.5.2 核心机制事实

`leafPageElement.key`（`page.go:118`）的输入侧无参数；读取字段 `n.pos`、`n.ksize`。`leafPageElement.key`（`page.go:118`）无主干调用。
`leafPageElement.key` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。

`node.rebalance`（`node.go:409`）的输入侧无参数；读取字段 `n.bucket.tx.db.pageSize`、`n.parent`、`child.isLeaf`、
`child.inodes`（共 11 个，节选前 4 个）。主干上实参求值 `n.parent.numChildren`（不计入步序）（见 `node.go:460`）；
实参求值 `n.parent.childIndex`（不计入步序）（见 `node.go:464`）；步骤 1 调用 `n.parent.rebalance`。
状态变化写入 `n.unbalanced` = false（`node.go:413`）；再写 `n.bucket.tx.stats.Rebalance` ++；再写 `n.isLeaf` = child.isLeaf；
节选 3/9 项写入，完整见下表。

条件 `!n.unbalanced`（见 `node.go:410`）；条件 `n.size() > threshold && len(n.inodes) > n.minKeys()` 成立时调用 `n.size`；
节选 2/8 个分支条件，完整见下表。`node.rebalance` 落点为 `node.pageElementSize`；另及 `_assert`；另及 `freelist.free`。路径 1：
`node.size` → `node.pageElementSize`；路径 2：`Bucket.node` → `_assert`；路径 3：`node.free` → `freelist.free`；路径 4：
`node.nextSibling` → `node.childIndex`；`node.rebalance` 的可解析路径有 18 条经过该入口或落点。

`node.rebalance` 代价与边界：主干 1 步、分支 8 个、9 写入、3 循环。

`nodes.Len`（`node.go:590`）的输入侧无参数。`nodes.Len`（`node.go:590`）无主干调用。`nodes.Len` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。

`page.branchPageElement` 输入侧接收参数 `index`（起于 `page.go:72`）；读取字段 `p.ptr`。`page.branchPageElement`（`page.go:72`）无主干调用。
`page.branchPageElement` 代价与边界：主干 0 步、分支 0 个、0 写入、无循环。

`pgids.merge` 输入侧接收参数 `b`（起于 `page.go:144`）。`pgids.merge`（`page.go:144`）无主干调用。条件 `len(a) == 0`（见 `page.go:146`）。
`pgids.merge` 落点为 `mergepgids`。解析路径：`pgids.merge` → `mergepgids`；`pgids.merge` 的可解析路径有 1 条经过该入口或落点。`pgids.merge` 代价与边界：
主干 0 步、分支 2 个、0 写入、无循环。

`node.free`（`node.go:554`）的输入侧无参数；读取字段 `n.bucket.tx.meta.txid`。状态变化写入 `n.pgid` = 0（`node.go:557`）。
条件 `n.pgid != 0`（见 `node.go:555`）；该条件下调用 `n.bucket.tx.db.freelist.free`；该条件下调用 `n.bucket.tx.page`。`node.free` 代价与边界：
主干 0 步、分支 1 个、1 写入、无循环。

`node.write` 输入侧接收参数 `p`（起于 `node.go:191`）；读取字段 `n.isLeaf`、`n.inodes`、`p.id`、`p.ptr`（共 8 个，节选前 4 个）。
主干上步骤 1 调用 `n.pageElementSize`（见 `node.go:210`）。状态变化写入 `p.flags` |= leafPageFlag（`node.go:194`）；
再写 `p.count` = `uint16(len(n.inodes))`；
再写 `elem.pos` = `uint32(uintptr(unsafe.Pointer(&b[0])) - uintptr(unsafe.Pointer(elem)))`；节选 3/7 项写入，完整见下表。
条件 `n.isLeaf`（见 `node.go:193`）；

条件 `len(n.inodes) >= 0xFFFF` 成立时调用 `fmt.Sprintf`；节选 2/6 个分支条件，完整见下表。`node.write` 落点为 `node.pageElementSize`；
另及 `_assert`；另及 `page.leafPageElement`。路径 1：`node.pageElementSize`（`node.write` 条件分支直达）；路径 2：
`_assert`（`node.write` 条件分支直达）；路径 3：`page.leafPageElement`（`node.write` 条件分支直达）；路径 4：
`page.branchPageElement`（`node.write` 条件分支直达）；`node.write` 的可解析路径有 5 条经过该入口或落点。`node.write` 代价与边界：主干 1 步、
分支 6 个、7 写入、1 循环。

`node.read` 输入侧接收参数 `p`（起于 `node.go:161`）；读取字段 `p.id`、`p.flags`、`p.count`、`elem.flags`（共 5 个，节选前 4 个）。
状态变化写入 `n.pgid` = p.id（`node.go:162`）；再写 `n.isLeaf` = `((p.flags & leafPageFlag) != 0)`；
再写 `n.inodes` = `make(inodes, int(p.count))`；节选 3/8 项写入，完整见下表。条件 `len(n.inodes) > 0`（见 `node.go:182`）；该条件下调用 `_assert`；
节选 2/3 个分支条件，完整见下表。`node.read` 落点为 `page.leafPageElement`；另及 `page.branchPageElement`；另及 `_assert`。

路径 1：`page.leafPageElement`（`node.read` 条件分支直达）；路径 2：`page.branchPageElement`（`node.read` 条件分支直达）；路径 3：
`_assert`（`node.read` 条件分支直达）；`node.read` 的可解析路径有 4 条经过该入口或落点。`node.read` 代价与边界：主干 0 步、分支 3 个、8 写入、1 循环。

`node.spill`（`node.go:339`）的输入侧无参数；读取字段 `n.bucket.tx`、`n.spilled`、`tx.db.pageSize`、`tx.meta.txid`（共 10 个，节选前 4 个）。
主干上步骤 1 调用 `sort.Sort`（见 `node.go:348`）；步骤 2 调用 `n.split`（见 `node.go:359`）。状态变化写入 `n.children` = nil（`node.go:356`）；
再写 `node.pgid` = 0；再写 `node.spilled` = true；节选 3/5 项写入，完整见下表。条件 `n.spilled`（见 `node.go:341`）；
条件 `n.parent != nil && n.parent.pgid == 0` 成立时调用 `n.parent.spill`；节选 2/6 个分支条件，完整见下表。

`node.spill` 落点为 `node.split`；另及 `_assert`。路径 1：`node.split`（`node.spill` 条件分支直达）；路径 2：`_assert`（`node.spill` 条件分支直达）；
`node.spill` 的可解析路径有 2 条经过该入口或落点。`node.spill` 代价与边界：主干 2 步、分支 6 个、5 写入、2 循环。

`node.split` 输入侧接收参数 `pageSize`（起于 `node.go:250`）。`node.split` 落点为 `node.split`。路径 2：`node.split`（`node.split` 条件分支直达）；
`node.split` 的可解析路径有 2 条经过该入口或落点。`node.split` 代价与边界：主干 0 步、分支 0 个、0 写入、1 循环。

| 类型 | 声明坐标 | 字段（名称: 类型，坐标，注释） |
| --- | --- | --- |
| `node` | `node.go:11` | `bucket`: *Bucket（`node.go:12`）；`isLeaf`: bool（`node.go:13`）；`unbalanced`: bool（`node.go:14`）；`spilled`: bool（`node.go:15`）；`key`: []byte（`node.go:16`）；`pgid`: pgid（`node.go:17`）；`parent`: *node（`node.go:18`）；`children`: nodes（`node.go:19`）；`inodes`: inodes（`node.go:20`） |
| `page` | `page.go:30` | `id`: pgid（`page.go:31`）；`flags`: uint16（`page.go:32`）；`count`: uint16（`page.go:33`）；`overflow`: uint32（`page.go:34`）；`ptr`: uintptr（`page.go:35`） |
| `leafPageElement` | `page.go:110` | `flags`: uint32（`page.go:111`）；`pos`: uint32（`page.go:112`）；`ksize`: uint32（`page.go:113`）；`vsize`: uint32（`page.go:114`） |
| `branchPageElement` | `page.go:97` | `pos`: uint32（`page.go:98`）；`ksize`: uint32（`page.go:99`）；`pgid`: pgid（`page.go:100`） |
| `PageInfo` | `page.go:130` | `ID`: int（`page.go:131`）；`Type`: string（`page.go:132`）；`Count`: int（`page.go:133`）；`OverflowCount`: int（`page.go:134`） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `rebalance` | `node.go:409` | 条件分支：rebalance: 条件 `!n.unbalanced`（node.go:410）；rebalance: 条件 `n.size() > threshold && len(n.inodes) > n.minKeys()`（node.go:420）；成立时调用 `n.size`（node.go:420）、`n.minKeys`（node.go:420）；rebalance: 条件 `n.parent == nil`（node.go:425）；成立时调用 `n.bucket.node`（node.go:429）、`child.free`（node.go:444）；rebalance: 条件 `n.numChildren() == 0`（node.go:451）；成立时调用 `n.numChildren`（node.go:451）、`n.parent.del`（node.go:452）、`n.parent.removeChild`（node.go:453）、`n.free`（node.go:455）、`n.parent.rebalance`（node.go:456）；rebalance: 条件 `useNextSibling`（node.go:465）；成立时调用 `n.nextSibling`（node.go:466）；rebalance: 条件 `else`（node.go:467）；成立时调用 `n.prevSibling`（node.go:468）；rebalance: 条件 `useNextSibling`（node.go:472）；成立时调用 `child.parent.removeChild`（node.go:476）、`n.parent.del`（node.go:484）、`n.parent.removeChild`（node.go:485）、`target.free`（node.go:487）；rebalance: 条件 `else`（node.go:488）；成立时调用 `child.parent.removeChild`（node.go:492）、`n.parent.del`（node.go:500）、`n.parent.removeChild`（node.go:501）、`n.free`（node.go:503） |
| `rebalance` | `node.go:409` | 循环：rebalance: 循环 `for _, inode := range n.inodes {`（node.go:435）；rebalance: 循环 `for _, inode := range target.inodes {`（node.go:474）；rebalance: 循环 `for _, inode := range n.inodes {`（node.go:490） |
| `rebalance` | `node.go:409` | 失败路径：rebalance: 断言 `_assert(n.parent.numChildren() > 1, "parent must have at least 2 children")`（node.go:460） |
| `rebalance` | `node.go:409` | 恢复/清理：rebalance: 恢复/清理 条件 `n.parent == nil` 下调用 `child.free`（node.go:444）；rebalance: 恢复/清理 条件 `n.numChildren() == 0` 下调用 `n.parent.removeChild`（node.go:453）；rebalance: 恢复/清理 条件 `n.numChildren() == 0` 下调用 `n.free`（node.go:455）；rebalance: 恢复/清理 条件 `useNextSibling` 下调用 `child.parent.removeChild`（node.go:476）；rebalance: 恢复/清理 条件 `useNextSibling` 下调用 `n.parent.removeChild`（node.go:485）；rebalance: 恢复/清理 条件 `useNextSibling` 下调用 `target.free`（node.go:487）；rebalance: 恢复/清理 条件 `else` 下调用 `child.parent.removeChild`（node.go:492）；rebalance: 恢复/清理 条件 `else` 下调用 `n.parent.removeChild`（node.go:501） |
| `rebalance` | `node.go:409` | 恢复/清理（续）：rebalance: 恢复/清理 条件 `else` 下调用 `n.free`（node.go:503） |
| `rebalance` | `node.go:409` | 源码顺序：[状态写入] `n.unbalanced = false`（node.go:413） → [状态写入] `n.bucket.tx.stats.Rebalance ++`（node.go:416） → [状态写入] `n.isLeaf = child.isLeaf`（node.go:430） → [状态写入] `n.inodes = child.inodes[:]`（node.go:431） → [状态写入] `n.children = child.children`（node.go:432） → [状态写入] `child.parent = n`（node.go:437） → [状态写入] `n.bucket.nodes delete() delete(n.bucket.nodes, child.pgid)`（node.go:443） → [实参求值] `n.parent.numChildren`（node.go:460） |
| `rebalance` | `node.go:409` | 源码顺序（续）：[实参求值] `n.parent.childIndex`（node.go:464） → [状态写入] `child.parent.children = append(child.parent.children, child)`（node.go:478） → [状态写入] `target.inodes = append(target.inodes, n.inodes...)`（node.go:499） → [主干] `n.parent.rebalance`（node.go:507） |
| `merge` | `page.go:144` | 条件分支：merge: 条件 `len(a) == 0`（page.go:146）；merge: 条件 `len(b) == 0`（page.go:149） |
| `node.free` | `node.go:554` | 条件分支：node.free: 条件 `n.pgid != 0`（node.go:555）；成立时调用 `n.bucket.tx.db.freelist.free`（node.go:556）、`n.bucket.tx.page`（node.go:556） |
| `node.free` | `node.go:554` | 恢复/清理：node.free: 恢复/清理 条件 `n.pgid != 0` 下调用 `n.bucket.tx.db.freelist.free`（node.go:556） |
| `node.free` | `node.go:554` | 源码顺序：[状态写入] `n.pgid = 0`（node.go:557） |
| `node.write` | `node.go:191` | 条件分支：node.write: 条件 `n.isLeaf`（node.go:193）；node.write: 条件 `else`（node.go:195）；node.write: 条件 `len(n.inodes) >= 0xFFFF`（node.go:199）；成立时调用 `fmt.Sprintf`（node.go:200）；node.write: 条件 `p.count == 0`（node.go:205）；node.write: 条件 `i, item := range n.inodes`（node.go:211）；node.write: 条件 `else`（node.go:221）；成立时调用 `p.branchPageElement`（node.go:222） |
| `node.write` | `node.go:191` | 循环：node.write: 循环 `for i, item := range n.inodes`（node.go:211） |
| `node.write` | `node.go:191` | 失败路径：node.write: 失败返回 `panic(fmt.Sprintf("inode overflow: %d (pgid=%d)", len(n.inodes), p.id))`（node.go:200）；node.write: 断言 `_assert(len(item.key) > 0, "write: zero-length inode key")`（node.go:212）；node.write: 断言 `_assert(elem.pgid != p.id, "write: circular dependency occurred")`（node.go:226） |
| `node.write` | `node.go:191` | 源码顺序：[状态写入] `p.flags \|= leafPageFlag`（node.go:194） → [状态写入] `p.count = uint16(len(n.inodes))`（node.go:202） → [主干] `n.pageElementSize`（node.go:210） → [状态写入] `elem.pos = uint32(uintptr(unsafe.Pointer(&b[0])) - uintptr(unsafe.Pointer(elem)))`（node.go:217） → [状态写入] `elem.flags = item.flags`（node.go:218） → [状态写入] `elem.ksize = uint32(len(item.key))`（node.go:219） → [状态写入] `elem.vsize = uint32(len(item.value))`（node.go:220） → [状态写入] `elem.pgid = item.pgid`（node.go:225） |
| `node.read` | `node.go:161` | 条件分支：node.read: 条件 `i := 0; i < int(p.count); i++`（node.go:166）；node.read: 条件 `len(n.inodes) > 0`（node.go:182）；成立时调用 `_assert`（node.go:184）；node.read: 条件 `else`（node.go:185） |
| `node.read` | `node.go:161` | 循环：node.read: 循环 `for i := 0; i < int(p.count); i++`（node.go:166） |
| `node.read` | `node.go:161` | 失败路径：node.read: 断言 `_assert(len(inode.key) > 0, "read: zero-length inode key")`（node.go:178）；node.read: 断言 `_assert(len(n.key) > 0, "read: zero-length node key")`（node.go:184） |
| `node.read` | `node.go:161` | 源码顺序：[状态写入] `n.pgid = p.id`（node.go:162） → [状态写入] `n.isLeaf = ((p.flags & leafPageFlag) != 0)`（node.go:163） → [状态写入] `n.inodes = make(inodes, int(p.count))`（node.go:164） → [状态写入] `inode.flags = elem.flags`（node.go:170） → [状态写入] `inode.key = elem.key()`（node.go:171） → [状态写入] `inode.value = elem.value()`（node.go:172） → [状态写入] `inode.pgid = elem.pgid`（node.go:175） → [状态写入] `n.key = n.inodes[0].key`（node.go:183） |
| `node.spill` | `node.go:339` | 条件分支：node.spill: 条件 `n.spilled`（node.go:341）；node.spill: 条件 `err != nil`（node.go:350）；node.spill: 条件 `err != nil`（node.go:369）；node.spill: 条件 `p.id >= tx.meta.pgid`（node.go:374）；node.spill: 条件 `node.parent != nil`（node.go:382）；成立时调用 `node.parent.put`（node.go:388）；node.spill: 条件 `n.parent != nil && n.parent.pgid == 0`（node.go:399）；成立时调用 `n.parent.spill`（node.go:401） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `node.spill` | `node.go:339` | 循环：node.spill: 循环 `for i := 0; i < len(n.children); i++`（node.go:349）；node.spill: 循环 `for _, node := range nodes`（node.go:360） |
| `node.spill` | `node.go:339` | 失败路径：node.spill: 失败返回 `return err`（node.go:351）；node.spill: 失败返回 `return err`（node.go:370）；node.spill: 失败返回 `panic(fmt.Sprintf("pgid (%d) above high water mark (%d)", p.id, tx.meta.pgid))`（node.go:375）；node.spill: 断言 `_assert(len(node.key) > 0, "spill: zero-length node key")`（node.go:390） |
| `node.spill` | `node.go:339` | 源码顺序：[主干] `sort.Sort`（node.go:348） → [状态写入] `n.children = nil`（node.go:356） → [主干] `n.split`（node.go:359） → [状态写入] `node.pgid = 0`（node.go:364） → [状态写入] `node.spilled = true`（node.go:379） → [状态写入] `node.key = node.inodes[0].key`（node.go:389） → [状态写入] `tx.stats.Spill ++`（node.go:394） |
| `node.split` | `node.go:250` | 循环：node.split: 循环 `for`（node.go:254） |
| `node.put` | `node.go:116` | 条件分支：node.put: 条件 `pgid >= n.bucket.tx.meta.pgid`（node.go:117）；成立时调用 `fmt.Sprintf`（node.go:118）；node.put: 条件 `len(oldKey) <= 0`（node.go:119）；node.put: 条件 `len(newKey) <= 0`（node.go:121）；node.put: 条件 `!exact`（node.go:130） |
| `node.put` | `node.go:116` | 失败路径：node.put: 失败返回 `panic(fmt.Sprintf("pgid (%d) above high water mark (%d)", pgid, n.bucket.tx.meta.pgid))`（node.go:118）；node.put: 失败返回 `panic("put: zero-length old key")`（node.go:120）；node.put: 失败返回 `panic("put: zero-length new key")`（node.go:122）；node.put: 断言 `_assert(len(inode.key) > 0, "put: zero-length inode key")`（node.go:140） |
| `node.put` | `node.go:116` | 源码顺序：[实参求值] `bytes.Compare`（node.go:126） → [主干] `sort.Search`（node.go:126） → [实参求值] `bytes.Equal`（node.go:129） → [状态写入] `n.inodes = append(n.inodes, inode{})`（node.go:131） → [状态写入] `inode.flags = flags`（node.go:136） → [状态写入] `inode.key = newKey`（node.go:137） → [状态写入] `inode.value = value`（node.go:138） → [状态写入] `inode.pgid = pgid`（node.go:139） |
| `node.nextSibling` | `node.go:92` | 条件分支：node.nextSibling: 条件 `n.parent == nil`（node.go:93）；node.nextSibling: 条件 `index >= n.parent.numChildren()-1`（node.go:97）；成立时调用 `n.parent.numChildren`（node.go:97） |
| `node.nextSibling` | `node.go:92` | 源码顺序：[主干] `n.parent.childIndex`（node.go:96） → [主干] `n.parent.childAt`（node.go:100） |
| `node.size` | `node.go:40` | 循环：node.size: 循环 `for i := 0; i < len(n.inodes); i++`（node.go:42） |
| `node.size` | `node.go:40` | 源码顺序：[主干] `n.pageElementSize`（node.go:41） |
| `node.pageElementSize` | `node.go:65` | 条件分支：node.pageElementSize: 条件 `n.isLeaf`（node.go:66） |
| `node.splitTwo` | `node.go:273` | 条件分支：node.splitTwo: 条件 `len(n.inodes) <= (minKeysPerPage*2) \|\| n.sizeLessThan(pageSize)`（node.go:276）；成立时调用 `n.sizeLessThan`（node.go:276）；node.splitTwo: 条件 `fillPercent < minFillPercent`（node.go:282）；node.splitTwo: 条件 `fillPercent > maxFillPercent`（node.go:284）；node.splitTwo: 条件 `n.parent == nil`（node.go:294） |
| `node.splitTwo` | `node.go:273` | 源码顺序：[主干] `n.splitIndex`（node.go:290） → [状态写入] `n.parent = &node{bucket: n.bucket, children: []*node{n}}`（node.go:295） → [状态写入] `n.parent.children = append(n.parent.children, next)`（node.go:300） → [状态写入] `next.inodes = n.inodes[splitIndex:]`（node.go:303） → [状态写入] `n.inodes = n.inodes[:splitIndex]`（node.go:304） → [状态写入] `n.bucket.tx.stats.Split ++`（node.go:307） |
| `node.minKeys` | `node.go:32` | 条件分支：node.minKeys: 条件 `n.isLeaf`（node.go:33） |
| `node.prevSibling` | `node.go:104` | 条件分支：node.prevSibling: 条件 `n.parent == nil`（node.go:105）；node.prevSibling: 条件 `index == 0`（node.go:109） |
| `node.prevSibling` | `node.go:104` | 源码顺序：[主干] `n.parent.childIndex`（node.go:108） → [主干] `n.parent.childAt`（node.go:112） |
| `node.splitIndex` | `node.go:315` | 循环：node.splitIndex: 循环 `for i := 0; i < len(n.inodes)-minKeysPerPage; i++`（node.go:319） |
| `node.sizeLessThan` | `node.go:52` | 条件分支：node.sizeLessThan: 条件 `sz >= v`（node.go:57） |
| `node.sizeLessThan` | `node.go:52` | 循环：node.sizeLessThan: 循环 `for i := 0; i < len(n.inodes); i++`（node.go:54） |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `node.sizeLessThan` | `node.go:52` | 失败路径：node.sizeLessThan: 失败返回 `return false`（node.go:58） |
| `node.sizeLessThan` | `node.go:52` | 源码顺序：[主干] `n.pageElementSize`（node.go:53） |

### 5.5.3 源码摘录

**`node.go:11-21`**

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

## 5.6 模块版图

第5章覆盖 1 个包（bolt）中的 8 个核心单元、601 行实现；所在包规模是 `bolt`（4,541 行）。

核心单元集中在 `node`、`pgids`、`nodes`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；第5章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 5.7 核心类型

下表按规模列出 `bolt` 的前 6 个类型（第5章）。

### 5.7.1 `bolt`

`bolt` 的类型族以 `node`、`page` 为先导；

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `node` | 495 | 0 | node represents an in-memory, deserialized page. |
| `page` | 45 | 0 | 源码未附注释，按声明为类型，45 行、0 个公开入口 |
| `pgids` | 16 | 3 | 源码未附注释，按声明为类型，16 行、3 个公开入口，对外入口包括 `Len`、`Less`、`Swap` |
| `leafPageElement` | 14 | 0 | leafPageElement represents a node on a leaf page. |
| `nodes` | 4 | 3 | 源码未附注释，按声明为类型，4 行、3 个公开入口，对外入口包括 `Len`、`Less`、`Swap` |
| `pages` | 4 | 3 | 源码未附注释，按声明为类型，4 行、3 个公开入口，对外入口包括 `Len`、`Less`、`Swap` |
<!-- /generated -->

## 5.8 关键 API 与源码坐标

<!-- generated:api -->

把 1 个包的关键入口与源码位置对应起来，共 9 条坐标。行号由脚本核验（第5章），供按需跳转核对。

| 入口 | 源码坐标 |
| --- | --- |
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

### 5.8.1 公开单元分类

<!-- generated:type-list -->

下表按核心单元种类分开计数（类型 / 函数 / 常量）；公开入口数列与 §5.8.3 的入口清单一致。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 6 | 0 | 0 | 9 |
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
- **`nodes`**（类型，`bolt`）。规模：4 行、3 个公开方法，占包实现 0%，本章规模第 7。
- **`pages`**（类型，`bolt`）。规模：4 行、3 个公开方法，占包实现 0%，本章规模第 8。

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

本章源码清单共记录 46 条可解析路径；按入口→落点去重并剔除异常工厂与纯工具类终点后为 32 条，实际列出 20 条。
按跳数降序下表最多列出 20 行，其余 12 条不在表内。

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


1. 先读 `bolt` 的包入口说明与 `node`，建立第5章的职责边界。
2. 再读 `node` 的 0 个公开入口，确认它对标准库/外部包 `unsafe` 的调用与失败返回边界。
3. 最后按 §5.8 的坐标表补读 `bolt` 的其余实现，关注容量与失败路径。

第5章跨章衔接详见第6章《cmd/bolt：PageCommand 的入口路由》。

## 5.10 依赖方向

第5章覆盖包的包级依赖与第1章所列相同，详见第1章。

## 5.11 常见误区

- **误区**（第5章）：将 `bolt` 的 4,541 行当成 `node` 一个单元的实现量。
**为什么**：`node` 只占包行数的 11%（495 行）；第5章另有 7 个候选单元，全包共 23 个生产文件。最大文件 `db.go` 为 1,037 行。

- **误区**（第5章）：将 `bolt` 的 0 个项目内依赖理解成 `node` 没有外部边界。
**为什么**：第5章清单仍记录 16 个标准库/第三方导入（首项 `unsafe`）；入口仍通过 import 与运行库耦合。

## 5.12 术语对照

第5章出现的专业术语与书末术语表的对应关系：

- **bolt**（第5章）：第 1、2、3、4、5 章主责源码包。包含 23 个生产文件、4,541 行实现，清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **branchPageElement**（第5章）：第5章涉及的类型 `branchPageElement`。定义于 `page.go:97`，源码跨度 9 行（[术语表](back/glossary.md)）。
- **Info**（第5章）：第1章涉及的类型 `Info`。定义于 `db.go:965`；源码未附注释，按声明为类型，0 行、0 个公开入口（[术语表](back/glossary.md)）。
- **leafPageElement**（第5章）：第5章涉及的类型 `leafPageElement`。定义于 `page.go:110`，源码跨度 14 行（[术语表](back/glossary.md)）。
- **node**（第5章）：第5章涉及的类型 `node`。定义于 `node.go:11`，源码跨度 495 行（[术语表](back/glossary.md)）。
- **nodes**（第5章）：第5章涉及的类型 `nodes`。定义于 `node.go:588`，源码跨度 4 行。公开入口 3 个（如 `Len`、`Less`、`Swap`）（[术语表](back/glossary.md)）。
- **page**（第5章）：第5章涉及的类型 `page`。定义于 `page.go:30`，源码跨度 45 行；源码未附注释，按声明为类型，45 行、0 个公开入口（[术语表](back/glossary.md)）。
- **PageInfo**（第5章）：第5章涉及的类型 `PageInfo`。定义于 `page.go:130`，源码跨度 6 行（[术语表](back/glossary.md)）。

## 5.13 回顾与导航

### 5.13.1 本章小结

本章覆盖 1 个包中的 8 个核心单元（2 个文件、601 行），主干为 `bolt`；核心单元包括 `node`（包内 type，无公开入口）、`pgids`（type，3 个公开入口）、`nodes`（type，3 个公开入口）；
主路径围绕机制 `rebalance`（`node.go:409`） 展开。
规模上，所属包 `bolt` 共 23 个生产文件、4,541 行，与 内部协作单元 `node`（无公开入口） 构成本章主干范围；记录项目内依赖 0 个、标准库/第三方导入 16 个。
- 关键入口与源码坐标见 §5.8；本章记录不变量 1 条、失败入口 16 条。
- 单元规模与源码注释职责在 §5.7 表格列出。

### 5.13.2 延伸思考

**1. 🟢★ `node` 有 495 行，占它所在文件 `node.go`（604 行）的 82%：同文件其余实现承担什么职责？**

> 提示：对照 §5.7 的单元规模，再打开 `node.go` 核对同文件其余代码与 `node` 的分工。
> 回顾：§5.7 的规模列

**2. 🟢★★ 以 `node`（node.go:11，495 行、0 个公开入口（承担包内协作））为入口：说明它与 `pgids`（page.go:137，16 行）在 `bolt` 中各自负责什么，并给出调用方向。**

> 提示：先对照第5章 §5.7 中这两行的公开入口数差，再打开 node.go:11 核对谁调用谁。
> 回顾：§5.7 的 `node` 行

**3. 🔵★★★ 在 `bolt` 的失败入口 `node.go:75`（panic：invalid childAt(%d) on a leaf node）上：说明触发条件与调用方如何得到失败结果。**

> 提示：失败路径表在 §5.8；对照 `node.go:75` 所在方法的分支。确认失败前哪些状态已经改变。
> 回顾：§5.8 的失败路径表

**4. 🟠★★★★ 围绕 `node.go:358` 记录的注释「The first node will always be n」：`node` 的哪个入口维持该约束、破坏时会怎样。**

> 提示：不变量表在 §5.8；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。
> 回顾：§5.8 的不变量表

### 5.13.3 阅读检查清单

第5章给出 5 条自查项，逐条确认后再进入下一章。

1. `node` 有 495 行、0 个公开入口；它为什么仍出现在第5章的调用路径里，承担了哪些内部协作？

2. 沿 `nextSibling`（`node.go:92`）到 `_assert`（`db.go:1025`）的 3 跳调用：指出哪一跳最容易越过 §5.8 的入口边界？

3. `pgids` 没有源码注释：§5.7 的职责列标为 —；请从声明与入口清单中读出它的职责。

4. `node`（node.go:11）记录 0 个公开入口；能否沿 `bolt` 的调用路径说明它承担的内部协作与调用入口？

5. `bolt` 有 0 个项目内依赖、16 个外部/标准库导入（首项 `unsafe`）；改动 `node` 的内部调用入口时，为什么外部导入仍要单列核对？

### 5.13.4 跨章索引

<!-- generated:cross-index -->

第5章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 5.13.5 延展阅读

- 第5章延伸阅读：详见第6章《cmd/bolt：PageCommand 的入口路由》。
