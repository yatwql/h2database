> 涵盖版本：0.4
> 归档时间：2026-12-02
# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 33`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-32，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 4 项：P1 1 项（**plan-32**）、P4 3 项（**plan-6**、**plan-12**、**plan-4**）。
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

---

**状态词只有三个**：`待办`（P1–P4，按时机分档）、`已完成`（当前版本，发布时随快照归档）、
`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、进「已完成」，
发布后整表移入归档——不写「已解决」「已处理」「待归档」等同义词。

## 当前迭代待办

> **P1** = 当前待办（立即执行） · **P2** = 下一阶段就绪（条件满足即开工） ·
> **P3** = 预期实施，有空时安排 · **P4** = 先决门槛未过，暂缓。
>
> 分档表达时机，不改变编号；一项完成后从表中删除，摘要写进 `changelog.md` 对应版本段。

> **归档放弃项边界（禁止重提）**：不做通用静态站点生成器、不追求门禁的语义智能、
> 不做多书合一构建、不替代版本控制（理由见 `technical.md` §10）。

### P1 — 当前待办（立即执行）

入选标准：不做就让门禁或文档事实失去意义。

#### `plan-32` 版式基座化：默认版式成为数据，书只选档位与覆盖

**现状**：好版式的知识藏在 `lib/layout.py` 的 `DEFAULTS` 字典里——换一本书想知道「默认版式是什么」只能读代码，
也无法并存两套预设（阅读档 / 密排档）；每本书只能逐键抄写十几个值，抄漏一个就静默落回代码常量。
版式值本身已经能由纸面推导并被夹在可读区间（`layout_body_min_px`/`layout_body_max_px`），缺的是一个可读、
可 diff、可复用的基座。

**动作**：把 `DEFAULTS` 搬成 `lib/_defaults/` 下的版式数据文件（`profiles`）（`reading` 逐键等于今天的值，
`compact` 为密排档）；`layout.py` 从它载入并保留 `DEFAULTS` 兼容；新增 `layout_profile`（默认 `reading`），
书里选档位后再逐键覆盖，未知档位按配置问题上报而不是静默回落；登记 `config-schema.json`，
在 `how-to-config.md` 写明解析顺序（profile → `base.json` → `style.json`）。

**验收**：`layout_profile` 未设或设 `reading` 时本书两份产物的 `pdf_metrics` 与改动前逐项相同
（页数、正文字号、每页行数、字符每页、行距比）且 `verify_pdf` 仍绿；显式键覆盖档位、未知档位被上报、
`compact` 的度量小于 `reading` 各有用例；`config_schema`/`check-docs` 绿。

**事实位**：执行计划在 `docs/archive/v0.6/layout-base/plan.md`；版式数据在 `lib/_defaults/`；读取与夹取规则在 `lib/layout.py`；
解析顺序写在 `docs/manuals/how-to-config.md` 的版式表；分层规则见 `technical.md` §3.1。

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

### P3 — 预期实施，有空时安排

### P4 — 先决门槛未过，暂缓

入选标准：接入前有硬性先决条件，门槛未过不排期。

#### `plan-4` 语言包扩展（第二语种）

**现状**：先决门槛未过：第二语种的手稿尚不存在，换掉语言包后没有真实语种的正文可验证「双语等价性」；`data/language/` 目前只有 `zh.json`。
**动作**：按 `docs/plan/language-pack/plan.md` 分阶段推进（判据取值改造 → schema 冻结 →
第二语种包与骨架 → 双语等价性判据 → 产物与交付）；先把取词从脚本挪进语言包且中文版行为
零变化，再上第二语种。
**验收**：第二语种可构建；章节数与图号与中文版逐一对应；`structure.py` 绿；判据脚本里
不出现语种字面量，缺字段回退可见且有断言。
**事实位**：设计与计划在 `docs/plan/language-pack/design.md` 与 `docs/plan/language-pack/plan.md`；
语言资源在 `data/language/`；读取入口见 `technical.md` §3.3。

#### `plan-6` 图示升级（ASCII → 结构化图）

**现状**：未开始，且前置是一个产品决策——把复杂流程从 ASCII 换成分层结构化表达，要先决定载体（SVG / 位图 / 布局引擎自绘）与随之而来的验证方式（`verify_pdf` 目前只认文字层与字体），这两条不定，写再多生成器也只是换一种 ASCII。已落地的确定性生成（依赖图、调用链）仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。
**动作**：按 `docs/plan/diagram-upgrade/plan.md` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），
先挑 2 张最拥挤的流程图改为 SVG，验证三个出口与既有门禁后再决定是否铺开。
**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且
每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。
**事实位**：设计与计划在 `docs/plan/diagram-upgrade/design.md` 与 `docs/plan/diagram-upgrade/plan.md`；
图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、
图注词表与长度由 `audit/captions.py` 判定。

#### `plan-12` C 语言源码解析（源码树 → 书）

**现状**：阶段 1–4 已落地（`ingest/languages/c.py` 按目录切包、头文件声明即 public、引号 `#include` 解析、清单与大纲可用）。**未做**阶段 5，而阶段 5 的门槛不在代码：本仓库只带被分析的那棵 Java 树，没有真实 C 树可跑；`digest.py` 换树要先有 `[sources].src_main` 指向的 C 工程，否则只能拿合成样例自证，那正是验收要防的。
**动作**：还剩阶段 5：按 `docs/plan/c-language/plan.md` 用一棵真实 C 树跑 `digest.py → outline.py →
chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。
**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常
且每包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。
**事实位**：设计与计划在 `docs/plan/c-language/design.md` 与 `docs/plan/c-language/plan.md`；
分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，
后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

## 已完成

只列**当前版本**完成的迭代；发布时由 `core/docs_archive.py` 把设计目录与
本表所在版本的快照移入 `docs/archive/v<major>.<minor>/`，活动文件不再保留旧行。

### 本版本已完成（0.4-dev）

| 迭代目录 | 结论出处 |
| --- | --- |


## 归档

- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — v0.1（2026-11-26 发布）
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — v0.2（2026-11-27 发布）
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — v0.3（2026-11-30 发布）
