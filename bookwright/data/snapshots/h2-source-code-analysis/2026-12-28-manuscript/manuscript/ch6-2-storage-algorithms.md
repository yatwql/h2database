> **本章导读**: 本章继续第 6 章的算法主线，聚焦 MVStore 的自动维护体系：Chunk 的压缩整理、LIRS 缓存替换、空闲空间的分配与回收，以及 MVStore 的自动平衡机制。这些算法决定了存储引擎在长时间运行下的写入吞吐与空间利用率。

> **本文件内容**：本篇承接 6.1-6.3 的 B-Tree、Copy-on-Write 与 MVCC 基础，转入第6章的存储算法部分：Chunk 压缩整理（6.4）、LIRS 缓存替换（6.5）、磁盘空间管理（6.6）和 MVStore 平衡（6.7）。关注点从”页面和版本如何在内存中组织”转为”这些页面如何落盘、缓存、回收并保持树结构稳定”。完整算法索引见 ch6-1 开头的索引表。
{{glossary_ref_part}}
> **章节要点**:
> - 解释 Chunk 的 append-only 写入与定期 compact 如何在写入性能与空间利用率之间取舍
> - 说明 LIRS 如何用近期访问与频繁访问两级历史抵抗扫描污染
> - 描述 Free Space 的空间位图如何回收页面并再次分配
> - 说出 MVStore 自动平衡在长时间运行中的作用

## 6.8 Chunk 压缩整理

### 6.4.1 核心描述

MVStore 采用 **append-only** 写入策略，新数据不断追加到文件末尾。随着时间推移，文件会产生碎片——部分 Chunk 中的数据已经变成垃圾（dead pages）。压缩整理负责回收这些空间，控制文件大小。Chunk 的生命周期管理详见第9章《持久化引擎深度解析》。

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#logStructured`)
> 描述了 Log Structured 存储的设计动机：小随机写入合并为大连续写操作。

**Chunk 的概念：**

Chunk 是 MVStore 中磁盘空间分配的基本单位。每个 Chunk 包含一组连续写入的页面及其元数据。

```text
<!-- 围栏 ch6-2:Chunk-76eab6bd -->
Chunk 元数据（mvstore/Chunk.java:26-）:
  ├── id: long                // Chunk 的唯一标识
  ├── block: long             // 在文件中的起始块号
  ├── len: int                // 占用的块数
  ├── pageCount: int          // 包含的页面数
  ├── pageCountLive: int      // 存活页面数
  ├── maxLen: long            // 数据区域最大长度
  ├── maxLenLive: long        // 存活数据长度
  ├── metaRootPos: long       // Meta map 根位置
  ├── blockSize: short        // Chunk 所属的存储块大小
  ├── version: int            // Chunk 版本号
  ├── time: long              // 创建时间
  ├── occupation: float       // 填充率 (live/max)
  └── layout: String          // 页面布局描述
```

**Chunk 生命周期：**

```text
<!-- 围栏 ch6-2:Created-53dbfcf9 -->
  Created → Serialized → Allocated → Saved → Live → Rewritable → Dead → Collected
      │           │            │        │       │        │          │        │
      │           │            │        │       │        │          │        │
      ▼           ▼            ▼        ▼       ▼        ▼          ▼        ▼
  创建Chunk  序列化页面    分配磁盘块   写入磁盘  正常使用  可被覆写   死亡   空间回收
  元数据                   (FreeSpace                    (内容已重写            (free
                           BitSet 分配)                  到新 Chunk)             空间)

  关键状态说明：
    Live:       Chunk 中的页面正在被正常使用
    Rewritable: Chunk 中的存活页面已被重写到新 Chunk，空间可回收
    Dead:       所有页面均已死亡，等待空间回收
    Collected:  空间已被标记为空闲
```

**两阶段压缩算法：**

压缩分两个相位，`MVStore.compact()` 先跑 Phase 1 再调 Phase 2，两者的阈值都来自配置：

**Phase 1：重写低填充率的 Chunk（回收内部碎片）**

1. 扫描所有 Chunk，收集填充率低于 `thresholdFillRate` 的那些。默认阈值 `thresholdFillRate = (int) (80 * 1024 / 1024) = 80%`，即填充率低于 80% 的 Chunk 进入整理范围。
2. 对每个选中的 Chunk，遍历它的页面，把每个存活页面写入新的 Chunk，同时更新映射关系。
3. 标记旧 Chunk 为 rewritable，写入新 Chunk，然后更新元数据映射。

**Phase 2：搬走文件前部的 Chunk（回收外部碎片）**

1. 收集文件前部需要移动的 Chunk，按 `getMovePriority` 从高到低排序。
2. 对每个高优先级的 Chunk，把它的存活页面重写到文件末尾或空闲区域，并更新元数据。
3. 检查文件末尾是否形成连续空闲区域；足够大时 `truncate` 文件。

两个相位作用在同一张布局图上（如图 6-24 所示）。分工可以从阈值看出来：Phase 1 只看单个 Chunk 的填充率。能合并零碎页却不改变 Chunk 的物理位置；Phase 2 只看位置，把挡在前面的 Chunk 搬到尾部，好让文件尾可以被截短。

### 6.4.2 Chunk 在文件中的布局（压缩前）

**图 6-24: Chunk 在文件中的布局（压缩前）**

