# 图库分类：示意/示例 与 画错 API

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：全书图库的分类读数与逐图判据；文末的 `json` 围栏是同一份内容的机器可读副本

四类各指什么：**示意/示例** 画的是概念、示例数据或跨类流程，不声称是本树的某个成员；**画错 API** 声称画本树的成员，但名字与源码不符；**待判** 不读更多源码判不了；**忠实缺出处** 点名都在树里、缺的是出处区间（只出现在 `appendix-a`）。

下面的表与文末的 `json` 围栏是同一份分类的两面：改一处就要同时改另一处，围栏那份不是另一次测量。

判据是「图里点名的标识符在这棵树里存在吗」，由 `src/python/audit/figure_members.py` 判；本文件只回答它判出来的每张图属于哪一类。

源码根是 `book.toml [sources].src_main` 指向的那棵树（被分析项目的入口源码目录，包前缀 `org.h2`），下面的 `file:line` 都相对它书写；`L####` 指手稿里的行号。全书 507 张图（`src/python/audit/figure_members.py` 的图块计数，`src/python/manuscript/figure_provenance.py --report` 的合计数同值），点名校验用的词表取自那棵树下全部 `.java`。

`6-91`、`6-92`、`6-95`、`6-99`、`6-100` 五条的行号此前比手稿实际行号小 7：其中 5 行来自更早的改动，另 2 行是这批改动给 6-83、6-87 补的两条 `示意：` 行（这批改动在 6-83 之后、6-91 之前的其余改动一增一减，净额为 0），所以不能再说它们「与这批改动无关」。这五条的行号现已按手稿逐条重测，与手稿一致。

## 两个读数

门禁自己的判据只认三种写法：`name(` 的调用、`Type.member` 的限定名、反引号里至少八个字符的 camelCase。按它数，全书点名了树里不存在标识符的图是 **45** 张。`src/python/audit/figure_members.py` 报的是 **1** 张（图 7-44）：261 张图已带 `示意：` 声明而这道门禁不判已声明示意的图，45 是同一判据不跳过这些声明时的读数。

把判据放宽到「围栏里任何 camelCase 或内嵌大写的词」（不要求反引号、不要求带括号），同一批图变成 **125** 张：多出来的部分是纯文字行里的成员名，例如 `visibleCols`、`checkCommit` 这类只写在方框里的名字。本分类覆盖放宽后的 **133** 张，因为分类的目的不是复核门禁，而是把图库分干净；门禁的既有判据与判红范围这次不动。

四类的张数：

| 类 | 意义 | 张数 |
| --- | --- | --- |
| 示意/示例 | 画的是概念、示例数据或跨类流程，不声称是本树的某个成员 | 58 |
| 画错 API | 图声称画的是本树的成员，名字与源码不符（缩写、1.x 旧名、错拼或结构错） | 62 |
| 待判 | 不读更多源码无法判 | 9 |
| 忠实缺出处 | 点名都在树里，名字层面无缺陷；缺的是出处区间，不属本判据 | 4 |

`忠实缺出处` 只用于 `appendix-a`：那几张图的点名都能在树里找到，名字层面没有缺陷，缺的是「它渲染的是哪段声明」这条出处区间。它不属于本判据的两分法，单列出来是为了不把它误记成示意图。

## 逐章张数

| 章 | 示意/示例 | 画错 API | 待判 | 忠实缺出处 | 合计 |
| --- | --- | --- | --- | --- | --- |
| ch1-2-architecture.md | 3 | 11 | 0 | 0 | 14 |
| ch3-packages.md | 8 | 9 | 2 | 0 | 19 |
| ch4-5-modules-processes.md | 8 | 7 | 1 | 0 | 16 |
| ch6-1-data-structures.md | 11 | 1 | 0 | 0 | 12 |
| ch6-2-storage-algorithms.md | 4 | 5 | 1 | 0 | 10 |
| ch6-3-query-algorithms.md | 6 | 4 | 2 | 0 | 12 |
| ch7-sql-execution.md | 5 | 13 | 2 | 0 | 20 |
| ch8-query-optimizer.md | 7 | 1 | 0 | 0 | 8 |
| ch11-12-guide-summary.md | 3 | 3 | 1 | 0 | 7 |
| appendix-a-case-studies.md | 3 | 8 | 0 | 4 | 15 |
| **合计** | **58** | **62** | **9** | **4** | **133** |

画错 API 62 张已全部按源码改完；9 张「待判」也已逐张定性（处置栏记「…（已定性）」）。张数按分类计，不因改签而变。张数按分类计，不因改签而变。张数按分类计，不因改签而变。

`appendix-a` 那一行的分母是 15 而不是 18：A-7、A-9、A-18 三张既无点名缺陷也无出处问题，不在本表里，十八张的逐张判据见下一节。

## 逐图判据

### ch1-2-architecture.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 1-4（L159） | 画错 API | 缩写 | 改标签（已改） | FileNio 无此类：store.fs 下是 FilePathNioMem @org/h2/store/fs/niomem/FilePathNioMem.java:20、FilePathNioMapped @org/h2/store/fs/niomapped/FilePathNioMapped.java:16；JdbcPreparedStmt → JdbcPreparedStatement @org/h2/jdbc/JdbcPreparedStatement.java:81 |
| 2-1（L601） | 示意/示例 | 伪码变量 | 宣告示意 | connInfo / sessionLocal 是流程链上的局部变量（Database.createSession(connInfo)、new JdbcConnection(sessionLocal)），不是类名 |
| 2-4（L783） | 画错 API | 1.x 旧名 | 按源码重画（已重画） | RowDescription → ResultColumn @org/h2/result/ResultColumn.java:17；DataRow → Row @org/h2/result/Row.java:15 |
| 2-5（L886） | 示意/示例 | 伪码变量 | 宣告示意 | connInfo 是 Engine.openSession 的入参变量名 |
| 2-6（L947） | 画错 API | 名字错 | 按源码重画（已重画） | schemaMap/userMap/roleMap/sessionMap/mainLock/temporaryTables 都不是 Database 的字段：真实字段是 usersAndRoles/settings/schemas/rights/comments @org/h2/engine/Database.java:138-142；会话临时表与锁在 SessionLocal（locks @org/h2/engine/SessionLocal.java:151） |
| 2-8（L1086） | 画错 API | 名字错 | 改标签（已改） | CommentOn → Comment @org/h2/engine/Comment.java:15 |
| 2-10（L1246） | 画错 API | 1.x 旧名 | 按源码重画（已重画） | FirstLastValueFunction / LeadLagFunction 无此类：窗口函数统一由 WindowFunction @org/h2/expression/analysis/WindowFunction.java:29 与 WindowFunctionType @org/h2/expression/analysis/WindowFunctionType.java:11 表达 |
| 2-11（L1332） | 画错 API | 名字错 | 改标签（已改） | secondaryIndexes 不是 Table 的字段：索引统一存在 MVTable.indexes @org/h2/mvstore/db/MVTable.java:126，二级索引是其中的 MVSecondaryIndex @org/h2/mvstore/db/MVSecondaryIndex.java:42 |
| 2-13（L1507） | 画错 API | 名字错 | 改标签（已改） | backgroundWriter → backgroundWriterThread @org/h2/mvstore/FileStore.java:221，线程类型 BackgroundWriterThread @org/h2/mvstore/FileStore.java:2336 |
| 2-14（L1571） | 画错 API | 结构错 | 按源码重画（已重画） | Page 没有 nextLeaf / childPageRefs 字段：真实字段是 keys @org/h2/mvstore/Page.java:85 与 NonLeaf 的 children @org/h2/mvstore/Page.java:191；叶子到叶子的链在 2.x 不存在 |
| 2-15（L1691） | 画错 API | 结构错 | 按源码重画（已重画） | FilePath.register(FilePath) @org/h2/store/fs/FilePath.java:98 收的是 FilePath 实例，不是 (名字, Class) 对；niomem 的 scheme 是 "nioMemFS" @org/h2/store/fs/niomem/FilePathNioMem.java:206 |
| 2-16（L1752） | 画错 API | 名字错 | 改标签（已改） | FileBase 的子树只有 FileBaseDefault @org/h2/store/fs/FileBaseDefault.java:16；FileBaseDisk/FileBaseMem/FileBaseEncrypt 不存在（FileBase @org/h2/store/fs/FileBase.java:19）。另：FilePathDisk 基于 FileChannel @org/h2/store/fs/disk/FilePathDisk.java:53，不是 RandomAccessFile |
| 2-17（L1849） | 画错 API | 缩写 | 改标签（已改） | DbObj → DbObject @org/h2/engine/DbObject.java:20；JdbcConn → JdbcConnection @org/h2/jdbc/JdbcConnection.java:72；JdbcDS → JdbcDataSource @org/h2/jdbcx/JdbcDataSource.java:61；ValueE → ValueExpression @org/h2/expression/ValueExpression.java:20；LobStuff → LobStorageInterface @org/h2/store/LobStorageInterface.java:19（实现 LobStorageMap @org/h2/mvstore/db/LobStorageMap.java:56） |
| 2-21（L2232） | 示意/示例 | 图内已声明 | 无 | 图首已写「PageStore 已不在本树」：PageStoreTable / PageIndex / DataPage 是 v1.x 旧引擎的名字，与之对照的是 MVTable @org/h2/mvstore/db/MVTable.java:53 |

### ch3-packages.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 3-3（L112） | 画错 API | 缩写 | 改标签（已改） | TableFilt → TableFilter @org/h2/table/TableFilter.java:47；IndexCndt → IndexCondition @org/h2/index/IndexCondition.java:43；ValueExpr → ValueExpression @org/h2/expression/ValueExpression.java:20；BinaryOp → BinaryOperation @org/h2/expression/BinaryOperation.java:23；FileDisk → FilePathDisk @org/h2/store/fs/disk/FilePathDisk.java:53；FileNio → FilePathNioMem @org/h2/store/fs/niomem/FilePathNioMem.java:20；JdbcPreparedStmt → JdbcPreparedStatement @org/h2/jdbc/JdbcPreparedStatement.java:81 |
| 3-8（L378） | 画错 API | 名字错 | 改标签（已改） | lockTable 不是字段：会话持有的表锁是 locks @org/h2/engine/SessionLocal.java:151 |
| 3-10（L526） | 画错 API | 名字错 | 改标签（已改） | AlterIndex 无此类：DDL 里只有 AlterIndexRename @org/h2/command/ddl/AlterIndexRename.java:21 |
| 3-12（L573） | 画错 API | 名字错 | 改标签（已改） | commandMap → queryCache（`SmallLRUCache<String, Command>`）@org/h2/engine/SessionLocal.java:190；schemaVersion 未找到对应字段，改名时一并按源码核 |
| 3-16（L756） | 示意/示例 | 伪码变量 | 宣告示意 | innerCursor 是扫描循环的局部游标名 |
| 3-18（L838） | 示意/示例 | 记法外部 | 宣告示意 | logN 是复杂度记法 O(log N)，不是标识符 |
| 3-22（L1033） | 画错 API | 名字错 | 改标签（已改） | File Header 的键是 blockSize / created @org/h2/mvstore/FileStore.java:64,66，没有 chunkSize / createdAt |
| 3-26（L1227） | 示意/示例 | 伪码变量 | 宣告示意 | ownerTxnId / commitTimestamp / snapshotTimestamp / currentTxnId 是可见性判断算法里的变量名；mvstore.tx 下没有同名字段（提交判定见 TxDecisionMaker @org/h2/mvstore/tx/TxDecisionMaker.java:193-215） |
| 3-28（L1282） | 示意/示例 | 伪码变量 | 宣告示意 | 同上：version_R_v2.ownerTxnId / commitTimestamp 为算法变量 |
| 3-31（L1431） | 示意/示例 | 记法外部 | 宣告示意 | O(log N) 复杂度记法 |
| 3-34（L1575） | 画错 API | 缩写 | 改标签（已改） | FileNio → FilePathNioMem @org/h2/store/fs/niomem/FilePathNioMem.java:20 / FilePathNioMapped @org/h2/store/fs/niomapped/FilePathNioMapped.java:16 |
| 3-36（L1642） | 待判 | 源未核 | 改标签（已定性） | SessionId / clientSocket：TcpServerThread 的字段是 session @org/h2/server/TcpServerThread.java:58 与构造入参 socket @org/h2/server/TcpServerThread.java:73；SessionId 是否指协议字段需读报文后再定 |
| 3-38（L1724） | 示意/示例 | 图内已声明 | 无 | 图内已写「含 v2.x 已移除的 ValueMap」：org/h2/value 下无 ValueMap，同族现为 ValueJson @org/h2/value/ValueJson.java:31 |
| 3-39（L1778） | 画错 API | 名字错 | 改标签（已改） | parseTS → parseDateTimeType @org/h2/command/Parser.java:6253；stringCache 是局部变量 |
| 3-40（L1824） | 示意/示例 | 记法外部 | 宣告示意 | TimSort 是 JDK 排序算法的名字，不是本树的类 |
| 3-43（L1965） | 画错 API | 缩写 | 改标签（已改） | DeleteDb → DeleteDbFiles @org/h2/tools/DeleteDbFiles.java:21 |
| 3-46（L2120） | 待判 | 源未核 | 改标签（已定性） | compressLen / pageSettings 在 store 与 mvstore 下都没有同名成员，压缩判定的真实落点未定位 |
| 3-48（L2208） | 示意/示例 | 示例数据 | 宣告示意 | allowXXX / supportXXX / treatXXX 是命名约定的占位写法 |
| 3-52（L2398） | 画错 API | 缩写 | 改标签（已改） | FileDisk → FilePathDisk @org/h2/store/fs/disk/FilePathDisk.java:53 |

