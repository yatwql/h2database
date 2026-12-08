# 源码树的内容身份：动作与验收

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；论证与取法见同目录的 `design.md`
> **状态：待排期**——只有设计与台账（`plan-52`）；代码、配置与 `source-inventory.json` 均未改动

## 1. 动作

1. `ingest/digest.py` 在 `source-inventory.json` 里写 `source_digest`：该次读到的文件按
   `路径:大小:内容哈希` 排序后取 sha256，截前 8 位，与 git 无关。
2. `lib/_source_state.py` 的「源码是否变化」改以 `source_digest` 为准；不再靠比较两份 inventory
   里被 digest 记录的那几个字段。
3. `status` 与台账里成段的读数统一带戳 `source=<版本>@<digest 前 8 位>`；树另有 git 仓时把短号
   作为附注追加（`git:<短号>`），只供人肉对照。

## 2. 验收

- 无 git 的普通目录下改一个被分析的 `.java` 文件：`status` 与下一次 digest 的读数带出不同的
  `source_digest`；不改文件时两次 digest 的 `source_digest` 相同。
- `version_consistency` 认这枚戳，缺戳只报告、不判红。
- 有一份用例钉住「声明版本不变但内容变了」这个组合。
