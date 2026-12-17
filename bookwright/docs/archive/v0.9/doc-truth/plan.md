# 同一事实只留一处 · 计划

> 状态：已完成（叙述已落地；`gate_trace` 已判档位→步骤集合）。

1. 档位与步骤：`testplan.md`／`requirements.md`／`technical.md`／`CLAUDE.md` 对「提交档跑什么」的说法统一到 `check_runner.MODES`，其余只留引用。
2. 章末结构：清单以书的 `[sections] per_chapter` 声明为准（`structure.py` 判齐备），名字取语言包 `sections`，先后由 `audit/exercises.py` 判；`how-to-write.md` 与 `content-standard.md` 不复述段清单。`data/templates/templates.toml` 只存通稿段落，不编码这一组。
3. `deliver` 步骤序列：以 `make.py` 的 `STEPS` 表为准，手册不再自列清单。
4. `gate_trace` 判档位→步骤集合：`MODES` 里每个档位的步骤都真的能跑；testplan §1 点名的档位存在，给某档列出的步骤集合等于 `MODES` 给那一档的（「门禁表与 `make.py` 步骤名一一对应」是另一半）。档位之间不判包含——`p0` 不是 `p1` 的子集、`quick` 是并集。
5. 归档口径（`0.9` 既「已归档」又 `TOOL_VERSION = 0.9-dev`）：不是叙述问题而是措辞与缺用例，已移到问题台账 `rf-371`，不在本计划内解决。
