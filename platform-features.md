[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# 沙箱平台特性文档

SandboxAdapter 提供虚拟聊天平台（Web 面板 + WebSocket），用于在无真实平台账号的情况下联调、回放与演示 Bot 行为。

---

## 文档信息

- 对应模块版本: 4.2.7
- 维护者: ErisPulse
- 最后更新: 2026-12-11

## 基本信息

- 平台简介：进程内虚拟消息平台，网页面板发送的消息即平台事件
- 适配器名称：SandboxAdapter
- 多账户支持：不支持（单账户，`self_id` 标识 Bot）
- 通信方式：Web UI 页面 `/sandbox/` + WebSocket `/sandbox/ws`；事件由适配器内部转换后 emit
- 会话类型：私聊（private）、群聊（group）
- 链式修饰支持：支持 `.At()` / `.AtAll()` / `.Reply()` 等链式修饰方法
- 消息持久化：最近 1000 条会话消息写入框架存储（`sandbox:user_messages` / `sandbox:groups` / `sandbox:group_messages`）

## 配置项

| 键 | 类型 | 默认值 | 语义 | 必填 |
|----|------|--------|------|------|
| `self_id` | string | `sandbox_bot` | 沙箱 Bot 的用户 ID（事件 `self.user_id`、发送者 `user_id`） | 否 |
| `enable` | bool | `true` | 适配器启用开关 | 否 |
| `ws_token` | string | `""` | Web 面板 WebSocket 注入鉴权 token；留空拒绝所有 ws 注入连接（关闭码 1008）并记 warning | 是（使用 Web 面板时） |
| `host` | string | `127.0.0.1` | Web 服务监听地址；框架 `ErisPulse.server.host` 为显式非通配地址时优先沿用框架值，通配（`0.0.0.0`/`::`/空）时取本键 | 否 |

## 平台扩展字段（事件）

所有转换后的事件在标准字段之外固定携带：

| 字段 | 类型 | 语义 | 必填条件 |
|------|------|------|----------|
| `sandbox_raw` | object | 转换前的原始沙箱事件字典（含网页面板提交的原始字段） | 转换成功时必填 |
| `sandbox_raw_type` | string | 原始事件的 `type` 取值（`message` / `notice` / `request`） | 转换成功时必填 |

`self.platform` = `sandbox`，`self.user_id` = 配置 `self_id`。

### 消息事件（`type=message`）

`detail_type` 由原始 `message_type` 推断：`private` → `private`，其余（含 `group`）→ `group`。

| 字段 | 类型 | 语义 | 必填条件 |
|------|------|------|----------|
| `message_id` | string | 事件消息 ID（转换时生成） | 是 |
| `message` | array | OneBot12 消息段数组；原始 `message_segments` 优先，否则由 `message` 文本合成 `text` 段 | 是 |
| `alt_message` | string | 原始 `message` 纯文本 | 是 |
| `user_id` | string | 发送者 ID | 是 |
| `user_nickname` | string | 发送者昵称（原始 `user_name`） | 原始含 `user_name` 时 |
| `group_id` | string | 群 ID | `detail_type=group` 时 |
| `group_name` | string | 群名称（原始 `group_name`） | 群消息且原始含 `group_name` 时 |

### 通知事件（`type=notice`）

`detail_type` = 原始 `notice_type`。已对接类型：

| `detail_type` | 附加字段 |
|---------------|----------|
| `group_member_increase` | `group_id` / `user_id` / `operator_id`，可选 `user_nickname` / `group_name` |
| `group_member_decrease` | 同上 |
| `friend_increase` | `user_id`，可选 `user_nickname` |

未知 `notice_type`：仅保留 `type` / `detail_type` 与平台扩展字段，不合成群成员字段。

### 请求事件（`type=request`）

`detail_type` = 原始 `request_type`（`friend` / `group`）。

| 字段 | 类型 | 语义 | 必填条件 |
|------|------|------|----------|
| `user_id` | string | 申请方 ID | 是 |
| `comment` | string | 申请附言 | 是（缺省为空串） |
| `request_id` | string | 申请标识，按 `request_id` > `flag` > `id` 顺序取值 | 原始三者任一存在时；皆无则不合成 |
| `group_id` | string | 群 ID | `detail_type=group` 时 |
| `group_name` | string | 群名称 | 群申请且原始含 `group_name` 时 |

请求操作走 `Request DSL`：`accept()` / `reject()` 在沙箱内模拟审批成功并返回标准响应；缺少 `request_id` 返回 `34001`。

### 元事件

网页客户端连接/断开时经 `emit_meta` 上报 `connect` / `disconnect`，连接期间每 30 秒上报 `heartbeat`。

### 不支持行为

- 未注册的原始事件 `type`：`convert()` 返回 `None`，事件被丢弃
- 沙箱不产生真实平台事件，事件均由 Web 面板或内部群管理动作注入

## 发送能力（Send DSL）

标准 `text` / `image` / `face` / `audio` / `record` / `video` / `file` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml` 段按原样式写入会话记录；`at` / `reply` 修饰以 `mention` / `mention_all` / `reply` 段前置插入。

| 能力 | 语义 | 不支持行为 |
|------|------|------------|
| `Raw_ob12` | 消息段原样写入会话记录（`message_segments`） | 非数组/字典内容按 `text` 段包装 |
| 纯 `node` 列表 | 自动路由 `MergeForward`，渲染为折叠 HTML 卡片后以 `html` 段发送 | 节点无有效文本返回 `10006` |
| 混合列表中的 `node` 段 | 降级为「昵称: 正文」纯文本段（内容不丢失） | — |
| 未知 `message_type` | 降级为 `text` 段 | — |

## API 扩展

除标准动作外，`call_api` 支持沙箱自定义端点：

| 端点 | 参数 | 语义 | 不支持行为 |
|------|------|------|------------|
| `get_commands` | — | 返回可见命令：`prefix` / `prefixes` / `commands`（`name` / `help` / `usage` / `group` / `hidden` / `aliases`）/ `total` | 命令系统未启用时返回空列表与默认前缀 `/` |
| `send_msg` | `target_type`（`user`/`group`）、`target_id`、`message_type`、`content`、`filename`、`at_user_ids`、`at_all`、`reply_message_id` | 写入会话记录并广播 Web 面板；`data.message_id` 为该会话的消息序号 | 未知端点返回 `10002` |

`message_type` 取值：`text` / `image` / `face` / `audio` / `record` / `video` / `file` / `raw_ob12` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml`。

## Web 面板协议（`/sandbox/ws`）

连接鉴权：WebSocket 握手必须携带查询参数 `?token=<ws_token>`，与配置 `SandboxAdapter.ws_token` 恒定时间比对；`ws_token` 未配置（空）或不匹配时拒绝连接（关闭码 `1008`）并记 warning，不注册连接、不处理任何上行消息。内置 Web UI 通过页面 URL `?token=`、localStorage 或弹窗输入获取 token；收到 1008 关闭时清除已存 token 并在重连时重新提示。

监听地址：默认 `127.0.0.1`（仅本地回环）。框架 `ErisPulse.server.host` 为显式非通配地址时沿用框架值；为通配（`0.0.0.0` / `::` / 空）时取 `SandboxAdapter.host`，并在路由服务器已运行时通过 `router.reload`（ErisPulse >= 2.9.0）收敛监听地址；不可用时仅告警。需对外访问时显式设置 `SandboxAdapter.host = "0.0.0.0"`。

客户端上行（`type`）：

| 类型 | 数据 | 语义 |
|------|------|------|
| `send_message` | `user_id` / `user_name` / `message_type` / `message` / `message_segments` / `group_id` / `group_name` | 以虚拟用户身份发消息，转换为标准事件 emit |
| `load_messages` | `contact_id` / `contact_type` | 拉取指定会话历史（`messages_loaded`） |
| `call_api` | `endpoint` + 参数 | 代理调用适配器 `call_api`，回推 `api_response` |
| `create_group` | `group_name` / `members` | 创建虚拟群（`group_created`） |
| `manage_group` | `action`（`add_member`/`remove_member`）/ `group_id` / `user_id` / `user_name` | 成员变动并合成 `notice` 事件（`group_updated`） |

服务端下行 `type`：`init` / `message` / `api_response` / `messages_loaded` / `group_created` / `group_updated` / `error`。
