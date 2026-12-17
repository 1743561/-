# 数据库迁移

`library.db` 的 schema 版本记录在 `schema_meta` 表的 `schema_version` 键，当前版本为 `1`。

- 新库：`Store()` 初始化时自动建表并写入版本 1。
- 旧库（没有 `schema_meta`）：首次打开时补建并写入 1。
- 版本不匹配：`Store()` 会拒绝继续并提示运行 `python -m plugin1214 migrate`。
- 检查/初始化：`python -m plugin1214 migrate`。
- 迁移 SQL 归档在 `migrations/`（`0001_schema_meta.sql`）。

`data/` 不进入 Git 仓库。升级前请自行备份 `data/library.db`。
