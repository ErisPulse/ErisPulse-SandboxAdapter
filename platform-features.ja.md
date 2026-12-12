[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# サンドボックスプラットフォーム機能ドキュメント

SandboxAdapter は仮想チャットプラットフォーム（Web パネル + WebSocket）を提供し、実際のプラットフォームアカウントなしで Bot の動作の結合テスト・リプレイ・デモができる。

---

## ドキュメント情報

- 対応モジュールバージョン: 4.2.7
- メンテナー: ErisPulse
- 最終更新: 2026-12-11

## 基本情報

- プラットフォーム概要：プロセス内の仮想メッセージプラットフォーム。Web パネルから送信したメッセージがそのままプラットフォームイベントになる
- アダプター名：SandboxAdapter
- マルチアカウント：非対応（単一アカウント、`self_id` が Bot を識別）
- 通信方式：Web UI ページ `/sandbox/` + WebSocket `/sandbox/ws`；イベントはアダプター内部で変換後に emit
- セッションタイプ：プライベート（private）、グループ（group）
- チェーン修飾：`.At()` / `.AtAll()` / `.Reply()` などのチェーン修飾メソッドに対応
- メッセージ永続化：直近 1000 件のセッションメッセージをフレームワークストレージに書き込み（`sandbox:user_messages` / `sandbox:groups` / `sandbox:group_messages`）

## 設定項目

| キー | 型 | デフォルト | 意味 | 必須 |
|----|------|--------|------|------|
| `self_id` | string | `sandbox_bot` | サンドボックス Bot のユーザー ID（イベント `self.user_id`、送信者 `user_id`） | いいえ |
| `enable` | bool | `true` | アダプターの有効化スイッチ | いいえ |
| `ws_token` | string | `""` | Web パネル WebSocket 注入の認証 token；空の場合はすべての ws 注入接続を拒否（クローズコード 1008）し warning を記録 | はい（Web パネル使用時） |
| `host` | string | `127.0.0.1` | Web サービスのリッスンアドレス；フレームワーク `ErisPulse.server.host` が明示的な非ワイルドカードアドレスの場合はフレームワーク値を優先して使用、ワイルドカード（`0.0.0.0`/`::`/空）の場合は本キーを使用 | いいえ |

## プラットフォーム拡張フィールド（イベント）

変換後のすべてのイベントは、標準フィールドに加えて常に以下を伴う：

| フィールド | 型 | 意味 | 必須条件 |
|------|------|------|----------|
| `sandbox_raw` | object | 変換前の元のサンドボックスイベント辞書（Web パネルが送信した元のフィールドを含む） | 変換成功時に必須 |
| `sandbox_raw_type` | string | 元のイベントの `type` 値（`message` / `notice` / `request`） | 変換成功時に必須 |

`self.platform` = `sandbox`、`self.user_id` = 設定の `self_id`。

### メッセージイベント（`type=message`）

`detail_type` は元の `message_type` から推論：`private` → `private`、それ以外（`group` を含む）→ `group`。

| フィールド | 型 | 意味 | 必須条件 |
|------|------|------|----------|
| `message_id` | string | イベントメッセージ ID（変換時に生成） | はい |
| `message` | array | OneBot12 メッセージセグメント配列；元の `message_segments` を優先、なければ `message` テキストから `text` セグメントを合成 | はい |
| `alt_message` | string | 元の `message` のプレーンテキスト | はい |
| `user_id` | string | 送信者 ID | はい |
| `user_nickname` | string | 送信者ニックネーム（元の `user_name`） | 元のに `user_name` がある場合 |
| `group_id` | string | グループ ID | `detail_type=group` の場合 |
| `group_name` | string | グループ名（元の `group_name`） | グループメッセージで元のに `group_name` がある場合 |

### 通知イベント（`type=notice`）

`detail_type` = 元の `notice_type`。対応済みタイプ：

| `detail_type` | 追加フィールド |
|---------------|----------|
| `group_member_increase` | `group_id` / `user_id` / `operator_id`、任意で `user_nickname` / `group_name` |
| `group_member_decrease` | 同上 |
| `friend_increase` | `user_id`、任意で `user_nickname` |

未知の `notice_type`：`type` / `detail_type` とプラットフォーム拡張フィールドのみ保持し、グループメンバーフィールドは合成しない。

### リクエストイベント（`type=request`）

`detail_type` = 元の `request_type`（`friend` / `group`）。

| フィールド | 型 | 意味 | 必須条件 |
|------|------|------|----------|
| `user_id` | string | 申請者 ID | はい |
| `comment` | string | 申請の付記 | はい（省略時は空文字列） |
| `request_id` | string | 申請識別子、`request_id` > `flag` > `id` の順で取得 | 元のの 3 つのいずれかが存在する場合；すべてなければ合成しない |
| `group_id` | string | グループ ID | `detail_type=group` の場合 |
| `group_name` | string | グループ名 | グループ申請で元のに `group_name` がある場合 |

リクエスト操作は `Request DSL` 経由：`accept()` / `reject()` はサンドボックス内で承認成功をシミュレートし標準レスポンスを返す；`request_id` がない場合は `34001` を返す。

### メタイベント

Web クライアントの接続/切断時に `emit_meta` で `connect` / `disconnect` を報告し、接続中は 30 秒ごとに `heartbeat` を報告する。

### 非対応の動作

- 未登録の元のイベント `type`：`convert()` が `None` を返し、イベントは破棄される
- サンドボックスは実際のプラットフォームイベントを生成しない；イベントはすべて Web パネルまたは内部グループ管理動作から注入される

## 送信能力（Send DSL）

標準の `text` / `image` / `face` / `audio` / `record` / `video` / `file` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml` セグメントは元の形式でセッション記録に書き込まれる；`at` / `reply` 修飾は `mention` / `mention_all` / `reply` セグメントとして先頭に挿入される。

| 能力 | 意味 | 非対応の動作 |
|------|------|------------|
| `Raw_ob12` | メッセージセグメントをそのままセッション記録に書き込み（`message_segments`） | 配列/辞書以外の内容は `text` セグメントとしてラップ |
| 純粋な `node` リスト | 自動的に `MergeForward` へルーティングし、折りたたみ HTML カードにレンダリングして `html` セグメントとして送信 | ノードに有効なテキストがない場合は `10006` を返す |
| 混合リスト内の `node` セグメント | 「ニックネーム: 本文」のプレーンテキストセグメントに降格（内容は失われない） | — |
| 未知の `message_type` | `text` セグメントに降格 | — |

## API 拡張

標準アクションに加え、`call_api` はサンドボックス独自エンドポイントに対応：

| エンドポイント | パラメーター | 意味 | 非対応の動作 |
|------|------|------|------------|
| `get_commands` | — | 可視コマンドを返す：`prefix` / `prefixes` / `commands`（`name` / `help` / `usage` / `group` / `hidden` / `aliases`）/ `total` | コマンドシステム無効時は空リストとデフォルトプレフィックス `/` を返す |
| `send_msg` | `target_type`（`user`/`group`）、`target_id`、`message_type`、`content`、`filename`、`at_user_ids`、`at_all`、`reply_message_id` | セッション記録に書き込み Web パネルへブロードキャスト；`data.message_id` はそのセッション内のメッセージ連番 | 未知のエンドポイントは `10002` を返す |

`message_type` の値：`text` / `image` / `face` / `audio` / `record` / `video` / `file` / `raw_ob12` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml`。

## Web パネルプロトコル（`/sandbox/ws`）

接続認証：WebSocket ハンドシェイクにはクエリパラメーター `?token=<ws_token>` が必須で、設定 `SandboxAdapter.ws_token` と定数時間で比較する；`ws_token` が未設定（空）または不一致の場合は接続を拒否（クローズコード `1008`）し warning を記録、接続を登録せず上りメッセージも一切処理しない。内蔵 Web UI はページ URL `?token=`、localStorage またはプロンプト入力で token を取得；1008 クローズ時は保存済み token を消去し、再接続時に再度入力を促す。

リッスンアドレス：デフォルト `127.0.0.1`（ループバックのみ）。フレームワーク `ErisPulse.server.host` が明示的な非ワイルドカードアドレスの場合はフレームワーク値を使用；ワイルドカード（`0.0.0.0` / `::` / 空）の場合は `SandboxAdapter.host` を使用し、ルートサーバーが既に実行中の場合は `router.reload`（ErisPulse >= 2.9.0）でリッスンアドレスを収束させる；利用不可の場合は警告のみ。外部アクセスには `SandboxAdapter.host = "0.0.0.0"` を明示的に設定する。

クライアント上り（`type`）：

| タイプ | データ | 意味 |
|------|------|------|
| `send_message` | `user_id` / `user_name` / `message_type` / `message` / `message_segments` / `group_id` / `group_name` | 仮想ユーザーの身分でメッセージを送信し、標準イベントに変換して emit |
| `load_messages` | `contact_id` / `contact_type` | 指定セッションの履歴を取得（`messages_loaded`） |
| `call_api` | `endpoint` + パラメーター | アダプターの `call_api` をプロキシ呼び出しし、`api_response` を返送 |
| `create_group` | `group_name` / `members` | 仮想グループを作成（`group_created`） |
| `manage_group` | `action`（`add_member`/`remove_member`）/ `group_id` / `user_id` / `user_name` | メンバー変動を行い `notice` イベントを合成（`group_updated`） |

サーバー下り `type`：`init` / `message` / `api_response` / `messages_loaded` / `group_created` / `group_updated` / `error`。