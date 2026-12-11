> **本章导读**: 本章收束第 6 章，转向查询侧算法：基于代价的连接顺序选择、R-Tree 空间索引，以及把 SQL 文本变成语法树的递归下降解析。三者合起来解释了声明式 SQL 如何被转成可执行的访问路径。

> **本文件内容**：本篇是第6章《H2 数据库核心算法分析》的查询算法部分。它建立在前两篇的数据结构和存储算法基础上，集中讨论查询优化连接顺序（6.8）、空间索引 R-Tree（6.9）和 SQL 递归下降解析（6.10）。关注点从”数据如何组织和落盘”转向”SQL 请求如何被解析、优化，并映射到索引与存储结构”。完整算法索引见 ch6-1 开头的索引表。
{{glossary_ref_part}}
> **章节要点**:
> - 说明基于代价的连接顺序选择如何把候选排列压到可枚举的规模
> - 解释索引条件评估与表达式优化各自解决什么问题
> - 描述 R-Tree 在多维范围查询中的适用条件
> - 概括递归下降解析器把 SQL 文本转成语法树的三个阶段
>

## 6.16 查询优化连接顺序

### 6.8.1 核心描述

多表 JOIN 时，表的访问顺序直接影响查询性能（差异可达多个数量级）。H2 的 `Optimizer` 实现了三层策略，根据表数量自动选择最合适的算法，确保优化时间不会超过查询执行时间本身。关于 H2 优化器的完整框架详见第8章《查询优化器深度解读》。

**优化问题的本质：**

给定 N 张表的 JOIN，需要找到最优的访问顺序（排列）。全枚举的复杂度是 N!——N=10 时已是 3,628,800 个计划，N=12 时接近 5 亿。显然，对于超过 7 张表的查询，暴力枚举不可行。

**三层优化策略（`Optimizer.calculateBestPlan()`，`Optimizer.java:78-92`）：**

```java
// Optimizer.java:78-92
    private void calculateBestPlan(boolean isSelectCommand) {
        cost = -1;
        if (filters.length == 1) {
            testPlan(filters, isSelectCommand);
        } else {
            startNs = System.nanoTime();
            if (filters.length <= MAX_BRUTE_FORCE_FILTERS) {
                calculateBruteForceAll(isSelectCommand);
            } else {
                calculateBruteForceSome(isSelectCommand);
                random = new Random(0);
                calculateGenetic(isSelectCommand);
            }
        }
    }
```

分派只看三件事：表数为 1 时直接试计划；不超过 `MAX_BRUTE_FORCE_FILTERS`（7，`Optimizer.java:23`）时全排列暴力枚举；超过 7 表时先暴力枚举前几位、再用贪心补齐，然后跑遗传算法。遗传算法不是并行跑的——它与暴力/贪心串行，`random` 用固定种子 0，因此同一查询的计划可复现。两条分支的门槛 `MAX_BRUTE_FORCE = 2000` 定义在 `Optimizer.java:24`。它限制的是循环次数的量级，而不是表数。

**`getMaxBruteForceFilters()`（`Optimizer.java:68-75`）：**

```java
// Optimizer.java:68-75
    private static int getMaxBruteForceFilters(int filterCount) {
        int i = 0, j = filterCount, total = filterCount;
        while (j > 0 && total * (j * (j - 1) / 2) < MAX_BRUTE_FORCE) {
            j--;
            total *= j;
            i++;
        }
        return i;
```

循环每转一圈就把暴力枚举的前缀加一位：`total` 变成 `P(N, i)`。它乘上 `j * (j - 1) / 2` 就是"枚举前 i 个位置 × 贪心补齐剩余"的总步数。只要这个总步数低于 2000 就继续。N=10 时 `m=1`（10 × 9 × 8 / 2 = 360 < 2000，再往下一步 90 × 8 × 7 / 2 = 2520 越界）。N=8 时 `m=2`（336 × 5 × 4 / 2 = 3360 越界）。所以表越多，暴力枚举的前缀越短。

**成本计算（`Plan.calculateCost()`，`Plan.java:103-141`）：**

```java
// Plan.java:103-141
    public double calculateCost(SessionLocal session, AllColumnsForPlan allColumnsSet, boolean isSelectCommand) {
        Trace t = session.getTrace();
    // ...
        double cost = 1;
        boolean invalidPlan = false;
        for (int i = 0; i < allFilters.length; i++) {
            TableFilter tableFilter = allFilters[i];
    // ...
            PlanItem item = tableFilter.getBestPlanItem(session, allFilters, i, allColumnsSet, isSelectCommand);
            planItems.put(tableFilter, item);
    // ...
            cost += cost * item.cost;
            setEvaluatable(tableFilter, true);
            Expression on = tableFilter.getJoinCondition();
            if (on != null) {
                if (!on.isEverything(ExpressionVisitor.EVALUATABLE_VISITOR)) {
                    invalidPlan = true;
                    break;
                }
            }
    // ...
        }
        if (t.isDebugEnabled()) {
            session.getTrace().debug("Plan       : plan cost {0}", cost);
        }
        for (TableFilter f : allFilters) {
            setEvaluatable(f, false);
        }
        return cost;
    }
```

成本从 1 起算，每加一个表就乘上该表的 `PlanItem.cost` 再累加，即 `cost += cost * item.cost`。这个式子展开就是 `∏(1 + cost_i)`——多表 JOIN 的成本因此随表数复合增长，而不是线性相加。循环里还有一条硬约束：如果某张表的连接条件不能被判定为可求值（`ExpressionVisitor.EVALUATABLE_VISITOR`），整个计划作废。此时，成本置为 `Double.POSITIVE_INFINITY`，优化器便会换下一个排列。

**连接顺序优化的复杂度增长：**

```text
<!-- 围栏 ch6-3:JOIN-0fd0ea65 -->
表数量 (N) 与优化复杂度增长曲线：

  N     N! 个排列    暴力枚举可行?    暴力枚举代价
  ──────────────────────────────────────────────
  1       1           ✔               ~1 μs
  2       2           ✔               ~2 μs
  3       6           ✔               ~6 μs
  4       24          ✔               ~24 μs
  5       120         ✔               ~120 μs
  6       720         ✔               ~720 μs
  7       5040        ✔               ~5 ms
  8       40320       接近上限          ~40 ms
  9       362880      不可行            ~360 ms
  10      3628800     不可行            ~3.6 s
  12      479001600   不可行            ~8 分钟

  H2 的适配策略:
    1-7 张表: 暴力枚举, 7! = 5040 约 5ms
    8-10 张表: 混合策略 (暴力 + 贪心)
    10+ 张表: 贪心 + 遗传算法

  成本估算的准确度影响:
    cost = 1 + cost * item.cost
    成本模型是乘法累积的, 因此中间结果大小的
    估计偏差会指数级放大

  偏差示例:
    真实行数 = 1000, 估算行数 = 500
    5 表 JOIN 后: 实际成本 = ∏(1000) = 10^15
                 估算成本 = ∏(500) = 3.1*10^13
                 偏差约 32 倍
```

估算的绝对值偏差可达数十倍，但不同排列的相对排序仍然正确，优化器因此仍能选出最优或接近最优的计划。策略按表数分三段切换，越往后越靠启发式把优化时间压住，如图 6-67 所示。

