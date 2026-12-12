# 更新日志

## [4.2.8] - 2026-12-13

- 修复未启动实例调用 `get_status` 抛 `AttributeError`（`_running` 缺失）：运行状态默认 False、`start()` 置 True、`shutdown()` 置 False，未启动时返回 `good=false` 的结构化未运行状态。

## [4.2.7] - 2026-12-11

- 声明 `min_sdk_version = "2.7.1"`：ErisPulse 低于该版本时加载期报错并跳过本适配器。

## [4.2.6] - 2026-12-11

- 清除静默吞异常：事件 emit 超时、心跳任务取消、Dashboard 可用性探测/视窗注销、base_url 解析与消息段字节编码失败等路径分级留痕（带上下文，不打印帧内容），JSON 坏帧日志不再输出原始报文；心跳间隔与 emit 超时集中为类常量 `HEARTBEAT_INTERVAL`/`EMIT_TIMEOUT`（行为不变）。

## [4.2.5] - 2026-12-11

### 变更
- `/sandbox/ws` 注入强制鉴权：连接必须携带 `?token=`，与新增配置 `SandboxAdapter.ws_token` 匹配才放行；`ws_token` 留空时拒绝所有 ws 注入连接（关闭码 1008）并记 warning。内置 Web UI 支持 URL `?token=` / localStorage / 弹窗输入 token。
- Web 服务监听默认收敛为 `127.0.0.1`：新增配置 `SandboxAdapter.host`（默认 `127.0.0.1`）；框架 `ErisPulse.server.host` 为显式非通配地址时沿用框架值，通配（`0.0.0.0`/`::`/空）时取本键并经 `router.reload`（ErisPulse >= 2.9.0）收敛已运行服务器，不可用时仅告警。

### 迁移说明
- 旧空配置用户升级后 Web 面板将无法注入事件：请在 `config.toml` 的 `[SandboxAdapter]` 下显式设置非空 `ws_token`（首次运行生成的模板 `ws_token = ""` 也需填写），并在面板弹窗或 URL `?token=` 中提供同一 token。
- 需要局域网/外部访问面板时，显式设置 `SandboxAdapter.host = "0.0.0.0"`（或框架 `ErisPulse.server.host` 为非通配地址）；默认仅本地回环可访问。

## [4.2.4] - 2026-12-11

### 文档
- 新增 platform-features.md：记录 `sandbox_raw` / `sandbox_raw_type` 平台扩展字段、事件/发送/API/Web 面板协议与不支持行为。

## [1.1.0] - 2026-02-12

### 新增
- Send 类支持链式修饰方法：`At()`, `AtAll()`, `Reply()`
- 新增 `Raw_ob12()` 方法，支持发送 OneBot12 格式原始消息
- 方法名支持大小写不敏感调用（`Text`, `text`, `TEXT` 等效）
- 不支持的方法自动返回提示文本，便于调试

### 改进
- 完善消息发送 DSL 文档说明

## [1.0.0] - 2026-01-13

### 新增
- 初始版本发布
- 提供简洁的 MD3 风格网页界面
- 支持创建虚拟好友和群聊
- 通过 WebSocket 实时通信
- 支持发送和接收消息
- 消息记录功能
- 完整的 Send DSL 实现
- OneBot12 标准事件转换