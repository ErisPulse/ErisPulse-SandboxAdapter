[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-SandboxAdapter" />

# ErisPulse-SandboxAdapter

**ErisPulse サンドボックスアダプター — Web UI で手軽にテスト**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

[ErisPulse](https://github.com/ErisPulse/ErisPulse/) フレームワークのサンドボックスアダプター。デバッグとメッセージシミュレーション用の Web UI を提供し、実際の Bot プラットフォームに接続せずに Bot の開発・テストができる。

## 特徴

- **Web UI**：`http://localhost:8000/sandbox/` でテストできるブラウザインターフェースを内蔵
- **メッセージシミュレーション**：仮想の友達やグループチャットを作成し、その身分でメッセージを送信
- **標準アダプター準拠**：標準アダプターを完全にシミュレートし、OneBot12 標準イベントを発行
- **チェーン可能な Send DSL**：チェーン式メッセージ構築に対応（Text、Image、Face、At、Reply など）
- **メソッド名の大文字小文字を区別しない**：メソッド名は任意の大文字小文字で呼び出せる（例：`Text`、`text`、`TEXT`）
- **生の OneBot12 送信**：`Raw_ob12` で生の OneBot12 メッセージセグメントを送信

> バージョン：v4.0.0

## インストール

```bash
pip install ErisPulse-SandboxAdapter
# または epsdk install sandbox
```

## 設定

初回実行時にデフォルト設定が自動生成される。

```toml
# config.toml
[SandboxAdapter]
self_id = "sandbox_bot"        # サンドボックス Bot ID（任意、デフォルト: sandbox_bot）
enable = true                  # アダプターの有効化（任意、デフォルト: true）
ws_token = ""                  # Web パネル WebSocket 認証 token（ws 注入に必須；空ならすべて拒否）
host = "127.0.0.1"             # Web リッスンアドレス（デフォルトはループバック；外部アクセスには "0.0.0.0" を設定）
```

> **移行（4.2.5）**：WebSocket 注入には `ws_token` と一致する `?token=` が必要になった。`ws_token` が空の場合はすべての ws 接続を拒否する（クローズコード 1008）。空でない `ws_token` を設定し、`?token=<値>` でパネルを開く（またはプロンプトで入力）。Web サービスはデフォルトでループバック `127.0.0.1` のみリッスンする；外部アクセスには `host = "0.0.0.0"` を明示的に設定する。

## メッセージ送信

サンドボックスアダプターはチェーン可能なメッセージ送信 DSL に対応し、以下の機能を提供する：

### 基本送信メソッド

```python
# テキスト送信
adapter.Send.To("user", "123").Text("Hello")

# 画像送信
adapter.Send.To("user", "123").Image("image_url")

# 絵文字送信
adapter.Send.To("group", "456").Face(1)
```

### チェーン修飾メソッド

```python
# @ユーザー
adapter.Send.To("group", "456").At("user123").Text("Hello")

# @全員
adapter.Send.To("group", "456").AtAll().Text("Everyone")

# メッセージへの返信
adapter.Send.To("group", "456").Reply("msg_id").Text("Reply")

# チェーン組み合わせ
adapter.Send.To("group", "456").At("user1").At("user2").Reply("msg_id").Text("Hello")
```

### 生メッセージ送信

```python
# OneBot12 形式のメッセージセグメントを送信
adapter.Send.To("group", "456").Raw_ob12([
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file": "url"}}
])
```

### 大文字小文字を区別しないメソッド名

メソッド名は大文字小文字を区別しない：

```python
# 以下の呼び出しは等価
adapter.Send.To("user", "123").Text("hi")
adapter.Send.To("user", "123").text("hi")
adapter.Send.To("user", "123").TEXT("hi")
```

### 非対応メソッド

非対応のメソッドを呼び出すと、テキスト通知が自動送信される：

```python
adapter.Send.To("user", "123").UnsupportedMethod("data")
# 実際の送信内容: "[不支持的发送类型] 方法名: UnsupportedMethod, 参数: [data]"
```

## 開発

サンドボックスアダプターは完全な標準アダプターをシミュレートでき、開発・デバッグを補助する。使用時はコードが複数のアダプターに対応していることを確認すること。イベント受信後は `platform` 属性を読んでプラットフォームを判別できる。実装の詳細は ErisPulse 公式ドキュメントを参照。

## 使い方

1. アダプター起動後、`http://localhost:8000/sandbox/` にアクセス（ポートは設定による）
2. Web UI で仮想の友達やグループチャットを追加
3. チャットを選択してメッセージを送信
4. アダプターがメッセージを OneBot12 標準イベントに自動変換し、モジュールへ配信する

## Web UI

![ErisPulse-SandboxAdapter](.github/image.png)