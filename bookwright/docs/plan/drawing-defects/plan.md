# 绘图瑕疵：判据与动作

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；读数见同目录的 `design.md`

- **动作**：逐文件按结构判据修 box-drawing 闭合；修复器由整幅图裁决边，宁可留一条错的边，
  也不为压低计数把对齐的框改歪
- **验收**：`readability` 退出码 0，`accepted` 不超过 `books/<书标识>/baselines/readability.json`
  的记录（只减不增）；`BOX-DRAWING CLOSURE` 之外不新增警告
