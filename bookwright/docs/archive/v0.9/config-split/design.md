# 拆分 `lib/_config.py`

> 状态：进行中。计划与验收只在 `docs/managements/plan.md` 的对应台账项。

`lib/_config.py` 已接近 1000 行预算，一次格式化就能越界。拆分按台账登记的方向：「书目发现／配置加载」下沉到新模块 `lib/_config_load.py`，`_config.py` 只留 `Config` 本体、活动书门面与模块属性转发。

兼容边界：`ConfigError` 仍是 `lib._paths.PathError` 的同一对象，发现与加载两边共用；`_config.resolve_book_root()`、`_named_root()`、`candidate_books()` 留在门面，便于用例继续 patch `_config.find_book_root`/`checkout_root` 且避免 `candidate_books → Config` 的循环导入；`_config._IMPORT_ROOT` 仍由发现逻辑在导入时算出并可被用例替换。
