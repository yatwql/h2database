# 同一事实只留一处

> 设计要点。范围、验收与事实位在 `docs/managements/plan.md` 的对应条目。

## 目标

同一件事（档位跑什么、章末有哪几段、`deliver` 的步骤序列）在管理文档与用户手册里
只写一处，其余指过去。

## 为什么

文档核对里 P1 一类全是同一个形状：一条事实被复述 3–5 遍（`CLAUDE.md`／`configuration.md`／
`technical.md`／`testplan.md`／`requirements.md`／`docs/manuals/*`），改代码时只改一处，其余留着旧的。
现有判据只机检符号（路径、配置键、脚本名），机检不了「关于行为的叙述」，所以复述漂移没人拦。

## 做法

1. 每条事实先定**权威位**：档位清单以 `check_runner.MODES` 为准、门禁级别以 `testplan.md` §2 为准、
   步骤序列以 `make.py` 的步骤表为准。（归档口径已移进 `review-findings.md` 的 H1 表，不在本项内。）
2. 其余文档把那句话改成引用（「见 X」），不复述清单。
3. 能机检的部分补判据：两项都由 `audit/gate_trace.py` 判——「门禁表与 `make.py` 步骤名一一对应」，
   以及「档位→步骤集合」（`MODES` 的每个档位跑的都是真能跑的步骤；testplan §1 所述与 `MODES` 一致）；
   「阈值名与值一致」不在本项内，它是 `review-findings.md` H1 表里「手册里的阈值是手写的数字」那一条的验收。

## 边界

- 只改叙述，不动判据语义；判据自身的取值仍只在 `data/config/` 与 `baselines/`。
- 一次只改一类事实，改完跑 `doc_drift`／`traces`／`gate_trace`。
