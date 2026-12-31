# 盲评预检与运行命令参考（历史模板方案）

> 状态：参考文档（架构主线已转为 plan-160 混合作者管线；本文件仅保留隔离预检与付费命令参考）
> 归属：P1（立即执行）
> 适用范围：通用源码分析成书工具链；BoltDB 只作验证样本，不写书专名。

## 1. 问题判断

自动门禁已能稳定达到 `book_score=100`、覆盖 100%、一致性零违规，但整书独立盲评仍在 60–78 区间波动，且最低维度集中在：

1. **架构准确性（20）**：章节题目、主单元、主机制与正文叙事主线不一致；角色/职责句偶发与源码事实相反。
2. **覆盖与深度（20 / 10）**：事实表覆盖了符号，却缺少算法过程、因果链、失败恢复、替代方案与取舍；每章真正被讲透的主机制过少。
3. **可读性（10）**：12 节固定骨架 + 大段 `<br>` 事实表 + 固定模板句，读起来像源码事实清单而不是教程。
4. **图示与样板（15 / 5）**：图的解释力弱，图内统计口径与正文切换；跨章重复模板句、截断摘要、占位式措辞拉低样板分。

根因不是某项门禁失败，而是当前生成目标偏向“事实齐全/可定位”，尚未把“可读的机制教学叙事”作为一等生成对象；同时缺少低成本、可重复的章节级盲评闭环，导致整书付费重跑承担了过多试错成本。

## 2. 总原则

- **盲评优先于门禁分数**：门禁只守事实、一致性与结构底线；验收只看独立盲评的七维与总分。
- **章节分两层**：正文只讲清 2–3 条主机制的因果、边界与取舍；字段表、失败表、坐标明细、类型表等技术速查内容放附录层或有界折叠表，不再与叙事正文争篇幅。
- **事实模型单一来源**：章题、主单元、主机制、角色职责、依赖分类、计数全部来自 `ChapterModel`/事实图；任何正文/图示/表格不得旁路取数。
- **先离线章节闭环，再整书付费**：每轮先在隔离副本重建目标章，做 2 名独立盲评预检；预检未达 ≥80 不启用付费重跑。
- **单批单变量**：每轮只改一类（叙事结构 / 事实选择 / 表格呈现 / 去重），带同快照 A/B 与回滚点。
- **通用性**：修复落在 `src/python/`、`data/templates/`、`data/config/style.json` 或书级配置模板；不以手改正式手稿绕过生成器。

## 3. 工作流与交付物

### W1 盲评基线冻结与低成本预检（`plan-159` 扩展）
- 冻结同快照评审包生成（`audit/review_packet.py`）与 rubric；记录每章/每维得分、缺陷条目与 sha256 manifest。
- 第 3 章保持已达标参考基线（回归对照，不作为重写目标）；优先修整书共享叙事/表格缺陷与第 5/6 章高风险项，再扩到全 6 章。
- 建立盲评记录模板（仅放 `data/tmp/` 与文档结论），不允许评审读取门禁/评分/报告或其他评审。

### W2 章节叙事重构（核心）
- 新章节内容契约：`导读问题 → 组件职责 → 2–3 条主机制游走 → 关键不变量/失败恢复 → 设计取舍与替代方案 → 小结/检查题`；事实速查表移后并限制规模。
- 机制叙事模板：每条主机制固定回答：入口与场景、状态变化、关键分支、失败/恢复、不变量、为什么这样设计、代价/边界、坐标。
- 删除/收敛跨章固定模板句；章节开头不再重复全书地图；导读只回答“本章解决什么问题”。
- 表格策略：单元格不得用 `<br>` 堆叠成巨型文本；每条机制的事实拆为“短表 + 附录明细”或分表；表头/列宽与行数预算由风格配置声明。

