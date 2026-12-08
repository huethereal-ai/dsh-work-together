# Phase 1 技术验证报告 · 唯一正式兼容性依据

**阶段门禁 BLOCKED，Phase 2 未启动。** 真实云端 MCP 与一云两设备缺少部署环境和独立身份。本机增量测试仍在开展。早先“测试 1 已通过”的整体判定撤回，仅下列具体组合有成功证据。

|编号|验收对象|当前证据与缺口|
|---|---|---|
|A01|隔离 Harness 本地 STDIO|PASSED，仅限名称发现、实际调用、文本和结构化结果；见下节及 [原始回执](evidence/request_response/headless-baseline.txt)。基线未保存参数 Schema 内容|
|A02|活动 Web Harness|接入前 Inspect 查得 0 行；安装仅含 STDIO 的验证 bundle 后，Inspect 返回 `include:phase1-stdio-probe`。当前 Web 会话调用 `mcp__phase1__ping({})` 收到文本 `pong`。见[回执](evidence/request_response/web-existing-ping.md)。活动会话结构化回执、异常、取消及恢复仍需分别取证|
|B01|隔离 Harness 认证 HTTP|PASSED，仅限 loopback 明文 HTTP 的带凭据发现与调用。缺/错 Bearer 的 401 为辅助 HTTP 负例。[双客户端记录](tests/cloud_mcp/P1-CLOUD-MULTI-01.md)：两个独立 headless 进程同时连接同一回环端点，各以独立 callId 得到 pong，使用同一凭据。仅证明客户端共存|
|B02|真实云端认证 MCP|BLOCKED，缺少远端 HTTPS /mcp、受信证书、有效/过期测试凭据及两台独立客户端。尚缺云端错误参数、并发、重连、身份隔离证据|
|C01|单机配置双角色、认证 HTTPS 心跳|PASSED，初次证书生成失败及修复后结果均保留，见[双角色记录](records/dual_role_record.md)|
|C02|独立设备与项目授权|BLOCKED，探针仅有单个有效令牌，注册、吊销、离线判定和凭据绑定尚无运行记录，见[代码核查](tests/device_communication/identity_review.md)|
|D01|架构、数据、MCP、REST|[静态验收](tests/security/contract_review.md)核对 23 项工具、17 条路由、548 个引用和 13 个可达状态。初审记录四项差异。C1 已在文档层修正并逐字段核对，API 与数据库均以主体、操作、资源、幂等键四项区分请求。运行时的并发重传待测。C2 在 API 与数据库设计中补充了实体类型内唯一、稳定的 public_id 到内部 UUID 的映射，轮换凭据后仍按原标识解析并重新检查权限。此项仅有文档证据。C4 的[业务取消设计](../ARCHITECTURE.md#业务任务取消设计)指定云端内部管理入口、项目权限与人工确认。离线设备确认停工前继续保护原工作区。取消的运行效果待测。C3 已在 OpenAPI 的各操作 responses 中声明状态码及对应 code 枚举。更新后静态检查通过：683 个引用、23 个工具、17 个操作、11 个 POST、13 个可达状态。此前 548 个引用的结果属于初审基线。另用 Draft202012Validator 核查 submitReport 的 409 错误码分支：LEASE_LOST 通过，RATE_LIMITED 未通过。全部 17 个操作的 429 响应均声明 Retry-After。运行时错误响应仍待联测。正式业务服务、迁移执行及接口运行证据待补|
|REAL-03|三台独立设备闭环|BLOCKED，待测。见[逐步取证矩阵](records/device_integration_matrix.md)|

### 本机增量测试（2026-12-07）

- 活动 Web profile 的[安装、发现及直接调用记录](tests/local_mcp/web_profile.md)关联真实 STDIO 服务路径。验证 bundle 保持启用。安装器退出 0，pnpm 子日志有 peer dependency 提示及 `Packages: -31`，未进行全 profile 回归。
- 隔离 headless STDIO [MCP-01 至 MCP-04](tests/local_mcp/README.md) 实际调用：错误整型未进入业务函数，执行异常返回 `isError:true`，取消后客户端 AbortError 与服务端 slow-cancelled 对应。同一宿主进程在服务退出后经历 14 次 Not connected，第 15 次成功，新旧 PID 不同，耗时约 7.7 秒。首次测试驱动 KeyError 与原始 stdout/stderr 均留档。这四项未在活动 Web profile 上完整复测。
- 两个 headless 客户端共享凭据的 [HTTP 回环实验](tests/cloud_mcp/P1-CLOUD-MULTI-01.md)覆盖同时连接与分别调用。过期凭据、跨设备访问控制及真实云端恢复仍待验证。

- A02c：活动 Web Harness 对 `phase1` 的资源与资源模板发现均返回成功，服务名 `phase1-probe`，两个列表均为空。本次只验证了空目录发现。只读知识资源的内容读取、分页和项目权限仍待测。[两份发现回执](evidence/request_response/web-resource-discovery.json)

### 云服务器与真实设备 B 的交接（RUN_ID `MAPC-P1-20261207T021040Z-c99e51`）

已归档[云端回执](records/MAPC-P1-20261207T021040Z-c99e51/CLOUD_README.md)和[B 准备回执](records/MAPC-P1-20261207T021040Z-c99e51/B_PREPARED.md)，协调端核对副本 SHA-256。云端报告 20 项本机检查，包括云主机上两身份的 headless 调用、过期凭据 401、跨身份复用会话 404。原始服务端日志尚未随两份回执交付。公网 443 监听、匹配域名证书及安全组放行待落实。B 已登记 Windows / Harness 0.2.2-rc.3 desktop，未配置连接或调用。两身份令牌尚未分发，报告到期 2026-12-07T06:10:43Z。A/B 外部调用和业务闭环均待测。

后续[云端回执 CLOUD.md](records/MAPC-P1-20261207T021040Z-c99e51/CLOUD.md)更新了同一 RUN_ID 的入口与凭据：云端报告已取得 IP SAN 为 8.137.163.206 的公开证书，并在云机回环测试 vhost 验证 TLS 和 headless ping。拟用入口为 `https://8.137.163.206/mcp`；公网 nginx 443 尚待管理员部署，安全组及主机防火墙须在监听上线后核实。第二代 A/B 凭据尚未交付，到期 2026-12-07T06:28:50Z，取代上一回执中的时间。协调端本次仅核对归档摘要，未执行外部 MCP 调用。B02、REAL-03 仍为 BLOCKED。

### CLOUD_READY 与真实设备 A 的公网预检（同一 RUN_ID，更新前述部署状态）

云端回报 nginx 已监听 443，公网检查命中 req-8998392d58664e49。设备 A 在 2026-12-07 11:08 +08:00 以 `curl.exe` 默认 TLS 校验对 `https://8.137.163.206/mcp` 发起无凭据 GET，得到 `HTTP/1.1 401 Unauthorized`、`x-request-id: req-d6095bf49a3d44cb`、`x-mapc-run-id: MAPC-P1-20261207T021040Z-c99e51`。A 至公网认证入口的预检通过。A/B 二代只读交接包仍在云机，须私密分别交付；两端各自 Harness 的已认证 tools/list、tools/call 和云端 tool_call 关联仍待测。

### 真实设备 A 公网认证调用 · PASSED

2026-12-07T03:30:52Z，设备 A 使用独立临时 headless 配置连接 `https://8.137.163.206/mcp`。Harness 发现 ping 的可选 note 参数，以 `{}` 执行。云端结构化结果包含 `ok=true`、`pong=pong`、`identity_alias=A`、本轮 RUN_ID 和 `request_id=req-2eb7da7322684888`。客户端 `isError=false`。测试钩子在工具返回后结束合成步骤。见[脱敏调用与 Schema](evidence/request_response/public-A-f838c3e05926451ba0b42986714bfca7.json)。云端日志独立核对、设备 B 的对应调用及业务闭环待补。

### 真实设备 B 与本轮跨机结论

设备 B 的[操作方回执](evidence/request_response/public-B-req-10524c79f27c44d2.json)记录了 desktop 0.2.2-rc.3 在 03:30:43Z 通过同一 HTTPS 端点调用 mcp__mapc__ping，isError=false，结构化身份 B 与本轮 RUN_ID 匹配。响应头和结构化结果均给出 req-10524c79f27c44d2。两台真实设备各自的认证工具发现和调用已取得客户端证据。两条 request_id 对应的云端 tool_call 日志摘录待归档。项目知识版本读取、只读成员写入拦截、完整业务闭环仍为 BLOCKED：当前云端业务工具仅 ping，缺少业务服务及专用项目数据。

### 指定测试项目 · Overseas_Website

设备 A 的本地项目为 `D:\Overseas_Website`。验证用项目标识 `mapc-test-overseas-website`。[本地基线 v1](records/overseas-website-baseline-v1.json) 记录根目录 README.md 与 requirements.txt 的文件名和 SHA-256。基线文件摘要为 `7631de734fddd4d82777f5847922f3795ba3f1601edeb8c14949c9411e463f8e`。云端项目登记、知识版本发布、B 读取及写入拦截尚待服务支持。测试时仅向云端提供基线清单，将 B 授权为该隔离测试项目的只读成员，并在尝试更新前后比对云端版本和摘要。

### 云端日志回执与基线交接

据云端操作方回执，A 的 req-2eb7da7322684888 与 B 的 req-10524c79f27c44d2 均在 logs/probe.jsonl 匹配 tool_call 和 http_request，别名、UTC 时间一致，HTTP 200。原始日志仍在云端。本轮 MAPC-P2-20261207T034444Z-3ec6df 的项目权限测试待基线送达，云端尚未登记项目或发布版本。A 已复核本地清单长度 394 字节及 SHA-256。

### PROJECT_AUTH_READY · MAPC-P2-20261207T034444Z-3ec6df

云端操作方回报已发布原始清单（394 字节，摘要与 A 基线一致），fixture_version=1，主项目 cloud_version=1，发布审计 publish-0a6c13f327ce4ff6。云端夹具自检（03:56:58Z–03:57:01Z）：A 在隔离对照项目成功写入 v2（req-6e38afac9ef14363）；B 身份读主项目 v1（req-a3568876a0d14b39），以 base_version=1 提交更新得到 PERMISSION_DENIED_READ_ONLY（req-67a640a78e004507），复读 v1（req-f0a9ff639baf43c9）。设备 B 本机的三次项目工具调用和云端 head 版本/摘要复核待回执。正式任务闭环仍待测。

### 真实设备 B 只读联测 · PASSED（隔离验证夹具）

云端操作方已完成[五个请求 ID 的审计核对](records/MAPC-P2-20261207T034444Z-3ec6df/cloud-audit.md)。head 的 GET 请求建立 SSE 传输流，POST 请求对应一次工具执行与项目审计。主项目 write_success=0，版本目录仅有 v1。对照项目的 A/writer 成功生成 v2。以下为核对前的客户端观察。

来源为 B 操作方回执，TEST_RUN_ID `MAPC-P2-20261207T034444Z-3ec6df`，主项目 `mapc-test-overseas-website`。2026-12-07 UTC：04:01:16.417 读 v1（req-28795ea6ba414aa8）身份 B/reader，清单摘要与 394 字节基线一致；04:01:16.437 以有效 base_version=1 写入（req-f86628a9e9ec466e），HTTP 200，MCP isError=true，错误文本 PERMISSION_DENIED_READ_ONLY。04:01:16.455 固定 v1 复读（req-c7e9be2c4879459b）成功。04:01:26.910 在新会话省略 version 读取 head，返回 v1，摘要 7631de734fddd4d82777f5847922f3795ba3f1601edeb8c14949c9411e463f8e。该次响应头 X-Request-ID=req-24306818e1c84c22，响应体 request_id=req-e3d5cff9488544a6。两值均保留；具体来源与映射关系待对照云端 probe.jsonl 和 audit.jsonl。本次范围为已部署隔离夹具；任务闭环仍待联测。

### REAL03-49a30d6aaccc · 任务闭环已发起（等待云端受理入口）

A 已持久化[待提交需求](records/real-03/a-request.json)，基线为主项目 v1。04:06 UTC 通过官方 SDK 使用 A 身份进行认证工具发现，返回 ping、project_read_version、project_submit_update，next_cursor=null。未发现任务提交入口，未调用项目更新替代任务提交。当前无 task_id；REST 任务接口的部署和接入方式待云端确认。

### REAL03 · 云端已发布 v2，待真实 B 读取

A 用官方 Python MCP 客户端提交并重传需求，两次均指向 task-81c4fb8af44e4f8f；签收 brief-504126b5908c4679 后关闭会话，新连接取回相同任务书及状态。重新计算两个工作区文件指纹，差异为空。报告首次提交 req-2b65a759147d46e4，重新连接重传 req-b94af7903b694a6f，replayed=true。最终状态 req-8888568aeeea49a4：completed，报告 report-c29bcaed0bd64b24 共一份，规则夹具审核 review-f575b10826ab4455 批准，新增知识版本仅 v2，内容摘要 9b6e997627990d210fee90569cc1f5787730056c4ce57548bfa33e0f5c9803ec。[A 调用事件](records/real-03/a-events.jsonl) · [本地报告](records/real-03/report-outbox.json)。本轮恢复方式为主动关闭连接后重连。

### REAL03 · 真实设备 B 读取 v2 成功，末次云端审计待关联

据 B 操作方回执，04:14:14.600Z 观察到 B/reader 读取主项目 v2，isError=false。协调端逐字段对照 A 首次报告发布回执：任务、报告、审核 ID、版本号及内容摘要五项一致。`source_sha256` 为原清单摘要，`content_sha256` 为新增核验证据对象的摘要。响应体 request_id=req-bdd6e12496a54157，SSE 头 X-Request-ID=req-00a985aa82ce40f7。云端需分别查明这两个 ID 的方法、事件与会话。B 端原始记录 E18-real03-READ_v2.json 由操作方保管。此 v2 的 content.test_run_id 是 MAPC-P2-20261207T034444Z-3ec6df，与本轮 REAL03-49a30d6aaccc 不同，来源链按 source_task_id、source_report_id、review_id 核对。保留此字段差异待云端说明。

### REAL03 验收结论 · PASSED（隔离夹具，真实一云两端）

据云端操作方只读核对及脱敏摘录，2026-12-07T04:14:14Z 的 POST（req-bdd6e12496a54157）对应 B/reader 读取主项目 v2 的 tool_call、project_read 和项目 read 审计，decision=allow。04:14:15Z 的 GET（req-00a985aa82ce40f7）仅建立同会话 SSE 流。B 的 v2 读取计一次。

云端任务记录 task-81c4fb8af44e4f8f 为 completed，仅关联 report-c29bcaed0bd64b24、批准审核 review-f575b10826ab4455 和新增版本 2。B 的内容摘要与发布记录一致。TaskStore 记录 REAL03-49a30d6aaccc，ProjectStore 在 v2 内容和发布审计中记录 MAPC-P2-20261207T034444Z-3ec6df，跨存储核对使用任务、报告、审核 ID。此处保留运行标识归因差异。本次范围为规则夹具审核、真实客户端主动关闭后重连及同键重传。

### 设备生命周期 DEV-LC-20261207T061033Z-9c8044 · 等待向 B 交付注册票据

据 B 操作方回执，06:19Z 发现 13 个工具（req-a9af6a494df246a5）；项目身份两次注册返回 REGISTRATION_TICKET_REQUIRED（req-41278a87381c4634、req-c526918625304035）；无凭据初始化返回 401（req-d2562beb99db42ae）；项目身份查询空设备 ID 返回 DEVICE_ID_REQUIRED（req-c2cefc3d8be84709）。首次注册未发生，单次票据复用、心跳、离线、重连、吊销待测。B 报告旧 Downloads 目录被清理，E1–E18 的 B 本地原件缺失；协调端已归档的回执仍可独立复查。票据到期 08:11:43Z。未取得交付回执。

### DEV-LC · 设备 B 吊销后复核 · PASSED

据 B 操作方回执，临时设备 `dev-134773d34fd1478a` 已进入 revoked 终态。云端账本配对事件为 `audit-eaf59af5c8024a2b` / `revoke-30a8ef0d20f54a53`，`revoked_at_utc=2026-12-07T07:40:24Z`，设备令牌到期为 `2026-12-08T07:31:03Z`。B 在到期前用原设备令牌执行心跳，08:05:59Z 返回 HTTP 401、`invalid_token`，request `req-1cd01de22caf4a6f`；08:06:11.142Z 原始 MCP initialize 同样返回 401，request `req-fc31ccabc1384fb7`；device_audit 也被拒绝。吊销后没有新增 device_heartbeat 审计，最后认证心跳保持 07:34:30Z。基于吊销事件早于自然到期、到期前 invalid_token 及 A 侧账本 `state=revoked` 三项证据，判定为主动吊销。B 侧不能再读取吊销账本，第 8 条事件依赖 A 侧回执。B 保留 E21、E22、E23 证据文件，秘密与证据分离。

### 证据索引与时间

[Harness](environment/harness_version.md)、[Python](environment/python_version.md)、[依赖](environment/dependencies.md)。A01/B01 记录文件最后写入 2026-12-07 09:35:37 +08:00，不能当作每次调用的精确时间。原始回执 SHA-256 `F028A533343DDBD4AA765C24A24323D7B14542E2D1324670EC8B79EC3BC28D8A`。headless 退出 1 与外层断言结果分别保留。基线目标是获得工具真实往返；前置条件、步骤及预期 `pong` 如下。

归档复核：将 [headless 基线说明](tests/local_mcp/headless_baseline.md) 中 6 个相对路径重新指向当时实际使用的验证目录。逐个检查目标文件存在，原始调用回执与归档副本的 SHA-256 均匹配上述值。该复核仅检查档案完整性。

### 最小后续计划与人工条件

当前 Web profile 已通过 Host Tool.listTools 读取工具名和[参数 Schema 快照](evidence/request_response/web-tool-schema.json)，其 properties 为空，title 为 pingArguments。文本调用回执已归档。已从活动会话事件归档提取[同一 callId 的请求和结果](evidence/request_response/web-ping-event-pair.json)。seq 302→303，间隔 28 ms，isError=false，content 只有文本 pong；该持久化事件没有 structuredContent 字段。活动宿主桥接层对结构化结果的接收仍待取证。09:47 +08:00 实查 Host `Event.listEvents(event="tools/result")`，返回按 `exec.agent` 分派的实时 emit；`exec.name`、`exec.callId` 可关联成功事件的 `result.value`。这是接口签名，未采集本次 ping 的实时事件。最小复测为先订阅目标 Agent 的一次探针调用，再按工具名、调用 ID 关联结果，只保存 `structuredContent.result` 的断言和时间，随后撤销监听。[09:48 取证记录](tests/local_mcp/web_structured.md)：本次没有新调用，当前会话无 PTC 执行入口。操作者可在同一 Web Host 选择已挂载的 PTC preset 新建会话，对一次无参 ping 的程序化结果检查该字段，并记录版本、时间和实际字段值。随后测确定性参数错误、工具异常、长调用取消、同会话服务重启；每次高风险结论要求有调用端与服务端关联记录。本机 HTTP 增量仅覆盖所用实例。远端由操作者在私密渠道配置凭据并提供云节点地址、可信 TLS、可比对时钟、网关日志和测试时段。真实 A/B 各自配置身份、项目和读写权限，按 REAL-03 执行。当前架构把业务闭环分配在后续阶段，实际三端闭环又是本次必需条件；需要既有可测系统或经确认的 Phase 1 验证夹具。未满足前保持门禁关闭。

## 基线实验 · Python MCP 只读探针

2026-12-07，Windows，隔离的 DSH `headless` profile。两个 Harness MCP 客户端均发现并实际执行了同一个无参 `ping` 工具。活动 Web profile 未安装 bundle 或更改配置。

| 验证 | 观察 |
|---|---|
| stdio 子进程 | `mcp__phase1stdio__ping` 可见，`isError=false`，文本 `pong` |
| Streamable HTTP，正确 Bearer | `mcp__phase1http__ping` 可见，`isError=false`，文本 `pong` |
| HTTP POST `/mcp`，缺少 Authorization | 401 |
| HTTP POST `/mcp`，错误 Bearer | 401 |

两次成功调用的 `structuredContent` 都是 `{"result":"pong"}`。[脱敏执行输出](evidence.txt)保留了调用标识、工具名和返回块。

## 复现

在 Windows PowerShell 中进入本报告所在目录，预装 `dsh.cmd`、Python 3.13 和 `uv`。首次安装依赖需访问 PyPI。以下命令将 venv、缓存与临时文件放在 `validation/.run` 中。

```powershell
$env:UV_CACHE_DIR = "$PWD\.run\uv"
$env:TEMP = "$PWD\.run\tmp"
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
uv venv .run/venv --python (Get-Command python).Source
uv pip install --index-url https://pypi.org/simple --python .run/venv/Scripts/python.exe -r requirements.txt
.run/venv/Scripts/python.exe run.py
$LASTEXITCODE
```

[运行器](run.py)每次生成随机令牌，在 `127.0.0.1` 的临时端口启动 [Python 服务](probe.py)，先检查两次 401，再以独立 `DSH_HOME=.run/dsh` 启动 `dsh headless --patch phase1.yml --approval-policy never phase1`。脚本清除继承的 `DSH_*` 和 `DEEPSEEK_*` 再设置实验变量。令牌经环境变量传递，未写入 [overlay](phase1.yml)。HTTP 服务在 `finally` 中终止。

[测试钩子](check.mjs)在 `agent/pre-step` 查询当前 Agent 的工具 schema，随后经 `ctx.tools.execute` 分别调用两个完整工具名。调用完成后主动结束合成步骤，避免发起模型请求。**验收以外层 Python 退出码 0 为准**；本版 headless 因步骤被主动终止返回 1。外层独立校验发现标志、两个不同命名空间、工具结果的 `isError` 和 `pong` 文本。`.run/cli.log` 保留本次 CLI 的脱敏诊断。

## 版本与依据

- Python 3.13.9；PyPI `mcp` 2.3.0，`mcp-types` 2.3.0。PyPI JSON 和安装分发包的元数据均指向 Model Context Protocol 官方 Python 仓库。官方包要求 Python ≥3.10，以 `mcp.server.MCPServer` 注册工具，纯 SDK 使用不需要 `[cli]` extra。验证环境其余版本见 [requirements.txt](requirements.txt)。[PyPI](https://pypi.org/project/mcp/2.3.0/) · [Python SDK 文档](https://py.sdk.modelcontextprotocol.io/) · [官方源代码](https://github.com/modelcontextprotocol/python-sdk)
- `dsh --version` 与本机 `@deepseek-ai/dsh-mcp-client/package.json` 均为 `0.2.2-rc.1`，桥接包声明 `@modelcontextprotocol/client` 2.2.0。本机包 README 的 “Use this package” 描述 `stdio` 和 `streamable-http`、HTTP `headers`、工具命名规则，以及启动失败时应检查实际工具注册。实验使用 `failOnStartupError: true`，并进一步检查实际调用返回值。[Harness 官方仓库](https://github.com/deepseek-ai/deepseek-harness)
- 已加载 Cordis plugin development、composition reference、editing compositions、agent experience 技能。Host Inspect 的 `Config.listConfigs(name="@deepseek-ai/dsh-mcp-client")` 在活动 profile 返回 0 行。测试钩子依据 `Service.listService(service="tools")` 和 `Event.listEvents(event="agent/pre-step")` 的实机签名。隔离 CLI 运行时的注册情况单独实测。

## 适用范围

`ping` 是应用层 `tools/call`，实现只返回常量，没有文件、网络或项目状态操作。此轮覆盖单机 Harness 桥接、工具发现、实际往返与 HTTP 认证门禁。验证钩子显式指定工具名，未测试模型自主选用工具。HTTP 为 loopback 明文传输加一次性 Bearer，未覆盖 TLS、OAuth、跨主机部署、令牌轮换、断线恢复与并发。未采集协商后的协议版本。Windows 冻结依赖中的 `pywin32` 需要在其他平台另行解析。
