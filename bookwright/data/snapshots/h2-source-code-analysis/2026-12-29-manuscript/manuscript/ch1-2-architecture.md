# 第1章 总体架构

> **本章导读**: 本章介绍 H2 Database 的发展历史、核心特性和技术定位，并与其他嵌入式数据库进行对比。接着详细剖析 H2 的八层架构，从 JDBC 接入层到底层文件系统，逐层分析各模块的职责和类设计。
> **前置知识**: 熟悉 Java 编程基础和基本的关系数据库概念。
> **章节要点**:
> - 了解 H2 的发展历程和技术定位
> - 熟悉 H2 的核心特性与对比优势
> - 掌握 H2 的八层架构和各层职责
> - 理解五层模型到八层架构的映射关系
{{glossary_ref_chapter}}

## 1.1 H2 Database 概述

H2 Database 是由 Thomas Mueller（原 Hypersonic SQL 创始人）开发的纯 Java 嵌入式关系数据库管理系统。其核心设计哲学是"小而全"：完整 JAR 包约 2MB，却提供了兼容 SQL 标准、JDBC API、事务支持、多协议服务器等企业级数据库的全部能力。

版本演进的标志性事件是从 **v1.x 的 PageStore 存储引擎** 重构为 **v2.x 的 MVStore 存储引擎**。PageStore 基于传统的页面管理模型。整个数据库文件被划分为固定大小的页面（默认 4KB），
通过页面 ID 寻址和管理缓冲区。而 MVStore 引入了 LSM-Tree 风格的 B-Tree + MVCC 架构：B-Tree 是按键有序、以页为节点的索引结构。MVCC 指的是每个版本各自可见的多版本并发控制，
Page 则是存储层读写的最小单元。这一架构的细节详见第6章《H2 数据库核心算法分析》和第9章《持久化引擎深度解析》。这是 H2 历史上最重大的一次架构重构。

这一变化对于上层代码几乎透明，体现了 H2 分层设计的精髓。从 v1.x 到 v2.x。上层 90% 以上的代码无需修改——这是面向接口编程最有力的实证。H2 的源码根包为 `org.h2`。共约 843 个 Java 文件，
分布在 37+ 个内部子包中。代码量约 25 万行（`org/h2/Driver.java:42`）。

核心特性如下：

- **超轻量**：核心 JAR 约 2MB，零外部依赖，嵌入任意 Java 应用的代价几乎为零
- **零管理**：无需 DBA，数据库自动创建、自动恢复、自动调优
- **多模式运行**：Embedded（嵌入式）、Client-Server（C/S 模式）、In-Memory（纯内存模式）
- **多协议接入**：JDBC 原生驱动、PostgreSQL 线协议（PgServer）、HTTP 管理控制台（WebServer）
- **兼容模式**：可模拟 Oracle、MySQL、PostgreSQL、Microsoft SQL Server 等方言
- **纯 Java**：所有 I/O、网络、加密、压缩均基于标准 Java API，平台无关
- **多层安全**：AES 加密存储、SHA-256 密码哈希、PBKDF2 密钥派生、XTS-AES 磁盘加密、
  SSL/TLS 链路加密、SQL 注入防护（`ALLOW_LITERALS NONE`）、
  远程访问保护、类加载限制
从三个视角看 H2 的位置：如图 1-1 所示，「H2 数据库版本演进时间线」；如图 1-2 所示，「H2 与同类嵌入式数据库特性对比」；如图 1-3 所示，「三种部署模式架构对比」。依次是它的来路、它在同类产品里的位置、它跑在进程内还是进程外。



**图 1-1: H2 数据库版本演进时间线**

```text
<!-- 围栏 ch1-2:1-1 -->
<!-- 示意：H2 版本演进的时间线与各阶段的代表性能力（里程碑表，不渲染源码声明） -->
┌─────────────────────────────────────────────────────────────────────────────┐
│                       H2 Database 版本演进里程碑                            │
├─────────────┬──────────────┬──────────────┬──────────────┬──────────────────┤
│  2005-2009  │  2010-2014   │  2015-2018   │  2019-2021   │   2022-至今      │
│  v1.0-v1.3  │  v1.4        │  v1.4.200    │  v2.0-v2.1   │   v2.2+          │
│  PageStore  │  PageStore   │  PageStore   │  MVStore     │   MVStore 2.x    │
│  初创阶段   │  功能成熟     │  生态扩展     │  引擎重构     │   持续演进    │
├─────────────┼──────────────┼──────────────┼──────────────┼──────────────────┤
│  ·基本SQL   │ ·完整事务支持 │ ·PG协议兼容  │ ·MVCC全面启用 │ ·性能再提升30% │
│  ·JDBC驱动  │ ·AES加密存储 │ ·空间数据    │ ·COW B-Tree  │ ·新数据类型      │
│  ·嵌入式    │ ·集群模式    │ ·JSON支持    │ ·无锁读      │ ·NUMA感知优化    │
│  ·简洁API   │ ·SQL窗口函数 │ ·CTE/递归    │ ·原子提交     │ ·增强工具链     │
│  ·H2 Console│ ·Bulk导入   │ ·窗口函数    │ ·LSM风格合并 │ ·云存储适配       │
└─────────────┴──────────────┴──────────────┴──────────────┴──────────────────┘
```

如图 1-2 所示，从如图 1-1 所示的时间线可以看出。H2 经历了三个主要发展阶段：PageStore 时代的从无到有（v1.0-v1.3）和功能成熟（v1.4）、MVStore 时代的架构重构（v2.0-v2.1）和持续优化（v2.2+）。v2.0 的 MVStore 替换是分水岭式的架构升级，
而这一升级对上层 API 完全透明。

**图 1-2: H2 与同类嵌入式数据库特性对比**

```text
<!-- 围栏 ch1-2:1-2 -->
<!-- 示意：H2 与 HSQLDB、Derby、SQLite 的能力对照（口径来自官方文档，非源码声明） -->
┌──────────────────┬──────────┬──────────┬──────────┬──────────┐
│     特性维度      │   H2     │  HSQLDB  │  Derby   │  SQLite │
├──────────────────┼──────────┼──────────┼──────────┼──────────┤
│  开发语言         │  Java    │  Java    │  Java    │  C      │
│  JAR/二进制大小    │  ~2MB    │  ~1.5MB  │  ~3MB    │  ~600KB│
│  纯嵌入           │  ✅      │  ✅      │  ✅      │  ✅     │
│  C/S 模式         │  ✅      │  ✅      │  ✅      │  ❌     │
│  内存模式         │  ✅      │  ✅      │  ❌      │  ❌     │
│  MVCC             │  ✅      │  ✅      │  ✅      │  ❌     │
│  PostgreSQL 协议   │  ✅      │  ❌      │  ❌      │  ❌    │
│  SQL 窗口函数      │  ✅      │  ⚠️部分  │  ❌      │  ❌    │
│  JSON 支持         │  ✅      │  ❌      │  ❌      │  ✅    │
│  空间数据(GIS)     │  ✅      │  ❌      │  ❌      │  ✅    │
│  加密存储          │  ✅      │  ⚠️      │  ❌      │  ✅    │
│  事务隔离级别       │  5级     │  3级     │  3级     │  1级  │
│  集群/复制         │  ⚠️实验   │  ❌      │  ❌      │  ❌   │
│  JDBC/ODBC        │  JDBC   │  JDBC   │  JDBC   │  ODBC      │
│  兼容模式          │  4种     │  1种     │  无      │  无    │
└──────────────────┴──────────┴──────────┴──────────┴──────────┘
```

如图 1-3 所示，从上表可见，H2 在功能完整性上显著领先于其他 Java 嵌入式数据库。其核心优势在于：纯 Java 零依赖（对比 SQLite 需要 JNI 绑定）、多协议支持（独有的 PostgreSQL 线协议兼容）、全面的 SQL'99+ 标准支持（窗口函数、CTE、JSON、GIS），
以及 MVCC 事务引擎带来更好的并发性能。HSQLDB 与 H2 同源（同为 Thomas Mueller 早期作品）。但 H2 在生态活跃度和功能演进速度上更具优势。

> **性能参考**: H2 官方文档《Performance》(`h2/src/docsrc/html/performance.html#performance_comparison`)
> 包含 H2 与 HSQLDB、Derby、PostgreSQL、MySQL 在嵌入式和 C/S 模式下的详细性能对比
> （Simple/BenchA/BenchB/BenchC 四种测试场景）。测试结果显示 H2 在嵌入式模式下
> 每秒可执行约 158,000 条语句（HSQLDB 约 85,000，Derby 约 35,000），
> 在 C/S 模式下每秒约 12,300 条语句。需注意该测试为单连接基准测试，实际性能取决于
> 应用场景和配置调优。
>
> 官方文档中还包含了数据库性能调优指南（`performance.html#database_performance_tuning`）、
> 内置分析器使用说明（`performance.html#built_in_profiler`）以及
> 数据存储与索引的工作原理（`performance.html#storage_and_indexes`）。

**图 1-3: 三种部署模式架构对比**

