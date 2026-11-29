# 依据化：实施计划

> **状态：阶段 1、阶段 2 与「阶段 2 之前」均已落地**——claims 判据在门禁里运行（本书基数为 35 条）；
> `packages`/`types`/`coords` 三类块已进正文七处，阶段 2 的 `failure`/`invariants` 两块各落一章；阶段 3 的
> `paths` 尚未开工。
>
> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.2
> 定位：**动作与验收**——先上 claims 判据立规矩，再补三类事实块。设计看同目录 `design.md`。

---

## 1. 前提

- 坐标形状已由 `sources.suffixes` 统一（多语言可用）；`audit/source_refs.py` 可解析坐标。
- 事实块机制已在用（`<!-- generated:名字 -->`），新增块不改机制。

## 2. 阶段

### 阶段 1：claims 判据

1. 句式词表进语言包；判据扫正文（跳过代码块、表格、提示块），对「强断言但无依据」的句子报告文件与行号。
2. 用本书跑一次，得到基线（预期数百条），据此决定先补哪几章。

**通过条件**：判据能红（构造一句无依据的断言即失败），本书报告条数可复现。

### 阶段 2 之前：已有事实块先上正文

`packages` / `types` / `coords` 三个块的生成器早于本计划落地，却一块也没进正文。先用它们把
「块进正文」这条通路走通，新块沿用同一通路，不另设机制：

1. `chapters.py --insert-markers --block packages --only <章> --apply` 从清单生成表并落盘；
2. `--refresh-facts` 必须字节不变；清单变化只动块内，正文一字不动；
3. 表落在该章讨论这些包的小节；章里没有对应小节时开在该章首节，并在前后各写一句正文。

**已做**：三类块都上了正文，共七块。`packages` 五块：第7章（`[chapters.packages]` 里映射最多的
章，四个包）开在 §7.1 首；ch3 §3.1、ch4-5 §5.1、ch6-1 §6.1、ch8 §8.1 四章按同一路径随后上块。
`types` 一块在 ch3 §3.1（`org.h2.api` 的四个类型），`coords` 一块在 ch6-1 §6.1（`org.h2.value` 与
`org.h2.result` 的公开入口行号；表按 20 行封顶，导语点名列出哪些包、其余几条不在表内）。每块前后各一句正文，都在标记之外，`--refresh-facts` 不会动它们；
全书二次刷新字节相同，二次插块是 no-op。块落在哪一节由 `--at <标题前缀>` 指定——骨架标题由生成器写、
小节标题由人写，自动锚按节号会落到别的小节（类型块会落到 §3.2.1「jdbc 包」），点名后块开在该小节
标题之下、本节正文之前，块体仍由生成器产出。ch3、ch6-1、ch8 三章正文没有专讲本章主责包的小节，
按第7章的先例开在首节并在引导句里说明。同一轮修掉上游抽取：包注释取自 `package-info.java`，
抽不到渲染 `—`。

**未做**：三处多章合一文件（ch1-2、ch9-10、ch11-12）没有包表——骨架对每个章号各出一块，插块通路
取最后一块，块体只含第二个章号那半的余数（只有 `org.h2`、`org.h2.store.fs`、`org.h2.tools`），
插进正文就是一句关于本章代码范围的假话；要么让骨架对这类文件只出一块，要么给块名带上章号，
两条都改生成器的块布局。附录 A/B 不占包（骨架里是空表）、ch6-2/ch6-3 不占章号，同样跳过。
`failure`/`invariants` 两块尚未抽取。

### 阶段 2：failure 与 invariants 事实块

1. 各语言适配器新增抽取：错误类型与抛出点、断言与 must/never 注释；`chapters.py` 插块，正文可引用。
2. 抽取结果同时作为「常见误区」的候选来源（与编辑风格档联动）。

**通过条件**：两块的条目能在正文被引用；空块（语言不支持或源码无此类）不报错。

