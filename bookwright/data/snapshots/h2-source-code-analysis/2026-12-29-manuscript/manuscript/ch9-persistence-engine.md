# 第9章 持久化引擎深度解析

> **本章导读**: 本章拆解 H2 v2.0 起的默认存储引擎 MVStore。先看写路径怎么把改动攒成一个版本，再看 Page 与 Chunk 的磁盘布局。然后读 undo log 与崩溃恢复，最后到检查点、后台写入、压缩与加密。
> **前置知识**: 第6章§6.1-6.3（B-Tree、Copy-on-Write、MVCC 基础）；第6章§6.8-6.11（Chunk/LIRS/FreeSpace/MVStore 平衡）；第5章§5.5-5.6（事务提交/回滚）
> **章节要点**:
> - 说出一次修改从内存 B-Tree 走到磁盘 Chunk 要经过哪几步，哪一步才算提交
> - 掌握 Chunk 的格式、写入和回收生命周期
> - 熟悉 Page 的二进制格式、页头位域与 64-bit Page Pointer 编码
> - 分清检查点、后台写入与崩溃恢复各自接哪一段
> - 掌握 MVStore 文件的三级布局（File Header/Chunk/Page）与 undo log 的恢复判据
{{glossary_ref_chapter}}

H2 Database 从 1.4.x 版本开始实验性支持 MVStore。在 v2.0 中取代 PageStore 成为默认存储引擎。MVStore 是一种 log-structured（日志结构）、append-only（仅追加写入）、
基于 B-Tree 的键值存储系统。其设计思想受 RethinkDB 的存储引擎和经典的 LSM-Tree 启发，但与 LSM-Tree 不同的是。MVStore 不使用单独的写前日志（WAL），而是通过原子性的 chunk 写入和版本化的 B-Tree 根指针来实现崩溃安全和事务持久性。

本章内容与第6章《H2 数据库核心算法分析》中的 B-Tree 索引、Copy-on-Write 版本管理及 MVCC 多版本控制等算法紧密关联（详见第6章《H2 数据库核心算法分析》第6.1-6.3节）。同时，
第5章第5.5节（事务提交/回滚流程）与本章的 Undo Log 机制直接相关（详见第5章《核心流程解读》第5.5-5.6节）。锁与并发控制部分可结合第7章§7.1.5 的 Session 锁机制与线程模型理解。

本章结构：9.1 概述 MVStore 的总体架构、生命周期和版本控制机制；9.2 拆解 B-Tree 与 Page 的内部结构和序列化格式；9.3 解析 Chunk 的文件布局与空间分配策略；9.4 说明 undo log 机制及崩溃安全保障；9.5 讲检查点的触发逻辑、
后台写入线程与紧缩预算；9.6 逐层给出二进制文件格式（file header、chunk、page）；9.7 走一遍崩溃恢复，从两份 store header 到事务恢复的判据；9.8 收在压缩与加密两条可选链路；9.9–9.12 依次是本章小结、常见误区、延伸思考与延展阅读。锁与并发控制另成一章，
详见第10章《锁实现与并发控制》；从 ACID 视角对事务保证的总结在第10.8节。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `org.h2.store.fs` | 8 | 1,352 | A file system abstraction. |
| `org.h2.store.fs.mem` | 5 | 790 | This file system keeps files fully in memory. |
| `org.h2.store.fs.niomem` | 5 | 803 | This file system keeps files fully in off-java-heap memory. |
| `org.h2.store.fs.encrypt` | 4 | 551 | An encrypted file system abstraction. |
| `org.h2.store.fs.zip` | 3 | 410 | A zip-file base file system abstraction. |
| `org.h2.store.fs.rec` | 3 | 240 | A file system that records all write operations and can re-play them. |
| `org.h2.store.fs.disk` | 2 | 510 | This file system stores files on disk. |
| `org.h2.store.fs.split` | 3 | 409 | A file system that may split files into multiple smaller files (required for a FAT32 because it only support files up to 2 GiB). |
| `org.h2.store.fs.retry` | 3 | 284 | A file system that re-opens and re-tries the operation if the file was closed, because a thread was interrupted. |
| `org.h2.store.fs.niomapped` | 3 | 248 | This file system stores files on disk and uses {@code java.nio} to access the memory mapped files. |
| `org.h2.store.fs.async` | 3 | 128 | This file system stores files on disk and uses {@link java.nio.channels.AsynchronousFileChannel} to access the files. |
<!-- /generated -->

## 9.1 MVStore 总体架构

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#overview`)
> 官方概述指出 MVStore 是"持久化、日志结构的键值存储"，支持并发读写和事务。

MVStore 的核心架构分为三个主要层次：MVMap（B-Tree 映射层）、Chunk（存储单元层）和 FileStore（I/O 层）。此外还有后台线程负责自动提交和压缩。

**核心文件**: `org/h2/mvstore/MVStore.java`

MVStore 本身是一个顶层容器，管理着多个 MVMap 实例。每个 MVMap 是一个独立的 B-Tree，通过 mapId 唯一标识。MVStore 的生命周期包括打开、读取/写入、提交、压缩和关闭。

```text
<!-- 围栏 ch9:MVStore-6db691bc -->
┌──────────────────────────────────────────────────────────────┐
│                        MVStore                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │           maps (ConcurrentHashMap<Integer, MVMap>)     │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │  │
│  │  │ MVMap #1 │  │ MVMap #2 │  │ MVMap #3 │   ...        │  │
│  │  │ (index)  │  │ (data)   │  │ (meta)   │              │  │
│  │  └──────────┘  └──────────┘  └──────────┘              │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                MVMap 内部 (B-Tree)                     │  │
│  │                                                        │  │
│  │  root (AtomicReference<RootReference>)                 │  │
│  │       │                                                │  │
│  │  ┌────┴──────────────┐                                 │  │
│  │  │ RootReference     │  ← immutable, CAS 更新          │  │
│  │  │  root: Page       │                                 │  │
│  │  │  version: long    │                                 │  │
│ ││  previous: RootRef   │  ← 版本链                       │  │
│ ││  holdCount: byte     │  ← 可重入锁计数                 │  │
│ ││  ownerId: long       │  ← 持有线程 id                  │  │
│  │  └───────────────────┘                                 │  │
│  │       │                                                │  │
│  │  ┌────┴────────────────────┐                           │  │
│  │  │  NonLeaf Page (Node)    │  ← 内部节点               │  │
│  │  │  keys: K[]              │                           │  │
│  │  │  children: PageRef[]    │                           │  │
│  │  │  totalCount: long       │                           │  │
│  │  └───┬───┬───┬───┬─────────┘                           │  │
│  │      │   │   │   │                                     │  │
│  │      │   │   │   │                                     │  │
│  │       ▼            ▼            ▼                      │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐                │  │
│  │  │Leaf Page │ │Leaf Page │ │Leaf Page │  ...           │  │
│  │  │(Key/Val) │ │(Key/Val) │ │(Key/Val) │                │  │
│  │  └──────────┘ └──────────┘ └──────────┘                │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                FileStore (I/O 层)                      │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐                │  │
│  │  │ Chunk #1 │ │ Chunk #2 │ │ Chunk #3 │   ...          │  │
│  │  │ [Pages]  │ │ [Pages]  │ │ [Pages]  │                │  │
│  │  └──────────┘ └──────────┘ └──────────┘                │  │
│  │                                                        │  │
│  │  StoreHeader: 两份冗余, 指向最新 chunk                 │  │
│  │  Layout Map:  持久化元数据, 记录 map→root 映射         │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```
从代码层面看，MVStore 的构造过程（`MVStore.java` 第 259-319 行）完成以下初始化，如图 9-1 所示：

1. 解析配置参数（压缩级别、文件名、autoCommitBufferSize 等）
2. 如果指定了文件，打开 FileStore 并调用 `fileStore.start()` 读取 store header
3. 从 store header 中恢复元数据 map（`meta` MVMap）
4. 启动后台自动提交线程

MVStore 的关键设计决策是：**使用 `ReentrantLock`（名为 `storeLock`）保护主要的 store 操作（store()、close()），使用原子变量控制并发写入**。store lock 是一个公平锁（`new ReentrantLock(true)`）。
它确保长时间运行的后台操作不会饥饿前台线程。

```java
// MVStore.java:168
private final ReentrantLock storeLock = new ReentrantLock(true);

// MVStore.java:174
private final AtomicBoolean storeOperationInProgress = new AtomicBoolean();
```

`storeOperationInProgress` 标志防止 `store()` 的重入——因为 meta map 的修改会触发 `beforeWrite()` 回调。有可能导致递归调用 `store()`。

**图 9-1: 追踪 MVStore 构造流程的四步**

```text
<!-- 围栏 ch9:9-1 -->
<!-- 示意：MVStore.open() 走完的四步与每步写下的东西，步骤为归纳；第三步的调用取 MVStore.java:295-306 与 FileStore.java:281、977、636 -->
┌──────────────────────────────────────────────────────────────────┐
│              MVStore 构造与初始化流程                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  MVStore.open() — 构造入口                                       │
│       │                                                          │
│       ▼                                                          │
│  第一步: 解析配置参数                                            │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 参数来源: open() 参数中的 URL (例如 jdbc:h2:file)    │        │
│  │ 解析内容:                                            │        │
│  │   fileName = "test.mv.db"  ← 数据库文件路径          │        │
│  │   autoCommitBufferSize = 1024 KB  ← 提交缓冲区大小   │        │
│  │   autoCommitDelay = 1000 ms      ← 自动提交间隔      │        │
│  │   compressMode = 0               ← 压缩模式          │        │
│  │   encryptionKey = null           ← 加密密钥          │        │
│  │   readOnly = false               ← 只读模式          │        │
│  │   retentionTime = 45000 ms       ← 版本保留时间      │        │
│  │   reuseSpace = true              ← 空间复用          │        │
│  └──────────────────────────────────────────────────────┘        │
│         │                                                        │
│         ▼                                                        │
│  第二步: 打开 FileStore                                          │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ fileStore = new SingleFileStore()                    │        │
│  │ fileStore.open(fileName, readOnly, encryptionKey)    │        │
│  │   ├─ FileChannel.open(path, READ/WRITE)              │        │
│  │   ├─ fileLock.lock(method)   ← 文件级锁              │        │
│  │   └─ readStoreHeader()       ← 读取 store header     │        │
│  └──────────────────────────────────────────────────────┘        │
│         │                                                        │
│         ▼                                                        │
│  第三步: 初始化元数据映射                                        │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ /* state remains STATE_OPEN (0) — no init state */   │        │
│  │ fileStore.bind(this)        ← 建布局 map（id 0）     │        │
│  │ metaMap = fileStore.start() ← 取元数据 map           │        │
│  │ scrubLayoutMap(metaMap)     ← 布局键搬进 meta        │        │
│  │ scrubMetaMap()              ← 清掉重名与旧 id        │        │
│  └──────────────────────────────────────────────────────┘        │
│         │                                                        │
│         ▼                                                        │
│  第四步: 设置运行时状态                                          │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ state = STATE_OPEN                                   │        │
│  │ currentVersion = max(chunk.version) + 1              │        │
│  │ setAutoCommitDelay(configDelay)   ← 启动后台线程     │        │
│  │   └─ backgroundWriterThread.start()                  │        │
│  │                                                      │        │
│  │ MVStore 就绪, 可以接受读写操作                       │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 9.1.1 MVStore 内部组件的关系
接下来五张图共同刻画 MVStore 的内部结构与生命周期。

**图 9-2: 追踪 MVStore 构造后持有的四样子系统**

```text
<!-- 围栏 ch9:9-2 -->
<!-- 示意：MVStore 构造后持有的四类子系统与它们各自的下一层，关系为归纳 -->
MVStore 构造时建起的几样东西，以及它们各自往下一层牵着谁

┌─────────────────────────────────────────────────────────────────────────────┐
│ MVStore   门面：getMap() / commit() / close() 都从这里进                    │
│   storeLock : ReentrantLock   串行化 store 操作                             │
│   state / currentVersion      生命周期状态与当前版本号                      │
├─────────────────────────────────────────────────────────────────────────────┤
│   构造交给它持有的四样：                                                    │
│   ├── fileStore : FileStore    读写 Chunk、持文件锁、管后台写线程           │
│   ├── meta : MVMap<String,String>  记 map 名与 id 的对应                    │
│   ├── maps : ConcurrentHashMap<Integer,MVMap>  已打开的 map                 │
│   └── versions : Deque<TxCounter>  版本链，MVCC 快照从这取                  │
├─────────────────────────────────────────────────────────────────────────────┤
│ 再往下一层：                                                                │
│   MVMap     → RootReference → Page（Leaf 或 NonLeaf）                       │
│   FileStore → 数据文件 → Chunk → 里面落的正是这些 Page 的字节               │
│   调用方只认 MVStore 这一层，不直接碰 map 与 fileStore                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

MVStore 的内部架构包含一系列协同工作的子系统。构造交给它持有的四样子系统，以及每一样往下一层牵着谁，如图 9-2 所示。

MVStore 的设计遵循**外观模式（Facade Pattern）**：对外暴露统一的读写接口，对内协调各个子系统。FileStore 负责实际的磁盘 I/O。MVMap 负责 B-Tree 的内存操作，后台线程负责异步持久化和空间回收。这种分离使得每个组件的职责单一，并且可以独立测试和优化。（如图 9-2 所示）

### 9.1.2 MVStore 生命周期状态机

**图 9-3: 追踪 MVStore 的 state 取值**

```text
<!-- 围栏 ch9:9-3 -->
<!-- 示意：state 三个取值与 open、close 走到的次序，状态常量取自 MVStore.java:137-149 -->
state 三个取值，以及每一步是谁在改

        open() 建成实例
            │
            ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ state = STATE_OPEN (0)                                                      │
│   读写、后台提交、紧缩都在这个状态里进行                                    │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ close()
                                       │ setAutoCommitDelay(-1)：先停后台写线程
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ state = STATE_STOPPING (1)                                                  │
│   不再接受新写入，等在途的 store 收尾                                       │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ commit() → fileStore.stop() → meta.close()
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ state = STATE_CLOSED (2)                                                    │
│   终态；要再用只能重新 open 一个新实例                                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

MVStore 实例在使用过程中经历三个状态，每个状态对应合法操作的集合。三者之间的迁移如图 9-3 所示。这些状态通过 `state` 字段（`int` 类型）追踪。

`MVStore.java` 第 137-149 行定义了这三个状态常量和 `isOpen()` 检查，如图 9-4 所示：
**图 9-4: 标注 state 三个状态常量与 isOpen 检查**

```java
private static final int STATE_OPEN = 0;
private static final int STATE_STOPPING = 1;
private static final int STATE_CLOSED = 2;

private volatile int state;   // 默认 STATE_OPEN (0)

boolean isOpen() {
    return state == STATE_OPEN;
}
```

生命周期中的关键转换点：

| 转换 | 触发时机 |
| --- | --- |
| OPEN → STOPPING | 在 `close()` 方法开始时，停止接受新的写入操作 |
| STOPPING → CLOSED | 在最后一个 store 操作和后台线程终止后 |
| CLOSED | 不可逆的终止状态，一旦关闭必须创建新实例才能重新访问数据库 |

### 9.1.3 写入缓存 (Write Buffer) 管理

MVStore 使用了一种"积累-刷盘"的写入策略，而不是每条写入都立即刷盘。写入操作首先修改内存中的 B-Tree 页面。这些修改积累在 `unsavedMemory` 计数器中。当满足条件时，后台线程将所有脏页面序列化为一个 Chunk 并写入文件。

**图 9-5: MVStore 写入缓冲管理图**

```text
<!-- 围栏 ch9:9-5 -->
<!-- 示意：MVStore 写入缓冲的结账时刻：一次 store() 独占进行，收脏根页落新 Chunk，再把 unsavedMemory 扣掉 -->
写入缓冲的管理只在 store() 一处结账：它独占，别的写入在内存里继续攒

  commit() 或后台线程 ──▶ canStartStoreOperation()
        │ 已有 store 在跑（storeOperationInProgress）──▶ 直接返回，不排队
        ▼
  storeLock.lock()：拿到这一段独占权
        │ ++currentVersion
        │ fileStore.dropUnusedChunks()
        ▼
  fileStore.storeIt(collectChangedMapRoots(version), version, syncWrite)
        │ 脏根页 = hasChangesSince(version - 2) 为真的那些 MVMap 的根
        ▼
  saveNeeded = false
  unsavedMemory = max(0, unsavedMemory - 进 storeNow 时记下的读数)
        │ 这段时间新攒下的部分留着，下一次一起结
        ▼
  放开 storeLock：写入回到内存里继续攒，等下一次结账
```

`unsavedMemory` 计数器由 `registerUnsavedMemory()` 累加（`MVStore.java:1372`）。每当一个 Page 被修改，它的内存占用量就加到计数器上。加完若 `needStore()` 成立（`MVStore.java:1454`：`autoCommitMemory > 0` 且 `fileStore.shouldSaveNow(unsavedMemory, autoCommitMemory)`）。`saveNeeded` 被置起。`registerUnsavedMemoryAndCommitIfNeeded()`（`MVStore.java:1384`）随即提交一次。

内存涨得比刷盘快时，`beforeWrite()` 改用 `requireStore()` 的判据（`MVStore.java:1450`：`3 * unsavedMemory > 4 * autoCommitMemory`）做背压。非单写者的映射当场提交，免得堆里堆到溢出。（如图 9-5 所示）

这种积累型写入策略的设计目标是：
1. **减少 I/O 次数**：将多次小写入合并为一次大写入（Chunk）
2. **顺序写入优化**：Chunk 是连续写入的，可以利用磁盘的顺序写入性能
3. **减少写放大**：单次大写入比多次小写入的写放大更低
4. **原子性保障**：整个 Chunk 作为一个原子单位写入，要么全部成功要么全部失败

### 9.1.4 版本控制机制

MVStore 使用全局递增版本号（`currentVersion`，`MVStore.java` 第 184 行）来管理 MVCC。每次 store 操作都会递增版本号，每个 Chunk 关联一个版本号。每个 RootReference 也关联一个版本号。

**图 9-6: MVStore 版本控制图**

```text
<!-- 围栏 ch9:9-6 -->
<!-- 示意：MVStore 版本控制：每次 store 递增 currentVersion，旧根页沿 previous 串成版本链，快照读链上的一跳 -->
版本控制只做一件事：每次 store 换一个新版本号，旧根页沿 previous 留着给快照读

  写：一次 store 一个版本
        版本号 41 ──▶ 42 ──▶ 43 ──▶ 44    （currentVersion 只增不减）
        每个版本在一个 RootReference 上留一跳：

        RootReference(44) ──▶ RootReference(43) ──▶ RootReference(42)
          最新的一跳             previous 指上一跳         早先的版本还挂在链上

  读：MVMap.openVersion(42) 从最新一跳沿 previous 往回走
        走到 version ≤ 42 的那一跳为止，读它的 root
        读方只看链、从不改链，所以并发的写不会让它读到半新半旧的根页

  链留到哪一版
        getOldestVersionToKeep() = min(oldestVersionToKeep,
                                       max(currentVersion - versionsToKeep, INITIAL_VERSION))
        removeUnusedOldVersions() 把低于这条线的那一跳的 previous 置空，链就断在这里
        要的版本已经不在链上时，openVersion() 抛 Unknown version
```

版本控制的核心作用是支持 MVCC 快照读取。当一个事务开始时，它记录当前的 `currentVersion`。在整个事务期间，它读取的 B-Tree 页面都是基于这个版本（或更早版本的）快照。即使有别的事务提交了新的修改（创建了新的 RootReference），当前事务仍然可以看到一致的旧版本数据，
因为旧版本的 RootReference 仍然保留在版本链中。（如图 9-6 所示）

## 9.2 B-Tree 与 Page 结构

MVStore 的 B-Tree 实现由 `Page<K,V>` 抽象类定义。它包含两种具体子类：`NonLeaf`（内部节点）和 `Leaf`（叶子节点）。

**核心文件**: `org/h2/mvstore/Page.java`

Page 是 B-Tree 的基本构建块。每个 Page 属于一个特定的 MVMap，包含一个键数组和值数组（叶子节点）或子节点引用数组（内部节点）。

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `FileUtils` | 476 | 29 | This utility class contains utility functions that use the file system abstraction. |
| `FilePath` | 366 | 29 | A path to a file. |
| `FilePathWrapper` | 170 | 22 | The base class for wrapping / delegating file systems such as the split file system. |
| `FakeFileChannel` | 112 | 11 | Fake file channel to use by in-memory and ZIP file systems. |
| `FileBase` | 91 | 8 | The base class for file implementations. |
| `FileBaseDefault` | 68 | 4 | Default implementation of the slow operations that need synchronization because they involve the file position. |
<!-- /generated -->

### 9.2.1 Page 字段设计

`Page.java` 第 37-80 行定义了页面的核心字段：

```java
public final MVMap<K,V> map;          // 所属 map
private volatile long pos;            // 在 chunk 中的位置 (0=未保存, 1=已删除, >1=已保存)
public int pageNo = -1;               // 在 chunk 中的序号
private K[] keys;                     // 键数组
private int memory;                   // 内存占用估计
private int diskSpaceUsed;            // 磁盘空间占用
```

`pos` 字段使用 `AtomicLongFieldUpdater` 更新（第 89-91 行）。这是为了在页面被保存线程写入位置信息的同时，其他线程可能并发地将页面标记为"已删除"。这种无锁并发更新是 MVStore 的经典模式。

```text
<!-- 围栏 ch9:Page-3f53a366 -->
┌──────────────────────────────────────────────────────────────────┐
│              Page 对象字段内存布局及状态转换                     │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Page<K,V> 对象 (抽象基类)                                       │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ map (final MVMap<K,V>)                               │        │
│  │   └─ 所属 MVMap 引用, 构造时确定, 终身不变           │        │
│  │                                                      │        │
│  │ pos (volatile long, AtomicLongFieldUpdater 更新)     │        │
│  │   ┌───────┬──────────────────────────────────────┐   │        │
│  │   │ 值    │ 含义                                 │   │        │
│  │   ├───────┼──────────────────────────────────────┤   │        │
│  │   │ 0     │ 未持久化 (内存中的新页面)            │   │        │
│  │   │ 1     │ 已删除 (被标记为废弃, 等待回收)      │   │        │
│  │   │ > 1   │ 已持久化 (编码 chunk/offset/length)  │   │        │
│  │   └───────┴──────────────────────────────────────┘   │        │
│  │                                                      │        │
│  │ pageNo (int)                                         │        │
│  │   └─ 页面在 chunk 中的序号, -1 表示未分配            │        │
│  │                                                      │        │
│  │ keys (K[])                                           │        │
│  │   └─ 键数组, 叶子节点和内部节点均包含                │        │
│  │                                                      │        │
│  │ memory (int)                                         │        │
│  │   └─ 内存占用估计, 用于 unsavedMemory 计数           │        │
│  │                                                      │        │
│  │ diskSpaceUsed (int)                                  │        │
│  │   └─ 磁盘空间占用, 与 memory 不同, 包含序列化后的大小│        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  状态转换:                                                       │
│                                                                  │
│  pos == 0          pos > 1              pos == 1                 │
│  ┌───────┐ write() ┌────────────┐ delete() ┌───────┐             │
│  │ NEW   │ ───────▶│ SAVED      │ ────────▶│ DEAD  │             │
│  │ (内存)│         │ (磁盘+内存)│          │ (废弃)│             │
│  └───────┘         └────────────┘          └───────┘             │
│       │                 │                                        │
│       │ GC 回收         │ releaseSavedPages()                    │
│       ▼                 ▼                                        │
│  无引用时回收        GC 回收 (旧版本无人引用时)                  │
│                                                                  │
│  pos 使用 AtomicLongFieldUpdater 的原因:                         │
│  写入线程设置 pos > 1 和 读取线程设置 pos = 1 可能并发           │
│  需要原子性保证, 但不希望使用 synchronized 或 ReentrantLock      │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 9.2.2 序列化格式
**图 9-7: 标注 Page 字段写进 buffer 的次序**

