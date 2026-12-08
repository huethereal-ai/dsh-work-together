# 数据库设计（待迁移实现）

云端 PostgreSQL 为权威库。下表中 id 使用 UUID，时间为 UTC timestamptz，版本和事件序号用 bigint。业务记录显式含 project_id；API 按成员关系过滤，数据库复合外键阻止跨项目关联。

## 公开 ID 与内部主键

设备、项目、任务、报告和审核记录分别持有云端分配或预登记的 `public_id TEXT NOT NULL UNIQUE` 与内部 `id UUID PRIMARY KEY`。唯一性按实体表约束，公开 ID 区分大小写、不可修改或重新分配。API 根据路由确定实体类型，按 public_id 解析内部 UUID，关联项目成员和作用域后才返回数据。重连沿用已签发的公开 ID 与对应凭据，名称修改或凭据轮换均保留原映射。设备撤销后保留映射用于审计，重连需重新校验身份。并发首次登记在同一事务写入身份映射、幂等记录与响应。消息的 message_id 直接使用 UUID，知识版本号、游标、摘要与幂等键保留各自的类型。

|表|主键 / 唯一约束|关联与关键内容|
|---|---|---|
|devices|id；唯一注册公钥指纹|状态、签发批次、心跳、撤销时间|
|projects|id|展示名、head_version、修订号|
|project_members|project_id + principal_type + principal_id|设备或用户成员、角色、撤权时间；实际迁移使用类型化关联表保证外键|
|knowledge_versions|project_id + version|同项目父版本、清单摘要、提交者、证据、来源任务|
|knowledge_documents|project_id + version + doc_key|复合 FK 指向版本；正文、内容摘要、每项事实的来源与证据引用|
|tasks|id；唯一(project_id,id)|设备、基线版本、状态、revision、原始需求、风险等级；复合 FK 确保指派有效|
|task_messages|message_id；唯一(task_id,seq)|项目任务复合 FK、消息类型、时间、过期时间、裁剪后的载荷|
|task_briefs|task_id + brief_revision|知识基线、结构化任务书、摘要、签发时间|
|execution_reports|id；唯一(task_id,attempt)|设备、任务书修订、工作区基线、证据清单和完整性摘要|
|review_records|id|报告 FK、结论、审核依据、审核身份、时间|
|sync_records|UNIQUE(principal_id, operation_id, resource, idempotency_key)，四列均 NOT NULL|resource 为授权后解析的规范资源标识；请求语义摘要、首次响应状态码与不可变响应、创建时间、过期时间|
|audit_logs|id|操作者、项目、操作、目标、决定、trace_id、时间；记录写入后仅追加|
|model_configs|id|模型名、能力、版本、secret_ref（仅引用）|
|outbox|event_id；唯一(project_id,seq)|事务事件、投递时间、重试次数；待发索引|
|workspace_leases|project_id + workspace_id|task_id、holder、expires_at、fencing_token|

索引覆盖 tasks(device_id,state,updated_at,id)、audit_logs(project_id,time,id)、task_messages(task_id,seq)、outbox 的未投递部分。知识 head 与版本的外键在事务末检查；回滚追加一个指向旧内容的新版本。去重、状态 CAS、审计、outbox 同事务。复用幂等键且摘要不同返回冲突；版本冲突返回当前版本供重新比较。

设备 SQLite 启用 foreign_keys、WAL 和 busy_timeout。local_projects 绑定设备私有真实根路径，scan_manifest 保存相对路径和摘要，knowledge_cache 保存已确认版本，task_cache 保存云端修订，pending_ops 保存稳定幂等键与待传载荷，sync_cursor 记录已处理位置。应用新批次并推进游标须在同一事务；服务器确认后才将 pending_ops 标为完成。启动时先重放和对账，禁止自动重新执行可能已完成的文件修改。

恢复演练需从备份还原至隔离实例，校验版本链、成员关系、任务序号、待发队列与审计连续性，再由设备按游标重连。各库独立维护迁移版本，升级前快照，回退程序须检查 schema 兼容性。