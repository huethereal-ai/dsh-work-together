# 双角色与设备通信探针记录

2026-12-07 在 Windows 工作区执行 `python multi-agent-project-coordinator/validation/check_role_link.py`。Python 3.13.9，OpenSSL 可执行文件 3.0.18.0。初次生成证书失败，加入独立 req.cnf 后重跑退出码 0。

同一入口 role_link.py 从两个临时配置中分别选择 cloud 和 agent，启动两个独立进程。cloud 在随机回环端口监听，agent 使用本次测试的证书作为信任锚并验证 IP SAN。令牌和证书仅在本次实验生成。

```
heartbeat 200
heartbeat 401
```

两次发送相同的合成心跳，唯一变动是第二次使用错误的凭据。测试断言匹配成功和失败的 HTTP 状态及客户端退出码。覆盖范围是单机 HTTPS 设备协议与角色选择；未涉及 MCP、持久化、注册、WSS 或真实云节点。