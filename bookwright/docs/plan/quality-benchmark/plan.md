# 陌生仓库成书质量基准与迭代打磨（plan-118）

> **状态：进行中**
> 本项只维护尺子/语料/读数，最终 LLM/盲评验收归 `plan-128`，付费前离线回放闸门归 `plan-141`。
>
> 版本：v0.10-dev
> 定位：陌生仓库成书质量基准的协议、语料、读数与当前缺口。

## 现状

`core/book_benchmark.py` 对书根或源码树执行准备（脚手架/重建/模板同步/确定性或 LLM `analyze`）、现有门禁、`book_score`、`source_coverage`、`book_quality` 与长文报告采集，输出结构化 JSON；确定性模式显式 `--no-llm`，同输入两次 `metrics` 一致。人工评分维度、权重/阈值与双盲协议见 `docs/managements/benchmark-rubric.md`。语料快照只落 `data/tmp/bench-corpora/`，工具链不写书/仓专名。

## 基准协议

脚手架/重建 → 模板同步 → 确定性 `analyze` 或 LLM `analyze-llm`/`replan-chapters` → 长文审稿 → 门禁/`book_score`/`source_coverage`/`book_quality` → 结构化报告。机制事实/读者失败读数统一采集进 `metrics.quality`：标题长度、图类型/图数、坐标密度、空壳图、重复摘录、机制关键词覆盖、机制路径/步骤/落点、控制流主干/分支分离、字段/状态读写覆盖、接口实现与跨文件调用解析率。

人工盲评分两级口径（`docs/managements/benchmark-rubric.md` §1.2、§5）：单章诊断由 `audit/review_packet.py --chapter <章节文件>` 生成自包含只读评审包（目标章、书末术语表、被引用章节快照、书级地图/目录、坐标源码快照，不读基准报告/自动分/他评），只作快速迭代，不设 ≥80 门槛、不替代整书终验；整书最终验收以 ≥80 为唯一总分门槛。单章复核与可比基线记录见 `docs/plan/single-chapter-pilot-protocol/README.md`。

## 当前读数

活动书 `boltdb-source-code-analysis` 确定性冒烟基准（`--generate none`，零付费）：`data/tmp/benchmarks/plan118-boltdb-det.json`，`book_score` 100.0/100、覆盖 100%、门禁 12/12。

## 当前语料

固定语料覆盖 BoltDB、C、Rust（toydb）、Python（retype）、H2 脚手架、caddy/prometheus/gson/commons-lang/fastapi/django、SkyWalking 与工具链自身 `src/python`；确定性读数以 `data/tmp/benchmarks/` 当前报告为准，SkyWalking 完整复跑归 `plan-120`，工具链自身语料归 `plan-121`。

## 当前缺口

- 完整 LLM 复跑与独立盲评（`plan-128`）待执行；单章协议与自包含评审包、复核基线见 `docs/plan/single-chapter-pilot-protocol/`，单章付费作用域/预算闸门归 `plan-144`，本项只维护整书基准尺子口径。
- Python 真实树 2 章与 `src.test` 摘要污染；C/Rust 调用边；SkyWalking 完整复跑；工具链自身单章 `crossrefs`；H2 长句评估。

## 验收

基准协议与评分表可复跑，语料只落 `data/tmp/`；多语言语料自动产出 `book_score`/覆盖/门禁/成本报告并可比；BoltDB/H2 对照有当前读数、缺口与工具链修复记录；重复实验质量读数稳定且回归测试绿。

## 事实位

`docs/plan/quality-benchmark/`；基准工具 `core/book_benchmark.py`、`core/longform_rounds.py`、`core/longform_apply.py`；读数 `audit/book_score.py`、`audit/source_coverage.py`、`audit/book_quality.py`；评分与语料口径 `docs/managements/benchmark-rubric.md`、`docs/archive/v0.10/unfamiliar-repo-mechanism/`。
