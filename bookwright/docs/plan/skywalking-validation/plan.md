# SkyWalking 大型 Java 语料复验（plan-120）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**SkyWalking 大型 Java 语料复验**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：待办**

## 现状

本地 SkyWalking 压力语料（不入库）已登记为压测语料，探测读数：64 章、35,400 非空行、覆盖 100%、`book_score` 100；完整两次基准与质量复核尚未执行。

## 动作

按确定性协议对 SkyWalking 跑两次独立基准，确认 source_refs/其他门禁、覆盖率、得分、耗时/内存、64 章内容体积与质量读数；记录报告与缺口。

## 验收

两次 metrics 一致、门禁全过、无超时/崩溃、覆盖 100%、source_refs 引用零缺失/偏移/歧义（或说明合法基线）、报告与缺口写入 quality-benchmark plan。

## 事实位

`docs/plan/skywalking-validation/`。