**图 6-67: 三层优化策略的适用区间可视化**
![图 6-67: 三层优化策略的适用区间可视化](assets/diagrams/fig-6-67.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-67 -->
<!-- 示意：表数从 1 增到 15 时暴力枚举、混合策略与遗传算法的主导区间与优化时间（时长为量级估算） -->
策略选择随表数量 N 变化的适用区间：

  表数     暴力枚举      混合策略        遗传算法        优化时间
  ─────────────────────────────────────────────────────────────
  1        ████████                                    < 1 μs
  2        ████████                                    ~2 μs
  3        ████████                                    ~6 μs
  4        ████████                                    ~24 μs
  5        ████████                                    ~120 μs
  6        ████████                                    ~720 μs
  7        ████████  ─────                              ~5 ms
  8        █████───  ███████                           ~40 ms
  9        █████───  ███████  ──────                    ~200 ms
  10       ████────  ███████  ██████                    ~500 ms
  11       ────────  ███────  ██████                    ~1 s
  12       ────────  ██─────  ██████                    ~2 s
  15       ────────  ───────  ██████                    ~10 s

    ████ = 主导策略    ──── = 辅助策略

  各策略的时间复杂度曲线:

  时间
   ↑
   │    暴力枚举 O(N!)
   │      ╱
   │    ╱
   │  ╱
   │─────────────────────────── 混合策略 O(P(N,m)*(N-m)²)
   │    ╲                     ╱
   │     ╲                  ╱
   │      ╲               ╱
   │       ╲            ╱
   │        ╲         ╱
   │         ────────    遗传算法 O(500*N)
   │
   └──────────────────────────────────────▶ N (表数量)
   1  2  3  4  5  6  7  8  9  10  11  12

    1-7 表: 暴力枚举保证最优, 时间在可接受范围
    8-10 表: 混合策略限制搜索空间, 遗传算法并行辅助
    11+ 表: 贪心填充 + 遗传算法, canStop 防止过度优化
```

### 6.8.2 策略选择决策树

策略只由表数量决定：1 张表直接试、不超过 7 张全排列、再多就用贪心加遗传。

策略的选择只取决于表数量，`calculateBestPlan()` 是这一判断的入口：

```java
// Optimizer.java:78-92
    private void calculateBestPlan(boolean isSelectCommand) {
        cost = -1;
        if (filters.length == 1) {
            testPlan(filters, isSelectCommand);
        } else {
            startNs = System.nanoTime();
            if (filters.length <= MAX_BRUTE_FORCE_FILTERS) {
                calculateBruteForceAll(isSelectCommand);
            } else {
                calculateBruteForceSome(isSelectCommand);
                random = new Random(0);
                calculateGenetic(isSelectCommand);
            }
        }
    }
```

`MAX_BRUTE_FORCE_FILTERS` 以下是全排列，以上先暴力部分再贪心补全，最后再用遗传算法搜一轮。如图 6-68 所示。

**图 6-68: 策略选择决策树**

![图 6-68: 策略选择决策树](assets/diagrams/fig-6-68.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-68 -->
<!-- 源：org/h2/command/query/Optimizer.java:23-219 -->
省略：calculateFakePlan、canStop、MAX_BRUTE_FORCE、testPlan 的 return true/false、方法内局部变量
（图中的名称按盒宽缩写：BruteForceAll 即 calculateBruteForceAll，Hybrid Strategy 即
 calculateBruteForceSome，getMaxBruteForce 即 getMaxBruteForceFilters，Genetic 即 calculateGenetic；
 7 与 500 即 MAX_BRUTE_FORCE_FILTERS 与 MAX_GENETIC；未画出的局部变量有 list、best、part、
 costNow、costPart、bruteForce、generateRandom、random、switched、startNs、session、condition、
 allColumnsSet、topFilter、bestPlan、bestPart、temp）
Optimizer.calculateBestPlan() 决策树：

  输入: TableFilter[] filters (N 张表)
         ┌────────────────────────┐
         │  N == 1?               │
         │  ┌─ YES ──▶ 直接返回   │
         │  └─ NO                  │
         ▼                        │
  ┌────────────────────────────┐    │
  │  N <= 7?                   │    │
  │  ┌─ YES ──▶ BruteForceAll  │    │
  │  │     │                   │    │
  │  │     ▼                   │    │
  │  │  枚举 N! 个排列         │    │
  │  │  for each perm:         │    │
  │  │    cost = testPlan(perm)│    │
  │  │    if cost < best:      │    │
  │  │      best = perm        │    │
  │  │                         │    │
  │  └─ NO                     │    │
  │      │                     │    │
  │      ▼                     │    │
  │  ┌──────────────────────┐  │    │
  │  │  Hybrid Strategy     │  │    │
  │  │                      │  │    │
  │  │  m = getMaxBruteForce│  │    │
  │  │  ┌────────────────┐  │  │    │
  │  │  │ 前 m 个位置:   │  │  │    │
  │  │  │ 暴力枚举所有   │  │  │    │
  │  │  │ 可能的分配     │  │  │    │
  │  │  └────────────────┘  │  │    │
  │  │  ┌────────────────┐  │  │    │
  │  │  │ 剩余位置:      │  │  │    │
  │  │  │ 贪心选择:      │  │  │    │
  │  │  │ 对每个空位，   │  │  │    │
  │  │  │ 尝试所有未使用 │  │  │    │
  │  │  │ filter，选择   │  │  │    │
  │  │  │ cost 最小的    │  │  │    │
  │  │  └────────────────┘  │  │    │
  │  └──────────────────────┘  │    │
  │                          ▼ │    │
  └────────────────────────────┘
                                    │
  ┌──────────────────────────────┐  │
  │  Genetic Algorithm（并行）   │  │
  │                              │  │
  │  for i in 0..500:            │  │
  │    if i % 128 == 0:          │  │
  │      shuffleAll()            │  │
  │    else:                     │  │
  │      shuffleTwo()            │  │
  │    cost = testPlan(plan)     │  │
  │    if better: update         │  │
  │                              │  │
  └──────────────────────────────┘  │
                                    │
                                    ▼
  ┌────────────────────────────────────────┐
  │  选择最优: min(hybrid.cost,            │
  │                   genetic.cost)        │
  └────────────────────────────────────────┘
                    │
                    ▼
              返回最优计划
```

**各优化策略的时间复杂度对比：**

```text
<!-- 围栏 ch6-3:getMaxBruteForceFilters-2b13b281 -->
策略选择与表数量的关系 (N = 表数):

             暴力枚举 (N ≤ 7)       混合策略 (8 ≤ N ≤ 10)    遗传算法 (N > 7)
             ─────────────────      ───────────────────      ───────────────
  复杂度      O(N!)                 O(P(N,m) * (N-m)²)       O(500 * N)
  适用上限    7 表 (5040 排列)       10 表 (~2000 候选)       任何表数
  最优性      理论最优               近似最优                  近似最优
  时间      < 10 ms                < 50 ms                  < 100 ms

  N=8 时的混合策略分解:
    m = getMaxBruteForceFilters(8)
      P(8,2) * C(6,2) = 56 * 15 = 840 < 2000 → m=2
    前 2 个位置: 暴力枚举 P(8,2) = 56 种
    后 6 个位置: 贪心填充, 每步尝试 6 种

    m = getMaxBruteForceFilters(12) → m=0 (纯贪心 + 遗传)
    遗传算法: 500 代 × 交换突变
    无暴力枚举部分
```

如图 6-69 所示，三种策略在 8 表查询下的搜索空间：暴力枚举铺满 8!，混合与遗传只走其中一小块。

**图 6-69: 各策略的搜索空间与最优性保证**
![图 6-69: 各策略的搜索空间与最优性保证](assets/diagrams/fig-6-69.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-69 -->
<!-- 示意：暴力枚举、混合策略与遗传算法在 8 表查询下的搜索空间占比与质量权衡（数值为估算） -->
暴力枚举、混合策略、遗传算法的搜索空间对比：

  8 表查询 (N=8) 的三种策略搜索范围:

  暴力枚举:
  排列总数: 8! = 40,320
  ████████████████████████████████████████████████████
  探索: 100%  → 保证最优

  混合策略 (m=2):
  搜索空间: P(8,2) * C(6,2) = 56 * 15 = 840
  ████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░
  探索: 2.1% → 近似最优

  遗传算法 (500 代):
  搜索空间: 500 个随机排列
  █░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░
  探索: 1.2% → 近似最优

  N=10 时的搜索空间对比:

  策略            搜索空间        覆盖率        理论最优保证
  ─────────────────────────────────────────────────────────
  暴力枚举        3,628,800       100%         100%
  动态规划        59,049          100%         100%
  H2 混合策略     ~2,000          0.06%        实践接近
  H2 遗传算法     500             0.014%       随机探索
  纯贪心          N²=100          <0.01%       无保证

  策略选择的质量-时间权衡:

┌─────────────────────────────────────────────────────┐
    │  优化质量          优化时间         适用场景          │
    │  ───────────────────────────────────────────────── │
    │  100% (暴力)      O(N!)            N ≤ 7          │
    │  ~98% (混合)      O(N²~N³)         8 ≤ N ≤ 10     │
    │  ~95% (遗传)      O(N)             N > 7          │
    │  ~85% (纯贪心)    O(N)             极大规模, 快速  │
    │                                                    │
    │  关键: canStop() 确保优化时间不会超过               │
    │        cost × 100μs                                 │
    │        即: 简单查询快速返回, 复杂查询充分优化        │
    └─────────────────────────────────────────────────────┘
```

### 6.8.3 暴力枚举排列

暴力枚举就是全排列逐个试，代价函数决定谁胜出。

全排列部分没有技巧：生成器逐个给出排列。`testPlan()` 为每个排列算出代价，`canStop()` 决定是否提前收敛：

```java
// Optimizer.java:107-113
    private void calculateBruteForceAll(boolean isSelectCommand) {
        TableFilter[] list = new TableFilter[filters.length];
        Permutations<TableFilter> p = Permutations.create(filters, list);
        for (int x = 0; !canStop(x) && p.next(); x++) {
            testPlan(list, isSelectCommand);
        }
    }
```

如图 6-70 所示，3 表查询列出全部 6 个排列及各自成本，暴力枚举的代价一目了然。


场景: 3 表查询 (t1, t2, t3)，3! = 6 个排列

  FROM t1, t2, t3 WHERE t1.a = t2.b AND t2.c = t3.d

  所有排列及成本计算:

  排列 1: [t1, t2, t3]            排列 2: [t1, t3, t2]
    cost = 1                          cost = 1
    + t1: cost=10 → 1+1*10=11        + t1: cost=10 → 11
    + t2: cost=5  → 11+11*5=66       + t3: cost=20 → 11+11*20=231
    + t3: cost=2  → 66+66*2=198      + t2: cost=5  → 231+231*5=1386
    总 cost: 198                      总 cost: 1386

  排列 3: [t2, t1, t3]            排列 4: [t2, t3, t1]
    cost = 1                          cost = 1
    + t2: cost=10 → 11               + t2: cost=10 → 11
    + t1: cost=2  → 11+11*2=33       + t3: cost=4  → 11+11*4=55
    + t3: cost=2  → 33+33*2=99       + t1: cost=2  → 55+55*2=165
    总 cost: 99                       总 cost: 165

  排列 5: [t3, t1, t2]            排列 6: [t3, t2, t1]
    cost = 1                          cost = 1
    + t3: cost=20 → 21               + t3: cost=20 → 21
    + t1: cost=2  → 21+21*2=63       + t2: cost=4  → 21+21*4=105
    + t2: cost=5  → 63+63*5=378      + t1: cost=2  → 105+105*2=315
    总 cost: 378                      总 cost: 315

  最优计划: 排列 3 [t2, t1, t3] cost=99
            ↓
  执行计划:
    t2 × t1 (通过 t1.a = t2.b) → 中间结果
    × t3 (通过 t2.c = t3.d)    → 最终结果

  排列枚举顺序 (Permutations 生成器):

  start: [t1, t2, t3]
        → [t1, t3, t2]
        → [t2, t1, t3]
        → [t2, t3, t1]
        → [t3, t1, t2]
        → [t3, t2, t1]

  Permutations 使用 next() 方法按字典序生成所有排列
  采用经典算法：从右向左找第一个降序对，交换并反转后缀

**排列枚举的剪枝优化：**

**图 6-70: 暴力枚举排列示意图**


![图 6-70: 暴力枚举排列示意图](assets/diagrams/fig-6-70.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-70 -->
<!-- 示意：暴力枚举一个 4 表排列时按 cost 提前剪枝的过程（cost 与排列为示例） -->
暴力枚举中的隐式剪枝——通过 cost early stop:

  枚举 [t1, t2, t3, t4, ...] 的所有排列:

  当前已知最优 cost = 99 (由排列 [t2, t1, t3] 产生)

  正在枚举 [t3, t2, t1, t4, ...]:
    cost = 1
    + t3: cost=20 → 21
    + t2: cost=4  → 21+21*4=105
    ── 已经超过最优值 99!
    停止继续计算, 跳过剩余的 [t4], [t5], ... 排列

  剪枝效果:
    平均减少 30-50% 的排列需要计算完整成本
    最坏情况下仍需要计算所有排列

  基于成本的排列排序:
    有一种优化是: 先根据单个 filter 的估计成本排序
    将低成本 filter 放在前面 → 更快达到 good cost
    → 更多排列被 early stop 剪枝

  树形枚举过程:
                    []
                  / |  \
                t1  t2  t3  ...
               / \   |   |
              t2  t3 t1  t1 ...
              |   |  |    |
              t3  t2 t3  t2 ...

    第 k 层有 (N-k+1) 个选择
    使用 early stop 可以减少实际探索的分支
```

### 6.8.4 贪心选择流程（Hybrid 策略的剩余部分）

如图 6-71 所示，Hybrid 策略剩下的那一步：每个位置贪心挑当前成本最低的候选。


**图 6-71: 贪心选择流程（Hybrid 策略的剩余部分）**

贪心选择填充流程 (以 N=10, m=2 为例):

| 位置索引 | 已填充部分 | 本轮 candidate | 本轮选择 |
| --- | --- | --- | --- |
| 第3位 | [t5, t2, ?, ...] | t1/t3/t4/t6/... | t3 (cost=120) |
| 第4位 | [t5, t2, t3, ?...] | t1/t4/t6/t7/... | t7 (cost=195) |
| 第5位 | [t5, t2, t3, t7,...] | ... | ... |
| ↓ | (重复直到 10 个位置全部填充) |  |  |
| 最终 | [t5, t2, t3, t7, t1, t4, t6, t8, t9, t10] |  |  |

每一轮 = 遍历所有剩余 filter，选择代价最小的填入当前位置。
贪心策略 = 永不回溯，局部最优累积为最终计划。

贪心填充只做一件事：逐格取当前代价最低的表，不回溯。以 N=10、m=2 为例，前 2 个位置由暴力枚举固定，其余位置按这条规则填。

第 3 位在 `plan = [t5, t2, ?, ...]` 上比较（未使用的表为 t1、t3、t4、t6、t7、t8、t9、t10）：

| 第 3 位放 | 代价 |
| --- | --- |
| t3 | 120（选定） |
| t8 | 140 |
| t1 | 150 |
| t7 | 160 |
| t10 | 170 |
| t6 | 180 |
| t9 | 190 |
| t4 | 200 |

选定后 `plan = [t5, t2, t3, ?, ...]`。第 4 位再比一轮：t7 的代价 195 最低（t4 为 210、t6 为 230、t1 为 250）。逐位填到第 10 位，得到 `[t5, t2, t3, t7, t1, t4, t6, t8, t9, t10]`。

贪心与全局最优的路径对比如图 6-72b 所示：两者的差别只在起点与第三步。贪心的局限是每一步只取局部最优、无法回溯，因此不保证全局最优；但在前几位已被暴力枚举限定住搜索空间之后，它通常能给出可接受的计划，遗传算法用来补上贪心结果偏坏的场景。

**贪心算法的局部最优陷阱示例：**

贪心与全局最优的差距可以用一个 4 表 JOIN 说清。各表两两连接的代价矩阵：

| 从 \ 到 | t1 | t2 | t3 | t4 |
| --- | --- | --- | --- | --- |
| t1 | — | 10 | 100 | 1000 |
| t2 | 10 | — | 5 | 100 |
| t3 | 100 | 5 | — | 10 |
| t4 | 1000 | 100 | 10 | — |

贪心的走法（以行数最少的 t1 起手）：

1. 起手选行数最少的 t1（rows=10）。
2. t1 之后代价最低的是 t2（cost=10），于是 `plan = [t1, t2]`。累计代价是 1 + 1×10 = 11。
3. t2 之后更便宜的是 t3（cost=5）而不是 t4（cost=100）。选定 t3 后累计代价 11 + 11×5 = 66。
4. 最后接 t4（cost=10），累计 66 + 66×10 = 726，得到 `[t1, t2, t3, t4]`。

换起手表并不会更好：从 t3 起手的 `[t3, t2, t1, t4]` 算出 396396，`[t3, t4, t2, t1]` 算出 6.6M，都远高于 726。在这个简单的代价模型下贪心结果已经接近最优；差距出现在选择性估算更复杂的查询上，那时遗传算法的随机搜索才可能找到更好的计划。

**图 6-72b: 贪心 vs 全局最优路径对比**

![图 6-72b: 贪心 vs 全局最优路径对比](assets/diagrams/fig-6-72b.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-72b -->
<!-- 示意：同一查询下贪心路径与全局最优路径的分步选择对比（表名与 cost 为示例） -->
贪心选择过程与全局最优的路径对比:

  ┌─贪心路径──────────────────┐   ┌─全局最优路径─────────────────┐
  │ 起始选择: t1 (rows=10)    │    │ 起始选择: t2 (rows=10)      │
  │         │                 │    │         │                   │
  │         ▼                 │    │         ▼                   │
  │ 第2步: t1 ──→ t2(cost=10) │    │ 第2步: t2 ──→ t1(cost=10)  │
  │         │                 │    │         │                   │
  │         ▼                 │    │         ▼                   │
  │ 第3步: t2 ──→ t3(cost=5)  │    │ 第3步: t1 ──→ t4(cost=1000)│
  │        (局部最低)         │    │       (看似昂贵但...)        │
  │         │                 │    │         │                   │
  │         ▼                 │    │         ▼                   │
  │ 第4步: t3 ──→ t4(cost=10) │    │ 第4步: t4 ──→ t3(cost=10)  │
  │         │                 │    │         │                   │
  │         ▼                 │    │         ▼                   │
  │ plan: [t1,t2,t3,t4]       │    │ plan: [t2,t1,t4,t3]        │
  │ cost = 726                │    │ cost = 660 (更优!)          │
  └──────────────────────────┘   └─────────────────────────────┘

  却导致第4步只能选 t4, 累计成本放大.
  如果第3步选 t4 (看似更贵 cost=100), 第4步接 t3 (cost=10)
  反而总体更优——这就是"局部最优 ≠ 全局最优"。
```

贪心那一步是枚举的后半节。`Optimizer.calculateBruteForceSome()` 先定前 m 个位置。m 由 `Optimizer.getMaxBruteForceFilters()` 算出。算法在 `Optimizer.java:116`。剩下的位置逐个填。填法是把候选放到当前位、造一个计划算代价。留最低的那个，见 `Optimizer.java:139`。代价由 `Plan.calculateCost()` 给出（`Plan.java:103`）。已用标记靠 `TableFilter.setUsed()` 维持。查的是 `TableFilter.isUsed()`。两者在 `Optimizer.java:132` 交替。

### 6.8.5 遗传算法突变操作

遗传搜索靠两两交换在候选间游走，每 128 轮掺一次全随机重启。

遗传搜索从当前最优出发做两两交换，每 128 轮掺一次全随机重启：

```java
// Optimizer.java:153-171
    private void calculateGenetic(boolean isSelectCommand) {
        TableFilter[] best = new TableFilter[filters.length];
        TableFilter[] list = new TableFilter[filters.length];
        for (int x = 0; x < MAX_GENETIC; x++) {
            if (canStop(x)) {
                break;
            }
            boolean generateRandom = (x & 127) == 0;
                // ...
                System.arraycopy(filters, 0, best, 0, filters.length);
                shuffleAll(best);
                System.arraycopy(best, 0, list, 0, filters.length);
```

如图 6-72 所示，计划编码成排列，突变就是在这个排列上交换两个位置。


**图 6-72: 遗传算法突变操作**

```java
遗传算法的排列编码和突变操作：

  染色体编码:
    每个计划表示为一个排列（filter 的顺序）:
    [t5, t2, t7, t1, t4, t6, t3, t8, t9, t10]
      ↑    ↑    ↑    ↑    ↑    ↑    ↑    ↑    ↑    ↑
      第1  第2  第3  第4  第5  第6  第7  第8  第9  第10

  适应度函数 = 1 / cost (成本越低，适应度越高)

  突变操作 - Swap Two (两两交换):

    当前排列: [t5, t2, t7, t1, t4, t6, t3, t8, t9, t10]
                        ↑                   ↑
                    随机选择两个位置       (pos=2, pos=6)

    交换后:   [t5, t2, t3, t1, t4, t6, t7, t8, t9, t10]
                        ↑                   ↑
                    t7 和 t3 互换位置

  完全重排 (每 128 代触发):

    if i % 128 == 0:
      // 打乱当前排列，跳出局部最优
      shuffle(plan)
      [t5, t2, t7, t1, t4, t6, t3, t8, t9, t10]
        → [t3, t9, t5, t2, t8, t1, t10, t7, t4, t6]

  遗传算法执行流程:

    // 初始化: 使用贪心结果作为起点
    bestPlan = greedyResult.copy()
    bestCost = calculateCost(bestPlan)
    
    for i in 0..500:
      // 生成新排列
      if i % 128 == 0:
        candidate = shuffle(bestPlan.copy())
      else:
        candidate = swapTwo(bestPlan.copy())
      
      // 计算成本
      cost = calculateCost(candidate)
      
      // 保留更优的
      if cost < bestCost:
        bestPlan = candidate
        bestCost = cost
      
      // 提前终止（canStop）
      if optimizer.canStop():
        break
    
    return bestPlan

  提前终止条件 (canStop):
    如果累积优化时间超过 cost * 100μs，停止优化
    理由：优化时间不应超过查询执行时间
```

**遗传算法的突变探索（`Optimizer.calculateGenetic()`，`Optimizer.java:153-178`）：**

```java
// Optimizer.java:153-178
    private void calculateGenetic(boolean isSelectCommand) {
        TableFilter[] best = new TableFilter[filters.length];
        TableFilter[] list = new TableFilter[filters.length];
        for (int x = 0; x < MAX_GENETIC; x++) {
            if (canStop(x)) {
                break;
            }
            boolean generateRandom = (x & 127) == 0;
            if (!generateRandom) {
                System.arraycopy(best, 0, list, 0, filters.length);
                if (!shuffleTwo(list)) {
                    generateRandom = true;
                }
            }
            if (generateRandom) {
                switched = new BitSet();
                System.arraycopy(filters, 0, best, 0, filters.length);
                shuffleAll(best);
                System.arraycopy(best, 0, list, 0, filters.length);
            }
            if (testPlan(list, isSelectCommand)) {
                switched = new BitSet();
                System.arraycopy(list, 0, best, 0, filters.length);
            }
        }
    }
```

每一代只做一件事：把当前最优排列复制成候选。它用 `shuffleTwo()` 交换两个位置，代价更低就留下这份候选。整段重排（`shuffleAll()`）不是按固定代数触发，而是看代次下标：`(x & 127) == 0` 为真时整段重排，也就是第 0、128、256、384 代各一次。其余代都走交换。上限 `MAX_GENETIC = 500`（`Optimizer.java:25`）。加上 `canStop(x)` 的时间闸，优化不会无限跑下去。

**`shuffleTwo()` 的搜索空间（`Optimizer.java:202-229`）：**

```java
// Optimizer.java:202-229
    private boolean shuffleTwo(TableFilter[] f) {
        int a = 0, b = 0, i = 0;
        for (; i < 20; i++) {
            a = random.nextInt(f.length);
            b = random.nextInt(f.length);
            if (a == b) {
                continue;
            }
            if (a < b) {
                int temp = a;
                a = b;
                b = temp;
            }
            int s = a * f.length + b;
            if (switched.get(s)) {
                continue;
            }
            switched.set(s);
            break;
        }
        if (i == 20) {
            return false;
        }
        TableFilter temp = f[a];
        f[a] = f[b];
        f[b] = temp;
        return true;
    }
```

一次交换只动两个位置。其余顺序原样保留——这就是相邻排列相似性的来源：好的顺序片段能被反复继承。搜索相当于在"恰好差一次交换"的邻居里下坡。为了避免原地打转，它在 20 次尝试内随机挑一对位置。它用 `switched` 位集记下已经试过的组合（下标 `a * f.length + b`）；20 次全撞上已试组合就返回 `false`，调用方随即改走整段重排。如图 6-73 所示，收敛曲线因此呈阶梯状：交换代小幅改进，重排代可能跳一段。

**图 6-73: 遗传算法收敛过程**
![图 6-73: 遗传算法收敛过程](assets/diagrams/fig-6-73.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-73 -->
<!-- 示意：遗传算法 500 代进化中成本下降的三个阶段与不同表数的收敛代次（曲线为示意） -->
遗传算法 500 代进化过程中成本变化的典型趋势：

  成本 (越低越好)
   ↑
   │   初始值 (贪心结果)
  1000 ┤╲
  900  ┤ ╲
  800  ┤  ╲
  700  ┤   ╲
  600  ┤    ╲  快速下降期 (前 50 代)
  500  ┤     ╲
  400  ┤      ╲──────────── 缓慢改进期 (50-200 代)
  300  ┤                  ╲
  200  ┤                   ╲───────────────── 收敛期 (200-500 代)
  100  ┤                                      ╲  基本稳定
   0  └──────────────────────────────────────────────▶ 代数
      0   50  100  150  200  250  300  350  400  450  500

  各阶段的特征:

  阶段 1: 快速下降 (0-50 代)
    ┌──────────────────────────────────────────────────────┐
    │  · 从贪心结果开始, 初始成本已经较好 (top 20%)        │
    │  · shuffleTwo 交换突变快速找到更好的邻居             │
    │  · 每代成本下降明显                                  │
    │  · 典型: 成本下降 40-60%                             │
    └──────────────────────────────────────────────────────┘

  阶段 2: 缓慢改进 (50-200 代)
    ┌──────────────────────────────────────────────────────┐
    │  · 已进入局部最优区域                                │
    │  · 一次 shuffleTwo 难以大幅改进                      │
    │  · shuffleAll 每 128 代提供新的搜索方向              │
    │  · 典型: 成本下降 10-20%                             │
    └──────────────────────────────────────────────────────┘

  阶段 3: 收敛 (200-500 代)
    ┌──────────────────────────────────────────────────────┐
    │  · 基本收敛到最优解附近                              │
    │  · 进一步的改进微乎其微                              │
    │  · canStop() 可能提前终止                            │
    │  · 典型: 成本下降 < 5%                               │
    └──────────────────────────────────────────────────────┘

    5 表:  前 10 代收敛     (几乎立即找到最优)
    8 表:  前 80 代收敛     (搜索空间 40320)
    10 表: 前 200 代收敛    (搜索空间 3.6M)
    15 表: 前 400 代收敛    (搜索空间 1.3T)
```

如图 6-74 所示，两种变异策略的探索效率：交换突变保住已经不错的局部结构，完全重排则推倒重来。

**图 6-74: 突变 vs 完全重排的探索效率对比**
![图 6-74: 突变 vs 完全重排的探索效率对比](assets/diagrams/fig-6-74.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-74 -->
<!-- 源：org/h2/command/query/Optimizer.java:191-229 -->
省略：两个方法的局部变量与返回值（a、b、i、j、s、temp，以及 return true/false）
两种变异策略的搜索效率：

  shuffleTwo (交换突变):
  ┌─────────────────────────────────────────────────────────────┐
  │  操作: 随机选择两个位置, 交换它们的元素                     │
  │                                                             │
  │  父代: [t5, t2, t7, t1, t4, t6, t3, t8, t9, t10]            │
  │                     ↑              ↑                        │
  │                   pos=2          pos=6                      │
  │                                                             │
  │  子代: [t5, t2, t3, t1, t4, t6, t7, t8, t9, t10]            │
  │                     ↑              ↑                        │
  │                   t3 和 t7 互换                             │
  │                                                             │
  │  保留顺序比例: ~80% (8/10 位置不变)                         │
  │  探索能力: 局部微调 (在父代附近搜索)                        │
  │  适用: 已经接近最优时进行精细调节                           │
  └─────────────────────────────────────────────────────────────┘

  shuffleAll (完全重排):
  ┌─────────────────────────────────────────────────────────────┐
  │  操作: 随机打乱所有元素的顺序 (每 128 代触发)               │
  │                                                             │
  │  打乱前: [t5, t2, t7, t1, t4, t6, t3, t8, t9, t10]          │
  │                                                             │
  │  打乱后: [t3, t9, t5, t2, t8, t1, t10, t7, t4, t6]          │
  │                                                             │
  │  保留顺序比例: ~0% (完全随机)                               │
  │  探索能力: 全局跳跃 (跳出局部最优)                          │
  │  适用: 陷入局部最优时重新开始探索                           │
  └─────────────────────────────────────────────────────────────┘

  两种突变的配合:

  触发时机             操作          目的
  ──────────────────────────────────────────────────
  每代（第 1–500 代）    shuffleTwo    局部搜索优化
  每 128 代            shuffleAll    跳出局部最优

  如果没有 shuffleAll:
    算法很容易在早期就收敛到局部最优
    因为 shuffleTwo 只在当前排列附近搜索
    无法探索远离当前解的新区域

  如果没有 shuffleTwo:
    算法退化为纯随机搜索
    每 128 代尝试一个全新的随机排列
    浪费了"好排列共享良好顺序结构"的信息

  协作效果:
    大多数代: shuffleTwo 精细调节
    偶尔:     shuffleAll 大范围跳跃
    最优解通常在多个"探索-利用"周期后找到
```

### 6.8.6 实现位置

**优化器类结构：**

```text
<!-- 围栏 ch6-3:Optimizer-fc13bf91 -->
                    Optimizer (优化器主类)
                    │
                    ├── calculateBestPlan()
                    │     ├── calculateBruteForceAll()   (N ≤ 7)
                    │     ├── calculateBruteForceSome()  (Hybrid)
                    │     └── calculateGenetic()         (并行)
                    │
                    ├── getMaxBruteForceFilters()
                    │
                    └── canStop()

                    Plan (执行计划)
                    │
                    ├── calculateCost()
                    │
                    └── getBestPlanItem()

                    Permutations (排列生成器)
                    │
                    └── next() 字典序生成

                    TableFilter (表过滤器)
                    │
                    └── getBestPlanItem()
```

**优化器调用链：**

```text
<!-- 围栏 ch6-3:Session-5172115b -->
查询执行中的优化器调用:

  Session.prepare()
    │
    ├── Parser.parseQuery() → Select 对象
    │
    ├── Select.prepare()
    │     └── optimize() → Optimizer 初始化
    │
    ├── Optimizer.calculateBestPlan()
    │     ├── 根据表数量 N 选择策略
    │     ├── 暴力/混合/遗传
    │     ├── 计算每个候选计划的 cost
    │     └── 返回最优 Plan
    │
    └── Select.execute()
          └── 执行 Plan
                └── TableFilter 顺序遍历

  Optimizer.java 关键行号:
    calculateBestPlan():      78-92
    calculateBruteForceAll(): 107-113
    calculateBruteForceSome():115-151
    calculateGenetic():       153-178
    getMaxBruteForceFilters():68-76
    canStop():                300-
```

| 文件 | 类/方法 | 行号 | 职责 |
|------|---------|------|------|
| `command/query/Optimizer.java` | `Optimizer` | 21-266 | 优化器主类 |
| `command/query/Optimizer.java` | `calculateBestPlan()` | 78-92 | 入口，分派到三个策略 |
| `command/query/Optimizer.java` | `calculateBruteForceAll()` | 107-113 | 暴力枚举所有排列 |
| `command/query/Optimizer.java` | `calculateBruteForceSome()` | 115-151 | 混合策略 |
| `command/query/Optimizer.java` | `calculateGenetic()` | 153-178 | 遗传算法 |
| `command/query/Optimizer.java` | `getMaxBruteForceFilters()` | 68-76 | 计算暴力枚举表数上限 |
| `table/Plan.java` | `calculateCost()` | 103-141 | 计算计划成本 |
| `util/Permutations.java` | `Permutations` | - | 排列生成器 |

### 6.8.7 应用场景

这套策略服务的场景很窄但很关键：多表连接、且选择性高的查询。

- **所有 SELECT、UPDATE、DELETE 多表查询**
- **子查询展开后的连接顺序优化**
- **视图解析中的 JOIN 顺序**
- **半连接（Subquery）的优化**

**不同查询规模下的策略选择：**

表数 N    策略                   优化时间        找到最优概率
──────────────────────────────────────────────────────────────
1-3       暴力枚举                < 10 μs        100%
4-5       暴力枚举                < 100 μs       100%
6-7       暴力枚举                ~1-5 ms         接近 100%
8         混合 + 遗传              ~10-50 ms       ~95%
9-10      混合 + 遗传              ~20-100 ms      ~90%
11-15     贪心 + 遗传              ~30-200 ms      ~80%
16+       贪心 + 遗传              ~50-500 ms      ~70%

  canStop() 保障:
    如果 cost 很小， 优化时间不会超过 cost × 100 μs
    对于简单查询， 即使表数多也快速返回

  常见查询分布:
    1-3 表: 80% 的查询 (简单 OLTP)
    4-7 表: 15% 的查询 (中等复杂)
    8+ 表:  5% 的查询 (复杂报表/分析)

**优化器对查询性能的实际影响：**

```text
<!-- 围栏 ch6-3:JOIN-50088b2c -->
M 表 JOIN 查询, 最优排列 vs 最差排列的性能差异:

  表数       最优计划耗时     最差计划耗时      差异倍数
  ───────────────────────────────────────────────────
  2           10 ms           10 ms            1×
  3           15 ms           80 ms            5×
  4           25 ms           500 ms           20×
  5           40 ms           3 s              75×
  6           60 ms           20 s             300×
  7           100 ms          2 min            1200×

  对 5 表以上的 JOIN, 优化器可以节省几个数量级的执行时间
```

如图 6-75 所示，真实负载按查询规模分布，说明优化器为什么在 8 表附近切换策略。

**图 6-75: 不同查询规模下的策略选择分布**
![图 6-75: 不同查询规模下的策略选择分布](assets/diagrams/fig-6-75.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-75 -->
<!-- 示意：OLTP+OLAP 混合负载下表数分布占比与优化器采用的策略（占比为经验估算） -->
实际工作负载中查询规模的分布及优化器策略：

  查询规模分布 (基于典型 OLTP + OLAP 混合负载):
  ┌──────────────────────────────────────────────────────────────┐
  │  表数范围    占比     典型场景         优化策略              │
  │  ─────────────────────────────────────────────────────────── │
  │  1-3 表      80%     OLTP 简单查询     暴力枚举              │
  │  4-7 表      15%     中等复杂 JOIN    暴力枚举               │
  │  8-10 表     4%      复杂报表         混合 + 遗传            │
  │  11+ 表      1%      数据仓库查询     贪心 + 遗传            │
  │                                                              │
  │  80% 的查询在 1-3 表范围内                                   │
  │  → 暴力枚举覆盖了绝大多数场景                                │
  │  → 优化器设计合理: 简单查询快速, 复杂查询优化充分            │
  └──────────────────────────────────────────────────────────────┘

  优化器对不同查询类型的实际影响:

  查询类型        表数    最优计划耗时   最差计划耗时   优化收益
  ───────────────────────────────────────────────────────────
  主键查询        1       < 1 ms        < 1 ms        1×
  简单 JOIN       2-3     1-5 ms        1-5 ms        1×
  中等 JOIN       4-5     5-20 ms       50-500 ms     10-25×
  复杂 JOIN       6-7     20-100 ms     1-30 min      100-1000×
  报表查询        8-10    100-500 ms    10 min+       100×+

  在 7+ 表上收益可超过 1000 倍
```

如图 6-76 所示，同一个 6 表 join 的最差排列与最优排列放在一起。执行计划与耗时的差距就是优化的收益。

**图 6-76: 优化前后的查询执行性能对比**
![图 6-76: 优化前后的查询执行性能对比](assets/diagrams/fig-6-76.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-76 -->
<!-- 示意：6 表 JOIN 在最优与最差排列下的执行计划与耗时差异（计划与耗时为示例） -->
同样的 6 表 JOIN 在优化前(最差排列)和优化后(最优排列)的执行计划差异：

  SELECT * FROM A, B, C, D, E, F
  WHERE A.x = B.y AND B.z = C.w AND C.v = D.u AND D.t = E.s AND E.r = F.q

  优化前 (最差排列):
  ┌──────────────────────────────────────────────────────────────┐
  │  执行计划: [A, F, B, E, C, D]                                │
  │                                                              │
  │  步骤 1: A (扫描 10000 行)                                   │
  │  步骤 2: × F (笛卡尔积! 无 JOIN 条件) → 10000 × 500 = 5M     │
  │  步骤 3: × B (无直接 JOIN 条件) → 5M × 200 = 1000M           │
  │  步骤 4: × E (终于有 JOIN 条件!)                             │
  │  ...                                                         │
  │                                                              │
  │  中间结果激增! 内存压力巨大!                                 │
  │  预计执行时间: ~30 秒                                        │
  └──────────────────────────────────────────────────────────────┘

  优化后 (最优排列):
  ┌──────────────────────────────────────────────────────────────┐
  │  执行计划: [A, B, C, D, E, F]                                │
  │                                                              │
  │  步骤 1: A (扫描 10000 行)                                   │
  │  步骤 2: ⋈ B (A.x = B.y) → 2000 行                           │
  │  步骤 3: ⋈ C (B.z = C.w) → 500 行                            │
  │  步骤 4: ⋈ D (C.v = D.u) → 100 行                            │
  │  步骤 5: ⋈ E (D.t = E.s) → 30 行                             │
  │  步骤 6: ⋈ F (E.r = F.q) → 10 行 (最终结果)                  │
  │                                                              │
  │  中间结果逐步减少! 内存友好!                                 │
  │  预计执行时间: ~100 毫秒                                     │
  └──────────────────────────────────────────────────────────────┘

  性能对比总结:
            执行时间     中间结果峰值   I/O 量
             ──────      ──────────   ─────
  优化前     ~30 秒      1000M 行     大量随机 I/O
  优化后     ~100 毫秒   10000 行     少量顺序 I/O
  提升      300×         100,000×     显著减少
```

### 6.8.8 优缺点

混合策略的优点是自适应，代价是前期要枚举一批排列。

**优势：**
- 自适应策略，小查询快速，大查询不过度优化
- 遗传算法在大查询上避免了全枚举的指数级成本
- `canStop()` 定时中断，防止优化时间超过查询时间
- 暴力 + 贪心 + 遗传三重保障，覆盖各种查询规模

**局限：**
- 遗传算法（只有交换突变，无交叉）停留在局部最优的概率较高
- 成本估算依赖 `getBestPlanItem()` 的估计准确度
- 当表间关联复杂时，贪心阶段可能错过真正最优排列
- 缺乏动态规划中的"最优子结构"保证

```text
<!-- 围栏 ch6-3:canStop-a9ccfb9f -->
┌─────────────────────────────────────────────────────────────────┐
│  维度        │  优势                  │  局限                   │
├──────────────┼────────────────────────┼─────────────────────────┤
│  优化质量    │ 三重策略保障            │ 贪心+遗传不保证最优    │
│  优化时间    │ canStop 防止过度优化     │ 大查询仍可能较慢      │
│  自适应性    │ 按表数自动选择策略       │ 阈值对边界情况不完美  │
│  实现复杂度  │ 策略清晰                 │ 遗传算法缺乏交叉操作  │
│  扩展性      │ 支持任意表数             │ 大表数优化质量下降    │
│  成本模型    │ 简单乘法模型             │ 依赖选择性估计准确度  │
└─────────────────────────────────────────────────────────────────┘
```

如图 6-77 所示，三种策略的质量-时间曲线：拿多少时间换多少计划质量，拐点就落在曲线上。

**图 6-77: 优化器策略的质量-时间权衡**
![图 6-77: 优化器策略的质量-时间权衡](assets/diagrams/fig-6-77.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-77 -->
<!-- 示意：三种优化策略的优化质量与优化时间关系曲线（曲线为示意） -->
暴力枚举 vs 混合策略 vs 遗传算法的质量-时间关系:

                  优化质量 (%)
                      ↑
    100% ─────●───────●────────────────── 暴力枚举 (保证最优)
             /        ╱
     98% ───●────────●─────●──────────── 混合策略 (近似最优)
           /        /     ╱
     95% ─●────────●─────●────────────── 遗传算法 (随机搜索)
         /        /     ╱
     85% ─●───────●────●──────────────── 纯贪心 (无保证)
         │       │    │
         └───────┴────┴────────────────────▶ 优化时间 (ms)
         0.1     10    100

  策略选择背后的权衡:

    暴力枚举: 时间换质量
      优点: 找到最优解, 无需担心"糟糕的计划"
      缺点: 时间随 N! 增长, 对大表不适用

    混合策略: 时间与质量的折衷
      优点: 搜索空间可控, 适应各种表数
      缺点: 不是最优保证, 贪心阶段可能犯错

    遗传算法: 随机搜索
      优点: 可处理任意表数, 不受 N! 限制
      缺点: 无法保证质量, 依赖随机性

    H2 同时运行混合策略和遗传算法
    取两者中 cost 较小的结果
    这提供了"双重保险"
    即使一个策略表现差, 另一个可能找到好计划
```

如图 6-78 所示，优化器按表数自动选策略的完整流程。

H2 优化器根据查询表数自动选择优化策略的完整流程:

**图 6-78: 优化器策略选择流程**

```text
<!-- 围栏 ch6-3:6-78 -->
<!-- 示意：按表数 N 与 cost 预算选择暴力枚举、混合或遗传算法的决策流程（分支为归纳） -->
                    SQL 查询 (N 张表 JOIN)
                           │
                           ▼
                       N ≤ 10?
                    ┌────┴────┐
                    │         │
                   YES        NO
                    │         │
                    ▼         ▼
            ┌────────────┐  ┌────────────────────┐
            │ 暴力枚举   │  │ N ≤ BRUTE_FORCE?   │
            │Permutations│  │ (默认 10 张)       │
            │ O(N!)      │  └─────┬──────────────┘
            │ 保证最优解   │       │
            └────────────┘   ┌────┴────┐
                             │         │
                            YES        NO
                             │         │
                             ▼         ▼
                    ┌────────────┐  ┌────────────────────┐
                    │ 暴力枚举     │  │ N ≤ 20?            │
                    │            │  │                    │
                    └────────────┘  └────┬───────────────┘
                                         │
                                    ┌────┴────┐
                                    │         │
                                   YES        NO
                                    │         │
                                    ▼         ▼
                            ┌────────────┐  ┌────────────┐
                            │ 混合策略   │  │ 遗传算法   │
                            │ Hybrid     │  │ Genetic    │
                            └────────────┘  └────────────┘
                                    │         │
                                    └────┬────┘
                                         │
                                         ▼
                             ┌────────────────────┐
                             │ 选择最优计划       │
                             │ cost = min(策略1,  │
                             │         策略2)     │
                             └────────────────────┘
```

    三重保障机制:
        暴力枚举: N ≤ BRUTE_FORCE 时保证最优解
        混合策略: N 中等时快速找到近似最优解
        遗传算法: N 很大时在有限时间内找到可行解
        canStop(): 所有策略都受定时器保护，防止过度优化

    典型性能:
        N=5: 暴力枚举 120 个排列， ~0.1ms
        N=10: 混合策略评估 ~800 个排列， ~1ms
        N=20: 遗传算法 ~1000 代， ~5ms
        N=50: 遗传算法 ~2000 代， ~15ms

三条策略共用同一个代价函数与同一个计划容器。分流看条数：`Optimizer.calculateBestPlan()`。分流在 `Optimizer.java:78`。`Optimizer.calculateGenetic()` 只是在随机重排后反复试。`Optimizer.canStop()` 是三者共用的止损闸（`Optimizer.java:99`）。尝试凑够整批之后，它按当前累计代价折算出时限。所以三者的差别只在搜索顺序，不在代价模型。

### 6.8.9 设计权衡

**为什么不用动态规划（如 System R 算法）：**

System R 的动态规划算法复杂度约 O(3^N)，对 10+ 张表仍然过大。H2 的混合策略是"有限暴力 + 贪心 + 随机搜索"的务实选择。

```text
<!-- 围栏 ch6-3:Brute-c12735d1 -->
各算法复杂度对比 (N = 表数):

  算法               复杂度          N=10          N=20
  ──────────────────────────────────────────────────────
  暴力枚举 (Brute)   O(N!)          3.6M          2.4×10^18
  动态规划 (System R) O(3^N)        59049         3.5×10^9
  混合 (H2 Hybrid)   O(P(N,m)*(N-m)²) ~2000       ~4000
  贪心 (Greedy)      O(N²)          100           400
  遗传 (Genetic)     O(generations*N) 5000         10000

  为什么 H2 不采用动态规划:
    动态规划虽然比暴力枚举好 (O(3^N) vs O(N!)),
    但对 10+ 表仍然过大
    嵌入式数据库的内存和 CPU 资源有限
    混合策略在实际中已足够好

    暴力枚举:    100% 保证找到最优
    动态规划:    100% 保证找到最优 (System R)
    混合策略:    无理论保证, 但实践接近最优
    贪心:        无理论保证, 有时差很多
    遗传:        无理论保证, 依赖随机搜索
```

如图 6-79 所示，对数坐标比较各算法的复杂度增长，`N!` 与 `N²` 的差距随表数拉开。

**图 6-79: 各优化算法的复杂度增长曲线**
![图 6-79: 各优化算法的复杂度增长曲线](assets/diagrams/fig-6-79.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-79 -->
<!-- 示意：四种优化算法耗时随表数增长的对数坐标曲线（数值为量级估算） -->
不同优化算法在 N 增长时的复杂度对比 (对数坐标):

  时间 (μs)
  10^12 ┤                                    N!
  10^10 ┤                                  ╱
  10^8  ┤                                ╱
  10^6  ┤                              ╱
  10^4  ┤                            ╱          3^N (动态规划)
  10^2  ┤                          ╱          ╱
  10^0  ┤                        ╱          ╱
  10^-2 ┤                      ╱          ╱
  10^-4 ┤                    ╱          ╱
        │                  ╱          ╱
        │                ╱          ╱___ N^2 (贪心)
        │              ╱          ╱
        │            ╱          ╱   N (遗传算法)
        │          ╱          ╱
        │        ╱          ╱
        │      ╱          ╱
        │    ╱          ╱
        └────────────────────────────────────▶ N (表数)
        1  2  3  4  5  6  7  8  9  10  11  12

  策略       N=5     N=8      N=10     N=15
  ────────────────────────────────────────────
  暴力枚举  120     40,320   3.6M     1.3T
  动态规划  243     6,561    59,049   14M
  混合策略  ~200    ~840     ~2000    ~4000
  遗传算法  2,500   4,000    5,000    7,500
  贪心      25      64       100      225

    暴力枚举从 N=10 开始不可行
    动态规划从 N=15 开始不可行
    混合策略和遗传算法在所有 N 上都可行
    H2 的"有限暴力 + 贪心 + 随机"是务实选择
```

如图 6-80 所示，System R 的动态规划与 H2 的混合策略：前者枚举所有子集，后者按表数切换。

**图 6-80: 动态规划 vs H2 混合策略的实现对比**
![图 6-80: 动态规划 vs H2 混合策略的实现对比](assets/diagrams/fig-6-80.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-80 -->
<!-- 示意：System R 动态规划与 H2 混合/遗传策略的代价对比（计划数与代价为示例数值） -->
System R 动态规划 vs H2 混合策略的实现细节对比:

  动态规划 (System R):
  ┌──────────────────────────────────────────────────────────────┐
  │  原理: DPsize(1) → DPsize(2) → ... → DPsize(N)               │
  │                                                              │
  │  DPsize(1):  每张表的最优访问路径                            │
  │    {A: scan}, {B: idx_scan}, {C: scan}, ...                  │
  │                                                              │
  │  DPsize(2):  两表 JOIN 的最优计划                            │
  │    {A,B}: A⋈B (cost=10), B⋈A (cost=12)                       │
  │    {A,C}: A⋈C (cost=100), C⋈A (cost=95)                      │
  │    ...                                                       │
  │                                                              │
  │  DPsize(k):  从 DPsize(k-1) 扩展, 连接第 k 张表              │
  │                                                              │
  │  复杂度: O(3^N)                                              │
  │  优点: 理论上保证找到最优                                    │
  │  缺点: N=10 时需评估约 5.9 万个计划                          │
  └──────────────────────────────────────────────────────────────┘

  H2 混合策略:
  ┌──────────────────────────────────────────────────────────────┐
  │  原理: 有限暴力 + 贪心填充                                   │
  │                                                              │
  │  Phase 1: 计算 getMaxBruteForceFilters(N)                    │
  │    目标: 前 m 个位置暴力枚举                                 │
  │    约束: P(N,m) * C(N-m,2) < 2000                            │
  │                                                              │
  │  Phase 2: 前 m 个位置枚举所有排列                            │
  │                                                              │
  │  Phase 3: 剩余 N-m 个位置用贪心填充                          │
  │    每步从剩余表中选择 cost 增量最小的                        │
  │                                                              │
  │  复杂度: O(P(N,m) * (N-m)²) < 2000 个计划                    │
  │  优点: 优化时间可控, 对嵌入式数据库友好                      │
  │  缺点: 不能保证最优 (贪心阶段可能犯错)                       │
  └──────────────────────────────────────────────────────────────┘

  N=10 时的搜索空间对比:
    动态规划: 59,049 个计划子集
    H2 混合: ~2,000 个排列 (前 1 个位置暴力枚举, 剩余贪心)
    H2 遗传: 500 个随机排列
    ─────────────────────────────────
    H2 总探索量: ~2,500 个排列 (混合 + 遗传)

  为什么 H2 不采用动态规划:
    动态规划需要大量内存存储中间结果
    嵌入式数据库的 CPU 和内存资源有限
    混合策略在实践中已足够好
    遗传算法提供了额外的"安全网"
```

**混合策略的阈值设计：**

`MAX_BRUTE_FORCE = 2000` 保证每个查询的优化时间可控。遗传算法的 500 代上限配合 `canStop()` 定时检查，进一步减少优化开销。对于嵌入式数据库，查询不用太长——优化时间超过查询时间就是浪费。

**为何没有交叉操作：**

经典的遗传算法包含交叉（crossover）操作——交换两个染色体的片段。H2 的实现只有交换突变和完全重排，缺少交叉。这可能是出于简化实现和避免破坏已建立的良好连接关系的考虑。完全的排列交叉需要复杂的修复机制（如 PMX、OX 等），H2 选择了更简单的方案。

---

## 6.17 空间索引 (R-Tree)

R-Tree 用最小外接矩形组织空间对象，查询时靠矩形相交剪枝。

> **参考**: H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#r_tree`)
> 提供了 MVRTreeMap 的完整使用示例代码，包括空间键的添加和相交查询。

### 6.9.1 核心描述

R-Tree 是一种**平衡树**，用于索引多维空间数据（如地理坐标、矩形区域）。扩展类 `MVRTreeMap` 覆盖了 `MVMap` 的 B-Tree 操作，替换为空间感知版本。其核心思想是利用空间邻近性——空间上接近的对象被组织在同一个树节点中。每个节点对应一个最小外包矩形（MBR, Minimum Bounding Rectangle）。R-Tree 在 SQL 查询中的具体应用详见第7章《SQL 执行全流程》。

**空间键（Spatial）：**

```text
<!-- 围栏 ch6-3:Spatial-be22cb28 -->
默认 2D 矩形，由最小/最大坐标定义：

Spatial (default: 2D rectangle)
  ├── min(0): double    // X 轴最小值
  ├── max(0): double    // X 轴最大值
  ├── min(1): double    // Y 轴最小值
  └── max(1): double    // Y 轴最大值

空间关系判定（SpatialDataType）:
  overlap(a, b):  // AABB 重叠测试
    return a.min(0) <= b.max(0) && a.max(0) >= b.min(0)
        && a.min(1) <= b.max(1) && a.max(1) >= b.min(1)

  contains(a, b):
    return a.min(0) <= b.min(0) && a.max(0) >= b.max(0)
        && a.min(1) <= b.min(1) && a.max(1) >= b.max(1)

  area(spatial):
    return (max(0)-min(0)) * (max(1)-min(1))

  面积增量 (getAreaIncrease):
    // 计算将新键加入现有 MBR 后面积的增加量
    newMBR = union(existingMBR, newKey)
    return area(newMBR) - area(existingMBR)
```

**R-Tree 结构：**

```text
<!-- 围栏 ch6-3:MBR-3c0b6189 -->
非叶子节点: 存储 MBR（Minimum Bounding Rectangle）
           每个子节点的最小外包矩形
叶子节点:   存储实际空间对象（带坐标）

            ┌───────────────────────────┐
            │   Root (Internal Node)    │
            │   MBR[0] = (0,0,5,5)      │
            │   MBR[1] = (6,0,10,10)    │
            │   children[2]             │
            └────────┬────────┬─────────┘
                     │        │
           ┌─────────┘        └──────────┐
           ▼                              ▼
  ┌──────────────────┐        ┌──────────────────┐
  │ Node A (Internal)│        │ Node B (Leaf)    │
  │ MBR[0]=(0,0,3,5) │        │ objects:         │
  │ MBR[1]=(3,2,5,5) │        │  ObjG=(6,1,8,5)  │
  │ children[2]      │        │  ObjH=(7,6,10,10)│
  └────────┬─────────┘        └──────────────────┘
           │
     ┌─────┴─────┐
     ▼           ▼
  ┌──────────┐ ┌──────────┐
  │ Leaf C   │ │ Leaf D   │
  │ objects  │ │ objects  │
  │ ObjA(1,1)│ │ ObjC(4,3)│
  │ ObjB(2,4)│ │ ObjD(3,5)│
  └──────────┘ └──────────┘
```

**查找（`MVRTreeMap.findIntersectingKeys()`，`MVRTreeMap.java:57-59`）：**

```java
// MVRTreeMap.java:57-59
    public RTreeCursor<V> findIntersectingKeys(Spatial x) {
        return new IntersectsRTreeCursor<>(getRootPage(), x, keyType);
    }
```

入口只做一件事：把根页和查询矩形交给一个游标。遍历发生在游标的 `fetchNext()` 里。调用方拿到的不是结果列表，而是一个按需读取的迭代器——第一条命中就能返回，不必扫完整棵树。

```java
// MVRTreeMap.java:501-532
        void fetchNext() {
            while (pos != null) {
                Page<Spatial,V> p = pos.page;
                if (p.isLeaf()) {
                    while (pos.index < p.getKeyCount()) {
                        Spatial c = p.getKey(pos.index++);
                        if (filter == null || check(true, c, filter)) {
                            current = c;
                            return;
                        }
                    }
                } else {
                    boolean found = false;
                    while (pos.index < p.getKeyCount()) {
                        int index = pos.index++;
                        Spatial c = p.getKey(index);
                        if (filter == null || check(false, c, filter)) {
                            Page<Spatial,V> child = pos.page.getChildPage(index);
                            pos = new CursorPos<>(child, 0, pos);
                            found = true;
                            break;
                        }
                    }
                    if (found) {
                        continue;
                    }
                }
                // parent
                pos = pos.parent;
            }
            current = null;
        }
```

`fetchNext()` 就是带剪枝的深度优先遍历：在叶子页里逐条比对，`check()` 命中就把它交给调用方；在内部页里，只要某个子节点的 MBR 与查询矩形重叠就下潜（`pos = new CursorPos<>(child, 0, pos)`）。MBR 与查询矩形不重叠的子树则直接跳过。矩形判定落在 `IntersectsRTreeCursor.check()`（`MVRTreeMap.java:553-556`）。它调用 `SpatialDataType.isOverlap()`。剪枝的效果是：根节点的 MBR 与查询区域不重叠时整棵树都不访问，某个内部节点的 MBR 不重叠时该子树完全跳过。

**插入（`MVRTreeMap.operate()`，`MVRTreeMap.java:231-264`）：**

```java
// MVRTreeMap.java:231-264
        if (index < 0) {
            // a new entry, we don't know where to add yet
            float min = Float.MAX_VALUE;
            for (int i = 0; i < p.getKeyCount(); i++) {
                Spatial k = p.getKey(i);
                float areaIncrease = keyType.getAreaIncrease(k, key);
                if (areaIncrease < min) {
                    index = i;
                    min = areaIncrease;
                }
            }
        }
        Page<Spatial,V> c = p.getChildPage(index);
        if (removedPages != null) {
            removedPages.add(c);
        }
        c = c.copy();
        if (c.getKeyCount() > store.getKeysPerPage() || c.getMemory() > store.getMaxPageSize()
                && c.getKeyCount() > 4) {
            // split on the way down
            Page<Spatial,V> split = split(c);
            p.setKey(index, getBounds(c));
            p.setChild(index, c);
            p.insertNode(index, getBounds(split), split);
            // now we are not sure where to add
            result = operate(p, key, value, decisionMaker, removedPages);
        } else {
            result = operate(c, key, value, decisionMaker, removedPages);
            Spatial bounds = p.getKey(index);
            if (!keyType.contains(bounds, key)) {
                bounds = keyType.createBoundingBox(bounds);
                keyType.increaseBounds(bounds, key);
                p.setKey(index, bounds);
            }
```

插入沿路径向下走，每一步都在挑"面积增量最小"的子节点（`keyType.getAreaIncrease()`）。这样 MBR 长得最慢，重叠最少。选好子节点后先复制成 COW 副本再下潜；若副本已经装不下（键数超过 `keysPerPage`，或内存超过 `maxPageSize` 且键数大于 4），就在下潜的路上先分裂，把新节点挂回父页，再对同一父页重新分派一次——摘录里 `// split on the way down` 那行注释说的就是这件事。没分裂时递归进入子节点。回来时若子节点的 MBR 不再包含新键，就把它撑大到覆盖新键（`increaseBounds()`）。如图 6-81 所示，最小面积增量选择的效果就是让每个 MBR 尽量紧凑。

### 6.9.2 2D R-Tree 空间结构

**图 6-81: 2D R-Tree 空间结构示意**

![图 6-81: 2D R-Tree 空间结构示意](assets/diagrams/fig-6-81.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-81 -->
<!-- 示意：2D 空间里 R-Tree 的分区与一次范围查询的命中（ObjA–ObjH 为示例对象，坐标为示例数据） -->
2D 空间中的 R-Tree 划分:

  Y
  ↑
  10│        ┌───────────┐
    │        │  Node B   │
    │        │  ┌──────┐ │
   8│        │  │ ObjH │ │
    │        │  │(7,6) │ │
    │  Node A│  └──────┘ │
   6│  ┌─────┤           │
    │  │ObjF │ ┌────────┐│
    │  │(5,5)│ │ObjG    ││
   4│  │     │ │(6,1)   ││
    │  │ObjB │ └────────┘│
    │  │(2,4)│           │
   2│  │ ┌───┤           │
    │  │ │   │           │
    │  │ │Obj│      ┌───┐│
   0│  └─┴───┴──────┴───┴┘
    └──────────────────────────▶ X
    0  2  4  6  8  10

  空间划分:

    Root MBR: (0,0,10,10)  // 整个空间

    Node A MBR: (0,0,5,6)   // 左下区域
      ├── ObjA: (1,1)       // 点对象
      ├── ObjB: (2,4)       // 点对象
      ├── ObjE: (4,5,5,6)  // 小矩形
      └── ObjF: (0,0,5,2)  // 宽矩形

    Node B MBR: (6,0,10,10) // 右上区域
      ├── ObjC: (6,1,8,3)  // 窄矩形
      ├── ObjD: (9,2,10,5) // 窄矩形
      ├── ObjG: (6,1,8,5)  // 中等矩形
      └── ObjH: (7,6,10,10) // 大矩形

  空间查询示例:

    查询: findIntersectingKeys(rect=(3,3,7,7))
      ┌────────────────────────────────────────────────┐
      │ Root MBR(0,0,10,10) → overlap? YES             │
      │   ├─ NodeA MBR(0,0,5,6) → overlap? YES         │
      │   │   ├─ ObjA(1,1) → overlap? NO               │
      │   │   ├─ ObjB(2,4) → overlap? YES ← 返回       │
      │   │   ├─ ObjE(4,5,5,6) → overlap? YES ← 返回   │
      │   │   └─ ObjF(0,0,5,2) → overlap? NO           │
      │   └─ NodeB MBR(6,0,10,10) → overlap? YES       │
      │       ├─ ObjC(6,1,8,3) → overlap? YES ← 返回   │
      │       ├─ ObjD(9,2,10,5) → overlap? NO          │
      │       ├─ ObjG(6,1,8,5) → overlap? YES ← 返回   │
      │       └─ ObjH(7,6,10,10) → overlap? YES ← 返回 │
      └────────────────────────────────────────────────┘

    访问节点: Root → NodeA → NodeB (2/2 子节点)
    剪枝: 无（本次查询两个子树都需要访问）
```

每个节点键都是一个外接矩形，不是对象本身。`SpatialDataType.createBoundingBox()` 起一个框。起框在 `SpatialDataType.java:277`。`SpatialDataType.increaseBounds()` 再把兄弟键逐个并进来。并进来在 `SpatialDataType.java:156`。所以上层节点的矩形只是下层矩形的并集，会随写入漂移。写入走 `MVRTreeMap.put()`。它与 `MVRTreeMap.operate()` 是同一条路径。路径在 `MVRTreeMap.java:285`。

### 6.9.3 线性分裂 vs 二次分裂对比

两种分裂只差在选种子对的代价：Linear 扫一遍边界。Quadratic 比全部配对。如图 6-82 所示。

**图 6-82: 线性分裂 vs 二次分裂对比**

![图 6-82: 线性分裂 vs 二次分裂对比](assets/diagrams/fig-6-82.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-82 -->
<!-- 示意：R-Tree 线性/二次分裂的步骤（ObjA–ObjF 为示例对象，getAreaIncrease 为真方法） -->
R-Tree 分裂算法的两种策略：

  节点已满（超过 maxEntries），需要分裂为两个节点

  Linear Split (O(N)):

    步骤 1: 选择种子 (Seeds)
      for each dimension d (0, 1):
        // 找到维度 d 上具有最小下界的对象
        lowestMin = argmin(objects[i].min(d))
        // 找到维度 d 上具有最大上界的对象
        highestMax = argmax(objects[i].max(d))

      在维度 0 上:
        min(0)=0 (ObjA), max(0)=10 (ObjH)
        → 种子对: (ObjA, ObjH) 在维度 0 上间距最大

    步骤 2: 分配剩余对象
      for each remaining object:
        // 计算分配到种子 A 和种子 B 的面积增量
        increaseA = getAreaIncrease(groupA.mbr, object)
        increaseB = getAreaIncrease(groupB.mbr, object)
        // 分配到增量较小的组
        if increaseA < increaseB:
            groupA.add(object)
        else:
            groupB.add(object)

    效果: 快速但 MBR 重叠可能较大

  Quadratic Split (O(N²)):

    步骤 1: 选择种子 (Seeds) — 二次方选择
      maxWaste = -INF
      for each pair (a, b):
        // 计算"浪费面积"：
        // area(union(a,b)) - area(a) - area(b)
        waste = area(union(a,b)) - area(a) - area(b)
        if waste > maxWaste:
            maxWaste = waste
            seedA = a, seedB = b

      原理: 选择两个相距最远的对象作为种子
      O(N²) 的复杂度确保了种子选择更精确

    步骤 2: 分配剩余对象
      for each remaining object:
        // 同 Linear Split
        increaseA = getAreaIncrease(groupA.mbr, object)
        increaseB = getAreaIncrease(groupB.mbr, object)
        if increaseA < increaseB:
            groupA.add(object)
        else:
            groupB.add(object)

    效果: 分裂质量更高，MBR 重叠更少


  对比示例:

    原始节点 (6 个对象):
      ObjA(0,0), ObjB(1,5), ObjC(3,2), ObjD(4,6), ObjE(7,1), ObjF(8,7)

    Linear Split 结果:
      Group A: ObjA(0,0), ObjC(3,2), ObjD(4,6)  → MBR: (0,0,4,6)
      Group B: ObjB(1,5), ObjE(7,1), ObjF(8,7)  → MBR: (1,1,8,7)
      重叠面积: ~8 平方单位

    Quadratic Split 结果:
      Group A: ObjA(0,0), ObjB(1,5), ObjC(3,2)  → MBR: (0,0,3,5)
      Group B: ObjD(4,6), ObjE(7,1), ObjF(8,7)  → MBR: (4,1,8,7)
      重叠面积: ~2 平方单位

    可通过配置切换为 Quadratic Split
    大多数场景下 Linear 已足够
    数据高度重叠时 Quadratic 提升明显
```

如图 6-84 所示，两种种子选择放在同一组对象上：Linear 只扫一遍挑最远的两个。Quadratic 反复挑使重叠面积增长最小的那一对。如图 6-83 所示，两者分出来的页面质量对比。

**图 6-83: 分裂结果的质量差异**

![图 6-83: 分裂结果的质量差异](assets/diagrams/fig-6-83.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-83 -->
<!-- 示意：R-Tree 两种分裂的分组结果（ObjA–ObjF 为示例对象） -->
      ┌─────────────────────────────────────┐
    0 │ A A A A                             │
      │ A A A A                             │
    1 │ A A A A B B B B B B B               │
      │ A A A A B B B B B B B               │
    2 │ A A A A B B B B B B B               │
      │ A A A A B B B B B B B               │
    3 │                                     │
      │                                     │
    4 │         A A A A B B B B             │
      │         A A A A B B B B             │
    5 │ B B B B B B B B B B B               │
      │ B B B B B B B B B B B               │
    6 │ B B B B B B B B B B B               │
      │ B B B B B B B B B B B               │
    7 │ B B B B B B B B B B B               │
      └─────────────────────────────────────┘

Linear Split 和 Quadratic Split 分组结果及 MBR 重叠对比:

  Linear Split 分组:
    种子: ObjA(0,0), ObjF(8,7)

    Group A (种子 ObjA):            Group B (种子 ObjF):
      ObjA(0,0)                       ObjF(8,7)
      ObjC(3,2) ← 分入 A              ObjB(1,5) ← 分入 B
      ObjD(4,6) ← 分入 A              ObjE(7,1) ← 分入 B

    MBRA = (0,0,4,6)                MBRB = (1,1,8,7)

    MBR 重叠:
        0   1   2   3   4   5   6   7   8

    重叠区域 ≈ 8 平方单位 (阴影)

  Quadratic Split 分组:
    种子: ObjA(0,0), ObjF(8,7) (相同)

    Group A (种子 ObjA):            Group B (种子 ObjF):
      ObjA(0,0)                       ObjF(8,7)
      ObjB(1,5) ← 分入 A (增量小)     ObjD(4,6) ← 分入 B
      ObjC(3,2) ← 分入 A (增量更小)   ObjE(7,1) ← 分入 B

    MBRA = (0,0,3,5)                MBRB = (4,1,8,7)

    MBR 重叠:
        0   1   2   3   4   5   6   7   8

      ┌─────────────────────────────────────┐
    0 │ A A A                               │
      │ A A A                               │
    1 │ A A A B B B B B B                   │
      │ A A A B B B B B B                   │
    2 │ A A A B B B B B B                   │
      │ A A A B B B B B B                   │
    3 │         B B B B B B                 │
      │         B B B B B B                 │
    4 │         B B B B B B                 │
      │         B B B B B B                 │
    5 │         B B B B B B                 │
      │         B B B B B B                 │
    6 │         B B B B B B                 │
      │         B B B B B B                 │
    7 │         B B B B B B                 │
      └─────────────────────────────────────┘
```

两种分裂策略的差别体现在代价表里：

| 指标 | Linear Split | Quadratic Split | 差距 |
| --- | --- | --- | --- |
| 种子选择 | O(N) | O(N²) | 慢 N 倍 |
| 重叠面积 | ~8 | ~2 | 4 倍改善 |
| 树深度 | 略深 | 略浅 | 5–10% |
| 查询性能 | 中等 | 更好 | 15–25% |
| 插入性能 | 快 | 稍慢 | 5–10% |

H2 默认用 Linear Split（速度优先），数据高度重叠时可以切到 Quadratic Split。

举个例子：六个空间对象散在平面上——A(0,0)、B(1,5)、C(3,2)、D(4,6)、E(7,1)、F(8,7)。

**图 6-84: Linear vs Quadratic 种子选择对比**

```text
<!-- 围栏 ch6-3:6-84 -->
<!-- 示意：两种分裂策略下二维数据点的分布与切分对比（点位为示例） -->
  y
  7 ┤                        F(8,7)
  6 ┤        D(4,6)
  5 ┤  B(1,5)
  4 ┤
  3 ┤      C(3,2)
  2 ┤
  1 ┤                        E(7,1)
  0 ┤  A(0,0)
    └──┴──┴──┴──┴──┴──┴──┴──┴──▶ x
     0  1  2  3  4  5  6  7  8
```

**Linear Split 的种子选择（O(N)）**：逐维度取边界。X 上 min=0（A）、max=8（F），间距 8；Y 上 min=0（A）、max=7（D 或 F），间距 7。X 的间距更大，于是选 X 维度，种子对是 (A, F)。

**Quadratic Split 的种子选择（O(N²)）**：对全部 15 个对象对算 `waste(a,b) = area(union(a,b)) - area(a) - area(b)`，取 waste 最大的一对。

| 对象对 | 并集矩形 | 并集面积 | 各自面积 | waste |
| --- | --- | --- | --- | --- |
| (A, F) | (0,0)–(8,7) | 56 | 0 + 1 | 55 |
| (B, E) | (1,1)–(7,5) | 24 | 0 + 0 | 24 |
| (D, E) | (4,1)–(8,6) | 20 | 0 + 0 | 20 |

三对里 (A, F) 的 waste 最大，所以 Quadratic 选出的种子对与 Linear 相同。后续的空间查询遍历如图 6-85 所示。差别在过程：Quadratic 用 O(N²) 的全量比较确认这是最优对。Linear 只扫了 N 次边界，可能错过真正的「最远」对。

两套分裂共用一个入口。`MVRTreeMap.split()` 按开关选路（`MVRTreeMap.java:299`）。线性版用 `SpatialDataType.getExtremes()` 一次选两个种子。种子取相距最远的两个键（`SpatialDataType.java:292`）。二次版用双重循环比全部配对。取合并面积最大的一对，见 `SpatialDataType.java:207`。

### 6.9.4 空间查询遍历路径

**图 6-85: 空间查询遍历路径**

![图 6-85: 空间查询遍历路径](assets/diagrams/fig-6-85.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-85 -->
<!-- 示意：范围查询在示例 R-Tree 上的遍历与剪枝（Obj1–Obj6 与各层 MBR 为示例数据） -->
范围查询的遍历路径和剪枝效果：

  查询矩形: Q = (1,2,6,6)

  树结构:
                      Root
                 MBR=(0,0,10,10)
                /                \
               /                  \
       NodeA MBR=(0,0,5,6)    NodeB MBR=(6,0,10,10)
        /        |        \       |        |        \
    LeafA1    LeafA2    LeafA3  LeafB1  LeafB2    LeafB3
   MBR=(0,0,  MBR=(1,3,  MBR=(3,0,  MBR=(6,0,  MBR=(7,5,  MBR=(8,0,
    2,6)      3,6)      5,6)      7,5)      8,10)     10,6)

  遍历过程:

  ┌─────────────────────────────────────────────────────────────────────┐
  │ Step 1: overlap(Root.MBR, Q) → YES (Root 完全包含 Q)                │
  │   ├─ Step 2: overlap(NodeA.MBR, Q) → YES (NodeA 部分包含 Q)         │
  │   │   ├─ overlap(LeafA1.MBR, Q) → YES → 检查 LeafA1 中所有对象      │
  │   │   │   └─ Obj1(1,1) → NO, Obj2(1,4) → YES ✓                      │
  │   │   ├─ overlap(LeafA2.MBR, Q) → YES → 检查 LeafA2                 │
  │   │   │   └─ Obj3(2,4) → YES ✓, Obj4(3,5) → YES ✓                   │
  │   │   └─ overlap(LeafA3.MBR, Q) → YES → 检查 LeafA3                 │
  │   │       └─ Obj5(4,2) → YES ✓, Obj6(4,5) → YES ✓                   │
  │   │                                                                 │
  │   └─ Step 3: overlap(NodeB.MBR, Q) → NO! (NodeB.MBR=(6,0,10,10)     │
  │       与 Q=(1,2,6,6) 不重叠 → 整棵子树 B 被剪枝！                   │
  │                                                                     │
  │ 结果: 访问了 4/7 个节点，剪枝了 3 个节点                            │
  │ 返回: {Obj2, Obj3, Obj4, Obj5, Obj6}                                │
  └─────────────────────────────────────────────────────────────────────┘

  剪枝的定量效果:

    节点总数      访问节点     剪枝节点     剪枝率
    7             4             3           43%
    15            8             7           47%
    31            14            17          55%
    63            25            38          60%

    随着树变大，剪枝效果更明显
    因为高层节点 MBR 更小，更容易被完全排除

  最坏情况:
    当查询矩形覆盖整个空间时 → 无剪枝 → 访问所有节点
    当数据高度重叠时 → 剪枝效果有限
    高维数据 → 维度诅咒 → 剪枝效果急剧下降
```

遍历是带剪枝的深度优先。游标由 `MVRTreeMap.findIntersectingKeys()` 建。建在 `MVRTreeMap.java:57`。非叶层先问矩形是否相交。不相交就整枝跳过（`MVRTreeMap.java:517`）。相交才下到子页，到叶层再逐键判。判据是 `SpatialDataType.isOverlap()`。判据在 `SpatialDataType.java:138`。包含查询换一个游标，叶层用 `SpatialDataType.isInside()`。叶层判据在 `SpatialDataType.java:259`。

### 6.9.5 实现位置

空间索引集中在 `mvstore/rtree` 一个包里。类关系是一条从 `SpatialIndex` 往下的单继承链。

**MVRTreeMap 的类继承和方法关系：**

```text
<!-- 围栏 ch6-3:MVMap-9e878b5f -->
│
├── MVMap 继承的方法:
│     ├── get() / put() / remove() (COW 路径)
│     └── compareAndSetRoot() (CAS)
│
├── 覆盖的方法 (R-Tree 特有):
│     ├── findIntersectingKeys() (57-59)
│     │     └── 深度优先 + AABB 重叠测试
│     ├── operate() (117-180)
│     │     ├── 选择子树 (最小面积增量)
│     │     ├── 插入到叶子
│     │     └── 向上更新 MBR
│     └── split() (299-303)
│           ├── splitLinear() (305-340)
│           └── splitQuadratic() (342-)
│
├── getBounds() (274-281)
│     └── 计算节点的 MBR
│
└── 依赖: SpatialDataType
      └── overlap() / contains() / area() / getAreaIncrease()
```

如图 6-86 所示，MVStore 里空间索引相关类的继承与协作关系。

MVStore 存储引擎中空间索引相关类的完整继承与协作关系:
**图 6-86: MVRTreeMap 在 MVStore 中的完整类关系**

![图 6-86: MVRTreeMap 在 MVStore 中的完整类关系](assets/diagrams/fig-6-86.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-86 -->
<!-- 示意：从 MVStore 经 MVMap 到 MVRTreeMap 的继承与开表关系（关系为归纳） -->
    ┌─────────────────────────────────────────────────────────────┐
    │                     MVStore (存储引擎)                      │
    │  负责: 文件 I/O, Chunk 管理, 事务提交                       │
    └────────────────────────┬────────────────────────────────────┘
                             │ openMap(name)
                             ▼
    ┌─────────────────────────────────────────────────────────────┐
    │                     MVMap (B-Tree 映射)                     │
    │  负责: COW 页面管理, 分裂/合并, 键值存储                    │
    │  属性: id, name, root, store                                │
    └────────────────────────┬────────────────────────────────────┘
                             │ extends
                             ▼
    ┌─────────────────────────────────────────────────────────────┐
    │                  MVRTreeMap (R-Tree 映射)                   │
    │  负责: 空间索引, AABB 重叠检测, 多维查询                    │
    │                                                             │
    │  ┌──────────────────────────────────────────────────────┐   │
    │  │  核心方法:                                           │   │
    │  │  findIntersectingKeys()  — 空间范围查询              │   │
    │  │  operate()               — 插入/删除/更新入口        │   │
    │  │  split()                 — 分裂算法分派              │   │
    │  │    ├─ splitLinear()      — 线性分裂 O(N)             │   │
    │  │    └─ splitQuadratic()   — 二次分裂 O(N²)            │   │
    │  │  getBounds()             — 计算节点 MBR              │   │
    │  └──────────────────────────────────────────────────────┘   │
    └────────────────────────┬────────────────────────────────────┘
                             │ uses
                             ▼
    ┌─────────────────────────────────────────────────────────────┐
    │                SpatialDataType (空间数据类型)               │
    │  负责: AABB 交集检测, 面积计算, MBR 扩展                    │
    │                                                             │
    │  ┌──────────────────────────────────────────────────────┐   │
    │  │  核心方法:                                           │   │
    │  │  overlap(a, b)          — 检测两个 MBR 是否重叠      │   │
    │  │  contains(a, b)         — 检测 a 是否包含 b          │   │
    │  │  area(mbr)              — 计算 MBR 面积              │   │
    │  │  getAreaIncrease(mbr, obj) — MBR 增加的面积          │   │
    │  └──────────────────────────────────────────────────────┘   │
    └─────────────────────────────────────────────────────────────┘
```

    MVRTreeMap 的内部节点结构:
        NonLeaf (内部节点):
            keys:   [k1, k2, ..., kn]      ← 分隔键
            children: [p1, p2, ..., pn+1]  ← 子节点引用
            mbr: (minX, minY, maxX, maxY)  ← 节点外包矩形

        Leaf (叶子节点):
            keys:   [k1, k2, ..., kn]      ← 空间对象键
            values: [v1, v2, ..., vn]      ← 空间对象值
            mbr: (minX, minY, maxX, maxY)  ← 所有对象的 MBR

    R-Tree 与 B-Tree 的关键区别:
        B-Tree: 键按顺序排列， 范围查询基于一维键序
        R-Tree: 键按空间邻近排列， 范围查询基于 AABB 重叠测试

| 文件 | 类/方法 | 行号 | 职责 |
|------|---------|------|------|
| `mvstore/rtree/MVRTreeMap.java` | `MVRTreeMap` | 25- | R-Tree 主类（继承 MVMap） |
| `mvstore/rtree/MVRTreeMap.java` | `findIntersectingKeys()` | 57-59 | 空间范围查找 |
| `mvstore/rtree/MVRTreeMap.java` | `operate()` | 117-180 | 空间插入/删除入口 |
| `mvstore/rtree/MVRTreeMap.java` | `split()` | 299-303 | 分派 Linear/Quadratic 分裂 |
| `mvstore/rtree/MVRTreeMap.java` | `splitLinear()` | 305-340 | 线性分裂算法 |
| `mvstore/rtree/MVRTreeMap.java` | `splitQuadratic()` | 342- | 二次分裂算法 |
| `mvstore/rtree/MVRTreeMap.java` | `getBounds()` | 274-281 | 计算节点外包矩形 |
| `mvstore/rtree/SpatialDataType.java` | `SpatialDataType` | - | 空间数据类型（AABB 检测等） |

### 6.9.6 应用场景

R-Tree 只在空间查询上划算，二维以上的数据才用得上。

- **地理空间查询**：`WHERE SHAPE && Polygon(...)` 空间相交
- **用户自定义空间索引**：H2 的 `CREATE MEMORY TABLE ... AS SELECT * FROM spatial_data`
- **GIS 系统**：地理坐标范围查询
- **碰撞检测**：矩形区域重叠查询

**R-Tree 在不同领域中的空间查询示例：**

范围查询和最近邻查询是 R-Tree 最常见的两种应用模式（如图 6-87 所示）。

```text
<!-- 围栏 ch6-3:GIS-ed88f77d -->
GIS 系统:
  SELECT * FROM parks
  WHERE SHAPE && Geom(Envelope(116.3,39.9,116.5,40.0))
  → 查找北京某区域内的所有公园

碰撞检测:
  SELECT * FROM objects
  WHERE SHAPE && Geom(Envelope(x1,y1,x2,y2))
  → 查找与给定区域重叠的所有对象

空间连接:
  SELECT * FROM roads r, parcels p
  WHERE r.SHAPE && p.SHAPE
  → 查找与道路相交的地块

  SELECT * FROM pois
  WHERE SHAPE && Geom(Expand(Envelope(lng,lat), radius))
  → 查找某点周围半径内的 POI
```

**图 6-87: R-Tree 范围查询与最近邻查询路径**

![图 6-87: R-Tree 范围查询与最近邻查询路径](assets/diagrams/fig-6-87.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-87 -->
<!-- 示意：R-Tree 遍历与剪枝（示例树） -->
R-Tree 在不同查询类型下的遍历路径和剪枝效果:

  1. 范围查询 (Range Query):
     查询: 查找所有与 Q=(1,2,6,6) 重叠的对象

     节点树:

                Root [MBR=(0,0,10,10)]
                   /              \
                  /                \
        NodeA [MBR=(0,0,5,6)]   NodeB [MBR=(6,0,10,10)]
             /        \                 /          \
            /          \               /            \
     LeafA1(0,0,2,6) LeafA2(3,0,5,6) LeafB1(6,0,8,3) LeafB2(7,5,10,10)
       [Obj1(1,1)]      [Obj3(2,4)]     [Obj5(6,1)]     [Obj7(7,5)]
       [Obj2(1,4)]      [Obj4(3,5)]     [Obj6(7,2)]     [Obj8(8,7)]

     遍历路径:
        访问 Root → 访问 NodeA → 检查 LeafA1 → 检查 LeafA2 → 剪枝 NodeB
        NodeB 的 MBR=(6,0,10,10) 与 Q 只在 x=6 这条竖直边上相接，交集面积为零；
        其下 Obj5(6,1)、Obj6(7,2)、Obj7(7,5)、Obj8(8,7) 都不落在 Q 内，故整枝剪掉。
        ┌─────────────────────────────────────────────────────────────┐
        │ 访问节点: 4/7                                               │
        │ 剪枝节点: 3 (NodeB + LeafB1 + LeafB2)                       │
        │ 结果: {Obj2, Obj3, Obj4}  (与 Q 重叠的对象)                 │
        └─────────────────────────────────────────────────────────────┘

  2. 最近邻查询 (Nearest Neighbor Query):
     查询: 查找离点 P(1,1) 最近的对象

     遍历路径 (深度优先 + 剪枝):
        Step 1: 访问 Root, 计算 NodeA 和 NodeB 的最小距离

                dist(Root→P) = 0 (包含 P)
                dist(NodeA→P) = 0 (包含 P)
                dist(NodeB→P) = 5 (最近点在(6,0))

        Step 2: 优先访问 NodeA (距离更小)

                检查 LeafA1: Obj1(1,1) → dist=0! 最优解找到
                检查 LeafA2: Obj3(2,4) → dist=3.16, 大于 0 → 剪枝

        Step 3: 检查 NodeB: dist=5 > 0 → 整棵子树剪枝!

        ┌─────────────────────────────────────────────────────────────┐
        │ 访问节点: 3/7                                               │
        │ 结果: Obj1(1,1), 距离 = 0 (P 正好落在 Obj1 上)              │
        └─────────────────────────────────────────────────────────────┘

  3. 空间连接 (Spatial Join):
     查询: 查找所有道路和地块的空间交集

        Roads R-Tree                   Parcels R-Tree

          Root_R                          Root_P
         /      \                        /      \
     NodeR1    NodeR2              NodeP1      NodeP2
      /   \     /   \               /   \       /   \
     L1   L2   L3   L4           P1L1  P1L2  P2L1  P2L2

     Join 算法:

        1. overlap(Root_R, Root_P) → YES → 递归到子节点
        2. overlap(NodeR1, NodeP1) → YES → 继续
        3. overlap(NodeR1, NodeP2) → NO → 剪枝
        4. overlap(L1, P1L1) → YES → 检查所有对象对
        5. overlap(L1, P1L2) → NO → 剪枝

     ┌─────────────────────────────────────────────────────────────┐
     │ 空间连接的剪枝效率取决于 MBR 的紧密程度                     │
     │ MBR 越紧密 → 重叠检测越精确 → 剪枝率越高                    │
     │ 这就是 R-Tree 分裂质量直接影响查询性能的原因                │
     └─────────────────────────────────────────────────────────────┘
```

如图 6-88 所示，R-Tree 的适用场景评分矩阵。
评分覆盖范围查询（Range Query）、最近邻查询（Nearest Neighbor Query）、空间连接（Spatial Join）与 k 最近邻（k-Nearest-Neighbor，kNN）四类查询，分值区间 1-10：

**图 6-88: R-Tree 适用场景评分矩阵**

| 维度 | 范围查询 | 最近邻 | 空间连接 | kNN | 适用场景 |
| --- | --- | --- | --- | --- | --- |
| 2D | 10 | 9 | 9 | 8 | GIS 地理空间 |
| 3D | 9 | 8 | 8 | 7 | 3D 建模 |
| 4D | 8 | 7 | 7 | 6 | 时空数据 |
| 5D | 7 | 6 | 5 | 4 | 多维分析 |
| 10D | 4 | 3 | 2 | 1 | 维度诅咒! |
| 20D | 1 | 1 | 1 | 1 | 性能极差 |

维度诅咒的表现:

- 5 维以下: R-Tree 表现出色， 剪枝效率 > 50%
- 5-10 维: 剪枝效率急剧下降， 接近全表扫描
- 10 维以上: R-Tree 不如顺序扫描 (需要额外空间开销)

R-Tree vs 其他空间索引结构:

| 索引类型 | 插入速度 | 查询速度 | 内存占用 | 实现复杂度 |
| --- | --- | --- | --- | --- |
| R-Tree | 高 | 高 | 中 | 中 |
| R*-Tree | 中 | 很高 | 高 | 高 |
| Quadtree | 高 | 中 | 低 | 低 |
| Grid | 很高 | 低 | 低 | 低 |
| KD-Tree | 低 | 很高 | 高 | 高 |

场景与推荐索引:

| 场景 | 推荐索引 | 理由 |
| --- | --- | --- |
| GIS 应用 | R-Tree | 2D 范围查询， 支持动态数据 |
| 游戏碰撞检测 | Quadtree | 2D 空间， 对象频繁移动 |
| 高维数据 (10+) | KD-Tree | 维度诅咒下表现更好 |
| 静态数据集 | R*-Tree | 查询性能最佳 |
| 实时地图 | Grid | 更新频繁， 实现简单 |

- H2 使用 MVRTreeMap 继承 MVMap 的 COW 机制
- R-Tree 是 MVStore 中唯一的内置空间索引
- 对于 2D/3D 空间查询， R-Tree 是最佳整体选择

### 6.9.7 优缺点

R-Tree 在多维空间查询中优势显著，但高维场景下存在"维度诅咒"的局限（如图 6-90 所示）。

**优势：**
- 范围查询高效（AABB 剪枝大幅减少检查量）
- 树形结构支持平衡的空间分割
- 支持多维度（默认 2D，可扩展）
- 与 MVMap 的 COW 机制无缝集成

**局限：**
- 高维数据（>10 维）有"维度诅咒"，性能急剧下降
- 分裂算法选择影响树质量，Linear 快但质量差，Quadratic 好但慢
- 对象形状必须是矩形，MBR 近似可能产生假阳性
- 重叠可能导致多个子树都需要访问

```text
<!-- 围栏 ch6-3:AABB-e3ecd918 -->
┌──────────────────────────────────────────────────────────────────┐
│  维度          │  优势                   │  局限                 │
├────────────────┼─────────────────────────┼───────────────────────┤
│  范围查询      │  AABB 高效剪枝            │  维度诅咒 >10 维    │
│  空间分割      │  自适应数据分布            │  分裂质量依赖算法  │
│  对象形状      │  通用 MBR 近似            │  非矩形对象假阳性   │
│  并发          │  继承 COW 无锁读          │  写入时 MBR 更新复杂│
│  实现复杂度    │  继承 MVMap 框架          │  分裂/插入逻辑复杂  │
│  多维扩展      │  支持任意维度             │ 存储开销随维度线性增│
└──────────────────────────────────────────────────────────────────┘
```
如图 6-89 所示，不同维度下 MBR 的重叠画出来，重叠越少查询越省。
**图 6-89: R-Tree 不同维度的 MBR 重叠可视化**
![图 6-89: R-Tree 不同维度的 MBR 重叠可视化](assets/diagrams/fig-6-89.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-89 -->
<!-- 示意：R-Tree 在 2、5、10 维下 MBR 重叠程度与剪枝效率的对比（重叠率为估算） -->
R-Tree 在不同维度下 MBR 重叠率的直观对比:

  2 维 (重叠率 ~5-10%):
  ┌─────────────────────────────────────────────────────────────────┐
  │  ┌─────┐     ┌─────┐     ┌─────┐      ┌─────┐      ┌─────┐      │
  │  │  A  │     │  B  │     │  C  │      │  D  │      │  E  │      │
  │  └─────┘     └─────┘     └─────┘      └─────┘      └─────┘      │
  │  少量重叠, R-Tree 剪枝效率高 (50-60%)                           │
  └─────────────────────────────────────────────────────────────────┘

  5 维 (重叠率 ~35-50%):
  ┌─────────────────────────────────────────────────────────────────┐
  │  ┌──────────────┐                                               │
  │  │  ┌─────┐     │     ┌─────┐                                   │
  │  │  │  A  │  B  │     │  C  │     ┌─────┐                       │
  │  │  └─────┘     │     └─────┘     │  D  │                       │
  │  │  ┌─────┐     │                 └─────┘                       │
  │  │  │  E  │  F  │                                               │
  │  │  └─────┘     │     MBR 开始显著重叠                          │
  │  └──────────────┘    剪枝效率下降到 ~10-25%                     │
  └─────────────────────────────────────────────────────────────────┘

  10 维 (重叠率 ~85-95%):
  ┌─────────────────────────────────────────────────────────────────┐
  │  ┌───────────────────────────────────────────────────────────┐  │
  │  │  几乎所有 MBR 都大面积重叠                                │  │
  │  │  ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐  │  │
  │  │  │ A B │  │ C D │  │ E F │  │ G H │  │ I J │  │ K L │  │  │
  │  │  └─────┘  └─────┘  └─────┘  └─────┘  └─────┘  └─────┘  │  │
  │  │  维度诅咒: 剪枝效率 < 1%                                  │  │
  │  │  访问几乎所有节点, R-Tree 名存实亡                        │  │
  │  └───────────────────────────────────────────────────────────┘  │
  └─────────────────────────────────────────────────────────────────┘

  R-Tree 适用的维度限制:
  维度      MBR 重叠    剪枝率     有效节点访问    推荐?
  ─────────────────────────────────────────────────────────────
  2D        5-10%       50-60%     40-50%          ★ 强烈推荐
  3D        10-20%      40-50%     50-60%          ★ 推荐
  4D        20-35%      25-40%     60-75%          ✓ 可用
  5D        35-50%      10-25%     75-90%          ⚠ 谨慎
  10D       85-95%      < 1%       99%+            ✗ 不推荐
  20D       > 95%       < 0.1%     ~100%           ✗ 换算法
```

**图 6-90: R-Tree 各维度性能衰减与替代方案**

![图 6-90: R-Tree 各维度性能衰减与替代方案](assets/diagrams/fig-6-90.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-90 -->
<!-- 示意：R-Tree 查询时间随维度增长而上升与全表扫描的交叉曲线（数值为示例） -->
R-Tree 性能随维度增加而衰减的详细分析:

  查询时间随维度增长:
  查询时间 (ms)
    100 ┤
        │
     80 ┤                        ● 全表扫描
        │                       ╱
     60 ┤                      ╱
        │                     ╱
     40 ┤                    ╱
        │                   ╱
     20 ┤   ●────────────●╱─────── 维度诅咒
        │  ╱           ╱
      0 ┤─●───────●───●──────────────────▶ 维度
        │ 2       4   6   8   10  12  14
        │       R-Tree 表现良好 ↗     ← 性能崩塌
```

MBR 重叠率随维度变化:

| 维度 | MBR 重叠率 | 剪枝率 | 有效节点访问率 |
| --- | --- | --- | --- |
| 2D | 5-10% | 50-60% | 40-50% |
| 3D | 10-20% | 40-50% | 50-60% |
| 4D | 20-35% | 25-40% | 60-75% |
| 5D | 35-50% | 10-25% | 75-90% |
| 6D | 50-65% | 5-10% | 90-95% |
| 8D | 70-85% | < 5% | 95%+ |
| 10D | 85-95% | < 1% | 99%+ |

R-Tree 局限的缓解方案:

| 局限 | 缓解方案 | 效果 |
| --- | --- | --- |
| 维度诅咒 (>10 维) | 降维 (PCA/SVD) | 中 |
|  | 改用 KD-Tree / X-Tree | 好 |
| 分裂质量 (Linear Split) | 切换 Quadratic Split | 好 |
|  | 改用 R*-Tree 强制重插 | 很好 |
| 非矩形对象 (MBR 假阳性) | 使用精确几何检测作为后过滤 | 好 |
| 重叠导致多路径访问 | 使用 R*-Tree 改进分裂策略 | 好 |

H2 的应对策略:

- H2 默认使用 Linear Split (速度快)
- 提供 Quadratic Split 配置选项 (分裂质量高)
- 依赖后台压缩整理页面 (间接改善 MBR)
- MVStore 的 COW 机制自动版本化空间数据

### 6.9.8 设计权衡

分裂策略的取舍是速度与重叠面积：Linear 快，Quadratic 紧。

**Linear vs. Quadratic 分裂：**

| 特性 | Linear Split | Quadratic Split |
|------|-------------|-----------------|
| 复杂度 | O(N) | O(N²) |
| 树质量 | 较低（MBR 重叠较多） | 较高（MBR 重叠较少） |
| 查询性能 | 中等 | 更好 |

```text
<!-- 围栏 ch6-3:Linear-88bb4353 -->
分裂策略选择决策:

                    数据重叠程度?
                    │
          ┌─────────┴──────────┐
          │                     │
        低 (大部分分离)        高 (大量重叠)
          │                     │
          ▼                     ▼
  ┌──────────────────┐ ┌────────────────────────┐
  │ Linear Split ✓   │ │ 需要减少重叠?          │
  │                  │ │                        │
  │ O(N) 快速分裂    │ │   YES              NO  │
  │ 重叠可接受       │ │    │                │  │
  │ 查询效率足够     │ │    │                │  │
  └──────────────────┘ │    ▼                ▼  │
                       │  ┌─────────┐ ┌───────┐ │
                       │  │Quadratic│ │Linear │ │
                       │  │Split    │ │Split  │ │
                       │  └─────────┘ └───────┘ │
                       └────────────────────────┘

  H2 默认: Linear (O(N))
  可配置 quadraticSplit=true 使用 Quadratic (O(N²))
  建议: 数据高度重叠时选择 Quadratic
```

H2 默认使用 Linear 分裂，可通过 `quadraticSplit=true` 配置切换为 Quadratic。对于大部分地理空间查询，Linear 已经足够，Quadratic 在数据高度重叠时提升明显。

**R-Tree vs. Grid Index：**

网格索引固定网格大小，适合均匀分布数据。R-Tree 自适应数据分布，适合非均匀数据。H2 选择 R-Tree 是因为空间索引的通用性需求。

```text
<!-- 围栏 ch6-3:Tree-ac9eb842 -->
R-Tree vs. Grid Index 对比:

  特征               R-Tree                  Grid Index
  ──────────────────────────────────────────────────────────
  结构              平衡树                  固定网格
  自适应            是 (数据驱动)            否 (网格大小固定)
  均匀数据          良好                    优秀
  非均匀数据        优秀                    差 (空网格多)
  高维              支持 (维度诅咒)          支持 (网格数爆炸)
  动态插入          ✓                       需重建
  范围查询          高效                    高效
  点查询            O(log N)                O(1) 哈希
  实现复杂度        复杂                    简单

  H2 的选择: R-Tree
  原因:
    · 空间数据通常非均匀分布 (地理上聚集)
    · 支持动态插入和删除 (MVStore 的 COW 模式)
    · 通用性更强, 支持各种空间查询
    · 网格索引不适合 H2 的 append-only 存储模型
```

**COW 适配：** MVRTreeMap 的 `operate()` 比 MVMap 更复杂。原因在于 R-Tree 的插入位置需要计算面积增量，而且分裂后需要更新父节点的 MBR 边界。COW 模式下，这需要沿路径复制所有受影响的页面。

---

分裂方式是一个可调项，缺省走线性。开关是 `MVRTreeMap.isQuadraticSplit()`。只有配置里 `quadraticSplit` 打开时它为真。否则 `MVRTreeMap.split()` 走线性那条。选路在 `MVRTreeMap.java:299`。二次分裂的收益是矩形更紧，查询时剪掉的枝更多。代价是每插一个键都比一遍全部配对（`SpatialDataType.java:207`）。线性分裂的代价曲线更平，但页会变松。

## 6.18 SQL 解析 (Recursive Descent)

### 6.10.1 核心描述

SQL 解析只有两遍：第一遍按 token 分派建语句对象，出错再跑一遍收集期望。

语法分析的入口按当前 token 分派，`switch` 的每个分支对应一类语句：

```java
// Parser.java:600-612
    private Prepared parsePrepared() {
        int start = tokenIndex;
        Prepared c = null;
        switch (currentTokenType) {
        case END_OF_INPUT:
        case SEMICOLON:
            c = new NoOperation(session);
            setSQL(c, start);
            return c;
        case PARAMETER:
            // read the ? as a parameter
            // this is an 'out' parameter - set a dummy value
            readParameter().setValue(ValueNull.INSTANCE);
```

H2 的 SQL 解析器采用经典的两阶段架构：**Tokenizer（词法分析）→ Parser（递归下降语法分析）**。这种分离使解析器的实现更清晰——Tokenizer 处理字符级细节，Parser 专注于 Token 级别的语法结构。解析器在 SQL 执行全链路中的位置详见第7章《SQL 执行全流程》。

**两阶段架构概览：**

```text
<!-- 围栏 ch6-3:SQL-a114ce56 -->
SQL 字符串 → Tokenizer → Token 序列 → Parser → AST (语法树)

  "SELECT a.id FROM users WHERE a.name = 'Alice'"
       │
       ▼
  Tokenizer.next():
    → SELECT keyword
    → identifier "a"
    → DOT
    → identifier "id"
    → FROM keyword
    → identifier "users"
    → WHERE keyword
    → identifier "a"
    → DOT
    → identifier "name"
    → EQUAL
    → STRING "Alice"
       │
       ▼
  Parser.parsePrepared():
    → 识别第一个 Token 为 SELECT
    → 调用 parseQuery()
      → 调用 parseSelectExpressions()
      → 调用 parseTableReference()
      → 调用 parseExpression() for WHERE
       │
       ▼
  AST:
    Select
      ├── SelectList: [ColumnExpr(a.id)]
      ├── FromClause: Table(users)
      └── WhereClause: Compare(=, Column(a.name), String(Alice))
```

**Tokenizer 是字符级状态机（`Tokenizer.tokenize()`，`Tokenizer.java:162`）：**

它不提供"取下一个 Token"，而是一次把整条 SQL 切成 Token 列表：`loop: for (int i = 0; i <= end;)` 逐个字符 `switch`。每种字符有自己的读法，读完把下标推到下一个未处理字符。

| 首字符 | 处理方式 | 代码位置 |
| --- | --- | --- |
| `'` | `readCharacterString()` 读字符串字面量，支持 `U&`、`X`、`B` 前缀 | `Tokenizer.java:1093` |
| `"` 与反引号 | `readQuotedIdentifier()` 读带引号的标识符 | `Tokenizer.java:1042` |
| `$` | `$$` 包裹的字符串，或 `$n` 形式的参数下标（`parseParameterIndex()`） | `Tokenizer.java:1449` |
| 字母、`_`、`#` | `readIdentifier()` 读整个词，再交 `readA()`…`readZ()` 按首字母判关键字 | `Tokenizer.java:554` |
| `!` `&` 等双字符运算符 | 当场看下一个字符决定是 `!=`、`&` 还是语法错 | `Tokenizer.java:169` |

Token 编码不按字符分码，而是让关键字占住一段连续区间：`Token.java:43` 的 `EQUAL = LITERAL + 1` 起，后继常量逐一 `+1`。关键字区间的上下界由 `ParserUtil.FIRST_KEYWORD` 与 `LAST_KEYWORD` 给出。判"这是不是关键字"因此退化成一次区间比较：

```java
// ParserBase.java:109-111
    static boolean isKeyword(int tokenType) {
        return tokenType >= FIRST_KEYWORD && tokenType <= LAST_KEYWORD;
    }
```

关键字、标识符与字面量于是各有各的区间。`Parser` 里的分派可以只比一次大小就分流，不必逐串比对。

**Parser 是递归下降解析器（`Parser.parsePrepared()`，`Parser.java:591`）：**

每个语法规则对应一个方法，方法之间靠"读掉当前 Token、再递归读子规则"推进。`parsePrepared()` 只看当前 Token 类型：`SELECT`、`VALUES`、`WITH` 和左括号交给 `parseQuery()`（`Parser.java:2580`）。`INSERT`、`UPDATE`、`DELETE` 各交给自己的 `parseXxx()`；不带引号的标识符再按首字母分派（`readIf("ALTER")`、`readIf("ANALYZE")`——两级 `switch` 合起来覆盖上百条语句）。消费 Token 的两个原语在 `ParserBase`：

```java
// ParserBase.java:361-391
    final void read(String expected) {
        if (!testToken(expected, token)) {
            addExpected(expected);
            throw getSyntaxError();
        }
        read();
    }

    final void read(int tokenType) {
        if (tokenType != currentTokenType) {
            addExpected(tokenType);
            throw getSyntaxError();
        }
        read();
    }

    final void readCompat(int tokenType) {
        if (tokenType != currentTokenType) {
            throw getSyntaxError();
        }
        read();
    }

    final boolean readIf(String tokenName) {
        if (testToken(tokenName, token)) {
            read();
            return true;
        }
        addExpected(tokenName);
        return false;
    }
```

`read()` 断言当前 Token 就是期待的那一个，不是就地抛语法错；`readIf()` 则是"有就吃掉、没有返回 `false`"。条件子句因此能写成线性的 `if (readIf("WHERE")) …`，不需要回溯。表达式层按优先级逐层下降，每层只做"循环吃掉同级运算符"这一件事。左结合的 `+ - * /` 与 `||` 都用 `while` 写成循环——栈深度只跟括号嵌套层数有关。它不跟运算符个数有关。

**词法分析与语法分析的职责分工：**

```text
<!-- 围栏 ch6-3:Tokenizer-3975ba21 -->
Tokenizer (词法分析) vs Parser (语法分析) 的职责边界

  SQL 输入: SELECT a.id FROM users WHERE a.name = 'Alice'
                    │
                    ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  Tokenizer (字符级)                                         │
  │                                                             │
  │  输入: 字符流 "SELECT a.id FROM users WHERE a.name = 'A"... │
  │                                                             │
  │  输出: Token 流 [SELECT, ID(a), DOT, ID(id), FROM, ...]     │
  │                                                             │
  │  职责:                                                      │
  │    · 识别标识符/关键字                                      │
  │    · 解析数字和字符串字面量                                 │
  │    · 识别运算符和分隔符                                     │
  │    · 跳过空白和注释                                         │
  │    · 关键字查找 (keywordMap)                                │
  └─────────────────────────────────────────────────────────────┘
                              │
                              ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  Parser (Token 级)                                          │
  │                                                             │
  │  输入: Token 流 [SELECT, ID(a), DOT, ID(id), FROM, ...]     │
  │                                                             │
  │  输出: AST (抽象语法树)                                     │
  │                                                             │
  │  职责:                                                      │
  │    · 识别 SQL 语句类型 (SELECT/INSERT/UPDATE/...)           │
  │    · 验证语法正确性                                         │
  │    · 构建 AST 节点                                          │
  │    · 处理可选语法 (readIf)                                  │
  │    · 生成错误消息                                           │
  └─────────────────────────────────────────────────────────────┘

    Token = (type, value, startPos, endPos)
    类型编码使用位掩码: EQUAL=0x3C0, BIGGER=0x3E0
    通过位运算快速判断 Token 类别
```

### 6.10.2 Tokenizer 字符分派图

如图 6-91 所示，Tokenizer 的字符级状态分派：读到一个字符，先查它属于哪一类。


**图 6-91: Tokenizer 字符分派图**

![图 6-91: Tokenizer 字符分派图](assets/diagrams/fig-6-91.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-91 -->
<!-- 示意：Tokenizer 按首字符分派的完整分派图（归纳：字母经 readA()…readZ() 再到 readIdentifierOrKeyword()） -->
Tokenizer 字符级状态分派：

  输入字符
       │
       ▼
  ┌─────────────────────────────────────────────────────────────────────────┐
  │                        Tokenizer.tokenize()                             │
  │                                                                         │
  │  1. 跳过空白: c <= ' ' 或 Character.isSpaceChar(cp)                     │
  │                                                                         │
  │  2. 根据第一个字符分派:                                                 │
  │                                                                         │
  │     ┌─ 'a'-'z', 'A'-'Z', '_', '$' ────▶ readIdentifierOrKeyword()       │
  │     │                                      │                            │
  │     │                                      ├─ 关键字? → 返回关键字 Token│
  │     │                                      │   例: SELECT, FROM, WHERE  │
  │     │                                      └─ 标识符 → 返回 IDENTIFIER  │
  │     │                                                                   │
  │     ├─ '0'-'9' ────────────────────────▶ readNumeric()                  │
  │     │                                      ├─ 整数 → 返回 INT           │
  │     │                                      ├─ 浮点 → 返回 DECIMAL       │
  │     │                                      └─ 科学计数法 → 返回 DOUBLE  │
  │     │                                                                   │
  │     ├─ '\'' ────────────────────────────▶ readCharacterString()         │
  │     │     │                                                             │
  │     │     └─ 直到下一个 '\''（支持 '' 转义） → 返回 STRING              │
  │     │                                                                   │
  │     ├─ '"' ────────────────────────────▶ readQuotedIdentifier()         │
  │     │     │                                                             │
  │     │     └─ 返回带引号的标识符                                         │
  │     │                                                                   │
  │     ├─ '=' ────────────────────────────▶ EQUAL                          │
  │     ├─ '<' ──────────────────┬─────────▶ SMALLER                        │
  │     │                        ├─ '=' ──▶ SMALLER_EQUAL                   │
  │     │                        └─ '>' ──▶ NOT_EQUAL                       │
  │     ├─ '>' ──────────────────┬─────────▶ BIGGER                         │
  │     │                        └─ '=' ──▶ BIGGER_EQUAL                    │
  │     ├─ '(' ────────────────────────────▶ OPEN_PAREN                     │
  │     ├─ ')' ────────────────────────────▶ CLOSE_PAREN                    │
  │     ├─ ',' ────────────────────────────▶ COMMA                          │
  │     ├─ ';' ────────────────────────────▶ SEMICOLON                      │
  │     ├─ '.' ────────────────────────────▶ DOT                            │
  │     ├─ '+' ────────────────────────────▶ PLUS_SIGN                      │
  │     ├─ '-' ────────────────────────────▶ MINUS_SIGN (或 → 负号)         │
  │     ├─ '*' ────────────────────────────▶ ASTERISK                       │
  │     ├─ '/' ────────────────────────────▶ SLASH                          │
  │     ├─ '|' ──────────────────┬─────────▶ CONCATENATION (||)             │
  │     │                        └─ ...                                     │
  │     ├─ '&' ────────────────────────────▶ SPATIAL_INTERSECTS             │
  │     ├─ ':' ────────────────────────────▶ COLON                          │
  │     ├─ '?' ────────────────────────────▶ PARAMETER (?)                  │
  │     └─ 其他 ──────────────────────────▶ 抛出 ParseException             │
  │                                                                         │
  │  3. 返回 Token（KeywordToken / IdentifierToken / 字面量 Token）         │
  └─────────────────────────────────────────────────────────────────────────┘

  readIdentifierOrKeyword 的详细逻辑:

    readA(sql, end, tokenStart, tokens):            // 首字母 a/A 的分支，b…z 同形
        endIndex = findIdentifierEnd(sql, end, tokenStart)
        type = eq("ALL", …) ? ALL : eq("AND", …) ? AND : … : IDENTIFIER
        return readIdentifierOrKeyword(sql, tokenStart, tokens, endIndex, type)

    readIdentifierOrKeyword(sql, tokenStart, tokens, endIndex, type):
        type == IDENTIFIER    → new Token.IdentifierToken(
                                  tokenStart, extractIdentifier(sql, tokenStart, endIndex), …)
        nonKeywords.get(type) → new Token.KeywordOrIdentifierToken(tokenStart, type, …)
        否则                  → new Token.KeywordToken(tokenStart, type)

    关键字→类型表不在 Tokenizer 里: ParserUtil.KEYWORDS（HashMap<String, Integer>，
    ParserUtil.java:481 的静态块里逐个 map.put("SELECT", SELECT)），由
    ParserUtil.getTokenType(String, boolean, boolean)（:678）查；那是 isKeyword /
    isSimpleIdentifier 的判据，tokenize 的扫描循环不经过它。

    非字母的标识符起始字符: '_' '$' '#' 等 → readIdentifier() → IdentifierToken。
```

**关键字分类表:**

| 类别 | 关键字 | Token 类型 |
| --- | --- | --- |
| 查询 | SELECT, FROM, WHERE, JOIN, ON, GROUP, BY, HAVING, ORDER, LIMIT, OFFSET, UNION, ALL, DISTINCT | KEYWORD_SELECT |
| DML | INSERT, INTO, VALUES, UPDATE, SET, DELETE | KEYWORD_INSERT |
| DDL | CREATE, TABLE, INDEX, DROP, ALTER, ADD, COLUMN | KEYWORD_CREATE |
| 事务 | BEGIN, COMMIT, ROLLBACK, SAVEPOINT | KEYWORD_BEGIN |
| 函数 | COUNT, SUM, AVG, MIN, MAX, CAST, COALESCE, NULLIF | KEYWORD_COUNT |
| 类型 | INT, BIGINT, VARCHAR, BOOLEAN, DATE, TIMESTAMP | KEYWORD_INT |
| 条件 | AND, OR, NOT, IN, BETWEEN, LIKE, IS, NULL, EXISTS | KEYWORD_AND |
| 连接 | LEFT, RIGHT, INNER, OUTER, CROSS, JOIN, ON, USING | KEYWORD_LEFT |
| 控制 | IF, CASE, WHEN, THEN, ELSE, END, FIRST, LAST | KEYWORD_IF |

关键字的类型表是 `ParserUtil.KEYWORDS`（`HashMap<String, Integer>`，200+ 个关键字，静态块里逐个 `map.put`），查找方法是 `ParserUtil.getTokenType`。（如图 6-92 所示）
扫描器里一个标识符的归类路径:
  1. 首字母决定 readA()…readZ() 的哪一个（'_' '$' 等走 readIdentifier()）
  2. findIdentifierEnd() 定出标识符区间，eq() 逐串比较得出 ParserUtil 里的类型
  3. eq() 全不命中则为 IDENTIFIER
  4. readIdentifierOrKeyword() 按类型造 Token：关键字 → KeywordToken, 否则 → IdentifierToken
**图 6-92: Tokenizer 扫描过程的字符级状态转换**

```text
<!-- 围栏 ch6-3:6-92 -->
<!-- 示意：一条 SELECT 从左到右逐 Token 扫描的过程与每个 Token 的类型（语句为示例，类型名取 ParserUtil / Token 的常量） -->
  Token 1: 扫描字符 S→E→L→E→C→T → readS() 里 eq("SELECT") 命中 → type = SELECT
           ┌─ readS() 末尾调用 readIdentifierOrKeyword()
           │   tokenStart=0, endIndex=6
           │   type != IDENTIFIER → new Token.KeywordToken(0, SELECT)
           └─ Token: tokenType()=SELECT, start=0（Token 只存起点与类型）

  Token 2: 跳过空白 → 扫描 i→d → readI() 的 eq(...) 都不命中 → IDENTIFIER
  Token 3: 扫描 , → COMMA
  Token 4: 跳过空白 → 扫描 n→a→m→e → readN() 未命中 → IDENTIFIER
  Token 5: 跳过空白 → readF() 里 eq("FROM") 命中 → FROM
  Token 6: 跳过空白 → 扫描 u→s→e→r→s → IDENTIFIER
  Token 7: 跳过空白 → readW() 里 eq("WHERE") 命中 → WHERE
  Token 8: 跳过空白 → 扫描 a→g→e → IDENTIFIER
  Token 9: 扫描 > → BIGGER
  Token 10: 扫描 1→8 → readNumeric() → new Token.IntegerToken(start, 18)
  Token 11: 扫描 ; → SEMICOLON
```

Tokenizer 在处理完整 SQL 语句时的状态流转和 Token 序列:

  输入 SQL: "SELECT id, name FROM users WHERE age > 18;"

  处理过程 (字符级):

  位置: 0  1  2  3  4  5  6  7  8  9  10 11 12 13 14 15 16 17 18 19 20 21 22 ...
  字符: S  E  L  E  C  T  sp i  d  ,  sp n  a  m  e  sp F  R  O  M  sp u  s  ...
        ↑
  Tokenizer.next():


  最终 Token 序列:

```text
<!-- 围栏 ch6-3:SELECT-3bd20060 -->
  ┌──────────┬──────────┬───────┬────────┬───────┬────────┬─────────┬──────┬──────┬───────┬──────────┐
  │  SELECT  │   id     │  ,    │  name  │ FROM  │ users  │  WHERE  │ age  │  >   │  18   │    ;     │
  │ KEYWORD  │IDENTIFIER│ COMMA │IDENTIFI│PREDICA│IDENTIFI│ PREDICA │IDENTIF│BIGGER│ INT   │SEMICOLON│
  └──────────┴──────────┴───────┴────────┴───────┴────────┴─────────┴──────┴──────┴───────┴──────────┘
```

  扫描器分类统计:

```text
<!-- 围栏 ch6-3:scanIdentifierOrKeyword-034afd17 -->
    扫描类型             调次数  处理时间    占比
    ─────────────────────────────────────────────
    scanIdentifierOrKeyword  4    ~2 μs    40%
    scanNumber               1    ~0.5 μs  10%
    scanString               0    0         0%
    scanQuotedIdentifier     0    0         0%
    单字符 Token             6    ~0.3 μs  50%
    skipWhitespace           5    ~0.2 μs  忽略
```

性能特征：
    整个 SQL 解析的 Tokenize 阶段通常 < 10 μs
    Tokenizer 是纯字符操作， 无内存分配(使用预分配数组)
    关键字查找使用 HashMap<String, TokenType>, O(1) 时间

### 6.10.3 递归下降调用树——SELECT 解析

SELECT 的解析是一条递归下降链：每个子句一个 `parseXxx`，谁也不会越界。表达式按优先级逐层收紧，调用树最深七层，嵌套子查询另计，如图 6-93 所示。

**图 6-93: 递归下降调用树——SELECT 解析**

![图 6-93: 递归下降调用树——SELECT 解析](assets/diagrams/fig-6-93.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-93 -->
<!-- 示意：SELECT 的递归下降路径（跨 parsePrepared、parseQuery、parseSelect、readExpression） -->
SELECT 语句的完整递归下降解析调用树：

  parsePrepared()
    │
    ├─ 识别: currentToken == SELECT
    │
    └─ parseQuery()
         │
         ├─ read("SELECT")        // 消费 SELECT 关键字
         │
         ├─ parseSelectExpressions()
         │    ├─ readExpression()     // 第一个列表达式
         │    │    ├─ readAnd()
         │    │    │    └─ readCondition()
         │    │    │         └─ readConcat()
         │    │    │              └─ readSum()
         │    │    │                   └─ readFactor()
         │    │    │                        └─ readTerm()
         │    │    │                             └─ readTermWithIdentifier()
         │    │    │                                  ├─ 识别: a.name
         │    │    │                                  │   → Column("a","name")
         │    │    │                                  └─ 或识别: COUNT(*)
         │    │    │                                      → Function("COUNT")
         │    │    └─ (循环) readIf(",") → 解析下一个表达式
         │    │         └─ readExpression()
         │    │              └─ ...
         │    └─ (继续直到没有更多逗号)
         │
         ├─ read("FROM")
         │
         ├─ readTableReference()
         │    ├─ readTablePrimary()     // 基础表名
         │    │    └─ 识别: "users" → Table("users", "a")
         │    │
         │    ├─ (可选) readIf("JOIN")
         │    │    └─ readJoinSpecification()
         │    │         ├─ readTablePrimary()  // JOIN 的表
         │    │         ├─ read("ON")
         │    │         └─ readExpression()  // JOIN 条件
         │    │              └─ ...
         │    │
         │    └─ (可选) readIf("LEFT"|"RIGHT"|"INNER"|"OUTER")
         │         └─ ...
         │
         ├─ (可选) readIf("WHERE") → readExpression()
         │    └─ readAnd()
         │         └─ readCondition()
         │              └─ readConcat()
         │                   └─ readSum()
         │                        └─ readFactor()
         │                             └─ readTerm()
         │                                  └─ 识别: o.amount > 100
         │                                      → Compare(>,
         │                                         Column(o.amount),
         │                                         100)
         │
         ├─ (可选) readIf(GROUP, "BY") → readExpression()（列表循环）
         │
         ├─ (可选) readIf("HAVING") → readExpression()
         │
         ├─ (可选) readIf(ORDER, "BY") → readExpression()（列表循环）
         │
         └─ (可选) readIf("LIMIT") → readFetchOrLimit()
              │
              └─ (可选) readIf(OFFSET) → readExpression()

  递归深度:
    最坏情况: readExpression → readAnd → readCondition → readConcat
              → readSum → readFactor → readTerm
    最大深度: 7 层 (不包含嵌套子查询)
    嵌套子查询: 递归深度可达到任意深度（但 SQL 通常不超过 10 层）

  左递归处理:
    SQL 语法中的左递归（如 expression ::= expression '+' term）
    通过循环而非递归处理:
      readSum():
          left = readFactor()
          while readIf("+"):
              right = readFactor()
              left = new BinaryOperation(OpType.PLUS, left, right)
          return left
    这样避免了无限递归。
```

**parseXxx 方法路由表:**

```text
<!-- 围栏 ch6-3:SQL-0331601b -->
SQL 语句类型         | 入口方法                               | 识别 Token
─────────────────────┼────────────────────────────────────────┼────────────────
SELECT 查询          | parseQuery()                           | SELECT
INSERT 插入          | parseInsert()                          | INSERT
UPDATE 更新          | parseUpdate()                          | UPDATE
DELETE 删除          | parseDelete()                          | DELETE
CREATE 创建          | parseCreate()                          | CREATE
DROP 删除对象        | parseDrop()                            | DROP
ALTER 修改           | parseAlter()                           | ALTER
TRUNCATE 清空        | parseTruncate                          | TRUNCATE
MERGE 合并           | parseMerge()                           | MERGE
CALL 调用            | parseCall()                            | CALL
EXPLAIN 解释         | parseExplain()                         | EXPLAIN
SCRIPT 脚本          | parseScript()                          | SCRIPT
SET 设置             | parseSet()                             | SET
SHOW 显示            | parseShow()                            | SHOW
其他                | parseOther()                            | (默认)

  格式: switch(command):
          case SELECT: return parseQuery()
          case INSERT: return parseInsert()
          ...
          default: return parseOther()
```

如图 6-94 所示，三种 DML 的递归下降结构并排放。INSERT 多一层列值对，UPDATE 多一层赋值列表。

三种 DML 语句的递归下降解析结构对比:

  INSERT INTO users(id, name) VALUES(1, 'Alice');

    parseInsert()

**图 6-94: INSERT/UPDATE/DELETE 的递归下降解析对比**


```text
<!-- 围栏 ch6-3:6-94 -->
<!-- 示意：三种 DML 的递归下降步骤与示例语句的 AST（示例表 users、值 Alice） -->
      ├─ read("INSERT")
      ├─ read("INTO")
      ├─ readTableOrView()         → Table("users")
      ├─ read("(")
      ├─ parseColumnList()         → [Column("id"), Column("name")]
      ├─ read(")")
      ├─ read("VALUES")
      ├─ read("(")
      ├─ readExpression()          → 1
      ├─ read(",")
      ├─ readExpression()          → 'Alice'
      ├─ read(")")
      └─ return Insert object
```

    AST 结构:
      Insert

```text
<!-- 围栏 ch6-3:Table-398587e6 -->
        ├─ table: Table("users")
        ├─ columns: [Column("id"), Column("name")]
        └─ values: [[ValueExpression(1), ValueExpression('Alice')]]
```

  UPDATE users SET name = 'Bob' WHERE id = 1;

    parseUpdate()

```text
<!-- 围栏 ch6-3:UPDATE-df9ccd78 -->
      ├─ read("UPDATE")
      ├─ readTableOrView()         → Table("users")
      ├─ read("SET")
      ├─ parseColumn()             → Column("name")
      ├─ read("=")
      ├─ readExpression()          → 'Bob'
      ├─ readIf("WHERE")
      │   └─ readExpression()      → Compare(=, Column("id"), 1)
      └─ return Update object
```

    AST 结构:
      Update

```text
<!-- 围栏 ch6-3:Table-29d93926 -->
        ├─ table: Table("users")
        ├─ setClauses: [Set(Column("name"), ValueExpression('Bob'))]
        └─ where: Compare(=, Column("id"), ValueExpression(1))
```

  DELETE FROM users WHERE id = 1;

    parseDelete()

```text
<!-- 围栏 ch6-3:DELETE-dc5f394a -->
      ├─ read("DELETE")
      ├─ read("FROM")
      ├─ readTableOrView()         → Table("users")
      ├─ readIf("WHERE")
      │   └─ readExpression()      → Compare(=, Column("id"), 1)
      └─ return Delete object
```

    AST 结构:
      Delete

```text
<!-- 围栏 ch6-3:Table-6be8ec0c -->
        ├─ table: Table("users")
        └─ where: Compare(=, Column("id"), ValueExpression(1))
```

  三种 DML 的解析结构对比:

    阶段             INSERT        UPDATE        DELETE

```text
<!-- 围栏 ch6-3:8f52a8ca-1 -->
    ────────────────────────────────────────────────────────────
```
关键字           INSERT        UPDATE        DELETE。（如图 6-95 所示）
    目标表           INTO table    table         FROM table
    列列表           (col1,col2)   SET col=expr  (无)
    值               VALUES(...)   (SET 中)      (无)
    条件             (无)          WHERE 可选    WHERE 可选
    返回类型         Insert        Update        Delete
    解析方法行数     ~60           ~40           ~25

这条链在代码里是一串同名的方法。`Parser.parsePrepared()` 读完首个关键字就分派。各个 `parseXxx` 各管一个子句。`Parser.readExpression()` 先把或运算交给 `Parser.readAnd()`。这一层在 `Parser.java:3123`。再落到 `Parser.readCondition()`。往下是 `Parser.readConcat()`、`Parser.readSum()`。以及 `Parser.readFactor()`（`Parser.java:3460`）。最后一层落到 `Parser.readTerm()`（`Parser.java:4981`）。每层只认自己那一档的运算符，越界就退回上一层。

### 6.10.4 表达式解析层次结构

**图 6-95: 表达式解析层次结构**

![图 6-95: 表达式解析层次结构](assets/diagrams/fig-6-95.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-95 -->
<!-- 示意：表达式解析各层的优先级与每层产出的节点类型（层次为归纳） -->
SQL 表达式的解析层次和优先级：

  最高优先级 (最内层)
      │
      ▼
  ┌────────────────────────────────────────────────────────────────┐
  │  readTerm()                  值、函数、列、子查询              │
  │    ├─ NUMBER/STRING → ValueExpression                          │
  │    ├─ IDENTIFIER → ExpressionColumn / 函数族                   │
  │    ├─ "(" expression ")" → 括号内的子表达式                    │
  │    ├─ "SELECT ..." → 标量子查询 (Subquery)                     │
  │    ├─ EXISTS (SELECT ...) → ExistsPredicate                    │
  │    └─ CAST(...) → CastSpecification                            │
  └───────────────────────┬────────────────────────────────────────┘
                          │
  ┌───────────────────────▼────────────────────────────────────────┐
  │  readFactor()                   乘除、取模                     │
  │    ├─ factor "*" factor → BinaryOperation(MULTIPLY)            │
  │    ├─ factor "/" factor → BinaryOperation(DIVIDE)              │
  │    └─ factor "%" factor → MathFunction(MOD)                    │
  └───────────────────────┬────────────────────────────────────────┘
                          │
  ┌───────────────────────▼────────────────────────────────────────┐
  │  readSum()                     加减                            │
  │    ├─ term "+" term → BinaryOperation(PLUS)                    │
  │    ├─ term "-" term → BinaryOperation(MINUS)                   │
  │    ├─ term "&" term → 本树无位运算符                           │
  │    └─ term "|" term → 位运算走 BitFunction                     │
  └───────────────────────┬────────────────────────────────────────┘
                          │
  ┌───────────────────────▼────────────────────────────────────────┐
  │  readConcat()                  字符串连接                      │
  │    └─ sum "||" sum → ConcatenationOperation                    │
  └───────────────────────┬────────────────────────────────────────┘
                          │
  ┌───────────────────────▼────────────────────────────────────────┐
  │  readCondition()               比较运算                        │
  │    ├─ concat "=" concat → Comparison(=)                        │
  │    ├─ concat "<>" concat → Comparison(<>)                      │
  │    ├─ concat "<" concat → Comparison(<)                        │
  │    ├─ concat ">" concat → Comparison(>)                        │
  │    ├─ concat BETWEEN a AND b → BetweenPredicate                │
  │    ├─ concat IN (list) → ConditionIn                           │
  │    ├─ concat LIKE pattern → CompareLike                        │
  │    └─ concat IS NULL → NullPredicate                           │
  └───────────────────────┬────────────────────────────────────────┘
                          │
  ┌───────────────────────▼────────────────────────────────────────┐
  │  readAnd()                      逻辑与                         │
  │    └─ condition AND condition → ConditionAndOr(AND)            │
  └───────────────────────┬────────────────────────────────────────┘
                          │
  最低优先级 (最外层)
      │
      ▼
  ┌────────────────────────────────────────────────────────────────┐
  │  readExpression()              逻辑或                          │
  │    └─ and OR and → ConditionAndOr(OR)                          │
  └────────────────────────────────────────────────────────────────┘

  优先级示例:
    SQL: a + b * c > 10 AND d = 'x' OR e IS NULL

    解析后的 AST:
      ConditionAndOr(OR)
        ├─ ConditionAndOr(AND)
        │   ├─ Comparison(GREATER)
        │   │   ├─ BinaryOperation(PLUS, a, BinaryOperation(MULTIPLY, b, c))
        │   │   └─ 10
        │   └─ Comparison(EQUAL)
        │       ├─ ExpressionColumn(d)
        │       └─ 'x'
        └─ NullPredicate(ExpressionColumn(e))

    注意: AND 优先级高于 OR
          a OR b AND c 解析为 a OR (b AND c)
```

**运算符优先级和结合性总结:**

```text
<!-- 围栏 ch6-3:parseFactor-f659f3e4 -->
层级 | 方法              | 运算符                  | 结合性   | 优先级
─────┼───────────────────┼─────────────────────────┼─────────┼────────
1    | parseFactor       | 括号,列,字面量,函数    | —        | 最高
2    | parseTerm         | *, /, %                 | 左结合   | 高
3    | parseSum          | +, -, &, |              | 左结合   | 中高
4    | parseConcat       | ||                      | 左结合   | 中
5    | parseCondition    | =, <>, <, >, <=, >=     | 左结合   | 中低
     |                   | BETWEEN, IN, LIKE, IS   |          |
6    | parseAnd          | AND                     | 左结合   | 低
7    | parseExpression   | OR                      | 左结合   | 最低

  - AND 优先级高于 OR: a OR b AND c → a OR (b AND c)
  - NOT 优先级高于 AND/OR: NOT a OR b → (NOT a) OR b
  - 相同优先级的运算符左结合: a + b - c → (a + b) - c
  - BETWEEN 包含边界: a BETWEEN x AND y → a >= x AND a <= y
  - IN 等价于多个 OR: a IN (1,2,3) → a=1 OR a=2 OR a=3
```

层次里每一层都返回一个表达式对象，组合由下层完成后交上来。`Parser.readConcat()` 把两侧拼成拼接运算（`Parser.java:3412`）。`Parser.readFactor()` 用 `Parser.readTerm()` 反复接乘除模。循环在 `Parser.java:3460`。

### 6.10.5 解析器错误处理流程

如图 6-96 所示，两遍解析的错误处理：第一遍完整解析，失败后按期望 Token 列表重试一次。


**图 6-96: 解析器错误处理流程**

```java
// 两遍解析 + 期望 Token 列表的错误处理
// 第一遍：完整解析
try { parsePrepared(); return statement; }
catch (ParseException e) {
    // 记录错误位置，准备带恢复的第二遍解析
    tokenizer.reset(e.getErrorPos());
}
// 第二遍：带错误恢复的详细错误报告
try { parsePrepared(); }
catch (ParseException e2) {
    expectedTokens = getExpectedTokens(e2.getErrorPos());
    throw new SQLException(
        "Syntax error in SQL statement \"" + sql + "\"",
        errorPosition, expectedTokens);
}

getExpectedTokens(errorPos):
    // 在错误位置收集所有合法 Token
    switch (currentContext):
        AFTER_SELECT:  IDENTIFIER|ASTERISK|OPEN_PAREN
        AFTER_FROM:    IDENTIFIER|OPEN_PAREN
        INSIDE_WHERE:  IDENTIFIER|STRING|NUMBER|OPEN_PAREN|EXISTS|NOT

// 示例：SELECT * FORM users → "Expected: FROM, identifier, Got: FORM"
// 容错：read(tokenType) 抛出异常 vs readIf(tokenType) 返回 false
read(tokenType):    if currentToken != tokenType → throw ParseException
readIf(tokenType):  if currentToken == tokenType → consume & return true
                    else → return false  // 用于可选的语法部分
```

**错误恢复策略总结:**

H2 的两遍解析机制通过错误恢复策略为高质量的错误报告提供了基础（如图 6-98 所示）。

```text
<!-- 围栏 ch6-3:Token-f39e7b6a -->
恢复策略              | 实现方式                                     | 适用场景
──────────────────────┼──────────────────────────────────────────────┼─────────────────────────
read() 抛出异常       | 检查当前 Token, 不匹配则抛出 ParseException  | 必须的语法部分(SELECT等)
readIf() 跳过         | 匹配则消费, 不匹配则直接返回 false           | 可选部分(WHERE,GROUP BY)
readIfWithHint()      | readIf + 预期提示                             | 有多个选项的可选部分
两遍解析              | 第一遍失败后重置并再次解析收集更详细的错误    | 向用户报告友好错误信息
期望 Token 列表       | 在错误位置枚举所有合法的 Token 类型           | 错误消息中的 "Expected: "
错误位置定位          | tokenizer.getTokenStart() 记录精确位置        | 错误消息中的指向箭头

  1. 解析错误 = 语法错误(不是系统错误)
  2. 用户需要知道: 哪里错了 + 期望什么 + 实际是什么
  3. 两遍解析: 第一次完全解析, 第二次收集期望 Token 列表
  4. 错误消息尽量友好: 给出上下文 + 期望列表 + 错误位置
  5. 不进行自动语法恢复(没有"修复"错误的尝试)
```
如图 6-97 所示，语法错误类型与对应期望 Token 的生成决策。
解析错误分两类，各自的「期望 Token 列表」来源不同。
**图 6-97: 解析错误类型与期望 Token 生成决策**

![图 6-97: 解析错误类型与期望 Token 生成决策](assets/diagrams/fig-6-97.svg)

**图 6-98: 两遍解析错误报告的完整调用流程**



```text
<!-- 围栏 ch6-3:6-98 -->
<!-- 示意：解析错误分为语法错误与词法错误后各自的报告路径（分支为归纳） -->
                解析错误
                   │
       ┌───────────┴────────────┐
       │                        │
  语法错误                 词法错误
       │                        │
  ┌────┴────────┐               │
  │             │               │
关键字错误   表达式错误     非法字符错误
(FROM 写成   (缺少括号)     (出现 @#$ 等)
 FORM)
```

关键字缺失时的期望 Token 由「上一步读完哪个上下文」决定：

| 上下文 | 期望 Token 列表 |
| --- | --- |
| `AFTER_SELECT` | `FROM` |
| `AFTER_FROM` | `WHERE`、`JOIN`、`ON`、`GROUP` |
| `AFTER_TABLE` | `AS`、`WHERE`、`JOIN`、`(`、`;` |
| `AFTER_WHERE` | `AND`、`OR`、`ORDER`、`GROUP` |
| `AFTER_GROUP_BY` | `HAVING`、`ORDER`、`LIMIT` |
| `AFTER_ORDER_BY` | `ASC`、`DESC`、`LIMIT`、`;` |
| `AFTER_INSERT_INTO` | `VALUES`、`SELECT`、`DEFAULT` |
| `AFTER_UPDATE_SET` | 列名、`(` |
| `AFTER_DELETE_FROM` | `WHERE`、`;` |

表达式错误则按表达式位置给出期望 Token：

| 上下文 | 期望 Token 列表 |
| --- | --- |
| `AFTER_BINARY_OP` | identifier、number、string、`(` |
| `AFTER_UNARY_OP` | identifier、number、`(` |
| `INSIDE_PAREN` | expression、`)` |
| `AFTER_COLUMN` | `,`、`)`、`=`、`>`、`<`、`IS`、`IN` |
| `AFTER_FUNCTION` | `(`、`.` |
| `INSIDE_AGGR` | expression、`)` |

常见输入与它们得到的期望列表：

| SQL 输入 | 实际错误 | 期望 Token |
| --- | --- | --- |
| `SELECT * FORM users` | `FORM` | `FROM` |
| `SELECT id FROM` | （文件结束） | identifier |
| `SELECT WHERE age > 1` | `WHERE` | identifier |
| `INSERT INTO t VALUES(` | （缺 `)`） | expression |
| `UPDATE t SET a =` | （文件结束） | expression |
| `DELETE FROM t WHERE` | （文件结束） | expression |
| `CREATE TABLE t (id` | （文件结束） | `int`、`varchar`、`)` |
| `SELECT a.id FROM t ORDER BY` | （文件结束） | identifier |

错误发生在 Tokenizer 级别（非法字符等）时不触发两遍解析：Tokenizer 直接抛 `ParseException`。消息形如 `Unexpected character: '@' (position 10)`。四类错误的报告位置因此不同：

| 错误类型 | 报告方式 |
| --- | --- |
| 语法错误 | 两遍解析 + 期望 Token 列表 |
| 词法错误 | Tokenizer 直接报告 |
| 语义错误 | 解析后检查（如表不存在） |
| 权限错误 | 在执行阶段报告 |
H2 解析器从 SQL 输入到错误报告的完整流程:

                    用户输入: "SELECT * FORM users"

```text
<!-- 围栏 ch6-3:Session-872c8eb9 -->
                            │
                            ▼
  ┌──────────────────────────────────────────────┐
  │           第一遍解析 (完整解析)              │
  │                                              │
  │  Session.prepare(sql)                        │
  │    └─ Parser.parsePrepared()                 │
  │         ├─ Tokenizer 初始化                  │
  │         ├─ Token 序列: [SELECT, *,FORM,users]│
  │         ├─ parseQuery()                      │
  │         │   ├─ read("SELECT") → OK           │
  │         │   ├─ parseSelectExpressions()      │
  │         │   │   └─ read("*") → OK            │
  │         │   ├─ read("FROM") → FAIL!          │
  │         │   │   ↑ 当前 Token = FORM          │
  │         │   │   ↑ 期望 Token = FROM          │
  │         │   │   ↑ 抛出 ParseException        │
  │         │   └─ catch ParseException          │
  │         └─ 记录错误位置和类型                │
  │                                              │
  │  错误信息: position=10, expected=FROM,       │
  │            actual=FORM, context=parseQuery   │
  └────────────────────┬─────────────────────────┘
                       │
                       ▼
  ┌──────────────────────────────────────────────┐
  │           第二遍解析 (错误报告)              │
  │                                              │
  │  tokenizer.reset(errorPos=10)                │
  │  Parser.parsePrepared() (第二次)             │
  │    ├─ tokenizer 从位置 10 开始               │
  │    ├─ 在 parseQuery() 的 read("FROM") 处     │
  │    │   再次捕获 ParseException               │
  │    ├─ getExpectedTokens(10):                 │
  │    │   ┌─ 上下文: AFTER_SELECT_EXPR          │
  │    │   ├─ 期望: [FROM, INTO, WHERE]          │
  │    │   └─ 返回期望 Token 列表                │
  │    └─ 构建 SQLException                      │
  └────────────────────┬─────────────────────────┘
                       │
                       ▼
  ┌──────────────────────────────────────────────┐
  │           用户看到的错误消息                 │
  │                                              │
  │  org.h2.jdbc.JdbcSQLSyntaxErrorException:    │
  │  Syntax error in SQL statement               │
  │  "SELECT * FORM users"                       │
  │  Expected "FROM";                            │
  │  SQL statement:                              │
  │  "SELECT * FORM users"                       │
  │       ↑                                      │
  │       Position 10 (第 10 个字符附近)         │
  └──────────────────────────────────────────────┘
```

  关键设计决策:
    两遍解析而不是一遍解析 + 错误恢复:
      第一遍: 正常解析， 在第一个错误处停止
      第二遍: 记录期望 Token 列表， 提供更丰富的错误上下文
      优点: 实现简单， 错误信息准确
      缺点: 对长 SQL 可能需要多一倍的解析时间 (但 SQL 通常很短)

  readIf() 的作用:
    readIf(optionalToken) 不会抛出异常
    在可选语法部分 (WHERE, GROUP BY 等) 中使用
    使解析器能优雅地跳过缺失的可选部分

### 6.10.6 实现位置

**解析器类的依赖与调用结构：**

```text
<!-- 围栏 ch6-3:Tokenizer-04d9796d -->
Tokenizer.java:1-             Parser.java:~
│                              │
│ nextToken() → Token         │
│                              ├── parsePrepared():590-
│ 字符级别:                    │     ├── parseQuery()
│   scanIdentifierOrKeyword()  │     ├── parseInsert()
│   scanNumber()               │     ├── parseUpdate()
│   scanString()               │     ├── parseCreate()
│   scanQuotedIdentifier()     │     └── parseExpression()
│                              │
│ Token 编码:                  │ 递归下降方法:
│   EQUAL = 0x3C0             │   parseExpression()
│   BIGGER = 0x3E0            │     → parseAnd()
│   LESS = 0x360              │       → parseCondition()
│                              │         → parseConcat()
│ ParserBase (基类)            │           → parseSum()
│   read(tokenType)            │             → parseTerm()
│   readIf(tokenType)          │               → parseFactor()
│   currentToken               │
│                              │
│ Token (常量定义)             │
│   Token.java                 │
│   keywordMap (200+ 关键字)   │
```

如图 6-99 所示，Parser 类的内部结构分组。方法按语句类型聚成几簇。

Parser 类的整体结构、内部类及方法的分组:
**图 6-99: Parser 类的整体结构与内部协作**

![图 6-99: Parser 类的整体结构与内部协作](assets/diagrams/fig-6-99.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-99 -->
<!-- 示意：Parser 类的整体结构与分组（跨整个类的成员与返回值层次，给不出只含所画声明的区间） -->
  ┌─────────────────────────────────────────────────────────────┐
  │                    Parser (解析器)                          │
  │  文件: command/Parser.java (~1 万行)                        │
  │                                                             │
  │  ┌──────────────────────────────────────────────────────┐   │
  │  │ 核心调度方法:                                        │   │
  │  │  parsePrepared()     — 顶级入口, 按第一个 Token 分派 │   │
  │  │    switch(currentTokenType):                         │   │
  │  │      SELECT → parseQuery()                           │   │
  │  │      INSERT → parseInsert()                          │   │
  │  │      UPDATE → parseUpdate()                          │   │
  │  │      DELETE → parseDelete()                          │   │
  │  │      CREATE → parseCreate()                          │   │
  │  │      DROP   → parseDrop()                            │   │
  │  │      ALTER  → parseAlter()                           │   │
  │  │      ... 50+ 语句类型                                │   │
  │  └──────────────────────────────────────────────────────┘   │
  │                                                             │
  │  ┌──────────────────────────────────────────────────────┐   │
  │  │ 子解析方法组:                                        │   │
  │  │  DDL 组: parseCreateTable, parseCreateView, ...      │   │
  │  │  DML 组: parseInsert, parseUpdate, parseDelete       │   │
  │  │  查询组: parseQuery, parseSelectExpressions, ...     │   │
  │  │  表达式组: parseExpression → ... → readFactor        │   │
  │  │  辅助组: readTableReference, parseColumn, ...     │  │
  │  └──────────────────────────────────────────────────────┘   │
  │                                                             │
  │  ┌──────────────────────────────────────────────────────┐   │
  │  │ 继承自 ParserBase:                                   │   │
  │  │  read(tokenType)     — 消费 Token, 不匹配则异常      │   │
  │  │  readIf(tokenType)   — 条件消费 Token                │   │
  │  │  currentToken        — 当前 Token                    │   │
  │  │  tokenizer           — Tokenizer 实例                │   │
  │  │  database            — Database 引用                 │   │
  │  │  session             — Session 引用                  │   │
  │  └──────────────────────────────────────────────────────┘   │
  │                                                             │
  │  ┌──────────────────────────────────────────────────────┐   │
  │  │  Prepared (返回值层次):                              │   │
  │  │  Query          — SELECT 查询                        │   │
  │  │  Insert         — INSERT 语句                        │   │
  │  │  Update         — UPDATE 语句                        │   │
  │  │  Delete         — DELETE 语句                        │   │
  │  │  CreateTable    — CREATE TABLE                       │   │
  │  │  CreateIndex    — CREATE INDEX                       │   │
  │  │  ... 50+ 语句类型                                    │   │
  │  └──────────────────────────────────────────────────────┘   │
  └─────────────────────────────────────────────────────────────┘
```

一次 `prepareStatement()` 的调用链是：

1. `Connection.prepareStatement("SELECT * FROM users")` 进入 `Session.prepare(sql)`。
2. `Session.prepare()` 调 `Parser.parsePrepared()`。
3. `parsePrepared()` 依次走 `parseQuery()`、`parseSelectExpressions()`、`parseTableReference()`。走完这三步，它返回一个 Query 对象。
4. 该对象包装成 `PreparedStatement` 交回调用方。

解析器与 Tokenizer 都是短生命周期的：每次 `prepareStatement()` 新建一个 Parser 实例。Parser 在构造函数里新建 Tokenizer，解析结束两者即可被回收。嵌入式数据库的 `prepare` 调用频次高、单次工作量小，这样的设计省掉了复用池和并发保护。

| 文件 | 类 | 行号 | 职责 |
|------|-----|------|------|
| `command/Tokenizer.java` | `Tokenizer` | 1- | 词法分析 |
| `command/Parser.java` | `Parser` | - | 语法分析（~1 万行） |
| `command/Parser.java` | `parsePrepared()` | 590- | 顶级调度方法 |
| `command/Parser.java` | `parseQuery()` | - | 查询解析 |
| `command/Parser.java` | `parseExpression()` | - | 表达式解析 |
| `command/ParserBase.java` | `ParserBase` | - | 解析器基类 |
| `command/Token.java` | `Token` | - | Token 常量定义 |

### 6.10.7 应用场景

- **所有 SQL 语句的执行入口**
- **预处理语句（PreparedStatement）** 参数绑定

```text
<!-- 围栏 ch6-3:parseCreate-05499456 -->
- **视图定义解析**：`parseCreate()` → `parseCreateView()`
```
- **DDL 解析**：CREATE TABLE, ALTER TABLE, CREATE INDEX 等
- **存储过程解析**：CREATE ALIAS, CREATE TRIGGER 等

**解析器的典型调用路径：**

```text
<!-- 围栏 ch6-3:JDBC-ffb43da2 -->
JDBC 调用解析器的完整路径:

    │
    ├── SessionLocal.prepare(sql)
    │     └── Parser.parsePrepared()
    │           ├── Tokenizer 初始化
    │           ├── firstToken = tokenizer.next()
    │           ├── switch (firstToken.type):
    │           │     SELECT → parseQuery()
    │           │     INSERT → parseInsert()
    │           │     CREATE → parseCreate()
    │           │     ...
    │           └── return Statement 对象
    │
    ├── PreparedStatement.setString(1, value)
    │     └── 参数绑定到 Parameter 对象
    │
    └── PreparedStatement.execute()
          └── 执行生成的 Statement
```

如图 6-100 所示，沿 JDBC 到执行的整条路径，解析器落在哪一步、把结果交给谁。

SQL 语句从 JDBC 到执行的完整解析路径及各个组件的职责:

  JDBC 客户端

**图 6-100: 解析器在 H2 执行引擎中的完整调用路径**

![图 6-100: 解析器在 H2 执行引擎中的完整调用路径](assets/diagrams/fig-6-100.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-100 -->
<!-- 示意：SELECT 从 JDBC 到 Parser 到执行（跨 JdbcConnection、SessionLocal、Parser） -->
      │
      │  "SELECT * FROM users WHERE id = 1"
      ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  org.h2.jdbc.JdbcConnection                                 │
  │  prepareStatement(sql)                                      │
  │    └─ → java.sql.Connection.prepareStatement()              │
  └────────────────────────┬────────────────────────────────────┘
                           │
                           ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  org.h2.engine.Session                                      │
  │  prepare(sql)                                               │
  │    └─ → 解析 SQL 并返回 PreparedStatement                   │
  │                                                             │
  │  步骤:                                                      │
  │    1. 锁定 Session (synchronized)                           │
  │    2. 创建 Parser 实例                                      │
  │    3. parser.parsePrepared()                                │
  │    4. 返回 Prepared → 封装为 PreparedStatement              │
  └────────────────────────┬────────────────────────────────────┘
                           │
                           ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  org.h2.command.Parser                                      │
  │  parsePrepared()                                            │
  │    │                                                        │
  │    ├── Tokenizer.tokenize() → 获取第一个 Token              │
  │    │                                                        │
  │    ├── switch (currentTokenType):                           │
  │    │     SELECT → parseQuery()                              │
  │    │       ├── parseSelectExpressions()                     │
  │    │       ├── readTableReference()                         │
  │    │       └── readIf("WHERE") → parseExpression()          │
  │    │                                                        │
  │    └── return Query (Prepared 子类)                         │
  │                                                             │
  │  Prepared 包含:                                             │
  │    - 预编译的表达式树 (已解析列引用、表引用)                │
  │    - 参数占位符列表 (Parameter 对象)                        │
  │    - 类型检查信息                                           │
  └────────────────────────┬────────────────────────────────────┘
                           │
                           ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  PreparedStatement.execute()                                │
  │    │                                                        │
  │    ├── 绑定参数 (setInt, setString, ...)                    │
  │    ├── 执行 Prepared.update() / query()                     │
  │    │     ├── 查询优化器 (Join 顺序, 索引选择)               │
  │    │     ├── Transaction 提交 (MVCC)                        │
  │    │     └── 返回 ResultSet (查询) / updateCount (更新)     │
  │    │                                                        │
  │    └── 返回结果给 JDBC 客户端                               │
  └─────────────────────────────────────────────────────────────┘
```

  解析器在不同调用场景中的角色:

    场景                   是否需要解析?    解析频次    缓存

```text
<!-- 围栏 ch6-3:8f52a8ca-2 -->
    ────────────────────────────────────────────────────────────
```
    普通 SQL 执行          每次执行         高         无
    PreparedStatement      首次执行         中         预编译
    PreparedStatement 缓存  否 (复用)       低         LRU 缓存
    存储过程创建           创建时           一次       持久化
    视图定义               创建时           一次       持久化
    SQL 脚本执行           每条语句         高         无

    不使用缓存的理由:
      H2 是嵌入式数据库， SQL 解析通常 < 10 μs
      缓存管理本身的复杂度 > 节省的时间
      只有在极高性能要求的场景才需要缓存

### 6.10.8 优缺点

H2 手工编写的递归下降解析器与 ANTLR 生成解析器在设计哲学上各有利弊（如图 6-102 所示）。

**优势：**
- 支持 CTE、窗口函数、递归查询这类复杂的 SQL 语法
- 与 H2 的元数据解析深度集成
- 解析速度快（无生成器开销）

**局限：**
- Parser.java 近万行，维护成本高
- 不适用左递归文法，需要手动改写
- 不支持语法驱动的自动解析，如 ANTLR

```text
<!-- 围栏 ch6-3:Java-d4e4dba4 -->
┌─────────────────────────────────────────────────────────────────┐
│  维度       │  优势                  │  局限                    │
├─────────────┼────────────────────────┼───────────────────────── ┤
│  错误信息   │  精确、可定制           │  需要手动编码           │
│  性能       │  极优（无生成器开销）   │  近万行代码维护成本高   │
│  语法支持   │  50+ 语句类型           │  左递归需手动处理       │
│  集成度     │  与元数据深度集成        │  高度耦合              │
│  可移植性   │  纯 Java 实现           │  不适用 ANTLR 生态      │
│  可扩展性   │  完全控制解析逻辑        │  新语法需改代码        │
└─────────────────────────────────────────────────────────────────┘
```
如图 6-101 所示，两种解析器方案的取舍压成一张决策矩阵。
**图 6-101: 手工解析器 vs ANTLR 生成解析器决策矩阵**
![图 6-101: 手工解析器 vs ANTLR 生成解析器决策矩阵](assets/diagrams/fig-6-101.svg)

**图 6-102: 手工解析器 vs ANTLR 生成解析器对比**


![图 6-102: 手工解析器 vs ANTLR 生成解析器对比](assets/diagrams/fig-6-102.svg)
<!-- ascii-fallback -->

```text
<!-- 围栏 ch6-3:6-102 -->
<!-- 示意：手工递归下降与 ANTLR 生成解析器的取舍矩阵（经验数值与对比项，不渲染源码声明） -->
手工解析器和 ANTLR 生成解析器的优劣决策矩阵:

  ┌────────────────────────┬────────────────────┬──────────────────────┐
  │      评估维度          │  手工递归下降       │  ANTLR 生成解析器   │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  解析性能              │  ★ 极优 (5 us)  │  ○ 中等 (20 us)         │
  │  (70字符SQL)           │  无生成器开销       │  生成代码有额外开销 │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  内存分配              │  ★ 极少            │  ○ 较多              │
  │                       │  预分配字符数组     │  生成器内置分配模式  │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  错误信息质量          │  ★ 精确可控        │  △ 需额外适配        │
  │                       │  自定义错误消息     │  默认信息较通用      │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  代码规模              │  △ ~10000 行       │  ★ ~300 行文法       │
  │                       │  全部手工编码       │  自动生成 Java 代码  │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  语法扩展难度          │  △ 修改 Java 代码  │  ★ 修改文法文件      │
  │                       │  需要深入理解解析逻辑│  声明式修改         │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  左递归处理            │  ★ 循环替代        │  △ 需要 ANTLR4 语法  │
  │                       │  实现直观           │  需要特殊处理        │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  集成灵活性            │  ★ 完全控制        │  △ 需要适配层        │
  │                       │  与引擎深度绑定     │  生成的代码需包装    │
  ├────────────────────────┼────────────────────┼──────────────────────┤
  │  调试方便性            │  ★ IDE逐行调试     │  △ 需理解生成代码    │
  │                       │  直观跟踪解析过程   │  代码可读性差        │
  └────────────────────────┴────────────────────┴──────────────────────┘

  H2 选择手工解析器的根本原因分析:

  H2 的定位: 嵌入式数据库
    性能第一: 解析延迟直接影响查询响应
    低依赖: 不需要 ANTLR 运行时库
    轻量级: jar 包大小增加 ~3MB (ANTLR 运行时)

  适用场景推荐:
    嵌入式数据库  -> 手工解析器 (H2 的选择)
    OLTP 系统     -> 手工解析器 (性能敏感)
    新 SQL 方言   -> ANTLR (快速原型)
    复杂语法      -> ANTLR (声明式更易维护)
```
手工编写的递归下降解析器与 ANTLR 生成解析器的详细对比:

  维度              H2 手工解析器                 ANTLR 生成解析器

```text
<!-- 围栏 ch6-3:033e5451 -->
  ───────────────────────────────────────────────────────────────────
```
  代码行数          ~10,000 (Parser.java)         ~300 行文法文件

```text
<!-- 围栏 ch6-3:76b8be86 -->
  生成方式          手动编码                     文法 → 代码生成
```
  学习成本          高 (需了解全部语法逻辑)        低 (声明式语法)
  错误信息          精确可控， 自定义              默认通用， 需额外适配
  解析性能          极优 (~5 μs/语句)            中 (~20 μs/语句)
  内存分配          极少 (预分配数组)             较多 (生成器内置)
  左递归处理        循环替代                     需要特殊 ANTLR4 语法
  集成深度          完全控制                     需要适配层
  语法扩展          修改代码                     修改文法文件
  调试难度          直观 (调试器逐行跟踪)         需要理解生成的代码

  适用场景分析:

    场景                   手工解析器       ANTLR         推荐

```text
<!-- 围栏 ch6-3:8f52a8ca-3 -->
    ────────────────────────────────────────────────────────────
```
    嵌入式数据库            ✓ 最优          可接受        手工
    OLTP 高并发             极优           中等          手工
    SQL 语法频繁变更        高维护成本      低变更成本    ANTLR
    原型开发                高成本          低成本        ANTLR
    需要精确错误消息        ✓ 可控          需额外工作    手工
    复杂表达式解析          ✓ 直观          需仔细设计    手工

  H2 选择手工实现的分析:

    优势:
      解析速度 ~5 μs (ANTLR 约 20 μs, 4 倍差距)
      内存分配极少， GC 压力小
      SQL 语法自 2005 年相对稳定， 变更频率低
      嵌入式设备可能需要极简依赖

    代价:
      Parser.java 近万行， 维护需要专业知识
      新增语法需要手动实现所有解析逻辑
      SQL 标准演进需要持续更新 (窗口函数， CTE 等)

    总结: H2 的设计目标 (嵌入式， 高性能， 低依赖)
          使手工解析器成为合理选择
          如果目标是可扩展性优先， ANTLR 是更好选择

### 6.10.9 设计权衡

**手工编写 vs. 解析器生成器（ANTLR/JavaCC）：**

| 特性 | 手工 Recursive Descent | ANTLR 生成 |
|------|----------------------|------------|
| 错误信息 | 精确可控 | 需要额外工作 |
| 性能 | 极优 | 中等 |
| 维护成本 | 高（每次 SQL 语法变更都改代码） | 低（改文法文件） |
| 集成度 | 完全控制 | 需要适配层 |
| 代码量 | ~1 万行 | ~300 行文法 + 监听器 |

**H2 为什么选择手工实现：**

1. H2 支持超过 50 种 SQL 语句，手工解析器每行代码都是可控逻辑
2. 解析器与 H2 的 type system、schema lookup、session 状态紧密耦合
3. 嵌入式数据库需要精确控制解析性能
4. ANTLR 生成的解析器对左递归文法需要特殊处理，SQL 语法中左递归常见，例如表达式

**两阶段设计（Tokenizer + Parser）：**

分离词法分析和语法分析，使 Parser 的处理更清晰。Tokenizer 在字符级别工作（大 switch）。Parser 在 Token 级别工作，专注于"消费 token 并构建 AST"。（如图 6-103 所示）


两阶段设计的职责和数据流转:
**图 6-103: Tokenizer/Parser 两阶段架构**



```text
<!-- 围栏 ch6-3:6-103 -->
<!-- 示意：Tokenizer 与 Parser 两阶段的分工（跨两个类的入口方法与输入输出，不渲染某一段声明） -->
  ┌─────────────────────────────────────────────────────────────┐
  │  Tokenizer (词法分析)                                       │
  │  输入: SQL 字符流                                           │
  │  处理: skipWhitespace() -> 字符分派 -> 选择扫描方法         │
  │  输出: Token 流 [SELECT, *, FROM, users, ...]               │
  └────────────────────────┬────────────────────────────────────┘
                           │
                           ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  Parser (语法分析)                                          │
  │  输入: Token 流                                             │
  │  处理: parsePrepared() -> 按 currentTokenType 分派          │
  │  输出: Prepared (AST + 列引用 + 表引用)                     │
  └─────────────────────────────────────────────────────────────┘
```

  分离架构的优点:

```text
<!-- 围栏 ch6-3:Tokenizer-08e74486 -->
┌────────────────────────┬─────────────────┬──────────────────┐
  │ 维度                   │ 分离架构         │ 合一架构          │
  ├────────────────────────┼─────────────────┼──────────────────┤
  │ 模块性                 │ 高 (独立组件)    │ 低 (耦合)        │
  │ 可测试性               │ 独立测试Tokenizer│ 需完整 SQL        │
  │ 可复用性               │ Tokenizer可复用  │ 专为解析器定制    │
  │ 性能                   │ 优 (清晰分工)    │ 相当              │
  │ 维护难度               │ 低 (职责单一)    │ 高 (逻辑交织)     │
  └────────────────────────┴─────────────────┴──────────────────┘
```

如图 6-104 所示，手工递归下降与 ANTLR 生成两种方案按决策维度并列，逐条给出取舍。



**图 6-104: 手工 vs ANTLR 解析器对比**

![图 6-104: 手工 vs ANTLR 解析器对比](assets/diagrams/fig-6-104.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch6-3:6-104 -->
<!-- 示意：手工解析器与 ANTLR 生成解析器在性能、代码规模等维度的对照（数值为量级估算） -->
手工递归下降解析器与 ANTLR 生成解析器的选择决策:

  ┌──────────────────────┬──────────────────────┬────────────────────┐
  │ 决策维度             │ 手工解析器           │ ANTLR 生成解析器   │
  ├──────────────────────┼──────────────────────┼────────────────────┤
  │ 解析性能             │ 极优 (5 us)          │ 中等 (20 us)       │
  │ 代码规模             │ ~10000 行 Java       │ ~300 行文法        │
  │ 外部依赖             │ 无                   │ ANTLR 运行时       │
  │ 语法扩展             │ 修改 Java 代码       │ 修改文法文件       │
  │ 错误信息             │ 精确可控             │ 需额外适配         │
  │ 左递归处理           │ 循环替代 (直观)      │ 需特殊 ANTLR4 语法 │
  ├──────────────────────┼──────────────────────┼────────────────────┤
  │ 适用场景             │                      │                    │
  │ 嵌入式数据库         │ ★ 最优              │ ○ 可接受            │
  │ OLTP 高并发          │ ★ 极优              │ △ 中等              │
  │ 快速原型开发         │ △ 高成本            │ ★ 低成本            │
  │ SQL 语法频繁变更     │ △ 维护成本高         │ ★ 低变更成本       │
  └──────────────────────┴──────────────────────┴────────────────────┘

  H2 选择手工解析器的原因:
    嵌入式数据库定位 -> 性能第一, 零依赖, 轻量级
    SQL 语法 2005-2025 年核心语法变化小 -> 维护成本可控
```

---

## 6.19 本章小结


本章讲了三个查询侧算法，它们把声明式 SQL 变成可执行的访问路径：

- **查询优化器**：基于代价选择连接顺序、评估索引条件、优化表达式，输出执行计划。
- **R-Tree 空间索引**：为多维数据提供高效的范围查询能力。
- **递归下降解析器**：结构可读、便于调试，把 SQL 文本转化为语法树。

这三个算法与前几章的数据结构、存储算法一起，构成从 SQL 解析到数据访问的完整链路。

- 三者串联才见效：解析器给语法树，优化器在语法树上选路径，R-Tree 只在多维条件下参与决策。

## 6.20 常见误区

- **误区**：连接顺序优化有一个固定的时间预算，查询再复杂，优化阶段也耗时有界。
  **为什么**：预算本身是从计划推出来的——`Optimizer.canStop` 的超时线是「当前最优计划的代价 × 100 微秒」。代价越大，窗口越宽（`Optimizer.java:99`）。
  而且它只在 `(x & 127) == 0` 的那一轮才看表，前 128 个计划是不受时间约束的；这是软约束，不是硬上限。

- **误区**：R-Tree 的插入只动叶子页，上层节点的包围盒只在分裂时才变。
  **为什么**：下降途中一旦新点落在父键的盒子之外，父键的包围盒就地扩大（`MVRTreeMap.java:262`）。在这种情况下，这次插入要改写沿途多个上层页，每一页都得 COW 复制。
  分裂也是边走边做（`MVRTreeMap.java:248`），不是插完再修。所以一次插入要复制的页数比等高的 B-Tree 多。

## 6.21 延伸思考

**1. 🟢★ 连接顺序策略按表数量分档：单表直接评估、少表暴力枚举、多表混合启发式。请说明这个分档的依据是什么，以及暴力枚举的上界为什么定在 7 张表附近。**

> 提示：全排列数量随表数阶乘增长，而代价模型的估计误差有限；把「枚举开销」与「计划质量收益」放在同一量纲上比较。
>
> 回顾：§6.16 查询优化连接顺序 + §8.2 三种连接顺序策略。

**2. 🔵★★ 递归下降解析器把 SQL 文本变成语法树。请说明为什么 H2 选择手写解析器而不是生成器，以及这对错误信息定位方式的影响。**

> 提示：手写解析器可以携带上下文状态并直接产出语义错误位置；生成器通常只报告语法层面的期望符号。
>
> 回顾：§6.18 SQL 解析 (Recursive Descent) + §3.4 Command 层的 Parser 定位。

**3. 🔵★★ R-Tree 为多维数据提供范围查询能力。请说明在只有一个维度有约束时，R-Tree 相比 B-Tree 的劣势从何而来，优化器应当如何选择索引。**

> 提示：R-Tree 的包围盒在单维约束下会大量重叠，导致需要访问更多节点；选择依据是代价估计而不是索引是否存在。
>
> 回顾：§6.17 空间索引 (R-Tree) + §8.4 索引选择机制。

**4. 🟠★★★ 本章三个算法分别作用在「计划选择」「数据组织」「文本解析」三个层次。请论证其中哪一个最难用统一的代价模型约束，并说明该判断对编写 SQL 的实用启示。**

> 提示：考虑代价模型的输入是否可获得——统计信息对连接顺序足够，对解析层的取舍影响却很间接。
>
> 回顾：§6.16 至 §6.18 的算法对照 + §8.3 代价模型。

## 6.22 延展阅读

- H2 官方文档《Performance》(`h2/src/docsrc/html/performance.html#explain_plan`) — EXPLAIN PLAN 使用说明
- H2 官方文档《MVStore》(`h2/src/docsrc/html/mvstore.html#r_tree`) — MVRTreeMap 使用示例
- 本书第7章《SQL 执行全流程》 — 执行计划的生成和执行
- 本书第8章《查询优化器深度解读》 — 代价估算和 Join 顺序优化的详细分析
- 论文: Guttman, "R-Trees: A Dynamic Index Structure for Spatial Searching" (1984)

