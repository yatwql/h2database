# 语言适配器词法边界补齐实施计划

> **状态：已完成**——Java 文本块、Kotlin 嵌套块注释、C 续行扫描与 Rust 原始字符串/属性文档边界、Python `tokenize` 注释/字符串边界均已覆盖并带回归测试。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**语言适配器词法边界补齐**的动作与验收。

## 当前结论

`_syntax.LexicalSpec` 提供字符串、多行字面量、嵌套块注释、续行注释与语言自定义 `literal_end`；Rust `_rust_literal_end` 覆盖原始字符串 `r#""#`/字节串与字符/生命周期边界，`_item_doc` 跳过属性读取文档；Python `_rule_comments` 使用 `tokenize` 只认真实注释 token，字符串内 `#` 不误判。逐语言词法边界均有正反例测试与黄金夹具。

## 验收

词法边界单测通过；Java 真实树 digest 保持稳定；相关语言/黄金测试绿。
