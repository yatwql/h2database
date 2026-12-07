# 图的重生成：两种形态共用一套流水线

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**动作与验收**，设计与现状见同目录 `design.md`。

## 1. 动作

| 步 | 动作 | 通过条件 |
| --- | --- | --- |
| 1 | `lib/_mdfigures.py` 抽出 `owned_fence(caption)`：只按图注判定所属围栏，不依赖图片行；SVG 资产与 ASCII 围栏共用 | 单测：无图片行时也能取到围栏 |
| 2 | 新增 `--regenerate [--target] [--form svg\|ascii]`：SVG 侧重写资产，ASCII 侧重写围栏正文（含 `源：` 与 `省略：` 行），汇总「写 N / 跳过 M（原因）」 | 一条命令重写 360 张 |
| 3 | 写完后自带 `--check` 对账 | 不一致即非零退出 |
| 4 | 与状态机对齐：跳过 `code-fence` / `table-figure` | 报告里这两类只出现为跳过 |

## 2. 验收

`svgfigures` 或 ascii 渲染器的任一常量改动后，`--regenerate` 一次成功：SVG 侧 `--check` 与
`--contrast` 全绿，ASCII 侧 `--check` 绿且重写后出处标记齐全；两种形态都在 10 秒内完成，跳过项带原因。
