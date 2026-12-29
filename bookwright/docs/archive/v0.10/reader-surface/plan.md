# plan-138：读者视图与模板/呈现清理

> **状态：已完成**——读者视图去内部标记，练习/检查项/误区/小结/图注按章事实生成，术语表/索引自指与断句问题已清理。
>
> 版本：v0.10-dev
> 定位：读者视图与模板/呈现清理的独立实施项；清理读者可见呈现与盲评材料一致性。

## 当前能力

- 读者视图统一去 `generated:`/`围栏` 标记；手稿源刷新标记与读者稿分离。
- 延伸思考/检查清单/误区/小结按本章机制、失败点、不变量与覆盖缺口生成；无失败点不出举例题；图注状态/数据源统一图例。
- `_prose_format`/`_sentences` 修复句号误断/词间空格/段末收束；术语表禁自指，索引方法指向声明小节。
- 门禁覆盖读者视图标记 0、跨章模板重复为 0、逻辑题健全性、自指/死链、断词空格、截断与模板化行占比上限。

## 验收

读者视图中内部标记 0；跨章精确重复模板/练习/误区/图注为 0；无自指术语/固定死链/逻辑矛盾题/断词空格/半句截断；确定性语料 `book_score` 100、覆盖 100%、门禁全过。

## 前置

无（`plan-135` 的样板/呈现缺口）。

## 事实位

`docs/archive/v0.10/reader-surface/`；实现 `src/python/ingest/{chapter_sections,chapter_body,api_sections}.py`、`src/python/lib/{_prose_format,_sentences}.py`、`src/python/render/merge.py`、`src/python/manuscript/{glossary,index}.py`、`src/python/audit/{book_consistency,book_quality}.py`。