### ch4-5-modules-processes.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 4-6（L241） | 画错 API | 名字错 | 按源码重画（已重画） | 初始化与关闭链里只有 closeStore(boolean,int) @org/h2/mvstore/MVStore.java:798 是真实成员；closeSessions / commitInProgress / initSystemTables 在树里没有对应方法 |
| 4-10（L349） | 画错 API | 缩写 | 改标签（已改） | AtomicRef → AtomicReference（MVMap.root 的声明类型 @org/h2/mvstore/MVMap.java:45） |
| 4-15（L565） | 画错 API | 缩写 | 改标签（已改） | beforeCommitOr… → beforeCommitOrRollback() @org/h2/engine/SessionLocal.java:813 |
| 4-19（L713） | 画错 API | 缩写 | 改标签（已改） | RootRef → RootReference @org/h2/mvstore/RootReference.java:16 |
| 4-27（L981） | 示意/示例 | 伪码变量 | 宣告示意 | oldRef/newRef/oldRoot/newRoot 是 CAS 步骤里的局部变量名 |
| 4-29（L1062） | 画错 API | 名字错 | 改标签（已改） | `root: AtomicReference<RootRef>` → `MVMap.root: AtomicReference<RootReference<K,V>>` @org/h2/mvstore/MVMap.java:45 |
| 4-36（L1378） | 示意/示例 | 缩写 | 宣告示意 | openTx / cmtTx 是阶段缩写（openTransaction / commit 两类阶段），不是成员名 |
| 4-42（L1652） | 示意/示例 | 示例数据 | 宣告示意 | commitDecision / rollbackDecision 是决策结果的两栏；真实类型是 CommitDecisionMaker @org/h2/mvstore/tx/CommitDecisionMaker.java:25 与 RollbackDecisionMaker @org/h2/mvstore/tx/RollbackDecisionMaker.java:18，两者同在 TxDecisionMaker 之下 |
| 4-43（L1670） | 画错 API | 缩写 | 改标签（已改） | AtomicRef → AtomicReference @org/h2/mvstore/MVMap.java:45 |
| 4-51（L1944） | 示意/示例 | 伪码变量 | 宣告示意 | secondaryIndex 是循环里的索引数组名 |
| 4-54（L2173） | 示意/示例 | 伪码变量 | 宣告示意 | indexCursor 是取数路径上的局部游标名 |
| 5-4（L2411） | 示意/示例 | 伪码变量 | 宣告示意 | indexCursor / rowsRemaining 是循环局部变量 |
| 5-30（L3594） | 画错 API | 缩写 | 改标签（已改） | FreeSpaceBit → FreeSpaceBitSet @org/h2/mvstore/FreeSpaceBitSet.java:15 |
| 5-42（L4130） | 待判 | 源未核 | 改标签（已定性） | curCT / prevCT 在 mvstore.tx 下没有同名字段，压缩时的版本切换落点未定位 |
| 5-45（L4233） | 示意/示例 | 伪码变量 | 宣告示意 | mapRef 是示例里的局部变量名 |
| 5-46（L4282） | 示意/示例 | 伪码变量 | 宣告示意 | mapRef 同上 |

### ch6-1-data-structures.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 6-2（L356） | 示意/示例 | 示例数据 | 无 | medianKey 是局部变量；copy() @org/h2/mvstore/Page.java:382 与 split(int) @org/h2/mvstore/Page.java:426 都是真方法 |
| 6-3（L438） | 示意/示例 | 伪码变量 | 宣告示意 | insertionPoint / treeHeight 是二分查找与高度估算的局部变量 |
| 6-4（L528） | 示意/示例 | 示例数据 | 无 | LeafB / NodeA 是示例页面标签，path/copy 的走法对得上 Page.copy() |
| 6-5（L1098） | 示意/示例 | 示例数据 | 无 | LeafJ/LeafK/LeafL/NodeA 是示例页面标签 |
| 6-6（L1183） | 示意/示例 | 伪码变量 | 无 | newRef/oldRef/otherRef 是 CAS 时间线上的变量名 |
| 6-7（L1261） | 示意/示例 | 伪码变量 | 宣告示意 | newRef/oldRef 是 CAS 变量名，缺一行「示意：」声明 |
| 6-10（L1519） | 画错 API | 缩写 | 改标签（已改） | RootRef → RootReference @org/h2/mvstore/RootReference.java:16（LeafJ/LeafL/newRef/oldRef 属示例标签与变量） |
| 6-12（L1647） | 示意/示例 | 伪码变量 | 宣告示意 | newRef/oldRef 是 CAS 变量名，缺「示意：」声明 |
| 6-13（L1693） | 示意/示例 | 伪码变量 | 无 | newRef/oldRef 是 CAS 变量名 |
| 6-14（L1969） | 示意/示例 | 示例数据 | 无 | LeafK/NodeA 是示例页面标签，newRef/newerRef/oldRef 是 CAS 变量 |
| 6-18（L2335） | 示意/示例 | 伪码变量 | 宣告示意 | myTransactionId 是局部变量；真实字段是 VersionedValueUncommitted.transactionId（写事务号） |
| 6-23（L2935） | 示意/示例 | 记法外部 | 无 | O(log N) 复杂度记法 |

### ch6-2-storage-algorithms.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 6-28（L459） | 画错 API | 名字错 | 改标签（已改） | compactMove 无此方法：压缩入口是 MVStore.compact(int,int) @org/h2/mvstore/MVStore.java:1136 |
| 6-33（L1283） | 画错 API | 名字错 | 按源码重画（已重画） | lirRatio / maxLIR 不是配置项：CacheLongKeyLIRS 的可调项是 stackMoveDistance @org/h2/mvstore/cache/CacheLongKeyLIRS.java:58 与 nonResidentQueueSize @org/h2/mvstore/cache/CacheLongKeyLIRS.java:59 |
| 6-36（L1647） | 画错 API | 名字错 | 按源码重画（已重画） | lirRatio → stackMoveDistance @org/h2/mvstore/cache/CacheLongKeyLIRS.java:58；nonResidentQueue → nonResidentQueueSize @org/h2/mvstore/cache/CacheLongKeyLIRS.java:59 |
| 6-38（L1832） | 画错 API | 缩写 | 改标签（已改） | isFrag… → isFragmented() @org/h2/mvstore/FreeSpaceBitSet.java:136 |
| 6-44（L2213） | 画错 API | 名字错 | 改标签（已改） | compactMove → MVStore.compact(int,int) @org/h2/mvstore/MVStore.java:1136 |
| 6-47（L2446） | 示意/示例 | 示例数据 | 无 | freeBefore/freeAfter 是图内声明过的示例取值 |
| 6-48（L2545） | 待判 | 源未核 | 改标签（已定性） | RandomAccessFile 出现在写路径的分层框里；2.x 的写入走 FileChannel（FileStore 的 writeFully 一族），该框到底画什么需读源码后定 |
| 6-55（L3380） | 示意/示例 | 伪码变量 | 无 | maxKeys 是容量公式里的变量 |
| 6-57（L3483） | 示意/示例 | 伪码变量 | 无 | NewRoot / newRoot 是分裂步骤里的变量 |
| 6-60（L3742） | 示意/示例 | 示例数据 | 无 | tCount 是评估维度里的参数化取值 |

### ch6-3-query-algorithms.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 6-68（L213） | 示意/示例 | 图内已声明 | 无 | 图内已写「按盒宽缩写」并给出对照：BruteForceAll = calculateBruteForceAll、getMaxBruteForce = getMaxBruteForceFilters @org/h2/command/query/Optimizer.java:68 |
| 6-78（L1124） | 画错 API | 缩写 | 改标签（已改） | BruteForce 未声明缩写，真实入口是 getMaxBruteForceFilters @org/h2/command/query/Optimizer.java:68 |
| 6-81（L1494） | 示意/示例 | 示例数据 | 无 | ObjA–ObjH / NodeB 是图内声明的示例对象与示例节点 |
| 6-82（L1564） | 示意/示例 | 示例数据 | 无 | ObjA–ObjF、groupA/groupB、increaseA/increaseB、lowestMin/highestMax、seedA/seedB 是示例对象与算法变量；图内已声明 getAreaIncrease 是真方法（increaseBounds @org/h2/mvstore/rtree/SpatialDataType.java:156） |
| 6-83（L1650） | 示意/示例 | 示例数据 | 宣告示意 | ObjA–ObjF 是示例对象，画的是与 6-82 同一组数据的分裂结果；「示意：」行已补，声明不再缺项 |
| 6-85（L1767） | 示意/示例 | 示例数据 | 无 | LeafA1–LeafB3 / NodeA / NodeB 是示例节点标签 |
| 6-87（L1966） | 示意/示例 | 示例数据 | 宣告示意 | LeafA1–LeafB2、NodeA/NodeB、NodeP*/NodeR*、P1L1–P2L2 是示例树的节点标签；「示意：」行已补，声明不再缺项 |
| 6-91（L2476） | 待判 | 源未核 | 改标签（已定性） | keywordMap 在 command 包下没有同名成员，词表查找的真实落点未定位 |
| 6-92（L2576） | 待判 | 源未核 | 改标签（已定性） | keywordMap 同上 |
| 6-95（L2858） | 画错 API | 1.x 旧名 | 按源码重画（已重画） | 十六个类名都不在本树：Plus/Minus/Multiplication/Division/ModulusExpression、BitwiseAnd/BitwiseOr、CompareAnd/CompareOr、ConcatenationExpression、InPredicate/LikePredicate/IsNullPredicate、ColumnExpression/FunctionExpression、ScalarSubquery。真实落点是 BinaryOperation(OpType) @org/h2/expression/BinaryOperation.java:23（Parser 里 PLUS/MINUS 的构造 @org/h2/command/Parser.java:3438）、ConcatenationOperation @org/h2/expression/ConcatenationOperation.java:26、ConditionAndOr @org/h2/expression/condition/ConditionAndOr.java:23、ConditionIn @org/h2/expression/condition/ConditionIn.java:25、CompareLike @org/h2/expression/condition/CompareLike.java:35、NullPredicate @org/h2/expression/condition/NullPredicate.java:25、ExpressionColumn @org/h2/expression/ExpressionColumn.java:44、Subquery @org/h2/expression/Subquery.java:29、函数族 org/h2/expression/function/（如 Function1 @org/h2/expression/function/Function1.java:14）；同一张图的 AST 段已写 BinaryOperation(PLUS) 与 NullPredicate，前后自相矛盾 |
| 6-99（L3195） | 画错 API | 名字错 | 改标签（已改） | firstToken → currentToken @org/h2/command/ParserBase.java:166；parseFactor → readFactor() @org/h2/command/Parser.java:3447；parseSelectExpression → parseSelectExpressions(Select) @org/h2/command/Parser.java:2847；parseCreateIndex 无此方法（同类为 parseCreateTable） |
| 6-100（L3312） | 画错 API | 名字错 | 改标签（已改） | firstToken → currentToken @org/h2/command/ParserBase.java:166 |