```text
<!-- 围栏 ch9:9-7 -->
<!-- 示意：Page 写入 buffer 时的字段顺序与各字段含义，顺序取自 Page.write() -->
内存里的一个 Page 写进 buffer 时的字段顺序

┌──────────────┬────────────────┬─────────────────────────────────────────────┐
│ 字段         │ 类型           │ 含义                                        │
├──────────────┼────────────────┼─────────────────────────────────────────────┤
│ pageLength   │ int            │ 整个页面序列化后的字节数                    │
│ check        │ short          │ chunkId ^ offset ^ pageLength 算出的校验值  │
│ pageNo       │ varInt         │ 页在 Chunk 里的序号                         │
│ mapId        │ varInt         │ 所属 MVMap 的 id                            │
│ keyCount     │ varInt         │ 键的个数                                    │
│ type         │ byte           │ 0 叶子，1 内部节点；再加 2 表示压缩页       │
│ keys         │ 变长           │ keyCount 个键                               │
│ values       │ 变长           │ 只有叶子节点有：keyCount 个值               │
│ children     │ 变长           │ 只有内部节点有：keyCount+1 个子页位置       │
└──────────────┴────────────────┴─────────────────────────────────────────────┘
压缩页在 keys 之前多一段压缩头：压缩前长度减压缩后长度
```

`Page.read()` 方法（第 594-675 行）从 ByteBuffer 反序列化一个页面。格式如下，如图 9-7 所示：

**图 9-8: Page 磁盘序列化格式 (H2 使用大端序 big-endian)**

```text
<!-- 围栏 ch9:9-8 -->
<!-- 示意：Page 磁盘序列化格式：写出去是一串字段，读回来逐项校验，整数一律大端序 big-endian -->
磁盘上的一个 Page 就是一串字段：先长度与校验和，再标识，最后才是键与值

  写（Page.write 依次 put；前两处与子页位置先占位，由后一步回填）
    pageLength   int      先占位，整页写完由 getPagePosition() 回填
    check        short    同样后填：chunkId、offset、pageLength 三个校验值相异或
    pageNo       varint   这一页在 Chunk 里的编号
    mapId        varint   属于哪个 MVMap，读回时与 map.getId() 比对
    keyCount     varint   键的个数
    type         byte     叶子位加压缩位：PAGE_TYPE_LEAF 与 PAGE_TYPE_NODE 只差这一位，
                          再或上 PAGE_COMPRESSED（LZF）或 PAGE_COMPRESSED_HIGH（Deflate）
    children     8 字节   只 NonLeaf 有，写两遍：先占位，子页落盘后再回填位置
    keys         ...      map.getKeyType().write(buff, keys, keyCount)
    values       ...      只 Leaf 有，writeValues()
    压缩块       ...      expLen > 16 且开了压缩：先写省下的字节数，再写压缩块

  读（Page.read 反过来走同一张表，每读一项校一项）
    pageLength 超出剩余空间、check 与三个校验值的异或不等、mapId 与自己的 map 不符、
    type 的叶子位与实际子类不符 —— 任一处对不上就抛 FILE_CORRUPT
```

反序列化的核心流程（`Page.read()` 第 594-675 行），如图 9-8 所示：
1. 读取 `pageLength` 并校验是否超出 buffer 剩余空间
2. 读取 `check` 短整数，计算校验值 `chunkId ^ offset ^ pageLength` 并对比验证
3. 解析 `pageNo`、`mapId`、`keyCount`、`type` 等元数据
4. 对压缩页面（`type & PAGE_COMPRESSED`），使用 LZF 或 Deflate 解压
5. 调用 `map.getKeyType().read()` 读出键数组
6. 叶子节点调用 `readPayLoad()` 读取值数组

页头最后那个 `type` 字节是位域，不是枚举。最低位 0 是叶子，1 是内部节点。从第 1 位起是压缩标志：LZF 一位。
Deflate 两位（`DataUtils.java:120-135`）。`Page.read(` 只拿最低位与自己的子类比对（`Page.java:635`）。对不上就抛 `ERROR_FILE_CORRUPT`；压缩位加不加，都不影响读回来的类型。

`check` 挡的不是介质损坏，是「页被读到了错误位置」。它把 chunk 号、页内偏移、页长三项折叠后异或（`DataUtils.java:679`）。折叠只是 `(short)((x >>> 16) ^ x)`。同一页从别的 chunk 或别的偏移读出来，
三项一换就对不上。`Page.read(` 当场判损坏（`Page.java:610`）。

### 9.2.3 压缩写入的决策逻辑

`Page.write()` 方法（第 723-793 行）在序列化到 buffer 后，会尝试压缩：

```java
// Page.java:744-782
        int expLen = buff.position() - compressStart;
        if (expLen > 16) {
            int compressionLevel = store.getCompressionLevel();
            if (compressionLevel > 0) {
                Compressor compressor;
                int compressType;
                // ...
        }
        int pageLength = buff.position() - start;
        long pagePos = pageSerializationManager.getPagePosition(getMapId(), start, pageLength, type);
        if (isSaved()) {
            throw DataUtils.newMVStoreException(
```

只有当压缩后的数据确实比原始数据小时才会使用压缩版本。压缩等级分为：
- 等级 1：`CompressLZF`（快速压缩/解压，对应 `PAGE_COMPRESSED`）
- 等级 2：`CompressDeflate`（更高压缩比，对应 `PAGE_COMPRESSED_HIGH`）

```text
<!-- 围栏 ch9:Page-9e7e7bc2 -->
┌───────────────────────────────────────────────────────────────────────┐
│              Page.write() 压缩决策流程                                │
├───────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  序列化完成后, 进入压缩决策:                                          │
│                                                                       │
│  write() 方法中:                                                      │
│       │                                                               │
│       ▼                                                               │
│  compressStart → buff.position() (记录序列化后的位置)                 │
│       │                                                               │
│       ▼                                                               │
│  expLen = buff.position() - compressStart                             │
│       │                                                               │
│       ▼                                                               │
│  ┌─ expLen > 16?                                                      │
│  │    │                                                               │
│  │    ├── 否 → 数据太小, 压缩收益不大, 跳过                           │
│  │    │                                                               │
│  │    └── 是 → ──▶ compressionLevel?                                  │
│  │                    │                                               │
│  │                    ├── 0 (不压缩)                                  │
│  │                    │   └─ 不尝试压缩, 保留原始数据                 │
│  │                    │                                               │
│  │                    ├── 1 (LZF)                                     │
│  │                    │   └─ CompressLZF.compress(exp)                │
│  │                    │                                               │
│  │                    └── 2 (Deflate)                                 │
│  │                        └─ CompressDeflate.compress(exp)            │
│  │                                                                    │
│  │ 尝试压缩后:                                                        │
│  │    │                                                               │
│  │    ▼                                                               │
│  │  compLen = 压缩后长度                                              │
│  │  plus = getVarIntLen(expLen - compLen)  ← 存储差值所需字节         │
│  │    │                                                               │
│  │    ▼                                                               │
│  │  ┌─ compLen + plus < expLen?  (压缩收益检查)                       │
│  │  │    │                                                            │
│  │  │    ├── 是 → 使用压缩版本                                        │
│  │  │    │   ├─ typePos 字节: 设置 PAGE_COMPRESSED 标志               │
│  │  │    │   ├─ 写入 compressTypeLen (expLen - compLen)               │
│  │  │    │   └─ 替换原始数据为压缩数据                                │
│  │  │    │                                                            │
│  │  │    └── 否 → 保留原始数据                                        │
│  │  │        (压缩收益不够, 压缩后反而更大)                           │
│  │  │                                                                 │
│  │  └── 完成, 回到 write() 主流程                                     │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘
```
### 9.2.4 B-Tree 分裂与合并
B-Tree 的平衡通过 `split()` 和 `merge()` 实现。当页面键数超过 `keysPerPage`（默认 48）时，页面会分裂为两个。当页面键数过少时，会尝试与兄弟页面合并。（如图 9-9 所示）

**图 9-9: 拆解 NonLeaf 页超容量后的分裂与中间键上提**

![图 9-9: 拆解 NonLeaf 页超容量后的分裂与中间键上提](assets/diagrams/fig-9-9.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch9:9-9 -->
<!-- 示意：NonLeaf 页超容量分裂成左右两页、中间键提升到父页的示例（键值与子页名为编造） -->
分裂前 (超过容量):
┌──────────────────────────────┐
│ NonLeaf                      │
│ keys: [10, 20, 30, 40, 50]   │ ← 5 个键, 6 个子节点
│ children: [a, b, c, d, e, f] │
└──────────────────────────────┘

分裂后:
┌──────────────────────┐  ┌──────────────────────┐
│ NonLeaf (左)         │  │ NonLeaf (右)         │
│ keys: [10, 20]       │  │ keys: [40, 50]       │
│ children: [a, b, c]  │  │ children: [d, e, f]  │
└──────────────────────┘  └──────────────────────┘
        ▲                            ▲
        └──────────┬─────────────────┘
                   │ 提升键: 30
           ┌───────┴────────┐
           │ NonLeaf (父)   │
           │ keys: [30]     │
           │children:[左,右]│
           └────────────────┘
```
### 9.2.5 Leaf 与 NonLeaf 节点对比
**图 9-10: 对比 Leaf 与 NonLeaf 两类页的结构**

```text
<!-- 围栏 ch9:9-10 -->
<!-- 示意：Leaf 与 NonLeaf 在字段、查找、读写与分裂上的分工，对照为归纳 -->
Page 的两个子类，同一棵 B-Tree 的两层

┌────────────┬──────────────────────────────┬─────────────────────────────────┐
│            │ Leaf                         │ NonLeaf                         │
├────────────┼──────────────────────────────┼─────────────────────────────────┤
│ 存什么     │ keys + values                │ keys + children（子页引用）     │
│ 键数关系   │ keys.length = keyCount       │ keys.length = children.length-1 │
│ 查一个键   │ 二分命中，返回这一层的值     │ 二分后进子页，再往下找          │
│ 读         │ readPayLoad() 读值数组       │ 读子页位置，按需再读子页        │
│ 写         │ 写键与值                     │ 写键与子页的位置                │
│ 分裂       │ 分成两个叶子                 │ 中间键提升到父页，children 分家 │
│ 额外字段   │ values                       │ children、totalCount            │
└────────────┴──────────────────────────────┴─────────────────────────────────┘
```

`Page.java` 中的 `Leaf` 和 `NonLeaf` 子类分别位于第 340-400 行和第 410-476 行。它们在结构和使用场景上有显著差异，如图 9-10 所示：

```text
<!-- 围栏 ch9:Leaf-4e2c67ec -->
┌──────────────────────────────────────────────────────────────────┐
│           Leaf Page  vs  NonLeaf Page 对比图                     │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Leaf Page (叶子节点):              NonLeaf Page (内部节点):     │
│  ┌──────────────────────┐          ┌──────────────────────┐      │
│  │ keys: K[]            │          │ keys: K[]            │      │
│  │ values: V[]          │          │ children: PageRef[]  │      │
│  │ totalCount: long     │          │ totalCount: long     │      │
│  └──────────────────────┘          └──────────────────────┘      │
│                                                                  │
│  字段差异:                           字段差异:                   │
│  ▶ values: 存储实际数据               ▶ children: 存储子节点引用 │
│  ▶ 没有 children                     ▶ 没有 values               │
│  ▶ 所有键值对在同一页面                 ▶每个键对应一个子节点区间│
│                                                                  │
│  角色:                               角色:                       │
│  ▶ 数据存储层                         ▶ 路由层                   │
│  ▶ B-Tree 最底层                      ▶ 中间/根节点              │
│  ▶ split() 产生两个 Leaf              ▶ split() 产生两个 NonLeaf │
│  ▶ 可序列化值             ▶ 不直接序列化值                       │
│                                                                  │
│  子节点引用格式 (children 数组中的 PageRef):                     │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ NonLeaf children[i] → 第 i 个子节点的 pos 值         │        │
│  │ pos 编码: chunkId << 40 | offset | length            │        │
│  │ pos == 0: 未持久化 (内存中的新页面)                  │        │
│  │ pos == 1: 已删除 (被标记为回收)                      │        │
│  │ pos > 1:  已持久化 (文件中的有效位置)                │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  内存占用计算:                                                   │
│  Leaf:  keys数组 + values数组 + 对象头 + totalCount              │
│  NonLeaf: keys数组 + children数组 (8字节/ref) + 对象头           │
│                                                                  │
│  序列化标志位 (type byte):                                       │
│  bit 0 (0x01): 1=NonLeaf, 0=Leaf                                 │
│  bit 1 (0x02): 1=压缩 (PAGE_COMPRESSED)                          │
│  bit 2 (0x04): 1=高压缩 (PAGE_COMPRESSED_HIGH)                   │
│  bit 3 (0x08): 1=已移除 (PAGE_REMOVED)                           │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 9.2.6 Page 反序列化流程 (read)
**图 9-11: 追踪 Page.read() 还原一页的六步与 check 校验**

```text
<!-- 围栏 ch9:9-11 -->
<!-- 示意：Page.read() 的六步还原，以及 check 校验的位置 -->
Page.read() 从 ByteBuffer 复原一个 Page

  1  读 pageLength，确认不越过 buffer 剩下的字节
  2  读 check，用 chunkId ^ offset ^ pageLength 重算并对比
  3  读 pageNo / mapId / keyCount / type
  4  压缩页（type & PAGE_COMPRESSED）：先按 LZF 或 Deflate 解压
  5  keys ← map.getKeyType().read()
  6  叶子：readPayLoad() 读 values；内部节点：读 children 的位置
  ────────────────────────────────────────────────────────────────
  校验不过就不返回半个 Page：损坏在页这一级被发现
```

`Page.read()` 方法从磁盘上的 ByteBuffer 恢复一个完整的 Page 对象。这个过程是 MVStore 启动时加载数据和运行时按需加载页面的基础，如图 9-11 所示：

```text
<!-- 围栏 ch9:Page-a5ebd215 -->
┌──────────────────────────────────────────────────────────────────┐
│              Page.read() 反序列化流程图                          │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ByteBuffer (文件数据)                                           │
│       │                                                          │
│       ▼                                                          │
│  第一步: 读取 pageLength (int)                                   │
│       │                                                          │
│       ├── pageLength < 0 或 > buffer.remaining()                 │
│       │   └──→ 抛出 Error: "File corrupted in chunk ..."         │
│       │                                                          │
│       ▼                                                          │
│  第二步: 读取 check (short)                                      │
│       │                                                          │
│       ├── expected = chunkId ^ offset ^ pageLength               │
│       ├── check != expected                                      │
│       │   └──→ 抛出 Error: "File corrupted in chunk ..."         │
│       │                                                          │
│       ▼                                                          │
│  第三步: 读取 pageNo (varInt)                                    │
│       ├── 页面在 chunk 内的序号                                  │
│       │                                                          │
│       ▼                                                          │
│  第四步: 读取 mapId (varInt)                                     │
│       ├── mapId (-1 或无效)                                      │
│       │   └──→ 抛出 Error: "File corrupted in chunk ..."         │
│       │                                                          │
│       ▼                                                          │
│  第五步: 读取 keyCount (varInt)                                  │
│       │                                                          │
│       ▼                                                          │
│  第六步: 读取 type (byte)                                        │
│       │                                                          │
│       ├── (type & 1) == 0 → Leaf Page ← 数据页                   │
│       ├── (type & 1) == 1 → NonLeaf Page ← 内部节点              │
│       │                                                          │
│       ▼                                                          │
│  第七步: 条件解压                                                │
│       │                                                          │
│       ├── (type & PAGE_COMPRESSED) != 0                          │
│       │   └──→ 读取 compressTypeLen (varInt: expLen - compLen)   │
│       │   └──→ 解压 LZF 或 Deflate 数据                          │
│       │   └──→ 将解压后的数据放回 ByteBuffer                     │
│       │                                                          │
│       ▼                                                          │
│  第八步: 读取键数组 (keys)                                       │
│       │                                                          │
│       ├── map.getKeyType().read(buff) × keyCount                 │
│       │                                                          │
│       ▼                                                          │
│  第九步: 分类型读取                                              │
│       │                                                          │
│       ├── NonLeaf: 读取 children 数组                            │
│       │   └── readChildPagePositions(buff, keyCount + 1)         │
│       │   └── 每个子节点位置: 8 字节 long (chunk+offset+len)     │
│       │                                                          │
│       └── Leaf: 调用 readPayLoad(buff, keyCount)                 │
│           └── map.getValueType().read(buff) × keyCount           │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
反序列化过程中最关键的校验是 `check` 值。它使用 chunkId、页面偏移量和 pageLength 三个独立来源的信息计算校验和。这确保页面数据的三个维度（属于哪个 chunk、在文件中的位置、大小）与写入时一致。这种校验机制可以在页面级别检测数据损坏。（如图 9-11 所示）

### 9.2.7 Page 序列化流程 (write)

**图 9-12: 拆解 Page.write() 把一页变成字节**

```text
<!-- 围栏 ch9:9-12 -->
<!-- 示意：Page.write() 的四步序列化，以及压缩与否的取舍 -->
Page.write() 把一个 Page 变成字节，是 read 的反向

  1  在 buffer 头部留出 header 的位置
  2  写 keys，再写 values（叶子）或 children 位置（内部节点）
  3  试压缩：比一比压缩前后长度，省不出空间就存原文
  4  回填 pageLength / check / keyCount / type
  ────────────────────────────────────────────────────────────────
  出来的 ByteBuffer 交给 FileStore，追加进当前 Chunk
  一次写入只在 Chunk 落盘时才算持久化
```

`Page.write()` 方法是 read() 的逆过程。它将内存中的 Page 对象序列化为字节流，并可选地压缩数据部分。序列化过程在 `Page.java` 第 723-793 行实现，如图 9-12 所示：

```text
<!-- 围栏 ch9:Page-d6047b30 -->
┌──────────────────────────────────────────────────────────────────┐
│              Page.write() 序列化流程图                           │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  起始: ByteBuffer (预分配, 通常 4KB)                             │
│       │                                                          │
│       ▼                                                          │
│  第一步: 预留 pageLength 位置 (4 字节, 稍后填充)                 │
│       │                                                          │
│       ▼                                                          │
│  第二步: 写入 check (short)                                      │
│       │  = chunkId ^ offset ^ 0 (占位, 稍后修正)                 │
│       │                                                          │
│       ▼                                                          │
│  第三步: 写入 pageNo (varInt)                                    │
│       │                                                          │
│       ▼                                                          │
│  第四步: 写入 mapId (varInt)                                     │
│       │                                                          │
│       ▼                                                          │
│  第五步: 写入 keyCount (varInt) + 保留 type 位置 (1 字节)        │
│       │                                                          │
│       ▼                                                          │
│  第六步: NonLeaf → 写入 children 数组 (long[] → 8 bytes each)    │
│       │                                                          │
│       ▼                                                          │
│  第七步: 标记压缩起始位置 compressStart = buff.position()        │
│       │                                                          │
│       ▼                                                          │
│  第八步: 写入 keys (使用 map.getKeyType().write())               │
│       │                                                          │
│       ▼                                                          │
│  第九步: Leaf → 写入 values (使用 map.getValueType().write())    │
│       │                                                          │
│       ▼                                                          │
│  第十步: 尝试压缩 (如果未压缩数据 > 16 字节)                     │
│       │                                                          │
│       ├── expLen = buff.position() - compressStart               │
│       ├── 尝试 LZF 或 Deflate 压缩                               │
│       ├── compLen + header < expLen?                             │
│       │   ├── 是: 替换 type 字节为压缩标志                       │
│       │   │      写入 compressTypeLen (varInt)                   │
│       │   │      替换 keys+values 区域为压缩数据                 │
│       │   └── 否: 保留原始数据 (压缩收益不够)                    │
│       │                                                          │
│       ▼                                                          │
│  第十一步: 回到 buffer 开头, 写入 pageLength                     │
│       │                                                          │
│       ▼                                                          │
│  第十二步: 修正 check 值 = chunkId ^ offset ^ pageLength         │
│       │                                                          │
│       ▼                                                          │
│  完成: ByteBuffer 准备好写入 chunk                               │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
`pageLength` 与 `check` 在 `Page.write(` 里只写占位零。真正的值要等整页长度定了才回填。回填在 `FileStore.PageSerializationManager.getPagePosition(` 里做。
页长与校验值由它写到页内的绝对位置（`FileStore.java:2227`）。指针由 `DataUtils.composePagePos(` 拼（`FileStore.java:2230`）。chunk 号占高 26 位，页内偏移占 32 位。长度代码占 5 位，
类型占最低 1 位（`DataUtils.java:627`）。落盘前还有一步 CAS。这页若已被别的线程标为删除。`pos` 的目标值就从 0 换成 1（`Page.java:786`）。

### 9.2.8 内存管理与 Page 驱逐
**图 9-13: 对比 Page 的内存形态、磁盘形态与旧版本回收**

```text
<!-- 围栏 ch9:9-13 -->
<!-- 示意：一个 Page 的内存形态与磁盘形态，以及旧版本被谁回收 -->
一个 Page 同时有内存形态和磁盘形态，两边的账要分开算

  ┌───────────────────────┐   write()   ┌───────────────────────┐
  │ 内存中的 Page         │ ──────────▶ │ Chunk 里的字节        │
  │ 不可变，改就换一个    │ ◀────────── │ 存在则按需读回        │
  └───────────────────────┘   read()    └───────────────────────┘
                 │
                 │ 旧版本没有事务的快照再引用它
                 ▼
      由 Java GC 回收；这里没有 LRU 式的页面池
      unsavedMemory 记的是还没落盘的那部分
```

MVStore 的内存管理比较复杂。原因是页面既在内存中存在（用于快速读取），又在磁盘上存在（用于持久化）。MVStore 需要平衡内存使用和磁盘访问，如图 9-13 所示：

**图 9-14: Page 内存生命周期与驱逐流程**

```text
<!-- 围栏 ch9:9-14 -->
<!-- 示意：Page 的内存生命周期：不可变对象、PageReference 懒取、落盘后清引用，靠 GC 驱逐而不是 LRU -->
没有 Buffer Pool，也没有 LRU：一个 Page 能不能留在内存，全看还有没有人引用它

  改一页 = 造一个新的 Page，旧 Page 一个字节都不动
        RootReference(44).root ──▶ Page（新）
        RootReference(43).root ──▶ Page（旧）   版本链还指着它，GC 收不走

  NonLeaf 往下一层取页
        PageReference.getPage() ──▶ 页还在内存就直接给
              │ 已经被清成 null
              ▼
        map.readPage(pos) ──▶ 按位置从 Chunk 里重新反序列化出一个 Page

  落盘之后放掉内存副本
        releaseSavedPages() ──▶ PageReference.clearPageReference()
              │ 只清 isSaved() 为真的页：还没落盘的页不能丢内存副本
              ▼
        位置留在 PageReference.pos 里，下次要用再按位置读回来

  文件层面的回收另算：dropUnusedChunks() 收回不再被任何根页指到的 Chunk
```

MVStore 没有传统数据库中的 Buffer Pool 页面置换机制（如 LRU）。相反，它依赖于 Java GC 和不可变对象的特性。当一个页面的更新版本替代旧版本后，旧版本如果没有被任何事务的快照引用，GC 会自动回收。这种设计简化了代码，但依赖于 JVM 的内存管理和 GC 性能。（如图 9-14 所示）

<!-- generated:api -->

本章范围内共 229 个公开入口，分布在 20 个类型或函数中（全章 31 个单元，其中 11 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §9.8.3。

- `FileUtils.canWrite()` — `org/h2/store/fs/FileUtils.java:317`
- `FileUtils.createDirectories()` — `org/h2/store/fs/FileUtils.java:372`
- `FileUtils.createDirectory()` — `org/h2/store/fs/FileUtils.java:84`
- `FileUtils.createFile()` — `org/h2/store/fs/FileUtils.java:96`
- `FileUtils.createTempFile()` — `org/h2/store/fs/FileUtils.java:412`
- `FileUtils.delete()` — `org/h2/store/fs/FileUtils.java:108`
<!-- /generated -->

## 9.3 Chunk 文件布局

Chunk 是 MVStore 中一次性持久化写入的数据单元。每次 `store()` 调用会产生一个新的 Chunk，其中包含所有脏页面的序列化数据。

**核心文件**: `org/h2/mvstore/Chunk.java`, `mvstore/SFChunk.java`, `mvstore/FileStore.java`

<!-- generated:type-list -->

公开入口数列与 §9.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `org.h2.store.fs` | 7 | 0 | 0 | 104 |
| `org.h2.store.fs.mem` | 4 | 0 | 0 | 20 |
| `org.h2.store.fs.niomem` | 4 | 0 | 0 | 20 |
| `org.h2.store.fs.encrypt` | 3 | 0 | 0 | 14 |
| `org.h2.store.fs.zip` | 2 | 0 | 0 | 21 |
| `org.h2.store.fs.rec` | 2 | 0 | 0 | 11 |
| `org.h2.store.fs.disk` | 1 | 0 | 0 | 22 |
| `org.h2.store.fs.split` | 2 | 0 | 0 | 11 |
| `org.h2.store.fs.retry` | 2 | 0 | 0 | 2 |
| `org.h2.store.fs.niomapped` | 2 | 0 | 0 | 2 |
| `org.h2.store.fs.async` | 2 | 0 | 0 | 2 |
<!-- /generated -->

### 9.3.1 Chunk 字段

`Chunk.java` 第 26-148 行定义了 chunk 的关键属性：

```java
public final int id;           // chunk ID (0 ~ 2^26 - 1)
public volatile long block;    // 文件中的起始块号 (以 block 为单位)
public int len;                // chunk 长度 (以 block 为单位)
int pageCount;                 // 总页面数
int pageCountLive;             // 存活页面数
int tocPos;                    // Table of Content 在 chunk 中的偏移
long maxLen;                   // 所有页面的最大长度总和
long maxLenLive;               // 所有存活页面的最大长度总和
long version;                  // 该 chunk 对应的版本
long time;                     // 创建时间 (ms, 从 store 创建开始计时)
public long unused;            // 何时不再需要 (ms)
long unusedAtVersion;          // 可被回收的版本号
int collectPriority;           // 垃圾回收优先级 (0=需要回收, 值越大优先级越低)
```
```text
<!-- 围栏 ch9:Chunk-2ec6a2fe -->
┌─────────────────────────────────────────────────────────────────────────┐
│              Chunk 核心字段分类与关系图                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  Chunk (单个持久化单元)                                                 │
│  ┌──────────────────────────────────────────────────────┐               │
│  │  标识字段:                                                │        │
│  │  ┌───────────────────────────────────────────────┐       │        │
│  │  │ id (final)   ← chunk 唯一编号 (0 ~ 2^26 - 1)  │        │        │
│  │  │ block        ← 文件中的起始块号               │        │        │
│  │  │ len          ← chunk 占用的 block 数          │        │        │
│  │  └───────────────────────────────────────────────┘       │        │
│  │                                                      │               │
│  │  页面统计:                                                  │        │
│  │  ┌───────────────────────────────────────────────┐       │        │
│  │  │ pageCount      ← 总页面数                     │        │        │
│  │  │ pageCountLive  ← 仍存活的页面数               │        │        │
│  │  │ maxLen         ← 所有页面的最大长度总和       │        │        │
│  │  │ maxLenLive     ← 存活页面的最大长度总和       │        │        │
│  │  │ tocPos         ← Table of Content 偏移        │        │        │
│  │  └───────────────────────────────────────────────┘       │        │
│  │                                                      │               │
│  │  版本与时间:                                                │        │
│  │  ┌───────────────────────────────────────────────┐       │        │
│  │  │ version    ← 创建时的 MVStore 版本号          │        │        │
│  │  │ time       ← 创建时间 (ms, 相对 store)        │        │        │
│  │  └───────────────────────────────────────────────┘       │        │
│  │                                                      │               │
│  │  回收状态:                                                  │        │
│  │  ┌───────────────────────────────────────────────┐       │        │
│  │  │ unused           ← 何时不再需要 (ms)          │        │        │
│  │  │ unusedAtVersion  ← 可被回收的版本号           │        │        │
│  │  │ collectPriority  ← 回收优先级 (0=最高)        │        │        │
│  │  └───────────────────────────────────────────────┘       │        │
│  └──────────────────────────────────────────────────────┘               │
│                                                                         │
│  字段间的关键关系:                                                      │
│  ┌───────────────────────────────────────────────────────┐              │
│  │ collectPriority = (version - unusedAtVersion) / 100   │              │
│  │   → 值越小, 回收优先级越高                            │              │
│  │   → 为 0 时立即回收                                   │              │
│  │                                                       │              │
│  │ pageCountLive / pageCount = 存活率                    │              │
│  │   → 存活率低 → 适合紧缩 (compact)                     │              │
│  │                                                       │              │
│  │ block + len 定义了 chunk 在文件中的物理范围               │        │
│  │ id 用于 chunk 之间的引用和 ToC 索引                   │              │
│  └───────────────────────────────────────────────────────┘              │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

<!-- generated:paths -->

本章源码清单共记录 214 条调用路径（其中可解析 93 条）：按入口→落点去重并剔除异常工厂与纯工具类终点后保留 161 条（剔除 53 条，含重复组合与静态解析中断）；下表按跳数降序列出 20 条，另有 141 条未列。
第9章按跳数降序下表最多列出 20 行，其余 141 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `open` · `org/h2/store/fs/encrypt/FilePathEncrypt.java:33` | 静态解析中断于 `String.replace` | 2 | — | `FileUtils.open`（`org/h2/store/fs/encrypt/FilePathEncrypt.java:35`） |
| `register` · `org/h2/store/fs/encrypt/FilePathEncrypt.java:28` | `FilePath.getScheme` · `org/h2/store/fs/FilePath.java:343` | 2 | `org/h2/store/fs/FilePath.java:343` | `FilePath.register`（`org/h2/store/fs/encrypt/FilePathEncrypt.java:29`） |
| `register` · `org/h2/store/fs/rec/FilePathRec.java:29` | `FilePath.getScheme` · `org/h2/store/fs/FilePath.java:343` | 2 | `org/h2/store/fs/FilePath.java:343` | `FilePath.register`（`org/h2/store/fs/rec/FilePathRec.java:30`） |
| `createTempFile` · `org/h2/store/fs/FilePath.java:298` | `FilePath.exists` · `org/h2/store/fs/FilePath.java:139` | 1 | `org/h2/store/fs/FilePath.java:139` | — |
| `canWrite` · `org/h2/store/fs/FilePathWrapper.java:72` | `FilePath.canWrite` · `org/h2/store/fs/FilePath.java:201` | 1 | `org/h2/store/fs/FilePath.java:201` | — |
| `createDirectory` · `org/h2/store/fs/FilePathWrapper.java:77` | `FilePath.createDirectory` · `org/h2/store/fs/FilePath.java:206` | 1 | `org/h2/store/fs/FilePath.java:206` | — |
| `createFile` · `org/h2/store/fs/FilePathWrapper.java:82` | `FilePath.createFile` · `org/h2/store/fs/FilePath.java:132` | 1 | `org/h2/store/fs/FilePath.java:132` | — |
| `createTempFile` · `org/h2/store/fs/FilePath.java:298` | `FilePath.createFile` · `org/h2/store/fs/FilePath.java:132` | 1 | `org/h2/store/fs/FilePath.java:132` | — |
| `createTempFile` · `org/h2/store/fs/FilePath.java:298` | `FilePath.open` · `org/h2/store/fs/FilePath.java:270` | 1 | `org/h2/store/fs/FilePath.java:270` | — |
| `createTempFile` · `org/h2/store/fs/FileUtils.java:412` | `FilePath.toString` · `org/h2/store/fs/FilePath.java:332` | 1 | `org/h2/store/fs/FilePath.java:332` | — |
| `delete` · `org/h2/store/fs/FilePathWrapper.java:87` | `FilePath.delete` · `org/h2/store/fs/FilePath.java:145` | 1 | `org/h2/store/fs/FilePath.java:145` | — |
| `exists` · `org/h2/store/fs/FileUtils.java:73` | `FilePath.exists` · `org/h2/store/fs/FilePath.java:139` | 1 | `org/h2/store/fs/FilePath.java:139` | — |
| `get` · `org/h2/store/fs/FilePath.java:76` | `FilePath.getPath` · `org/h2/store/fs/FilePath.java:354` | 1 | `org/h2/store/fs/FilePath.java:354` | — |
| `getName` · `org/h2/store/fs/FileUtils.java:182` | 静态解析中断于 `String.replace` | 1 | — | — |
| `getName` · `org/h2/store/fs/FileUtils.java:182` | 静态解析中断于 `Math.max` | 1 | — | — |
| `getParent` · `org/h2/store/fs/FilePathWrapper.java:97` | `FilePath.getParent` · `org/h2/store/fs/FilePath.java:166` | 1 | `org/h2/store/fs/FilePath.java:166` | — |
| `getParent` · `org/h2/store/fs/FileUtils.java:131` | `FilePath.toString` · `org/h2/store/fs/FilePath.java:332` | 1 | `org/h2/store/fs/FilePath.java:332` | — |
| `isAbsolute` · `org/h2/store/fs/FilePathWrapper.java:102` | `FilePath.isAbsolute` · `org/h2/store/fs/FilePath.java:187` | 1 | `org/h2/store/fs/FilePath.java:187` | — |
| `isDirectory` · `org/h2/store/fs/FilePathWrapper.java:107` | `FilePath.isDirectory` · `org/h2/store/fs/FilePath.java:173` | 1 | `org/h2/store/fs/FilePath.java:173` | — |
| `isRegularFile` · `org/h2/store/fs/FilePathWrapper.java:112` | `FilePath.isRegularFile` · `org/h2/store/fs/FilePath.java:180` | 1 | `org/h2/store/fs/FilePath.java:180` | — |
<!-- /generated -->

### 9.3.2 文件布局
**图 9-15: 标注数据文件里 block 与 Chunk 的排布**

```text
<!-- 围栏 ch9:9-15 -->
<!-- 示意：block、store header 的双副本与 Chunk 内部结构的层次，层次为归纳 -->
数据文件是 block 的序列，Chunk 落在其中连续的若干个 block 上

  block 0        1        2        3        4        5
  ┌────────┐┌────────┐┌────────────────────────────────────────────┐
  │ store  ││ store  ││ chunk 1（跨 block 2 起的若干块）           │
  │ header ││ header ││ header | pages … | toc | footer            │
  │ 副本 A ││ 副本 B ││ 1024B        页的字节   128B               │
  └────────┘└────────┘└────────────────────────────────────────────┘
  两处 header 互为备份：读完 header 里的 chunk 与 block 才知道最新的 Chunk 在哪
```

MVStore 文件采用块对齐的布局方式。块大小固定为 4096 字节（`BLOCK_SIZE`）。（如图 9-15 所示）

**Store Header**（写两遍到 block 0 和 block 1，崩溃安全）：

```text
<!-- 围栏 ch9:blockSize-76ee16f8 -->
H:2,blockSize:4096,format:3,created:1712345678,
formatRead:3,chunk:5,block:12,version:42,clean:1,
fletcher:0xABCD1234
```

Store header 中记录了最后一个有效 chunk 的位置（`chunk` + `block` 字段），这是崩溃恢复的起点。

**Chunk Header**（`Chunk.java` 第 38 行：`MAX_HEADER_LENGTH = 1024`）：

```text
<!-- 围栏 ch9:pinCount-20e38cee -->
chunk:3,block:2,len:47,pages:128,pinCount:0,
max:123456,map:5,root:987654,time:3600,
version:42,next:0,toc:65432
```

**Chunk Footer**（`Chunk.java` 第 44 行：`FOOTER_LENGTH = 128`）的四个键值，如图 9-16 所示：
**图 9-16: 标注 chunk footer 的四个键值样例**

```text
<!-- 围栏 ch9:9-16 -->
<!-- 示意：chunk footer 的四个键值样例（chunk/len/version/fletcher，数值为编造） -->
chunk:3,len:47,version:42,fletcher:0x12345678
```

Footer 中的 Fletcher32 校验和用于检测 chunk 是否完整写入。在 `SingleFileStore` 中。写入 chunk 的流程（`FileStore.java` 第 1467-1517 行 `serializeToBuffer()`）为：

1. 在 buffer 头部预留 header 空间
2. 序列化所有脏页面，递归写入
3. 持久化 Layout Map 根页面（`layoutRoot.writeUnsavedRecursive()`）
4. 生成 Table of Content（ToC）
5. 追加 footer 并校验
6. 对齐到 block 边界

**Table of Content（ToC）** 是 Chunk 中所有页面的索引。每个页面对应一个 `long` 值。编码了 `mapId + offset + length + type`。ToC 的作用是在崩溃恢复时快速枚举和校验所有页面。

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#fileFormat`)
> 详细说明了 file header 双副本设计、chunk 的 header/footer 字段定义和 checksum 机制。

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#fileFormat`)
> 详细说明了 page 的二进制格式：length、checksum、mapId、keys/values 数组以及 64-bit page pointer 编码。

