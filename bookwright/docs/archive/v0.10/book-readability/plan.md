# 生成书可读性与超大章质量打磨（plan-123）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**生成书可读性与超大章质量打磨**——目标、实现与当前读数。
>
> **状态：已完成**

## 已实现

- **术语表**：`ingest/back_glossary.py` 从 outline 包/单元摘要与章节实际文本生成有界条目（每章目标 6 条、总量上限 480、必要时按章数放宽到 1200），只收章节正文中实际出现的名称，定义取源码摘要或清单事实；`ingest/chapters.py` 章节生成后自动补全，`_mdutil`/现有术语解析器共用同一条目形状；已有手工条目原样保留，仅替换标记的自动生成段，重复运行幂等。
- **可读性**：`lib/_prose_format.py` 对生成散文与 `_llm_contract.clean_reply` 在分句标点处拆短句并折行（不碰表格/围栏/标题/图注/内联代码/坐标/`第N章《…》`跨章引用标题）；`_prose_dedupe.dedupe_markdown_lines` 接归一化；确定性模板（design/api/chapter_body/overview）改短句、截断摘要与包清单；`_sentences.prose_sentences` 按列表项独立成句、跳过纯引用索引行，`_mdutil.long_line_prose` 跳过参考索引行与单个不可折源码路径超预算的行。
- **章规划**：`ingest/chapter_groups.py` 拆出聚类/打包/薄桶合并；超过单章均衡份额 2 倍的依赖分量拆为单包重新平衡，大于 4 章的书把 <40 源行的薄桶并入相邻章；保留 `PACKAGE_CHAPTER_CAP = 64`（Django/Prometheus/SkyWalking 均无 <150 非空行的薄章，最大章 1010/855/892 行，远低于新书 `[150, 8000]` 声明）。
- **长文审稿应用**：`core/longform_rounds.py` 的 `--apply`（默认关闭、报告仍只读）经 `core/longform_apply.py` 只写通过契约与引用复验的接受/修复文本；按生成标记定位小节（旧章回退标题定位），按原内容摘要确定性备份到 `tmp/longform-backup/`，写后运行 `source_refs`/`crossrefs` 门禁，任一失败恢复原文并把拒绝原因写入报告；`counts` 形状与默认报告字段保持稳定。

## 当前读数

临时书基准（`data/tmp/benchmarks/` 前缀 `plan123-r8-`，`metrics.quality` 与章长）：

| 语料 | 平均句长 | 超长行 | 术语最少/总计 | 质量 problems | 章数与章长 |
| --- | --- | --- | --- | --- | --- |
| boltdb | 32.9 | 0 | 6/40 | 0 | 5 章，344–470 |
| C `data/tmp/c` | 29.5 | 0 | 6/14 | 0 | 2 章 |
| Rust toydb | 32.4 | 0 | 6/63 | 0 | 7 章，354–523 |
| Python retype | 29.9 | 0 | 6/49 | 0 | 6 章，321–529 |
| Go Prometheus | 33.6 | 0 | 6/637 | 0 | 64 章，291–855（均 412） |
| Python Django | 33.8 | 0 | 6/611 | 0 | 64 章，314–1010（均 509） |
| Java SkyWalking | 41.3 | 6 | 6/492 | 0 | 64 章，384–892（均 605） |

说明：SkyWalking 残余 6 条超长行都是单个源码路径超过 160 字符的引用行，无法在保留坐标完整性的前提下折行，阈值可解释；其 `source_refs` 门禁 9/10 是既有 `MemberClaim.method` 崩溃（不属本项改动，跟进见 plan-120/122）。`book_score` 在四处最小语料、Prometheus 与 Django 为 100.0，retype 为 96.2。

## 验收

上述 quality 问题明显下降或阈值可解释；64 章大书通过体积/章长/内容复核或调整预算；长文修复有应用测试且不破坏引用/门禁；基准与文档记录读数。

## 仍开

- SkyWalking `source_refs` 既有崩溃（归 plan-120/122）。
- LLM 真实 provider 下的长文 `--apply` 端到端复跑（单测已覆盖 mocked LLM/临时手稿）。

## 事实位

`docs/plan/book-readability/`；章节自动化实现 `ingest/back_glossary.py`、`lib/_prose_format.py`、`ingest/chapter_groups.py`、`core/longform_apply.py`。