### ch7-sql-execution.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 7-5（L308） | 示意/示例 | 伪码变量 | 无 | genKeysRequest 是 generatedKeysRequest 的流程缩写，属局部参数 |
| 7-6（L387） | 画错 API | 缩写 | 改标签（已改） | checkParams → Prepared.checkParameters() @org/h2/command/Prepared.java:195 |
| 7-26（L1389） | 画错 API | 名字错 | 改标签（已改） | selectList → Query.expressionArray @org/h2/command/query/Query.java:98；whereCondition → Select.condition @org/h2/command/query/Select.java:100 |
| 7-27（L1438） | 画错 API | 名字错 | 改标签（已改） | selectList → Query.expressionArray @org/h2/command/query/Query.java:98；whereCondition → Select.condition @org/h2/command/query/Select.java:100；OrderItem → QueryOrderBy @org/h2/command/query/QueryOrderBy.java:14 / SortOrder @org/h2/result/SortOrder.java:28 |
| 7-31（L1670） | 示意/示例 | 伪码变量 | 无 | localCachedID / newID 是元数据号缓存里的局部变量 |
| 7-33（L1749） | 待判 | 源未核 | 改标签（已定性） | MVMap 上没有 hashMap 字段，节点索引容器的真实字段名未定位 |
| 7-37（L1913） | 示意/示例 | 伪码变量 | 无 | currentMetaID 是局部变量，取值来自 database.getModificationMetaId() |
| 7-44（L2220） | 画错 API | 结构错 | 按源码重画（已重画） | Command.start() 只记时（@org/h2/command/Command.java:137-141），没有 session.checkCommit()，也没有 setCurrentCommand；真实接缝是 Command.executeQuery @org/h2/command/Command.java:184 里调 SessionLocal.startStatementWithinTransaction @org/h2/engine/SessionLocal.java:1696，后者在 :1739 调 setCurrentCommand @org/h2/engine/SessionLocal.java:1287；参数检查在 Prepared.checkParameters @org/h2/command/Prepared.java:195 |
| 7-53（L2656） | 示意/示例 | 示例数据 | 无 | setXxx 是 JavaBean setter 的通用写法，不是成员名 |
| 7-55（L2725） | 画错 API | 名字错 | 改标签（已改） | alwaysRecompile → Prepared.needRecompile() @org/h2/command/Prepared.java:122 与 CommandContainer.recompileIfRequired() @org/h2/command/CommandContainer.java:107 |
| 7-56（L2789） | 画错 API | 名字错 | 改标签（已改） | alwaysRecompile → Prepared.needRecompile() @org/h2/command/Prepared.java:122；newPrepared 是局部变量 |
| 7-58（L2934） | 画错 API | 缩写 | 改标签（已改） | TableFtr → TableFilter @org/h2/table/TableFilter.java:47；filterCond → TableFilter.filterCondition @org/h2/table/TableFilter.java:97 |
| 7-61（L3045） | 画错 API | 名字错 | 改标签（已改） | selectList → Query.expressionArray @org/h2/command/query/Query.java:98（IndexConditions 是字段 indexConditions @org/h2/table/TableFilter.java:91 的方框写法，planItem 属局部变量） |
| 7-62（L3083） | 画错 API | 名字错 | 改标签（已改） | selectList → Query.expressionArray @org/h2/command/query/Query.java:98 |
| 7-65（L3323） | 待判 | 源未核 | 改标签（已定性） | resolveQueue 在 engine 与 server 下都没有同名成员 |
| 7-67（L3432） | 画错 API | 1.x 旧名 | 改标签（已改） | ValueInt → ValueInteger @org/h2/value/ValueInteger.java:20（leftExpr/rightExpr 属局部变量） |
| 7-71（L3632） | 画错 API | 错拼 | 改标签（已改） | ColverResolver → ColumnResolver @org/h2/table/ColumnResolver.java:17；GroupData → SelectGroups @org/h2/command/query/SelectGroups.java:45（分组数据在其中的 Grouped @:47） |
| 7-72（L3708） | 画错 API | 名字错 | 改标签（已改） | selectList → Query.expressionArray @org/h2/command/query/Query.java:98 |
| 7-74（L3782） | 画错 API | 缩写 | 改标签（已改） | ValueExp → ValueExpression @org/h2/expression/ValueExpression.java:20 |
| 7-78（L3955） | 示意/示例 | 伪码变量 | 无 | leftExpr/leftVal/rightExpr/rightVal 是求值步骤的局部变量 |

### ch8-query-optimizer.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 8-11（L526） | 示意/示例 | 伪码变量 | 无 | planItem 是遍历候选计划时的局部变量 |
| 8-36（L1819） | 示意/示例 | 伪码变量 | 无 | bestCost 是搜索中的局部变量 |
| 8-45（L2234） | 示意/示例 | 伪码变量 | 无 | planItem 同上 |
| 8-51（L2543） | 画错 API | 结构错 | 按源码重画（已改）| 签名对不上：真实签名是 getBestPlanItem(SessionLocal s, TableFilter[] filters, int filter, ...) @org/h2/table/TableFilter.java:212，第三个参数名是 filter 而非 filterIndex；嵌套计划用 item.setNestedJoinPlan(...) @org/h2/table/TableFilter.java:265 |
| 8-53（L2643） | 示意/示例 | 示例数据 | 无 | IndexConditions 是字段 indexConditions @org/h2/table/TableFilter.java:91 的方框写法（首字母大写） |
| 8-59（L2925） | 示意/示例 | 示例数据 | 无 | IndexConditions 同上，图内已声明索引名为示例 |
| 8-97（L4680） | 示意/示例 | 伪码变量 | 无 | conditionsCount 是代价公式里的变量 |
| 8-98（L4771） | 示意/示例 | 伪码变量 | 无 | planItem 是局部变量 |

### ch11-12-guide-summary.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| 11-1（L41） | 画错 API | 缩写 | 改标签（已改） | RootRef → RootReference @org/h2/mvstore/RootReference.java:16 |
| 11-3（L666） | 画错 API | 名字错 | 改标签（已改） | Chunk Header 的键是 chunk / block / len / pages / map / max / next / time / version（Chunk 的 ATTR_* 常量 @org/h2/mvstore/Chunk.java:46-55）；chunkId / blockCount 不是键名 |
| 11-4（L721） | 示意/示例 | 示例数据 | 无 | Session / AutoCommit / 系统表是概念名，不是成员名 |
| 11-6（L845） | 画错 API | 缩写 | 改标签（已改） | CacheLIRS → CacheLongKeyLIRS @org/h2/mvstore/cache/CacheLongKeyLIRS.java:46；TestMVMap / TestMVStore 是测试树里的真类（在书声明给测试的那棵树下，不在本审计扫的入口源码根内） |
| 11-7（L936） | 示意/示例 | 示例数据 | 无 | TestDB / TestMVCC / TestTools 等是测试树里的真类（`book.toml [sources].test_root` 指的是它；本审计只扫入口源码根）；E2E / MicroBenchmark 是通用词 |
| 11-11（L1207） | 待判 | 源未核 | 改标签（已定性） | versionChain 在 mvstore.tx 下没有同名成员，版本链的真实字段名未定位 |
| 12-11（L2078） | 示意/示例 | 记法外部 | 无 | DskipTests 是 Maven 开关，GitHub / IntelliJ 是外部工具，TestMVRTree 是测试树类名 |

### appendix-a-case-studies.md

| 图 | 类 | 因由 | 处置 | 判据 |
| --- | --- | --- | --- | --- |
| A-1（L34） | 画错 API | 缩写 | 改标签（已改） | TableFiltr → TableFilter @org/h2/table/TableFilter.java:47；PageCache 无此类，页缓存是 FileStore 的 cache 字段，类型 CacheLongKeyLIRS @org/h2/mvstore/FileStore.java:160（类型 @org/h2/mvstore/cache/CacheLongKeyLIRS.java:46）；同图的 CacheLongKeyLIRS.get 与 FileStore 都是真名 |
| A-2（L148） | 画错 API | 名字错 | 改标签（已改） | visibleCols → Query.visibleColumnCount @org/h2/command/query/Query.java:143；filterList → Select.topTableFilter @org/h2/command/query/Select.java:87（过滤条件在 TableFilter.filterCondition @org/h2/table/TableFilter.java:97）；ExpCol → ExpressionColumn @org/h2/expression/ExpressionColumn.java:44；ValInt → ValueInteger @org/h2/value/ValueInteger.java:20 |
| A-3（L217） | 画错 API | 缩写 | 改标签（已改） | IndexCond → IndexCondition @org/h2/index/IndexCondition.java:43（图内已声明索引名为示例，但标签名本身是缩写） |
| A-4（L284） | 忠实缺出处 | 源未核 | 补出处 | Root / Inner / Leaf、keys / children、binarySearch @org/h2/mvstore/Page.java:412、SearchRow 都在树里；名字层面无缺陷，缺的是出处区间 |
| A-5（L319） | 画错 API | 结构错 | 按源码重画（已重画） | 位布局画错：真实编码是 chunkId 在 bit 38 以上、offset 在 bit 6-37（32 位）、长度桶在 bit 1-5、类型在 bit 0（DataUtils.composePagePos @org/h2/mvstore/DataUtils.java:627-633、645-646）；图写的 32/24/6/1 既漏了长度桶位宽也不合编码 |
| A-6（L361） | 示意/示例 | 示例数据 | 宣告示意 | P9/P8/Q3 等页号是示例工作集，画的是 LIRS 队列状态迁移；缺「示意：」声明 |
| A-8（L575） | 画错 API | 名字错 | 改标签（已改） | existsBlockingTx / thisTxId 不是成员：判定用 isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196 与 isCommitted(int) @org/h2/mvstore/tx/TxDecisionMaker.java:208 |
| A-10（L704） | 画错 API | 名字错 | 改标签（已改） | thisTxId → isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196 |
| A-11（L819） | 画错 API | 缩写 | 改标签（已改） | BackgroundWriter → BackgroundWriterThread @org/h2/mvstore/FileStore.java:2336 |
| A-12（L1018） | 示意/示例 | 示例数据 | 宣告示意 | T1–T4 与 Chunk 1-4 是崩溃现场的构造数据，画的是状态对照；缺「示意：」声明 |
| A-13（L1042） | 忠实缺出处 | 源未核 | 补出处 | MVStore.open / SingleFileStore / readStoreHeader / setLastChunk 等名字都在树里；名字层面无缺陷，缺出处区间。另：图注写「对比崩溃前后内存与磁盘状态」，围栏画的却是重新打开的阶段，图注与围栏不是同一张图 |
| A-14（L1086） | 示意/示例 | 示例数据 | 宣告示意 | 图内已写「运行示例」，文件头键 H/block/blockSize/chunk/version/fletcher 与 @org/h2/mvstore/FileStore.java:63-72 一致，偏移与取值是示例；缺「示意：」声明 |
| A-16（L1186） | 忠实缺出处 | 源未核 | 补出处 | chunk/block/version/fletcher 头部键与 Chunk 的 ATTR_* 常量一致 @org/h2/mvstore/Chunk.java:46-55；缺出处区间。另：图注写「描绘 next 链扫描决策路径」，围栏里只有一行头部键，图注与围栏不是同一张图 |
| A-17（L1235） | 忠实缺出处 | 源未核 | 补出处 | layoutMap / openMap / setRootPos / getRootPos / readOrCreateRootPage 都在树里；名字层面无缺陷，缺出处区间 |
| A-19（L1336） | 画错 API | 结构错 | 改标签（已改） | FreeSpaceBitSet 的构造签名是 (int firstFreeBlock, int blockSize) @org/h2/mvstore/FreeSpaceBitSet.java:50，没有 reservedBlocks 这个具名参数 |

## `appendix-a` 的十八张

出处已在册的六张：A-7、A-8、A-9、A-10、A-18、A-19。其余十二张按本判据分：

| 图 | 类 | 判据 |
| --- | --- | --- |
| A-1 | 画错 API | TableFiltr → TableFilter @org/h2/table/TableFilter.java:47；PageCache 无此类，页缓存是 FileStore 的 cache 字段，类型 CacheLongKeyLIRS @org/h2/mvstore/FileStore.java:160（类型 @org/h2/mvstore/cache/CacheLongKeyLIRS.java:46）；同图的 CacheLongKeyLIRS.get 与 FileStore 都是真名 |
| A-2 | 画错 API | visibleCols → Query.visibleColumnCount @org/h2/command/query/Query.java:143；filterList → Select.topTableFilter @org/h2/command/query/Select.java:87（过滤条件在 TableFilter.filterCondition @org/h2/table/TableFilter.java:97）；ExpCol → ExpressionColumn @org/h2/expression/ExpressionColumn.java:44；ValInt → ValueInteger @org/h2/value/ValueInteger.java:20 |
| A-3 | 画错 API | IndexCond → IndexCondition @org/h2/index/IndexCondition.java:43（图内已声明索引名为示例，但标签名本身是缩写） |
| A-4 | 忠实缺出处 | Root / Inner / Leaf、keys / children、binarySearch @org/h2/mvstore/Page.java:412、SearchRow 都在树里；名字层面无缺陷，缺的是出处区间 |
| A-5 | 画错 API | 位布局画错：真实编码是 chunkId 在 bit 38 以上、offset 在 bit 6-37（32 位）、长度桶在 bit 1-5、类型在 bit 0（DataUtils.composePagePos @org/h2/mvstore/DataUtils.java:627-633、645-646）；图写的 32/24/6/1 既漏了长度桶位宽也不合编码 |
| A-6 | 示意/示例 | P9/P8/Q3 等页号是示例工作集，画的是 LIRS 队列状态迁移；缺「示意：」声明 |
| A-8 | 画错 API | existsBlockingTx / thisTxId 不是成员：判定用 isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196 与 isCommitted(int) @org/h2/mvstore/tx/TxDecisionMaker.java:208 |
| A-10 | 画错 API | thisTxId → isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196 |
| A-11 | 画错 API | BackgroundWriter → BackgroundWriterThread @org/h2/mvstore/FileStore.java:2336 |
| A-12 | 示意/示例 | T1–T4 与 Chunk 1-4 是崩溃现场的构造数据，画的是状态对照；缺「示意：」声明 |
| A-13 | 忠实缺出处 | MVStore.open / SingleFileStore / readStoreHeader / setLastChunk 等名字都在树里；名字层面无缺陷，缺出处区间。另：图注写「对比崩溃前后内存与磁盘状态」，围栏画的却是重新打开的阶段，图注与围栏不是同一张图 |
| A-14 | 示意/示例 | 图内已写「运行示例」，文件头键 H/block/blockSize/chunk/version/fletcher 与 @org/h2/mvstore/FileStore.java:63-72 一致，偏移与取值是示例；缺「示意：」声明 |
| A-16 | 忠实缺出处 | chunk/block/version/fletcher 头部键与 Chunk 的 ATTR_* 常量一致 @org/h2/mvstore/Chunk.java:46-55；缺出处区间。另：图注写「描绘 next 链扫描决策路径」，围栏里只有一行头部键，图注与围栏不是同一张图 |
| A-17 | 忠实缺出处 | layoutMap / openMap / setRootPos / getRootPos / readOrCreateRootPage 都在树里；名字层面无缺陷，缺出处区间 |
| A-19 | 画错 API | FreeSpaceBitSet 的构造签名是 (int firstFreeBlock, int blockSize) @org/h2/mvstore/FreeSpaceBitSet.java:50，没有 reservedBlocks 这个具名参数 |

