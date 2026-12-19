# SkyWalking 大型 Java 语料复验（plan-120）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**SkyWalking 大型 Java 语料复验**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：待办**

## 现状

data/tmp/skywalking 已登记 plan-118 压力语料与探测读数，但探测报告来自 source_refs 成员声明修复前版本，9/10 门禁且有崩溃记录；未完成修复后完整复跑与质量复核。

## 动作

修复后按确定性协议对 SkyWalking 跑两次独立基准，确认 source_refs/其他门禁、覆盖率、得分、耗时/内存、64 章内容体积与质量读数；记录报告与缺口。

## 验收

两次 metrics 一致、门禁全过、无超时/崩溃、覆盖 100%、source_refs 引用零缺失/偏移/歧义（或说明合法基线）、报告与缺口写入 quality-benchmark plan。

## 事实位

`docs/plan/skywalking-validation/`。
