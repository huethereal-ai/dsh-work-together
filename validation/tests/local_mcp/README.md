# Phase 1 增量实验 · 错误、取消与重连

本机 Harness CLI `0.2.2-rc.1`，隔离 `headless` profile，官方 Python `mcp==2.3.0`，stdio。原 [REPORT.md](../../REPORT.md) 与 [成功证据](../../evidence.txt) 单独保留。本次活动 Web profile 没有参与故障注入，其取消、重连状态标记为**未测**。HTTP 的这些故障路径亦未测。

## 复现与证据

先按原报告在 validation 目录创建环境，在同一目录执行 `.run/venv/Scripts/python.exe tests/local_mcp/run.py`。运行器为每次运行分配独立 DSH_HOME 与 UTC 证据目录。headless 在真实工具执行后由合成步骤主动结束，子进程退出码 1。采集器退出表示证据已写出，逐项对照下面判据验收。

此次采集目录 [20261207T013801152514Z](../../evidence/local_mcp/20261207T013801152514Z)。[stdout](../../evidence/local_mcp/20261207T013801152514Z/stdout.txt) 含原始工具结果与 UTC 时间，[stderr](../../evidence/local_mcp/20261207T013801152514Z/stderr.txt) 保留服务端异常栈，[fixture journal](../../evidence/local_mcp/20261207T013801152514Z/fixture.jsonl) 独立记录业务函数进入、取消、PID 和退出，[exit](../../evidence/local_mcp/20261207T013801152514Z/exit.txt) 保存 CLI 退出码。日志仅将绝对用户/工作路径替换为占位符。

| 编号 / UTC 2026-12-07 | 步骤 | 预期 | 实际与判定 |
|---|---|---|---|
| MCP-01 · 01:38:14.423 | 对声明 `value: int` 的工具传 `not-an-integer` | 参数校验失败，业务函数未执行 | **符合**。调用端收到 `isError:true`、`int_parsing`，stderr 记录参数校验错误，journal 无 `integer-entered`。 |
| MCP-02 · 01:38:14.439 | 调用主动抛出 `ValueError` 的 fixture 工具 | 调用端收到工具失败，服务端可定位原因 | **符合**。`isError:true`、`Error executing tool fail`，journal 有 `fail-entered`，stderr 有 `ValueError: LOCAL_MCP_PLANNED_FAILURE`。 |
| MCP-03 · 01:38:14.450 | 发起 8 秒异步调用，等 journal 出现 `slow-start`，通过同一执行器的 AbortSignal 取消，继续观察 8.5 秒 | 调用端结束且服务端中断 | **符合**。执行器在总计 12 ms 后返回 `AbortError: This operation was aborted`；服务端从 `slow-start` 到 `slow-cancelled` 约 8.5 ms，无 `slow-finished`。 |
| MCP-04 · 01:38:22.976 至 01:38:30.694 | 查询 fixture PID，调用仅终止 fixture 自身的工具，每 500 ms 查询同一工具名等待恢复 | 当次断连可见，同一 Harness 能恢复调用且 PID 变化 | **符合**。原 PID 12260 自退，返回 `Connection closed`，14 次 `Not connected` 后第 15 次成功，PID 13856。到首次成功约 7.7 秒，仅为本次采样。 |

服务端在测取消前确实进入处理函数。重启实验保留了断连期间全部失败请求；恢复前出现的重复调用提示是 Harness 的附加上下文，也在原始输出中保留。本轮未重试或自动重放原始的失败调用，每次恢复探测都有独立调用标识。

## 原始 Phase 1 的一次驱动失败

第一次双传输测试的两个工具都实际返回 `pong`，但当时的 Python 断言把 `results[0].result.isError` 错读为 `results[0].isError`，导致 `KeyError: 'isError'`、外层退出 1。后续修正断言并复验，最终输出已在原报告中保留。本段是先前工具输出的转述，非原始日志。
