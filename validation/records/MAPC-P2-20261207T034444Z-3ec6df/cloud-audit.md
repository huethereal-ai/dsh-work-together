# 设备 B 只读验收 · 云端审计回执

来源为云端操作方提供的脱敏日志摘录和版本目录核对结果。主项目为 `mapc-test-overseas-website`，测试使用隔离验证夹具。

|UTC（2026-12-07）|请求 ID|身份 B 的操作|云端核对|
|---|---|---|---|
|04:01:16|req-28795ea6ba414aa8|读取固定 v1|reader，allow，基线摘要匹配|
|04:01:16|req-f86628a9e9ec466e|以 base_version=1 尝试更新|write_denied，PERMISSION_DENIED_READ_ONLY，要求 writer|
|04:01:16|req-c7e9be2c4879459b|写后读取固定 v1|reader，allow，v1|
|04:01:27|req-24306818e1c84c22|GET /mcp 建立 SSE 流|HTTP 200，仅传输记录|
|04:01:27|req-e3d5cff9488544a6|POST /mcp 执行读取 head|HTTP、tool_call 和项目 read 审计均命中，reader，allow，v1|

最后两项处于同一 MCP 会话，head 工具执行计一次。主项目 write_success 计数为 0，仅有 394 字节的 v1.json；head 的内容 SHA-256 为 `7631de734fddd4d82777f5847922f3795ba3f1601edeb8c14949c9411e463f8e`。对照项目 `mapc-test-overseas-website-control` 的 A/writer 写入 `req-6e38afac9ef14363` 从 v1 生成 v2，摘要 `d89294cc27327cc8e5a70872eafde61aa6b0dd3924b8b8394a3c84f136046295`。
