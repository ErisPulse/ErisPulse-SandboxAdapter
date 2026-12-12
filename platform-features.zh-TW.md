[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# 沙箱平台特性文件

SandboxAdapter 提供虛擬聊天平台（Web 面板 + WebSocket），用於在無真實平台帳號的情況下聯調、回放與演示 Bot 行為。

---

## 文件資訊

- 對應模組版本: 4.2.7
- 維護者: ErisPulse
- 最後更新: 2026-12-11

## 基本資訊

- 平台簡介：行程內虛擬訊息平台，網頁面板發送的訊息即平台事件
- 適配器名稱：SandboxAdapter
- 多帳戶支援：不支援（單帳戶，`self_id` 標識 Bot）
- 通訊方式：Web UI 頁面 `/sandbox/` + WebSocket `/sandbox/ws`；事件由適配器內部轉換後 emit
- 會話類型：私聊（private）、群聊（group）
- 鏈式修飾支援：支援 `.At()` / `.AtAll()` / `.Reply()` 等鏈式修飾方法
- 訊息持久化：最近 1000 條會話訊息寫入框架儲存（`sandbox:user_messages` / `sandbox:groups` / `sandbox:group_messages`）

## 配置項

| 鍵 | 類型 | 預設值 | 語義 | 必填 |
|----|------|--------|------|------|
| `self_id` | string | `sandbox_bot` | 沙箱 Bot 的使用者 ID（事件 `self.user_id`、發送者 `user_id`） | 否 |
| `enable` | bool | `true` | 適配器啟用開關 | 否 |
| `ws_token` | string | `""` | Web 面板 WebSocket 注入鑑權 token；留空拒絕所有 ws 注入連線（關閉碼 1008）並記 warning | 是（使用 Web 面板時） |
| `host` | string | `127.0.0.1` | Web 服務監聽位址；框架 `ErisPulse.server.host` 為顯式非萬用字元位址時優先沿用框架值，萬用（`0.0.0.0`/`::`/空）時取本鍵 | 否 |

## 平台擴展欄位（事件）

所有轉換後的事件在標準欄位之外固定攜帶：

| 欄位 | 類型 | 語義 | 必填條件 |
|------|------|------|----------|
| `sandbox_raw` | object | 轉換前的原始沙箱事件字典（含網頁面板提交的原始欄位） | 轉換成功時必填 |
| `sandbox_raw_type` | string | 原始事件的 `type` 取值（`message` / `notice` / `request`） | 轉換成功時必填 |

`self.platform` = `sandbox`，`self.user_id` = 配置 `self_id`。

### 訊息事件（`type=message`）

`detail_type` 由原始 `message_type` 推斷：`private` → `private`，其餘（含 `group`）→ `group`。

| 欄位 | 類型 | 語義 | 必填條件 |
|------|------|------|----------|
| `message_id` | string | 事件訊息 ID（轉換時產生） | 是 |
| `message` | array | OneBot12 訊息段陣列；原始 `message_segments` 優先，否則由 `message` 文字合成 `text` 段 | 是 |
| `alt_message` | string | 原始 `message` 純文字 | 是 |
| `user_id` | string | 發送者 ID | 是 |
| `user_nickname` | string | 發送者暱稱（原始 `user_name`） | 原始含 `user_name` 時 |
| `group_id` | string | 群 ID | `detail_type=group` 時 |
| `group_name` | string | 群名稱（原始 `group_name`） | 群訊息且原始含 `group_name` 時 |

### 通知事件（`type=notice`）

`detail_type` = 原始 `notice_type`。已對接類型：

| `detail_type` | 附加欄位 |
|---------------|----------|
| `group_member_increase` | `group_id` / `user_id` / `operator_id`，可選 `user_nickname` / `group_name` |
| `group_member_decrease` | 同上 |
| `friend_increase` | `user_id`，可選 `user_nickname` |

未知 `notice_type`：僅保留 `type` / `detail_type` 與平台擴展欄位，不合成群成員欄位。

### 請求事件（`type=request`）

`detail_type` = 原始 `request_type`（`friend` / `group`）。

| 欄位 | 類型 | 語義 | 必填條件 |
|------|------|------|----------|
| `user_id` | string | 申請方 ID | 是 |
| `comment` | string | 申請附言 | 是（預設為空字串） |
| `request_id` | string | 申請標識，按 `request_id` > `flag` > `id` 順序取值 | 原始三者任一存在時；皆無則不合成 |
| `group_id` | string | 群 ID | `detail_type=group` 時 |
| `group_name` | string | 群名稱 | 群申請且原始含 `group_name` 時 |

請求操作走 `Request DSL`：`accept()` / `reject()` 在沙箱內模擬審批成功並返回標準響應；缺少 `request_id` 返回 `34001`。

### 元事件

網頁客戶端連線/斷開時經 `emit_meta` 上報 `connect` / `disconnect`，連線期間每 30 秒上報 `heartbeat`。

### 不支援行為

- 未註冊的原始事件 `type`：`convert()` 返回 `None`，事件被丟棄
- 沙箱不產生真實平台事件，事件均由 Web 面板或內部群管理動作注入

## 發送能力（Send DSL）

標準 `text` / `image` / `face` / `audio` / `record` / `video` / `file` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml` 段按原樣式寫入會話記錄；`at` / `reply` 修飾以 `mention` / `mention_all` / `reply` 段前置插入。

| 能力 | 語義 | 不支援行為 |
|------|------|------------|
| `Raw_ob12` | 訊息段原樣寫入會話記錄（`message_segments`） | 非陣列/字典內容按 `text` 段包裝 |
| 純 `node` 清單 | 自動路由 `MergeForward`，渲染為摺疊 HTML 卡片後以 `html` 段發送 | 節點無有效文字返回 `10006` |
| 混合清單中的 `node` 段 | 降級為「暱稱: 正文」純文字段（內容不丟失） | — |
| 未知 `message_type` | 降級為 `text` 段 | — |

## API 擴展

除標準動作外，`call_api` 支援沙箱自訂端點：

| 端點 | 參數 | 語義 | 不支援行為 |
|------|------|------|------------|
| `get_commands` | — | 返回可見命令：`prefix` / `prefixes` / `commands`（`name` / `help` / `usage` / `group` / `hidden` / `aliases`）/ `total` | 命令系統未啟用時返回空清單與預設前綴 `/` |
| `send_msg` | `target_type`（`user`/`group`）、`target_id`、`message_type`、`content`、`filename`、`at_user_ids`、`at_all`、`reply_message_id` | 寫入會話記錄並廣播 Web 面板；`data.message_id` 為該會話的訊息序號 | 未知端點返回 `10002` |

`message_type` 取值：`text` / `image` / `face` / `audio` / `record` / `video` / `file` / `raw_ob12` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml`。

## Web 面板協定（`/sandbox/ws`）

連線鑑權：WebSocket 握手必須攜帶查詢參數 `?token=<ws_token>`，與配置 `SandboxAdapter.ws_token` 恆定時間比對；`ws_token` 未配置（空）或不匹配時拒絕連線（關閉碼 `1008`）並記 warning，不註冊連線、不處理任何上行訊息。內建 Web UI 透過頁面 URL `?token=`、localStorage 或彈窗輸入獲取 token；收到 1008 關閉時清除已存 token 並在重連時重新提示。

監聽位址：預設 `127.0.0.1`（僅本地迴環）。框架 `ErisPulse.server.host` 為顯式非萬用字元位址時沿用框架值；為萬用（`0.0.0.0` / `::` / 空）時取 `SandboxAdapter.host`，並在路由伺服器已執行時透過 `router.reload`（ErisPulse >= 2.9.0）收斂監聽位址；不可用時僅告警。需對外存取時顯式設定 `SandboxAdapter.host = "0.0.0.0"`。

客戶端上行（`type`）：

| 類型 | 資料 | 語義 |
|------|------|------|
| `send_message` | `user_id` / `user_name` / `message_type` / `message` / `message_segments` / `group_id` / `group_name` | 以虛擬使用者身分發訊息，轉換為標準事件 emit |
| `load_messages` | `contact_id` / `contact_type` | 拉取指定會話歷史（`messages_loaded`） |
| `call_api` | `endpoint` + 參數 | 代理呼叫適配器 `call_api`，回推 `api_response` |
| `create_group` | `group_name` / `members` | 建立虛擬群（`group_created`） |
| `manage_group` | `action`（`add_member`/`remove_member`）/ `group_id` / `user_id` / `user_name` | 成員變動並合成 `notice` 事件（`group_updated`） |

伺服端下行 `type`：`init` / `message` / `api_response` / `messages_loaded` / `group_created` / `group_updated` / `error`。