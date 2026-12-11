# 补 ch9 的证据洼地：实施计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：本主题的动作与验收；台账条目是 `plan-61`，判据侧的缺口在 `rf-327`、实现指针的错处在 `rf-328`

## 现状

`plan-60` 拆分之后，`ch9-persistence-engine.md` 是全书证据最薄的一章：符号 0.582／千字符、
坐标 0.227／千字符，次低的 ch8 是 0.872；拆分前的合并章是 0.752。为此
`data/config/style.json` 的 `min_symbols_per_1000_chars` 由 0.65 降到 0.55。

薄的原因不是缺代码——ch9 有 76% 的行在围栏里——而是缺「讲」：9.2（26,380 字符、1 处行号）、
9.4（14,340 字符、0 处）、9.5（16,655 字符、1 处）、9.6（11,959 字符、0 处）、9.7（23,119
字符、3 处）五节的代码块之间，没有一句话把字节、位域、阈值说清并指回源码。

同一次拆分还留下一处：导读与拆分前的合并章逐字相同，路线图只点到 9.6，漏掉 9.7 与 9.8
（合计约 730 行），末句「10.8 从 ACID 视角总结」在拆后已属第 10 章。

## 动作

1. 逐节补一段讲解，每条事实先在 `../h2/src/main` 里核过行号再写：
   - 9.2：`type` 字节的位域、`check` 挡的是「读错位置」而不是介质损坏、`pageLength` 与
     `check` 由 `getPagePosition()` 回填、64 位页指针按位拼装、落盘前的 CAS；
   - 9.4：undo log 就是 MVStore 的普通 map、名字里的状态位、提交标记写在最后一条记录上；
   - 9.5：两条保存阈值各管什么、后台线程真正的入口与醒来周期、紧缩预算的忙闲两档；
   - 9.6：两份 header 各占一个 4 KB 块与属性表、变长整数编码；
   - 9.7：干净与否决定走快路还是慢路、`readStoreHeader()` 的单文件实现归 `RandomAccessStore`。
2. 导读按 `docs/manuals/how-to-write.md` §7 重写：路线图覆盖 9.1–9.12，跨章指路写成
   「详见第X章《…》＋节号」，`章节要点` 保持基线里的 5 条（`editorial` 的棘轮只许升）。
3. 达标后把 `min_symbols_per_1000_chars` 改回 0.65，用 `code_density.py --update-baseline`
   重记 `baselines/code-density.json`，不手写数字。

## 验收

- ch9 的符号 ≥0.70／千字符、坐标 ≥0.30／千字符（留余量，不卡着 0.65 写）；
- `min_symbols_per_1000_chars = 0.65` 且全书无章低于它（改后最低仍是 ch9 的 0.751，次低 ch8 0.872）；
- ch9 长句比不高于改前的 29.0%（改后 24.9%）；
- `evidence`、`code_density`、`readability`、`comprehension --check`、`claims`、`structure`、
  `content_contract --strict` 全绿；`prose_quality` 只剩书级的「未达目标」一条。

## 前置

无。

## 事实位

- 手稿：`books/<书标识>/manuscript/ch9-persistence-engine.md`
- 判据：`data/config/style.json` 的 `[evidence]`；每章下限 `books/<书标识>/baselines/code-density.json`
- 测量：`src/python/audit/evidence.py`、`src/python/audit/code_density.py`
