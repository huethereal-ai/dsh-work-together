# MAPC 架构设计 · Phase 1

本文件描述目标结构。实验与交付状态见 IMPLEMENTATION_STATUS.md。

```mermaid
flowchart LR
 subgraph D[子设备 × N]
 H[本地 Agent / Harness] -->|MCP STDIO| M[AGENT 入口]
 H -->|宿主授权| W[本地工作区]
 M --> S[扫描 / 上下文选择 / 报告]
 S -->|受限只读| W
 M --> L[(SQLite / 待发队列 / 同步游标)]
 end
 subgraph C[云端]
 A[云端 Agent] -->|HTTPS /mcp| CM[CLOUD MCP]
 M -->|HTTPS /api/v1| R[设备 API]
 N[通知服务] -->|WSS 提示后主动查询| M
 R & CM --> B[鉴权后的应用服务]
 B --> P[(PostgreSQL / 审计 / outbox)]
 P --> N
 B --> AI[模型适配 / 规划 / 审核]
 end
```

## 启动与边界

同一 Python distribution 提供 `mapc --config <配置文件>`（拟议入口）。启动时用严格、带角色判别的 Schema 校验。AGENT 只挂载本地工具和只读资源，CLOUD 单独挂载远程工具、设备 REST 和通知服务。HTTP 反向代理终止 TLS，后端仅回环监听。STDIO 子进程退出不代表任务结束；SQLite 保留待传数据。生产如需宿主退出后继续同步，独立运行同包的 agent 同步进程，按事务领取队列条目。

## 从需求到证据

1. 设备提交需求，与项目和知识版本绑定；云端按事务创建任务、审计和通知记录后应答。
2. 规划器输入带来源的有限知识、历史和用户要求。信息不足进 WAITING_FOR_USER；复杂变更进 WAITING_FOR_CONTEXT。设备只接受项目内、授权范围中的片段选择器，返回脱敏片段、内容摘要、工作区版本。上下文版本漂移时重新索取。模型无权自行读盘。
3. 任务书校验背景、原始需求、现状、目标、模块、文件、方案、步骤、技术与兼容性约束、禁改内容、风险、异常、测试、验收、交付、知识版本。分别标记明确要求、确认事实、建议、未知。缺少关键字段退回澄清。
4. 设备拉取已分派任务。执行前再次检查工作区基线、租约与未提交修改。Native 模式由宿主执行；API 模式须验证宿主接口后启用；Manual 模式仅导出任务书供人工接手。三种方式均无云端 Shell 通道。
5. 报告绑定任务、基线和证据。审核区分 APPROVED、REJECTED、NEEDS_REVISION、NEEDS_HUMAN_REVIEW、INSUFFICIENT_EVIDENCE。建议写知识前对照 diff、测试和来源；无证据保留为推断。更新与任务完成在事务内一致提交。

## 状态约束

CREATED → ANALYZING → READY → DISPATCHED → EXECUTING → REPORT_SUBMITTED → REVIEWING → COMPLETED。ANALYZING 可进入 WAITING_FOR_CONTEXT 或 WAITING_FOR_USER，补齐后回 ANALYZING。REVIEWING 可进入 REVISION_REQUIRED，重新签发任务书后回 READY；待人工复核保留 REVIEWING 并创建待办；明确终止进入 FAILED。非终态可经授权取消。终态不可复活，重新执行创建关联新任务。每步按预期状态、修订号、操作者和工作区租约比较更新；MCP 调用取消只停止本次等待，已提交事务通过同一幂等键查询。

### 业务任务取消（设计）

`cancel` 为云端应用服务的内部管理操作，由具有该项目 `task.cancel` 权限的操作者在管理入口确认。确认票据绑定任务、预期修订及取消原因。公共 MCP / REST 基线不直接暴露此操作。事务重新核对权限和修订，写入 CANCELLED、递增 fencing token、审计和 outbox。并发完成或取消以首次成功提交为准，竞争方须重读状态。离线设备可能仍在修改文件；云端的取消时间和设备确认停止的时间分别记录。设备重连先核对修订，停止旧执行并保留未提交变更供人工核查。旧租约的报告可保存为审计证据，不触发任务完成或知识更新。工作区须确认停止或隔离后方可交付下一任务。

## 恢复与并发

WebSocket 仅提示资源变化；设备按稳定游标和分页拉取属于自己的任务，重连后先补查再订阅并周期对账。断线重试使用同一幂等键和内容摘要，指数退避加抖动；过期通知可丢弃，正式任务必须回源。高风险任务默认独占工作区；租约带递增 fencing token，过期旧持有者不得提交。离线设备发现租约不可续时暂停写入，重新联网先核对实际 diff；无法约束的外部编辑需人工合并。需要并行写入时另建经确认的 Git worktree。

## 计划目录

`src/mapc/{config,core,mcp,communication,devices,projects,knowledge,tasks,ai,reports,database,security,adapters}` 放置实现；`tests/{unit,mcp,integration,security,e2e}` 放置验收；`validation/` 仅存技术验证材料，`contracts/` 放置接口设计。使用 `mapc.mcp` 避免顶层包遮蔽官方 `mcp`。