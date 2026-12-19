# DESIGN-WEB.md — 网页控制台契约

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**网页控制台（`app/web.py`）的唯一判据**。共有规则见 `DESIGN.md`；本文规定
> 页面与接口的形状。它服务"在另一台机器上点几下就跑一次动作"，不是产品官网，
> 也不是成书产物的一部分。

## 1. 边界

网页控制台是三个渠道之一，与终端、命令行共用同一份动作表（`core/actions.py`）。
它只做三件事：把动作列成按钮、接收一次点击、把结果原样显示。因此它**不得**：

- 自己判断动作是否可用、是否该确认、参数是否合法——这些属于领域层；
- 导入 `ingest/`、`manuscript/`、`audit/`、`render/`，或驱动编排脚本；
- 持有业务规则、写文件、起子进程。

## 2. 绑定与安全

- 默认绑定 `127.0.0.1`：动作会写仓库，不能默认暴露到网络上。
  需要远程访问时由使用者显式指定 `--host`，并自行承担网络侧防护。
- 只允许 GET 与 POST；未知路径返回 404，未知动作由领域层返回失败码，页面不做拦截。

## 3. 路由与响应形状

| 方法 | 路径 | 语义 | 响应 |
| --- | --- | --- | --- |
| GET | `/`、`/index.html` | 单页控制台 | `text/html`，动作表内联进页面 |
| GET | `/api/status` | 书籍 + 配置 + LLM 状态 | `{"code": 0, "output": "<文本>"}` |
| GET | `/api/usage` | 本次启动的 LLM 用量 | `{"compact", "full", "totals"}` |
| GET | `/api/books` | 可切换的书 | `{"books": [...]}` |
| POST | `/api/run` | 执行一个动作 | `{"code": N, "output": "<文本>"}` |
| POST | `/api/reports/content` | 产物与手稿全维度分析报告（体：`book`/`edition` 可选） | `{"code", "output"}` |
| GET | `/api/snapshots` | 当前书的快照清单 | `{"snapshots": [...]}` |
| POST | `/api/snapshots` | 建一份快照（体：`kind`/`label`/`force`/`suffix`） | `{"code", "output"}`；同名 409 |
| POST | `/api/snapshots/delete` | 移进快照回收站 | `{"code", "output"}` |
| GET | `/api/snapshots/trash` | 快照回收站 | `{"trash": [...]}` |
| POST | `/api/snapshots/restore` | 从回收站恢复（体：`label`/`force`） | `{"code", "output"}` |
| POST | `/api/snapshots/empty-trash` | 清空快照回收站 | `{"code", "output"}` |
| POST | `/api/snapshots/compare` | 与一份快照比对（体：`label`） | `{"code", "output", "report"}` |
| GET | `/api/archives` | 当前书的归档副本（日期／内容／文件数／占用／保留天数） | `{"archives": [...]}` |
| GET | `/api/archives/trash` | 归档回收站 | `{"trash": [...]}` |
| POST | `/api/archives/delete` | 把一份日期归档移进回收站（体：`date`） | `{"code", "output"}` |
| POST | `/api/archives/restore` | 按原日期放回（体：`date`，日期被占用即拒） | `{"code", "output"}` |
| POST | `/api/archives/empty-trash` | 清空归档回收站 | `{"code", "output"}` |
| 其他 | 任意 | 未定义 | 404 `not found` |
| POST | 体非 JSON（任何 JSON 接口） | 用法错误 | 400 `{"code": 2, "output": "invalid JSON"}` |

响应契约的三条硬规则：

1. **`code` 即退出码**：`0` 成功、`1` 动作失败、`2` 用法或环境错误。页面不得改写码值。
2. **`output` 即原样输出**：动作打印什么就返回什么，不截断、不重排、不加解读。
3. **HTTP 状态与 `code` 分离**：请求本身被正确处理就返回 200，即使动作失败；
   只有请求无法处理（404/400）才用非 200。

## 4. 页面结构

单页，从上到下依次为：

| 段 | 内容 |
| --- | --- |
| 标题 | 软件名与版本（来自配置），不复述书名 |
| 启动提示与用量行 | `startup-notice` 显示启动清理结果（无则空）；「本次启动 LLM：…」显示本次应用启动以来的调用次数、token 与估算费用，`/api/usage` 刷新同一份累计 |
| 书籍选择区 | 书与版本下拉框（候选来自 `/api/books`），与动作参数一起随请求发送 |
| 动作区 | 每个动作一个按钮（含 `longform-review`）；悬停显示动作说明；顺序与动作表一致；`llm-ask` 旁带提示词输入框 |
| 报告区 | 「生成内容报告」按钮触发 `/api/reports/content`，完整报告显示在独立可滚动的 `report-out` 区，不被其他动作输出覆盖 |
| 快照、归档与回收站区 | 快照列表与三种建法、归档副本列表、与快照比对、快照与归档回收站；操作结果只回写到各自的输出区 |
| 输出区 | 等宽、可换行、保留完整文本；执行中先显示"运行 <动作> …"，结束后显示 `[退出码 N]` 与输出 |

页面自身不含状态机、不含列表推导之外的逻辑、不引入任何前端框架或构建步骤：
一个 `<script>` 负责按钮渲染与 JSON 接口调用。破坏性动作（`replan-chapters`、`rebuild-book`）
在点击后先 `confirm`；`rebuild-book` 确认后随请求发送 `force: true`，页面不改写返回值与退出码。

## 5. 状态呈现

- 执行中：输出区显示进行中的动作名，按钮不禁用（动作可重复触发，由使用者判断）。
- 成功：`[退出码 0]` + 输出原文。
- 失败：`[退出码 N]` + 输出原文；颜色的语义与终端一致（见 `DESIGN.md` §3），
  但不额外生成"友好错误"——原文已经包含文件名与行号。
- 网络或服务不可达：由浏览器原生表现，页面不编造替代文案。

## 6. 允许与禁止

允许：新增动作按钮（动作表变化后自动出现）、调整布局与间距、提升可读性。
禁止：为单个动作写特例逻辑、在页面里做参数校验、新增第二个强调色、引入 JS 框架、
把书名或统计数字写进页面模板（它们属于配置与运行时数据）。

## 7. 验收

| 判据 | 由谁守 |
| --- | --- |
| `/` 返回 200 且含软件名与全部动作按钮 | `src/test/test_app_web.py` |
| 表中每个 JSON 接口的路径、方法与响应形状 | `src/test/test_app_web.py`（逐条断言）与 `src/test/test_core_actions_dispatch.py`（动作接线） |
| 非 JSON 请求体返回 400 且 `code: 2` | 同上 |
| 未知路径 404 | 同上 |
| 页面不含业务逻辑、无子进程与写文件 | `audit/check_architecture.py`（渠道纯净） |
