# LLM 交叉评审：实施

1. 场景沿用 `routing.scenario.review`；输入为单章 Markdown + 该章门禁判红项。
2. 输出 findings（`kind`/`section`/`quote`/`evidence`/`suggestion`），先落 `data/tmp/llm/review/<章>.json`。
3. `scorecard.py` 增加「语义评审」维度（不计级别），`review_packet.py` 汇入交集项。
4. 用例：缺事实位的 finding 被丢弃；同一输入两次运行结论一致（幂等）。

## 验收
交集为空或每条有解释；评审不改变任何门禁的退出码。

## 回退
删除视图与提案文件即可，不触及判据。