### W3 事实模型与主线一致性
- `plan-156` 的 `ChapterModel` 扩到字段、路径、分支/清理、图示边、主机制；章题点名的单元优先作为主单元，主机制优先匹配章题与高风险调用链。
- 角色/职责句只从源码事实与显式规则生成；禁止把类型职责猜成错误身份；跨包同名术语按包限定。
- 依赖/路径/入口/图示数字由同一模型计算并加跨节等式门禁（`plan-158`）。

### W4 LLM 受控组装与拒收回退
- `plan-157` 段槽位绑定 fact-id + 坐标；LLM 只能基于事实图组装叙事，引用未知事实、槽位不匹配或身份/分支语义冲突即拒收并回退确定性安全段。
- LLM 负责“讲清因果与取舍”的连贯段落，不负责编造符号/职责；表格类事实由确定性渲染。

### W5 盲评缺陷硬门禁（回归护栏，不替代盲评）
- `plan-158` 增补：标题/主单元/主机制一致；跨节计数等式；术语包归属；巨型 `<br>` 表/超长单元格预算；跨章模板句重复率；角色/职责断言负例。
- 所有新判据先有能红的负例，再接 `book_consistency`/`book_quality`/离线预检。

## 4. 现状

- 自动门禁与质量：最新 BoltDB 重建 `book_score=100`、`book_quality` 全绿、`book_consistency` 零违规；桥接句跨章去重已落地。
- 盲评基线：当前可复用的整书盲评中位在 60–78 区间，最低维度为可读性/样板/架构；最新字面量修复与桥接句去重稿尚待独立预检。
- 已落地支撑：`chapter_model`、`consistency_checks`、`rf-531` 基准重建保留书级配置/模板/基线、机制事实真实字面量、模板槽位过滤与清理语义校验。
- 未解决：W2 叙事重构与表格压缩、W3 章题/主机制一致与职责句事实化、W4 fact-id 槽位契约、W5 巨型表/重复率/身份判据。

## 5. 前置条件

1. `plan-156` 的 `ChapterModel` 可导出且覆盖主单元/文件/公开入口/路径；`plan-157` 槽位过滤与拒收骨架可用；`plan-158` 的 `book_consistency`/`book_quality` 回归绿。
2. `rf-531` 已修复：`book_benchmark --rebuild` 不得覆盖 `book.toml`、配置、模板与基线；付费前备份 `manuscript` 并保留回滚落点。
3. 隔离副本与评审包生成可重复；`data/tmp/` 可写；正式 `books/` 不被测试/预检污染。
4. 付费预算按轮审批（单轮硬上限 `max_cost=10 CNY`、`max_calls=200`）；离线预检未达 ≥80 不申请付费。
5. 当前分支 `dev` 工作区干净；p0/p1 门禁可运行；`.active` 指向验证书样本。

## 6. 验收条件

### 6.1 离线章节预检（进入付费的前置）
- 目标章（先第 5/6 章高风险项，第 3 章作回归对照，最后全 6 章）自动门禁全绿：`book_consistency violations=0`、`book_quality problems=[]`、`book_score=100`、覆盖 100%。
- 2 名独立盲评：均值/中位 ≥80，七维各自 ≥3，无维度 <2；无事实性反例（身份、主机制、依赖、失败分支）。
- 关键负例测试绿：章题/主单元/主机制一致、巨型 `<br>` 表/超长单元格、跨章重复模板、角色职责反例、fact-id 拒收。

### 6.2 整书付费验收（最终）
- `book_eval` 两次一致；门禁 12/12、`book_score=100`、`book_quality`/`book_consistency` 零问题。
- 2+1 独立盲评均值/中位 ≥80，各维 ≥3、无维度 <2；记录 sha256 manifest、预算账本与回滚点。
- 不出现书专名硬编码或孤立手改手稿；陌生源码库回归按 `plan-153` M4 复跑。

## 7. 运行方式

