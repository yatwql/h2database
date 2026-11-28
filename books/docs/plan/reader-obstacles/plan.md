# 读者障碍清单：实施

1. `audit/comprehension.py`：六项指标 + 每章 top-3；`--json`、`--target`；只读，不进 `make.py check`。
2. 形状全部取自 `lib/_mdutil`（图注、坐标、围栏），章节从 H1 切分，不写死书名与章号。
3. 词表与阈值先留空（默认 0 = 只报数），交给「表达层判据」定基线。
4. 用例：小样 Markdown 上逐个指标可复算；top-3 排序稳定。

## 验收
单章 < 2 秒；报告点名的弱项与 `evidence`/`content_depth`/`figure_clusters` 判红项一致。

## 回退
报告类工具，删掉脚本与一行 `make.py` 登记即可，不影响任何判据。
