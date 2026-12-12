[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-SandboxAdapter" />

# ErisPulse-SandboxAdapter

**ErisPulse 沙箱適配器 — 網頁 UI 調試，零平台接入即測即用**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

ErisPulse 的沙箱適配器，提供網頁介面用於調試和模擬訊息，可以幫助您在不接入實際機器人平台的情況下進行開發和測試。

## 特性

- **網頁介面**：內建瀏覽器測試介面，位址 `http://localhost:8000/sandbox/`
- **訊息模擬**：建立虛擬好友或群聊，以其身分發送訊息
- **標準適配器行為**：完整模擬標準適配器，發出 OneBot12 標準事件
- **鏈式發送 DSL**：支援鏈式訊息構造（Text、Image、Face、At、Reply 等）
- **方法名大小寫不敏感**：方法名可以任意大小寫呼叫（如 `Text`、`text`、`TEXT`）
- **原始 OneBot12 發送**：透過 `Raw_ob12` 發送原始 OneBot12 訊息段

> 版本：v4.0.0

## 安裝

```bash
pip install ErisPulse-SandboxAdapter
# 或者 epsdk install sandbox
```

## 配置

首次執行會自動產生預設配置。

```toml
# config.toml
[SandboxAdapter]
self_id = "sandbox_bot"        # 沙箱機器人ID（可選，預設為 sandbox_bot）
enable = true                  # 是否啟用（可選，預設為true）
ws_token = ""                  # Web 面板 WebSocket 鑑權 token（ws 注入必填；留空拒絕所有連線）
host = "127.0.0.1"             # Web 服務監聽位址（預設僅本地迴環；對外存取設為 "0.0.0.0"）
```

> **遷移說明（4.2.5）**：WebSocket 注入現需攜帶與 `ws_token` 匹配的 `?token=`；`ws_token` 留空時拒絕所有 ws 連線（關閉碼 1008）。請設定非空 `ws_token`，並以 `?token=<值>` 開啟面板（或在彈窗中輸入）。Web 服務預設僅監聽本地迴環 `127.0.0.1`；需對外存取時顯式設定 `host = "0.0.0.0"`。

## 訊息發送

沙箱適配器支援鏈式訊息發送 DSL，支援以下功能：

### 基本發送方法

```python
# 發送文字
adapter.Send.To("user", "123").Text("Hello")

# 發送圖片
adapter.Send.To("user", "123").Image("image_url")

# 發送表情
adapter.Send.To("group", "456").Face(1)
```

### 鏈式修飾方法

```python
# @使用者
adapter.Send.To("group", "456").At("user123").Text("Hello")

# @全體成員
adapter.Send.To("group", "456").AtAll().Text("Everyone")

# 回覆訊息
adapter.Send.To("group", "456").Reply("msg_id").Text("Reply")

# 鏈式組合
adapter.Send.To("group", "456").At("user1").At("user2").Reply("msg_id").Text("Hello")
```

### 原始訊息發送

```python
# 發送 OneBot12 格式訊息段
adapter.Send.To("group", "456").Raw_ob12([
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file": "url"}}
])
```

### 大小寫不敏感

方法名支援大小寫不敏感呼叫：

```python
# 以下呼叫方式等效
adapter.Send.To("user", "123").Text("hi")
adapter.Send.To("user", "123").text("hi")
adapter.Send.To("user", "123").TEXT("hi")
```

### 不支援的方法

呼叫不支援的方法時，會自動發送文字提示：

```python
adapter.Send.To("user", "123").UnsupportedMethod("data")
# 實際發送: "[不支持的发送类型] 方法名: UnsupportedMethod, 参数: [data]"
```

## 開發

沙箱適配器可以模擬一個完整的標準適配器，可以輔助開發和調試，使用時請確保你進行了多適配器的適配。
在獲取到事件 event 後可以獲取 platform 屬性進行平台判斷，具體實現請查看 ErisPulse 的官方文件。

## 使用

1. 啟動適配器後，存取 `http://localhost:8000/sandbox/`（埠號根據你的配置）
2. 在網頁中新增虛擬好友或群聊
3. 選擇一個聊天，發送訊息
4. 適配器會自動將訊息轉換為 OneBot12 標準事件並發送給模組

## 網頁介面

![ErisPulse-SandboxAdapter](.github/image.png)