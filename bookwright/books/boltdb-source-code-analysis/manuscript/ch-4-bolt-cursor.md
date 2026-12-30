# 第4章 bolt｜Cursor、elemRef：基础支撑

> **本章导读**：第4章围绕《bolt｜Cursor、elemRef：基础支撑》的机制与边界展开，覆盖 1 个包中的 2 个核心单元（1 个文件、331 行）；读完应能说清主要机制如何调用、边界在哪里。

> **术语参考**: 第4章涉及的专业术语详见书末[术语表](back/glossary.md)。

> **学习目标**:
> - 说清第4章 `bolt` 中本章 2 个单元的职责边界（1 个文件、331 行实现）
> - 说清第4章 `Cursor` 的 7 个公开入口（314 行实现）与它在 `bolt` 里的位置
> - 说清第4章 `elemRef` 的 0 个公开入口（17 行实现）与它在 `bolt` 里的位置

先从 `bolt` 的 `Cursor` 入口看起：

```go
// cursor.go:24-26
func (c *Cursor) Bucket() *Bucket {
	return c.bucket
}
```

## 4.1 机制总览


第4章《bolt｜Cursor、elemRef：基础支撑》围绕 1 个包中的 2 个核心单元（1 个文件、331 行）展开。承载状态的核心类型包括 `Cursor`（`cursor.go:18`，314 行、7 个公开入口）；
共 2 个字段，
如 `bucket`: *Bucket、`stack`: []elemRef；`elemRef`（`cursor.go:380`
，17 行、0 个公开入口），是 17 行的包内类型声明（0 个公开方法）；elemRef 作为字段与参数引用的内部类型，不构成对外 API 入口；共 3 个字段，如 `page`: *page、`node`: *node、
`index`: int。

第4章口径：调用路径记录数指所选源码文件内记录的入口→落点行数（含静态解析中断）。跳指跨函数调用边数；主干指入口顶层语句的调用步骤（实参求值单列）；分支指条件头与失败分支；落点指路径终点。

数据与控制流沿机制档案展开：机制 `Last`（`cursor.go:55`）覆盖 14 个同簇入口；落点分布在 `DB` 的 `page`；`_assert`（独立入口）；`Cursor` 的 `keyValue`等 2 个方法；
另有 4 个落点（3 个实现单元）；入口→落点路径统计见 §4.8.5，主干步骤与失败分支见 §4.5.2。

风险侧不变量示例见 `cursor.go:16`：「You must reposition your cursor after mutating data.」（原文列于 §4.8.6 不变量表）；
失败入口示例 `cursor.go:359`：「accessing a node with a zero-length cursor stack」（原文列于 §4.8.4 失败路径表）。


<!-- generated:architecture-map -->

如图 4-1 所示，本章 1 个源码包按职责分层。箭头标注包间依赖或文件间协作方向，先据此建立第4章的系统地图。

**图 4-1: 标注系统位置、协作方向与依赖边界**

```text
<!-- 围栏 ch-4:4-1 -->
系统地图与协作边界：
基础层 · 包 bolt（23 文件 · 4,541 行（本章 331 行））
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
  ┌──────────┐
  │ node.go  │
  │ 604 行   │
  └──────────┘
  ┌───────────────────────────────────┐
  │ cursor.go                         │
  │ 2 个单元 · 400 行 · 公开入口 7 个 │
  │ Cursor、elemRef                   │
  └───────────────────────────────────┘
  ┌─────────────┐
  │ freelist.go │
  │ 252 行      │
  └─────────────┘
  另 17 个文件未列出（共 23 个文件）
  跨文件协作（按调用路径聚合，箭头为调用方向，数字为路径条数）：
  cursor.go ──25 条路径──▶ db.go：First → _assert（cursor.go:32）
  cursor.go ──2 条路径──▶ page.go：searchPage → page.branchPageElements（cursor.go:296）
  cursor.go ──1 条路径──▶ bucket.go：Delete → Bucket.Writable（cursor.go:138）
入向依赖 · 包 cmd/bolt（项目内调用方，依赖 `bolt`）
外部依赖见前文章节图示。

项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）：
  cmd/bolt ──入向──▶ bolt
（外部依赖已在首次出现的章节图示中列出）

读图：包行下缩进的方框为节选的源码文件（按行数排序），标注行数与核心单元；未列出的文件数见图内说明；
文件间箭头为跨文件协作（按调用路径聚合，数字为路径条数），包外箭头为项目内包依赖（数字为引用次数）

源码参考：cursor.go:138、cursor.go:296、cursor.go:32
<!-- 示意：系统地图与协作边界（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:data-model -->

如图 4-2 所示，2 个核心类型按调用协作关系排列。标注规模与公开入口数，帮助定位第4章的状态承载者。

**图 4-2: 梳理核心类型与协作关系**

```text
<!-- 围栏 ch-4:4-2 -->
核心类型与协作关系：
包 bolt（2）
┌───────────────────────┐  ┌──────────────────────┐
│ Cursor                │  │ elemRef              │
│ 314 行 · 7 个公开入口 │  │ 17 行 · 0 个公开入口 │
│ cursor.go:18          │  │ cursor.go:380        │
└───────────────────────┘  └──────────────────────┘
字段引用类型：bucket: *Bucket（cursor.go:19）、stack: []elemRef（cursor.go:20）
  page: *page（cursor.go:381）
  node: *node（cursor.go:382）

类型协作（箭头为可证源码调用点与字段类型边）：
  ├─   Cursor ──方法调用──▶ Bucket（cursor.go:187）
  ├─   Cursor ──字段 bucket──▶ Bucket（cursor.go:19）
  ├─   Cursor ──字段 stack──▶ elemRef（cursor.go:20）
  ├─   Cursor ──方法调用──▶ elemRef（cursor.go:60）
  ├─   Cursor ──方法调用──▶ page（cursor.go:296）
  ├─   elemRef ──字段 node──▶ node（cursor.go:382）
  └─   elemRef ──字段 page──▶ page（cursor.go:381）
图例：字段＝字段类型边；方法调用＝可证调用点；方法引用＝调用协作者
<!-- 示意：核心类型与协作关系（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

<!-- generated:call-flow -->

如图 4-3 所示，1 条关键调用路径按起止顺序列出。箭头区分主干步骤与条件分支，坐标可回查第4章源码。

**图 4-3: 梳理 Last 主路径与条件分支**

```text
<!-- 围栏 ch-4:4-3 -->
Last 主路径与条件分支：
入口：Last（cursor.go:55）
  │ 顺序调用
  ▼ [第 1 步] c.bucket.pageNode（cursor.go:58）
  │ 顺序调用
  ▼ [第 2 步] ref.count（cursor.go:60）
  │ 顺序调用
  ▼ [第 3 步] c.last（cursor.go:62）
  │ 顺序调用
  ▼ [第 4 步] c.keyValue（cursor.go:63）

条件/失败分支（不进入主干）：共 1 处
  ├─ [仅条件路径进入（无调用）：(flags & uint32(bucketLeafFlag)) != 0] (flags & uint32(
bucketLeafFlag)) != 0（cursor.go:64）
<!-- 示意：Last 主路径与条件分支（由源码清单生成，示意画法，不渲染单一源码声明） -->
```
<!-- /generated -->

