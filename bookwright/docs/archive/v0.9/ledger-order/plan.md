# 台账已完成行按完成先后追加到表尾

> 状态：待办。台账见 `docs/managements/plan.md` 的该项。

1. `plan.md` 与 `review-findings.md` 写明已完成／已修复行只追加到表尾、归档按原序搬移。
2. `audit/plan_coverage.py` 按 `HEAD` 比对已完成／已修复表的行序：重排与中插判红，移除与尾追加放行。
3. 用例覆盖尾追加、移除、重排、中插与 git 不可用的分支。
4. `testplan.md`、`technical.md` 与 `scripts-and-reference.md` 的判据描述同步。
