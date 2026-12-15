# 拆分 `lib/_config.py`

> 状态：进行中。台账见 `docs/managements/plan.md`。

1. 新建 `lib/_config_load.py`：书目发现（`unique_book`/`checkout_root`/`toolchain_dir`/`books_in`/`find_book_root`/`discover_root`）与策略加载（`DEFAULTS_DIR`/`default_path`/合并与读取）及 `ConfigError`。
2. `lib/_config.py` 导入并转出这些名字，保留 `Config`、`_named_root`、`resolve_book_root`、`candidate_books` 与模块转发；同步 `folder.md` 模块行与配置登记。
3. 用例跑 `test_config`/`test_lib_config_*`/`test_isolation` 及相关门禁，确认行为不变、行数离开上限。