<!-- generated:coords -->

本章范围内共 229 个公开入口，下表列出前 20 项入口与源码坐标；其余入口列在表后。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `FileUtils.canWrite()` | `org/h2/store/fs/FileUtils.java:317` | 公开入口（源码未附职责注释） |
| `FileUtils.createDirectories()` | `org/h2/store/fs/FileUtils.java:372` | 公开入口（源码未附职责注释） |
| `FileUtils.createDirectory()` | `org/h2/store/fs/FileUtils.java:84` | 公开入口（源码未附职责注释） |
| `FileUtils.createFile()` | `org/h2/store/fs/FileUtils.java:96` | 公开入口（源码未附职责注释） |
| `FileUtils.createTempFile()` | `org/h2/store/fs/FileUtils.java:412` | 公开入口（源码未附职责注释） |
| `FileUtils.delete()` | `org/h2/store/fs/FileUtils.java:108` | 公开入口（源码未附职责注释） |
| `FileUtils.deleteRecursive()` | `org/h2/store/fs/FileUtils.java:352` | 公开入口（源码未附职责注释） |
| `FileUtils.exists()` | `org/h2/store/fs/FileUtils.java:73` | 公开入口（源码未附职责注释） |
| `FileUtils.getName()` | `org/h2/store/fs/FileUtils.java:182` | 公开入口（源码未附职责注释） |
| `FileUtils.getParent()` | `org/h2/store/fs/FileUtils.java:131` | 公开入口（源码未附职责注释） |
| `FileUtils.isAbsolute()` | `org/h2/store/fs/FileUtils.java:143` | 公开入口（源码未附职责注释） |
| `FileUtils.isDirectory()` | `org/h2/store/fs/FileUtils.java:238` | 公开入口（源码未附职责注释） |
| `FileUtils.isRegularFile()` | `org/h2/store/fs/FileUtils.java:248` | 公开入口（源码未附职责注释） |
| `FileUtils.lastModified()` | `org/h2/store/fs/FileUtils.java:213` | 公开入口（源码未附职责注释） |
| `FileUtils.modeToOptions()` | `org/h2/store/fs/FileUtils.java:455` | 公开入口（源码未附职责注释） |
| `FileUtils.move()` | `org/h2/store/fs/FileUtils.java:159` | 公开入口（源码未附职责注释） |
| `FileUtils.moveAtomicReplace()` | `org/h2/store/fs/FileUtils.java:171` | 公开入口（源码未附职责注释） |
| `FileUtils.newBufferedReader()` | `org/h2/store/fs/FileUtils.java:290` | 公开入口（源码未附职责注释） |
| `FileUtils.newDirectoryStream()` | `org/h2/store/fs/FileUtils.java:194` | 公开入口（源码未附职责注释） |
| `FileUtils.newInputStream()` | `org/h2/store/fs/FileUtils.java:276` | 公开入口（源码未附职责注释） |

其余公开入口与源码坐标：

