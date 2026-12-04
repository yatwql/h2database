# 书籍相关目录布局：实施计划

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：本项的推进步骤与验收；设计取舍见同目录 `design.md`。

---

## 阶段 0 — 决策（未过则不动代码）

- [ ] 在 `design.md` §3 的三条候选里选一条，写明理由。
- [ ] 把选定的布局写进 `technical.md` §3.1（书根与书身份）与 §3.2（`[paths]` 每一项
      的基准），两份文档必须给出同一句定义。
- [ ] 在 `plan.md` 的本项里把「动作」收敛成选定方案，删掉未被选的两条。

**门槛**：阶段 0 未完成，不提交任何实现改动（本仓纪律：先立项，再动手；一次决策，
不边写边定）。

## 阶段 1 — 身份层（只在选 ②／③ 时）

- [ ] 活动书的表示：显式键还是推断？写进 §3.1，并给出「同一时刻只有一本可写」的边界。
- [ ] `config_file_of`／`Config.__init__` 认新形态；`candidate_books()` 的发现规则随之
      改变，`books_in()` 保留「只认含书配置的目录」这条判据。
- [ ] 用例：容器里两本书各自独立配置；`bookctl new` 造出的书能被发现并切换；
      切换后所有 `[paths]` 取值指向新书。

## 阶段 2 — 路径取值

- [ ] `[paths]` 每个键的基准在新布局下重新定义，`lib/_config.py` 的访问器与
      `lib/_defaults/base.json` 的缺省值同步。
- [ ] `data/config/*.json` 与 `data/book/book.toml` 的示例（含 `how-to-config.md`）改为
      新形态；`config_schema` 的登记表随键调整。
- [ ] 用例：缺键即未配置（不回落隐式默认）；一本书的路径外移不影响另一本。

## 阶段 3 — 门禁与工具

- [ ] `folder.md` 的归属表、`file_length` 的排除目录、`content_volume` 的逐章下限、
      快照的哈希范围各给唯一答案。
- [ ] TUI／Web 的选书路径与 `make.py --book` 的行为一致。
- [ ] `docs/managements/folder.md` 与 `technical.md` §3.1／§3.2 同步；`doc_drift` 绿。

## 验收

1. `make.py check` 与 `deliver` 全绿（含 `architecture`、`config_schema`、`file_length`、
   `structure`、`content_volume`、`versions`）。
2. 选定布局下书的增删改名不改任何脚本。
3. 每条新判据都有能红的用例：把布局改回旧形态、或让两本书争夺同一目录，必须有门禁说话。
4. 写者边界不变：一个工作树同一时刻只有一本书的写者。

## 不做

- 不做多书合一构建（`technical.md` §10 已归为放弃项）。
- 不为容器形态引入新的在线服务或索引数据库：发现规则仍以文件系统为准。