![图 1-3: 三种部署模式架构对比](assets/diagrams/fig-1-3.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:1-3 -->
<!-- 示意：三种部署模式的进程边界与接入路径（跨 Engine、Database、MVStore） -->
┌─ Embedded 模式 ─────────────────────────────────────────┐
│                                                         │
│  Java Application                                       │
│  ┌─────────────────────────────────────┐                │
│  │  JDBC API                           │                │
│  │  ┌──────────┐                       │                │
│  │  │Connection│──→ Engine ─→ Database │                │
│  │  │Statement │      │        │       │                │
│  │  │ResultSet │      │        ▼       │                │
│  │  └──────────┘      │    MVStore     │                │
│  │                    │        │       │                │
│  │                    │        ▼       │                │
│  │                    │    FileSystem  │                │
│  │                    └────────────────│                │
│  └─────────────────────────────────────┘                │
│  同一个 JVM 进程内，零网络开销                          │
├─ Client-Server模式──────────────────────────────────────┤
│                                                         │
│  App JVM                   Server JVM                   │
│  ┌───────────┐            ┌──────────────────┐          │
│  │ JDBC API  │───tcp──→   │  TcpServer       │          │
│  │ (远程)    │            │  ┌──────────────┐│          │
│  └───────────┘            │  │ SessionRemote │ │        │
│                           │  └──────┬───────┘│          │
│                           │         ▼        │          │
│                           │  ┌──────────────┐│          │
│                           │  │ SessionLocal ││          │
│                           │  │ Database     ││          │
│                           │  │ MVStore      ││          │
│                           │  └──────────────┘│          │
│                           └──────────────────┘          │
│  跨 JVM 进程，网络通信，支持多客户端并发                │
├─ In-Memory模式──────────────────────────────────────────┤
│                                                         │
│  Java Application                                       │
│  ┌─────────────────────────────────────┐                │
│  │  JDBC API ─→ Engine ─→ Database     │                │
│  │                    │                │                │
│  │                    ▼                │                │
│  │              FileMem (纯内存)       │                │
│  │              无持久化，断开即消失   │                │
│  └─────────────────────────────────────┘                │
│  URL: jdbc:h2:mem:test                                  │
│  适用于测试/缓存/临时计算场景                           │
└───────────────────────────────────────────────────────┘
```

三种部署模式共享完全相同的引擎内核（Engine）。四个模块各司其职。`Engine` 是进程内唯一的数据库实例持有者。`Database` 是库级对象与会话的容器。`Command` 是一次待执行的语句（详见第4章）。`Expression` 是语句求值时的表达式节点。
它们仅通过不同的接入路径（直连 / TCP 远程 / 纯内存文件系统）实现。这意味着在嵌入式模式下测试通过的 SQL。在 C/S 模式下具有完全一致的行为，无需额外适配。

> **参考**: H2 官方文档《Features》(`h2/src/docsrc/html/features.html#connection_modes`)
> 详细说明了三种连接模式的 URL 格式、参数配置和适用场景。

---

## 1.2 整体架构分层图

H2 的源代码（`org.h2` 包）按功能职责可划分为 **八层架构**。以下总览图展示了完整的层级结构及每层包含的核心类（如图 1-4 所示）。

**图 1-4: 架构分层总览（含子层细化）**

![图 1-4: 架构分层总览·含子层细化·](assets/diagrams/fig-1-4.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:1-4 -->
<!-- 示意：八层架构与各层的包名、核心类（跨全部层的汇总图） -->
┌──────────────────────────────────────────────────────────────────┐
│                    接入层 (Access Layer)                         │
│  ┌────────────────────────┐  ┌────────────────────────────────┐  │
│  │   JDBC Layer           │  │         Server Layer           │  │
│  │   org.h2.jdbc          │  │   org.h2.server                │  │
│  │   org.h2.jdbcx         │  │   (tcp/ pg/ web)               │  │
│  │                        │  │                                │  │
│  │  JdbcConnection ───────│  │──→ TcpServer / PgServer        │  │
│  │  JdbcStatement         │  │      WebServer / Service       │  │
│  │  JdbcResultSet         │  │      SessionRemote             │  │
│  │  JdbcPreparedStatement │  │                                │  │
│  └─────────┬──────────────┘  └──────────┬─────────────────────┘  │
│            │                              │                      │
└────────────┼──────────────────────────────┼──────────────────────┘
             │                              │
┌────────────┼──────────────────────────────┼────────────────────────┐
│            ▼                              ▼                        │
│                     引擎层 (Engine Layer)                          │
│  ┌─────────────────────────────────────────────────────────┐       │
│  │  org.h2.engine                                          │       │
│  │  Engine (全局单例)  →  Database (2520行)                │       │
│  │  SessionLocal / DbObject / Mode / User / Role / Right   │       │
│  │  ConnectionInfo / DbSettings / CastDataProvider         │       │
│  └──────────────────────┬──────────────────────────────────┘       │
│                          │                                         │
│  ┌───────────────────────┼───────────────────────────────────┐     │
│  │        SQL 处理层 (SQL Processing Layer)                  │     │
│  │                                                           │     │
│  │  ┌──────────────────────────────────────────────┐         │     │
│  │  │  Command Layer   org.h2.command              │         │     │
│  │  │  Parser / Prepared / CommandInterface        │         │     │
│  │  │  dml: Select/Insert/Update/Delete/Merge      │         │     │
│  │  │  ddl: CreateTable/AlterTable/DropTable/...   │         │     │
│  │  │  query: Optimizer/SelectUnion/SelectGroups   │         │     │
│  │  └──────────────┬───────────────────────────────┘         │     │
│  │                 │                                         │     │
│  │  ┌──────────────▼───────────────────────────────┐         │     │
│  │  │  Expression Layer   org.h2.expression        │         │     │
│  │  │  Expression / Condition / Function /         │         │     │
│  │  │  Aggregate / WindowFunction / analysis/      │         │     │
│  │  └──────────────────────────────────────────────┘         │     │
│  └───────────────────────┬───────────────────────────────────┘     │
│                          │                                         │
│  ┌───────────────────────┼───────────────────────────────────┐     │
│  │     存储抽象层 (Storage Abstraction Layer)                │     │
│  │                                                           │     │
│  │  ┌────────────────────┐  ┌────────────────────┐           │     │
│  │  │  Table Layer       │  │  Index Layer       │           │     │
│  │  │  org.h2.table      │  │  org.h2.index      │           │     │
│  │  │  Table / MVTable   │  │  Index / Cursor    │           │     │
│  │  │  TableFilter/Plan  │  │  IndexCondition    │           │     │
│  │  │  Column/TableView  │  │  IndexCursor       │           │     │
│  │  └──────────┬─────────┘  └──────────┬─────────┘           │     │
│  └──────────────┼───────────────────────┼────────────────────┘     │
│                 │                       │                          │
└─────────────────┼───────────────────────┼──────────────────────────┘
                  │                       │
┌─────────────────┼───────────────────────┼──────────────────────────┐
│                 ▼                       ▼                          │
│              存储引擎层 (Storage Engine Layer)                     │
│                                                                    │
│  ┌───────────────────────────────────────────────────────────┐     │
│  │  MVStore Layer   org.h2.mvstore                           │     │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │     │
│  │  │ MVStore  │  │  MVMap   │  │  Page    │  │  Chunk   │   │     │
│  │  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘   │     │
│  │       │              │             │             │        │     │
│  │  ┌────┴─────────────────┴─────────────┴──────────┴──┐     │     │
│  │  │  mvstore.db: Store/MVTable/MVPrimaryIndex/...    │     │     │
│  │  │  mvstore.tx:  TransactionStore/Transaction/      │     │     │
│  │  │               TransactionMap/Snapshot            │     │     │
│  │  │  mvstore.type: DataType/LongDataType/...         │     │     │
│  │  │  mvstore.rtree: MVRTreeMap/Spatial               │     │     │
│  │  │  mvstore.cache: CacheLongKeyLIRS                 │     │     │
│  │  └──────────────────────────────────────────────────┘     │     │
│  └───────────────────────────────────────────────────────────┘     │
│                                                                    │
│  ┌───────────────────────────────────────────────────────────┐     │
│  │  文件系统层 (FileSystem Layer)   org.h2.store /           │     │
│  │                                   org.h2.store.fs         │     │
│  │  FilePath(策略模式) → FileBase → FileChannel              │     │
│  │  FilePathDisk / FilePathMem / FilePathEncrypt /           │     │
│  │  FilePathNioMem / FilePathSplit / FilePathZip /           │     │
│  │  FilePathAsync / FileLock / Data / LobStorageFrontend     │     │
│  └───────────────────────────────────────────────────────────┘     │
└────────────────────────────────────────────────────────────────────┘
```

> **说明**：Server 层与 JDBC 层同属接入层（Access Layer），是 H2 的两种外部访问入口——JDBC 面向嵌入式应用内嵌调用，Server 面向远程客户端网络访问。Server 并非位于 FileSystem 层之下，而是与 JDBC 层平行的接入层。详见第2章《分层模块划分》2.2 节的横向依赖说明。


如图 1-5 所示，每一层都有清晰的职责边界和接口约定。上层依赖下层，但不跨层调用。以下按照自顶向下的顺序详细说明各层的定位和关键设计。

**图 1-5: SQL 查询跨层数据流**

![图 1-5: SQL 查询跨层数据流](assets/diagrams/fig-1-5.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:1-5 -->
<!-- 示意：一条 SQL 从 JDBC 到磁盘的 16 步跨层调用（跨全部八层） -->
SQL: "SELECT t.name, COUNT(*) FROM teams t JOIN members m
       ON t.id = m.team_id WHERE m.active = TRUE
       GROUP BY t.name HAVING COUNT(*) > 5 ORDER BY 2 DESC"

                             数据流方向
    ──────────────────────────────────────────────────────►

┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│ JDBC     │     │ Engine   │     │ Command  │     │ Express  │
│ Layer    │     │ Layer    │     │ Layer    │     │ Layer    │
│          │     │          │     │          │     │          │
│ ①connect │────►│ ②open    │────►│ ③parse   │────►│ ④expr    │
│ ⑤execute │◄────│ session  │     │ ⑥prepare │     │ optimize │
│ ⑨fetch   │     │          │     │ ⑧execute │     │ ⑦resolve │
└──────────┘     └──────────┘     └────┬─────┘     └──────────┘
                                       │
                              ┌────────┴────────┐
                              │  Table / Index  │
                              │  Layer          │
                              │  ⑩select index  │
                              │  11 scan rows   │
                              │  12 apply filter│
                              └────────┬────────┘
                                       │
                              ┌────────┴────────┐
                              │  MVStore Layer  │
                              │  13 MVMap.get() │
                              │  14Pagetraversal│
                              └────────┬────────┘
                                       │
                              ┌────────┴────────┐
                              │  FileSystem     │
                              │  15 FileChannel │
                              │  16 disk I/O    │
                              └─────────────────┘

步骤说明:
① JdbcConnection.prepareStatement(sql)
② Engine.openSession() → Database → SessionLocal
③ Parser.parseSelect() 递归下降解析
④ ExpressionColumn.mapColumns() 列绑定
⑤ JdbcPreparedStatement.executeQuery()
⑥ Prepared.query() 模板方法
⑦ Expression.optimize() 常量折叠
⑧ Select.query() → Optimizer → Plan
⑨ JdbcResultSet.next() 逐行获取
⑩ TableFilter.getBestPlanItem() 索引选择
11  IndexCursor.next() 索引遍历
12  ConditionAndOrN.getValue() 过滤条件求值
13  MVMap.get(key) / TransactionMap.get(key)
14  Page 节点二分查找
15  FileChannel.read() 磁盘读取
16  OS 文件系统缓存
```

如图 1-6 所示，上图完整展示了一条 SQL 查询语句从 JDBC 接口发起到最终返回结果集的全部 16 个关键步骤：Prepared 是在编译期就固定下来的语句模板，执行期只绑定参数。各流程的详细追踪见第5章《核心流程解读》。值得注意的是，
步骤 ③-⑧ 发生在编译期（一次性开销）。步骤 ⑨-16  发生在执行期（每行数据重复）。H2 的 `Prepared` 对象会缓存编译结果，重复执行时跳过 ③-⑧ 阶段。

**图 1-6: SQL 执行全流程层间交互矩阵**

![图 1-6: SQL 执行全流程层间交互矩阵](assets/diagrams/fig-1-6.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:1-6 -->
<!-- 示意：八层之间的编译期与运行期依赖矩阵（层间关系汇总） -->
         ┌──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┐
         │ JDBC │Engine│Cmd   │Expr  │Tbl/Idx│MVStor│FS    │Server│
┌────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│ JDBC   │  █   │  ●   │  ●   │      │      │      │      │      │
├────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│ Engine │      │  █   │  ●   │  ●   │  ●   │  ●   │      │      │
├────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│ Cmd    │      │      │  █   │  ●   │  ●   │      │      │      │
├────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│ Expr   │      │      │      │  █   │  ○   │      │      │      │
├────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│Tbl/Idx │      │      │      │      │  █   │  ●   │      │      │
├────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│MVStore │      │      │      │      │      │  █   │  ●   │      │
├────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│ FS     │      │      │      │      │      │      │  █   │  ○   │
├────────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┼──────┤
│ Server │      │  ●   │      │      │      │      │  ●   │  █   │
└────────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┘

图例:
  █ = 自身层 (同一层内部类间调用)
  ● = 直接依赖 (编译期依赖 + 运行时调用)
  ○ = 间接依赖 (仅接口引用, 运行期多态调用)
  空白 = 无直接依赖关系
```

如图 1-7 所示，该矩阵清晰地展示了 H2 的层间依赖是单向且严格分层的：每一层只依赖该层正下方的层。这样的分层中不存在跳层依赖或反向依赖。例如，JDBC 层不会直接调用 MVStore 层。Engine 层不会直接调用 FileSystem 层。这种设计保证了各层的可替换性和可测试性。

**图 1-7: 各层内部组件与接口模式**

![图 1-7: 各层内部组件与接口模式](assets/diagrams/fig-1-7.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:1-7 -->
<!-- 示意：各层的入口类、核心抽象与设计模式一览（跨全部层的对照表） -->
┌───────────────┬────────────────────┬────────────────────┬─────────────────┐
│       层       │  入口类/接口         │  核心抽象/接口       │  设计模式  │
├───────────────┼────────────────────┼────────────────────┼─────────────────┤
│ 接入层        │                     │                    │                │
│  ├─ JDBC      │ Driver.connect()   │ java.sql.Connection│ 适配器模式      │
│               │ → JdbcConnection   │ java.sql.Statement │ (JDBC标准→内部) │
│  ├─ Server    │ Server.main()      │ Service            │ 多态服务        │
│               │ → TcpServer等      │ (init/start/stop)  │ (Service接口)   │
├───────────────┼────────────────────┼────────────────────┼─────────────────┤
│ Engine        │ Engine.openSession │ CastDataProvider   │ 单例模式        │
│               │ → Database         │ DataHandler        │ (Engine)        │
├───────────────┼────────────────────┼────────────────────┼─────────────────┤
│ Command       │ Parser.parse()     │ CommandInterface   │ 模板方法模式    │
│               │ → Prepared子类     │ Prepared           │ (Prepared)      │
├───────────────┼────────────────────┼────────────────────┼─────────────────┤
│ Expression    │ Expression.getValue│ Typed / HasSQL     │ 组合模式        │
│               │ () 递归求值        │ ColumnResolver     │ (表达式树)      │
├───────────────┼────────────────────┼────────────────────┼─────────────────┤
│ Table / Index │ Table.getIndexes() │ Index / Cursor     │ 策略模式        │
│               │ → TableFilter      │ TableFilter        │ (索引选择)      │
├───────────────┼────────────────────┼────────────────────┼─────────────────┤
│ MVStore       │ MVStore.open()     │ MVMap / DataType   │ 无锁 CAS        │
│               │ → MVMap            │ TransactionStore   │ MVMap.rootRef   │
├───────────────┼────────────────────┼────────────────────┼─────────────────┤
│ FileSystem    │ FilePath.get()     │ FileBase           │ 策略模式        │
│               │ → FileChannel      │ (FileChannel)      │ (URL scheme)    │
└───────────────┴────────────────────┴────────────────────┴─────────────────┘
```

---

## 1.3 核心设计哲学

H2 的架构设计围绕几个核心哲学展开。这些哲学理念贯穿整个代码库的每一行代码。

**小而全（Feature-complete in ~2MB）**

H2 在极小的体积内提供了完整的关系数据库能力：全面 SQL 支持（包括 CTE、窗口函数、JSON、空间数据）、JDBC 4.x 驱动、内嵌服务器、加密存储、全文检索等。这在嵌入式数据库领域独树一帜。实现这一目标的秘诀在于：高度优化的代码密度（不使用任何泛型框架或依赖注入容器）、
手写解析器而非 ANTLR/JavaCC 生成（避免生成大量冗余代码）、以及精心设计的分层架构使得各模块可以高内聚低耦合地协同工作。

**零管理（Zero Administration）**

数据库文件首次连接时自动创建。关闭时，它自动完成 checkpoint。崩溃后，它自动执行恢复。没有 DBA 需要关注的配置项，所有参数（缓存大小、日志模式等）均有合理的默认值。这使得 H2 成为 Java 生态中最流行的开发和测试数据库——开发者只需一条 JDBC URL 即可获得一个完整的数据库实例。

**多模式运行**

| 模式 | 运行方式 | 适用场景 |
| --- | --- | --- |
| Embedded | 应用进程内直接嵌入 Database 实例，零网络开销 | 单进程应用和单元测试 |
| Client-Server | 通过 TcpServer 对外暴露 JDBC 连接，多进程共享同一数据库 | Web 应用和企业级部署 |
| In-Memory | 数据全部驻留内存，URL 为 `jdbc:h2:mem:test`，JVM 退出后即消失 | 测试和临时计算 |

三种模式的差别只在进程边界与数据落地点。

**兼容模式**

通过 `SET MODE Oracle|MySQL|PostgreSQL|MSSQLServer` 切换方言：Mode 是方言规则的集合。决定 SQL 语法、数据类型映射与函数行为。实现位于 `org.h2.mode` 包。`Mode` 类记录了语法差异（如标识符引用符号、
分页语法）。而 `FunctionsMySQL` / `FunctionsOracle` 等类提供了对应数据库特有的函数实现。

**纯 Java + 可嵌入**

如图 1-8 所示，
不依赖任何原生代码。`new JdbcConnection("jdbc:h2:file:./test")` 即可在任意 Java 进程中创建一个完整的数据库实例。这一特性使 H2 成为 Java 生态中最流行的开发和测试数据库。几乎所有 Java 数据访问框架——从 Spring Boot 到 Hibernate，
从 MyBatis 到 Flyway——都将 H2 作为默认的测试数据库。

**图 1-8: "小而全"设计权衡对比**

![图 1-8: "小而全"设计权衡对比](assets/diagrams/fig-1-8.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:1-8 -->
<!-- 示意：“小而全”的六项技术取舍及其代价（权衡表，不渲染源码声明） -->
┌─────────────────────────────────────────────────────────────────────┐
│                  功能完整度 vs 资源占用的设计权衡                   │
│                                                                     │
│  功能维度           H2 选择          取舍代价                       │
│  ───────────────  ───────────────  ──────────────────────────────   │
│                                                                     │
│  SQL 解析器        手写递归下降      9300行Parser, 维护成本高       │
│                    (无生成器)       但无外部依赖, 体积小            │
│                                                                     │
│  存储引擎          MVMap B-Tree     不支持分布式, 单机存储          │
│                    无锁读取+CAS     但读写性能极高, 实现简洁        │
│                                                                     │
│  序列化            自定义 DataType   需为每类型实现编解码           │
│                    非标准序列化      效率远超 Java Serialization    │
│                                                                     │
│  缓存              LIRS 算法         纯 Java 实现, 约 500 行        │
│                    非 Caffeine       功能完备, 代码极简             │
│                                                                     │
│  网络协议          自实现 TCP 栈     不支持高级负载均衡             │
│                    非 Netty         零依赖, 代码可读性强            │
│                                                                     │
│  兼容模式          语法层适配        非完全兼容, 仅覆盖常用场景     │
│                    非重写解析器       90% 以上的兼容度              │
└─────────────────────────────────────────────────────────────────────┘
```

如图 1-9 所示，H2 的设计哲学是"够用就好"。不追求面面俱到的企业级特性，而是在 2MB 的体积内提供 90% 以上日常开发所需的功能。这种务实的取舍使得 H2 在嵌入式数据库领域保持独特的竞争力。

**图 1-9: 各设计决策间的依赖与影响**

![图 1-9: 各设计决策间的依赖与影响](assets/diagrams/fig-1-9.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:1-9 -->
<!-- 示意：核心设计决策之间的因果与使能关系（决策网络，不渲染源码声明） -->
┌──────────────────────────────────────────────────────────────────┐
│              设计决策之间的相互作用网络                          │
│                                                                  │
│  纯 Java 零依赖 ◄──────────────────────────────────────────────┐ │
│      │                                                         │ │
│      ├──► 手写 Parser (无 ANTLR) ──► 可嵌入性提高                │ │
│      │         │                                                 │ │
│      │         └──► 递归下降解析 ──► 兼容模式易于实现            │ │
│      │                                                           │ │
│      ├──► 自定义序列化 ──► 无外部依赖 ──► 跨平台一致性           │ │
│      │                                                           │ │
│      └──► 自实现网络栈 ──► 减少依赖 ──► 部署简化                 │ │
│                                                          │       │ │
│  MVCC + COW B-Tree ◄────────────────────────────────────┘      │ │
│      │                                                           │ │
│      ├──► 无锁读取 ──► 高并发读取性能                            │ │
│      ├──► COW 写入 ──► 原子提交 ──► 无需 WAL                     │ │
│      └──► CAS 根引用 ──► 无锁数据结构                            │ │
│                                                                  │ │
│  分层接口隔离 ◄─────────────────────────────────────────────────┘│
│      │                                                           │ │
│      ├──► Table/Index 抽象 ──► 存储引擎可替换                    │ │
│      ├──► CommandInterface ──► JDBC 与引擎解耦                   │ │
│      └──► Service 接口 ──► 多协议统一管理                        │ │
│                                                                  │ │
│  影响关系: ──► 表示 "驱动/导致"                                  │ │
│            ◄── 表示 "受益于/被使能"                              │ │
└──────────────────────────────────────────────────────────────────┘ │
```

上图展示了 H2 核心设计决策之间的因果和使能关系：Parser 是手写的 SQL 解析器。这段话里它代表「不引入第三方解析库」这条选择。"纯 Java 零依赖"是最根本的顶层决策。它驱动了手写 Parser、自定义序列化、
自实现网络栈等一系列技术选择。"分层接口隔离"使 MVCC 存储引擎替换成为可能。而 MVCC 本身又受益于无锁数据结构的设计。

## 1.4 本章小结

本章从宏观视角对 H2 Database 的整体架构全面介绍，涵盖以下要点：

- **发展历程与定位**：H2 经历了从 v1.x PageStore 到 v2.x MVStore 的重大架构重构，在约 2MB 的体积内提供了完整的 SQL 标准和 JDBC 支持，是 Java 生态中最流行的嵌入式数据库之一。核心特性涵盖超轻量、零管理、多模式运行、多协议接入和兼容模式五大维度。
- **部署模式与多协议接入**：嵌入式（Embedded）、客户端-服务器（Client-Server）和纯内存（In-Memory）三种模式共享同一引擎内核，仅接入路径不同。这保证了行为完全一致。JDBC 驱动、PostgreSQL 线协议和 Web 控制台三种接入方式均可指向同一 Database 实例。
- **八层分层架构**：按职责边界将源码划分为**接入层**（JDBC + Server）、**引擎层**（Engine）、**SQL 处理层**（Command + Expression）、**存储抽象层**（Table + Index）、**存储引擎层**（MVStore）和**文件系统层**。此六组逻辑层进一步细分为八个子层。八层模型适用于模块级分析，六组聚合适用于架构级理解。层间交互矩阵表明依赖关系是单向且严格分层的——每一层只依赖其正下方的层，不存在跳层依赖或反向依赖。
- **跨层数据流与编译执行分离**：SQL 查询从 JDBC 接口到磁盘 I/O 的完整路径包含 16 个关键步骤。步骤 ③-⑧ 发生在编译期（一次性开销），步骤 ⑨-16  发生在执行期（每行数据重复）。Prepared 对象缓存编译结果，重复执行时跳过编译阶段。
- **核心设计哲学**：围绕"小而全""零管理""多模式运行""兼容模式""纯 Java 可嵌入"五大理念展开。其中"小而全"通过手写 Parser（9300 行）、自定义序列化、自实现网络栈等零依赖策略实现；"零管理"通过自动创建、自动恢复、自动调优的设计达成。
- **设计决策关联网络**：纯 Java 零依赖是最根本的顶层决策。它驱动了手写 Parser、自定义序列化、自实现网络栈等一系列技术选择。分层接口隔离使 MVCC 存储引擎替换成为可能。而 MVCC 的无锁读取 + CAS（Compare-And-Swap，比较并交换原子操作）根引用设计是 OLTP 高并发性能的基础。

<!-- generated:deps -->

下表把第2章所在包的项目内包依赖与标准库/第三方导入分开列出：项目内依赖参与反向依赖与改动传播判断。外部导入只说明运行依赖；

| 包 | 项目内依赖（前 4） | 外部依赖（前 4，标准库/第三方） |
| --- | --- | --- |
| `org.h2.compress` | `org.h2` | — |
| `org.h2.jdbcx` | `org.h2` | — |
| `org.h2.server` | `org.h2`, `org.h2.jdbc` | — |
| `org.h2.mode` | `org.h2`, `org.h2.expression`, `org.h2.result`, `org.h2.server` | — |
| `org.h2.server.pg` | `org.h2` | — |
| `org.h2.jmx` | `org.h2` | — |
| `org.h2.security.auth.impl` | `org.h2.security`, `org.h2` | — |
<!-- /generated -->

## 1.5 常见误区

- **误区**：嵌入式模式与服务器模式跑的是两套引擎。并发与性能的差别来自内核实现不同。
  **为什么**：服务端收到连接后同样建一个本地会话——`TcpServerThread` 调 `Engine.createSession`（`TcpServerThread.java:177`），拿到的就是 `SessionLocal`（`Engine.java:229`）。
  差别全在客户端一侧：多一层 `SessionRemote` 与 `CommandRemote` 的传输代理（命令封装见第 4 章），加上网络往返与序列化。

- **误区**：看到 `FileStore` 就按包名认定它是持久化那一层，把 `org.h2.store.FileStore` 当成 MVStore 的文件层。
  **为什么**：树里有两个同名类：`org.h2.store.FileStore`（`store/FileStore.java:26`）是 H2 自己的文件抽象，
服务 LOB 与脚本/恢复的输出流（`value/lob/LobDataFile.java:14`、`tools/Recover.java:47`）；MVStore 的文件层是 `org.h2.mvstore.FileStore`（`mvstore/FileStore.java:60`）。
文件锁另在 `store/FileLock.java`。
  第 9 章讲持久化的坐标基本都在 `mvstore/` 下，混用一个会读到错的实现。

## 1.6 延伸思考

**1. 🟢★ H2 同时给出六组架构视图和八层分层模型，为什么需要两套视图而不是一套？分别对应哪类分析任务？**

> 提示：对照 §1.2 的两张图，注意聚合适的划分依据是「职责聚合」，八层模型的划分依据是「模块边界」；再想一个具体问题——分析一次 SQL 查询的跨层调用链时，你需要的是哪种粒度。
>
> 回顾：§1.2 的层间交互矩阵与 §1.3 的设计哲学对照。

**2. 🟢★ 跨层数据流的 16 个关键步骤中，编译期与执行期的分界在哪里？Prepared 缓存跳过的是哪一段，为什么这段可以跳过？**

> 提示：从「一次性开销」与「每行数据重复」这两个词入手，判断哪些步骤的结果只依赖 SQL 文本与元数据，因而不随参数变化。
>
> 回顾：§1.2 的跨层数据流小节 + §1.3 关于编译执行分离的论述。

**3. 🔵★★ 纯 Java 零依赖是本章最顶层的决策。它同时解释了手写 Parser、自定义序列化、自实现网络栈三个技术选择。请说明这三者的共同收益，以及放开依赖后最先失去的架构性质。**

> 提示：把「无第三方依赖」翻译成可检验的工程性质（部署单元、类加载冲突、启动路径），再看这三个选择各自替掉了哪个常见库。
>
> 回顾：§1.3 的设计决策关联网络 + §1.1 关于体积与部署形态的描述。

**4. 🟠★★★ 兼容模式允许 H2 接受其他数据库的方言，却不需要在 Java 内部做第二套执行引擎。这种「方言适配不穿透分层」的设计取舍，在扩展新方言时会带来哪两类代价？**

> 提示：从 Parser 与 Command 层的职责边界出发，思考语法差异、语义差异中哪一类无法在下沉层消化。
>
> 回顾：§1.1 的兼容模式说明 + §1.3 的分层接口隔离。

## 1.7 延展阅读

- H2 官方文档《Architecture》(`h2/src/docsrc/html/architecture.html`) — 官方架构分层说明与六组架构视图
- H2 官方文档《Features》(`h2/src/docsrc/html/features.html`) — 完整特性列表与连接模式说明
- 本书第2章《分层模块划分》 — 各层模块的职责边界和交互细节
- 本书第3章《核心包结构详解》 — 各包对应的类层次和设计模式

---

# 第2章 分层模块划分

> **本章导读**: 本章详细剖析 H2 的八层架构设计，从 JDBC 接入层、Server 服务层、Engine 引擎层、Command 命令层、Expression 表达式求值层、Table/Index 存储抽象层、MVStore 存储引擎层到 FileSystem 文件系统层，逐层分析各模块的职责边界、核心类设计和依赖关系。然后介绍 H2 中关键的设计模式应用，包括适配器模式、模板方法模式、策略模式等，最后总结各层之间的依赖约束机制。
> **前置知识**: 第1章《总体架构》（六组分层视图和八层模型概览）；熟悉 JDBC 和关系数据库基本概念。
> **章节要点**:
> - 掌握八层架构的逐层职责和核心类
> - 理解各层之间的依赖方向和交互方式
> - 熟悉 H2 中主要设计模式的实际应用
> - 了解层间依赖约束的保障机制
{{glossary_ref_chapter}}

<!-- generated:packages -->

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `org.h2.compress` | 7 | 918 | Lossless data compression classes. |
| `org.h2.jdbcx` | 8 | 1,491 | Implementation of the extended JDBC API (package {@code javax.sql}). |
| `org.h2` | 2 | 214 | Implementation of the JDBC driver. |
| `org.h2.server` | 5 | 1,383 | A TCP server. |
| `org.h2.mode` | 17 | 3,596 | Utility classes for compatibility with other database, for example MySQL. |
| `org.h2.server.pg` | 3 | 2,305 | PostgreSQL server implementation of this database. |
| `org.h2.jmx` | 4 | 438 | Implementation of the Java Management Extension (JMX) features. |
| `org.h2.security.auth.impl` | 6 | 366 | Authentication classes. |
<!-- /generated -->

## 2.1 八层架构详解

以下八层架构是依据 H2 源码包的职责边界和依赖关系划分的逻辑视图（如图 1-4 所示）。
八个子层按功能聚合为六个逻辑组：**接入层**（JDBC + Server）→ **引擎层** → **SQL 处理层**（Command + Expression）→ **存储抽象层**（Table + Index）→ **存储引擎层**（MVStore）→ **文件系统层**。其定义逻辑遵循"自顶向下、
接口隔离"原则：接入层封装外部访问协议 → 引擎层维护全局状态和生命周期 → SQL 处理层实现语言语义 → 存储抽象层定义数据访问接口 → 存储引擎层实现持久化 → 文件系统层屏蔽 I/O 细节。第3章的"五层模型"是从构建视角对源码包的聚合归类。两者是同一架构在不同粒度的描述——八层模型适用于本章的模块级分析。
五层模型适用于后续的代码包级追踪。

> **参考**: H2 官方文档《Architecture》(`h2/src/docsrc/html/architecture.html#top_down`)
> 从 JDBC 驱动到底层文件系统的分层概述与本文的五层/八层模型对照阅读。

### 2.1.1 接入层（Access Layer）

接入层封装了 H2 的所有外部访问入口。根据访问方式的不同，接入层包含两个子层：**JDBC 子层**负责嵌入式应用内的标准 JDBC 协议调用。**Server 子层**负责远程客户端的网络协议访问（TCP/PG/Web）。两个子层最终都委托给底层的 Engine 层执行 SQL。它们的区别仅在调用方式和通信路径。

#### JDBC 子层（org.h2.jdbc, org.h2.jdbcx）
JDBC 层是 H2 对标准 JDBC 接口的实现。它是用户与数据库交互的门面。该层实现了 `java.sql` 包中定义的 Connection、Statement、PreparedStatement、ResultSet 等核心接口。该层同时也包括 `javax.sql` 中定义的数据源和连接池接口。

> **参考**: H2 官方文档《Architecture》(`h2/src/docsrc/html/architecture.html#jdbc`)
> 简要说明了 JDBC 驱动实现所在的包：`org.h2.jdbc`, `org.h2.jdbcx`。

**实现架构**

```text
<!-- 围栏 ch1-2:JDBC-37f66a24 -->
┌─────────────────────────────────────────────────────────────┐
│              JDBC Layer                                     │
│                                                             │
│  JdbcConnection ─── 实现 java.sql.Connection                │
│  JdbcStatement   ─── 实现 java.sql.Statement                │
│  JdbcPreparedStatement ── PreparedStatement                 │
│  JdbcResultSet   ─── 实现 java.sql.ResultSet                │
│  JdbcCallableStatement ── CallableStatement                 │
│  JdbcDatabaseMetaData ── DatabaseMetaData                   │
│  JdbcSavepoint   ─── 实现 java.sql.Savepoint                │
│  JdbcBlob / JdbcClob / JdbcArray / JdbcSQLXML               │
│                                                             │
│  包: org.h2.jdbc.meta (DatabaseMeta*)                       │
│      org.h2.jdbcx (javax.sql 扩展)                          │
└─────────────────────────────────────────────────────────────┘
```

如图 2-1 所示，关键设计：非查询语句（如 INSERT）通过 `JdbcStatement.executeUpdate()` 调用 `SessionLocal.prepareCommand()` 获得 `CommandInterface` 实例执行；查询语句通过 `JdbcPreparedStatement.executeQuery()` 走相同路径。JDBC 层不包含任何 SQL 解析或执行逻辑——所有工作委托给下层。JdbcConnection 内部持有 SessionLocal 引用。它通过这个引用间接访问 Database 和各类引擎组件。

**图 2-1: JDBC 层入口类调用关系**

![图 2-1: JDBC 层入口类调用关系](assets/diagrams/fig-2-1.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-1 -->
<!-- 示意：一条连接的建立序列与关键引用（跨 Driver、Engine、Database、SessionLocal） -->
┌─────────────────────────────────────────────────────────────────┐
│                    JDBC 入口类调用链                            │
│                                                                 │
│  org.h2.Driver                                                  │
│     │  connect(String url, Properties info)                     │
│     │                                                           │
│     ├── Engine.openSession(ConnectionInfo)                      │
│     │      │                                                    │
│     │      ├── Database.createSession(connInfo)                 │
│     │      │      │                                             │
│     │      │      └── new SessionLocal(this, connInfo)          │
│     │      │                                                    │
│     │      └── return SessionLocal                              │
│     │                                                           │
│     ├── new JdbcConnection(sessionLocal)                        │
│     │                                                           │
│     └── return JdbcConnection (implements java.sql.Connection)  │
│                                                                 │
│  关键引用关系:                                                  │
│  JdbcConnection ────→ SessionLocal ────→ Database               │
│       │                    │                    │               │
│       │                    ├── prepareCommand() │               │
│       │                    ├── getUser()        ├── getSchema() │
│       │                    ├── getTransaction() ├── getStore()  │
│       │                    └── getLobSession()  └──getLockMode()│
│       │                                                         │
│       └── JdbcPreparedStatement ──── CommandInterface           │
│                                                                 │
│  源码参考:                                                      │
│  org/h2/jdbc/JdbcConnection.java    (约 1950 行)                │
│  org/h2/jdbc/JdbcStatement.java     (约 1500 行)                │
│  org/h2/jdbc/JdbcPreparedStatement.java (约 1650 行)            │
│  org/h2/jdbc/JdbcResultSet.java     (约 4300 行)                │
│  org/h2/jdbcx/JdbcDataSource.java   (约 400 行)                 │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-2 所示，`java.sql` 的标准接口与 H2 的 `Jdbc*` 实现类一一对上：每个接口下挂实现。方法统一委派给 SessionLocal。


**图 2-2: JDBC 层接口实现层次**

![图 2-2: JDBC 层接口实现层次](assets/diagrams/fig-2-2.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-2 -->
<!-- 示意：java.sql 标准接口与 org.h2.jdbc 实现类的对应及委派目标（java.sql 为 JDK 接口） -->
java.sql (标准接口)
  │
  ├── java.sql.Connection ──── JdbcConnection
  │       └── 方法委派: prepareStatement() → SessionLocal.prepareCommand()
  │                      commit() → SessionLocal.commit()
  │                      close() → SessionLocal.close()
  │
  ├── java.sql.Statement ──── JdbcStatement
  │       └── executeUpdate() → new CommandContainer → Prepared.update()
  │
  ├── java.sql.PreparedStatement ──── JdbcPreparedStatement (extends JdbcStatement)
  │       └── executeQuery() → Prepared.query() → LocalResult
  │
  ├── java.sql.ResultSet ──── JdbcResultSet
  │       └── next() → LocalResult.next() → Row.getValue()
  │
  ├── java.sql.DatabaseMetaData ──── JdbcDatabaseMetaData
  │       └── 查询 INFORMATION_SCHEMA 系统表
  │
  ├── java.sql.CallableStatement ──── JdbcCallableStatement
  │
  └── java.sql.Savepoint ──── JdbcSavepoint

javax.sql (扩展接口)
  │
  ├── javax.sql.DataSource ──── JdbcDataSource
  └── javax.sql.XADataSource ──── JdbcDataSource (支持 XA 事务)
```

JDBC 层的核心设计思路是**薄封装**：每个 Jdbc* 类都是对 SessionLocal 和 CommandInterface 的轻量包装，几乎没有任何业务逻辑。例如，`JdbcConnection.prepareStatement()` 大约只有 20 行代码。
核心逻辑是调用 `session.prepareCommand(sql)` 并包装返回的 `CommandInterface`。这种薄封装模式使 JDBC 层的测试较为简单——在嵌入式模式下测试 SQL，等价于在 JDBC 模式下测试同样的 SQL。

#### Server 子层（org.h2.server）
Server 层提供多协议的网络访问能力。这使得 H2 可以作为独立的数据库服务器运行。

> **注意**：客户端代理类 `SessionRemote` 实际位于 `org.h2.engine` 包（而非 `org.h2.server`）。它在 C/S 模式下作为 `SessionLocal` 的远程代理。它在 C/S 模式下通过网络传输协议读写请求及响应。

```text
<!-- 围栏 ch1-2:Server-4f93e4e3 -->
┌──────────────────────────────────────────────────┐
│            Server Layer                          │
│                                                  │
│  Service       ── 服务接口(init/start/stop)      │
│                                                  │
│  TcpServer     ── JDBC TCP 服务(协议H2)          │
│    TcpServerThread ── 每个连接一个线程处理       │
│                                                  │
│  PgServer      ── PostgreSQL 线协议兼容          │
│    PgServerThread ── PG 协议处理                 │
│                                                  │
│  WebServer     ── H2 Console Web 控制台          │
│    WebApp      ── Web 应用逻辑                   │
│    WebServlet  ── 嵌入 Servlet 容器的适配器      │
│    WebSession  ── 会话管理                       │
│    WebThread   ── HTTP 请求处理                  │
└──────────────────────────────────────────────────┘
```

如图 2-3 所示，`org.h2.tools.Server` 是默认启动入口类（`main()`）。它支持同时启动 TCP + PG + Web 三种服务。每个 `Service` 实例在独立的线程中运行。这些实例由 `Server` 统一管理生命周期。

**图 2-3: Server 层多协议架构**

![图 2-3: Server 层多协议架构](assets/diagrams/fig-2-3.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-3 -->
<!-- 示意：三种协议服务的启动与连接处理流程（跨 Server 与三个 ServerThread 类） -->
┌─────────────────────────────────────────────────────────────────┐
│              Server 层多协议架构                                │
│                                                                 │
│  org.h2.tools.Server.main()                                     │
│     │                                                           │
│     ① 解析命令行参数 (-tcp, -pg, -web, -tcpPort, ...)           │
│     ② 创建并启动各 Service 实例                                 │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                    Server                               │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │    │
│  │  │  TcpServer   │  │  PgServer    │  │  WebServer   │   │    │
│  │  │  port: 9092  │  │  port: 5435  │  │  port: 8082  │   │    │
│  │  │  protocol:H2 │  │  protocol:PG │  │ protocol:HTTP│   │    │
│  │  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘   │    │
│  │         │                 │                  │          │    │
│  │         └─── 每个 Service 在独立线程中运行 ───┘         │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                 │
│  连接处理流程 (以 TcpServer 为例):                              │
│                                                                 │
│  客户端连接 tcp://host:9092                                     │
│     │                                                           │
│  TcpServer.accept() → TcpServerThread(conn)                     │
│     │                                                           │
│     ① 创建 SessionRemote (客户端代理)                           │
│     ② 通过 TCP 协议发送握手包                                   │
│     ③ 服务器端: 创建 SessionLocal                               │
│     ④ 客户端 → TCP 传输 → 服务器 → SessionLocal → Database      │
│                                                                 │
│  TcpServerThread.run() (每个连接一个线程):                      │
│     │                                                           │
│     loop:                                                       │
│       ① transfer.readInt() → 读取客户端请求                     │
│       ② process() → 调用 SessionLocal / Command                 │
│       ③ transfer.writeValue() → 发送结果回客户端                │
│                                                                 │
│  PgServer 处理流程:                                             │
│     │                                                           │
│    ① 解析 PostgreSQL 线协议报文                                 │
│    ② 映射 PG 数据类型 ↔ H2 Value 类型                           │
│    ③ 映射 PG 系统函数 ↔ H2 内置函数                             │
│    ④ 通过 SessionLocal 执行 SQL                                 │
│    ⑤ 将结果编码为 PG 协议格式返回                               │
│                                                                 │
│  WebServer 处理流程:                                            │
│     │                                                           │
│    ① HTTP GET / → 返回 H2 Console 页面 (HTML+JS)                │
│    ② HTTP POST /login → 验证 JDBC URL + 用户密码                │
│    ③ AJAX POST /query → 执行 SQL 并返回 JSON                    │
│    ④ 通过 SessionLocal 执行 SQL → WebApp 格式化                 │
│                                                                 │
│  源码参考:                                                      │
│  org/h2/server/TcpServer.java      (约 500 行)                  │
│  org/h2/server/TcpServerThread.java(约 750 行)                  │
│  org/h2/server/pg/PgServer.java      (约 500 行)                │
│  org/h2/server/pg/PgServerThread.java (约 1400 行)              │
│  org/h2/server/web/WebServer.java      (约 1000 行)             │
│  org/h2/server/web/WebApp.java         (约 1850 行)             │
│  org/h2/tools/Server.java          (约 800 行)                  │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-4 所示，Service 接口与它的一串实现类。`init`/`start`/`stop` 三个钩子决定了组件生命周期的挂载点。


**图 2-4: Service 接口与实现层次**

![图 2-4: Service 接口与实现层次](assets/diagrams/fig-2-4.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-4 -->
<!-- 示意：Service 接口的方法面与 TCP、PG、HTTP 三种协议服务（示意画法，不渲染单一源码声明） -->
Service (接口)
  │  init(String[] args)
  │  start()
  │  stop()
  │  isRunning()
  │  getURL()
  │  getPort()
  │
  ├── TcpServer (H2 原生 TCP 协议)
  │     │  服务: jdbc:h2:tcp://host:port/dbname
  │     │  性能: 约等于嵌入式模式 (协议开销极小)
  │     │
  │     ├── 启动: ServerSocket.bind(port) + accept loop
  │     ├── 连接: TcpServerThread (每个连接独立线程)
  │     ├── 认证: 用户名 + 密码 SHA-256 验证
  │     └── 协议: H2 自定义 TCP 协议 (紧凑二进制)
  │
  ├── PgServer (PostgreSQL 协议兼容)
  │     │  服务: psql -h host -p 5435 -U user dbname
  │     │  兼容性: 支持 psql、pgAdmin、JDBC(PG驱动)
  │     │
  │     ├── 启动: ServerSocket.bind(port) + accept loop
  │     ├── 连接: PgServerThread (每个连接独立线程)
  │     ├── 协议: PostgreSQL v3 线协议
  │     │     ├── StartupMessage → Authentication
  │     │     ├── Query → RowDescription + DataRow
  │     │     └── Parse/Bind/Execute → 扩展查询协议
  │     └── 限制: 不支持 PG 复制协议和 LISTEN/NOTIFY
  │
  └── WebServer (HTTP Console)
        │  服务: http://host:port (浏览器管理界面)
        │  功能: SQL 编辑器、表浏览、数据导出、性能监控
        │
        ├── 启动: ServerSocket.bind(port) + accept loop
        ├── 请求: 简单的 HTTP 解析器 (自实现, 无 Servlet 容器)
        ├── 页面: WebApp 动态生成 HTML (内嵌 CSS/JS)
        └── 工具: 表数据编辑、SQL 历史、自动补全
```

Server 层将所有网络协议统一到 `Service` 接口下。这使得生命周期得到一致性管理。所有服务器在接收到请求后，最终都在本地创建 `SessionLocal` 实例。这些实例走与嵌入式模式完全相同的引擎路径。这使得服务器模式几乎没有额外的性能开销——协议转换是主要的开销来源。核心的 SQL 执行路径完全一致。

### 2.1.2 Engine 层（org.h2.engine）
Engine 层是 H2 的核心中枢。它管理数据库生命周期、会话、权限和元数据。它是整个系统中职责最重的层，也是体量最大的层之一。

```text
<!-- 围栏 ch1-2:Engine-d791030d -->
┌───────────────────────────────────────────────┐
│              Engine Layer                     │
│                                               │
│  Engine        ── 全局单例，管理 Database 映射│
│  Database      ── 核心类(5000+行)：Schema/    │
│                     Table/Index/Session 管理  │
│  SessionLocal  ── 会话级状态：事务、锁、临时表│
│  DbObject      ── 所有数据库对象的基类接口    │
│  Mode          ── 兼容模式(Oracle/MySQL/PG等) │
│  User / Role / Right ── 权限模型              │
│  ConnectionInfo ── 连接参数解析               │
│  CastDataProvider ── 类型转换与比较的回调接口 │
│  DbSettings / SysProperties ── 配置管理       │
└───────────────────────────────────────────────┘
```

`Engine` 是一个 `final class`。它持有 `HashMap<String, DatabaseHolder>` 作为全局数据库注册表。当收到连接请求时，`Engine.openSession()` 负责创建或复用 `Database` 实例。此时，
它再分配 `SessionLocal`。`Engine` 类本身极为精简（约 411 行）。其职责仅限于数据库实例的创建和查找。

单例的写法就是这一个静态字段加一个静态初始块：

```java
// Engine.java:28-45
/**
 * The engine contains a map of all open databases.
 * It is also responsible for opening and creating new databases.
 * This is a singleton class.
 */
public final class Engine {

    private static final Map<String, DatabaseHolder> DATABASES = new HashMap<>();

    private static volatile long WRONG_PASSWORD_DELAY = SysProperties.DELAY_WRONG_PASSWORD_MIN;

    private static boolean JMX;

    static {
        if (SysProperties.THREAD_DEADLOCK_DETECTOR) {
            ThreadDeadlockDetector.init();
        }
    }
```

`DATABASES` 是唯一的全局状态，`private` 且 `final`。外部只能通过 `Engine` 的静态方法到达它。

`Database` 是 H2 中体量最大的类（2520 行）。职责包括：Schema 和元数据管理、表/索引/约束创建、系统表维护、Session 调度、锁管理、
日志和恢复控制。`Database` 持有一个 `ConcurrentHashMap<String, Schema>` 用于快速查找 Schema 对象。它同时维护系统表的集合（`ArrayList<Table>`）。

如图 2-5 所示，入口流程：`Driver.connect() -> JdbcConnection -> Engine.openSession() -> Database.createSession() -> SessionLocal`

> **参考**: H2 官方文档《Architecture》(`h2/src/docsrc/html/architecture.html#connection`)
> 列出了 Session 相关的核心类及其职责。

**图 2-5: Engine 层对象生命周期**

![图 2-5: Engine 层对象生命周期](assets/diagrams/fig-2-5.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-5 -->
<!-- 示意：Engine 层对象的创建与销毁顺序（跨 Driver、Engine、Database、SessionLocal） -->
┌─────────────────────────────────────────────────────────────────┐
│                  Engine 层对象生命周期                          │
│                                                                 │
│  JVM 启动                                                       │
│     │                                                           │
│     ① 首次 connect()                                            │
│     │                                                           │
│     ▼                                                           │
│  Driver.connect(url)                                            │
│     │                                                           │
│     ② Engine.openSession(connInfo)                              │
│     │                                                           │
│     ├── ③ Engine 查找 databaseName→Database 映射                │
│     │     │                                                     │
│     │     ├── 未找到: new Database(connInfo)                    │
│     │     │      │                                              │
│     │     │      ├── ④ 创建 MVStore (FileStore.open)            │
│     │     │      ├── ⑤ 恢复/初始化系统表                        │
│     │     │      ├── ⑥ 初始化 Schema/User/Role                  │
│     │     │      └── ⑦ 注册到 Engine.DATABASES                  │
│     │     │                                                     │
│     │     └── 已找到: 复用现有 Database                         │
│     │                                                           │
│     ⑧ new SessionLocal(database, connInfo)                      │
│     │     │                                                     │
│     │     ├── 分配 sessionId (递增计数器)                       │
│     │     ├── 初始化 Transaction (mvstore.tx)                   │
│     │     └── 注册到 Database.userSessions                      │
│     │                                                           │
│     ⑨ new JdbcConnection(session) → return                      │
│                                                                 │
│  Session 关闭                                                   │
│     │                                                           │
│     ├── SessionLocal.close()                                    │
│     │     ├── 提交/回滚未完成的事务                             │
│     │     ├── 释放锁集合                                        │
│     │     └── 从 Database.userSessions 移除                     │
│     │                                                           │
│     └── Database.dispose() (最后一个 Session 关闭时)            │
│           ├── MVStore.close() (flush + checkpoint)              │
│           ├── 关闭 FileStore                                    │
│           └── 从 Engine.DATABASES 移除                          │
│                                                                 │
│  源码参考:                                                      │
│  org/h2/engine/Engine.java        (约 411 行)                   │
│  org/h2/engine/Database.java      (2520 行)                     │
│  org/h2/engine/SessionLocal.java  (约 2150 行)                  │
│  org/h2/engine/ConnectionInfo.java(约 750 行)                   │
│  org/h2/engine/Mode.java          (约 800 行)                   │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-6 所示，Engine 这一层的类结构。Engine 单例用它持有的 `DATABASES`（`HashMap<String, DatabaseHolder>`）登记每个打开的数据库。`openSession` 是打开数据库的入口。


**图 2-6: Engine 层类层次结构**

![图 2-6: Engine 层类层次结构](assets/diagrams/fig-2-6.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-6 -->
<!-- 示意：Engine、Database、SessionLocal、DbObject 的成员与继承（跨四个文件，名字取自本树声明） -->
Engine (final, 全局单例)                      org/h2/engine/Engine.java:33
  │  static: DATABASES (Map<String, DatabaseHolder>)   :35
  │
  ├── openSession(ConnectionInfo) → SessionLocal       :242
  │
  └── close(String name)                               :357

Database (final, 核心上帝对象)                org/h2/engine/Database.java:98
  │  fields: usersAndRoles, settings, schemas, rights, comments   :138-142
  │          userSessions, mainSchema (Schema)                    :146-151
  │          store (Store)                                        :208
  │
  ├── createSession(User, NetworkConnectionInfo) → SessionLocal   :1066
  ├── getSchema(String) → Schema                       :1613
  ├── getStore() → Store (MVStore 桥接)                :441
  ├── unlockMeta(SessionLocal)                         :824
  └── close() (checkpoint + 清理)

SessionLocal (final, extends Session)          org/h2/engine/SessionLocal.java:77
  │  fields: locks (ArrayList<Table>), updates, autoCommit   :151-153
  │          localTempTables (HashMap<String, Table>)        :162
  │          currentCommand                                  :167
  │          queryCache (SmallLRUCache<String, Command>)     :190
  │
  ├── prepareCommand(sql) → CommandInterface           :590
  ├── commit(boolean ddl) / rollback()                 :716 / :854
  ├── registerTableAsLocked(Table) / unlock(Table)     :983 / :1019
  └── getTransaction() → Transaction                   :1670

DbObject (抽象类)  ←── SchemaObject (抽象)       org/h2/engine/DbObject.java:20
  │  getCreateSQL() / getChildren()
  │
  ├── Schema (命名空间容器)
  ├── User / Role / Right (权限对象)
  ├── Table / Index / Constraint (存储对象)
  ├── Sequence / Synonym / Trigger
  └── Aggregate / Function / Constant
```

`SessionLocal` 是 SQL 执行的直接上下文。它为每个 JDBC Connection 维护一个独立的事务状态、
锁集合和本地临时表。在嵌入式模式下，`SessionLocal` 直接持有 Database 引用并在当前线程中执行；在 C/S 模式下，`SessionLocal` 在服务器端创建。在 C/S 模式下，`SessionRemote` 是其在客户端的代理。

### 2.1.3 Command 层（org.h2.command）
Command 层负责 SQL 解析、预处理和执行调度。这是从 SQL 文本到可执行对象的关键转换层。

```text
<!-- 围栏 ch1-2:Command-cd37fc2c -->
┌───────────────────────────────────────────────────┐
│              Command Layer                        │
│                                                   │
│  Parser        ── SQL 解析器(9300+行)             │
│  CommandInterface ── 命令接口 (executeQuery/      │
│                      executeUpdate)               │
│  Command       ── 服务器端命令抽象基类            │
│  Prepared      ── 预处理语句抽象基类              │
│                                                   │
│  dml/          ── DML 实现                        │
│    Select      ── SELECT 查询                     │
│    Insert      ── INSERT 语句                     │
│    Update      ── UPDATE 语句                     │
│    Delete      ── DELETE 语句                     │
│    Merge       ── MERGE 语句                      │
│                                                   │
│  ddl/          ── DDL 实现                        │
│    CreateTable / DropTable / AlterTable           │
│    CreateIndex / CreateView / CreateSchema  ...   │
│                                                   │
│  query/        ── 查询优化                        │
│    Optimizer   ── 基于代价的优化器                │
│    SelectUnion ── UNION/INTERSECT/EXCEPT          │
└───────────────────────────────────────────────────┘
```

`Parser` 约 9300 行，是最大的单体类（`org/h2/command/Parser.java`）。Parser 采用手写递归下降解析器（无解析器生成器）解析 SQL 文本；这条解析链路是指把 SQL 文本转成可执行语句的固定流程。
解析产物是第4章的 `Prepared` 子类（`Select`、`Insert` 等，DDL 的 `CreateTable` 见第7章）。`CommandContainer` 包装了 `Prepared`，实现了 `CommandInterface`；解析器没有使用任何外部库。
甚至没有使用 `java.util.regex`——所有词法分析都是逐字符进行的。

如图 2-7 所示，`Prepared.update()` 和 `Prepared.query()` 模板方法定义了执行生命周期：锁获取 → 权限检查 → 执行 → 提交/回滚（`org/h2/command/Prepared.java:367`）。`Prepared` 类及其子类的继承层次构成了 H2 中 SQL 语句的完整语义模型。

**图 2-7: Parser 解析流程与 SQL 语法树**

![图 2-7: Parser 解析流程与 SQL 语法树](assets/diagrams/fig-2-7.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-7 -->
<!-- 示意：一条 INSERT 的解析步骤与 Prepared 的执行阶段（跨 Parser、Insert、Prepared） -->
┌─────────────────────────────────────────────────────────────────┐
│                  Parser 递归下降解析流程                        │
│                                                                 │
│  SQL 文本: INSERT INTO t (a, b) VALUES (1, 'x')                 │
│                                                                 │
│  Tokenizer.tokenize()                                           │
│     │  识别关键字: INSERT, INTO, t, (, a, ,, b, ), VALUES...    │
│     ▼                                                           │
│  Parser.parse()                                                 │
│     │                                                           │
│     ├── Parser.parsePrepared()                                  │
│     │     │                                                     │
│     │     ├── 匹配 INSERT 关键字                                │
│     │     │     │                                               │
│     │     │     ├── parseInsert()                               │
│     │     │     │     │                                         │
│     │     │     │     ├── readTableOrView() → tableName         │
│     │     │     │     ├── parseColumnList() → columnList        │
│     │     │     │     ├── parseValuesForCommand() → rows        │
│     │     │     │     └── new Insert(session) → return          │
│     │     │     │                                               │
│     │     │     └── return Insert extends Prepared              │
│     │     │                                                     │
│     │     ├── 匹配 SELECT → parseSelect() → Select              │
│     │     ├── 匹配 CREATE → parseCreate() → CreateTable/Index   │
│     │     ├── 匹配 ALTER  → parseAlter() → AlterTable/...       │
│     │     └── 其他: UPDATE/DELETE/MERGE/CALL/...                │
│     │                                                           │
│  Prepared 对象的执行生命周期:                                   │
│                                                                 │
│  Prepared.update() (模板方法)                                   │
│     │                                                           │
│     ① lock() → 获取需要的锁                                     │
│     ② checkRights() → 权限检查                                  │
│     ③ update() → 子类实现具体逻辑                               │
│     ④ 提交/回滚                                                 │
│     ⑤ unlock() → 释放锁                                         │
│                                                                 │
│  关键解析器方法 (Parser 类, 9300+ 行):                          │
│    parsePrepared()     ── 语句分派入口                          │
│    parseSelect()       ── SELECT (~1000 行)                     │
│    parseInsert()       ── INSERT                                │
│    parseCreate()       ── CREATE TABLE / INDEX / VIEW /...      │
│    parseAlterTable()   ── ALTER TABLE                           │
│    parseExpression()   ── 表达式解析                            │
│    readCondition()     ── WHERE 条件                            │
│    parseDataType()     ── 列类型定义                            │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-8 所示，CommandInterface 的契约与 CommandContainer 的实现关系。查询与更新两条执行路径都从这里分叉。


**图 2-8: Command 层类继承层次**

![图 2-8: Command 层类继承层次](assets/diagrams/fig-2-8.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-8 -->
<!-- 示意：CommandInterface 的实现类与 Prepared 的继承层次（跨多个命令类） -->
CommandInterface (接口)
  │  executeQuery() / executeUpdate() / getMetaData() / close()
  │
  ├── CommandContainer
  │      │  包装 Prepared, 支持重编译
  │      └── prepared: Prepared
  │
  └── CommandRemote (C/S 模式下远程命令代理)

Prepared (抽象基类)
  │  query() / update() / isQuery() / checkRights()
  │  fields: session, command, sql, masks...
  │
  ├── Select (2000+ 行)       ── SELECT 查询
  ├── SelectUnion             ── UNION / INTERSECT / EXCEPT
  ├── Insert                  ── INSERT 语句
  ├── Update                  ── UPDATE 语句
  ├── Delete                  ── DELETE 语句
  ├── Merge                   ── MERGE 语句
  ├── MergeUsing              ── MERGE USING
  ├── Explain                 ── EXPLAIN PLAN
  ├── Set                     ── SET 语句
  ├── TransactionCommand      ── COMMIT / ROLLBACK / SAVEPOINT
  ├── Call                    ── CALL 语句
  ├── ExecuteImmediate        ── EXECUTE IMMEDIATE (动态 SQL)
  │
  ├── CreateTable             ── CREATE TABLE
  ├── CreateIndex             ── CREATE INDEX
  ├── CreateView              ── CREATE VIEW
  ├── CreateSchema            ── CREATE SCHEMA
  ├── CreateSequence          ── CREATE SEQUENCE
  ├── CreateTrigger           ── CREATE TRIGGER
  ├── CreateUser              ── CREATE USER
  ├── CreateRole              ── CREATE ROLE
  │
  ├── AlterTable              ── ALTER TABLE
  ├── AlterTableAddConstraint ── ALTER TABLE ADD CONSTRAINT
  ├── AlterIndexRename        ── ALTER INDEX RENAME
  │
  ├── DropTable               ── DROP TABLE
  ├── DropIndex               ── DROP INDEX
  ├── DropView                ── DROP VIEW
  │
  ├── GrantRevoke             ── GRANT / REVOKE
  ├── Analyze                 ── ANALYZE (统计信息收集)
  ├── TruncateTable           ── TRUNCATE TABLE
  └── SetComment              ── COMMENT ON
```

H2 的 Parser 设计特色之一是**无需任何解析器生成器**。所有解析逻辑手写在 Java 代码中，这使得代码完全可控且易于调试。每个 SQL 语法结构对应一个独立的 `parseXxx()` 方法。方法内部通过 `readXXXX()` 系列工具方法读取 token 并构建对应的 `Prepared` 子类。
这种手写方式的缺点是代码量大（9300+ 行）。但优点是灵活性极高——任何 SQL 扩展只需要在一个地方添加解析逻辑即可。

### 2.1.4 Expression 层（org.h2.expression）
表达式层负责 SQL 表达式求值。求值包括运算、函数、条件、聚合和窗口函数。这是 H2 中类层次最丰富、多态运用最深入的一层。

```text
<!-- 围栏 ch1-2:Expression-19f44321 -->
┌──────────────────────────────────────────────────┐
│            Expression Layer                      │
│                                                  │
│  Expression    ── 表达式抽象基类                 │
│    ValueExpression ── 常量值                     │
│    ExpressionColumn ── 列引用                    │
│    Parameter    ── ? 参数占位符                  │
│    BinaryOperation ── 二元运算(+ - * /)          │
│    UnaryOperation  ── 一元运算(NOT, -)           │
│    CastSpecification ── CAST 类型转换            │
│                                                  │
│  condition/    ── 条件表达式                     │
│    Comparison  ── =, <>, <, > 等比较             │
│    ConditionIn ── IN 谓词                        │
│    BetweenPredicate ── BETWEEN                   │
│    CompareLike ── LIKE 模式匹配                  │
│    ConditionAndOr/N ── AND/OR 逻辑               │
│                                                  │
│  function/     ── 内置函数                       │
│    BuiltinFunctions ── 函数注册中心              │
│    BitFunction / ConcatFunction / ...            │
│                                                  │
│  aggregate/    ── 聚合函数                       │
│    Aggregate   ── COUNT/SUM/AVG/MIN/MAX          │
│    AggregateData* ── 各聚合的数据收集器          │
│                                                  │
│  analysis/     ── 窗口函数                       │
│    DataAnalysisOperation ── 分析函数基类         │
│    WindowFunction ── ROW_NUMBER/RANK/DENSE_RANK等│
│    Window / WindowFrame ── 窗口定义              │
└──────────────────────────────────────────────────┘
```

`Expression` 实现了 `HasSQL` 和 `Typed` 接口（`org/h2/expression/Expression.java:28`）。它通过 `getValue(SessionLocal)` 执行求值。其子类体系按运算类型分为一元（`Operation1`）、二元（`Operation2`）、
N元（`OperationN`）及特殊节点（`Subquery`、`SearchedCase`等）。Expression 的求值采用经典的**组合模式**：每个表达式节点递归调用子节点的 `getValue()` 方法。求值因此自底向上完成。

如图 2-9 所示，
条件表达式使用第7章的 `ConditionAndOrN` 支持多个条件 AND/OR 的短路求值。聚合函数通过 `AbstractAggregate` 统一管理分组逻辑：Aggregate 是聚合函数实现的共同基类。窗口函数在 `DataAnalysisOperation` 基类中实现了通用的窗口帧计算框架。

**图 2-9: Expression 核心接口与三层求值流程**

![图 2-9: Expression 核心接口与三层求值流程](assets/diagrams/fig-2-9.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-9 -->
<!-- 示意：Expression 的列绑定、优化、求值三层契约与一棵示例表达式树（Alice、30 为示例值） -->
┌─────────────────────────────────────────────────────────────────┐
│              Expression 三层接口与方法契约                      │
│                                                                 │
│  Expression (抽象基类)                                          │
│                                                                 │
│  第1层: 列绑定 (编译期, 一次调用)                               │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  mapColumns(ColumnResolver, int, int)                     │  │
│  │    将 SQL 中的列名引用绑定到实际的 Column 对象            │  │
│  │    例如: t.name → Column(name, table=t, index=2)          │  │
│  └───────────────────────────────────────────────────────────┘  │
│         │                                                       │
│         ▼                                                       │
│  第2层: 优化 (编译期, 一次调用)                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  optimize(SessionLocal) → Expression                      │  │
│  │    常量折叠: 1+1 → ValueExpression(2)                     │  │
│  │    类型推导: 确定表达式结果的数据类型和精度               │  │
│  │    子查询优化: 将子查询展开为 JOIN 等                     │  │
│  └───────────────────────────────────────────────────────────┘  │
│         │                                                       │
│         ▼                                                       │
│  第3层: 求值 (运行期, 每行调用)                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  getValue(SessionLocal) → Value                           │  │
│  │    递归求值: BinaryOperation.getValue() =                 │  │
│  │      left.getValue() + right.getValue()                   │  │
│  │    结果是不可变的 Value 子类实例                          │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  示例: SELECT t.name || ' (' || t.age || ')' FROM t             │
│                                                                 │
│  解析后的表达式树:                                              │
│                                                                 │
│  ConcatFunction                                                 │
│     ├── ConcatFunction                                          │
│     │     ├── ConcatFunction                                    │
│     │     │     ├── ExpressionColumn(t.name)                    │
│     │     │     └── ValueExpression(' (')                       │
│     │     └── ExpressionColumn(t.age)                           │
│     └── ValueExpression(')')                                    │
│                                                                 │
│  getValue() 执行顺序:                                           │
│    ExpressionColumn(t.name).getValue() = "Alice"                │
│    ValueExpression(' (').getValue()  = " ("                     │
│    ConcatFunction.getValue()         = "Alice ("                │
│    ExpressionColumn(t.age).getValue()= 30 → "30"                │
│    ConcatFunction.getValue()         = "Alice (30"              │
│    ValueExpression(')').getValue()   = ")"                      │
│    ConcatFunction.getValue()         = "Alice (30)"             │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-10 所示，Expression 的继承树：一元、二元两个运算基类之下才是具体的运算符实现。


**图 2-10: Expression 完整类继承层次**

![图 2-10: Expression 完整类继承层次](assets/diagrams/fig-2-10.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-10 -->
<!-- 示意：Expression 之下的运算、函数、分析函数三条分支（跨数十个文件） -->
Expression (抽象基类)
  │  implements HasSQL, Typed
  │
  ├── Operation1 (一元运算基类)
  │     ├── UnaryOperation        ── 负号(-), NOT
  │     ├── TableFunction         ── TABLE(...) 表值函数
  │     └── ...
  │
  ├── Operation2 (二元运算基类)
  │     ├── BinaryOperation      ── +, -, *, /, %
  │     ├── CompareLike          ── LIKE/REGEXP
  │     ├── BetweenPredicate     ── BETWEEN
  │     └── ...
  │
  ├── OperationN (N元运算基类)
  │     ├── ConditionAndOrN      ── AND / OR (短路求值)
  │     ├── ConditionIn          ── IN 谓词
  │     └── Case                ── CASE WHEN ... THEN ... END
  │
  ├── ValueExpression (叶子节点)
  │     └── 常量值, 如 NULL / 1 / 'text'
  │
  ├── ExpressionColumn (叶子节点)
  │     └── 列引用: t.column_name
  │
  ├── Parameter (叶子节点)
  │     └── ? 占位符, 执行时由 setValue() 赋值
  │
  ├── Function (函数基类)
  │     ├── BuiltinFunctions     ── 所有内置函数的注册入口
  │     ├── CastSpecification    ── CAST / CONVERT
  │     ├── StringFunction       ── 字符串函数
  │     ├── DateTimeFunction     ── 日期时间函数
  │     ├── MathFunction         ── 数学函数
  │     └── ...
  │
  └── DataAnalysisOperation (分析函数基类)
        │
        ├── AbstractAggregate (聚合基类)
        │     ├── Aggregate            ── COUNT / SUM / AVG / MIN / MAX
        │     └── AggregateData*       ── 各聚合的中间数据收集器
        │
        ├── WindowFunction       ── 全部窗口函数共用一个类
        │     │  type: WindowFunctionType (枚举)
        │     │  ROW_NUMBER / RANK / DENSE_RANK / PERCENT_RANK / CUME_DIST
        │     │  NTILE / LEAD / LAG / FIRST_VALUE / LAST_VALUE / NTH_VALUE / RATIO_TO_REPORT
        │     │  (WindowFunction.java:29, WindowFunctionType.java:11)
        │     └── args: Expression[]
        │
        └── Window / WindowFrame ── 窗口帧定义
```

表达式系统的设计核心是 `Expression` 的三层接口契约：`mapColumns()` 在编译期绑定列引用。`optimize()` 执行常量折叠和类型推导。`getValue()` 在运行期递归求值。这一清晰的阶段划分使表达式树可以被独立优化。优化过程无需关心上下文的执行环境。
组合模式的应用使表达式求值代码保持精炼——每个运算符只需要关注自己的直接子节点。无需了解整个树的拓扑结构。

### 2.1.5 Table / Index 层（org.h2.table, org.h2.index）
这是存储核心抽象层：Page 定义统一接口规范表和索引。PageStore 是 v1.x 的那套实现，两者一起屏蔽底层存储引擎差异。该层是 H2 分层架构中最关键的抽象层——正是这一层使 v1.x PageStore 到 v2.x MVStore 的迁移成为可能。

```text
<!-- 围栏 ch1-2:Table-1179e2fe -->
┌──────────────────────────────────────────────────┐
│        Table / Index Layer                       │
│                                                  │
│  Table         ── 表抽象基类                     │
│    TableBase   ── 表基类                         │
│      MVTable   ── MVStore 表实现                 │
│    TableView   ── 视图                           │
│    TableLink   ── 链接表(跨数据库访问)           │
│    InformationSchemaTable ── 系统信息表          │
│  Column        ── 列定义                         │
│  ColumnResolver ── 列名解析接口                  │
│  TableFilter   ── 表扫描过滤器(WHERE条件绑定)    │
│  Plan          ── 查询计划                       │
│  PlanItem      ── 计划项(索引+代价估算)          │
│                                                  │
│  Index         ── 索引抽象基类                   │
│    MVPrimaryIndex   ── 主键索引(MVStore B-Tree)  │
│    MVSecondaryIndex ── 二级索引(MVStore B-Tree)  │
│    MVSpatialIndex   ── 空间索引(R-Tree)          │
│    MetaIndex / LinkedIndex / ...                 │
│  Cursor        ── 索引遍历游标接口               │
│  IndexType     ── 索引类型(主键/唯一/全文/空间)  │
└──────────────────────────────────────────────────┘
```

如图 2-11 所示，`Table` 和 `Index` 都继承自 `SchemaObject`（`DbObject` 的子类）。`MVTable` 是 MVStore 引擎下的表实现（`org/h2/mvstore/db/MVTable.java:114`）。
内部持有一个 `MVPrimaryIndex` 作为聚集索引（数据即索引），以及多个 `MVSecondaryIndex` 作为二级索引。`TableFilter` 是查询执行时的核心组件（`org/h2/table/TableFilter.java`）。它绑定了一个表和一个索引，
封装了 `WHERE` 条件的下推和行数据的逐行读取。`Plan` 则组合了多个 `PlanItem`。每个 `PlanItem` 对应一个 `TableFilter` 及其选中的 `Index` 和代价估算。

**图 2-11: Table 类完整继承层次**

![图 2-11: Table 类完整继承层次](assets/diagrams/fig-2-11.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-11 -->
<!-- 示意：Table 与 Index 两条继承链，以及每个实现的存储归属（示意画法，不渲染单一源码声明） -->
  │
  ├── Table (抽象基类)
  │     │  fields: schema, id, name, columns, createSQL
  │     │  abstract: addRow(), removeRow(), getRowCount(), getIndexes()
  │     │
  │     ├── TableBase (存储表基类)
  │     │     │
  │     │     └── MVTable (MVCC 存储表实现, 位于 mvstore.db)
  │     │           │  基于 TransactionMap 的行存储
  │     │           │  支持行级锁和 MVCC 可见性检测
  │     │           │
  │     │           ├── primaryIndex: MVPrimaryIndex
  │     │           └── indexes: List<Index                         >
  │     │
  │     ├── TableView (SQL 视图)
  │     │     │  包装一个 Select 查询对象
  │     │     │  查询时展开为子查询
  │     │     │
  │     │     └── query: Select (视图定义的缓存)
  │     │
  │     ├── MetaTable (INFORMATION_SCHEMA 系统表)
  │     │     │  只读, 元数据通过查询 Database 的 schema/table/user 生成
  │     │     │
  │     │     └── 约 40+ 个系统视图: TABLES, COLUMNS, INDEXES...
  │     │
  │     ├── DerivedTable (派生表, FROM 子句中的子查询)
  │     │
  │     ├── CTE (公用表表达式, WITH 子句)
  │     │
  │     ├── FunctionTable (表值函数结果)
  │     │
  │     ├── DualTable (虚拟表, 用于 SELECT 1+1)
  │     │
  │     └── TableLink (链接表, 跨数据库访问)
  │           │  通过 JDBC 连接远程数据库
  │           └── 支持: H2 / MySQL / PostgreSQL / Oracle 等
  │
  ├── Index (抽象基类)
  │     │  fields: table, id, name, indexType, columns
  │     │  abstract: find(), next(), getRowCount()
  │     │
  │     ├── MVPrimaryIndex (主键索引, 位于 mvstore.db)
  │     │     │  TransactionMap<Long, Row>  (行 ID → 行数据)
  │     │     └── 聚集索引: 行数据直接存储在索引的 value 中
  │     │
  │     ├── MVSecondaryIndex (二级索引, 位于 mvstore.db)
  │     │     │  TransactionMap<Value, Long> (索引键 → 主键)
  │     │     └── 非聚集: 需通过主键回表获取完整行
  │     │
  │     ├── MVSpatialIndex (空间索引, 位于 mvstore.db)
  │     │     │  基于 MVRTreeMap 实现
  │     │     └── 支持: 包含、相交、距离查询
  │     │
  │     ├── MetaIndex (系统表索引)
  │     ├── LinkedIndex (链接表索引)
  │     └── MVDelegateIndex (委托索引, 主键由独立索引承担)
  │
  ├── Column (列定义)
  │     └── name, type, nullable, default, precision, scale, collation
  │
  ├── IndexType (索引类型描述)
  │     └── primaryKey, unique, spatial, hash, scan
  │
  ├── IndexCondition (索引谓词)
  │     └── EQUALITY, RANGE, SPATIAL 等类型
  │
  ├── TableFilter (查询执行核心)
  │     │  绑定表 + 索引 + WHERE 条件
  │     │
  │     ├── getBestPlanItem(SessionLocal) → 索引选择和代价估算
  │     ├── next() → 逐行遍历
  │     └── getTable() / getIndex() / setPlanItem()
  │
  ├── IndexCursor (游标, 维护当前扫描位置)
  │
  ├── Cursor (行迭代接口)
  │     └── next() / get()
  │
  └── Plan / PlanItem (查询计划)
        Plan: 多个 PlanItem 的集合
        PlanItem: tableFilter + index + cost
```

如图 2-12 所示，`TableFilter.getBestPlanItem()` 的判定流程：条件与索引逐条比对。代价最低的那条胜出。


**图 2-12: Index 条件匹配与索引选择流程**

![图 2-12: Index 条件匹配与索引选择流程](assets/diagrams/fig-2-12.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-12 -->
<!-- 示意：示例表 t 上三个索引的代价比较与索引选择（表名 t、索引名 IDX_B/IDX_C、行数为示例） -->
┌─────────────────────────────────────────────────────────────────┐
│                  TableFilter.getBestPlanItem() 流程             │
│                                                                 │
│  SQL: SELECT * FROM t WHERE a = 10 AND b > 5 ORDER BY c         │
│                                                                 │
│  TableFilter.getBestPlanItem(session)                           │
│     │                                                           │
│     ① 获取表的所有索引                                          │
│     │  table.getIndexes() → [PRIMARY(a), IDX_B(b), IDX_C(c)]    │
│     │                                                           │
│     ② 对每个索引, 评估 WHERE 条件中可用的 IndexCondition        │
│     │                                                           │
│     │  PRIMARY(a): a = 10 → EQUALITY → cost = 1 行              │
│     │  IDX_B(b):   b > 5  → RANGE   → cost = 50 行 (估算)       │
│     │  IDX_C(c):   无匹配 → SCAN    → cost = 1000 行 (全表)     │
│     │                                                           │
│     ③ 选择代价最小的索引                                        │
│     │  选 PRIMARY(a), cost = 1                                  │
│     │                                                           │
│     ④ 创建 PlanItem: PRIMARY(a) + condition(a=10)               │
│     │                                                           │
│     ⑤ 剩余的 WHERE 条件 (b > 5) 作为 filter 保留                │
│     │                                                           │
│  执行时:                                                        │
│     IndexCursor.find(session, indexConditions)                  │
│        → MVMap.get(10) → Row                                    │
│        → 检查 Row.b > 5 ? 返回 : 跳过                           │
│                                                                 │
│  源码参考:                                                      │
│  org/h2/table/TableFilter.java   (约 1300 行)                   │
│  org/h2/table/Plan.java          (约 150 行)                    │
│  org/h2/index/IndexCondition.java(约 650 行)                    │
└─────────────────────────────────────────────────────────────────┘
```

Table / Index 层的设计精髓在于**接口与实现完全分离**。`Table` 和 `Index` 抽象定义在 `org.h2.table` 和 `org.h2.index` 包中。它们完全不引用任何存储引擎细节。
具体的 `MVTable`、`MVPrimaryIndex` 等实现在 `org.h2.mvstore.db` 包中。这种分离使得上层代码（Command、Expression、Engine）可以完全面向接口编程。这些代码无需关心底层使用何种存储引擎。

### 2.1.6 MVStore 层（org.h2.mvstore）
MVStore 是 H2 v2.x 的存储引擎核心。它建立在两个概念上：B-Tree 提供按键有序的索引。MVCC 指每个事务看到自己版本的快照；MVMap 是 MVStore 之上的一层有序映射接口。它是一个嵌入式键值存储引擎。它对上层暴露简单的 `MVMap<K, V>` 接口，不感知任何 SQL 语义。

```text
<!-- 围栏 ch1-2:MVStore-3e9b631d -->
┌──────────────────────────────────────────────────┐
│            MVStore Layer                         │
│                                                  │
│  MVStore       ── 存储引擎入口，管理 Chunk/Map   │
│  MVMap<K,V>   ── 并发 B-Tree Map 实现            │
│  Page          ── B-Tree 节点(内部节点/叶子节点) │
│  Chunk         ── 数据块(写前日志+数据存储)      │
│  RootReference ── B-Tree 根页的原子引用          │
│  FreeSpaceBitSet ── 空闲空间位图                 │
│  FileStore     ── 文件 I/O 抽象                  │
│                                                  │
│  tx/           ── 事务层                         │
│    TransactionStore ── MVCC 事务管理器           │
│    Transaction ── 事务(READ_COMMITTED 级别)      │
│    TransactionMap ── 事务化 Map 视图             │
│                                                  │
│  type/         ── 数据类型序列化                 │
│    DataType<T> ── 序列化/比较/内存估算接口       │
│    LongDataType / StringDataType / ...           │
│                                                  │
│  db/           ── 数据库层集成                   │
│    Store       ── 表存储管理器(持有多表 Map)     │
│    MVTable     ── 基于 MVMap 的表实现            │
│    MVPrimaryIndex ── 基于 TransactionMap 的主索引│
│    MVSecondaryIndex ── 二级索引                  │
│    ValueDataType ── Value 序列化                 │
│    RowDataType  ── Row 序列化                    │
│                                                  │
│  rtree/        ── R-Tree 空间索引                │
│    MVRTreeMap  ── R-Tree 实现                    │
└──────────────────────────────────────────────────┘
```

`MVStore` 是引擎入口，管理一个或多个 `MVMap`。每个 `MVMap` 是一棵持久化的并发 B-Tree。它通过 `RootReference`（`AtomicReference<RootReference<K,V>>`）实现无锁读。
写操作采用 COW（Copy-on-Write）策略：任何 write 操作创建新的 `Page` 而非修改旧的节点，通过 CAS 替换根引用来提交。读操作全程无锁，不受写入影响。

如图 2-13 所示，`TransactionStore` 在 `MVMap` 之上实现了 READ_COMMITTED 级别的事务。它通过 `TransactionMap` 提供事务化读写视图。

**图 2-13: MVStore 核心架构与数据流**

![图 2-13: MVStore 核心架构与数据流](assets/diagrams/fig-2-13.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-13 -->
<!-- 示意：MVStore 的三个映射、写提交路径与 Chunk 管理（示意画法，不渲染单一源码声明） -->
┌─────────────────────────────────────────────────────────────────┐
│              MVStore 内部架构与数据流                           │
│                                                                 │
│  ┌─────────┐                                                    │
│  │ MVStore │──── MVMap 创建/打开/关闭管理                       │
│  └────┬────┘                                                    │
│       │                                                         │
│       ├── MVMap<String, Object> metaMap (元数据)                │
│       │     │  存储: map 名称列表、数据类型、chunk 位置         │
│       │     └── MVMap<String, String> layoutMap (chunk 元数据)  │
│       │                                                         │
│       ├── MVMap<K, V> dataMap (用户数据)                        │
│       │     │                                                   │
│       │     ├── MVMap.put(key, value)                           │
│       │     │      │                                            │
│       │     │      ① 创建新版 RootReference                     │
│       │     │      ② CAS 原子替换 (无锁提交)                    │
│       │     │      ③ 将修改追加到 WriteBuffer                   │
│       │     │      ④ 写入 Chunk (追加式写入)                    │
│       │     │      ⑤ 更新 metaMap 中的 chunk 引用               │
│       │     │                                                   │
│       │     └── MVMap.get(key)                                  │
│       │            │                                            │
│       │            ① 从 RootReference 获取当前根 Page           │
│       │            ② 二分查找 Page 中的 key                     │
│       │            ③ 递归到叶子节点 → 返回 value                │
│       │            ④ 全程无锁, 读取稳定的 B-Tree 快照           │
│       │                                                         │
│       ├── backgroundWriterThread 线程                           │
│       │     │  定期: flush → compress → checkpoint              │
│       │     └── 减少崩溃恢复时间                                │
│       │                                                         │
│       └── Chunk 管理                                            │
│             │                                                   │
│             ├── Chunk (新数据) ─→ FreeSpaceBitSet (空间回收)    │
│             └── 合并小 chunk → 压缩 → 标记旧 chunk 为可回收     │
│                                                                 │
│  写提交 (无 WAL 设计):                                          │
│                                                                 │
│  put(k, v) → 内存 CAS → 异步刷盘 → metaMap 原子更新             │
│      │          │             │           │                     │
│      │          │             │           └── 下次重启时, chunk │
│      │          │             │               通过 metaMap 恢复 │
│      │          │             └── WriteBuffer →Chunk→FileChannel│
│      │          └── RootReference CAS (无锁)                    │
│      └── 生成新 Page (COW)                                      │
│                                                                 │
│  源码参考:                                                      │
│  org/h2/mvstore/MVStore.java       (约 2200 行)                 │
│  org/h2/mvstore/MVMap.java         (约 2150 行)                 │
│  org/h2/mvstore/Page.java          (约 1750 行)                 │
│  org/h2/mvstore/Chunk.java         (约 600 行)                  │
│  org/h2/mvstore/RootReference.java (约 250 行)                  │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-14 所示，一个 Page（B-Tree 节点）的内部结构：页头、键数组与子指针三段的布局决定了之后所有分裂与查找的代价。


**图 2-14: Page (B-Tree 节点) 内部结构**

![图 2-14: Page ·B-Tree 节点· 内部结构](assets/diagrams/fig-2-14.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-14 -->
<!-- 示意：Page 的页头、键数组、子指针三段布局与 COW 写入路径（LEAF/NODE 为页类型取值） -->
┌─────────────────────────────────────────────────────────────────┐
│              Page (B-Tree 节点) 内部结构                        │
│                                                                 │
│  Page 对象类型:                                                 │
│                                                                 │
│  ┌─── Page ─────────────────────────────────────────────────┐   │
│  │   type: LEAF / NODE (叶子节点或内部节点)                 │   │
│  │   mapId: 所属 MVMap 的 ID                                │   │
│  │   keys:  key 数组 (有序, 用于二分查找)                   │   │
│  │   values: value 数组 (叶子节点) / child Page 指针 (内部) │   │
│  │   totalCount: 子树中的条目数                             │   │
│  │   version: 版本号 (用于 MVCC 可见性判断)                 │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                 │
│  叶子节点 (Leaf Page):                                          │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  keys:   [1, 3, 5, 7, 9]                                │    │
│  │  values: [Row(Alice), Row(Bob), Row(Charlie), ...]      │    │
│  │  2.x 无叶子链表: 迭代经 PageReference 定位下一页        │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                 │
│  内部节点 (Non-Leaf Page / Node Page):                          │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  keys:   [2, 5, 8]                                      │    │
│  │  children: [P1, P2, P3, P4]                             │    │
│  │  P1: keys < 2  ➔ 指向左子树                             │    │
│  │  P2: 2 ≤ keys < 5                                       │    │
│  │  P3: 5 ≤ keys < 8                                       │    │
│  │  P4: keys ≥ 8  ➔ 指向右子树                             │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                 │
│  COW (Copy-on-Write) 写入流程:                                  │
│                                                                 │
│  put(6, Row(Eve))                                               │
│                                                                 │
│  原始树:        修改后:                                         │
│  ┌──[5]──┐     ┌──[6]──┐ (新根)                                 │
│  │       │     │       │                                        │
│  [1,3]  [7,9]  [1,3]  [7,9] (旧叶子, 共享)                      │
│                  │                                              │
│                  └── [5, Row(Eve)] 新叶子 (仅修改路径)          │
│                                                                 │
│  仅复制从根到修改叶子的路径节点, 未修改的子树共享。             │
│  通过 RootReference CAS 在新旧版本间原子切换。                  │
└─────────────────────────────────────────────────────────────────┘
```

MVStore 的核心设计理念是**无锁读取 + COW 写入**（`org/h2/mvstore/MVStore.java:230`）。`RootReference` 使用了 `AtomicReference`（`org/h2/mvstore/MVMap.java:45`）。
读操作通过 `getRoot()` 获取一个稳定的 B-Tree 快照引用。写操作创建新 Page 路径后通过 `compareAndSet()` 原子更新根引用。读路径因此不取写锁，写路径只在根引用上做一次 CAS。

以下代码展示了直接使用 MVStore API 读写键值对存储的完整流程——这体现了第2.1.1节提到的 JDBC 层之上的八层架构中。最底层存储引擎的实际编程接口：

```java
// 直接使用 MVStore 存储引擎（绕过 JDBC 和 SQL 层）
import org.h2.mvstore.*;

// 1. 打开或创建 MVStore 文件
MVStore store = MVStore.open("test.db");

// 2. 打开一个 B-Tree Map（类似 ConcurrentNavigableMap）
MVMap<String, String> map = store.openMap("data");

// 3. 写入键值对（COW + CAS 原子提交）
map.put("user:1", "Alice");
map.put("user:2", "Bob");

// 4. 无锁读取
String name = map.get("user:1");       // 返回 "Alice"

// 5. 范围遍历（B-Tree 中序扫描）
for (Map.Entry<String, String> e : map.entrySet("user:", "user:" + '￿')) {
    System.out.println(e.getKey() + " = " + e.getValue());
}

// 6. 提交并通过元数据原子更新确认
store.commit();

// 7. 关闭存储
store.close();
```

上述示例中的 `MVMap` 实现了第2.1.6节描述的 COW B-Tree。`openMap` 通过 `metaMap` 管理 map 注册信息。`commit()` 通过 CAS 更新元数据完成原子提交。这些操作对应如图 2-13 所示的完整数据流。

### 2.1.7 FileSystem 层（org.h2.store, org.h2.store.fs）
文件系统层提供了可插拔的 I/O 抽象。它支持本地文件、内存文件、加密文件、压缩文件等多种后端。这是 H2 中设计模式应用最典型的一层——策略模式的完美范例。

```text
<!-- 围栏 ch1-2:FileSystem-94c61a68 -->
┌──────────────────────────────────────────────────┐
│           FileSystem Layer                       │
│                                                  │
│  FilePath      ── 可插拔路径抽象(类似 java.nio)  │
│    FilePathDisk   ── 本地磁盘文件                │
│    FilePathMem    ── 内存文件(速度最快)          │
│    FilePathNioMem ── NIO 内存文件                │
│    FilePathEncrypt ── AES 加密文件               │
│    FilePathNioMapped ── NIO Mmap 文件            │
│    FilePathSplit ── 分片文件                     │
│    FilePathAsync   ── 异步文件                   │
│    FilePathZip     ── ZIP 压缩文件               │
│                                                  │
│  FileBase      ──文件通道基类(extendsFileChannel)│
│  FileUtils     ── 文件操作工具类                 │
│  FileStore     ── 数据库文件存储                 │
│  DataHandler   ── LOB 回调接口                   │
│  FileLock      ── 文件锁管理                     │
│  FreeSpaceBitSet ── 空闲空间管理                 │
│                                                  │
│  encrypt/      ── XTS-AES 加密                   │
│    FileEncrypt ── 加密文件通道                   │
│    XTS         ── XTS 模式加解密                 │
└──────────────────────────────────────────────────┘
```

如图 2-15 所示，`FilePath` 使用策略模式：通过 URL scheme（`file://`, `mem://`, `encrypt://` 等）在静态注册表中查找对应的实现类。`FileBase` 继承自 `java.nio.channels.FileChannel`。
所有文件操作统一通过 `FileChannel` API。`FileStore` 是上层存储使用的文件抽象。它包含 magic header 校验和块对齐读写。`DataHandler` 接口由 `Database` 实现。它提供 LOB 存储回调。

**图 2-15: FilePath 策略模式实现**

![图 2-15: FilePath 策略模式实现](assets/diagrams/fig-2-15.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-15 -->
<!-- 示意：FilePath 策略族的注册、查找与装饰链（跨 FilePath 与各 FilePath* 实现类） -->
┌─────────────────────────────────────────────────────────────────┐
│              FilePath 策略模式注册与查找                        │
│                                                                 │
│  注册机制 (静态初始化):                                         │
│                                                                 │
│  static 初始化 (FilePath.java:42-67):                           │
│      FilePath p = new FilePathDisk();                           │
│      map.put(p.getScheme(), p);   // "file", 另登记别名 "nio"   │
│      defaultProvider = p;                                       │
│      // 其余实现按类名反射构造 (9 个):                          │
│      for (String c : { FilePathMem, FilePathMemLZF,             │
│            FilePathNioMem, FilePathNioMemLZF,                   │
│            FilePathSplit, FilePathNioMapped,                    │
│            FilePathAsync, FilePathZip,                          │
│            FilePathRetryOnInterrupt }) {                        │
│        p = (FilePath) Class.forName(c).getDeclaredConstructor() │
│              .newInstance();                                    │
│        map.put(p.getScheme(), p);                               │
│      }                                                          │
│      providers = map;                                           │
│                                                                 │
│  register(FilePath provider) (FilePath.java:98):                │
│      providers.put(provider.getScheme(), provider);             │
│                                                                 │
│  scheme 取名表:                                                 │
│      file / nio → FilePathDisk     memFS → FilePathMem          │
│      nioMemFS → FilePathNioMem     nioMapped → FilePathNioMapped│
│      encrypt → FilePathEncrypt      split → FilePathSplit       │
│      async → FilePathAsync          zip → FilePathZip           │
│                                                                 │
│  查找流程:                                                      │
│                                                                 │
│  FilePath.get("encrypt://aes:password@file://./test.db")        │
│     │                                                           │
│     ① 解析 URL scheme: "encrypt"                                │
│     ② 从注册表查找: encrypt → FilePathEncrypt.class             │
│     ③ 创建 FilePathEncrypt 实例                                 │
│     ④ 递归调用 FilePath.get("file://./test.db")                 │
│     ⑤ 创建 FilePathDisk 实例作为底层                            │
│     ⑥ FilePathEncrypt 包装 FilePathDisk                         │
│     │                                                           │
│     返回: FilePathEncrypt(FilePathDisk(test.db))                │
│                                                                 │
│  文件读写的装饰器链:                                            │
│                                                                 │
│  应用代码                                                       │
│     │                                                           │
│     ▼                                                           │
│  FilePathEncrypt.open(mode)                                     │
│     │  读写操作自动进行 AES 加解密                              │
│     ▼                                                           │
│  FilePathDisk.open(mode)                                        │
│     │  java.nio.channels.FileChannel                            │
│     ▼                                                           │
│  OS File System                                                 │
│                                                                 │
│  关键类文件大小:                                                │
│  org/h2/store/fs/FilePath.java          (约 350 行)             │
│  org/h2/store/fs/disk/FilePathDisk.java      (约 500 行)        │
│  org/h2/store/fs/encrypt/FilePathEncrypt.java   (约 100 行)     │
│  org/h2/store/fs/FileBase.java          (约 100 行)             │
│  org/h2/store/FileStore.java            (约 500 行)             │
│  org/h2/store/FileLock.java             (约 500 行)             │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-16 所示，FilePath 的策略族：`newChannel()`、`size()`、`moveTo()` 由子类实现。`register()` 与 `get()` 按文件名挑实现。


**图 2-16: FilePath 类继承层次**

![图 2-16: FilePath 类继承层次](assets/diagrams/fig-2-16.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-16 -->
<!-- 示意：FilePath 与 FileBase 两棵继承树（跨 store.fs 下十余个文件） -->
FilePath (抽象基类)
  │  abstract: open(mode), size(), moveTo(), ...
  │  static: register(), get() (策略工厂)
  │
  ├── FilePathDisk (默认)
  │     │  基于 java.nio.channels.FileChannel (FilePathDisk.java:467)
  │     └── 支持: 普通文件、NIO、随机访问
  │
  ├── FilePathMem (纯内存)
  │     │  数据存储在 byte[] 或 ByteBuffer 中
  │     └── 用于 jdbc:h2:mem: 模式
  │
  ├── FilePathNioMem (NIO 内存文件)
  │     │  基于 MappedByteBuffer
  │     └── 比 FilePathMem 更高效的大内存访问
  │
  ├── FilePathNioMapped (NIO 内存映射文件)
  │     │  niomapped 包，基于 MappedByteBuffer
  │     └── 适合大文件随机访问
  │
  ├── FilePathEncrypt (AES 加密)
  │     │  装饰器模式: 包装另一个 FilePath
  │     │  读: 密文 → AES.decrypt → 明文
  │     │  写: 明文 → AES.encrypt → 密文
  │     │
  │     └── 支持的加密算法: AES-128, AES-256 (XTS 模式)
  │
  ├── FilePathSplit (分片文件)
  │     │  将大文件切分为 1GB 片段
  │     │  test.db → test.db.1, test.db.2, ...
  │     └── 克服文件系统单文件大小限制
  │
  ├── FilePathAsync (异步文件)
  │     │  使用 AsynchronousFileChannel
  │     └── 非阻塞 I/O 操作
  │
  └── FilePathZip (ZIP 压缩)
        │  从 ZIP 压缩包中读取数据库文件
        └── 只读, 用于读取打包的分发数据

FileBase (抽象, extends FileChannel)      org/h2/store/fs/FileBase.java:19
  │  作为 FilePath.open() 的返回类型
  │  封装了 FileChannel 的读写位置和大小管理
  │
  ├── FileBaseDefault (抽象)              org/h2/store/fs/FileBaseDefault.java:16
  │     ├── FileMem / FileNioMem / FileNioMapped
  │     ├── FileEncrypt (AES 装饰)
  │     ├── FileSplit (分片)
  │     └── FileAsync (AsynchronousFileChannel)
  │
  ├── FileZip / FileRec / FileRetryOnInterrupt
  └── FileCache (页缓存装饰)              org/h2/mvstore/cache/FilePathCache.java:50
```

文件系统层的设计使得 H2 可以透明地支持多种存储后端。无论是本地磁盘、纯内存、加密存储还是分片文件，上层代码（MVStore、Store）看到的都是同一个 `FileChannel` 接口。这种策略模式 + 装饰器模式的组合，使得新增一种存储后端只需要实现一个 `FilePath` 子类并注册即可。


---

## 2.2 模块依赖关系

各层之间的依赖关系呈现为 **自上而下的逐层依赖** 加上 **Server 层的横向依赖**。以下依赖图展示了所有包之间的编译期依赖（`import`）关系：

```text
<!-- 围栏 ch1-2:JDBC-a09bd1dc -->
JDBC  ──→ Engine ──→ Command ──→ Expression
                              │
                              ▼
                        Table/Index
                              │
                              ▼
                    ┌─────────┴──────────┐
                    ▼                    ▼
              MVStore(新)         PageStore(旧)
                    │
                    ▼
              Server ────→ FileSystem
```

依赖规则：

| 层 | 依赖的下层 |
| --- | --- |
| JDBC 层 | Engine 层取 `SessionLocal`，Command 层取 `CommandInterface` |
| Engine 层 | Command、Expression、Table、Index、Store 等所有下层 |
| Command 层 | Expression、Table、Index：DDL 操作表定义，DML 读写数据 |
| Expression 层 | Table 层的 `ColumnResolver` 做列名解析 |
| Table/Index 层 | MVStore 或 PageStore 做持久化 |
| MVStore 层 | FileSystem 层做文件读写 |
| Server 层 | Engine 层创建 Session，FileSystem 层访问数据库文件 |

七条边都自上而下：Command 层的 DDL 与 DML 顺着它们落到 Table 与 Index。`Table` 与 `Index` 的抽象接口因此不依赖具体存储引擎。

每一层内部的 `org.h2.*` 子包构成、以及各子包在层内承担的职责。详见第3章《核心包结构详解》；依赖图上这些包内的关键类（`Engine`、`SessionLocal`、`MVStore`、`MVTable`）的字段、方法与协作关系。详见第4章《核心模块深度解读》。

如图 2-17 所示，
关键设计原则：**Table 和 Index 的抽象接口不依赖具体的存储引擎**（`org/h2/table/Table.java:87`）。`MVTable` 和 `MVStore` 位于 `org.h2.mvstore.db` 包。它们不在 `org.h2.table` 包里。这正是为了保持这种分离。

**图 2-17: 完整包间依赖图（含所有主要子包）**

![图 2-17: 完整包间依赖图·含所有主要子包·](assets/diagrams/fig-2-17.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-17 -->
<!-- 示意：主要子包之间的编译期与运行期依赖（包级汇总图） -->
┌──────────────────────────────────────────────────────────────────┐
│                   H2 完整包间依赖关系图                          │
│                                                                  │
│  图例:                                                           │
│    ──→  = 编译期依赖 (import 引用)                               │
│    - - →  = 运行期调用 (接口多态, 无编译期依赖)                  │
│    ◆    = 存储引擎实现 (接口实现, 非直接依赖)                    │
│                                                                  │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐                    │
│  │ jdbc     │    │ jdbcx    │    │ server   │                    │
│  │ JdbcConn │    │ JdbcDS   │    │ Tcp/Pg   │                    │
│  └────┬─────┘    └────┬─────┘    └────┬─────┘                    │
│       │               │               │                          │
│       └───────┬───────┴───────┬───────┘                          │
│               │               │                                  │
│               ▼               │                                  │
│          ┌────────┐          │                                   │
│          │ engine │◄─────────┘                                   │
│          │ Engine │                                              │
│          │ DbObj  │                                              │
│          │ Session│                                              │
│          └───┬────┘                                              │
│               │                                                  │
│      ┌────────┼─────────┬──────────┐                             │
│      │        │         │          │                             │
│      ▼        ▼         ▼          ▼                             │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────────┐                         │
│  │cmd   │ │table │ │const │ │security  │                         │
│  │Parser│ │Table │ │raint │ │AES/SHA   │                         │
│  │Prepar│ │Filter│ │      │ │Auth      │                         │
│  └──┬───┘ └──┬───┘ └──────┘ └──────────┘                         │
│     │        │                                                   │
│     ▼        │                                                   │
│  ┌──────┐    │                                                   │
│  │expr  │    │                                                   │
│  │ValueE│    │                                                   │
│  │Condit│    │                                                   │
│  └──────┘    │                                                   │
│              │                                                   │
│              ▼                                                   │
│        ┌──────────┐                                              │
│        │  index   │                                              │
│        │  Index   │ ◄── 接口定义, 无存储引擎引用                 │
│        │  Cursor  │                                              │
│        └────┬─────┘                                              │
│             │                                                    │
│             │   ◆ mvstore.db 实现 index 接口                     │
│             │                                                    │
│      ┌──────┴──────────────────┐                                 │
│      │                         │                                 │
│      ▼                         ▼                                 │
│  ┌──────────┐           ┌──────────┐                             │
│  │mvstore   │           │ store    │                             │
│  │MVMap/Page│           │ FileStore│                             │
│  │Chunk     │           │ LobStuff │                             │
│  └────┬─────┘           └────┬─────┘                             │
│       │                     │                                    │
│       │   ┌─────────────────┤                                    │
│       │   │                 │                                    │
│       ▼   ▼                 ▼                                    │
│  ┌──────────┐          ┌──────────┐                              │
│  │ value    │          │ store.fs │                              │
│  │ Value    │          │ FilePath │                              │
│  │ DataType │          │ FileBase │                              │
│  └──────────┘          └──────────┘                              │
│                                                                  │
│  横向依赖:                                                       │
│    server ──→ engine (创建 SessionLocal)                         │
│    server ──→ store.fs (访问数据库文件)                          │
│    command ──→ constraint (DDL 中的约束定义)                     │
│    table ───→ index (表持有索引列表)                             │
│    mvstore ──→ value (数据类型序列化)                            │
│    mvstore ──→ store.fs (文件 I/O)                               │
└──────────────────────────────────────────────────────────────────┘
```

如图 2-18 所示，包间依赖的检测规则与约束，架构门禁判红时先看它。


**图 2-18: 包间依赖检测规则**

![图 2-18: 包间依赖检测规则](assets/diagrams/fig-2-18.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-18 -->
<!-- 示意：包间依赖的禁止模式、已知环与依赖统计（规则整理，不渲染声明） -->
┌─────────────────────────────────────────────────────────────────┐
│              包间依赖检测与约束规则                             │
│                                                                 │
│  禁止的依赖模式:                                                │
│                                                                 │
│  1. 反向依赖: 下层包 import 上层包                              │
│     ✗  store.fs → server    (文件系统层不应依赖服务器层)        │
│     ✗  mvstore → jdbc       (存储引擎不应依赖 JDBC 接口)        │
│     ✗  value → engine       (值类型系统不应依赖引擎)            │
│                                                                 │
│  2. 跨层依赖: 跳过中间层直接依赖下层                            │
│     ✗  jdbc → mvstore       (JDBC 直接调用存储引擎)             │
│     ✗  command → store.fs   (命令层直接访问文件系统)            │
│                                                                 │
│  3. 循环依赖: A import B 且 B import A                          │
│     ✗  table ↔ index        (已经存在, 有历史原因)              │
│     ✗  engine ↔ command     (Engine 创建 Command)               │
│                                                                 │
│  已知的循环依赖:                                                │
│                                                                 │
│  table ↔ index:                                                 │
│    Table 拥有 List<Index>, Index 引用 Table                     │
│    这是合理的双向关联, 因为 Table 和 Index 在逻辑上密不可分     │
│    解决方案: 通过接口抽象避免包级别的耦合                       │
│                                                                 │
│  engine ↔ command:                                              │
│    Engine 创建 Command, Command 回调 Engine 的 Session          │
│    通过 CommandInterface 接口解耦                               │
│                                                                 │
│  依赖验证方法:                                                  │
│  1. import 语句分析: 扫描所有 .java 文件的 import 语句          │
│  2. 字节码检查: 使用 javap 或 ASM 分析 class 引用               │
│  3. 构建期检查: Maven Enforcer 插件 + 自定义规则                │
│                                                                 │
│  当前依赖统计 (基于 import 分析):                               │
│                                                                 │
│  包名          入度  出度  总引用                               │
│  engine        4     6     10                                   │
│  command       1     4     5                                    │
│  table         2     4     6                                    │
│  index         2     1     3                                    │
│  expression    1     1     2                                    │
│  mvstore       2     3     5                                    │
│  store         2     2     4                                    │
│  store.fs      4     1     5                                    │
│  value         3     0     3                                    │
│  jdbc          1     2     3                                    │
│  server        2     2     4                                    │
└─────────────────────────────────────────────────────────────────┘
```

---

<!-- generated:api -->

本章范围内共 224 个公开入口，分布在 38 个类型或函数中（全章 44 个单元，其中 6 个无公开入口）；下面先列 6 项作为阅读起点，完整入口与源码坐标见 §2.8.3。

- `CompressLZF.compress()` — `org/h2/compress/CompressLZF.java:158`
- `CompressLZF.expand()` — `org/h2/compress/CompressLZF.java:370`
- `CompressLZF.getAlgorithm()` — `org/h2/compress/CompressLZF.java:469`
- `CompressLZF.setOptions()` — `org/h2/compress/CompressLZF.java:116`
- `LZFInputStream.close()` — `org/h2/compress/LZFInputStream.java:129`
- `LZFInputStream.read()` — `org/h2/compress/LZFInputStream.java:85`
<!-- /generated -->

## 2.3 各层关键接口

以下表格汇总了各层中最重要的接口、抽象类和关键类：

如图 2-19 所示，

| 层次 | 接口/抽象类 | 包路径 | 作用 |
|------|------------|--------|------|
| JDBC | `java.sql.Connection/Statement/ResultSet` | `java.sql` | 标准 JDBC 接口 |
| JDBC | `JdbcConnection` | `org.h2.jdbc` | 连接实现，包装 `SessionLocal` |
| Engine | `CastDataProvider` | `org.h2.engine` | 类型转换和比较回调 |
| Engine | `DataHandler` | `org.h2.store` | LOB 存储回调接口 |
| Engine | `Database` | `org.h2.engine` | 数据库核心类 |
| Engine | `SessionLocal` | `org.h2.engine` | 会话状态管理 |
| Command | `CommandInterface` | `org.h2.command` | 命令执行接口 |
| Command | `Prepared` | `org.h2.command` | 预编译语句抽象基类 |
| Expression | `Expression` | `org.h2.expression` | 表达式抽象基类 |
| Expression | `ColumnResolver` | `org.h2.table` | 列名解析接口 |
| Table | `Table` | `org.h2.table` | 表抽象基类 |
| Table | `TableFilter` | `org.h2.table` | 表过滤器/扫描器 |
| Table | `Plan` | `org.h2.table` | 查询计划 |
| Index | `Index` | `org.h2.index` | 索引抽象基类 |
| Index | `Cursor` | `org.h2.index` | 索引遍历游标 |
| MVStore | `MVMap` | `org.h2.mvstore` | 并发 B-Tree Map |
| MVStore | `DataType` | `org.h2.mvstore.type` | 数据序列化类型接口 |
| MVStore | `TransactionStore` | `org.h2.mvstore.tx` | MVCC 事务管理器 |
| FileSystem | `FilePath` / `FileBase` | `org.h2.store.fs` | 可插拔文件路径抽象类与文件通道基类 |

Server 层不在表内：`Service`（`org.h2.server`）是网络服务的生命周期接口。`TcpServer`、`PgServer`、`WebServer` 是它的三种协议实现。

`Table` 与 `Index` 两个抽象基类就是这套映射的接缝。表只承诺“给我一个能遍历所有行的索引”，索引只承诺“给我一个游标”。

```java
// Table.java:282-288
    /**
     * Get the scan index to iterate through all rows.
     *
     * @param session the session
     * @return the index
     */
    public abstract Index getScanIndex(SessionLocal session);
```

`getScanIndex()` 返回的是另一个抽象基类。两个接缝由此相连。索引端对应的承诺是 `find()`，实现者只需要交出一个可迭代的游标：

```java
// Index.java:243-253
    /**
     * Find a row or a list of rows and create a cursor to iterate over the
     * result.
     *
     * @param session the session
     * @param first the first row, or null for no limit
     * @param last the last row, or null for no limit
     * @param reverse if true, iterate in reverse (descending) order
     * @return the cursor to iterate over the results
     */
    public abstract Cursor find(SessionLocal session, SearchRow first, SearchRow last, boolean reverse);
```

两个方法都不提存储引擎：行从哪来、索引怎么存，由子类回答。

**图 2-19: 关键接口与实现类的映射关系**

![图 2-19: 关键接口与实现类的映射关系](assets/diagrams/fig-2-19.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-19 -->
<!-- 示意：各层接口/抽象类与实现类的对应（跨全部层的映射表） -->
┌─────────────────────────────────────────────────────────────────┐
│             接口/抽象类                 实现类                  │
│                                                                 │
│  java.sql.Connection                    JdbcConnection          │
│  java.sql.Statement                    JdbcStatement            │
│  java.sql.PreparedStatement            JdbcPreparedStatement    │
│  java.sql.ResultSet                    JdbcResultSet            │
│                                                                 │
│  CommandInterface                      CommandContainer         │
│       │                                CommandRemote            │
│       ├── executeQuery()                                        │
│       ├── executeUpdate()                                       │
│       └── getMetaData()                                         │
│                                                                 │
│  Prepared (抽象)                      Select                    │
│       │                                Insert                   │
│       ├── query()                      Update                   │
│       ├── update()                     Delete                   │
│       ├── isQuery()                    CreateTable              │
│       └── checkRights()               ... (50+ 子类)            │
│                                                                 │
│  Expression (抽象)                     ValueExpression          │
│       │                                ExpressionColumn         │
│       ├── getValue()                   BinaryOperation          │
│       ├── optimize()                   Function (子类)          │
│       └── mapColumns()                 Aggregate (子类)         │
│                                        ConditionAndOrN          │
│                                        WindowFunction           │
│                                                                 │
│  Table (抽象)                          MVTable                  │
│       │                                TableView                │
│       ├── addRow()                     MetaTable                │
│       ├── getIndexes()                 TableLink                │
│       └── getRowCount()               CTE                       │
│                                                                 │
│  Index (抽象)                          MVPrimaryIndex           │
│       │                                MVSecondaryIndex         │
│       ├── find()                       MVSpatialIndex           │
│       └── next()                       MetaIndex                │
│                                                                 │
│  MVMap<K,V> (核心类)                   MVMap<K,V>               │
│       │                                (自身即实现)             │
│       ├── get(key)                                              │
│       ├── put(key, value)                                       │
│       └── remove(key)                                           │
│                                                                 │
│  DataType<T> (接口)                   LongDataType              │
│       │                                StringDataType           │
│       ├── read()                       ValueDataType            │
│       ├── write()                      RowDataType              │
│       └── compare()                    SpatialDataType          │
│                                                                 │
│  FilePath (抽象)                       FilePathDisk             │
│       │                                FilePathMem              │
│       ├── open(mode)                   FilePathEncrypt          │
│       ├── size()                       FilePathNioMapped        │
│       └── moveTo()                     FilePathSplit            │
│                                                                 │
│  Service (接口)                        TcpServer                │
│       │                                PgServer                 │
│       ├── init()                       WebServer                │
│       ├── start()                                               │
│       └── stop()                                                │
└─────────────────────────────────────────────────────────────────┘
```

如图 2-20 所示，DbObject 一系的接口继承关系。`getCreateSQL()` 所在的这一层是所有可持久化对象的共同祖先。


**图 2-20: 接口继承层次总览**

![图 2-20: 接口继承层次总览](assets/diagrams/fig-2-20.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-20 -->
<!-- 示意：DbObject、Expression、FilePath 三系的接口继承（跨多个文件的汇总） -->
                         ┌──────────────────────┐
                         │   DbObject (接口)    │
                         │   org.h2.engine      │
                         │   getCreateSQL()     │
                         │   getChildren()      │
                         └──────────┬───────────┘
                                    │
                         ┌──────────┴───────────┐
                         │ SchemaObject (抽象)  │
                         │   getSchema()        │
                         └──────────┬───────────┘
                                    │
             ┌──────────────────────┼──────────────────────┐
             │                      │                      │
    ┌────────┴────────┐   ┌────────┴────────┐   ┌────────┴────────┐
    │    Table        │   │    Index        │   │  Constraint     │
    │  (抽象)         │   │  (抽象)         │   │  Sequence       │
    │  addRow()       │   │  find()         │   │  Trigger        │
    │  getIndexes()   │   │  next()         │   │                 │
    └─────────────────┘   └─────────────────┘   └─────────────────┘

                         ┌──────────────────────┐
                         │   Expression (抽象)  │
                         │   org.h2.expression  │
                         │   getValue()         │
                         │   optimize()         │
                         │   mapColumns()       │
                         └──────────────────────┘
                              implements HasSQL, Typed
                                    │
             ┌──────────────────────┼──────────────────────┐
             │                      │                      │
    ┌────────┴────────┐   ┌────────┴────────┐   ┌────────┴────────┐
    │  Operation1     │   │  Operation2     │   │  OperationN     │
    │  (一元)         │   │  (二元)         │   │  (N元)          │
    └─────────────────┘   └─────────────────┘   └─────────────────┘

                         ┌──────────────────────┐
                         │   FilePath (抽象)    │
                         │   org.h2.store.fs    │
                         │   open(mode)         │
                         │   size()             │
                         └──────────────────────┘
                              │
             ┌────────────────┼────────────────┬──────────────────┐
             │                │                │                  │
    ┌────────┴────────┐ ┌────┴──────┐  ┌──────┴──────┐  ┌───────┴──────┐
    │ FilePathDisk    │ │FileMem    │  │FileEncrypt  │  │FilePathSplit │
    │ (本地文件)      │ │ (内存)    │  │ (加密)      │  │ (分片)       │
    └─────────────────┘ └───────────┘  └─────────────┘  └──────────────┘
```

---

## 2.4 MVStore 替换 PageStore 的分层意义

H2 从 v1.x 到 v2.x 最核心的架构升级是存储引擎从 **PageStore** 替换为 **MVStore**。这次替换展示了优秀分层设计的威力——它是"面向接口编程"最有力的实证。

**接口不变，实现可替换**

`Table` 和 `Index` 的抽象接口完全独立于具体存储引擎。v1.x 的 `PageStoreTable` 和 v2.x 的 `MVTable` 均继承自同一个 `TableBase`，对外暴露相同的行为。`Parser`、`Expression`、`Prepared` 等上层代码无须感知底层存储变化。

`MVTable` 的类声明把这条承诺写在 `extends` 子句里。

```java
// MVTable.java:50-57
/**
 * A table stored in a MVStore.
 */
public class MVTable extends TableBase {
    /**
     * The table name this thread is waiting to lock.
     */
    public static final DebuggingThreadLocal<String> WAITING_FOR_LOCK;
```

它继承的是 `TableBase`（这个抽象基类位于 `org.h2.table`，完整的表类谱系见第 8 章）。它不是任何存储引擎的类——需要换引擎时，上层看到的类型关系完全不变。

**MVStore 带来的核心改进**

| 改进 | 机制 |
| --- | --- |
| MVCC（多版本并发控制） | `TransactionStore` 在 `MVMap` 之上实现读写不互斥的事务隔离，读操作不被写操作阻塞 |
| B-Tree + COW | `MVMap` 的 Copy-on-Write B-Tree 让读操作无锁，靠 `AtomicReference<RootReference>` 原子提交 |
| 原子提交 | 写入先追加到 Chunk，再用元数据 Map 的原子 CAS 提交，无需单独维护 WAL |
| 更好的并发性能 | 细粒度锁代替 PageStore 的表级锁，支持更高级别的并发访问 |

四条改进指向同一件事：写入只追加到 Chunk，提交路径变短，读路径不再等锁。

**模块化布局的证据**

`MVTable` 和 `MVPrimaryIndex` 位于 `org.h2.mvstore.db` 包而非 `org.h2.table` 或 `org.h2.index` 包。这清晰地表达了"这些是 MVStore 引擎对 Table/Index 接口的实现"。如果需要替换为另一种存储引擎，
只需新增一个类似的包并提供对应的实现即可。

如图 2-21 所示，这种分层架构使得 H2 在经历了存储引擎的彻底重写后，上层 90% 以上的代码无需修改。这也体现了"面向接口编程"的工程实践价值。

**图 2-21: PageStore 与 MVStore 架构对比**

![图 2-21: PageStore 与 MVStore 架构对比](assets/diagrams/fig-2-21.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-21 -->
<!-- 示意：PageStore 与 MVStore 在页单位、锁与恢复上的对照（PageStore 已不在本树） -->
┌──────────────────────────────────────────────────────────────────┐
│          PageStore (v1.x)          vs      MVStore (v2.x)        │
│                                                                  │
│  ┌────────────────────────┐  ┌───────────────────────────┐       │
│  │    PageStore           │  │      MVStore              │       │
│  │                        │  │                           │       │
│  │  固定页 4KB            │  │  变长 Chunk (64KB-1MB)    │       │
│  │  页 ID 线性寻址        │  │  追加式写入 (append)      │       │
│  │  就地更新 (in-place)   │  │  COW (Copy-on-Write)      │       │
│  │  写时锁定整个表        │  │  写时仅锁定 B-Tree 路径   │       │
│  │  无 MVCC               │  │  MVCC (SI 隔离级别)       │       │
│  │  读会被写阻塞          │  │  读永不阻塞               │       │
│  │  表级锁                │  │  行级锁 + CAS             │       │
│  │  独立 WAL 文件         │  │  无 WAL (Meta Chunk)      │       │
│  │  崩溃恢复慢            │  │  崩溃恢复快 < 1s          │       │
│  │                        │  │                           │       │
│  │  架构:                                                │       │
│  │  PageStoreTable        │  │  MVTable (mvstore.db)     │       │
│  │    ├── extends Table   │  │    ├── extends Table      │       │
│  │    ├── Page            │  │    ├── MVPrimaryIndex     │       │
│  │    │   └── 固定大小的页│  │    │   └── TransactionMap │       │
│  │    ├── PageIndex       │  │    └── MVSecondaryIndex   │       │
│  │    └── DataPage        │  │        └── TransactionMap │       │
│  └────────────────────────┘  └───────────────────────────┘       │
│                                                                  │
│  性能特征对比 (典型 OLTP 负载):                                  │
│  ┌────────────────────┬──────────────┬──────────────┐            │
│  │ 指标                │ PageStore    │ MVStore     │            │
│  ├────────────────────┼──────────────┼──────────────┤            │
│  │ 纯读 (SELECT)      │ 1x (基准)    │ 1.3x - 1.8x  │            │
│  │ 纯写 (INSERT)      │ 1x (基准)    │ 2x - 4x      │            │
│  │ 混合 (50:50)       │ 1x (基准)    │ 1.5x - 3x    │            │
│  │ 高并发读 (32线程)   │ 1x (基准)    │ 3x - 5x     │            │
│  │ 高并发写 (32线程)   │ 1x (基准)    │ 2x - 3x     │            │
│  │ 数据库大小          │ 1x (基准)    │ 0.8x - 1.1x │            │
│  │ 启动恢复时间        │ 1x (基准)    │ 0.1x - 0.3x │            │
│  └────────────────────┴──────────────┴──────────────┘            │
└──────────────────────────────────────────────────────────────────┘
```

如图 2-22 所示，MVStore 替换 PageStore 的影响范围，从存储引擎一直伸到调用侧的兼容层。


**图 2-22: MVStore 替换 PageStore — 迁移影响范围**

![图 2-22: MVStore 替换 PageStore — 迁移影响范围](assets/diagrams/fig-2-22.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-22 -->
<!-- 示意：MVStore 替换 PageStore 的影响范围与文件数估算（迁移统计，不渲染声明） -->
┌──────────────────────────────────────────────────────────────────┐
│              存储引擎替换影响范围分析                            │
│                                                                  │
│  变更层:                                                         │
│  ┌─────────────────────────────────────────────────────────┐     │
│  │  变更的包/类                             影响程度       │     │
│  ├─────────────────────────────────────────────────────────┤     │
│  │  org.h2.store (PageStore*)             完全移除         │     │
│  │  org.h2.mvstore (全新)                  新增            │     │
│  │  org.h2.mvstore.db (MVTable等)          新增            │     │
│  │  org.h2.mvstore.tx (事务)               新增            │     │
│  │  org.h2.mvstore.type (序列化)           新增            │     │
│  │  org.h2.mvstore.rtree (空间索引)         新增           │     │
│  │  org.h2.mvstore.cache (缓存)            新增            │     │
│  └─────────────────────────────────────────────────────────┘     │
│                                                                  │
│  未变更层 (上层代码, 90%+ 无需修改):                             │
│  ┌─────────────────────────────────────────────────────────┐     │
│  │  org.h2.jdbc / org.h2.jdbcx           完全不变          │     │
│  │  org.h2.engine                         完全不变         │     │
│  │  org.h2.command                       完全不变          │     │
│  │  org.h2.expression                    完全不变          │     │
│  │  org.h2.table (接口)                   接口不变         │     │
│  │  org.h2.index (接口)                   接口不变         │     │
│  │  org.h2.server                         完全不变         │     │
│  │  org.h2.value                          完全不变         │     │
│  └─────────────────────────────────────────────────────────┘     │
│                                                                  │
│  适配层:                                                         │
│  ┌─────────────────────────────────────────────────────────┐     │
│  │  Database: 初始化时选择 Store (MVStore 或 PageStore)    │     │
│  │  Store: Database ↔ MVStore 的桥接 (org.h2.mvstore.db)   │     │
│  │  RowFactory: 由 Store 提供行对象创建                    │     │
│  └─────────────────────────────────────────────────────────┘     │
│                                                                  │
│  影响范围总结:                                                   │
│                                                                  │
│  总 Java 文件数: ~843                                            │
│  变更文件数:      ~95  (新增 mvstore 包 + 移除 PageStore)        │
│  未变更文件数:    ~748 (> 88%)                                   │
│  接口变更数:      0   (Table/Index 接口未修改)                   │
└──────────────────────────────────────────────────────────────────┘
```

如图 2-23 所示，两者在并发读写场景下的性能特征对比。


**图 2-23: MVStore 性能特征对比 (并发读写场景)**

![图 2-23: MVStore 性能特征对比 ·并发读写场景·](assets/diagrams/fig-2-23.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1-2:2-23 -->
<!-- 示意：两种引擎在并发读写下的吞吐量曲线（示意图，数值为经验估计） -->
┌──────────────────────────────────────────────────────────────────┐
│               MVStore vs PageStore 并发性能对比                  │
│                                                                  │
│  读吞吐量 (ops/s, 越高越好):                                     │
│                                                                  │
│  20000 ┤                                                         │
│        │                                    ┌──── MVStore        │
│  15000 ┤                                ┌───┤  ─── PageStore     │
│        │                            ┌───┤   │                    │
│  10000 ┤                        ┌───┤   │   │                    │
│        │                    ┌───┤   │   │   │                    │
│   5000 ┤                ┌───┤   │   │   │   │                    │
│        │            ┌───┤   │   │   │   │   │                    │
│      0 ┤───┬───┬───┬───┬───┬───┬───┬───┬───┬───                  │
│          1   2   4   8  16  32  64  128 256                      │
│                          并发线程数                              │
│                                                                  │
│  写吞吐量 (ops/s, 越高越好):                                     │
│                                                                  │
│  10000 ┤                                                         │
│        │                                    ┌──── MVStore        │
│   8000 ┤                            ┌───────┤  ─── PageStore     │
│        │                        ┌───┤       │                    │
│   6000 ┤                    ┌───┤   │       │                    │
│        │                ┌───┤   │   │       │                    │
│   4000 ┤            ┌───┤   │   │   │       │                    │
│        │        ┌───┤   │   │   │   │       │                    │
│   2000 ┤    ┌───┤   │   │   │   │   │       │                    │
│        │───┬───┬───┬───┬───┬───┬───┬───┬───┬───                  │
│           1   2   4   8  16  32  64  128 256                     │
│                          并发线程数                              │
│                                                                  │
│  关键发现:                                                       │
│  · MVStore 的读吞吐量随并发数线性增长 (无锁读的优势)             │
│  · PageStore 的读吞吐量在高并发时趋于饱和 (表级锁导致竞争)       │
│  · MVStore 的写吞吐量在 16 线程后趋于平稳 (CAS 争用)             │
│  · PageStore 的写吞吐量在 4 线程后不再增长                       │
│  · MVStore 在 256 线程并发下仍有 PageStore 在 32 线程下的性能    │
│  · MVStore 的崩溃恢复速度约为 PageStore 的 3-10 倍               │
└──────────────────────────────────────────────────────────────────┘
```

MVStore 的引入不仅仅是性能的提升。更重要的是，
它为 H2 未来的架构演进奠定了基础。MVCC 事务模型使得 H2 可以支持更高级的并发控制。COW B-Tree 的无锁读特性使得 H2 在纯读场景下具有接近内存数据库的性能。而原子提交机制消除了传统数据库需要维护独立 WAL 的复杂性。这些改进共同构成了 H2 v2.x 相较于 v1.x 的质的飞跃。

## 2.5 本章小结

- H2 的八层架构（接入层（JDBC+Server）→ 引擎层 → SQL 处理层（Command+Expression）→ 存储抽象层（Table/Index）→ 存储引擎层（MVStore）→ 文件系统层）严格遵循单向依赖和接口隔离原则。JDBC 层采用薄封装设计。Server 层通过 Service 接口统一管理三种协议。两者共享完全相同的引擎执行路径。这一路径实现了接入方式与核心逻辑的彻底解耦。

- Engine 层以 Database 为中枢管理全局生命周期。SessionLocal 为每个连接维护独立的事务状态与锁集合。Command 层通过手写递归下降解析器（9300+ 行 Parser）将 SQL 文本编译为 Prepared 子类。这实现了 SQL 解析与执行调度的清晰分离。

- Expression 层基于组合模式实现表达式求值，三层接口设计将编译期列绑定、常量折叠与运行期递归求值严格分离。这三层接口就是 mapColumns → optimize → getValue。每个表达式节点只关注自身运算逻辑，使得表达式树可独立优化。

- Table/Index 层定义了存储的核心抽象接口。Command 层与 Expression 层完全面向这些接口编程。它们不依赖任何存储引擎细节。这一设计使得 v1.x 的 PageStore 到 v2.x 的 MVStore 的架构升级对上层的 88% 以上源码完全透明。

- MVStore 层以无锁读取和 COW（Copy-on-Write）写入为核心设计。无锁读由 AtomicReference 原子切换 B-Tree 根引用支撑。读操作永不阻塞，写操作通过 CAS 原子提交。MVStore 层无需独立 WAL。崩溃恢复时间仅为 PageStore 的 10%-30%。

- 模块依赖关系图表明各层之间存在严格的有向无环依赖。value 包是最基础的被依赖节点，engine 包是核心枢纽，store.fs 位于层次最底层。这种依赖结构是 H2 长期可维护性的关键保障。

- 各层通过精心定义的设计模式（JDBC 的适配器模式、Server 的多态服务模式、Command 的模板方法模式、Expression 的组合模式、Table/Index 的策略模式、FilePath 的策略模式加装饰器模式）实现了关注点分离与可扩展性。

以上八层架构和模块划分构成了第3章《核心包结构详解》逐层深入的基础。第3章将沿着本章定义的层次结构展开。它逐层分析每个 `org.h2` 子包的核心类、接口设计和依赖关系。

## 2.6 常见误区

- **误区**：`Database` 初始化时会在 MVStore 与 PageStore 之间选一个。旧引擎只是默认关掉了。
  **为什么**：`if (dbSettings.mvStore)` 的另一半没有实现，直接抛 `UnsupportedOperationException`（`Database.java:333`）；这棵树里也没有 PageStore 类，只剩注释里的历史提及（`IsolationLevel.java:47`）。
  所以 2.4 的对照要读成「已经完成的迁移」，不能当成一个可切换的开关。

- **误区**：依赖矩阵是编译器保证的，越层调用根本写不出来。
  **为什么**：没有 `module-info`，所有包在同一个 jar 里互相可见，矩阵是梳理出来的约定。反例就在存储引擎层：`MVDelegateIndex` 直接 import 了 SQL 层第4章的 `AllColumnsForPlan`（`MVDelegateIndex.java:10`）。
  所以发现越层引用靠评审与检查脚本，不靠编译失败。

## 2.7 延伸思考

**1. 🟢★ Server 层用 Service 接口统一管理三种协议，JDBC 层却是薄封装。这两种接入方式在「共享同一条执行路径」上是如何做到的？**

> 提示：看 §2.1 接入层的两个子层，比较「协议适配发生在哪一步」与「是否复用了 Database 实例」两个维度。

> 回顾：§2.1 八层架构详解 + §2.3 各层关键接口中的 Service 定义。

**2. 🔵★★ Expression 的三层接口 mapColumns → optimize → getValue 把编译期与运行期严格分开。请说明每一步各能修复哪些信息，以及为什么常量折叠只能发生在 optimize 之后。**

> 提示：mapColumns 解决的是「列在哪里」，optimize 解决的是「这个表达式是否还需要运行时计算」。getValue 才允许访问行数据；常量折叠需要前两步的结果都已确定。

> 回顾：§2.3 各层关键接口 + §1.2 跨层数据流中的编译期划分。

**3. 🔵★★ 模块依赖关系被描述为严格的有向无环图，其中 value 包是最基础的被依赖节点。若在 value 包中引入一个对 engine 包的工具方法，会首先在哪几类门禁或测试上暴露问题？**

> 提示：从「编译顺序」「包级测试隔离」「架构门禁的依赖方向检查」三个角度各想一条可观察的症状。

> 回顾：§2.2 模块依赖关系 + §2.4 MVStore 替换的分层意义。

**4. 🟠★★★ Table/Index 抽象让 PageStore 到 MVStore 的替换对上层 88% 以上源码透明。请设计一个判据，用来说明「这次替换真的没有穿透到 Command 层」——你会检查哪些类、哪些方法签名、哪些调用点？**

> 提示：把「透明」翻译成可核对的清单：Command 层是否出现具体的存储引擎类型、是否出现 MVStore 专有的键值结构、是否依赖引擎特有的提交语义。

> 回顾：§2.4 MVStore 替换 PageStore 的分层意义 + §2.3 各层关键接口中 Table/Index 的策略模式。

## 2.8 延展阅读

- H2 官方文档《Architecture》(`h2/src/docsrc/html/architecture.html`) — 官方架构分层说明
- H2 官方文档《Features》(`h2/src/docsrc/html/features.html`) — 完整特性列表与连接模式说明
- 本书第3章《核心包结构详解》 — 各层对应包的详细类分析
- 本书第4-5章《核心模块与流程》 — Command/Expression/Table-Index 层的流程详解
- 本书第6章《H2 数据库核心算法分析》 — B-Tree、MVCC 等底层算法基础

<!-- generated:types-1 -->

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `CompressLZF` | 473 | 4 | This class implements the LZF lossless data compression algorithm. |
| `LZFInputStream` | 133 | 2 | An input stream to read from an LZF stream. |
| `LZFOutputStream` | 102 | 3 | An output stream to write an LZF stream. |
| `CompressDeflate` | 95 | 4 | This is a wrapper class for the Deflater class. |
| `Compressor` | 68 | 4 | Each data compression algorithm must implement this interface. |
| `CompressNo` | 37 | 4 | This class implements a data compression algorithm that does in fact not compress. |
<!-- /generated -->

<!-- generated:type-list -->

公开入口数列与 §2.8.3 的入口清单一致；公开实质单元清单另见下一小节。

| 包 | 类型 | 函数 | 常量 | 公开入口 |
| --- | --- | --- | --- | --- |
| `org.h2.compress` | 6 | 0 | 0 | 21 |
| `org.h2.jdbcx` | 7 | 0 | 0 | 61 |
| `org.h2` | 1 | 0 | 0 | 11 |
| `org.h2.server` | 4 | 0 | 0 | 30 |
| `org.h2.mode` | 16 | 0 | 0 | 44 |
| `org.h2.server.pg` | 2 | 0 | 0 | 15 |
| `org.h2.jmx` | 3 | 0 | 0 | 31 |
| `org.h2.security.auth.impl` | 5 | 0 | 0 | 11 |
<!-- /generated -->

<!-- generated:coords -->

本章范围内共 224 个公开入口，下表列出前 20 项入口与源码坐标；其余入口列在表后。

| 入口 | 源码坐标 | 职责/用途 |
| --- | --- | --- |
| `CompressLZF.compress()` | `org/h2/compress/CompressLZF.java:158` | 公开入口（源码未附职责注释） |
| `CompressLZF.expand()` | `org/h2/compress/CompressLZF.java:370` | 公开入口（源码未附职责注释） |
| `CompressLZF.getAlgorithm()` | `org/h2/compress/CompressLZF.java:469` | 公开入口（源码未附职责注释） |
| `CompressLZF.setOptions()` | `org/h2/compress/CompressLZF.java:116` | 公开入口（源码未附职责注释） |
| `LZFInputStream.close()` | `org/h2/compress/LZFInputStream.java:129` | 公开入口（源码未附职责注释） |
| `LZFInputStream.read()` | `org/h2/compress/LZFInputStream.java:85` | 公开入口（源码未附职责注释） |
| `LZFOutputStream.close()` | `org/h2/compress/LZFOutputStream.java:97` | 公开入口（源码未附职责注释） |
| `LZFOutputStream.flush()` | `org/h2/compress/LZFOutputStream.java:91` | 公开入口（源码未附职责注释） |
| `LZFOutputStream.write()` | `org/h2/compress/LZFOutputStream.java:47` | 公开入口（源码未附职责注释） |
| `CompressDeflate.compress()` | `org/h2/compress/CompressDeflate.java:55` | 公开入口（源码未附职责注释） |
| `CompressDeflate.expand()` | `org/h2/compress/CompressDeflate.java:79` | 公开入口（源码未附职责注释） |
| `CompressDeflate.getAlgorithm()` | `org/h2/compress/CompressDeflate.java:74` | 公开入口（源码未附职责注释） |
| `CompressDeflate.setOptions()` | `org/h2/compress/CompressDeflate.java:33` | 公开入口（源码未附职责注释） |
| `Compressor.compress()` | `org/h2/compress/Compressor.java:46` | 公开入口（源码未附职责注释） |
| `Compressor.expand()` | `org/h2/compress/Compressor.java:58` | 公开入口（源码未附职责注释） |
| `Compressor.getAlgorithm()` | `org/h2/compress/Compressor.java:34` | 公开入口（源码未附职责注释） |
| `Compressor.setOptions()` | `org/h2/compress/Compressor.java:67` | 公开入口（源码未附职责注释） |
| `CompressNo.compress()` | `org/h2/compress/CompressNo.java:26` | 公开入口（源码未附职责注释） |
| `CompressNo.expand()` | `org/h2/compress/CompressNo.java:32` | 公开入口（源码未附职责注释） |
| `CompressNo.getAlgorithm()` | `org/h2/compress/CompressNo.java:16` | 公开入口（源码未附职责注释） |


```text
<!-- 围栏 ch1-2:CompressNo-0a7d2023 -->
`CompressNo.setOptions()` — `org/h2/compress/CompressNo.java:21`
`JdbcXAConnection.addConnectionEventListener()` — `org/h2/jdbcx/JdbcXAConnection.java:113`
`JdbcXAConnection.addStatementEventListener()` — `org/h2/jdbcx/JdbcXAConnection.java:365`
`JdbcXAConnection.close()` — `org/h2/jdbcx/JdbcXAConnection.java:71`
`JdbcXAConnection.commit()` — `org/h2/jdbcx/JdbcXAConnection.java:337`
`JdbcXAConnection.end()` — `org/h2/jdbcx/JdbcXAConnection.java:286`
`JdbcXAConnection.forget()` — `org/h2/jdbcx/JdbcXAConnection.java:245`
`JdbcXAConnection.getConnection()` — `org/h2/jdbcx/JdbcXAConnection.java:95`
`JdbcXAConnection.getTransactionTimeout()` — `org/h2/jdbcx/JdbcXAConnection.java:150`
`JdbcXAConnection.getXAResource()` — `org/h2/jdbcx/JdbcXAConnection.java:61`
`JdbcXAConnection.isSameRM()` — `org/h2/jdbcx/JdbcXAConnection.java:174`
`JdbcXAConnection.prepare()` — `org/h2/jdbcx/JdbcXAConnection.java:220`
`JdbcXAConnection.recover()` — `org/h2/jdbcx/JdbcXAConnection.java:188`
`JdbcXAConnection.removeConnectionEventListener()` — `org/h2/jdbcx/JdbcXAConnection.java:124`
`JdbcXAConnection.removeStatementEventListener()` — `org/h2/jdbcx/JdbcXAConnection.java:375`
`JdbcXAConnection.rollback()` — `org/h2/jdbcx/JdbcXAConnection.java:258`
`JdbcXAConnection.setTransactionTimeout()` — `org/h2/jdbcx/JdbcXAConnection.java:162`
`JdbcXAConnection.start()` — `org/h2/jdbcx/JdbcXAConnection.java:307`
`JdbcXAConnection.toString()` — `org/h2/jdbcx/JdbcXAConnection.java:383`
`JdbcDataSource.getConnection()` — `org/h2/jdbcx/JdbcDataSource.java:154`
`JdbcDataSource.getDescription()` — `org/h2/jdbcx/JdbcDataSource.java:281`
`JdbcDataSource.getLogWriter()` — `org/h2/jdbcx/JdbcDataSource.java:131`
`JdbcDataSource.getLoginTimeout()` — `org/h2/jdbcx/JdbcDataSource.java:107`
`JdbcDataSource.getParentLogger()` — `org/h2/jdbcx/JdbcDataSource.java:407`
`JdbcDataSource.getPassword()` — `org/h2/jdbcx/JdbcDataSource.java:251`
`JdbcDataSource.getPooledConnection()` — `org/h2/jdbcx/JdbcDataSource.java:351`
`JdbcDataSource.getReference()` — `org/h2/jdbcx/JdbcDataSource.java:302`
`JdbcDataSource.getURL()` — `org/h2/jdbcx/JdbcDataSource.java:181`
`JdbcDataSource.getUrl()` — `org/h2/jdbcx/JdbcDataSource.java:203`
`JdbcDataSource.getUser()` — `org/h2/jdbcx/JdbcDataSource.java:261`
`JdbcDataSource.getXAConnection()` — `org/h2/jdbcx/JdbcDataSource.java:320`
`JdbcDataSource.isWrapperFor()` — `org/h2/jdbcx/JdbcDataSource.java:399`
`JdbcDataSource.setDescription()` — `org/h2/jdbcx/JdbcDataSource.java:291`
`JdbcDataSource.setLogWriter()` — `org/h2/jdbcx/JdbcDataSource.java:143`
`JdbcDataSource.setLoginTimeout()` — `org/h2/jdbcx/JdbcDataSource.java:120`
`JdbcDataSource.setPassword()` — `org/h2/jdbcx/JdbcDataSource.java:225`
`JdbcDataSource.setPasswordChars()` — `org/h2/jdbcx/JdbcDataSource.java:235`
`JdbcDataSource.setURL()` — `org/h2/jdbcx/JdbcDataSource.java:191`
`JdbcDataSource.setUrl()` — `org/h2/jdbcx/JdbcDataSource.java:215`
`JdbcDataSource.setUser()` — `org/h2/jdbcx/JdbcDataSource.java:271`
`JdbcDataSource.toString()` — `org/h2/jdbcx/JdbcDataSource.java:415`
`JdbcDataSource.unwrap()` — `org/h2/jdbcx/JdbcDataSource.java:381`
`JdbcConnectionPool.connectionClosed()` — `org/h2/jdbcx/JdbcConnectionPool.java:277`
`JdbcConnectionPool.connectionErrorOccurred()` — `org/h2/jdbcx/JdbcConnectionPool.java:287`
`JdbcConnectionPool.create()` — `org/h2/jdbcx/JdbcConnectionPool.java:97`
`JdbcConnectionPool.dispose()` — `org/h2/jdbcx/JdbcConnectionPool.java:169`
`JdbcConnectionPool.getActiveConnections()` — `org/h2/jdbcx/JdbcConnectionPool.java:299`
`JdbcConnectionPool.getConnection()` — `org/h2/jdbcx/JdbcConnectionPool.java:192`
`JdbcConnectionPool.getLogWriter()` — `org/h2/jdbcx/JdbcConnectionPool.java:307`
`JdbcConnectionPool.getLoginTimeout()` — `org/h2/jdbcx/JdbcConnectionPool.java:146`
`JdbcConnectionPool.getMaxConnections()` — `org/h2/jdbcx/JdbcConnectionPool.java:136`
`JdbcConnectionPool.getParentLogger()` — `org/h2/jdbcx/JdbcConnectionPool.java:353`
`JdbcConnectionPool.isWrapperFor()` — `org/h2/jdbcx/JdbcConnectionPool.java:345`
`JdbcConnectionPool.setLogWriter()` — `org/h2/jdbcx/JdbcConnectionPool.java:315`
`JdbcConnectionPool.setLoginTimeout()` — `org/h2/jdbcx/JdbcConnectionPool.java:158`
`JdbcConnectionPool.setMaxConnections()` — `org/h2/jdbcx/JdbcConnectionPool.java:124`
`JdbcConnectionPool.unwrap()` — `org/h2/jdbcx/JdbcConnectionPool.java:327`
`JdbcDataSourceFactory.getObjectInstance()` — `org/h2/jdbcx/JdbcDataSourceFactory.java:56`
`JdbcDataSourceFactory.getTraceSystem()` — `org/h2/jdbcx/JdbcDataSourceFactory.java:82`
`JdbcXid.getBranchQualifier()` — `org/h2/jdbcx/JdbcXid.java:73`
`JdbcXid.getFormatId()` — `org/h2/jdbcx/JdbcXid.java:62`
`JdbcXid.getGlobalTransactionId()` — `org/h2/jdbcx/JdbcXid.java:84`
`Driver.acceptsURL()` — `org/h2/Driver.java:76`
`Driver.connect()` — `org/h2/Driver.java:55`
`Driver.getMajorVersion()` — `org/h2/Driver.java:95`
`Driver.getMinorVersion()` — `org/h2/Driver.java:106`
`Driver.getParentLogger()` — `org/h2/Driver.java:138`
`Driver.getPropertyInfo()` — `org/h2/Driver.java:119`
`Driver.jdbcCompliant()` — `org/h2/Driver.java:130`
`Driver.load()` — `org/h2/Driver.java:146`
`Driver.setDefaultConnection()` — `org/h2/Driver.java:178`
`Driver.setThreadContextClassLoader()` — `org/h2/Driver.java:190`
`Driver.unload()` — `org/h2/Driver.java:161`
`TcpServerThread.run()` — `org/h2/server/TcpServerThread.java:84`
`TcpServer.checkKeyAndGetDatabaseName()` — `org/h2/server/TcpServer.java:512`
`TcpServer.getAllowOthers()` — `org/h2/server/TcpServer.java:420`
`TcpServer.getManagementDbName()` — `org/h2/server/TcpServer.java:83`
`TcpServer.getName()` — `org/h2/server/TcpServer.java:430`
`TcpServer.getPort()` — `org/h2/server/TcpServer.java:204`
`TcpServer.getSSL()` — `org/h2/server/TcpServer.java:214`
`TcpServer.getType()` — `org/h2/server/TcpServer.java:425`
`TcpServer.getURL()` — `org/h2/server/TcpServer.java:199`
`TcpServer.init()` — `org/h2/server/TcpServer.java:166`
`TcpServer.isDaemon()` — `org/h2/server/TcpServer.java:523`
`TcpServer.isRunning()` — `org/h2/server/TcpServer.java:285`
`TcpServer.listen()` — `org/h2/server/TcpServer.java:254`
`TcpServer.setShutdownHandler()` — `org/h2/server/TcpServer.java:118`
`TcpServer.shutdown()` — `org/h2/server/TcpServer.java:448`
`TcpServer.start()` — `org/h2/server/TcpServer.java:238`
`TcpServer.stop()` — `org/h2/server/TcpServer.java:302`
`TcpServer.stopServer()` — `org/h2/server/TcpServer.java:349`
`Service.getAllowOthers()` — `org/h2/server/Service.java:64`
`Service.getName()` — `org/h2/server/Service.java:71`
`Service.getPort()` — `org/h2/server/Service.java:85`
`Service.getType()` — `org/h2/server/Service.java:78`
`Service.getURL()` — `org/h2/server/Service.java:31`
`Service.init()` — `org/h2/server/Service.java:24`
`Service.isDaemon()` — `org/h2/server/Service.java:92`
`Service.isRunning()` — `org/h2/server/Service.java:57`
`Service.listen()` — `org/h2/server/Service.java:44`
`Service.start()` — `org/h2/server/Service.java:38`
`Service.stop()` — `org/h2/server/Service.java:49`
`ShutdownHandler.shutdown()` — `org/h2/server/ShutdownHandler.java:16`
`PgCatalogTable.generateRows()` — `org/h2/mode/PgCatalogTable.java:336`
`PgCatalogTable.getMaxDataModificationId()` — `org/h2/mode/PgCatalogTable.java:680`
`FunctionsPostgreSQL.getFunction()` — `org/h2/mode/FunctionsPostgreSQL.java:142`
`FunctionsPostgreSQL.getValue()` — `org/h2/mode/FunctionsPostgreSQL.java:211`
`FunctionsPostgreSQL.optimize()` — `org/h2/mode/FunctionsPostgreSQL.java:189`
`ToDateParser.toDate()` — `org/h2/mode/ToDateParser.java:353`
`ToDateParser.toString()` — `org/h2/mode/ToDateParser.java:303`
`ToDateParser.toTimestamp()` — `org/h2/mode/ToDateParser.java:327`
`ToDateParser.toTimestampTz()` — `org/h2/mode/ToDateParser.java:340`
`FunctionsMySQL.fromUnixTime()` — `org/h2/mode/FunctionsMySQL.java:120`
`FunctionsMySQL.getFunction()` — `org/h2/mode/FunctionsMySQL.java:155`
`FunctionsMySQL.getValue()` — `org/h2/mode/FunctionsMySQL.java:203`
`FunctionsMySQL.optimize()` — `org/h2/mode/FunctionsMySQL.java:193`
`FunctionsMySQL.unixTimestamp()` — `org/h2/mode/FunctionsMySQL.java:98`
`ModeFunction.doneWithParameters()` — `org/h2/mode/ModeFunction.java:182`
`ModeFunction.getCompatibilityDateTimeValueFunction()` — `org/h2/mode/ModeFunction.java:82`
`ModeFunction.getFunction()` — `org/h2/mode/ModeFunction.java:43`
`ModeFunction.getName()` — `org/h2/mode/ModeFunction.java:204`
`ModeFunction.isEverything()` — `org/h2/mode/ModeFunction.java:209`
`FunctionsMSSQLServer.getFunction()` — `org/h2/mode/FunctionsMSSQLServer.java:69`
`FunctionsMSSQLServer.getValue()` — `org/h2/mode/FunctionsMSSQLServer.java:98`
`FunctionsMSSQLServer.optimize()` — `org/h2/mode/FunctionsMSSQLServer.java:127`
`FunctionsOracle.getFunction()` — `org/h2/mode/FunctionsOracle.java:55`
`FunctionsOracle.getValue()` — `org/h2/mode/FunctionsOracle.java:102`
`FunctionsOracle.optimize()` — `org/h2/mode/FunctionsOracle.java:86`
`DefaultNullOrdering.addExplicitNullOrdering()` — `org/h2/mode/DefaultNullOrdering.java:73`
`DefaultNullOrdering.compareNull()` — `org/h2/mode/DefaultNullOrdering.java:90`
`DefaultNullOrdering.valueOf()` — `org/h2/mode/DefaultNullOrdering.java:49`
`Regclass.getCost()` — `org/h2/mode/Regclass.java:78`
`Regclass.getType()` — `org/h2/mode/Regclass.java:59`
`Regclass.getUnenclosedSQL()` — `org/h2/mode/Regclass.java:73`
`Regclass.getValue()` — `org/h2/mode/Regclass.java:32`
`Regclass.optimize()` — `org/h2/mode/Regclass.java:64`
`FunctionsDB2Derby.getFunction()` — `org/h2/mode/FunctionsDB2Derby.java:42`
`FunctionsDB2Derby.getValue()` — `org/h2/mode/FunctionsDB2Derby.java:52`
`FunctionsDB2Derby.optimize()` — `org/h2/mode/FunctionsDB2Derby.java:62`
`FunctionsLegacy.getFunction()` — `org/h2/mode/FunctionsLegacy.java:40`
`FunctionsLegacy.getValue()` — `org/h2/mode/FunctionsLegacy.java:53`
`FunctionsLegacy.optimize()` — `org/h2/mode/FunctionsLegacy.java:64`
`OnDuplicateKeyValues.getCost()` — `org/h2/mode/OnDuplicateKeyValues.java:60`
`OnDuplicateKeyValues.getType()` — `org/h2/mode/OnDuplicateKeyValues.java:55`
`OnDuplicateKeyValues.getUnenclosedSQL()` — `org/h2/mode/OnDuplicateKeyValues.java:41`
`OnDuplicateKeyValues.getValue()` — `org/h2/mode/OnDuplicateKeyValues.java:32`
`OnDuplicateKeyValues.isEverything()` — `org/h2/mode/OnDuplicateKeyValues.java:46`
`PgServerThread.run()` — `org/h2/server/pg/PgServerThread.java:195`
`PgServer.checkKeyAndGetDatabaseName()` — `org/h2/server/pg/PgServer.java:495`
`PgServer.convertType()` — `org/h2/server/pg/PgServer.java:403`
`PgServer.formatType()` — `org/h2/server/pg/PgServer.java:318`
`PgServer.getAllowOthers()` — `org/h2/server/pg/PgServer.java:294`
`PgServer.getName()` — `org/h2/server/pg/PgServer.java:304`
`PgServer.getPort()` — `org/h2/server/pg/PgServer.java:162`
`PgServer.getType()` — `org/h2/server/pg/PgServer.java:299`
`PgServer.getURL()` — `org/h2/server/pg/PgServer.java:157`
`PgServer.init()` — `org/h2/server/pg/PgServer.java:91`
`PgServer.isDaemon()` — `org/h2/server/pg/PgServer.java:506`
`PgServer.isRunning()` — `org/h2/server/pg/PgServer.java:258`
`PgServer.listen()` — `org/h2/server/pg/PgServer.java:194`
`PgServer.start()` — `org/h2/server/pg/PgServer.java:179`
`PgServer.stop()` — `org/h2/server/pg/PgServer.java:228`
`DatabaseInfo.getCacheSize()` — `org/h2/jmx/DatabaseInfo.java:163`
`DatabaseInfo.getCacheSizeMax()` — `org/h2/jmx/DatabaseInfo.java:148`
`DatabaseInfo.getFileReadCount()` — `org/h2/jmx/DatabaseInfo.java:131`
`DatabaseInfo.getFileSize()` — `org/h2/jmx/DatabaseInfo.java:139`
`DatabaseInfo.getFileWriteCount()` — `org/h2/jmx/DatabaseInfo.java:123`
`DatabaseInfo.getMode()` — `org/h2/jmx/DatabaseInfo.java:108`
`DatabaseInfo.getTraceLevel()` — `org/h2/jmx/DatabaseInfo.java:113`
`DatabaseInfo.getVersion()` — `org/h2/jmx/DatabaseInfo.java:171`
`DatabaseInfo.isExclusive()` — `org/h2/jmx/DatabaseInfo.java:98`
`DatabaseInfo.isReadOnly()` — `org/h2/jmx/DatabaseInfo.java:103`
`DatabaseInfo.listSessions()` — `org/h2/jmx/DatabaseInfo.java:185`
`DatabaseInfo.listSettings()` — `org/h2/jmx/DatabaseInfo.java:176`
`DatabaseInfo.registerMBean()` — `org/h2/jmx/DatabaseInfo.java:69`
`DatabaseInfo.setCacheSizeMax()` — `org/h2/jmx/DatabaseInfo.java:156`
`DatabaseInfo.setTraceLevel()` — `org/h2/jmx/DatabaseInfo.java:118`
`DatabaseInfo.unregisterMBean()` — `org/h2/jmx/DatabaseInfo.java:89`
`DatabaseInfoMBean.getCacheSize()` — `org/h2/jmx/DatabaseInfoMBean.java:78`
`DatabaseInfoMBean.getCacheSizeMax()` — `org/h2/jmx/DatabaseInfoMBean.java:64`
`DatabaseInfoMBean.getFileReadCount()` — `org/h2/jmx/DatabaseInfoMBean.java:50`
`DatabaseInfoMBean.getFileSize()` — `org/h2/jmx/DatabaseInfoMBean.java:57`
`DatabaseInfoMBean.getFileWriteCount()` — `org/h2/jmx/DatabaseInfoMBean.java:43`
`DatabaseInfoMBean.getMode()` — `org/h2/jmx/DatabaseInfoMBean.java:36`
`DatabaseInfoMBean.getTraceLevel()` — `org/h2/jmx/DatabaseInfoMBean.java:92`
`DatabaseInfoMBean.getVersion()` — `org/h2/jmx/DatabaseInfoMBean.java:85`
`DatabaseInfoMBean.isExclusive()` — `org/h2/jmx/DatabaseInfoMBean.java:21`
`DatabaseInfoMBean.isReadOnly()` — `org/h2/jmx/DatabaseInfoMBean.java:28`
`DatabaseInfoMBean.listSessions()` — `org/h2/jmx/DatabaseInfoMBean.java:114`
`DatabaseInfoMBean.listSettings()` — `org/h2/jmx/DatabaseInfoMBean.java:106`
`DatabaseInfoMBean.setCacheSizeMax()` — `org/h2/jmx/DatabaseInfoMBean.java:71`
`DatabaseInfoMBean.setTraceLevel()` — `org/h2/jmx/DatabaseInfoMBean.java:99`
`DocumentedMBean.DocumentedMBean()` — `org/h2/jmx/DocumentedMBean.java:34`
`LdapCredentialsValidator.buildBindDn()`
`org/h2/security/auth/impl/LdapCredentialsValidator.java:92`
`LdapCredentialsValidator.configure()`
`org/h2/security/auth/impl/LdapCredentialsValidator.java:41`
`LdapCredentialsValidator.validateCredentials()`
`org/h2/security/auth/impl/LdapCredentialsValidator.java:50`
`JaasCredentialsValidator.configure()`
`org/h2/security/auth/impl/JaasCredentialsValidator.java:51`
`JaasCredentialsValidator.validateCredentials()`
`org/h2/security/auth/impl/JaasCredentialsValidator.java:77`
`StaticUserCredentialsValidator.configure()`
`org/h2/security/auth/impl/StaticUserCredentialsValidator.java:60`
`StaticUserCredentialsValidator.validateCredentials()`
`org/h2/security/auth/impl/StaticUserCredentialsValidator.java:44`
`StaticRolesMapper.configure()` — `org/h2/security/auth/impl/StaticRolesMapper.java:39`
`StaticRolesMapper.mapUserToRoles()` — `org/h2/security/auth/impl/StaticRolesMapper.java:47`
`AssignRealmNameRole.configure()` — `org/h2/security/auth/impl/AssignRealmNameRole.java:39`
`AssignRealmNameRole.mapUserToRoles()` — `org/h2/security/auth/impl/AssignRealmNameRole.java:44`
```
<!-- /generated -->

<!-- generated:failure -->

可恢复的错误返回见机制事实表。`org.h2.compress`（3 条）、`org.h2.jdbcx`（3 条）、`org.h2`（3 条）、`org.h2.server`（3 条）、`org.h2.mode`（2 条）、
`org.h2.server.pg`（2 条）、`org.h2.jmx`（2 条）、`org.h2.security.auth.impl`（2 条）；其余 177 条不在表内。

| 类型 | 抛出方式 | 触发点 | 源码坐标 |
| --- | --- | --- | --- |
| `DataUtils` | `throw` | UNSUPPORTED_COMPRESSION_OPTIONS_1 | `org/h2/compress/CompressDeflate.java:50` |
| `IllegalArgumentException` | `throw` | Invalid maxConnections value: | `org/h2/jdbcx/JdbcConnectionPool.java:126` |
| `SQLException` | 声明 `throws` | — | `org/h2/Driver.java:55` |
| `Exception` | 声明 `throws` | — | `org/h2/server/Service.java:24` |
| `DbException` | `throw` | getInternalError | `org/h2/mode/FunctionsDB2Derby.java:57` |
| `DbException` | `throw` | WRONG_USER_OR_PASSWORD | `org/h2/server/pg/PgServer.java:502` |
| `IllegalArgumentException` | `throw` | Argument 'database' must not be null | `org/h2/jmx/DatabaseInfo.java:39` |
| `AuthenticationException` | 声明 `throws` | — | `org/h2/security/auth/impl/AssignRealmNameRole.java:44` |
| `DataFormatException` | `throw` | — | `org/h2/compress/CompressDeflate.java:87` |
| `SQLException` | 声明 `throws` | — | `org/h2/jdbcx/JdbcConnectionPool.java:192` |
| `DbException` | `throw` | URL_FORMAT_ERROR_2 | `org/h2/Driver.java:57` |
| `SQLException` | 声明 `throws` | — | `org/h2/server/Service.java:38` |
| `DbException` | `throw` | getInternalError | `org/h2/mode/FunctionsDB2Derby.java:68` |
| `IOException` | 声明 `throws` | — | `org/h2/server/pg/PgServerThread.java:215` |
| `JMException` | 声明 `throws` | — | `org/h2/jmx/DatabaseInfo.java:53` |
| `IOException` | 声明 `throws` | — | `org/h2/security/auth/impl/JaasCredentialsValidator.java:64` |
| `DataUtils` | `throw` | COMPRESSION_ERROR | `org/h2/compress/CompressDeflate.java:90` |
| `SQLException` | `throw` | Login timeout | `org/h2/jdbcx/JdbcConnectionPool.java:216` |
| `SQLException` | 声明 `throws` | — | `org/h2/Driver.java:76` |
| `SQLException` | 声明 `throws` | — | `org/h2/server/TcpServer.java:87` |
<!-- /generated -->

<!-- generated:paths -->

下表按跳数降序列出 20 条，另有 123 条未列。第2章按跳数降序下表最多列出 20 行，其余 123 条不在表内。

| 入口 | 关键一跳/终点 | 跳数 | 终点坐标 | 中间跳调用点 |
| --- | --- | --- | --- | --- |
| `getUnenclosedSQL` · `org/h2/mode/OnDuplicateKeyValues.java:41` | 静态解析中断于 `String.length` | 3 | — | `Column.getSQL`（`org/h2/mode/OnDuplicateKeyValues.java:42`） → `ParserBase.quoteIdentifier`（`org/h2/table/Column.java:314`） |
| `optimize` · `org/h2/mode/FunctionsMSSQLServer.java:127` | `TypeInfo.getValueType` · `org/h2/value/TypeInfo.java:998` | 3 | `org/h2/value/TypeInfo.java:998` | `CoalesceFunction.optimize`（`org/h2/mode/FunctionsMSSQLServer.java:134`） → `TypeInfo.getHigherType`（`org/h2/expression/function/CoalesceFunction.java:130`） |
| `getCacheSize` · `org/h2/jmx/DatabaseInfo.java:163` | `CacheLongKeyLIRS.getUsedMemory` · `org/h2/mvstore/cache/CacheLongKeyLIRS.java:282` | 3 | `org/h2/mvstore/cache/CacheLongKeyLIRS.java:282` | `MVStore.getCacheSizeUsed`（`org/h2/jmx/DatabaseInfo.java:165`） → `FileStore.getCacheSizeUsed`（`org/h2/mvstore/MVStore.java:1246`） |
| `getCacheSizeMax` · `org/h2/jmx/DatabaseInfo.java:148` | `CacheLongKeyLIRS.getMaxMemory` · `org/h2/mvstore/cache/CacheLongKeyLIRS.java:315` | 3 | `org/h2/mvstore/cache/CacheLongKeyLIRS.java:315` | `MVStore.getCacheSize`（`org/h2/jmx/DatabaseInfo.java:150`） → `FileStore.getCacheSize`（`org/h2/mvstore/MVStore.java:1235`） |
| `close` · `org/h2/jdbcx/JdbcXAConnection.java:71` | 静态解析中断于 `refs.remove` | 2 | — | `JdbcConnection.close`（`org/h2/jdbcx/JdbcXAConnection.java:80`） |
| `start` · `org/h2/jdbcx/JdbcXAConnection.java:307` | 静态解析中断于 `ReentrantLock.lock` | 2 | — | `JdbcConnection.setAutoCommit`（`org/h2/jdbcx/JdbcXAConnection.java:322`） |
| `generateRows` · `org/h2/mode/PgCatalogTable.java:336` | `TypeInfo.getValueType` · `org/h2/value/TypeInfo.java:998` | 2 | `org/h2/value/TypeInfo.java:998` | `PgServer.convertType`（`org/h2/mode/PgCatalogTable.java:479`） |
| `getValue` · `org/h2/mode/CompatibilityDateTimeValueFunction.java:51` | `DateTimeUtils.decrementDateValue` · `org/h2/util/DateTimeUtils.java:959` | 2 | `org/h2/util/DateTimeUtils.java:959` | `DateTimeUtils.timestampTimeZoneAtOffset`（`org/h2/mode/CompatibilityDateTimeValueFunction.java:59`） |
| `getValue` · `org/h2/mode/FunctionsPostgreSQL.java:211` | `Value.getTypeName` · `org/h2/value/Value.java:417` | 2 | `org/h2/value/Value.java:417` | `PgServer.formatType`（`org/h2/mode/FunctionsPostgreSQL.java:226`） |
| `optimize` · `org/h2/mode/Regclass.java:64` | `Value.getValueType` · `org/h2/value/Value.java:445` | 2 | `org/h2/value/Value.java:445` | `ValueExpression.get`（`org/h2/mode/Regclass.java:67`） |
| `validateCredentials` · `org/h2/security/auth/impl/StaticUserCredentialsValidator.java:44` | `ConnectionInfo.getUserName` · `org/h2/engine/ConnectionInfo.java:499` | 2 | `org/h2/engine/ConnectionInfo.java:499` | `AuthenticationInfo.getUserName`（`org/h2/security/auth/impl/StaticUserCredentialsValidator.java:46`） |
| `commit` · `org/h2/jdbcx/JdbcXAConnection.java:337` | `JdbcConnection.createStatement` · `org/h2/jdbc/JdbcConnection.java:229` | 1 | `org/h2/jdbc/JdbcConnection.java:229` | — |
| `create` · `org/h2/jdbcx/JdbcConnectionPool.java:109` | `JdbcDataSource.setUser` · `org/h2/jdbcx/JdbcDataSource.java:271` | 1 | `org/h2/jdbcx/JdbcDataSource.java:271` | — |
| `getObjectInstance` · `org/h2/jdbcx/JdbcDataSourceFactory.java:56` | `JdbcDataSource.setUser` · `org/h2/jdbcx/JdbcDataSource.java:271` | 1 | `org/h2/jdbcx/JdbcDataSource.java:271` | — |
| `getObjectInstance` · `org/h2/jdbcx/JdbcDataSourceFactory.java:56` | `JdbcDataSource.setDescription` · `org/h2/jdbcx/JdbcDataSource.java:291` | 1 | `org/h2/jdbcx/JdbcDataSource.java:291` | — |
| `getObjectInstance` · `org/h2/jdbcx/JdbcDataSourceFactory.java:56` | `JdbcDataSource.setLoginTimeout` · `org/h2/jdbcx/JdbcDataSource.java:120` | 1 | `org/h2/jdbcx/JdbcDataSource.java:120` | — |
| `getObjectInstance` · `org/h2/jdbcx/JdbcDataSourceFactory.java:56` | `Trace.isDebugEnabled` · `org/h2/message/Trace.java:161` | 1 | `org/h2/message/Trace.java:161` | — |
| `prepare` · `org/h2/jdbcx/JdbcXAConnection.java:220` | `JdbcConnection.createStatement` · `org/h2/jdbc/JdbcConnection.java:229` | 1 | `org/h2/jdbc/JdbcConnection.java:229` | — |
| `recover` · `org/h2/jdbcx/JdbcXAConnection.java:188` | `JdbcConnection.createStatement` · `org/h2/jdbc/JdbcConnection.java:229` | 1 | `org/h2/jdbc/JdbcConnection.java:229` | — |
| `rollback` · `org/h2/jdbcx/JdbcXAConnection.java:258` | `JdbcConnection.createStatement` · `org/h2/jdbc/JdbcConnection.java:229` | 1 | `org/h2/jdbc/JdbcConnection.java:229` | — |
<!-- /generated -->

<!-- generated:invariants -->

注释一项由 never / always / must / 必须 / 绝不 / 只会 这组词匹配而来（`org/h2/compress/CompressLZF.java:27` 是命中的一例）：第2章下表只列检测到的条目，
并不是源码里全部的不变量。下表全部列出。

| 类型 | 内容 | 源码坐标 |
| --- | --- | --- |
| 注释 | `Copyright 2004-2026 H2 Group. Multiple-Licensed under the MPL 2.0, and the EPL 1.0…` | `org/h2/compress/CompressLZF.java:27` |
| 注释 | `Each data compression algorithm must implement this interface.` | `org/h2/compress/Compressor.java:10` |
| 注释 | `Retrieves a connection from the connection pool. If <code>maxConnections</code> connections are already in use, the…` | `org/h2/jdbcx/JdbcConnectionPool.java:183` |
| 注释 | `Get the list of prepared transaction branches. This method is called by the transaction manager during recovery.…` | `org/h2/jdbcx/JdbcXAConnection.java:184` |
| 注释 | `Start the service. This usually means create the server socket. This method must not block. @throws SQLException: on…` | `org/h2/server/Service.java:35` |
| 注释 | `catch this separately otherwise such errors will never hit the console` | `org/h2/server/TcpServerThread.java:183` |
| 注释 | `If this function always returns the same value for the same parameters.` | `org/h2/mode/FunctionInfo.java:39` |
| 注释 | `Creates new instance of built-in function information. @param name: the name of the function @param type: the function…` | `org/h2/mode/FunctionInfo.java:58` |
| 注释 | `An array element must be quoted when it is empty, contains a delimiter, a brace, a double quote, a backslash or white…` | `org/h2/server/pg/PgServerThread.java:93` |
<!-- /generated -->

<!-- generated:knowledge -->

下表汇总本章必须记住的类型，按包分组；规模与公开方法数用于排阅读顺序。

| 类型 | 包 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- | --- |
| `Driver` | `org.h2` | 205 | 11 | The database driver. |
<!-- /generated -->

<!-- generated:dep-detail -->

按 `import` 出现次数排序，数值越大耦合越深，重构窗口越窄。

| 来源包 | 目标包 | 次数 |
| --- | --- | --- |
| `org.h2.engine` | `org.h2` | 213 |
| `org.h2.engine` | `org.h2.command` | 7 |
| `org.h2.engine` | `org.h2.mvstore` | 7 |
<!-- /generated -->

<!-- generated:cross-index -->

第2章引用或共享的包如下；

| 包 | 主责章节 |
| --- | --- |
| `org.h2.compress` | 第1章《H2 总体架构》 |
| `org.h2.jdbcx` | 第1章《H2 总体架构》 |
| `org.h2` | 第1章《H2 总体架构》 |
| `org.h2.server` | 第1章《H2 总体架构》 |
| `org.h2.mode` | 第1章《H2 总体架构》 |
| `org.h2.server.pg` | 第1章《H2 总体架构》 |
| `org.h2.jmx` | 第1章《H2 总体架构》 |
| `org.h2.security.auth.impl` | 第1章《H2 总体架构》 |
| `org.h2.api` | 第3章《包结构与模块职责》 |
| `org.h2.bnf` | 第1章《H2 总体架构》 |
| `org.h2.bnf.context` | 第1章《H2 总体架构》 |
| `org.h2.command` | 第4章《模块边界与依赖治理》 |
| `org.h2.command.ddl` | 第7章《SQL 解析与执行》 |
| `org.h2.command.dml` | 第7章《SQL 解析与执行》 |
| `org.h2.command.query` | 第4章《模块边界与依赖治理》 |
| `org.h2.constraint` | 第1章《H2 总体架构》 |
| `org.h2.engine` | 第1章《H2 总体架构》 |
| `org.h2.expression` | 第7章《SQL 解析与执行》 |
| `org.h2.expression.aggregate` | 第7章《SQL 解析与执行》 |
| `org.h2.expression.analysis` | 第8章《查询优化器》 |
<!-- /generated -->

<!-- type-index:start -->
本章公开类型的源码范围索引：

- `org.h2.bnf`：`Bnf`（`Bnf.java:28-452`）、`BnfVisitor`（`BnfVisitor.java:13-82`）、`Rule`（`Rule.java:13-51`）、`RuleElement`（`RuleElement.java:15-120`）、`RuleExtension`（`RuleExtension.java:13-62`）、`RuleFixed`（`RuleFixed.java:13-257`）、`RuleHead`（`RuleHead.java:11-49`）、`RuleList`（`RuleList.java:16-106`）、`RuleOptional`（`RuleOptional.java:13-65`）、`RuleRepeat`（`RuleRepeat.java:13-74`）、`Sentence`（`Sentence.java:20-318`）
- `org.h2.bnf.context`：`DbColumn`（`DbColumn.java:16-132`）、`DbContents`（`DbContents.java:24-316`）、`DbContextRule`（`DbContextRule.java:26-476`）、`DbProcedure`（`DbProcedure.java:19-117`）、`DbSchema`（`DbSchema.java:24-201`）、`DbTableOrView`（`DbTableOrView.java:18-132`）
- `org.h2.compress`：`CompressDeflate`（`CompressDeflate.java:27-122`）、`CompressLZF`（`CompressLZF.java:86-558`）、`CompressNo`（`CompressNo.java:13-50`）、`Compressor`（`Compressor.java:12-80`）、`LZFInputStream`、`LZFOutputStream`
- `org.h2.constraint`：`Constraint`（`Constraint.java:24-251`）、`ConstraintActionType`（`ConstraintActionType.java:11-79`）、`ConstraintCheck`（`ConstraintCheck.java:27-191`）、`ConstraintDomain`（`ConstraintDomain.java:33-269`）、`ConstraintReferential`（`ConstraintReferential.java:33-654`）、`ConstraintUnique`（`ConstraintUnique.java:23-193`）、`DomainColumnResolver`（`DomainColumnResolver.java:17-89`）
- `org.h2.engine`：`CastDataProvider`（`CastDataProvider.java:15-68`）、`Comment`（`Comment.java:15-123`）、`ConnectionInfo`（`ConnectionInfo.java:33-833`）、`Constants`、`Database`（`Database.java:98-2665`）、`DbObject`（`DbObject.java:20-365`）、`Engine`（`Engine.java:33-475`）、`GeneratedKeysMode`（`GeneratedKeysMode.java:13-78`）、`IsolationLevel`（`IsolationLevel.java:15-177`）、`MetaRecord`（`MetaRecord.java:24-238`）、`Mode`（`Mode.java:21-796`）、`NullsDistinct`（`NullsDistinct.java:14-61`）、`Procedure`（`Procedure.java:14-46`）、`QueryStatisticsData`（`QueryStatisticsData.java:19-200`）、`Right`（`Right.java:17-208`）、`RightOwner`（`RightOwner.java:26-320`）、`Role`（`Role.java:16-96`）、`Session`（`Session.java:22-326`）、`SessionLocal`（`SessionLocal.java:77-2261`）、`SessionRemote`（`SessionRemote.java:54-1121`）、`Setting`（`Setting.java:14-91`）、`SettingsBase`（`SettingsBase.java:21-155`）、`SysProperties`（`SysProperties.java:32-474`）、`User`（`User.java:24-266`）、`UserBuilder`（`UserBuilder.java:10-46`）
- `org.h2.fulltext`：`FullText`（`FullText.java:46-1213`）、`FullTextLucene`（`FullTextLucene.java:64-871`）、`IndexInfo`
- `org.h2.jdbcx`：`JdbcConnectionPool`（`JdbcConnectionPool.java:66-424`）、`JdbcConnectionPoolBackwardsCompat`、`JdbcDataSource`（`JdbcDataSource.java:62-481`）、`JdbcDataSourceBackwardsCompat`、`JdbcDataSourceFactory`（`JdbcDataSourceFactory.java:24-114`）、`JdbcXAConnection`（`JdbcXAConnection.java:34-527`）、`JdbcXid`（`JdbcXid.java:18-107`）
- `org.h2.jmx`：`DatabaseInfo`（`DatabaseInfo.java:30-258`）、`DatabaseInfoMBean`（`DatabaseInfoMBean.java:14-130`）、`DocumentedMBean`（`DocumentedMBean.java:21-105`）
- `org.h2.message`：`DbException`（`DbException.java:45-824`）、`Trace`（`Trace.java:17-373`）、`TraceObject`（`TraceObject.java:19-422`）、`TraceSystem`（`TraceSystem.java:36-422`）、`TraceWriterAdapter`（`TraceWriterAdapter.java:24-100`）
- `org.h2.mode`：`DefaultNullOrdering`（`DefaultNullOrdering.java:15-117`）、`FormatTokenEnum`、`FunctionInfo`、`FunctionsDB2Derby`（`FunctionsDB2Derby.java:21-94`）、`FunctionsLegacy`（`FunctionsLegacy.java:19-88`）、`FunctionsMSSQLServer`（`FunctionsMSSQLServer.java:30-190`）、`FunctionsMySQL`（`FunctionsMySQL.java:35-295`）、`FunctionsOracle`（`FunctionsOracle.java:24-160`）、`FunctionsPostgreSQL`（`FunctionsPostgreSQL.java:41-435`）、`ModeFunction`（`ModeFunction.java:23-246`）、`OnDuplicateKeyValues`（`OnDuplicateKeyValues.java:20-84`）、`PgCatalogSchema`、`PgCatalogTable`（`PgCatalogTable.java:40-724`）、`Regclass`（`Regclass.java:25-107`）、`ToDateParser`（`ToDateParser.java:22-398`）
- `org.h2.security`：`AES`（`AES.java:14-341`）、`BlockCipher`（`BlockCipher.java:11-64`）、`CipherFactory`（`CipherFactory.java:44-314`）、`Fog`（`Fog.java:16-92`）、`SecureFileStore`（`SecureFileStore.java:20-135`）、`SHA256`（`SHA256.java:21-177`）、`SHA3`（`SHA3.java:17-307`）、`XTEA`（`XTEA.java:18-169`）
- `org.h2.security.auth`：`AuthConfigException`、`AuthenticationException`、`AuthenticationInfo`（`AuthenticationInfo.java:14-103`）、`Authenticator`（`Authenticator.java:14-48`）、`AuthenticatorFactory`（`AuthenticatorFactory.java:11-31`）、`ConfigProperties`（`ConfigProperties.java:17-132`）、`Configurable`（`Configurable.java:11-28`）、`DefaultAuthenticator`（`DefaultAuthenticator.java:53-426`）、`H2AuthConfig`（`H2AuthConfig.java:14-112`）、`H2AuthConfigXml`（`H2AuthConfigXml.java:26-170`）、`HasConfigProperties`（`HasConfigProperties.java:13-28`）、`PropertyConfig`（`PropertyConfig.java:11-51`）、`RealmConfig`（`RealmConfig.java:14-78`）、`UserToRolesMapperConfig`（`UserToRolesMapperConfig.java:16-62`）
- `org.h2.security.auth.impl`：`AssignRealmNameRole`（`AssignRealmNameRole.java:26-74`）、`JaasCredentialsValidator`（`JaasCredentialsValidator.java:32-117`）、`LdapCredentialsValidator`（`LdapCredentialsValidator.java:32-128`）、`StaticRolesMapper`（`StaticRolesMapper.java:27-78`）、`StaticUserCredentialsValidator`（`StaticUserCredentialsValidator.java:25-101`）
- `org.h2.server`：`Service`（`Service.java:16-110`）、`ShutdownHandler`（`ShutdownHandler.java:11-28`）、`TcpServer`（`TcpServer.java:41-568`）、`TcpServerThread`（`TcpServerThread.java:54-789`）
- `org.h2.server.pg`：`PgServer`（`PgServer.java:37-533`）
- `org.h2.server.web`：`ConnectionInfo`（`ConnectionInfo.java:15-81`）、`DbStarter`（`DbStarter.java:24-117`）、`JakartaDbStarter`（`JakartaDbStarter.java:24-117`）、`JakartaWebServlet`（`JakartaWebServlet.java:29-210`）、`PageParser`（`PageParser.java:20-377`）、`WebApp`（`WebApp.java:73-1939`）、`WebServer`（`WebServer.java:53-1053`）、`WebServlet`（`WebServlet.java:29-210`）
<!-- type-index:end -->