### 7.1 隔离重建与自动门禁
```bash
cd /lzcapp/document/codebase/h2db/bookwright
TAG=plan160-$(date +%m%d-%H%M)
DEST=data/tmp/$TAG/books
mkdir -p "$DEST"
cp -a books/boltdb-source-code-analysis "$DEST/"
BOOK_ROOT="$PWD/$DEST/boltdb-source-code-analysis" \
  scripts/python src/python/app/cli.py analyze \
  --book "$PWD/$DEST/boltdb-source-code-analysis" --force
BOOK_ROOT="$PWD/$DEST/boltdb-source-code-analysis" \
  scripts/python src/python/audit/book_consistency.py
BOOK_ROOT="$PWD/$DEST/boltdb-source-code-analysis" \
  scripts/python src/python/audit/book_quality.py
```

### 7.2 单章评审包与独立盲评
```bash
BOOK_ROOT="<隔离书根>" scripts/python src/python/audit/review_packet.py \
  --chapter manuscript/ch-3-bolt-tx.md > data/tmp/$TAG/review/ch-3.packet.md
# 分别启动 2 个独立只读评审子任务：
# 输入仅限 docs/managements/benchmark-rubric.md + data/tmp/$TAG/review/*.packet.md
# 输出：总分/七维/缺陷（章节+行号+引用）/是否≥80且各维≥3
```
- 共享改动不得使第 3 章低于其已达标基线；第 5/6 章达标后扩到全 6 章整书，同一快照只改一类变量。
- 记录盲评结果到 `data/tmp/$TAG/review-result.json`，同步更新 `plan.md`/`review-findings.md` 的最新现状。

### 7.3 付费整书重跑（仅预检通过后）
```bash
# 预算、账本、回滚基线先落盘；命令保留 rf-531 的书级配置/模板/基线
scripts/python src/python/core/book_benchmark.py \
  --book "$PWD/books/boltdb-source-code-analysis" \
  --rebuild --generate llm \
  --budget "$PWD/data/tmp/$TAG/budget.json" \
  --ledger "$PWD/data/tmp/$TAG/ledger.jsonl" \
  --allow-write --round 1 \
  --out "$PWD/data/tmp/$TAG/benchmark.json" --json
# 失败即从 data/tmp/$TAG/before-manuscript 回滚；通过后留存报告与 2+1 盲评
```

### 7.4 提交与门禁纪律
- 按域拆分提交：工具链代码（`src/python/`）、测试（`src/test/`）、配置/模板（`data/templates/`、`_defaults`）、书籍（`books/<id>/`）与文档（`docs/`）。
- 模板/配置修改与重建手稿、基线同批验证；不得只改模板破坏手稿一致性。
- 每轮提交前跑 `scripts/check.sh p0/p1` 或对应 `make.py check`；长命令走 `scripts/run-long.sh`。
- 先改文档/台账现状与验收，再提交代码与测试；已完成项按规则迁入归档。

## 8. 风险与缓解

- **评审方差**：固定 rubric、同一快照、2+1 评审与分章抽样；不以单次高分通过。
- **LLM 编造/误配**：W4 fact-id 槽位 + 拒收回退；W3 单一事实模型；负例测试先红后绿。
- **付费试错成本**：离线章节预检门槛前置；预算硬上限与失败回滚；不连续付费重跑。
- **模板/配置漂移**：`rf-531` 保护书级声明；模板与重建手稿同批验证提交。
- **工作范围膨胀**：每轮只改一类；第 3 章作回归对照，先修高风险章与共享缺陷，再扩全章。

## 9. 事实位

- 计划：`docs/plan/narrative-quality/plan.md`
- 生成器：`src/python/ingest/{chapter_body,chapter_model,design_sections,design_rationale,mechanism_facts,mechanism_dossier}.py`
- 门禁/预检：`src/python/audit/{book_consistency,book_quality,review_packet}.py`、`src/python/core/book_benchmark.py`
- 配置/模板：`data/config/style.json`、`data/templates/templates.toml`、`src/python/lib/_defaults/templates.toml`
- 台账：`docs/managements/plan.md`、`docs/managements/review-findings.md`、`rf-527..rf-531`
