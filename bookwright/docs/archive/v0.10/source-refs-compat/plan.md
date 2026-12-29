# source_refs 严格判据兼容重实现（plan-122）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**source_refs 严格判据兼容重实现**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：已完成**

## 现状

为保 H2 存量书 p1 通过，source_refs 的根相对路径精确匹配、歧义/成员声明严格判据及新测试被回退；当前提交仍是旧语义，无法稳定报告/阻止新缺陷。

## 动作

在兼容存量书的方案下重实现根相对路径精确解析、mod.rs/重复基名处理、MemberClaim/SymbolClaim 校验、--json ambiguous/missing 字段与可配置失败级别；为 H2 建合法基线或修复过期引用，补新旧测试与基准。

## 验收

新判据单测通过；caddy 重复基名/H2 存量书 gate 行为明确且 p1 绿；SkyWalking/所有语料 source_refs 有效引用无未解释歧义或偏移；报告字段稳定。

## 事实位

`docs/archive/v0.10/source-refs-compat/`。

## 证据

- `audit/source_refs.py`：解析带路径引用（`path/File.ext:line`），优先根相对精确匹配，其次唯一路径后缀匹配；重复基名/`mod.rs` 返回 `AMBIGUOUS`；`SymbolClaim` 使用全词边界（`optimize` 不再被 `optimizeInList` 误判）；`MemberClaim`/`SymbolClaim` 校验保留。
- `--json` 新增 `ambiguous`、`ambiguous_new`、`ambiguous_names`、`failure_level`、`failures`；`--failure-level advisory|normal|strict` 控制失败级别，`--strict-symbols` 兼容旧别名；基线支持 `ambiguous` 白名单并保留。
- H2 存量书：修复 1 处过期坐标（`ConditionIn.java:237→72` 并改为真实 `createIndexConditions()`），5 处历史符号漂移与 `DataType`/`FileStore` 歧义记入合法基线；H2 `source_refs --json` normal 通过（816 refs、0 missing、0 offset、0 new drift、14 known ambiguity），`book_benchmark` 11/11 门禁通过。
- 回归：`test_source_refs.py`、`test_audit_source_refs_{helpers,branches,report}.py` 57 项通过。
