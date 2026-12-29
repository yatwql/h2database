# 第10章 锁实现与并发控制

> **本章导读**: 本章分析 H2 的锁机制和并发控制实现，涵盖表级锁的实现细节、事务隔离级别、MVCC 并发控制以及锁超时和死锁检测等实用主题。
> **前置知识**: 第6章§6.3（MVCC 多版本并发控制）；第5章§5.5（事务提交/回滚与 Undo Log）；第7章（SQL 执行流程中的锁获取）
> **章节要点**:
> - 理解 H2 的表级锁实现和锁升级机制
> - 掌握 5 种事务隔离级别的行为差异
> - 熟悉 MVCC 模式下读写不互斥的实现
> - 了解锁超时、死锁检测等实用机制
{{glossary_ref_chapter}}

H2 Database 的 MVStore 引擎实现了多层次的并发控制机制：表级锁、行级 MVCC、CAS 无锁读和文件级锁。共同构成了完整的并发控制体系。

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `org.h2.util` | 49 | 14,408 | Internal utility classes. |
| `org.h2.util.geometry` | 6 | 2,887 | Internal utility classes for GEOMETRY data type. |
| `org.h2.store` | 18 | 2,707 | Storage abstractions and helper classes. |
| `org.h2.util.json` | 20 | 2,214 | Internal utility classes for JSON data type. |
<!-- /generated -->

## 10.1 MVTable 表级锁

**核心文件**: `org/h2/mvstore/db/MVTable.java`

`MVTable` 是 MVStore 存储模式下的表实现。它提供了表级的共享锁（读锁）和排他锁（写锁）机制。该类在模块层面的职责与字段布局详见第4章《核心模块深度解读》4.6 节。

<!-- generated:dep-detail -->

按 `import` 出现次数排序，数值越大耦合越深，重构窗口越窄。

| 来源包 | 目标包 | 次数 |
| --- | --- | --- |
| `org.h2.util` | `org.h2` | 89 |
| `org.h2.util` | `org.h2.util.DateTimeTemplate` | 16 |
| `org.h2.util` | `org.h2.store` | 5 |
| `org.h2.store` | `org.h2` | 59 |
| `org.h2.store` | `org.h2.util` | 1 |
| `org.h2.store` | `org.h2.store.fs` | 1 |
<!-- /generated -->

### 10.1.1 锁状态字段

**图 10-1: 列出 MVTable 三个锁字段的类型与选择理由**

```text
<!-- 围栏 ch10:10-1 -->
<!-- 示意：MVTable 三个锁字段的类型选择与理由 -->
┌──────────────────────┬───────────────────────┬────────────────────────────────────┐
│ 锁字段               │ 类型                  │ 为什么选它                         │
├──────────────────────┼───────────────────────┼────────────────────────────────────┤
│ lockExclusiveSession │ volatile SessionLocal │ 读锁先无锁看一眼排他持有者         │
│ lockSharedSessions   │ ConcurrentHashMap     │ 并发增删；键即持有者，兼作去重集合 │
│ waitingSessions      │ ArrayDeque            │ FIFO 队列，先来先得，防写锁饥饿    │
└──────────────────────┴───────────────────────┴────────────────────────────────────┘

```

三个字段的类型与选择理由如图 10-1 所示。`MVTable.java` 第 114-133 行定义了它们：

```java
// 排他锁持有者 (单个 session)
private volatile SessionLocal lockExclusiveSession;

// 共享锁持有者集合 (多个 session)
private final ConcurrentHashMap<SessionLocal, SessionLocal> lockSharedSessions
        = new ConcurrentHashMap<>();

// 等待锁的队列 (FIFO, 防止饥饿)
private final ArrayDeque<SessionLocal> waitingSessions = new ArrayDeque<>();
```

**三个关键设计点**：

1. **`lockExclusiveSession` 使用 `volatile`**——确保无锁快速读取。在获取读锁时，如果没有排他锁持有者，可以立即返回而无需进入同步块。
2. **`lockSharedSessions` 使用 `ConcurrentHashMap`**——支持并发添加/移除共享锁，且利用它作为 `ConcurrentHashSet`（值为自身）。
3. **`waitingSessions` 使用 FIFO 队列**——防止写锁饥饿。Java 的 `synchronized` 锁是偏向的（biased）。直接使用 `wait/notify` 可能让某些线程长期得不到锁。

```text
<!-- 围栏 ch10:MVTable-5fd85606 -->
┌──────────────────────────────────────────────────────────────────┐
│              MVTable 锁数据结构关系图                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  MVTable 实例                                                    │
│  ┌──────────────────────────────────────────────────────┐        │
│  │                                                      │        │
│  │  ┌──────────────────────────────────────────────┐    │        │
│  │  │ lockExclusiveSession (volatile SessionLocal) │    │        │
│  │  │   ┌─────────┬─────────────────────────┐      │    │        │
│  │  │   │ null    │ 无排他锁持有者          │      │    │        │
│  │  │   │ session │ 单个 session 持有排他锁 │      │    │        │
│  │  │   └─────────┴─────────────────────────┘      │    │        │
│  │  │   → volatile 保证所有线程的可见性            │    │        │
│  │  └──────────────────────────────────────────────┘    │        │
│  │                                                      │        │
│  │  ┌──────────────────────────────────────────────┐    │        │
│  │  │ lockSharedSessions (ConcurrentHashMap)       │    │        │
│  │  │   ┌──────────┐  ┌──────────┐  ┌──────────┐   │    │        │
│  │  │   │ SessionA │  │ SessionB │  │ SessionC │   │    │        │
│  │  │   │     →    │  │     →    │  │     →    │   │    │        │
│  │  │   │ self     │  │ self     │  │ self     │   │    │        │
│  │  │   └──────────┘  └──────────┘  └──────────┘   │    │        │
│  │  │   → 多个 session 可以同时持有共享锁          │    │        │
│  │  │   → ConcurrentHashMap 支持无锁并发添加移除        │        │    │
│  │  │   → 作为 ConcurrentHashSet 使用 (值为自身)   │    │        │
│  │  └──────────────────────────────────────────────┘    │        │
│  │                                                      │        │
│  │  ┌──────────────────────────────────────────────┐    │        │
│  │  │ waitingSessions (ArrayDeque<SessionLocal>)   │    │        │
│  │  │                                              │    │        │
│  │  │  队首 ← [Session_X | Session_Y | Session_Z] → 队尾│        │
│  │  │   (下一个获取锁)    (最后加入的)                  │        │       │
│  │  │                                              │    │        │
│  │  │   → FIFO 队列, 防止写锁饥饿                       │        │     │
│  │  │   → synchronized 块中操作                         │        │     │
│  │  │   → doLock1() 检查自己是否是队首                  │        │       │
│  │  └──────────────────────────────────────────────┘    │        │
│  │                                                      │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  锁获取条件:                                                     │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 读锁成功条件: lockExclusiveSession == null           │        │
│  │             (不需要检查 waitingSessions 或 shared)   │        │
│  │                                                      │        │
│  │ 写锁成功条件: isQueueFirst                           │        │
│  │             && lockExclusiveSession == null          │        │
│  │             && lockSharedSessions.isEmpty()          │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

上面的关系图把三个字段摆在同一个 `MVTable` 实例上：谁持有排他锁、哪些 session 共享锁、谁在队里等。最下面一行给出读锁与写锁各自成立的条件。

### 10.1.2 锁状态机
**图 10-2: 拆解读锁与排他锁各自的取锁路径与超时分支**

![图 10-2: 拆解读锁与排他锁各自的取锁路径与超时分支](assets/diagrams/fig-10-2.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch10:10-2 -->
<!-- 示意：MVTable 读锁与写锁路径（快速路径、FIFO 等待队列、doLock1/doLock2、超时抛错、锁升级） -->
                         │
                    ┌────┴────┐
                    ▼         ▼
            [no exclusive]  [exclusive held]
                    │              │
              ┌─────┘        ┌─────┘
              ▼              ▼
        return false   进入同步块
              │        加入等待队列
              │        doLock1()
              │            │
              │        ┌───┴────┐
              │        ▼        ▼
              │    [超时]    [队列首位 + 无排他]
              │    throw     doLock2()
              │    LOCK_        │
              │    TIMEOUT  putIfAbsent(shared)
              │              return OK
              │
              │
                    WRITE LOCK (排他锁)
                         │
                    ┌────┴────┐
                    ▼         ▼
            [无 shared/excl]  [已被其他 session 持有]
                    │              │
            set exclusive     进入同步块
            session           加入等待队列
              │              doLock1()
              │                  │
              │              ┌───┴────┐
              │              ▼        ▼
              │          [超时]    [队列首位 + 无排他]
              │          throw    doLock2()
              │          LOCK_      │
              │          TIMEOUT  [shared 计数=0]
              │                    │
              │                set exclusive
              │                return OK
              │
              │           [shared 计数>0]
              │           (可能包含自己)
              │                │
              │           ┌────┴────┐
              │           ▼         ▼
              │       [仅自己]   [还有他人]
              │       升级锁     返回 false
              │                 继续等待
```

如图 10-2 所示，`MVTable` 的锁获取路径：读锁与排他锁各判一遍快速条件。进了同步块，就在 `doLock1()`／`doLock2()` 里等待、超时或升级。

### 10.1.3 lock() 方法的快速路径
**图 10-3: 拆解 lock() 的三条快速路径与之后的等待**

```text
<!-- 围栏 ch10:10-3 -->
<!-- 示意：lock() 三条快速路径，以及进 synchronized 之后的等待与 doLock2 -->
┌──────────────────────────────────────────────────────────────────────┐
│ lock(session, lockType)：条件一条条判，判成什么就返回什么            │
├──────────────────────────────────────────────────────────────────────┤
│ 0. lockMode == LOCK_MODE_OFF → registerTableAsUpdated，返回 false    │
│ 1. 读锁且 lockExclusiveSession == null → 返回 false，读不登记共享锁  │
│ 2. lockExclusiveSession == session → 返回 true，排他锁已经在自己手里 │
│ 3. 非排他锁且 lockSharedSessions 已含 session → 返回 true            │
├──────────────────────────────────────────────────────────────────────┤
│ 都不成立 → synchronized(this)                                        │
│   ├─ 再查一次条件 3：等锁期间可能已有人登记                          │
│   ├─ session.setWaitForLock(this)，waitingSessions.addLast(session)  │
│   ├─ doLock1()：队首且无排他持有者时 doLock2() 登记真实锁            │
│   └─ finally：setWaitForLock(null)，waitingSessions.remove(session)  │
│   return false                                                       │
├──────────────────────────────────────────────────────────────────────┤
│ 双重检查的意义：条件 3 在锁外与锁内各查一次，常见情形不进对象锁。    │
└──────────────────────────────────────────────────────────────────────┘

```

```java
// MVTable.java:167-201
public boolean lock(SessionLocal session, int lockType) {
    if (database.getLockMode() == Constants.LOCK_MODE_OFF) {
        session.registerTableAsUpdated(this);
        return false;
    }
    if (lockType == Table.READ_LOCK && lockExclusiveSession == null) {
        return false;    // 快速路径：无排他锁时，读锁立即成功
    }
    if (lockExclusiveSession == session) {
        return true;     // 快速路径：已经持有排他锁
    }
    if (lockType != Table.EXCLUSIVE_LOCK && lockSharedSessions.containsKey(session)) {
        return true;     // 快速路径：已经持有共享锁
    }
    synchronized (this) {
        // 再次检查（双重检查锁定模式）
        // ...
        waitingSessions.addLast(session);
        doLock1(session, lockType);
    }
}
```

**双重检查锁定（Double-checked locking）**：在进入同步块前后都检查条件。这样做是为了在无竞争的情况下避免进入同步块，提高性能。（如图 10-3 所示）

### 10.1.4 doLock1() 的等待循环

```text
<!-- 围栏 ch10:doLock1-ac96766f -->
doLock1() 把「拿不到就等」写成一轮一轮的重试

  每一轮按顺序问四件事：
    1 自己是队首、且没有排他锁持有者 ──▶ doLock2() 真去拿
    2 不是 ──▶ 超时检测开过一次后，每轮 checkDeadlock() 看有没有绕成环
    3 等过了 max ──▶ 抛 LOCK_TIMEOUT_1
    4 其余 ──▶ wait(sleep)，sleep = min(DEADLOCK_CHECK, 剩余超时)
                 取较小值，是为了到时能醒来看一眼死锁

  醒来回到第 1 问；拿不到锁就不退出这个循环
```

`doLock1()` 方法（第 203-246 行）实现了等待-重试循环：

1. 检查当前 session 是否是队列首位，且没有排他锁持有者
2. 如果是，调用 `doLock2()` 尝试获取锁
3. 如果否，检查死锁
4. 检查超时，抛出 `LOCK_TIMEOUT_1` 异常
5. 使用 `wait(sleep)` 进入等待（sleep 时间取 `DEADLOCK_CHECK` 和剩余超时时间的较小值，确保能及时检测死锁）

```java
checkDeadlock = true;  // 只在第一次超时检测后启用死锁检测
// ...
long sleep = Math.min(Constants.DEADLOCK_CHECK, (max - now) / 1_000_000L);
if (sleep == 0) sleep = 1;
wait(sleep);
```

### 10.1.5 unlock() 的唤醒逻辑

```text
<!-- 围栏 ch10:lockExclusiveSession-118cad0a -->
unlock() 先还清自己那一份，再问「还有人在等吗」

  持排他锁的会话退出 ──▶ lockExclusiveSession = null
                         lockSharedSessions.remove(s)
                         开着死锁检测时，再从 EXCLUSIVE_LOCKS 里删掉表名
  持共享锁的会话退出 ──▶ 只从 lockSharedSessions 里摘掉自己

  还有等待者就 notifyAll()，而不是 notify()：同一个监视器上，
  等的可能既有读锁也有写锁，只叫醒一个会挑错人
  被叫醒的都退回 doLock1() 重新判一次条件，条件不成立就接着等
```

```java
// MVTable.java:308-319
    public void unlock(SessionLocal s) {
        if (database != null) {
            int lockType;
            if (lockExclusiveSession == s) {
                lockType = Table.EXCLUSIVE_LOCK;
                lockSharedSessions.remove(s);
                lockExclusiveSession = null;
                if (SysProperties.THREAD_DEADLOCK_DETECTOR) {
                    ArrayList<String> exclusiveLocks = EXCLUSIVE_LOCKS.get();
                    if (exclusiveLocks != null) {
                        exclusiveLocks.remove(getName());
                    }
```

解锁时如果还有等待者，调用 `notifyAll()` 唤醒所有等待线程，而不是 `notify()`，因为可能同时有读锁和写锁等待者需要竞争。

<!-- generated:paths -->

本章源码清单共记录 310 条调用路径（其中可解析 257 条）：按入口→落点去重并剔除异常工厂与纯工具类终点后保留 147 条（剔除 163 条，含重复组合与静态解析中断）；下表按跳数降序列出 20 条，另有 127 条未列。
第10章按跳数降序下表最多列出 20 行，其余 127 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `valueToDuration` · `org/h2/util/JSR310Utils.java:230` | `IntervalQualifier.valueOf` · `org/h2/api/IntervalQualifier.java:87` | 3 | `org/h2/api/IntervalQualifier.java:87` | `IntervalUtils.intervalToAbsolute`（`org/h2/util/JSR310Utils.java:237`） → `ValueInterval.getQualifier`（`org/h2/util/IntervalUtils.java:474`） |
| `copyFiles` · `org/h2/util/IOUtils.java:446` | 静态解析中断于 `String.replace` | 2 | — | `FileUtils.newInputStream`（`org/h2/util/IOUtils.java:447`） |
| `getMetaResultSet` · `org/h2/util/JdbcUtils.java:628` | 静态解析中断于 `String.equalsIgnoreCase` | 2 | — | `SimpleResultSet.addColumn`（`org/h2/util/JdbcUtils.java:698`） |
| `intervalToAbsolute` · `org/h2/util/IntervalUtils.java:472` | `IntervalQualifier.valueOf` · `org/h2/api/IntervalQualifier.java:87` | 2 | `org/h2/api/IntervalQualifier.java:87` | `ValueInterval.getQualifier`（`org/h2/util/IntervalUtils.java:474`） |
| `valueToPeriod` · `org/h2/util/JSR310Utils.java:204` | `ValueInteger.get` · `org/h2/value/ValueInteger.java:62` | 2 | `org/h2/value/ValueInteger.java:62` | `Value.convertToInt`（`org/h2/util/JSR310Utils.java:216`） |
| `valueToPeriod` · `org/h2/util/JSR310Utils.java:204` | `IntervalQualifier.valueOf` · `org/h2/api/IntervalQualifier.java:87` | 2 | `org/h2/api/IntervalQualifier.java:87` | `ValueInterval.getQualifier`（`org/h2/util/JSR310Utils.java:212`） |
| `getDir` · `org/h2/store/FileLister.java:78` | 静态解析中断于 `String.replace` | 2 | — | `FileUtils.toRealPath`（`org/h2/store/FileLister.java:82`） |
| `log` · `org/h2/store/RecoverTester.java:58` | 静态解析中断于 `String.replace` | 2 | — | `FileUtils.size`（`org/h2/store/RecoverTester.java:69`） |
| `openFile` · `org/h2/store/FileStore.java:470` | 静态解析中断于 `String.replace` | 2 | — | `FileUtils.open`（`org/h2/store/FileStore.java:472`） |
| `run` · `org/h2/store/FileLock.java:477` | 静态解析中断于 `String.replace` | 2 | — | `FileUtils.exists`（`org/h2/store/FileLock.java:482`） |
| `stopAutoDelete` · `org/h2/store/FileStore.java:438` | `IOUtils.trace` · `org/h2/util/IOUtils.java:418` | 2 | `org/h2/util/IOUtils.java:418` | `TempFileDeleter.stopAutoDelete`（`org/h2/store/FileStore.java:439`） |
| `jsonObjectAppend` · `org/h2/util/json/JsonConstructorUtils.java:44` | 静态解析中断于 `Integer.toString` | 2 | — | `Value.convertToJson`（`org/h2/util/json/JsonConstructorUtils.java:49`） |
| `addFile` · `org/h2/util/TempFileDeleter.java:42` | `IOUtils.trace` · `org/h2/util/IOUtils.java:418` | 1 | `org/h2/util/IOUtils.java:418` | — |
| `clear` · `org/h2/util/CacheSecondLevel.java:26` | `Cache.clear` · `org/h2/util/Cache.java:25` | 1 | `org/h2/util/Cache.java:25` | — |
| `compareTo` · `org/h2/util/CacheObject.java:76` | `CacheObject.getPos` · `org/h2/util/CacheObject.java:57` | 1 | `org/h2/util/CacheObject.java:57` | — |
| `currentTimestamp` · `org/h2/util/DateTimeUtils.java:143` | `TimeZoneProvider.getTimeZoneOffsetUTC` · `org/h2/util/TimeZoneProvider.java:186` | 1 | `org/h2/util/TimeZoneProvider.java:186` | — |
| `dateAndTimeFromValue` · `org/h2/util/DateTimeUtils.java:479` | `ValueTimestamp.getDateValue` · `org/h2/value/ValueTimestamp.java:98` | 1 | `org/h2/value/ValueTimestamp.java:98` | — |
| `dateAndTimeFromValue` · `org/h2/util/DateTimeUtils.java:479` | `ValueTimestamp.getTimeNanos` · `org/h2/value/ValueTimestamp.java:107` | 1 | `org/h2/value/ValueTimestamp.java:107` | — |
| `dateTimeToValue` · `org/h2/util/DateTimeUtils.java:517` | `Value.getValueType` · `org/h2/value/Value.java:445` | 1 | `org/h2/value/Value.java:445` | — |
| `dateValueFromLocalMillis` · `org/h2/util/LegacyDateTimeUtils.java:127` | `DateTimeUtils.dateValueFromAbsoluteDay` · `org/h2/util/DateTimeUtils.java:902` | 1 | `org/h2/util/DateTimeUtils.java:902` | — |
<!-- /generated -->

### 10.1.6 调试支持

```text
<!-- 围栏 ch10:THREAD_DEADLOCK_DETECTOR-02562f9d -->
开着 THREAD_DEADLOCK_DETECTOR，锁的账记在线程自己身上

  MVTable 用几个静态 DebuggingThreadLocal 各记一样东西：
    WAITING_FOR_LOCK   这个线程正在等哪把锁（表名）
    EXCLUSIVE_LOCKS    它此刻持着哪些表的排他锁
    SHARED_LOCKS       它持着哪些表的共享锁

  lock() 进来登记，unlock() 退出时删掉自己那一条
  死锁检测要打印时，逐个线程读这几条，拼出「谁等谁、谁持谁」

  只在这个 sysprop 打开时才有这些槽位，默认不承担这份开销
```

当 `SysProperties.THREAD_DEADLOCK_DETECTOR` 启用时，MVTable 使用 `DebuggingThreadLocal` 跟踪锁状态：

```java
// MVTable.java:57-59
    public static final DebuggingThreadLocal<String> WAITING_FOR_LOCK;

    /**
```

这些 ThreadLocal 变量使得在死锁发生时可以打印出每个线程的锁等待链，方便调试。

### 10.1.7 共享锁获取流程

当一个 session 请求读锁（共享锁）时，MVTable 的锁获取逻辑根据当前锁的状态采取不同的路径。以下展示了从无锁状态到多个共享锁持有者的完整流程：

```text
<!-- 围栏 ch10:lockExclusiveSession-03a90a16 -->
┌──────────────────────────────────────────────────────────────────┐
│              共享锁获取流程 (多个并发读者)                       │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  初始状态: 无锁                                                  │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ lockExclusiveSession = null                          │        │
│  │ lockSharedSessions = {}                              │        │
│  │ waitingSessions = []                                 │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  读者 A 请求读锁:                                                │
│  lock(A, READ_LOCK)                                              │
│       │                                                          │
│       ▼                                                          │
│  lockExclusiveSession == null? → true                            │
│       │                                                          │
│       └── 快速路径: return false (立即成功)                      │
│                                                                  │
│  读者 B 请求读锁:                                                │
│  lock(B, READ_LOCK)                                              │
│       │                                                          │
│       ▼                                                          │
│  lockExclusiveSession == null? → true                            │
│       │                                                          │
│       └── 快速路径: return false (立即成功)                      │
│                                                                  │
│  状态:                                                           │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ lockExclusiveSession = null                          │        │
│  │ lockSharedSessions = {A, B}                          │        │
│  │ waitingSessions = []                                 │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  写者 C 请求写锁 (此时有共享锁):                                 │
│  lock(C, EXCLUSIVE_LOCK)                                         │
│       │                                                          │
│       ▼                                                          │
│  lockExclusiveSession == null? → true                            │
│  lockExclusiveSession == C? → false                              │
│  lockSharedSessions.containsKey(C)? → false                      │
│       │                                                          │
│       ▼                                                          │
│  synchronized(this) → 进入同步块                                 │
│  waitingSessions.addLast(C)                                      │
│  doLock1(C, EXCLUSIVE_LOCK)                                      │
│       │                                                          │
│       ▼                                                          │
│  waitingSessions.peekFirst() == C? → true                        │
│  lockExclusiveSession == null? → true                            │
│  lockSharedSessions.isEmpty()? → false (有 A 和 B)               │
│       │                                                          │
│       ▼                                                          │
│  wait(DEADLOCK_CHECK) → 阻塞等待                                 │
│                                                                  │
│  读者 D 请求读锁 (写者在等待):                                   │
│  lock(D, READ_LOCK)                                              │
│       │                                                          │
│       ▼                                                          │
│  lockExclusiveSession == null? → true                            │
│       │                                                          │
│       └── 快速路径: return false (因为无排他锁)                  │
│                                                                  │
│  状态:                                                           │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ lockExclusiveSession = null                          │        │
│  │ lockSharedSessions = {A, B, D} (D 插队成功)          │        │
│  │ waitingSessions = [C] (C 在等待)                     │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  注意: 读锁快速路径不检查 waitingSessions!                       │
│  这意味着新的读者可以在写者等待时插队获取读锁                    │
│  这是有意设计的: 读锁不阻塞读锁                                  │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.1.8 排他锁竞争流程
**图 10-4: 追踪写者等待两个读者离场的排他锁时序**

```text
<!-- 围栏 ch10:10-4 -->
<!-- 示意：写者 X 等待两个读者依次离场的排他锁竞争时序 -->
┌──────────────────────────────────────────────────────────────────────┐
│ 写者 X 排他等待，直到最后一个读者离场                                │
├──────────────────────────────────────────────────────────────────────┤
│ 起点  lockSharedSessions = {Session_A, Session_B}                    │
│       lockExclusiveSession = null，waitingSessions = []              │
├──────────────────────────────────────────────────────────────────────┤
│ X：lock(X, EXCLUSIVE_LOCK) → 三条快速路径都不成立                    │
│       → synchronized，waitingSessions.addLast(X)                     │
│       → doLock1：队列第一、无排他锁，但 lockSharedSessions 非空 → 等 │
│ A：releaseLock(A) → remove A → 队列非空 → notifyAll                  │
│       X 醒：队列第一、无排他锁，但 B 还在 → 继续等                   │
│ B：releaseLock(B) → remove B → notifyAll                             │
│       X 醒：三个条件都成立 → doLock2：lockExclusiveSession = X       │
├──────────────────────────────────────────────────────────────────────┤
│ X 出队，lock() 返回 true，此后到来者都进 waitingSessions 排队。      │
└──────────────────────────────────────────────────────────────────────┘

```

写锁（排他锁）的获取比读锁复杂得多。当一个 session 请求排他锁时，它必须等待所有当前持有者（包括共享锁和排他锁）释放，如图 10-4 所示：

```text
<!-- 围栏 ch10:lockSharedSessions-a8baaf7f -->
┌──────────────────────────────────────────────────────────────────┐
│              排他锁竞争流程（写者等待多个读者）                  │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  初始状态: 2 个读者持有共享锁                                    │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ lockSharedSessions = {Session_A, Session_B}          │        │
│  │ lockExclusiveSession = null                          │        │
│  │ waitingSessions = []                                 │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  写者 X 请求排他锁:                                              │
│       │                                                          │
│       ▼                                                          │
│  lock(X, EXCLUSIVE_LOCK)                                         │
│       │                                                          │
│       ├─ 快速路径 1: lockExclusiveSession == null? → true        │
│       │   继续                                                   │
│       ├─ 快速路径 2: lockExclusiveSession == X? → false          │
│       ├─ 快速路径 3: lockSharedSessions.containsKey(X)? → false  │
│       │                                                          │
│       ▼                                                          │
│  synchronized(MVTable.this)                                      │
│       │                                                          │
│       ├─ waitingSessions.addLast(X)                              │
│       │                                                          │
│       ▼                                                          │
│  doLock1(X, EXCLUSIVE_LOCK):                                     │
│       │                                                          │
│       ├─ isQueueFirst(X)? → true                                 │
│       ├─ lockExclusiveSession == null? → true                    │
│       ├─ lockSharedSessions.isEmpty()? → false (A 和 B 还在)     │
│       │         ↓                                                │
│       │  等待解除，阻塞                                          │
│       │                                                          │
│  ... Session_A 释放读锁 ...                                      │
│       │                                                          │
│       ├─ lockSharedSessions.remove(A)                            │
│       ├─ waitingSessions 非空 → notifyAll()                      │
│       │                                                          │
│       ▼                                                          │
│  doLock1(X, EXCLUSIVE_LOCK) 被唤醒:                              │
│       │                                                          │
│       ├─ isQueueFirst(X)? → true                                 │
│       ├─ lockExclusiveSession == null? → true                    │
│       ├─ lockSharedSessions.isEmpty()? → false (B 还在)          │
│       │         ↓                                                │
│       │  继续等待                                                │
│       │                                                          │
│  ... Session_B 释放读锁 ...                                      │
│       │                                                          │
│       ├─ lockSharedSessions.remove(B)                            │
│       ├─ waitingSessions 非空 → notifyAll()                      │
│       │                                                          │
│       ▼                                                          │
│  doLock1(X, EXCLUSIVE_LOCK) 被唤醒:                              │
│       │                                                          │
│       ├─ isQueueFirst(X)? → true                                 │
│       ├─ lockExclusiveSession == null? → true                    │
│       ├─ lockSharedSessions.isEmpty()? → true                    │
│       │         ↓                                                │
│       ├─ doLock2(X, EXCLUSIVE_LOCK):                             │
│       │   ├─ lockExclusiveSession = X                            │
│       │   └─ return OK                                           │
│       │                                                          │
│       ▼                                                          │
│  lock(X) 返回 true → X 持有排他锁                                │
│                                                                  │
│  最终状态:                                                       │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ lockSharedSessions = {}                              │        │
│  │ lockExclusiveSession = Session_X                     │        │
│  │ waitingSessions = []                                 │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.1.9 锁超时处理

> **参考**: H2 官方文档《Advanced》(`h2/src/docsrc/html/advanced.html#transaction_isolation`)
> 说明了锁超时的行为：连接等待锁超时后抛出锁超时异常。

**图 10-5: 拆解 doLock1 的等待循环与超时判定**

```text
<!-- 围栏 ch10:10-5 -->
<!-- 示意：doLock1 的等待循环与锁超时的判定 -->
┌────────────────────────────────────────────────────────────────────────┐
│ doLock1() 的等待循环：每次只睡一小段，醒来重判，超时就抛               │
├────────────────────────────────────────────────────────────────────────┤
│ while true:                                                            │
│     ├─ 队首且无排他持有者 → doLock2()，成功就返回                      │
│     ├─ 第一轮后开始查死锁：checkDeadlock() 有环 → 抛 DEADLOCK_1        │
│     ├─ max 未定 → max = now + session.getLockTimeout()                 │
│     ├─ now - max >= 0 → 抛 LOCK_TIMEOUT_1，事务回滚                    │
│     └─ sleep = min(DEADLOCK_CHECK, 剩余毫秒)，wait(sleep)              │
├────────────────────────────────────────────────────────────────────────┤
│ timeout 默认取 Constants.INITIAL_LOCK_TIMEOUT（2000 ms），按会话可改； │
│ 睡眠上限是 DEADLOCK_CHECK，为的是早点发现死锁而不是睡满整个超时。      │
└────────────────────────────────────────────────────────────────────────┘

```

