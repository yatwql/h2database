# 图的内容保真

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；读数见同目录的 `design.md`，逐图分类见同目录的 `README.md`

## 现状

生成路径与 `--regenerate` 都会写 `源：`。带出处的图 48 张、声明为示意的 456 张、未标注 0；
`manuscript/figure_provenance.py --propose` 报候选 9 · 多候选 0 · 无候选 483，`--apply` 只写唯一候选；
`audit/figure_members.py --wide --gate` 绿。按章收紧由 `book.toml [figures].provenance_required`
控制，`figure_facts --require-provenance` 只判列出的章，清单为空时没有章被判。

## 动作

- 生成即写声明：能渲染出声明区间的写 `源：<file>:<start>-<end>`，跨类的写 `示意：`，删减处写 `省略：`。
- 历史图的出处逐章对照源码补，补完的章加进 `provenance_required`。

## 验收

- 列进 `provenance_required` 的章在 `figure_facts --require-provenance` 下判绿；
- 新图 100% 自带 `源：` 或 `示意：`，没有一张跨类示意图挂着 `源：`；
- `figure_members --wide --gate` 保持绿。

## 阻塞

逐图读源码补出处的前提是图本身忠实。`appendix-a` 的 18 张里 12 张无法给出可信区间，
其中若干图的字段名与方法名在树里根本不存在。因此出处补齐只发生在已核过点名的图上，
先由 `audit/figure_members.py` 分出「画的不是本树 API 的示意/示例」与「画错了的图」，
后者按源重画之后再补出处。剩余图在正文里没有可推的坐标——出处补齐不是文本挖掘能做的，
按 `rf-245` 记录在案。
