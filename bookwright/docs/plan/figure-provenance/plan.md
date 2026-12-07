# 图的内容保真

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；读数见同目录的 `design.md`

- **动作**：生成即写 `源：file:start-end` 与 `省略：`；历史图逐章补，补完开 `--require-provenance`
- **验收**：补齐章节判绿；新图 100% 自带出处

**现状**：生成路径与 `--regenerate` 都会写 `源：`。全书 496 张图里 4 张有出处、492 张没有；
`manuscript/figure_provenance.py --propose` 报候选 9 · 多候选 0 · 无候选 483，`--apply` 只写唯一
候选。候选只从图注、图注上方那一段、图注与围栏之间的导语三处读，所在 `###` 小节不读——小节里
别的句子的坐标是别的图的（规则与读数见 `design.md`）。按章收紧由 `book.toml
[figures].provenance_required` 控制，`figure_facts --require-provenance` 只判列出的章，清单为空
时没有章被判。历史图几乎不出自邻近散文，所以补齐这件事的主体是逐章对照源码写，不是文本挖掘。

**阻塞**：逐图读源码补出处的前提是图本身忠实。`appendix-a` 试点 18 张里 12 张无法给出可信
区间，其中若干图的字段名与方法名在树里根本不存在（`rf-245`）。因此出处补齐暂停在已核过的
图上（`appendix-a` 6 张、`ch7` 4 张），先由 `audit/figure_members.py` 分出「画的不是本树
API 的示意/示例」与「画错了的图」，后者重画之后再补出处。