MVTable 的锁等待支持超时机制。每个数据库连接可以设置锁超时时间（默认 `Constants.INITIAL_LOCK_TIMEOUT`，即 2000ms）。当 session 在等待队列中超过超时时间仍未获取到锁时，会抛出超时异常，如图 10-5 所示：

```text
<!-- 围栏 ch10:doLock1-732b32ab -->
┌─────────────────────────────────────────────────────────────────────┐
│              锁超时处理流程                                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  doLock1(session, lockType):                                        │
│       │                                                             │
│       ▼                                                             │
│  计算开始时间: start = System.nanoTime()                            │
│       │                                                             │
│       ▼                                                             │
│  循环开始:                                                          │
│  ┌───────────────────────────────────────────────────────┐          │
│  │                                                       │          │
│  │  checkDeadlock = (iteration > threshold)?             │          │
│  │  isQueueFirst = waitingSessions.peekFirst() == session│          │
│  │  noExclusive = (lockExclusiveSession == null)         │          │
│  │  noShared = lockSharedSessions.isEmpty()              │          │
│  │                                                       │          │
│  │  isQueueFirst && noExclusive && (noShared || upgrade)?│          │
│  │       ├── 是 → doLock2(session, lockType) → return    │          │
│  │       └── 否 → 继续等待                               │          │
│  │                                                       │          │
│  │  now = System.nanoTime()                              │          │
│  │  remaining = lockTimeout - (now - start)              │          │
│  │                                                       │          │
│  │  remaining <= 0?                                      │          │
│  │       ├── 是 → throw LOCK_TIMEOUT_1                   │          │
│  │       └── 否 → sleep = min(DEADLOCK_CHECK, remaining) │          │
│  │              wait(sleep) → 被 notifyAll() 唤醒        │          │
│  │              └── 回到循环开始                         │          │
│  └───────────────────────────────────────────────────────┘          │
│                                                                     │
│  超时异常信息:                                                      │
│  ┌──────────────────────────────────────────────────────┐           │
│  │ DbException.get(ErrorCode.LOCK_TIMEOUT_1,            │           │
│  │     "Table \"TABLE_NAME\" cannot be locked.          │           │
│  │      Waiting for ...");                              │           │
│  │                                                      │           │
│  │ 该异常会被上层事务管理代码捕获, 触发事务回滚         │           │
│  │ 事务回滚后释放所有已持有的锁                         │           │
│  └──────────────────────────────────────────────────────┘           │
│                                                                     │
│  超时 vs 死锁:                                                      │
│  ┌──────────────────────────────────────────────────────┐           │
│  │ 场景              │ 检测方式            │ 异常类型   │           │
│  ├──────────────────────────────────────────────────────┤           │
│  │ 正常锁竞争 (写者   │超时检测            │LOCK_TIMEOUT│           │
│  │ 等待长时间事务)    │                     │           │           │
│  ├──────────────────────────────────────────────────────┤           │
│  │ 死锁 (循环等待)    │ DFS 死锁检测         │ DEADLOCK │           │
│  │                   │ (checkDeadlock=true) │           │           │
│  └──────────────────────────────────────────────────────┘           │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```
### 10.1.10 锁升级流程 (共享锁 → 排他锁)
**图 10-6: 描绘同一 session 把共享锁升级为排他锁**

```text
<!-- 围栏 ch10:10-6 -->
<!-- 示意：同一 session 从共享锁升级为排他锁的过程 -->
┌─────────────────────────────────────────────────────────────────────────────────┐
│ 锁升级：共享 → 排他（doLock2 的 EXCLUSIVE_LOCK 分支）                           │
├─────────────────────────────────────────────────────────────────────────────────┤
│ 升级前  lockSharedSessions = {X}，lockExclusiveSession = null                   │
│ X：lock(X, EXCLUSIVE_LOCK) → 走到 doLock1 → doLock2                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│ doLock2 看 lockSharedSessions 的大小                                            │
│    ├─ 为 0       → 直接登记排他锁                                               │
│    ├─ 为 1 且就是 X 自己 → 记为升级，登记排他锁，不再重复登记持有者             │
│    └─ 还有别的持有者 → 返回 false，回到 doLock1 继续等                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│ 升级后  lockExclusiveSession = X；lockSharedSessions 里那条等 unlock 时一并清掉 │
├─────────────────────────────────────────────────────────────────────────────────┤
│ 先持共享锁再升级而不是重取：升级期间一直握着读锁，不会中途被写者插队。          │
└─────────────────────────────────────────────────────────────────────────────────┘

```

MVTable 支持锁升级。同一个 session 可以从共享锁升级为排他锁，而不需要先释放共享锁再重新获取。这在 `doLock2()` 中实现，如图 10-6 所示：

```text
<!-- 围栏 ch10:Session_A-2c08ee7c -->
┌──────────────────────────────────────────────────────────────────┐
│              锁升级流程 (共享锁 → 排他锁)                        │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  场景: Session_A 持有共享锁,现在需要排他锁（例如SELECTFORUPDATE）│
│                                                                  │
│  lock(A, EXCLUSIVE_LOCK)                                         │
│       │                                                          │
│       ▼                                                          │
│  快速路径:                                                       │
│  lockExclusiveSession == A? → false (当前不是排他持有者)         │
│  lockSharedSessions.containsKey(A)? → true (但 A 是共享持有者)   │
│       │                                                          │
│       ▼                                                          │
│  synchronized(this)                                              │
│       │                                                          │
│       ├─ 此时 lockSharedSessions = {A, Session_B}                │
│       ├─ waitingSessions.addLast(A)                              │
│       │                                                          │
│       ▼                                                          │
│  doLock1(A, EXCLUSIVE_LOCK):                                     │
│       │                                                          │
│       ├─ isQueueFirst(A)? → true                                 │
│       ├─ lockExclusiveSession == null? → true                    │
│       ├─ lockSharedSessions.isEmpty()? → false (有 A 和 B)       │
│       │         ↓                                                │
│       │  lockSharedSessions.size() == 1?                         │
│       │  (即: 仅剩 A 自己持有共享锁)                             │
│       │      ├─ 是 → 可以升级!                                   │
│       │      │   ├─ 移除自己的共享锁                             │
│       │      │   ├─ lockExclusiveSession = A                     │
│       │      │   └─ return OK                                    │
│       │      │                                                   │
│       │      └─ 否 → 还有其他人持有共享锁                        │
│       │          ├─ wait() → 等待 B 释放                         │
│       │          └─ B 释放后, 再次尝试                           │
│       │                                                          │
│       ▼                                                          │
│  lock(A) 返回 true → A 持有排他锁                                │
│                                                                  │
│  对比: 非升级场景 (Session_C 排他锁+已是排他持有者):             │
│  lock(C, EXCLUSIVE_LOCK):                                        │
│  lockExclusiveSession == C? → true                               │
│       └── 快速路径: return true (可重入)                         │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
## 10.2 TransactionMap 行级 MVCC

**核心文件**: `org/h2/mvstore/tx/TransactionMap.java`, `mvstore/tx/TxDecisionMaker.java`。（如图 10-7 所示）

`TransactionMap` 是 `MVMap` 的事务性包装器。它提供了基于 MVCC 的行级并发控制。它通过 `VersionedValue` 为每个键值对维护多个版本。`VersionedValue` 即带版本标记的值记录。
记录某个键在某一版本上的值与提交状态。快照隔离（Snapshot Isolation——事务开始时的数据快照作为整个事务期间的一致读视图，
写入时采用 first-committer-wins 策略解决冲突）。版本链在 `MVStore` 内的持久化形态（undo log 的写入与提交时的一次性落盘）详见第9章《持久化引擎深度解析》9.4 节。

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `StringUtils` | 1,414 | 44 | A few String-related utility functions. |
| `DateTimeUtils` | 1,170 | 41 | This utility class contains time conversion functions. |
| `DateTimeTemplate` | 858 | 3 | Date-time template. |
| `IntervalUtils` | 856 | 12 | This utility class contains interval conversion functions. |
| `Utils` | 831 | 31 | This utility class contains miscellaneous functions. |
| `JdbcUtils` | 784 | 14 | This is a utility class with JDBC helper functions. |
<!-- /generated -->

### 10.2.1 VersionedValue 结构

**图 10-7: 拆解 VersionedValue 的 operationId 位域**

```text
<!-- 围栏 ch10:10-7 -->
<!-- 示意：VersionedValue 中 operationId 的位域与提交状态 -->
┌──────────────────────────────────────────────────────────────────────┐
│ VersionedValue：一个值加一个 operationId，operationId 编码了提交状态 │
├──────────────────────────────────────────────────────────────────────┤
│ operationId 位域（高位到低位）                                       │
│   ┌──────────────┬────────────────────────────┬──────────┐           │
│   │ 提交位       │ 事务 id                    │ 序号     │           │
│   └──────────────┴────────────────────────────┴──────────┘           │
│   提交位 = 1  值已提交，version = 提交时的版本                       │
│   提交位 = 0  值未提交，只有写入者自己看得到                         │
├──────────────────────────────────────────────────────────────────────┤
│ VersionedValueUncommitted 多存了旧值：回滚时把旧值写回               │
│   └─ 提交后转成 VersionedValue，旧值被丢掉                           │
├──────────────────────────────────────────────────────────────────────┤
│ 写入者用同样的 operationId 比较先后：相同就是同一个事务的同一次写。  │
└──────────────────────────────────────────────────────────────────────┘

```

每个 MVMap 的值是一个 `VersionedValue<V>`，包含：

VersionedValue<V>:
  operationId: long    ← 编码 (transactionId << 38 | logId)
  value: V             ← 当前值 (null 表示已删除)
  committedValue: V    ← 提交前的值 (用于回滚和空读)

`operationId` 的高 26 位是事务 ID，低 38 位是该事务内的操作序号。当 `operationId == NO_OPERATION_ID` 时，表示该记录是已提交的稳定版本。

```text
<!-- 围栏 ch10:VersionedValue-23db8a44 -->
┌──────────────────────────────────────────────────────────────────┐
│              VersionedValue 结构与 operationId 编码              │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  VersionedValue<V> (包级私有, 不可变)                            │
│  ┌────────────────────────────────────────────────────────┐      │
│  │                                                        │      │
│  │  operationId (long)                                    │      │
│  │  ┌───────────────────────┬──────────────────────────┐  │      │
│  │  │ transactionId (26位)  │     logId (38位)         │  │      │
│  │  │ 范围: 0 ~ 67,108,863  │ 范围: 0 ~ 274,877,906,943│  │      │
│  │  │ 最大约 6700 万并发事务│ 每事务约 2750 亿操作     │  │      │
│  │  └───────────────────────┴──────────────────────────┘  │      │
│  │                                                        │      │
│  │  NO_OPERATION_ID = 0 (或负数) ← 表示已提交的稳定版本   │      │
│  │                                                        │      │
│  │  value (V)                                             │      │
│  │    ├── 当前值 (最新的写入)                             │      │
│  │    └── null 表示该键已被删除                           │      │
│  │                                                        │      │
│  │  committedValue (V)                                    │      │
│  │    ├── 最后一次提交前的值                              │      │
│  │    ├── 用于事务回滚: 恢复到此值                        │      │
│  │    └── 用于空读: 其他事务看到 committedValue 而非 value│      │
│  │                                                        │      │
│  └────────────────────────────────────────────────────────┘      │
│                                                                  │
│  状态转换:                                                       │
│                                                                  │
│  ┌────────────────────────────────────────────────────────┐      │
│  │ 写入时:                                                │      │
│  │  VersionedValue(operationId = tx << 38 | logId,        │      │
│  │                  value = newValue,                     │      │
│  │                  committedValue = oldCommittedValue)   │      │
│  │                                                        │      │
│  │ 提交时 (CommitDecisionMaker):                          │      │
│  │  VersionedValue(operationId = NO_OPERATION_ID,         │      │
│  │                  value = currentValue,                 │      │
│  │                  committedValue = null)                │      │
│  │  → operationId 被清除, 表示已提交                      │      │
│  │  → committedValue 不再需要, 设为 null                  │      │
│  │                                                        │      │
│  │ 回滚时 (RollbackDecisionMaker):                        │      │
│  │  恢复到 undo log 中记录的旧 VersionedValue             │      │
│  └────────────────────────────────────────────────────────┘      │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

<!-- generated:types-2 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `EWKTUtils` | 888 | 7 | EWKT format support for GEOMETRY data type. |
| `EWKBUtils` | 566 | 5 | EWKB format support for GEOMETRY data type. |
| `JTSUtils` | 488 | 4 | Utilities for Geometry data type from JTS library. |
| `GeometryUtils` | 480 | 3 | Utilities for GEOMETRY data type. |
| `GeoJsonUtils` | 455 | 2 | GeoJson format support for GEOMETRY data type. |
<!-- /generated -->

### 10.2.2 快照隔离 (Snapshot Isolation)
**图 10-8: 对比快照隔离下读者取值与写者判冲突**

```text
<!-- 围栏 ch10:10-8 -->
<!-- 示意：快照隔离下读者按快照版本取值、写者按版本链判冲突 -->
┌────────────────────────────────────────────────────────────┐
│ 快照隔离：读看到的是事务开始时的版本，写先查冲突           │
├────────────────────────────────────────────────────────────┤
│ 版本链（key 为 k）                                         │
│   v50  值 B，operationId 已提交                            │
│   v40  值 A，operationId 已提交                            │
│   v30  值 旧，已被回收                                     │
├────────────────────────────────────────────────────────────┤
│ 读者：快照 version = 40                                    │
│   沿链找第一个 version <= 40 的已提交值 → B 不可见，读到 A │
│ 写者：要写 k                                               │
│   ├─ 链上第一个值 version > 自己的快照 → 有人先提交了      │
│   │     └─ 抛并发更新异常，事务回滚                        │
│   └─ 没有更新的提交值 → 追加一个未提交版本，提交时置提交位 │
└────────────────────────────────────────────────────────────┘

```

`TransactionMap.getFromSnapshot()`（第 462-509 行）根据隔离级别选择不同的数据可见性策略。如图 10-8 所示：

```text
<!-- 围栏 ch10:VersionedValue-eaa31970 -->
┌──────────────────────────────────────────────────┐
│  行级数据可见性判断                              │
├──────────────────────────────────────────────────┤
│                                                  │
│  读取键 K 的值 V                                 │
│       │                                          │
│       ▼                                          │
│  map.get(root, K) → VersionedValue               │
│       │                                          │
│       ▼                                          │
│  operationId == NO_OPERATION_ID?                 │
│       ├── yes → 已提交，直接返回getCurrentValue()│
│       └── no → 属于某事务                        │
│                  │                               │
│                  ▼                               │
│  transactionId == 当前事务?                      │
│       ├── yes → 可见 (自己的修改)                │
│       └── no → 检查 committingTransactions       │
│                    │                             │
│                    ▼                             │
│  在 committingTransactions 中?                   │
│       ├── yes → 已提交，返回 getCurrentValue()   │
│       └── no → 未提交，返回 getCommittedValue()  │
│                  (空读)                          │
│                                                  │
└──────────────────────────────────────────────────┘
```
### 10.2.3 useSnapshot() 无锁快照
**图 10-9: 展示 useSnapshot() 把根页与提交位集成对的过程**

```text
<!-- 围栏 ch10:10-9 -->
<!-- 示意：useSnapshot() 重读到根页与提交位集成对的过程 -->
┌────────────────────────────────────────────────────────────────────┐
│ useSnapshot()：把根页与提交流水位集读成同一时刻的一对              │
├────────────────────────────────────────────────────────────────────┤
│ holder = store.committingTransactions                              │
│ committingTransactions = holder.get()                              │
│ loop:                                                              │
│     prev = committingTransactions                                  │
│     root = map.getRoot()                     读根页                │
│     committingTransactions = holder.get()    再读提交位集          │
│     ├─ 两次读到同一个 VersionedBitSet → 成对交给 snapshotConsumer  │
│     └─ 中途被换过 → 扔掉重来                                       │
├────────────────────────────────────────────────────────────────────┤
│ 可行之处：提交位集是整体替换的，没换过就说明根页与它属于同一时刻； │
│ 全程不加锁，只靠重读，读路径因此不阻塞写入。                       │
└────────────────────────────────────────────────────────────────────┘

```

`useSnapshot()`（第 560-576 行）是 MVCC 的核心。它使用了一种"忙等"协方差法来获取一致性的快照，如图 10-9 所示：

```java
<R> R useSnapshot(BiFunction<RootReference<K,VersionedValue<V>>, long[], R> snapshotConsumer) {
    AtomicReference<VersionedBitSet> holder = transaction.store.committingTransactions;
    VersionedBitSet committingTransactions = holder.get();
    while (true) {
        VersionedBitSet prevCommittingTransactions = committingTransactions;
        RootReference<K, VersionedValue<V>> root = map.getRoot();
        committingTransactions = holder.get();
        if (committingTransactions == prevCommittingTransactions) {
            return snapshotConsumer.apply(root, committingTransactions.bits);
        }
    }
}
```

这个循环的目的是获取**逻辑一致**的快照——`root`（B-Tree 根引用）和 `committingTransactions`（正在提交的事务集合）必须在同一时刻捕获。因为这两个变量是独立变化的，所以需要循环等待"沉默期"。

### 10.2.4 写入冲突检测 (TxDecisionMaker)

```text
<!-- 围栏 ch10:existingValue-ec70bf40 -->
decide() 把链上已存在的值与要写的新值比一次，六种情形六种答

  existingValue 为空，或 operationId 是 NO_OPERATION_ID
        ──▶ 这一格还空着或已提交：logAndDecideToPut()，直接写
  持有者就是本事务       ──▶ 同上，覆盖自己刚写的
  持有者正在提交         ──▶ 当作已提交，取 currentValue 再写
  持有者是别的未提交事务 ──▶ ABORT，并记下阻塞自己的事务
  是重复写入的残留       ──▶ 覆盖
  其余（阻塞事务已关闭） ──▶ REPEAT，交给上层重试

  set() 把它包进 do-while：ABORT 且 waitFor() 等到阻塞事务结束，就重置决策器
  再试一次；等到超时才抛 ERROR_TRANSACTION_LOCKED
```

**核心文件**: `org/h2/mvstore/tx/TxDecisionMaker.java`

`TxDecisionMaker.decide()` 方法（第 73-116 行）是写入冲突检测的核心：

```java
public Decision decide(VersionedValue<V> existingValue, VersionedValue<V> providedValue) {
    if (existingValue == null || existingValue.getOperationId() == NO_OPERATION_ID) {
        // 情况 1: 条目不存在或已提交 → 可以直接写入
        return logAndDecideToPut(existingValue, committedValue);
    }

    int blockingId = TransactionStore.getTransactionId(existingValue.getOperationId());

    if (isThisTransaction(blockingId)) {
        // 情况 2: 同一条事务的修改 → 覆盖写入（通常不会发生，因为是 append）
        return logAndDecideToPut(existingValue, committedValue);
    }

    if (isCommitted(blockingId)) {
        // 情况 3: 正被标识为已提交的事务 → 视为已提交
        return logAndDecideToPut(currentValue, committedValue);
    }

    if (getBlockingTransaction() != null) {
        // 情况 4: 其他未提交事务持有 → ABORT + 等待
        return Decision.ABORT;
    }

    if (isRepeatedOperation(id)) {
        // 情况 5: 不完整关闭的残留 → 覆盖
        return logAndDecideToPut(committedValue, committedValue);
    }

    // 情况 6: 阻塞事务已关闭 → REPEAT 重试
    return Decision.REPEAT;
}
```

写入冲突发生时，`TransactionMap.set()`（第 355-390 行）的处理逻辑：

```java
private V set(Object key, TxDecisionMaker<K,V> decisionMaker, int timeoutMillis) {
    do {
        result = map.operate(k, null, decisionMaker);  // 尝试原子操作
        blockingTransaction = decisionMaker.getBlockingTransaction();

        if (decision != Decision.ABORT || blockingTransaction == null) {
            return result.getCurrentValue();            // 成功或非阻塞失败
        }

        decisionMaker.reset();
    } while (transaction.waitFor(blockingTransaction, mapName, key, timeoutMillis));
    // 超时 → 抛出异常
    throw DataUtils.newMVStoreException(ERROR_TRANSACTION_LOCKED, ...);
}
```

这种 `do-while` 重试模式允许在等待阻塞事务完成后自动重试，而不需要客户端处理重试逻辑。

### 10.2.5 Undo Log 的写前记录

```text
<!-- 围栏 ch10:logAndDecideToPut-7af227a2 -->
写入之前先把旧值记进 undo log，回滚才有东西可退

  logAndDecideToPut(valueToLog, lastValue) 做三件事：
    1 undoKey = transaction.log(mapId, key, valueToLog)
      要写的值与旧值一起记进本事务的 undo log map
    2 this.lastValue = lastValue
    3 返回 setDecision(PUT)，B-Tree 这才真正落这一笔

  先记账再改树：树上一旦有了新值，undo log 里已经躺着它原来是什么
  TransactionStore 就凭这些记录，把每个键恢复回写入之前的值
```

在 `TxDecisionMaker.logAndDecideToPut()` 中。写入数据前必须先记录 undo 日志：

```java
// TxDecisionMaker.java:162-166
    MVMap.Decision logAndDecideToPut(VersionedValue<V> valueToLog, V lastValue) {
        undoKey = transaction.log(mapId, key, valueToLog);
        this.lastValue = lastValue;
        return setDecision(MVMap.Decision.PUT);
    }
```

`TransactionStore` 因此能在回滚时恢复每个键的旧值。

### 10.2.6 useSnapshot() 原子对捕获

`useSnapshot()` 方法的核心挑战是两个独立变化的变量。一个是 B-Tree 的根引用（`RootReference`）。另一个是 `committingTransactions` BitSet。要获得逻辑一致的快照，必须在同一时刻捕获它们。MVStore 通过循环检测"版本静止期"来实现：

```text
<!-- 围栏 ch10:useSnapshot-20de9003 -->
┌──────────────────────────────────────────────────────────────────┐
│              useSnapshot() 原子对捕获机制                        │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Thread A (调用 useSnapshot):     Thread B (提交事务):           │
│                                    │                             │
│  v1 = cTx.get() → {}               │                             │
│       │                            │                             │
│       │                            │ flip(tx5, true)             │
│       │                            │ cTx → {5} (version++)       │
│       │                            │                             │
│  root = map.getRoot() → R5         │                             │
│       │                            │                             │
│       │                            │ root = map.getRoot() → R6   │
│       │                            │                             │
│  v2 = cTx.get() → {5}             │                              │
│       │                            │                             │
│  v1 != v2? → true                  │                             │
│  (检测到变化, 重新尝试!)            │                            │
│       │                            │                             │
│  ─── 重新循环 ───                   │                            │
│       │                            │                             │
│  v1 = cTx.get() → {5}             │                              │
│       │                            │                             │
│       │                            │ flip(tx5, false)            │
│       │                            │ cTx → {} (version++)        │
│       │                            │                             │
│  root = map.getRoot() → R6         │                             │
│       │                            │                             │
│  v2 = cTx.get() → {}              │                              │
│       │                            │                             │
│  v1 != v2? → true                  │                             │
│  (又变了, 再试!)                    │                            │
│       │                            │                             │
│  ─── 重新循环 ───                   │                            │
│       │                            │                             │
│  v1 = cTx.get() → {}              │                              │
│  root = map.getRoot() → R6         │                             │
│  v2 = cTx.get() → {}              │                              │
│       │                            │                             │
│  v1 == v2? → true!                │                              │
│       │                            │                             │
│       ▼                            │                             │
│  返回: (R6, {})  ← 逻辑一致!      │                              │
│                                                                  │
│  关键洞察:                                                       │
│  由于 root 和 cTx 在不同时间更新, 无法一次捕获两者               │
│  但 cTx 的变化比 root 频繁 (每次 commit 都变)                    │
│  当 cTx 在捕获期间不变时, root 也一定是静止的                    │
│  → 循环直到 cTx 版本不变                                         │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.2.7 TxDecisionMaker.decide() 完整决策流程
**图 10-10: 梳理 decide() 对链上已有更新的四种决定**

```text
<!-- 围栏 ch10:10-10 -->
<!-- 示意：TxDecisionMaker.decide() 对链上已有更新的四种决定 -->
┌──────────────────────────────────────────────────────────────────────────────┐
│ decide(existingValue, providedValue)：链上已有值时怎么定                     │
├──────────────────────────────────────────────────────────────────────────────┤
│ 1. existingValue == null → PUT，首次写入                                     │
│ 2. operationId == NO_OPERATION_ID → 值已提交 → PUT，旧值取快照值             │
│ 3. 同一个事务的未提交值 → PUT，覆盖自己的写，旧值仍是快照值                  │
│ 4. 别的事务的未提交值 → getBlockingTransaction() 非空 → 冲突，抛并发更新异常 │
│ 5. 正在提交的事务的值 → 拿它的已提交值 PUT，                                 │
│    提交中途失败时由根页版本变化兜住，后面的写会重试                          │
├──────────────────────────────────────────────────────────────────────────────┤
│ 冲突不是立刻回滚，而是把 blocking 事务记下来，由外层决定是等还是报错。       │
└──────────────────────────────────────────────────────────────────────────────┘

```

`TxDecisionMaker.decide()` 是 MVCC 写入冲突检测的核心方法。它根据现有值的状态决定是否允许写入。以下流程图展示了所有可能的分支，如图 10-10 所示：

```text
<!-- 围栏 ch10:TxDecisionMaker-c1f38097 -->
┌──────────────────────────────────────────────────────────────────┐
│           TxDecisionMaker.decide() 完整决策树                    │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  decide(existingValue, providedValue)                            │
│       │                                                          │
│       ▼                                                          │
│  existingValue == null OR                                        │
│  existingValue.getOperationId() == NO_OPERATION_ID?              │
│       │                                                          │
│       ├── YES → 情况 1: 条目不存在或已提交                       │
│       │   └── logAndDecideToPut(existingValue, committedValue)   │
│       │       └── return Decision.PUT                            │
│       │                                                          │
│       └── NO → 存在未提交的修改                                  │
│                  │                                               │
│                  ▼                                               │
│           blockingId = getTransactionId(opId)                    │
│                  │                                               │
│           isThisTransaction(blockingId)?                         │
│                  │                                               │
│           ├── YES → 情况 2: 自己修改的                           │
│           │   └── logAndDecideToPut(...) → PUT                   │
│           │                                                      │
│           └── NO → 其他事务的修改                                │
│                  │                                               │
│           isCommitted(blockingId)?                               │
│                  │                                               │
│           ├── YES → 情况 3: 阻塞事务已提交                       │
│           │   └── logAndDecideToPut(currentValue, committedValue)│
│           │       └── return Decision.PUT                        │
│           │                                                      │
│           └── NO → 阻塞事务未提交                                │
│                  │                                               │
│           getBlockingTransaction() != null?                      │
│                  │                                               │
│           ├── YES → 情况 4: 另一个活动事务持有                   │
│           │   └── return Decision.ABORT                          │
│           │       (set() 方法将 waitFor 和重试)                  │
│           │                                                      │
│           └── NO → 阻塞事务信息未知                              │
│                  │                                               │
│           isRepeatedOperation(id)?                               │
│                  │                                               │
│           ├── YES → 情况 5: 不完整关闭残留                       │
│           │   └──logAndDecideToPut(committedValue,committedValue)│
│           │       └── return Decision.PUT                        │
│           │                                                      │
│           └── NO → 情况 6: 阻塞事务已关闭                        │
│               └── return Decision.REPEAT                         │
│                   (set() 会立即重试操作)                         │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

<!-- generated:api -->

本章范围内共 607 个公开入口，分布在 86 个类型或函数中（全章 89 个单元，其中 3 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §10.8.3。

- `StringUtils.addAsterisk()` — `org/h2/util/StringUtils.java:283`
- `StringUtils.appendHex()` — `org/h2/util/StringUtils.java:1277`
- `StringUtils.appendToLength()` — `org/h2/util/StringUtils.java:1360`
- `StringUtils.appendTwoDigits()` — `org/h2/util/StringUtils.java:1327`
- `StringUtils.appendZeroPadded()` — `org/h2/util/StringUtils.java:1342`
- `StringUtils.arrayCombine()` — `org/h2/util/StringUtils.java:525`
<!-- /generated -->

## 10.3 死锁检测算法

**核心文件**: `org/h2/mvstore/db/MVTable.java` 第 866-912 行。（如图 10-11 所示）

MVTable 使用 DFS（深度优先搜索）检测表级锁死锁。死锁检测在 `doLock1()` 的等待循环中触发，并且在第一次超时检测后开始。

<!-- generated:type-list -->

公开入口数列与 §10.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `org.h2.util` | 48 | 0 | 0 | 375 |
| `org.h2.util.geometry` | 5 | 0 | 0 | 21 |
| `org.h2.store` | 17 | 0 | 0 | 104 |
| `org.h2.util.json` | 19 | 0 | 0 | 107 |
<!-- /generated -->

### 10.3.1 算法原理

**图 10-11: 追踪 DFS 死锁找环**

```text
<!-- 围栏 ch10:10-11 -->
<!-- 示意：checkDeadlock 沿锁等待关系做 DFS 找环 -->
┌───────────────────────────────────────────────────────────────────┐
│ checkDeadlock()：沿锁等待关系做深度优先搜索，回到自己就是环       │
├───────────────────────────────────────────────────────────────────┤
│ checkDeadlock(session, clash, visited)                            │
│   ├─ 记下本次冲突的锁持有者 clash，加入等待链                     │
│   ├─ visited 里已经出现过 → 说明绕回来了，返回环上的 session 列表 │
│   ├─ 对每个持有我需要的那把锁的 session：                         │
│   │     └─ 递归 checkDeadlock(持有者, session, visited)           │
│   └─ 没有环 → 返回 null，继续正常等待                             │
├───────────────────────────────────────────────────────────────────┤
│ 发现环：getDeadlockDetails() 拼出等待链，抛死锁异常               │
│   → 环上的事务回滚，锁释放，其余等待者被唤醒                      │
└───────────────────────────────────────────────────────────────────┘

```

