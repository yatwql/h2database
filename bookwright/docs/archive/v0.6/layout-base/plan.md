# 版式基座化

> 定位：本主题**已落地**。结论与验收摘要只在 `../../managements/plan.md` 的「已完成」表；
> 本文只留现状与复核口径。

## 现状

版式缺省是数据：`lib/_defaults/layout.json` 给出 `reading`／`compact` 两档，`lib/layout.py`
从它载入，`[toolchain] layout_profile` 选档，档位之上逐键覆盖；未知档位按配置问题上报并回落
默认档。键登记在 `config-schema.json`，解析顺序写在 `how-to-config.md` 的版式表。

## 复核口径

- 换档位或改缺省：本书两份产物的 `pdf_metrics`（页数、正文字号、每页行数、字符每页、行距比）
  逐项与改动前相同，`verify_pdf` 绿。
- 显式键覆盖档位、未知档位被上报、`config_schema` 绿，各有用例。
- `compact` 的度量必须小于 `reading`（断言在 `Layout.from_mapping`，不跑构建）。

## 回退

删掉书里的 `layout_profile` 即回到 `reading` 档；两档并存，互不影响。
