# 图的生成侧：实施计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的分步实施与验收；设计与取舍见同目录 `design.md`

状态：已完成（`plan-53`；验收见 `docs/managements/plan.md` 的已完成表）

## 动作

1. `--regenerate` 写围栏正文前按源码校验点名的成员：不存在的名字拒写该图并报出名字（与
   `audit/figure_members.py` 共用同一份词表，不另造判据）。
2. 生成器自己写第一行的声明：能渲染出声明区间的写 `源：<file>:<start>-<end>`，跨类的写
   `示意：<一句话>`；人写的这两行被生成器覆盖。
3. 声明行按 `ascii_max_cols` 折行或压缩后再落盘。
4. 插入/删除图后自动重编号并同步全书的 `图 N-M` 引用（由 `manuscript/renumber_figures.py`
   作为被调用的库承担，不只是脚本）。

## 验收

- 对一棵改过的源码树重生成图，产出的围栏里不存在树中没有的成员名（用例构造一个「编出来的方法」，
  生成器拒写）。
- 重生成的图 100% 自带声明行，且没有一张跨类示意图挂着 `源：`（`audit/figure_facts.py` 的
  `UNRELATED_RANGE` 在重生成后的书上为 0）。
- 任一张图的围栏内每一行都 ≤ `ascii_max_cols`。
- 删除一张图后重生成，全书无悬空引用；重编号后 `structure` 与 `content_contract` 均绿。