```java
public ArrayList<SessionLocal> checkDeadlock(SessionLocal session,
        SessionLocal clash, Set<SessionLocal> visited) {
    synchronized (getClass()) {
        if (clash == null) { clash = session; visited = new HashSet<>(); }
        else if (clash == session) return new ArrayList<>(0);   // 找到环！
        else if (visited.contains(session)) return null;         // 有环但别人发现了
        visited.add(session);
        // 检查所有共享锁持有者的等待链
        for (SessionLocal s : lockSharedSessions.keySet()) {
            Table t = s.getWaitForLock();
            if (t != null) {
                ArrayList<SessionLocal> error = t.checkDeadlock(s, clash, visited);
                if (error != null) { error.add(session); return error; }
            }
        }
        // 检查排他锁持有者
        if (error == null && lockExclusiveSession != null) {
            Table t = lockExclusiveSession.getWaitForLock();
            if (t != null) {
                error = t.checkDeadlock(lockExclusiveSession, clash, visited);
                if (error != null) error.add(session);
            }
        }
        return error;
    }
}
```
```text
<!-- 围栏 ch10:DFS-802d10d9 -->
┌──────────────────────────────────────────────────────────────────────┐
│              DFS 死锁检测算法 — checkDeadlock() 执行流程             │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  checkDeadlock(session, clash, visited)                              │
│       │                                                              │
│       ▼                                                              │
│  synchronized(MVTable.class)                                         │
│       │                                                              │
│       ├── clash == null?                                             │
│       │   └── 是 → 初始化: clash = session, visited = {}             │
│       │                                                              │
│       ├── clash == session? (找到环?)                                │
│       │   ├── 是 → return new ArrayList<>(0)  ← 环已发现!            │
│       │   └── 否 → 继续                                              │
│       │                                                              │
│       ├── visited.contains(session)? (重复访问?)                     │
│       │   ├── 是 → return null  ← 别人会发现这个环                   │
│       │   └── 否 → visited.add(session)                              │
│       │                                                              │
│       ▼                                                              │
│  遍历 lockSharedSessions (当前表的所有共享锁持有者)                  │
│       │                                                              │
│       ├── for each SessionLocal s:                                   │
│       │   ├── t = s.getWaitForLock()  ← s 在等待哪张表?              │
│       │   │                                                          │
│       │   ├── t != null?                                             │
│       │   │   ├── 是 → error = t.checkDeadlock(s, clash, visited)    │
│       │   │   │         → 递归到 s 正在等待的表                      │
│       │   │   │         → 从 s 继续探索等待链                        │
│       │   │   │                                                      │
│       │   │   │   ├── error != null → 收到死锁路径                   │
│       │   │   │   │   ├── error.add(session) ← 追加当前 session      │
│       │   │   │   │   └── return error                               │
│       │   │   │   │                                                  │
│       │   │   │   └── error == null → 无环, 继续下一个 s             │
│       │   │   │                                                      │
│       │   │   └── 否 → s 不在等待任何表, 跳过                        │
│       │   │                                                          │
│       ▼                                                              │
│  检查 lockExclusiveSession (排他锁持有者)                            │
│       │                                                              │
│       ├── lockExclusiveSession != null?                              │
│       │   └── t = lockExclusiveSession.getWaitForLock()              │
│       │       └── 递归检查 (同共享锁流程)                            │
│       │                                                              │
│       ▼                                                              │
│  return null  ← 从当前 session 出发未发现死锁                        │
│                                                                      │
│  关键特性:                                                           │
│  ┌───────────────────────────────────────────────────────┐           │
│  │ 算法: DFS 遍历锁等待图                                │           │
│  │ 复杂度: O(V+E), V=session 数, E=等待边数              │           │
│  │ 触发时机: doLock1() 中第一次超时检测后                │           │
│  │ 返回值: null=无环, 非空列表=死锁路径                  │           │
│  └───────────────────────────────────────────────────────┘           │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

如图 10-12 所示，DFS 死锁检测：从等待图的任一节点出发，找回到自己的那条路径。

### 10.3.2 死锁检测示例
**图 10-12: DFS 死锁检测算法执行流程**

```text
<!-- 围栏 ch10:10-12 -->
<!-- 示意：两个会话交叉等锁的死锁示例与 checkDeadlock 的 DFS 遍历（会话名与表名为编造） -->
线程 A 持有表 T1 的排他锁，等待表 T2 的排他锁
线程 B 持有表 T2 的排他锁，等待表 T1 的排他锁

DFS 检测过程:
                             clash = A (初始)
                                │
                    ┌───────────┴───────────┐
                    ▼                       ▼
    B.getWaitForLock() = T1         A.getWaitForLock() = T2
    checkDeadlock(B, A, {A})        checkDeadlock(A, A, {A, B})
           │                                │
           ▼                                ▼
    T1: lockSharedSessions +     clash == session ?
    lockExclusiveSession              │ YES!
    → 检查 holder                      ▼
      A.getWaitForLock() = T2  返回 new ArrayList<>(0)
      → checkDeadlock(A, A,     → 追加 B → 追加 A
           {A, B})                              │
           ↓ 返回 [A, B, A]     ← 环已发现!
```

```text
<!-- 围栏 ch10:ASCII-54708490 -->
ASCII 死锁链:
                           排他锁
  Session A ───────────────▶ Table T1
       ▲                        │
       │                    getWaitForLock?
       │                        │
       │                        ▼
       │                   Session B
       │                        │
       │                    getWaitForLock?
       │                        │
       │                        ▼
       │                   Table T2
       │                        │
       │                    getWaitForLock?
       │                        │
       └────────────────── Session A  ← 环!

