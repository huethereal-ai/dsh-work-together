# 活动 Web Host 的结构化 ping 验证

2026-12-07 09:48（Asia/Shanghai） · 结果：未取得单次调用的 `structuredContent`，字段是否存在仍未知。

- 活动 Host 的 `Config.listConfigs` 返回 `include:preset-ptc`；这是已挂载的 preset 声明。本次代理实际提供的工具没有 `run_code`，并且委派深度为 1/1。
- 实际执行 `dsh --help`（退出码 0）。该启动器的公开用法是引导 profile；帮助中没有附着到当前 Web Host 并选择 PTC 会话的命令。没有启动第二个 Host。
- Host Inspect 的 `Event.listEvents({event:"tools/result"})` 显示该事件提供 `exec.agent`、`exec.name`、`exec.callId` 以及成功结果的 `value`。MCP 客户端文档说明 canonical value 可包含 `structuredContent`。Inspect 只返回契约，未发现可让本代理按已结束的 callId 取回该值的只读查询。
- 本次优先检查已安装的工具和只读接口。仅安装原 stdio bundle 是初次验证时的执行选择，并非用户限制。本轮新增 ping 调用数为 0，未读取其他会话，也没有活动监听器需要清理。

原调用返回的文本 `pong` 见 [stdio 连接实测](web_profile.md)。若要获得独立的结构化证据，可由有入口的操作者在同一 Web Host 新建 PTC 测试会话，从一次无参 ping 的程序化返回值读取 `structuredContent` 并仅记录是否匹配预期。该步骤尚未执行。
