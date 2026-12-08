# MCP 接口 · Phase 1 设计基线

设备使用 STDIO 的 AGENT 角色，云端使用 Streamable HTTP 的 CLOUD 角色。`initialize` 协商版本与能力，`tools/list` 只返回本角色和主体已授权的工具，`tools/call` 再次执行授权。下表两项 `get_task_status` 分属不同服务器。同一连接不切换身份或角色。

机器目录见 [mcp-tools.json](contracts/mcp-tools.json)。`scope` 是服务端策略元数据，适配器在生成 MCP Tool 时剥离该字段，并将相对 `$ref` 解析为自包含的 JSON Schema。类型、必填字段、范围与枚举见 [领域定义](contracts/domain.schema.json)。成功返回 `structuredContent` 匹配 `outputSchema` 并提供等价 JSON 的文本 content 供旧客户端读取。工具业务失败返回 `isError:true` 与 `Error` 的 JSON 文本；不存在的工具、协议非法参数按 JSON-RPC 处理。`annotations` 是客户端提示，服务端单独校验项目成员关系、设备绑定及审计范围。

## 工具表

|Role|Tool|Input (`?` optional)|Result|Scope|
|---|---|---|---|---|
|AGENT|`get_device_status`|—|Device|device.read|
|AGENT|`list_local_projects`|cursor?, limit?|ProjectPage|project.read|
|AGENT|`scan_project`|project_id|Knowledge|project.scan|
|AGENT|`get_project_summary`|project_id|Project|project.read|
|AGENT|`sync_project_knowledge`|knowledge, expected_version, idempotency_key|Receipt|knowledge.propose|
|AGENT|`submit_development_request`|request, idempotency_key|Task|task.create|
|AGENT|`get_task_status`|task_id|Task|task.read|
|AGENT|`get_development_brief`|task_id|Brief|task.read|
|AGENT|`submit_execution_report`|report, expected_revision, fencing_token, idempotency_key|Receipt|report.submit|
|AGENT|`request_task_review`|task_id, report_id, expected_revision, idempotency_key|Task|review.request|
|AGENT|`sync_knowledge_update`|project_id, known_version|Receipt|knowledge.read|
|CLOUD|`list_devices`|cursor?, limit?|DevicePage|device.read|
|CLOUD|`get_device_details`|device_id|Device|device.read|
|CLOUD|`list_projects`|cursor?, limit?|ProjectPage|project.read|
|CLOUD|`get_project_knowledge`|project_id, version?|Knowledge|knowledge.read|
|CLOUD|`compare_project_versions`|project_id, from_version, to_version|Delta|knowledge.read|
|CLOUD|`analyze_development_request`|task_id, expected_revision, idempotency_key|Task|task.plan|
|CLOUD|`generate_development_brief`|task_id, expected_revision, idempotency_key|Brief|task.plan|
|CLOUD|`dispatch_task`|task_id, device_id, brief_version, expected_revision, idempotency_key|Task|task.dispatch|
|CLOUD|`get_task_status`|task_id|Task|task.read|
|CLOUD|`review_execution_report`|report_id, task_id, expected_revision, idempotency_key|Review|review.decide|
|CLOUD|`update_project_knowledge`|project_id, report_id, review_id, expected_version, expected_revision, idempotency_key|Receipt|knowledge.commit|
|CLOUD|`get_audit_history`|project_id, device_id?, task_id?, cursor?, limit?|AuditPage|audit.read|

## 只读资源

`resources/list` 公布固定 URI，`resources/templates/list` 公布含变量的模板。客户端用 `resources/read` 按 URI 获取 JSON 文本，响应 content 的 `mimeType` 为 `application/json`。固定设备信息、项目摘要、任务书及云端知识版本的 URI、结构与权限见 [资源目录](contracts/mcp-resources.json)。同一资源每次读取都复核访问权限。

## 调用顺序与副作用

1. 本地注册的项目通过 `list_local_projects` 发现。`scan_project` 只读取登记根内允许的相对路径，解析真实路径并排除越界链接，执行忽略、限额与脱敏；生成本地预览。同一基线重复扫描替换缓存。设备用户确认预览的摘要后，`sync_project_knowledge` 才可提交对应内容。凭据与完整仓库保留本地。
2. `submit_development_request` 绑定用户发起的请求、工作区和知识版本。CLOUD 分析后可请求少量澄清或证据，再生成任务书。云端 `dispatch_task` 发布可拉取记录。设备按用户确认的任务书、基线和租约启动工作；确认与租约由设备应用调用 REST，云端工具没有执行本地命令的参数。
3. 设备保存报告后调用 `submit_execution_report`，离线回 `pending_sync`。收到云端事务回执后为 `synced`。`request_task_review` 接受已同步报告。`review_execution_report` 固化审核决定，`update_project_knowledge` 按通过的报告和期望版本提交。`sync_knowledge_update` 只在本地事务更新缓存及游标。
4. 所有云端写操作携带 `idempotency_key`；工具重试使用同键和相同参数。版本冲突先获取新状态，禁止重试本地代码修改。结果页默认 25、最多 100 项；用返回的 `next_cursor` 请求下一页，`null` 表示末页。

[REST 规范](API_SPEC.md) 定义任务状态转换、错误恢复、幂等与租约的共同语义。本设计目录未安装到宿主；当前提示词 token 基线没有发生变动。
