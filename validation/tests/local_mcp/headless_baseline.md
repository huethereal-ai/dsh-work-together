# Phase 1 · Python MCP 只读探针

2026-12-07，Windows，隔离的 DSH `headless` profile。两个 Harness MCP 客户端均发现并实际执行了同一个无参 `ping` 工具。活动 Web profile 未安装 bundle 或更改配置。

| 验证 | 观察 |
|---|---|
| stdio 子进程 | `mcp__phase1stdio__ping` 可见，`isError=false`，文本 `pong` |
| Streamable HTTP，正确 Bearer | `mcp__phase1http__ping` 可见，`isError=false`，文本 `pong` |
| HTTP POST `/mcp`，缺少 Authorization | 401 |
| HTTP POST `/mcp`，错误 Bearer | 401 |

两次成功调用的 `structuredContent` 都是 `{"result":"pong"}`。[脱敏执行输出](../../evidence.txt)保留了调用标识、工具名和返回块。

## 复现

在 Windows PowerShell 中进入项目的 validation 目录，预装 `dsh.cmd`、Python 3.13 和 `uv`。首次安装依赖需访问 PyPI。以下命令将 venv、缓存与临时文件放在 `validation/.run` 中。

```powershell
$env:UV_CACHE_DIR = "$PWD\.run\uv"
$env:TEMP = "$PWD\.run\tmp"
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
uv venv .run/venv --python (Get-Command python).Source
uv pip install --index-url https://pypi.org/simple --python .run/venv/Scripts/python.exe -r requirements.txt
.run/venv/Scripts/python.exe run.py
$LASTEXITCODE
```

[运行器](../../run.py)每次生成随机令牌，在 `127.0.0.1` 的临时端口启动 [Python 服务](../../probe.py)，先检查两次 401，再以独立 `DSH_HOME=.run/dsh` 启动 `dsh headless --patch phase1.yml --approval-policy never phase1`。脚本清除继承的 `DSH_*` 和 `DEEPSEEK_*` 再设置实验变量。令牌经环境变量传递，未写入 [overlay](../../phase1.yml)。HTTP 服务在 `finally` 中终止。

[测试钩子](../../check.mjs)在 `agent/pre-step` 查询当前 Agent 的工具 schema，随后经 `ctx.tools.execute` 分别调用两个完整工具名。调用完成后主动结束合成步骤，避免发起模型请求。**验收以外层 Python 退出码 0 为准**；本版 headless 因步骤被主动终止返回 1。外层独立校验发现标志、两个不同命名空间、工具结果的 `isError` 和 `pong` 文本。`.run/cli.log` 保留本次 CLI 的脱敏诊断。

## 版本与依据

- Python 3.13.9；PyPI `mcp` 2.3.0，`mcp-types` 2.3.0。PyPI JSON 和安装分发包的元数据均指向 Model Context Protocol 官方 Python 仓库。官方包要求 Python ≥3.10，以 `mcp.server.MCPServer` 注册工具，纯 SDK 使用不需要 `[cli]` extra。验证环境其余版本见 [requirements.txt](../../requirements.txt)。[PyPI](https://pypi.org/project/mcp/2.3.0/) · [Python SDK 文档](https://py.sdk.modelcontextprotocol.io/) · [官方源代码](https://github.com/modelcontextprotocol/python-sdk)
- `dsh --version` 与本机 `@deepseek-ai/dsh-mcp-client/package.json` 均为 `0.2.2-rc.1`，桥接包声明 `@modelcontextprotocol/client` 2.2.0。本机包 README 的 “Use this package” 描述 `stdio` 和 `streamable-http`、HTTP `headers`、工具命名规则，以及启动失败时应检查实际工具注册。实验使用 `failOnStartupError: true`，并进一步检查实际调用返回值。[Harness 官方仓库](https://github.com/deepseek-ai/deepseek-harness)
- 已加载 Cordis plugin development、composition reference、editing compositions、agent experience 技能。Host Inspect 的 `Config.listConfigs(name="@deepseek-ai/dsh-mcp-client")` 在活动 profile 返回 0 行。测试钩子依据 `Service.listService(service="tools")` 和 `Event.listEvents(event="agent/pre-step")` 的实机签名。隔离 CLI 运行时的注册情况单独实测。

## 适用范围

`ping` 是应用层 `tools/call`，实现只返回常量，没有文件、网络或项目状态操作。此轮覆盖单机 Harness 桥接、工具发现、实际往返与 HTTP 认证门禁。验证钩子显式指定工具名，未测试模型自主选用工具。HTTP 为 loopback 明文传输加一次性 Bearer，未覆盖 TLS、OAuth、跨主机部署、令牌轮换、断线恢复与并发。未采集协商后的协议版本。Windows 冻结依赖中的 `pywin32` 需要在其他平台另行解析。
