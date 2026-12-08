# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.8-dev]

### 新增

- 图的重生成：`manuscript/diagram_assets.py --regenerate [--target] [--form svg|ascii]`，两种形态共用
  `lib/_mdfigures.owned_fence(caption)` 定位围栏；ascii 侧把图重锚回图注之下并保留图片行与兜底标记，
  改动一次生成器即可整批重写，跳过项带原因（`plan-42`）。
- 图的出处：`audit/figure_facts.py` 按 `<!-- 源：file:start-end -->` 逐成员核对图与源码——声明的
  字段与方法要么在图里，要么在该图的 `省略：` 行上；`--require-provenance` 依
  `book.toml [figures].provenance_required` 逐章收紧（清单为空 = 没有章被判，已有出处的图照常
  核对）。`manuscript/figure_provenance.py --report|--propose|--apply` 数出处、列每张图能推出的
  候选、只写唯一的那些；候选只读图注、图注上方那段与图注下的导语（`plan-45`）。
- 交付的图不再多一行注释：出处/省略/示意声明行在 merge 的唯一一处剥掉
  （`lib/_mdfigures.strip_statement_rows`），图形资产与印刷版由同一判据决定哪些行是图；
  图注下方的围栏判定只剩 `FIGURE_FENCE` + `drawing_fence()` 一处。
- 图的出处工具不再写到书里没打开的文件（`chapters()` 只取章节），`--target` 零匹配报出模式并
  退出非零，`--paths` 从动作变成 SVG 写法的选项并补上空图拒不落盘的边界。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
- [`archived_changelog.0.7.md`](../archive/v0.7/archived_changelog.0.7.md) — 0.7