![图 6-24: Chunk 在文件中的布局·压缩前·](assets/diagrams/fig-6-24.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-24 -->
<!-- 示意：MVStore 文件的分块布局与 Chunk 内的 live/dead 页面（块号与填充率为示例） -->
MVStore 文件的物理布局：

  ┌──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┐
  │ Hdr  │ Chk1 │ Chk2 │ Chk3 │ Chk4 │ Chk5 │ Chk6 │ Chk7 │ Chk8 │ FREE │ FREE │
  │      │      │      │      │      │      │      │      │      │      │      │
  └──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┘
    0      1      5      10     20     30     35     40     45     50     55
                       ↑                     ↑                    ↑
                    填充率 30%             填充率 45%           空闲区域

  每个 Chunk 的详细信息：

  Chunk 1 (blocks 1-4):  填充率 90%  ── 高质量，不需要压缩
  Chunk 2 (blocks 5-9):  填充率 30%  ── 大量死亡页面，需要 Phase 1 压缩
  Chunk 3 (blocks 10-19): 填充率 85%  ── 高质量
  Chunk 4 (blocks 20-29): 填充率 45%  ── 中等碎片，需要 Phase 1 压缩
  Chunk 5 (blocks 30-34): 填充率 95%  ── 高质量
  Chunk 6 (blocks 35-39): 填充率 40%  ── 需要 Phase 1 压缩
  Chunk 7 (blocks 40-44): 填充率 20%  ── 低填充率，高压缩优先级
  Chunk 8 (blocks 45-49): 填充率 50%  ── 中等碎片
  FreeSpaceBitSet (blocks 50-55): 空闲区域

  Chunk 内部结构（以 Chunk 2 为例）：

  Chunk 2 (blocks 5-9):
    ┌─────────┬─────────┬─────────┬─────────┬─────────┐
    │  Meta   │ Page 1  │ Page 2  │ Page 3  │ Page 4  │
    │  (header)│  [dead] │  [live] │  [live] │  [dead]│
    └─────────┴─────────┴─────────┴─────────┴─────────┘
      block 5   block 6   block 7   block 8   block 9

    说明：
      - Page 1 和 Page 4 已被覆盖（旧版本），标记为 dead
      - Page 2 和 Page 3 仍在被使用，标记为 live
      - 填充率 = 存活数据 / 总数据 = 2/4 = 50%
```

**Chunk 的存活页面追踪机制：**

```text
<!-- 围栏 ch6-2:Chunk-b3b6b62e -->
每个 Chunk 维护存活页面计数（pageCountLive）来追踪碎片程度：

Chunk 元数据中的关键字段:
  ┌────────────────────────────────────────────┐
  │ Chunk@1234                                 │
  │                                            │
  │ pageCount: 100       (总页面数)            │
  │ pageCountLive: 35    (存活页面数)          │
  │ maxLen: 409600       (数据区最大长度)      │
  │ maxLenLive: 143360   (存活数据长度)        │
  │                                            │
  │ occupation = maxLenLive / maxLen           │
  │            = 143360 / 409600               │
  │            = 35% ← 低于 80% 阈值           │
  └────────────────────────────────────────────┘

页面死亡的条件:
  1. 该页面被新版本覆盖（COW 创建了新页面）
  2. 对应的键被删除
  3. Chunk 标记为 rewritable 后原页面自动死亡

存活页面的追踪:
  compact() 阶段扫描 Chunk 中所有页面
  对每个页面检查 meta map 中的最新引用
  如果最新引用指向其他 Chunk → 本 Chunk 中的页面死亡
  如果最新引用仍指向本 Chunk → 页面存活

  - 每次 COW 写入时（页面被覆盖）
  - 每次 pageCountLive 变化时更新元数据
  - compact() 前重新计算准确值
```

存活页面是写入时记帐的，不是事后统计出来的。新页记在 `Chunk.accountForWrittenPage()`（`Chunk.java:529`）。页面被新版本取代时，那个位也会翻起来。
位翻由 `Chunk.accountForRemovedPage()` 负责（`Chunk.java:558`）。`pageCountLive` 随之减一。填充率则由 `Chunk.getFillRate()` 算出（`Chunk.java:295`）。它取的是 `maxLenLive` 与 `maxLen` 的比值。
上面那些百分比就是这两个字段相除的结果。

### 6.4.3 Phase 1 压缩——重写低填充率 Chunk

如图 6-25 所示，压缩的第一阶段：扫描出填充率低于 80% 的 Chunk，把仍然存活的条目搬到新 Chunk。


**图 6-25: Phase 1 压缩——重写低填充率 Chunk**

![图 6-25: Phase 1 压缩——重写低填充率 Chunk](assets/diagrams/fig-6-25.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-25 -->
<!-- 示意：Phase 1 压缩的三步：挑低填充率 Chunk、搬存活页、旧 Chunk 标记 rewritable -->
Phase 1 压缩过程：

  步骤 1: 识别低填充率 Chunk（填充率 < 80%）

    Chunk 列表扫描结果:
      Chk1 (90%)  ── 跳过
      Chk2 (30%)  ── 选中 ✓
      Chk3 (85%)  ── 跳过
      Chk4 (45%)  ── 选中 ✓
      Chk5 (95%)  ── 跳过
      Chk6 (40%)  ── 选中 ✓
      Chk7 (20%)  ── 选中 ✓
      Chk8 (50%)  ── 选中 ✓

  步骤 2: 重写存活页面到新 Chunk

    选中 Chunk 的存活页面:
      Chk2  → Page 2, Page 3  (2 页)
      Chk4  → Page 1, Page 4  (2 页)
      Chk6  → Page 3, Page 5  (2 页)
      Chk7  → Page 2          (1 页)
      Chk8  → Page 1, Page 6  (2 页)
                                          ──────────
      总共: 9 个存活页面

    新 Chunk (Chk9) 在文件末尾创建:
      ┌──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┐
      │ ...  │ Chk9 │                                                     │
      │      │ [9 pages live, compacted from Chk2/4/6/7/8]                │
      └──────┴──────────────────────────────────────────────────────────────┘

  步骤 3: 更新元数据

    Page 映射更新:
      Page 2 (old@Chk2) → Page 2 (new@Chk9)
      Page 3 (old@Chk2) → Page 3 (new@Chk9)
      ...

    旧 Chunk 标记为 rewritable:
      Chk2:  rewritable = true
      Chk4:  rewritable = true
      Chk6:  rewritable = true
      Chk7:  rewritable = true
      Chk8:  rewritable = true

  压缩后的文件布局：

  ┌──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┐
  │ Hdr  │ Chk1 │ Chk2 │ Chk3 │ Chk4 │ Chk5 │ Chk6 │ Chk7 │ Chk8 │ Chk9 │ FREE │
  │      │      │[REWR]│      │[REWR]│      │[REWR]│[REWR]│[REWR]│ (new)│      │
  └──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┘

  结果：
    - Chk2/4/6/7/8 标注为 rewritable，空间可回收
    - Chk9 包含所有存活页面，填充率接近 100%
    - 文件大小不变（Chk9 追加，旧 Chunk 未释放）
```

**Phase 1 压缩的阈值选择逻辑：**

```text
<!-- 围栏 ch6-2:thresholdFillRate-fa15d92f -->
thresholdFillRate = 80% 的选择理由：

填充率阈值对压缩行为的影响：

  阈值过低 (如 50%)：
    ┌────────────────────────────────────────────────────┐
    │ 优点: 压缩频率低，I/O 开销小                       │
    │ 缺点: 文件膨胀快，碎片容忍度高                     │
    │ 适用: 写入量大、读取少的场景                       │
    └────────────────────────────────────────────────────┘

  阈值过高 (如 95%)：
    ┌────────────────────────────────────────────────────┐
    │ 优点: 文件始终保持紧凑，空间利用率高               │
    │ 缺点: 压缩频繁，I/O 开销大                         │
    │ 适用: 读取多、磁盘空间有限的场景                   │
    └────────────────────────────────────────────────────┘

  默认 80% 的权衡分析:
    · 文件最大额外空间: (1/0.8 - 1) = 25%
    · 每次压缩回收空间: ~20-40% 的文件大小
    · 压缩触发频率: 每写入 4-5 MB 触发一次 (典型负载)
    · I/O 放大: 每次压缩读取 20-30% 的文件数据

  实际效果:
    Chunk 填充率分布 (典型负载运行 1 小时后):
      90-100%:  45% 的 Chunk  (高质量)
      80-90%:   30% 的 Chunk  (接近阈值)
      50-80%:   15% 的 Chunk  (需要压缩)
      <50%:     10% 的 Chunk  (高优先级压缩)

    compact() 扫描所有 Chunk, 选择填充率 < 80% 的
    按填充率从低到高排序, 优先处理碎片最严重的
    每次 compact 最多处理 maxWriteSize 的数据
```

**压缩触发的判据（碎片率与 isFragmented）：**

```text
<!-- 围栏 ch6-2:Phase-8eb39159 -->
<!-- 示意：碎片率与压缩动作的对应关系，以及 isFragmented() 背后的 4 位失败寄存器 -->
碎片率计算:
  碎片率 = 1 - (最大连续空闲块 / 总空闲块数)

  压缩前:
    空闲块分布: 2, 3, 1, 4, 2, 3 (多个小块)
    总空闲 = 15 块, 最大连续 = 4 块
    碎片率 = 1 - 4/15 = 73%

  压缩后:
    空闲块分布: 9 (单个大块)
    总空闲 = 9 块 (文件已截断), 最大连续 = 9 块
    碎片率 = 1 - 9/9 = 0%

  碎片率与压缩优先级的关系:

    碎片率               需要采取的压缩动作
    ────────────────────────────────────────────
    0-20%                不需要压缩
    20-40%               观察，暂不压缩
    40-60%               Phase 1 压缩 (回收低填充率 Chunk)
    60-80%               Phase 2 压缩 (移动孤岛 Chunk)
    80-100%              紧急压缩 (严重影响分配)

    isFragmented() 使用 4 位 failureFlags 寄存器
    当最近 4 次 allocate 中 >= 2 次失败时返回 true
    这对应碎片率约 > 60% 的状态
```

相位一跨两个类，一圈走完。`FileStore.compact()` 先看整文件的填充率。低了才进 `rewriteChunks()`。逐个候选问的是 `Chunk.getFillRate()`，
超过目标值就跳过。入选还要 `Chunk.isRewritable()` 为真（`FileStore.java:1914`）。挑中的按填充率与版本新旧算 `collectPriority`，进优先队列。两个相位交替跑，收口那一层在 `RandomAccessStore.java:484` 的循环里。

### 6.4.4 Phase 2 压缩——移动 Chunk + 截断文件

如图 6-26 所示，第二阶段：先按移动优先级（FreeSpaceBitSet.getMovePriority）挑出要搬走的 Chunk 重写。再把末尾连续的空闲区截断。


**图 6-26: Phase 2 压缩——移动 Chunk + 截断文件**

![图 6-26: Phase 2 压缩——移动 Chunk + 截断文件](assets/diagrams/fig-6-26.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-26 -->
<!-- 示意：Phase 2 的四步——算移动优先级、挑要移动的 Chunk、重写、截断文件（块号与优先级为示例） -->
Phase 2 压缩过程：

  步骤 1: 计算移动优先级（getMovePriority）

    文件中的空闲区域示意:
      blocks:  0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16 17 18 19 20
               ██ ██ ██ ░░ ░░ ██ ██ ░░ ░░ ░░ ██ ██ ██ ██ ░░ ░░ ░░ ░░ ░░ ░░ ░░
               [  Chk1  ]    [Chk2 ]   [     Chk3    ]      [    FREESPACE    ]

      优先级计算（FreeSpaceBitSet.getMovePriority）:
        Chk1: occupied=3, freeBefore=0, freeAfter=2
              priority = 3*1000/(0+2+1) = 1000   ← 高优先级

        Chk2: occupied=2, freeBefore=2, freeAfter=3
              priority = 2*1000/(2+3+1) = 333     ← 中等优先级

        Chk3: occupied=4, freeBefore=3, freeAfter=7
              priority = 4*1000/(3+7+1) = 363     ← 中等优先级

    被大片空闲区域包围的小块 Chunk → 高优先级

  步骤 2: 选择需要移动的 Chunk（findChunksToMove）

    按优先级排序:
      Chk1 (priority=1000) → 选中
      Chk3 (priority=363)  → 选中
      Chk2 (priority=333)  → 选中

    移动大小限制: moveSize = 总块数的 1/4

  步骤 3: 重写选中的 Chunk

    Chk1 → 重写到 Chk9 之后（文件前部空闲区域中的新位置）
    Chk3 → 重写到 Chk1 原位置附近
    Chk2 → 重写到文件末尾

    新布局:
      blocks:  0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16 17 18 19 20
               ██ ██ ██ ██ ██ ██ ██ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░
               [  Chk1' ]   [Chk3']   [     FREE (原 Chk1+Chk2+部分Chk3)       ]

  步骤 4: 截断文件

    检查文件末尾:
      blocks 14-20 全部空闲且连续 → 可以 truncate

    截断后:
      blocks:  0  1  2  3  4  5  6  7  8  9 10 11 12 13
               ██ ██ ██ ██ ██ ██ ██ ██ ██ ██ ██ ██ ██ ██
               [  Chk1' ]   [Chk3']   [ 可继续写入   ]

    文件大小减少约 35%！

  注意事项：
    - Phase 2 可能暂时增加文件大小（重写过程中新旧 Chunk 并存）
    - truncate 只有在尾部连续空闲时才有效
    - 频繁的 Phase 2 压缩会引发大量 I/O，所以仅在碎片严重时触发
```

相位二自己分三层，逐层收窄。第一层在 `RandomAccessStore.compactMoveChunks()`。它在锁内判一次整文件填充率（`RandomAccessStore.java:504`）。第二层 `findChunksToMove()` 求可搬的块数上限。
排序用 `FreeSpaceBitSet.getMovePriority()`。算式在 `FreeSpaceBitSet.java:262`。截短另立一道：`RandomAccessStore.shrinkStoreIfPossible()`。
省下的比例不到阈值就原样留着（`RandomAccessStore.java:726`）。

### 6.4.5 FreeSpaceBitSet 状态转换

释放一段空间就是把对应位清零，并用断言挡住重复释放：

```java
// FreeSpaceBitSet.java:196-202
    public void free(long pos, int length) {
        int start = getBlock(pos);
        int blocks = getBlockCount(length);
        assert set.nextClearBit(start) >= start + blocks :
                "Double free: " + Integer.toHexString(start) + "/" + Integer.toHexString(blocks) + " " + this;
        set.clear(start, start + blocks);
    }
```

这段释放逻辑的重点在那行 `assert`：重复释放不是静默把别人的位清掉，而是在开断言时当场失败。错误信息带上块号与位图内容。如图 6-27 所示。

**图 6-27: FreeSpaceBitSet 状态转换**

![图 6-27: FreeSpaceBitSet 状态转换](assets/diagrams/fig-6-27.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-27 -->
<!-- 示意：FreeSpaceBitSet 位图随 Chunk 写入、回收、再分配的变化（块号与位串为示例） -->
Chunk 生命周期在 FreeSpaceBitSet 中的表示：

  ┌─────────────────────────────────────────────────────────────────┐
  │                     FreeSpaceBitSet                             │
  │                                                                 │
  │  位图 (每 bit = 1 block = 4096 bytes):                          │
  │                                                                 │
  │  初始状态（空文件）:                                            │
  │    bits: [0 0 0 0 0 0 0 0 ...]                                  │
  │    含义: 所有块空闲                                             │
  │                                                                 │
  │  写入 Chunk 后:                                                 │
  │    Chunk 1 占用 blocks 0-4:                                     │
  │    bits: [1 1 1 1 1 0 0 0 ...]                                  │
  │           ↑───────↑                                             │
  │           blocks 0-4 已使用                                     │
  │                                                                 │
  │  写入 Chunk 2, 3 后:                                            │
  │    bits: [1 1 1 1 1 1 1 1 1 1 0 0 ...]                          │
  │           ↑───────↑ ↑─────↑                                     │
  │           Chk1(0-4) Chk2(5-8) Chk3(9-?)                         │
  │                                                                 │
  │  Chunk 标记为 rewritable（Phase 1 后）:                         │
  │    bits: [1 1 1 1 1 1 1 1 1 1 1 1 1 ...]                        │
  │    注意: rewritable ≠ free，位图不变                            │
  │    位图只跟踪物理空闲/占用，不跟踪逻辑状态                      │
  │                                                                 │
  │  空间回收（标记为空闲）:                                        │
  │    Chunk 1 被回收（free blocks 0-4）:                           │
  │    bits: [0 0 0 0 0 1 1 1 1 1 1 1 1 ...]                        │
  │           ↑───────↑                                             │
  │           blocks 0-4 空闲                                       │
  │                                                                 │
  │  分配新 Chunk（first-fit）:                                     │
  │    allocate(3): 扫描找到 blocks 0-2 连续空闲 → 分配             │
  │    bits: [1 1 1 0 0 1 1 1 1 1 1 1 1 ...]                        │
  │           ↑─────↑                                               │
  │           新 Chunk 占用 blocks 0-2                              │
  │                                                                 │
  │  isFragmented 检测:                                             │
  │    failureFlags 寄存器 (6.4-bit 左移位):                        │
  │      allocate(5): 从 block 3 开始扫描...                        │
  │      block 3 空闲, block 4 空闲, block 5 被占用 → 不够          │
  │      跳过 block 5，继续扫描...                                  │
  │      失败 → failureFlags = 0001                                 │
  │      成功 → failureFlags = 0010                                 │
  │      失败 → failureFlags = 0101                                 │
  │      失败 → failureFlags = 1011                                 │
  │      bitCount(1011 & 1111) = 3 > 1 → isFragmented = true        │
  └─────────────────────────────────────────────────────────────────┘
```

**首次适配（first-fit）分配留下的碎片：**

```text
<!-- 围栏 ch6-2:23dddd66 -->
insert 序列导致碎片:

  初始:   [░░░░░░░░░░░░░░░░░░░░]  (全部空闲)
  put A:  [████░░░░░░░░░░░░░░░░]  (分配前部)
  put B:  [████████░░░░░░░░░░░░]  (接着分配)
  free A: [░░░░████░░░░░░░░░░░░]  (前部有空闲)
  put C (大): [░░░░████████░░░░]  (跳过前部碎片)
  put D:  [░░░░████████████░░░░]

  最终碎片: 前部 4 个空闲块无法满足大分配
```

碎片分两类。外部碎片是空闲块分散在各处、凑不出大块连续空间。块序列若是 `[free][used][free][used][free][used]`。每段空闲都小于 10 块。此时，
任何 10 块以上的分配都要靠扩展文件满足。内部碎片是已分配空间里的死页面。一个 Chunk 的内容可能是 `[live][dead][live][dead][dead][live]`。物理上已分配，填充率却只有 40%。

如图 6-28 所示，两类碎片各有一个消除相位：Phase 1 重写低填充率 Chunk 回收内部碎片。Phase 2 移动孤岛 Chunk 消除外部碎片。最后由 `truncate` 回收文件尾部的空闲空间。
**图 6-28: 外部碎片 vs 内部碎片的消除方式对比**
![图 6-28: 外部碎片 vs 内部碎片的消除方式对比](assets/diagrams/fig-6-28.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-28 -->
<!-- 示意：外部碎片与内部碎片的成因，以及两者各自由 Phase 2 与 Phase 1 消除 -->
两种碎片类型的产生原因与 Chunk 压缩的消除方式：

  外部碎片: 空闲块分散在文件各处
  ┌─────────────────────────────────────────────────────────────┐
  │  blocks: [FREE][used][used][FREE][used][FREE][FREE][used]   │
  │            ↑第1块    ↑4块空闲   ↑2块空闲                    │
  │  每个空闲块都很小 (< 10 blocks)，无法分配大块               │
  │                                                             │
  │  消除方式: Phase 2 compactMoveChunks()                      │
  │  将分散的 used Chunk 移动到一端，合并空闲区域为一个大块     │
  └─────────────────────────────────────────────────────────────┘

  内部碎片: Chunk 内部大量死亡页面
  ┌─────────────────────────────────────────────────────────────┐
  │  Chunk 内部: [live][dead][dead][live][dead][live][dead]     │
  │              ↑存活   ↑已覆盖   ↑已覆盖   ↑存活              │
  │  填充率: 35% (大量页面已死亡)                               │
  │                                                             │
  │  消除方式: Phase 1 compact()                                │
  │  将存活页面重写到新 Chunk，旧 Chunk 标记 rewritable         │
  └─────────────────────────────────────────────────────────────┘

  两种压缩的协同工作:

              isFragmented() == true
                      │
                      ▼
          ┌───────────────────────┐
          │  Phase 2 触发         │
          │  compactMoveChunks()  │
          └──────────┬────────────┘
                      │ 移动 Chunk
                      ▼
          ┌────────────────────────┐
          │  存活页面重写          │
          │  → 内部碎片消除(Phase1)│
          │  → 外部碎片合并        │
          │  → 文件截断            │
          └────────────────────────┘
                      │
                      ▼
          ┌────────────────────────┐
          │  碎片率下降            │
          │  failureFlags = 0      │
          │  正常分配恢复          │
          └────────────────────────┘

  碎片率计算公式:
    碎片率 = 1 - (最大连续空闲块 / 总空闲块数)
    0%  = 所有空闲块连续 (理想状态)
    100% = 所有空闲块分散 (最差状态)
    通常 > 60% 就需要触发 Phase 2 压缩
```

### 6.4.6 实现位置

**Chunk 压缩整理的类协作图：**

```text
<!-- 围栏 ch6-2:MVStore-46b1485d -->
                    MVStore (存储引擎入口)
                      │
                      ├── store() → 自动提交
                      ├── compactFully() → 强制整理
                      └── stop() → 关闭前整理
                          │
                          ▼
                    FileStore (文件存储抽象)
                      │
                      ├── compactStore() ← 压缩入口
                      │     ├── compact()          → Phase 1
                      │     │     ├── 扫描所有 Chunk
                      │     │     ├── 选择低填充率 Chunk
                      │     │     └── 重写存活页面
                      │     │
                      │     └── compactMoveChunks() → Phase 2
                      │           ├── findChunksToMove()
                      │           ├── getMovePriority()
                      │           └── truncate()
                      │
                      ├── FreeSpaceBitSet (位图管理器)
                      │     ├── allocate()
                      │     ├── free()
                      │     ├── isFragmented()
                      │     └── getFillRate()
                      │
                      ├── Chunk (Chunk 元数据)
                      │     ├── id, block, len
                      │     ├── pageCount, pageCountLive
                      │     └── occupation
                      │
                      └── SFChunk (单文件 Chunk 实现)
```

**压缩整理的触发流程：**

```text
<!-- 围栏 ch6-2:MVStore-2457a190 -->
store.store() 自动提交流程中的压缩触发:

  MVStore.store()
    │
    ├── 写入数据到新 Chunk
    ├── 更新元数据
    │
    ├── if (freeSpaceBitSet.isFragmented() && ...)
    │     └── 触发 Phase 2 压缩
    │           ├── compactMoveChunks(moveSize)
    │           │     ├── findChunksToMove()
    │           │     │     └── PriorityQueue 排序
    │           │     ├── for each chunk: moveChunk()
    │           │     └── truncate() 检查
    │           └── 重置 failureFlags = 0
    │
    ├── if (需要压缩 && 文件填充率 < 阈值)
    │     └── Phase 1 压缩:
    │           ├── compact(thresholdFillRate, maxWriteSize)
    │           │     ├── 扫描 Chunk
    │           │     ├── 选择填充率 < 80%
    │           │     └── 重写存活页面
    │           └── 更新 Chunk 状态
    │
    └── 返回

  压缩触发条件总结:
    · 自动提交后的空闲时间
    · store.stop() 关闭前
    · compactFully() 显式调用
    · isFragmented() == true (Phase 2)
```

| 文件 | 类/方法 | 行号 | 职责 |
| `mvstore/Chunk.java` | `Chunk` | 26- | Chunk 元数据（id, block, len, occupancy） |
| `mvstore/SFChunk.java` | `SFChunk` | 19-37 | 单文件 Chunk 实现 |
| `mvstore/RandomAccessStore.java` | `compactStore()` | 440-450 | 入口：先 compact 后 compactMoveChunks |
| `mvstore/RandomAccessStore.java` | `compactMoveChunks()` | 463-484 | 移动块逻辑 |
| `mvstore/RandomAccessStore.java` | `findChunksToMove()` | 487-523 | 使用优先队列排序待移动块 |
| `mvstore/RandomAccessStore.java` | `getMovePriority()` | 525-527 | 计算移动优先级 |
| `mvstore/FreeSpaceBitSet.java` | `getMovePriority()` | 262-281 | 基于空闲分布计算 |
| `mvstore/FileStore.java` | `compactStore()` | 912-914 | 触发整理的 bridge 方法 |
| `mvstore/FreeSpaceBitSet.java` | `isFragmented()` | 136-138 | 碎片状态检测 |

### 6.4.7 应用场景

- **自动提交时的后台整理**：`MVStore.store()` 检测文件填充率低于阈值则触发
- **store.stop() 关闭前的整理**：回收未使用的空间
- **显式紧凑**：`MVStore.compactFully()` 强制全面整理
- **崩溃恢复**：通过 Chunk 元数据重建文件状态

**不同压缩策略的应用场景：**

```text
<!-- 围栏 ch6-2:Phase-86482aa5 -->
Phase 1 压缩 (compact):
  适用场景:
    ┌──────────────────────────────────────────────────────┐
    │ · 文件碎片率中等 (40-60%)                            │
    │ · 存在大量低填充率 Chunk                             │
    │ · 不需要立即缩小文件                                 │
    │                                                      │
    │ 典型触发: 自动提交后的后台整理                       │
    │ 效果: 将碎片数据集中到新 Chunk                       │
    │ 副作用: 文件大小暂时增大                             │
    └──────────────────────────────────────────────────────┘

Phase 2 压缩 (compactMoveChunks):
  适用场景:
    ┌──────────────────────────────────────────────────────┐
    │ · 文件碎片严重 (isFragmented() == true)              │
    │ · 需要截断文件缩小占用空间                           │
    │ · 文件末尾有大量连续空闲区域                         │
    │                                                      │
    │ 典型触发: 分配失败次数过多时                         │
    │ 效果: 合并空闲区域，可能截断文件                     │
    │ 副作用: I/O 开销大，频繁触发影响性能                 │
    └──────────────────────────────────────────────────────┘

  compactFully() 强制整理:
    ┌──────────────────────────────────────────────────────┐
    │ · 关闭数据库前                                       │
    │ · 已知大量碎片需要回收                               │
    │ · 磁盘空间紧张                                       │
    │                                                      │
    │ 效果: 将文件压缩到最小                               │
    │ 注意: 耗时较长, 大文件可能需要几秒到几分钟           │
    └──────────────────────────────────────────────────────┘
```

**压缩对读写性能的影响：**

```text
<!-- 围栏 ch6-2:LIRS-2acd09be -->
压缩操作对正常读写的影响：

  读操作: 压缩过程中需要读取页面 → 可能与用户读操作共享缓存
          LIRS 缓存帮助热页面留在内存中
          压缩读取的冷页面不会污染热点数据

  写操作: 压缩创建新 Chunk 并更新元数据
          写入缓冲区可能被压缩占用
          但 COW 机制保证写操作不被阻塞

  性能影响分解 (Phase 1 压缩 100MB 文件的典型数据):

    阶段             耗时      I/O 量       CPU 使用
    ─────────────────────────────────────────────────
    扫描 Chunk       2 ms     2 MB (读)     轻量
    选择低填充率     1 ms     0             轻量
    重写存活页面     50 ms    30 MB (读+写)  中等 (序列化)
    更新元数据       5 ms     1 MB          轻量
    总计             58 ms    33 MB         低 (后台线程)

  对用户的影响:
    查询延迟增加: < 5% (后台压缩)
    写入延迟增加: < 10% (缓冲区竞争)
    内存使用增加: ~10-20 MB (临时页面对象)

  建议:
    对延迟敏感的应用: 在低负载时段调用 compactFully()
    常规使用: 依赖自动后台压缩即可
```

### 6.4.8 优缺点

**优势：**
- 有效控制文件大小，避免无限增长
- append-only 写入的高性能 + 后台整理可接受的开销
- 两阶段设计（先回收低填充率 Chunk，再移动整理碎片）
- 优先级排序优先回收被空闲区域包围的"孤岛"块

**局限：**
- 整理期间有额外 I/O 开销
- 优先级排序在高度碎片化文件上可能不够最优
- truncate 需要所有 Chunk 移到文件前部，可能暂时增大文件
- 高写入负载下压缩可能追赶不上碎片生成速度

**Chunk 压缩整理的权衡矩阵：**

```text
<!-- 围栏 ch6-2:Chunk-8a77f069 -->
┌──────────────────────────────────────────────────────────────────┐
│  维度          │  优势                    │  局限                │
├────────────────┼──────────────────────────┼──────────────────────┤
│  文件大小控制   │  有效回收空间             │  压缩期间临时增大  │
│  写入性能      │  append-only 顺序写       │  压缩消耗 I/O 带宽  │
│  读性能        │  不影响正常读             │  压缩时缓存竞争     │
│  碎片处理      │  两阶段设计全面           │  高负载下追赶不上   │
│  自动触发      │  智能检测碎片             │  阈值非最佳可能过度 │
│  截断文件      │  可回收尾部空间           │  需所有 Chunk 前移  │
│  实现复杂度    │  两阶段清晰               │  优先级逻辑复杂     │
└──────────────────────────────────────────────────────────────────┘
```

**压缩频率与写入负载的关系：**

```text
<!-- 围栏 ch6-2:thresholdFillRate-1f0ba9dd -->
写入速率 vs. 压缩频率的关系曲线：

  写入速率 (MB/s)    压缩频率 (次/小时)   文件增长率      I/O 开销占比
  ────────────────────────────────────────────────────────────────
  0.1 (空闲)           0-1               低            < 1%
  1 (轻度)             2-5               中等          2-5%
  10 (中度)            10-30             中等          5-15%
  50 (重度)            30-100            高            15-30%
  100+ (极重)          100+              极高          30%+

  平衡点分析:
    写入速率 < 10 MB/s: 压缩能跟得上碎片生成
    写入速率 10-50 MB/s: 压缩有一定延迟但最终能回收
    写入速率 > 50 MB/s: 压缩可能跟不上, 文件持续增长

    提高 thresholdFillRate (如 85%): 更早触发压缩
    增加 maxWriteSize: 每次压缩处理更多数据
    手动 compactFully(): 在低负载时段强制整理
```

如图 6-29 所示，写入速率、压缩频率与文件增长放在一张表里：写得越快。压缩越频繁，文件增长才被压住。

**图 6-29: 压缩频率与写入负载的平衡关系**
![图 6-29: 压缩频率与写入负载的平衡关系](assets/diagrams/fig-6-29.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-29 -->
<!-- 示意：写入速率与压缩频率、文件增长的平衡（频率为经验值，非源码常量） -->
写入速率对压缩行为和文件增长的影响曲线：

  写入速率 (MB/s)     压缩频率       文件增长趋势        I/O 开销
  ───────────────────────────────────────────────────────────────
  0.1 (空闲)          0-1次/小时     稳定              < 1%
  1 (轻度)            2-5次/小时     缓慢增长          2-5%
  10 (中度)           10-30次/小时   波动(压缩后回落)   5-15%
  50 (重度)           30-100次/小时  持续增长          15-30%
  100+ (极重)         100+次/小时    快速增长          30%+

  平衡点: 写入速率 < 10 MB/s 时压缩跟得上碎片生成

  压缩效果的时间序列示例:

  文件大小 (MB)
      │
  100 │    ┌──┐    ┌──┐    ┌──┐    ┌──┐
      │    │  │    │  │    │  │    │  │     ← 写入导致文件增长
      │   ┌┘  └┐  ┌┘  └┐  ┌┘  └┐  ┌┘  └┐
      │   │    │  │    │  │    │  │    │
   50 │───┘    └──┘    └──┘    └──┘    └────── ← 压缩后回落
      │
      └────────────────────────────────────────▶ 时间
      0    1    2    3    4    5    6    7

  压缩触发与文件大小的关系:
    压缩触发后，存活页面密度提高
    新写入的 Chunk 填充率接近 100%
    但旧 Chunk 在标记 rewritable 后空间仍未立即回收
    文件大小在压缩后有短暂"平台期"才下降

  调优建议:
    低磁盘空间环境: 提高 thresholdFillRate 到 85%
    高写入负载环境: 降低到 70% 减少压缩频率
    延迟敏感应用: 在低负载时段调用 compactFully()
```

代价落在调用者身上。显式压缩走 `MVStore.compact()` 与 `MVStore.compactFile()`。两个入口都在 `MVStore.java:1136` 一带。自动那一档由 `RandomAccessStore.doHousekeeping()` 判。
判据在 `RandomAccessStore.java:770`：碎片标志为真，且文件填充率低于自动压缩阈值。时限是第一道成本闸，超时即停，见 `RandomAccessStore.java:487`。

### 6.4.9 设计权衡

**Append-only vs. in-place update：**

| 特性 | Append-only + Compaction | In-place Update |
|------|------------------------|-----------------|
| 写性能 | 顺序写，高 | 随机写，低 |
| 读性能 | 需要间接访问 | 直接访问 |
| 碎片 | 需后台整理 | 少整理 |
| 崩溃恢复 | 天然支持（日志式） | 需额外 WAL |

H2 选择 append-only + 后台整理。顺序写提供更好的 I/O 性能，后台整理在空闲时回收空间。`getMovePriority()` 的设计策略是优先移动"孤岛"块——被大片空闲包围的小块数据，最大化每次移动的收益。

```text
<!-- 围栏 ch6-2:Append-774cf67d -->
Append-only + Compaction vs. In-place Update 的决策树：

                    写密集型应用?
                    │
          ┌─────────┴──────────┐
          │                     │
         YES                    NO
          │                     │
          ▼                     ▼
   ┌─────────────────┐  ┌──────────────────────┐
   │ In-place 更合适 │  │ 需要崩溃恢复保证?     │
   │                 │  │                      │
   │ · 随机写延迟低  │  │  YES              NO  │
   │ · 无碎片问题    │  │   │                │  │
   │ · 需要 WAL      │  │   │                │  │
   └─────────────────┘  │   ▼                ▼  │
                         │ ┌──────┐   ┌────────┐│
                         │ │Append│   │混合方案││
                         │ │-only │   │        ││
                         │ └──────┘   └────────┘│
                         └──────────────────────┘

  H2 的选择: Append-only + Compaction

  理由:
    1. 嵌入式数据库以读为主, 写操作不频繁
    2. append-only 提供顺序 I/O 性能优势
    3. 崩溃恢复简单 (无需 WAL)
    4. 后台压缩在空闲时自动回收空间

  代价:
    1. 需要压缩逻辑 (实现复杂)
    2. 压缩期间额外 I/O
    3. 文件可能临时增大
```

**填充率阈值的设计考量：**

默认 80% 的填充率阈值是一个经验值。太高的阈值（如 95%）会导致过于频繁的压缩，增加 I/O 开销。太低的阈值（如 50%）会导致文件膨胀过快。80% 在大多数负载下取得了良好的平衡。

```text
<!-- 围栏 ch6-2:MVStore-86bf809e -->
填充率阈值选择对不同负载的影响：

              压缩频率 (次/小时)
                    ↑
  95% ───────────── ┤ 高频率, 文件紧凑但 I/O 大
  90% ────────────  ┤
  85% ──────────    ┤ 中等频率
  80% ────────      ┤ ← H2 默认, 大多数负载平衡
  75% ─────         ┤
  70% ───           ┤ 低频率, 文件膨胀但 I/O 小
  50% ─             ┤ 极少压缩但文件膨胀可达 2×
                    └──────────────────────────▶ 文件膨胀率
                    1.0x  1.2x  1.5x  2.0x

  阈值选择指南:
    负载类型            推荐阈值         原因
    ─────────────────────────────────────────────
    读多写少 (默认)      80%             I/O 不敏感
    写密集 (日志)        70%             减少压缩频率
    空间敏感 (嵌入式)    85%             控制文件大小
    混合负载            80%             H2 默认
    批量导入            50-70%          导入后手动整理

  自适应调节:
    H2 的阈值是固定的, 但可通过 MVStore.Builder 配置
    thresholdFillRate = (int) (80 * 1024 / 1024) = 80%
    用户可调用 compactFully() 强制整理
```

---

## 6.9 LIRS 缓存替换

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#caching`)
> 指出 LIRS 缓存在 page 级别工作，且能抵抗扫描操作对缓存的污染。

### 6.5.1 核心描述

LIRS（Low Inter-reference Recency Set）是一种对**顺序扫描免疫**的缓存替换算法。传统 LRU 会在顺序扫描时把频繁使用的热数据全部淘汰（缓存污染）。LIRS 通过区分"热"（LIR）和"冷"（HIR）条目来避免这个问题。
LIRS 在 MVStore 中的实际缓存策略详见第9章《持久化引擎深度解析》。

**LIRS 的核心思想：**

LRU 只追踪"最近使用时间"（recency）；LIRS 追踪"两次引用之间的间隔"（inter-reference recency）。一个条目的 IRR 越小，说明它被访问的频率越高，越应该保留在缓存中。

```text
<!-- 围栏 ch6-2:LIRS-13c54ee5 -->
LIRS 分类:
  ├── LIR (Hot):  IRR 小的条目，被频繁访问，永不被驱逐
  │                └── 在 Stack S 中，处于栈底附近
  │
  └── HIR (Cold): IRR 大的条目，偶尔访问或从未访问，可被驱逐
       ├── Resident HIR:  实际在内存中
       │   └── 在 Stack S 中（刚被引用）或在 Queue Q 中
       └── Non-Resident HIR: 只有元数据，值已被驱逐
           └── 在 Queue Q 中（保留历史引用信息）

分类规则:
  - 一个条目在缓存中两次命中之间的引用次数越少 → 越可能是 LIR
  - 新条目总是从 HIR 开始
  - HIR 被命中后可能晋升为 LIR（需要降级一个现有的 LIR）
```

**两个数据结构：**

LIRS 使用两个数据结构来管理条目：

Stack S (栈):
  存储: LIR 条目 + 最近引用的 Resident HIR 条目
  顺序: 栈顶 = 最近引用。栈底 = 最久未引用
  规则: LIR 条目常驻 Stack，HIR 条目在栈底时可能淘汰出栈

Queue Q (队列):
  存储: Resident HIR 条目 + Non-Resident HIR 条目
  顺序: 队首 = 最早进入（最先被驱逐）。队尾 = 最近进入
  规则: Queue 中的条目按照 FIFO 顺序被驱逐

Stack S:    [LIR, LIR, LIR, HIR, LIR, LIR, HIR, ...]
              ↑                                    ↑
            栈顶 (最新引用)                     栈底 (最旧)

Queue Q:    [HIR, HIR, HIR, HIR(Non-Resident), HIR(Non-Resident)]
              ↑                                       ↑
            队首 (最早， 即将驱逐)                 队尾 (最新)

**算法流程——未命中路径（`CacheLongKeyLIRS.java:891-915`）：**

```java
// CacheLongKeyLIRS.java:891-915
        private void evict() {
            do {
                evictBlock();
            } while (usedMemory > maxMemory);
        }

        private void evictBlock() {
            // ensure there are not too many hot entries: right shift of 5 is
            // division by 32, that means if there are only 1/32 (3.125%) or
            // less cold entries, a hot entry needs to become cold
            while (queueSize <= ((mapSize - queue2Size) >>> 5) && stackSize > 0) {
                convertOldestHotToCold();
            }
            // the oldest resident cold entries become non-resident
            while (usedMemory > maxMemory && queueSize > 0) {
                Entry<V> e = queue.queuePrev;
                usedMemory -= e.memory;
                removeFromQueue(e);
                e.reference = new WeakReference<>(e.value);
                e.value = null;
                addToQueue(queue2, e);
                // the size of the non-resident-cold entries needs to be limited
                trimNonResidentQueue();
            }
        }
```

未命中时先保障内存上界：`evict()` 反复调用 `evictBlock()` 直到 `usedMemory` 落回 `maxMemory` 以下。`evictBlock()` 做两件事——冷条目占比不足 1/32 时（`queueSize <= ((mapSize - queue2Size) >>> 5)`）先把栈底的热条目转冷，攒够冷条目；再把队首最老的驻留冷条目降级为非驻留。此时被降级的条目只留一个弱引用。非驻留队列的长度由 `trimNonResidentQueue()` 限制。

**算法流程——命中路径（`CacheLongKeyLIRS.java:741-786`）：**

```java
// CacheLongKeyLIRS.java:741-786
        private void access(Entry<V> e) {
            if (e.isHot()) {
                if (e != stack.stackNext && e.stackNext != null) {
                    if (stackMoveCounter - e.topMove > stackMoveDistance) {
                        // move a hot entry to the top of the stack
                        // unless it is already there
                        boolean wasEnd = e == stack.stackPrev;
                        removeFromStack(e);
                        if (wasEnd) {
                            // if moving the last entry, the last entry
                            // could now be cold, which is not allowed
                            pruneStack();
                        }
                        addToStack(e);
                    }
                }
            } else {
                V v = e.getValue();
                if (v != null) {
                    removeFromQueue(e);
                    if (e.reference != null) {
                        e.value = v;
                        e.reference = null;
                        usedMemory += e.memory;
                    }
                    if (e.stackNext != null) {
                        // resident, or even non-resident (weak value reference),
                        // cold entries become hot if they are on the stack
                        removeFromStack(e);
                        // which means a hot entry needs to become cold
                        // (this entry is cold, that means there is at least one
                        // more entry in the stack, which must be hot)
                        convertOldestHotToCold();
                    } else {
                        // cold entries that are not on the stack
                        // move to the front of the queue
                        addToQueue(queue, e);
                    }
                    // in any case, the cold entry is moved to the top of the stack
                    addToStack(e);
                    // but if newly promoted cold/non-resident is the only entry on a stack now
                    // that means last one is cold, need to prune
                    pruneStack();
                }
            }
        }
```

命中分两支走。热条目（`e.isHot()`）不每次都移动。只有距上次上移已经隔了 `stackMoveDistance` 次其他条目的移动时才移回栈顶；移走的是栈底条目时还要 `pruneStack()` 保证栈底不是热条目。冷条目先出队：若身上还挂着弱引用（非驻留），
取出值并计入已用内存；若它还在栈上（驻留或非驻留的冷条目），就借 `convertOldestHotToCold()` 把栈底最老的热条目降为冷，维持热冷比例；不在栈上的冷条目则挪到队首。最后把该条目压到栈顶并再 `pruneStack()`——如图 6-30 所示，一次命中最多引起栈与队列上的四处改动。

LIRS 两种数据结构 (Stack S + Queue Q) 的协同工作:
**图 6-30: LIRS 数据结构与状态流转**

![图 6-30: LIRS 数据结构与状态流转](assets/diagrams/fig-6-30.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-30 -->
<!-- 示意：一次命中在 LIRS 栈与队列上的状态流转（分支为归纳） -->
              ┌──────────────────────────────────────────────┐
              │              访问缓存中条目                  │
              │                      │                       │
              │                      ▼                       │
              │           ┌─ 条目是否在缓存? ──┐             │
              │           │                    │             │
              │          YES                   NO            │
              │           │                    │             │
              │           ▼                    ▼             │
              │      ┌──────────┐       ┌────────────┐       │
              │      │ 缓存命中 │       │ 缓存未命中 │       │
              │      └────┬─────┘       └──────┬─────┘       │
              │           │                    │             │
              │           ▼                    ▼             │
              │   ┌────────────────┐    ┌──────────────┐     │
              │   │ 类型判断:      │    │ 需驱逐旧条目?      │    │
              │   │ · LIR → 移到顶 │    │ Y: 驱逐栈底   │    │
              │   │ · HIR(栈)→晋升 │    │    HIR-R     │     │
              │   │ · HIR(队列)    │    │ N: 直接加载    │   │
              │   │   → 提升+LIR   │    └──────┬───────┘     │
              │   └────────┬───────┘           │             │
              │            │                   ▼             │
              │            │           ┌──────────────┐      │
              │            │           │ 新条目入栈顶 │      │
              │            │           │ 入队列尾     │      │
              │            │           │ 类型=HIR     │      │
              │            │           └──────────────┘      │
              │            │                   │             │
              │            └────────┬──────────┘             │
              │                     ▼                        │
              │            ┌────────────────────┐            │
              │            │ 调整 LIR 比例      │            │
              │            │ 栈中 LIR > 上限?   │            │
              │            │ Y: 降级栈底 LIR    │            │
              │            │    为 HIR, 移队尾  │            │
              │            └────────────────────┘            │
              └──────────────────────────────────────────────┘
```

  Stack S 和 Queue Q 的条目类型与状态:

```text
<!-- 围栏 ch6-2:Stack-788f5e13 -->
  Stack S (从上到下: 栈顶→栈底):
    ┌──────────────┬──────────┬──────────────────────────────┐
    │ 位置          │ 条目类型  │ 说明                          │
    ├──────────────┼──────────┼──────────────────────────────┤
    │ 栈顶 (最新)    │ LIR/HIR  │ 最近被引用的条目               │
    │ 中部          │ LIR      │ 热数据, 永远不会被驱逐          │
    │ 栈底 (最旧)    │ LIR/HIR  │ HIR 在此位置时可能被驱逐       │
    └──────────────┴──────────┴──────────────────────────────┘

  Queue Q (从头到尾: 队首→队尾):
    ┌──────────────┬──────────┬──────────────────────────────┐
    │ 位置          │ 条目类型  │ 说明                          │
    ├──────────────┼──────────┼──────────────────────────────┤
    │ 队首 (最早)    │ HIR      │ 下一个被驱逐的候选             │
    │ 中部          │ HIR-R/NR │ 驻留或非驻留冷数据             │
    │ 队尾 (最新)    │ HIR/NR   │ 最近进入队列的条目             │
    └──────────────┴──────────┴──────────────────────────────┘
```

  关键状态转换:

```text
<!-- 围栏 ch6-2:LIR-d892acc0 -->
LIR → HIR:  栈中 LIR 超出上限时, 栈底最旧 LIR 被降级
    HIR → LIR:  HIR 被命中时晋升为 LIR (需要降级一个现有 LIR)
    HIR-R → HIR-NR: 驱逐时, 驻留 HIR 变为非驻留 HIR
    HIR-NR → LIR: 非驻留 HIR 被命中 → 说明其很热 → 晋升
```

### 6.5.2 LIRS Stack + Queue 稳态结构

如图 6-31 所示，LIRS 的稳态。栈 S 记录访问历史，队列 Q 只留驻留条目。LIR 与 HIR 的比例决定缓存实际装得下多少。


**图 6-31: LIRS Stack + Queue 稳态结构**

![图 6-31: LIRS Stack + Queue 稳态结构](assets/diagrams/fig-6-31.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-31 -->
<!-- 示意：LIRS 稳态的 Stack 与 Queue 及分段结构（entry 名为示例条目） -->
LIRS 缓存稳态（经过充分访问后的典型状态）：

  缓存大小 = 8 个条目，其中 LIR 目标数 = 4

  Stack S (栈，从上到下是栈顶到栈底):

    ┌────────────┬──────────┬──────────────────────────────┐
    │  条目       │  类型    │  说明                       │
    ├────────────┼──────────┼──────────────────────────────┤
    │  entry_F   │  LIR     │  最近被访问，热数据          │
    │  entry_G   │  HIR(R)  │  刚被引用的冷数据(在栈中)    │
    │  entry_E   │  LIR     │  热数据                      │
    │  entry_D   │  LIR     │  热数据                      │
    │  entry_A   │  LIR     │  最旧的热数据(不可驱逐)      │
    │  entry_B   │  HIR(R)  │  最旧的栈中冷数据 ←可能被驱逐│
    └────────────┴──────────┴──────────────────────────────┘
                               ↑
                           栈底方向

  Queue Q (队列，从左到右是队首到队尾):

    ┌────────────┬──────────┬──────────────────────────────┐
    │  条目       │  类型    │  说明                       │
    ├────────────┼──────────┼──────────────────────────────┤
    │  entry_C   │  HIR(NR) │  非驻留冷数据(只保留元数据)  │
    │  entry_H   │  HIR(R)  │  驻留冷数据                  │
    │  entry_B   │  HIR(R)  │  也在栈中的冷数据            │
    └────────────┴──────────┴──────────────────────────────┘
       ↑                                            ↑
     队首(下一个被驱逐)                         队尾(最新)

  总条目分布:
    LIR: entry_A, entry_D, entry_E, entry_F  (4 个, 永远在缓存中)
    HIR Resident: entry_B, entry_G, entry_H   (3 个, 在缓存中但可被驱逐)
    HIR Non-Resident: entry_C                  (1 个, 只有元数据)
    ─────────────────────────────────────────
    总计: 8 个实际缓存条目 (4 LIR + 3 HIR-R + 1 HIR-NR 元数据)

  分段实现结构:

    CacheLongKeyLIRS
      ├── segmentCount = 16  (默认)
      ├── segmentShift       (hash 移位)
      ├── segmentMask        (分段掩码)
      └── segments[]
            ├── Segment[0]: 独立的 LIRS 实例
            ├── Segment[1]: 独立的 LIRS 实例
            ├── ...
            └── Segment[15]: 独立的 LIRS 实例

    每个 Segment 包含:
      ├── Stack: Entry[]    (LIRS 栈)
      ├── Queue: Entry[]    (LIRS 队列)
      ├── maxMemory: long   (段的最大内存)
      └── map: HashMap<Long, Entry>  (键到条目的映射)

    分段选择:
      segmentIndex = (key >>> segmentShift) & segmentMask
      使用 key 的高位选择分段，避免同一数据集中相邻键的竞争
```

**LIRS 参数对性能的影响：**

```text
<!-- 围栏 ch6-2:lirRatio-c6f0f9f2 -->
lirRatio (LIR 条目比例) 的影响:

  lirRatio = 0.9  (默认, Stack 中最多 90% 是 LIR)
  ┌────────────────────────────────────────────────────┐
  │  LIR 过多:                                         │
  │  · 缓存稳定, 热点数据不易被驱逐                    │
  │  · 但新热点晋升空间小                              │
  │  · 适用: 访问模式稳定的场景                        │
  └────────────────────────────────────────────────────┘

  lirRatio = 0.5  (保守, 50% LIR)
  ┌────────────────────────────────────────────────────┐
  │  LIR 较少:                                         │
  │  · 新热点更容易晋升                                │
  │  · 但已建立的热点可能被降级                        │
  │  · 适用: 访问模式快速变化的场景                    │
  └────────────────────────────────────────────────────┘

  nonResidentQueueSize 的影响:
    非驻留 HIR 条目越多 → 历史记录越长 → 但内存开销越大
    默认 ≈ 1000 个条目, 占用约 8 KB

    更多分段: 减少锁竞争, 但分段间缓存利用率降低
    更少分段: 缓存利用率高, 但锁竞争增加
    16 段是兼顾竞争和利用率的经验值
```

两条链都挂在 `CacheLongKeyLIRS` 的分段上。`stack` 按访问顺序串热条目，`queue` 只串驻留的冷条目。`queue2` 串非驻留条目。
三条链各管一段（`CacheLongKeyLIRS.java:588`）。新条目由 `CacheLongKeyLIRS.put()` 挂上栈顶。那一行在 `CacheLongKeyLIRS.java:828`。只有缓存已满时才顺带压进队列。LIR 与 HIR 的比例不是配置项，
是出栈时逐个判出来的。热条目多少看 `CacheLongKeyLIRS.sizeHot()`。非驻留多少看 `CacheLongKeyLIRS.sizeNonResident()`。两者都在 `CacheLongKeyLIRS.java:372`。

### 6.5.3 缓存访问流程

如图 6-32 所示，命中与未命中两条路径：命中只调整 Stack。未命中才进 Queue 并可能触发驱逐。


**图 6-32: 缓存访问流程**

![图 6-32: 缓存访问流程](assets/diagrams/fig-6-32.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-32 -->
<!-- 示意：缓存命中与未命中两条访问流程（类型判断与调整步骤为归纳） -->
访问流程（缓存命中 vs. 缓存未命中）：

  访问 key=X
       │
       ▼
  ┌─ key 在缓存中? ──────────────────────┐
  │                                      │
  YES                                    NO
  │                                      │
  ▼                                      ▼
  缓存命中                            缓存未命中
  │                                      │
  ▼                                      ▼
  ┌─ 条目类型? ───┐                   缓存已满?
  │               │                    YES     NO
  │               │                     │       │
  ▼               ▼                     ▼       ▼
LIR            HIR                    驱逐    加载新条目
  │               │                     │       │
  ▼               ▼                     ▼       ▼
移到栈顶      ┌─ 位置? ─┐            从栈底    创建新 Entry
              │        │            找到 HIR   类型=HIR
              ▼        ▼             Resident    →Stack顶
            在Stack   在Queue           │         →Queue尾
              │        │            驱逐出缓存     │
              ▼        ▼               │          │
          移到栈顶    提升为LIR      变为NR HIR     │
          保持为HIR     │             移到Queue     │
                      │                  │          │
                      ▼                  ▼          ▼
                  从栈底降级        加载新条目    更新映射
                  一个 LIR→HIR     到栈顶+HIR
                      │                  │
                      ▼                  ▼
                  降级的移动到        完成
                  Queue队尾
                      │
                      ▼
                    完成

  命中处理详细说明:

    LIR 命中:
      1. 条目在 Stack 中找到
      2. 移到 Stack 顶部
      3. 类型保持 LIR (不需要降级其他条目)
      4. 完成

    Stack 中的 HIR 命中:
      1. 条目在 Stack 中找到
      2. 移到 Stack 顶部
      3. 晋升为 LIR (需要栈底降级一个 LIR)
      4. 栈底的 LIR 降级为 HIR，移到 Queue 队尾
      5. 完成

    Queue 中的 HIR 命中:
      1. 条目在 Queue 中找到
      2. 提升为 LIR
      3. 移到 Stack 顶部
      4. 栈底的 LIR 降级为 HIR，移到 Queue 队尾
      5. 或者：在简化实现中只调整优先级，不移到 Stack
```

**LIR/HIR 条目状态转换规则:**

```text
<!-- 围栏 ch6-2:LIR-d2a02a71 -->
条目类型         | 可驱逐 | 访问后行为                 | 降级条件
─────────────────┼────────┼────────────────────────────┼──────────────────────
LIR (栈中)       | 否     | 移到 Stack 顶部            | 栈底 LIR 超过上限
HIR (栈中)       |是(栈底)| 移到 Stack 顶，晋升为 LIR | 变为 LIR 后受 LIR 规则
HIR (队列中)     | 是     | 提升为 LIR，移到 Stack 顶  | 变为 LIR 后受 LIR 规则
Non-Resident HIR | 否     | 从 NR 标记判断，可能晋升   | 始终是 NR 直到被重访

  1. LIR 条目永不被驱逐 (一旦成为 LIR，除非降级，否则永驻缓存)
  2. Stack 底部必须是 LIR 或 HIR Resident (否则说明状态不一致)
  3. 只有 Stack 底部的 HIR Resident 条目才被选为驱逐候选
  4. Non-Resident HIR 只保留元数据 (在 Queue 中的标志位)
  5. LIR 降级触发条件: 新条目晋升 LIR 时，栈底最旧 LIR 被降级为 HIR
```

命中与未命中在入口就分开。`CacheLongKeyLIRS.get()` 记一次访问。`CacheLongKeyLIRS.peek()` 只读不记。入口在 `CacheLongKeyLIRS.java:245`。记访问那条走 `access()`。热条目要过了 `stackMoveDistance` 才动栈。
阈值与判定见 `CacheLongKeyLIRS.java:744`。冷条目先出队，再决定晋升为热还是退回队首。分支在 `CacheLongKeyLIRS.java:757`。只问键在不在，用 `CacheLongKeyLIRS.containsKey()`。

### 6.5.4 缓存驱逐决策树

如图 6-33 所示，缓存满时的驱逐决策树：先在 HIR 块里找非驻留条目。找不到才退化为按 LRU 淘汰。


**图 6-33: 缓存驱逐决策树**

![图 6-33: 缓存驱逐决策树](assets/diagrams/fig-6-33.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-33 -->
<!-- 示意：缓存满时的驱逐决策路径（分支为简化，实际淘汰见 evictBlock） -->
驱逐决策（当缓存满时选择要移除的条目）：

  put(key, value):
       │
       ▼
  ┌─ Stack 底部是 HIR Resident? ──┐
  │                               │
  YES                             NO
  │                               │
  ▼                               ▼
驱逐该 HIR Resident              ┌─ Stack 底部是 LIR? ──┐
  │                               │                      │
  ▼                              YES                    NO
标记为 Non-Resident HIR           │                      │
移到 Queue 队尾                  ▼                      ▼
  │                           移除 Stack 底部的       跳过(不可能，
  │                           Non-Resident HIR        栈底只能是
  │                           (如果有的话)            LIR 或 HIR-R)
  │                               │
  │                              ▼
  │                            继续检查新栈底
  │                               │
  └──────────────┬─────────────┘
                 │
                 ▼
           加载新条目到缓存
              │
              ▼
        新条目设为 HIR
        添加到 Stack 顶部
        添加到 Queue 队尾
              │
              ▼
         ── 调整 ──
        冷条目不足驻留条目数的 1/32 时
        栈底最旧的热条目转为冷条目
              │
              ▼
            完成

  驱逐候选的选择规则:

    Stack 底部必定是 HIR Resident:
      因为：
        - LIR 条目永不被驱逐
        - Non-Resident HIR 条目会在扫描中被移除
        - 所以 Stack 底部要么是 HIR Resident（可驱逐）
        - 要么是空的（不可能，因为缓存已满）

  冷热比例控制 (evictBlock):
    冷条目数 <= 驻留条目数 >>> 5 (即 1/32) 时
      调用 convertOldestHotToCold()
      栈底最旧的热条目 (LIR) 转为冷条目 (HIR)
    1/32 写死在移位里，没有比例参数

  非驻留队列上限 (trimNonResidentQueue):
    低水位 = nonResidentQueueSize × 驻留条目数      (默认 3)
    高水位 = nonResidentQueueSizeHigh × 驻留条目数  (默认 12)
    超过低水位后，弱引用已失效的条目被移出

  H2 的分段驱逐:
    每个 Segment 独立执行驱逐决策
    驱逐只在目标 Segment 中进行，不影响其他 Segment
    不同 Segment 的缓存满度可能不同
```

**驱逐场景总结:**

| 场景 | 驱逐谁 | 条件 | 后果 |
| --- | --- | --- | --- |
| 缓存未命中,栈底是HIR-R | 栈底 HIR Resident | 缓存已满，需要空位 | 变为 NR-HIR，移到队尾 |
| 缓存未命中,栈底是LIR | 无 (不能驱逐 LIR) | 所有 LIR 都不能驱逐 | 降级栈底 LIR，再驱逐新栈底 HIR |
| 缓存未命中,栈底是NR-HIR | 移除栈底 NR-HIR | NR-HIR 不占缓存空间 | 清理栈底，继续检查新栈底 |
| HIR 命中(栈中) | 栈底 LIR(降级) | 晋升需要 LIR 配额 | HIR→LIR，原 LIR→HIR |
| HIR 命中(队列中) | 栈底 LIR(降级) | 晋升需要 LIR 配额 | HIR→LIR 并移栈顶，原 LIR→HIR→队列 |

驱逐是两段循环，不是一个决策。入口仍在 `CacheLongKeyLIRS.put()`。写入前超了上限就先调 `evict()`。判据在 `CacheLongKeyLIRS.java:816`。第一段在冷条目不足三十二分之一时降级最老的热条目。见 `CacheLongKeyLIRS.java:901`。
第二段把最老的驻留冷条目降成非驻留。塞进 `queue2` 在 `CacheLongKeyLIRS.java:905`。随后 `CacheLongKeyLIRS.trimNonResidentQueue()` 按配额裁掉多余的。
公开的 `CacheLongKeyLIRS.remove()` 走另一条路。它直接摘链并回收内存。

### 6.5.5 LRU vs LIRS 对比——扫描抗性演示

顺序扫描抗性对比如图 6-34 所示。

**图 6-34: LRU vs LIRS 对比——扫描抗性演示**

![图 6-34: LRU vs LIRS 对比——扫描抗性演示](assets/diagrams/fig-6-34.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-34 -->
<!-- 示意：顺序扫描下 LRU 与 LIRS 的行为对照（条目名与命中率为示例） -->
顺序扫描抗性对比：LRU vs LIRS

  场景：
    - 缓存大小 = 4 个条目
    - 初始热点数据: {A, B, C, D} (频繁访问)
    - 顺序扫描: 读取 1M 个不重复的新条目 {X1, X2, X3, ...}

  LRU 的行为:

    初始:     [A, B, C, D]  (全部是热点，栈顶→栈底)
    扫描 X1:  [X1, A, B, C]  (D 被驱逐)
    扫描 X2:  [X2, X1, A, B]  (C 被驱逐)
    扫描 X3:  [X3, X2, X1, A]  (B 被驱逐)
    扫描 X4:  [X4, X3, X2, X1]  (A 被驱逐！热点完全丢失)

    结果：所有热点数据 {A, B, C, D} 被顺序扫描驱逐
    再次访问 A → 缓存未命中 → 需要从磁盘加载
    缓存命中率暴跌！

  LIRS 的行为:

    初始:     Stack: [LIR-D, LIR-C, LIR-B, LIR-A]
              Queue: []

    扫描 X1:
      miss → 驱逐栈底 HIR(但实际上全是 LIR, 不能驱逐)
      → 需要先将一个 LIR 降级
      → 降级 A: Stack: [X1(HIR), LIR-D, LIR-C, LIR-B]
                  Queue: [A(NR-HIR)]

    扫描 X2:
      miss → 驱逐栈底 HIR(B受LIR保护?)
      Stack: [X2(HIR), X1(HIR), LIR-D, LIR-C, LIR-B]
      → B 是 LIR, 不能驱逐
      → 降级 B → X1(栈底HIR)被驱逐
      Queue: [A(NR), B(NR)]

    ... 继续扫描 ...

    在 LIRS 中:
      - LIR 条目 {B, C, D} 永远不会被驱逐
      - 只有 HIR 条目 {X1, X2, ...} 在栈底被驱逐
      - 热点数据安全地保留在缓存中！

    扫描完成后访问 A:
      A 在 Queue 中标记为 Non-Resident HIR
      访问 A → non-resident hit → 提升 A 为 LIR
      → 降级一个现有的 LIR 到 HIR
      → 热点恢复

  缓存命中率对比:

    负载类型          LRU        LIRS
    ─────────────────────────────────
    随机点查          75%         78%
    顺序扫描           0%         95%+  (热点不受影响)
    80%热点+20%扫描   40%         85%
    循环访问          90%         88%

  LIRS 在包含扫描的负载中显著优于 LRU
```

**LIRS Stack+Queue 状态变迁序列:**

```text
<!-- 围栏 ch6-2:Stack-f1c14240 -->
初始状态 (缓存为空):
  Stack: []  (顶部 > 底部)
  Queue: []  (队首 > 队尾)

访问 A, B, C, D (全部为 LIR):
  Stack: [A(LIR), B(LIR), C(LIR), D(LIR)]  (A 最近访问)
  Queue: []

顺序扫描 X1, X2, X3, X4:
  载入 X1:  Stack: [X1(HIR), A(LIR), B(LIR), C(LIR), D(LIR)]
            Queue: [D(NR)]
  载入 X2:  Stack: [X2(HIR), X1(HIR), A(LIR), B(LIR), C(LIR)]
            Queue: [D(NR), C(NR)]
  载入 X3:  Stack: [X3(HIR), X2(HIR), X1(HIR), A(LIR), B(LIR)]
            Queue: [D(NR), C(NR), B(NR)]
  载入 X4:  Stack: [X4(HIR), X3(HIR), X2(HIR), X1(HIR), A(LIR)]
            Queue: [D(NR), C(NR), B(NR), A(NR)]

热点 A 被降级,但 {B, C, D} 仍保留在 Queue 的 NR 记录中

重新访问 A (non-resident hit):
  Stack: [A(晋升LIR), X4(HIR), X3(HIR), X2(HIR), X1(HIR)]
  Queue: [D(NR), C(NR), B(NR)]
  最旧的 LIR(之前是 B)被降级: B > HIR > Queue 队尾
```

扫描抗性能从计数上读出来。`CacheLongKeyLIRS.getHits()` 与 `CacheLongKeyLIRS.getMisses()` 在每个分段各自累加。计数从 `CacheLongKeyLIRS.java:385` 起。顺序扫描进来的都是新键，
只占队列。`CacheLongKeyLIRS.sizeNonResident()` 随之上行。读数在 `CacheLongKeyLIRS.java:346`。栈上原有的热条目不动。换上限也不改顺序。`CacheLongKeyLIRS.setMaxMemory()` 只重算分段分额。
重算处在 `CacheLongKeyLIRS.java:297`。

### 6.5.6 实现位置

**LIRS 缓存类的分层结构：**

```text
<!-- 围栏 ch6-2:CacheLongKeyLIRS-ae7dc8ba -->
CacheLongKeyLIRS (对外入口)
├── segmentCount = 16
├── segmentShift / segmentMask
└── segments[]
      └── Segment (内部类, 独立的 LIRS 实例)
            ├── Stack (Entry[])   ← LIRS 栈
            ├── Queue (Entry[])   ← LIRS 队列
            ├── maxMemory         ← 段最大内存
            └── map (HashMap)     ← key → Entry 映射

方法调用链:
  get(key):
    segmentIndex = hash(key) → segment[index].get(key)
      → 在 map 中查找 → 命中则 moveToStackTop()
      → 返回 Entry.value

  put(key, value):
    segmentIndex = hash(key) → segment[index].put(key, value)
      → 检查缓存是否满 → 需要驱逐?
      → 添加新条目为 HIR → Stack 顶 + Queue 尾
      → 调整 Stack (维护 LIR 比例)
```

| 文件 | 类 | 行号 | 职责 |
|------|---|------|------|
| `mvstore/cache/CacheLongKeyLIRS.java` | `CacheLongKeyLIRS` | 46- | LIRS 缓存总入口 |
| `mvstore/cache/CacheLongKeyLIRS.java` | `CacheLongKeyLIRS.get()` | 245-250 | 查询缓存（调整内部状态） |
| `mvstore/cache/CacheLongKeyLIRS.java` | `CacheLongKeyLIRS.put()` | 153-168 | 添加条目 |
| `mvstore/cache/CacheLongKeyLIRS.java` | `Segment<V>` (内部类) | - | 每个 Segment 的 LIRS 实现 |
| `mvstore/cache/CacheLongKeyLIRS.java` | `Segment.put()` | - | LIRS put 逻辑（promote/demote） |
| `mvstore/cache/CacheLongKeyLIRS.java` | `Segment.get()` | - | LIRS get 逻辑 |

### 6.5.7 应用场景

- **Page 缓存**：MVStore 将磁盘页面缓存在 CacheLongKeyLIRS 中
- **MVMap 根页面访问**：频繁访问的 B-Tree 内部节点驻留缓存
- **压缩操作中的页面读取**：避免压缩 I/O 中的缓存污染
- **任何以长 key 为索引的缓存场景**

**缓存层级关系：**

```text
<!-- 围栏 ch6-2:MVStore-ca2cad49 -->
MVStore 中的缓存使用层次:

                     MVStore
                       │
          ┌────────────┼────────────┐
          │            │            │
          ▼            ▼            ▼
    MVMap 读写    Chunk 压缩    后台整理
          │            │            │
          └────────────┼────────────┘
                       │
                       ▼
              CacheLongKeyLIRS
              (以 Page.pos 为 key)
                       │
          ┌────────────┴────────────┐
          │                         │
          ▼                         ▼
      LIRS 命中                LIRS 未命中
      (直接从内存返回)           (从磁盘加载)
          │                         │
          │                         ▼
          │                     FileStore.read()
          │                         │
          │                         ▼
          │                     反序列化 Page
          │                         │
          └─────────┬───────────────┘
                    ▼
              返回 Page 对象
```

### 6.5.8 优缺点

**优势：**
- **扫描抗性**：顺序扫描不会污染缓存
- 优于 LRU 的命中率（尤其在空间局部性差的负载上）
- 分段设计减少锁竞争
- 非驻留 HIR 保留引用历史信息，提升后续命中率

**局限：**
- 实现复杂度高于 LRU（需要维护 Stack + Queue）
- 非驻留 HIR 条目占用 O(N) 元数据空间
- 参数敏感（stackMoveDistance, nonResidentQueueSize）

```text
<!-- 围栏 ch6-2:LRU-51768656 -->
┌──────────────────────────────────────────────────────────────────┐
│  维度          │  优势                   │  局限                 │
├────────────────┼─────────────────────────┼───────────────────────┤
│  命中率        │  扫描场景远优于 LRU      │  随机场景提升有限    │
│  实现复杂度    │  比 LFU 简单             │  比 LRU 复杂         │
│  内存开销      │  非驻留 HIR 元数据可控    │  比 LRU 多 ~20%     │
│  自适应        │  自动区分冷热             │  参数需要调优       │
│  并发          │  分段设计减少竞争         │  同步段内操作       │
│  缓存抖动      │  LIR 保护避免抖动         │  顺序/循环切换时可能│
└──────────────────────────────────────────────────────────────────┘
```

如图 6-35 所示，同一组负载上三种缓存算法的命中率对比：顺序扫描场景下 LIRS 的优势最明显。

**图 6-35: LIRS vs LRU vs LFU 命中率对比**
![图 6-35: LIRS vs LRU vs LFU 命中率对比](assets/diagrams/fig-6-35.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-35 -->
<!-- 示意：LRU/LIRS/LFU 在六种负载下的命中率对照（数值为示意） -->
三种缓存算法在不同负载模式下的命中率对比:

  负载类型          LRU        LIRS       LFU        胜出
  ─────────────────────────────────────────────────────────
  80/20 热点访问    90%        91%        92%         LFU
  顺序扫描 + 热点    40%        85%        50%         LIRS ★
  循环扫描 (100项)   88%        88%        75%         LRU/LIRS
  突发热点切换       70%        82%        30%         LIRS ★
  频繁插入新条目     85%        83%        60%         LRU
  混合负载(扫描+点查) 65%        88%        55%         LIRS ★

  数据库典型负载的命中率变化时间序列:

  命中率 (%)
  100 ┤
    ├─── LRU ── LIRS ──
  80 ┤      ╲    │    ╱
    │       ╲   │   ╱
  60 ┤        ╲  │  ╱
    │         ╲ │ ╱
  40 ┤          ╲│╱
    │           │
  20 ┤          │  ← 顺序扫描进入缓存
    │           │
   0 └──────────────────────────────▶ 时间
    开始扫描  扫描中  扫描结束  恢复正常

  扫描期间的命中率:
    LRU: 从 90% 暴跌至 40% (热点被扫描数据驱逐)
    LIRS: 从 91% 微降至 85% (LIR 保护热点不受影响)
    LFU: 从 92% 降至 50% (扫描数据频率低, 但影响仍显著)

  LIRS 的扫描抗性来源:
    LIR 条目永不驱逐 (即使很久未被访问)
    只有 HIR 条目会被扫描数据替换
    热点数据保持在 LIR 中 -> 高命中率
```

这两条局限都能量。每个条目的固定元数据开销看 `CacheLongKeyLIRS.getMemoryOverhead()`。开销记在 `CacheLongKeyLIRS.java:233`。非驻留条目那条按两级配额收缩。执行者是 `CacheLongKeyLIRS.trimNonResidentQueue()`。
配额在 `CacheLongKeyLIRS.java:917`。压测时看两个集合的大小就够。一个看 `CacheLongKeyLIRS.sizeHot()`。另一个看 `CacheLongKeyLIRS.sizeNonResident()`。两者都在 `CacheLongKeyLIRS.java:372`。

### 6.5.9 设计权衡

**LIRS vs. LRU vs. LFU：**

| 特性 | LIRS | LRU | LFU |
|------|------|-----|-----|
| 扫描抗性 | 强 | 无 | 弱 |
| 实现复杂度 | 中等 | 简单 | 高 |
| 内存开销 | 较高 | 低 | 高 |
| 自适应 | 是 | 否 | 部分 |
| 缓存抖动 | 低 | 中等 | 高 |

```text
<!-- 围栏 ch6-2:LIRS-b26fb9cf -->
LIRS vs LRU vs LFU 在不同负载下的命中率:

  负载类型                LRU       LIRS       LFU
  ────────────────────────────────────────────────
  80/20 随机访问          90%       91%        92%
  顺序扫描 + 热点         40%       85%        50%
  循环扫描 (100 个条目)    88%       88%        75%
  突发热点切换            70%       82%        30%
  频繁插入新条目          85%       83%        60%

  数据库工作负载特点:
    · 包含大量顺序扫描 (全表扫描, 索引范围扫描)
    · 热点数据经常变化 (索引页分裂/合并)
    · 新数据持续插入

    对扫描免疫是最大优势
    热点切换比 LFU 快
    实现复杂度适中
```

如图 6-36 所示，选择缓存算法的判据链：第一个问题就是负载里有没有顺序扫描。

**图 6-36: 缓存算法选择决策树**
![图 6-36: 缓存算法选择决策树](assets/diagrams/fig-6-36.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-36 -->
<!-- 示意：按负载特征选择缓存算法的判据链，以及 CacheLongKeyLIRS 的参数与默认值 -->
根据工作负载特征选择最适合的缓存算法:

                      负载包含顺序扫描?
                           │
                ┌──────────┴──────────┐
                │                      │
               YES                     NO
                │                      │
                ▼                      ▼
          ┌──────────────┐   ┌────────┐
          │ 热点访问模式?  │   │ 访问频率分布?    │
          │               │   │                │
     ┌────┴────┐    ┌────┴──┐ │          ┌─────┴─────┐
     │         │    │       │ │          │           │
     │ 稳定热点  │    │变化热点│ │  均匀分布    │   80/20   │
     │         │    │       │ │          │           │
     ▼         ▼    ▼       ▼ ▼          ▼           ▼
  ┌──────┐ ┌──────┐ ┌──────┐ ┌────────┐ ┌───────┐ ┌───────┐
  │ LIRS │ │ LIRS │ │ LIRS │ │  FIFO  │ │ LRU   │ │ LFU   │
  │ 最优 │ │ 最优 │ │ 最优 │ │(无热点)│ │ 够用  │ │ 最优  │
  └──────┘ └──────┘ └──────┘ └────────┘ └───────┘ └───────┘

  H2 的数据库负载特征:
    1. 包含大量顺序扫描 → LIRS 扫描抗性最关键
    2. 热点相对稳定 → LIRS 的 LIR 保护有效
    3. 新数据持续插入 → LIRS 的 HIR 晋升机制适应
    4. 页面缓存的生命周期长 → LIRS 的元数据开销可接受

  参数与默认值 (CacheLongKeyLIRS.Config):

  参数                  默认值  作用
  ────────────────────────────────────────────────────────────────────────────────
  segmentCount          16      分段数；每段独立加锁，段越多竞争越少、段间共享越少
  stackMoveDistance     32      要先有这么多条被移到栈顶，被访问条目才跟着上移
  nonResidentQueueSize  3       非驻留队列上限 = 该值 × 驻留条目数（高水位 12 ×）

  MVStore 配置里只有 cacheSize (maxMemory) 与 cacheConcurrency (segmentCount)
```

如图 6-37 所示，三种算法在不同场景下的适用性打分。高分场景就是它该被选中的场合。

**图 6-37: 缓存算法适用场景分布**

<!-- 示意：三种缓存算法在七类场景下的适用性评分（评分为编者给出） -->

三种缓存算法在不同场景下的适用性评分 (6.1-10):

| 场景 | LRU | LIRS | LFU |
| --- | --- | --- | --- |
| 数据库页面缓存 | 5 | 9 | 4 |
| Web 页面缓存 | 7 | 6 | 8 |
| CPU 缓存 | 9 | 7 | 3 |
| CDN 内容分发 | 6 | 5 | 9 |
| 流式数据处理 | 5 | 8 | 3 |
| 操作系统页面置换 | 8 | 6 | 4 |
| 搜索引擎缓存 | 4 | 5 | 7 |

评分矩阵（★ = 最优）：

| 场景 | LRU | LIRS | LFU |
| --- | --- | --- | --- |
| 数据库页面缓存（含大量顺序扫描） | 5 | 9 ★ | 4 |
| 搜索引擎缓存（含频率统计） | 4 | 5 | 7 ★ |
| CDN 缓存（访问频率差异大） | 6 | 5 | 9 ★ |
| Web 应用会话缓存（最近访问优先） | 7 ★ | 6 | 8 |
| OLTP 数据库（索引页频繁访问） | 8 | 9 ★ | 6 |

H2 选择 LIRS 的核心原因：

- 数据库特有的顺序扫描场景是 LRU 的致命弱点
- LIRS 以很小的额外复杂度解决了这个问题
- LFU 的维护成本更高且热点切换慢
- LIRS 在数据库场景下的综合评分最高

**为什么 H2 选择 LIRS：**

数据库的工作负载包括大量顺序扫描（全表扫描、索引扫描）和随机点查。LRU 在顺序扫描下表现极差——热索引页面会被扫描的冷数据逐出。LIRS 的"两次引用间距离"指标天然区分热冷数据，对数据库负载更友好。

**分段设计：**

默认 16 个分段，每个分段独立维护 LIRS 状态。key 的高位决定分段，避免热点竞争。`put()` 在 `synchronized (s)` 下执行，但 `get()` 先在分段上查找。只有命中时，`get()` 才同步调整状态。

**LIRS vs. LRU vs. LFU：**

| 特性 | LIRS | LRU | LFU |
|------|------|-----|-----|
| 扫描抗性 | 强 | 无 | 弱 |
| 实现复杂度 | 中等 | 简单 | 高 |
| 内存开销 | 较高 | 低 | 高 |
| 自适应 | 是 | 否 | 部分 |
| 缓存抖动 | 低 | 中等 | 高 |

---

## 6.10 空闲空间管理

### 6.6.1 核心描述

空闲空间管理跟踪文件中的哪些块已被占用、哪些空闲。H2 使用 **FreeSpaceBitSet**——一个基于 `java.util.BitSet` 的位图管理器。每个 bit 代表一个 block（默认 4096 字节）。bit=1 表示已使用，
bit=0 表示空闲。空闲空间的回收与 Chunk 压缩整理详见第9章《持久化引擎深度解析》。

**位图结构：**

每个 bit 代表一个 block（默认 4096 字节）

  Block 0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 ...
  ─────────────────────────────────────────────────────────
        1  1  1  0  0  1  1  1  0  0  0  0  0  1  1  0 ...
        ↑─────↑     ↑──────↑     ↑─────────↑  ↑─────↑
        已使用       已使用         空闲        已使用

  内存效率:
    文件大小        block 数量        位图大小
    1 MB           256               32 字节
    1 GB           262,144           32 KB
    1 TB           268,435,456       32 MB

  BitSet 内部实现:
    java.util.BitSet 使用 long[] 数组存储位
    每个 long = 64 bits
    BitSet.nextClearBit(i) 和 nextSetBit(i) 由 JVM 内部优化
    使用 CPU 的位扫描指令（BSF/BSR/LZCNT）实现 O(1) 查找

**`FreeSpaceBitSet.allocate()`（first-fit，`FreeSpaceBitSet.java:140-169`）：**

```java
// FreeSpaceBitSet.java:140-169
    private int allocate(int blocks, int reservedLow, int reservedHigh, boolean allocate) {
        int freeBlocksTotal = 0;
        for (int i = 0;;) {
            int start = set.nextClearBit(i);
            int end = set.nextSetBit(start + 1);
            int freeBlocks = end - start;
            if (end < 0 || freeBlocks >= blocks) {
                if ((reservedHigh < 0 || start < reservedHigh) && start + blocks > reservedLow) { // overlap detected
                    if (reservedHigh >= 0) {
                        freeBlocksTotal += freeBlocks;
                        i = reservedHigh;
                        continue;
                    }
                }
                assert set.nextSetBit(start) == -1 || set.nextSetBit(start) >= start + blocks :
                        "Double alloc: " + Integer.toHexString(start) + "/" + Integer.toHexString(blocks) + " " + this;
                if (allocate) {
                    set.set(start, start + blocks);
                } else {
                    failureFlags <<= 1;
                    if (end < 0 && freeBlocksTotal > 4 * blocks) {
                        failureFlags |= 1;
                    }
                }
                return start;
            }
            freeBlocksTotal += freeBlocks;
            i = end;
        }
    }
```

扫描用 `BitSet.nextClearBit()` 找下一段空闲的起点、`nextSetBit()` 找它之后第一个占用位。两者之差就是这段的块数：够 `blocks` 就一直置位到 `start + blocks` 并返回起点。不够就跳到这个占用位继续找。`end < 0` 表示这一段之后已无占用位。
它一直延续到文件末尾，可以就地分配、由调用方扩文件。`predictAllocation()`（`FreeSpaceBitSet.java:132`）用同样的扫描但传 `allocate=false`。只预测落点、
不置位，`RandomAccessStore` 用它算下一个 Chunk 应该落在哪里（`RandomAccessStore.java:396`）。

**碎片检测（`FreeSpaceBitSet.isFragmented()`，`FreeSpaceBitSet.java:136-138`）：**

```java
// FreeSpaceBitSet.java:136-138
    boolean isFragmented() {
        return Integer.bitCount(failureFlags & 0x0F) > 1;
    }
```

`failureFlags` 是一枚 4 位移位寄存器。只记得最近四次分配：每次扫描到可用区间先左移一位；若这次是预测（`allocate=false`）且已扫过的空闲块多于请求量的四倍（`freeBlocksTotal > 4 * blocks`），就置上末位——含义是"空间够，
却被切碎了"。`isFragmented()` 只数 `failureFlags & 0x0F` 里 1 的个数。
超过 1 就判碎片严重。`RandomAccessStore` 拿它与填充率一起决定要不要自动压缩（`RandomAccessStore.java:770`）。寄存器不显式清零：后续扫描的左移会把旧位自然挤出去，判定因此只反映最近几次分配。如图 6-38 所示，这个判定只影响压缩时机，不影响单次分配的成功与否。

**图 6-38: 标注 FreeSpaceBitSet 在写入路径上的位置**
![标注 FreeSpaceBitSet 在写入路径上的位置](assets/diagrams/fig-6-38.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-38 -->
<!-- 示意：FreeSpaceBitSet 在 MVStore→FileStore→磁盘写入路径上的位置 -->
FreeSpaceBitSet 在 MVStore I/O 路径中的位置：

                 MVStore.store() (提交)
                      │
                      ▼
            ┌──────────────────┐
            │ 写入新数据到缓存 │
            │ (MVMap 页面)     │
            └────────┬─────────┘
                     │ flush
                     ▼
            ┌──────────────────┐
            │ 创建新 Chunk     │
            │ 需要分配磁盘块   │
            └────────┬─────────┘
                     │ allocate(blocks)
                     ▼
            ┌──────────────────────────────────────────┐
            │           FreeSpaceBitSet                │
            │                                          │
            │  bit[] 位图 (1 bit/block)                │
            │  ┌────────────────────────────────────┐  │
            │  │  扫描空闲区域                      │  │
            │  │  nextClearBit() → nextSetBit()     │  │
            │  │  找到第一个 >= blocks 的连续空闲   │  │
            │  └────────────────────────────────────┘  │
            │                     │                    │
            │                     ▼                    │
            │           ┌──────────────────┐           │
            │           │ 分配成功?        │           │
            │           └────┬──────┬──────┘           │
            │                │      │                  │
            │               YES     NO                 │
            │                │      │                  │
            │                ▼      ▼                  │
            │          ┌────────┐ ┌────────────────┐   │
            │          │ 标记为 │ │ 扩展文件       │   │
            │          │ 已使用 │ │ isFragmented() │   │
            │          └────────┘ │ 检测           │   │
            │                     └────────────────┘   │
            └──────────────────────────────────────────┘
                     │
                     ▼
            ┌──────────────────┐
            │ FileStore.write  │
            │ (写入磁盘)       │
            └──────────────────┘

  文件块分配流程的完整路径:

    Chunk 创建时:
      allocate(blocks) → 返回起始 block 号
      → 写入数据到 block ~ block+blocks-1
      → Chunk 元数据记录 block 和 len

      free(block, len) → 标记 block ~ block+len-1 为空闲
      → 后续 allocate 可以复用这些块
```

如图 6-39 所示，first-fit、best-fit、next-fit 在同一片碎片上各走一遍。分配位置的差异一眼可见。

**图 6-39: first-fit 分配 vs 最佳分配策略对比**
![图 6-39: first-fit 分配 vs 最佳分配策略对比](assets/diagrams/fig-6-39.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-39 -->
<!-- 示意：三种分配策略在同一片碎片上的分配位置差异（块号为示例） -->
first-fit、best-fit、next-fit 三种策略在同一碎片场景下的行为差异：

  碎片场景: 已分配块 + 空闲块混合分布

    blocks:  0  1  2  3  4  5  6  7  8  9  10 11 12 13 14 15
    ──────── ██ ██ ░░ ██ ░░ ░░ ██ ██ ██ ██ ░░ ░░ ░░ ██ ██ ░░
             使用 使用 空闲 使用 空闲 空闲 使用 使用 使用 使用 空闲 空闲 空闲 使用 使用 空闲

  allocate(3) 需要 3 个连续空闲块:

  first-fit (H2 使用):
    扫描: block 0→1(已用) → 2(空闲) → 3(已用) → 4(空闲,但不够3)
    → hits block 10→12: 连续 3 个空闲
    结果: 分配 block 10-12 (文件中部)
    剩余碎片: blocks 2, 4-5 仍空闲 (未合并)

  best-fit:
    扫描所有空闲区域:
      区域 1: blocks 2 (大小=1) 不够
      区域 2: blocks 4-5 (大小=2) 不够
      区域 3: blocks 10-12 (大小=3) 正好!
    结果: 分配 block 10-12 (精确匹配, 无浪费)

  next-fit:
    从上次分配位置开始扫描
    起始: block 10 (上次分配后) → 恰好找到 10-12
    结果: 分配 block 10-12 (但文件尾部可能增长)

  碎片产生对比 (10 次分配释放循环后):

    策略        碎片块数    平均空闲块大小    最大连续空闲    分配速度
    ────────────────────────────────────────────────────────────────
    first-fit   12          2.3              5              最快
    best-fit    8           3.5              8              最慢 (全扫描)
    next-fit    10          2.8              6              最快

    实现简单 (只需 nextClearBit + nextSetBit)
    配合后台压缩处理碎片 (compactMoveChunks)
    嵌入式数据库文件通常不大, O(N) 扫描成本可接受
```

### 6.6.2 BitSet 空闲/占用位图

如图 6-40 所示，`FreeSpaceBitSet` 的内部结构摊开。每个块占一位，文件布局与位图一一对应。


**图 6-40: BitSet 空闲/占用位图**

![图 6-40: BitSet 空闲/占用位图](assets/diagrams/fig-6-40.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-40 -->
<!-- 示意：位图与文件块的对应关系，以及若干次 allocate/free 后的位模式 -->
FreeSpaceBitSet 内部结构可视化:

  FileStore 的块布局:

  Block:      0      1      2      3      4      5      6      7      8      9
  ────────────┐──────┐──────┐──────┐──────┐──────┐──────┐──────┐──────┐──────┐
  Content:    │ Chunk1 header │ Chunk1 data  │ Free │ Chunk2 header │ Chunk2  │
  ────────────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴

  BitSet (long[] 内部表示):

    long[0] bits (block 0-63):
      ┌────────────────────────────────────────────────────────────────┐
      │ 1 1 1 1 1 0 0 0 0 0 1 1 1 1 1 0 0 0 0 0 1 1 1 1 0 0 0 0 ...│
      └────────────────────────────────────────────────────────────────┘
       Block: 0 1 2 3 4 5 6 7 8 9 ....

    Bit 模式识别:
      [1 1 1 1 1] → 连续的 5 个已使用块 (Chunk1)
      [0 0 0 0 0] → 连续的 5 个空闲块
      [1 1 1 1 1] → 连续的 5 个已使用块 (Chunk2)
      ...

  分配示例:

    场景 1: allocate(3)
      → 从 block 0 开始扫描
      → block 0-4 已使用，跳过
      → block 5-9 空闲，足够分配 3 个
      → 分配 block 5-7
      → BitSet 更新: block 5-7 置为 1

    场景 2: allocate(8)
      → 从 block 0 开始扫描
      → block 0-4 已使用，跳过
      → block 5-7 已使用(刚分配)，跳过
      → block 8-9 空闲，但只有 2 个，不够 8 个
      → 继续扫描后面更远的空闲区域
      → 假设在 block 20-30 找到连续 11 个空闲块
      → 分配 block 20-27 (8 个)

    场景 3: allocate(exact fit)
      → 搜索找到正好有 5 个连续空闲块的区域
      → 分配这 5 个块
      → 无碎片产生

  释放示例:

    free(block=5, count=3):
      → block 5-7 置为 0
      → 位图变为:
        [1 1 1 1 1 0 0 0 0 0 ...]
                   ↑ freed ↑
      → 如果 block 4 也空闲，则形成更大的连续空闲区域
```

**BitSet 常用操作及其时间复杂度:**

```text
<!-- 围栏 ch6-2:setBit-f1b03b68 -->
操作                  | 实现方式                         | 平均复杂度 | 用途
──────────────────────┼──────────────────────────────────┼───────────┼─────────────────────
setBit(block, count)  | long[index] |= mask              | O(1)       | 标记块为已使用
clearBit(block, count)| long[index] &= ~mask             | O(1)       | 释放块，标记为空闲
nextClearBit(start)   | 扫描 long[] 找 ~0 的 long       | O(N/64)    | 寻找第一个空闲块
nextSetBit(start)     | 扫描 long[] 找 !=0 的 long      | O(N/64)    | 寻找第一个已用块
isFree(block, count)  | 检查块范围是否全部空闲           | O(N/64)    | 验证是否可分配
occupiedCount()       | Long.bitCount() 统计             | O(N)       | 计算已用块总数

  nextClearBit/nextSetBit 是 FreeSpaceBitSet 最频繁的操作
  每次 allocate 调用 nextClearBit 和 nextSetBit 各一次
  内部使用 Long.numberOfLeadingZeros / numberOfTrailingZeros
  将 64 位的线性扫描优化为常数时间的位运算
```

### 6.6.3 分配扫描算法流程

如图 6-41 所示，`FreeSpaceBitSet.allocate(4)` 的扫描过程：从位图里找第一段够长的连续空闲块。


**图 6-41: 分配扫描算法流程**

<!-- 示意：first-fit、best-fit、next-fit 三种扫描策略的维度对照（H2 采用 first-fit） -->

| 特性 | first-fit | best-fit | next-fit |
| --- | --- | --- | --- |
| 扫描起点 | 文件开头 | 文件开头 | 上次分配位置 |
| 空闲区域选择 | 第一个满足条件的 | 最接近所需大小的 | 第一个满足条件的 |
| 分配速度 | 快 (O(N)) | 慢 (O(N)) | 最快 (O(N)但更短) |
| 碎片产生 | 多 (留下小间隙) | 少 (精确匹配) | 中等 |
| 碎片分布 | 文件前部集中 | 均匀分布 | 均匀分布 |
| 文件增长 | 慢 (复用前部空间) | 慢 (复用最匹配空间) | 快 (可能在文件末尾分配) |
| 适用场景 | 通用,简单 | 内存管理,固定大小分配 | 流式分配,稳定负载 |

1. 实现简单(只需 BitSet 的 nextClearBit/nextSetBit)
2. 文件前部分配 → 自动压缩不需要移动的文件前部区域
3. 配合后台压缩处理碎片,first-fit 的碎片问题被缓解

first-fit 分配扫描过程:

  allocate(4)  // 需要 4 个连续空闲块

  扫描路径:

    位图: [1 1 1 0 0 0 0 1 1 1 1 0 0 0 0 0 1 1 1 1 1 0 0 0 0 ...]
           ↑
         start=0

    第 1 步: startBit = nextClearBit(0) → 3
             空闲区域从 block 3 开始
             endBit = nextSetBit(4) → 7
             空闲块数 = 7 - 3 = 4
             4 >= 4 → 找到！分配 block 3-6

    结果: 位图更新:
          [1 1 1 1 1 1 1 1 1 1 1 0 0 0 0 0 1 1 1 1 1 0 0 0 0 ...]
                   ↑ 新分配的 4 个块

  另一种情况: allocate(6)  // 需要 6 个连续空闲块

    第 1 步: startBit = nextClearBit(0) → 11
             endBit = nextSetBit(12) → 16
             空闲块数 = 16 - 11 = 5
             5 < 6 → 不够，继续

    第 2 步: i = endBit = 16
             startBit = nextClearBit(16) → 21
             endBit = nextSetBit(22) → -1 (文件末尾之后全部空闲)
             空闲块数 = ∞ (文件末尾)
             在文件末尾分配 block 21-26

    结果: 扩展文件末尾:
          [... 1 1 1 0 0 0 0 0 1 1 1 1 1 1 1 1 1 1 ...]
                               ↑ 新分配的 6 个块

  first-fit 分配的特点:
    1. 总是分配第一个满足条件的空闲区域
    2. 倾向于在文件前部分配（减少文件大小增长）
    3. 可能导致前部产生小碎片（每次分配可能留下更小的空闲间隙）
    4. 时间复杂度 O(N)，但 BitSet 内部优化使扫描很快

  与 best-fit 的对比:
    first-fit: 快，但碎片更多
    best-fit: 需要全扫描找最匹配的空闲区域，碎片更少但更慢
    H2 选择 first-fit + 后台压缩处理碎片

**分配策略对比:**


如图 6-42 所示，连做几次分配与释放，位图上的翻转就是文件布局变化的直接投影。

**图 6-42: 文件块分配与释放对位图的影响**
![图 6-42: 文件块分配与释放对位图的影响](assets/diagrams/fig-6-42.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-42 -->
<!-- 示意：连续 allocate/free 对位图的影响与位扫描（块号为示例） -->
连续分配和释放操作对 BitSet 位图的动态影响：

  初始状态: 文件空 (所有 bit = 0)
    bits:     0 0 0 0 0 0 0 0 0 0 ...
    blocks:   0 1 2 3 4 5 6 7 8 9 ...

  步骤 1: allocate(5) → 分配 block 0-4
    bits:     1 1 1 1 1 0 0 0 0 0 ...
    blocks:   █ █ █ █ █ ░ ░ ░ ░ ░ ...

  步骤 2: allocate(3) → 分配 block 5-7
    bits:     1 1 1 1 1 1 1 1 0 0 ...
    blocks:   █ █ █ █ █ █ █ █ ░ ░ ...

  步骤 3: free(0, 3) → 释放 block 0-2
    bits:     0 0 0 1 1 1 1 1 0 0 ...
    blocks:   ░ ░ ░ █ █ █ █ █ ░ ░ ...
              碎片! block 0-2 空闲, block 3-4 占用

  步骤 4: allocate(4) → 需要 4 个连续空闲块
    first-fit 扫描:
      block 0: 空闲 → nextClearBit(0) = 0
      block 3: 占用 → nextSetBit(1) = 3
      空闲大小 = 3 - 0 = 3 < 4 → 不够
      继续从 block 3 之后扫描...
      block 8: 空闲 → 且之后全是空闲 → 够!
    → 分配 block 8-11 (扩展到文件末尾)
    bits:     0 0 0 1 1 1 1 1 1 1 1 1 0 0 ...
    blocks:   ░ ░ ░ █ █ █ █ █ █ █ █ █ ░ ░ ...

  步骤 5: free(3, 2) → 释放 block 3-4
    bits:     0 0 0 0 0 1 1 1 1 1 1 1 0 0 ...
    blocks:   ░ ░ ░ ░ ░ █ █ █ █ █ █ █ ░ ░ ...
              现在 block 0-4 连续空闲! (大小为 5)

    连续分配→释放→再分配会导致文件前部的小空闲区域
    这些小区域无法被大分配使用, 形成外部碎片
    compactMoveChunks() 通过移动 Chunk 合并这些碎片
```

如图 6-43 所示，同一张位图上三种策略的扫描路径。谁绕的路多一目了然。

**图 6-43: first-fit vs next-fit vs best-fit 分配路径**
![图 6-43: first-fit vs next-fit vs best-fit 分配路径](assets/diagrams/fig-6-43.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-43 -->
<!-- 示意：三种策略在同一张位图上的扫描路径与开销（扫描次数为示例） -->
三种分配策略在相同碎片环境下的扫描路径可视化:

  当前位图:
  0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15  16
  █   ░   █   ░   ░   ░   █   █   ░   ░   █   █   ░   ░   ░   ░   █
  ↑占用 ↑空闲 ↑占用 ↑空闲 3 个 ↑占用 ↑占用 ↑空闲 2 ↑占用 ↑占用 ↑空闲 4 个 ↑占用

  allocate(3) 的扫描路径:

  first-fit:
    扫描路径: 0→1(空)→2(占)→3(空,计数)→4(空)→5(空) → 找到!
    扫描次数: 6 次 block 检查
    ┌──────────────────────────────────────────────┐
    │  █ ░ █ ░ ░ ░ █ █ ░ ░ █ █ ░ ░ ░ ░ █           │
    │  ↑       ↑─────↑                             │
    │  start   找到 3 个连续空闲 (blocks 3-5)      │
    └──────────────────────────────────────────────┘

  best-fit:
    扫描路径: 全扫描, 记录所有空闲区域
    区域 1: block 1 (大小=1)
    区域 2: block 3-5 (大小=3) ✓ 最适合
    区域 3: block 8-9 (大小=2)
    区域 4: block 12-15 (大小=4, 过大)
    选择: blocks 3-5 (精确匹配)
    扫描次数: 17 次 block 检查 (全扫描)

  next-fit:
    扫描路径: 从上次分配位置开始
    假设上次分配在 block 10
    从 block 11 开始: 11(占)→12(空)→13(空)→14(空)→15(空)→16(占)
    → 找到 4 个连续空闲, 分配其中 3 个: blocks 12-14
    扫描次数: 6 次 block 检查 (跳过了前部空闲)

  性能总结:
    策略       平均扫描长度    碎片倾向    实现复杂度
    ────────────────────────────────────────────────
    first-fit  中等 (前部)    前部碎片    低
    best-fit   最长 (全扫描)   碎片最少     低
    next-fit   最短 (跳过前部)  尾部碎片   低

    嵌入式数据库场景, 平均文件 < 1GB
    first-fit 的 O(N) 扫描在 CPU 位运算优化下极快
    后台压缩可以回收前部碎片
```

图里那三步在代码里是一个循环。每轮由 `FreeSpaceBitSet.allocate()` 求空闲起点。循环在 `FreeSpaceBitSet.java:143`。它用 `nextClearBit()` 找起点、用 `nextSetBit()` 找这一段空闲的终点。长度不够就把游标推到这一段末尾再试。
推进在 `FreeSpaceBitSet.java:146`。分配成功后 `FreeSpaceBitSet.markUsed()` 把位翻成占用。翻位在 `FreeSpaceBitSet.java:177`。释放时 `FreeSpaceBitSet.free()` 清零，断言挡住重复释放。

### 6.6.4 碎片检测状态机

如图 6-44 所示，`FreeSpaceBitSet` 的碎片检测状态机。分配成功与失败在状态之间来回切换。


**图 6-44: 碎片检测状态机**

![图 6-44: 碎片检测状态机](assets/diagrams/fig-6-44.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-44 -->
<!-- 示意：failureFlags 驱动的碎片检测状态机与 isFragmented() 触发的压缩 -->
FreeSpaceBitSet 碎片检测状态转换:

                         allocate 成功
               ┌─────────────────────────────┐
               │                             │
               ▼                             │
  ┌────────────────────────┐             ┌───┴────────────┐
  │ 正常状态               │             │ 轻微碎片       │
  │ failureFlags = 0000    │──────▶      │ failureFlags   │
  │ 文件碎片少，分配顺畅   │ 分配失败    │ = 0001 或 0010 │
  └────────────────────────┘             └────────────────┘
               ▲                                  │
               │                                  │ 分配失败
               │                                  ▼
               │                          ┌────────────────┐
               │                          │ 严重碎片       │
               │                          │ failureFlags   │
               │                          │ >= 2 failures  │
               │                          │ in last 4 tries│
               │                          └───────┬────────┘
               │                                  │
               │                                  │ isFragmented() == true
               │                                  ▼
                                          ┌─────────────────────┐
               │ ┌────────────────────────│ 触发压缩            │
               │ │                        │ compactMoveChunks() │
               │ │                        └───────┬─────────────┘
               │ │                                │
               │ │                   压缩完成      │
               │ └──────────────────────────────────
               │
               └──────── allocate 成功 ────────────

  状态定义:

    正常状态 (failureFlags = 0000):
      最近几次 allocate 全部成功
      文件碎片少，first-fit 能快速找到空闲区域

    轻微碎片 (failureFlags 含 1-2 个 1):
      偶尔的分配失败
      可能是暂时的碎片高峰
      等待后续分配自然缓解

    严重碎片 (failureFlags 含 3-4 个 1):
      最近 4 次中至少 3 次分配失败
      文件碎片严重，需要主动压缩
      调用 compactMoveChunks() 移动和整理

  状态是自恢复的:
    压缩完成后，失败计数清零
    allocate 成功后，失败计数左移（旧的失败记录逐渐被移除）
    这种设计避免了"一次失败永久碎片"的问题

  触发阈值: > 1 (即 bitCount > 1)
    即最近 4 次 allocate 中 > 1 次失败就触发压缩
    这个阈值是经验值——太低的阈值导致过于频繁的压缩
    太高的阈值导致文件碎片恶化到不可接受的程度
```

**碎片检测决策表:**

```text
<!-- 围栏 ch6-2:failureFlags-54e94b1e -->
分配失败次数(最近4次)  | failureFlags  | 状态   | 触发压缩? | 系统行为
───────────────────────┼───────────────┼────────┼───────────┼────────────────────
0 次失败               | 0000          | 正常   | 否        | 正常分配
1 次失败               | 0001/0010     | 轻微   | 否        | 继续使用 first-fit
2 次失败               | 0011/0101/1001| 中度   | 否        | 优先尝试文件末尾
3 次失败               | 0111/1011/1101| 严重   | 是        | compactMoveChunks()
4 次失败               | 1111          | 极严重 | 是        | 强制压缩,可能阻塞写入

碎片分级处理:
  - failureFlags 使用移位寄存器: 每次 allocate 结果左移一位
  - allocate 成功 → 左移入 0 (旧的失败记录逐渐消失)
  - allocate 失败 → 左移入 1
  - bitCount > 1 触发压缩 ≈ 最近 4 次中 > 1 次失败
  - 压缩完成后主动清零 failureFlags ↗ 状态自恢复

  failureFlags <<= shift
  即: 每 4 次分配为一个检测窗口
```

如图 6-45 所示，`failureFlags` 这个 4 位移位寄存器在连续分配中的演变，它记的是最近几次失败。

**图 6-45: failureFlags 寄存器状态跟踪实例**
![图 6-45: failureFlags 寄存器状态跟踪实例](assets/diagrams/fig-6-45.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-45 -->
<!-- 示意：failureFlags 4 位移位寄存器在连续分配中的演变（位串为示例） -->
failureFlags 4 位移位寄存器在连续分配操作中的演变:

  操作序列                   failureFlags     bitCount    isFragmented?
  ──────────────────────────────────────────────────────────────────
  初始                        0000            0           false
  allocate(5) 成功              0000            0           false
  allocate(3) 成功              0000            0           false
  allocate(8) 失败 (碎片)        0001            1           false
  allocate(4) 成功              0010            1           false
  allocate(6) 失败              0101            2           true! ▶ 触发压缩
  compactMoveChunks() 完成      0000            0           false (已重置)
  allocate(5) 成功              0000            0           false
  allocate(5) 失败              0001            1           false
  allocate(5) 失败              0011            2           true! ▶ 再次触发
  allocate(3) 成功              0110            2           true!
  allocate(4) 成功              1100            2           true!
  allocate(5) 成功              1000            1           false (旧的失败移出)

  寄存器工作原理:
    每次 allocate 结果左移一位
    成功 → 末位置 0, 失败 → 末位置 1
    bitCount > 1 → 碎片严重 (最近 4 次 > 1 次失败)
    压缩重置 → 全部清零

  碎片严重程度的连续变化:

  碎片率变化 (文件生命周期):

  碎片率 (%)
  100 ┤
      │           失败
   80 ┤          ╱╲
      │         ╱  ╲        压缩触发
   60 ┤        ╱    ╲       ╱╲
      │       ╱      ╲     ╱  ╲
   40 ┤      ╱        ╲   ╱    ╲
      │     ╱          ╲ ╱      ╲
   20 ┤    ╱            ╲        ╲
      │   ╱              ╲        ╲
    0 ┤──╱────────────────╲─────────▶ 时间
      │ 初始      写入   压缩    写入

    1. 初始填充: 连续写入, 空闲连续, 碎片率 ~0%
    2. 分散写入: 写入+删除混合, 碎片率上升至 40-60%
    3. 触发压缩: 分配频繁失败, isFragmented()=true
    4. 压缩重置: compactMoveChunks 后碎片率骤降至 ~0%
```

状态机的判据只有一条。最近四次预测里「越找越远」多于一次就算碎片。置位数 `failureFlags & 0x0F` 大于一是判据（`FreeSpaceBitSet.java:136`）。这个寄存器只在预测分配那条路上更新。每次预测左移一位（`FreeSpaceBitSet.java:159`）。
扫到文件末尾仍比所需大四倍才置最低位。调用方 `RandomAccessStore.isFragmented()` 只做转发。转发在 `RandomAccessStore.java:127`。另有一个读数：`FreeSpaceBitSet.getFillRate()` 算已用块占全部块的比例。向上取整，
见 `FreeSpaceBitSet.java:222`。

### 6.6.5 移动优先级计算

如图 6-46 所示，`FreeSpaceBitSet.getMovePriority()` 的算式。占用块跨度与空闲比的比值决定了谁先搬。


**图 6-46: 移动优先级计算**

```java
getMovePriority 的计算原理和示例：

  priority = (occupiedBlockSpan * 1000) / (freeSpaceBefore + freeSpaceAfter + 1)

  其中:
    occupiedBlockSpan = 该 Chunk 占用的连续块数
    freeSpaceBefore = Chunk 前方连续空闲块数
    freeSpaceAfter  = Chunk 后方连续空闲块数
    +1 防止除零

  物理含义:
    priority 越高 → Chunk 越应该被移动
    被大片空闲区域包围的小块 Chunk → 高优先级
    移动后可以合并前方和后方的空闲区域 → 形成更大的连续空闲

  示例计算:

    情况 A: 小 Chunk 被大片空闲包围 (高优先级)
      blocks: ... ░░ ░░ ░░ ██ ██ ░░ ░░ ░░ ░░ ...
                  [  3 free ] [2 occ] [  4 free  ]
      occupied=2, freeBefore=3, freeAfter=4
      priority = 2*1000/(3+4+1) = 2000/8 = 250
      → 高优先级，移动后可以合并 3+2+4=9 个连续空闲块

    情况 B: 大 Chunk 被小块空闲包围 (低优先级)
      blocks: ... ░░ ██ ██ ██ ██ ██ ░░ ...
                  [1 free] [5 occ] [1 free]
      occupied=5, freeBefore=1, freeAfter=1
      priority = 5*1000/(1+1+1) = 5000/3 ≈ 1667
      → 数值看很高，但移动后只能合并 1+5+1=7 个块
      → 如果文件中有更"孤立"的 Chunk，会优先处理它们

    情况 C: 中等 Chunk 无前方空闲 (需要截断)
      blocks: ... ██ ██ ██ ██ ██ ██ ░░ ░░ ░░ ...
                  [  6 occ  ] [  3 free  ]
      occupied=6, freeBefore=0, freeAfter=3
      priority = 6*1000/(0+3+1) = 6000/4 = 1500
      → 如果该 Chunk 在文件前部，移动后可截断

  findChunksToMove 的选择逻辑:

    // 使用优先队列 (最大堆) 排序
    PriorityQueue<Chunk> queue = new PriorityQueue<>(
        (a, b) -> Long.compare(b.priority, a.priority));

    for each chunk in file:
        if chunk is movable:
            chunk.priority = getMovePriority(chunk.block)
            queue.add(chunk)

    // 选择最高优先级的 Chunk，直到达到 moveSize 限制
    totalMoved = 0
    while !queue.isEmpty() and totalMoved < moveSize:
        chunk = queue.poll()
        if moveChunk(chunk):
            totalMoved += chunk.len
```

**优先级计算对比分析:**

```text
<!-- 围栏 ch6-2:freeBefore-030eefe6 -->
场景                        | occupied | freeBefore | freeAfter | priority | 移动收益
────────────────────────────┼──────────┼────────────┼───────────┼──────────┼────────────────────
孤立小Chunk(高优先级)       | 2        | 3          | 4         | 250      | 释放 2+3+4=9 连续块
文件中部Chunk               | 5        | 1          | 2         | 1250     | 释放 5+1+2=8 连续块
文件尾部大Chunk(低收益)     | 10       | 0          | 0         | 10000    | 仅释放 10 块(无合并)
文件头部Chunk(带截断)       | 6        | 0          | 3         | 1500     | 释放 6+3=9 块+截断
被包围的大Chunk             | 20       | 1          | 1         | 6666     | 释放 20+1+1=22 块

选择逻辑:
  高 priority ≠ 高收益 (例子: 尾部大 Chunk 的 priority 最高但无合并价值)
  真正的目标是: 移动后能形成大的连续空闲区域
  所以实际选择会结合 occupiedBlockSpan 和周围空闲情况进行判断

  1. 优先选择位于文件前部的 Chunk (移动后可截断文件)
  2. 优先选择被空闲区域包围的 Chunk (移动后可合并)
  3. 在同等条件下选择更小的 Chunk (移动成本更低)
```

如图 6-47 所示，四种 Chunk 分布对比优先级与压缩收益：越孤立的小 Chunk 越值得先搬。

**图 6-47: 不同 Chunk 分布的移动优先级对比**
![图 6-47: 不同 Chunk 分布的移动优先级对比](assets/diagrams/fig-6-47.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-47 -->
<!-- 示意：四种 Chunk 分布的移动优先级与收益（occupied/freeBefore 为示例取值） -->
四种 Chunk 分布场景的移动优先级和压缩收益对比:

  场景 1: 孤立小 Chunk (高优先级)
  ┌─────────────────────────────────────────────────────────────┐
  │  block:   0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15    │
  │           ░░ ░░ ░░ ░░ ██ ██ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░   │
  │           [-----空闲-----][Chunk][--------空闲-----------]  │
  │                                                             │
  │  occupied=2, freeBefore=4, freeAfter=10                     │
  │  priority = 2*1000/(4+10+1) = 2000/15 = 133                 │
  │  移动收益: 移动 2 块 → 释放 4+2+10=16 块连续空间            │
  │  性价比: 极高 (移少量块获大量连续空间)                      │
  └─────────────────────────────────────────────────────────────┘

  场景 2: 大 Chunk 紧邻文件头 (高优先级, 可截断)
  ┌─────────────────────────────────────────────────────────────┐
  │  block:   0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15    │
  │           ██ ██ ██ ██ ██ ██ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░   │
  │           [------Chunk-------][--------空闲-----------]     │
  │                                                             │
  │  occupied=6, freeBefore=0, freeAfter=10                     │
  │  priority = 6*1000/(0+10+1) = 6000/11 = 545                 │
  │  移动收益: 移动 Chunk 到文件后部, 文件可截断至 block 5      │
  │  性价比: 高 (移动后文件大小减少 60%)                        │
  └─────────────────────────────────────────────────────────────┘

  场景 3: 居中大 Chunk (低性价比)
  ┌─────────────────────────────────────────────────────────────┐
  │  block:   0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15    │
  │           ░░ ░░ ░░ ██ ██ ██ ██ ██ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░   │
  │           [--空闲---][---Chunk---][------空闲---------]     │
  │                                                             │
  │  occupied=5, freeBefore=3, freeAfter=8                      │
  │  priority = 5*1000/(3+8+1) = 5000/12 = 416                  │
  │  移动收益: 移动 5 块 → 释放 3+5+8=16 块连续空间             │
  │  (但文件头部仍有空闲, 无法截断)                             │
  └─────────────────────────────────────────────────────────────┘

  场景 4: 多个小 Chunk 交错 (中等优先级)
  ┌─────────────────────────────────────────────────────────────┐
  │  block:   0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15    │
  │           ░░ ░░ ██ ██ ░░ ░░ ██ ██ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░   │
  │           [free][C1][free][C2][--------空闲-----------]     │
  │                                                             │
  │  C1: occupied=2, freeBefore=2, freeAfter=2 → 2*1000/5=400   │
  │  C2: occupied=2, freeBefore=2, freeAfter=8 → 2*1000/11=181  │
  │  移动收益: 移动 C1 和 C2 → 释放 2+2+2+2+8=16 块             │
  │  需要移动两个 Chunk 才能完全合并                            │
  └─────────────────────────────────────────────────────────────┘

  选择结果 (按优先级排序):

    优先级     Chunk     移动代价    释放空间    性价比
    ─────────────────────────────────────────────────────
    545        场景 2     6 块        截断至 6   高 (可截断文件)
    416        场景 3     5 块        16 块      中 (无法截断)
    400        场景 4-C1  2 块        6 块       中 (需配合 C2)
    181        场景 4-C2  2 块        12 块      低 (单独移动收益小)
    133        场景 1     2 块        16 块      高 (但已在文件尾部)

  findChunksToMove 的实际选择:
    优先选择场景 2 (可截断文件, 缩小文件大小)
    其次选择场景 4 (合并多个孤岛 Chunk)
    场景 1 和 3 在 moveSize 足够时也会被选中
```

算式只有一行，含义是孤岛越小、两侧越空、优先级越高。跨度是 `nextStart - prevEnd - 1`（`FreeSpaceBitSet.java:280`）。除数是两侧空闲量加一。`RandomAccessStore.getMovePriority()` 只转手块的起始位置。
转手在 `RandomAccessStore.java:566`。真正的排序在 `findChunksToMove()` 里做。排序在 `RandomAccessStore.java:528`。

### 6.6.6 实现位置

**FreeSpaceBitSet 的核心方法调用树：**

```text
<!-- 围栏 ch6-2:reservedLow-dd80ab0a -->
├── allocate(blocks) (106-108)         ← 对外分配入口
│     └── allocate(blocks, start, reservedLow, multiCycle) (140-169)
│           ├── nextClearBit(i)         ← 找第一个空闲位
│           ├── nextSetBit(startBit+1)  ← 找之后第一个占用位
│           ├── set.set(startBit, startBit+blocks)
│           └── 碎片检测 ← isFragmented()
│
├── free(block, count) (196-202)       ← 释放空间
│     └── set.clear(block, block+count)
│
├── isFragmented() (136-138)           ← 碎片状态
│     └── bitCount(failureFlags & 0x0F) > 1
│
├── getMovePriority(block) (262-281)   ← 移动优先级
│     └── (occupied*1000)/(freeBefore+freeAfter+1)
│
└── getFillRate() (222-226)            ← 填充率
      └── usedBlocks / totalBlocks
```

如图 6-48 所示，`FreeSpaceBitSet` 在 MVStore 里的位置。所有块分配都要经过它。

**图 6-48: FreeSpaceBitSet 类在 MVStore 架构中的位置**
![图 6-48: FreeSpaceBitSet 类在 MVStore 架构中的位置](assets/diagrams/fig-6-48.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-48 -->
<!-- 示意：FreeSpaceBitSet 的位置与五个方法（归纳：freeSpace 是 RandomAccessStore 的字段，与 fileChannel 同层） -->
空闲空间管理在整个存储引擎 I/O 流程中的协作关系:

    ┌─────────────────────────────────────────────────────────────┐
    │                      MVStore                                │
    │                      │                                      │
    │         ┌────────────┼────────────┐                         │
    │         │            │            │                         │
    │         ▼            ▼            ▼                         │
    │   MVMap 写入    后台压缩      Chunk 管理                    │
    │   (B-Tree)      (compact)    (读写 Chunk)                   │
    │         │            │            │                         │
    │         └────────────┼────────────┘                         │
    │                      │                                      │
    │                      ▼                                      │
    │          ┌─────────────────────┐                            │
    │          │   FileStore         │                            │
    │          │   (文件 I/O 抽象)   │                            │
    │          └──────────┬──────────┘                            │
    │                     │                                       │
    │                     ▼                                       │
    │          ┌─────────────────────┐                            │
    │          │ FreeSpaceBitSet     │ ← 核心类                   │
    │          │ (空闲空间管理)      │                            │
    │          │                     │                            │
    │          │ allocate()          │ 分配块                     │
    │          │ free()              │ 释放块                     │
    │          │ isFragmented()      │ 碎片检测                   │
    │          │ getMovePriority()   │ 移动优先级                 │
    │          │ getFillRate()       │ 填充率计算                 │
    │          └──────────┬──────────┘                            │
    │                     │                                       │
    │                     ▼                                       │
    │          ┌─────────────────────┐                            │
    │          │   FileChannel       │                            │
    │          │   (操作系统级 I/O)  │                            │
    │          └─────────────────────┘                            │
    └─────────────────────────────────────────────────────────────┘

  FreeSpaceBitSet 的核心数据结构

    Block 位图的内部表示:
    ┌────────────────────────────────────────────────────────────┐
    │  long[] 数组:                                              │
    │    long[0] = 0xFFFF_FFFF_FFFF_FFFF_FFFF_FFFF_FFFF_FFFF     │
    │    long[1] = 0x0000_0000_0000_0000_0000_0000_0000_0000     │
    │    long[2] = 0xFFFF_FFFF_FFFF_FFFF_0000_0000_0000_0000     │
    │    ...                                                     │
    │                                                            │
    │  每个 long = 64 bits = 64 blocks                           │
    │  Bit 0 = block 0, Bit 63 = block 63                        │
    │  Bit = 1 → 已使用, Bit = 0 → 空闲                          │
    │                                                            │
    │  常用位操作:                                               │
    │    set block N:  long[N/64] |= (1L << (N%64))              │
    │    clear block N: long[N/64] &= ~(1L << (N%64))            │
    │    test block N: (long[N/64] >> (N%64)) & 1                │
    └────────────────────────────────────────────────────────────┘

  关键行号:
    allocate(int):         FreeSpaceBitSet.java:106-108
    allocate(int,int,int,boolean): FreeSpaceBitSet.java:140-169
    free(long,int):        FreeSpaceBitSet.java:196-202
    isFragmented():        FreeSpaceBitSet.java:136-138
    getMovePriority(int):  FreeSpaceBitSet.java:262-281
    getFillRate():         FreeSpaceBitSet.java:222-226
```

| 文件 | 类/方法 | 行号 | 职责 |
|------|---------|------|------|
| `mvstore/FreeSpaceBitSet.java` | `FreeSpaceBitSet` | 15-322 | 位图空闲空间管理 |
| `mvstore/FreeSpaceBitSet.java` | `allocate(int)` | 106-108 | first-fit 分配 |
| `mvstore/FreeSpaceBitSet.java` | `allocate(int,int,int,boolean)` | 140-169 | 核心分配逻辑 |
| `mvstore/FreeSpaceBitSet.java` | `free(long,int)` | 196-202 | 释放空间 |
| `mvstore/FreeSpaceBitSet.java` | `isFragmented()` | 136-138 | 碎片检测 |
| `mvstore/FreeSpaceBitSet.java` | `getMovePriority(int)` | 262-281 | 移动优先级 |
| `mvstore/FreeSpaceBitSet.java` | `getFillRate()` | 222-226 | 填充率计算 |

### 6.6.7 应用场景

- **Chunk 分配**：新 Chunk 写入时从 FreeSpaceBitSet 分配块
- **Chunk 压缩**：整理时决定哪些 Chunk 需要移动
- **文件 truncate**：检测文件尾部是否形成连续空闲区域
- **碎片监控**：通过 isFragmented() 决定是否触发压缩

**空闲空间管理在文件 I/O 中的位置：**

```text
<!-- 围栏 ch6-2:MVStore-6ec3e160 -->
写入流程中的空闲空间使用:

  MVStore.store() → 提交数据
    │
    ├── 创建新 Chunk 元数据
    │
    ├── FreeSpaceBitSet.allocate(blocks)
    │     ├── 搜索第一个足够大的连续空闲区域
    │     ├── 标记为已使用
    │     └── 返回起始块号
    │
    ├── FileStore.writeToFile(block, data)
    │     └── RandomAccessFile.write() 到指定位置
    │
    └── 更新 Chunk 元数据 (block, len)

  读取流程:
    MVMap.get()
      → 发现页面不在 LIRS 缓存中
      → FileStore.read(block, len)
        → RandomAccessFile.read() 从指定块读取
      → 反序列化为 Page

  压缩流程:
    compact()
      → 扫描所有 Chunk
      → 对选中 Chunk 的存活页面:
          FreeSpaceBitSet.allocate(newBlock) → 写入新位置
          FileStore.write(newBlock, pageData)
      → 旧 Chunk 标记 rewritable
      → 压缩完成后 FreeSpaceBitSet.free(oldBlock, len)
```

### 6.6.8 优缺点

**优势：**
- BitSet 内存效率极高（1 bit/block, 1 GB 文件约 32 KB 位图）
- first-fit 分配速度快（`nextClearBit`/`nextSetBit` 是 JVM 内部优化操作）
- 碎片检测机制轻量（4 位移位寄存器）
- 位图操作是 CPU 缓存的友好操作

**局限：**
- first-fit 可能产生外部碎片（相比 best-fit）
- 仅跟踪块级空闲，无法处理块内碎片
- 大文件场景下扫描位图可能耗时
- 没有碎片整理优先级（需配合 Chunk 压缩）

```text
<!-- 围栏 ch6-2:JVM-a2aad8d4 -->
┌──────────────────────────────────────────────────────────────────┐
│  维度          │  优势                   │  局限                 │
├────────────────┼─────────────────────────┼───────────────────────┤
│  内存效率      │  1 bit/block            │  位图随文件线性增长   │
│  分配速度      │  JVM 内在优化            │  O(N) 扫描大文件时慢 │
│  释放          │  clear bits             │  需知道块号+长度      │
│  碎片检测      │  轻量 4-bit 寄存器       │  只有二元判断        │
│  优先级        │  孤岛优先               │  不是全局最优         │
│  外部碎片      │  配合压缩缓解            │  first-fit 固有缺陷  │
└──────────────────────────────────────────────────────────────────┘
```

如图 6-49 所示，位图、链表、空闲区表三种空间管理方案在不同文件规模下的表现，H2 选了位图。

**图 6-49: 空间管理方案场景适用性对比**
![图 6-49: 空间管理方案场景适用性对比](assets/diagrams/fig-6-49.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-49 -->
<!-- 示意：位图、空闲链表、伙伴系统三种空间管理方案的适用性对照 -->
三种空闲空间管理方案在不同文件大小下的表现:

  位图 (BitSet) - H2 选择:
  ┌─────────────────────────────────────────────────────────────┐
  │  文件大小    位图大小    分配速度      释放速度             │
  │  ─────────────────────────────────────────────────────────  │
  │  1 MB        32 B        < 1 μs       < 1 μs                │
  │  100 MB      3.2 KB      ~5 μs        < 1 μs                │
  │  1 GB        32 KB       ~50 μs       < 1 μs                │
  │  100 GB      3.2 MB      ~5 ms        < 1 μs                │
  │  1 TB        32 MB       ~50 ms       < 1 μs                │
  │                                                             │
  │  优点: 内存占用固定, 合并操作简单 (clear bit)               │
  │  缺点: 大文件扫描耗时长, 分配 O(N)                          │
  └─────────────────────────────────────────────────────────────┘

  空闲链表 (Free List):
  ┌─────────────────────────────────────────────────────────────┐
  │  文件大小    链表节点数    分配速度      释放速度           │
  │  ─────────────────────────────────────────────────────────  │
  │  1 MB        很少          O(1)         O(1)                │
  │  100 MB      中            O(1)         O(1)                │
  │  1 GB        多            O(1)         O(1)                │
  │  100 GB      非常多         O(1)         O(1)               │
  │  1 TB        极多           O(1)         O(1)               │
  │                                                             │
  │  优点: 分配 O(1) 速度最快                                   │
  │  缺点: 碎片量大时内存膨胀, 合并相邻节点复杂                 │
  └─────────────────────────────────────────────────────────────┘

  伙伴系统 (Buddy System):
  ┌─────────────────────────────────────────────────────────────┐
  │  文件大小    内存占用      分配速度      内部碎片           │
  │  ─────────────────────────────────────────────────────────  │
  │  1 MB        小            O(log N)     可能                │
  │  100 MB      中            O(log N)     可能                │
  │  1 GB        大            O(log N)     可能                │
  │                                                             │
  │  优点: 合并快速, 外部碎片少                                 │
  │  缺点: 内部碎片 (固定大小块), 实现复杂                      │
  └─────────────────────────────────────────────────────────────┘

  H2 选择位图的决策矩阵:

  需求                    位图    空闲链表    伙伴系统
  ─────────────────────────────────────────────────
  嵌入式 (文件 < 1GB)      ✓最优    可接受     过于复杂
  内存效率 (固定大小)       ✓最优    ✗ 膨胀     ✓ 固定
  实现简单                 ✓最优    ✓ 简单     ✗ 复杂
  与压缩配合               ✓最优    ✗ 难合并   ✓ 可配合
  JVM 内在优化 (BitSet)    ✓最优    ✗          ✗

  H2 的嵌入式数据库定位决定了位图是最优选择
```

### 6.6.9 设计权衡

**位图 vs. 空闲链表：**

| 特性 | 位图 (BitSet) | 空闲链表 (Free List) |
|------|-------------|-------------------|
| 内存开销 | 固定大小 | 与碎片量成正比 |
| 分配速度 | O(N) 扫描 | O(1) 取头节点 |
| 合并释放 | 简单 (clear bits) | 需要合并相邻节点 |
| 碎片信息 | 全局可见 | 仅知链表节点 |

空闲空间管理方案选择矩阵:

                    小文件 (< 1GB)        大文件 (> 1GB)
                    ─────────────         ─────────────
  位图 (BitSet)     ✓ 最优选择             内存 32MB, 仍可接受
                    O(N) 扫描很快          扫描耗时增加

  空闲链表          ✓ 分配 O(1)             ✓ 分配 O(1)
                    ✗ 合并复杂              碎片量大时内存大

  伙伴系统          固定大小块              支持大文件
                    内部碎片                实现复杂

  H2 的选择: 位图
  原因: 嵌入式数据库文件通常 < 1GB
        BitSet 内存效率极高
        JVM 内部优化使扫描极快

**为什么选位图：** H2 是嵌入式数据库，文件大小通常不超过几 GB。位图开销可忽略（1 TB 文件也只需约 32 MB），且 `BitSet.nextClearBit()` 由 JVM 内在优化实现高效扫描。

**first-fit vs. best-fit：** first-fit 分配更快（找到第一个合适的就返回）。best-fit 需要全扫描但碎片更少。H2 选择 first-fit 并配合后台整理（compactMoveChunks）来减轻碎片问题。

分配序列 `allocate(3)`、`free(0,2)`、`allocate(4)` 走两种策略的结果不同：

| 步骤 | First-fit | Best-fit |
| --- | --- | --- |
| `allocate(3)` | 分配 block 0–2 | 分配 block 0–2 |
| `free(0,2)` | block 0–1 变为空闲 | block 0–1 变为空闲 |
| `allocate(4)` | 跳过 block 0–1（太小），分配 block 3–6 | 扫描所有空闲区域：block 0–1 只有 2 块、不够，block 10–20 有 11 块、略大，于是分配 block 10–13 |
| 结果 | block 0–1 成为无法使用的小碎片 | 没有小碎片，但多扫了一遍空闲区域 |

H2 选 first-fit。后台压缩（`compactMoveChunks`）会合并碎片区域。不值得为 best-fit 的额外扫描付代价。


## 6.11 MVStore 平衡（分裂/合并）

如图 6-50 所示，Tokenizer 与 Parser 分两阶段完成 SQL 文本到语法树的转换。

**图 6-50: Tokenizer/Parser 两阶段架构的职责分离**

![图 6-50: Tokenizer/Parser 两阶段架构的职责分离](assets/diagrams/fig-6-50.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-50 -->
<!-- 示意：Tokenizer 与 Parser 两阶段的分工（跨两个文件） -->
两阶段设计的详细职责和数据流转:

  ┌──────────────────────────────────────────────────────────────────┐
  │  阶段 1: Tokenizer (词法分析)                                    │
  │  ┌──────────────────────────────────────────────────────────┐    │
  │  │ 输入: SQL 字符流 SELECT * FROM users WHERE id = 1;       │    │
  │  │                                                          │    │
  │  │ 处理过程:                                                │    │
  │  │   skipWhitespace() -> 忽略空格/制表符/换行               │    │
  │  │   skipSimpleComment()    -> 忽略 -- 注释                 │    │
  │  │   skipBracketedComment() -> 忽略 /* */ 注释              │    │
  │  │   字符分派 -> 选择扫描方法                               │    │
  │  │     'S' -> readIdentifierOrKeyword() -> SELECT -> KEYWORD│    │
  │  │     '*' -> ASTERISK                                      │    │
  │  │     'u' -> readIdentifierOrKeyword() -> users->IDENTIFIER│    │
  │  │     '1' -> readIntegerNumber() -> 1 -> INT               │    │
  │  │     ';' -> SEMICOLON                                     │    │
  │  │                                                          │    │
  │  │ 输出: Token 流 [SELECT, *, FROM, users, WHERE, id, =,1,;]│    │
  │  │       每个 Token 携带: type(short), value(String), 位置  │    │
  │  └───────────────────────┬──────────────────────────────────┘    │
  │                          │                                       │
  │                          ▼                                       │
  │  阶段 2: Parser (语法分析)                                       │
  │  ┌──────────────────────────────────────────────────────────┐    │
  │  │ 输入: Token 流                                           │    │
  │  │                                                          │    │
  │  │ parsePrepared():                                         │    │
  │  │    switch(currentTokenType):                             │    │
  │  │      SELECT -> parseQuery()                              │    │
  │  │        parseSelectExpressions() -> Column(*)             │    │
  │  │        readTableReference()     -> Table(users)          │    │
  │  │        parseExpression()        -> Compare(=, id, 1)     │    │
  │  │                                                          │    │
  │  │ 输出: Prepared (Query/Insert/Update/...)                 │    │
  │  │      包含已解析的 AST, 列引用, 表引用                    │    │
  │  └──────────────────────────────────────────────────────────┘    │
  └──────────────────────────────────────────────────────────────────┘

  分离架构 vs 合一架构对比:

  ───────────────────────────────────────────────────────────────────
  模块性          高 (独立组件)             低 (耦合)
  可测试性        独立测试 Tokenizer        需准备完整 SQL
  可复用性        Tokenizer 可复用          专为解析器定制
  性能            优 (清晰分工)             相当
  维护难度        低 (职责单一)             高 (逻辑交织)
```

如图 6-51 所示，从技术债务的角度评估手工递归下降解析器的长期代价与收益。

**图 6-51: 解析器设计决策的长期影响**
![图 6-51: 解析器设计决策的长期影响](assets/diagrams/fig-6-51.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-51 -->
<!-- 示意：手工递归下降解析器的长期技术债务评估（评分为编者给出） -->
H2 选择手工递归下降解析器的长期影响分析:

  技术债务维度:

  ┌─────────────────────────────────────────────────────────────────┐
  │  维度          │  短期 (1年)        │  长期 (5年+)              │
  ├────────────────┼────────────────────┼────────────────────────── ┤
  │  性能          │  ★ 极优            │  ★ 持续极优               │
  │  代码规模      │  ~8000 行          │  ~10000 行 (+25%)         │
  │  维护成本      │  ★ 低              │  △ 中高 (知识依赖)        │
  │  新SQL支持     │  ★ 快速实现        │  △ 每次需修改代码         │
  │  新人上手      │  △ 需理解全貌      │  ✗ 高 (文档依赖)          │
  │  依赖风险      │  ★ 无外部依赖      │  ★ 零依赖风险             │
  │  兼容性        │  ★ 精确控制        │  ★ 完全自主可控           │
  └────────────────┴────────────────────┴───────────────────────────┘

  ANTLR 方案的长期影响:

  ┌─────────────────────────────────────────────────────────────────┐
  │  维度          │  短期 (1年)        │  长期 (5年+)              │
  ├────────────────┼────────────────────┼────────────────────────── ┤
  │  性能          │  △ 中等            │  △ 中等 (受生成代码限制)  │
  │  代码规模      │  ~300 行文法       │  ~400 行文法 (+少量)      │
  │  维护成本      │  ★ 低 (改文法)     │  ★ 低 (仍改文法)          │
  │  新SQL支持     │  ★ 声明式添加      │  ★ 声明式添加             │
  │  新人上手      │  ★ 声明式语法      │  ★ 熟悉 ANTLR 即可        │
  │  依赖风险      │  △ ANTLR 运行时    │  △ 依赖版本兼容           │
  │  兼容性        │  △ 需适配层        │  △ 适配层需要维护         │
  └────────────────┴────────────────────┴───────────────────────────┘

  结论: H2 的选择符合其嵌入式数据库定位
    性能敏感: 手工解析器快 4x
    零依赖: jar 包更小
    完全控制: 与 MVStore 等深度集成
    SQL 语法稳定: 2005-2025 年核心语法变化小
```

### 6.7.1 核心描述

B-Tree 必须自动维持平衡以保证性能。MVStore 的平衡包括**分裂（页面过大时的分割）**和**合并（树高度折叠）**两个方向。分裂保持树的高度在可控范围，合并防止树过度稀疏。MVStore 平衡机制与检查点、Chunk 整理的交互详见第9章《持久化引擎深度解析》。

**分裂触发条件：**

splitCondition = keyCount > store.getKeysPerPage()
              || (page.getMemory() > store.getMaxPageSize()
                  && keyCount > (isLeaf ? 1 : 2))

其中:
  keysPerPage = 48 (默认，可通过配置调整)
  maxPageSize = 16 KB (默认，可通过配置调整)

触发分裂的两个条件:
  1. 键数量超过页面容量 (keysPerPage)
     → 页面"逻辑上"已满，必须分裂
  2. 内存占用超过阈值且键数量足够
     → 页面"物理上"太大，需要分裂以减少内存占用

  条件 2 的详细解释:
    如果键数量很少（如叶子节点 2 个键）但值很大，导致
    getMemory() 超过 maxPageSize，此时不需要分裂。
    只有键数量足够多时分裂才有意义。
    叶子节点需要 keyCount > 1，内部节点需要 keyCount > 2。
**分裂算法（`MVMap.java:1783-1811`）：**

```java
// MVMap.java:1783-1811
                        p.insertLeaf(-index - 1, key, value);
                        int keyCount;
                        MVStore store = map.store;
                        while ((keyCount = p.getKeyCount()) > store.getKeysPerPage()
                                || p.getMemory() > store.getMaxPageSize()
                                && keyCount > (p.isLeaf() ? 1 : 2)) {
                            long totalCount = p.getTotalCount();
                            int at = keyCount >> 1;
                            K k = p.getKey(at);
                            Page<K,V> split = p.split(at);
                            unsavedMemory += p.getMemory() + split.getMemory();
                            // if root was split, create a new root with two children (increase tree height)
                            if (pos == null) {
                                K[] keys = p.createKeyStorage(1);
                                keys[0] = k;
                                Page.PageReference<K,V>[] children = Page.createRefStorage(2);
                                children[0] = new Page.PageReference<>(p);
                                children[1] = new Page.PageReference<>(split);
                                p = Page.createNode(map, keys, children, totalCount, 0);
                                return new CursorPos<>(p, unsavedMemory, pos);
                            }
                            Page<K,V> c = p;
                            p = pos.page;
                            index = pos.index;
                            pos = pos.parent;
                            p = p.copy();
                            p.setChild(index, split);
                            p.insertNode(index, k, c);
                        }
```


**合并（树深度折叠）：**

```java
// DecisionMaker.decide() 的 REMOVE 分支

case REMOVE:
    if (p.getTotalCount() == 1 && pos != null):
        // 删除后整棵子树只剩一个条目
        // 向上遍历，找到需要折叠的位置
        do:
            p = pos.page        // 向上遍历祖先
            index = pos.index
            pos = pos.parent
        while (p.getKeyCount() == 0 && pos != null)
        // 跳过空内部节点（COW 历史遗留）
        
        // 如果父节点只剩一个子节点 → 折叠
        if (p.getKeyCount() <= 1):
            if (p.getKeyCount() == 1):
                // 用唯一的子节点替换父节点
                p = p.getChildPage(1 - index)
            else:
                // 父节点为空，创建空叶子
                p = createEmptyLeaf()
            return new CursorPos(p, 0, pos)
```

**B-Tree 高度与数据量的关系:**

数据量增长过程中的树高度变化（keysPerPage=48）:

    数据量        树高度        查找所需页面访问数
    ─────────────────────────────────────────────
    100          2            1 (internal) + 1 (leaf) = 2
    2,300        3            2 + 1 = 3
    110,000      4            3 + 1 = 4
    5,000,000    5            4 + 1 = 5

树高度增长过程（从空树开始插入）:

  1. 空树 → 1 个叶子                          高度=1
     [Leaf: k1, k2, ...]

  2. 第一个叶子满 → 分裂 → 创建根             高度=2
     [Root: k48]
      /        \
   [Leaf1]    [Leaf2]

  3. 根满 → 根分裂 → 创建新根                 高度=3
     [NewRoot: k2304]
      /           \
   [Root: k48]  [Root: k2352]
      /  \          /    \
   L1   L2        L3    L4

  4. 根再次满 → 根分裂 → 新根                 高度=4
     [Root: k110592]
      /            \
   ...分裂成两层    ...
   (此时全树可容纳约 11 万个键)

**分裂 vs 合并决策时机:**

```text
<!-- 围栏 ch6-2:PUT-dfd7979d -->
操作     | 触发时机                   | 影响范围         | 传播方向
─────────┼────────────────────────────┼──────────────────┼────────
分裂     | PUT 导致页面超出容量       | 当前路径上的页面  | 向上(自底向上)
合并     | REMOVE 后 totalCount==1    | 整棵树            | 向下(树深度折叠)

分裂的触发条件详细检查:
  while (page is full):
     检查 keyCount > keysPerPage?
     或 getMemory() > maxPageSize && keyCount > minKeys?

合并的触发条件:
  仅当 CursorPos 中检测到 totalCount == 1
  即树中只剩下最后一个有效条目时才折叠
  这意味着大部分 DELETE 操作不会触发合并

  - 分裂频繁发生（每次 PUT 都可能导致）
  - 合并很少发生（只在极端删除后才触发）
  - 这是有意设计: 偏向于更频繁的分裂而非合并
    因为合并的开销（COW 复制大页面）比分裂更高
```

如图 6-52 所示、如图 6-53 所示。

B-Tree 高度随数据量增长的变化 (不同 keysPerPage 配置):

  树高度

**图 6-52: 分裂与合并的非对称性对比**

![图 6-52: 分裂与合并的非对称性对比](assets/diagrams/fig-6-52.svg)

**图 6-53: 树高度与数据量的关系及 keysPerPage 的影响**



```text
<!-- 围栏 ch6-2:6-53 -->
<!-- 示意：keysPerPage 取 16/48/128 时树高度随数据量增长的曲线与容量上限（数值按扇出推算） -->
    │
```
  5 ┤         ╱╲

```text
<!-- 围栏 ch6-2:keysPerPage-d69dca80 -->
    │        ╱  ╲        keysPerPage=16
```
  4 ┤       ╱    ╲      ╱╲

```text
<!-- 围栏 ch6-2:keysPerPage-f517e95f -->
    │      ╱      ╲    ╱  ╲    keysPerPage=48
```
  3 ┤     ╱        ╲  ╱    ╲  ╱╲

```text
<!-- 围栏 ch6-2:keysPerPage-0c0e025a -->
    │    ╱          ╲╱      ╲╱  ╲  keysPerPage=128
```
  2 ┤   ╱            ╱        ╱    ╲

```text
<!-- 围栏 ch6-2:6258f90d -->
    │  ╱            ╱        ╱      ╲
  1 ┤ ╱────────────╱────────╱─────────────▶ 数据量 (log)
    │
    └──────────────────────────────────────
```
     10²  10³   10⁴   10⁵   10⁶    10⁷

  不同 keysPerPage 下的容量上限:

    keysPerPage     高度=2     高度=3     高度=4      高度=5

```text
<!-- 围栏 ch6-2:8f52a8ca -->
    ────────────────────────────────────────────────────────────
```
    16              16         256        4,096       65,536
    32              32         1,024      32,768      1,048,576
    48 (默认)       48         2,304      110,592     5,308,416
    64              64         4,096      262,144     16,777,216
    128             128        16,384     2,097,152   268,435,456

  100 万条记录的理论树高度:
    keysPerPage=16:  log_16(1,000,000) + 1 ≈ 6
    keysPerPage=32:  log_32(1,000,000) + 1 ≈ 5

```text
<!-- 围栏 ch6-2:keysPerPage-2f3c5cbf -->
    keysPerPage=48:  log_48(1,000,000) + 1 ≈ 4.5 → 5
    keysPerPage=64:  log_64(1,000,000) + 1 ≈ 4.3 → 5
    keysPerPage=128: log_128(1,000,000) + 1 ≈ 3.8 → 4
```

  分裂触发的临界点 (keysPerPage=48):

    数据量阶段      触发事件       树高度     扫描页面数

```text
<!-- 围栏 ch6-2:a7edec43 -->
    ─────────────────────────────────────────────────────────
```
    0-47           初始填充       1          1 (叶子直接扫描)
    48             第一次根分裂    2          2 (根+叶子)
    49-2303        稳定增长       2          2
    2304           第二次根分裂    3          3
    2305-11万      稳定增长       3          3
    110592         第三次根分裂    4          4
    11万-530万     稳定增长       4          4

  查找性能与树高度的关系:
    树高度 = N 时， 每次查找需要访问 N 个页面
    如果页面在缓存中: 每次页面访问 ~1 μs
    如果页面在磁盘:  每次页面访问 ~1 ms (1000x 差距)
    因此降低树高度对 I/O 密集型负载尤为重要

  keysPerPage 的调优原则:

```text
<!-- 围栏 ch6-2:keysPerPage-fafd8cf9 -->
    大 keysPerPage → 树矮, 但 COW 复制更大页面
    小 keysPerPage → 树高, 但 COW 复制更小页面
```
    默认 48 是经过实测的平衡点
    内存充足时增大， 写入密集时减小
分裂和合并两个操作在触发条件、影响范围和传播方向上的详细对比:

  分裂 (Split)                                   合并 (Merge)

```text
<!-- 围栏 ch6-2:PUT-233fbaf8 -->
  ┌───────────────────────────────┐               ┌───────────────────────────────┐
  │ 触发: PUT 导致页面超出容量    │               │ 触发: REMOVE 后 totalCount==1 │
  │ 方向: 自底向上传播            │               │ 方向: 树深度折叠 (自上而下)   │
  │ 频率: 每次 PUT 都可能触发     │               │ 频率: 极低 (极端删除后)       │
  │ 数据影响: 增加树高度          │               │ 数据影响: 降低树高度          │
  │ 写放大: 中等 (路径复制)       │               │ 写放大: 极小 (替换父节点)     │
  └───────────────────────────────┘               └───────────────────────────────┘
```

  应用场景中分裂/合并的实际触发概率:

```text
<!-- 围栏 ch6-2:9480e987 -->
    ┌─────────────────────────────────────────────────────────────────┐
    │ 场景                分裂概率    合并概率    树高度趋势          │
    │ ─────────────────────────────────────────────────────────────── │
    │ 顺序插入            100%        0%         增长→稳定            │
    │ 随机插入            80%         0%         增长→稳定            │
    │ 读多写少            20%         0%         稳定                 │
    │ 大量删除后少量数据   5%          5%         可能降低            │
    │ 热点更新            30%         0%         稳定                 │
    │ 全量删除后重建      50%         50%        降低→增长            │
    └─────────────────────────────────────────────────────────────────┘
```

  分裂/合并的执行路径对比:

    分裂路径 (PUT 触发):

```text
<!-- 围栏 ch6-2:PUT-c2954d2c -->
                            ┌──────────────────┐
                            │ PUT(k, v)        │
                            │ → 找到目标叶子   │
                            └────────┬─────────┘
                                     │
                                     ▼
                     ┌───────────────────────────┐
                     │ 检查页面是否超出容量      │
                     │ (keyCount > keysPerPage   │
                     │ 或 getMemory >maxPageSize)│
                     └────┬──────────────┬───────┘
                          │              │
```
                     不超出            超出

```text
<!-- 围栏 ch6-2:5c68a29f -->
                          │              │
                          ▼              ▼
                   ┌────────────┐  ┌──────────────────┐
                   │ 无操作     │  │ 分裂当前页面     │
                   └────────────┘  │中位键提升到父节点│
                                   └────────┬─────────┘
                                            │
                                            ▼
                            ┌───────────────────────────┐
                            │ 父节点为空 (根节点)?      │
                            └────┬──────────────┬───────┘
```
                                YES             NO

```text
<!-- 围栏 ch6-2:85eccfef -->
                                │               │
                                ▼               ▼
                        ┌────────────┐   ┌──────────────┐
                        │ 创建新根   │   │ 检查父节点   │
                        │ 树高度+1   │   │ 是否也满了?  │
                        └────────────┘   └──────┬───────┘
                                                │
                                            ┌───┴───┐
                                            │       │
```
                                           满      不满

```text
<!-- 围栏 ch6-2:a8dac16a -->
                                            │       │
                                            ▼       ▼
                                     ┌────────┐ ┌──────┐
                                     │ 继续分裂 │ │ 完成 │
                                     │ 向上传播 │ └──────┘
                                     └────────┘
```

    合并路径 (REMOVE 触发):

```text
<!-- 围栏 ch6-2:REMOVE-abe005d9 -->
                            ┌──────────────────┐
                            │ REMOVE(k)        │
                            │ → 找到并删除键   │
                            └────────┬─────────┘
                                     │
                                     ▼
                     ┌───────────────────────────┐
                     │ totalCount == 1?          │
                     │ (整棵树只剩 1 个条目)     │
                     └────┬──────────────┬───────┘
```
                         NO              YES

```text
<!-- 围栏 ch6-2:keyCount-044f710b -->
                         │               │
                         ▼               ▼
                  ┌────────────┐   ┌────────────────┐
                  │ 无操作     │   │向上遍历找空节点│
                  └────────────┘   └────────┬───────┘
                                            │
                                            ▼
                            ┌───────────────────────────┐
                            │ 父节点 keyCount ≤ 1?      │
                            └────┬──────────────┬───────┘
```
                                YES             NO

```text
<!-- 围栏 ch6-2:724b4e41 -->
│               │
                                ▼               ▼
                        ┌────────────┐   ┌──────────────┐
                        │用唯一子节点│   │ 不合并       │
                        │ 替换父节点 │   └──────────────┘
                        │ 树高度-1   │
                        └────────────┘
```

### 6.7.2 叶子页面分裂前后对比

如图 6-54 所示，叶子页分裂的前后：`split at = keyCount >> 1` 把五把键从中位数切开。


**图 6-54: 叶子页面分裂前后对比**

![图 6-54: 叶子页面分裂前后对比](assets/diagrams/fig-6-54.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-54 -->
<!-- 示意：叶子页按中位数分裂的前后对比与父节点的 setChild/insertNode 更新 -->
分裂前 (叶子页面存储 5 个键值对):

  ┌──────────────────────────────────────────────────────────────┐
  │ Leaf Page:                                                   │
  │  [apple→v1] [banana→v2] [cherry→v3] [date→v4] [elderberry→v5]│
  │  keyCount=5  size>keysPerPage(4) → 需要分裂                  │
  └──────────────────────────────────────────────────────────────┘

分裂 (取中位数 at=2):

      左半部分                  中位键                    右半部分
  ┌───────────────┐            "cherry"               ┌───────────────────┐
  │ [apple→v1]    │       (提升到父节点)               │ [date→v4]         │
  │ [banana→v2]   │  ──────────────────────────────▶  │ [elderberry→v5]   │
  │ keyCount=2    │                                    │ keyCount=2        │
  └───────────────┘                                    └───────────────────┘

分裂后父节点的变化:

  父节点 (NonLeaf) 分裂前:
    keys:      ["blueberry"]
    children:  [getChildPage(0)]

  父节点 (NonLeaf) 分裂后:
    keys:      ["blueberry", "cherry"]
    children:  [getChildPage(0), getChildPage(1)]
              (通过 setChild + insertNode 插入)

分裂传播: 如果父节点也满了 → 继续向上分裂 → 直到根节点
```

split at = keyCount >> 1 的中位数分裂效果：

  分裂前（叶子页面，keysPerPage=4，当前键数=5）：

    Leaf Page (已满):
      keys:   [ "apple", "banana", "cherry", "date", "elderberry" ]
      values: [ v1,       v2,       v3,       v4,     v5          ]
      keyCount = 5 > 4(keysPerPage) → 需要分裂

  计算分裂点:
    at = keyCount >> 1 = 5 >> 1 = 2
    中位键 = keys[2] = "cherry"

  分裂中:

    左页 (保留原 page 引用):
      keys[0..2-1] = [ "apple", "banana" ]
      values[0..2-1] = [ v1, v2 ]
      keyCount = 2

    右页 (新创建的 split):
      keys[2..5-1] = [ "date", "elderberry" ]
      values[2..5-1] = [ v4, v5 ]
      keyCount = 2

    中位键 "cherry" 被提升到父节点

  分裂后:

    父节点 (NonLeaf):
      keys:   [ "cherry" ]    ← 插入的中位键
      children: [ 左页， 右页 ]
      之前: 父节点指向左页
      之后: 父节点指向左页 和 右页（通过 setChild + insertNode）

    效果:
      - 左页: "apple", "banana"
      - 右页: "date", "elderberry"
      - "cherry" 作为分隔键在父节点中
      - 两个页面各有 2 个键，有空闲空间容纳新插入

  不同 keysPerPage 下的分裂效果：

    keysPerPage     分裂前键数    分裂点(>>1)    左页键数    右页键数
        4               5            2             2           2
        4               6            3             3           3
        16              17           8             8           8
        48              49           24            24          24
        48              60           30            30          30

    中位数分裂保证:
      - 左右两页键数相差 ≤ 1
      - 分裂后每个页面至少 50% 填充率
      - 树高度保持平衡

**页面分裂的视觉化表示:**


分裂点在代码里是一行算术。写入分支取 `at = keyCount >> 1`。`Page.split()` 再把这个键数组劈成两半（`MVMap.java:1792`）。触发条件是键数超过 `MVStore.getKeysPerPage()`。
或者页内存超过 `MVStore.getMaxPageSize()` 且键数还够分。判据在 `MVMap.java:1786`。叶子页那份实现按键与值各切一半（`Page.java:1572`）。

### 6.7.3 根节点分裂创建新层

如图 6-55 所示，树会真正长高的时机：根节点满了，分裂出一个新根，整棵树下沉一层。


**图 6-55: 根节点分裂创建新层**

![图 6-55: 根节点分裂创建新层](assets/diagrams/fig-6-55.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-2:6-55 -->
<!-- 示意：根节点分裂引起的树高增长与 keysPerPage 决定的容量上限 -->
树高度随数据量增加的渐进变化（keysPerPage=48）:

  阶段   | 数据量    | 树高度 | 结构示意
  ───────┼───────────┼───────┼────────────────────────────────
  初始   | 0         | 1     | [Leaf]
  填充   | 0~47      | 1     | [Leaf: k1..k47]
  第一次  | 48        | 2     | [Root]→[Leaf1][Leaf2]
  分裂   |           |       |
  填充   | 49~2303   | 2     | [Root: k48]→48个叶子
  第二次  | 2304      | 3     | [Root]→2层内部节点→叶子
  分裂   |           |       |
  填充   | 2305~11万  | 3     | 内部节点逐步填满
  第三次  | 110592    | 4     | [Root]→3层内部节点→叶子
  分裂   |           |       |

  高度增长的临界点:
    高度=2: 可容纳 48 个键
    高度=3: 可容纳 48*48 = 2,304 个键
    高度=4: 可容纳 48*48*48 = 110,592 个键
    高度=5: 可容纳 48^4 ≈ 530 万个键

  增长公式: maxKeys = keysPerPage^(height-1)
  每次根节点分裂后,容量提升 keysPerPage 倍

    keysPerPage=48: log_48(1,000,000) + 1 ≈ 4.5 → 高度 5
    keysPerPage=64: log_64(1,000,000) + 1 ≈ 4.3 → 高度 5
    keysPerPage=128: log_128(1,000,000) + 1 ≈ 3.8 → 高度 4
```

根节点分裂——树高度增加的唯一时机：

  分裂前: 树高度 = 2

         [Root] ← 根节点已满
        /   |   \
     Leaf1  Leaf2  Leaf3
      (数据)

  分裂中:

    根节点分裂:
      at = keyCount >> 1 = 中位键
      split = root.split(at)
      
      中位键 = keys[at]
      左子 = root (分裂后的左半部分)
      右子 = split (分裂后的右半部分)

  分裂后: 树高度 = 3

          [NewRoot]       ← 创建新根节点
          /       \
       [Root]    [split]  ← 原根分解为两个内部节点
      /  |  \    /  |  \
    L1   L2  L3 L4  L5  L6

    新根节点的结构:
      newRoot = new NonLeaf(
          keys: [中位键],
          children: [root(左半), split(右半)],
          totalCount: 原根.totalCount
      )

    树高度从 2→3，数据分布更均衡

  连续分裂的传播（示例）:

    插入序列导致连续分裂（自底向上）:

    1. 叶子 L1 已满:
       分裂 L1 → 中位键 k1 提升到父节点 N1

    2. 父节点 N1 已满（插入了 k1 后）:
       分裂 N1 → 中位键 k2 提升到根节点 Root

    3. 根节点 Root 已满（插入了 k2 后）:
       分裂 Root → 创建新根 NewRoot
       树高度 +1

    这个传播过程是迭代的（while 循环），而非递归：
      每次分裂后检查当前节点是否是根
      如果是根且满了 → 创建新根
      如果不是根 → 继续检查父节点

  树高度增长的条件:
    - 只在根节点分裂时发生
    - 高度增长使 B-Tree 保持对数时间复杂度
    - 典型的 100 万条记录树高度不超过 4

**树高度增长过程对比:**


如图 6-57 所示、如图 6-56 所示。

**图 6-56: 根节点分裂与容量增长的关系**
![图 6-56: 根节点分裂与容量增长的关系](assets/diagrams/fig-6-56.svg)

**图 6-57: 自底向上分裂传播的示例**

![图 6-57: 自底向上分裂传播的示例](assets/diagrams/fig-6-57.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-57 -->
<!-- 示意：根节点分裂自底向上传播的步骤与容量增长（步骤取自 MVMap） -->
根节点分裂触发的树高度增长和数据容量关系:

  根节点分裂触发流程:

  ┌─────────────────────────────────────────────────────────────────┐
  │  触发条件: 根节点已满 (keyCount > keysPerPage)                  │
  │                                                                 │
  │  执行步骤:                                                      │
  │  1. at = keyCount >> 1            // 中位数位置                 │
  │  2. k = root.getKey(at)           // 中位数键 (提升到新根)      │
  │  3. split = root.split(at)        // 右半部分成为新的子节点     │
  │  4. newRoot = new NonLeaf(        // 创建新根                   │
  │       keys=[k],                    // 只有中位数键              │
  │       children=[root, split])      // 左右子节点                │
  │  5. root = newRoot                // 更新树根引用               │
  │  6. 树高度 +1                                                   │
  │                                                                 │
  │  分裂前:                        分裂后:                         │
  │  [Root: 满]                    [NewRoot: k]                     │
  │   /  |  \       ------>       /          \                      │
  │  L1  L2  L3               [Root: 左半]  [Split: 右半]           │
  │                             /  |  \      /  |  \                │
  │                            L1  L2  L3   L4  L5  L6              │
  └─────────────────────────────────────────────────────────────────┘

  容量增长公式:
    树高度为 h 时, 最大键数 = keysPerPage^(h-1)

    keysPerPage   h=1      h=2       h=3        h=4          h=5
    ─────────────────────────────────────────────────────────────────
    16            0        16        256        4,096        65,536
    32            0        32        1,024      32,768       1,048,576
    48 (默认)     0        48        2,304      110,592      5,308,416
    64            0        64        4,096      262,144      16,777,216
    128           0        128       16,384     2,097,152    268,435,456

    100 万条记录需要的树高度:
      keysPerPage=48: 高度 5 (可容纳 530 万)
      keysPerPage=64: 高度 5 (可容纳 1677 万)
      keysPerPage=128: 高度 4 (可容纳 209 万)

  分裂传播的结构变化:
    每次根节点分裂 -> 树高度 +1 -> 查找路径增加 1 个页面访问
    但容量提升 keysPerPage 倍
    从 O(N) 扫描变为 O(log N) 查找
```
一次 PUT 操作引发的完整分裂传播过程 (从叶子到根):

  初始树 (高度=2, keysPerPage=4):

           [Root: 10, 20, 30]
          /    |     |      \
     [Leaf1] [Leaf2] [Leaf3] [Leaf4]
     (1,3,5) (11,13) (21,23) (31,33)

```text
<!-- 围栏 ch6-2:PUT-f123c0f6 -->
  操作: PUT(25) → 插入到 Leaf3 (已满, 5 个键=1,3,5,21,23)

  步骤 1: 检查 Leaf3 → keyCount=5 > 4 → 需要分裂
```
    at = 5 >> 1 = 2
    中位键 = Leaf3.keys[2] = 5
    split = Leaf3.split(2)
    左: keys=[1,3]  右: keys=[21,23,25] (插入 25 后)

           [Root: 10, 20, 30]
          /    |     |      \
     [Leaf1] [Leaf2] [L3'] [L3-Split] [Leaf4]
                      (1,3)  (21,23,25)

  步骤 2: Root 插入中位键 5 和 split 引用
    Root 现在有 5 个键: [5, 10, 20, 30]

```text
<!-- 围栏 ch6-2:keyCount-2014b2e1 -->
    keyCount = 5 > 4 → Root 也需要分裂!
```
    at = 5 >> 1 = 2
    中位键 = Root.keys[2] = 20
    split = Root.split(2)
    左: keys=[5,10]  右: keys=[30]

           [Root: 20] ← 新根
          /           \
     [Root-L: 5,10]  [Root-R: 30]
      /   |   |   \    |        \
    L1   L2  L3'(L3-S) L4       (Leaf4)
                   ↑                   ↑
                21,23,25              31,33

```text
<!-- 围栏 ch6-2:5ce5de47 -->
  树高度从 2→3!
```

  各步骤的 COW 复制代价:

    步骤    复制的页面       新页面      总写入

```text
<!-- 围栏 ch6-2:fd490f28 -->
    ───────────────────────────────────────────────
```
    1        Leaf3'          L3-Split    2 个叶子
    2        Root-L, Root-R  NewRoot     3 个内部节点
    总计     5 个页面复制                 5 个页面写入

  自底向上传播 vs 自顶向下分裂:

    自底向上 (H2 方式):

```text
<!-- 围栏 ch6-2:PUT-33705177 -->
      PUT 到达目标叶子 → 如果满则分裂 → 插入父节点
      → 如果父节点满则继续分裂 → ... → 直到根
```
      优点: 只在必要时分裂， 传播路径确定

    如图 6-58 所示，自顶向下 (传统 B-Tree):
      插入路径上预先分裂所有满节点
      优点: 不需要向上传播， 一次遍历完成
      缺点: 预测性分裂， 可能做不必要的工作

长高只发生在写入栈到底的时候。`pos` 为空说明刚分裂的就是根。于是 `Page.createNode()` 造出一个新根（`MVMap.java:1801`）。中位键和两个子引用都挂在它下面，树因此下沉一层。
非根的场合只需回填父层。`Page.setChild()` 换掉被劈开的那个子引用（`MVMap.java:1809`）。`Page.insertNode()` 再把中位键补进父页（`MVMap.java:1810`）。
整条路径由 `MVMap.operate()` 从叶子向上走一遍（`MVMap.java:1884`）。

### 6.7.4 合并时树折叠过程

**图 6-58: 合并时树折叠过程**

```java
合并（树折叠）的完整过程：

  场景: 一棵树经过多次删除操作，节点数量逐渐减少

  初始树（高度=3）:

          [Root: 10]
         /          \
      [N1: 5]      [N2: 20, 30]
      /      \      /    |    \
    [L1]    [L2]  [L3] [L4]  [L5]
    (1,4)   (6,8) (15) (25) (35,40)

  删除键 1, 4, 6, 8 后:

          [Root: 10]
         /          \
      [N1: 5]      [N2: 20, 30]
      /      \      /    |    \
    [ ]     [ ]   [L3] [L4]  [L5]
    (空)    (空)

    N1 没有存活键了！（keyCount = 0）
    N1 的两个子节点都是空的叶子

  树折叠开始:

    DecisionMaker REMOVE 分支:
      检测到 totalCount == 1 (树中仅剩 1 个有效条目)
      
      // 向上遍历
      pos = CursorPos(L2 → N1 → Root)
      
      do:
          p = pos.page       // L2(空) → N1(空) → Root
          index = pos.index
          pos = pos.parent
      while (p.getKeyCount() == 0 && pos != null)

      // 检查 Root: getKeyCount() == 1
      // Root 只剩一个子节点 N2
      if (p.getKeyCount() <= 1):
          if (p.getKeyCount() == 1):
              p = p.getChildPage(1 - index)
              // 用 N2 替换 Root
          
          return new CursorPos(p, 0, pos)

  折叠后（高度=2）:

          [N2: 20, 30]     ← N2 提升为根
          /    |    \
        [L3] [L4]  [L5]
        (15) (25)  (35,40)

  树高度从 3→2！

  另一个合并场景——根折叠为单个叶子：

          [Root: 5]
         /         \
      [Leaf1]     [Leaf2]
      (1,2,3)     (7,8,9)

  删除所有值:
    删除 7, 8, 9 → Leaf2 为空 → totalCount = 3
    删除 1, 2 → Leaf1 只剩 [3] → totalCount = 1
    
    触发折叠:
      Root.getKeyCount() = 1 (只剩 "5" 这个键)
      用 Leaf1 替换 Root

  折叠后:

          [Leaf1: 3]
          (只有一个键)

  树高度从 2→1！

  合并策略的保守性:
    H2 不会进行"相邻节点合并"（即当节点填充率低于 50% 时
    与兄弟节点合并）。它只在 totalCount == 1 时折叠树深度。
    这是有意设计的：
    - 嵌入式数据库以读为主，稍低的填充率不是问题
    - 避免频繁合并带来的写放大
    - 保留空闲空间可能避免后续插入时的分裂
```

如图 6-59 所示，H2 的保守合并策略仅在 totalCount == 1 时触发。这与常见的提前合并（50% 阈值）形成鲜明对比。

**合并 vs 提前合并策略对比:**

```text
<!-- 围栏 ch6-2:tCount-b9283391 -->
特性                | H2 的保守合并(tCount=1)      | 提前合并(50%阈值)
────────────────────┼──────────────────────────────┼────────────────────────────
触发条件            | 仅 totalCount == 1          | 节点填充率低于 50%
触发频率            | 极低(仅极端删除后)           | 中高(每次删除都可能触发)
写放大              | 极少                         | 中(需要复制相邻节点)
子节点稳定性        | 高(引用变化极少)              | 低(频繁合并/分裂循环)
CPU 开销            | 几乎为 0                     | 每次删除后检查
适用场景            | 读多写少(嵌入式)              | 写多读少(OLTP)

H2 的保守设计的合理性:
  1. COW 下合并的成本极高(需要复制所有涉及页面)
  2. 嵌入式场景以读为主, 稍低的填充率影响不大
  3. 保留空闲空间可能避免后续插入时的分裂
  4. 对删除频繁的负载, 不做提前合并避免"删除→合并→插入→分裂"循环

合并场景的状态示意:


  删除前:                       删除大部分键后:
  [Root: balance]               [Root: balance]
   /            \                 /            \
  [N1]         [N2]             [empty]       [N2]
  /  \         /  \                           /  \
 [L1][L2]    [L3][L4]                      [L3][L4]

                                → 触发折叠: 用 N2 替换 Root
                                → 树高度从 3 降为 2
```
从三个视角看合并时的树折叠：如图 6-60 所示，「删除操作触发树折叠的完整路径」；如图 6-59 所示，「合并策略的保守性分析」；如图 6-59 所示，「合并策略的保守性对比」。完整路径说明折叠从哪一层开始。保守性分析与对比说明合并为什么敢在兄弟节点之间就地做而不必回到根。如图 6-60 所示。


如图 6-59 所示，同一组数据换个角度看：合并策略为什么宁可少搬也不多搬。
**图 6-59: 合并策略的保守性对比**
![图 6-59: 合并策略的保守性对比](assets/diagrams/fig-6-59.svg)

**图 6-60: 删除操作触发树折叠的完整路径**

![图 6-60: 删除操作触发树折叠的完整路径](assets/diagrams/fig-6-60.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-60 -->
<!-- 示意：H2 保守合并与提前合并两种策略的维度对照 -->
H2 保守合并策略 vs 提前合并策略在各维度的详细对比:

  ┌──────────────────────────────────────────────────────────────────┐
  │  评估维度         │  H2 保守合并(tCount=1) │  提前合并(50%)      │
  ├────────────────────┼────────────────────────┼────────────────────┤
  │  触发条件          │  totalCount == 1        │  填充率 < 50%     │
  │                    │  (整树仅剩 1 条目)      │  (邻居节点合并)   │
  ├────────────────────┼────────────────────────┼────────────────────┤
  │  触发频率          │  ★ 极低                │  △ 中高            │
  │  写入密集型        │  永不触发               │  持续触发         │
  ├────────────────────┼────────────────────────┼────────────────────┤
  │  写放大            │  ★ 极小 (0-1x)         │  △ 中 (6.2-5x)     │
  │                    │  只复制父节点引用       │  复制多个页面     │
  ├────────────────────┼────────────────────────┼────────────────────┤
  │  空间利用率        │  △ 可能低 (50%)        │  ★ 高 (50%+)       │
  │                    │  页数翻倍但高度+1       │  维持紧凑结构     │
  ├────────────────────┼────────────────────────┼────────────────────┤
  │  实现复杂度        │  ★ 简单                │  △ 复杂            │
  │                    │  替换父节点引用即可      │  需处理兄弟节点  │
  ├────────────────────┼────────────────────────┼────────────────────┤
  │  查询性能影响      │  ★ 几乎无影响           │  ★ 无影响         │
  │                    │  树高度最多+1           │  结构紧凑维持     │
  ├────────────────────┼────────────────────────┼────────────────────┤
  │  适用场景          │  读多写少 (嵌入式)      │  写多读少 (OLTP)  │
  │                    │  H2 的主要设计目标      │  传统数据库场景   │
  └────────────────────┴────────────────────────┴────────────────────┘

  100 万条记录的场景模拟:

  ─────────────────────────────────────────────────────────────────────
  10%        0              10              0            1.5x
  30%        0              80              0            3.0x
  50%        0              400             0            5.0x
  70%        0              900             0            8.0x
  90%        0              2000            0            12.0x
  99%        1              5000            0.5x         15.0x
  99.9%      1              10000           0.5x         20.0x
```

如图 6-61 所示，`totalCount == 1` 这个触发条件在不同数据量下的概率：条目越少越容易合并。

totalCount == 1 触发条件在不同数据量下的触发概率:
**图 6-61: 合并触发条件概率分析**


```text
<!-- 围栏 ch6-2:6-61 -->
<!-- 示意：totalCount == 1 在不同剩余条目数下的触发概率（概率为估算） -->
  ┌───────────────────────────────────────────────────────────────┐
  │  剩余条目  │  触发概率  │  典型场景         │  合并是否触发   │
  ├────────────┼────────────┼───────────────────┼─────────────────┤
  │  > 1000    │  几乎为 0  │  稳定运行期        │  永不触发      │
  │  1000      │  0.1%      │  删除 99.9% 后    │  几乎不触发     │
  │  100       │  1%        │  删除 99.99% 后   │  极低概率触发   │
  │  10        │  10%       │  几乎清空          │  可能触发      │
  │  5         │  20%       │  接近清空          │  低概率触发    │
  │  2         │  50%       │  仅剩 2 条目       │  可能触发      │
  │  1         │  100%      │  仅剩 1 条目       │  触发!         │
  └────────────┴────────────┴───────────────────┴─────────────────┘
```

100 万条记录的删除场景可以按删除比例读成一张表：

| 删除量 | 剩余 | 触发合并的概率 |
| --- | --- | --- |
| 50 万 | 50 万 | 不触发 |
| 90 万 | 10 万 | 不触发 |
| 99 万 | 1 万 | 几乎为 0 |
| 99.9 万 | 1000 | 0.1% |
| 99.99 万 | 100 | 1% |

阈值来自上表最后一行：填充率降到 1/1000 以下才谈得上触发，所以删除一半记录不会引起任何合并动作。

  合并策略对比总结:

```text
<!-- 围栏 ch6-2:df9cdfe4 -->
  ┌──────────────────────────────┬─────────────────┬────────────────┐
  │ 特性                        │ H2 保守合并     │ 提前合并(50%)   │
  ├──────────────────────────────┼─────────────────┼────────────────┤
  │ 写放大 (删除 50% 后)        │ 0 (不触发)      │ 3-5x            │
  │ 写放大 (删除 90% 后)        │ 0 (不触发)      │ 8-12x           │
  │ 页面填充率                  │ 可能 50%        │ 维持 50%+       │
  │ 树高度影响                  │ 最多 +1         │ 无影响          │
  │ 实现复杂度                  │ 简单            │ 复杂            │
  │ 适用负载                    │ 读多写少         │ 写多读少       │
  └──────────────────────────────┴─────────────────┴────────────────┘
```

  结论: H2 的保守设计最适合嵌入式读多写少场景
H2 保守合并策略 vs 提前合并策略的详细对比分析:

  不同负载下两种合并策略的行为差异:

    负载类型         H2 保守合并           提前合并 (50%阈值)

```text
<!-- 围栏 ch6-2:fec9a4e8-1 -->
    ─────────────────────────────────────────────────────────────
```
    顺序插入         永不触发              永不触发
    随机插入         永不触发              永不触发
    删除 10% 数据    永不触发              可能触发多次
    删除 50% 数据    永不触发              频繁触发
    删除 90% 数据    极低概率触发           大量触发
    删除 99% 数据    可能触发 (totalCount=1) 持续触发

  提前合并的代价分析:

    提前合并的完整过程:
      1. 检测节点填充率 < 50%
      2. 查找相邻兄弟节点
      3. 合并两个节点的数据
      4. 更新父节点引用
      5. 可能触发父节点的级联合并

    提前合并的写放大:
      合并 1 个节点 = 复制至少 3 个页面 (自身+兄弟+父节点)

```text
<!-- 围栏 ch6-2:10966156 -->
      合并后如果数据增长回 50%+ → 需要再次分裂
```
      分裂 + 合并循环 = 大量不必要的写操作

  写放大系数对比:

    负载             H2 保守合并      提前合并

```text
<!-- 围栏 ch6-2:e5116c13 -->
    ─────────────────────────────────────────────
```
    稳定状态         0 (永不触发)      0-0.5x
    删除 50%         0                2-3x
    删除 90%         0                5-8x

```text
<!-- 围栏 ch6-2:80285d12 -->
    删除后重新插入    0-0.5x           5-10x (合并→分裂循环)
```
    批量删除 99%     0.5-1x           8-12x

  决策矩阵: H2 vs 提前合并

    考虑因素          H2 选择                     理由

```text
<!-- 围栏 ch6-2:fec9a4e8-2 -->
    ─────────────────────────────────────────────────────────────
```
    写放大           优先低写放大                 嵌入式存储写入寿命有限
    实现复杂度       简单                         只检查 totalCount==1
    填充率损失       可接受 (树高最多+1)           二分查找多 1 步而已
    适用场景         读多写少 (典型负载)           H2 的嵌入式定位
    最差表现         50% 填充率 (页数翻倍)         页数翻倍但仍是 log N

    结论:
      H2 的保守合并策略是适合嵌入式数据库的正确选择
      提前合并在 OLTP 高写入负载下有意义
      但 H2 的主要设计目标是嵌入式只读/混合负载
从初始树到完全折叠的完整过程演示:

  初始树 (高度=3):

               [Root: 50]
              /                   [N1: 20]      [N2: 70, 90]
         /      \       /    |     \
      [L1]    [L2]   [L3] [L4]   [L5]
     (10,15) (30,40) (60) (80) (100,110)

  阶段 1: 删除 L1 的所有数据

```text
<!-- 围栏 ch6-2:083d815a -->
    删除 10, 15 → L1 为空
```

               [Root: 50]
              /                   [N1: 20]      [N2: 70, 90]
         /      \       /    |     \
      [空]    [L2]   [L3] [L4]   [L5]
             (30,40) (60) (80) (100,110)

    N1.keyCount = 1 (仅剩键 20, 指向 [空] 和 L2)

```text
<!-- 围栏 ch6-2:totalCount-881a43aa -->
    totalCount 尚未为 1 → 暂时不触发合并
```

  阶段 2: 删除 L2 的数据

```text
<!-- 围栏 ch6-2:d9893e6d -->
    删除 30, 40 → L2 为空
```

               [Root: 50]
              /                   [N1: 20]      [N2: 70, 90]
         /      \       /    |     \
      [空]    [空]   [L3] [L4]   [L5]

    N1.keyCount = 1 (指向两个空节点)
    totalCount = 3 (L3:1, L4:1, L5:2)

  阶段 3: 删除 L4 的数据

```text
<!-- 围栏 ch6-2:54d59b9e -->
    删除 80 → L4 为空
```
    totalCount = 2 (L3:1, L5:2)

  阶段 4: 删除 L3 的数据

```text
<!-- 围栏 ch6-2:4a0e938c -->
    删除 60 → L3 为空
```
    totalCount = 1! (只有 L5 有 2 个键... 等等)

    等等， 删除 60 后 totalCount = 2 (L5 有 100, 110)
    还需要删除更多...

  阶段 4 (修正): 删除 L5 的一条数据

```text
<!-- 围栏 ch6-2:aa34bb02 -->
    删除 100 → L5 还剩 [110]
```
    totalCount = 1!

  触发合并:

    CursorPos 检测到 totalCount == 1
    do-while 循环向上遍历:
      当前: CursorPos(L5: {value=110})

```text
<!-- 围栏 ch6-2:e43aab41 -->
        → parent = N2 → index = 2
```
      检查 N2.keyCount = 2 ≠ 0

```text
<!-- 围栏 ch6-2:daded1a6 -->
      while 条件不满足 → 停止向上
```

    然后检查 N2.keyCount ≤ 1?

```text
<!-- 围栏 ch6-2:keyCount-f878cb04 -->
    N2.keyCount = 2 > 1 → 不合并!
```

    等等， 为什么 totalCount=1 但 N2 还有 2 个键?

    totalCount 是整个树的条目总数
    totalCount=1 表示整棵树只剩 1 个有效条目
    那为什么 N2 还有 2 个键?

    让我重来... 更简单的场景:

  简化场景: 树中只有 1 个条目

               [Root: 5]
              /                   [Leaf1]     [Leaf2]
          (1,2,3)     (7,8,9)

```text
<!-- 围栏 ch6-2:Leaf2-d1ca6c47 -->
    删除 7, 8, 9 → Leaf2 为空 → totalCount = 3
    删除 1, 2 → Leaf1 只剩 [3] → totalCount = 1
```

    触发合并:
      从 Leaf1 开始向上遍历:
      Root.keyCount = 1 (只剩键 5)

```text
<!-- 围栏 ch6-2:Root-ed5f9fbd -->
      Root.keyCount ≤ 1 → 折叠!
```
      Root 用唯一下级 Leaf1 替换自身

    折叠后:

               [Leaf1: 3]
               (一个键)

```text
<!-- 围栏 ch6-2:470bb7cb -->
    树高度从 2→1!
```

  如图 6-62 所示，H2 合并策略总结:
    只当树中仅剩 1 个有效条目时触发
    用唯一存活的子节点替换父节点
    一次折叠减少一层树深度
    不会提前合并低填充率节点

折叠不是合并兄弟页，而是让只剩一个孩子的节点退位。入口是 `MVMap.remove()` 的 REMOVE 分支（`MVMap.java:1748`）。只有叶子的 `totalCount == 1` 才往上走。走到 `keyCount <= 1` 的节点就用唯一的孩子顶替。
用的是 `Page.getChildPage()`。顶替在 `MVMap.java:1761`。一路连一个键都不剩，就换成空叶子。空叶子在 `MVMap.java:1769`。其余情况只是拷贝：`Page.copy()` 加 `Page.remove()`。页本身不缩，见 `MVMap.java:1774`。

### 6.7.5 内存阈值触发分裂

**图 6-62: 内存阈值触发分裂**

```java
页面大小阈值（maxPageSize）触发的分裂：

  maxPageSize 的配置影响:

    maxPageSize = 16384 (16 KB, 默认值)
    
    当 Page.getMemory() > maxPageSize 且 keyCount 足够时触发分裂
    即使 keyCount 没有超过 keysPerPage

  对比场景:

    场景 A: 键小值大 (如存储大字符串)
      keys:   ["k1", "k2", "k3"]
      values: ["a" + "x"*1000, "b" + "y"*1000, "c" + "z"*1000]
      
      keyCount = 3 < keysPerPage(48)
      getMemory() = 键(30B) + 值(3000B) + 对象开销(64B) ≈ 3094B
      
      如果继续插入:
        keyCount = 4
        getMemory() = 4125B > maxPageSize(4096)
        keyCount(4) > (isLeaf ? 1 : 2) → true (叶子)
        → 触发分裂！

      分裂 point = 4 >> 1 = 2
      中位键 = keys[2]
      左页: keys[0..1], 右页: keys[2..3]

    场景 B: 键大值小 (如长字符串键)
      keys:   ["key_with_long_prefix_1", "key_with_long_prefix_2", ...]
      values: [1, 2, 3, 4, 5]
      
      5 个键:
        getMemory() = 5*40(键) + 5*4(值引用) + 对象开销 ≈ 244B
        maxPageSize 远未达到
      
      30 个键:
        getMemory() = 30*40 + 30*4 + 64 ≈ 1384B
        仍远小于 maxPageSize
        
      只有当键数量接近 keysPerPage 时才会触发分裂
      这实际上是 keysPerPage 条件先触发

  内存阈值与 keysPerPage 的相互作用:

    ┌─────────────────────────────────────────────────────────────┐
    │  maxPageSize         keysPerPage        主导条件            │
    │  ───────────────────────────────────────────────────────────│
    │  小(1 KB)            大(128)            maxPageSize         │
    │  中等(16 KB)         中等(48)           两者皆可            │
    │  大(16 KB)           小(16)             keysPerPage         │
    └─────────────────────────────────────────────────────────────┘

    H2 默认值:
      maxPageSize = 16 KB
      keysPerPage = 48
      在典型负载下，keysPerPage 条件先触发
      maxPageSize 作为安全阀防止页面过大

  keysPerPage 和 maxPageSize 的配置:

    // 创建 MVStore 时配置
    MVStore.Builder()
        .keysPerPage(64)       // 每个页面最多 64 个键
        .maxPageSize(8192)     // 每个页面最多 8 KB
        .open();

    调整的影响:
      增大 keysPerPage:
        + 树深度减小 (扇出增加)
        + 分裂频率降低
        - 每次 COW 复制更多数据
        - 二分查找每次比较更多

      增大 maxPageSize:
        + 更大的页面容纳更多键值对
        + 适合存储大值
        - 内存占用增加
        - COW 复制成本更高

  分裂/合并的权衡:

    频繁分裂 + 频繁合并 vs 较少分裂 + 较少合并:

    频繁分裂:
      + 页面更小，COW 复制更快
      + 内存使用更紧凑
      - 树更深，每次查找更多跳转
      - 写放大增加

    较少分裂:
      + 树更浅，查找更快
      + 写放大更少
      - 页面更大，COW 复制更贵
      - 内存使用更多

    H2 的选择: 适中的 keysPerPage(48)
      这个值在大多数场景下提供了良好的折衷
      页面大小 ≈ 48 * (平均键大小 + 平均值大小) + 对象开销
      通常在 2-8 KB 范围内，与默认 maxPageSize(16 KB)匹配良好
```

**内存阈值与 keysPerPage 的协同触发示例:**

```text
<!-- 围栏 ch6-2:INT-626c87fa -->
场景: 存储带有大文本字段的记录

记录格式: {id: INT, content: VARCHAR(2000)}

叶子页面中的 3 条记录:
  keys:   [1, 2, 3]
  values: ["大文本...2000字", "大文本...2000字", "大文本...2000字"]

内存计算:
  keys 数组: 3 * 4B (Integer) = 12B
  values 数组: 3 * 4B (引用) + 3 * 2000B (String) ≈ 6012B
  页面对象开销: ~64B
  总内存: 12 + 6012 + 64 ≈ 6088B > maxPageSize(4096)

  keyCount=3, keysPerPage=48 → 逻辑上未满
  getMemory()=6088 > 4096 → 物理上已满
  keyCount=3 > 1(isLeaf) → 满足条件 → 触发分裂！

分裂结果:
  左页: keys[0..1] = [1, 2]  内存≈4056B < 4096 ✓
  右页: keys[2..2] = [3]     内存≈2068B ✓

这对性能的影响:
  如果不按内存阈值分裂, 页面会持续增长:
    5 条记录: 内存≈10KB → COW 复制代价 10KB
    10 条记录: 内存≈20KB → COW 复制代价 20KB
  按阈值 4KB 分裂后:
    页面大小控制在 4KB 以内
    COW 复制代价控制在 4KB 以内
    但树高度会增加(因为每个页面容纳的键更少)
```

两个上限来源不同。键数上限问 `MVStore.getKeysPerPage()`（`MVStore.java:278`）。缺省 48 是配置项，
不走推导。内存上限问 `MVStore.getMaxPageSize()`。取的是文件存储的页大小（`MVStore.java:1193`）。判据放在 `MVMap.put()` 写入之后的循环里。任一上限被突破就分裂一次（`MVMap.java:1786`）。

### 6.7.6 实现位置

| 文件 | 类/方法 | 行号 | 职责 |
|------|---------|------|------|
| `mvstore/MVMap.java` | `DecisionMaker.decide()` | 1724-1813 | 分裂 + 合并的驱动逻辑 |
| `mvstore/Page.java` | `Page.split(int)` | 424 | 分裂抽象方法 |
| `mvstore/Page.java` | `NonLeaf.split()` | 1205-1229 | 内部节点分裂 |
| `mvstore/Page.java` | `Leaf.split()` | 1545-1561 | 叶子节点分裂 |
| `mvstore/Page.java` | `splitKeys()` | 433-441 | 键数组分割（共享 split 后的 keys 数组） |
| `mvstore/MVMap.java` | `DecisionMaker REMOVE` | 1767 | 删除时触发合并 |
| `mvstore/MVStore.java` | `getKeysPerPage()` | - | 获取页面容量配置 |
| `mvstore/MVStore.java` | `getMaxPageSize()` | - | 获取页面大小配置 |

**类与方法的调用结构:**

```text
<!-- 围栏 ch6-2:MVMap-d2ecec12 -->
MVMap.DecisionMaker
  │
  ├── decide(PUT)                             决策插入路径
  │     │
  │     ├── traverseDown()                    遍历到目标叶子
  │     ├── apply(tip)                        应用修改(COW路径复制)
  │     │
  │     └── while(page is full) {             检查并处理分裂
  │           │                                  (向上传播)
  │           ├── keyCount >> 1                计算中位数分裂点
  │           ├── Page.split(at)               执行分裂
  │           │     ├── Leaf.split()           叶子节点分裂
  │           │     │     └── splitKeys()      分裂键数组
  │           │     └── NonLeaf.split()        内部节点分裂
  │           │           └── splitKeys()      分裂键和子节点数组
  │           │
  │           ├── parent == null?              检查是否是根节点
  │           │     ├── Y→new NonLeaf()        创建新根,树高度+1
  │           │     └── N→parent.insertNode()  将结果插入父节点
  │           │
  │           └── page = parent                继续检查父节点
  │     }
  │
  ├── decide(REMOVE)                          决策删除路径
  │     │
  │     ├── apply(tip)                        应用删除
  │     ├── if(totalCount == 1)               检查是否需要合并
  │     │     └── while(p.getKeyCount==0)     向上跳过空节点
  │     │           └── if(keyCount <= 1)     检查是否只剩一个子节点
  │     │                 ├── getChildPage()   用唯一子节点替换父节点
  │     │                 └── createEmptyLeaf()创建空叶子
  │     │
  │     └── return CursorPos                  返回新位置
  │
  └── keysPerPage / maxPageSize              配置参数检查
        ├── MVStore.getKeysPerPage()          读取 keysPerPage
        └── MVStore.getMaxPageSize()          读取 maxPageSize
```

**分裂/合并的 COW 路径复制:**

```text
<!-- 围栏 ch6-2:COW-0a146536 -->
COW 写入时的页面复制链:

  修改前:
    [Root]───[N1]───[Leaf: target]

  分裂发生时:
    [Root]───[N1]───[Leaf: 左半]  [Split: 右半]
       │                      └── 复制并分裂
       └── [N1']───[Leaf']     ← 父节点也需要 COW 复制
             └── 插入中位键和 Split 引用

  最终状态 (所有修改的页面都是新副本):
    [Root']───[N1']───[Leaf']  [Split]
              (新副本)   (新副本)   (新创建)

  写放大分析:
    修改 1 个页面 → 实际写入: 3 个页面(叶子+分裂+内部节点)
    如果根节点也分裂 → 实际写入: 4 个页面
    但这是 COW 的固有成本, MVStore 通过 append-only 写入分摊
```

### 6.7.7 应用场景

- **每次 put() 导致页面超出容量**时触发分裂
- **每次 remove() 导致树总计数减少到 1**时触发合并
- **append 批量写入模式**：缓冲区满后批量分裂
- **大值存储**：maxPageSize 限制防止页面过度膨胀

**不同场景下的分裂/合并行为:**

如图 6-64 所示，不同负载类型对树的分裂/合并行为有显著差异:

```text
<!-- 围栏 ch6-2:keysPerPage-60a60266 -->
场景                     | 分裂频率 | 合并频率 | 典型树高度 | 关键参数
─────────────────────────┼──────────┼──────────┼────────────┼───────────────────
顺序插入(写入负载)       | 高       | 无       | 稳定(6.3-4)  | keysPerPage
随机插入                 | 中高     | 无       | 稳定(6.3-4)  | keysPerPage
批量导入(append模式)     | 批量高   | 无       | 增长(2→4)  | 缓冲区大小
点查负载                 | 低       | 无       | 稳定(6.3-4)  | 不触发
范围查询                 | 低       | 无       | 稳定(6.3-4)  | 不触发
大量删除                 | 低       | 低       | 可能降低    | totalCount
删除后重新插入           | 中       | 低       | 稳定        | 合并后分裂

各场景对分裂/合并的影响:

  顺序插入:
    - 每次插入到最右侧叶子
    - 叶子满→分裂,中位键提升到父节点
    - 父节点也可能满→继续向上分裂
    - 新插入的记录总是进入右半部分

  append 批量写入:
    - MVMap.put(MVMap.put(key, value)批量调用
    - 缓冲区满后一次性写入多个键值对
    - 可能触发多次分裂(但写入是批量提交的)
    - 写放大系数 = 写入的总页面数 / 新增数据页面数

  大值存储:
    - maxPageSize 比 keysPerPage 更早触发分裂
    - 页面虽然键不多但内存占用大
    - 分裂后树高度可能略高于同等数据量的小值存储
    - 典型: 存储 JSON 文档、XML 数据等
```

**不同 keysPerPage 配置下的查询性能影响:**

```text
<!-- 围栏 ch6-2:keysPerPage-e2a857d4 -->
keysPerPage    树高度(100万记录)    页面缓存占用        二分查找每页    总比较次数
──────────────────────────────────────────────────────────────────────────────
16             5                   大量小页面(多)       4              20
32             4                   页面适中            5              20
48(默认)       4                   页面适中            6              18
64             4                   页面略大            6              18
128            4                   页面较大(少)        7              21
256            3                   页面很大            8              16

选择 keysPerPage=48 的权衡:
  与 16 相比:
    + 树更矮(4 vs 5 层),减少页面加载
    + 总比较次数更少(18 vs 20)
    - 页面更大, COW 复制成本更高

    + 页面更小, COW 复制更快
    + 缓存的页面粒度更细
    - 树略深(4 vs 3 层)
```
如图 6-63 所示，参数调优如何同时改变分裂与合并的频率。
**图 6-63: 参数调优对分裂/合并行为的影响**

![图 6-63: 参数调优对分裂/合并行为的影响](assets/diagrams/fig-6-63.svg)

**图 6-64: 不同负载下分裂/合并的行为模式**


```text
<!-- 围栏 ch6-2:6-64 -->
<!-- 示意：按键值大小与查询形态划分的调参决策树，及写入/读取密集负载下的分裂合并频率差异 -->
                              │
                   ┌──────────┴──────────┐
                   │                     │
```

keysPerPage 和 maxPageSize 参数对不同负载场景的影响:

  参数调优决策树:

                       需要调整分裂/合并行为?

               写入密集型             读取密集型

```text
<!-- 围栏 ch6-2:af48fb6e -->
                   │                     │
                   ▼                     ▼
          ┌──────────────────┐  ┌──────────────────┐
          │ 键值大小?        │  │ 点查还是范围查?  │
          └────┬─────────────┘  └────┬─────────────┘
               │                     │
         ┌────┴────┐           ┌────┴────┐
         │         │           │         │
```
        小键值     大键值      点查      范围查

```text
<!-- 围栏 ch6-2:keysPer-0fa37bb4 -->
         │         │           │         │
         ▼         ▼           ▼         ▼
     ┌───────┐ ┌───────┐ ┌───────┐ ┌───────┐
     │降低   │ │降低   │ │增大   │ │增大   │
     │keysPer│ │keysPer│ │keysPer│ │maxPage│
     │Page   │ │Page + │ │Page   │ │Size   │
     │       │ │提高   │ │降低树 │ │减少分裂│
     │COW复制│ │maxPage│ │高度   │ │+ 增大  │
     │更小   │ │Size   │ │       │ │keysPer│
     └───────┘ └───────┘ └───────┘ │Page   │
                                    └───────┘
```

  参数调整对各场景的具体影响:

    场景: 大值存储 (每行 > 1KB)
      默认配置: keysPerPage=48, maxPageSize=4KB
      问题: maxPageSize 很快达到， 分裂频繁， 树高度增长
      调整: keysPerPage=16, maxPageSize=16KB
      效果:

```text
<!-- 围栏 ch6-2:COW-a28a4c36 -->
        - 分裂频率: 从每插入~5 行 → 每插入~15 行
        - 树高度: 从 5 → 4 (相同数据量)
        - COW 复制大小: 从 ~4KB → ~16KB (每次复制更多数据)
```
        - 内存占用: 降低 (页面数量减少)

    场景: 小键值 OLTP (每行 < 64B)
      默认配置: keysPerPage=48, maxPageSize=4KB
      问题: 页面很小 (48*64B ≈ 3KB), 树高度略高
      调整: keysPerPage=128, maxPageSize=8KB
      效果:
        - 分裂频率: 降低 (128 键才满)

```text
<!-- 围栏 ch6-2:COW-40f3e503 -->
        - 树高度: 从 4 → 3 (100 万条记录)
        - COW 复制大小: 从 ~3KB → ~8KB
```
        - 查询性能: 提升 (每次查找少访问 1 层)

    场景: 混合负载
      默认配置: keysPerPage=48, maxPageSize=4KB
      这是 H2 的默认值， 适合大多数嵌入式场景
      不需要调整
四种典型工作负载下 B-Tree 分裂和合并的行为模式:

  1. 顺序插入 (如日志追加):

    插入序列: 1, 2, 3, ..., 1000
    行为模式:
      每次都插入到最右侧叶子

```text
<!-- 围栏 ch6-2:9407a5de -->
      叶子满 → 分裂 → 中位键提升到父节点
      父节点很快也会满 → 继续向上传播
```

    树结构变化:
      第 1-47 条:  单个叶子

```text
<!-- 围栏 ch6-2:ce73ea48 -->
      第 48 条:    第一次分裂 → 树高度=2
```
      第 49-2303 条: 稳定填充， 内部节点逐步扩展

```text
<!-- 围栏 ch6-2:41a6bdf5 -->
      第 2304 条:   第二次根分裂 → 树高度=3
```

    分裂频率的变化:
      分裂/100次插入
      10 ┤

```text
<!-- 围栏 ch6-2:ff65782d -->
        │     ╱╲
```
       8 ┤   ╱  ╲

```text
<!-- 围栏 ch6-2:077e7937 -->
        │  ╱    ╲         ╱╲
```
       6 ┤╱      ╲      ╱  ╲

```text
<!-- 围栏 ch6-2:d5fe649a -->
        │        ╲    ╱    ╲
```
       4 ┤         ╲  ╱      ╲

```text
<!-- 围栏 ch6-2:d94acb92 -->
        │          ╲╱        ╲
```
       2 ┤                     ╲

```text
<!-- 围栏 ch6-2:2a208f43 -->
        │                       ╲
       0 └─────────────────────────▶ 数据量
```
         初始    填充期    稳定期  成熟期

  2. 随机插入 (如事务处理):

    插入序列: 随机分布的键值
    行为模式:
      插入位置均匀分布在所有叶子
      所有叶子逐步填充
      分裂分布在整个树中

    树结构变化:
      树的高度增长速度与顺序插入相似
      但分裂更分散 (非最右侧集中)
      整体填充率更高 (所有叶子均匀填充)

  3. 批量导入 (append 模式):

    行为模式:
      使用 MVMap.put() 批量写入
      缓冲区满后批量提交
      一次提交可能触发多次分裂

    与顺序插入的区别:
      批量导入的分裂是批量处理的
      所有分裂在同一事务中一次性提交
      写放大系数 = 总写入页面 / 实际数据页面

  4. 大量删除 (数据清理):

    行为模式:
      逐步删除大量键值对
      页面可能变空但不会立即合并
      totalCount 逐渐下降

    totalCount 的下降过程:
    100% ┤████████████████████████

```text
<!-- 围栏 ch6-2:6af0c6af -->
        │    ████████████████████
```
    80% ┤        ██████████████

```text
<!-- 围栏 ch6-2:e2723aad -->
        │            ██████████
```
    60% ┤                ██████

```text
<!-- 围栏 ch6-2:ecb07e0f -->
        │                    ██
```
    40% ┤

```text
<!-- 围栏 ch6-2:d381f31b -->
        │
```
    20% ┤

```text
<!-- 围栏 ch6-2:totalCount-9570e94a -->
        │                        ██ ← totalCount=1 才合并
     0% ┤───────────────────────────▶ 删除量
```
        0    20   40   60   80   99

    注意: 删除 99% 的数据后才可能触发合并
          大多数场景中合并从未真正触发

### 6.7.8 优缺点

**优势：**
- 分裂点始终是中位数保证平衡树
- 分裂传播向上（非递归循环检查），避免栈溢出
- 合并只发生在极端情况（树深度折叠），大部分删除不会触发
- 两种触发条件（keysPerPage 和 maxPageSize）覆盖不同场景

**局限：**
- 分裂/合并时需复制整条路径（COW 代价）
- 分裂后父节点也可能满，需要逐层向上传播
- 合并只处理"只剩一个子节点"的情况，不会提前合并
- 不合并相邻节点（可能导致页面填充率较低）

```text
<!-- 围栏 ch6-2:COW-93c46fd0 -->
┌────────────────────────────────────────────────────────────────────────────────┐
│  维度              │  优势                              │  局限                │
├────────────────────┼────────────────────────────────────┼──────────────────────┤
│  分裂均匀性        │  中位数分裂保证平衡                │  50%填充率不总是最优 │
│  传播机制          │  迭代循环避免栈溢出                │  需要逐层向上检查    │
│  合并策略          │  极端合并写放大极小                │  低填充率无法恢复    │
│  内存控制          │  双重限制造型灵活                  │  两个参数需协同调整  │
│  并发性能          │  COW路径复制不影响其他访问         │  写放大增加IO负担    │
│  缓存效率          │  页面大小适中(6.2-8KB)             │  高度变更路径更长    │
│  可扩展性          │  可配置keysPerPage和maxPageSize    │  调优需理解负载      │
└────────────────────────────────────────────────────────────────────────────────┘
```

**分裂/合并频率的影响对比:**

如图 6-66 所示，不同分裂/合并策略在写入性能、查询性能和写放大之间各有取舍:

```text
<!-- 围栏 ch6-2:COW-8f8a09ae -->
分裂/合并策略   | 写入性能       | 查询性能       | 内存使用       | 写放大
────────────────┼────────────────┼────────────────┼────────────────┼──────────
频繁分裂+合并   | 差(大量COW复制) | 好(树矮页面小)  | 好(页面紧凑)    | 高
保守分裂+合并   | 好(COW复制少)   | 中(树高页面大)  | 中(页面稍大)    | 低
H2的当前策略    | 中上            | 中上            | 中上            | 中低

H2 策略的典型表现:
  写入吞吐量: ≈ 100,000 ops/s (SSD, 默认配置)
  点查延迟:   ≈ 1-5 μs (缓存命中)
  范围扫描:   ≈ 100,000 rows/s (顺序读取)
  写放大系数: ≈ 2-5x (取决于树高度和分裂频率)

  特性          H2 MVStore B-Tree   传统 B+Tree        COW B-Tree(CouchDB)
  ─────────────────────────────────────────────────────────────────────
  写入方式      append-only(顺序)    原地更新(随机)     append-only(顺序)
  分裂传播      迭代向上             递归向上           递归向上
  合并策略      totalCount=1         50%阈值            树折叠
  写放大        中(路径复制)         低(原地更新)        高(完整版本树)
  并发读        MVCC无锁             锁或Latch           MVCC无锁
```
如图 6-65 所示，B-Tree 的平衡策略按优缺点维度打分。
**图 6-65: B-Tree 平衡策略的优缺点维度评分**
![图 6-65: B-Tree 平衡策略的优缺点维度评分](assets/diagrams/fig-6-65.svg)

**图 6-66: 分裂/合并策略在 B-Tree 变体间的对比**


![图 6-66: 分裂/合并策略在 B-Tree 变体间的对比](assets/diagrams/fig-6-66.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-2:6-66 -->
<!-- 示意：MVStore B-Tree 平衡策略的评分与场景推荐（评分为编者给出） -->
H2 MVStore B-Tree 平衡策略的各项评估指标评分 (6.1-10):

  ┌─────────────────────────────────────────────────────────────────┐
  │  评分维度        │  评分  │  说明                               │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  写入性能        │   7   │  中位数分裂保证页面均衡              │
  │                  │       │  但 COW 路径复制带来写放大           │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  查询性能        │   9   │  对数复杂度, 100 万记录仅 5 层       │
  │                  │       │  缓存命中时 < 5 us 延迟              │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  空间利用率      │   6   │  50%+ 填充率保证 (中位数分裂)        │
  │                  │       │  但不主动合并, 可能长期低填充        │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  并发性          │   8   │  COW + MVCC 无锁读取                 │
  │                  │       │  写入不影响正在进行的读操作          │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  实现复杂度      │   7   │  分裂逻辑清晰 (while 循环)           │
  │                  │       │  合并简单但边界情况需仔细处理        │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  可配置性        │   8   │  keysPerPage + maxPageSize 双参数    │
  │                  │       │  适应不同负载类型                    │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  写放大          │   6   │  2-5x (路径复制)                     │
  │                  │       │  比 B+Tree 高但比 COW B-Tree 低      │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  恢复速度        │   9   │  append-only 无需 WAL 重放           │
  │                  │       │  最后 Chunk 即最新状态               │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  高写入负载      │   5   │  分裂频繁时 COW 复制成本高           │
  │                  │       │  高写入场景不如 B+Tree               │
  ├──────────────────┼───────┼───────────────────────────────────── ┤
  │  嵌入式适配      │   10  │  低碎片, 快速恢复, 低内存            │
  │                  │       │  完美匹配嵌入式数据库需求            │
  └──────────────────┴───────┴──────────────────────────────────────┘

  综合评分: 7.5/10

  各场景推荐度:
    嵌入式只读数据库    ->  ★ 10/10 (H2 最佳场景)
    嵌入式读写混合      ->  ★ 8/10  (平衡设计)
    OLTP 高写入        ->  △ 5/10  (写放大较高)
    全内存数据库        ->  ★ 9/10  (COW 在内存中无写放大)
```
H2 MVStore B-Tree 与传统 B+Tree、COW B-Tree 的分裂/合并策略对比:

  分裂策略对比:

    特性            H2 MVStore B-Tree      传统 B+Tree          COW B-Tree

```text
<!-- 围栏 ch6-2:11064f09 -->
    ────────────────────────────────────────────────────────────────────────────
```
    分裂点          中位数 (keyCount>>1)    中位数               中位数
    分裂方向        自底向上 (迭代)         自底向上 (递归)       自底向上 (递归)
    根分裂          创建新根                创建新根              创建新根
    写入方式        COW 路径复制            原地修改 (加锁)        COW 全路径复制
    并发读          MVCC 无锁               需要锁或 Latch        MVCC 无锁
    写放大          中 (路径长度倍数)        低 (仅修改节点)       高 (完整版本树)

  合并策略对比:

```text
<!-- 围栏 ch6-2:MVStore-3f28ad7b -->
    特性            H2 MVStore B-Tree      传统 B+Tree          COW B-Tree
    ────────────────────────────────────────────────────────────────────────────
    触发条件        totalCount == 1         节点填充率 < 50%     树折叠
    触发频率        极低                    中                    低
    合并范围        整棵树折叠              相邻节点合并          整棵树折叠
    写放大          极小                    中                    高
    空间回收        不主动                  主动                  不主动
    实现复杂度      简单                    复杂 (需处理兄弟节点)  简单
```

  整体性能特征对比:

```text
<!-- 围栏 ch6-2:MVStore-a713c8f3 -->
    指标            H2 MVStore B-Tree      传统 B+Tree          COW B-Tree
    ────────────────────────────────────────────────────────────────────────────
    写入吞吐        中等 (受 COW 影响)       高 (原地更新)         低 (完整版本)
    点查延迟        低 (6.1-5 μs 缓存命中)    低 (6.1-3 μs)           低 (6.1-5 μs)
    范围扫描        高 (顺序写入)            中 (随机写入)          高 (顺序写入)
    写放大系数      2-5x                    1x (原地更新)         5-20x
    碎片率          低 (append-only)         高 (随机更新)         低
    恢复时间        快 (最后 Chunk)          慢 (wal 重放)         快 (最后版本)
    并发读          MVCC 无锁                需要读锁              MVCC 无锁
    存储效率        中 (COW 旧版本)          高 (只存当前值)       低 (多版本)
```

  场景推荐:

```text
<!-- 围栏 ch6-2:MVStore-01894e9b -->
    场景            推荐                   原因
    ────────────────────────────────────────────────────────────
    嵌入式数据库     H2 MVStore            低碎片, 快速恢复, 低内存
    OLTP 高并发      传统 B+Tree           低写放大, 高吞吐
    版本化存储       COW B-Tree            天然版本支持
    写密集型         传统 B+Tree           无 COW 开销
    读密集型         COW B-Tree            MVCC 无锁读取
    混合负载         H2 MVStore            平衡的读写性能
```

### 6.7.9 设计权衡

**中位数分裂 vs. 其他分裂策略：**

| 策略 | 中位数 | 百分比分裂 | 5-5 分裂 |
|------|--------|-----------|---------|
| 均匀性 | 严格均匀 | 近似均匀 | 严格均匀 |
| 实现 | 简单 | 简单 | 需要调整 |
| 填充率 | 50% 以上 | 可配置 | 50% 以上 |

H2 使用 `keyCount >> 1`（中位数）分裂。这是最简单且最有效的策略——分裂后左右两端大致均匀，保证树的高度最低。

**分裂策略选择决策树:**

```text
<!-- 围栏 ch6-2:YES-681e0b9b -->
分裂策略选择:
                                      ┌─ 实现简单? ─┐
                                      │              │
                                      YES             NO
                                      │              │
                                      ▼              ▼
                                ┌─ 需要非均匀? ─┐   其他复杂策略
                                │              │   (如: 百分比)
                                YES             NO
                                │              │
                                ▼              ▼
                             百分比分裂      ┌─ keysPerPage? ─┐
                                            │                 │
                                            小(<32)           大(>=48)
                                            │                 │
                                            ▼                 ▼
                                         5-5 分裂         中位数分裂
                                                           ← H2 的选择

中位数分裂的数学性质:
  分裂点:   at = keyCount >> 1  (取整)
  左页键数: at
  右页键数: keyCount - at - 1  (减掉提升到父节点的中位键)
  左右差值: ≤ 1  (严格平衡)

  性质 1: 分裂后两页键数差 ≤ 1 → 树高度平衡
  性质 2: 每个页面至少 50% 填充率 → 空间利用率良好
  性质 3: 计算只需 1 个移位操作 → 极快
  性质 4: 与键内容无关 → 任何键类型都适用
```

`MVMap` 的插入不递归。`while` 循环检查当前页是否太满，太满就分裂并把游标挪到父节点继续检查，直到根节点。分裂沿路径向上传播，而不是靠函数返回值把分裂结果一层层交回去。这样做有两个后果，都能从上面的摘录读出来：循环里没有栈帧。
分裂次数只受树高限制而不受调用栈深度限制；父节点早已是 COW 副本（`p = p.copy()`），把分裂出的 `split` 挂回去就是就地写，不需要返回值传递。

与传统 B-Tree 的写法对比，差别只在"谁来处理分裂结果"：

| 维度 | 递归写法（传统 B-Tree） | 迭代写法（`MVMap`） |
| --- | --- | --- |
| 分裂结果的传递 | 返回值交回上一层 | 就地写入已复制的父节点 |
| 栈深度 | 等于树高 | 不用栈帧，只用一个游标 |
| 树高增长 | 由返回值一路带上去 | `pos == null` 时当场建新根 |

**合并策略的保守性：**

H2 的合并只在"删除后仅剩一个子节点"时触发（树深度折叠）。这是一种保守策略——不提前合并（如 50% 阈值合并），因为嵌入式数据库的典型负载是读多写少。因此，稍微低效的填充率比频繁合并的开销更可接受。

合并触发条件对比:

  策略            H2 的保守合并            提前合并(如 50%阈值)
  ──────────────  ─────────────────────    ─────────────────────────
  触发时机        仅当 totalCount == 1      填充率低于阈值(如 50%)
  检查频率        每次 REMOVE 后检查       每次 REMOVE 后检查
  合并难易        简单(替换父节点引用)      复杂(合并两个相邻节点)
  COW 代价        低(复制一个父节点)        高(复制多个页面)
  空间利用率      可能低(不回收空闲页面)    高(维持高填充率)
  写放大          极小                      中(合并+可能的后续分裂)

  保守设计的实际效果:
    - 100 万条记录删除 50 万: 0 次合并(填充率仍 > 50%)
    - 100 万条记录删除 99 万: 1 次合并(仅剩 < 1%)
    - 100 万条记录删除 99.9999万: 可能触发，但这种情况极少
    - 大部分应用场景中合并从未真正触发过！

  代价分析:
    不合并的填充率损失:
      - 50% 填充率(最差情况) = 页面数量翻倍
      - B-Tree 高度最多增加 1 层
      - 二分查找多 1 次比较(约 1μs)
      - 相比于合并的 IO 开销来说微不足道

**keysPerPage 与 maxPageSize 的协同：**

两个参数协同工作：
- keysPerPage: 控制页面的逻辑容量（键数量上限）
- maxPageSize: 控制页面的物理容量（内存占用上限）

任何一个条件满足都会触发分裂。这种双重限制确保页面既不会包含过多键（保证二分查找效率），也不会占用过多内存（控制 COW 复制成本）。

```text
<!-- 围栏 ch6-2:keysPerPage-fb1043f6 -->
参数调优决策矩阵:

  负载类型        | 推荐 keysPerPage | 推荐 maxPageSize | 调整理由
  ────────────────┼─────────────────┼──────────────────┼─────────────────────
  小键值对(8B键)  | 64-128          | 4KB              | 提高扇出,降低树高
  大键值对(256B键)| 32-48           | 8-16KB           | 避免频繁分裂
  大值(>1KB)      | 16-32           | 16-32KB          | maxPageSize 主导
  混合负载        | 48(默认)        | 4KB(默认)        | 通用平衡
  内存充足        | 64              | 8KB              | 更矮的树
  内存受限        | 32              | 2KB              | 更小的页面

  调优原则:
    1. 先分析键值大小: 大值 → 降低 keysPerPage, 提高 maxPageSize
    2. 再分析写入模式: 写入多 → 降低 keysPerPage (减少 COW 大小)
    3. 后分析查询模式: 点查多 → 提高 keysPerPage (更矮的树)
    4. 最后考虑内存:   内存足 → 提高两个参数 (更好的性能)

  调优示例:
    场景: 日志系统, 键=时间戳(8B), 值=日志行(512B)
    keysPerPage=32, maxPageSize=16KB
    原因: 值较大, maxPageSize 主导分裂; 降低 keysPerPage 避免 COW 复制过大的页面
    效果: 每个页面约 32 条记录 × 520B ≈ 16.6KB, 满足 maxPageSize 限制
```

---
## 6.12 本章小结


Chunk 压缩整理、LIRS 缓存替换、Free Space 分配回收与 MVStore 平衡机制。共同构成存储引擎的自动维护体系：

- **Chunk 压缩整理**：append-only 写入配合定期 compact，在写入性能与空间利用率之间取得平衡。
- **LIRS 缓存替换**：区分近期访问与频繁访问的 page，抵抗全表扫描带来的缓存污染。
- **Free Space 分配回收**：用空间位图管理碎片，让释放的页面能被重新分配而不是只增不减。
- **MVStore 自动平衡**：在长时间运行后仍维持稳定的树高与读写代价。

这四项都不直接出现在 SQL 语义里，却决定了数据库跑久之后是否还快。

## 6.13 常见误区

- **误区**：跑一次 `MVStore.compact(...)` 就能把文件缩回去，回收量等于重写掉的死页总量。
  **为什么**：这个方法的约定只是「提高填充率」：填充率已经高于目标值就什么都不做（`MVStore.java:1122`），空 chunk 不被覆盖，所以不保证文件变小（`MVStore.java:1125`）。
  另一半限制同样写在方法说明里：只有已打开的 map 的页能搬，未打开的 map 仍引用旧 chunk，搬了会让引用悬空（`MVStore.java:1128`）——这就是压缩前要先把所有 map 打开的原因。

- **误区**：一个块一旦被 LIRS 判为 hot，就有了保护，除非冷数据被清空否则不会被淘汰。
  **为什么**：`CacheLongKeyLIRS.evictBlock` 每次回收之前先看冷热比例，冷条目不足 1/32 时把最老的 hot 条目降回 cold（`CacheLongKeyLIRS.java:901`），随后照常驱逐。
  hot 不是一个保护级别，而是「在 stack 上」这个位置；降级就是把条目从 stack 挪到 queue。

- **误区**：被驱逐的块留在 non-resident 队列里，访问历史会一直保存，扫描之后再访问热键仍算二次访问。
  **为什么**：non-resident 队列（queue2）有上限——`trimNonResidentQueue` 用常驻条目数乘比例算出允许的长度，超出的条目直接从 map 删掉（`CacheLongKeyLIRS.java:917`）。
  隔得够久再访问同一个键，缓存已经不认识它了。

## 6.14 延伸思考

**1. 🟢★ Chunk 采用 append-only 写入并周期性 compact。请说明一次 compact 之后旧 Chunk 的页面为什么仍可能被读取，以及读取方依靠什么区分有效页面与废弃页面。**

> 提示：从 §6.8 的 Chunk 目录表（ToC）与页面的 pos 字段入手，思考「已持久化」与「已废弃」两种状态的区别。
>
> 回顾：§6.8 Chunk 压缩整理 + §9.3 Chunk 文件布局。

**2. 🔵★★ LIRS 通过区分「近期访问」与「频繁访问」来抵抗扫描污染。请构造一个访问序列，说明 LRU 会把热页淘汰而 LIRS 不会。**

> 提示：让一次大范围顺序扫描穿过缓存，观察 LRU 的栈式淘汰与 LIRS 的局部分层分别在哪个时刻丢掉热页。
>
> 回顾：§6.9 LIRS 缓存替换。

**3. 🔵★★ 空闲空间的位图管理决定了 Chunk 复用效率。请说明为什么 H2 不在删除页面时立即回写文件，而要把回收推迟到 Chunk 级。**

> 提示：考虑追加写模型下「删除」的成本——若每次删除都回写原位置，会与 append-only 的写入路径冲突。
>
> 回顾：§6.10 空闲空间管理 + §5.7 空间整理 (Compaction)。

**4. 🟠★★★ MVStore 的自动平衡在分裂之外还要处理合并。请说明如果只分裂不合并，键值分布长期演化会出现什么形态，并给出一个能观测到该形态的统计量。**

> 提示：随机插入大量键后删除大部分，观察页面平均填充率与 B-Tree 深度的变化趋势。
>
> 回顾：§6.11 MVStore 平衡（分裂与合并）+ §6.1 B-Tree 索引。

## 6.15 延展阅读

- H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#logStructured`) — Log Structured 存储设计
- H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#caching`) — LIRS 缓存机制
- 本书第9章《持久化引擎深度解析》 — Chunk 格式和文件布局详解
- 论文: Jiang & Zhang, "LIRS: An Efficient Low Inter-reference Recency Set Replacement Policy" (2002)

<!-- type-index:start -->
本章公开类型的源码范围索引：

- `org.h2.mvstore`：`AppendOnlyMultiFileStore`（`AppendOnlyMultiFileStore.java:28-328`）、`Chunk`（`Chunk.java:26-641`）、`Cursor`（`Cursor.java:17-202`）、`CursorPos`（`CursorPos.java:14-137`）、`DataUtils`（`DataUtils.java:26-1210`）、`FileStore`（`FileStore.java:60-2445`）、`FreeSpaceBitSet`（`FreeSpaceBitSet.java:15-336`）、`MVMap`（`MVMap.java:35-2215`）、`MVStore`（`MVStore.java:132-2356`）、`MVStoreException`（`MVStoreException.java:11-36`）、`MVStoreTool`（`MVStoreTool.java:33-706`）、`OffHeapStore`（`OffHeapStore.java:18-174`）、`Page`（`Page.java:39-1817`）、`RandomAccessStore`（`RandomAccessStore.java:28-878`）、`RootReference`（`RootReference.java:16-272`）、`SingleFileStore`（`SingleFileStore.java:28-276`）、`StreamStore`（`StreamStore.java:38-609`）、`WriteBuffer`（`WriteBuffer.java:13-344`）
- `org.h2.mvstore.cache`：`CacheLongKeyLIRS`（`CacheLongKeyLIRS.java:46-1269`）、`FilePathCache`（`FilePathCache.java:19-200`）
- `org.h2.mvstore.db`：`LobStorageMap`（`LobStorageMap.java:56-695`）、`MVDelegateIndex`（`MVDelegateIndex.java:28-177`）、`MVIndex`（`MVIndex.java:21-73`）、`MVPrimaryIndex`（`MVPrimaryIndex.java:40-552`）、`MVSecondaryIndex`（`MVSecondaryIndex.java:42-492`）、`MVSpatialIndex`（`MVSpatialIndex.java:51-585`）、`MVTable`（`MVTable.java:53-1066`）、`MVTempResult`（`MVTempResult.java:34-263`）、`NullValueDataType`（`NullValueDataType.java:20-93`）、`RowDataType`（`RowDataType.java:29-291`）、`SpatialKey`（`SpatialKey.java:18-160`）、`Store`（`Store.java:41-425`）、`ValueDataType`（`ValueDataType.java:78-976`）
- `org.h2.mvstore.rtree`：`MVRTreeMap`（`MVRTreeMap.java:25-651`）、`Spatial`（`Spatial.java:15-91`）、`SpatialDataType`（`SpatialDataType.java:20-387`）
- `org.h2.mvstore.tx`：`BitSetHelper`（`BitSetHelper.java:15-104`）、`Transaction`（`Transaction.java:25-878`）、`TransactionMap`（`TransactionMap.java:41-1217`）、`TransactionStore`（`TransactionStore.java:41-1119`）、`VersionedValueType`（`VersionedValueType.java:24-224`）
- `org.h2.mvstore.type`：`BasicDataType`（`BasicDataType.java:17-115`）、`ByteArrayDataType`（`ByteArrayDataType.java:18-70`）、`DataType`（`DataType.java:16-111`）、`IntegerDataType`（`IntegerDataType.java:21-105`）、`LongDataType`（`LongDataType.java:20-103`）、`MetaType`（`MetaType.java:23-134`）、`ObjectDataType`（`ObjectDataType.java:30-1653`）、`StatefulDataType`（`StatefulDataType.java:19-66`）、`StringDataType`（`StringDataType.java:15-87`）
<!-- type-index:end -->
