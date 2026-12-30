# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **plan-154 A2 路径记录/解析/保留三数同源**：新增 `lib/_path_counts.py`，`outline.chapter_path_total`、`book_claims` 路径门禁与 `risk_sections` 调用路径块共用同一统计；H2 章节重新生成后明确区分记录数、可解析数、保留数与未列数，修正 ch9 记录 93 < 保留 161 一类倒挂。
- **plan-155 与 rf-524 产物呈现收敛**：HTML 页面按钮改为事件委托，去掉内联 `onclick`；PDF 打印样式避免标题与清单分页孤行；段落统计按列表/引用拆开，H2 MD 超长段 62 → 46；`pdf_split` 前置页缩放提示降为 INFO，避免 `content-report` 把门禁不判的非章节版式提示报成 finding。
- **plan-154 B1/B2 分支与清理语义**：入口条件句改报真实成立分支动作（含 return/调用/未记录）；错误清理句仅在分支确有 `return <值>` 且记录清理调用时输出，排除无返回值/help 分支。
- **书籍更新时间取手稿/产物本地文件时间**：`book_updated` 取手稿目录与产物目录最新 mtime，不再依赖 git 是否提交；`_last_change` 对工具链等路径在 dirty 时取本地最新 mtime。H2 手稿本地更新或产物重建后封面日期同步为当天。
- **plan-154 D1 整书一致性门禁补齐**：`book_consistency` 新增未替换 `{{...}}` 占位符、空壳二级小节（子标题不算空）、章节内重复渲染表格三类判据与回归。
- **plan-154 首轮盲评回写离线修复**：章节/图示统一按完整单元名册计数，文件公开入口改取 api_surface 去重数；受管标记仅匹配 flag/managed 类字段，脏页缓存仅匹配 pages/dirty page 字段，清理句仅保留真实 error-return 且有 cleanup 调用分支；共享依赖节无明细时给出明确说明而非空壳。
- **plan-154 B3 字段职责与注释对比收敛**：类型模型只在字段名/类型/注释确有页缓存语义时输出“脏页缓存”，并让职责文本由声明类型与注释驱动；移除 `design_causal` 中基于猜写的“注释与实际不一致”对比句，只保留有源码依据的注释引用。
- **rf-525 摘录修复写回保留换行与结束围栏**：`manuscript/excerpt.py --repair` 不再因 `read_lines` 自带换行插入空行或丢失围栏结尾，并补回归。
- **TUI 源码变化预览改为实时内容身份**：`ingest/digest.py --identity` 用与 digest 相同的文件发现与 hash 计算当前源码树身份，`source_preview` 与已存 `source_digest` 比较，`git pull` 后未重跑 digest 也能在按 1/2 时提示“源码已变化”。
- **plan-154 A1 章节单元事实同源**：新增 `ingest/chapter_facts.py` 作为每章单元/类型/函数/常量名册唯一来源；outline 保留完整 `chapter_units`，序言、类型表、分类计数、导读、数据模型、索引与术语表统一从名册取数与取序；类型表在显示上限外列出剩余单元，消除“某节列 6 个、另一节数 8 个”的静默截断。
- **源码更新日期按源码根路径取 git 记录**：`source_updated()` 的 `git log` 限定到配置的源码目录 `.`，避免把包含工具链的父仓库 HEAD 日期误显示为源码树更新日期。
- **plan-93 多语言适配器能力矩阵与注册表治理**：六个语言适配器在 `Capabilities` 声明包/可见性/依赖/失败/不变量/调用/文档七维能力，`languages.capability_matrix()` 从注册表汇总并在测试按黄金夹具实测核对；共享语言测试改为注册表/配置/黄金驱动，`digest` 与架构门禁去掉语言特判与硬编码；能力矩阵结果纳入 `plan-153` M5 多语言矩阵。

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
- [`archived_changelog.0.10.md`](../archive/v0.10/archived_changelog.0.10.md) — 0.10
- [`archived_changelog.0.10.md`](../archive/v0.10/archived_changelog.0.10.md) — 0.10