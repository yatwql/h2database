# Web 使用

> 维度：**网页控制台——页面操作与 JSON 接口**
> 软件：bookwright — 源码分析成书工具 v0.10-dev

Web 渠道提供单页控制台与 JSON API，适合演示或远程机器上操作。

```bash
bookwright/scripts/launch.sh web                 # 默认 127.0.0.1:8080
bookwright/scripts/launch.sh web --port 9000
bookwright/scripts/launch.sh web --host 0.0.0.0  # 仅在你明确需要外部访问时
```

浏览器打开 `http://127.0.0.1:8080/` 即可看到按钮式控制台。

## 接口

| 方法 | 路径 | 说明 |
| ------ | ------ | ------ |
| GET | `/`、`/index.html` | 单页控制台（按钮对应 action） |
| GET | `/api/status` | `{"code":0,"output":"书籍/配置/LLM 状态"}` |
| GET | `/api/usage` | 本次启动的 LLM 用量（`compact` / `full` / `totals`） |
| POST | `/api/run` | 请求 `{"action":"check"}`；`llm-ask` 可带 `{"prompt":"…"}`，`analyze` 可带 `{"refresh":true}` / `{"force":true}`，`sync-templates` / `rebuild-book` 可带 `{"force":true}` |
| POST | `/api/reports/content` | 生成产物与手稿全维度分析报告（体可带 `book`/`edition`），返回完整 Markdown |
| GET | `/api/books` | 可切换的书，页面顶部下拉框的数据源 |
| GET · POST | `/api/snapshots` | 列当前书的快照 / 建一份（体：`kind`、`label`、`force`、`suffix`；同名返回 409） |
| POST | `/api/snapshots/delete` · `/restore` · `/empty-trash` | 移进回收站 / 从回收站恢复 / 清空回收站 |
| POST | `/api/snapshots/compare` | 与一份快照比对（体：`label`），返回报告正文与 `report` 路径 |
| GET | `/api/snapshots/trash` | 回收站里有什么 |
| GET | `/api/archives` | 归档副本（日期、含手稿还是产物、文件数、占用、保留天数） |
| GET | `/api/archives/trash` | 归档回收站 |
| POST | `/api/archives/delete` · `/restore` · `/empty-trash` | 把一份日期归档移进回收站 / 按原日期放回 / 清空回收站 |

路径与方法以本表为准；`make.py check` 的 `web_routes` 一步对账的是 `DESIGN-WEB.md` 的路由表——保证那里的每一条都真的在服务端存在，实现里新增的路由也必须补到该表；本表与该表保持同一套路由。

```bash
curl -s localhost:8080/api/status | python -m json.tool
curl -s -X POST localhost:8080/api/run \
     -H 'Content-Type: application/json' \
     -d '{"action":"build"}' | python -m json.tool
```

响应统一是 `{"code": <退出码>, "output": "<命令输出>"}`。

页面顶部的「书 / 版本」两个下拉框决定后续动作作用于哪本书、哪个版本：

- 候选来自 `/api/books`（与 TUI 同一份发现逻辑），每项显示书名与所在目录名；
- 选择随每次动作请求发出，服务端在子进程里按该选择执行，因此同一台机器上的两本书
  互不影响；
- 启动参数 `--book` / `--edition` 只决定下拉框的默认值；带 `book` 参数的请求若指向
  读不到 `book.toml` 的目录，会返回 `code: 2` 与一句可读错误。

## 页面上的几块

| 区域 | 能做什么 |
| --- | --- |
| 启动提示与用量 | 页首给出启动清理结果（无则空）与「本次启动 LLM：…」：本次应用启动以来的调用次数、token 与估算费用；每个动作完成后刷新 `/api/usage` |
| 书籍与版本 | 顶部两个下拉框选择本书与版本，随动作请求发送 |
| 动作按钮 | 对应 CLI 的同一份动作表（含 `sync-templates` 与 `longform-review`）；耗时动作有进度行，结果原样显示；`analyze-llm` 与 `replan-chapters` 写完章节后自动追加有界长文审稿摘要（与 CLI/TUI 同源）；`longform-review` 按钮跑独立只读长文审稿；`replan-chapters` 点击后先确认（重写章节映射并备份旧章节）；`rebuild-book` 点击后先确认（保留书名/目录/源码与 srcref，其余按打包默认重建）再带 `force` 执行 |
| 内容报告 | 点击「生成内容报告」：调用 `/api/reports/content` 生成产物与手稿全维度分析报告（产物字体/版式/文本层/图片/链接/表格、手稿句长/图注/坐标/密度，与快照比对同一维度层），完整正文显示在独立可滚动区域 |
| 快照 | 列当前书的快照（成对／单边、是否同批、文件与字节），建手稿／产物／成对三种，删进回收站 |
| 与快照比对 | 点某一份快照的「比对」：手稿快照只比手稿、产物快照只比产物、成对的两侧都比；报告正文显示在页面上，并给出落盘路径 |
| 快照回收站 | 恢复或清空 |
| 归档副本 | 每天构建留下的一份副本：日期、内容、文件数、占用、保留天数；可移进回收站、按原日期恢复、清空 |

## 注意

- 默认只绑 `127.0.0.1`：这些动作会写仓库（手稿、产物、日志），不要随意暴露公网。
- 没有鉴权；如需远程使用，请放在反向代理与访问控制之后。
- 每个请求同步执行，长动作（deliver）可能持续数十秒，请调大客户端超时。
- 日志与 CLI/TUI 一致写入 `bookwright/logs/`。
