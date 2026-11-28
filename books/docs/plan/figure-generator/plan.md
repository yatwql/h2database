# 图例生成器：实施

1. 复用 `ingest/factblocks.py` 的确定性输出与人话模板，新增 `structure-graph`、`call-chain`、`compare-table` 三类。
2. 图注由脚本给事实位（文件:行号），LLM 只改措辞；图注长度仍受 `captions` 判据约束。
3. 生成后跑 `figure_clusters` 与 `readability` 自检，不通过则不写盘。
4. 用例：同输入两次输出哈希相同；缺桥接句时拒绝写盘。

## 验收
新增图 100% 被正文引用且有桥接句；`make.py build` 幂等（HTML 哈希不变）。

## 回退
生成器是独立步骤，未接入即不影响现有手稿。
