# 语言无关调用边与符号解析模型实施计划

> **状态：待办**——`_base.resolve_paths` 与 `_method_index` 目前把调用写成 `Type.method` 并只索引类方法，Go/C 的调用因此留空。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**语言无关调用边与符号解析模型**的动作与验收。

---

## 1. 现状

`_base.resolve_paths` 与 `_method_index` 目前把调用写成 `Type.method` 并只索引类方法，Go/C 的调用因此留空。

## 2. 动作

在 `_base` 定义语言无关的符号表与调用边契约（适配器声明符号与边）；`resolve_paths` 按符号解析，支持自由函数、接收者方法、模块函数；Go/C 适配器补 calls 提取并接入路径块。

## 3. 验收

六语言适配器均能产出非空或明确留空的 calls；Java 现有输出与真实树 digest 逐字节不变（除版本字段）；路径块按统一模型解析且有正反例测试。
