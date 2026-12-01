# HTML 内联样式下沉：迭代设计

> **状态：未开始**
>
> 定位：`inline_styles` 1236 → 1975（+60%），而 `css_bytes` 只涨了 7%。

## 1. 问题

表格、提示块、目录页的样式越来越多地写在元素上。它带来两个后果：产物里结构与表现耦合
（改配色要改生成器）、以及每张表重复一遍同样的属性，HTML 体积与解析开销都在涨。

## 2. 目标与非目标

**目标**：正文与表格不再携带 `style=`，样式进 `html_shell` 的样式表；`inline_styles` 降到接近 0。
**非目标**：不改视觉结果——下沉前后的截图与字号、行高、边距必须一致。

## 3. 形态

| 现状 | 下沉后 |
| --- | --- |
| `<th style="text-align:left">` | `table.doc th { text-align: left }` |
| `<div style="max-width:720px;margin:0 auto">` | `.toc-page-wrap` |
| 提示块的背景/边框内联 | `.callout` 与 `.callout-<kind>` |

## 4. 取舍

样式表会变长，但只有一份；而且它已经是单一来源（`html_shell.style()`），改动不会散落。
视觉回归用「构建哈希 + 页数 + 字号」三件套验收。
