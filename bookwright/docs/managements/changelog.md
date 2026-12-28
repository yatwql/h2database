# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **单章质量闭环与生成器/模板整改（plan-148/plan-152，rf-494～rf-499）**：经典设计叙事改为源码结构事件驱动的「问题/选择/不变量/失效后果/坐标」段；为非核心公开入口生成行为段并压缩批量字段赋值；延伸思考与检查清单按证据去重、列名与真实表列对齐并清理内部行话；新增内容层门禁（跨节重复事实句、公开入口叙事覆盖率、悬空指向、重复图示）并接入 `book_quality`，阈值走 `style.json [quality]`；补齐跨节事实单源与去重（`lib/_prose_dedupe.py`）；narrative 场景 temperature 归零并修复 section 提示词与合同冲突。
- **生成器与词表/图示修复（plan-152，rf-489～rf-493）**：分支无调用时按源码 `return`/`panic` 文本渲染行为并新增空槽门禁；术语与跨章索引按整词 token 边界匹配；结构图字段条目按显示宽度在条目边界换行、树形连接符按全局兄弟序号生成；实现行口径与路径统计统一；付费预检加入 style 阈值 fallback 校验。
- **文档口径与结构对齐**：testplan、requirements、technical、benchmark-rubric、folder、DESIGN-TUI、archive/README 与各手册按代码实际行为校正；拆分超长模块并同步文件夹地图与基线；台账与计划状态更新为最新。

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
