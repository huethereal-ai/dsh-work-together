# Phase 1 D 契约最终验收

日期：2026-12-07  
范围：`contracts/`、`API_SPEC.md`、`MCP_INTERFACE.md` 与契约回归测试。未读取 `.env`，未修改总报告。

## 验收命令

```powershell
python validation/tests/security/check_contracts.py
```

实测退出码为 0，输出为：

```text
PASS: 683 references; 23 tools; 17 routes; 11 POST; 13 reachable states
```

## 验收结论

| 项目 | 结果 | 证据 |
|---|---|---|
| HTTP 操作数量与路由 | 通过 | 17 个 OpenAPI operation 与必需路由逐项相等，包含 `GET /tasks`、`POST /tasks/{id}/context`、`POST /tasks/{id}/lease` |
| operationId 与文档 | 通过 | 测试按 `METHOD path -> operationId` 逐项核对 `API_SPEC.md`，并确认 operationId 集合无遗漏或重复 |
| HTTP 逐操作错误码 | 通过 | 每个 operation 声明 `x-error-codes`，测试核对其与 4xx/5xx 响应体 code 枚举完全一致。读操作覆盖基础错误集，写操作覆盖 JSON、载荷、幂等与对应冲突错误 |
| MCP 工具数量与文档 | 通过 | 23 个工具逐项存在于 `MCP_INTERFACE.md`，角色、名称、输入与结果目录一致 |
| MCP 逐工具错误码 | 通过 | 每个工具在 `mcp-tools.json` 声明排序后的 `errorCodes`。只读工具覆盖基础错误集，写工具覆盖基础错误集、`INVALID_JSON`、`PAYLOAD_TOO_LARGE`、`IDEMPOTENCY_CONFLICT`。回归测试强制检查白名单存在与分级 |
| Schema 引用与消息联合 | 通过 | 683 个本地引用可解析，Draft 2020-12 校验通过，11 个 POST 与消息联合逐项一致 |
| 状态生命周期 | 通过 | 13 个状态从 CREATED 可达，终态无出边 |

## 已修复缺陷

1. `contracts/openapi.json` 为 17 个操作加入 `x-error-codes`，内容由各操作的明确响应 code 枚举生成，覆盖 `STALE_REVISION`、`STALE_BASELINE`、`LEASE_LOST`、`INVALID_TRANSITION` 等操作特有冲突。
2. `contracts/mcp-tools.json` 为 23 个工具加入 `errorCodes`，按只读与写操作声明真实适用的错误码集合。
3. `validation/tests/security/check_contracts.py` 新增逐路由 operationId、文档行、响应枚举与工具错误码回归断言，并将路由集合由子集检查收紧为完全相等。
4. `API_SPEC.md` 已包含 17 个 operationId 映射，`MCP_INTERFACE.md` 已包含全部 23 个工具。测试现会在文档缺行或名称漂移时失败。

## 未覆盖内容

本验收是离线契约验收。HTTP 服务端实际错误响应、MCP 运行时错误映射、数据库事务、鉴权、签名重放和离线恢复仍需实现阶段集成测试验证。