这张附录里还有一类与本判据无关、但重画时会撞上的毛病：多张图的图注与围栏画的东西对不上,A-11（图注说 CAS 可见性翻转，围栏画 BackgroundWriter tick）、A-12（图注说事务状态迁移，围栏画崩溃前后状态）、A-13、A-16 都是相邻那张图的主题。分类只判名字，重画时图注要跟着核。

## 待判与它为什么待判

待判的 9 条都卡在同一处：名字看着像本树成员，但树里没有同名成员，而它对应的真实落点要读完那段实现才能确定，凭名字猜会写出第二处错。清单：

- `3-36`：SessionId / clientSocket：TcpServerThread 的字段是 session @org/h2/server/TcpServerThread.java:58 与构造入参 socket @org/h2/server/TcpServerThread.java:73；SessionId 是否指协议字段需读报文后再定
- `3-46`：compressLen / pageSettings 在 store 与 mvstore 下都没有同名成员，压缩判定的真实落点未定位
- `5-42`：curCT / prevCT 在 mvstore.tx 下没有同名字段，压缩时的版本切换落点未定位
- `6-48`：RandomAccessFile 出现在写路径的分层框里；2.x 的写入走 FileChannel（FileStore 的 writeFully 一族），该框到底画什么需读源码后定
- `6-91`：keywordMap 在 command 包下没有同名成员，词表查找的真实落点未定位
- `6-92`：keywordMap 同上
- `7-33`：MVMap 上没有 hashMap 字段，节点索引容器的真实字段名未定位
- `7-65`：resolveQueue 在 engine 与 server 下都没有同名成员
- `11-11`：versionChain 在 mvstore.tx 下没有同名成员，版本链的真实字段名未定位

## 机器可读副本

下面是上面各表的逐条记录：`entries` 一条对应一张图，`by_chapter` 对应逐章张数表，`appendix_a` 对应附录那张表。行号是手稿文件里的行号（图注所在行）。

