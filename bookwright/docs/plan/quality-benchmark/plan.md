# 陌生仓库成书质量基准与迭代打磨（plan-118）

> **状态：进行中**
> 本项只维护尺子/语料/读数，最终 LLM/盲评验收归 `plan-128`，离线评估底座与预算闸门按 `plan-153`。
>
> 版本：v0.10-dev
> 定位：陌生仓库成书质量基准的协议、语料、读数与当前缺口。

## 现状

`core/book_benchmark.py` 对书根或源码树执行准备（脚手架/重建/模板同步/确定性或 LLM `analyze`）、现有门禁、`book_score`、`source_coverage`、`book_quality` 与长文报告采集，输出结构化 JSON；确定性模式显式 `--no-llm`，同输入两次 `metrics` 一致。人工评分维度、权重/阈值与双盲协议见 `docs/managements/benchmark-rubric.md`。语料快照只落 `data/tmp/bench-corpora/`，工具链不写书/仓专名。

## 基准协议

脚手架/重建 → 模板同步 → 确定性 `analyze` 或 LLM `analyze-llm`/`replan-chapters` → 长文审稿 → 门禁/`book_score`/`source_coverage`/`book_quality` → 结构化报告。机制事实/读者失败读数统一采集进 `metrics.quality`：标题长度、图类型/图数、坐标密度、空壳图、重复摘录、机制关键词覆盖、机制路径/步骤/落点、控制流主干/分支分离、字段/状态读写覆盖、接口实现与跨文件调用解析率。

人工盲评分两级口径（`docs/managements/benchmark-rubric.md` §1.2、§5）：单章诊断由 `audit/review_packet.py --chapter <章节文件>` 生成自包含只读评审包（目标章、书末术语表、被引用章节快照、书级地图/目录、坐标源码快照，不读基准报告/自动分/他评），只作快速迭代；整书最终验收以 ≥80 为唯一总分门槛。

## 当前读数

活动书 `boltdb-source-code-analysis` 当前读数：确定性冒烟 `book_score` 100.0/100、覆盖 100%、门禁 12/12；第 3 章 recheck83 三评均值 84.2、中位 86.3（目标 ≥80 达标，`data/tmp/plan148-recheck83/`）；M1 固定语料 BoltDB+Caddy 两次一致（`outcome=ok`）；固定清单已由 `plan-153` M5 扩为 14 条目（2 书、6 语言真实树与 6 语言确定性夹具），两次 `book_eval` 14/14 一致、`outcome=ok`（`data/tmp/plan153-m5-corpus/`）。

## 当前语料

- 活动书 `boltdb-source-code-analysis` 的确定性基准；`data/tmp/bench-corpora/` 与 `data/tmp/benchmarks/` 下的快照不入库。
- 大型 Java 语料 `data/tmp/skywalking` 的压力读数（64 章、35,400 非空行、覆盖 100%、`book_score` 100）已登记，完整复验见 `plan-120`。

## 当前缺口

- SkyWalking 完整复验见 `plan-120`；单章剩余结构/可读性缺口由 `plan-152`/`plan-135`/`plan-148` 收口并由复评校准。

## 验收

评估协议与评分表可复跑、语料只落 `data/tmp/`；多语言报告可对比且重复实验读数稳定；机制事实/读者失败读数进入 `metrics.quality`；产物可直接被 `plan-153` M1 复跑并纳入固定语料清单。

## 事实位

`docs/plan/quality-benchmark/`；基准工具 `core/book_benchmark.py`、`core/longform_rounds.py`、`core/longform_apply.py`；读数 `audit/book_score.py`、`audit/source_coverage.py`、`audit/book_quality.py`；评分与语料口径 `docs/managements/benchmark-rubric.md`。