## 4.2 经典设计与风险要点

### 4.2.1 证据约束综述

<!-- longform:architecture -->

第4章涉及 1 个包中的 2 个核心单元：`bolt` 属基础层（项目内出边 0 条、外部导入 16 条）。

数据模型以 `Cursor` 为主干（`cursor.go:18`，314 行、7 个公开入口）。`elemRef` 为下一级支撑（`cursor.go:380`，17 行、0 个公开入口）。

`Cursor`（`cursor.go:18`）的字段模型：`bucket`: *Bucket（`cursor.go:19`）；`stack`: []elemRef（`cursor.go:20`）；类型分布 *Bucket 1 项、
[]elemRef 1 项。

`elemRef`（`cursor.go:380`）的字段模型：`page`: *page（`cursor.go:381`）；`node`: *node（`cursor.go:382`）；
`index`: int（`cursor.go:383`）；类型分布 *node 1 项、*page 1 项、int 1 项。

关键流程从 `Next`（`cursor.go:73`）经 5 跳到 `DB.page`（`db.go:792`）。路径明细见 §4.3.2。

约束示例见 `cursor.go:16`：「You must reposition your cursor after mutating data」；失败示例见 `cursor.go:32`：「tx closed」；
第4章共记录不变量 1 条、失败入口 12 条。

<!-- /longform:architecture -->

### 4.2.2 核心类型与证据坐标

- `Cursor`（`bolt`，type）：声明坐标 `cursor.go:18`。规模与公开入口见 §4.7 表。
- `elemRef`（`bolt`，type）：声明坐标 `cursor.go:380`。规模与公开入口见 §4.7 表；包内类型/标识符声明，无公开入口。

### 4.2.3 关键协作路径

- `Next`（`cursor.go:73`）→ `DB.page`（`db.go:792`），5 跳。
- `Seek`（`cursor.go:117`）→ `DB.page`（`db.go:792`），5 跳。
- `Prev`（`cursor.go:85`）→ `DB.page`（`db.go:792`），4 跳。
- 其余路径的入口与落点见 §4.8.5，该节在表前核对总条数与未列条数。

<!-- generated:design-risks -->

### 4.2.4 设计约束与风险要点

- **依赖角色**：第4章`bolt`（基础层，被项目内包依赖 1 处）。
- **关键不变量**：坐标 `cursor.go:16`（见 §4.2.1）。
- **失败边界**：共 12 条，坐标 `cursor.go:32`、`cursor.go:56`、`cursor.go:74`。
<!-- /generated -->

### 4.2.5 源码摘录

以下摘录对应 `cursor.go:18-21`，用于核对实现与注释摘要是否一致：

`Cursor` 的`struct` 处如下：

```go
// cursor.go:18-21
type Cursor struct {
	bucket *Bucket
	stack  []elemRef
}
```

**`cursor.go:380-384`**

```go
// cursor.go:380-384
type elemRef struct {
	page  *page
	node  *node
	index int
}
```

## 4.3 关键流程与协作机制

第4章先按机制档案说明组件做什么、数据与控制如何流动、状态在哪里收束，再以 8 条代表性生产调用路径和不变量/失败坐标为据。

### 4.3.1 机制综述

<!-- longform:flows -->

机制 `Last`（`cursor.go:55`）先以断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:56`） 拒绝不合法调用，入口判断在主干之前。
主干步序与条件分支已在 §4.5.2 按源码顺序列出（见本章调用路径表），本节只补顺序因果。机制 `Last`（`cursor.go:55`）的源码解析路径样本为 `Last`（`cursor.go:55`）；
→ `Cursor.last`；→ `Bucket.pageNode`；→ `Tx.page`；→ `DB.page`（`db.go:792`）。

本章选取 8 条代表性生产调用路径，中间跳与调用点见 §4.3.2；清单共记录 40 条调用路径，入口与落点见 §4.8.5。调用方从这些入口进入 `Cursor` 所在实现单元。

不变量示例，见 §4.2.1 与 §4.8.6 不变量表（坐标 `cursor.go:16`）。失败入口，
见 §4.2.1 与 §4.8.4 失败路径表（坐标 `cursor.go:32`、`cursor.go:56`、`cursor.go:74`）。

<!-- /longform:flows -->

### 4.3.2 调用链与依赖证据

<!-- generated:flows-evidence -->

**代表性调用路径**

- `Next`（`cursor.go:73`） → `Cursor.next` → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），5 跳
- `Seek`（`cursor.go:117`） → `Cursor.next` → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），5 跳
- `Prev`（`cursor.go:85`） → `Cursor.last` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `next`（`cursor.go:218`） → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `searchNode`（`cursor.go:274`） → `Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `searchPage`（`cursor.go:294`） → `Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `seek`（`cursor.go:154`） → `Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），4 跳
- `First`（`cursor.go:31`） → `Bucket.pageNode` → `Tx.page` → `DB.page`（终点坐标 `db.go:792`），3 跳

**第4章机制调用链**

- 机制 `Last`（`cursor.go:55`）：14 个同簇入口。落点包括 `DB` 的 `page`（`db.go:792`）；`_assert`（`db.go:1025`）（独立入口）；`Cursor` 的 `keyValue`等 2 个方法（`cursor.go:340`）；另有 4 个落点（3 个实现单元）。

**依赖协作关系**（第4章）

第4章记录的包级依赖与第1章所列相同，共 16 条（项目内 0 条、外部 16 条）；

**流程约束与失败点**

- **调用路径**：第4章共 40 条，示例 `Next` → `DB.page`（5 跳，`cursor.go:73` → `db.go:792`）
- **依赖协作**：第4章的依赖方向见“依赖方向”一节；
- **不变量**：第4章共记录 1 条，坐标 `cursor.go:16`
- **失败入口**：第4章共记录 12 条，坐标 `cursor.go:32`、`cursor.go:56`、`cursor.go:74`
<!-- /generated -->

### 4.3.3 源码摘录

**`Last（cursor.go:55-68）`**

```go
// cursor.go:55-68
func (c *Cursor) Last() (key []byte, value []byte) {
	_assert(c.bucket.tx.db != nil, "tx closed")
	c.stack = c.stack[:0]
	p, n := c.bucket.pageNode(c.bucket.root)
	ref := elemRef{page: p, node: n}
	ref.index = ref.count() - 1
	c.stack = append(c.stack, ref)
	c.last()
	k, v, flags := c.keyValue()
	if (flags & uint32(bucketLeafFlag)) != 0 {
		return k, nil
	}
	return k, v
}
```

**`Delete（cursor.go:135-150）`**

```go
// cursor.go:135-150
func (c *Cursor) Delete() error {
	if c.bucket.tx.db == nil {
		return ErrTxClosed
	} else if !c.bucket.Writable() {
		return ErrTxNotWritable
	}

	key, _, flags := c.keyValue()
	// Return an error if current value is a bucket.
	if (flags & bucketLeafFlag) != 0 {
		return ErrIncompatibleValue
	}
	c.node().del(key)

	return nil
}
```

**`search（cursor.go:253-272）`**