```text
<!-- 围栏 ch9:FileUtils-9bc90dda -->
`FileUtils.newOutputStream()` — `org/h2/store/fs/FileUtils.java:305`
`FileUtils.open()` — `org/h2/store/fs/FileUtils.java:262`
`FileUtils.readFully()` — `org/h2/store/fs/FileUtils.java:425`
`FileUtils.setReadOnly()` — `org/h2/store/fs/FileUtils.java:329`
`FileUtils.size()` — `org/h2/store/fs/FileUtils.java:226`
`FileUtils.toRealPath()` — `org/h2/store/fs/FileUtils.java:119`
`FileUtils.tryDelete()` — `org/h2/store/fs/FileUtils.java:393`
`FileUtils.unwrap()` — `org/h2/store/fs/FileUtils.java:340`
`FileUtils.writeFully()` — `org/h2/store/fs/FileUtils.java:442`
`FilePath.canWrite()` — `org/h2/store/fs/FilePath.java:201`
`FilePath.correctFileName()` — `org/h2/store/fs/FilePath.java:224`
`FilePath.createDirectory()` — `org/h2/store/fs/FilePath.java:206`
`FilePath.createFile()` — `org/h2/store/fs/FilePath.java:132`
`FilePath.createTempFile()` — `org/h2/store/fs/FilePath.java:298`
`FilePath.delete()` — `org/h2/store/fs/FilePath.java:145`
`FilePath.exists()` — `org/h2/store/fs/FilePath.java:139`
`FilePath.get()` — `org/h2/store/fs/FilePath.java:76`
`FilePath.getName()` — `org/h2/store/fs/FilePath.java:213`
`FilePath.getParent()` — `org/h2/store/fs/FilePath.java:166`
`FilePath.getPath()` — `org/h2/store/fs/FilePath.java:354`
`FilePath.getScheme()` — `org/h2/store/fs/FilePath.java:343`
`FilePath.isAbsolute()` — `org/h2/store/fs/FilePath.java:187`
`FilePath.isDirectory()` — `org/h2/store/fs/FilePath.java:173`
`FilePath.isRegularFile()` — `org/h2/store/fs/FilePath.java:180`
`FilePath.lastModified()` — `org/h2/store/fs/FilePath.java:194`
`FilePath.moveTo()` — `org/h2/store/fs/FilePath.java:125`
`FilePath.newDirectoryStream()` — `org/h2/store/fs/FilePath.java:152`
`FilePath.newFileChannelOutputStream()` — `org/h2/store/fs/FilePath.java:252`
`FilePath.newInputStream()` — `org/h2/store/fs/FilePath.java:278`
`FilePath.newOutputStream()` — `org/h2/store/fs/FilePath.java:240`
`FilePath.open()` — `org/h2/store/fs/FilePath.java:270`
`FilePath.register()` — `org/h2/store/fs/FilePath.java:98`
`FilePath.setReadOnly()` — `org/h2/store/fs/FilePath.java:287`
`FilePath.size()` — `org/h2/store/fs/FilePath.java:116`
`FilePath.toRealPath()` — `org/h2/store/fs/FilePath.java:159`
`FilePath.toString()` — `org/h2/store/fs/FilePath.java:332`
`FilePath.unregister()` — `org/h2/store/fs/FilePath.java:107`
`FilePath.unwrap()` — `org/h2/store/fs/FilePath.java:362`
`FilePathWrapper.canWrite()` — `org/h2/store/fs/FilePathWrapper.java:72`
`FilePathWrapper.createDirectory()` — `org/h2/store/fs/FilePathWrapper.java:77`
`FilePathWrapper.createFile()` — `org/h2/store/fs/FilePathWrapper.java:82`
`FilePathWrapper.createTempFile()` — `org/h2/store/fs/FilePathWrapper.java:166`
`FilePathWrapper.delete()` — `org/h2/store/fs/FilePathWrapper.java:87`
`FilePathWrapper.exists()` — `org/h2/store/fs/FilePathWrapper.java:92`
`FilePathWrapper.getParent()` — `org/h2/store/fs/FilePathWrapper.java:97`
`FilePathWrapper.getPath()` — `org/h2/store/fs/FilePathWrapper.java:23`
`FilePathWrapper.isAbsolute()` — `org/h2/store/fs/FilePathWrapper.java:102`
`FilePathWrapper.isDirectory()` — `org/h2/store/fs/FilePathWrapper.java:107`
`FilePathWrapper.isRegularFile()` — `org/h2/store/fs/FilePathWrapper.java:112`
`FilePathWrapper.lastModified()` — `org/h2/store/fs/FilePathWrapper.java:117`
`FilePathWrapper.moveTo()` — `org/h2/store/fs/FilePathWrapper.java:136`
`FilePathWrapper.newDirectoryStream()` — `org/h2/store/fs/FilePathWrapper.java:127`
`FilePathWrapper.newInputStream()` — `org/h2/store/fs/FilePathWrapper.java:141`
`FilePathWrapper.newOutputStream()` — `org/h2/store/fs/FilePathWrapper.java:146`
`FilePathWrapper.open()` — `org/h2/store/fs/FilePathWrapper.java:151`
`FilePathWrapper.setReadOnly()` — `org/h2/store/fs/FilePathWrapper.java:156`
`FilePathWrapper.size()` — `org/h2/store/fs/FilePathWrapper.java:161`
`FilePathWrapper.toRealPath()` — `org/h2/store/fs/FilePathWrapper.java:122`
`FilePathWrapper.unwrap()` — `org/h2/store/fs/FilePathWrapper.java:38`
`FilePathWrapper.wrap()` — `org/h2/store/fs/FilePathWrapper.java:33`
`FakeFileChannel.force()` — `org/h2/store/fs/FakeFileChannel.java:109`
`FakeFileChannel.lock()` — `org/h2/store/fs/FakeFileChannel.java:34`
`FakeFileChannel.map()` — `org/h2/store/fs/FakeFileChannel.java:39`
`FakeFileChannel.position()` — `org/h2/store/fs/FakeFileChannel.java:44`
`FakeFileChannel.read()` — `org/h2/store/fs/FakeFileChannel.java:54`
`FakeFileChannel.size()` — `org/h2/store/fs/FakeFileChannel.java:69`
`FakeFileChannel.transferFrom()` — `org/h2/store/fs/FakeFileChannel.java:74`
`FakeFileChannel.transferTo()` — `org/h2/store/fs/FakeFileChannel.java:79`
`FakeFileChannel.truncate()` — `org/h2/store/fs/FakeFileChannel.java:84`
`FakeFileChannel.tryLock()` — `org/h2/store/fs/FakeFileChannel.java:89`
`FakeFileChannel.write()` — `org/h2/store/fs/FakeFileChannel.java:94`
`FileBase.force()` — `org/h2/store/fs/FileBase.java:42`
`FileBase.lock()` — `org/h2/store/fs/FileBase.java:52`
`FileBase.map()` — `org/h2/store/fs/FileBase.java:58`
`FileBase.read()` — `org/h2/store/fs/FileBase.java:22`
`FileBase.transferFrom()` — `org/h2/store/fs/FileBase.java:70`
`FileBase.transferTo()` — `org/h2/store/fs/FileBase.java:75`
`FileBase.tryLock()` — `org/h2/store/fs/FileBase.java:80`
`FileBase.write()` — `org/h2/store/fs/FileBase.java:32`
`FileBaseDefault.position()` — `org/h2/store/fs/FileBaseDefault.java:21`
`FileBaseDefault.read()` — `org/h2/store/fs/FileBaseDefault.java:35`
`FileBaseDefault.truncate()` — `org/h2/store/fs/FileBaseDefault.java:53`
`FileBaseDefault.write()` — `org/h2/store/fs/FileBaseDefault.java:44`
`Recorder.log()` — `org/h2/store/fs/Recorder.java:57`
`FilePathMem.canWrite()` — `org/h2/store/fs/mem/FilePathMem.java:109`
`FilePathMem.createDirectory()` — `org/h2/store/fs/mem/FilePathMem.java:158`
`FilePathMem.createFile()` — `org/h2/store/fs/mem/FilePathMem.java:53`
`FilePathMem.delete()` — `org/h2/store/fs/mem/FilePathMem.java:74`
`FilePathMem.exists()` — `org/h2/store/fs/mem/FilePathMem.java:64`
`FilePathMem.getParent()` — `org/h2/store/fs/mem/FilePathMem.java:114`
`FilePathMem.getPath()` — `org/h2/store/fs/mem/FilePathMem.java:27`
`FilePathMem.getScheme()` — `org/h2/store/fs/mem/FilePathMem.java:209`
`FilePathMem.isAbsolute()` — `org/h2/store/fs/mem/FilePathMem.java:142`
`FilePathMem.isDirectory()` — `org/h2/store/fs/mem/FilePathMem.java:120`
`FilePathMem.isRegularFile()` — `org/h2/store/fs/mem/FilePathMem.java:131`
`FilePathMem.lastModified()` — `org/h2/store/fs/mem/FilePathMem.java:153`
`FilePathMem.moveTo()` — `org/h2/store/fs/mem/FilePathMem.java:39`
`FilePathMem.newDirectoryStream()` — `org/h2/store/fs/mem/FilePathMem.java:87`
`FilePathMem.open()` — `org/h2/store/fs/mem/FilePathMem.java:169`
`FilePathMem.setReadOnly()` — `org/h2/store/fs/mem/FilePathMem.java:104`
`FilePathMem.size()` — `org/h2/store/fs/mem/FilePathMem.java:34`
`FilePathMem.toRealPath()` — `org/h2/store/fs/mem/FilePathMem.java:148`
`FilePathMemLZF.getPath()` — `org/h2/store/fs/mem/FilePathMemLZF.java:14`
`FilePathMemLZF.getScheme()` — `org/h2/store/fs/mem/FilePathMemLZF.java:26`
`FilePathNioMem.canWrite()` — `org/h2/store/fs/niomem/FilePathNioMem.java:108`
`FilePathNioMem.createDirectory()` — `org/h2/store/fs/niomem/FilePathNioMem.java:159`
`FilePathNioMem.createFile()` — `org/h2/store/fs/niomem/FilePathNioMem.java:57`
`FilePathNioMem.delete()` — `org/h2/store/fs/niomem/FilePathNioMem.java:78`
`FilePathNioMem.exists()` — `org/h2/store/fs/niomem/FilePathNioMem.java:68`
`FilePathNioMem.getParent()` — `org/h2/store/fs/niomem/FilePathNioMem.java:113`
`FilePathNioMem.getPath()` — `org/h2/store/fs/niomem/FilePathNioMem.java:31`
`FilePathNioMem.getScheme()` — `org/h2/store/fs/niomem/FilePathNioMem.java:205`
`FilePathNioMem.isAbsolute()` — `org/h2/store/fs/niomem/FilePathNioMem.java:143`
`FilePathNioMem.isDirectory()` — `org/h2/store/fs/niomem/FilePathNioMem.java:119`
`FilePathNioMem.isRegularFile()` — `org/h2/store/fs/niomem/FilePathNioMem.java:131`
`FilePathNioMem.lastModified()` — `org/h2/store/fs/niomem/FilePathNioMem.java:154`
`FilePathNioMem.moveTo()` — `org/h2/store/fs/niomem/FilePathNioMem.java:43`
`FilePathNioMem.newDirectoryStream()` — `org/h2/store/fs/niomem/FilePathNioMem.java:88`
`FilePathNioMem.open()` — `org/h2/store/fs/niomem/FilePathNioMem.java:168`
`FilePathNioMem.setReadOnly()` — `org/h2/store/fs/niomem/FilePathNioMem.java:103`
`FilePathNioMem.size()` — `org/h2/store/fs/niomem/FilePathNioMem.java:38`
`FilePathNioMem.toRealPath()` — `org/h2/store/fs/niomem/FilePathNioMem.java:149`
`FilePathNioMemLZF.getPath()` — `org/h2/store/fs/niomem/FilePathNioMemLZF.java:19`
`FilePathNioMemLZF.getScheme()` — `org/h2/store/fs/niomem/FilePathNioMemLZF.java:40`
`FileEncrypt.force()` — `org/h2/store/fs/encrypt/FileEncrypt.java:280`
`FileEncrypt.read()` — `org/h2/store/fs/encrypt/FileEncrypt.java:152`
`FileEncrypt.size()` — `org/h2/store/fs/encrypt/FileEncrypt.java:256`
`FileEncrypt.toString()` — `org/h2/store/fs/encrypt/FileEncrypt.java:290`
`FileEncrypt.tryLock()` — `org/h2/store/fs/encrypt/FileEncrypt.java:285`
`FileEncrypt.write()` — `org/h2/store/fs/encrypt/FileEncrypt.java:202`
`FilePathEncrypt.getPasswordBytes()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:106`
`FilePathEncrypt.getScheme()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:41`
`FilePathEncrypt.newInputStream()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:72`
`FilePathEncrypt.newOutputStream()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:67`
`FilePathEncrypt.open()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:33`
`FilePathEncrypt.register()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:28`
`FilePathEncrypt.size()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:57`
`FilePathEncrypt.unwrap()` — `org/h2/store/fs/encrypt/FilePathEncrypt.java:52`
`FilePathZip.canWrite()` — `org/h2/store/fs/zip/FilePathZip.java:124`
`FilePathZip.createDirectory()` — `org/h2/store/fs/zip/FilePathZip.java:34`
`FilePathZip.createFile()` — `org/h2/store/fs/zip/FilePathZip.java:39`
`FilePathZip.createTempFile()` — `org/h2/store/fs/zip/FilePathZip.java:241`
`FilePathZip.delete()` — `org/h2/store/fs/zip/FilePathZip.java:44`
`FilePathZip.exists()` — `org/h2/store/fs/zip/FilePathZip.java:49`
`FilePathZip.getParent()` — `org/h2/store/fs/zip/FilePathZip.java:69`
`FilePathZip.getPath()` — `org/h2/store/fs/zip/FilePathZip.java:27`
`FilePathZip.getScheme()` — `org/h2/store/fs/zip/FilePathZip.java:249`
`FilePathZip.isAbsolute()` — `org/h2/store/fs/zip/FilePathZip.java:75`
`FilePathZip.isDirectory()` — `org/h2/store/fs/zip/FilePathZip.java:86`
`FilePathZip.isRegularFile()` — `org/h2/store/fs/zip/FilePathZip.java:91`
`FilePathZip.lastModified()` — `org/h2/store/fs/zip/FilePathZip.java:64`
`FilePathZip.moveTo()` — `org/h2/store/fs/zip/FilePathZip.java:198`
`FilePathZip.newDirectoryStream()` — `org/h2/store/fs/zip/FilePathZip.java:146`
`FilePathZip.newOutputStream()` — `org/h2/store/fs/zip/FilePathZip.java:193`
`FilePathZip.open()` — `org/h2/store/fs/zip/FilePathZip.java:182`
`FilePathZip.setReadOnly()` — `org/h2/store/fs/zip/FilePathZip.java:129`
`FilePathZip.size()` — `org/h2/store/fs/zip/FilePathZip.java:134`
`FilePathZip.toRealPath()` — `org/h2/store/fs/zip/FilePathZip.java:214`
`FilePathZip.unwrap()` — `org/h2/store/fs/zip/FilePathZip.java:81`
`FilePathRec.createFile()` — `org/h2/store/fs/rec/FilePathRec.java:43`
`FilePathRec.createTempFile()` — `org/h2/store/fs/rec/FilePathRec.java:49`
`FilePathRec.delete()` — `org/h2/store/fs/rec/FilePathRec.java:55`
`FilePathRec.getScheme()` — `org/h2/store/fs/rec/FilePathRec.java:115`
`FilePathRec.isTrace()` — `org/h2/store/fs/rec/FilePathRec.java:77`
`FilePathRec.moveTo()` — `org/h2/store/fs/rec/FilePathRec.java:72`
`FilePathRec.newOutputStream()` — `org/h2/store/fs/rec/FilePathRec.java:66`
`FilePathRec.open()` — `org/h2/store/fs/rec/FilePathRec.java:61`
`FilePathRec.register()` — `org/h2/store/fs/rec/FilePathRec.java:29`
`FilePathRec.setRecorder()` — `org/h2/store/fs/rec/FilePathRec.java:38`
`FilePathRec.setTrace()` — `org/h2/store/fs/rec/FilePathRec.java:81`
`FilePathDisk.canWrite()` — `org/h2/store/fs/disk/FilePathDisk.java:259`
`FilePathDisk.createDirectory()` — `org/h2/store/fs/disk/FilePathDisk.java:369`
`FilePathDisk.createFile()` — `org/h2/store/fs/disk/FilePathDisk.java:194`
`FilePathDisk.createTempFile()` — `org/h2/store/fs/disk/FilePathDisk.java:479`
`FilePathDisk.delete()` — `org/h2/store/fs/disk/FilePathDisk.java:216`
`FilePathDisk.exists()` — `org/h2/store/fs/disk/FilePathDisk.java:211`
`FilePathDisk.expandUserHomeDirectory()` — `org/h2/store/fs/disk/FilePathDisk.java:129`
`FilePathDisk.getParent()` — `org/h2/store/fs/disk/FilePathDisk.java:339`
`FilePathDisk.getPath()` — `org/h2/store/fs/disk/FilePathDisk.java:58`
`FilePathDisk.getScheme()` — `org/h2/store/fs/disk/FilePathDisk.java:474`
`FilePathDisk.isAbsolute()` — `org/h2/store/fs/disk/FilePathDisk.java:355`
`FilePathDisk.isDirectory()` — `org/h2/store/fs/disk/FilePathDisk.java:345`
`FilePathDisk.isRegularFile()` — `org/h2/store/fs/disk/FilePathDisk.java:350`
`FilePathDisk.lastModified()` — `org/h2/store/fs/disk/FilePathDisk.java:360`
`FilePathDisk.moveTo()` — `org/h2/store/fs/disk/FilePathDisk.java:139`
`FilePathDisk.newDirectoryStream()` — `org/h2/store/fs/disk/FilePathDisk.java:248`
`FilePathDisk.newInputStream()` — `org/h2/store/fs/disk/FilePathDisk.java:416`
`FilePathDisk.newOutputStream()` — `org/h2/store/fs/disk/FilePathDisk.java:396`
`FilePathDisk.open()` — `org/h2/store/fs/disk/FilePathDisk.java:467`
`FilePathDisk.setReadOnly()` — `org/h2/store/fs/disk/FilePathDisk.java:269`
`FilePathDisk.size()` — `org/h2/store/fs/disk/FilePathDisk.java:66`
`FilePathDisk.toRealPath()` — `org/h2/store/fs/disk/FilePathDisk.java:304`
`FilePathSplit.delete()` — `org/h2/store/fs/split/FilePathSplit.java:54`
`FilePathSplit.getScheme()` — `org/h2/store/fs/split/FilePathSplit.java:238`
`FilePathSplit.lastModified()` — `org/h2/store/fs/split/FilePathSplit.java:66`
`FilePathSplit.moveTo()` — `org/h2/store/fs/split/FilePathSplit.java:183`
`FilePathSplit.newDirectoryStream()` — `org/h2/store/fs/split/FilePathSplit.java:95`
`FilePathSplit.newInputStream()` — `org/h2/store/fs/split/FilePathSplit.java:107`
`FilePathSplit.newOutputStream()` — `org/h2/store/fs/split/FilePathSplit.java:178`
`FilePathSplit.open()` — `org/h2/store/fs/split/FilePathSplit.java:122`
`FilePathSplit.setReadOnly()` — `org/h2/store/fs/split/FilePathSplit.java:40`
`FilePathSplit.size()` — `org/h2/store/fs/split/FilePathSplit.java:81`
`FilePathSplit.unwrap()` — `org/h2/store/fs/split/FilePathSplit.java:35`
`FilePathRetryOnInterrupt.getScheme()` — `org/h2/store/fs/retry/FilePathRetryOnInterrupt.java:30`
`FilePathRetryOnInterrupt.open()` — `org/h2/store/fs/retry/FilePathRetryOnInterrupt.java:25`
`FilePathNioMapped.getScheme()` — `org/h2/store/fs/niomapped/FilePathNioMapped.java:24`
`FilePathNioMapped.open()` — `org/h2/store/fs/niomapped/FilePathNioMapped.java:19`
`FilePathAsync.getScheme()` — `org/h2/store/fs/async/FilePathAsync.java:24`
`FilePathAsync.open()` — `org/h2/store/fs/async/FilePathAsync.java:19`
```
<!-- /generated -->

### 9.3.3 Store Header 详细格式

Store header 是 MVStore 文件的"超级块"。它位于文件最开头的两个 block 中。
其格式是一个简化的 ASCII 属性映射（`FileStore.readStoreHeader()`（`FileStore.java:1005` 声明，`AppendOnlyMultiFileStore.java:209` 实现））：

```text
<!-- 围栏 ch9:Store-8292a7ce -->
┌────────────────────────────────────────────────────────────────────────┐
│              Store Header 详细格式 (Block 0 和 Block 1)                │
├────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  Block 0:                                                              │
│  ┌──────────────────────────────────────────────────────┐              │
│  │ H:2,                                          ←      │              │
│  │ blockSize:4096,                               ←块大小│              │
│  │ format:3,                                      ← 格式版本│          │
│  │ created:1712345678,                            ← 创建时间│          │
│  │ formatRead:3,                                  ← 读格式版本│        │
│  │ chunk:5,                                       ← 最后chunk│         │
│  │ block:12,                                      ← 最后block│         │
│  │ version:42,                                    ← 最后版本│          │
│  │ clean:1,                                       ← 正常关闭│          │
│  │ fletcher:0xABCD1234                           ←校验和│              │
│  └──────────────────────────────────────────────────────┘              │
│                                                                        │
│  Block 1 (冗余副本):                                                   │
│  ┌──────────────────────────────────────────────────────┐              │
│  │ 内容与 Block 0 完全相同 (在 Block 0 写入后才写入 Block 1)│          │
│  └──────────────────────────────────────────────────────┘              │
│                                                                        │
│  字段说明:                                                             │
│  ┌───────────────────────────────────────────────────────────┐         │
│  │ H:2        → Header 版本标记 (始终为 "H:2")               │         │
│  │ blockSize  → 块大小 (固定 4096 字节)                      │         │
│  │ format     → 文件格式版本 (当前为 3)                      │         │
│  │ created    → 数据库创建时间戳 (UNIX 毫秒)                 │         │
│  │ formatRead → 可读取的最低格式版本                         │         │
│  │ chunk      → 最后一个有效 chunk 的 ID                     │         │
│  │ block      → 最后一个有效 chunk 的起始 block 号           │         │
│  │ version    → 最后一个有效 chunk 的版本号                  │         │
│  │ clean      → 是否正常关闭 (1=正常, 0=未正常关闭)          │         │
│  │ fletcher   → 整个 header 的 Fletcher32 校验和             │         │
│  └───────────────────────────────────────────────────────────┘         │
│                                                                        │
│  写入策略 (FileStore.java:writeStoreHeader()):                         │
│  1. 将 header 字符串编码为 UTF-8 字节                                  │
│  2. 写入 Block 0 (fileChannel.write(0, buffer))                        │
│  3. 强制刷盘 (fileChannel.force())                                     │
│  4. 写入 Block 1 (fileChannel.write(1, buffer))                        │
│  5. 再次刷盘 (fileChannel.force())                                     │
│                                                                        │
│  崩溃安全:                                                             │
│  - 如果在写入 Block 0 后崩溃: Block 1 仍完整                           │
│  - 如果在写入 Block 1 后崩溃: 至少一份完整                             │
│  - 如果两份都完整: 取 clean==1 或 version 更高的那个                   │
│                                                                        │
└────────────────────────────────────────────────────────────────────────┘
```
`clean` 字段是一个重要的恢复提示。当 MVStore 正常关闭时（`close()` 成功完成），`clean` 被设置为 1。如果进程崩溃，`clean` 保持为 0，表示恢复时需要额外的校验步骤。但即使 `clean == 1`，
MVStore 仍然会执行完整的校验流程。`clean` 字段只是一个提示，不是可靠性的唯一保证。

<!-- generated:failure -->

本章源码切片来自 `org.h2.store.fs`、`org.h2.store.fs.mem`、`org.h2.store.fs.niomem`、`org.h2.store.fs.encrypt`、
`org.h2.store.fs.zip`、`org.h2.store.fs.rec`、`org.h2.store.fs.disk`、`org.h2.store.fs.split`、`org.h2.store.fs.retry`、
`org.h2.store.fs.niomapped`、`org.h2.store.fs.async` 11 个包共 245 条失败入口（`throw` 85 条、声明 `throws` 160 条）。可恢复的错误返回见机制事实表。

