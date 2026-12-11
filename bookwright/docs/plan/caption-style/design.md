# 图注动词化：一条图注就是一句话

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**图注规范**——为什么要动词开头、什么算合格、怎么防止改出模板句。
> 计划与状态只在 `docs/managements/plan.md`。

## 1. 问题

`captions.py` 的 `normal` 档允许图注是名词短语（`NO_VERB`）。这类图注读起来像标签：
「RootReference 不可变对象结构」读完不知道这张图**做了什么**。已接受的存量记在
`books/<书标识>/baselines/captions.json` 的 `accepted` 里，门禁只在增长时判红。

## 2. 目标形态

图注是一句话：**动词 + 对象 + 这个对象的关键限定**，≤35 字，不用模糊后缀（架构/详解/概览）。
例：`RootReference 不可变对象结构` → `拆开 RootReference 的不可变字段与替换方式`。

## 3. 防止改出模板句

已有门禁 `editorial` 的同形句判据（独句段落形状在全书出现超过 `style.max_same_shape` 即判红）。
所以同一章的动词要分散（展示/拆解/对比/追踪/标注/列出/量化…），不得整章统一为「展示 X」。

## 4. 验收

单章改完复跑三项：`captions`（该章 `NO_VERB`／`TOO_LONG` 归零）、`editorial`（同形句不增）、
`comprehension`（图示引用率不降）；该章提交单独一条，可单独回退。
