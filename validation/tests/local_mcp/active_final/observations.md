# 活动 Web Harness Phase 1 增量实测

时间：2026-12-07（Asia/Shanghai），活动 Web Harness `http://127.0.0.1:52336`。仅使用一次性本地 stdio fixture，未读取 `.env`，未改生产服务，未改总报告。

## Inspect 证据

- `cordis_inspect_list` 返回 Host `Config`, `Tool`, `Service`, `Event` 以及 Client providers。
- Host `Config.listConfigs({entry:"include:phase1-active-fault"})` 返回 `status:"schema"`, `name:"@deepseek-ai/dsh-mcp-client"`。Schema 明确要求 stdio 配置 `serverName`、`command`，并公开 `toolCallTimeoutMs`、`failOnStartupError`、`reconnect.enabled/initialDelayMs/maxDelayMs/maxAttempts`。
- Host `Event.listEvents({event:"tools/result"})` 说明最终结果是冻结的 lossless JSON，`ToolExecutionSuccess` 含 `isError:false`, `value`, `content`，`ToolExecutionFailure` 含 `isError:true`, `error`, `content`。
- Host `Tool.listTools({})` 实际列出 `mcp__activefault__integer`, `fail`, `slow`, `instance`, `stop_fixture`。

## 实际调用

| ID | 调用 | 实际结果 | fixture journal |
|---|---|---|---|
| ACTIVE-01 | `mcp__activefault__integer({value:"not-an-integer"})` | Host 工具层直接返回 `Error executing tool integer: 1 validation error ... int_parsing`，业务函数未进入 | 无 `integer-entered` |
| ACTIVE-02 | `mcp__activefault__fail({})` | Host 返回 `Error executing tool fail` | `fail-entered`, pid 4024 |
| ACTIVE-03 | `mcp__activefault__slow({})` | 返回 `finished`，耗时约 8 秒，证明活动连接可完成异步调用 | `slow-start` → `slow-finished`，pid 4024 |
| ACTIVE-04a | `mcp__activefault__instance({})` | 返回 pid `4024` | `instance`, pid 4024 |
| ACTIVE-04b | `mcp__activefault__stop_fixture({})` | 返回 `Error: Connection closed` | `self-exit`, pid 4024 |
| ACTIVE-04c | 断连后再次 `instance` | 第一次返回 `unknown tool "mcp__activefault__instance"`，随后恢复并返回 pid `800` | `instance`, pid 800 |

## 取消边界

当前直接工具调用入口没有暴露 AbortSignal 参数，活动 Web 会话无法从本代理对 ACTIVE-03 传入执行级取消信号。因此本次活动 Host 记录了自然完成路径，取消传播仍以既有隔离 headless 证据为准。既有 `README.md` 记录 headless 取消为 `AbortError: This operation was aborted`，journal 为 `slow-start` → `slow-cancelled`，无 `slow-finished`。

## 结构化结果边界

活动 Web 直接工具 UI 只呈现文本摘要。`tools/result` Inspect 契约确认结果模型可携带 `value` 与 `content`，但本代理没有 `run_code` 或一次调用结果读取 API 来取得底层 `structuredContent`。既有 `headless_baseline.md` 保留同一类 ping 的 `structuredContent:{"result":"pong"}`。

## 夹具

- [package.json](package.json) 与 [cordis.patch.yml](cordis.patch.yml) 是一次性 bundle，安装结果 `application: applied`，`packageResult.exitCode: 0`，`warnings: []`。
- [active-fixture.jsonl](active-fixture.jsonl) 是本次唯一 journal。
