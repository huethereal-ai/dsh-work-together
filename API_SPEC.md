# 协调服务 REST v1 · Phase 1 设计基线

基础路径 `/api/v1`，HTTPS、UTF-8 JSON。逐路由请求体、成功状态码、返回结构与权限见 [OpenAPI 3.1](contracts/openapi.json)。领域对象见 [JSON Schema](contracts/domain.schema.json)，所有 POST 消息可独立用 [判别联合 Schema](contracts/message.schema.json) 校验。

|Method|Path|Operation|Result|Scope|
|---|---|---|---|---|
|POST|`/devices/register`|registerDevice|Device|enrollment.register|
|POST|`/devices/heartbeat`|heartbeat|Device|device.heartbeat|
|GET|`/devices/me`|getMe|Device|device.read|
|POST|`/projects/register`|registerProject|Project|project.register|
|POST|`/projects/knowledge/sync`|syncKnowledge|Receipt|knowledge.propose|
|GET|`/projects/{id}/knowledge`|readKnowledge|Knowledge|knowledge.read|
|POST|`/tasks`|createTask|Task|task.create|
|GET|`/tasks`|listAssigned|TaskPage|task.read|
|GET|`/tasks/{id}`|readTask|Task|task.read|
|GET|`/tasks/{id}/brief`|readBrief|Brief|task.read|
|POST|`/tasks/{id}/ack`|acceptBrief|Lease|task.accept|
|POST|`/tasks/{id}/report`|submitReport|Receipt|report.submit|
|POST|`/tasks/{id}/review`|requestReview|Task|review.request|
|GET|`/projects/{id}/knowledge/versions`|listVersions|VersionInfoPage|knowledge.read|
|POST|`/projects/{id}/knowledge/updates`|updateKnowledge|Receipt|knowledge.commit|
|POST|`/tasks/{id}/context`|provideContext|Task|task.respond|
|POST|`/tasks/{id}/lease`|renewLease|Lease|task.accept|

## 实体标识

设备、项目、任务、报告和审核的 API 标识使用各实体类型内唯一且稳定的 `public_id`。数据库将它解析为内部 UUID 并校验主体对目标的访问权。重连沿用原公开标识，消息 `message_id` 直接使用 UUID。映射约束见 [数据库设计](DATABASE.md)。

## 身份与消息

设备注册使用一次性 enrollment bearer，绑定预分配的 `device_id`，正式设备凭据通过受保护的注册渠道独立配置。其余设备入口使用可撤销的设备令牌。项目注册创建独立项目或消费已授予当前设备的成员资格，指定已有项目 ID 不授予访问权。知识提交入口限云端具备 `knowledge.commit` 的主体，必须核对报告、审核、归属项目及报告来源设备。列表、游标、详情和通知均按主体与项目过滤。

每次 HTTPS 调用附四个必需头 `X-MAPC-Key-Id`、`X-MAPC-Timestamp`、`X-MAPC-Nonce`、`X-MAPC-Signature`，注册也须使用注册票据绑定的预登记公钥证明私钥持有。部署端固定算法、时钟窗口与密钥轮换策略。签名输入为以下值按顺序以 LF 分隔的 UTF-8 字节：大写方法、包含 `/api/v1` 的规范化路径、按 RFC 3986 转义后按键值排序的查询字符串、原始 HTTP 正文字节的 SHA-256 小写十六进制摘要、传输时间、nonce、信封幂等键。空查询与 GET 的幂等键为空串。服务端固定路径规范形式，拒绝重复查询参数与歧义编码；在验签与时钟校验通过后按 `(主体, nonce)` 原子登记，记录覆盖整个有效时间窗。重试保持业务键，生成新随机 nonce、传输时间和签名。

每项 POST 使用八字段信封，`message_id` 必须为带连字符的 UUID。`message_type` 等于该路由的 `operationId`。`device_id` 为设备身份或云端更新关联的报告设备；项目或任务尚未创建、与操作无关时对应 ID 为 null，已知时必须一致。服务端逐项核对凭据、路径、信封与 payload。`timestamp` 为带时区的 RFC 3339，保存时转为 UTC；顺序以服务端提交的修订号为准。

```json
{"message_id":"d3f2ab58-6a88-4c70-936f-081affab52a3","message_type":"heartbeat","device_id":"dev-01","project_id":null,"task_id":null,"timestamp":"2026-12-07T01:00:00Z","idempotency_key":"hb-20261207-0100","payload":{"status":"online"}}
```