死锁链: A ─→ T1 ─→ B ─→ T2 ─→ A
```

如图 10-12 所示，一个具体的等待环演示检测过程：两个事务互相等对方手里的锁。

<!-- generated:coords -->

本章范围内共 607 个公开入口，下表列出前 20 项入口与源码坐标；其余入口列在表后。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `StringUtils.addAsterisk()` | `org/h2/util/StringUtils.java:283` | 公开入口（源码未附职责注释） |
| `StringUtils.appendHex()` | `org/h2/util/StringUtils.java:1277` | 公开入口（源码未附职责注释） |
| `StringUtils.appendToLength()` | `org/h2/util/StringUtils.java:1360` | 公开入口（源码未附职责注释） |
| `StringUtils.appendTwoDigits()` | `org/h2/util/StringUtils.java:1327` | 公开入口（源码未附职责注释） |
| `StringUtils.appendZeroPadded()` | `org/h2/util/StringUtils.java:1342` | 公开入口（源码未附职责注释） |
| `StringUtils.arrayCombine()` | `org/h2/util/StringUtils.java:525` | 公开入口（源码未附职责注释） |
| `StringUtils.arraySplit()` | `org/h2/util/StringUtils.java:489` | 公开入口（源码未附职责注释） |
| `StringUtils.cache()` | `org/h2/util/StringUtils.java:1066` | 公开入口（源码未附职责注释） |
| `StringUtils.clearCache()` | `org/h2/util/StringUtils.java:1091` | 公开入口（源码未附职责注释） |
| `StringUtils.cloneCharArray()` | `org/h2/util/StringUtils.java:892` | 公开入口（源码未附职责注释） |
| `StringUtils.convertBytesToHex()` | `org/h2/util/StringUtils.java:1215` | 公开入口（源码未附职责注释） |
| `StringUtils.convertHexToBytes()` | `org/h2/util/StringUtils.java:1133` | 公开入口（源码未附职责注释） |
| `StringUtils.convertHexWithSpacesToBytes()` | `org/h2/util/StringUtils.java:1167` | 公开入口（源码未附职责注释） |
| `StringUtils.decodeUnicodeStringSQL()` | `org/h2/util/StringUtils.java:155` | 公开入口（源码未附职责注释） |
| `StringUtils.escapeMetaDataPattern()` | `org/h2/util/StringUtils.java:1379` | 公开入口（源码未附职责注释） |
| `StringUtils.indent()` | `org/h2/util/StringUtils.java:613` | 公开入口（源码未附职责注释） |
| `StringUtils.isNullOrEmpty()` | `org/h2/util/StringUtils.java:840` | 公开入口（源码未附职责注释） |
| `StringUtils.isNumber()` | `org/h2/util/StringUtils.java:1291` | 公开入口（源码未附职责注释） |
| `StringUtils.isWhitespaceOrEmpty()` | `org/h2/util/StringUtils.java:1311` | 公开入口（源码未附职责注释） |
| `StringUtils.javaDecode()` | `org/h2/util/StringUtils.java:303` | 公开入口（源码未附职责注释） |

其余公开入口与源码坐标：

```text
<!-- 围栏 ch10:StringUtils-07d64f41 -->
`StringUtils.javaEncode()` — `org/h2/util/StringUtils.java:200`
`StringUtils.pad()` — `org/h2/util/StringUtils.java:853`
`StringUtils.parseUInt31()` — `org/h2/util/StringUtils.java:1103`
`StringUtils.quoteIdentifier()` — `org/h2/util/StringUtils.java:782`
`StringUtils.quoteJavaIntArray()` — `org/h2/util/StringUtils.java:424`
`StringUtils.quoteJavaString()` — `org/h2/util/StringUtils.java:387`
`StringUtils.quoteJavaStringArray()` — `org/h2/util/StringUtils.java:403`
`StringUtils.quoteStringSQL()` — `org/h2/util/StringUtils.java:120`
`StringUtils.replaceAll()` — `org/h2/util/StringUtils.java:755`
`StringUtils.startsWith()` — `org/h2/util/StringUtils.java:1394`
`StringUtils.startsWithIgnoringCase()` — `org/h2/util/StringUtils.java:1405`
`StringUtils.toLowerEnglish()` — `org/h2/util/StringUtils.java:108`
`StringUtils.toUpperEnglish()` — `org/h2/util/StringUtils.java:86`
`StringUtils.trim()` — `org/h2/util/StringUtils.java:912`
`StringUtils.trimSubstring()` — `org/h2/util/StringUtils.java:991`
`StringUtils.truncateString()` — `org/h2/util/StringUtils.java:1048`
`StringUtils.urlDecode()` — `org/h2/util/StringUtils.java:459`
`StringUtils.urlEncode()` — `org/h2/util/StringUtils.java:444`
`StringUtils.xmlAttr()` — `org/h2/util/StringUtils.java:554`
`StringUtils.xmlCData()` — `org/h2/util/StringUtils.java:662`
`StringUtils.xmlComment()` — `org/h2/util/StringUtils.java:637`
`StringUtils.xmlNode()` — `org/h2/util/StringUtils.java:567`
`StringUtils.xmlStartDoc()` — `org/h2/util/StringUtils.java:675`
`StringUtils.xmlText()` — `org/h2/util/StringUtils.java:685`
`DateTimeUtils.absoluteDayFromDateValue()` — `org/h2/util/DateTimeUtils.java:873`
`DateTimeUtils.absoluteDayFromYear()` — `org/h2/util/DateTimeUtils.java:857`
`DateTimeUtils.appendDate()` — `org/h2/util/DateTimeUtils.java:981`
`DateTimeUtils.appendTime()` — `org/h2/util/DateTimeUtils.java:1003`
`DateTimeUtils.appendTimeZone()` — `org/h2/util/DateTimeUtils.java:1063`
`DateTimeUtils.convertScale()` — `org/h2/util/DateTimeUtils.java:1123`
`DateTimeUtils.currentTimestamp()` — `org/h2/util/DateTimeUtils.java:129`
`DateTimeUtils.dateAndTimeFromValue()` — `org/h2/util/DateTimeUtils.java:479`
`DateTimeUtils.dateTimeToValue()` — `org/h2/util/DateTimeUtils.java:517`
`DateTimeUtils.dateValue()` — `org/h2/util/DateTimeUtils.java:771`
`DateTimeUtils.dateValueFromAbsoluteDay()` — `org/h2/util/DateTimeUtils.java:902`
`DateTimeUtils.dateValueFromDenormalizedDate()` — `org/h2/util/DateTimeUtils.java:788`
`DateTimeUtils.dateValueFromLocalSeconds()` — `org/h2/util/DateTimeUtils.java:813`
`DateTimeUtils.dayFromDateValue()` — `org/h2/util/DateTimeUtils.java:759`
`DateTimeUtils.decrementDateValue()` — `org/h2/util/DateTimeUtils.java:959`
`DateTimeUtils.getDayOfWeek()` — `org/h2/util/DateTimeUtils.java:544`
`DateTimeUtils.getDayOfWeekFromAbsolute()` — `org/h2/util/DateTimeUtils.java:555`
`DateTimeUtils.getDayOfYear()` — `org/h2/util/DateTimeUtils.java:567`
`DateTimeUtils.getDaysInMonth()` — `org/h2/util/DateTimeUtils.java:710`
`DateTimeUtils.getEpochSeconds()` — `org/h2/util/DateTimeUtils.java:466`
`DateTimeUtils.getIsoDayOfWeek()` — `org/h2/util/DateTimeUtils.java:588`
`DateTimeUtils.getIsoWeekOfYear()` — `org/h2/util/DateTimeUtils.java:601`
`DateTimeUtils.getIsoWeekYear()` — `org/h2/util/DateTimeUtils.java:614`
`DateTimeUtils.getSundayDayOfWeek()` — `org/h2/util/DateTimeUtils.java:626`
`DateTimeUtils.getTimeZone()` — `org/h2/util/DateTimeUtils.java:114`
`DateTimeUtils.getWeekOfYear()` — `org/h2/util/DateTimeUtils.java:642`
`DateTimeUtils.getWeekYear()` — `org/h2/util/DateTimeUtils.java:689`
`DateTimeUtils.getWeekYearAbsoluteStart()` — `org/h2/util/DateTimeUtils.java:667`
`DateTimeUtils.incrementDateValue()` — `org/h2/util/DateTimeUtils.java:933`
`DateTimeUtils.isValidDate()` — `org/h2/util/DateTimeUtils.java:729`
`DateTimeUtils.monthFromDateValue()` — `org/h2/util/DateTimeUtils.java:749`
`DateTimeUtils.nanosFromLocalSeconds()` — `org/h2/util/DateTimeUtils.java:828`
`DateTimeUtils.normalizeNanosOfDay()` — `org/h2/util/DateTimeUtils.java:842`
`DateTimeUtils.parseDateValue()` — `org/h2/util/DateTimeUtils.java:165`
`DateTimeUtils.parseTime()` — `org/h2/util/DateTimeUtils.java:410`
`DateTimeUtils.parseTimeNanos()` — `org/h2/util/DateTimeUtils.java:209`
`DateTimeUtils.parseTimestamp()` — `org/h2/util/DateTimeUtils.java:321`
`DateTimeUtils.resetCalendar()` — `org/h2/util/DateTimeUtils.java:105`
`DateTimeUtils.timeZoneNameFromOffsetSeconds()` — `org/h2/util/DateTimeUtils.java:1091`
`DateTimeUtils.timestampTimeZoneAtOffset()` — `org/h2/util/DateTimeUtils.java:1148`
`DateTimeUtils.yearFromDateValue()` — `org/h2/util/DateTimeUtils.java:739`
`DateTimeTemplate.format()` — `org/h2/util/DateTimeTemplate.java:626`
`DateTimeTemplate.of()` — `org/h2/util/DateTimeTemplate.java:430`
`DateTimeTemplate.parse()` — `org/h2/util/DateTimeTemplate.java:685`
`IntervalUtils.appendInterval()` — `org/h2/util/IntervalUtils.java:402`
`IntervalUtils.daysFromInterval()` — `org/h2/util/IntervalUtils.java:724`
`IntervalUtils.hoursFromInterval()` — `org/h2/util/IntervalUtils.java:753`
`IntervalUtils.intervalFromAbsolute()` — `org/h2/util/IntervalUtils.java:540`
`IntervalUtils.intervalToAbsolute()` — `org/h2/util/IntervalUtils.java:472`
`IntervalUtils.minutesFromInterval()` — `org/h2/util/IntervalUtils.java:792`
`IntervalUtils.monthsFromInterval()` — `org/h2/util/IntervalUtils.java:695`
`IntervalUtils.nanosFromInterval()` — `org/h2/util/IntervalUtils.java:834`
`IntervalUtils.parseFormattedInterval()` — `org/h2/util/IntervalUtils.java:62`
`IntervalUtils.parseInterval()` — `org/h2/util/IntervalUtils.java:220`
`IntervalUtils.validateInterval()` — `org/h2/util/IntervalUtils.java:603`
`IntervalUtils.yearsFromInterval()` — `org/h2/util/IntervalUtils.java:670`
`Utils.callMethod()` — `org/h2/util/Utils.java:465`
`Utils.callStaticMethod()` — `org/h2/util/Utils.java:446`
`Utils.cloneByteArray()` — `org/h2/util/Utils.java:218`
`Utils.collectGarbage()` — `org/h2/util/Utils.java:289`
`Utils.compareSecure()` — `org/h2/util/Utils.java:118`
`Utils.copy()` — `org/h2/util/Utils.java:146`
`Utils.copyBytes()` — `org/h2/util/Utils.java:198`
`Utils.createBackgroundThread()` — `org/h2/util/Utils.java:765`
`Utils.createSingleThreadExecutor()` — `org/h2/util/Utils.java:756`
`Utils.currentNanoTime()` — `org/h2/util/Utils.java:714`
`Utils.currentNanoTimePlusMillis()` — `org/h2/util/Utils.java:731`
`Utils.flushExecutor()` — `org/h2/util/Utils.java:778`
`Utils.getByteArrayHash()` — `org/h2/util/Utils.java:89`
`Utils.getGarbageCollectionCount()` — `org/h2/util/Utils.java:272`
`Utils.getGarbageCollectionTime()` — `org/h2/util/Utils.java:261`
`Utils.getMemoryFree()` — `org/h2/util/Utils.java:247`
`Utils.getMemoryMax()` — `org/h2/util/Utils.java:257`
`Utils.getMemoryUsed()` — `org/h2/util/Utils.java:235`
`Utils.getNonPrimitiveClass()` — `org/h2/util/Utils.java:549`
`Utils.getProperty()` — `org/h2/util/Utils.java:634`
`Utils.getResource()` — `org/h2/util/Utils.java:389`
`Utils.indexOf()` — `org/h2/util/Utils.java:62`
`Utils.isBackgroundThread()` — `org/h2/util/Utils.java:800`
`Utils.nanoTimePlusMillis()` — `org/h2/util/Utils.java:746`
`Utils.newBytes()` — `org/h2/util/Utils.java:169`
`Utils.newInstance()` — `org/h2/util/Utils.java:505`
`Utils.newSmallArrayList()` — `org/h2/util/Utils.java:304`
`Utils.parseBoolean()` — `org/h2/util/Utils.java:587`
`Utils.scaleForAvailableMemory()` — `org/h2/util/Utils.java:682`
`Utils.shutdownExecutor()` — `org/h2/util/Utils.java:791`
`Utils.sortTopN()` — `org/h2/util/Utils.java:318`
`JdbcUtils.addClassFactory()` — `org/h2/util/JdbcUtils.java:114`
`JdbcUtils.closeSilently()` — `org/h2/util/JdbcUtils.java:222`
`JdbcUtils.deserialize()` — `org/h2/util/JdbcUtils.java:408`
`JdbcUtils.deserializeUuid()` — `org/h2/util/JdbcUtils.java:459`
`JdbcUtils.getConnection()` — `org/h2/util/JdbcUtils.java:272`
`JdbcUtils.getDriver()` — `org/h2/util/JdbcUtils.java:349`
`JdbcUtils.getMetaResultSet()` — `org/h2/util/JdbcUtils.java:628`
`JdbcUtils.isBuiltIn()` — `org/h2/util/JdbcUtils.java:763`
`JdbcUtils.load()` — `org/h2/util/JdbcUtils.java:367`
`JdbcUtils.loadUserClass()` — `org/h2/util/JdbcUtils.java:148`
`JdbcUtils.removeClassFactory()` — `org/h2/util/JdbcUtils.java:123`
`JdbcUtils.serialize()` — `org/h2/util/JdbcUtils.java:382`
`JdbcUtils.set()` — `org/h2/util/JdbcUtils.java:475`
`JdbcUtils.split()` — `org/h2/util/JdbcUtils.java:773`
`ParserUtil.getTokenType()` — `org/h2/util/ParserUtil.java:678`
`ParserUtil.isKeyword()` — `org/h2/util/ParserUtil.java:620`
`ParserUtil.isSimpleIdentifier()` — `org/h2/util/ParserUtil.java:633`
`ParserUtil.quoteIdentifier()` — `org/h2/util/ParserUtil.java:602`
`SourceCompiler.getClass()` — `org/h2/util/SourceCompiler.java:130`
`SourceCompiler.getCompiledScript()` — `org/h2/util/SourceCompiler.java:208`
`SourceCompiler.getMethod()` — `org/h2/util/SourceCompiler.java:240`
`SourceCompiler.isJavaxScriptSource()` — `org/h2/util/SourceCompiler.java:197`
`SourceCompiler.setJavaSystemCompiler()` — `org/h2/util/SourceCompiler.java:119`
`SourceCompiler.setSource()` — `org/h2/util/SourceCompiler.java:109`
`Profiler.getInstrumentation()` — `org/h2/util/Profiler.java:116`
`Profiler.getTop()` — `org/h2/util/Profiler.java:445`
`Profiler.main()` — `org/h2/util/Profiler.java:127`
`Profiler.premain()` — `org/h2/util/Profiler.java:107`
`Profiler.run()` — `org/h2/util/Profiler.java:331`
`Profiler.startCollecting()` — `org/h2/util/Profiler.java:305`
`Profiler.stopCollecting()` — `org/h2/util/Profiler.java:317`
`IOUtils.closeSilently()` — `org/h2/util/IOUtils.java:45`
`IOUtils.copy()` — `org/h2/util/IOUtils.java:153`
`IOUtils.copyAndClose()` — `org/h2/util/IOUtils.java:111`
`IOUtils.copyAndCloseInput()` — `org/h2/util/IOUtils.java:133`
`IOUtils.copyFiles()` — `org/h2/util/IOUtils.java:446`
`IOUtils.getAsciiReader()` — `org/h2/util/IOUtils.java:407`
`IOUtils.getBufferedWriter()` — `org/h2/util/IOUtils.java:395`
`IOUtils.getInputStreamFromString()` — `org/h2/util/IOUtils.java:432`
`IOUtils.getReader()` — `org/h2/util/IOUtils.java:382`
`IOUtils.nameSeparatorsToNative()` — `org/h2/util/IOUtils.java:458`
`IOUtils.readBytesAndClose()` — `org/h2/util/IOUtils.java:274`
`IOUtils.readFully()` — `org/h2/util/IOUtils.java:326`
`IOUtils.readStringAndClose()` — `org/h2/util/IOUtils.java:300`
`IOUtils.skipFully()` — `org/h2/util/IOUtils.java:65`
`IOUtils.trace()` — `org/h2/util/IOUtils.java:418`
`TimeZoneProvider.getDefault()` — `org/h2/util/TimeZoneProvider.java:163`
`TimeZoneProvider.getEpochSecondsFromLocal()` — `org/h2/util/TimeZoneProvider.java:209`
`TimeZoneProvider.getId()` — `org/h2/util/TimeZoneProvider.java:216`
`TimeZoneProvider.getShortId()` — `org/h2/util/TimeZoneProvider.java:226`
`TimeZoneProvider.getTimeZoneOffsetLocal()` — `org/h2/util/TimeZoneProvider.java:198`
`TimeZoneProvider.getTimeZoneOffsetUTC()` — `org/h2/util/TimeZoneProvider.java:186`
`TimeZoneProvider.hasFixedOffset()` — `org/h2/util/TimeZoneProvider.java:235`
`TimeZoneProvider.ofId()` — `org/h2/util/TimeZoneProvider.java:63`
`TimeZoneProvider.ofOffset()` — `org/h2/util/TimeZoneProvider.java:44`
`JSR310Utils.durationToValue()` — `org/h2/util/JSR310Utils.java:412`
`JSR310Utils.instantToValue()` — `org/h2/util/JSR310Utils.java:286`
`JSR310Utils.localDateTimeToValue()` — `org/h2/util/JSR310Utils.java:272`
`JSR310Utils.localDateToValue()` — `org/h2/util/JSR310Utils.java:249`
`JSR310Utils.localTimeToValue()` — `org/h2/util/JSR310Utils.java:261`
`JSR310Utils.offsetDateTimeToValue()` — `org/h2/util/JSR310Utils.java:306`
`JSR310Utils.offsetTimeToValue()` — `org/h2/util/JSR310Utils.java:338`
`JSR310Utils.periodToValue()` — `org/h2/util/JSR310Utils.java:361`
`JSR310Utils.valueToDuration()` — `org/h2/util/JSR310Utils.java:230`
`JSR310Utils.valueToInstant()` — `org/h2/util/JSR310Utils.java:128`
`JSR310Utils.valueToLocalDate()` — `org/h2/util/JSR310Utils.java:75`
`JSR310Utils.valueToLocalDateTime()` — `org/h2/util/JSR310Utils.java:112`
`JSR310Utils.valueToLocalTime()` — `org/h2/util/JSR310Utils.java:97`
`JSR310Utils.valueToOffsetDateTime()` — `org/h2/util/JSR310Utils.java:155`
`JSR310Utils.valueToOffsetTime()` — `org/h2/util/JSR310Utils.java:189`
`JSR310Utils.valueToPeriod()` — `org/h2/util/JSR310Utils.java:204`
`JSR310Utils.valueToZonedDateTime()` — `org/h2/util/JSR310Utils.java:172`
`JSR310Utils.zonedDateTimeToValue()` — `org/h2/util/JSR310Utils.java:322`
`NetUtils.closeSilently()` — `org/h2/util/NetUtils.java:243`
`NetUtils.createLoopbackSocket()` — `org/h2/util/NetUtils.java:45`
`NetUtils.createServerSocket()` — `org/h2/util/NetUtils.java:167`
`NetUtils.createSocket()` — `org/h2/util/NetUtils.java:70`
`NetUtils.getHostName()` — `org/h2/util/NetUtils.java:311`
`NetUtils.getLocalAddress()` — `org/h2/util/NetUtils.java:260`
`NetUtils.ipToShortForm()` — `org/h2/util/NetUtils.java:333`
`NetUtils.isLocalAddress()` — `org/h2/util/NetUtils.java:220`
`CacheLRU.clear()` — `org/h2/util/CacheLRU.java:99`
`CacheLRU.find()` — `org/h2/util/CacheLRU.java:291`
`CacheLRU.get()` — `org/h2/util/CacheLRU.java:300`
`CacheLRU.getAllChanged()` — `org/h2/util/CacheLRU.java:341`
`CacheLRU.getCache()` — `org/h2/util/CacheLRU.java:77`
`CacheLRU.getMaxMemory()` — `org/h2/util/CacheLRU.java:366`
`CacheLRU.getMemory()` — `org/h2/util/CacheLRU.java:371`
`CacheLRU.put()` — `org/h2/util/CacheLRU.java:109`
`CacheLRU.remove()` — `org/h2/util/CacheLRU.java:258`
`CacheLRU.setMaxMemory()` — `org/h2/util/CacheLRU.java:357`
`CacheLRU.update()` — `org/h2/util/CacheLRU.java:127`
`ScriptReader.close()` — `org/h2/util/ScriptReader.java:80`
`ScriptReader.isBlockRemark()` — `org/h2/util/ScriptReader.java:323`
`ScriptReader.isInsideRemark()` — `org/h2/util/ScriptReader.java:313`
`ScriptReader.readStatement()` — `org/h2/util/ScriptReader.java:94`
`ScriptReader.setSkipRemarks()` — `org/h2/util/ScriptReader.java:332`
`LegacyDateTimeUtils.dateValueFromLocalMillis()` — `org/h2/util/LegacyDateTimeUtils.java:127`
`LegacyDateTimeUtils.fromDate()` — `org/h2/util/LegacyDateTimeUtils.java:58`
`LegacyDateTimeUtils.fromTime()` — `org/h2/util/LegacyDateTimeUtils.java:75`
`LegacyDateTimeUtils.fromTimestamp()` — `org/h2/util/LegacyDateTimeUtils.java:92`
`LegacyDateTimeUtils.getMillis()` — `org/h2/util/LegacyDateTimeUtils.java:230`
`LegacyDateTimeUtils.getTimeZoneOffsetMillis()` — `org/h2/util/LegacyDateTimeUtils.java:243`
`LegacyDateTimeUtils.legacyClassToType()` — `org/h2/util/LegacyDateTimeUtils.java:316`
`LegacyDateTimeUtils.legacyObjectToValue()` — `org/h2/util/LegacyDateTimeUtils.java:262`
`LegacyDateTimeUtils.nanosFromLocalMillis()` — `org/h2/util/LegacyDateTimeUtils.java:144`
`LegacyDateTimeUtils.toDate()` — `org/h2/util/LegacyDateTimeUtils.java:160`
`LegacyDateTimeUtils.toTime()` — `org/h2/util/LegacyDateTimeUtils.java:173`
`LegacyDateTimeUtils.toTimestamp()` — `org/h2/util/LegacyDateTimeUtils.java:194`
`LegacyDateTimeUtils.valueToLegacyType()` — `org/h2/util/LegacyDateTimeUtils.java:290`
`MathUtils.convertIntToShort()` — `org/h2/util/MathUtils.java:255`
`MathUtils.convertLongToInt()` — `org/h2/util/MathUtils.java:237`
`MathUtils.generateAlternativeSeed()` — `org/h2/util/MathUtils.java:130`
`MathUtils.nextPowerOf2()` — `org/h2/util/MathUtils.java:221`
`MathUtils.randomBytes()` — `org/h2/util/MathUtils.java:279`
`MathUtils.randomInt()` — `org/h2/util/MathUtils.java:305`
`MathUtils.roundUpInt()` — `org/h2/util/MathUtils.java:46`
`MathUtils.roundUpLong()` — `org/h2/util/MathUtils.java:60`
`MathUtils.secureRandomBytes()` — `org/h2/util/MathUtils.java:289`
`MathUtils.secureRandomInt()` — `org/h2/util/MathUtils.java:316`
`MathUtils.secureRandomLong()` — `org/h2/util/MathUtils.java:270`
`OsgiDataSourceFactory.createConnectionPoolDataSource()`
`org/h2/util/OsgiDataSourceFactory.java:85`
`OsgiDataSourceFactory.createDataSource()` — `org/h2/util/OsgiDataSourceFactory.java:55`
`OsgiDataSourceFactory.createDriver()` — `org/h2/util/OsgiDataSourceFactory.java:144`
`OsgiDataSourceFactory.createXADataSource()` — `org/h2/util/OsgiDataSourceFactory.java:115`
`AbbaLockingDetector.reset()` — `org/h2/util/AbbaLockingDetector.java:55`
`AbbaLockingDetector.run()` — `org/h2/util/AbbaLockingDetector.java:79`
`AbbaLockingDetector.startCollecting()` — `org/h2/util/AbbaLockingDetector.java:45`
`AbbaLockingDetector.stopCollecting()` — `org/h2/util/AbbaLockingDetector.java:65`
`ThreadDeadlockDetector.dumpAllThreadsAndLocks()` — `org/h2/util/ThreadDeadlockDetector.java:77`
`ThreadDeadlockDetector.init()` — `org/h2/util/ThreadDeadlockDetector.java:53`
`MemoryEstimator.estimateMemory()` — `org/h2/util/MemoryEstimator.java:61`
`MemoryEstimator.samplingPct()` — `org/h2/util/MemoryEstimator.java:144`
`Permutations.create()` — `org/h2/util/Permutations.java:66`
`Permutations.next()` — `org/h2/util/Permutations.java:162`
`SortedProperties.fromLines()` — `org/h2/util/SortedProperties.java:161`
`SortedProperties.getBooleanProperty()` — `org/h2/util/SortedProperties.java:53`
`SortedProperties.getIntProperty()` — `org/h2/util/SortedProperties.java:71`
`SortedProperties.getStringProperty()` — `org/h2/util/SortedProperties.java:89`
`SortedProperties.keys()` — `org/h2/util/SortedProperties.java:36`
`SortedProperties.loadProperties()` — `org/h2/util/SortedProperties.java:100`
`SortedProperties.store()` — `org/h2/util/SortedProperties.java:117`
`SortedProperties.toLines()` — `org/h2/util/SortedProperties.java:147`
`IntArray.add()` — `org/h2/util/IntArray.java:50`
`IntArray.ensureCapacity()` — `org/h2/util/IntArray.java:89`
`IntArray.equals()` — `org/h2/util/IntArray.java:97`
`IntArray.get()` — `org/h2/util/IntArray.java:63`
`IntArray.hashCode()` — `org/h2/util/IntArray.java:114`
`IntArray.remove()` — `org/h2/util/IntArray.java:75`
`IntArray.removeRange()` — `org/h2/util/IntArray.java:162`
`IntArray.size()` — `org/h2/util/IntArray.java:131`
`IntArray.toArray()` — `org/h2/util/IntArray.java:140`
`IntArray.toString()` — `org/h2/util/IntArray.java:145`
`Tool.isOption()` — `org/h2/util/Tool.java:139`
`Tool.runTool()` — `org/h2/util/Tool.java:46`
`Tool.setOut()` — `org/h2/util/Tool.java:36`
`TempFileDeleter.addFile()` — `org/h2/util/TempFileDeleter.java:42`
`TempFileDeleter.deleteAll()` — `org/h2/util/TempFileDeleter.java:97`
`TempFileDeleter.deleteFile()` — `org/h2/util/TempFileDeleter.java:61`
`TempFileDeleter.deleteUnused()` — `org/h2/util/TempFileDeleter.java:107`
`TempFileDeleter.getInstance()` — `org/h2/util/TempFileDeleter.java:30`
`TempFileDeleter.stopAutoDelete()` — `org/h2/util/TempFileDeleter.java:121`
`CacheTQ.clear()` — `org/h2/util/CacheTQ.java:38`
`CacheTQ.find()` — `org/h2/util/CacheTQ.java:46`
`CacheTQ.get()` — `org/h2/util/CacheTQ.java:55`
`CacheTQ.getAllChanged()` — `org/h2/util/CacheTQ.java:76`
`CacheTQ.getMaxMemory()` — `org/h2/util/CacheTQ.java:86`
`CacheTQ.getMemory()` — `org/h2/util/CacheTQ.java:91`
`CacheTQ.put()` — `org/h2/util/CacheTQ.java:96`
`CacheTQ.remove()` — `org/h2/util/CacheTQ.java:108`
`CacheTQ.setMaxMemory()` — `org/h2/util/CacheTQ.java:118`
`CacheTQ.update()` — `org/h2/util/CacheTQ.java:126`
`Task.call()` — `org/h2/util/Task.java:39`
`Task.execute()` — `org/h2/util/Task.java:56`
`Task.get()` — `org/h2/util/Task.java:80`
`Task.getException()` — `org/h2/util/Task.java:102`
`Task.isFinished()` — `org/h2/util/Task.java:93`
`Task.join()` — `org/h2/util/Task.java:114`
`Task.run()` — `org/h2/util/Task.java:42`
`AbbaDetector.begin()` — `org/h2/util/AbbaDetector.java:43`
`ByteStack.isEmpty()` — `org/h2/util/ByteStack.java:98`
`ByteStack.peek()` — `org/h2/util/ByteStack.java:85`
`ByteStack.poll()` — `org/h2/util/ByteStack.java:69`
`ByteStack.pop()` — `org/h2/util/ByteStack.java:53`
`ByteStack.push()` — `org/h2/util/ByteStack.java:36`
`ByteStack.size()` — `org/h2/util/ByteStack.java:107`
`CloseWatcher.getCloseable()` — `org/h2/util/CloseWatcher.java:113`
`CloseWatcher.getOpenStackTrace()` — `org/h2/util/CloseWatcher.java:109`
`CloseWatcher.pollUnclosed()` — `org/h2/util/CloseWatcher.java:57`
`CloseWatcher.register()` — `org/h2/util/CloseWatcher.java:82`
`CloseWatcher.unregister()` — `org/h2/util/CloseWatcher.java:99`
`SoftValuesHashMap.clear()` — `org/h2/util/SoftValuesHashMap.java:85`
`SoftValuesHashMap.entrySet()` — `org/h2/util/SoftValuesHashMap.java:91`
`SoftValuesHashMap.get()` — `org/h2/util/SoftValuesHashMap.java:47`
`SoftValuesHashMap.put()` — `org/h2/util/SoftValuesHashMap.java:65`
`SoftValuesHashMap.remove()` — `org/h2/util/SoftValuesHashMap.java:78`
`NetworkConnectionInfo.getClient()` — `org/h2/util/NetworkConnectionInfo.java:100`
`NetworkConnectionInfo.getClientAddr()` — `org/h2/util/NetworkConnectionInfo.java:73`
`NetworkConnectionInfo.getClientInfo()` — `org/h2/util/NetworkConnectionInfo.java:91`
`NetworkConnectionInfo.getClientPort()` — `org/h2/util/NetworkConnectionInfo.java:82`
`NetworkConnectionInfo.getServer()` — `org/h2/util/NetworkConnectionInfo.java:64`
`Cache.clear()` — `org/h2/util/Cache.java:25`
`Cache.find()` — `org/h2/util/Cache.java:69`
`Cache.get()` — `org/h2/util/Cache.java:34`
`Cache.getAllChanged()` — `org/h2/util/Cache.java:20`
`Cache.getMaxMemory()` — `org/h2/util/Cache.java:83`
`Cache.getMemory()` — `org/h2/util/Cache.java:90`
`Cache.put()` — `org/h2/util/Cache.java:42`
`Cache.remove()` — `org/h2/util/Cache.java:60`
`Cache.setMaxMemory()` — `org/h2/util/Cache.java:76`
`Cache.update()` — `org/h2/util/Cache.java:52`
`MemoryUnmapper.unmap()` — `org/h2/util/MemoryUnmapper.java:65`
`Bits.uuidToBytes()` — `org/h2/util/Bits.java:70`
`SmallMap.addObject()` — `org/h2/util/SmallMap.java:42`
`SmallMap.freeObject()` — `org/h2/util/SmallMap.java:60`
`SmallMap.getObject()` — `org/h2/util/SmallMap.java:77`
`CacheObject.canRemove()` — `org/h2/util/CacheObject.java:41`
`CacheObject.compareTo()` — `org/h2/util/CacheObject.java:76`
`CacheObject.getMemory()` — `org/h2/util/CacheObject.java:48`
`CacheObject.getPos()` — `org/h2/util/CacheObject.java:57`
`CacheObject.isChanged()` — `org/h2/util/CacheObject.java:67`
`CacheObject.isStream()` — `org/h2/util/CacheObject.java:80`
`CacheObject.setChanged()` — `org/h2/util/CacheObject.java:71`
`CacheObject.setPos()` — `org/h2/util/CacheObject.java:50`
`SimpleColumnInfo.equals()` — `org/h2/util/SimpleColumnInfo.java:65`
`SimpleColumnInfo.hashCode()` — `org/h2/util/SimpleColumnInfo.java:77`
`HasSQL.getSQL()` — `org/h2/util/HasSQL.java:61`
`HasSQL.getTraceSQL()` — `org/h2/util/HasSQL.java:49`
`Utils10.getTcpQuickack()` — `org/h2/util/Utils10.java:31`
`Utils10.setTcpQuickack()` — `org/h2/util/Utils10.java:44`
`DbDriverActivator.start()` — `org/h2/util/DbDriverActivator.java:28`
`DbDriverActivator.stop()` — `org/h2/util/DbDriverActivator.java:48`
`SmallLRUCache.newInstance()` — `org/h2/util/SmallLRUCache.java:35`
`SmallLRUCache.setMaxSize()` — `org/h2/util/SmallLRUCache.java:39`
`DebuggingThreadLocal.get()` — `org/h2/util/DebuggingThreadLocal.java:32`
`DebuggingThreadLocal.getSnapshotOfAllThreads()` — `org/h2/util/DebuggingThreadLocal.java:41`
`DebuggingThreadLocal.remove()` — `org/h2/util/DebuggingThreadLocal.java:28`
`DebuggingThreadLocal.set()` — `org/h2/util/DebuggingThreadLocal.java:21`
`Utils21.newVirtualThread()` — `org/h2/util/Utils21.java:31`
`CacheWriter.flushLog()` — `org/h2/util/CacheWriter.java:29`
`CacheWriter.getTrace()` — `org/h2/util/CacheWriter.java:36`
`CacheWriter.writeBack()` — `org/h2/util/CacheWriter.java:21`
`CacheHead.canRemove()` — `org/h2/util/CacheHead.java:14`
`CacheHead.getMemory()` — `org/h2/util/CacheHead.java:19`
`EWKTUtils.ewkb2ewkt()` — `org/h2/util/geometry/EWKTUtils.java:523`
`EWKTUtils.ewkt2ewkb()` — `org/h2/util/geometry/EWKTUtils.java:549`
`EWKTUtils.formatGeometryTypeAndDimensionSystem()` — `org/h2/util/geometry/EWKTUtils.java:636`
`EWKTUtils.getDimensionSystem()` — `org/h2/util/geometry/EWKTUtils.java:878`
`EWKTUtils.parseDimensionSystem()` — `org/h2/util/geometry/EWKTUtils.java:616`
`EWKTUtils.parseEWKT()` — `org/h2/util/geometry/EWKTUtils.java:577`
`EWKTUtils.parseGeometryType()` — `org/h2/util/geometry/EWKTUtils.java:591`
`EWKBUtils.envelope2wkb()` — `org/h2/util/geometry/EWKBUtils.java:525`
`EWKBUtils.ewkb2ewkb()` — `org/h2/util/geometry/EWKBUtils.java:271`
`EWKBUtils.getDimensionSystem()` — `org/h2/util/geometry/EWKBUtils.java:502`
`EWKBUtils.parseEWKB()` — `org/h2/util/geometry/EWKBUtils.java:301`
`EWKBUtils.type2dimensionSystem()` — `org/h2/util/geometry/EWKBUtils.java:316`
`JTSUtils.ewkb2geometry()` — `org/h2/util/geometry/JTSUtils.java:237`
`JTSUtils.geometry2ewkb()` — `org/h2/util/geometry/JTSUtils.java:263`
`JTSUtils.getDimensionSystem()` — `org/h2/util/geometry/JTSUtils.java:436`
`JTSUtils.parseGeometry()` — `org/h2/util/geometry/JTSUtils.java:292`
`GeometryUtils.getEnvelope()` — `org/h2/util/geometry/GeometryUtils.java:390`
`GeometryUtils.intersects()` — `org/h2/util/geometry/GeometryUtils.java:405`
`GeometryUtils.union()` — `org/h2/util/geometry/GeometryUtils.java:423`
`GeoJsonUtils.ewkbToGeoJson()` — `org/h2/util/geometry/GeoJsonUtils.java:225`
`GeoJsonUtils.geoJsonToEwkb()` — `org/h2/util/geometry/GeoJsonUtils.java:243`
`FileLock.getFileLockMethod()` — `org/h2/store/FileLock.java:458`
`FileLock.getUniqueId()` — `org/h2/store/FileLock.java:472`
`FileLock.load()` — `org/h2/store/FileLock.java:262`
`FileLock.lock()` — `org/h2/store/FileLock.java:103`
`FileLock.run()` — `org/h2/store/FileLock.java:477`
`FileLock.save()` — `org/h2/store/FileLock.java:184`
`FileLock.setProperty()` — `org/h2/store/FileLock.java:171`
`FileLock.unlock()` — `org/h2/store/FileLock.java:126`
`FileStore.autoDelete()` — `org/h2/store/FileStore.java:429`
`FileStore.close()` — `org/h2/store/FileStore.java:221`
`FileStore.closeAndDeleteSilently()` — `org/h2/store/FileStore.java:249`
`FileStore.closeFile()` — `org/h2/store/FileStore.java:447`
`FileStore.closeSilently()` — `org/h2/store/FileStore.java:238`
`FileStore.getFilePointer()` — `org/h2/store/FileStore.java:400`
`FileStore.init()` — `org/h2/store/FileStore.java:185`
`FileStore.length()` — `org/h2/store/FileStore.java:373`
`FileStore.open()` — `org/h2/store/FileStore.java:103`
`FileStore.openFile()` — `org/h2/store/FileStore.java:470`
`FileStore.readFully()` — `org/h2/store/FileStore.java:275`
`FileStore.readFullyDirect()` — `org/h2/store/FileStore.java:264`
`FileStore.releaseLock()` — `org/h2/store/FileStore.java:501`
`FileStore.seek()` — `org/h2/store/FileStore.java:293`
`FileStore.setCheckedWriting()` — `org/h2/store/FileStore.java:165`
`FileStore.setLength()` — `org/h2/store/FileStore.java:346`
`FileStore.stopAutoDelete()` — `org/h2/store/FileStore.java:438`
`FileStore.sync()` — `org/h2/store/FileStore.java:417`
`FileStore.tryLock()` — `org/h2/store/FileStore.java:488`
`FileStore.write()` — `org/h2/store/FileStore.java:325`
`Data.checkCapacity()` — `org/h2/store/Data.java:171`
`Data.copyString()` — `org/h2/store/Data.java:204`
`Data.create()` — `org/h2/store/Data.java:92`
`Data.fillAligned()` — `org/h2/store/Data.java:188`
`Data.getBytes()` — `org/h2/store/Data.java:111`
`Data.length()` — `org/h2/store/Data.java:102`
`Data.read()` — `org/h2/store/Data.java:142`
`Data.readByte()` — `org/h2/store/Data.java:161`
`Data.readInt()` — `org/h2/store/Data.java:61`
`Data.reset()` — `org/h2/store/Data.java:118`
`Data.setPos()` — `org/h2/store/Data.java:152`
`Data.write()` — `org/h2/store/Data.java:129`
`Data.writeInt()` — `org/h2/store/Data.java:50`
`RecoverTester.init()` — `org/h2/store/RecoverTester.java:50`
`RecoverTester.log()` — `org/h2/store/RecoverTester.java:58`
`RecoverTester.setTestEvery()` — `org/h2/store/RecoverTester.java:172`
`FileStoreInputStream.available()` — `org/h2/store/FileStoreInputStream.java:48`
`FileStoreInputStream.close()` — `org/h2/store/FileStoreInputStream.java:132`
`FileStoreInputStream.read()` — `org/h2/store/FileStoreInputStream.java:53`
`DataReader.close()` — `org/h2/store/DataReader.java:93`
`DataReader.read()` — `org/h2/store/DataReader.java:98`
`DataReader.readByte()` — `org/h2/store/DataReader.java:36`
`DataReader.readVarInt()` — `org/h2/store/DataReader.java:50`
`FileLister.getDatabaseFiles()` — `org/h2/store/FileLister.java:95`
`FileLister.getDir()` — `org/h2/store/FileLister.java:78`
`FileLister.tryUnlockDatabase()` — `org/h2/store/FileLister.java:37`
`CountingReaderInputStream.close()` — `org/h2/store/CountingReaderInputStream.java:108`
`CountingReaderInputStream.getLength()` — `org/h2/store/CountingReaderInputStream.java:103`
`CountingReaderInputStream.read()` — `org/h2/store/CountingReaderInputStream.java:44`
`DataHandler.checkPowerOff()` — `org/h2/store/DataHandler.java:42`
`DataHandler.checkWritingAllowed()` — `org/h2/store/DataHandler.java:49`
`DataHandler.getCompareMode()` — `org/h2/store/DataHandler.java:104`
`DataHandler.getDatabasePath()` — `org/h2/store/DataHandler.java:24`
`DataHandler.getLobFileListCache()` — `org/h2/store/DataHandler.java:77`
`DataHandler.getLobStorage()` — `org/h2/store/DataHandler.java:84`
`DataHandler.getLobSyncObject()` — `org/h2/store/DataHandler.java:70`
`DataHandler.getMaxLengthInplaceLob()` — `org/h2/store/DataHandler.java:56`
`DataHandler.getTempFileDeleter()` — `org/h2/store/DataHandler.java:63`
`DataHandler.openFile()` — `org/h2/store/DataHandler.java:34`
`DataHandler.readLob()` — `org/h2/store/DataHandler.java:97`
`RangeReader.close()` — `org/h2/store/RangeReader.java:100`
`RangeReader.mark()` — `org/h2/store/RangeReader.java:90`
`RangeReader.markSupported()` — `org/h2/store/RangeReader.java:85`
`RangeReader.read()` — `org/h2/store/RangeReader.java:40`
`RangeReader.ready()` — `org/h2/store/RangeReader.java:77`
`RangeReader.reset()` — `org/h2/store/RangeReader.java:95`
`RangeReader.skip()` — `org/h2/store/RangeReader.java:67`
`RangeInputStream.available()` — `org/h2/store/RangeInputStream.java:76`
`RangeInputStream.close()` — `org/h2/store/RangeInputStream.java:85`
`RangeInputStream.mark()` — `org/h2/store/RangeInputStream.java:90`
`RangeInputStream.markSupported()` — `org/h2/store/RangeInputStream.java:99`
`RangeInputStream.read()` — `org/h2/store/RangeInputStream.java:39`
`RangeInputStream.reset()` — `org/h2/store/RangeInputStream.java:94`
`RangeInputStream.skip()` — `org/h2/store/RangeInputStream.java:66`
`LobStorageFrontend.copyLob()` — `org/h2/store/LobStorageFrontend.java:68`
`LobStorageFrontend.createBlob()` — `org/h2/store/LobStorageFrontend.java:78`
`LobStorageFrontend.createClob()` — `org/h2/store/LobStorageFrontend.java:93`
`LobStorageFrontend.getInputStream()` — `org/h2/store/LobStorageFrontend.java:49`
`LobStorageFrontend.isReadOnly()` — `org/h2/store/LobStorageFrontend.java:63`
`LobStorageFrontend.removeAllForTable()` — `org/h2/store/LobStorageFrontend.java:73`
`LobStorageFrontend.removeLob()` — `org/h2/store/LobStorageFrontend.java:44`
`LobStorageInterface.close()` — `org/h2/store/LobStorageInterface.java:93`
`LobStorageInterface.copyLob()` — `org/h2/store/LobStorageInterface.java:46`
`LobStorageInterface.createBlob()` — `org/h2/store/LobStorageInterface.java:37`
`LobStorageInterface.createClob()` — `org/h2/store/LobStorageInterface.java:28`
`LobStorageInterface.getInputStream()` — `org/h2/store/LobStorageInterface.java:56`
`LobStorageInterface.isReadOnly()` — `org/h2/store/LobStorageInterface.java:88`
`LobStorageInterface.removeAllForTable()` — `org/h2/store/LobStorageInterface.java:81`
`LobStorageInterface.removeLob()` — `org/h2/store/LobStorageInterface.java:74`
`FileStoreOutputStream.close()` — `org/h2/store/FileStoreOutputStream.java:74`
`FileStoreOutputStream.write()` — `org/h2/store/FileStoreOutputStream.java:37`
`InDoubtTransaction.getState()` — `org/h2/store/InDoubtTransaction.java:44`
`InDoubtTransaction.getStateDescription()` — `org/h2/store/InDoubtTransaction.java:51`
`InDoubtTransaction.getTransactionName()` — `org/h2/store/InDoubtTransaction.java:70`
`InDoubtTransaction.setState()` — `org/h2/store/InDoubtTransaction.java:37`
`LobStorageRemoteInputStream.read()` — `org/h2/store/LobStorageRemoteInputStream.java:41`
`JSONBytesSource.normalize()` — `org/h2/util/json/JSONBytesSource.java:91`
`JSONBytesSource.parse()` — `org/h2/util/json/JSONBytesSource.java:28`
`JSONBytesSource.toString()` — `org/h2/util/json/JSONBytesSource.java:254`
`JSONByteArrayTarget.encodeString()` — `org/h2/util/json/JSONByteArrayTarget.java:46`
`JSONByteArrayTarget.endArray()` — `org/h2/util/json/JSONByteArrayTarget.java:156`
`JSONByteArrayTarget.endObject()` — `org/h2/util/json/JSONByteArrayTarget.java:139`
`JSONByteArrayTarget.getResult()` — `org/h2/util/json/JSONByteArrayTarget.java:246`
`JSONByteArrayTarget.isPropertyExpected()` — `org/h2/util/json/JSONByteArrayTarget.java:236`
`JSONByteArrayTarget.isValueSeparatorExpected()` — `org/h2/util/json/JSONByteArrayTarget.java:241`
`JSONByteArrayTarget.member()` — `org/h2/util/json/JSONByteArrayTarget.java:165`
`JSONByteArrayTarget.startArray()` — `org/h2/util/json/JSONByteArrayTarget.java:148`
`JSONByteArrayTarget.startObject()` — `org/h2/util/json/JSONByteArrayTarget.java:131`
`JSONByteArrayTarget.valueFalse()` — `org/h2/util/json/JSONByteArrayTarget.java:182`
`JSONByteArrayTarget.valueNull()` — `org/h2/util/json/JSONByteArrayTarget.java:175`
`JSONByteArrayTarget.valueNumber()` — `org/h2/util/json/JSONByteArrayTarget.java:196`
`JSONByteArrayTarget.valueString()` — `org/h2/util/json/JSONByteArrayTarget.java:211`
`JSONByteArrayTarget.valueTrue()` — `org/h2/util/json/JSONByteArrayTarget.java:189`
`JSONStringTarget.encodeString()` — `org/h2/util/json/JSONStringTarget.java:44`
`JSONStringTarget.endArray()` — `org/h2/util/json/JSONStringTarget.java:152`
`JSONStringTarget.endObject()` — `org/h2/util/json/JSONStringTarget.java:135`
`JSONStringTarget.getResult()` — `org/h2/util/json/JSONStringTarget.java:240`
`JSONStringTarget.isPropertyExpected()` — `org/h2/util/json/JSONStringTarget.java:230`
`JSONStringTarget.isValueSeparatorExpected()` — `org/h2/util/json/JSONStringTarget.java:235`
`JSONStringTarget.member()` — `org/h2/util/json/JSONStringTarget.java:161`
`JSONStringTarget.startArray()` — `org/h2/util/json/JSONStringTarget.java:144`
`JSONStringTarget.startObject()` — `org/h2/util/json/JSONStringTarget.java:127`
`JSONStringTarget.valueFalse()` — `org/h2/util/json/JSONStringTarget.java:178`
`JSONStringTarget.valueNull()` — `org/h2/util/json/JSONStringTarget.java:171`
`JSONStringTarget.valueNumber()` — `org/h2/util/json/JSONStringTarget.java:192`
`JSONStringTarget.valueString()` — `org/h2/util/json/JSONStringTarget.java:205`
`JSONStringTarget.valueTrue()` — `org/h2/util/json/JSONStringTarget.java:185`
`JSONStringSource.normalize()` — `org/h2/util/json/JSONStringSource.java:40`
`JSONStringSource.parse()` — `org/h2/util/json/JSONStringSource.java:28`
`JSONStringSource.toString()` — `org/h2/util/json/JSONStringSource.java:157`
`JSONValidationTargetWithUniqueKeys.endArray()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:66`
`JSONValidationTargetWithUniqueKeys.endObject()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:46`
`JSONValidationTargetWithUniqueKeys.getResult()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:150`
`JSONValidationTargetWithUniqueKeys.isPropertyExpected()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:140`
`JSONValidationTargetWithUniqueKeys.isValueSeparatorExpected()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:145`
`JSONValidationTargetWithUniqueKeys.member()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:75`
`JSONValidationTargetWithUniqueKeys.startArray()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:58`
`JSONValidationTargetWithUniqueKeys.startObject()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:38`
`JSONValidationTargetWithUniqueKeys.valueFalse()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:90`
`JSONValidationTargetWithUniqueKeys.valueNull()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:84`
`JSONValidationTargetWithUniqueKeys.valueNumber()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:102`
`JSONValidationTargetWithUniqueKeys.valueString()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:108`
`JSONValidationTargetWithUniqueKeys.valueTrue()`
`org/h2/util/json/JSONValidationTargetWithUniqueKeys.java:96`
`JSONValueTarget.endArray()` — `org/h2/util/json/JSONValueTarget.java:64`
`JSONValueTarget.endObject()` — `org/h2/util/json/JSONValueTarget.java:43`
`JSONValueTarget.getResult()` — `org/h2/util/json/JSONValueTarget.java:148`
`JSONValueTarget.isPropertyExpected()` — `org/h2/util/json/JSONValueTarget.java:138`
`JSONValueTarget.isValueSeparatorExpected()` — `org/h2/util/json/JSONValueTarget.java:143`
`JSONValueTarget.member()` — `org/h2/util/json/JSONValueTarget.java:74`
`JSONValueTarget.startArray()` — `org/h2/util/json/JSONValueTarget.java:56`
`JSONValueTarget.startObject()` — `org/h2/util/json/JSONValueTarget.java:35`
`JSONValueTarget.valueFalse()` — `org/h2/util/json/JSONValueTarget.java:89`
`JSONValueTarget.valueNull()` — `org/h2/util/json/JSONValueTarget.java:83`
`JSONValueTarget.valueNumber()` — `org/h2/util/json/JSONValueTarget.java:101`
`JSONValueTarget.valueString()` — `org/h2/util/json/JSONValueTarget.java:107`
`JSONValueTarget.valueTrue()` — `org/h2/util/json/JSONValueTarget.java:95`
`JSONValidationTargetWithoutUniqueKeys.endArray()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:59`
`JSONValidationTargetWithoutUniqueKeys.endObject()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:44`
`JSONValidationTargetWithoutUniqueKeys.getResult()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:136`
`JSONValidationTargetWithoutUniqueKeys.isPropertyExpected()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:126`
`JSONValidationTargetWithoutUniqueKeys.isValueSeparatorExpected()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:131`
`JSONValidationTargetWithoutUniqueKeys.member()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:67`
`JSONValidationTargetWithoutUniqueKeys.startArray()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:52`
`JSONValidationTargetWithoutUniqueKeys.startObject()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:37`
`JSONValidationTargetWithoutUniqueKeys.valueFalse()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:82`
`JSONValidationTargetWithoutUniqueKeys.valueNull()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:76`
`JSONValidationTargetWithoutUniqueKeys.valueNumber()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:94`
`JSONValidationTargetWithoutUniqueKeys.valueString()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:100`
`JSONValidationTargetWithoutUniqueKeys.valueTrue()`
`org/h2/util/json/JSONValidationTargetWithoutUniqueKeys.java:88`
`JSONTarget.endArray()` — `org/h2/util/json/JSONTarget.java:36`
`JSONTarget.endObject()` — `org/h2/util/json/JSONTarget.java:26`
`JSONTarget.getResult()` — `org/h2/util/json/JSONTarget.java:103`
`JSONTarget.isPropertyExpected()` — `org/h2/util/json/JSONTarget.java:89`
`JSONTarget.isValueSeparatorExpected()` — `org/h2/util/json/JSONTarget.java:96`
`JSONTarget.member()` — `org/h2/util/json/JSONTarget.java:44`
`JSONTarget.startArray()` — `org/h2/util/json/JSONTarget.java:31`
`JSONTarget.startObject()` — `org/h2/util/json/JSONTarget.java:21`
`JSONTarget.valueFalse()` — `org/h2/util/json/JSONTarget.java:58`
`JSONTarget.valueNull()` — `org/h2/util/json/JSONTarget.java:51`
`JSONTarget.valueNumber()` — `org/h2/util/json/JSONTarget.java:73`
`JSONTarget.valueString()` — `org/h2/util/json/JSONTarget.java:81`
`JSONTarget.valueTrue()` — `org/h2/util/json/JSONTarget.java:65`
`JsonConstructorUtils.jsonArrayAppend()` — `org/h2/util/json/JsonConstructorUtils.java:91`
`JsonConstructorUtils.jsonObjectAppend()` — `org/h2/util/json/JsonConstructorUtils.java:44`
`JsonConstructorUtils.jsonObjectFinish()` — `org/h2/util/json/JsonConstructorUtils.java:66`
`JSONArray.addTo()` — `org/h2/util/json/JSONArray.java:33`
`JSONArray.getArray()` — `org/h2/util/json/JSONArray.java:55`
`JSONArray.getElement()` — `org/h2/util/json/JSONArray.java:87`
`JSONArray.length()` — `org/h2/util/json/JSONArray.java:46`
`JSONObject.addTo()` — `org/h2/util/json/JSONObject.java:33`
`JSONObject.getFirst()` — `org/h2/util/json/JSONObject.java:60`
`JSONObject.getMembers()` — `org/h2/util/json/JSONObject.java:48`
`JSONItemType.includes()` — `org/h2/util/json/JSONItemType.java:41`
`JSONBoolean.addTo()` — `org/h2/util/json/JSONBoolean.java:30`
`JSONBoolean.getBoolean()` — `org/h2/util/json/JSONBoolean.java:43`
`JSONNumber.addTo()` — `org/h2/util/json/JSONNumber.java:22`
`JSONNumber.getBigDecimal()` — `org/h2/util/json/JSONNumber.java:31`
`JSONString.addTo()` — `org/h2/util/json/JSONString.java:20`
`JSONString.getString()` — `org/h2/util/json/JSONString.java:29`
`JSONValue.addTo()` — `org/h2/util/json/JSONValue.java:22`
`JSONValue.toString()` — `org/h2/util/json/JSONValue.java:25`
`JSONNull.addTo()` — `org/h2/util/json/JSONNull.java:22`
`JSONValidationTarget.getResult()` — `org/h2/util/json/JSONValidationTarget.java:18`
```
<!-- /generated -->

### 10.3.3 死锁解除
**图 10-13: 追踪选定牺牲者后回滚与唤醒的先后**

```text
<!-- 围栏 ch10:10-13 -->
<!-- 示意：死锁解除选牺牲者、回滚与唤醒的顺序 -->
┌──────────────────────────────────────────────────────────┐
│ 死锁解除：选出代价最小的事务当牺牲者，让它回滚           │
├──────────────────────────────────────────────────────────┤
│ A 等 B 的锁，B 等 A 的锁                                 │
│   A：doLock1 里等待 → 检查 B 是否也在等自己              │
│   B：同理，两个 session 都走进了 checkDeadlock           │
├──────────────────────────────────────────────────────────┤
│ 选牺牲者：先到者（checkDeadlock 的发起方）放弃           │
│   └─ 其它持有者一个都不动，只回滚发起方                  │
├──────────────────────────────────────────────────────────┤
│ 回滚：undo log 里的记录逐条写回旧值                      │
│   → 释放自己持有的锁 → notifyAll 唤醒等待者              │
│   → 把死锁异常抛给发起方的事务                           │
├──────────────────────────────────────────────────────────┤
│ 这样一次只牺牲一个事务，等待图立刻破环，不会两个都回滚。 │
└──────────────────────────────────────────────────────────┘

