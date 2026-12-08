MAPC Phase 1 · 设备 B 回执（第 1 步完成，第 2-5 步等待就绪信息）

RUN_ID = 未收到
设备 = B / Windows
Harness 版本及 profile = 0.2.2-rc.3 / desktop
实际 MCP URL、工具名、参数 Schema = 未配置（无 MCP_URL）
调用时间（UTC）、调用 ID、实际返回 = 未调用
云端请求 ID（云端核对后补） = 待补
分项结果、证据文件位置、阻塞项 = 见下

──────────────────────────────
一、发现（配置规范检查）：PASS
- 本机 0.2.2-rc.3 的 MCP 规范：`dsh-web-app/cordis.patch.yml:152` 已挂载 `mcp-manager`（`inject: [credentials]`），服务器条目写在 `config.servers.<name>`；`transport` 必填，streamable-http 走 `StreamableHTTPClientTransport(new URL(url), { requestInit: { headers } })`（`src/transport.ts:40-44`），不覆盖 TLS agent → 证书校验保持开启。
- 凭据模板 `${credential:REF}` 仅 `expandTemplates: true` 时解析；诊断/失败/isError 文本自动 `[redacted]`；缺失值落 `waiting-credentials` 而非崩溃。
- 注意点：profile 的 `cordis.patch.yml` 对 `servers` 是**整体替换**语义，Settings 写入走 ConfigEditor + revision 校验。
- 现有 MCP 服务器数量 0，profile patch 无 mcp 条目 → 新增不触碰用户已有配置。
- 回滚已就绪：`C:\Users\22792\Downloads\MAPC-phase1\evidence\E4-config-backup\cordis.patch.yml.bak-20261207T020941Z`（sha256 170B0A7B…8EE8E）。

二、调用与认证：BLOCKED（无输入）
- 环境变量无 `CLOUD_READY` / `RUN_ID` / `MCP_URL` / `MCP_TOKEN`；Downloads/Desktop/Documents 无 MAPC 就绪文件。
- 私密凭据存储 `.credentials.yaml` 仅有 `DEEPSEEK_API_KEY` 与 `client-connection/browser-session`，无 B 专属 MCP 凭据。
- 因此未新增服务器条目、未做任何握手 → 无脱敏错误可记，`ping({})` 未调用，`isError`/`structuredContent` 未观察到。

三、项目授权：BLOCKED
- 云端尚未提供可读知识版本与只读项目，缺少服务：project/knowledge 只读接口、写拦截校验接口、专用测试数据空间。

四、阻塞项（需云端补齐）
1. RUN_ID
2. MCP_URL（streamable-http 端点，须 HTTPS）
3. 测试窗口（UTC 起止）
4. B 专属 MCP 凭据（建议以 `MAPC_B_MCP_TOKEN` 等 ref 名经私密渠道写入本机凭据存储，勿用服务器登录密码）
5. 测试项目/知识版本标识 + 只读项目 ID（若云端具备）

五、设备登记摘要
- 别名 B，登记 UTC 2026-12-07T02:09:41Z（本地 2026-12-07T10:09:41+08:00）
- DESKTOP-N6SVFHA，192.168.123.22，以太网
- Windows 10 专业版 10.0.19045 (Build 19045, 64-bit)，PowerShell 5.1.19041.6456
- Harness 0.2.2-rc.3（`@deepseek-ai/dsh-desktop-runtime`，全部 @deepseek-ai 包同版），MCP SDK `@modelcontextprotocol/client@2.2.0`
- profile：desktop（`C:\Users\22792\.dsh\profiles\desktop`），会话 surface：桌面应用 + 回环 Web GUI `http://127.0.0.1:51250`（明文回环，不出网）；到 MCP 服务器的传输：streamable-http，TLS 校验开启

六、证据文件
- `C:\Users\22792\Downloads\MAPC-phase1\evidence\E1-device-registry.json`
- `C:\Users\22792\Downloads\MAPC-phase1\evidence\E2-mcp-config-spec-0.2.2-rc.3.md`
- `C:\Users\22792\Downloads\MAPC-phase1\evidence\E3-credentials-inventory.json`
- `C:\Users\22792\Downloads\MAPC-phase1\evidence\E4-config-backup\cordis.patch.yml.bak-20261207T020941Z`
- `C:\Users\22792\Downloads\MAPC-phase1\evidence\E5-mcp-server-entry.prepared.yml`（待写入，未应用）
