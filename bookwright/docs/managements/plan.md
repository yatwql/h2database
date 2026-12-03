# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 35`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-34，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 5 项：P4 3 项（**plan-6**、**plan-12**、**plan-4**）、P3 2 项（**plan-33**、**plan-34**）。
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

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

### P3 — 预期实施，有空时安排

#### `plan-34` 目录更名：`bookwright/` → `bookwright/`

**现状**：工具链目录叫 `bookwright/`，与「书是它的产物」这层身份混在一起；读者看到 `bookwright/` 时会以为是某本书的目录，而不是工具链本体。更名是一件纯机械但覆盖面很广的改动：**269 个文件**里出现 `bookwright/`（其中 261 个在目录内），**203 处**在 Python 里，另有 `.githooks/`、`.github/workflows/`、`pyrightconfig.json`、`.gitignore`、`CLAUDE.md` 与全部管理文档。

**动作**：`git mv books bookwright`→ 全仓替换路径引用（代码里的字面量、脚本里的相对路、钩子与 CI 的工作目录、配置里的相对路径）→ 逐一跑门禁；`_config` 的书目发现逻辑与 `bookctl new` 脚手架里的路径要一起改，否则新书脚手架会把新书建到旧名下。

**验收**：`git status` 干净后连续两次 `make.py build` 无改动；`check-code`、`check-docs`、`file_length`、`doc_drift`、`check_architecture`、`release.py status` 全绿；`.githooks/pre-commit`、`.githooks/pre-push`、CI 三个 job 全部在新路径下跑通；`bookctl new` 生成的新书能在新目录树下构建；旧路径 `bookwright/` 在仓库里零残留（`grep -rIl 'bookwright/'` 只命中历史归档与 git 元数据）。

**事实位**：执行计划在 `docs/plan/rename-books-dir/plan.md`；目录树见 `docs/managements/folder.md`；路径解析入口 `src/python/lib/_config.py`；脚手架 `scripts/bookctl`。


#### `plan-33` 字体子集合并（一族一份字形空间）

**现状**：按章分卷让每个字体面在每个分卷里各切一份子集，交付文件里有 152 份字体程序、存储字节合计 2,811,137 B（标准版实测；6 个面里最重的一个面占 62 份、71% 的字节），且 152 份两两不同——「把重复的程序去重」收益为 0。改粗分卷粒度会挪动标准版分页（只有印刷版强制章前分页），交由 ghostscript 重写会把 CJK 的 `/ToUnicode` 重建、文本层判据转红，两条路都已否决。设计已定稿：合并字体字典要先按分卷重编码位并改写内容流，没有现成工具可套。阶段 B 已落地并在真实书上实测，逐页文本差一个空格使采纳门禁拒绝改写，开关保持关闭；数据与缺口见 `review-findings.md` 的 rf-124，本项停在阶段 B。
**动作**：按 `docs/plan/font-subsets/plan.md` 三段推进——先只采集每份分卷的字体映射表（只读、产物字节不变，用「预计可省的字节」决定要不要继续），再落地「采集 → 归并 → 内容流重写 → 采纳条件」的整条链并默认关闭（阈值键 `pdf_font_merge`），数据全部达标后才默认打开。
**验收**：字体程序 152 → ≤40（机制目标是一面一份）；程序存储字节下降 ≥0.8 MiB（预期 2.4–2.5 MiB）；
页数、大纲条目数与条目标题逐条不变；逐页抽取文本与改动前逐字符相同；`verify_pdf.py` 的
TEXT_LAYER 与 FONTS 绿；把高频字符的 CMap 目标改错的反向用例必须让 TEXT_LAYER 红。
**事实位**：设计与分阶段计划在 `docs/plan/font-subsets/design.md` 与 `docs/plan/font-subsets/plan.md`；
分卷写盘与合并的挂钩点是 `render/pdf_split.py` 的 `render_parts` 与 `merge`，文本层修复在
`render/pdf_text_layer.py`，交付校验在 `render/verify_pdf.py`，新阈值键的归属在
`data/config/base.json` 与 `technical.md` §3.2。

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

| 迭代目录 | 结论出处 |
| --- | --- |
| `docs/plan/layout-base`（**plan-32**） | 版式缺省成为数据：`lib/_defaults/layout.json` 给出 `reading`／`compact` 两档（`reading` 逐键等于原先的 `DEFAULTS`，`compact` 每行 45em、正文 13–14px），`lib/layout.py` 从它载入并由 `[toolchain] layout_profile` 选档、档位之上逐键覆盖，未知档位作为配置问题上报后回落默认档；键登记在 `config-schema.json`，解析顺序写在 `how-to-config.md` 的版式表。`reading` 档下本书两份产物的度量与改动前逐项相同；选档、逐键覆盖、未知档位、`compact` 度量小于 `reading` 各有用例（`test_lib_layout`），`config_schema` 与 `check-docs` 绿 |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — v0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — v0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — v0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — v0.4
