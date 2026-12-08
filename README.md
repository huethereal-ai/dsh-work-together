# Multi-Agent Project Coordinator

MAPC 让云端 Agent 根据项目知识和真实代码证据规划任务，由设备端 Agent 在本地权限下执行。当前仓库包含一个可运行的 Python 产品切片，覆盖基础服务、项目扫描与知识版本、任务书/执行报告/审核闭环的持久化单元能力。Phase 5 本地执行和 Phase 7 生产化仍未完成。

- [实施状态与阶段验收](IMPLEMENTATION_STATUS.md)
- [架构图、执行路径和目标目录](ARCHITECTURE.md)
- [数据库与事务设计](DATABASE.md)
- [MCP 工具契约](MCP_INTERFACE.md) · [设备接口](API_SPEC.md)
- [信任边界](SECURITY.md) · [变更记录](CHANGELOG.md)
- [技术验证记录及复现方法](validation/REPORT.md)

## 环境

- Python 3.11 或更高版本
- 项目依赖由 `pyproject.toml` 声明，包括 `mcp>=2.3.0,<3`、`pydantic>=2.0,<3` 和 `PyYAML>=6,<7`
- Windows 验证环境已提供 `validation/.run/venv`。在其他环境可使用任意 Python 3.11+ 虚拟环境安装本项目

## 本地启动

从项目根目录执行。默认启动 AGENT 角色的 STDIO MCP 服务：

```powershell
.\validation\.run\venv\Scripts\python.exe -m mapc.main --role AGENT --transport stdio
```

也可以使用安装后的 `mapc` 控制台入口：

```powershell
python -m pip install -e .
mapc --role AGENT --transport stdio
```

启动 CLOUD 角色的本地 Streamable HTTP 服务：

```powershell
.\validation\.run\venv\Scripts\python.exe -m mapc.main --role CLOUD --transport streamable-http --host 127.0.0.1 --port 8000
```

命令行参数通过 `mapc.main` 提供。当前入口直接接收 `--role`、`--transport`、`--host` 和 `--port`。`mapc/config.py` 中的 `Settings` 也支持从 JSON 文件读取 `db_path`、`role`、`max_page_size`、`idempotency_ttl_days` 和 `lease_seconds`，该配置对象用于服务层配置，MCP CLI 当前使用命令行参数选择角色和传输。

## 角色配置

同一个 Python 包提供两种角色入口。

|角色|传输|当前落盘能力|
|---|---|---|
|`AGENT`|STDIO，或显式选择 Streamable HTTP|本地设备状态、项目查询、任务状态、任务书和执行报告边界；本地扫描与知识版本服务可由 Python 服务层调用|
|`CLOUD`|Streamable HTTP，或显式选择 STDIO|云端工具集合与任务/报告审核边界；当前为本地服务切片，不代表远程部署和真实设备身份链路已完成|

角色值只接受 `AGENT` 或 `CLOUD`。MCP 服务会按角色筛选工具，并在调用时重新校验工具输入 Schema。生产 TLS、远程鉴权、设备注册/吊销和多设备闭环仍以阶段验收证据为准。

## 测试

项目测试统一使用 Python 标准库 `unittest`。完整测试发现命令如下：

```powershell
.\validation\.run\venv\Scripts\python.exe -m unittest discover -s tests -v
```

只运行核心单元测试：

```powershell
.\validation\.run\venv\Scripts\python.exe -m unittest discover -s tests\unit -v
```

当前完整发现命令运行通过 18 项，覆盖 MCP smoke、任务状态与幂等、项目扫描与脱敏、知识版本冲突/回滚、任务书分区、执行报告绑定、五类审核决定类型、批准后知识更新、执行租约/基线/离线报告队列，以及运维配置校验与 SQLite 备份恢复。测试结果仍以实际命令输出为准。依赖版本核对：

```powershell
.\validation\.run\venv\Scripts\python.exe -c "import importlib.metadata as md; print(md.version('mcp')); print(md.version('pydantic'))"
```

技术验证报告保留在 [validation/REPORT.md](validation/REPORT.md)，其内容是验证兼容性结论的唯一依据。
