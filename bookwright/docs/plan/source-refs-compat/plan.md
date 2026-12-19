# source_refs 严格判据兼容重实现（plan-122）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**source_refs 严格判据兼容重实现**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：待办**

## 现状

为保 H2 存量书 p1 通过，source_refs 的根相对路径精确匹配、歧义/成员声明严格判据及新测试被回退；当前提交仍是旧语义，无法稳定报告/阻止新缺陷。

## 动作

在兼容存量书的方案下重实现根相对路径精确解析、mod.rs/重复基名处理、MemberClaim/SymbolClaim 校验、--json ambiguous/missing 字段与可配置失败级别；为 H2 建合法基线或修复过期引用，补新旧测试与基准。

## 验收

新判据单测通过；caddy 重复基名/H2 存量书 gate 行为明确且 p1 绿；SkyWalking/所有语料 source_refs 有效引用无未解释歧义或偏移；报告字段稳定。

## 事实位

`docs/plan/source-refs-compat/`。
