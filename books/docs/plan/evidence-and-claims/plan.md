# 依据化：实施计划

> **状态：阶段 1 与「阶段 2 之前」均已落地**——claims 判据在门禁里运行（本书基数为 35 条）；已有的三类事实块
> 已进正文七处（`packages` 五章、`types` 一处、`coords` 一处），阶段 2 的 `failure`/`invariants` 与阶段 3 的 `paths` 尚未开工。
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

### 阶段 3：paths 事实块

1. 从配置的入口点做语言内调用图，产出入口 → sink 的路径骨架；断链显式标注。
2. 本书至少产出 1 条完整链路，作为「实战链路」素材。

**通过条件**：路径首尾坐标可解析；断链处有标注且判据不红。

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