```go
// cursor.go:253-272
func (c *Cursor) search(key []byte, pgid pgid) {
	p, n := c.bucket.pageNode(pgid)
	if p != nil && (p.flags&(branchPageFlag|leafPageFlag)) == 0 {
		panic(fmt.Sprintf("invalid page type: %d: %x", p.id, p.flags))
	}
	e := elemRef{page: p, node: n}
	c.stack = append(c.stack, e)

	// If we're on a leaf page/node then find the specific node.
	if e.isLeaf() {
		c.nsearch(key)
		return
	}

	if n != nil {
		c.searchNode(key, n)
		return
	}
	c.searchPage(key, p)
}
```

## 4.4 经典设计与权衡

第4章围绕 2 个核心单元归纳机制链背后的经典设计选择、约束、代价与适用边界；依赖计数见“依赖方向”一节。

### 4.4.1 设计取舍综述

<!-- longform:tradeoffs -->

本章的经典设计取舍围绕 `Cursor`、`elemRef` 展开。依据来自源码注释与失败分支。

`Last` 要解决的是调用前置条件不满足时需要让失败发生在状态改变之前。做法是先以断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:56`） 直接拒绝无效调用。
必须满足的不变量是所有入口校验都在首个状态写入之前完成。否则先改状态再失败，调用方会面对无法收束的中间状态。坐标：`cursor.go:56`。

失败入口的 1 条断言围绕字段 `stack`：`cursor.go:359`「accessing a node with a zero-length cursor stack」。在调用入口处直接以断言拒绝。
失败入口的 2 条断言围绕字段 `node`：`cursor.go:372`「expected branch node」、`cursor.go:375`「expected leaf node」。在调用入口处直接以断言拒绝。

- **约束注释**（`cursor.go:237`）：
源码注释写明「Otherwise start from where we left off in the stack and find the first element of the first leaf page.」。


<!-- /longform:tradeoffs -->

<!-- generated:tradeoffs-evidence -->

### 4.4.2 权衡与约束要点

- **核心单元**：`Cursor`（`cursor.go:18`）
- **依赖方向**：第4章中 `bolt` 为基础层。被项目内包依赖 1 处；本章共记录 16 条依赖（项目内 0 条）
- **注释级取舍依据**：
`cursor.go:237`「Otherwise start from where we left off in the stack and find the first element of the first leaf page.」。
- **关键不变量**：共 1 条，坐标 `cursor.go:16`。不变量表见 §4.8.6 不变量表
- **失败入口**：共 12 条，坐标 `cursor.go:32`、`cursor.go:56`、`cursor.go:74`
<!-- /generated -->

### 4.4.3 源码摘录

**`Cursor.keyValue（cursor.go:340-355）`**

```go
// cursor.go:340-355
func (c *Cursor) keyValue() ([]byte, []byte, uint32) {
	ref := &c.stack[len(c.stack)-1]
	if ref.count() == 0 || ref.index >= ref.count() {
		return nil, nil, 0
	}

	// Retrieve value from node.
	if ref.node != nil {
		inode := &ref.node.inodes[ref.index]
		return inode.key, inode.value, inode.flags
	}

	// Or retrieve value from page.
	elem := ref.page.leafPageElement(uint16(ref.index))
	return elem.key(), elem.value(), elem.flags
}
```

**`Cursor.nsearch（cursor.go:318-337）`**

```go
// cursor.go:318-337
func (c *Cursor) nsearch(key []byte) {
	e := &c.stack[len(c.stack)-1]
	p, n := e.page, e.node

	// If we have a node then search its inodes.
	if n != nil {
		index := sort.Search(len(n.inodes), func(i int) bool {
			return bytes.Compare(n.inodes[i].key, key) != -1
		})
		e.index = index
		return
	}

	// If we have a page then search its leaf elements.
	inodes := p.leafPageElements()
	index := sort.Search(int(p.count), func(i int) bool {
		return bytes.Compare(inodes[i].key(), key) != -1
	})
	e.index = index
}
```

**`_assert（db.go:1025-1025）`**

```go
// db.go:1025-1025
func _assert(condition bool, msg string, v ...interface{}) {
```

## 4.5 深读要点

- `bolt` 占本章 100% 的包实现行数，公开单元 1 个；入口坐标见 §4.8。
- 第4章的 `bolt` 记录项目内依赖 0 个、标准库/第三方导入 16 个；反向依赖只按项目内包边统计。
- 主单元 `elemRef` 有 0 个公开入口。

### 4.5.1 源码精读

`Cursor` 是类型，声明于 `cursor.go:18`。实现行 314 行（不含注释与空行），公开入口 7 个。源码记录的代表入口包括 `Bucket`、`Delete`、`First` 等 7 个。字段共 2 项，
按声明类型分布为 *Bucket 1 项、[]elemRef 1 项。

只读观测：限制与分支：`Next`（`cursor.go:70-72`）：“If the cursor is at the end of the bucket then a nil key and value are returned.”；
“The returned key and value are only valid for the life of the transaction.”；`Seek`（`cursor.go:113-116`）：
“If the key does not exist then the next key is used. If no keys”；“follow, a nil key is returned.”；

共 3 项：`Cursor.Bucket`（`cursor.go:24`）语义为 “Bucket returns the bucket that this cursor was created from.”；
`Cursor.Next`（`cursor.go:73`）语义为 “Next moves the cursor to the next item in the bucket and returns its key and value.”；
`Cursor.Seek`（`cursor.go:117`）语义为 “Seek moves the cursor to a given key and returns it.”。

其余公开入口的行为边界如下（共 7 个）：`Cursor.Bucket`（`cursor.go:24`）：职责：Bucket returns the bucket that this cursor was created from.；
返回 `*Bucket`。`Cursor.Delete`（`cursor.go:135`）：职责：Delete removes the current key/value under the cursor from the bucket.；
返回 `error`；失败/边界：条件 `c.bucket.tx.db == nil` 时返回 `ErrTxClosed`（`cursor.go:136-137`）；
条件 `!c.bucket.Writable()` 时返回 `ErrTxNotWritable`（`cursor.go:138-139`） 等 3 个失败/边界分支；

注释边界「Delete fails if current key/value is a bucket or if the transaction is not…」（`cursor.go:134`）。
`Cursor.First`（`cursor.go:31`）：职责：First moves the cursor to the first item in the bucket and returns its key and value.；
状态写入 1 处（`c.stack`），返回 `[]byte`；失败/边界：断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:32`）；
注释边界「If the bucket is empty then a nil key and value are returned.…」（`cursor.go:29`）。

`Cursor.Last`（`cursor.go:55`）：职责：Last moves the cursor to the last item in the bucket and returns its key and value.；
状态写入 2 处（`c.stack`、`ref.index`）。返回 `[]byte`；失败/边界：断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:56`）；
注释边界「If the bucket is empty then a nil key and value are returned.…」（`cursor.go:53`）。

`Cursor.Next`（`cursor.go:73`）：职责：Next moves the cursor to the next item in the bucket and returns its key and value.；
返回 `[]byte`；失败/边界：断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:74`）；
注释边界「If the cursor is at the end of the bucket then a nil key and value are returned.…」（`cursor.go:71`）。

`Cursor.Prev`（`cursor.go:85`）：职责：
Prev moves the cursor to the previous item in the bucket and returns its key and value.；
状态写入 2 处（`elem.index`、`c.stack`）。返回 `[]byte`；失败/边界：条件 `len(c.stack) == 0` 时返回 `nil, nil`（`cursor.go:100-101`）；
断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（`cursor.go:86`）；
注释边界「If the cursor is at the beginning of the bucket then a nil key and value are…」（`cursor.go:83`）。

`Cursor.Seek`（`cursor.go:117`）：职责：Seek moves the cursor to a given key and returns it.；参数 `seek`，返回 `[]byte`；失败/边界：
注释边界「If the key does not exist then the next key is used.…」（`cursor.go:114`）。

`elemRef` 是类型，声明于 `cursor.go:380`。实现行 17 行（不含注释与空行），公开入口 0 个。字段共 3 项，按声明类型分布为 *node 1 项、*page 1 项、int 1 项。
elemRef 是 17 行的包内类型/标识符声明（0 个公开方法）。

### 4.5.2 核心机制事实

`Cursor.First`（`cursor.go:31`）的输入侧无参数；读取字段 `c.bucket.tx.db`、`c.bucket.root`。
主干上步骤 1 调用 `c.bucket.pageNode`(c.bucket.root)（见 `cursor.go:34`）；步骤 2 调用 `c.first`（见 `cursor.go:36`）；
步骤 3 调用 `c.keyValue`。状态变化写入 `c.stack` = `c.stack[:0]`（`cursor.go:33`）。
条件 `c.stack[len(c.stack)-1].count() == 0`（见 `cursor.go:40`）成立时调用 `c.next`。
`Cursor.First` 落点为 `DB.page`（另及 `_assert`、`Cursor.keyValue`）。

同簇入口相关路径：路径 1：`Cursor.next` → `Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：
`_assert`（`Cursor.First` 条件分支直达）；路径 3：`Cursor.keyValue`（`Cursor.First` 条件分支直达）；`Cursor.First` 的可解析路径有 5 条经过该入口或落点。
`Cursor.First` 代价与边界：主干 3 步、分支 2 个、1 写入、无循环。

`elemRef.count`（`cursor.go:395`）的输入侧无参数；读取字段 `r.node`、`r.node.inodes`、`r.page.count`。
条件 `r.node != nil`（见 `cursor.go:396`）。`elemRef.count` 代价与边界：主干 0 步、分支 1 个、0 写入、无循环。

`Cursor.Last`（`cursor.go:55`）的输入侧无参数；主干上步骤 1 调用 `c.bucket.pageNode`(c.bucket.root)（见 `cursor.go:58`）；
步骤 2 调用 `ref.count`（见 `cursor.go:60`）；步骤 3 调用 `c.last`；步骤 4 调用 `c.keyValue`。
状态变化写入 `c.stack` = `c.stack[:0]`（`cursor.go:57`）；再写 `ref.index` = `ref.count() - 1`。
条件 `(flags & uint32(bucketLeafFlag)) != 0`（见 `cursor.go:64`）。`Cursor.Last` 落点为 `DB.page`（另及 `_assert`、`elemRef.count`）。

同簇入口相关路径：路径 1：`Cursor.last` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：`_assert`（`Cursor.Last` 条件分支直达）；路径 3：
`elemRef.count`（`Cursor.Last` 条件分支直达）；路径 4：`Cursor.keyValue`（`Cursor.Last` 条件分支直达）；`Cursor.Last` 的可解析路径有 5 条经过该入口或落点。
`Cursor.Last` 代价与边界：主干 4 步、分支 1 个、2 写入、无循环。

`Cursor.Delete`（`cursor.go:135`）的输入侧无参数；读取字段 `c.bucket.tx.db`。主干上步骤 1 调用 `c.keyValue`（见 `cursor.go:142`）；
步骤 2 调用 `c.node`（见 `cursor.go:147`）。条件 `c.bucket.tx.db == nil`（见 `cursor.go:136`）成立时返回 `ErrTxClosed`；
条件 `!c.bucket.Writable()` 成立时调用 `c.bucket.Writable`；节选 2/3 个分支条件。未列出的 1 个分支条件见核心机制事实表 `cursor.go:135` 行。
`Cursor.Delete` 落点为 `_assert`（另及 `Bucket.Writable`、`Cursor.keyValue`）。同簇入口相关路径：路径 1：`Cursor.node` → `_assert`；

路径 2：`Bucket.Writable`（`Cursor.Delete` 条件分支直达）；路径 3：`Cursor.keyValue`（`Cursor.Delete` 条件分支直达）；
`Cursor.Delete` 的可解析路径有 3 条经过该入口或落点。`Cursor.Delete` 代价与边界：主干 2 步、分支 3 个、0 写入、无循环。

`Cursor.Prev`（`cursor.go:85`）的输入侧无参数；读取字段 `c.bucket.tx.db`。主干上步骤 1 调用 `c.last`（见 `cursor.go:105`）；
步骤 2 调用 `c.keyValue`（见 `cursor.go:106`）。状态变化写入 `elem.index` --（`cursor.go:93`）；再写 `c.stack` = `c.stack[:i]`。
条件 `elem.index > 0`（见 `cursor.go:92`）；节选 2/3 个分支条件。未列出的 1 个分支条件见核心机制事实表 `cursor.go:85` 行。
`Cursor.Prev` 落点为 `DB.page`（另及 `_assert`、`Cursor.keyValue`）。路径 2：`_assert`（`Cursor.Prev` 条件分支直达）；

路径 3：`Cursor.keyValue`（`Cursor.Prev` 条件分支直达）；`Cursor.Prev` 的可解析路径有 3 条经过该入口或落点。`Cursor.Prev` 代价与边界：主干 2 步、
分支 3 个、2 写入、1 循环。

`Cursor.seek` 输入侧接收参数 `seek`（起于 `cursor.go:154`）；读取字段 `c.bucket.tx.db`、`c.bucket.root`、`ref.index`。
主干上步骤 1 调用 `c.search`(seek, c.bucket.root)（见 `cursor.go:159`）；步骤 2 调用 `c.keyValue`（见 `cursor.go:168`）。
状态变化写入 `c.stack` = `c.stack[:0]`（`cursor.go:158`）。条件 `ref.index >= ref.count()`（见 `cursor.go:163`）成立时调用 `ref.count`。
`Cursor.seek` 落点为 `DB.page`（另及 `_assert`、`Cursor.keyValue`）。

同簇入口相关路径：路径 1：`Cursor.search` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：`_assert`（`Cursor.seek` 条件分支直达）；路径 3：
`Cursor.keyValue`（`Cursor.seek` 条件分支直达）；`Cursor.seek` 的可解析路径有 3 条经过该入口或落点。`Cursor.seek` 代价与边界：主干 2 步、分支 1 个、1 写入、无循环。

`Cursor.Next`（`cursor.go:73`）的输入侧无参数；读取字段 `c.bucket.tx.db`。主干上步骤 1 调用 `c.next`（见 `cursor.go:75`）。
条件 `(flags & uint32(bucketLeafFlag)) != 0`（见 `cursor.go:76`）。`Cursor.Next` 落点为 `DB.page`（另及 `_assert`）。路径 2：
`_assert`（`Cursor.Next` 条件分支直达）；`Cursor.Next` 的可解析路径有 2 条经过该入口或落点。`Cursor.Next` 代价与边界：主干 1 步、分支 1 个、0 写入、无循环。

`Cursor.Seek` 输入侧接收参数 `seek`（起于 `cursor.go:117`）；读取字段 `c.stack`、`ref.index`。
主干上步骤 1 调用 `c.seek`(seek)（见 `cursor.go:118`）。条件 `ref.index >= ref.count()`（见 `cursor.go:121`）成立时调用 `ref.count`、`c.next`；
节选 2/3 个分支条件。未列出的 1 个分支条件见核心机制事实表 `cursor.go:117` 行。`Cursor.Seek` 落点为 `DB.page`（另及 `_assert`）。路径 2：
`Cursor.seek` → `_assert`；`Cursor.Seek` 的可解析路径有 2 条经过该入口或落点。`Cursor.Seek` 代价与边界：主干 1 步、分支 3 个、0 写入、无循环。

`Cursor.last`（`cursor.go:193`）的输入侧无参数；读取字段 `ref.node`、`ref.node.inodes`、`ref.index`。
状态变化写入 `nextRef.index` = `nextRef.count() - 1`（`cursor.go:211`）；再写 `c.stack` = `append(c.stack, nextRef)`。
条件 `ref.isLeaf()`（见 `cursor.go:197`）成立时调用 `ref.isLeaf`；节选 2/3 个分支条件。未列出的 1 个分支条件见核心机制事实表 `cursor.go:193` 行。
`Cursor.last` 落点为 `DB.page`（另及 `elemRef.count`）。同簇入口相关路径：路径 1：`Bucket.pageNode` → `Tx.page` → `DB.page`；

路径 2：`elemRef.count`（`Cursor.last` 条件分支直达）；`Cursor.last` 的可解析路径有 2 条经过该入口或落点。`Cursor.last` 代价与边界：主干 0 步、
分支 3 个、2 写入、1 循环。

`Cursor.next`（`cursor.go:218`）的输入侧无参数。状态变化写入 `elem.index` ++（`cursor.go:226`）；再写 `c.stack` = `c.stack[:i+1]`。
条件 `elem.index < elem.count()-1`（见 `cursor.go:225`）成立时调用 `elem.count`；节选 2/3 个分支条件。
未列出的 1 个分支条件见核心机制事实表 `cursor.go:218` 行。`Cursor.next` 落点为 `DB.page`（另及 `Cursor.keyValue`）。同簇入口相关路径：路径 1：
`Cursor.first` → `Bucket.pageNode` → `Tx.page` → `DB.page`；路径 2：`Cursor.keyValue`（`Cursor.next` 条件分支直达）；

`Cursor.next` 的可解析路径有 2 条经过该入口或落点。`Cursor.next` 代价与边界：主干 0 步、分支 3 个、2 写入、2 循环。

| 类型 | 声明坐标 | 字段 | 类型 | 字段坐标 | 注释摘要 |
| --- | --- | --- | --- | --- | --- |
| `Cursor` | `cursor.go:18` | `bucket` | `*Bucket` | `cursor.go:19` | — |
| `Cursor` | `cursor.go:18` | `stack` | `[]elemRef` | `cursor.go:20` | — |
| `elemRef` | `cursor.go:380` | `page` | `*page` | `cursor.go:381` | — |
| `elemRef` | `cursor.go:380` | `node` | `*node` | `cursor.go:382` | — |
| `elemRef` | `cursor.go:380` | `index` | `int` | `cursor.go:383` | — |

| 机制 | 坐标 | 事实 |
| --- | --- | --- |
| `Last` | `cursor.go:55` | 条件分支：<br>条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:64）；<br>失败路径：<br>断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:56）；<br>源码顺序：<br>[状态写入] `c.stack = c.stack[:0]`（cursor.go:57） →<br>[主干] `c.bucket.pageNode`(c.bucket.root)（cursor.go:58） →<br>[主干] `ref.count`（cursor.go:60） →<br>[状态写入] `ref.index = ref.count() - 1`（cursor.go:60） →<br>[主干] `c.last`（cursor.go:62） →<br>[主干] `c.keyValue`（cursor.go:63） |
| `Cursor.First` | `cursor.go:31` | 条件分支：<br>条件 `c.stack[len(c.stack)-1].count() == 0`（cursor.go:40）；成立时调用 `c.next`（cursor.go:41）；<br>条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:45）；<br>失败路径：<br>断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:32）；<br>源码顺序：<br>[状态写入] `c.stack = c.stack[:0]`（cursor.go:33） →<br>[主干] `c.bucket.pageNode`(c.bucket.root)（cursor.go:34） →<br>[主干] `c.first`（cursor.go:36） →<br>[主干] `c.keyValue`（cursor.go:44） |
| `elemRef.count` | `cursor.go:395` | 条件分支：<br>条件 `r.node != nil`（cursor.go:396）； |
| `Cursor.Delete` | `cursor.go:135` | 条件分支：<br>条件 `c.bucket.tx.db == nil`（cursor.go:136）；<br>条件 `!c.bucket.Writable()`（cursor.go:138）；成立时调用 `c.bucket.Writable`（cursor.go:138）；<br>条件 `(flags & bucketLeafFlag) != 0`（cursor.go:144）；<br>失败路径：<br>失败返回 `return ErrTxClosed`（cursor.go:137）；<br>失败返回 `return ErrTxNotWritable`（cursor.go:139）；<br>失败返回 `return ErrIncompatibleValue`（cursor.go:145）；<br>源码顺序：<br>[主干] `c.keyValue`（cursor.go:142） →<br>[主干] `c.node`（cursor.go:147） |
| `Cursor.Prev` | `cursor.go:85` | 条件分支：<br>条件 `elem.index > 0`（cursor.go:92）；<br>条件 `len(c.stack) == 0`（cursor.go:100）；<br>条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:107）；<br>循环：<br>`for i := len(c.stack) - 1; i >= 0; i--`（cursor.go:90）；<br>失败路径：<br>断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:86）；<br>源码顺序：<br>[状态写入] `elem.index --`（cursor.go:93） →<br>[状态写入] `c.stack = c.stack[:i]`（cursor.go:96） →<br>[主干] `c.last`（cursor.go:105） →<br>[主干] `c.keyValue`（cursor.go:106） |
| `Cursor.seek` | `cursor.go:154` | 条件分支：<br>条件 `ref.index >= ref.count()`（cursor.go:163）；成立时调用 `ref.count`（cursor.go:163）；<br>失败路径：<br>断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:155）；<br>源码顺序：<br>[状态写入] `c.stack = c.stack[:0]`（cursor.go:158） →<br>[主干] `c.search`(seek, c.bucket.root)（cursor.go:159） →<br>[主干] `c.keyValue`（cursor.go:168） |
| `Cursor.Next` | `cursor.go:73` | 条件分支：<br>条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:76）；<br>失败路径：<br>断言 `_assert(c.bucket.tx.db != nil, "tx closed")`（cursor.go:74）；<br>源码顺序：<br>[主干] `c.next`（cursor.go:75） |
| `Cursor.Seek` | `cursor.go:117` | 条件分支：<br>条件 `ref.index >= ref.count()`（cursor.go:121）；成立时调用 `ref.count`（cursor.go:121）、`c.next`（cursor.go:122）；<br>条件 `k == nil`（cursor.go:125）；<br>条件 `(flags & uint32(bucketLeafFlag)) != 0`（cursor.go:127）；<br>源码顺序：<br>[主干] `c.seek`(seek)（cursor.go:118） |
| `Cursor.last` | `cursor.go:193` | 条件分支：<br>条件 `ref.isLeaf()`（cursor.go:197）；成立时调用 `ref.isLeaf`（cursor.go:197）；<br>条件 `ref.node != nil`（cursor.go:203）；<br>条件 `else`（cursor.go:205）；成立时调用 `ref.page.branchPageElement`(uint16(ref.index))（cursor.go:206）；<br>循环：<br>`for`（cursor.go:194）；<br>源码顺序：<br>[状态写入] `nextRef.index = nextRef.count() - 1`（cursor.go:211） →<br>[状态写入] `c.stack = append(c.stack, nextRef)`（cursor.go:212） |
| `Cursor.next` | `cursor.go:218` | 条件分支：<br>条件 `elem.index < elem.count()-1`（cursor.go:225）；成立时调用 `elem.count`（cursor.go:225）；<br>条件 `i == -1`（cursor.go:233）；<br>条件 `c.stack[len(c.stack)-1].count() == 0`（cursor.go:244）；<br>循环：<br>`for`（cursor.go:219）；<br>`for i = len(c.stack) - 1; i >= 0; i--`（cursor.go:223）；<br>源码顺序：<br>[状态写入] `elem.index ++`（cursor.go:226） →<br>[状态写入] `c.stack = c.stack[:i+1]`（cursor.go:239） |
| `Cursor.first` | `cursor.go:172` | 条件分支：<br>条件 `ref.isLeaf()`（cursor.go:176）；成立时调用 `ref.isLeaf`（cursor.go:176）；<br>条件 `ref.node != nil`（cursor.go:182）；<br>条件 `else`（cursor.go:184）；成立时调用 `ref.page.branchPageElement`(uint16(ref.index))（cursor.go:185）；<br>循环：<br>`for`（cursor.go:173）；<br>源码顺序：<br>[状态写入] `c.stack = append(c.stack, elemRef{page: p, node: n, index: 0})`（cursor.go:188） |
| `Cursor.keyValue` | `cursor.go:340` | 条件分支：<br>条件 `ref.count() == 0 \|\| ref.index >= ref.count()`（cursor.go:342）；成立时调用 `ref.count`（cursor.go:342）；<br>条件 `ref.node != nil`（cursor.go:347）；<br>源码顺序：<br>[主干] `ref.page.leafPageElement`(uint16(ref.index))（cursor.go:353） →<br>[主干] `elem.key`（cursor.go:354） →<br>[主干] `elem.value`（cursor.go:354） |
| `Cursor.search` | `cursor.go:253` | 条件分支：<br>条件 `p != nil && (p.flags&(branchPageFlag\|leafPageFlag)) == 0`（cursor.go:255）；成立时调用 `fmt.Sprintf`("invalid page type: %d: %x", p.id, p.flags)（cursor.go:256）；<br>条件 `e.isLeaf()`（cursor.go:262）；成立时调用 `e.isLeaf`（cursor.go:262）、`c.nsearch`(key)（cursor.go:263）；<br>条件 `n != nil`（cursor.go:267）；成立时调用 `c.searchNode`(key, n)（cursor.go:268）；<br>失败路径：<br>失败返回 `panic(fmt.Sprintf("invalid page type: %d: %x", p.id, p.flags))`（cursor.go:256）；<br>源码顺序：<br>[主干] `c.bucket.pageNode`(pgid)（cursor.go:254） →<br>[状态写入] `c.stack = append(c.stack, e)`（cursor.go:259） →<br>[主干] `c.searchPage`(key, p)（cursor.go:271） |
| `Cursor.node` | `cursor.go:358` | 条件分支：<br>条件 `ref.node != nil && ref.isLeaf()`（cursor.go:362）；成立时调用 `ref.isLeaf`（cursor.go:362）；<br>条件 `n == nil`（cursor.go:368）；成立时调用 `c.bucket.node`(c.stack[0].page.id, nil)（cursor.go:369）；<br>条件 `_, ref := range c.stack[:len(c.stack)-1]`（cursor.go:371）；<br>循环：<br>`for _, ref := range c.stack[:len(c.stack)-1]`（cursor.go:371）；<br>失败路径：<br>断言 `_assert(len(c.stack) > 0, "accessing a node with a zero-length cursor stack")`（cursor.go:359）；<br>断言 `_assert(!n.isLeaf, "expected branch node")`（cursor.go:372）；<br>断言 `_assert(n.isLeaf, "expected leaf node")`（cursor.go:375）； |
| `Cursor.searchPage` | `cursor.go:294` | 条件分支：<br>条件 `!exact && index > 0`（cursor.go:308）；<br>嵌套块内调用 `bytes.Compare`（cursor.go:302）；<br>源码顺序：<br>[主干] `p.branchPageElements`（cursor.go:296） →<br>[主干] `sort.Search`（cursor.go:299） →<br>[状态写入] `c.stack[len(c.stack)-1].index = index`（cursor.go:311） →<br>[主干] `c.search`(key, inodes[index].pgid)（cursor.go:314） |
| `Cursor.nsearch` | `cursor.go:318` | 条件分支：<br>条件 `n != nil`（cursor.go:323）；成立时调用 `sort.Search`（cursor.go:324）、`bytes.Compare`(n.inodes[i].key, key)（cursor.go:325）；<br>嵌套块内调用 `bytes.Compare`（cursor.go:334）；<br>源码顺序：<br>[状态写入] `e.index = index`（cursor.go:327） →<br>[主干] `p.leafPageElements`（cursor.go:332） →<br>[主干] `sort.Search`（cursor.go:333） |
| `Cursor.searchNode` | `cursor.go:274` | 条件分支：<br>条件 `!exact && index > 0`（cursor.go:285）；<br>嵌套块内调用 `bytes.Compare`（cursor.go:279）；<br>源码顺序：<br>[主干] `sort.Search`（cursor.go:276） →<br>[状态写入] `c.stack[len(c.stack)-1].index = index`（cursor.go:288） →<br>[主干] `c.search`(key, n.inodes[index].pgid)（cursor.go:291） |

## 4.6 模块版图

第4章覆盖 1 个包（bolt）中的 2 个核心单元、331 行实现；所在包规模是 `bolt`（4,541 行）。（所选单元所在 1 个文件共 400 行；所选单元的实现行合计 331，不含注释与空行，逐单元行数见类型表。）

核心单元集中在 `Cursor`、`elemRef`；没有记录项目内包依赖；被项目内包 `cmd/bolt` 依赖；第4章标准库/第三方导入包括 `unsafe`、`fmt`、`os`，不计入项目内耦合。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 23 | 4,541 | Package bolt implements a low-level key/value store in pure Go. |
<!-- /generated -->

## 4.7 核心类型

下表按行数列出本章选入的 2 个类型，规模按所选单元计（第4章）。

### 4.7.1 `bolt`

`bolt` 的类型族以 `Cursor`、`elemRef` 为先导；

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `Cursor` | 314 | 7 | Cursor represents an iterator that can traverse over all key/value pairs in a bucket in sorted order. |
| `elemRef` | 17 | 0 | elemRef represents a reference to an element on a given page/node. |
<!-- /generated -->

## 4.8 关键 API 与源码坐标

<!-- generated:api -->

本章范围内共 7 个公开入口，分布在 1 个类型或函数中（全章 2 个单元，其中 1 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §4.8.3。

- `Cursor.Bucket()` — `cursor.go:24`
- `Cursor.Delete()` — `cursor.go:135`
- `Cursor.First()` — `cursor.go:31`
- `Cursor.Last()` — `cursor.go:55`
- `Cursor.Next()` — `cursor.go:73`
- `Cursor.Prev()` — `cursor.go:85`
<!-- /generated -->

### 4.8.1 公开单元分类

<!-- generated:type-list -->

公开入口数列与 §4.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `bolt` | 2 | 0 | 0 | 7 |
<!-- /generated -->

### 4.8.2 逐类导读

第4章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。

开始逐类阅读前，先看第4章的包级依赖方向。同包相邻类型可顺带对照。

- **`Cursor`**（类型，`bolt`）。规模：314 行、7 个公开方法，占包实现 7%，本章规模第 1。
- **`elemRef`**（类型，`bolt`）。规模：17 行、0 个公开方法，占包实现 0%，本章规模第 2。

### 4.8.3 源码坐标明细

<!-- generated:coords -->

本章范围内共 7 个公开入口，下表全部列出 7 项入口与源码坐标。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `Cursor.Bucket()` | `cursor.go:24` | Bucket returns the bucket that this cursor was created from |
| `Cursor.Delete()` | `cursor.go:135` | Delete removes the current key/value under the cursor from the bucket |
| `Cursor.First()` | `cursor.go:31` | First moves the cursor to the first item in the bucket and returns its key and value |
| `Cursor.Last()` | `cursor.go:55` | Last moves the cursor to the last item in the bucket and returns its key and value |
| `Cursor.Next()` | `cursor.go:73` | Next moves the cursor to the next item in the bucket and returns its key and value |
| `Cursor.Prev()` | `cursor.go:85` | Prev moves the cursor to the previous item in the bucket and returns its key and value |
| `Cursor.Seek()` | `cursor.go:117` | Seek moves the cursor to a given key and returns it |
<!-- /generated -->

#### 4.8.3.1 实质单元索引

<!-- generated:units -->

第4章公开的实质单元共 1 个，逐项列出名称与源码坐标。

```text
<!-- 围栏 ch-4:Cursor-e133768c -->
`Cursor`（`bolt`，type） — `cursor.go:18`
```
<!-- /generated -->

### 4.8.4 失败路径

<!-- generated:failure -->

本章源码切片来自 `bolt` 1 个包共 12 条失败入口（panic 1 条、assert 8 条、error 3 条）。可恢复的错误返回见机制事实表。下表全部列出。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `assert` | assert | tx closed | `cursor.go:32` |
| `assert` | assert | tx closed | `cursor.go:56` |
| `assert` | assert | tx closed | `cursor.go:74` |
| `assert` | assert | tx closed | `cursor.go:86` |
| `error` | error | ErrTxClosed | `cursor.go:137` |
| `error` | error | ErrTxNotWritable | `cursor.go:139` |
| `error` | error | ErrIncompatibleValue | `cursor.go:145` |
| `assert` | assert | tx closed | `cursor.go:155` |
| `panic` | panic | invalid page type: %d: %x | `cursor.go:256` |
| `assert` | assert | accessing a node with a zero-length cursor stack | `cursor.go:359` |
| `assert` | assert | expected branch node | `cursor.go:372` |
| `assert` | assert | expected leaf node | `cursor.go:375` |
<!-- /generated -->

### 4.8.5 调用路径

<!-- generated:paths -->

本章源码清单共记录 40 条调用路径（其中可解析 40 条）：按入口→落点去重并剔除异常工厂与纯工具类终点后保留 33 条（剔除 7 条，含重复组合与静态解析中断）；下表按跳数降序列出 20 条，另有 13 条未列。
第4章按跳数降序下表最多列出 20 行，其余 13 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `Next` · `cursor.go:73` | `DB.page` · `db.go:792` | 5 | `db.go:792` | `Cursor.next`（`cursor.go:75`） → `Cursor.first`（`cursor.go:240`） → `Bucket.pageNode`（`cursor.go:187`） |
| `Seek` · `cursor.go:117` | `DB.page` · `db.go:792` | 5 | `db.go:792` | `Cursor.next`（`cursor.go:122`） → `Cursor.first`（`cursor.go:240`） → `Bucket.pageNode`（`cursor.go:187`） |
| `Prev` · `cursor.go:85` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.last`（`cursor.go:105`） → `Bucket.pageNode`（`cursor.go:208`） → `Tx.page`（`bucket.go:726`） |
| `next` · `cursor.go:218` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.first`（`cursor.go:240`） → `Bucket.pageNode`（`cursor.go:187`） → `Tx.page`（`bucket.go:726`） |
| `searchNode` · `cursor.go:274` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.search`（`cursor.go:291`） → `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `searchPage` · `cursor.go:294` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.search`（`cursor.go:314`） → `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `seek` · `cursor.go:154` | `DB.page` · `db.go:792` | 4 | `db.go:792` | `Cursor.search`（`cursor.go:159`） → `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `First` · `cursor.go:31` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:34`） → `Tx.page`（`bucket.go:726`） |
| `search` · `cursor.go:253` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:254`） → `Tx.page`（`bucket.go:726`） |
| `Last` · `cursor.go:55` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:58`） → `Tx.page`（`bucket.go:726`） |
| `first` · `cursor.go:172` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:187`） → `Tx.page`（`bucket.go:726`） |
| `last` · `cursor.go:193` | `DB.page` · `db.go:792` | 3 | `db.go:792` | `Bucket.pageNode`（`cursor.go:208`） → `Tx.page`（`bucket.go:726`） |
| `Delete` · `cursor.go:135` | `_assert` · `db.go:1025` | 2 | `db.go:1025` | `Cursor.node`（`cursor.go:147`） |
| `Seek` · `cursor.go:117` | `_assert` · `db.go:1025` | 2 | `db.go:1025` | `Cursor.seek`（`cursor.go:118`） |
| `search` · `cursor.go:253` | `page.branchPageElements` · `page.go:77` | 2 | `page.go:77` | `Cursor.searchPage`（`cursor.go:271`） |
| `node` · `cursor.go:358` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `Delete` · `cursor.go:135` | `Bucket.Writable` · `bucket.go:82` | 1 | `bucket.go:82` | — |
| `Delete` · `cursor.go:135` | `Cursor.keyValue` · `cursor.go:340` | 1 | `cursor.go:340` | — |
| `First` · `cursor.go:31` | `_assert` · `db.go:1025` | 1 | `db.go:1025` | — |
| `First` · `cursor.go:31` | `Cursor.keyValue` · `cursor.go:340` | 1 | `cursor.go:340` | — |
<!-- /generated -->

### 4.8.6 不变量

<!-- generated:invariants -->

本章源码切片来自 `bolt` 1 个包共 1 条不变量（注释 1 条）。注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`cursor.go:16` 是命中的一例）：
第4章下表只列检测到的条目，并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `You must reposition your cursor after mutating data.` | `cursor.go:16` |
<!-- /generated -->

## 4.9 阅读路径


1. 先读 `bolt` 的包入口说明与 `elemRef`，建立第4章的职责边界。2. 再读 `elemRef` 的内部实现，确认字段职责、参数约束与项目内/外部依赖边界。
  3. 最后按 §4.7 的类型表与后续章节补读 `bolt` 的其余实现，关注容量与失败路径。

第4章跨章衔接详见第5章《bolt｜node、page：基础支撑》。

## 4.10 依赖方向

第4章覆盖包的包级依赖清单与第1章一致；第4章涉及的包依赖如下：

- 第4章 `bolt`：项目内出边 0 条（无）；

## 4.11 常见误区

- **误区**（第4章）：把 0 个公开入口的 `elemRef` 当成没有实现的占位单元。
**为什么**：`elemRef` 仍有 17 行、声明于 cursor.go:380；第4章的类型表与调用路径表共 3 处引用它，它承担的是包内协作而非对外 API。

- **误区**（第4章）：把 `bolt` 的 4,541 行当成 `elemRef` 一个单元的实现量。
**为什么**：`elemRef` 只占包行数的 0%（17 行）；第4章另有 1 个候选单元，全包共 23 个生产文件。最大文件 `db.go` 为 1,037 行。

## 4.12 术语对照

第4章出现的专业术语与书末术语表的对应关系：

- **bolt**（第4章）：第 1、2、3、4、5 章主责源码包，包含 23 个生产文件、4,541 行实现。清单列出 11 个公开单元、58 个公开入口（[术语表](back/glossary.md)）。
- **Bucket**（第4章）：第2章涉及的类型 `Bucket`。定义于 `bucket.go:36`，实现行 593 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **bucket**（第4章）：第2章涉及的类型 `bucket`。定义于 `bucket.go:56`，实现行 4 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **Cursor**（第4章）：第4章涉及的类型 `Cursor`。定义于 `cursor.go:18`，实现行 314 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **elemRef**（第4章）：第4章涉及的类型 `elemRef`。定义于 `cursor.go:380`，实现行 17 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **node**（第4章）：第5章涉及的类型 `node`。定义于 `node.go:11`，实现行 495 行（不含注释与空行）（[术语表](back/glossary.md)）。
- **page**（第4章）：第5章涉及的类型 `page`。定义于 `page.go:30`，实现行 45 行（不含注释与空行）；源码未附注释，按声明为类型，45 行、0 个公开入口（[术语表](back/glossary.md)）。
- **branchPageElement**（第4章）：第5章涉及的类型 `branchPageElement`。定义于 `page.go:97`，实现行 9 行（不含注释与空行）（[术语表](back/glossary.md)）。

## 4.13 回顾与导航

### 4.13.1 本章小结

本章覆盖 1 个包中的 2 个核心单元，主干为 `bolt`；核心单元包括 `Cursor`（type）、`elemRef`（包内 type）；主路径围绕机制 `Last`（`cursor.go:55`） 展开。规模上，
所属包 `bolt` 的规模与 `elemRef` 的实现行见 §4.7；主机制 `Last` 的入口、主干与落点见关键流程节。依赖与入口坐标见 §4.8。

### 4.13.2 延伸思考

**1. 🟢★ 沿 `Next`（`cursor.go:73`）到 `DB.page`（`db.go:792`）的调用：写出每一跳的调用点与调用终点坐标，并指出哪一跳改变了状态或进入了条件分支。**

> 提示：先打开 `cursor.go:73`。逐步核对每跳调用点是否伴随赋值或条件判断。
> 回顾：§4.8 的调用路径表

**2. 🟢★★ `elemRef` 的公开方法列为 0（cursor.go:380）：它从 `Cursor` 的哪些路径被调用，又为什么不算公开 API？**

> 提示：在 §4.7 类型表找到 `elemRef` 的职责列（公开方法列为 0）。打开声明坐标 cursor.go:380，再对照 §4.8 的入口表确认它作为包内类型/标识符的边界。
> 回顾：§4.7 的 `elemRef` 行

**3. 🔵★★★ 以 `Cursor`（cursor.go:18）与 `elemRef`（cursor.go:380）为对照：对照 §4.7 类型表的行数、公开方法与职责列，说明它们在 `bolt` 中各自负责什么，并用一个调用点给出调用方向。**

> 提示：先看 §4.7 类型表这两行的公开方法与职责列，再打开 cursor.go:18 核对谁调用谁。
> 回顾：§4.7 的 `Cursor` 行

**4. 🟠★★★★ `Cursor` 的入口包括 `Bucket`、`Delete`、`First`、`Last`：挑一个入口，对照 §4.8 的入口坐标表写出它的源码坐标，并沿调用路径说明它读取和写回哪些状态。**

> 提示：入口坐标列在 §4.8；先确认 `Cursor` 的声明行，再沿调用路径核对状态变化。
> 回顾：§4.8 的 `Cursor` 入口

### 4.13.3 阅读检查清单

第4章给出 5 条自查项，逐条确认后再进入下一章。

1. `elemRef`（cursor.go:380）的公开方法列为 0；沿 `bolt` 的调用路径说明它承担的内部协作，并给出一个调用点坐标。

2. `bolt` 没有项目内依赖，外部/标准库导入（如 `unsafe`）在 §4.10 依赖方向一节单列。改动 `elemRef` 的内部调用入口时，为什么外部导入仍要核对？请指出 §4.10 依赖方向一节中的一个外部包，
  并说明它不参与反向依赖统计。

3. 对照 §4.8 的失败路径与不变量附录，各举一例：写出失败入口与不变量的坐标，说明二者是否来自 `elemRef` 的同一个公开入口。

4. 在 `elemRef`（cursor.go:380）的声明处。对照 §4.7 类型表说明它公开方法列为 0 的职责边界。

5. 在 `cursor.go:32` 处对照 §4.8 的失败路径表核对失败入口的触发条件，并指出它由哪个入口传播、返回什么错误。

### 4.13.4 跨章索引

<!-- generated:cross-index -->

第4章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《bolt｜DB、freelist：基础支撑》、第2章《bolt｜Bucket、BucketStats：基础支撑》、第3章《bolt｜Tx、TxStats：基础支撑》、第4章《bolt｜Cursor、elemRef：基础支撑》、第5章《bolt｜node、page：基础支撑》 |
| `cmd/bolt` | 第6章《cmd/bolt：PageCommand 的入口路由》 |
<!-- /generated -->

### 4.13.5 延展阅读

- 读完第4章后，详见第5章《bolt｜node、page：基础支撑》。对照本章的调用终点查看下一层的实现与边界。