```

当检测到死锁时，当前等待的 session 会抛出 `DbException.get(ErrorCode.DEADLOCK_1)`：

```java
// MVTable.java:228-234
            if (checkDeadlock) {
                ArrayList<SessionLocal> sessions = checkDeadlock(session, null, null);
                if (sessions != null) {
                    throw DbException.get(ErrorCode.DEADLOCK_1,
                            getDeadlockDetails(sessions, lockType));
                }
            } else {
```

选为牺牲的 session 会释放它已持有的所有锁（通过异常传播，最终由上层事务管理代码回滚），使得线程死锁链得以解除。等待中的 session 可以继续执行。（如图 10-13 所示）

<!-- generated:failure -->

可恢复的错误返回见机制事实表。`org.h2.util`（5 条）、`org.h2.util.geometry`（5 条）、`org.h2.store`（5 条）、`org.h2.util.json`（5 条）；其余 423 条不在表内。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `NoSuchElementException` | `throw` | — | `org/h2/util/ByteStack.java:56` |
| `IllegalArgumentException` | `throw` | — | `org/h2/util/geometry/EWKBUtils.java:161` |
| `IOException` | 声明 `throws` | — | `org/h2/store/CountingReaderInputStream.java:44` |
| `DbException` | `throw` | DATA_CONVERSION_ERROR_1 | `org/h2/util/json/JSONByteArrayTarget.java:94` |
| `OutOfMemoryError` | `throw` | — | `org/h2/util/ByteStack.java:115` |
| `IllegalArgumentException` | `throw` | — | `org/h2/util/geometry/EWKBUtils.java:166` |
| `IOException` | 声明 `throws` | — | `org/h2/store/CountingReaderInputStream.java:54` |
| `IllegalStateException` | `throw` | — | `org/h2/util/json/JSONByteArrayTarget.java:141` |
| `IllegalArgumentException` | `throw` | — | `org/h2/util/CacheLRU.java:59` |
| `IllegalArgumentException` | `throw` | — | `org/h2/util/geometry/EWKBUtils.java:305` |
| `IOException` | 声明 `throws` | — | `org/h2/store/CountingReaderInputStream.java:61` |
| `IllegalStateException` | `throw` | — | `org/h2/util/json/JSONByteArrayTarget.java:158` |
| `IllegalStateException` | `throw` | This much cache memory is not supported: | `org/h2/util/CacheLRU.java:63` |
| `IllegalArgumentException` | `throw` | — | `org/h2/util/geometry/EWKBUtils.java:355` |
| `IOException` | 声明 `throws` | — | `org/h2/store/CountingReaderInputStream.java:68` |
| `IllegalStateException` | `throw` | — | `org/h2/util/json/JSONByteArrayTarget.java:167` |
| `DbException` | `throw` | getInvalidValueException | `org/h2/util/CacheLRU.java:90` |
| `IllegalArgumentException` | `throw` | — | `org/h2/util/geometry/EWKBUtils.java:384` |
| `IOException` | 声明 `throws` | — | `org/h2/store/CountingReaderInputStream.java:108` |
| `IllegalStateException` | `throw` | — | `org/h2/util/json/JSONByteArrayTarget.java:219` |
<!-- /generated -->

### 10.3.4 DFS 锁等待图遍历

MVTable 的死锁检测算法是 DFS 在锁等待图上的遍历。等待图的节点是 session，边从等待者指向持有者。以下展示了更复杂的场景：

```text
<!-- 围栏 ch10:DFS-a0671568 -->
┌──────────────────────────────────────────────────────────────────┐
│          DFS 锁等待图遍历 — 3 个 Session 的死锁                  │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  锁等待图:                                                       │
│                                                                  │
│       排他锁                 排他锁                 排他锁       │
│  S1 ────────────▶ T1 ◀──────────── S2 ────────────▶ T2           │
│  ▲                               │                               │
│  │                               │                               │
│  │                           排他锁                              │
│  └────────────────────────────── T3 ◀─── S3 (等待)               │
│                                                                  │
│  S1 持有 T1 排他锁, 等待 T2 排他锁                               │
│  S2 持有 T2 排他锁, 等待 T3 排他锁                               │
│  S3 持有 T3 排他锁, 等待 T1 排他锁                               │
│                                                                  │
│  DFS 遍历 (从 S3 开始检测死锁):                                  │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ checkDeadlock(S3, null, null)                        │        │
│  │   ├─ clash = S3, visited = {}                        │        │
│  │   ├─ visited.add(S3)                                 │        │
│  │   ├─ S3.getWaitForLock() = T1                        │        │
│  │   │   ↓                                              │        │
│  │   ├─ T1.checkDeadlock(S3, S3, {S3})                  │        │
│  │   │   ├─ lockExclusiveSession = S1                   │        │
│  │   │   ├─ S1.getWaitForLock() = T2                    │        │
│  │   │   │   ↓                                          │        │
│  │   │   ├─ T2.checkDeadlock(S1, S3, {S3})              │        │
│  │   │   │   ├─ lockExclusiveSession = S2               │        │
│  │   │   │   ├─ S2.getWaitForLock() = T3                │        │
│  │   │   │   │   ↓                                      │        │
│  │   │   │   ├─ T3.checkDeadlock(S2, S3, {S3})          │        │
│  │   │   │   │   ├─ lockExclusiveSession = S3           │        │
│  │   │   │   │   ├─ S3.getWaitForLock() = T1            │        │
│  │   │   │   │   │   ↓                                  │        │
│  │   │   │   │   ├─ T1.checkDeadlock(S3, S3, {S3})      │        │
│  │   │   │   │   │   ├─ clash == session → 找到环!      │        │
│  │   │   │   │   │   └─ return [] (空列表)              │        │
│  │   │   │   │   │                                      │        │
│  │   │   │   │   ├─ 收到 [] → 追加 S3                   │        │
│  │   │   │   │   └─ return [S3]                         │        │
│  │   │   │   │                                          │        │
│  │   │   │   ├─ 收到 [S3] → 追加 S2                     │        │
│  │   │   │   └─ return [S3, S2]                         │        │
│  │   │   │                                              │        │
│  │   │   ├─ 收到 [S3, S2] → 追加 S1                     │        │
│  │   │   └─ return [S3, S2, S1]                         │        │
│  │   │                                                  │        │
│  │   └─ 收到死锁路径 → 追加 S3 (起始 session)           │        │
│  │      final = [S3, S2, S1, S3]                        │        │
│  │      → throw DEADLOCK_1                              │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

<!-- generated:invariants -->

注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`org/h2/util/CacheTQ.java:14` 是命中的一例）：第10章下表只列检测到的条目，并不是源码里全部的不变量。
`org.h2.util`（13 条）、`org.h2.util.geometry`（2 条）、`org.h2.store`（5 条）；其余 9 条不在表内。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `An alternative cache implementation. This implementation uses two caches: an LRU cache and a FIFO cache. Entries are…` | `org/h2/util/CacheTQ.java:14` |
| 注释 | `EWKB format support for GEOMETRY data type. <p> This class provides limited support of EWKB. EWKB is based on…` | `org/h2/util/geometry/EWKBUtils.java:41` |
| 注释 | `must copy everything, because pos could be 0 and data may be still required` | `org/h2/store/Data.java:179` |
| 注释 | `The reference set. Must keep it, otherwise the references are garbage collected first and thus never enqueued.` | `org/h2/util/CloseWatcher.java:29` |
| 注释 | `Never write SRID in inner objects` | `org/h2/util/geometry/EWKBUtils.java:138` |
| 注释 | `Open a file at the given location. @param name: the file name @param mode: the mode @param mustExist: whether the file…` | `org/h2/store/DataHandler.java:31` |
| 注释 | `Returns current timestamp using the specified instant for its value. @param timeZone: the time zone @param now…` | `org/h2/util/DateTimeUtils.java:139` |
| 注释 | `Get the list of database files. @param dir: the directory (must be normalized) @param db: the database name (null for…` | `org/h2/store/FileLister.java:88` |
| 注释 | `Get the SQL statement of this expression. This may not always be the original SQL statement, specially after…` | `org/h2/util/HasSQL.java:54` |
| `assert` | `a = true` | `org/h2/store/FileStore.java:44` |
| 注释 | `Copy data from the input FileChannel to the output stream. Both source and destination are kept open. @param in: the…` | `org/h2/util/IOUtils.java:197` |
| `assert` | `(length >= 0)` | `org/h2/store/LobStorageRemoteInputStream.java:54` |
| 注释 | `Convert this list to an array. The target array must be big enough. @param array: the target array` | `org/h2/util/IntArray.java:136` |
| 注释 | `Round the value up to the next block size. The block size must be a power of two. As an example, using the block size…` | `org/h2/util/MathUtils.java:37` |
| 注释 | `Round the value up to the next block size. The block size must be a power of two. As an example, using the block size…` | `org/h2/util/MathUtils.java:51` |
| 注释 | `this never reduces randomness` | `org/h2/util/MathUtils.java:106` |
| 注释 | `Returns a driver. The H2 driver does not support any properties. @param properties: must be null or empty list.…` | `org/h2/util/OsgiDataSourceFactory.java:139` |
| 注释 | `Constants below must be sorted` | `org/h2/util/ParserUtil.java:22` |
| 注释 | `Constants above must be sorted` | `org/h2/util/ParserUtil.java:469` |
| 注释 | `The elements from m to n are always kept ascending right to left. This keeps the dip in the interesting region.` | `org/h2/util/Permutations.java:53` |
<!-- /generated -->

### 10.3.5 死锁解除流程
**图 10-14: 描绘死锁从被检测到被解除的时序**

```text
<!-- 围栏 ch10:10-14 -->
<!-- 示意：死锁从检测到解除的时序 -->
┌──────────────────────────────────────────────────────────┐
│                                                          │
│ 死锁解除的时序：检测 → 抛异常 → 回滚 → 唤醒              │
│                                                          │
│   A 请求排他锁                                           │
│      │ 等待中，发现等待链回到自己                        │
│      ▼                                                   │
│   checkDeadlock 返回环 [A, B]                            │
│      │                                                   │
│      ▼                                                   │
│   抛 DbException: deadlock detected                      │
│      │                                                   │
│      ▼                                                   │
│   A 的事务回滚：undo log 逐条写回旧值，释放 A 的锁，出队 │
│      │ notifyAll                                         │
│      ▼                                                   │
│   B 醒来：条件成立 → doLock2 → 持有锁，继续执行          │
└──────────────────────────────────────────────────────────┘

```

当检测到死锁时，被选为牺牲的 session 需要释放所有已持有的锁，让等待锁的 session 继续执行，如图 10-14 所示：

```text
<!-- 围栏 ch10:Session_A-840e7bf0 -->
┌──────────────────────────────────────────────────────────────────┐
│              死锁解除与事务回滚流程                              │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  步骤 1: 检测死锁                                                │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ Session_A 在 doLock1() 中检测到死锁                  │        │
│  │ checkDeadlock(A, null, null) 返回非空列表 [A,B,A]    │        │
│  └──────────────────────────────────────────────────────┘        │
│         │                                                        │
│         ▼                                                        │
│  步骤 2: 抛出异常                                                │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ throw DbException.get(DEADLOCK_1,                    │        │
│  │     "Session A: Table T1 lock. Session B: Table T2") │        │
│  └──────────────────────────────────────────────────────┘        │
│         │                                                        │
│         ▼                                                        │
│  步骤 3: 异常向上传播                                            │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ doLock1() → lock() → MVTable.lockMVTable()           │        │
│  │   → Command.update() → Session.commit() 捕获异常     │        │
│  └──────────────────────────────────────────────────────┘        │
│         │                                                        │
│         ▼                                                        │
│  步骤 4: 事务回滚                                                │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ Session_A.rollback():                                │        │
│  │   ├─ 遍历 undo log, 撤销所有修改                     │        │
│  │   ├─ 释放所有已持有的锁 (MVTable.unlock())           │        │
│  │   │   └─ unlock() → notifyAll()                      │        │
│  │   └─ 清空 undo log                                   │        │
│  └──────────────────────────────────────────────────────┘        │
│         │                                                        │
│         ▼                                                        │
│  步骤 5: 唤醒等待者                                              │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ unlock() 中的 notifyAll() 唤醒队列中的等待 session   │        │
│  │ 被唤醒的 session 重新尝试获取锁                      │        │
│  │ 死锁链已打破, 锁获取成功                             │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  死锁解除后的锁等待图:                                           │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 前:  S1→T1→S2→T2→S3→T3→S1 (环)                       │        │
│  │ 回滚 S1 后:                                          │        │
│  │     S1 释放 T1 的锁                                  │        │
│  │     S3 获取到 T1 的锁 (S3 是 T1 的等待者)            │        │
│  │     S2 等待 T3 (S3 持有)                             │        │
│  │     环被打破！                                       │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
## 10.4 隔离级别实现

H2 的 MVStore 引擎通过 `TransactionMap` 和快照机制实现了 SQL 标准的四种隔离级别。外加 SNAPSHOT 隔离级别。（如图 10-15 所示）

**核心文件**: `org/h2/mvstore/tx/TransactionMap.java`, `org/h2/engine/IsolationLevel.java`

### 10.4.1 隔离级别对比

**图 10-15: 对比 getFromSnapshot() 按隔离级别分出的读路径**

```text
<!-- 围栏 ch10:10-15 -->
<!-- 示意：getFromSnapshot() 按隔离级别分出的三条读路径；分支取自该方法 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ TransactionMap.getFromSnapshot(key)   [TransactionMap.java:466]                                │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ switch (transaction.isolationLevel)                                                            │
│                                                                                                │
│ READ_UNCOMMITTED                                                                               │
│   └─ getStatementSnapshot() → map.get(snapshot.root.root, key)                                 │
│        └─ data.getCurrentValue()     当前值，不过滤 operationId                                │
│                                                                                                │
│ REPEATABLE_READ / SNAPSHOT / SERIALIZABLE                                                      │
│   └─ transaction.hasChanges() ?                                                                │
│        有：statementSnapshot 里 operationId 属于自己 → getCurrentValue()                       │
│        无：继续往下，落到 READ_COMMITTED 那条路径                                              │
│                                                                                                │
│ READ_COMMITTED / default                                                                       │
│   └─ getSnapshot()                                                                             │
│        └─ getFromSnapshot(root, committingTransactions, key)                                   │
│             跳过未提交；committing 位图里的当作已提交                                          │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

```text
<!-- 围栏 ch10:READ_UNCOMMITTED-8cda6205 -->
┌─────────────────────────────────────────────────────────────┐
│  隔离级别实现对比                                           │
├──────────────┬──────────────────┬───────────────────────────┤
│  隔离级别     │ 实现类/策略       │ 行为特征                │
├──────────────┼──────────────────┼───────────────────────────┤
│ READ_UNCOMMITTED│ 直接返回值   │能读取到其他事务未提交的数据│
│              │ (getCurrentValue)│ 脏读可能                  │
├──────────────┼──────────────────┼───────────────────────────┤
│ READ_COMMITTED│ 读快照(语句级)  │ 只能读取已提交的数据      │
│              │ + 空读          │ 不可重复读可能             │
├──────────────┼──────────────────┼───────────────────────────┤
│ REPEATABLE_READ│ 事务开始快照  │ 同一事务内多次读取结果一致 │
│              │ + 自己的修改    │ 幻读可能                   │
├──────────────┼──────────────────┼───────────────────────────┤
│ SNAPSHOT     │ 事务开始快照    │ 完全的快照隔离             │
│              │ (完整快照)      │ 无幻读，无不可重复读       │
├──────────────┼──────────────────┼───────────────────────────┤
│ SERIALIZABLE │ 快照 + 冲突检测 │ 可串行化，检测读写冲突     │
│              │ (RepeatableRead)│ 可能串行化失败             │
└──────────────┴──────────────────┴───────────────────────────┘
```
### 10.4.2 TransactionMap 的迭代器实现
**图 10-16: 隔离级别实现对比**

```text
<!-- 围栏 ch10:10-16 -->
<!-- 示意：chooseIterator() 按隔离级别选出的三个迭代器与各自取的快照 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ TransactionMap.chooseIterator(from, to, reverse, forEntries)                                   │
│     [TransactionMap.java:888]                                                                  │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ READ_UNCOMMITTED                                                                               │
│   └─ new UncommittedIterator(this, from, to, reverse, forEntries)                              │
│        快照：createSnapshot()      不检查 operationId                                          │
│                                                                                                │
│ REPEATABLE_READ / SNAPSHOT / SERIALIZABLE                                                      │
│   ├─ hasChanges → new RepeatableIterator(...)                                                  │
│   │     快照：getSnapshot()（事务级）＋ getStatementSnapshot() 游标                            │
│   │           （自己的未提交修改按 operationId 单独合并）                                      │
│   └─ 其余 → 落到下一档                                                                         │
│                                                                                                │
│ READ_COMMITTED / default                                                                       │
│   └─ new CommittedIterator(this, from, to, reverse, forEntries)                                │
│        快照：createSnapshot()      过滤 operationId                                            │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 三个类都直接继承 TMIterator；UncommittedIterator 另作唯一索引的                                │
│ ValidationIterator 的基类，别处不共用                                                          │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

TransactionMap 根据隔离级别使用不同的迭代器，如图 10-16 所示。

**READ_UNCOMMITTED -> `UncommittedIterator`**：
始终返回数据的当前值，即使其他事务尚未提交。这是性能最高但最不安全的级别。

**READ_COMMITTED -> `CommittedIterator`**：
每次读取时获取当前已提交数据的快照。如果在同一事务内两次读取之间其他事务提交了修改，第二次读到的结果可能不同（不可重复读）。

```java
// TransactionMap.getFromSnapshot() → READ_COMMITTED (第 486-489 行)
default:
    Snapshot<K,VersionedValue<V>> snapshot = getSnapshot();
    return getFromSnapshot(snapshot.root, snapshot.committingTransactions, key);
```

其中 `getSnapshot()` 返回 `statementSnapshot`（语句级快照），每次获取时可能不同。

**REPEATABLE_READ / SNAPSHOT -> `RepeatableIterator`**：
在事务首次读取时创建快照（`promoteSnapshot()`）。此后所有读取基于同一快照：

```java
// TransactionMap.java:539-543
void promoteSnapshot() {
    if (snapshot == null) {
        snapshot = statementSnapshot;  // 将语句快照提升为事务快照
    }
}
```

**SERIALIZABLE**：基于 `RepeatableIterator`，但增加额外的写-写冲突检测。`RepeatableReadLockDecisionMaker` 在 `TxDecisionMaker` 基础上会检查读取是否与已提交的更新冲突。

```text
<!-- 围栏 ch10:TransactionMap-57cf373b -->
┌──────────────────────────────────────────────────────────────────┐
│              TransactionMap 迭代器实现对比                       │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  迭代器类型        │ 隔离级别           │ 快照策略      │ 读现象 │
│  ─────────────────┼──────────────────┼─────────────┼──────────   │
│                    │                   │              │          │
│  Uncommitted      │ READ_UNCOMMITTED  │ 无快照        │ 脏读可能 │
│  Iterator         │                   │ getCurrent()  │          │
│                    │                   │              │          │
│  ─────────────────┼──────────────────┼─────────────┼──────────   │
│                    │                   │              │          │
│  Committed        │ READ_COMMITTED    │ 语句级快照    │不可重复读│
│  Iterator         │                   │ (每次读取刷新) │         │
│                    │                   │              │          │
│  ─────────────────┼──────────────────┼─────────────┼──────────   │
│                    │                   │              │          │
│  Repeatable       │ REPEATABLE_READ   │ 事务级快照    │ 幻读可能 │
│  Iterator         │                   │ (promoteSnapshot)│       │
│                    │                   │              │          │
│  ─────────────────┼──────────────────┼─────────────┼──────────   │
│                    │                   │              │          │
│  Repeatable       │ SNAPSHOT          │ 事务开始快照  │ 无幻读   │
│  Iterator         │                   │ (begin时)     │          │
│                    │                   │              │          │
│  ─────────────────┼──────────────────┼─────────────┼──────────   │
│                    │                   │              │          │
│  Repeatable       │ SERIALIZABLE      │ 事务开始快照  │ 无幻读   │
│  Iterator +       │                   │ + Serializable│ + 串行化 │
│  ConflictCheck    │                   │   冲突检测     │ 失败可能│
│                                                                  │
│  数据可见性算法:                                                 │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 对于每个键值对, 迭代器检查:                          │        │
│  │  1. operationId == NO_OPERATION_ID? → 已提交, 可见   │        │
│  │  2. transactionId == 当前事务? → 自己的修改, 可见    │        │
│  │  3. 在 committingTransactions 中? → 视为已提交       │        │
│  │  4. 否则 → 未提交, 跳过或返回 committedValue         │        │
│  │                                                      │        │
│  │ 不同迭代器的区别在于 "快照" 的创建时机:              │        │
│  │ - Uncommitted: 不检查 operationId                    │        │
│  │ - Committed: 每语句创建新快照                        │        │
│  │ - Repeatable: 首次读取创建快照, 后续复用             │        │
│  │ - Snapshot: 事务开始时创建快照, 后续复用             │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.4.3 语句快照与事务快照
**图 10-17: 对比两个快照字段各由谁写、何时写**

```text
<!-- 围栏 ch10:10-17 -->
<!-- 示意：两个快照字段各由谁写、何时写；调用取自 Transaction.markStatementStart() -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ TransactionMap   [TransactionMap.java:61,66]                                                   │
│   snapshot          事务级：promoteSnapshot() 之后不再变                                       │
│   statementSnapshot 语句级：每语句重建，语句结束置 null                                        │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 一条语句：                                                                                     │
│                                                                                                │
│ Transaction.markStatementStart(maps)                                                           │
│   do { SET 语句快照 = new Snapshot(map.flushAndGetRoot(),                                      │
│                                  committingTransactions.bits)                                  │
│      } while (committingTransactions 变了)   ← 等到没有提交在飞                                │
│   然后 promoteSnapshot():  snapshot == null ? 语句快照 : 不变                                  │
│                                                                                                │
│ 语句执行中的每个 get()／iterator()                                                             │
│   ├─ READ_COMMITTED        → getSnapshot()          ← 语句快照                                 │
│   └─ REPEATABLE_READ 以上   → getSnapshot()          ← 已提升的事务快照                        │
│                                                                                                │
│ Transaction.markStatementEnd()                                                                 │
│   ├─ allowNonRepeatableRead() → releaseSnapshot()                                              │
│   └─ 每个 TransactionMap.setStatementSnapshot(null)                                            │
│                                                                                                │
│ 标记事务结束 markTransactionEnd()                                                              │
│   └─ !allowNonRepeatableRead() → releaseSnapshot()                                             │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

TransactionMap 维护两个快照。如图 10-17 所示：

```java
// TransactionMap.java:61-66
    private Snapshot<K,VersionedValue<V>> snapshot;
    // ...
    private Snapshot<K,VersionedValue<V>> statementSnapshot;
```

- **statementSnapshot**：在每个语句开始时创建（或重置）
- **snapshot**：在事务中首次写入或显式设置时创建

```java
// TransactionMap.java:527-532
    Snapshot<K,VersionedValue<V>> getSnapshot() {
        return snapshot == null ? createSnapshot() : snapshot;
    }

    Snapshot<K,VersionedValue<V>> getStatementSnapshot() {
        return statementSnapshot == null ? createSnapshot() : statementSnapshot;
```

对于 REPEATABLE_READ 及更高隔离级别。`snapshot` 一旦创建就不会改变，保持可重复读。

### 10.4.4 迭代器选择决策树

TransactionMap 根据隔离级别选择不同的迭代器类型。以下决策树展示了完整的迭代器选择逻辑：

```text
<!-- 围栏 ch10:TransactionMap-fda1dd37 -->
┌──────────────────────────────────────────────────────────────────┐
│              TransactionMap 迭代器选择决策树                     │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  TransactionMap.iterator(key, isolationLevel)                    │
│       │                                                          │
│       ▼                                                          │
│  isolationLevel?                                                 │
│       │                                                          │
│       ├── READ_UNCOMMITTED ───────────────────────────────────┐  │
│       │   │                                                    │ │
│       │   ▼                                                    │ │
│       │  new UncommittedIterator(map, root, cTx)               │ │
│       │   │                                                    │ │
│       │   ├── getCurrentValue() 直接返回 (不过滤 operationId)    │  │
│       │   ├── 能看到所有未提交的修改                             │  │
│       │   ├── 高性能: 不需要版本检查                             │  │
│       │   └── 脏读风险: 可能读到回滚的数据                       │  │
│       │                                                        │ │
│       ├── READ_COMMITTED ────────────────────────────────────┐   │
│       │   │                                                    │ │
│       │   ▼                                                    │ │
│       │  new CommittedIterator(map, statementSnapshot)           │  │
│       │   │                                                    │ │
│       │   ├── 每次创建新的 statementSnapshot                     │  │
│       │   ├── 过滤 operationId, 只返回已提交的值                 │  │
│       │   ├── 同一事务内多次调用可能得到不同结果                 │  │
│       │   └── 不可重复读 (Non-Repeatable Read) 可能              │  │
│       │                                                        │ │
│       ├── REPEATABLE_READ ──────────────────────────────────┐    │
│       │   │                                                    │ │
│       │   ▼                                                    │ │
│       │  new RepeatableIterator(map, transactionSnapshot)        │  │
│       │   │                                                    │ │
│       │   ├── promoteSnapshot() 将语句快照提升为事务快照         │  │
│       │   ├── 同一事务内永远使用同一快照                         │  │
│       │   ├── 不可重复读被消除                                   │  │
│       │   ├── 幻读 (Phantom Read) 仍然可能                       │  │
│       │   └── 写入时使用 RepeatableReadLockDecisionMaker         │  │
│       │                                                        │ │
│       ├── SNAPSHOT ─────────────────────────────────────────┐    │
│       │   │                                                    │ │
│       │   ▼                                                    │ │
│       │  new RepeatableIterator(map, transactionSnapshot)        │  │
│       │   │                                                    │ │
│       │   ├── 与 REPEATABLE_READ 使用相同迭代器                  │  │
│       │   ├── 但快照在事务开始时创建 (不是首次读取时)            │  │
│       │   ├── 幻读也被消除 (因为是事务开始快照)                  │  │
│       │   └── 写入时检测写-写冲突                                │  │
│       │                                                        │ │
│       └── SERIALIZABLE ────────────────────────────────────┐     │
│           │                                                    │ │
│           ▼                                                    │ │
│          new RepeatableIterator(map, transactionSnapshot)        │  │
│           │                                                    │ │
│           ├── 与 REPEATABLE_READ 使用相同迭代器                  │  │
│           ├── 但增加 SerializableChecker 在读后验证              │  │
│           ├── 如果读取范围在事务期间被其他事务修改 → 失败        │  │
│           └── 可能抛出 SERIALIZATION_FAILURE                     │  │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.4.5 隔离级别对比: 读现象
**图 10-18: 对比五种隔离级别下允许的读现象**

```text
<!-- 围栏 ch10:10-18 -->
<!-- 示意：五种隔离级别各允许哪些读现象，判据是读的时候复用哪一级快照 -->
┌────────────────────┬────────┬────────┬────────┬─────────┬────────┐
│读现象              │      RU│      RC│      RR│ SNAPSHOT│     SER│
├────────────────────┼────────┼────────┼────────┼─────────┼────────┤
│脏读 读到未提交     │    允许│    禁止│    禁止│     禁止│    禁止│
├────────────────────┼────────┼────────┼────────┼─────────┼────────┤
│不可重复读          │    允许│    允许│    禁止│     禁止│    禁止│
├────────────────────┼────────┼────────┼────────┼─────────┼────────┤
│幻读 范围内多出行   │    允许│    允许│    允许│     禁止│    禁止│
├────────────────────┼────────┼────────┼────────┼─────────┼────────┤
│串行化失败          │  不检测│  不检测│  不检测│   不检测│    可能│
└────────────────────┴────────┴────────┴────────┴─────────┴────────┘

```

不同的隔离级别在不同的并发场景下会出现不同的读现象（脏读、不可重复读、幻读）。以下对比展示了各种隔离级别在不同场景下的行为，如图 10-18 所示：

```text
<!-- 围栏 ch10:READ_UNCOMMITTED-447b2ea2 -->
┌──────────────────────────────────────────────────────────────────┐
│      READ_UNCOMMITTED vs READ_COMMITTED vs REPEATABLE_READ       │
│                        隔离级别对比实验                          │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  场景 1: 脏读 (Dirty Read)                                       │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 时间  │ 事务 A                      │ 事务 B         │        │
│  ├──────────────────────────────────────────────────────┤        │
│  │ T1   │ BEGIN                       │ BEGIN           │        │
│  │ T2   │                             │ UPDATE x=200    │        │
│  │ T3   │ SELECT x                    │                 │        │
│  │ T4   │                             │ ROLLBACK        │        │
│  │      │                             │ (x 回到 100)    │        │
│  │      │                             │                 │        │
│  │      │ READ_UNCOMMITTED: 读到 200 (脏读! 被回滚了)   │        │
│  │      │ READ_COMMITTED:    读到 100 (正确的已提交值)  │        │
│  │      │ REPEATABLE_READ:   读到 100                   │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  场景 2: 不可重复读 (Non-Repeatable Read)                        │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 时间  │ 事务 A                      │ 事务 B         │        │
│  ├──────────────────────────────────────────────────────┤        │
│  │ T1   │ BEGIN                       │ BEGIN           │        │
│  │ T2   │ SELECT x → 100             │                  │        │
│  │ T3   │                             │ UPDATE x=200    │        │
│  │ T4   │                             │ COMMIT          │        │
│  │ T5   │ SELECT x → ?               │                  │        │
│  │      │                             │                 │        │
│  │      │ READ_UNCOMMITTED: 200 (看到最新但可能脏)      │        │
│  │      │ READ_COMMITTED:    200 (快照变了)             │        │
│  │      │ REPEATABLE_READ:   100 (同一事务快照)         │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  场景 3: 幻读 (Phantom Read)                                     │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 时间  │ 事务 A                      │ 事务 B         │        │
│  ├──────────────────────────────────────────────────────┤        │
│  │ T1   │ BEGIN                       │ BEGIN           │        │
│  │ T2   │ SELECT COUNT(*) → 100      │                  │        │
│  │ T3   │                             │ INSERT (new)    │        │
│  │ T4   │                             │ COMMIT          │        │
│  │ T5   │ SELECT COUNT(*) → ?        │                  │        │
│  │      │                             │                 │        │
│  │      │ ALL (包括 REPEATABLE_READ): 101               │        │
│  │      │ 因为快照不防止幻读!                           │        │
│  │      │ SNAPSHOT 隔离级别: 100 (防止幻读)             │        │
│  │      │ SERIALIZABLE:    100 (防止幻读)               │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.4.6 快照创建时机
**图 10-19: 隔离级别对比实验**

```text
<!-- 围栏 ch10:10-19 -->
<!-- 示意：每种隔离级别的快照由谁创建、何时创建、何时释放 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 谁创建、何时创建、何时释放                                                                     │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ READ_UNCOMMITTED                                                                               │
│   创建：无事务快照（语句快照仅作游标，读的是 getCurrentValue()）                               │
│   释放：语句结束即可失效                                                                       │
│                                                                                                │
│ READ_COMMITTED                                                                                 │
│   创建：每条语句开始时 markStatementStart() → setStatementSnapshot(Snapshot(…))                │
│   释放：markStatementEnd() → setStatementSnapshot(null)                                        │
│                                                                                                │
│ REPEATABLE_READ                                                                                │
│   创建：首次 promoteSnapshot() ← 复制当时的语句快照（懒提升）                                  │
│   释放：markTransactionEnd() → releaseSnapshot()                                               │
│                                                                                                │
│ SNAPSHOT                                                                                       │
│   创建：事务开始时第一条语句的语句快照，随后立即 promoteSnapshot()                             │
│   释放：markTransactionEnd() → releaseSnapshot()                                               │
│                                                                                                │
│ SERIALIZABLE                                                                                   │
│   创建：同 SNAPSHOT                                                                            │
│   释放：markTransactionEnd() → releaseSnapshot()                                               │
│   另加：提交前的可串行化冲突检测                                                               │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

不同隔离级别的快照创建时机不同，这直接影响了数据的可见性范围，如图 10-19 所示：

```text
<!-- 围栏 ch10:READ_UNCOMMITTED-73fb544c -->
┌──────────────────────────────────────────────────────────────────┐
│              快照创建时机 (按隔离级别)                           │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  READ_UNCOMMITTED: 无快照                                        │
│  ─────────────────────────────────────────────                   │
│  时间线: ──[语句1]────[语句2]────[语句3]──                       │
│  快照:    无, 总是读取最新值                                     │
│                                                                  │
│  READ_COMMITTED: 语句级快照                                      │
│  ─────────────────────────────────────────────                   │
│  时间线: ──[语句1]────[语句2]────[语句3]──                       │
│               ↓         ↓         ↓                              │
│           快照1      快照2      快照3                            │
│           (每个语句开始都创建新快照)                             │
│                                                                  │
│  REPEATABLE_READ: 首次读取时创建事务快照                         │
│  ─────────────────────────────────────────────                   │
│  时间线: ──[语句1]────[语句2]────[语句3]──                       │
│               ↓                                                  │
│        promoteSnapshot() → 事务快照                              │
│             └── 复用同一快照 ── 复用 ──                          │
│                                                                  │
│  SNAPSHOT: 事务开始时创建快照                                    │
│  ─────────────────────────────────────────────                   │
│  时间线: ──BEGIN────[语句1]────[语句2]────[语句3]──              │
│               ↓                                                  │
│        createSnapshot() → 事务快照                               │
│             └── 复用同一快照 ─────── 复用 ────────               │
│                                                                  │
│  SERIALIZABLE: 事务开始时创建快照                                │
│  ─────────────────────────────────────────────                   │
│  时间线: ──BEGIN────[语句1]────[语句2]────[语句3]──              │
│               ↓                                                  │
│        createSnapshot() → 事务快照 + 额外冲突检测                │
│             └── 复用同一快照 ─────── 复用 ────────               │
│             └── 提交时检查 Serializable 冲突                     │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

<!-- generated:deps -->

下表把第10章所在包的项目内包依赖与标准库/第三方导入分开列出：项目内依赖参与反向依赖与改动传播判断。外部导入只说明运行依赖；括号内数字为 import 出现次数。

| 包 | 项目内依赖（前 4） | 外部依赖（前 4，标准库/第三方） |
| --- | --- | --- |
| `org.h2.util` | `org.h2`, `org.h2.store`, `org.h2.mvstore`, `org.h2.engine` | `org.h2.util.DateTimeTemplate` |
| `org.h2.util.geometry` | `org.h2.util`, `org.h2` | — |
| `org.h2.store` | `org.h2`, `org.h2.store.fs`, `org.h2.util` | — |
| `org.h2.util.json` | `org.h2` | — |
<!-- /generated -->

## 10.5 RootReference CAS 无锁读

**核心文件**: `org/h2/mvstore/RootReference.java`, `mvstore/MVMap.java`。（如图 10-20 所示）

MVMap 的根节点使用 `AtomicReference<RootReference>` 管理。这是 MVStore 无锁并发读的核心机制。

### 10.5.1 RootReference 的不可变性

**图 10-20: 拆解 CAS 的整对象替换**

```text
<!-- 围栏 ch10:10-20 -->
<!-- 示意：不可变 RootReference 靠整对象替换：写方造新对象再 CAS，读方只见旧或新 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ RootReference  final class   [RootReference.java:21]                                           │
│   final Page<K,V> root          根页（整棵树的状态）                                           │
│   final long version            写版本                                                         │
│   final long updateCounter      成功更新次数                                                   │
│   final long updateAttemptCounter  尝试次数                                                    │
│   private final byte holdCount  重入锁计数                                                     │
│   private final long ownerId    锁持有者线程                                                   │
│   volatile RootReference previous  版本链上一跳                                                │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 写方                                   读方                                                    │
│   old = map.root.get()                   old = map.root.get()                                  │
│   new = new RootReference(old, …)        root = old.root                                       │
│   map.compareAndSetRoot(old, new)        遍历 root（不加锁）                                   │
│     成功 → 读者下一次 get() 见到 new                                                           │
│     失败 → 重读 old，从头再算                                                                  │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 字段全 final，只有整对象可见与不可见两种状态，没有半改好的中间态                               │
│ updateCounter 只在构造时 +1，新对象记着走了几次才算成功                                        │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

`RootReference` 是一个不可变对象（`final` 字段），包含：

```java
// RootReference.java:16-256
public final class RootReference<K,V> {

    /**
     * The root page.
     */
    public final Page<K,V> root;
    /**
     * The version used for writing.
        // ...
                ", append=" + getAppendCounter() +
                ")";
    }
}
```
```text
<!-- 围栏 ch10:RootReference-03cece0c -->
┌────────────────────────────────────────────────────────────────────────┐
│              RootReference 不可变对象结构                              │
├────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  RootReference<K,V> (final class, 所有字段 final 或 volatile)          │
│  ┌───────────────────────────────────────────────────────┐             │
│  │                                                       │             │
│  │  ┌───────────────────────────────────────────────┐    │             │
│  │  │ root (final Page<K,V>)                        │    │             │
│  │  │   └─ B-Tree 根页面的引用                      │    │             │
│  │  │   └─ 指向当前可见的 B-Tree 最新状态           │    │             │
│  │  └───────────────────────────────────────────────┘    │             │
│  │                                                       │             │
│  │  ┌───────────────────────────────────────────────┐    │             │
│  │  │ version (final long)                          │    │             │
│ ││   └─ 创建时的 MVStore 全局版本号                 │    │             │
│ ││   └─ 用于 MVCC 快照比较                          │    │             │
│  │  └───────────────────────────────────────────────┘    │             │
│  │                                                       │             │
│  │  ┌───────────────────────────────────────────────┐    │             │
│  │  │ holdCount (final byte) + ownerId (final long) │    │             │
│  │  │   └─ 可重入写锁计数                           │    │             │
│  │  │   └─ holdCount=0 → 未锁定 (可读)              │    │             │
│  │  │   └─ holdCount>0 → 被 ownerId 线程锁定        │    │             │
│  │  └───────────────────────────────────────────────┘    │             │
│  │                                                       │             │
│  │  ┌───────────────────────────────────────────────┐    │             │
│  │  │ previous (volatile RootReference<K,V>)        │    │             │
│ ││   └─ 指向上一个版本的 RootReference              │    │             │
│  │  │   └─ 构成版本链: v5 → v4 → v3 → ...           │    │             │
│ ││   └─ volatile: 保证版本链可见性                  │    │             │
│  │  └───────────────────────────────────────────────┘    │             │
│  │                                                       │             │
│  │  ┌───────────────────────────────────────────────┐    │             │
│  │  │ updateCounter (final long)                    │    │             │
│  │  │   └─ 成功 CAS 更新次数                        │    │             │
│  │  └───────────────────────────────────────────────┘    │             │
│  │                                                       │             │
│  │  ┌───────────────────────────────────────────────┐    │             │
│  │  │ updateAttemptCounter (final long)             │    │             │
│  │  │   └─ CAS 尝试总次数 (含失败)                  │    │             │
│  │  │   └─ ratio = attemptCounter / counter         │    │             │
│  │  │   └─ 用于估算竞争程度, 指导退避策略           │    │             │
│  │  └───────────────────────────────────────────────┘    │             │
│  │                                                       │             │
│  │  ┌───────────────────────────────────────────────┐    │             │
│  │  │ appendCounter (final byte)                    │    │             │
│  │  │   └─ append buffer 占用量                     │    │             │
│  │  └───────────────────────────────────────────────┘    │             │
│  │                                                       │             │
│  └───────────────────────────────────────────────────────┘             │
│                                                                        │
│  不可变性的意义:                                                       │
│  ┌───────────────────────────────────────────────────────┐             │
│  │ 一旦创建, 所有字段不可修改 (除 previous 为 volatile)  │             │
│  │ → 读操作不需要锁: root.get() 后直接读取字段           │             │
│  │ → 写操作创建新对象: CAS 替换整个 RootReference        │             │
│  │ → 旧版本继续可用: 通过 previous 链访问历史版本        │             │
│  └───────────────────────────────────────────────────────┘             │
│                                                                        │
└────────────────────────────────────────────────────────────────────────┘
```
### 10.5.2 CAS 更新机制
**图 10-21: 标注 CAS 更新前的两个判据与两种结局**

```text
<!-- 围栏 ch10:10-21 -->
<!-- 示意：一次 CAS 的两个判据与两种结局；判据取自 RootReference.tryUpdate() -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ RootReference.tryUpdate(updatedRootReference)   [RootReference.java:205]                       │
│   assert canUpdate()                                                                           │
│   return root.map.compareAndSetRoot(this, updatedRootReference)                                │
│                                             ? updatedRootReference : null                      │
│                                                                                                │
│ MVMap.compareAndSetRoot(expected, updated)      [MVMap.java:864]                               │
│   return root.compareAndSet(expected, updated)   root 为 AtomicReference                       │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 进门先判 canUpdate() = isFree() || ownerId == 当前线程                                         │
│   isFree() 即 holdCount == 0：没人持锁，任何线程都可换                                         │
│   ownerId 是自己：重入的持有者可以接着换                                                       │
│   别人持锁：连 tryUpdate 都不进，由 tryLock() 的退避处理                                       │
│                                                                                                │
│ 再判引用是否还是自己读到的那个                                                                 │
│   仍是 this  → CAS 成功，新对象生效                                                            │
│   已被换走   → CAS 返回 false，tryUpdate 返回 null，调用方重读再试                             │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ AtomicReference<RootReference> root   [MVMap.java:45]                                          │
│   一个字段承载整棵树的状态：换引用即换根，读者永不阻塞                                         │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

`MVMap` 的根引用声明为 `AtomicReference<RootReference>`。所有对 B-Tree 结构的修改都通过 CAS 操作完成，如图 10-21 所示：

```java
// MVMap.java:45-45
private final AtomicReference<RootReference<K,V>> root;
```
```text
<!-- 围栏 ch10:CAS-ed21f8b6 -->
┌──────────────────────────────────────────────────┐
│  无锁写入流程 (CAS 循环)                         │
├──────────────────────────────────────────────────┤
│                                                  │
│  1. 获取当前 root: rootRef = root.get()          │
│                                                  │
│  2. 在现有 B-Tree 基础上创建新版本               │
│     (不修改现有页面，创建新的 Page/NonLeaf 副本) │
│                                                  │
│  3. 创建新的 RootReference:                      │
│     newRootRef = new RootReference(old, newPage, │
│                    updateAttemptCounter)         │
│                                                  │
│  4. CAS 更新:                                    │
│     root.compareAndSet(rootRef, newRootRef)      │
│       ├── 成功 → 写入完成                        │
│       └── 失败 → 其他线程已更新，重试            │
│                                                  │
│  5. CAS 失败时的退避策略:                        │
│     attempt < CPU_COUNT → spin-wait (onSpinWait) │
│     attempt < 阈值   → Thread.yield()            │
│     否则           → synchronized wait(1ms)      │
│                                                  │
└──────────────────────────────────────────────────┘
```
### 10.5.3 三级退避策略
**图 10-22: 拆解 tryLock() 失败后的三级退避与阈值**

```text
<!-- 围栏 ch10:10-22 -->
<!-- 示意：tryLock() 失败后的三级退避与两级阈值，竞争度由 estimateContention() 估出 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ MVMap.tryLock(rootReference, attempt)   [MVMap.java:1958]                                      │
│   locked = rootReference.tryLock(attempt)   ← RootReference.canUpdate()                        │
│   成功 → 返回新引用；失败 → 按下表退避，返回 null 由调用环重试                                 │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 第一级  attempt < CPU_COUNT                                                                    │
│           Thread.onSpinWait()               忙等，几纳秒即回                                   │
│                                                                                                │
│ 第二级  attempt < CPU_COUNT + (CPU_COUNT + contention) / 2                                     │
│           Thread.yield()                    让出时间片，不出内核                               │
│                                                                                                │
│ 第三级  更久                                                                                   │
│           synchronized (lock) { notificationRequested = true;                                  │
│                                lock.wait(1); }   睡 1ms，等写完唤醒                            │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ contention = estimateContention(rootReference, oldRoot)                                        │
│   = (updateAttemptCounter 差值) / (updateCounter 差值)，初值 1                                 │
│   比值大 → 冲突多 → 第二级更早结束，尽快睡下去                                                 │
│   CPU_COUNT 在类初始化时由 availableProcessors() 定                                            │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

`MVMap.tryLock()`（第 1949-1973 行）实现了三级退避策略。如图 10-22 所示：

```java
protected RootReference<K,V> tryLock(RootReference<K,V> rootReference, int attempt) {
    RootReference<K,V> lockedRootReference = rootReference.tryLock(attempt);
    if (lockedRootReference != null) {
        return lockedRootReference;                         // CAS 成功
    }

    if (attempt < CPU_COUNT) {
        Thread.onSpinWait();                                // 级别 1: 自旋等待
    } else {
        int estimatedContention = estimateContention(rootReference, oldRootReference);
        if (attempt < CPU_COUNT + (CPU_COUNT + estimatedContention) / 2) {
            Thread.yield();                                 // 级别 2: 让出 CPU
        } else {
            synchronized (lock) {
                notificationRequested = true;
                lock.wait(1);                               // 级别 3: 阻塞等待
            }
        }
    }
    return null;
}
```

**竞争估算**（`estimateContention()` 第 1975-1988 行）：
根据 `updateAttemptCounter/updateCounter` 的比值估算竞争激烈程度。比值越大，说明 CAS 失败率越高，竞争越激烈，退避的阈值就越低。

### 10.5.4 可重入锁

```text
<!-- 围栏 ch10:ownerId-76c1ec4f -->
可重入只靠两个字段：谁持着（ownerId）、持了几层（holdCount）

  加锁：new RootReference(r, attempt) 这个构造函数本身就是「锁一份」
        assert holdCount == 0 || ownerId == 本线程 id
        holdCount 加一，ownerId 记成本线程

  三种操作的代价并不一样：
        读    不需要锁，直接 root.get()
        写    要拿到写锁：CAS 换上一个 holdCount > 0 的新 RootReference
        重入  同一线程 lock 几次就 unlock 几次，holdCount 归零才算放开

  assert 那一行是整条设计的前提：只有持锁的线程能再进一次
```

RootReference 通过 `holdCount` 和 `ownerId` 实现了可重入锁：

```java
// RootReference.java:78-89 (锁构造函数)
private RootReference(RootReference<K,V> r, int attempt) {
    // ...
    assert r.holdCount == 0 || r.ownerId == Thread.currentThread().getId();
    this.holdCount = (byte)(r.holdCount + 1);    // 可重入计数 +1
    this.ownerId = Thread.currentThread().getId();
}
```

可重入的实现落在 `holdCount` 与 `ownerId` 两个字段上。三种操作的代价并不相同：

| 操作 | 锁的代价 |
| --- | --- |
| 读 | 不需要锁，直接读 `root.get()` |
| 写 | 需要获取写锁（CAS 尝试设置 `holdCount > 0`） |
| 重入 | 同一个线程可以多次 lock，对应多次 unlock |

### 10.5.5 版本链

`RootReference.previous` 指向同一 B-Tree 的上一个版本。这构成了一个版本链：

```java
// RootReference.java:39-39
volatile RootReference<K,V> previous;
```
```text
<!-- 围栏 ch10:currentVersion-bcb63700 -->
currentVersion=v5 → v4 → v3 → v2 → v1 → null
        │          │     │     │
   正在使用    可被回收    │    保留
                        (如果 oldestVersionToKeep <= v3)
```

版本链用于：
1. MVCC 快照：事务可以访问其开始时刻的版本
2. 回滚：`MVStore.rollbackTo(version)` 沿着版本链查找目标版本

当版本不再被任何事务使用时，`removeUnusedOldVersions()` 会清理它们（第 172-186 行）。

### 10.5.6 CAS 重试循环与退避策略

CAS 失败时的退避策略是 MVStore 无锁并发性能的关键。以下展示了不同竞争程度下的退避行为，如图 10-23 所示：

**图 10-23: CAS 重试循环与三级退避策略**

```text
<!-- 围栏 ch10:10-23 -->
<!-- 示意：CAS 失败后的三级退避——尝试次数与竞争比把写者分流到自旋、yield 与 synchronized 等待 -->
┌──────────────────────────────────────────────────────────────────┐
│              CAS 重试循环与三级退避策略                          │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  tryLock(rootRef, attempt)                                       │
│       │                                                          │
│       ▼                                                          │
│  rootRef.tryLock(attempt)                                        │
│       │                                                          │
│  ┌────┴────┐                                                     │
│  │ 成功    │ 失败                                                │
│  └────┬────┘                                                     │
│       │        │                                                 │
│  return      attempt < CPU_COUNT?                                │
│  lockedRoot     │                                                │
│                  ├── YES: 级别 1 — 自旋等待                      │
│                  │   Thread.onSpinWait()                         │
│                  │   ← JDK 9+ 的提示指令, 告诉 CPU 我们在自旋    │
│                  │   ← 优化 CPU pipeline (减少功耗)              │
│                  │   ← 适合: 短暂等待 (<1μs)                     │
│                  │                                               │
│                  └── NO: attempt >= CPU_COUNT                    │
│                       │                                          │
│                       ▼                                          │
│                  estimateContention():                           │
│                  ratio = updateAttemptCounter / updateCounter    │
│                  threshold = CPU_COUNT + (CPU_COUNT + ratio)/2   │
│                       │                                          │
│                       ▼                                          │
│                  attempt < threshold?                            │
│                       │                                          │
│                  ┌────┴────┐                                     │
│                  │         │                                     │
│                  ▼         ▼                                     │
│           级别 2       级别 3                                    │
│       Thread.yield()  synchronized(lock)                         │
│       ← 让出时间片    ← 阻塞等待(1ms)                            │
│       ← 适合:         ← 适合:                                    │
│        短暂等待         长等待                                   │
│        (~10μs)         (>100μs)                                  │
│                                                                  │
│  退避策略与竞争程度的关系:                                       │
│                                                                  │
│  竞争程度  │ 重试次数  │ 退避级别             │ 延迟估计         │
│  ─────────┼─────────┼───────────────────┼──────────────────      │
│  低       │ 1-2     │ 级别 1 (spin)     │ 0.1-1 μs               │
│  中       │ 3-8     │ 级别 2 (yield)    │ 10-100 μs              │
│  高       │ 8+      │ 级别 3 (wait)     │ 1-10 ms                │
│  极高     │ 20+     │ 级别 3 + 重试      │ 10-100 ms             │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.5.7 读路径 vs 写路径

```text
<!-- 围栏 ch10:MVMap-846a7dbf -->
<!-- 示意：读与写各走哪几步、各碰哪个字段：读只碰 root.get()，写要持锁再 CAS -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 读  MVMap.get(key)                                                                             │
│   root.get()                     ← 原子读一次引用                                              │
│   rootRef.root                   ← 不可变，不会有半棵树                                        │
│   traverse 到叶子，取 Entry                                                                    │
│   不取锁，不写任何字段，失败不重试                                                             │
│                                                                                                │
│ 写  MVMap.put/remove/… → tryLock 环                                                            │
│   1 rootReference.tryLock(attempt)      holdCount 0→1，ownerId=本线程                          │
│       失败 → 三级退避后重来（见 10.5.3）                                                       │
│   2 在持锁的 root 上做结构性修改，造出新 RootNode                                              │
│   3 tryUnlockAndUpdateVersion(version)  holdCount→0，version 换新                              │
│       ← 一次 CAS 完成“解锁 + 换版本”，中间不给读者看到半成品                                   │
│   4 唤醒 lock 上睡着的写者（notificationRequested）                                            │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 读永不阻塞写，写只在 holdCount 上串行；读者看到的是某个完整版本                                │
│ 并发读的数量不影响任何人，写与写之间靠 CAS 与退避，不靠阻塞队列                                │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

MVStore 的读和写走完全不同的路径。读路径完全无锁，写路径需要 CAS + 退避。以下展示了两种路径的完整流程对比，如图 10-24 所示：

**图 10-24: 读路径 vs 写路径对比**

```text
<!-- 围栏 ch10:10-24 -->
<!-- 示意：读路径无锁、写路径持锁再 CAS，两边各建什么对象、失败后怎么退 -->
┌──────────────────────────────────────────────────────────────────────┐
│              读路径 vs 写路径对比 (MVMap)                            │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  读路径 (get):                       写路径 (operate):               │
│  ┌──────────────────────┐           ┌──────────────────────┐         │
│  │ map.get(key)         │           │ map.operate(key,     │         │
│  │                      │           │   value, decision)   │         │
│  └──────────┬───────────┘           └──────────┬───────────┘         │
│             │                                   │                    │
│             ▼                                   ▼                    │
│  ┌──────────────────────┐           ┌──────────────────────┐         │
│  │ root = map.root.get()│           │ root = map.root.get()│         │
│  │ (AtomicReference,    │           │ (AtomicReference,    │         │
│  │  无锁)               │           │  无锁)               │         │
│  └──────────┬───────────┘           └──────────┬───────────┘         │
│             │                                   │                    │
│             ▼                                   ▼                    │
│  ┌──────────────────────┐           ┌───────────────────────┐        │
│  │ Page.get(key)        │           │ tryLock(root,         │        │
│  │ (B-Tree 遍历,        │           │   attempt)            │        │
│  │  纯内存操作, 无锁)   │           │ (CAS 尝试获取写锁)    │        │
│  └──────────┬───────────┘           └──────────┬────────────┘        │
│             │                                   │                    │
│             │                                   ├── 失败 →           │
│             │                                   │  退避 + 重试       │
│             ▼                                   ▼                    │
│  ┌───────────────────────┐          ┌───────────────────────┐        │
│  │ return value          │          │ 创建新 Page 对象      │        │
│  │ (可能是               │          │ (路径复制,            │        │
│  │  VersionedValue)      │          │  不可变)              │        │
│  └───────────────────────┘          └──────────┬────────────┘        │
│                                                 │                    │
│                                                 ▼                    │
│                                      ┌───────────────────────┐       │
│                                      │ 创建新的              │       │
│                                      │ RootReference         │       │
│                                      │ (不可变)              │       │
│                                      └──────────┬────────────┘       │
│                                                 │                    │
│                                                 ▼                    │
│                                      ┌──────────────────────┐        │
│                                      │ root.compareAndSet(   │       │
│                                      │   old, new)           │       │
│                                      │ CAS 更新              │       │
│                                      ├── 失败 → 重试         │       │
│                                      └── 成功 → unlock + ret │       │
│                                                                      │
│  关键区别:                                                           │
│  ┌───────────────────────────────────────────────────────┐           │
│  │ 读: 完全无锁 — 不获取 RootReference 的锁              │           │
│  │ 写: CAS + 退避 — 需要获取 RootReference 的写锁        │           │
│  │                                                       │           │
│  │ 读操作从不创建新对象 (零 GC 压力)                     │           │
│  │ 写操作创建新 Page 和 RootReference (GC 压力)          │           │
│  │                                                       │           │
│  │ 读操作可以和其他读操作完全并发                        │           │
│  │ 读操作可以和写操作并发 (读旧版本, 写新版本)           │           │
│  │ 写操作之间互斥 (CAS 保证只有一个成功)                 │           │
│  └───────────────────────────────────────────────────────┘           │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```
### 10.5.8 RootReference 锁状态

```text
<!-- 围栏 ch10:holdCount-64036f5d -->
<!-- 示意：RootReference 的三个锁状态与转移，判据取自 isFree() 与 canUpdate() -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 状态由两个字段定：holdCount（重入次数）与 ownerId（谁持锁）                                    │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ① 自由   holdCount == 0, ownerId == 0        isFree() == true                                  │
│    任何线程的 get() 直接读；任何线程可 tryLock                                                 │
│                                                                                                │
│ ② 我持有 holdCount > 0, ownerId == 本线程     isLockedByCurrentThread()                        │
│    canUpdate() == true：可重入 tryLock（holdCount+1）、可 updateRootPage                       │
│                                                                                                │
│ ③ 他人持有 holdCount > 0, ownerId == 别人                                                      │
│    canUpdate() == false：tryLock 返回 null，走退避；读不受影响                                 │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 转移                                                                                           │
│   ① → ②   tryLock(attempt)           构造 holdCount=1，ownerId=本线程                          │
│   ② → ②   tryLock(attempt) 再次进来   holdCount+1（可重入）                                    │
│   ② → ①   tryUnlockAndUpdateVersion  holdCount-1，到 0 时 ownerId=0                            │
│   ② → ③   不可能：持锁者自己的 CAS 才能换引用                                                  │
│   ③ → ①   持锁者解锁或崩溃后，新 RootReference 的 holdCount 为 0                               │
│                                                                                                │
│ assert 只看一种坏情况：换了引用而 holdCount/ownerId 组合不自洽就断言失败                       │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

RootReference 在同一个对象上实现了两种模式：无锁读和有锁写。其锁状态通过 `holdCount` 和 `ownerId` 两个字段区分。上图给出三种状态之间的转移，下面把状态对象本身拆开：

```text
<!-- 围栏 ch10:RootReference-a783bcb6 -->
┌─────────────────────────────────────────────────────────────────────┐
│              RootReference 锁状态与转换                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  RootReference 实例的锁状态由 (holdCount, ownerId) 决定:            │
│                                                                     │
│  ┌─────────────────────┐                                            │
│  │  UNLOCKED           │  ← holdCount=0, ownerId=0                  │
│  │  (未锁定)           │  ← 读操作可以直接读取                      │
│  └────────┬────────────┘ ← 写操作需要通过 CAS 获取锁                │
│           │                                                         │
│           │ tryLock() CAS 成功                                      │
│           ▼                                                         │
│  ┌─────────────────────┐                                            │
│  │  LOCKED (写锁定)    │  ← holdCount=1, ownerId=threadId           │
│  │                     │  ← 当前线程可以进行写操作                  │
│  └────────┬────────────┘                                            │
│           │                                                         │
│      ┌────┴────┐                                                    │
│      │         │                                                    │
│      ▼         ▼                                                    │
│  释放锁      可重入锁定                                             │
│  unlock()    tryLock() (同一线程)                                   │
│      │         │                                                    │
│      │         ▼                                                    │
│      │  ┌─────────────────────┐                                     │
│      │  │  REENTRANT          │  ← holdCount= N, ownerId=threadId   │
│      │  │  (可重入)           │  ← 同一线程多次 lock                │
│      │  └────────┬────────────┘ ← unlock N 次才完全释放             │
│      │           │                                                  │
│      │     unlock() 直到 holdCount=0                                │
│      │           │                                                  │
│      ▼           ▼                                                  │
│  ┌────────────────────┐                                             │
│  │  UNLOCKED          │  ← holdCount=0                              │
│  └────────────────────┘                                             │
│                                                                     │
│  并发场景下的状态:                                                  │
│                                                                     │
│  场景 1: 多个读者                                                   │
│  ┌───────────────────────────────────────────────────────┐          │
│  │ Reader 1: root.get() → UNLOCKED RootRef               │          │
│  │ Reader 2: root.get() → 同一 UNLOCKED RootRef          │          │
│  │ → 完全并发, 无锁争用                                  │          │
│  └───────────────────────────────────────────────────────┘          │
│                                                                     │
│  场景 2: 读者 + 写者                                                │
│  ┌──────────────────────────────────────────────────────┐           │
│  │ Reader: root.get() → RootRef v5 (UNLOCKED)           │           │
│  │ Writer: root.get() → RootRef v5 (UNLOCKED)           │           │
│  │ Writer: tryLock(v5) → CAS 成功 → LOCKED              │           │
│  │ Writer: 创建 RootRef v6, CAS 更新 root               │           │
│  │ Reader: 继续使用 RootRef v5 (完全不受影响)           │           │
│  └──────────────────────────────────────────────────────┘           │
│                                                                     │
│  场景 3: 写者冲突                                                   │
│  ┌──────────────────────────────────────────────────────┐           │
│  │ Writer 1: tryLock(v5) → CAS 成功 → LOCKED            │           │
│  │ Writer 2: tryLock(v5) → CAS 失败 → 退避 + 重试       │           │
│  │ Writer 1: 完成, CAS 更新 root → UNLOCKED             │           │
│  │ Writer 2: 重新获取 root.get() → v6, 重试             │           │
│  └──────────────────────────────────────────────────────┘           │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```
## 10.6 文件级锁

**核心文件**: `store/FileLock.java`。（如图 10-25 所示）

H2 使用文件级锁确保同一数据库文件不会同时被多个进程写入。`FileLock` 类实现了三种锁模式。

### 10.6.1 锁模式

**图 10-25: 对比 FileLockMethod 四个取值各落到哪个方法**

```text
<!-- 围栏 ch10:10-25 -->
<!-- 示意：FileLockMethod 四个取值各落到哪个方法、哪种互斥手段 -->
┌────────┬────────────────────┬──────────────────────────────────────────┐
│模式    │            入口方法│                                  互斥手段│
├────────┼────────────────────┼──────────────────────────────────────────┤
│NO      │     lock() 直接返回│                        无锁：只读或内存库│
├────────┼────────────────────┼──────────────────────────────────────────┤
│FILE    │          lockFile()│     建 .lock.db，写 id/method，看门狗续写│
├────────┼────────────────────┼──────────────────────────────────────────┤
│SOCKET  │        lockSocket()│  服务端 ServerSocket 占端口，连得上即被占│
├────────┼────────────────────┼──────────────────────────────────────────┤
│FS      │        委托文件系统│                  不建锁文件，用底层文件锁│
└────────┴────────────────────┴──────────────────────────────────────────┘

```

| 模式 | 方法 | 机制 | 适用场景 |
|------|------|------|---------|
| FILE | `lockFile()` | 锁文件 + 心跳看门狗 | 默认模式，适用于文件系统 |
| SOCKET | `lockSocket()` | TCP Socket 监听 | 网络文件系统，远程访问 |
| FS | - | 文件系统原生锁 | 委托给底层文件系统 |
| NO | - | 无锁 | 只读或内存数据库 |

```text
<!-- 围栏 ch10:FileLock-699fab46 -->
┌──────────────────────────────────────────────────────────────────┐
│              文件锁四种模式选择决策树                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  FileLock 初始化:                                                │
│       │                                                          │
│       ▼                                                          │
│  读取配置: lockMethod                                            │
│       │                                                          │
│       ├── "file" (默认) ───────────────────────────┐             │
│       │   │                                          │           │
│       │   ▼                                          │           │
│       │  lockFile():                                  │          │
│       │  ┌─────────────────────────────────────┐    │            │
│       │  │ 创建 .lock.db 文件                  │    │            │
│       │  │ 写入 id + method + 时间戳           │    │            │
│       │  │ 启动看门狗线程 (每 2s 更新心跳)     │    │            │
│       │  │ 冲突检测: 检查文件时间戳超时        │    │            │
│       │  │ 适用: 本地文件系统                  │    │            │
│       │  └─────────────────────────────────────┘    │            │
│       │                                              │           │
│       ├── "socket" ──────────────────────────┐      │            │
│       │   │                                      │      │        │
│       │   ▼                                      │      │        │
│       │  lockSocket():                            │      │       │
│       │  ┌─────────────────────────────────────┐ │      │        │
│       │  │ ServerSocket 监听选定端口           │ │      │        │
│       │  │ 写入 server=host:port 到 lock 文件  │ │      │        │
│       │  │ 冲突检测: TCP 连接验证              │ │      │        │
│       │  │ 适用: NFS 等网络文件系统            │ │      │        │
│       │  └─────────────────────────────────────┘ │      │        │
│       │                                              │           │
│       ├── "fs" ──────────────────────────────┐       │           │
│       │   │                                      │       │       │
│       │   ▼                                      │       │       │
│       │  委托给底层文件系统的原生锁机制:              │          │             │
│       │  ┌─────────────────────────────────────┐ │       │       │
│       │  │ 使用 FileChannel.lock() 或类似 API  │ │       │       │
│       │  │ 行为取决于 OS 和文件系统类型        │ │       │       │
│       │  │ 适合: 需要 OS 级强制锁的场景        │ │       │       │
│       │  └─────────────────────────────────────┘ │       │       │
│       │                                              │           │
│       └── "no" ───────────────────────────────┐      │           │
│           │                                      │      │        │
│           ▼                                      │      │        │
│          不进行任何锁操作:                          │      │             │
│          ┌─────────────────────────────────────┐  │      │       │
│          │ 无文件锁                            │  │      │       │
│          │ 多进程同时打开 → 数据损坏风险       │  │      │       │
│          │ 仅用于只读数据库或测试场景              │  │      │             │
│          └─────────────────────────────────────┘  │      │       │
│                                                     │            │
│  选择建议:                                            │          │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ 本地开发/生产 → FILE (默认, 最可靠)                  │        │
│  │ NFS 网络文件系统 → SOCKET (避免文件锁不同步)         │        │
│  │ 特殊需求 → FS (委托 OS)                              │        │
│  │ 只读/测试 → NO (无保护)                              │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

上图的决策树按部署方式一层层往下问：本地文件系统给了 FILE，NFS 给了 SOCKET。下一节把默认的 FILE 模式拆开四步，如图 10-26 所示。

### 10.6.2 FILE 模式的工作原理
**图 10-26: 拆解 lockFile() 建比删四步**

```text
<!-- 围栏 ch10:10-26 -->
<!-- 示意：lockFile() 的建—比—删—重建四步与两处再读校验 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ FileLock.lockFile()   [FileLock.java:311]                                                      │
│   properties: method=FILE, id=<time+16 随机字节>                                               │
│   FileUtils.createFile(fileName)  ← .lock.db                                                   │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 创建失败（文件已存在）：                                                                       │
│   waitUntilOld()                      等够 2 * TIME_GRANULARITY                                │
│   method = load().getProperty("method")                                                        │
│      不是 FILE → 抛 “Unsupported lock method”                                                  │
│   save()；sleep(2 * sleep)                                                                     │
│   load() 仍等于自己的 properties → 对方活着 → “Locked by another process”                      │
│   不等 → 对方已死：delete() 后再 createFile()                                                  │
│      又被抢先 → “Another process was faster”                                                   │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 创建成功：                                                                                     │
│   save()；sleep(SLEEP_GAP = 25ms)                                                              │
│   load() 仍等于自己的 properties  →  locked = true                                             │
│   不等 → 并发更新  → 抛 “Concurrent update”                                                    │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 加锁成功后起看门狗线程：H2 File Lock Watchdog <fileName>（见 10.6.4）                          │
│ sleep 由 FileLock 构造参数给出；SLEEP_GAP、TIME_GRANULARITY 为常量                             │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

```text
<!-- 围栏 ch10:FILE-62346554 -->
┌──────────────────────────────────────────────────┐
│  FILE 模式锁流程                                 │
├──────────────────────────────────────────────────┤
│                                                  │
│  1. 创建 .lock.db 文件                           │
│     └─ Properties 格式                           │
│     └─ 包含方法 (FILE)、唯一 ID、时间戳          │
│                                                  │
│  2. 检查冲突                                     │
│     └─ 等待旧锁文件超时 (2×TIME_GRANULARITY)     │
│     └─ 读取 lock 文件，检查方法是否一致          │
│     └─ 比较 properties 是否匹配                  │
│     └─ 如果不匹配 → throw DATABASE_ALREADY_OPEN_1│
│                                                  │
│  3. 启动看门狗线程 (watchdog)                    │
│     └─ 优先级: Thread.MAX_PRIORITY - 1           │
│     └─ 守护线程 (daemon)                         │
│     └─ 每 SLEEP_GAP×2 ms 重写 lock 文件          │
│                                                  │
│  4. 定期心跳 (run() 方法)                        │
│     └─ 保存当前时间戳 + 唯一 ID                  │
│     └─ 如果文件被删除或修改 → 检测到冲突         │
│                                                  │
└──────────────────────────────────────────────────┘
```

如图 10-26 所示，FILE 模式的加锁流程就是这四步：建锁文件、比属性、删重建、再读一遍确认，靠文件锁本身做互斥。

### 10.6.3 SOCKET 模式
**图 10-27: 追踪 lockSocket() 连三次端口判断锁主人**

```text
<!-- 围栏 ch10:10-27 -->
<!-- 示意：lockSocket() 连对方端口三次，据此判断锁文件的主人是否还活着 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 锁文件在，但不知道对方死活：连一次它的端口                                                     │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 本方 FileLock.lockSocket()                       对方 watchdog.run()                           │
│   load() 取 ipAddress、port                       ServerSocket.accept()                        │
│   ipAddress 不同 → “Locked by another computer”                                                │
│   循环 3 次：new Socket(address, portId)          accept() 后立刻 close()                      │
│     连得上  → “Locked by another process”        ← 端口有人听＝对方活着                        │
│     ConnectException → 端口没人听，重试                                                        │
│     BindException    → “Bind Exception”                                                        │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 三次都连不上，才认定对方已死：                                                                 │
│   aggressiveLastModified(fileName) 没变  →  仍是并发更新，抛错                                 │
│   否则 delete() 后 createFile()，自己建 .lock.db                                               │
│                                                                                                │
│ 抢到后：NetUtils.createServerSocket(0, false) 取空闲端口，                                     │
│        properties 写 ipAddress/port，save()，起 Socket 版看门狗                                │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

SOCKET 模式创建一个 ServerSocket 监听端口。当另一个进程尝试连接时，通过握手验证：

```text
<!-- 围栏 ch10:SOCKET-b29994a8 -->
┌──────────────────────────────────────────────┐
│  SOCKET 模式锁验证                           │
├──────────────────────────────────────────────┤
│                                              │
│  checkServer():                              │
│  1. 读取 .lock.db 中的 server + id           │
│  2. 连接到 server:port (TCP)                 │
│  3. 发送协议版本 + id                        │
│  4. 如果返回 STATUS_OK → 数据库已被打开      │
│     → 抛出 DATABASE_ALREADY_OPEN_1           │
│  5. 如果连接失败 → 没有其他进程持有锁        │
│                                              │
└──────────────────────────────────────────────┘
```

SOCKET 模式的验证靠端口：如图 10-27 所示，连三次对方的端口就能判断锁文件的主人还活不活；连上之后再由上方的 `checkServer()` 握手确认独占。

### 10.6.4 看门狗 (Watchdog)
**图 10-28: 描绘看门狗 run() 持锁续心跳与守端口**

```text
<!-- 围栏 ch10:10-28 -->
<!-- 示意：看门狗 run() 的两段循环：持锁时续心跳，释放后守着端口 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ FileLock implements Runnable   [FileLock.java:39]                                              │
│ watchdog = new Thread(this, "H2 File Lock Watchdog " + fileName)                               │
│   daemon，priority = MAX_PRIORITY - 1                                                          │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ run()  第一段：持锁期间续心跳                                                                  │
│   while (locked && fileName != null)                                                           │
│     if (!FileUtils.exists(fileName) ||                                                         │
│         aggressiveLastModified(fileName) != lastWrite)                                         │
│         save()                     ← 文件被删或被改，重写一遍                                  │
│     Thread.sleep(sleep)            ← 默认 2s 一次                                              │
│                                                                                                │
│ run()  第二段：释放锁之后                                                                      │
│   while (true) { s = serverSocket.accept(); s.close(); }                                       │
│     只 accept 不读不写：有连接＝有人想拿锁，端口在听＝自己还活着                               │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 文件没了或时间戳被别人动过 → save() 立刻补回，占住 .lock.db                                    │
│ 算法不判断“谁赢”，只保证 .lock.db 与端口两者都指向当前持有者                                   │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

`FileLock` 实现了 `Runnable` 接口。其 `run()` 方法作为看门狗线程运行：

```java
// FileLock.java:39 类声明 + watchdog 启动
watchdog = new Thread(this, "H2 File Lock Watchdog " + fileName);
watchdog.setDaemon(true);
watchdog.setPriority(Thread.MAX_PRIORITY - 1);
watchdog.start();
```

看门狗的核心职责是周期性地重写锁文件（更新心跳时间戳）。如果拥有锁的进程崩溃，锁文件不会被更新，待获取锁的进程在等待一段时间后可以检测到锁已过期，从而接管。（如图 10-28 所示）

### 10.6.5 锁文件格式 (.lock.db)

```text
<!-- 围栏 ch10:FileLock-2820de55 -->
#FileLock
#Mon Jun 01 12:00:00 UTC 2026
id=1234567890abcdef
method=file
server=192.168.1.1
```

Properties 文件中包含 `id`（唯一标识符）、`method`（锁方法）和可选的 `server`（SOCKET 模式用）。

### 10.6.6 文件锁心跳机制

FileLock 的心跳机制确保在持有锁的进程崩溃后，其他进程可以检测到锁已过期并获得对数据库的访问权。以下展示心跳的完整工作流程：

```text
<!-- 围栏 ch10:FileLock-ce823e5f -->
┌─────────────────────────────────────────────────────────────────────┐
│              文件锁心跳机制 (FileLock Watchdog)                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  时间线:                                                            │
│                                                                     │
│  进程 A (持有锁)                     进程 B (等待锁)                │
│  ─────────────────────               ─────────────────────          │
│       │                                     │                       │
│       ├── 打开 .lock.db                     │                       │
│       ├── 写入: id=A, method=FILE           │                       │
│       ├── 启动看门狗线程                     │                      │
│       │                                     │                       │
│  ─── 正常操作 ───                           │                       │
│       │                                     │                       │
│       ├── [T+0] 看门狗: 重写 lock 文件      │                       │
│       ├── [T+2s] 看门狗: 重写 lock 文件     │                       │
│       ├── [T+4s] 看门狗: 重写 lock 文件     │                       │
│       │                                     │                       │
│  ─── 进程 A 崩溃 ───                        │                       │
│       │ (看门狗线程终止)                     │                      │
│                                            ├── [T+5s] 尝试打开      │
│                                            │   发现 .lock.db 存在   │
│                                            │   检查时间戳           │
│                                            │   发现: 上次更新       │
│                                            │   T+4s, 已过 1s        │
│                                            │   (仍在超时窗口内)     │
│                                            ├── 等待 2s              │
│                                            │                        │
│                                            ├── [T+7s] 再次检查      │
│                                            │   上次更新 T+4s,       │
│                                            │   已过 3s > 2*GAP      │
│                                            │   → 锁已过期!          │
│                                            │   → 覆盖 .lock.db      │
│                                            │   → 获取锁!            │
│                                            │                        │
│                                            ▼                        │
│                                      进程 B 获得锁, 开始操作        │
│                                                                     │
│  关键参数:                                                          │
│  ┌───────────────────────────────────────────────────────┐          │
│  │ SLEEP_GAP = 2000 ms (看门狗写入间隔)                  │          │
│  │ TIME_GRANULARITY = 2000 ms (时间粒度)                 │          │
│  │                                                       │          │
│  │ 超时计算:                                             │          │
│  │ 锁文件最后修改时间 + 2 × SLEEP_GAP = 过期时间         │          │
│  │ 即: 超过 4 秒无心跳 → 锁被视为可回收                  │          │
│  └───────────────────────────────────────────────────────┘          │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```
### 10.6.7 SOCKET 与 FILE 模式对比
**图 10-29: 对比持有者崩溃后两种锁模式各自如何被发现**

```text
<!-- 围栏 ch10:10-29 -->
<!-- 示意：持有者崩溃后 FILE 与 SOCKET 两种模式各自如何被发现 -->
┌──────────┬─────────────────────────────────────────┬─────────────────────────────────────┐
│环节      │                                FILE 模式│                          SOCKET 模式│
├──────────┼─────────────────────────────────────────┼─────────────────────────────────────┤
│持有者活着│            .lock.db 的 id 与时间戳被续写│               端口在听，连上即 close│
├──────────┼─────────────────────────────────────────┼─────────────────────────────────────┤
│持有者崩溃│                 .lock.db 停在上一次 save│                       端口随进程消失│
├──────────┼─────────────────────────────────────────┼─────────────────────────────────────┤
│取证方式  │ 等 2 * TIME_GRANULARITY，比对 properties│          new Socket(ip, port) 连三次│
├──────────┼─────────────────────────────────────────┼─────────────────────────────────────┤
│接管动作  │             delete() + createFile() 重建│             连不上即可 delete() 重建│
├──────────┼─────────────────────────────────────────┼─────────────────────────────────────┤
│误判风险  │                   远程文件系统缓存时间戳│                   网络抖动导致连不上│
├──────────┼─────────────────────────────────────────┼─────────────────────────────────────┤
│跨机器    │                 要求共享文件系统语义一致│                         要求端口可达│
└──────────┴─────────────────────────────────────────┴─────────────────────────────────────┘

```

两种锁模式有不同的适用场景和可靠性特征。以下从多个维度对比，如图 10-29 所示：

```text
<!-- 围栏 ch10:SOCKET-d09c6212 -->
┌───────────────────────────────────────────────────────────────────────┐
│              SOCKET 锁 vs FILE 锁 对比                                │
├───────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  特性            │ FILE 锁                     │ SOCKET 锁            │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  锁机制          │ 文件心跳 + 时间戳             │ TCP ServerSocket   │
│                  │                             │ + 连接握手           │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  检测冲突速度     │ 慢 (需等待超时 4s+)          │ 快 (连接失败 →     │
│                  │                             │ 立即知道)            │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  系统资源         │ 低 (文件 I/O, 极少量)        │ 中 (Socket,        │
│                  │                             │ 少量内存)            │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  网络文件系统     │ ❌ 不支持 (锁文件可能不同步)   │ ✓ 支持 (TCP      │
│                  │                             │ 是网络协议)          │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  崩溃检测         │ 被动 (等待超时)             │ 主动 (进程崩溃 →    │
│                  │                             │ Socket 关闭)         │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  防火墙友好       │ ✓ 是 (不涉及网络)            │ ❌ 否 (需要开放    │
│                  │                             │ 端口)                │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  端口冲突风险     │ 无                          │ 有 (需选择可用      │
│                  │                             │ 端口)                │
│  ───────────────┼────────────────────────────┼─────────────────       │
│                  │                             │                      │
│  多进程支持       │ 自然支持                     │ 需要额外握手       │
│                  │                             │ 协议                 │
│                                                                       │
│  总结:                                                                │
│  ┌──────────────────────────────────────────────────────┐             │
│  │ FILE 锁: 适合本地文件系统, 简单可靠, 崩溃检测有延迟  │             │
│  │ SOCKET 锁: 适合 NFS 等网络文件系统, 快速检测崩溃     │             │
│  │ FS 锁: 委托给文件系统, 行为取决于平台                │             │
│  │ NO 锁: 用于只读或测试场景, 无保护                    │             │
│  │                                                      │             │
│  │ 默认选择: FILE 锁 (对所有本地部署场景最合适)         │             │
│  │ 如果需要 NFS 部署, 必须使用 SOCKET 锁                │             │
│  └──────────────────────────────────────────────────────┘             │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘
```
### 10.6.8 锁文件格式详解
**图 10-30: 列出锁文件各键的写者与建验续删的生命周期**

```text
<!-- 围栏 ch10:10-30 -->
<!-- 示意：.lock.db 三个键的写者与读者，以及锁文件的整个生命周期 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 文件内容是 Java Properties，首行注释 MAGIC = "FileLock"                                        │
│   method     FILE 或 SOCKET      lockFile()/lockSocket() 先写                                  │
│   id         Long.toHexString(now) + 16 随机字节                                               │
│   ipAddress  SOCKET 模式写入     本机对外地址                                                  │
│   port       SOCKET 模式写入     ServerSocket 监听端口                                         │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 写者：lockFile()/lockSocket() 建文件时写一次                                                   │
│       看门狗 save() 续写（内容不变，时间戳变）                                                 │
│ 读者：另一个进程的 load()，5 次重试后仍失败 → “Could not load properties”                      │
│       save() 之后 lastWrite = aggressiveLastModified(fileName)                                 │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 生命周期                                                                                       │
│   建   createFile() → save()                ← 空白或已被删                                     │
│   验   sleep(SLEEP_GAP) → load() 比对        ← 确认没被别人同时写                              │
│   续   看门狗每 sleep 一次，必要时 save()                                                      │
│   删   unlock() 删文件；进程崩溃时留给下一个进程判死                                           │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

`.lock.db` 文件是一个 Java Properties 格式文件，包含用于锁验证的所有必要信息。如图 10-30 所示：

```text
<!-- 围栏 ch10:FileLock-813581cc -->
┌─────────────────────────────────────────────────────────────────────┐
│              锁文件格式详解 (.lock.db)                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌───────────────────────────────────────────────────────┐          │
│  │ #FileLock                                             │          │
│  │ #Mon Jun 01 12:00:00 UTC 2026                         │          │
│  │ id=1234567890abcdef                                   │          │
│  │ method=file                                           │          │
│  │ server=192.168.1.1:9092                               │          │
│  │                                                       │          │
│  │ # 注释行: 文件头部, 文件格式标识                      │          │
│  │ # 注释行: 文件创建时间                                │          │
│  │                                                       │          │
│  │ id: 当前锁持有者的唯一标识符                          │          │
│  │   - 格式: 16 位十六进制字符串                         │          │
│  │   - 生成: Identity.random()                           │          │
│  │   - 用途: 验证新旧锁是否属于同一实例                  │          │
│  │                                                       │          │
│  │ method: 锁方法                                        │          │
│  │   - file: FILE 模式 (默认)                            │          │
│  │   - socket: SOCKET 模式                               │          │
│  │   - 用途: 冲突检测时确保方法一致                      │          │
│  │                                                       │          │
│  │ server: 服务器地址 (仅 SOCKET 模式)                   │          │
│  │   - 格式: host:port                                   │          │
│  │   - 用途: SOCKET 模式下的连接目标                     │          │
│  │   - FILE 模式下不写入此字段                           │          │
│  └───────────────────────────────────────────────────────┘          │
│                                                                     │
│  写入策略:                                                          │
│  ┌───────────────────────────────────────────────────────┐          │
│  │ 初始写入: createLockFile() → store()                  │          │
│  │ 心跳更新: save() → FileOutputStream → store()         │          │
│  │           (覆盖整个文件内容)                          │          │
│  │ 文件删除: unlock() → file.delete()                    │          │
│  │           (非强制, 某些 OS 在进程崩溃后不会删除)      │          │
│  └───────────────────────────────────────────────────────┘          │
│                                                                     │
│  冲突检测 (checkLockFile()):                                        │
│  ┌───────────────────────────────────────────────────────┐          │
│  │ 1. 检查文件是否存在                                   │          │
│  │ 2. 如果存在:                                          │          │
│  │    a. 读取 id 和 method                               │          │
│  │    b. 如果 id 与当前进程相同 → 重复打开, 允许         │          │
│  │    c. 如果 method 不匹配 → 抛出异常                   │          │
│  │    d. 检查时间戳是否过期 (2*SLEEP_GAP)                │          │
│  │       - 未过期 → 抛出 DATABASE_ALREADY_OPEN_1         │          │
│  │       - 过期 → 覆盖锁文件, 获取锁                     │          │
│  └───────────────────────────────────────────────────────┘          │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```
## 10.7 五层并发控制全景

H2 Database 的 MVStore 引擎实现了一个多层次的并发控制体系，各层次分工明确。如图 10-31 所示：

**图 10-31: 拆解并发控制五层各自的职责与冲突检测**

![图 10-31: 拆解并发控制五层各自的职责与冲突检测](assets/diagrams/fig-10-31.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch10:10-31 -->
<!-- 示意：并发控制五层（文件锁→Store 锁→B-tree CAS→行级 MVCC→表级锁）的职责与实现（跨多个类型） -->
┌──────────────────────────────────────────────────────────────────────┐
│  并发控制层次 — 各层职责与交互                                       │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  层次 5: 文件级锁 (FileLock)                                         │
│  ┌───────────────────────────────────────────────────────┐           │
│  │ 作用: 多进程互斥                                      │           │
│  │ 范围: 整个数据库文件                                  │           │
│  │ 粒度: 进程级                                          │           │
│  │ 实现: 锁文件 + 心跳 / TCP Socket                      │           │
│  │ 冲突检测: 文件时间戳超时 / 连接失败                   │           │
│  │ 影响: 阻止第二个进程打开数据库                        │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────────┐           │
│  │ 跨进程边界                                            │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  层次 4: Store 级并发控制 (MVStore)                                  │
│  ┌───────────────────────────────────────────────────────┐           │
│  │ 作用: 串行化 store 和 close 操作                      │           │
│  │ 范围: 整个 MVStore 实例                               │           │
│  │ 粒度: Store 级别                                      │           │
│  │ 实现: ReentrantLock (公平锁) + AtomicBoolean          │           │
│  │ 冲突检测: storeLock.tryLock() / CAS                   │           │
│  │ 影响: 后台提交和前台 commit 互斥                      │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────────┐           │
│  │ 写操作路径                                            │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  层次 3: B-Tree CAS 无锁并发 (RootReference)                         │
│  ┌───────────────────────────────────────────────────────┐           │
│  │ 作用: 无锁读 + 无锁写路径复制                         │           │
│  │ 范围: 单个 MVMap 实例                                 │           │
│  │ 粒度: B-Tree 根引用级别                               │           │
│  │ 实现: AtomicReference + CAS + 三级退避                │           │
│  │ 冲突检测: CAS 失败 → 退避 + 重试                      │           │
│  │ 影响: 读完全无锁, 写通过 CAS 串行化                   │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────────┐           │
│  │ 事务操作路径                                          │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  层次 2: 行级 MVCC (TransactionMap)                                  │
│  ┌───────────────────────────────────────────────────────┐           │
│  │ 作用: 事务隔离 + 写-写冲突检测                        │           │
│  │ 范围: 单个键值对                                      │           │
│  │ 粒度: 行级                                            │           │
│  │ 实现: VersionedValue + TxDecisionMaker                │           │
│  │ 冲突检测: TxDecisionMaker.decide()                    │           │
│  │ 影响: 事务的读写可见性, 写-写冲突时的等待/回滚        │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  ┌──────────────────────▼────────────────────────────────┐           │
│  │ 表操作路径                                            │           │
│  └──────────────────────┬────────────────────────────────┘           │
│                         │                                            │
│  层次 1: 表级锁 (MVTable)                                            │
│  ┌───────────────────────────────────────────────────────┐           │
│  │ 作用: DDL/DML 的表级互斥                              │           │
│  │ 范围: 单个表                                          │           │
│  │ 粒度: 表级                                            │           │
│  │ 实现: 共享/排他锁 + FIFO 等待队列                     │           │
│  │ 冲突检测: DFS 死锁检测                                │           │
│  │ 影响: ALTER TABLE 等 DDL 需要排他锁                   │           │
│  └───────────────────────────────────────────────────────┘           │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```
这种分层设计让 MVStore 保持数据一致性的同时，实现高吞吐量的读写操作。读操作为无锁（Lock-Free），写操作通过 CAS + 退避策略减少冲突。事务通过 MVCC 实现隔离性，文件锁则保持跨进程的安全性。（如图 10-32 所示）
**图 10-32: 追踪三类请求在五层并发控制里的取锁路径**

![图 10-32: 追踪三类请求在五层并发控制里的取锁路径](assets/diagrams/fig-10-32.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch10:10-32 -->
<!-- 示意：一条 SQL 请求在五层并发控制里的锁获取路径，及各层在读取/写入/DDL 下的锁类型 -->
┌──────────────────────────────────────────────────────────────────┐
│              五层并发控制 — 请求处理路径与锁获取时机             │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  一条 SQL 请求在并发控制各层次中的典型路径:                      │
│                                                                  │
│  SELECT 查询:                                                    │
│  ┌──────────────────────────────────────────────────────┐        │
│  │  1. MVTable.lock(READ)  → 快速路径, 无排他则立即返回 │        │
│  │                           (不进入同步块, 无锁)       │        │
│  │  2. TransactionMap.get() → useSnapshot() 获取原子快照│        │
│  │  3. MVMap.get(key)      → root.get() + Page.get()    │        │
│  │                           (完全无锁)                 │        │
│  │  4. 结果: 读路径无阻塞, 零锁开销                     │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  INSERT/UPDATE/DELETE 写入:                                      │
│  ┌──────────────────────────────────────────────────────┐        │
│  │  1. MVTable.lock(READ)  → 快速路径                   │        │
│  │  2. TransactionMap.set() → TxDecisionMaker.decide()  │        │
│  │  3. MVMap.operate()     → CAS 循环 + 三级退避        │        │
│  │  4. MVStore.store()     → storeLock.lock() (公平锁)  │        │
│  │  5. FileLock            → 看门狗线程持续心跳, 不影响 │        │
│  │  结果: 写路径在 CAS 和 storeLock 处可能阻塞          │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  DDL 操作 (ALTER TABLE):                                         │
│  ┌──────────────────────────────────────────────────────┐        │
│  │  1. MVTable.lock(EXCLUSIVE) → 等待 FIFO 队列排他锁   │        │
│  │  2. MVTable unlock → notifyAll() 唤醒等待者          │        │
│  │  结果: DDL 期间阻塞所有对该表的读写                  │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  锁获取时机总结:                                                 │
│  ┌──────────────────────────────────────────────────────┐        │
│  │  层次          │ 读取操作 │ 写入操作 │ DDL 操作  │   │        │
│  ├──────────────────────────────────────────────────────┤        │
│  │  表级锁         │ 可选     │ 共享锁   │ 排他锁    │  │        │
│  │  行级 MVCC     │ 快照     │ 冲突检测  │ 快照      │  │        │
│  │  B-Tree CAS    │ 无锁     │ CAS      │ CAS       │   │        │
│  │  Store 级锁    │ 无锁     │ store()  │ store()   │   │        │
│  │  文件锁         │ 持续心跳  │ 持续心跳  │ 持续心跳   │    │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.7.1 各层冲突预防矩阵
**图 10-33: 追踪一次写请求依次经过的五道关卡**

```text
<!-- 围栏 ch10:10-33 -->
<!-- 示意：一次写请求依次经过的五道关卡，与每道关卡拒掉的冲突 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 一次写请求往上爬，每层各管一类冲突                                                             │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ① FileLock      别的进程已经开着这个库        → 进程级互斥                                     │
│       ↓ 过了：本进程独占 .lock.db / 端口                                                       │
│ ② storeLock     并发的 store() 提交挤在一起    → 提交串行化                                    │
│       ↓ 过了：一次只有一个提交在建镜像                                                         │
│ ③ B树CAS        两个线程同时改同一页           → 结构一致                                      │
│       ↓ 过了：root 引用换成了完整的新版本                                                      │
│ ④ 行级MVCC      别人已改过这一行 / 读到未提交  → 行级可见性                                    │
│       ↓ 过了：写进 undo log，提交时才可见                                                      │
│ ⑤ 表级锁        有 DDL 正持排他锁             → 表结构不变                                     │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 关卡越往下越基础、代价越低；越往上语义越具体、代价也越高                                       │
│ 读请求只过 ④ 拿快照、③ 读 root，①②⑤ 不参与                                                     │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

不同的并发控制层次预防不同的冲突类型，如图 10-33 所示。以下矩阵展示了每个层次覆盖的冲突场景：

```text
<!-- 围栏 ch10:Store-65fe79af -->
┌──────────────────────────────────────────────────────────────────┐
│              各层冲突预防矩阵                                    │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  冲突类型 \ 层次          │ 文件锁  │ Store锁 │ CAS   │ MVCC│表锁│
│  ────────────────────────┼────────┼────────┼───────┼──────┼───── │
│                           │         │         │       │      │   │
│  多进程同时写入           │    ●    │         │       │      │   │
│                           │         │         │       │      │   │
│  store() 与 close() 竞争  │         │    ●    │       │      │   │
│                           │         │         │       │      │   │
│  B-Tree 写-写冲突         │         │         │   ●   │      │   │
│                           │         │         │       │      │   │
│  脏写 (Dirty Write)       │         │         │       │  ●   │   │
│                           │         │         │       │      │   │
│  脏读 (Dirty Read)        │         │         │       │  ●   │   │
│                           │         │         │       │      │   │
│  不可重复读                │         │         │       │  ●      │      │
│                           │         │         │       │      │   │
│  幻读 (Phantom Read)      │         │         │       │  ●   │   │
│                           │         │         │       │      │   │
│  DDL 与 DML 冲突           │         │         │       │         │  ●  │
│                           │         │         │       │      │   │
│  死锁                      │         │         │       │         │  ●  │
│                           │         │         │       │      │   │
│  ● = 该层次预防/处理此冲突  │         │         │       │        │      │
│                                                                  │
│  层次协作示例:                                                   │
│                                                                  │
│  DDL (ALTER TABLE):                                              │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ MVTable.lock(EXCLUSIVE)  → 等待表级排他锁            │        │
│  │ TransactionMap 操作      → MVCC 确保行级隔离         │        │
│  │ MVMap.operate()          → CAS 确保 B-Tree 原子更新  │        │
│  │ store() 或 storeNow()      → storeLock 确保串行化提交│        │
│  │ FileLock 看门狗继续心跳    → 其他进程无法打开        │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
│  只读查询 (SELECT):                                              │
│  ┌──────────────────────────────────────────────────────┐        │
│  │ MVTable.lock(READ)       → 快速路径(无排他则立即返回)│        │
│  │ TransactionMap.get()      → useSnapshot() 获取快照   │        │
│  │ MVMap.get()               → root.get() 无锁读        │        │
│  │ (不需要 storeLock 或 FileLock 参与)                  │        │
│  └──────────────────────────────────────────────────────┘        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```
### 10.7.2 性能权衡分析
**图 10-34: 描绘单次写延迟随并发写者数变化的拐点**

```text
<!-- 围栏 ch10:10-34 -->
<!-- 示意：写延迟随并发写者数变化的拐点，落在 tryLock() 的两级阈值上 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 单次写延迟随并发写者数的变化（横轴写者数，纵轴延迟）                                           │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│   1 写者    ~纳秒    CAS 一次成功，无退避                                                      │
│   少写者    ~纳秒    偶发失败，onSpinWait() 一拍即回                                           │
│   CPU_COUNT 前后    开始出现 yield()：让出时间片，写者重新排队                                 │
│   高竞争    μs~ms   进入 lock.wait(1)：睡 1ms 等唤醒，吞吐开始掉                               │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 延迟的来源不是锁，是退避：CAS 失败后重算路径的代价 × 失败次数                                  │
│ estimateContention() 用 updateAttemptCounter/updateCounter 估比值，                            │
│ 比值越大，越早跳到第三级，宁可睡也不空转                                                       │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 杠杆：缩短事务、减少同一行的并发写、关掉逐次 force                                             │
│ 读不受影响：读只做 root.get()，写者怎么退避都与读无关                                          │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

每层并发控制机制在提供安全性的同时都会带来性能开销，如图 10-34 所示。以下分析展示了在不同工作负载下各层次的性能特征：

| 层次 | 获取时机 | 开销 | 代价与风险 | 优化手段 |
| --- | --- | --- | --- | --- |
| 文件级锁 `FileLock` | 连接时校验，每 2s 一次心跳写入 | 非常低（`.lock.db` < 1KB） | 单进程场景无竞争；多进程访问时心跳成为瓶颈 | 多进程改用 SOCKET 模式 |
| 存储引擎级锁 `storeLock` | 仅 `store()` / `close()` | 低 | 读操作不受影响；大量并发 commit 时公平锁的排队抬高上下文切换 | 后台写入不 `force`，缩短持锁时间 |
| CAS 无锁并发 `RootReference` | 每次读、每次写 | 读 ≈ 纳秒；写无竞争 ≈ 纳秒，有竞争 μs~ms | 高竞争写入时退避导致延迟上升 | 缩短事务、调整 `auto-commitDelay` |
| 行级 MVCC `TransactionMap` | 每次行操作 | 中—高 | `VersionedValue` 包装与 undo log 使写路径变重 | 短事务、避免长快照 |
| 表级锁 `MVTable` | DDL 与写操作 | 低—中 | `ALTER TABLE` 需排他锁，阻塞全部操作 | 快速路径 + 双重检查锁定；规划维护窗口 |

五层各自的开销、代价与优化手段见上表，这里不再逐层重画。

CAS 一层为什么写两个数、而不是一个笼统的「中／无」：它取决于走哪条路、有没有竞争。读路径只有一次 `AtomicReference.get()`，纳秒级。写路径无竞争时是 `tryLock()` 一次 CAS 成功，
同样是纳秒级。要等 `attempt` 越过 `CPU_COUNT`。`tryLock()` 才 `yield()` 让出时间片。再往后进 `lock.wait(1)`，一次等 1ms，
延迟才升到 μs~ms。这条退避阶梯就是 `MVMap.tryLock()` 的全部内容（`MVMap.java` 第 1959-1983 行）。

上表按层次横切；换成按负载纵切，瓶颈就落在不同的几层：

```text
<!-- 围栏 ch10:OLAP-3349b942 -->
┌─────────────────┬──────────────────────┬───────────────────────┐
│ 场景            │ 主要瓶颈             │ 优化建议              │
├─────────────────┼──────────────────────┼───────────────────────┤
│ 高并发只读 OLAP │ 无                   │ 无需调整              │
│ 高并发读写 OLTP │ TxDecisionMaker      │ 短事务                │
│ 大量并发写入    │ CAS 退避 + storeLock │ 调整 auto-commitDelay │
│ DDL 密集型      │ MVTable 排他锁       │ 规划维护窗口          │
│ 多进程访问      │ FileLock 心跳        │ 用 SOCKET 模式        │
└─────────────────┴──────────────────────┴───────────────────────┘
```
### 10.7.3 并发控制架构总结
**图 10-35: 展示四类操作各穿到哪几层**

```text
<!-- 围栏 ch10:10-35 -->
<!-- 示意：四类操作各穿到哪几层：读只碰快照与 CAS，写与 DDL 才层层加锁 -->
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 操作                 穿过的层（从下往上）                       取锁                           │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 读 get(key)          行级MVCC 快照 → B树CAS root.get()           0 把                          │
│ 写 put/remove        行级MVCC 行锁 → B树CAS tryLock → 退避       1 把 CAS                      │
│ 事务提交             行级MVCC undo log → storeLock               1 把锁                        │
│ DDL ALTER TABLE      表级锁排他 → 上面各层照走                   1 把表锁                      │
│ 多进程打开同一库     文件锁（FILE 心跳 / SOCKET 端口）           1 个锁文件                    │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 读优先：读者只付一次原子读的代价，写者才付锁与退避                                             │
│ 分工：文件锁管进程，表级锁管 DDL，MVCC 管行可见性，CAS 管结构一致                              │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

H2 MVStore 的五层并发控制架构体现了"关注点分离"的设计原则。每一层专注于解决一类特定的并发问题，并且层的叠加提供了多层次保护，如图 10-35 所示：

**图 10-36: 五层并发控制总结**

```text
<!-- 围栏 ch10:10-36 -->
<!-- 示意：五层并发控制各层的组件、并发问题与解法，分层为归纳 -->
┌──────────────────────────────────────────────────────────────────┐
│                         五层并发控制总结                         │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  层级  │ 组件        │ 并发问题           │ 解决方案             │
├────────┼─────────────┼────────────────────┼──────────────────────┤
│        │             │                    │                      │
│  第 1  │ MVTable     │ 表级互斥           │ 共享/排他锁 +        │
│  层    │             │ (DDL vs DML)       │ FIFO 队列 +          │
│        │             │ 死锁               │ DFS 死锁检测         │
├────────┼─────────────┼────────────────────┼──────────────────────┤
│        │             │                    │                      │
│  第 2  │ Transaction │ 脏写/脏读          │ VersionedValue +     │
│  层    │ Map         │ 不可重复读/幻读    │ 快照隔离 +           │
│        │             │ 写-写冲突          │ TxDecisionMaker      │
├────────┼─────────────┼────────────────────┼──────────────────────┤
│        │             │                    │                      │
│  第 3  │ MVMap +     │ B-Tree 写-写冲突   │ AtomicReference +    │
│  层    │ RootRef     │ 读-写冲突          │ CAS +                │
│        │             │                    │ 路径复制             │
├────────┼─────────────┼────────────────────┼──────────────────────┤
│        │             │                    │                      │
│  第 4  │ MVStore     │ 提交/关闭冲突      │ ReentrantLock +      │
│  层    │             │ store 重入         │ AtomicBoolean        │
├────────┼─────────────┼────────────────────┼──────────────────────┤
│  第 5  │ FileLock    │ 多进程同时写入     │ 锁文件 + 心跳 /      │
│  层    │             │                    │ TCP Socket           │
│                                                                  │
│  架构总览:                                                       │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  app / session / transaction                               │  │
│  │     │                                                      │  │
│  │  ┌──┴────────────────────────────────────────────────────┐ │  │
│  │  │  第 1 层: MVTable (表级互斥)                          │ │  │
│  │  │     │                                                 │ │  │
│  │  │  ┌──┴───────────────────────────────────────────────┐ │ │  │
│  │  │  │  第 2 层: TransactionMap (行级 MVCC)             │ │ │  │
│  │  │  │     │                                            │ │ │  │
│  │  │  │  ┌──┴──────────────────────────────────────────┐ │ │ │  │
│  │  │  │  │  第 3 层: MVMap CAS (无锁 B-Tree)           │ │ │ │  │
│  │  │  │  │     │                                       │ │ │ │  │
│  │  │  │  │  ┌──┴─────────────────────────────────────┐ │ │ │ │  │
│  │  │  │  │  │  第 4 层: MVStore (提交串行化)         │ │ │ │ │  │
│  │  │  │  │  │     │                                  │ │ │ │ │  │
│  │  │  │  │  │  ┌──┴────────────────────────────────┐ │ │ │ │ │  │
│  │  │  │  │  │  │  第 5 层: FileLock (进程互斥)     │ │ │ │ │ │  │
│  │  │  │  │  │  │  磁盘文件                         │ │ │ │ │ │  │
│  │  │  │  │  │  └───────────────────────────────────┘ │ │ │ │ │  │
│  │  │  │  │  └────────────────────────────────────────┘ │ │ │ │  │
│  │  │  │  └─────────────────────────────────────────────┘ │ │ │  │
│  │  │  └──────────────────────────────────────────────────┘ │ │  │
│  │  └───────────────────────────────────────────────────────┘ │  │
│  │                                                            │  │
│  │  越靠下的层次, 越接近硬件, 保护的对象越基础                │  │
│  │  越靠上的层次, 越接近应用, 提供的语义越丰富                │  │
│  │                                                            │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

这种分层设计是 H2 MVStore 高性能的关键。**读操作经过第 3 层和第 2 层时几乎无锁**（CAS 读和快照读）。只有在写入或 DDL 时才会触发上层的锁机制。这种"读取优先"的设计哲学使得 H2 在 OLTP 场景下能够支持数千并发连接，同时保证 ACID 事务语义。（如图 10-36 所示）

> **参考**: H2 官方文档《Advanced》(`h2/src/docsrc/html/advanced.html#acid`)
> 讨论了 H2 对 ACID 四个特性的支持程度，以及持久性方面的已知限制。

## 10.8 ACID 特性与持久性讨论

ACID（Atomicity、Consistency、Isolation、Durability）是关系数据库事务的核心保证。（如图 10-37 所示）
H2 官方文档在《Advanced》一章中专门讨论了 ACID 的支持范围（详见官方文档 `advanced.html#acid`）。
本章前几节已从源码层面分析了 H2 的事务、锁和持久化机制，本节从 ACID 视角归纳。

**图 10-37: H2 ACID 特性支持矩阵**

```text
<!-- 围栏 ch10:10-37 -->
<!-- 示意：ACID 四特性在 H2 中的支持程度与实现机制对照（跨 MVStore、约束检查、版本链） -->
┌─────────────────┬──────────┬─────────────────────────────────────────────────┐
│    ACID 特性     │ H2 支持  │  实现机制                                          │
├─────────────────┼──────────┼─────────────────────────────────────────────────┤
│  Atomicity      │    ✅    │ MVStore 的原子 chunk 写入 + Undo Log 回滚           │
│  原子性          │          │ commit() 要么全部写入成功，要么回滚到上一个版本        │
├─────────────────┼──────────┼─────────────────────────────────────────────────┤
│  Consistency    │    ✅    │ 约束检查（FOREIGN KEY、CHECK、NOT NULL）           │
│  一致性          │          │ MVStore 版本链确保读取到的总是一致快照               │
├─────────────────┼──────────┼─────────────────────────────────────────────────┤
│  Isolation      │    ⚠️    │ 默认 READ COMMITTED（详见 10.2 节）               │
│  隔离性          │          │ 支持 READ UNCOMMITTED / REPEATABLE READ /         │
│                  │          │ SNAPSHOT / SERIALIZABLE 四种额外级别               │
├─────────────────┼──────────┼─────────────────────────────────────────────────┤
│  Durability     │    ⚠️    │ Chunk 写入后更新 file header 双副本               │
│  持久性          │          │ ⚠️ 官方明确：不保证电源故障下的完全持久性            │
└─────────────────┴──────────┴─────────────────────────────────────────────────┘
```

**原子性（Atomicity）：** MVStore 的 commit 操作是一次原子写入。所有变更页序列化到一个 chunk 中，最后更新 file header。如果写入过程中 JVM 崩溃，file header 仍然指向旧版本，
未完成的 chunk 被丢弃。Undo Log（详见第5章第5.5节）保持单个事务内部的可回滚性。

**一致性（Consistency）：** H2 在执行 DML 时检查所有约束条件（FOREIGN KEY、CHECK、NOT NULL 等）。MVStore 的版本机制确保任何读取操作看到的都是一致的 B-Tree 快照。即使发生崩溃，恢复时 meta map 只指向完整的 chunk，无法读到半写的数据。

**隔离性（Isolation）：** 默认 READ COMMITTED（脏读不可见，不可重复读和幻读可能）。H2 支持额外 4 种隔离级别：READ UNCOMMITTED、REPEATABLE READ、SNAPSHOT 和 SERIALIZABLE（详见第10.2节）。MVCC 模式下，读写不互相阻塞。

**持久性（Durability）：** H2 通过将数据写入 chunk 并更新 file header 来确保持久化。
但官方文档明确指出："This database does not guarantee that all committed transactions survive a power failure"（详见官方文档 `advanced.html#durability_problems`）。
测试表明所有数据库（包括 H2、HSQLDB、PostgreSQL、Derby）在电源故障时都可能丢失已提交事务。原因在于操作系统和硬盘的写缓存。即使 `FileDescriptor.sync()` 或 `FileChannel.force()` 也不够。大多数硬盘并不真正立即把数据刷到物理介质。
对于需要严格持久性的场景，官方建议使用 UPS 或集群模式。

> **参考**: H2 官方文档《Advanced》(`h2/src/docsrc/html/advanced.html#acid` 和 `advanced.html#durability_problems`)
> 完整讨论了 ACID 四个特性的支持情况，以及持久性测试的方法和结果。

<!-- generated:knowledge -->

下表汇总本章必须记住的类型，按包分组；规模与公开方法数用于排阅读顺序。

| 类型 | 包 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- | --- |
| `StringUtils` | `org.h2.util` | 1,415 | 55 | A few String-related utility functions. |
| `DateTimeUtils` | `org.h2.util` | 1,171 | 42 | This utility class contains time conversion functions. |
| `FileLock` | `org.h2.store` | 514 | 8 | The file lock is used to lock a database so that only one process can write to it. |
| `FileStore` | `org.h2.store` | 513 | 22 | This class is an abstraction of a random access file. |
<!-- /generated -->

## 10.9 本章小结

本章围绕 H2 Database MVStore 存储引擎的并发控制体系展开深入分析。这一体系从表级锁到文件级锁，构建了完整的五层并发控制模型。

- 表级锁（MVTable）采用共享/排他锁配合 FIFO 等待队列。它通过基于 DFS 的死锁检测算法解决 DDL 与 DML 之间的互斥，是并发控制体系的最上层。
- 行级 MVCC（TransactionMap）基于 VersionedValue 与 TxDecisionMaker 实现快照隔离，有效防止脏写、脏读、不可重复读和幻读等并发异常，为事务提供隔离性保障。
- 死锁检测算法利用全局事务依赖图深度优先遍历，以事务超时机制为辅助，在保障正确性的同时将运行时开销降至最低。
- 隔离级别实现涵盖三个等级：READ_COMMITTED、REPEATABLE_READ、SERIALIZABLE。可见性规则由提交时间戳与事务版本号的比较决定。
- RootReference CAS 无锁读机制基于 AtomicReference 与三级退避策略。它实现 B-Tree 根引用的无锁更新，使读操作完全无阻塞，是高并发读取性能的核心支撑。
- 文件级锁通过锁文件心跳机制或 TCP Socket 连接保证多进程互斥访问。它阻止第二个进程打开同一数据库文件，从根本上防止数据损坏。
- 五层并发控制架构体现了关注点分离的设计原则，各层专注于解决特定粒度的并发问题。层次叠加提供从进程级到行级的多重保护，是 H2 在高并发 OLTP 场景下保证 ACID 语义的关键所在。

至此，全书从架构设计、包结构、核心流程、算法原理到持久化与并发控制的完整技术脉络已经展开。第11-12章《核心源码导读与全书总结》将转换视角，从读者实践出发。它提供高效的源码阅读路线、调试环境搭建方法和测试框架使用指南。帮助读者将前10章的知识转化为实际的源码分析能力。

## 10.10 常见误区

- **误区**：MVCC 下读操作也要先拿锁，否则会读到半个版本。
  **为什么**：读沿 `TransactionMap.getFromSnapshot()`（`TransactionMap.java:466`）取某个版本根对应的
  不可变快照，不进入表锁 `MVTable.lock()`（`MVTable.java:167`）的等待队列；写才需要排队。

- **误区**：有了文件锁，同一个进程里的多个连接就不会互相写坏。
  **为什么**：文件锁只区分进程；同进程内由表级锁（`MVTable.java:167`，释放见 `:295`）与行级 MVCC 承担互斥，
  文件锁管的是第二个进程能不能打开这个库。

## 10.11 延伸思考

**1. 🟢★ 五层并发控制从表级锁到文件级锁。请说明每一层解决的是哪种粒度的冲突，以及为什么行级 MVCC 之上仍然需要表级锁。**

> 提示：行级锁只解决数据可见性与写冲突，DDL 需要的是一张表的结构不被并发修改，这一互斥无法用行锁表达。
>
> 回顾：§10.1 MVTable 表级锁 + §10.2 TransactionMap 行级 MVCC + §10.7 五层并发控制全景。

**2. 🔵★★ 死锁检测基于全局事务依赖图的深度优先遍历。请说明为什么依赖图会形成环，以及超时机制在其中扮演的是补充还是替代角色。**

> 提示：环来自「持有 A 等 B」与「持有 B 等 A」；超时只能在检测滞后时兜底，不能替代检测——否则死锁会以长事务超时的形式暴露。
>
> 回顾：§10.3 死锁检测算法。

**3. 🔵★★ 隔离级别的实现靠提交时间戳与事务版本号比较。请说明 SERIALIZABLE 的额外开销来自哪里，以及它是否等于「完全串行执行」。**

> 提示：额外开销来自冲突检测与可能的失败重试；串行化保证的是可串行化的结果，而非物理串行。
>
> 回顾：§10.4 隔离级别实现。

**4. 🟠★★★ RootReference 的 CAS 无锁读依赖三级退避策略。请说明读线程在整个读过程中依赖什么保证看不见「半个更新」，并给出一个能观测到版本切换中途状态的实验设计。**

> 提示：根引用的原子切换保证读者要么拿到旧根、要么拿到新根；构造一个持续写的事务，同时统计读线程观察到的版本号是否单调。
>
> 回顾：§10.5 RootReference CAS 无锁读 + §9.2 B-Tree 与 Page 结构。

## 10.12 延展阅读

- 文件格式（File/Chunk/Page 三级）：H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#fileFormat`)
- ACID 特性与持久性讨论：H2 官方文档《Advanced》(`h2/src/docsrc/html/advanced.html#acid`)
- 持久性已知问题：H2 官方文档《Advanced》(`h2/src/docsrc/html/advanced.html#durability_problems`)
- 本书第6章§6.1-6.3 — B-Tree/COW/MVCC 算法基础
- 本书第6章§6.8-6.11 — Chunk/LIRS/FreeSpace/MVStore 平衡算法
- 本书第7章§7.1.5 — Session 锁机制与线程模型

---

## 附：源码版本变更说明

版本差异只在[附录 B《源码版本变更说明》](appendix-b-version-changes.md)里记，正文不复述。附录 B 的 B.1 与 B.2 两张表逐条给出「之前 → 现在」和它对读者判断的影响：引擎核心层 12 条、事务子系统 11 条。

差异集中在五个机制上，读附录 B 之前值得先记住它们各自管什么。`CommitDecisionMaker` 是提交决策器。事务提交时，
它按页批量把 Undo Log 里的记录从 uncommitted 转成 committed。变更因此对其他事务可见。`Compact` 指紧凑化：重写填充率低的 Chunk 回收磁盘空间。它语义上接近 LSM-Tree 的 compaction，
但作用在 COW B-Tree 上。`Queue` 是等锁队列：表级锁以 FIFO 顺序组织等待线程，配合死锁检测避免活锁。`Recover` 是离线恢复入口：`org.h2.tools.Recover` 既可单独运行，
也是崩溃后启动时自动恢复路径的复用基础（命令行用法见第11章的调试工具一节）。`VersionedValue` 是带版本标记的值记录。它的序列化格式决定新旧数据文件能否互读。

同一份差异写两遍没有任何收益：改一次要记得改两处，而读者只会看到其中一处与源码对不上，所以正文只留指针。本书分析的源码版本以封面「源代码信息」表为准，正文不重复声明版本号。

<!-- type-index:start -->
本章公开类型的源码范围索引：

- `org.h2.store`：`CountingReaderInputStream`（`CountingReaderInputStream.java:23-134`）、`Data`（`Data.java:28-247`）、`DataHandler`（`DataHandler.java:17-122`）、`DataReader`（`DataReader.java:17-149`）、`FileLister`（`FileLister.java:23-145`）、`FileLock`（`FileLock.java:39-552`）、`FileStore`（`FileStore.java:26-538`）、`FileStoreInputStream`（`FileStoreInputStream.java:18-172`）、`FileStoreOutputStream`、`InDoubtTransaction`（`InDoubtTransaction.java:13-84`）、`LobStorageFrontend`（`LobStorageFrontend.java:20-119`）、`LobStorageInterface`（`LobStorageInterface.java:19-113`）、`LobStorageRemoteInputStream`（`LobStorageRemoteInputStream.java:18-88`）、`RangeInputStream`（`RangeInputStream.java:17-119`）、`RangeReader`（`RangeReader.java:16-119`）、`RecoverTester`（`RecoverTester.java:32-207`）
- `org.h2.util`：`AbbaDetector`、`AbbaLockingDetector`（`AbbaLockingDetector.java:23-278`）、`Bits`（`Bits.java:17-108`）、`ByteStack`（`ByteStack.java:15-137`）、`Cache`（`Cache.java:13-105`）、`CacheHead`（`CacheHead.java:11-34`）、`CacheLRU`（`CacheLRU.java:18-399`）、`CacheObject`（`CacheObject.java:13-97`）、`CacheTQ`（`CacheTQ.java:18-151`）、`CacheWriter`（`CacheWriter.java:14-52`）、`CloseWatcher`（`CloseWatcher.java:21-138`）、`DateTimeTemplate`（`DateTimeTemplate.java:46-904`）、`DateTimeUtils`（`DateTimeUtils.java:29-1199`）、`DbDriverActivator`（`DbDriverActivator.java:15-67`）、`DebuggingThreadLocal`（`DebuggingThreadLocal.java:17-62`）、`HasSQL`（`HasSQL.java:11-87`）、`IntArray`（`IntArray.java:13-183`）、`IntervalUtils`（`IntervalUtils.java:23-879`）、`IOUtils`（`IOUtils.java:34-510`）、`JdbcUtils`（`JdbcUtils.java:55-839`）、`JSR310Utils`（`JSR310Utils.java:48-472`）、`LegacyDateTimeUtils`（`LegacyDateTimeUtils.java:31-359`）、`MathUtils`（`MathUtils.java:19-339`）、`MemoryEstimator`（`MemoryEstimator.java:30-225`）、`MemoryUnmapper`（`MemoryUnmapper.java:19-111`）、`NetUtils`（`NetUtils.java:25-419`）、`NetworkConnectionInfo`（`NetworkConnectionInfo.java:14-118`）、`OsgiDataSourceFactory`（`OsgiDataSourceFactory.java:39-351`）、`ParserUtil`（`ParserUtil.java:9-703`）、`Permutations`（`Permutations.java:32-205`）、`Profiler`（`Profiler.java:32-543`）、`ScriptReader`（`ScriptReader.java:20-356`）、`SimpleColumnInfo`（`SimpleColumnInfo.java:16-96`）、`SmallLRUCache`（`SmallLRUCache.java:17-65`）、`SmallMap`（`SmallMap.java:17-105`）、`SoftValuesHashMap`（`SoftValuesHashMap.java:24-132`）、`SortedProperties`（`SortedProperties.java:31-203`）、`SourceCompiler`（`SourceCompiler.java:55-663`）、`StringUtils`（`StringUtils.java:28-1442`）、`Task`（`Task.java:14-140`）、`TempFileDeleter`（`TempFileDeleter.java:21-156`）、`ThreadDeadlockDetector`（`ThreadDeadlockDetector.java:27-224`）、`TimeZoneProvider`（`TimeZoneProvider.java:20-461`）、`Tool`（`Tool.java:22-171`）、`Utils`（`Utils.java:33-864`）、`Utils10`（`Utils10.java:18-74`）、`Utils21`（`Utils21.java:14-54`）
- `org.h2.util.geometry`：`EWKBUtils`（`EWKBUtils.java:46-612`）、`EWKTUtils`（`EWKTUtils.java:41-929`）、`GeoJsonUtils`（`GeoJsonUtils.java:43-498`）、`GeometryUtils`（`GeometryUtils.java:11-491`）、`JTSUtils`（`JTSUtils.java:49-537`）
- `org.h2.util.json`：`JSONArray`（`JSONArray.java:15-109`）、`JSONBoolean`（`JSONBoolean.java:11-58`）、`JSONByteArrayTarget`（`JSONByteArrayTarget.java:23-276`）、`JSONBytesSource`（`JSONBytesSource.java:15-273`）、`JsonConstructorUtils`（`JsonConstructorUtils.java:19-124`）、`JSONItemType`（`JSONItemType.java:11-59`）、`JSONNull`（`JSONNull.java:11-37`）、`JSONNumber`（`JSONNumber.java:13-48`）、`JSONObject`（`JSONObject.java:15-84`）、`JSONString`（`JSONString.java:11-44`）、`JSONStringSource`（`JSONStringSource.java:15-176`）、`JSONStringTarget`（`JSONStringTarget.java:15-262`）、`JSONTarget`（`JSONTarget.java:16-121`）、`JSONTextSource`、`JSONValidationTarget`（`JSONValidationTarget.java:11-31`）、`JSONValidationTargetWithoutUniqueKeys`（`JSONValidationTargetWithoutUniqueKeys.java:15-158`）、`JSONValidationTargetWithUniqueKeys`（`JSONValidationTargetWithUniqueKeys.java:17-174`）、`JSONValue`（`JSONValue.java:11-42`）、`JSONValueTarget`（`JSONValueTarget.java:14-169`）
<!-- type-index:end -->
