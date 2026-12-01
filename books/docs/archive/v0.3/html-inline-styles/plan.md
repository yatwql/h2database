# HTML 内联样式下沉：实施计划

> **状态：未开始**

## 1. 前提

- 生成器在 `render/to_html.py`；样式表在 `render/html_shell.py`。
- `lib/metrics.py` 已统计 `inline_styles` 与 `css_bytes`，`audit/structure.py` 校验样式钩子。

## 2. 阶段

1. 统计当前内联样式的分布（按元素种类计数），挑占比最高的三类。
2. 逐类下沉：先加样式表规则，再改生成器，跑 `structure.py` 与 `metrics` 对比 `inline_styles`。
3. 三件套回归：页数、字号、栏宽不变；HTML 体积应下降。

## 3. 通过条件

- `inline_styles` 比现状减少 ≥ 80%，`css_bytes` 增长 < 2 KB。
- 页数、字号、栏宽、目录条目数不变；`make.py check` 与 `deliver` 全绿。
