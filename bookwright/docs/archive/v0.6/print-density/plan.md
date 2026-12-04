# 印刷版密度：分档与验收

## 阶段一：取数（不改默认）

1. 用当前默认跑一次 `make.py print --only print_pdf`，记 页数／字节／正文 pt／行距系数。
2. 把 `layout_print_lead_target` 收紧一档（例如 0.4 → 0.32）再跑一次，记同样的四个数。
3. 把 `layout_print_chars_per_line` 放宽一档（22 → 24）再跑一次，记同样的四个数。

每轮都要跑 `verify_pdf --print --require-toc-links`，`DENSITY` 与 `CODE_LEAD` 必须绿。

## 阶段二：选档并写回

- 在 `technical.md` 的版式表里写上所选档的四个数字与否决另外两档的理由（一句）。
- `data/config/base.json [toolchain]` 只写与打包默认不同的键。

## 验收

- 版式表里有这一档的 页数／正文 pt／行距系数／每页行数，以及选择理由。
- `stability` 的印刷版五项（pages／bytes／lines／prose_pt／pitch）与所选档一致。
- `verify_pdf --print --require-toc-links` 绿；`make.py check` 全绿。

## 回退

所选档写在 `base.json`，回退就是删掉那几个键，回到打包默认档。
