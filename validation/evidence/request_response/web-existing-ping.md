# A02a · 活动会话内置目录中的同名探针

2026-12-07 09:38 +08:00，当前 Web 会话，调用 `functions.mcp__phase1__ping`，参数 `{}`，期望并收到文本 `pong`。工具说明为 “Return pong to verify the MCP connection.”。回执只展示文本；未回显 MCP structuredContent、启动命令、服务路径或传输类型。随后检查发现活动 profile 已安装本项目 STDIO bundle，配置与服务路径见[安装与调用记录](../../tests/local_mcp/web_profile.md)。原项目探针使用不同命名空间 phase1stdio/phase1http。