# 表达层判据：实施

1. 在 `audit/comprehension.py` 增加判定模式（默认只报数），阈值读 `[comprehension]`。
2. 基线落在 `data/baselines/`（plan-22 建立），`--update-baseline` 记账，判据与 `evidence` 同构。
3. `make.py` 增加步骤（verify 组），级别 P2，先 warn 后 blocking。
4. 用例：删掉某节解释句 / 图注引用 → 判红并点名到节；补回 → 绿。

## 验收
本书基线记录后判据稳定；故意制造三类缺失，门禁各自点名到节。

## 回退
阈值改回 0 即退化为只报数，不改代码。
