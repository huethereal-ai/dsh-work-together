# Phase 1：活动 Harness 的本地 stdio MCP 验证

**通过。** 2026-12-07（Asia/Shanghai），在已运行的 Web Harness（`http://127.0.0.1:52336`）和 `desktop` profile 上，当前会话直接调用 `mcp__phase1__ping({})`，工具原样返回 `pong`。

| 检查点 | 操作 | 实际结果 |
|---|---|---|
| 安装前 | Host Inspect `Config.listConfigs({"name":"@deepseek-ai/dsh-mcp-client"})` | `entries: []`，`total: 0`，`nextOffset: null` |
| 安装 | `plugin_manager` 的 `install_bundle`，目标为本目录下 `web_bundle` 的绝对路径 | `@local/phase1-stdio-probe@0.1.0`，`stage: enable`，`enabled: true`，`changed: true`，`application: applied`，`packageResult.exitCode: 0`，`warnings: []` |
| 安装后 | 再次执行同一 Host Inspect 查询 | `total: 1`，唯一行 `include:phase1-stdio-probe`，`patchId: phase1-stdio-probe`，`status: schema` |
| 调用 | 当前会话发起 `mcp__phase1__ping({})` | `pong` |

[连接配置](web_bundle/cordis.patch.yml) 只声明 `stdio`，通过现有虚拟环境的 Python 以 `-B` 运行[只读探针](../../probe.py)，没有传 `--http-port`。`-B` 禁止写入 Python 字节码缓存。这里的 Web 地址用于标识 Harness；探针使用标准输入输出。

仅安装了上述一个 bundle，保留启用状态，未手工编辑 profile。作为一次性验证夹具，[包清单](web_bundle/package.json) 省略本地化资源和图标，两者均与连接和调用无关。插件管理器顶层 warnings 为空，但 pnpm 子日志提示 `Issues with peer dependencies found` 并报告 `Packages: -31`；本次测试只验证所列 MCP 能力。安装日志位于 `C:\Users\cscadmin\.dsh\profiles\desktop\.plugin-manager\logs\operation-7HBO4g\pnpm.log`。
