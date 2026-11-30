# LLM 起草器：实施

1. `core/apply_proposal.py`：读补丁 → 校验三道闸 → 写盘或拒绝（拒绝要给出哪一闸没过）。
2. 场景路由沿用 `routing.scenario.chapter-draft`，新增 `paragraph-draft` 指向同一 provider，强度可单独配。
3. 账本：每次调用写 `data/state/llm-ledger.jsonl`（已有），成本上限读 `llm_settings.daily_cost_limit`。
4. 用例：无事实位的提案被拒；超字数的提案被拒；合规提案落盘后门禁通过。

## 验收
一份候选补丁通过全部门禁，且 `make.py compare` 的证据密度不降。

## 回退
提案目录在 `data/tmp/`，删除即回退；手稿由 git 兜底。