`org.h2.store.fs`（2 条）、`org.h2.store.fs.mem`（2 条）、`org.h2.store.fs.niomem`（2 条）、`org.h2.store.fs.encrypt`（2 条）、
`org.h2.store.fs.zip`（2 条）、`org.h2.store.fs.rec`（2 条）、`org.h2.store.fs.disk`（2 条）、`org.h2.store.fs.split`（2 条）、
`org.h2.store.fs.retry`（2 条）、`org.h2.store.fs.niomapped`（1 条）、`org.h2.store.fs.async`（1 条）；其余 225 条不在表内。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/FakeFileChannel.java:29` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/mem/FileMem.java:40` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/niomem/FileNioMem.java:40` |
| `DataUtils` | `throw` | newMVStoreException | `org/h2/store/fs/encrypt/FileEncrypt.java:90` |
| `DbException` | `throw` | getUnsupportedException | `org/h2/store/fs/zip/FilePathZip.java:40` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/rec/FilePathRec.java:49` |
| `DbException` | `throw` | FILE_RENAME_FAILED_2 | `org/h2/store/fs/disk/FilePathDisk.java:143` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/split/FilePathSplit.java:107` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/retry/FilePathRetryOnInterrupt.java:25` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/niomapped/FileNioMapped.java:36` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/async/FileAsync.java:26` |
| `IOException` | `throw` | — | `org/h2/store/fs/FakeFileChannel.java:30` |
| `NonWritableChannelException` | `throw` | — | `org/h2/store/fs/mem/FileMem.java:43` |
| `NonWritableChannelException` | `throw` | — | `org/h2/store/fs/niomem/FileNioMem.java:43` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/encrypt/FileEncrypt.java:95` |
| `DbException` | `throw` | getUnsupportedException | `org/h2/store/fs/zip/FilePathZip.java:45` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/rec/FilePathRec.java:61` |
| `DbException` | `throw` | FILE_RENAME_FAILED_2 | `org/h2/store/fs/disk/FilePathDisk.java:152` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/split/FilePathSplit.java:122` |
| `IOException` | 声明 `throws` | — | `org/h2/store/fs/retry/FileRetryOnInterrupt.java:28` |
<!-- /generated -->

### 9.3.4 Chunk 生命周期

**图 9-17: 追踪 Chunk 从写出到空间可复用**

```text
<!-- 围栏 ch9:9-17 -->
<!-- 示意：Chunk 从写入到空间可复用的三个阶段，阶段为归纳 -->
Chunk 从写出来到空间被复用

  store() 新写一个 Chunk
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 写入：装进 buffer，序列化页与 toc，算出 footer 的校验和                     │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                      │ header 指向它，版本开始引用
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 存活：maxLenLive 与 pinCount 说明它还有活页，回收看它                       │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                      │ 没有版本再引用：记下 unused 时间
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 可回收：collectPriority 归零，occupancy 里标出的块交回空闲表                │
└─────────────────────────────────────────────────────────────────────────────┘
```

Chunk 从创建到回收经历多个阶段，如图 9-17 所示。每个 Chunk 的 `collectPriority` 和 `pageCountLive` 字段共同决定其当前所处的生命周期阶段。

<!-- generated:invariants -->

本章源码切片来自 `org.h2.store.fs`、`org.h2.store.fs.encrypt` 2 个包共 3 条不变量（`assert` 1 条、注释 2 条）。
注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`org/h2/store/fs/FileUtils.java:78` 是命中的一例）：第9章下表只列检测到的条目，
并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `Create a directory (all required parent directories must already exist). This method is similar to Java 7…` | `org/h2/store/fs/FileUtils.java:78` |
| `assert` | `size == 0` | `org/h2/store/fs/encrypt/FileEncrypt.java:109` |
| 注释 | `Convert a char array to a byte array, in UTF-16 format. The char array is not cleared after use (this must be done by…` | `org/h2/store/fs/encrypt/FilePathEncrypt.java:101` |
<!-- /generated -->

### 9.3.5 Chunk 分配策略
**图 9-18: 拆解空间从哪来：追加与复用废弃 Chunk**



```text
<!-- 围栏 ch9:9-18 -->
<!-- 示意：新分配的 Chunk 从文件尾追加，回收的 Chunk 进入 free 链复用 -->
<!-- 示意：新分配的 Chunk 从文件尾追加，回收的 Chunk 进入 free 链复用 -->
┌──────────────────────────────────────────────────────────────────┐
│              Chunk 空间分配与回收策略                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  初始分配: 追加到文件末尾                                        │
│                                                                  │
│  文件: [Block 0][Block 1][Chunk 1][Chunk 2]...[Chunk N]          │
│                            ↑ 新增 chunk 追加到末尾  ↑            │
│                                                                  │
│  空间回收后: 重用已回收区域                                      │
│                                                                  │
│  文件: [Block 0][Block 1][Chunk 1][FREE][Chunk 3]...[Chunk N]    │
│                                       ↑ 新 Chunk 写入回收区域    │
│                                                                  │
│  适合存放的 free 区域条件:                                       │
│  free 区域连续的 block 数 >= 新 chunk 需要的 block 数            │
│                                                                  │
│  freeChunkSpace 列表维护:                                             │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │ collectPriority <= 0 ?                                   │    │
│  │   ├── 是: 立即回收, 加入 free list                       │    │
│  │   └── 否: 加入回收候选池                                 │    │
│  │                                                          │    │
│  │ dropUnusedChunks() 在每次 store() 时调用                 │    │
│  │ 遍历 chunks 列表, 检查 pageCountLive == 0                │    │
│  │ 将废弃 chunk 的 block 区域加入 freeSpace 列表            │    │
│  │ 在 serializeToBuffer() 时优先使用 free 区域              │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                                                  │
│  紧缩 (Compact):                                                 │
│  当存活数据比例低时 (填充率 < autoCompactFillRate)               │
│  触发紧缩操作:                                                   │
│  1. 读取低填充率 chunk 中的存活页面                              │
│  2. 将这些页面写入新 chunk                                       │
│  3. 标记旧 chunk 为 DEAD                                         │
│  4. 旧 chunk 空间被回收                                          │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

MVStore 的文件是追加写入的，但文件大小是有限的。当文件增长到一定大小时，MVStore 开始回收废弃 chunk 的空间。`SingleFileStore` 负责管理文件空间，如图 9-18 所示。

## 9.4 Undo Log 与崩溃安全

MVStore 不使用传统数据库意义上的独立 WAL 文件。它采用了一种"隐式日志"策略：**B-Tree 的版本化根指针 + 原子性 Chunk 写入** 的组合提供了崩溃安全保证。（如图 9-19 所示）

### 9.4.1 工作原理

**图 9-19: 说明 undo log 与 Chunk 原子写入各管哪一段**

```text
<!-- 围栏 ch9:9-19 -->
<!-- 示意：事务层 undo log 与 MVStore 层 Chunk 原子写入各管一段，分工为归纳 -->
崩溃安全靠两层的组合，各自管一段

┌─────────────────────────────────────────────────────────────────────────────┐
│ 事务层（TransactionStore）                                                  │
│   写之前先把 (mapId, key, oldValue) 记进 undo log                           │
│   提交之后这些记录仍留着，供回滚与恢复用                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│ MVStore 层                                                                  │
│   store() 时把当前版本的脏页序列化成一个新 Chunk，整体写入                  │
│   写完之后才更新 store header 指向它                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│ 两者之间没有单独的日志文件：Chunk 自己就是那次写的全部记录                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

MVStore 的崩溃安全机制体现在以下方面：

1. **事务层（TransactionStore）的 undo log**：每次写入前，先创建 undo log 条目（`TxDecisionMaker.logAndDecideToPut()` 第 162-166 行），记录 `(mapId, key, oldValue)`。数据必须先记录到 undo log，然后才能修改 map——用于事务回滚。

2. **MVStore 层的原子提交**：调用 `store()`（内部为 `storeNow()`）时，当前版本的所有脏页面被序列化到一个新的 Chunk 中，然后 atomically 更新 store header。

```text
<!-- 围栏 ch9:MVStore-0c4600c6 -->
┌──────────────────────────────────────────────────┐
│  写入路径 (事务层 + MVStore 层)                  │
├──────────────────────────────────────────────────┤
│                                                  │
│  1. tx.log(mapId, key, oldValue)                 │
│     └─ 写入 Undo Log (记录旧值用于回滚)          │
│                                                  │
│  2. map.operate(key, newValue, decisionMaker)    │
│     └─ 修改 B-Tree (内存中)                      │
│        └─ CAS 更新 RootReference                 │
│                                                  │
│  3. store()  (自动或显式)                        │
│     └─ collectChangedMapRoots(version)           │
│     └─ serializeToBuffer(buffer, changed, chunk) │
│     └─ write(storeBuffer) → 刷盘                 │
│     └─ writeStoreHeader() → 更新根指针           │
│                                                  │
│  4. TransactionStore.commit(t)                   │
│     └─ flipCommittingTransactionsBit(txId, true) │
│     └─ 遍历 undo log, 应用 CommitDecisionMaker   │
│     └─ undoLog.clear()                           │
│     └─ flipCommittingTransactionsBit(txId, false)│
│                                                  │
└──────────────────────────────────────────────────┘
```
undo log 不是独立的日志文件，而是 MVStore 自己的普通 map。它们按事务号挂在 `undoLogs[]` 里（`TransactionStore.java:78`）。
名字形如 `undoLog.5`：`undoLog` 之后那一个字符就是状态位。`.` 表示进行中，`-` 表示已提交（`TransactionStore.java:130-132`）。每条记录由 `TransactionStore.addUndoLogRecord(` 追加。
记录是 `Record(mapId, key, oldValue)`，键由事务号与序号拼成。builder 不设 volatile。只设单写者（`TransactionStore.java:181`）。这些记录因此跟数据页一样随 Chunk 落盘。

### 9.4.2 为什么不需要 WAL
**图 9-20: 追踪三个问题各自对上源码的机制**

```text
<!-- 围栏 ch9:9-20 -->
<!-- 示意：不需要单独 WAL 的三个问题与各自对上的机制，对应关系为归纳 -->
为什么不需要单独的 WAL：三个问题各自对上源码里的机制

  问：写到一半崩了，怎么知道这次写算不算数？
  答：写入单位是 Chunk，footer 的校验和说它完整还是不完整

  问：数据写完了，别人怎么知道新版本已经生效？
  答：store header 里的 chunk 与 block 是唯一入口，header 换过才算生效

  问：回滚和恢复各靠什么？
  答：undo log 管事务回滚；崩溃恢复从最后一个完整的 Chunk 重建 B-Tree

  合起来：随机小写变成追加的大写，而"提交"只是指针换了一格
```

MVStore 不需要传统 WAL，三条原因逐条对得上源码。（如图 9-20 所示）

| 原因 | 机制 |
| --- | --- |
| 持久化单位是 Chunk 而不是单个页面 | 一个 Chunk 要么完整写入，要么完全不写入（由 footer 中的 fletcher 校验和判断） |
| 根指针原子更新 | store header 记录最新 Chunk 的位置，Chunk 完全写入后才更新 header |
| undo log 只用于事务回滚 | 崩溃时找到最后一个完整写入的 Chunk，从那里重建 B-Tree 即可 |

这种设计借鉴了 log-structured 存储的思想：**将随机小写入转换为顺序大写入**，同时天然支持 MVCC（多版本并发控制）。

### 9.4.3 传统 WAL 与 MVStore 隐式日志对比

传统数据库使用单独的 WAL 文件记录每次修改，而 MVStore 将数据和日志合并为同一个 Chunk 结构。以下是对比：

```text
<!-- 围栏 ch9:WAL-eeb4183d -->
┌──────────────────────────────────────────────────────────────────┐
│        传统 WAL 模式                 MVStore 隐式日志模式        │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  传统关系型数据库:                     MVStore:                  │
│                                                                  │
│  写入顺序:                            写入顺序:                  │
│  1. 写入 WAL (追加)                   1. 修改内存 B-Tree         │
│  2. 修改数据页 (随机)                  2. 积累脏页面             │
│  3. 定期 Checkpoint                   3. 一次性序列化为 Chunk    │
│                                      4. 写入文件 (顺序追加)      │
│                                      5. 更新 Store Header        │
│                                                                  │
│  文件结构:                             文件结构:                 │
│  ┌──────────────────┐                 ┌──────────────────┐       │
│  │ WAL 文件         │                 │ MVStore 文件     │       │
│  │ [Record 1]       │                 │ [Header 0]       │       │
│  │ [Record 2]       │                 │ [Header 1]       │       │
│  │ [Record 3]       │                 │ [Chunk 1]        │       │
│  │ ...              │                 │  ├─ Header       │       │
│  └──────────────────┘                 │  ├─ Pages (数据) │       │
│  ┌──────────────────┐                 │  ├─ ToC (索引)   │       │
│  │ 数据文件         │                 │  └─ Footer       │       │
│  │ [Page 1]         │                 │ [Chunk 2]        │       │
│  │ [Page 2]         │                 │ ...              │       │
│  │ [Page 3]         │                 └──────────────────┘       │
│  │ ...              │                                            │
│  └──────────────────┘                                            │
│                                                                  │
│  优点:                               优点:                       │
│  ▶ 成熟, 广泛验证                      ▶ 无 WAL放大(不需要写两遍)│
│  ▶ 细粒度恢复                          ▶ 顺序写入, 高吞吐        │
│  ▶ 支持任意粒度的事务                    ▶ 天然支持 MVCC         │
│                                       ▶ 崩溃恢复速度快           │
│  缺点:                               缺点:                       │
│  ▶ 写放大 (WAL + 数据页写两遍)          ▶ 写放大 (旧版本保留)    │
│  ▶ 随机写入数据页的性能问题               ▶ 需要定期紧缩         │
│  ▶ 崩溃恢复可能需要 replay 大量日志       ▶ 单文件, 紧缩时压力大 │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 9.4.4 原子提交与 Crash Safety
**图 9-21: 展示原子提交靠写的先后顺序**

```text
<!-- 围栏 ch9:9-21 -->
<!-- 示意：原子提交的三步写序，以及崩在每一步之间时读到什么 -->
原子提交靠写的先后顺序，不靠锁

  ① 脏页序列化进 buffer，写进文件
        │
  ② 写 footer，带校验和：这一段字节到此为止是完整的
        │
  ③ 更新 store header 里的 chunk 与 block，指向上面的 Chunk
        │
  崩在 ① 或 ② 之前：header 仍指向旧 Chunk，这次的字节当没写过
  崩在 ② 之后 ③ 之前：新 Chunk 完整但没有 header 指它，重建时按旧版本读
  崩在 ③ 之后：新版本生效，旧 Chunk 之后回收
```

MVStore 的原子提交依赖于精心设计的写入顺序和校验机制。其核心思想是：**先写数据（Chunk），再写元数据（Store Header）。确保数据写入完成后才暴露新版本**，如图 9-21 所示：

```text
<!-- 围栏 ch9:MVStore-a3319342 -->
┌───────────────────────────────────────────────────────────────────────────┐
│              MVStore 原子提交流程 （Crash-Safe）                          │
├───────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  时间线:                                                                  │
│                                                                           │
│  步骤 1: 准备阶段                                                         │
│  ┌───────────────────────────────────────────────────────┐                │
│  │ storeLock.lock()                                      │                │
│  │ storeOperationInProgress.CAS(false, true)             │                │
│  │ version = ++currentVersion                            │                │
│  │ dropUnusedChunks()                                    │                │
│  └───────────────────────────────────────────────────────┘                │
│         │                                                                 │
│         ▼                                                                 │
│  步骤 2: 序列化脏页面到 ByteBuffer                                        │
│  ┌───────────────────────────────────────────────────────┐                │
│  │ ByteBuffer buf = allocate(chunkBlockCount *BLOCK_SIZE)│                │
│  │ serializeToBuffer(buf, changedRoots, chunk)           │                │
│  │   ├─ 写入 Chunk Header (预留)                         │                │
│  │   ├─ 递归写入所有脏 Page                              │                │
│  │   ├─ 写入 layout map root                             │                │
│  │   ├─ 写入 Table of Content (ToC)                      │                │
│  │   └─ 写入 Chunk Footer (fletcher 校验和)              │                │
│  └───────────────────────────────────────────────────────┘                │
│         │                                                                 │
│         ▼                                                                 │
│  步骤 3: 写入文件 (FileChannel)                                           │
│  ┌──────────────────────────────────────────────────────┐                 │
│  │ fileChannel.write(buf, block * BLOCK_SIZE)           │                 │
│  │ if (syncWrite) fileChannel.force(true)               │                 │
│  └──────────────────────────────────────────────────────┘                 │
│         │                                                                 │
│         ▼                                                                 │
│  步骤 4: 更新 Store Header (原子提交点)                                   │
│  ┌───────────────────────────────────────────────────────┐                │
│  │ writeStoreHeader(chunk.id, chunk.block, version)      │                │
│  │   ├─ 写入 Block 0                                     │                │
│  │   ├─ fileChannel.force(true)                          │                │
│  │   ├─ 写入 Block 1 (冗余)                              │                │
│  │   └─ fileChannel.force(true)                          │                │
│  │                                                               │
│  │  ← 此处是原子提交点！                                         │        │
│  │  ← 一旦 Store Header 写入完成, 新版本对所有读取可见           │        │
│  └───────────────────────────────────────────────────────┘                │
│         │                                                                 │
│         ▼                                                                 │
│  步骤 5: 清理阶段                                                         │
│  ┌───────────────────────────────────────────────────────┐                │
│  │ releaseSavedPages() (释放已持久化的页面引用)          │                │
│  │ storeOperationInProgress.set(false)                   │                │
│  │ storeLock.unlock()                                    │                │
│  └───────────────────────────────────────────────────────┘                │
│                                                                           │
│  崩溃场景分析:                                                            │
│  ┌──────────────────────────────────────────────────────────┐             │
│  │ 崩溃发生在        │ 影响         │ 恢复行为                   │    │
│  ├──────────────────────────────────────────────────────────┤             │
│  │ 步骤 2 (序列化中)  │ 无          │ buffer 未写入文件, 无影响   │    │
│  │ 步骤 3 (写入 chunk)│ chunk 不完整 │ footer 校验和失败, 跳过     │    │
│  │ 步骤 4 (写 header) │ block 0 损坏 │ 读取 block 1 的旧 header   │    │
│  │ 步骤 4 (force 后)  │ 无          │ header 已更新, 恢复到该版本 │    │
│  │ 步骤 5 (清理中)     │ 无          │ 已提交, 版本可用            │    │
│  └──────────────────────────────────────────────────────────┘             │
│                                                                           │
└───────────────────────────────────────────────────────────────────────────┘
```
### 9.4.5 Undo Log 的 Crash Recovery 作用
**图 9-22: 追踪 undo log 判定事务去留**

```text
<!-- 围栏 ch9:9-22 -->
<!-- 示意：重启后用 undo log 判定每个事务算不算数的分支 -->
重启后 undo log 里的记录怎么处理

  找到最后一个完整的 Chunk（header 指向、footer 校验通过）
        │
        ▼
  读事务表与各张 undo log
        │
        ├── 有提交标记 ──▶ 这次事务算数，值以提交的那版为准
        │
        ├── 无提交标记 ──▶ 未提交：回滚掉它写过的 (mapId, key, oldValue)
        │
        └── 记录只写了一半 ──▶ 丢掉这条，事务表里没有它就是没提交
  因此恢复不需要重放每一步，只要确定每个事务最后算不算数
```

虽然 undo log 主要用于事务回滚，但它在崩溃恢复中也扮演着重要角色。当系统崩溃后重启，MVStore 可以恢复到最后一个完整的 Chunk。此时，事务表中的 undo log 可能包含已提交但未清理或未提交但部分写入的记录，如图 9-22 所示：

```text
<!-- 围栏 ch9:Undo-fdb46bc8 -->
┌──────────────────────────────────────────────────────────────────┐
│              Undo Log 在 Crash Recovery 中的角色                 │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  场景 1: 事务已提交, undo log 标记为 COMMITTED                   │
│                                                                  │
│  UndoLog: [记录1][记录2]...[记录N]                               │
│          ↑ 所有操作已应用 CommitDecisionMaker                    │
│          ↑ undo log 已标记为清理状态                             │
│                                                                  │
│  结果: 不需要额外操作, 下次清理时删除 undo log                   │
│                                                                  │
│                                                                  │
│  场景 2: 事务未提交, undo log 标记为 OPEN                        │
│                                                                  │
│  UndoLog: [记录1][记录2]...[记录K]                               │
│          ↑ 部分写入, 事务未完成                                  │
│          ↑ 可能在崩溃时事务正在执行中                            │
│                                                                  │
│  结果: 回滚这些 undo log 条目                                    │
│        将每个键的值恢复为 undo log 中的旧值                      │
│                                                                  │
│                                                                  │
│  场景 3: committingTransactions bit 已设置                       │
│                                                                  │
│  committingTransactions: [bit 3 = true]                          │
│  (事务 3 正在提交过程中崩溃)                                     │
│                                                                  │
│  结果: 检查事务 3 的 undo log                                    │
│        如果所有操作都已成功提交 → 清理 undo log                  │
│        如果部分操作未提交 → 回滚                                 │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
提交的痕迹写在最后一条记录上。`markUndoLogAsCommitted(` 追加一条记录（`TransactionStore.java:302`）。它的键取满 `LOG_ID_MASK`，`mapId` 位置放负数。负多少就是提交顺序。
恢复时 `init(` 先看名字里的状态位（`TransactionStore.java:221`）。名字里没有标记时，`logId` 超过 `LOG_ID_MASK` 也算已提交（`TransactionStore.java:249`）。
提交顺序再从最后一条记录的 `mapId` 取负数（`TransactionStore.java:255`）。两条都认是有原因的。旧版本用名字记提交状态，新版本改用记录。

<!-- generated:deps -->

下表把第9章所在包的项目内包依赖与标准库/第三方导入分开列出：项目内依赖参与反向依赖与改动传播判断。外部导入只说明运行依赖；括号内数字为 import 出现次数。

| 包 | 项目内依赖（前 4） | 外部依赖（前 4，标准库/第三方） |
| --- | --- | --- |
| `org.h2.store.fs` | `org.h2` | — |
| `org.h2.store.fs.mem` | `org.h2`, `org.h2.store` | — |
| `org.h2.store.fs.niomem` | `org.h2`, `org.h2.store` | — |
| `org.h2.store.fs.encrypt` | `org.h2`, `org.h2.store` | — |
| `org.h2.store.fs.zip` | `org.h2.store`, `org.h2`, `org.h2.store.fs` | — |
| `org.h2.store.fs.rec` | `org.h2.store` | — |
| `org.h2.store.fs.disk` | `org.h2`, `org.h2.store` | — |
| `org.h2.store.fs.split` | `org.h2`, `org.h2.store` | — |
| `org.h2.store.fs.retry` | `org.h2.store` | — |
| `org.h2.store.fs.niomapped` | `org.h2.store`, `org.h2` | — |
| `org.h2.store.fs.async` | `org.h2.store` | — |
<!-- /generated -->

## 9.5 检查点 (Checkpoint)

MVStore 的检查点机制比传统数据库简单得多。它将内存中的脏页面写入一个新 Chunk。（如图 9-23 所示）

### 9.5.1 触发条件

**图 9-23: 列出自动保存的三个置位点与触发判据**

```text
<!-- 围栏 ch9:9-23 -->
<!-- 示意：自动保存的触发判据与三个置位点：needStore/requireStore 与它们的调用者 -->
┌──────────────────────────────────────────────────────────────────────────┐
│ 自动保存的触发：一条判据，三个置位点                                     │
├──────────────────────────────────────────────────────────────────────────┤
│ 判据（MVStore.java 第 1419-1425 行）                                     │
│   needStore()    autoCommitMemory > 0 且                                 │
│                 fileStore.shouldSaveNow(unsavedMemory, autoCommitMemory) │
│   requireStore() 3 * unsavedMemory > 4 * autoCommitMemory（约 133%）     │
├──────────────────────────────────────────────────────────────────────────┤
│ 一、写页面时累计 registerUnsavedMemory(memory)                           │
│       unsavedMemory += memory                                            │
│       └─ needStore() 为真 → saveNeeded = true                            │
│ 二、写下一个页面前 beforeWrite(map)                                      │
│       ├─ requireStore() 为真 → commit()，写者在此背压等待                │
│       └─ 否则               → tryCommit()，尽快落盘                      │
│ 三、后台线程 sleep(autoCommitDelay) 醒来                                 │
│       └─ hasUnsavedChanges() → store(syncWrite = false)                  │
└──────────────────────────────────────────────────────────────────────────┘

```

`MVStore.java` 相关方法位于当前源码的 1450-1456 行：

```java
// MVStore.java:1450-1456
    private boolean requireStore() {
        return 3 * unsavedMemory > 4 * autoCommitMemory;
    }

    private boolean needStore() {
        return autoCommitMemory > 0 && fileStore.shouldSaveNow(unsavedMemory, autoCommitMemory);
    }
```

当预估的未保存内存超过 autoCommitMemory 的约 133% 时，触发自动保存。此外，`saveNeeded` 标志也会在某些操作（如 map 写入回调）中被设置。

自动保存的两条阈值管的事不一样。平时由 `MVStore.needStore(` 把内存估算交给文件层（`MVStore.java:1454`）。触发后走 `MVStore.tryCommit(`，拿不到 store 锁就跳过这一轮。未保存内存涨到 `autoCommitMemory` 的 4/3 时，
判据换成另一条。`MVStore.requireStore(` 就在这时为真（`MVStore.java:1450`）。这时改写线程被挡在 `commit(` 上，等一次同步写入。那是背压，不是常规触发。

```text
<!-- 围栏 ch9:Background-4c9e6606 -->
┌──────────────────────────────────────────────┐
│  后台自动提交流程                            │
├──────────────────────────────────────────────┤
│                                              │
│  Background Writer Thread                    │
│       │                                      │
│       ▼                                      │
│  sleep(autoCommitDelay ms)                   │
│       │                                      │
│       ▼                                      │
│  check hasUnsavedChanges()                   │
│       │                                      │
│       ▼                                      │
│  storeLock.lock()                            │
│       │                                      │
│       ▼                                      │
│  store(syncWrite=false)                      │
│       │                                      │
│       ├─ dropUnusedChunks()                  │
│       │    └─ 回收已废弃的 chunk             │
│       │                                      │
│       ├─ collectChangedMapRoots(version)     │
│       │    └─ 遍历所有 MVMap                 │
│       │    └─ setWriteVersion(version)       │
│       │    └─ 收集有变化的 root page         │
│       │                                      │
│       ├─ serializeToBuffer()                 │
│       │    └─ 递归写入所有脏页面             │
│       │    └─ 写入 layout map root           │
│       │    └─ 写入 ToC 和 footer             │
│       │                                      │
│       ├─ storeBuffer() / write()             │
│       │    └─ 实际 I/O 写入                  │
│       │                                      │
│       └─ releaseSavedPages()                 │
│            └─ 释放旧版本引用                 │
│                                              │
│       ▼                                      │
│  storeLock.unlock()                          │
│                                              │
└──────────────────────────────────────────────┘
```
### 9.5.2 store() 方法的详细流程
**图 9-24: 梳理 store() 的前置条件与 version 自增次序**

```text
<!-- 围栏 ch9:9-24 -->
<!-- 示意：store() 的前置条件、版本号自增、dropUnusedChunks 与 storeNow/storeIt 的调用次序 -->
┌──────────────────────────────────────────────────────────────────────┐
│ store(syncWrite)：检查点的核心（MVStore.java 第 935-958 行）         │
├──────────────────────────────────────────────────────────────────────┤
│ 0. 前提：调用者已持有 storeLock                                      │
│      isOpenOrStopping() 且 hasUnsavedChanges() 且                    │
│      storeOperationInProgress.compareAndSet(false, true)             │
│      不满足 → 直接返回，不写                                         │
├──────────────────────────────────────────────────────────────────────┤
│ 1. version = ++currentVersion        每次 store 一个新版本号         │
│ 2. fileStore 为空 → setWriteVersion(version)，只推进内存版本         │
│    否则           → dropUnusedChunks()，回收已废弃的 chunk           │
├──────────────────────────────────────────────────────────────────────┤
│ 3. storeNow(syncWrite, version)                                      │
│      ├─ storeIt(collectChangedMapRoots(version), version, syncWrite) │
│      ├─ saveNeeded = false                                           │
│      └─ unsavedMemory -= 本次写出的字节数                            │
│ 4. finally: storeOperationInProgress.set(false)                      │
└──────────────────────────────────────────────────────────────────────┘

```

`MVStore.store()`（第 936-958 行）是检查点的核心。如图 9-24 所示：

```java
private long store(boolean syncWrite) {
    assert isLockedByCurrentThread();
    if (isOpenOrStopping() && hasUnsavedChanges()
            && storeOperationInProgress.compareAndSet(false, true)) {
        try {
            long result = ++currentVersion;      // 递增版本号
            if (fileStore == null) {
                setWriteVersion(result);          // 纯内存模式
            } else {
                if (fileStore.isReadOnly()) {
                    throw DataUtils.newMVStoreException(...);
                }
                fileStore.dropUnusedChunks();     // 回收废弃 chunk
                storeNow(syncWrite, result);      // 实际持久化
            }
            return result;
        } finally {
            storeOperationInProgress.set(false);
        }
    }
    return INITIAL_VERSION;
}
```

关键点：

| 关键点 | 实现 |
| --- | --- |
| 版本号递增 | 每次 store 操作都对应一个新的全局版本号，用于 MVCC 的版本管理 |
| `dropUnusedChunks()` | 写入新数据前先回收不再使用的旧 chunk 空间 |
| CAS 防重入 | `storeOperationInProgress` 确保不会同时执行两个 store 操作 |

`collectChangedMapRoots()`（第 996-1022 行）遍历所有 MVMap。找出自上次 store 后有变化的 root page，将它们收集到一个列表中。然后一起序列化到新 chunk 中。

### 9.5.3 后台写入线程

```text
<!-- 围栏 ch9:Chunk-1a16a00a -->
后台写线程只在自己拿到 store lock 时落 Chunk，默认不刷盘

  setAutoCommitDelay(delay)：delay > 0 才起线程，<= 0 时线程退场
        │
        ▼
  writeInBackground()：每 delay 醒一次
        │
        ├─ 没有未保存的更改 ──▶ 回去等下一轮
        ├─ 拿不到 storeLock ──▶ 本轮跳过，不排队
        ├─ store(false)：syncWrite = false，写进页缓存就算完成
        └─ 顺带做一次可选的紧缩

  只在两处真刷盘：显式 sync()，以及 close() 的最后一次提交
```

`FileStore.setAutoCommitDelay(` 启动线程（`FileStore.java:467`）。醒来周期取延迟的三分之一，最少 10 毫秒。它自己不做判断，
只是定时把活交给文件层。每醒一次就调一遍 `writeInBackground(`（`FileStore.java:2360`）。后者只在距上次写完超过 `autoCommitDelay` 时才提交。写完跑一遍 `doHousekeeping(` 收尾（`FileStore.java:1937`）。

后台写入使用 `non-sync` 写入（`syncWrite=false`）。这意味着它不会强制刷盘（不调用 `FileChannel.force()`），从而获得更好的性能。显式的 `sync()` 调用或关闭时的最后提交使用同步写入。

### 9.5.4 检查点触发条件详解

检查点的触发不仅仅是基于 `unsavedMemory`。多个条件共同决定何时触发检查点：

```text
<!-- 围栏 ch9:requireStore-79055ed2 -->
┌──────────────────────────────────────────────────────────────────┐
│              检查点触发条件与决策逻辑                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  触发类型 1: 内存阈值触发 (自动)                                 │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ requireStore() = 3 * unsavedMemory > 4 * autoCommitMemory   │        │
│  │                                                      │        │
│  │ 参数默认值: autoCommitMemory = 1 MB                  │        │
│  │ 触发阈值: unsavedMemory > ~1.33 MB                   │        │
│  │ 调整方式: 在 MVStore.open() 时传入                   │        │
│  │           例: ";autoCommitBufferSize=2" → 2 MB       │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  触发类型 2: 定时触发 (周期检查)                                 │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ backgroundWriterThread 每 autoCommitDelay ms 检查一次│        │
│  │                                                      │        │
│  │ 参数默认值: autoCommitDelay = 1000 ms (1 秒)         │        │
│  │ hasUnsavedChanges() 返回 true → 执行 store()         │        │
│  │ hasUnsavedChanges() 返回 false → 继续 sleep          │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  触发类型 3: 显式触发                                            │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ store() 或 storeNow() — 持久化写入                   │        │
│  │ sync()              — 强制同步刷盘                   │        │
│  │ close()             — 关闭时最后一次持久化           │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  检查点条件决策树:                                               │
│                                                                  │
│  store() 方法入口                                                │
│       │                                                          │
│       ▼                                                          │
│  isOpenOrStopping() && hasUnsavedChanges()?                      │
│       │                                                          │
│       ├── 否 → return INITIAL_VERSION (跳过)                     │
│       │                                                          │
│       └── 是 → storeOperationInProgress.CAS(false, true)?        │
│                  │                                               │
│                  ├── 否 → return INITIAL_VERSION (重入保护)      │
│                  │                                               │
│                  └── 是 → 执行 store                             │
│                            │                                     │
│                            ├── fileStore.dropUnusedChunks()      │
│                            ├── storeNow(syncWrite, version)      │
│                            └──storeOperationInProgress.set(false)│
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 9.5.5 检查点前后状态对比
检查点把内存里的改动一次写成磁盘上的一版。以下三张图交代这次写入的三件事：如图 9-25 所示，「检查点前后 MVStore 的状态对比」；如图 9-26 所示，「collectChangedMapRoots 挑脏根页的判据」；如图 9-27 所示，「后台写线程与紧缩线程的调度」。状态对比给出写前写后各观察项怎么变。
判据给出哪些根页被挑出来写，调度给出谁在什么时候把它们写下去。

**图 9-25: 对比检查点前后 MVStore 的状态**

```text
<!-- 围栏 ch9:9-25 -->
<!-- 示意：检查点前后各观察项的状态对比：未保存内存、版本号、磁盘 chunk、Store Header -->
┌────────────────┬────────────────────────┬──────────────────────────┐
│ 观察项         │ 检查点之前             │ 检查点之后               │
├────────────────┼────────────────────────┼──────────────────────────┤
│ unsavedMemory  │ 累计待写出的字节       │ 减去已写出部分           │
│ currentVersion │ v42                    │ v43（store 自增）        │
│ 内存中的根页   │ RootReference 指向 v42 │ 指向 v43，旧版仍可读     │
│ 磁盘上的 Chunk │ 最后完整的 Chunk #5    │ 新 Chunk #6 已写出       │
│ Store Header   │ 指向 Chunk #5          │ 改为指向 Chunk #6        │
│ saveNeeded     │ true（内存超阈值）     │ false（刚写完）          │
│ 旧版本页面     │ 仍被内存读者引用       │ releaseSavedPages 后释放 │
└────────────────┴────────────────────────┴──────────────────────────┘

```

检查点执行前后，MVStore 的内部状态会经历显著变化。理解这些变化有助于把握 MVStore 的行为特征，如图 9-25 所示。

### 9.5.6 脏页收集 (Dirty Page Collection)
**图 9-26: 拆解 collectChangedMapRoots 挑脏根页的判据**

```text
<!-- 围栏 ch9:9-26 -->
<!-- 示意：collectChangedMapRoots 按 version - 2 挑出脏根页的判据 -->
┌──────────────────────────────────────────────────────────────────────┐
│ collectChangedMapRoots(version)：挑出要写进新 chunk 的根页           │
├──────────────────────────────────────────────────────────────────────┤
│ lastStoredVersion = version - 2      比它新的根页才算脏              │
│ for map in maps.values():                                            │
│     rootReference = map.setWriteVersion(version)                     │
│     root = rootReference.root                                        │
│     ├─ root.getVersion() > lastStoredVersion → 收进 changed          │
│     └─ 否则 → 跳过：这一版已经在磁盘上                               │
│ return changed                        交给 storeIt 一起写出          │
├──────────────────────────────────────────────────────────────────────┤
│ 为什么是 version - 2：当前版本写出的同时，前一版可能仍在被读者使用， │
│ 只有两版之前的根页可以确定已经被新 chunk 覆盖。                      │
└──────────────────────────────────────────────────────────────────────┘

```

脏页收集是检查点过程中最关键的步骤之一。`collectChangedMapRoots()` 方法负责找出自上次 store 以来所有被修改的 MVMap 的根页面，如图 9-26 所示。

### 9.5.7 后台写入线程调度时间线
**图 9-27: 描绘后台写线程与紧缩线程的调度**

```text
<!-- 围栏 ch9:9-27 -->
<!-- 示意：后台写入线程在一个 autoCommitDelay 周期里与前台线程的交错时间线 -->
┌───────────────────┬────────────────────────────────┬───────────────────────────────┐
│ 时刻              │ 后台写入线程                   │ 前台线程                      │
├───────────────────┼────────────────────────────────┼───────────────────────────────┤
│ t=0               │ sleep(autoCommitDelay)         │ 写页面，unsavedMemory 增长    │
│ t=autoCommitDelay │ 醒来，hasUnsavedChanges()      │ 继续写，可能再次置 saveNeeded │
│ t=+               │ storeLock.tryLock() 成功       │ 不受影响（只读路径不加锁）    │
│ t=+               │ store(false)：写新 chunk       │ 继续读旧版本                  │
│ t=+               │ releaseSavedPages() 释放旧版   │ 读到的旧版本仍然有效          │
│ t=+               │ storeLock.unlock()，回到 sleep │ —                             │
└───────────────────┴────────────────────────────────┴───────────────────────────────┘

```

MVStore 的后台写入线程和可能的紧缩线程以特定的调度方式运行。以下展示了在典型负载下的线程调度时间线，如图 9-27 所示：

```text
<!-- 围栏 ch9:Session-f1d4f092 -->
┌──────────────────────────────────────────────────────────────────┐
│              后台线程调度时间线 (典型工作负载)                   │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  时间  │ 前台线程操作              │ 后台写入线程                │
│  ─────┼─────────────────────────┼─────────────────────────────   │
│       │                          │                               │
│  T0   │ Session: INSERT x100     │ sleep(autoCommitDelay=1s)     │
│  T1   │ Session: INSERT x200     │ (sleeping)                    │
│  T2   │ 3*unsavedMemory >         │ ── 唤醒 ──▶                  │
│       │ 4*autoCommitMemory       │ tryLock() → 获取 storeLock    │
│       │ (触发条件检查)            │ store() → 写入 Chunk #7      │
│  T3   │ ← 前台线程等待?           │ writeStoreHeader()           │
│       │ (后台写入时, 前台写操作     │ releaseSavedPages()        │
│       │  仍然可以修改内存 B-Tree)  │ unlock()                    │
│  T4   │ Session: UPDATE x50      │ sleep(autoCommitDelay)        │
│  T5   │ Session: SELECT (无锁读)  │ (sleeping)                   │
│  T6   │ Session: INSERT x300     │ ── 唤醒 ──▶                   │
│       │                          │ store() → 写入 Chunk #8       │
│  T7   │                          │ ── 检查紧缩条件 ──▶           │
│       │                          │ fillRate < autoCompactFill?   │
│       │                          │ rewriteChunks() [后台紧缩线程]│
│  T8   │ Session: INSERT x100     │ unlock()                      │
│  T9   │ Session: COMMIT          │ ── 检测到提交 ──▶             │
│       │                          │ store(syncWrite=true)         │
│       │                          │ (同步刷盘)                    │
│       │                          │ writeStoreHeader()            │
│       │                          │ FileChannel.force()           │
│  T10  │ COMMIT 返回 OK           │ sleep(autoCommitDelay)        │
│       │                          │                               │
│                                                                  │
│  关键观察:                                                       │
│  - 后台写入期间, 前台线程可以继续写入内存 B-Tree (无锁)          │
│  - 只有 store() 期间 storeLock 被持有                            │
│  - 写操作被 storeLock 阻塞, 直到 store() 完成                    │
│  - 读操作完全不受 store() 影响 (无锁读)                          │
│  - 同步写入 (syncWrite=true) 在 commit 时使用                    │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
后台写入与文件结构由三张图分别交代：如图 9-28 所示，「后台线程调度时间线」；如图 9-29 所示，「MVStore 文件三级层次结构」；如图 9-30 所示，「文件打开与最新 Chunk 定位流程」。时间线给出后台线程什么时候醒，
三级层次结构给出醒来之后往哪一级写。Chunk 定位流程给出进程重启时怎样从文件里找回最后一块。如图 9-28 所示。

紧缩的预算分「忙」与「闲」两档。忙时重写预算收到 `autoCommitMemory` 的四分之一。闲时放开整份。分档在 `doHousekeeping(` 里切（`RandomAccessStore.java:761`）。挑哪些 Chunk 重写，
由填充率与年龄算出的优先级定。累积字节超过预算就停（`FileStore.java:1885`）。预算按 `autoCommitMemory` 的比例给。不按文件大小给：内存越大，一次紧缩能搬的块越多。

## 9.6 MVStore 文件格式详解

本节基于官方文档 `mvstore.html#fileFormat` 的说明。深入 MVStore 的二进制文件布局。
理解文件格式对于调试持久化问题、分析存储空间使用和恢复数据都至关重要。

### 9.6.1 文件整体布局

后台线程与文件布局由这三张图分别说明：如图 9-28 所示的线程调度时间线、如图 9-29 所示的文件三级层次结构，以及打开文件并定位最新 Chunk 的流程。

**图 9-28: 标注 MVStore 文件的字节序列与两份 header**

```text
<!-- 围栏 ch9:9-28 -->
<!-- 示意：MVStore 文件的字节序列：两份 file header 与追加式 chunk 的排布 -->
┌──────────────────────────────────────────────────────────────────────────┐
│                                                                          │
│ MVStore 文件的字节序列：从后往前找最后一个完整 chunk                     │
│                                                                          │
│ ┌──────────────────┬──────────────────┬────────────────────────────────┐ │
│ │ File Header 1    │ File Header 2    │ Chunk 1                        │ │
│ │ block 0，4 KB    │ block 1，4 KB    │  header / pages / footer       │ │
│ └──────────────────┴──────────────────┴───────────────┬────────────────┘ │
│                                                        ▼                 │
│                                         ┌──────────────────────────────┐ │
│                                         │ Chunk 2 … 末块（最新）       │ │
│                                         │ chunk id 与 version 递增     │ │
│                                         └──────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────┘

```

如图 9-29 所示，MVStore 文件拆成三级：文件头、Chunk、页，越往下粒度越细。

**图 9-29: MVStore 文件三级层次结构**

```text
<!-- 围栏 ch9:9-29 -->
<!-- 示意：MVStore 文件布局（双份 4 KB header + 若干 chunk，chunk 内 header/pages/footer） -->
┌──────────────────────────────────────────────────────────────────┐
│                    MVStore 文件 (.mv.db)                         │
├──────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐                              │
│  │ File Header 1│  │ File Header 2│    两份冗余 header           │
│  │ (4 KB)       │  │ (4 KB)       │    内容一致，校验恢复        │
│  └──────────────┘  └──────────────┘                              │
├──────────────────────────────────────────────────────────────────┤
│  ┌──── Chunk 1 ────┐  ┌──── Chunk 2 ────┐  ┌──── Chunk 3 ────┐   │
│  │ Header          │  │ Header          │  │ Header          │   │
│  │ Page 1 (root)   │  │ Page 4 (root)   │  │ Page 7 (root)   │   │
│  │ Page 2 (leaf)   │  │ Page 5 (leaf)   │  │ Page 8 (leaf)   │   │
│  │ Page 3 (leaf)   │  │                 │  │                 │   │
│  │ Footer          │  │ Footer          │  │ Footer          │   │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘   │
│                             ...                                  │
├──────────────────────────────────────────────────────────────────┤
│  File header → chunk footer "next" 链 → 遍历查找最新 chunk       │
└──────────────────────────────────────────────────────────────────┘
```

如图 9-30 所示，打开文件的第一步：从文件尾往前扫，定位最后一个完整的 Chunk。

**图 9-30: 文件打开与最新 Chunk 定位流程**

![图 9-30: 文件打开与最新 Chunk 定位流程](assets/diagrams/fig-9-30.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch9:9-30 -->
<!-- 示意：打开 MVStore 文件时定位最新 chunk 的五步流程（读两份 header、校验、沿 next 链遍历） -->
┌──────────────────────────────────────┐
│  打开 MVStore 文件                   │
├──────────────────────────────────────┤
│                                      │
│  1. 读取 File Header 1               │
│     ├─ checksum 有效? → 记作候选 A   │
│     └─ 无效 → 丢弃                   │
│                                      │
│  2. 读取 File Header 2               │
│     ├─ checksum 有效? → 记作候选 B   │
│     └─ 无效 → 丢弃                   │
│                                      │
│  3. 选择版本号更大的有效 header      │
│     ├─ 从中获取 chunk/block/version  │
│     └─ 如果不可用 → 从文件末尾搜索   │
│                                      │
│  4. 从候选 chunk footer 开始         │
│     沿 "next" 链遍历                 │
│     ├─ 最多 20 跳                    │
│     ├─ 每跳校验 header + footer      │
│     └─ 找到最新有效 chunk            │
│                                      │
│  5. 从最新 chunk 的 root 字段        │
│     读取元数据 map                   │
│                                      │
└──────────────────────────────────────┘
```

MVStore 的数据文件由两个冗余的 file header 和一系列 chunk 组成：

```text
<!-- 围栏 ch9:File-5fb2c72c -->
[ File Header 1 ] [ File Header 2 ] [ Chunk ] [ Chunk ] ... [ Chunk ]
    4 KB             4 KB             可变大小    可变大小      可变大小
```

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#fileFormat`)
> 其中的"File Format"节详细描述了文件、chunk、page 三级的二进制布局。

### 9.6.2 File Header 格式

如图 9-31 所示，写新 Chunk 时文件头的更新策略：两份冗余头轮流写。任一份完好即可恢复。

**图 9-31: File Header 双冗余与写入策略**

![图 9-31: File Header 双冗余与写入策略](assets/diagrams/fig-9-31.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch9:9-31 -->
<!-- 示意：写新 chunk 时 file header 的三条更新策略（位置预测、双副本写、取版本号大的） -->
┌────────────────────────────────────────────────────────────────────┐
│                  写入新 Chunk 时的 File Header 更新策略            │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  1. 预测下一个 chunk 位置 (基于当前 chunk 大小)                    │
│     ├─ 如果下次写入位置匹配预测 → 不更新 header                    │
│     ├─ 如果不匹配 → 更新 header 指向新位置                         │
│     └─ 如果 next 链超过 20 跳 → 强制更新 header                    │
│                                                                    │
│  2. header 更新时，两个副本依次写入                                │
│     ├─ 写入 File Header 1 (可能部分失败)                           │
│     ├─ 写入 File Header 2 (可能部分失败)                           │
│     └─ 只要有一个 header 有效即可恢复                              │
│                                                                    │
│  3. 打开时校验                                                     │
│     ├─ 两个都有效 → 用版本号更新的那个                             │
│     ├─ 一个有效 → 用有效的那个                                     │
│     └─ 都无效 → 从文件末尾的 chunk footer 搜索                     │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

每个 file header 固定为 4096 字节（一个 block，匹配磁盘扇区大小）。header 以 key-value 文本形式存储：

```text
<!-- 围栏 ch9:blockSize-b77008e7 -->
H:2,block:2,blockSize:1000,chunk:7,created:1441235ef73,format:1,version:7,fletcher:3044e6cc
```

各字段含义如下：

| 字段 | 示例值 | 说明 |
|------|--------|------|
| H | 2 | 固定标识 "H:2" 表示 H2 数据库文件 |
| block | 2 | 最新 chunk 的起始 block 号（不一定是最新版本） |
| blockSize | 1000 | block 大小（十六进制），1000₁₆ = 4096 字节 |
| chunk | 7 | chunk ID（通常等于 version，但可能回卷） |
| created | 1441235ef73 | 文件创建时间（1970 年以来的毫秒数） |
| format | 1 | 文件格式版本号（当前为 1） |
| version | 7 | 该 chunk 的版本号 |
| fletcher | 3044e6cc | Fletcher-32 checksum |

打开文件时，两个 header 都被读取并校验 checksum：

| 情形 | 取值来源 |
| --- | --- |
| 两个 header 都有效 | 版本号更新的那个 |
| 定位最新 chunk | 先试 file header 里记录的 block，再从文件末尾的 chunk footer 反向查找 |
| header 里的 chunk id / block / version 不可用 | 从文件最后一个 chunk 开始搜索 |

两份 header 各占一个 4 KB 块（`FileStore.java:85`）。内容是属性表：除上表那几个，还存 `formatRead` 与 `clean`。前者是读文件时实际采用的格式。
后者记上次是否正常关闭（`FileStore.java:63`）。`RandomAccessStore.readStoreHeader(` 一次读前两块。每块单独解析，取 `version` 较大的一份。两块只要有一块解析失败或版本不一致，
就不再假设上次是正常关闭（`RandomAccessStore.java:205`）。

### 9.6.3 Chunk 格式

如图 9-32 所示，两个版本的 Chunk：新版本落到新位置。旧版本保持不动，根指针一次切换。

**图 9-32: Chunk COW 更新机制**

![图 9-32: Chunk COW 更新机制](assets/diagrams/fig-9-32.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch9:9-32 -->
<!-- 示意：chunk 级 COW 与空间回收的示例（改动的 page 复制进新 chunk、未改动的共享，页号为编造） -->
Version 1 (Chunk 1):          Version 2 (Chunk 2):
┌────────────────────┐       ┌────────────────────┐
│ Root (Page 1)      │       │ Root (Page 4, NEW) │──→ Page 1 被 COW 复制
│  ├── Leaf (Page 2) │       │  ├── Leaf (Page 5) │──→ Page 2 被 COW 复制
│  └── Leaf (Page 3) │       │  └── Leaf (Page 3) │──→ Page 3 未修改，共享
└────────────────────┘       └────────────────────┘
                                      │
        旧 Chunk 1 的 Page 1,2  →  空间可回收 (无引用)
        旧 Chunk 1 的 Page 3  →  仍被 Version 2 引用，保留

Chunk 空间回收 (Compaction):
┌──────────────────────────────────────────────────────────────────┐
│  按 live 数据比例排序所有 chunk                                  │
│  ┌──────────────────────┐  ┌──────────────────────┐              │
│  │ Chunk 5 (10% live)   │  │ Chunk 3 (90% live)   │              │
│  │ → 优先 compact       │  │ → 暂不 compact       │              │
│  └──────────────────────┘  └──────────────────────┘              │
│         │                                                        │
│         ▼                                                        │
│  将 Chunk 5 中的 live 页写入新 Chunk → 释放 Chunk 5 空间         │
└──────────────────────────────────────────────────────────────────┘
```

每个 chunk 对应一个版本，由 header、若干 page 和 footer 组成：

```text
<!-- 围栏 ch9:Chunk-e2e81e2a -->
[ Chunk Header ] [ Page ] [ Page ] ... [ Page ] [ Chunk Footer ]
   可变大小        可变大小  可变大小             128 bytes
```

Chunk header 示例：
```text
<!-- 围栏 ch9:e22df614 -->
chunk:1,block:2,len:1,map:6,max:1c0,next:3,pages:2,root:4000004f8c,time:1fc,version:1
```

Chunk footer 示例：
```text
<!-- 围栏 ch9:0e6f5a87 -->
chunk:1,block:2,version:1,fletcher:aed9a4f6
```

| 字段 | header/footer | 说明 |
|------|--------------|------|
| chunk | 两者 | chunk ID |
| block | header | chunk 起始 block 号（×blockSize=文件位置） |
| len | header | chunk 占用的 block 数 |
| map | header | 最新 map 的 ID（新建 map 时递增） |
| max | header | 所有 page 最大长度之和 |
| next | header | 预测的下一个 chunk 起始 block |
| pages | header | chunk 中包含的 page 数 |
| root | header | 元数据 root page 的位置 |
| time | header | chunk 写入时间（文件创建后的毫秒数） |
| version | 两者 | 该 chunk 代表的版本号 |
| fletcher | footer | footer 的 Fletcher-32 checksum |

关键设计要点：

1. **append-only**：chunk 从不原地更新。每次 commit 写入一个新 chunk。
2. **COW**：修改 page 时，旧 page 保留在原 chunk 中，新 page 写入新 chunk，父 page 递归复制更新。
3. **45 秒保留**：chunk 标记为 free 后，默认至少保留 45 秒才覆写，确保旧版本可读。
4. **空间回收**：live page 最少的 chunk 被优先 compact（重新写入新 chunk 后释放旧空间）。
5. **next 链**：file header 不一定会指向最新 chunk，而是通过 chunk 的 next 字段形成链，最长 20 跳后强制更新 header。

### 9.6.4 Page 格式

每个 page 以二进制格式存储（不可直接阅读），使用变长编码优化空间：

```text
<!-- 围栏 ch9:Page-6eab955a -->
┌─────────────────────────────────────────────────────────┐
│  Page 二进制布局                                        │
├──────────────┬──────────┬───────────────────────────────┤
│  字段         │  类型     │  说明                       │
├──────────────┼──────────┼───────────────────────────────┤
│  length      │  int(4)  │  page 字节总长度              │
│  checksum    │ short(2) │ chunk id xor 块内偏移 xor 长度│
│  mapId       │  VarInt   │ 所属 map 的 ID               │
│  len         │  VarInt   │ page 中键的数量              │
│  type        │  byte(1)  │ 0=leaf, 1=internal, +2=LZF   │
│  children    │  long[]   │ 内部节点: 子 page 位置数组   │
│  childCounts │ VarLong[] │ 内部节点: 各子树条目计数     │
│  keys        │  byte[]   │ 键序列（按数据类型序列化）   │
│  values      │  byte[]   │ 叶子节点: 值序列             │
└──────────────┴──────────┴───────────────────────────────┘
```

**Page Pointer 编码（64-bit）：** 指向其他 page 的引用被编码为一个 64-bit long：

```text
<!-- 围栏 ch9:Chunk-65584b85 -->
┌─────26 bits─────┬──────32 bits──────┬───5 bits───┬──1 bit───┐
│    Chunk ID     │  Chunk 内偏移      │  长度代码    │ 类型     │
│    (26 bit)     │   (32 bit)        │  (5 bit)   │ (1 bit)  │
└─────────────────┴───────────────────┴────────────┴──────────┘
```

| 位段 | 宽度 | 支持的范围 |
| --- | --- | --- |
| Chunk ID | 26 bit | 最多 6710 万个 chunk |
| Chunk 内偏移 | 32 bit | 最大 chunk 为 4 GB |
| 长度代码 | 5 bit | 0=32B、1=48B、2=64B、3=96B … 30=1MB，31 表示大页：长度取页内 `pageLength` |
| 类型 | 1 bit | 0=叶子，1=内部节点 |

编码里不含绝对文件位置，chunk 因此可在文件内移动而不必改 page pointer。

页头里定长的只有 `pageLength` 与 `check`，其余三个整数走变长编码。`DataUtils.readVarInt(` 每字节吃 7 位。最高位是续位（`DataUtils.java:224`）。小于 0x80 的值一个字节就读完。
小页的 `mapId`、`keyCount` 因此只花一个字节。`Page.read(` 另有一道检查。`pageLength` 超出 buffer 剩余空间即判损坏（`Page.java:603`）。

**Counted B-Tree：** 内部节点中的 `childCounts` 数组记录了每个子树的总条目数。这一设计使得：
- 可以高效地通过索引访问条目（`getIndex(key)`）
- 可以快速计算两个键之间的中位数
- 可以高效地对 range 计数
- Iterator 支持快速 skip

### 9.6.5 元数据 Map

每个 chunk 的最后一页是元数据 map 的 root page。其位置记录在 chunk header 的 `root` 字段中。
元数据 map 存储以下信息：

- `chunk.<id>`: chunk 元数据（同上 header 内容 + live page 数 + live 最大长度）
- `map.<id>`: map 元数据（name、createVersion、type）

```text
<!-- 围栏 ch9:Chunk-6d65a1bf -->
Chunk N 的元数据 root page（chunk header 的 root 字段指向这里）
  ├── "chunk.N" → {... chunk 元数据 ...}
  ├── "map.0"   → {name: "meta", createVersion: 0, type: ...}
  ├── "map.1"   → {name: "data", createVersion: 1, type: ...}
  └── ...
```

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#fileFormat`)
> 的"Metadata Map"子节，详细说明了元数据 map 的键值格式。

## 9.7 恢复机制

MVStore 恢复机制利用了两个冗余副本的 store header（Block 0/1）和 chunk footer 中的 fletcher 校验和。恢复过程不需要 replay undo log，而是直接从最新的完整 chunk 重建 B-Tree。详细流程如图 9-33 所示、
如图 9-34 所示、如图 9-35 所示。

### 9.7.1 恢复流程

**核心文件**: `org/h2/mvstore/SingleFileStore.java`, `mvstore/FileStore.java`

```text
<!-- 围栏 ch9:Store-781354c7 -->
┌──────────────────────────────────────────────────┐
│  崩溃恢复流程                                    │
├──────────────────────────────────────────────────┤
│                                                  │
│  1. 读取 Store Header (Block 0)                  │
│     └─ 校验 fletcher 校验和                      │
│     └─ 获取 lastChunkId 和 lastBlock             │
│                                                  │
│  2. 读取 Store Header (Block 1) — 如果 0 损坏    │
│     └─ 两份副本相互验证                          │
│                                                  │
│  3. 定位到 lastBlock，读取 Chunk Footer          │
│     └─ 校验 fletcher 校验和                      │
│     └─ 如果 chunk 完整，加载它                   │
│                                                  │
│  4. 向前扫描后续 chunk                           │
│     └─ 使用 ToC 加载所有页面                     │
│     └─ 重建每个 MVMap 的 RootReference           │
│                                                  │
│  5. 恢复 TransactionStore                        │
│     └─ 扫描 undo log maps                        │
│     └─ UNDO_LOG_OPEN → 未完成的事务，需要回滚    │
│     └─ UNDO_LOG_COMMITTED → 已提交但未清理       │
│                                                  │
│  6. 清理未完成的事务                             │
│     └─ 对 UNDO_LOG_OPEN 的事务执行回滚           │
│     └─ 如果 committingTransactions bit 已设置，  │
│         重做或回滚                               │
│                                                  │
└──────────────────────────────────────────────────┘
```

沿崩溃恢复的主线走一遍：定位最新 Chunk、校验、回放未完成的事务，再重新打开。

### 9.7.2 Store Header 读取
**图 9-33: 追踪 readStoreHeader 读两份 header 取较新一份**

```text
<!-- 围栏 ch9:9-33 -->
<!-- 示意：readStoreHeader 读两份 header、校验、取较新一份的步骤 -->
┌────────────────────────────────────────────────────────────────────────────────┐
│ readStoreHeader()：读前两块 header，取版本较新的那份（RandomAccessStore）      │
├────────────────────────────────────────────────────────────────────────────────┤
│ 1. 一次读 block 0 与 block 1，共 2 * BLOCK_SIZE 字节                           │
│ 2. 逐块 parseChecksummedMap 校验                                               │
│    ├─ 校验不过 → assumeCleanShutdown = false，换下一块                         │
│    └─ 校验通过 → 读出 HDR_VERSION、HDR_CHUNK、HDR_BLOCK                        │
│          ├─ 两份 version 相同 → 上次是干净关闭                                 │
│          └─ version 更大 → 记成 newest，按 HDR_BLOCK 找到 chunk 的头与尾       │
│ 3. 两份都不可用 → 抛 ERROR_FILE_CORRUPT：文件头损坏                            │
├────────────────────────────────────────────────────────────────────────────────┤
│ 4. clean 标志为 0 或处于 recoveryMode → 不信任 newest，走完整恢复重建 chunk 表 │
└────────────────────────────────────────────────────────────────────────────────┘

```

`readStoreHeader()`（`FileStore.java:1005` 声明为抽象方法）从文件头部读取两份 store header。
单文件存储的实现是 `RandomAccessStore.readStoreHeader(`（`RandomAccessStore.java:205`）；多文件存储另有一份 `AppendOnlyMultiFileStore.java:209`，只读一个块。其策略是，如图 9-33 所示：

```java
// SingleFileStore 中的读取逻辑
// 1. 先尝试读取 block 0
// 2. 校验 fletcher 校验和
// 3. 如果 block 0 损坏，尝试 block 1
// 4. 对于每份 header，提取 chunk/block 信息
// 5. 选择版本号最新的有效 header
```

两份 header 保持在写入 header 过程中发生崩溃时，至少有一份是完整的。

上一次是不是正常关闭，决定了接下来要不要扫文件。干净时只复核最近 20 个 Chunk（`RandomAccessStore.java:52`）。其余信任 layout map 里的登记。不干净时先试一次快速恢复：从最后一个能凑齐头与尾的 Chunk 往前退。
退不到才整文件逐块扫 `discoverChunk(`（`RandomAccessStore.java:326`）。两次都凑不出完整的 Chunk 集，且文件里确有过数据，就抛 `ERROR_FILE_CORRUPT`（`RandomAccessStore.java:338`）。

### 9.7.3 TransactionStore 的恢复

```text
<!-- 围栏 ch9:undoLog-671f1b17 -->
恢复时把 undo log maps 逐个读完，按名字后缀分两路

  undoLog.<txId> 的名字以什么结尾？
        │
        ├─ "." ──▶ 事务未完成（OPEN）：逐条读回旧值撤销，再清掉这个 map
        │
        └─ "-" ──▶ 事务已提交（COMMITTED）：commit(t, recovery = true)
                    ├─ flipCommittingTransactionsBit(txId, true)
                    └─ 提交完再 flip 回 false

  committingTransactions 这一位也决定读路径：操作 id 落在置位的事务里就当作
  已提交，读 getCurrentValue()；否则读 getCommittedValue()
```

`TransactionStore` 在 `open()` 时执行事务恢复。其核心是扫描 undo log maps：

| undo log 的状态 | 恢复时要做的事 |
| --- | --- |
| 名字后缀为 `.`（OPEN） | 事务需要回滚，撤销所有未提交的修改 |
| 名字后缀为 `-`（COMMITTED） | 事务已提交但尚未清理，完成提交流程 |
| 命名约定 | `undoLog.<transactionId>`，后缀区分上面两种状态 |

```java
// TransactionStore.java:589-643
    void commit(Transaction t, boolean recovery) {
        if (!store.isClosed()) {
            int transactionId = t.transactionId;

            // this is an atomic action that causes all changes
            // made by this transaction, to be considered as "committed"
            VersionedBitSet committingTx = flipCommittingTransactionsBit(transactionId, true);

        // ...
                }
            }
        }
    }
```

`committingTransactions` BitSet 是并发控制的关键：当另一个事务读取数据时，如果发现某条记录的操作 ID 属于 `committingTransactions` 中的事务，就会认为该记录已提交。读取 `getCurrentValue()`；否则视为未提交，
读取 `getCommittedValue()`。

### 9.7.4 详细恢复流程（含代码路径）

MVStore 的恢复过程在 `MVStore.java` 的构造方法和 `SingleFileStore.start()` 中实现。以下展示每个步骤对应的代码路径和详细操作：

```text
<!-- 围栏 ch9:MVStore-cde4e36b -->
┌────────────────────────────────────────────────────────────────────────────┐
│         MVStore 恢复流程 — 详细步骤与代码路径                              │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  阶段 1: 文件打开 (SingleFileStore.open())                                 │
│  ┌──────────────────────────────────────────────────────┐                  │
│  │ FileChannel.open(path, READ/WRITE)                   │                  │
│  │ fileChannel.position(0)                              │                  │
│  └──────────────────────────────────────────────────────┘                  │
│         │                                                                  │
│         ▼                                                                  │
│  阶段 2: 读取和验证 Store Header                                           │
│  ┌───────────────────────────────────────────────────────┐                 │
│  │ readStoreHeader():                                    │                 │
│  │   ├─ allocate(2 * BLOCK_SIZE)                         │                 │
│  │   ├─ fileChannel.read(buffer, 0)                      │                 │
│  │   ├─ parseStoreHeader(buffer, 0) // Block 0           │                 │
│  │   │   ├─ 解析属性字符串                               │                 │
│  │   │   ├─ fletcher 校验                                │                 │
│  │   │   └─ 提取 chunk, block, version                   │                 │
│  │   ├─ parseStoreHeader(buffer, 1) // Block 1           │                 │
│  │   └─ selectBestHeader(h0, h1)                         │                 │
│  │       ├─ 优先选 clean==1 的                           │                 │
│  │       ├─ 其次选 version 更大的                        │                 │
│  │       └─ 如果都无效 → 新数据库 (empty)                │                 │
│  └───────────────────────────────────────────────────────┘                 │
│         │                                                                  │
│         ▼                                                                  │
│  阶段 3: 扫描和验证 Chunk                                                  │
│  ┌───────────────────────────────────────────────────────┐                 │
│  │ FileStore.setLastChunk(lastChunk):                             │        │
│  │   ├─ 读取 lastChunk 的 footer                         │                 │
│  │   ├─ fletcher 校验                                    │                 │
│  │   ├─ 如果 footer 有效:                                │                 │
│  │   │   ├─ 读取 ToC, 加载所有页面                       │                 │
│  │   │   └─ 更新 meta map 和 layout map                  │                 │
│  │   ├─ 如果 footer 无效:                                │                 │
│  │   │   └─ 尝试前一个 chunk (回退)                      │                 │
│  │   └─ 向前扫描所有后续 chunk                           │                 │
│  └───────────────────────────────────────────────────────┘                 │
│         │                                                                  │
│         ▼                                                                  │
│  阶段 4: 重建 MVMap (从 layout map 恢复)                                   │
│  ┌───────────────────────────────────────────────────────┐                 │
│  │ layoutMap 包含了所有 MVMap 的 root page 位置          │                 │
│  │ for each entry in layoutMap:                          │                 │
│  │   ├─ mapId = entry.key                                │                 │
│  │   ├─ rootPos = entry.value (chunk/offset/length)      │                 │
│  │   ├─ readPage(rootPos) → 递归加载 B-Tree              │                 │
│  │   └─ map.setRoot(RootReference(rootPage))             │                 │
│  └───────────────────────────────────────────────────────┘                 │
│         │                                                                  │
│         ▼                                                                  │
│  阶段 5: 事务恢复 (TransactionStore.open())                                │
│  ┌───────────────────────────────────────────────────────┐                 │
│  │ metaMap 中查找 undoLog.* 条目                         │                 │
│  │ for each transaction:                                 │                 │
│  │   ├─ 如果 map 名以 "." 结尾 → OPEN                    │                 │
│  │   │   └─ rollback() 撤销所有操作                      │                 │
│  │   ├─ 如果 map 名以 "-" 结尾 → COMMITTED               │                 │
│  │   │   └─ commit(recovery=true) 完成提交               │                 │
│  │   └─ 清理已处理的 undo log map                        │                 │
│  └───────────────────────────────────────────────────────┘                 │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

恢复流程的每一步对到具体代码路径，读源码时可以照着走。

### 9.7.5 事务恢复决策树
**图 9-34: 拆解事务恢复按 undo log 后缀分两路**

```text
<!-- 围栏 ch9:9-34 -->
<!-- 示意：事务恢复按 undo log 后缀分成回滚与继续提交两条路 -->
┌─────────────────────────────────────────────────────────────────────────┐
│ 恢复时逐个 undo log 条目决定：回滚还是继续提交                          │
├─────────────────────────────────────────────────────────────────────────┤
│ for each 事务 txId 的 undoLog.<txId> 条目：                             │
│     mapName 的后缀？                                                    │
│     ├─ "."  → 事务未结束（OPEN）  → RollbackDecisionMaker               │
│     │          逐条读 undo log，把旧值写回，再清空 undo log             │
│     └─ "-"  → 事务已提交（COMMITTED）→ CommitDecisionMaker              │
│                 ├─ flipCommittingTransactionsBit(txId, true)            │
│                 ├─ 每条记录的 VersionedValueUncommitted                 │
│                 │   转成 VersionedValue（去掉 operationId）             │
│                 ├─ undoLog.clear()                                      │
│                 └─ flipCommittingTransactionsBit(txId, false)           │
├─────────────────────────────────────────────────────────────────────────┤
│ 若提交位在崩溃前已置位 → 先判断提交是否做完，做完就清理，没做完就回滚。 │
└─────────────────────────────────────────────────────────────────────────┘

```

在崩溃恢复过程中，每个事务的 undo log 需要根据其状态执行不同的恢复操作。以下决策树展示了完整的恢复逻辑，如图 9-34 所示：

```text
<!-- 围栏 ch9:TransactionStore-aab49355 -->
┌──────────────────────────────────────────────────────────────────┐
│              事务恢复决策树 (TransactionStore.open())            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  对于每个 undoLog.<txId> 条目:                                   │
│                                                                  │
│  mapName = undoLog.<txId>                                        │
│       │                                                          │
│       ▼                                                          │
│  mapName 后缀?                                                   │
│       │                                                          │
│  ┌────┴────┐                                                     │
│  ▼         ▼                                                     │
│  "."       "-"                                                   │
│  (OPEN)    (COMMITTED)                                           │
│    │         │                                                   │
│    │         │                                                   │
│    ▼         ▼                                                   │
│  未完成的事务  已提交的事务                                      │
│    │         │                                                   │
│    │         │                                                   │
│    ▼         ▼                                                   │
│  回滚!      继续提交!                                            │
│    │         │                                                   │
│    │         │                                                   │
│    ├─ 创建     ├─ flipCommittingTransactionsBit(txId, true)      │
│    │  Rollback │  → 标记为正在提交                               │
│    │  Decision │                                                 │
│    │  Maker    ├─ 遍历 undo log 中的每条记录                     │
│    │           │  → 应用 CommitDecisionMaker                     │
│    │  ├─ 遍历   │  → 将 VersionedValueUncommitted 转换为         │
│    │  │  undo   │     VersionedValue (去掉 operationId)          │
│    │  │  log     │                                               │
│    │  │         └─ undoLog.clear()                               │
│    │  ├─ 对每个  └─ flipCommittingTransactionsBit(txId, false)   │
│    │  │ 条目     │                                               │
│    │  │         │                                                │
│    │  └─ 使用   ┌─ 特殊情况: 如果 committingTransactions bit     │
│    │     old    │   在崩溃前已设置                               │
│    │     value  │    → 检查 commit 是否已部分完成                │
│    │     恢复   │    → 如果已完成 → 清理 undo log                │
│    │     原值   │    → 如果未完成 → 回滚                         │
│    │            └────────────────────────────────────────────    │
│    │                                                             │
│    ▼                                                             │
│  恢复完成, 移除 undo log map                                     │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

如图 9-34 所示，事务恢复的决策树：按提交状态决定回滚还是保留。

### 9.7.6 VersionedBitSet 恢复状态机
**图 9-35: 追踪提交位的状态机**

```text
<!-- 围栏 ch9:9-35 -->
<!-- 示意：VersionedBitSet 的提交位状态机与崩溃时的恢复判断 -->
┌────────────────────────────────────────────────────────────────────────────────┐
│ VersionedBitSet：一个位 + 一个版本号，记录「正在提交」                         │
├────────────────────────────────────────────────────────────────────────────────┤
│ 位 = 0  事务未提交或已完全提交，恢复时不需要特别处理                           │
│    │ flipCommittingTransactionsBit(txId, true)                                 │
│    ▼                                                                           │
│ 位 = 1  正在提交：写 undo log 与提交数据之间                                   │
│    │                                                                           │
│    ├─ 崩溃在此 → 恢复时要判断提交是否已落到新 chunk                            │
│    │     ├─ 已落 → 清理 undo log                                               │
│    │     └─ 未落 → 按未提交回滚                                                │
│    │ flipCommittingTransactionsBit(txId, false)                                │
│    ▼                                                                           │
│ 位 = 0  提交完成，undo log 可以删掉                                            │
├────────────────────────────────────────────────────────────────────────────────┤
│ 每次翻转都让 VersionedBitSet 的 version 前进一步，恢复读的是最后落盘的那一份。 │
└────────────────────────────────────────────────────────────────────────────────┘

```

`VersionedBitSet` 是 MVStore 中追踪事务提交状态的核心数据结构。它在并发控制和崩溃恢复中起到关键作用，如图 9-35 所示：

```text
<!-- 围栏 ch9:VersionedBitSet-3c4a9f7d -->
┌───────────────────────────────────────────────────────────────────────┐
│           VersionedBitSet 恢复状态机                                  │
├───────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  VersionedBitSet = BitSet + version (每次修改递增)                    │
│                                                                       │
│  用途: 记录哪些事务正在提交过程中                                     │
│  committingTransactions = VersionedBitSet                             │
│                                                                       │
│  状态转换:                                                            │
│                                                                       │
│  ┌────────────────┐                                                   │
│  │  txId NOT in   │  ← 事务未提交, 或已完全提交                       │
│  │  BitSet        │                                                   │
│  └───────┬────────┘                                                   │
│          │ flipCommittingTransactionsBit(txId, true)                  │
│          ▼                                                            │
│  ┌────────────────┐                                                   │
│  │  txId IN       │  ← 事务正在提交中                                 │
│  │  BitSet        │    → commit() 方法正在遍历 undo log               │
│  └───────┬────────┘    → 其他事务看到此 bit 会认为记录已提交          │
│          │                                                            │
│          ├── commit 完成: flip(txId, false)                           │
│          │    └─ txId NOT in BitSet                                   │
│          │                                                            │
│          └── 崩溃: BitSet 保留在内存中, 未持久化                      │
│               ↓                                                       │
│              恢复: 扫描 undo log 中的 committingTransactions bit      │
│                                                                       │
│  恢复时的处理:                                                        │
│                                                                       │
│  committingTransactions BitSet 本身不持久化!                          │
│  因为: BitSet 是内存中的运行时状态                                    │
│                                                                       │
│  恢复方案:                                                            │
│  读取 undo log 中 map 名后缀判断事务状态                              │
│  "."  = OPEN     → 未提交, 肯定不在 committingTransactions 中         │
│  "-"  = COMMITTED → 已提交, 但 BitSet 已被清除                        │
│                                                                       │
│  未决问题: 崩溃发生在 commit() 方法内部                               │
│  flip(txId, true) 之后, 但在遍历 undo log 之前崩溃                    │
│  → 恢复时: 该事务的 undo log 是 COMMITTED 状态                        │
│    但提交操作可能未完成                                               │
│  → 解决方案: 重新执行 commit(recovery=true)                           │
│    幂等: 部分已提交的记录被再次提交也是安全的                         │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘
```

如图 9-35 所示，`VersionedBitSet` 的状态机，恢复时按状态逐位修整。

### 9.7.7 崩溃场景与恢复策略矩阵
**图 9-36: 列出崩溃时机与恢复动作的对应矩阵**

```text
<!-- 围栏 ch9:9-36 -->
<!-- 示意：崩溃时机与恢复动作的矩阵 -->
┌────────────────────────────┬─────────────────────────────┬──────────────────────────┐
│ 崩溃时机                   │ 文件里的证据                │ 恢复动作                 │
├────────────────────────────┼─────────────────────────────┼──────────────────────────┤
│ 写页前                     │ 旧 chunk 完整               │ 什么都不用做             │
│ 写页中                     │ 新 chunk 的 header 不完整   │ 跳过这个 chunk，用上一个 │
│ 写 footer 前               │ chunk 无 footer，长度不可信 │ 同上，回退到上个 chunk   │
│ 写 footer 后               │ 新 chunk 完整               │ 以它为最新版本           │
│ 写完 footer、未更新 header │ header 仍指向旧 chunk       │ 沿 footer 链找到新 chunk │
│ 两份 header 都不完整       │ 无可用 header               │ 报错，需要工具修复       │
└────────────────────────────┴─────────────────────────────┴──────────────────────────┘

```

以下矩阵总结了不同崩溃场景下 MVStore 的恢复行为和保证。如图 9-36 所示：

```text
<!-- 围栏 ch9:Chunk-43fcc4a7 -->
┌──────────────────────────────────────────────────────────────────┐
│              崩溃场景与恢复策略矩阵                              │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  崩溃点                    │ 现象        │ 恢复策略   │ 数据保证 │
│  ─────────────────────────┼────────────┼──────────┼───────────   │
│                           │            │          │              │
│  写入 Chunk 数据中崩溃      │ Chunk 不完整│ footer    │ 最多丢失 │
│  (fileChannel.write 失败)  │            │ 校验失败  │ 一个 Chunk │
│                           │            │ 跳过该    │ 的数据      │
│                           │            │ Chunk    │              │
│  ─────────────────────────┼────────────┼──────────┼───────────   │
│                           │            │          │              │
│  写入 Store Header        │ Block 0    │ 读取     │ 无数据丢失   │
│  Block 0 后崩溃           │ 损坏,      │ Block 1  │ (上一个      │
│                           │ Block 1    │ 的旧     │ Chunk 仍     │
│                           │ 完整       │ header   │ 有效)        │
│  ─────────────────────────┼────────────┼──────────┼───────────   │
│                           │            │          │              │
│  写入 Store Header        │ Block 1    │ 使用     │ 完全恢复     │
│  Block 1 后崩溃           │ 损坏,      │ Block 0  │              │
│                           │ Block 0    │          │              │
│                           │ 完整       │          │              │
│  ─────────────────────────┼────────────┼──────────┼───────────   │
│                           │            │          │              │
│  commit() 期间崩溃         │ undo log   │ 重新     │ 不丢失已    │
│  (flip BitSet 后、遍历     │ 标记为     │ 执行     │ 提交的      │
│  中)                      │ COMMITTED  │ commit   │ 数据         │
│                           │            │ (幂等)   │              │
│  ─────────────────────────┼────────────┼──────────┼───────────   │
│                           │            │          │              │
│  事务写入 undo log 后      │ undo log   │ 回滚     │ 无影响      │
│  崩溃 (未提交)             │ 标记为 OPEN│ 撤销     │ (未提交     │
│                           │            │ 修改     │ 的数据不     │
│                           │            │          │ 可见)        │
│  ─────────────────────────┼────────────┼──────────┼───────────   │
│                           │            │          │              │
│  紧缩期间崩溃              │ 新旧两个    │ 旧 Chunk │ 无数据丢失 │
│  (compact 写入完成,        │ Chunk 都   │ 仍然     │ (新 Chunk   │
│   未更新 header)           │ 存在       │ 有效     │ 会在下次    │
│                           │            │          │ 紧缩时清理)  │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

如图 9-36 所示，崩溃时机与对应恢复策略列成矩阵：崩在哪一步，恢复就从哪一步接。

## 9.8 压缩与加密

MVStore 支持可选的页面级压缩和文件级加密。（如图 9-37 所示）

<!-- generated:dep-detail -->

按 `import` 出现次数排序，数值越大耦合越深，重构窗口越窄。

| 来源包 | 目标包 | 次数 |
| --- | --- | --- |
| `org.h2.store.fs` | `org.h2` | 2 |
<!-- /generated -->

### 9.8.1 压缩

**图 9-37: 拆解写页时的压缩器选择与 expLen 门槛**

```text
<!-- 围栏 ch9:9-37 -->
<!-- 示意：页面写时的压缩器选择：expLen 门槛、compressionLevel 与压缩位 -->
┌───────────────────────────────────────────────────────────────────────────┐
│ 页面压缩：写时按 compressionLevel 选压缩器（Page.write）                  │
├───────────────────────────────────────────────────────────────────────────┤
│ 先序列化 key 与 value：expLen = 未压缩字节数                              │
│     ├─ expLen <= 16 → 不压缩，压缩不划算                                  │
│     └─ expLen > 16  → 看 compressionLevel                                 │
│           ├─ level 1 → compressorFast（LZF 类，快、压缩率低）             │
│           └─ level 2 → compressorHigh（Deflate 类，慢、压缩率高）         │
├───────────────────────────────────────────────────────────────────────────┤
│ 压缩后写回：                                                              │
│     compLen + 差值的 varint 长度 < expLen → 采用压缩结果                  │
│                                           并置 PAGE_COMPRESSED 位         │
│     否则 → 原样写出未压缩字节                                             │
├───────────────────────────────────────────────────────────────────────────┤
│ 读回来时按 type 的压缩位选同一个压缩器 expand()，长度由 varint 差值得出。 │
└───────────────────────────────────────────────────────────────────────────┘

```

**核心文件**: `compress/CompressLZF.java`, `compress/CompressDeflate.java`

压缩发生在 `Page.write()` 序列化之后，压缩整个键值数据区域：

| 压缩级别 | 压缩器 | 类型标志 | 特点 |
|---------|--------|---------|------|
| 0 | 无 | - | 不压缩 |
| 1 | `CompressLZF` | `PAGE_COMPRESSED` | 快速压缩/解压，适合 CPU 密集场景 |
| 2 | `CompressDeflate` | `PAGE_COMPRESSED_HIGH` | 更高压缩比，但速度较慢 |

值得注意的是，**压缩是机会主义的**：只有当压缩后的数据长度加上头部开销确实小于原始数据时，才存储压缩版本。这确保了即使是不可压缩的数据也不会膨胀。

### 9.8.2 加密

```text
<!-- 围栏 ch9:XTS-0c308dcd -->
加密落在文件系统层：页还是页，写出去之前先过一遍 XTS-AES

  jdbc:h2:file:…;CIPHER=AES ──▶ FilePathEncrypt 包住真正的 FilePath
        │
        ├─ 模式 XTS（IEEE 1619）：每块带一个 tweak，可单独解一块
        ├─ 粒度：页面级；store header 与数据一起加密
        └─ 密钥是 char[] encryptionKey，用完 Arrays.fill 清零

  代价：读一页要解一块，写一页要加一块；没有密钥连文件结构都读不出来
```

**核心文件**: `org/h2/store/fs/encrypt/FilePathEncrypt.java`

文件级加密通过文件系统层（`FilePath`）的包装实现，使用 `FileStore` 的加密参数：

文件路径格式:  org/h2/store/fs/encrypt/FilePathEncrypt.java
加密模式:     XTS (基于 AES)
加密粒度:     页面级
密钥来源:     char[] encryptionKey (使用后立即清除: Arrays.fill(encryptionKey, (char) 0))

文件级加密用的 XTS-AES 加密即 XTS 模式：存储加密的标准模式（IEEE 1619）。它将数据划分为固定大小的块。每个块使用不同的 tweak key 加密，从而支持随机访问解密，而无需解密整个文件。

```java
// MVStore.java:296-311
char[] encryptionKey = (char[]) config.remove("encryptionKey");
    // ...
try {
    if (fileStoreShallBeOpen) {
        boolean readOnly = config.containsKey("readOnly");
        fileStore.open(fileName, readOnly, encryptionKey);
    }
    fileStore.bind(this);
    metaMap = fileStore.start();
    // ...
} finally {
    if (encryptionKey != null) {
        Arrays.fill(encryptionKey, (char) 0);  // 立即清除密钥
    }
}
```

加密密钥在使用后立即清除（用 0 填充），防止密钥残留在内存中。文件一旦加密，整个文件（包括 store header）都是加密的，因此即使文件遭窃取也无法读取。

### 9.8.3 压缩流水线

MVStore 的压缩发生在 Page 序列化的最后阶段。以下流程图展示了从原始键值数据到最终磁盘格式的完整处理过程：

```text
<!-- 围栏 ch9:MVStore-8c26652b -->
┌──────────────────────────────────────────────────────────────────┐
│              MVStore 压缩流水线 (Page.write 中的数据流)          │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  原始数据:                                                       │
│  ┌────────────────────────────────────────┐                      │
│  │ keys: [K1, K2, ..., Kn]                │                      │
│  │ values: [V1, V2, ..., Vn] (Leaf)       │                      │
│  │ children: [Ref1, ..., Refn+1] (NonLeaf)│                      │
│  └────────────────────────────────────────┘                      │
│         │                                                        │
│         │ 第 1 步: 序列化 (DataUtils.writeVarInt, writeString...)│
│         ▼                                                        │
│  ┌──────────────────────────────────────┐                        │
│  │ keys 序列化 → 字节数组               │                        │
│  │ values 序列化 → 字节数组             │                        │
│  └──────────────────────────────────────┘                        │
│         │                                                        │
│         │ 第 2 步: 合并到 buffer                                 │
│         ▼                                                        │
│  ┌──────────────────────────────────────┐                        │
│  │ [keys_bytes][values_bytes]           │                        │
│  │ len = expLen                         │                        │
│  └──────────────────────────────────────┘                        │
│         │                                                        │
│         │ 第 3 步: expLen > 16?                                  │
│         ▼                                                        │
│  ┌─────┴─────┐                                                   │
│  │ 否        │ 是                                                │
│  └─────┬─────┘                                                   │
│        │                                                         │
│        ▼                                                         │
│  保持不变            │                                           │
│  (不压缩)             │ 第 4a 步: 压缩等级 1 → CompressLZF       │
│                      │    ┌─────────────────────────┐            │
│                      │    │ LZF 压缩 (快速)         │            │
│                      │    │ 输出: compLen1 字节     │            │
│                      │    └─────────────────────────┘            │
│                      │                                           │
│                      │ 第 4b 步: 压缩等级 2 → CompressDeflate    │
│                      │    ┌─────────────────────────┐            │
│                      │    │ Deflate 压缩 (高压缩比) │            │
│                      │    │ 输出: compLen2 字节     │            │
│                      │    └─────────────────────────┘            │
│                      │                                           │
│                      │ 第 5 步: 判断压缩收益                     │
│                      ▼                                           │
│              ┌──────────────┐                                    │
│              │ compLen +    │                                    │
│              │ header <     │                                    │
│              │ expLen?      │                                    │
│              └──────┬───────┘                                    │
│                 ┌───┴───┐                                        │
│                 ▼       ▼                                        │
│           ┌────────┐ ┌────────┐                                  │
│           │ 使用   │ │ 使用   │                                  │
│           │ 压缩   │ │ 原始   │                                  │
│           │ 版本   │ │ 数据   │                                  │
│           └────────┘ └────────┘                                  │
│                                                                  │
│  最终写入 Chunk 的数据:                                          │
│  ┌────────────────────────────────────────────────┐              │
│  │ [Page Header][type byte][压缩/原始数据][Footer]│              │
│  │ type byte: bit 1=1 if compressed               │              │
│  │ type byte: bit 2=1 if deflate compressed       │              │
│  └────────────────────────────────────────────────┘              │
│                                                                  │
│  LZF vs Deflate 对比:                                            │
│  ┌──────────────┬──────────┬──────────┬──────────┐               │
│  │ 压缩器       │ 压缩速度 │ 解压速度 │ 压缩比   │               │
│  ├──────────────┼──────────┼──────────┼──────────┤               │
│  │ 无           │ N/A      │ N/A      │ 1:1      │               │
│  │ LZF          │ 300 MB/s │ 500 MB/s │ 2:1~3:1  │               │
│  │ Deflate      │ 50 MB/s  │ 100 MB/s │ 3:1~5:1  │               │
│  └──────────────┴──────────┴──────────┴──────────┘               │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

压缩流水线一段接一段：读页、重写低填充 Chunk、截断文件。

### 9.8.4 XTS-AES 加密/解密流程
**图 9-38: 追踪 tweak 逐块更新**

```text
<!-- 围栏 ch9:9-38 -->
<!-- 示意：XTS-AES 每个 16 字节块的 tweak 更新与加解密步骤 -->
┌────────────────────────────────────────────────────────────────────────┐
│                                                                        │
│ XTS-AES：每个 4 KB 数据块用块号当 tweak，逐 16 字节块加密              │
│                                                                        │
│   块号 id ──► initTweak(id) ──► tweak（16 字节，取自 id 的字节）       │
│                                     │                                  │
│                                     ▼                                  │
│   明文块 ──► xorTweak（与 tweak 异或）──► AES-128 加密 ──► xorTweak    │
│                                                           │            │
│                                                           ▼            │
│                                                      密文块            │
│                                                                        │
│   下一个 16 字节块：updateTweak 让 tweak 乘 x（GF(2^128)，0x87 反馈）  │
│   解密方向相反：先与 tweak 异或，再 AES 解密，再异或。                 │
│                                                                        │
│   文件头 "H2encrypt\n" 记录 key 的派生方式与块大小，读写都按块号定位。 │
└────────────────────────────────────────────────────────────────────────┘

```

MVStore 的文件加密使用 XTS-AES 模式，这是一种专为存储加密设计的模式。读写走同一条数据路径，区别只在异或与 AES 的先后，如图 9-38 所示。

按块做 tweak 加密让随机访问只解一个 block：读写都按块号定位。块内的 16 字节依次用 `updateTweak` 往后推，块与块之间互不牵连。

### 9.8.5 性能权衡分析
**图 9-39: 对比压缩与加密各自的性能代价**

```text
<!-- 围栏 ch9:9-39 -->
<!-- 示意：压缩与加密各方案在空间、时间上的取舍对照 -->
┌────────────────────┬─────────────────────┬──────────────────────┬────────────────────┐
│ 方案               │ 省下的空间          │ 付出的时间           │ 适用               │
├────────────────────┼─────────────────────┼──────────────────────┼────────────────────┤
│ 不压缩不加密       │ —                   │ —                    │ 调试、本地临时库   │
│ LZF（level 1）     │ 约 40-50%           │ 每次读写都压/解一次  │ 默认，读写均衡     │
│ Deflate（level 2） │ 约 60-70%           │ CPU 高，单页延迟大   │ 归档、只读分析     │
│ AES 加密           │ 0（每块加固定开销） │ 每 16 字节一次 AES   │ 合规、静态数据保护 │
│ 压缩 + 加密        │ 同压缩              │ 压/解 + 加密两次开销 │ 合规且在意体积     │
└────────────────────┴─────────────────────┴──────────────────────┴────────────────────┘

```

压缩和加密都会带来性能开销。选择正确的配置需要根据具体的工作负载特征来决定，如图 9-39 所示：

```text
<!-- 围栏 ch9:Intel-c65502a8 -->
┌──────────────────────────────────────────────────────────────────┐
│          压缩与加密性能权衡分析 (典型值, 基于 Intel i7)          │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  写吞吐量 (MB/s, 值越大越好):                                    │
│                                                                  │
│  无压缩  ──────────────────────────────────────── 350 MB/s       │
│  LZF     ────────────────────────────────── 250 MB/s             │
│  Deflate ────────────────── 100 MB/s                             │
│  XTS     ───────────────────── 150 MB/s                          │
│  LZF+XTS ────────────── 110 MB/s                                 │
│  Deflate+XTS ──────── 60 MB/s                                    │
│                                                                  │
│  读吞吐量 (MB/s, 值越大越好):                                    │
│                                                                  │
│  无压缩  ───────────────────────────────────── 400 MB/s          │
│  LZF     ────────────────────────────────── 300 MB/s             │
│  Deflate ──────────────────── 150 MB/s                           │
│  XTS     ─────────────────────── 180 MB/s                        │
│  LZF+XTS ───────────────── 150 MB/s                              │
│  Deflate+XTS ─────────── 90 MB/s                                 │
│                                                                  │
│  空间节省 (相对无压缩):                                          │
│                                                                  │
│  文本数据:                                                       │
│  LZF:     节省 50-65%                                            │
│  Deflate: 节省 60-80%                                            │
│                                                                  │
│  二进制数据 (序列化对象):                                        │
│  LZF:     节省 20-40%                                            │
│  Deflate: 节省 30-50%                                            │
│                                                                  │
│  已压缩数据 (图片、视频):                                        │
│  LZF:     节省 0-5% (机会主义算法确保不膨胀)                     │
│  Deflate: 节省 0-8%                                              │
│                                                                  │
│  选择建议:                                                       │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 场景                        │ 推荐配置               │        │
│  ├──────────────────────────────────────────────────────┤        │
│  │ OLTP (高并发读写)           │ 关压缩, 关加密         │        │
│  │ 嵌入式设备 (CPU 受限)        │ LZF 压缩, 关加密      │        │
│  │ 分析型查询 (读多写少)        │ Deflate 压缩, 关加密  │        │
│  │ 敏感数据 (合规要求)          │ LZF + XTS 加密        │        │
│  │ 归档 (空间优先)              │ Deflate + XTS 加密    │        │
│  │ 纯内存数据库                 │ 关压缩, 关加密        │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

如图 9-39 所示，压缩与加密的性能代价：两者都吃 CPU，压缩还额外带来 I/O 收益。

<!-- generated:knowledge -->

下表汇总本章必须记住的类型，按包分组；规模与公开方法数用于排阅读顺序。

| 类型 | 包 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- | --- |
| `FileUtils` | `org.h2.store.fs` | 477 | 29 | This utility class contains utility functions that use the file system abstraction. |
| `FilePath` | `org.h2.store.fs` | 353 | 28 | A path to a file. |
<!-- /generated -->

## 9.9 本章小结

本章从存储引擎的视角，深入剖析了 H2 Database 的 MVStore 持久化机制。它涵盖文件结构、数据组织、事务保证、崩溃恢复及安全存储等核心议题。（如图 9-36 所示）

- MVStore 采用 MVMap (B-Tree)、Chunk 与 FileStore 三层架构，以无锁数据结构（AtomicReference + CAS）实现高效的并发读取，同时通过版本化根指针支持 MVCC 语义。
- B-Tree 实现区分 Leaf 与 NonLeaf 两类页面，页面通过 `pos` 字段的状态转变（0 未持久化、1 已删除、>1 已持久化）实现精细化的生命周期管理。
- Chunk 是 MVStore 一次原子写入的基本单元，其文件布局包含页面对照表（ToC）与带校验和的 Footer，结构化的元数据设计为后续的垃圾回收与空间复用提供了支撑。
- MVStore 采用隐式日志策略，以 B-Tree 版本化根指针结合原子性 Chunk 写入替代传统 WAL，而事务层的 Undo Log 提供了回滚未完成事务的能力。
- 检查点机制以异步后台线程将脏页面批量写入新 Chunk，触发条件基于未保存内存阈值，回收策略通过 `unusedAtVersion` 与 `collectPriority` 实现垃圾 Chunk 的自动清理。
- 崩溃恢复依赖双冗余 Store Header 与 Chunk Footer 中的 Fletcher 校验和，从最新完整 Chunk 重建 B-Tree，并利用 Undo Log 回滚未提交事务，从而保证完整性与一致性。
- 压缩与加密是 MVStore 的可选安全与存储优化机制：压缩支持 LZF 与 Deflate 两级，采用机会主义策略确保不引起空间膨胀；加密采用 XTS-AES 模式，密钥生命周期结束后立即清除，防止敏感信息残留。

## 9.10 常见误区

- **误区**：MVStore 采用「隐式日志」就等于没有日志，崩溃会丢掉已提交的事务。
  **为什么**：提交点是一次完整的 Chunk 写入，打开时从最新的完整 Chunk 恢复（`FileStore.java:987`），
  Chunk footer 用 Fletcher-32 校验判断完整性（`Chunk.java:396`）；未提交的事务另有 Undo Log 逆序回滚。
  「隐式」指的是提交标记塞进 Chunk 头尾，而不是没有提交标记。

- **误区**：压缩默认开着，级别越高越划算。
  **为什么**：压缩级别来自配置项（`MVStore.java:260`），默认 0 表示不压缩；开了以后逐页选择
  LZF 或 Deflate（`Page.java:745-757`），压缩比与 CPU 是权衡（级别由 `MVStore.java:1186` 读出，供写入路径选择算法）。

## 9.11 延伸思考

**1. 🟢★ 持久化引擎由 MVMap、Chunk、FileStore 三层组成。请说明每一层各自负责的原子性边界，以及一次提交跨越了哪些边界。**

> 提示：Chunk 是原子写入的基本单元，FileStore 负责字节落盘；提交需要保证「新根指针可见」与「数据已落盘」两件事的顺序。
>
> 回顾：§9.1 MVStore 总体架构 + §9.3 Chunk 文件布局。

**2. 🔵★★ 页面的 `pos` 字段有两种语义：未持久化（0）与已持久化（>1）。请说明为什么需要这个字段，而不是简单地用「是否在文件中存在」判断。**

> 提示：追加写模型下同一逻辑页面可能有多个物理副本；pos 让内存结构指向唯一有效副本，避免恢复时歧义。
>
> 回顾：§9.2 B-Tree 与 Page 结构 + §9.6 MVStore 文件格式详解。

**3. 🔵★★ 检查点与崩溃恢复是两个互补机制。请说明检查点太频繁与太稀疏分别会带来什么后果，以及 H2 用什么信号触发检查点。**

> 提示：频繁检查点增加写放大与 I/O，稀疏则延长恢复时重放的日志长度；触发信号通常与写入量相关而非纯时间。
>
> 回顾：§9.5 检查点 (Checkpoint) + §9.7 恢复机制。

**4. 🟠★★★ 请用文件格式的角度论证：为什么 H2 可以在不引入独立 WAL 的前提下保证崩溃恢复，而某些系统必须依赖 WAL？两者的差别落在哪个数据结构上。**

> 提示：对比「追加式 Chunk 自带校验和与目录表」与「原地更新页 + 预写日志」，恢复所需的信息来源不同。
>
> 回顾：§9.3 Chunk 文件布局 + §9.4 Undo Log 与崩溃安全。

## 9.12 延展阅读

- 文件格式与 Page/Chunk 布局：H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#fileFormat`)
- LIRS 缓存与压缩策略：H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#caching`)
- 持久性已知问题：H2 官方文档《Advanced》(`h2/src/docsrc/html/advanced.html#durability_problems`)
- 本书第6章§6.1-6.3 — B-Tree/CoW/MVCC 算法基础
- 本书第6章§6.8-6.11 — Chunk/LIRS/FreeSpace/MVStore 平衡算法
- 本书第10章《锁实现与并发控制》 — 并发访问与事务隔离

---

<!-- type-index:start -->
本章公开类型的源码范围索引：

- `org.h2.store.fs`：`FakeFileChannel`（`FakeFileChannel.java:19-130`）、`FileBase`（`FileBase.java:19-110`）、`FileBaseDefault`（`FileBaseDefault.java:16-84`）、`FilePath`（`FilePath.java:24-376`）、`FilePathWrapper`（`FilePathWrapper.java:18-188`）、`FileUtils`（`FileUtils.java:33-509`）、`Recorder`
- `org.h2.store.fs.async`：`FilePathAsync`（`FilePathAsync.java:16-44`）
- `org.h2.store.fs.disk`：`FilePathDisk`（`FilePathDisk.java:53-549`）
- `org.h2.store.fs.encrypt`：`FileEncrypt`（`FileEncrypt.java:24-318`）、`FilePathEncrypt`（`FilePathEncrypt.java:21-139`）
- `org.h2.store.fs.mem`：`FilePathMem`（`FilePathMem.java:20-244`）、`FilePathMemLZF`（`FilePathMemLZF.java:11-40`）
- `org.h2.store.fs.niomapped`：`FilePathNioMapped`（`FilePathNioMapped.java:16-44`）
- `org.h2.store.fs.niomem`：`FilePathNioMem`（`FilePathNioMem.java:20-240`）、`FilePathNioMemLZF`（`FilePathNioMemLZF.java:11-54`）
- `org.h2.store.fs.rec`：`FilePathRec`（`FilePathRec.java:18-137`）
- `org.h2.store.fs.retry`：`FilePathRetryOnInterrupt`（`FilePathRetryOnInterrupt.java:17-52`）
- `org.h2.store.fs.split`：`FilePathSplit`（`FilePathSplit.java:25-267`）
- `org.h2.store.fs.zip`：`FilePathZip`（`FilePathZip.java:24-277`）
<!-- type-index:end -->
