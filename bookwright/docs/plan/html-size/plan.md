# HTML 体积压缩实施计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**分档动作与验收**，设计理由与量级估算见同目录的 `design.md`。

## 1. 各档的状态与动作

| 档 | 动作 | 状态与通过条件 |
| --- | --- | --- |
| A | `render/to_html.py`：图片改内联 `<svg>` | **否决**：焊接放弃、PDF +39%（`design.md` §2.6） |
| B | `lib/svgfigures.py`：去 `<desc>`、坐标 1 位小数、合并空白 | 采用：资产缩 20–40%；逐像素比对无差 |
| C | 共享 `font-family`/`font-size`/`fill` | **无收益**：已在根 `<g>` 上（`design.md` §2.7） |
| D | 按行合并 `<text>` | **不成立**：空格 0.6021 em vs CJK 1.0 em，合并即错位（`design.md` §2.8） |
| E | `[render] html_assets` 开关（默认 `inline`） | 待做：`external` 时 HTML 近无图，单文件离线特性让位，需在手册写明 |

## 2. 结构生成与重画（下一步）

`svgfigures.classify_shape()` 分 `tree | layered | flow | free`，前三类由 `structural_from_text()` 直接生成结构图，
`free` 回落逐字矢量化；`diagram_assets.py --plan` 按 `B = V − (K + k·E)` 排序输出候选，
`--apply-auto` 只处理 `B > 0` 且可脚本化的图。阈值来自本书分布（`p75(L)`、`p75(W)`）与每批预算，不写死。

## 3. 基准与记账

基准：`ch1-2` 的 32 张。每档提交附三项读数：HTML 字节、标准版与印刷版页数、EPUB 字节；
`stability` 的形状重记与档号写进同一条提交说明。任一档让显示变化，回退该档并记台账。
