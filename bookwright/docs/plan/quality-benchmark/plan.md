# 陌生仓库成书质量基准与迭代打磨（plan-118）

> **状态：进行中**——基准协议、自动报告、语料基线、评分表与确定性读数已落地；多语言语料与生成缺陷按读数修复并带回归；本项只维护尺子/语料/读数，最终 LLM/盲评验收归 `plan-128`，付费前离线回放闸门归 `plan-141`；超大仓复核继续进行。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：陌生仓库成书质量基准的协议、语料、读数与当前缺口。

## 现状

`core/book_benchmark.py` 对书根或源码树执行准备（脚手架/重建/模板同步/确定性或 LLM `analyze`）、现有门禁、`book_score`、`source_coverage`、`book_quality` 与长文报告采集，输出结构化 JSON；确定性模式显式 `--no-llm`，同输入两次 `metrics` 一致。人工评分维度、权重/阈值与双盲协议见 `docs/managements/benchmark-rubric.md`。语料快照只落 `data/tmp/bench-corpora/`（不入库），不把仓库名或章节名写进工具链。

## 基准协议

脚手架/重建 → 模板同步 → 确定性 `analyze` 或 LLM `analyze-llm`/`replan-chapters` → 长文审稿 → 门禁/`book_score`/`source_coverage`/`book_quality` → `state/longform-report.json` → 结构化报告。确定性模式至少两次独立构建且读数一致；LLM 模式预算内跑两次并记录模型、调用、token、费用与耗时。

机制事实/读者失败读数（`plan-131` 提供事实来源，本协议统一采集）：标题长度、图类型/图数、坐标密度、空壳图、重复摘录、机制关键词覆盖、`mechanism_paths`/`mechanism_steps`/`mechanism_sinks` 调用链读数、控制流主干/分支分离、字段/状态读写覆盖、接口实现与跨文件调用解析率；输出到基准报告 `metrics.quality` 与对比摘要。

## 当前语料与读数

| 语料 | 来源口径 | 当前读数 |
| --- | --- | --- |
| boltdb | 受控基准书（snapshot + `--scaffold`） | 确定性：6 章/2,792 非空行/门禁 11/11/覆盖 100%/`book_score` 100；LLM 读数按 `data/tmp/benchmarks/` 最新报告为准 |
| C | `data/tmp/c`（3 `.c`/0 `.h`，3,148 行） | 确定性：1,134 非空行/门禁 11/11/覆盖 100%/`book_score` 100；调用边待 plan-91 |
| Rust | `data/tmp/rust`（toydb，49 `.rs`/15,501 行） | 确定性：3,516 非空行/22 图/51 表/1,089 坐标/覆盖 100%/`book_score` 100/门禁 11/11 |
| Python retype | `data/tmp/python`（`src/` 139 `.py`/19,870 行） | 确定性：20 包/139 文件/20,009 行/覆盖 100%/`book_score` 96.2（`src` 摘要测试污染误报）/门禁 9/9 |
| H2 脚手架 | `h2/src/main`（`--package-prefix org.h2`） | 确定性：33 章/23,606 非空行/102 图/288 表/门禁 11/11/覆盖 100%/`book_score` 100；平均句长 48.0 > 45（只报问题） |
| 中/大型多语言 | `bench-corpora/` 下 caddy/prometheus/gson/commons-lang/fastapi/django | 确定性基准覆盖 100%、`book_score` 100、门禁 9/9 以上 |
| SkyWalking | `data/tmp/skywalking`（2,608 `.java`/290,832 行） | 探测 64 章/35,400 非空行/覆盖 100%/`book_score` 100；完整复跑待 plan-120 |
| 工具链自身 | `src/python`（258 `.py`/85,452 行） | 确定性：9 包/1,781 单元/1,862 API 覆盖 100%、1 章/4,334 非空行/3,776 坐标、`book_score` 92.0、门禁 9/10 |

H2 参考书仅作参照读数（无 `source-inventory.json` 时 `book_score` 记不可用），对照剖面见 `docs/plan/reference-method/plan.md`。

## 当前能力基线

- 覆盖与依赖口径：`source_model`/`outline`/`source_coverage` 使用同一公开 API 与实质单元边界；测试/辅助文件排除并单列 `test_totals`/`file_lines`；依赖区分项目内/标准库/第三方。
- 生成与门禁：机制优先章节骨架、三类机制图、短标题、坐标密度/空壳图/重复摘录/机制关键词门禁；`longform_apply` 只写入通过契约与引用复验的文本并在失败回滚；LLM provider/用量记账统一。
- 语言适配器：Go/Rust/Kotlin/C/Python 顶层声明、文档归属、依赖解析、调用边与黄金夹具；未知语言差异按适配器边界补齐。

## 当前缺口

- 两次完整 LLM 复跑与独立盲评（plan-128）待执行；新缺陷按 plan-131 评估集与机制事实抽取推进。
- Python 真实树 2 章与 `src.test` 摘要污染；C/Rust 调用边（plan-91）；SkyWalking 完整复跑（plan-120）；工具链自身单章 `crossrefs`（plan-121）；H2 长句评估。
- 新仓库评估集与读者失败读数按 plan-131 建立并回流本基准。

## 验收

基准协议与评分表可复跑，语料只落 `data/tmp/`；多语言语料自动产出 `book_score`/覆盖/门禁/成本报告并可比；boltdb/H2 对照有最新读数、缺口与工具链修复记录；重复实验质量读数稳定且回归测试绿。

## 事实位

`docs/plan/quality-benchmark/`；基准工具 `core/book_benchmark.py`、`core/longform_rounds.py`、`core/longform_apply.py`；读数 `audit/book_score.py`、`audit/source_coverage.py`、`audit/book_quality.py`；评分与语料口径 `docs/managements/benchmark-rubric.md`、`docs/archive/v0.10/unfamiliar-repo-mechanism/`。