**已做**：抽取在 `ingest/languages/java.py`，按语言无关的形状（`ingest/languages/_base.py` 的
`Module.failures` / `Module.invariants`）进 `data/state/source-inventory.json` 的每个包，再由 `outline.py`
带进「章 → 包」的投影——适配器不抽就是空表，骨架把它们渲染成一句「没有记录」而不是报错。规则：
`failure` 取 `throw` 语句点名的类（`throw new X(…)` / `throw X.get(…)`）、声明里的 `throws` 类型，每行记
`file:line` 与语句给出的触发点（`ErrorCode` 常量 > 工厂方法名 > 消息字面量），裸 `throw e;` 不记（类型未知）；
`invariants` 取 `assert` 语句（条件与 `:` 后的消息分开记，消息只在它给出理由时保留）与以注释起行的整块注释（含 never/always/must/必须/绝不/只会 任一词的块——一条规则常写成数行，按行记会把一句话拆成几行半句；词表在适配器里，因为它是**被分析语言**的注释习惯，与 `style.json` 的 `claims.markers` 不是一回事，词表本身随清单进 `data/state/source-inventory.json`）。两份清单都只读代码：注释先整段抹成空格、行号不动，`throw`/`assert` 不会从注释掉的代码里来；跨行写的调用按逻辑语句合拢，`throw DbException.get(` 换行写的 `ErrorCode` 因此留在触发点一列。表格生成在
`ingest/risk_sections.py`（与 `api_sections.py` 同一形态）：骨架给每章出 `failure`、`invariants` 两块，
标题与 `api_sections` 的 `## {章}.3.x` 同级，各带封顶导语——封顶时按包轮流取行（包内按源码顺序）并点名每包占几行、其余几条不在表内，单元格超长按词截断并以 `…` 结尾，导语说明长文本已省略；`invariants` 的导语还点名注释一项是哪几个词匹配的结果，并指一行命中的坐标作例。正文里两块各落一章，前后各一句正文
都在标记之外：`failure` 在 ch7 §7.1（四个包共 403 条：`throw` 383、声明 `throws` 20，表内 20 行按包轮流取，四个包各 5 行），
`invariants` 在 ch6-1 §6.1（两个包共 18 条：`assert` 8、注释 10，未触及封顶）。两块都在标记之外各配一句正文，
`failure` 前后两句分别说明清单为何开在 §7.1（它按包横跨全章）与表里是哪四个包；`invariants` 前后的句子只说本节
能支持的事——断言是结果集对自身形状的自查、注释记的是写在代码旁边的约束。`--refresh-facts` 字节不变，二次插块是 no-op。实测手稿 40,918 → 40,988 行、表格行 932 → 974、
坐标 360 → 399，围栏 1,059、摘录 44、图 599 不变；全书两份清单 3,646 → 3,641 条失败入口（`throw` 2,054 →
2,052、声明 `throws` 1,592 → 1,589）、584 → 543 条不变量（`assert` 224 条不变、注释 360 → 319）。`chapters.py`
只读 `data/state/outline.json`：清单的唯一读者是 `outline.py`，那里带出章要渲染的行，不再重复解析 1.5 MB 清单。

**未做**：第 2 步（作为「常见误区」的候选来源）未做。两块没上到最该上的章：`assert` 最多的
`org.h2.mvstore`（135 处）归 ch6-2、失败入口行数最多的 `org.h2.jdbc`（`throw` 104 条、声明 `throws` 629 条）归 ch11-12，而 ch6-2/ch6-3 在
`[chapters.numbering]` 里没有章号、ch11-12 是多章合一文件——两条都是「阶段 2 之前」记下的插块通路缺陷。

**跑法**：

```bash
books/.venv/bin/python books/src/python/ingest/digest.py          # 清单带出 failures/invariants
books/.venv/bin/python books/src/python/ingest/outline.py         # 投影进章
books/.venv/bin/python books/src/python/ingest/chapters.py --insert-markers \
    --block failure --only ch7-sql-execution.md --at '7.1 JDBC 层入口' --apply
books/.venv/bin/python books/src/python/ingest/chapters.py --insert-markers \
    --block invariants --only ch6-1-data-structures.md --at '6.1 B-Tree 索引' --apply
books/.venv/bin/python books/src/python/ingest/chapters.py --refresh-facts   # 应字节不变
```

### 阶段 3：paths 事实块

1. 从配置的入口点做语言内调用图，产出入口 → sink 的路径骨架；断链显式标注。
2. 本书至少产出 1 条完整链路，作为「实战链路」素材。

**通过条件**：路径首尾坐标可解析；断链处有标注且判据不红。

**已做**：适配器记录「公开方法体里对本仓其它类的调用」，整棵树读完后再解析——只有那时才知道
被调方法在不在本仓，所以要有一遍跨文件索引；一条链从入口顺着被调方法自己的首个外部调用往上走，
最多三跳，走不通就写「静态解析中断于 X」而不是猜一个目标。第 7 章 §7.1 因此有了 `paths` 块
（172 条可走通的链，表取 20 条）；以异常工厂或纯工具类收尾的、同一入口重复抵达同一终点的都不进表，
导语写明这两条过滤。**通过条件已满足**：块内每条终点坐标由 `source_refs` 校验（100% 可解析），
断链行以「静态解析中断于 …」显式标注。

## 3. 命令

```bash
books/.venv/bin/python books/src/python/make.py check --only claims
books/.venv/bin/python books/src/python/ingest/digest.py
books/.venv/bin/python books/src/python/ingest/chapters.py --refresh-facts
books/.venv/bin/python books/src/python/ingest/chapters.py --insert-markers --block <块名> --apply
books/.venv/bin/python books/src/python/ingest/chapters.py --insert-markers --block <块名> \
    --only <章> --at <小节标题前缀> --apply
```

## 4. 回退

claims 判据默认按「报告」级进 check；事实块为新增块，删掉插块即恢复原骨架。