```json
{
 "tool": "src/python/audit/figure_members.py",
 "source_root": "book.toml [sources].src_main（被分析项目的入口源码目录）",
 "figures_in_library": 507,
 "figures_naming_absent_gate": 45,
 "figures_naming_absent_wide": 125,
 "classes": {"示意/示例": "画的是概念、示例数据或跨类流程，不声称是本树的某个成员", "画错 API": "图声称画的是本树的成员，名字与源码不符（缩写、1.x 旧名、错拼或结构错）", "待判": "不读更多源码无法判", "忠实缺出处": "点名都在树里，名字层面无缺陷；缺的是出处区间，不属本判据"},
 "totals": {"示意/示例": 58, "画错 API": 62, "待判": 9, "忠实缺出处": 4},
 "by_chapter": {"ch1-2-architecture.md": {"示意/示例": 3, "画错 API": 11}, "ch3-packages.md": {"示意/示例": 8, "画错 API": 9, "待判": 2}, "ch4-5-modules-processes.md": {"示意/示例": 8, "画错 API": 7, "待判": 1}, "ch6-1-data-structures.md": {"示意/示例": 11, "画错 API": 1}, "ch6-2-storage-algorithms.md": {"示意/示例": 4, "画错 API": 5, "待判": 1}, "ch6-3-query-algorithms.md": {"示意/示例": 6, "画错 API": 4, "待判": 2}, "ch7-sql-execution.md": {"示意/示例": 5, "画错 API": 13, "待判": 2}, "ch8-query-optimizer.md": {"示意/示例": 7, "画错 API": 1}, "ch11-12-guide-summary.md": {"示意/示例": 3, "画错 API": 3, "待判": 1}, "appendix-a-case-studies.md": {"示意/示例": 3, "画错 API": 8, "忠实缺出处": 4}},
 "entries": [
  {"chapter": "ch1-2-architecture.md", "figure": "1-4", "caption_line": 159, "fence_line": 163, "declared_sketch": "八层架构与各层的包名、核心类（跨全部层的汇总图）", "declared_provenance": null, "gate_names": [], "extra_names": ["FileNio", "JdbcPreparedStmt"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "FileNio 无此类：store.fs 下是 FilePathNioMem @org/h2/store/fs/niomem/FilePathNioMem.java:20、FilePathNioMapped @org/h2/store/fs/niomapped/FilePathNioMapped.java:16；JdbcPreparedStmt → JdbcPreparedStatement @org/h2/jdbc/JdbcPreparedStatement.java:81"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-1", "caption_line": 601, "fence_line": 605, "declared_sketch": "一条连接的建立序列与关键引用（跨 Driver、Engine、Database、SessionLocal）", "declared_provenance": null, "gate_names": [], "extra_names": ["connInfo", "sessionLocal"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "connInfo / sessionLocal 是流程链上的局部变量（Database.createSession(connInfo)、new JdbcConnection(sessionLocal)），不是类名"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-4", "caption_line": 783, "fence_line": 787, "declared_sketch": null, "declared_provenance": "org/h2/server/Service.java:16-94", "gate_names": [], "extra_names": ["DataRow", "RowDescription", "pgAdmin"], "class": "画错 API", "reason": "1.x 旧名", "fix": "按源码重画（已重画）", "evidence": "RowDescription → ResultColumn @org/h2/result/ResultColumn.java:17；DataRow → Row @org/h2/result/Row.java:15"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-5", "caption_line": 886, "fence_line": 890, "declared_sketch": "Engine 层对象的创建与销毁顺序（跨 Driver、Engine、Database、SessionLocal）", "declared_provenance": null, "gate_names": [], "extra_names": ["connInfo"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "connInfo 是 Engine.openSession 的入参变量名"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-6", "caption_line": 947, "fence_line": 951, "declared_sketch": "Engine、Database、SessionLocal、DbObject 的成员与继承（跨四个文件）", "declared_provenance": null, "gate_names": [], "extra_names": ["mainLock", "roleMap", "schemaMap", "sessionMap", "temporaryTables", "userMap"], "class": "画错 API", "reason": "名字错", "fix": "按源码重画（已重画）", "evidence": "schemaMap/userMap/roleMap/sessionMap/mainLock/temporaryTables 都不是 Database 的字段：真实字段是 usersAndRoles/settings/schemas/rights/comments @org/h2/engine/Database.java:138-142；会话临时表与锁在 SessionLocal（locks @org/h2/engine/SessionLocal.java:151）"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-8", "caption_line": 1086, "fence_line": 1090, "declared_sketch": "CommandInterface 的实现类与 Prepared 的继承层次（跨多个命令类）", "declared_provenance": null, "gate_names": [], "extra_names": ["CommentOn"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "CommentOn → Comment @org/h2/engine/Comment.java:15"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-10", "caption_line": 1246, "fence_line": 1250, "declared_sketch": "Expression 之下的运算、函数、分析函数三条分支（跨数十个文件）", "declared_provenance": null, "gate_names": [], "extra_names": ["FirstLastValueFunction", "LeadLagFunction"], "class": "画错 API", "reason": "1.x 旧名", "fix": "按源码重画（已重画）", "evidence": "FirstLastValueFunction / LeadLagFunction 无此类：窗口函数统一由 WindowFunction @org/h2/expression/analysis/WindowFunction.java:29 与 WindowFunctionType @org/h2/expression/analysis/WindowFunctionType.java:11 表达"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-11", "caption_line": 1332, "fence_line": 1336, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["secondaryIndexes"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "secondaryIndexes 不是 Table 的字段：索引统一存在 MVTable.indexes @org/h2/mvstore/db/MVTable.java:126，二级索引是其中的 MVSecondaryIndex @org/h2/mvstore/db/MVSecondaryIndex.java:42"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-13", "caption_line": 1507, "fence_line": 1511, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["backgroundWriter"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "backgroundWriter → backgroundWriterThread @org/h2/mvstore/FileStore.java:221，线程类型 BackgroundWriterThread @org/h2/mvstore/FileStore.java:2336"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-14", "caption_line": 1571, "fence_line": 1575, "declared_sketch": "Page 的页头、键数组、子指针三段布局与 COW 写入路径（LEAF/NODE 为页类型取值）", "declared_provenance": null, "gate_names": ["NODE"], "extra_names": ["childPageRefs", "nextLeaf"], "class": "画错 API", "reason": "结构错", "fix": "按源码重画（已重画）", "evidence": "Page 没有 nextLeaf / childPageRefs 字段：真实字段是 keys @org/h2/mvstore/Page.java:85 与 NonLeaf 的 children @org/h2/mvstore/Page.java:191；叶子到叶子的链在 2.x 不存在"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-15", "caption_line": 1691, "fence_line": 1695, "declared_sketch": "FilePath 策略族的注册、查找与装饰链（跨 FilePath 与各 FilePath* 实现类）", "declared_provenance": null, "gate_names": [], "extra_names": ["nioMem"], "class": "画错 API", "reason": "结构错", "fix": "按源码重画（已重画）", "evidence": "FilePath.register(FilePath) @org/h2/store/fs/FilePath.java:98 收的是 FilePath 实例，不是 (名字, Class) 对；niomem 的 scheme 是 \"nioMemFS\" @org/h2/store/fs/niomem/FilePathNioMem.java:206"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-16", "caption_line": 1752, "fence_line": 1756, "declared_sketch": "FilePath 与 FileBase 两棵继承树（跨 store.fs 下十余个文件）", "declared_provenance": null, "gate_names": [], "extra_names": ["FileBaseDisk", "FileBaseEncrypt", "FileBaseMem", "RandomAccessFile"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "FileBase 的子树只有 FileBaseDefault @org/h2/store/fs/FileBaseDefault.java:16；FileBaseDisk/FileBaseMem/FileBaseEncrypt 不存在（FileBase @org/h2/store/fs/FileBase.java:19）。另：FilePathDisk 基于 FileChannel @org/h2/store/fs/disk/FilePathDisk.java:53，不是 RandomAccessFile"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-17", "caption_line": 1849, "fence_line": 1853, "declared_sketch": "主要子包之间的编译期与运行期依赖（包级汇总图）", "declared_provenance": null, "gate_names": [], "extra_names": ["DbObj", "JdbcConn", "JdbcDS", "LobStuff", "ValueE"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "DbObj → DbObject @org/h2/engine/DbObject.java:20；JdbcConn → JdbcConnection @org/h2/jdbc/JdbcConnection.java:72；JdbcDS → JdbcDataSource @org/h2/jdbcx/JdbcDataSource.java:61；ValueE → ValueExpression @org/h2/expression/ValueExpression.java:20；LobStuff → LobStorageInterface @org/h2/store/LobStorageInterface.java:19（实现 LobStorageMap @org/h2/mvstore/db/LobStorageMap.java:56）"},
  {"chapter": "ch1-2-architecture.md", "figure": "2-21", "caption_line": 2232, "fence_line": 2236, "declared_sketch": "PageStore 与 MVStore 在页单位、锁与恢复上的对照（PageStore 已不在本树）", "declared_provenance": null, "gate_names": [], "extra_names": ["DataPage", "PageIndex", "PageStoreTable"], "class": "示意/示例", "reason": "图内已声明", "fix": "无", "evidence": "图首已写「PageStore 已不在本树」：PageStoreTable / PageIndex / DataPage 是 v1.x 旧引擎的名字，与之对照的是 MVTable @org/h2/mvstore/db/MVTable.java:53"},
  {"chapter": "ch3-packages.md", "figure": "3-3", "caption_line": 112, "fence_line": 116, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["BinaryOp", "FileDisk", "FileNio", "IndexCndt", "JdbcPreparedStmt", "TableFilt", "ValueExpr"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "TableFilt → TableFilter @org/h2/table/TableFilter.java:47；IndexCndt → IndexCondition @org/h2/index/IndexCondition.java:43；ValueExpr → ValueExpression @org/h2/expression/ValueExpression.java:20；BinaryOp → BinaryOperation @org/h2/expression/BinaryOperation.java:23；FileDisk → FilePathDisk @org/h2/store/fs/disk/FilePathDisk.java:53；FileNio → FilePathNioMem @org/h2/store/fs/niomem/FilePathNioMem.java:20；JdbcPreparedStmt → JdbcPreparedStatement @org/h2/jdbc/JdbcPreparedStatement.java:81"},
  {"chapter": "ch3-packages.md", "figure": "3-8", "caption_line": 378, "fence_line": 382, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["lockTable"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "lockTable 不是字段：会话持有的表锁是 locks @org/h2/engine/SessionLocal.java:151"},
  {"chapter": "ch3-packages.md", "figure": "3-10", "caption_line": 526, "fence_line": 528, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["AlterIndex"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "AlterIndex 无此类：DDL 里只有 AlterIndexRename @org/h2/command/ddl/AlterIndexRename.java:21"},
  {"chapter": "ch3-packages.md", "figure": "3-12", "caption_line": 573, "fence_line": 579, "declared_sketch": "命令缓存的命中与重编译分支（运行时行为）", "declared_provenance": null, "gate_names": [], "extra_names": ["commandMap", "schemaVersion"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "commandMap → queryCache（`SmallLRUCache<String, Command>`）@org/h2/engine/SessionLocal.java:190；schemaVersion 未找到对应字段，改名时一并按源码核"},
  {"chapter": "ch3-packages.md", "figure": "3-16", "caption_line": 756, "fence_line": 760, "declared_sketch": "一条两表 join 的 TableFilter 执行时序（跨 Optimizer、index、LocalResult）", "declared_provenance": null, "gate_names": [], "extra_names": ["innerCursor"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "innerCursor 是扫描循环的局部游标名"},
  {"chapter": "ch3-packages.md", "figure": "3-18", "caption_line": 838, "fence_line": 842, "declared_sketch": "索引选择的分支判断（示例查询与样例索引名）", "declared_provenance": null, "gate_names": ["IDX_STATUS"], "extra_names": ["logN"], "class": "示意/示例", "reason": "记法外部", "fix": "宣告示意", "evidence": "logN 是复杂度记法 O(log N)，不是标识符"},
  {"chapter": "ch3-packages.md", "figure": "3-22", "caption_line": 1033, "fence_line": 1037, "declared_sketch": ".mv.db 文件的 chunk 与 page 字节布局（文件格式示意）", "declared_provenance": null, "gate_names": ["Space"], "extra_names": ["chunkSize", "createdAt"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "File Header 的键是 blockSize / created @org/h2/mvstore/FileStore.java:64,66，没有 chunkSize / createdAt"},
  {"chapter": "ch3-packages.md", "figure": "3-26", "caption_line": 1227, "fence_line": 1229, "declared_sketch": "TransactionMap 的可见性判断（分支判断）", "declared_provenance": null, "gate_names": [], "extra_names": ["commitTimestamp", "currentTxnId", "ownerTxnId", "snapshotTimestamp"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "ownerTxnId / commitTimestamp / snapshotTimestamp / currentTxnId 是可见性判断算法里的变量名；mvstore.tx 下没有同名字段（提交判定见 TxDecisionMaker @org/h2/mvstore/tx/TxDecisionMaker.java:193-215）"},
  {"chapter": "ch3-packages.md", "figure": "3-28", "caption_line": 1282, "fence_line": 1286, "declared_sketch": "两个事务并发写同一行的冲突检测时序（样例时间线）", "declared_provenance": null, "gate_names": [], "extra_names": ["commitTimestamp", "ownerTxnId"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "同上：version_R_v2.ownerTxnId / commitTimestamp 为算法变量"},
  {"chapter": "ch3-packages.md", "figure": "3-31", "caption_line": 1431, "fence_line": 1435, "declared_sketch": "R-Tree 的节点形状与 MBR 范围（结构示意）", "declared_provenance": null, "gate_names": [], "extra_names": ["logN"], "class": "示意/示例", "reason": "记法外部", "fix": "宣告示意", "evidence": "O(log N) 复杂度记法"},
  {"chapter": "ch3-packages.md", "figure": "3-34", "caption_line": 1575, "fence_line": 1579, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["FileNio"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "FileNio → FilePathNioMem @org/h2/store/fs/niomem/FilePathNioMem.java:20 / FilePathNioMapped @org/h2/store/fs/niomapped/FilePathNioMapped.java:16"},
  {"chapter": "ch3-packages.md", "figure": "3-36", "caption_line": 1642, "fence_line": 1646, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["SessionId", "clientSocket"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "SessionId / clientSocket：TcpServerThread 的字段是 session @org/h2/server/TcpServerThread.java:58 与构造入参 socket @org/h2/server/TcpServerThread.java:73；SessionId 是否指协议字段需读报文后再定"},
  {"chapter": "ch3-packages.md", "figure": "3-38", "caption_line": 1724, "fence_line": 1728, "declared_sketch": "Value 的子类族（跨 org.h2.value 全部文件，含 v2.x 已移除的 ValueMap）", "declared_provenance": null, "gate_names": ["ValueMap"], "extra_names": [], "class": "示意/示例", "reason": "图内已声明", "fix": "无", "evidence": "图内已写「含 v2.x 已移除的 ValueMap」：org/h2/value 下无 ValueMap，同族现为 ValueJson @org/h2/value/ValueJson.java:31"},
  {"chapter": "ch3-packages.md", "figure": "3-39", "caption_line": 1778, "fence_line": 1780, "declared_sketch": "源类型到目标类型的转换矩阵（对照表）", "declared_provenance": null, "gate_names": [], "extra_names": ["parseTS", "stringCache"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "parseTS → parseDateTimeType @org/h2/command/Parser.java:6253；stringCache 是局部变量"},
  {"chapter": "ch3-packages.md", "figure": "3-40", "caption_line": 1824, "fence_line": 1828, "declared_sketch": "LocalResult 的构造与迭代（跨 TableFilter、SortOrder、JdbcResultSet）", "declared_provenance": null, "gate_names": [], "extra_names": ["TimSort"], "class": "示意/示例", "reason": "记法外部", "fix": "宣告示意", "evidence": "TimSort 是 JDK 排序算法的名字，不是本树的类"},
  {"chapter": "ch3-packages.md", "figure": "3-43", "caption_line": 1965, "fence_line": 1969, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["DeleteDb"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "DeleteDb → DeleteDbFiles @org/h2/tools/DeleteDbFiles.java:21"},
  {"chapter": "ch3-packages.md", "figure": "3-46", "caption_line": 2120, "fence_line": 2124, "declared_sketch": "压缩在写入路径上的选择（跨 Page、CompressLZF、store）", "declared_provenance": null, "gate_names": [], "extra_names": ["compressLen", "pageSettings"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "compressLen / pageSettings 在 store 与 mvstore 下都没有同名成员，压缩判定的真实落点未定位"},
  {"chapter": "ch3-packages.md", "figure": "3-48", "caption_line": 2208, "fence_line": 2212, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["allowXXX", "supportXXX", "treatXXX"], "class": "示意/示例", "reason": "示例数据", "fix": "宣告示意", "evidence": "allowXXX / supportXXX / treatXXX 是命名约定的占位写法"},
  {"chapter": "ch3-packages.md", "figure": "3-52", "caption_line": 2398, "fence_line": 2402, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["FileDisk"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "FileDisk → FilePathDisk @org/h2/store/fs/disk/FilePathDisk.java:53"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-6", "caption_line": 241, "fence_line": 243, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["closeSessions", "commitInProgress", "initSystemTables"], "class": "画错 API", "reason": "名字错", "fix": "按源码重画（已重画）", "evidence": "初始化与关闭链里只有 closeStore(boolean,int) @org/h2/mvstore/MVStore.java:798 是真实成员；closeSessions / commitInProgress / initSystemTables 在树里没有对应方法"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-10", "caption_line": 349, "fence_line": 353, "declared_sketch": "SessionLocal 的字段分成事务、锁、缓存几块", "declared_provenance": null, "gate_names": [], "extra_names": ["AtomicRef"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "AtomicRef → AtomicReference（MVMap.root 的声明类型 @org/h2/mvstore/MVMap.java:45）"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-15", "caption_line": 565, "fence_line": 567, "declared_sketch": "commit 与 rollback 两条路径的步骤对照", "declared_provenance": null, "gate_names": [], "extra_names": ["beforeCommitOr"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "beforeCommitOr… → beforeCommitOrRollback() @org/h2/engine/SessionLocal.java:813"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-19", "caption_line": 713, "fence_line": 715, "declared_sketch": "MVStore 的 maps、MVMap 根与 Chunk 的对应关系", "declared_provenance": null, "gate_names": [], "extra_names": ["RootRef"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "RootRef → RootReference @org/h2/mvstore/RootReference.java:16"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-27", "caption_line": 981, "fence_line": 985, "declared_sketch": null, "declared_provenance": "org/h2/mvstore/MVMap.java:1884-1938", "gate_names": [], "extra_names": ["newRef", "newRoot", "oldRef", "oldRoot"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "oldRef/newRef/oldRoot/newRoot 是 CAS 步骤里的局部变量名"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-29", "caption_line": 1062, "fence_line": 1064, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["RootRef", "newRef", "oldRef"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "`root: AtomicReference<RootRef>` → `MVMap.root: AtomicReference<RootReference<K,V>>` @org/h2/mvstore/MVMap.java:45"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-36", "caption_line": 1378, "fence_line": 1380, "declared_sketch": "三个并发事务在各阶段的两个 BitSet 取值", "declared_provenance": null, "gate_names": [], "extra_names": ["cmtTx", "openTx"], "class": "示意/示例", "reason": "缩写", "fix": "宣告示意", "evidence": "openTx / cmtTx 是阶段缩写（openTransaction / commit 两类阶段），不是成员名"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-42", "caption_line": 1652, "fence_line": 1654, "declared_sketch": "commit 与 rollback 遍历 undo log 的方向差异", "declared_provenance": null, "gate_names": [], "extra_names": ["commitDecision", "rollbackDecision"], "class": "示意/示例", "reason": "示例数据", "fix": "宣告示意", "evidence": "commitDecision / rollbackDecision 是决策结果的两栏；真实类型是 CommitDecisionMaker @org/h2/mvstore/tx/CommitDecisionMaker.java:25 与 RollbackDecisionMaker @org/h2/mvstore/tx/RollbackDecisionMaker.java:18，两者同在 TxDecisionMaker 之下"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-43", "caption_line": 1670, "fence_line": 1674, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["AtomicRef"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "AtomicRef → AtomicReference @org/h2/mvstore/MVMap.java:45"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-51", "caption_line": 1944, "fence_line": 1949, "declared_sketch": null, "declared_provenance": "org/h2/mvstore/db/MVTable.java:114-126", "gate_names": [], "extra_names": ["secondaryIndex"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "secondaryIndex 是循环里的索引数组名"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "4-54", "caption_line": 2173, "fence_line": 2178, "declared_sketch": "一条 SELECT 从 JDBC 到结果集的完整调用路径", "declared_provenance": null, "gate_names": [], "extra_names": ["indexCursor"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "indexCursor 是取数路径上的局部游标名"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "5-4", "caption_line": 2411, "fence_line": 2413, "declared_sketch": "惰性结果集逐行取数时表扫描与条件求值的循环", "declared_provenance": null, "gate_names": [], "extra_names": ["indexCursor", "rowsRemaining"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "indexCursor / rowsRemaining 是循环局部变量"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "5-30", "caption_line": 3594, "fence_line": 3598, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["FreeSpaceBit"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "FreeSpaceBit → FreeSpaceBitSet @org/h2/mvstore/FreeSpaceBitSet.java:15"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "5-42", "caption_line": 4130, "fence_line": 4132, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["curCT", "prevCT"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "curCT / prevCT 在 mvstore.tx 下没有同名字段，压缩时的版本切换落点未定位"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "5-45", "caption_line": 4233, "fence_line": 4236, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["mapRef"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "mapRef 是示例里的局部变量名"},
  {"chapter": "ch4-5-modules-processes.md", "figure": "5-46", "caption_line": 4282, "fence_line": 4286, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["mapRef"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "mapRef 同上"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-2", "caption_line": 356, "fence_line": 360, "declared_sketch": "满页分裂的前、中、后三态，中位键上推到父节点", "declared_provenance": null, "gate_names": ["Leaf2"], "extra_names": ["medianKey"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "medianKey 是局部变量；copy() @org/h2/mvstore/Page.java:382 与 split(int) @org/h2/mvstore/Page.java:426 都是真方法"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-3", "caption_line": 438, "fence_line": 442, "declared_sketch": "二分查找每层丢掉一半分支，键为示例数据", "declared_provenance": null, "gate_names": [], "extra_names": ["insertionPoint", "treeHeight"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "insertionPoint / treeHeight 是二分查找与高度估算的局部变量"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-4", "caption_line": 528, "fence_line": 532, "declared_sketch": "COW 写路径沿查找路径复制到根，再由 CAS 换掉根引用", "declared_provenance": null, "gate_names": ["LeafB"], "extra_names": ["NodeA", "newRef", "oldRef"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "LeafB / NodeA 是示例页面标签，path/copy 的走法对得上 Page.copy()"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-5", "caption_line": 1098, "fence_line": 1102, "declared_sketch": "一次更新后新旧页面共存，未改动的子页由两者共享", "declared_provenance": null, "gate_names": ["LeafJ", "LeafK", "LeafL", "NodeA", "v_new", "v_old"], "extra_names": [], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "LeafJ/LeafK/LeafL/NodeA 是示例页面标签"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-6", "caption_line": 1183, "fence_line": 1187, "declared_sketch": "CAS 成功与失败重试两条时间线，变量名仅供说明", "declared_provenance": null, "gate_names": ["newRef", "otherRef"], "extra_names": ["oldRef"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "newRef/oldRef/otherRef 是 CAS 时间线上的变量名"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-7", "caption_line": 1261, "fence_line": 1265, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["newRef", "oldRef"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "newRef/oldRef 是 CAS 变量名，缺一行「示意：」声明"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-10", "caption_line": 1519, "fence_line": 1523, "declared_sketch": "一次 COW 写入的对象分配、发布与回收生命周期", "declared_provenance": null, "gate_names": [], "extra_names": ["LeafJ", "LeafL", "RootRef", "newRef", "oldRef"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "RootRef → RootReference @org/h2/mvstore/RootReference.java:16（LeafJ/LeafL/newRef/oldRef 属示例标签与变量）"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-12", "caption_line": 1647, "fence_line": 1651, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["newRef", "oldRef"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "newRef/oldRef 是 CAS 变量名，缺「示意：」声明"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-13", "caption_line": 1693, "fence_line": 1697, "declared_sketch": "MVMap、Page、RootReference、MVStore 的协作时序", "declared_provenance": null, "gate_names": [], "extra_names": ["newRef", "oldRef"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "newRef/oldRef 是 CAS 变量名"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-14", "caption_line": 1969, "fence_line": 1973, "declared_sketch": "同一键连续改写时 COW 与原地写入的磁盘行为差异", "declared_provenance": null, "gate_names": [], "extra_names": ["LeafK", "NodeA", "newRef", "newerRef", "oldRef"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "LeafK/NodeA 是示例页面标签，newRef/newerRef/oldRef 是 CAS 变量"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-18", "caption_line": 2335, "fence_line": 2339, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["myTransactionId"], "class": "示意/示例", "reason": "伪码变量", "fix": "宣告示意", "evidence": "myTransactionId 是局部变量；真实字段是 VersionedValueUncommitted.transactionId（写事务号）"},
  {"chapter": "ch6-1-data-structures.md", "figure": "6-23", "caption_line": 2935, "fence_line": 2939, "declared_sketch": "MVCC 在六个维度上的评分，评分为作者的评估", "declared_provenance": null, "gate_names": [], "extra_names": ["logN"], "class": "示意/示例", "reason": "记法外部", "fix": "无", "evidence": "O(log N) 复杂度记法"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-28", "caption_line": 459, "fence_line": 463, "declared_sketch": "外部碎片与内部碎片的成因，以及两者各自由 Phase 2 与 Phase 1 消除", "declared_provenance": null, "gate_names": [], "extra_names": ["compactMove"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "compactMove 无此方法：压缩入口是 MVStore.compact(int,int) @org/h2/mvstore/MVStore.java:1136"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-33", "caption_line": 1283, "fence_line": 1287, "declared_sketch": "缓存满时的驱逐决策路径（分支为简化，实际淘汰见 evictBlock）", "declared_provenance": null, "gate_names": [], "extra_names": ["lirRatio", "maxLIR"], "class": "画错 API", "reason": "名字错", "fix": "按源码重画（已重画）", "evidence": "lirRatio / maxLIR 不是配置项：CacheLongKeyLIRS 的可调项是 stackMoveDistance @org/h2/mvstore/cache/CacheLongKeyLIRS.java:58 与 nonResidentQueueSize @org/h2/mvstore/cache/CacheLongKeyLIRS.java:59"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-36", "caption_line": 1647, "fence_line": 1651, "declared_sketch": "按负载特征选择缓存算法的判据链与参数调优方向", "declared_provenance": null, "gate_names": [], "extra_names": ["lirRatio", "nonResidentQueue"], "class": "画错 API", "reason": "名字错", "fix": "按源码重画（已重画）", "evidence": "lirRatio → stackMoveDistance @org/h2/mvstore/cache/CacheLongKeyLIRS.java:58；nonResidentQueue → nonResidentQueueSize @org/h2/mvstore/cache/CacheLongKeyLIRS.java:59"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-38", "caption_line": 1832, "fence_line": 1836, "declared_sketch": "FreeSpaceBitSet 在 MVStore→FileStore→磁盘写入路径上的位置", "declared_provenance": null, "gate_names": [], "extra_names": ["isFrag"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "isFrag… → isFragmented() @org/h2/mvstore/FreeSpaceBitSet.java:136"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-44", "caption_line": 2213, "fence_line": 2217, "declared_sketch": "failureFlags 驱动的碎片检测状态机与 isFragmented() 触发的压缩", "declared_provenance": null, "gate_names": [], "extra_names": ["compactMove"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "compactMove → MVStore.compact(int,int) @org/h2/mvstore/MVStore.java:1136"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-47", "caption_line": 2446, "fence_line": 2450, "declared_sketch": "四种 Chunk 分布的移动优先级与收益（occupied/freeBefore 为示例取值）", "declared_provenance": null, "gate_names": [], "extra_names": ["freeAfter", "freeBefore"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "freeBefore/freeAfter 是图内声明过的示例取值"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-48", "caption_line": 2545, "fence_line": 2549, "declared_sketch": "FreeSpaceBitSet 在 MVStore 架构中的位置与它的五个方法", "declared_provenance": null, "gate_names": [], "extra_names": ["RandomAccessFile"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "RandomAccessFile 出现在写路径的分层框里；2.x 的写入走 FileChannel（FileStore 的 writeFully 一族），该框到底画什么需读源码后定"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-55", "caption_line": 3380, "fence_line": 3384, "declared_sketch": "根节点分裂引起的树高增长与 keysPerPage 决定的容量上限", "declared_provenance": null, "gate_names": ["log_128", "log_48", "log_64"], "extra_names": ["maxKeys"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "maxKeys 是容量公式里的变量"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-57", "caption_line": 3483, "fence_line": 3488, "declared_sketch": "根节点分裂自底向上传播的步骤与容量增长（步骤取自 MVMap）", "declared_provenance": null, "gate_names": [], "extra_names": ["NewRoot", "newRoot"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "NewRoot / newRoot 是分裂步骤里的变量"},
  {"chapter": "ch6-2-storage-algorithms.md", "figure": "6-60", "caption_line": 3742, "fence_line": 3747, "declared_sketch": "H2 保守合并与提前合并两种策略的维度对照", "declared_provenance": null, "gate_names": [], "extra_names": ["tCount"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "tCount 是评估维度里的参数化取值"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-68", "caption_line": 213, "fence_line": 217, "declared_sketch": null, "declared_provenance": "org/h2/command/query/Optimizer.java:23-219", "gate_names": [], "extra_names": ["BruteForceAll", "getMaxBruteForce"], "class": "示意/示例", "reason": "图内已声明", "fix": "无", "evidence": "图内已写「按盒宽缩写」并给出对照：BruteForceAll = calculateBruteForceAll、getMaxBruteForce = getMaxBruteForceFilters @org/h2/command/query/Optimizer.java:68"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-78", "caption_line": 1124, "fence_line": 1126, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["BruteForce"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "BruteForce 未声明缩写，真实入口是 getMaxBruteForceFilters @org/h2/command/query/Optimizer.java:68"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-81", "caption_line": 1494, "fence_line": 1498, "declared_sketch": "2D 空间里 R-Tree 的分区与一次范围查询的命中（ObjA–ObjH 为示例对象，坐标为示例数据）", "declared_provenance": null, "gate_names": ["NodeB", "ObjA", "ObjB", "ObjC", "ObjD", "ObjE", "ObjF", "ObjG", "ObjH"], "extra_names": ["NodeA"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "ObjA–ObjH / NodeB 是图内声明的示例对象与示例节点"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-82", "caption_line": 1564, "fence_line": 1568, "declared_sketch": "R-Tree 线性/二次分裂的步骤（ObjA–ObjF 为示例对象，getAreaIncrease 为真方法）", "declared_provenance": null, "gate_names": ["ObjA", "ObjB", "ObjC", "ObjD", "ObjE", "ObjF", "argmax", "argmin"], "extra_names": ["ObjH", "groupA", "groupB", "highestMax", "increaseA", "increaseB", "lowestMin", "maxEntries", "maxWaste", "seedA", "seedB"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "ObjA–ObjF、groupA/groupB、increaseA/increaseB、lowestMin/highestMax、seedA/seedB 是示例对象与算法变量；图内已声明 getAreaIncrease 是真方法（increaseBounds @org/h2/mvstore/rtree/SpatialDataType.java:156）"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-83", "caption_line": 1650, "fence_line": 1654, "declared_sketch": "R-Tree 两种分裂的分组结果（ObjA–ObjF 为示例对象）", "declared_provenance": null, "gate_names": ["ObjA", "ObjB", "ObjC", "ObjD", "ObjE", "ObjF"], "extra_names": [], "class": "示意/示例", "reason": "示例数据", "fix": "宣告示意", "evidence": "ObjA–ObjF 是示例对象，画的是与 6-82 同一组数据的分裂结果；「示意：」行已补，声明不再缺项"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-85", "caption_line": 1767, "fence_line": 1771, "declared_sketch": "范围查询在示例 R-Tree 上的遍历与剪枝（Obj1–Obj6 与各层 MBR 为示例数据）", "declared_provenance": null, "gate_names": ["Obj1", "Obj2", "Obj3", "Obj4", "Obj5", "Obj6"], "extra_names": ["LeafA1", "LeafA2", "LeafA3", "LeafB1", "LeafB2", "LeafB3", "NodeA", "NodeB"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "LeafA1–LeafB3 / NodeA / NodeB 是示例节点标签"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-87", "caption_line": 1966, "fence_line": 1970, "declared_sketch": "R-Tree 遍历与剪枝（示例树）", "declared_provenance": null, "gate_names": ["LeafA1", "LeafA2", "LeafB1", "LeafB2", "NodeA", "Obj1", "Obj2", "Obj3", "Obj4", "Obj5", "Obj6", "Obj7", "Obj8"], "extra_names": ["NodeB", "NodeP1", "NodeP2", "NodeR1", "NodeR2", "P1L1", "P1L2", "P2L1", "P2L2"], "class": "示意/示例", "reason": "示例数据", "fix": "宣告示意", "evidence": "LeafA1–LeafB2、NodeA/NodeB、NodeP*/NodeR*、P1L1–P2L2 是示例树的节点标签；「示意：」行已补，声明不再缺项"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-91", "caption_line": 2476, "fence_line": 2480, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["keywordMap"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "keywordMap 在 command 包下没有同名成员，词表查找的真实落点未定位"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-92", "caption_line": 2576, "fence_line": 2578, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["keywordMap"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "keywordMap 同上"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-95", "caption_line": 2858, "fence_line": 2862, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["BitwiseAnd", "BitwiseOr", "ColumnExpression", "CompareAnd", "CompareOr", "ConcatenationExpression", "DivisionExpression", "FunctionExpression", "InPredicate", "IsNullPredicate", "LikePredicate", "MinusExpression", "ModulusExpression", "MultiplicationExpression", "PlusExpression", "ScalarSubquery"], "class": "画错 API", "reason": "1.x 旧名", "fix": "按源码重画（已重画）", "evidence": "十六个类名都不在本树：Plus/Minus/Multiplication/Division/ModulusExpression、BitwiseAnd/BitwiseOr、CompareAnd/CompareOr、ConcatenationExpression、InPredicate/LikePredicate/IsNullPredicate、ColumnExpression/FunctionExpression、ScalarSubquery。真实落点是 BinaryOperation(OpType) @org/h2/expression/BinaryOperation.java:23（Parser 里 PLUS/MINUS 的构造 @org/h2/command/Parser.java:3438）、ConcatenationOperation @org/h2/expression/ConcatenationOperation.java:26、ConditionAndOr @org/h2/expression/condition/ConditionAndOr.java:23、ConditionIn @org/h2/expression/condition/ConditionIn.java:25、CompareLike @org/h2/expression/condition/CompareLike.java:35、NullPredicate @org/h2/expression/condition/NullPredicate.java:25、ExpressionColumn @org/h2/expression/ExpressionColumn.java:44、Subquery @org/h2/expression/Subquery.java:29、函数族 org/h2/expression/function/（如 Function1 @org/h2/expression/function/Function1.java:14）；同一张图的 AST 段已写 BinaryOperation(PLUS) 与 NullPredicate，前后自相矛盾"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-99", "caption_line": 3195, "fence_line": 3200, "declared_sketch": "Parser 类的整体结构与分组（跨整个类的成员与返回值层次，给不出只含所画声明的区间）", "declared_provenance": null, "gate_names": [], "extra_names": ["firstToken", "parseCreateIndex", "parseFactor", "parseSelectExpression"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "firstToken → currentToken @org/h2/command/ParserBase.java:166；parseFactor → readFactor() @org/h2/command/Parser.java:3447；parseSelectExpression → parseSelectExpressions(Select) @org/h2/command/Parser.java:2847；parseCreateIndex 无此方法（同类为 parseCreateTable）"},
  {"chapter": "ch6-3-query-algorithms.md", "figure": "6-100", "caption_line": 3312, "fence_line": 3317, "declared_sketch": "SELECT 从 JDBC 到 Parser 到执行（跨 JdbcConnection、SessionLocal、Parser）", "declared_provenance": null, "gate_names": [], "extra_names": ["firstToken"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "firstToken → currentToken @org/h2/command/ParserBase.java:166"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-5", "caption_line": 308, "fence_line": 313, "declared_sketch": "入口调用链上各层的职责划分（跨应用层、Session、Command、Engine、Store）", "declared_provenance": null, "gate_names": [], "extra_names": ["genKeysRequest"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "genKeysRequest 是 generatedKeysRequest 的流程缩写，属局部参数"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-6", "caption_line": 387, "fence_line": 391, "declared_sketch": "四层之间传递的数据与格式", "declared_provenance": null, "gate_names": [], "extra_names": ["checkParams"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "checkParams → Prepared.checkParameters() @org/h2/command/Prepared.java:195"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-26", "caption_line": 1389, "fence_line": 1395, "declared_sketch": "一条示例 SQL 落到 Select 对象各字段上的样子", "declared_provenance": null, "gate_names": [], "extra_names": ["selectList", "whereCondition"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "selectList → Query.expressionArray @org/h2/command/query/Query.java:98；whereCondition → Select.condition @org/h2/command/query/Select.java:100"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-27", "caption_line": 1438, "fence_line": 1442, "declared_sketch": "一条示例 SQL 到执行计划的对象变换步骤", "declared_provenance": null, "gate_names": [], "extra_names": ["OrderItem", "selectList", "whereCondition"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "selectList → Query.expressionArray @org/h2/command/query/Query.java:98；whereCondition → Select.condition @org/h2/command/query/Select.java:100；OrderItem → QueryOrderBy @org/h2/command/query/QueryOrderBy.java:14 / SortOrder @org/h2/result/SortOrder.java:28"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-31", "caption_line": 1670, "fence_line": 1676, "declared_sketch": "DDL 改动 meta 版本后两个 Session 的缓存失效与旧计划风险", "declared_provenance": null, "gate_names": [], "extra_names": ["localCachedID", "newID"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "localCachedID / newID 是元数据号缓存里的局部变量"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-33", "caption_line": 1749, "fence_line": 1755, "declared_sketch": "SmallLRUCache 的哈希桶与 LRU 链表结构（示例键值）", "declared_provenance": null, "gate_names": [], "extra_names": ["hashMap"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "MVMap 上没有 hashMap 字段，节点索引容器的真实字段名未定位"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-37", "caption_line": 1913, "fence_line": 1918, "declared_sketch": null, "declared_provenance": "org/h2/engine/SessionLocal.java:652-692", "gate_names": [], "extra_names": ["currentMetaID"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "currentMetaID 是局部变量，取值来自 database.getModificationMetaId()"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-44", "caption_line": 2220, "fence_line": 2222, "declared_sketch": null, "declared_provenance": null, "gate_names": ["checkCommit"], "extra_names": [], "class": "画错 API", "reason": "结构错", "fix": "按源码重画（已重画）", "evidence": "Command.start() 只记时（@org/h2/command/Command.java:137-141），没有 session.checkCommit()，也没有 setCurrentCommand；真实接缝是 Command.executeQuery @org/h2/command/Command.java:184 里调 SessionLocal.startStatementWithinTransaction @org/h2/engine/SessionLocal.java:1696，后者在 :1739 调 setCurrentCommand @org/h2/engine/SessionLocal.java:1287；参数检查在 Prepared.checkParameters @org/h2/command/Prepared.java:195"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-53", "caption_line": 2656, "fence_line": 2662, "declared_sketch": "query() 五阶段的典型耗时与异常风险（经验估计）", "declared_provenance": null, "gate_names": ["setXxx"], "extra_names": [], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "setXxx 是 JavaBean setter 的通用写法，不是成员名"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-55", "caption_line": 2725, "fence_line": 2730, "declared_sketch": "needRecompile 的判定条件与七步重编译流程", "declared_provenance": null, "gate_names": [], "extra_names": ["alwaysRecompile", "newPrepared"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "alwaysRecompile → Prepared.needRecompile() @org/h2/command/Prepared.java:122 与 CommandContainer.recompileIfRequired() @org/h2/command/CommandContainer.java:107"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-56", "caption_line": 2789, "fence_line": 2795, "declared_sketch": "重编译与查询缓存在层级、时机、目的上的对照", "declared_provenance": null, "gate_names": [], "extra_names": ["alwaysRecompile", "newPrepared"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "alwaysRecompile → Prepared.needRecompile() @org/h2/command/Prepared.java:122；newPrepared 是局部变量"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-58", "caption_line": 2934, "fence_line": 2938, "declared_sketch": "准备与执行两阶段的泳道划分", "declared_provenance": null, "gate_names": [], "extra_names": ["TableFtr", "filterCond"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "TableFtr → TableFilter @org/h2/table/TableFilter.java:47；filterCond → TableFilter.filterCondition @org/h2/table/TableFilter.java:97"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-61", "caption_line": 3045, "fence_line": 3050, "declared_sketch": "准备产物的字段到执行期消费点的依赖关系", "declared_provenance": null, "gate_names": [], "extra_names": ["IndexConditions", "planItem", "selectList"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "selectList → Query.expressionArray @org/h2/command/query/Query.java:98（IndexConditions 是字段 indexConditions @org/h2/table/TableFilter.java:91 的方框写法，planItem 属局部变量）"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-62", "caption_line": 3083, "fence_line": 3089, "declared_sketch": "准备阶段产物与执行阶段消费位置的映射", "declared_provenance": null, "gate_names": [], "extra_names": ["planItem", "selectList"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "selectList → Query.expressionArray @org/h2/command/query/Query.java:98"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-65", "caption_line": 3323, "fence_line": 3327, "declared_sketch": null, "declared_provenance": "org/h2/expression/ExpressionColumn.java:193-359", "gate_names": [], "extra_names": ["resolveQueue"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "resolveQueue 在 engine 与 server 下都没有同名成员"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-67", "caption_line": 3432, "fence_line": 3436, "declared_sketch": null, "declared_provenance": "org/h2/expression/condition/Comparison.java:225-340", "gate_names": [], "extra_names": ["ValueInt", "leftExpr", "rightExpr"], "class": "画错 API", "reason": "1.x 旧名", "fix": "改标签（已改）", "evidence": "ValueInt → ValueInteger @org/h2/value/ValueInteger.java:20（leftExpr/rightExpr 属局部变量）"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-71", "caption_line": 3632, "fence_line": 3638, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["ColverResolver", "GroupData"], "class": "画错 API", "reason": "错拼", "fix": "改标签（已改）", "evidence": "ColverResolver → ColumnResolver @org/h2/table/ColumnResolver.java:17；GroupData → SelectGroups @org/h2/command/query/SelectGroups.java:45（分组数据在其中的 Grouped @:47）"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-72", "caption_line": 3708, "fence_line": 3714, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["selectList"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "selectList → Query.expressionArray @org/h2/command/query/Query.java:98"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-74", "caption_line": 3782, "fence_line": 3787, "declared_sketch": "表达式树递归求值的一次完整示例（示例列值）", "declared_provenance": null, "gate_names": [], "extra_names": ["ValueExp"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "ValueExp → ValueExpression @org/h2/expression/ValueExpression.java:20"},
  {"chapter": "ch7-sql-execution.md", "figure": "7-78", "caption_line": 3955, "fence_line": 3960, "declared_sketch": "短路求值的控制流与类型转换分支", "declared_provenance": null, "gate_names": [], "extra_names": ["leftExpr", "leftVal", "rightExpr", "rightVal"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "leftExpr/leftVal/rightExpr/rightVal 是求值步骤的局部变量"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-11", "caption_line": 526, "fence_line": 531, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["planItem"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "planItem 是遍历候选计划时的局部变量"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-36", "caption_line": 1819, "fence_line": 1823, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["bestCost"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "bestCost 是搜索中的局部变量"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-45", "caption_line": 2234, "fence_line": 2241, "declared_sketch": null, "declared_provenance": "org/h2/table/PlanItem.java:19-24", "gate_names": [], "extra_names": ["planItem"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "planItem 同上"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-51", "caption_line": 2543, "fence_line": 2547, "declared_sketch": null, "declared_provenance": "org/h2/table/TableFilter.java:212-281", "gate_names": [], "extra_names": ["filterIndex", "selectedIndex", "subPlanItem"], "class": "画错 API", "reason": "结构错", "fix": "按源码重画", "evidence": "签名对不上：真实签名是 getBestPlanItem(SessionLocal s, TableFilter[] filters, int filter, ...) @org/h2/table/TableFilter.java:212，第三个参数名是 filter 而非 filterIndex；嵌套计划用 item.setNestedJoinPlan(...) @org/h2/table/TableFilter.java:265"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-53", "caption_line": 2643, "fence_line": 2647, "declared_sketch": null, "declared_provenance": "org/h2/index/IndexCondition.java:44-68", "gate_names": [], "extra_names": ["IndexConditions"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "IndexConditions 是字段 indexConditions @org/h2/table/TableFilter.java:91 的方框写法（首字母大写）"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-59", "caption_line": 2925, "fence_line": 2930, "declared_sketch": "示例表上的掩码算术（IDX_* 为示例索引，掩码值取自 IndexCondition 常量）", "declared_provenance": null, "gate_names": ["IDX_A", "IDX_C", "IDX_D"], "extra_names": ["IndexConditions"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "IndexConditions 同上，图内已声明索引名为示例"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-97", "caption_line": 4680, "fence_line": 4684, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["IndexConditions", "conditionsCount"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "conditionsCount 是代价公式里的变量"},
  {"chapter": "ch8-query-optimizer.md", "figure": "8-98", "caption_line": 4771, "fence_line": 4775, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["planItem"], "class": "示意/示例", "reason": "伪码变量", "fix": "无", "evidence": "planItem 是局部变量"},
  {"chapter": "ch11-12-guide-summary.md", "figure": "11-1", "caption_line": 41, "fence_line": 45, "declared_sketch": "H2 各源码包的分层依赖地图（包级视图，箭头为依赖方向）", "declared_provenance": null, "gate_names": ["Layer"], "extra_names": ["RootRef"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "RootRef → RootReference @org/h2/mvstore/RootReference.java:16"},
  {"chapter": "ch11-12-guide-summary.md", "figure": "11-3", "caption_line": 666, "fence_line": 670, "declared_sketch": ".mv.db 文件的 chunk 与 page 布局（文件格式示意，附写入特点）", "declared_provenance": null, "gate_names": [], "extra_names": ["blockCount"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "Chunk Header 的键是 chunk / block / len / pages / map / max / next / time / version（Chunk 的 ATTR_* 常量 @org/h2/mvstore/Chunk.java:46-55）；chunkId / blockCount 不是键名"},
  {"chapter": "ch11-12-guide-summary.md", "figure": "11-4", "caption_line": 721, "fence_line": 725, "declared_sketch": "四阶段阅读路线的顺序与各阶段文件清单（路线图）", "declared_provenance": null, "gate_names": [], "extra_names": ["AutoCommit"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "Session / AutoCommit / 系统表是概念名，不是成员名"},
  {"chapter": "ch11-12-guide-summary.md", "figure": "11-6", "caption_line": 845, "fence_line": 850, "declared_sketch": "各阅读阶段之间的文件依赖与交叉引用（跨阶段汇总）", "declared_provenance": null, "gate_names": [], "extra_names": ["CacheLIRS", "TestMVMap", "TestMVStore"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "CacheLIRS → CacheLongKeyLIRS @org/h2/mvstore/cache/CacheLongKeyLIRS.java:46；TestMVMap / TestMVStore 是测试树里的真类（在书声明给测试的那棵树下，不在本审计扫的入口源码根内）"},
  {"chapter": "ch11-12-guide-summary.md", "figure": "11-7", "caption_line": 936, "fence_line": 940, "declared_sketch": "测试金字塔的分层与各层测试类（结构示意）", "declared_provenance": null, "gate_names": [], "extra_names": ["E2E", "MicroBenchmark", "TestBench", "TestDB", "TestMVCC", "TestMVMap", "TestMVStore", "TestPage", "TestReconnect", "TestServer", "TestStore", "TestTools", "TestTransaction"], "class": "示意/示例", "reason": "示例数据", "fix": "无", "evidence": "TestDB / TestMVCC / TestTools 等是测试树里的真类（`book.toml [sources].test_root` 指的是它；本审计只扫入口源码根）；E2E / MicroBenchmark 是通用词"},
  {"chapter": "ch11-12-guide-summary.md", "figure": "11-11", "caption_line": 1207, "fence_line": 1211, "declared_sketch": "三个调试步骤及其观察点（步骤清单）", "declared_provenance": null, "gate_names": [], "extra_names": ["versionChain"], "class": "待判", "reason": "源未核", "fix": "改标签", "evidence": "versionChain 在 mvstore.tx 下没有同名成员，版本链的真实字段名未定位"},
  {"chapter": "ch11-12-guide-summary.md", "figure": "12-11", "caption_line": 2078, "fence_line": 2082, "declared_sketch": "从入门到贡献的四个阶段与各阶段任务清单（路径图）", "declared_provenance": null, "gate_names": [], "extra_names": ["DskipTests", "GitHub", "IntelliJ", "TestMVRTree"], "class": "示意/示例", "reason": "记法外部", "fix": "无", "evidence": "DskipTests 是 Maven 开关，GitHub / IntelliJ 是外部工具，TestMVRTree 是测试树类名"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-1", "caption_line": 34, "fence_line": 38, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["PageCache", "TableFiltr"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "TableFiltr → TableFilter @org/h2/table/TableFilter.java:47；PageCache 无此类，页缓存是 FileStore 的 cache 字段，类型 CacheLongKeyLIRS @org/h2/mvstore/FileStore.java:160（类型 @org/h2/mvstore/cache/CacheLongKeyLIRS.java:46）；同图的 CacheLongKeyLIRS.get 与 FileStore 都是真名"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-2", "caption_line": 148, "fence_line": 150, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["ExpCol", "ValInt", "filterList", "visibleCols"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "visibleCols → Query.visibleColumnCount @org/h2/command/query/Query.java:143；filterList → Select.topTableFilter @org/h2/command/query/Select.java:87（过滤条件在 TableFilter.filterCondition @org/h2/table/TableFilter.java:97）；ExpCol → ExpressionColumn @org/h2/expression/ExpressionColumn.java:44；ValInt → ValueInteger @org/h2/value/ValueInteger.java:20"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-3", "caption_line": 217, "fence_line": 219, "declared_sketch": "等值点查下三种候选计划的代价对照（表名、索引名、N 与代价数值均为示例）", "declared_provenance": null, "gate_names": ["PK_USERS"], "extra_names": ["IndexCond"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "IndexCond → IndexCondition @org/h2/index/IndexCondition.java:43（图内已声明索引名为示例，但标签名本身是缩写）"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-4", "caption_line": 284, "fence_line": 288, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "忠实缺出处", "reason": "源未核", "fix": "补出处", "evidence": "Root / Inner / Leaf、keys / children、binarySearch @org/h2/mvstore/Page.java:412、SearchRow 都在树里；名字层面无缺陷，缺的是出处区间"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-5", "caption_line": 319, "fence_line": 321, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "画错 API", "reason": "结构错", "fix": "按源码重画（已重画）", "evidence": "位布局画错：真实编码是 chunkId 在 bit 38 以上、offset 在 bit 6-37（32 位）、长度桶在 bit 1-5、类型在 bit 0（DataUtils.composePagePos @org/h2/mvstore/DataUtils.java:627-633、645-646）；图写的 32/24/6/1 既漏了长度桶位宽也不合编码"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-6", "caption_line": 361, "fence_line": 363, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "示意/示例", "reason": "示例数据", "fix": "宣告示意", "evidence": "P9/P8/Q3 等页号是示例工作集，画的是 LIRS 队列状态迁移；缺「示意：」声明"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-8", "caption_line": 575, "fence_line": 579, "declared_sketch": null, "declared_provenance": "org/h2/mvstore/tx/TxDecisionMaker.java:73-116", "gate_names": [], "extra_names": ["existsBlockingTx", "thisTxId"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "existsBlockingTx / thisTxId 不是成员：判定用 isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196 与 isCommitted(int) @org/h2/mvstore/tx/TxDecisionMaker.java:208"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-10", "caption_line": 704, "fence_line": 708, "declared_sketch": null, "declared_provenance": "org/h2/mvstore/tx/CommitDecisionMaker.java:137-155", "gate_names": [], "extra_names": ["thisTxId"], "class": "画错 API", "reason": "名字错", "fix": "改标签（已改）", "evidence": "thisTxId → isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-11", "caption_line": 819, "fence_line": 823, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": ["BackgroundWriter"], "class": "画错 API", "reason": "缩写", "fix": "改标签（已改）", "evidence": "BackgroundWriter → BackgroundWriterThread @org/h2/mvstore/FileStore.java:2336"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-12", "caption_line": 1018, "fence_line": 1021, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "示意/示例", "reason": "示例数据", "fix": "宣告示意", "evidence": "T1–T4 与 Chunk 1-4 是崩溃现场的构造数据，画的是状态对照；缺「示意：」声明"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-13", "caption_line": 1042, "fence_line": 1046, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "忠实缺出处", "reason": "源未核", "fix": "补出处", "evidence": "MVStore.open / SingleFileStore / readStoreHeader / setLastChunk 等名字都在树里；名字层面无缺陷，缺出处区间。另：图注写「对比崩溃前后内存与磁盘状态」，围栏画的却是重新打开的阶段，图注与围栏不是同一张图"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-14", "caption_line": 1086, "fence_line": 1090, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "示意/示例", "reason": "示例数据", "fix": "宣告示意", "evidence": "图内已写「运行示例」，文件头键 H/block/blockSize/chunk/version/fletcher 与 @org/h2/mvstore/FileStore.java:63-72 一致，偏移与取值是示例；缺「示意：」声明"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-16", "caption_line": 1186, "fence_line": 1188, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "忠实缺出处", "reason": "源未核", "fix": "补出处", "evidence": "chunk/block/version/fletcher 头部键与 Chunk 的 ATTR_* 常量一致 @org/h2/mvstore/Chunk.java:46-55；缺出处区间。另：图注写「描绘 next 链扫描决策路径」，围栏里只有一行头部键，图注与围栏不是同一张图"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-17", "caption_line": 1235, "fence_line": 1239, "declared_sketch": null, "declared_provenance": null, "gate_names": [], "extra_names": [], "class": "忠实缺出处", "reason": "源未核", "fix": "补出处", "evidence": "layoutMap / openMap / setRootPos / getRootPos / readOrCreateRootPage 都在树里；名字层面无缺陷，缺出处区间"},
  {"chapter": "appendix-a-case-studies.md", "figure": "A-19", "caption_line": 1336, "fence_line": 1338, "declared_sketch": null, "declared_provenance": "org/h2/mvstore/RandomAccessStore.java:348-384", "gate_names": [], "extra_names": ["reservedBlocks"], "class": "画错 API", "reason": "结构错", "fix": "改标签（已改）", "evidence": "FreeSpaceBitSet 的构造签名是 (int firstFreeBlock, int blockSize) @org/h2/mvstore/FreeSpaceBitSet.java:50，没有 reservedBlocks 这个具名参数"}
 ],
 "appendix_a": [
  {"figure": "A-1", "class": "画错 API", "reason": "缩写", "evidence": "TableFiltr → TableFilter @org/h2/table/TableFilter.java:47；PageCache 无此类，页缓存是 FileStore 的 cache 字段，类型 CacheLongKeyLIRS @org/h2/mvstore/FileStore.java:160（类型 @org/h2/mvstore/cache/CacheLongKeyLIRS.java:46）；同图的 CacheLongKeyLIRS.get 与 FileStore 都是真名"},
  {"figure": "A-2", "class": "画错 API", "reason": "名字错", "evidence": "visibleCols → Query.visibleColumnCount @org/h2/command/query/Query.java:143；filterList → Select.topTableFilter @org/h2/command/query/Select.java:87（过滤条件在 TableFilter.filterCondition @org/h2/table/TableFilter.java:97）；ExpCol → ExpressionColumn @org/h2/expression/ExpressionColumn.java:44；ValInt → ValueInteger @org/h2/value/ValueInteger.java:20"},
  {"figure": "A-3", "class": "画错 API", "reason": "缩写", "evidence": "IndexCond → IndexCondition @org/h2/index/IndexCondition.java:43（图内已声明索引名为示例，但标签名本身是缩写）"},
  {"figure": "A-4", "class": "忠实缺出处", "reason": "源未核", "evidence": "Root / Inner / Leaf、keys / children、binarySearch @org/h2/mvstore/Page.java:412、SearchRow 都在树里；名字层面无缺陷，缺的是出处区间"},
  {"figure": "A-5", "class": "画错 API", "reason": "结构错", "evidence": "位布局画错：真实编码是 chunkId 在 bit 38 以上、offset 在 bit 6-37（32 位）、长度桶在 bit 1-5、类型在 bit 0（DataUtils.composePagePos @org/h2/mvstore/DataUtils.java:627-633、645-646）；图写的 32/24/6/1 既漏了长度桶位宽也不合编码"},
  {"figure": "A-6", "class": "示意/示例", "reason": "示例数据", "evidence": "P9/P8/Q3 等页号是示例工作集，画的是 LIRS 队列状态迁移；缺「示意：」声明"},
  {"figure": "A-7", "class": null, "reason": null, "evidence": "无点名缺陷"},
  {"figure": "A-8", "class": "画错 API", "reason": "名字错", "evidence": "existsBlockingTx / thisTxId 不是成员：判定用 isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196 与 isCommitted(int) @org/h2/mvstore/tx/TxDecisionMaker.java:208"},
  {"figure": "A-9", "class": null, "reason": null, "evidence": "无点名缺陷"},
  {"figure": "A-10", "class": "画错 API", "reason": "名字错", "evidence": "thisTxId → isThisTransaction(int) @org/h2/mvstore/tx/TxDecisionMaker.java:196"},
  {"figure": "A-11", "class": "画错 API", "reason": "缩写", "evidence": "BackgroundWriter → BackgroundWriterThread @org/h2/mvstore/FileStore.java:2336"},
  {"figure": "A-12", "class": "示意/示例", "reason": "示例数据", "evidence": "T1–T4 与 Chunk 1-4 是崩溃现场的构造数据，画的是状态对照；缺「示意：」声明"},
  {"figure": "A-13", "class": "忠实缺出处", "reason": "源未核", "evidence": "MVStore.open / SingleFileStore / readStoreHeader / setLastChunk 等名字都在树里；名字层面无缺陷，缺出处区间。另：图注写「对比崩溃前后内存与磁盘状态」，围栏画的却是重新打开的阶段，图注与围栏不是同一张图"},
  {"figure": "A-14", "class": "示意/示例", "reason": "示例数据", "evidence": "图内已写「运行示例」，文件头键 H/block/blockSize/chunk/version/fletcher 与 @org/h2/mvstore/FileStore.java:63-72 一致，偏移与取值是示例；缺「示意：」声明"},
  {"figure": "A-16", "class": "忠实缺出处", "reason": "源未核", "evidence": "chunk/block/version/fletcher 头部键与 Chunk 的 ATTR_* 常量一致 @org/h2/mvstore/Chunk.java:46-55；缺出处区间。另：图注写「描绘 next 链扫描决策路径」，围栏里只有一行头部键，图注与围栏不是同一张图"},
  {"figure": "A-17", "class": "忠实缺出处", "reason": "源未核", "evidence": "layoutMap / openMap / setRootPos / getRootPos / readOrCreateRootPage 都在树里；名字层面无缺陷，缺出处区间"},
  {"figure": "A-18", "class": null, "reason": null, "evidence": "无点名缺陷"},
  {"figure": "A-19", "class": "画错 API", "reason": "结构错", "evidence": "FreeSpaceBitSet 的构造签名是 (int firstFreeBlock, int blockSize) @org/h2/mvstore/FreeSpaceBitSet.java:50，没有 reservedBlocks 这个具名参数"}
 ]
}
```

