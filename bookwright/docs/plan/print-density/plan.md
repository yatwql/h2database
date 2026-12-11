# 印刷版自适应：实施计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；设计取舍见同目录的 `design.md`，台账条目是 `plan-59`

## 现状

标准版有四个 part 被整章缩小（第 7 章 0.667、第 6 章 0.780、第 2 章 0.772、附录 A 0.790），约 307 页；
`pdf_part_scale` 只报整章缩放值，不说是哪一块触发的。

## 动作

1. `audit/pdf_part_scale.py`：低于下限的 part 里，用 `lib/layout.print_text_fit_overflows` 列出仍超宽的块（首行文本 + 比例）。
2. 表格：允许单元格内断行并把列宽按内容重新分配。
3. 清单：在栏宽处硬折行、行首标续行、保留坐标；框图不折行，改为重画得更窄。
4. 都到顶仍缩整章时，读数写明「因哪一块」。

## 验收

- 每个低于下限的 part 都点名至少一个触发块，或写明「块级适配已到顶」；
- 四章处置后被整章缩小的页数较现状下降，`state/pdf-part-scale.json` 的棘轮随之收紧；
- `verify_pdf --print` 的 `DENSITY`／`CODE_LEAD`／`PAGES` 仍绿；`check.sh p1` 绿。
