# 图的内容保真

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；读数见同目录的 `design.md`

- **动作**：生成即写 `源：file:start-end` 与 `省略：`；历史图逐章补，补完开 `--require-provenance`
- **验收**：补齐章节判绿；新图 100% 自带出处

**现状**：生成路径与 `--regenerate` 都会写 `源：`；`manuscript/figure_provenance.py` 提供
`--report`/`--propose`/`--apply`，只写唯一候选，多候选（32 张）与无候选（418 张）留给人。
按章收紧由 `book.toml [figures].provenance_required` 控制，`figure_facts --require-provenance`
只判这些章。全书候选仅 42 张：图注与导语里出现坐标的图是少数，历史图的出处基本无法从邻近散文反推。
