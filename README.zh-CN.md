[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-SandboxAdapter" />

# ErisPulse-SandboxAdapter

**ErisPulse 沙箱适配器 — 网页 UI 调试，零平台接入即测即用**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

ErisPulse 的沙箱适配器，提供网页界面用于调试和模拟消息，可以帮助您在不接入实际机器人平台的情况下进行开发和测试。

## 特性

- **网页界面**：内置浏览器测试界面，地址 `http://localhost:8000/sandbox/`
- **消息模拟**：创建虚拟好友或群聊，以其身份发送消息
- **标准适配器行为**：完整模拟标准适配器，发出 OneBot12 标准事件
- **链式发送 DSL**：支持链式消息构造（Text、Image、Face、At、Reply 等）
- **方法名大小写不敏感**：方法名可以任意大小写调用（如 `Text`、`text`、`TEXT`）
- **原始 OneBot12 发送**：通过 `Raw_ob12` 发送原始 OneBot12 消息段

> 版本：v4.0.0

## 安装

```bash
pip install ErisPulse-SandboxAdapter
# 或者 epsdk install sandbox
```

## 配置

首次运行会自动生成默认配置。

```toml
# config.toml
[SandboxAdapter]
self_id = "sandbox_bot"        # 沙箱机器人ID（可选，默认为 sandbox_bot）
enable = true                  # 是否启用（可选，默认为true）
ws_token = ""                  # Web 面板 WebSocket 鉴权 token（ws 注入必填；留空拒绝所有连接）
host = "127.0.0.1"             # Web 服务监听地址（默认仅本地回环；对外访问设为 "0.0.0.0"）
```

> **迁移说明（4.2.5）**：WebSocket 注入现需携带与 `ws_token` 匹配的 `?token=`；`ws_token` 留空时拒绝所有 ws 连接（关闭码 1008）。请设置非空 `ws_token`，并以 `?token=<值>` 打开面板（或在弹窗中输入）。Web 服务默认仅监听本地回环 `127.0.0.1`；需对外访问时显式设置 `host = "0.0.0.0"`。

## 消息发送

沙箱适配器支持链式消息发送 DSL，支持以下功能：

### 基本发送方法

```python
# 发送文本
adapter.Send.To("user", "123").Text("Hello")

# 发送图片
adapter.Send.To("user", "123").Image("image_url")

# 发送表情
adapter.Send.To("group", "456").Face(1)
```

### 链式修饰方法

```python
# @用户
adapter.Send.To("group", "456").At("user123").Text("Hello")

# @全体成员
adapter.Send.To("group", "456").AtAll().Text("Everyone")

# 回复消息
adapter.Send.To("group", "456").Reply("msg_id").Text("Reply")

# 链式组合
adapter.Send.To("group", "456").At("user1").At("user2").Reply("msg_id").Text("Hello")
```

### 原始消息发送

```python
# 发送 OneBot12 格式消息段
adapter.Send.To("group", "456").Raw_ob12([
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file": "url"}}
])
```

### 大小写不敏感

方法名支持大小写不敏感调用：

```python
# 以下调用方式等效
adapter.Send.To("user", "123").Text("hi")
adapter.Send.To("user", "123").text("hi")
adapter.Send.To("user", "123").TEXT("hi")
```

### 不支持的方法

调用不支持的方法时，会自动发送文本提示：

```python
adapter.Send.To("user", "123").UnsupportedMethod("data")
# 实际发送: "[不支持的发送类型] 方法名: UnsupportedMethod, 参数: [data]"
```

## 开发

沙箱适配器可以模拟一个完整的标准适配器，可以辅助开发和调试，使用时请确保你进行了多适配器的适配。
在获取到事件 event 后可以获取 platform 属性进行平台判断，具体实现请查看 ErisPulse 的官方文档。

## 使用

1. 启动适配器后，访问 `http://localhost:8000/sandbox/`（端口号根据你的配置）
2. 在网页中添加虚拟好友或群聊
3. 选择一个聊天，发送消息
4. 适配器会自动将消息转换为 OneBot12 标准事件并发送给模块

## 网页界面

![ErisPulse-SandboxAdapter](.github/image.png)