成功的 POST 表示授权范围内的数据已经提交，只有设备本地工具可返回 `pending_sync`。GET 直接返回领域对象或 `{items,next_cursor}`。分页游标绑定快照、查询条件与主体。WSS 仅提示资源发生变化，断线后按游标补查并周期拉取；通知本身不触发执行。

## 幂等、租约与竞争

1. 先验身份与资源可见性，再在同一事务按 `(principal, operationId, resource, idempotency_key)` 查去重记录。比较规范化语义内容，包括目标、版本前置条件及 payload，忽略重发时间和传输消息 ID。同键同内容回首次提交的响应体和状态码，即使任务已进入下一阶段。同键异内容回 409 `IDEMPOTENCY_CONFLICT`。并发首次写靠唯一约束选出唯一提交者。业务对象、去重响应、审计及通知 outbox 一同提交。
2. 幂等记录保留期覆盖配置的最大离线重试期。`request_id`、`report_id` 及 `(project_id, review_id)` 长期唯一；去重缓存过期时先对账，禁止重复创建任务或追加知识。心跳每个新观察使用新键；断网后原消息原键续传。客户端超时或取消等待不回滚已提交事务。
3. 任务变更按 `expected_revision` 比较更新，签收还需匹配设备、工作区、基线、任务书版本及用户确认。租约只允许当前工作区一个有效写入者，签收返回 fencing token 和到期时间。续租及报告需持有当前未过期 token；断线到期即暂停修改。冲突后核对 diff，由用户恢复或重签，不能重新执行既有改动。
4. 初始知识版本为 0，提交新版本按 `expected_version` 比较更新。旧基线、已替换任务书、相同事实冲突进入人工复核，保留两方证据。审核通过后，知识版本、审计记录和任务完成状态在一个事务中提交。无知识变更的批准报告仅记录无变更事件并关闭任务，维持原版本。

## 任务转换与审核

|动作|前态 → 后态|前置条件|
|---|---|---|
|提交需求|新建 → CREATED|用户请求与基线已绑定|
|分析／补充|CREATED → ANALYZING ↔ WAITING_FOR_CONTEXT 或 WAITING_FOR_USER|补充内容对应当前问题及工作区基线|
|生成任务书|ANALYZING 或 REVISION_REQUIRED → READY|范围、验收和交付项已校验，重签递增 brief_version|
|分派／签收|READY → DISPATCHED → EXECUTING|目标设备主动拉取，确认后取得租约|
|回传／请求审核|EXECUTING → REPORT_SUBMITTED → REVIEWING|报告及证据已提交；完成声明不代表审核通过|
|批准并提交|REVIEWING → COMPLETED|APPROVED，所需验收均有可核查证据|
|返修|REVIEWING → REVISION_REQUIRED|NEEDS_REVISION 或 INSUFFICIENT_EVIDENCE；返回缺项|
|人工或终止|REVIEWING → REVIEWING 或 FAILED|NEEDS_HUMAN_REVIEW 创建待办；REJECTED 表示审核明确终止|
|取消|任意非终态 → CANCELLED|授权操作者确认，释放租约并审计|

任务状态与传输的 `pending_sync / synced / sync_error` 分开记录。终态无后继。`not_run` 必填原因，`confirmed` 事实必填证据与验证时间，证据 ID 需要解析到同项目材料。重复提交错误结果仍只进入历史。

机器状态图见 [task-lifecycle.json](contracts/task-lifecycle.json)。本轮静态校验用 Python jsonschema Draft 2020-12 检查领域、工具输入输出与消息联合结构。6 个 JSON 文件可解析，548 处引用均可解析，所有 17 个操作均声明四项签名头，文中 UUID 消息示例通过且旧式 `msg-001` 校验失败，23 个工具、17 个操作中 11 个 POST 与消息联合逐项一致。合法心跳通过，未知字段、非法心跳、缺原因的 `not_run`、越界相对路径、缺证据的 confirmed 示例均未通过。服务端事务、鉴权和离线恢复留给实现阶段的集成测试验证。

## 错误与恢复

所有应用错误返回 `Error{code,message,retryable,correlation_id,current_revision?,next_action}`。400 表示 JSON 无效，401 需要更新凭据，403 表示缺少操作权限，404 同时覆盖不存在和不可见资源。409 区分 `IDEMPOTENCY_CONFLICT`、`STALE_REVISION`、`STALE_BASELINE`、`LEASE_LOST` 与 `INVALID_TRANSITION`，客户端回源比对。413 要求缩小内容，422 要求修正结构或证据。429 与 503 支持 `Retry-After`，其余可重试 5xx 和网络超时使用有上限的指数退避与抖动。设备持久化 outbox，恢复时同键重传，日志仅记录操作 ID、阶段与结果。
