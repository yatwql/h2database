# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.3
> 版本：v0.3
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

---

## [0.4-dev] - 开发中（未发布）

### 变更

- PDF 文本层：Chromium 给 CJK 子集生成 `/ToUnicode` 时会把码位映射到相邻码位（本行最→昀、区→刺、升→則），字形对、检索错。新增 `render/pdf_text_layer.py`：以合并稿为基准，用「多余字符 ↔ 缺字计数相等」和「±0x100 位移」两条证据改写 CMap，证据不足的只报告不改写；`verify_pdf` 增 `TEXT_LAYER` 检查，文本层缺字或混入源文没有的字直接判红；判红门槛是 `pdf_text_layer_min_hits`（默认 100 次），当前印刷版已知残留 `父×78`、`挑×4`、`挪×3`——这三个错成的字本身是书里的合法字，靠计数无法指认具体 CMap 条目，故记录在案而不判红。
- 渲染：列表与引用块过去被当作普通段落输出，`- ` 与 `> ` 原样出现在页面上（全书 751 段、392 段）。`to_html` 现在按块解析成 `<ul>`/`<ol>`/`<blockquote>`，引用里的项目符号保持列表；分页随之改善。
- 分页：每个渲染部分的页首、页尾不再保留无字纸；表格允许跨页并重复表头，不再因整表推走而留下只写标题的一页；面包屑与章节导航等屏幕专用元素不参与打印。
- HTML 片段缓存：指纹改为整个渲染器源文件（原先只哈希 `md_to_html` 与 `render_body`，改任何辅助函数都会命中旧片段）。
- 质量比对报告按产物分组：MD / HTML / EPUB / PDF / 印刷版各自一张维度表（规模、语篇、表格、样式与脚本、导航与锚点、分卷、页面与版心、文本层、字体、排版、交互），手稿侧补「语篇形态与版面预算」。旧报告把三十多个键平铺成一张表，读的人分不清「密度」「文本层」「排版」。
- `lib/metrics.py` 新增可度量的维度：表格数/列数不齐、代码块宽度预算（`ascii_max_cols` 列，中文两列）、重复句、提示块与行内代码、HTML 锚点重复/失效内部链接/侧栏条目/目录页码/可达性、EPUB 分卷与单 h1 校验、PDF 汉字间插空格比/空白页/链接注解/大纲层级/字体对象。
- PDF 排版读数（正文字号、行距、每页行数、每行字符、文本宽度）统一到 `lib/pdf_layout.py`，由 `render/pdf_metrics.py` 与比对报告共用；同一条判据不再写两份。

## 归档

- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — v0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — v0.2（2026-11-27 发布）
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — v0.3（2026-11-30 发布）
