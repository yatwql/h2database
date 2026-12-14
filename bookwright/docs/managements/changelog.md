# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **源码更新只跑一行**：主菜单 `1 源码 → 手稿` 下，缺省是「重算表格与坐标（正文不动）」（`r`，回车即执行）——它只换 `<!-- generated:* -->` 块，不凭空写章；「补齐缺失章节」（`g`）只在章节文件缺失时用，「用 LLM 润色」（`l`）会重写已有正文。
- **主菜单七行**：源码成书 1–4（源码 → 手稿／MD+HTML／EPUB+PDF／一次出全部）、书籍管理 5、配置与管理 6–7，字母键 A/M/E/F/B/C/T。印刷版不单列：`4` 含它，单独重建走 `bookctl print`。
- **质量屏四行、同一句式**：`1 检查手稿中图的编号与引用`、`2 检查手稿中全文内容`、`3 核对产物是否过期（不重建）`、`4 与快照比对`。前两行是手稿的同一契约分粗细，第三行判产物与正文是否同版。
- **配置屏五行、动作 + 对象**：查看状态、向 LLM 提一个问题（计入用量）、改配置项、选 provider、检查依赖与环境。
- **快照屏：成对第一，字母跟种类走**：`1/B 成对`、`2/D 只产物`、`3/M 只手稿`；`x` 移进回收站、`t` 进回收站屏；列表随增删重编号，字母不变。
- **归档副本三处入口**：`archive-list`／`archive-delete`／`archive-trash-list`／`archive-restore`／`archive-empty-trash`，TUI 在 `5 › 4`，Web 同形；删除只移进 `.trash/`，按原日期恢复，日期被占用即拒。
- **生成块按章可配置**：`book.toml [chapters].generated_blocks` 声明每章插哪些由源码算出的块（包表、类型表、坐标、失效入口）；空列表＝不插，未声明＝骨架全量，写了骨架没有的块名即以 2 拒绝。附录 A/B 声明为空。
- **事实块标记补齐，`1-1` 覆盖全书**：九个正文文件带 `<!-- generated:* -->`；`ch6-2`／`ch6-3` 是第 6 章的续写文件、不拥有 H1，附录按设计不插。
- **文风棘轮**：逐章长句比只许降，`prose_ratio_tolerance`（0.5 个百分点）内只标不判；合并稿的重复句比受同一上限约束（`book_quality` 的 `merged_duplicate_ratio`，超限点名合并稿）。
- **摘录重定位不改跨度**：`excerpt.py --repair` 先在原跨度附近找、找不到再全文件搜，新旧跨度行数必须相等；做不到就报出来、返回 1、文件不动。
- **形变重记要写理由**：`stability --update-baseline` 必须带 `--reason`，理由与 `by`／`at`／`commit` 一起进基线的 `reviewed` 块；首次自动记录不需要理由。
- **网页契约有对账门禁**：`web_routes` 步比对 `DESIGN-WEB.md` 的路由表与 `app/web.py` 的实现，缺一侧即红；路由表覆盖全部 16 条，`/` 与 `/index.html` 算一条。
- **归档口径**：`docs_archive.py --topic` 把迭代目录、台账那一行与点名叫它的变更条目一起迁进 `docs/archive/<版本>/`；`--item` 点名补迁，`--no-ledger` 只迁目录。
- **需求与技术文档**：`requirements.md` 51 条需求（含快照、归档副本、产物同版、改动集合覆盖率、文风棘轮、生成块白名单），`testplan.md` 每条一个判据行；`technical.md` 的 §3 编号连续，阈值口径为「兜底值必须等于 `lib/_defaults/` 的声明值」。
- **用户手册**：`[chapters]` 键表与工具链键表补齐新键；归档副本的五个动作、以及「重复句按合并后的全文算」各有一句。
- **章级 KPI 台账**：`audit/chapter_kpi.py` 一章一行给出坐标/千行、图/千行、练习数、术语首现定义率与均句，逐列标明来源；偏低只看前四列，低于跨章均值 50% 才标记。
- **函数长度棘轮**：`file_length.py` 按文件记「≥60 行的函数个数」，只许降，变多即判红并点名；`report health` 与它共用同一处读数。
- **CJK 空格比：底线与日常判据分开**：`pdf_cjk_spacing_max`（0.06）是读者底线，高于每一版读数；日常判据是 `baselines/cjk-spacing.json` 的每版记录值加噪声带。
- **基线陈旧可见**：`manuscript/baselines.py --measure` 标出早于手稿或门禁最近改动的记录，表下逐条点名，`--json` 同步。
- **一条事实只留一处**：档位→步骤只写 `check_runner.MODES`，`deliver` 的步骤只写 `make.py` 的 `GROUPS`／`STEPS`，章末必备段落只写书的 `[sections] per_chapter`（先后由 `audit/exercises.py` 判）；其余文档只引用。
- **测试与覆盖率**：`repair_boxes` 套件的夹具是没有用例的基类，端到端用例只跑 1 遍（套件 24 条）；`coverage` 给自己启动的进程设 `COVERAGE_RUN`，推送侧据此不再追加 `cover-changed`，一次覆盖运行不会从用例里再起一整套。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
- [`archived_changelog.0.7.md`](../archive/v0.7/archived_changelog.0.7.md) — 0.7
- [`archived_changelog.0.8.md`](../archive/v0.8/archived_changelog.0.8.md) — 0.8
- [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md) — 0.9
