# 图片资产批量重生成实施计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**动作与验收**，设计与现状见同目录 `design.md`。

## 1. 动作

| 步 | 动作 | 通过条件 |
| --- | --- | --- |
| 1 | `diagram_assets.py` 抽出 `owned_fence(caption)`：不论图片行是否存在，都能定位该图注的围栏 | 单测：无图片行时也能取到围栏 |
| 2 | 新增 `--regenerate [--target]`：遍历图注、写资产、汇总「写 N / 跳过 M（原因）」 | 一条命令重写 360 张 |
| 3 | 写完后自带 `--check` 对账 | 不一致即非零退出 |
| 4 | 与状态机对齐：跳过 `code-fence` / `table-figure` | 报告里这两类只出现为跳过 |

## 2. 验收

`svgfigures` 的任一常量改动后，`--regenerate` 一次成功、`--check` 与 `--contrast` 全绿；
批量耗时 < 10 秒；跳过项带原因。
