# P1-CLOUD-MULTI-01 · 两个 Harness 客户端共享一个 loopback MCP 端点

**通过**。2026-12-07 09:38:21–09:38:30（UTC+08:00），Windows，DSH 0.2.2-rc.1，Python 3.13.9，mcp 2.3.0。

|步骤|预期|实测|
|---|---|---|
|以现有 venv 启动一份 `../../probe.py`，并行启动两个 headless 进程，分别使用本次运行专属 DSH_HOME，指向同一临时端口与 Bearer|两个不同进程都能发现 `mcp__cloudloop__ping`|A PID 15024、B PID 4692，均记录 `discovered=true`|
|各自发现后写入就绪标记，等待对端就绪，再经各自的 `ctx.tools.execute` 调用无参 ping|两端均到达就绪点，每个调用 ID 对应一份成功结果|A `p1-multi-A`、B `p1-multi-B` 均收到匹配 ID、`isError=false`、文本 `pong` 和 `structuredContent.result="pong"`|
|按工具调用结果验收，随后停止 fixture|外层运行器退出 0|退出 0。两个 CLI 各自退出 1，测试钩子在取回结果后主动结束合成模型步骤|

[脱敏调用记录](P1-CLOUD-MULTI-01-20261207T013821125217Z.json)包含两端调用时间、参数和实际返回块。未收录令牌、请求头或完整 CLI 日志。TCP 探活只用于等待服务启动。

在本目录使用 PowerShell 复跑：

```powershell
..\..\.run\venv\Scripts\python.exe run_two_clients.py
```

运行器每次新建带 UTC 时间戳的证据文件和临时目录。未安装依赖、修改活动 profile 或覆盖既有证据。结论限于同机、同凭证、两个并存 Harness 客户端各完成一次调用。未测服务端并行执行、断线恢复、云部署或设备隔离。
