# 同一事实只留一处 · 计划

> 状态：进行中（叙述部分已落地；`gate_trace` 还差一条判据：档位→步骤集合）。

1. 档位与步骤：`testplan.md`／`requirements.md`／`technical.md`／`CLAUDE.md` 对「提交档跑什么」的说法统一到 `check_runner.MODES`，其余只留引用。
2. 章末结构：清单以书的 `[sections] per_chapter` 声明为准（`structure.py` 判齐备），名字取语言包 `sections`，先后由 `audit/exercises.py` 判；`how-to-write.md` 与 `content-standard.md` 不复述段清单。`data/templates/templates.toml` 只存通稿段落，不编码这一组。
3. `deliver` 步骤序列：以 `make.py` 的 `STEPS` 表为准，手册不再自列清单。
4. 补 `gate_trace`：档位→步骤集合比对（「门禁表与 `make.py` 步骤名一一对应」已落地）。
5. 归档口径（`0.9` 既「已归档」又 `TOOL_VERSION = 0.9-dev`）：不是叙述问题而是措辞与缺用例，已移到问题台账 `rf-371`，不在本计划内解决。
