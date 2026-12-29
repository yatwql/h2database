# 多语言适配器能力矩阵与注册表治理实施计划

> **状态：已完成**——能力矩阵登记在每个适配器的 `Capabilities` 声明中，测试按注册表自动发现并核对夹具实测；`digest`、文档与共享测试无语言特判，架构门禁的布局目录名从配置派生。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**多语言适配器能力矩阵与注册表治理**的动作与验收。

---

## 1. 现状

各适配器能力参差（包/可见性/依赖/失败/不变量/调用/文档），目前没有按语言的可见能力矩阵。

## 2. 动作

登记每语言能力矩阵并在测试按矩阵断言；注册表继续作为唯一语言入口，digest/文档/测试不出现语言特判。

## 3. 验收

能力矩阵与实测一致，新增语言只改配置与适配器即可被测试发现并纳入断言；架构门禁不出现语言硬编码。

## 4. 结果

- 能力矩阵登记在 `ingest/languages/_base.py` 的 `Capabilities`（七个维度：包/可见性/依赖/失败 mode/不变量 kind/调用/文档域），六个适配器各自声明一行；`ingest/languages/__init__.py` 的 `capability_matrix()` 从注册表汇总，注册缺矩阵的语言即报错。
- 矩阵与实测核对在 `test_language_fact_contract.py`：按黄金夹具的 `language` 元数据分组，逐语言核对包来源探针、两值可见性、依赖、failure modes、invariant kinds、调用路径与文档摘要域；新增语言只需配置后缀、适配器声明 `Capabilities` 与夹具/黄金，即自动纳入断言。
- 共享测试按注册表与黄金元数据驱动，删除语言特判表：`test_language_fact_contract.py` 的 `FACT_CONTRACT_MATRIX`、`test_language_inventory_golden.py` 的 `expected_failures`/`expected_paths`、`test_languages.py` 的语言与夹具清单、`test_scenarios_matrix.py` 的语言矩阵均改为注册表/配置/黄金派生。
- 夹具补齐矩阵证据：Java/Kotlin/Python/Rust 迷你夹具各含一个非公开单元，Go 迷你夹具含一条跨类型调用链；`digest.py` 文档示例改为语言占位符，流水线与架构门禁不得出现语言字面量由测试守卫。
- 架构门禁 `audit/check_architecture.py` 的布局目录名改由打包后缀表语言名与通用布局目录派生（`layout_root_names()`），不再写死语言名。
- 能力矩阵结果与 M5 多语言矩阵对齐，见 `docs/plan/general-pipeline/plan.md` 的 M5 现状。

| 语言 | 包 | 可见性 | 依赖 | 失败 mode | 不变量 kind | 调用 | 文档 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| java | declared | modifier | imports | throw, throws | assert, comment | 有 | module, unit |
| kotlin | declared | modifier | imports | throw | assert, comment | 有 | module, unit |
| python | directory | naming | imports | raise | assert, comment | 有 | module, unit |
| rust | directory | modifier | use | panic | assert, comment | 有 | module, unit |
| go | directory | naming | imports | panic | comment | 有 | module, unit |
| c | directory | header | includes | error | assert, comment | 有 | module, unit |
