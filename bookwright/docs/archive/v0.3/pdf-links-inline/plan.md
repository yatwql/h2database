# 目录链接合进渲染：实施计划

> **状态：未开始**

## 1. 前提

- `step to_pdf (68.61s)`、`step pdf_toc_links (17.43s)`、`step verify_pdf (3.88s)` 的实测见日志。
- 链接逻辑在 `render/pdf_toc_links.py`；`audit/pdf_invariants.py` 判大纲条目与前 N 级标题数相等。

## 2. 阶段

1. 把链接步骤的主流程抽成可调用函数，由 `to_pdf` 在末尾调用（同一进程，不再起子进程）。
2. `make.py` 的 deliver 步骤表相应合并；`verify_pdf` 保持独立。
3. 验收用现有判据：`pdf_invariants.py`、`verify_pdf.py`、`epub_diff.py` 全绿，大纲条目数不变。

## 3. 通过条件

- 交付档总时长下降（目标：`to_pdf` 之后的链接开销 ≤ 5s），且 PDF 的 `outline`、`toc_links` 计数不降。
- 失败信息仍能区分渲染失败与链接失败。
