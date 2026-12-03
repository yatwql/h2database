# 版式基座化：计划

> 定位：`plan-32` 的执行计划。现状与验收在 `../../managements/plan.md`；本文只记怎么落地、
> 分几步、每步怎么验。

## 给定

- 版式值已经能由纸面推导，并被夹在可读区间（`layout_body_min_px` / `layout_body_max_px`）。
- 缺的是基座：默认值住在 `lib/layout.py` 的字典里，换书想知道「默认版式」只能读代码，也无法并存两套预设。

## 步骤

1. **数据化**：把默认值搬进 `lib/_defaults/` 下的版式数据文件，`profiles.reading` 逐键等于今天的值；
   `layout.py` 从它载入并保留 `DEFAULTS` 兼容，既有引用（`_FIELD_KEYS`、`RANGES`）不动。
2. **档位**：新增 `layout_profile`（默认 `reading`）；书里选档位后仍可逐键覆盖；未知档位作为配置问题上报。
3. **登记与文档**：`config-schema.json` 登记；`how-to-config.md` 写明解析顺序（profile → `base.json` → `style.json`）。
4. **第二档**：`compact`（每行 45 字、字号夹 13–14px），必须真能渲染。

## 每步怎么验

- 第 1 步：本书两份产物的 `pdf_metrics`（页数、正文字号、每页行数、字符每页、行距比）逐项不变，`verify_pdf` 绿。
- 第 2、3 步：显式键覆盖档位、未知档位被上报、`config_schema` 与 `check-docs` 绿，各有用例。
- 第 4 步：`compact` 的度量小于 `reading`（断言在 `Layout.from_mapping`，不跑构建）。
