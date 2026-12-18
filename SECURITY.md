# Security

## 报告

请通过 GitHub 仓库的 Security Advisory 私下报告漏洞，不要在公开 issue 里贴出 token、个人信息或未修复的利用细节。

## 边界

- 插件只处理 cwd 位于配置工作区内的会话。
- 工作区根不能是盘根、家目录、家目录直接子目录或家目录父目录。
- `dataDir`、`ledgerPath`、`eventsPath` 都必须在 workspaceRoot 内且不能是受保护路径。
- 读侧默认拒绝外部路径；`ingest` 只允许工作区和 `--allow-read` 显式路径。
- `ingest url` 必须有显式 license，只允许公网 http/https（禁止 file/data、localhost、内网 IP，重定向同样校验）。
- 新导入代码默认 `unverified`，不会自动执行；contract.tests 默认只对 reviewed/trusted 代码运行（`--allow-unverified` 需显式使用）。
- contract.tests 用 `-I` 子进程 + timeout，不等同 OS 级沙箱；不要在不可信的 contract 上开启 `--allow-unverified`。
- 外部代码/检索结果只作数据；CUA 默认关闭，工具 guard 会拒绝 CUA 工具。

## 不保证

- 凭据脱敏只是正则近似，导出前仍需人工审看。
- 插件不是模型权重安全边界，也不能保证第三方代码无漏洞。
