# 实施状态

本文件只记录当前仓库已经落盘并可由本地测试复核的产品单元证据。完整阶段门禁、Harness 兼容性和真实云端/设备验收仍以 [validation/REPORT.md](validation/REPORT.md) 为准。当前单元切片不等于对应阶段完整完成，也不代表 V1.0 完成。

|阶段|已落盘单元证据|当前状态|
|---|---|---|
|1 技术验证与架构|Harness、MCP、HTTP 和双角色验证材料仍保留在 `validation/`，正式兼容性结论见报告|以报告为准|
|2 基础运行时、身份和双角色入口|`mapc/config.py` 提供 `Settings`/`Config` 及角色、数据库、分页、幂等 TTL、租约字段；`mapc/mcp_server.py` 提供 `MapcService`、AGENT/CLOUD 角色校验、工具契约校验、审计记录和 `build_server`；`mapc/main.py` 提供 `--role`、`--transport`、`--host`、`--port` 入口。`tests/test_mcp_smoke.py` 的 2 项测试通过，覆盖服务调用、审计和首批工具注册。设备注册/吊销、远程身份鉴权和重连产品闭环尚未落盘|单元切片已落盘，阶段未完成|
|3 项目、知识和同步|`mapc/scanner.py` 扫描排除敏感目录/凭据文件、符号链接和越界路径，并对文本摘要脱敏；`mapc/knowledge.py` 提供版本提交、基线冲突检测、查询、列表和回滚新版本；`tests/unit/test_knowledge.py` 的 2 项测试通过，覆盖扫描排除与脱敏、冲突和回滚。MCP/API 同步、断线队列和迁移运行证据尚未落盘|单元切片已落盘，阶段未完成|
|4 AI 任务规划和任务书|`mapc/workflow.py` 提供 `ModelAdapter` 接口和 `WorkflowService.generate_brief`，把 facts、recommendations、unknowns 分区并绑定 knowledge/brief 版本；`tests/unit/test_workflow.py::test_brief_partitions_and_version` 通过。完整模型适配、任务书 Schema 签发、引用审计和规划服务尚未落盘|单元切片已落盘，阶段未完成|
|5 本地执行|`mapc/execution.py` 提供项目/任务租约、递增 fencing token、工作区基线指纹、报告提交守卫和 SQLite 离线报告队列；`tests/unit/test_execution.py` 的 6 项测试通过。真实本地 Agent 适配、断线补传集成和未提交修改保护尚未落盘|单元切片已落盘，阶段未完成|
|6 审核、知识提交和闭环|`mapc/workflow.py` 提供执行报告必填字段、项目/设备绑定、任务 revision、fencing token 校验，`ReviewDecision` 定义 APPROVED、REJECTED、NEEDS_REVISION、NEEDS_HUMAN_REVIEW、INSUFFICIENT_EVIDENCE 五类决定，并在批准后通过 `KnowledgeRepository` 提交知识新版本；`tests/unit/test_workflow.py` 的报告守卫、批准后知识更新和审批前拦截测试通过。人工确认、回滚审计、两台真实设备产品闭环尚未落盘|单元切片已落盘，阶段未完成|
|7 生产化|`mapc/operations.py` 提供 TLS/Origin/限流/请求上限配置校验、SQLite 原生备份/恢复和 SHA-256 完整性结果；`tests/unit/test_operations.py` 的 2 项测试通过。真实 TLS/反向代理、监控、升级、并发/断网恢复和生产运维验收尚未落盘|运维原语已落盘，阶段未完成|

## 已核验测试

在 Windows 验证虚拟环境中运行：

```powershell
.\validation\.run\venv\Scripts\python.exe -m unittest discover -s tests -v
```

结果为 18 项通过：`tests/test_mcp_smoke.py` 2 项，`tests/unit` 16 项。`pyproject.toml` 声明 `mcp>=2.3.0,<3`、`pydantic>=2.0,<3` 和 `PyYAML>=6,<7`。本次验证环境实测 MCP SDK 2.3.0 和 pydantic 2.14.4，MCP 服务导入及 smoke 测试通过。验证环境未安装 PyYAML，当前测试路径未导入该包。

本次更新未修改 [validation/REPORT.md](validation/REPORT.md)。
