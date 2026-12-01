# 四章的读者侧洼地：实施计划

> **状态：未开始**

## 1. 前提

- 度量在 `lib/reader.py`，判据在 `audit/comprehension.py`（三项下限 + 每章棘轮）。
- 逐章读数用 `python audit/comprehension.py --json` 取；坐标密度用 `lib/metrics.py`。

## 2. 阶段

1. 先量后改：导出四章每个小节的「首句是否结论」「坐标数」，排出前 10 个最差小节。
2. 按小节改：补结论句、换主语、补坐标；每改完一章跑一次 `comprehension.py --check` 与该章的 `source_refs`。
3. 全部改完后重记 `data/baselines/comprehension.json`（棘轮只升）。

## 3. 通过条件

- 四章首句结论率 ≥ 全书均值，坐标密度 ≥ 6/千行。
- `comprehension.py --check`、`source_refs.py`、`content_depth.py` 全绿，基线只升不降。
