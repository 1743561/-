# Contributing

1. 开 issue 描述复现步骤；涉及安全问题请走 SECURITY.md。
2. 改动尽量小且带测试：`python -m unittest discover -s tests`、`node tests/host_plugin.test.mjs`。
3. 新增代码源必须带 source、license、trust_level；不要提交私有会话数据、token 或本机绝对路径。
4. `data/` 不入库；新增数据库字段要同步 `docs/MIGRATION.md`（待补）。
5. 代码和文档使用中文或英文均可，保持现有风格。
