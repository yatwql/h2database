# LLM 起草器：设计

**目标**：让 LLM 只改判红段落，产物是提案；脚本复核后才落稿。

## 通道

    audit/comprehension.py --json  ──►  判红元素清单
                                        │
    LLM（scene: paragraph-draft）  ──►  data/tmp/llm/<章>/<段>.patch
                                        │
    core/apply_proposal.py  ──►  契约 + 事实位 + 复测 ──► 落稿 / 拒绝

## 三道闸

1. **契约**：`[llm_tasks]` 的字数区间、单段、数字白名单（`_llm_contract.py` 已实现）。
2. **事实位**：提案必须引用至少一处坐标或符号，否则拒绝（无据改写比不改更糟）。
3. **复测**：落稿前跑一次 `make.py compare` 与相关门禁，指标不降才写盘；否则保留提案与原因。

## 边界

只允许改「判红元素」与 `[llm_tasks]` 登记的段落类型（导读、小结、误区解释、桥接句）；
已过基线的事实型内容冻结，提案直接拒绝。
