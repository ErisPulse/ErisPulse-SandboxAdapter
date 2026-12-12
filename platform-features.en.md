[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Sandbox Platform Features

SandboxAdapter provides a virtual chat platform (web panel + WebSocket) for integration testing, replay, and demonstration of bot behavior without a real platform account.

---

## Document Info

- Module version: 4.2.7
- Maintainer: ErisPulse
- Last updated: 2026-12-11

## Basics

- Platform: in-process virtual message platform; messages sent from the web panel become platform events
- Adapter name: SandboxAdapter
- Multi-account: not supported (single account, `self_id` identifies the bot)
- Communication: Web UI page `/sandbox/` + WebSocket `/sandbox/ws`; events are converted internally by the adapter and emitted
- Session types: private, group
- Chain modifiers: `.At()` / `.AtAll()` / `.Reply()` etc. supported
- Message persistence: the latest 1000 session messages are written to framework storage (`sandbox:user_messages` / `sandbox:groups` / `sandbox:group_messages`)

## Configuration

| Key | Type | Default | Semantics | Required |
|----|------|--------|------|------|
| `self_id` | string | `sandbox_bot` | Sandbox bot user ID (event `self.user_id`, sender `user_id`) | No |
| `enable` | bool | `true` | Adapter enable switch | No |
| `ws_token` | string | `""` | Web panel WebSocket injection auth token; empty rejects all ws injection connections (close code 1008) and logs a warning | Yes (when using the web panel) |
| `host` | string | `127.0.0.1` | Web service listen address; when framework `ErisPulse.server.host` is an explicit non-wildcard address the framework value is used, otherwise (wildcard `0.0.0.0`/`::`/empty) this key applies | No |

## Platform Extension Fields (Events)

All converted events always carry, in addition to the standard fields:

| Field | Type | Semantics | Required when |
|------|------|------|----------|
| `sandbox_raw` | object | The original sandbox event dict before conversion (including raw fields submitted by the web panel) | Always on successful conversion |
| `sandbox_raw_type` | string | The original event's `type` value (`message` / `notice` / `request`) | Always on successful conversion |

`self.platform` = `sandbox`, `self.user_id` = configured `self_id`.

### Message events (`type=message`)

`detail_type` is inferred from the original `message_type`: `private` → `private`, anything else (including `group`) → `group`.

| Field | Type | Semantics | Required when |
|------|------|------|----------|
| `message_id` | string | Event message ID (generated at conversion) | Yes |
| `message` | array | OneBot12 message segment array; original `message_segments` takes priority, otherwise a `text` segment is synthesized from the `message` text | Yes |
| `alt_message` | string | Original `message` plain text | Yes |
| `user_id` | string | Sender ID | Yes |
| `user_nickname` | string | Sender nickname (original `user_name`) | When the original contains `user_name` |
| `group_id` | string | Group ID | When `detail_type=group` |
| `group_name` | string | Group name (original `group_name`) | Group messages whose original contains `group_name` |

### Notice events (`type=notice`)

`detail_type` = original `notice_type`. Wired types:

| `detail_type` | Additional fields |
|---------------|----------|
| `group_member_increase` | `group_id` / `user_id` / `operator_id`, optional `user_nickname` / `group_name` |
| `group_member_decrease` | Same as above |
| `friend_increase` | `user_id`, optional `user_nickname` |

Unknown `notice_type`: only `type` / `detail_type` and the platform extension fields are kept; no group member fields are synthesized.

### Request events (`type=request`)

`detail_type` = original `request_type` (`friend` / `group`).

| Field | Type | Semantics | Required when |
|------|------|------|----------|
| `user_id` | string | Requester ID | Yes |
| `comment` | string | Request comment | Yes (defaults to empty string) |
| `request_id` | string | Request identifier, taken in order `request_id` > `flag` > `id` | When any of the three exists in the original; not synthesized if none exists |
| `group_id` | string | Group ID | When `detail_type=group` |
| `group_name` | string | Group name | Group requests whose original contains `group_name` |

Request operations go through the `Request DSL`: `accept()` / `reject()` simulate a successful approval inside the sandbox and return standard responses; a missing `request_id` returns `34001`.

### Meta events

When the web client connects/disconnects, `connect` / `disconnect` are reported via `emit_meta`; while connected, `heartbeat` is reported every 30 seconds.

### Unsupported behavior

- Unregistered original event `type`: `convert()` returns `None` and the event is dropped
- The sandbox produces no real platform events; all events are injected by the web panel or internal group management actions

## Send Capabilities (Send DSL)

Standard `text` / `image` / `face` / `audio` / `record` / `video` / `file` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml` segments are written to the session record in their original form; `at` / `reply` modifiers are prepended as `mention` / `mention_all` / `reply` segments.

| Capability | Semantics | Unsupported behavior |
|------|------|------------|
| `Raw_ob12` | Message segments written verbatim to the session record (`message_segments`) | Non-array/dict content is wrapped as a `text` segment |
| Pure `node` list | Auto-routed to `MergeForward`, rendered as a collapsed HTML card and sent as an `html` segment | Returns `10006` when nodes have no valid text |
| `node` segments in mixed lists | Degraded to "nickname: body" plain text segments (content preserved) | — |
| Unknown `message_type` | Degraded to a `text` segment | — |

## API Extensions

Besides standard actions, `call_api` supports sandbox custom endpoints:

| Endpoint | Parameters | Semantics | Unsupported behavior |
|------|------|------|------------|
| `get_commands` | — | Returns visible commands: `prefix` / `prefixes` / `commands` (`name` / `help` / `usage` / `group` / `hidden` / `aliases`) / `total` | Returns an empty list and default prefix `/` when the command system is disabled |
| `send_msg` | `target_type` (`user`/`group`), `target_id`, `message_type`, `content`, `filename`, `at_user_ids`, `at_all`, `reply_message_id` | Writes to the session record and broadcasts to the web panel; `data.message_id` is the message sequence number within that session | Unknown endpoints return `10002` |

`message_type` values: `text` / `image` / `face` / `audio` / `record` / `video` / `file` / `raw_ob12` / `dice` / `rps` / `location` / `poke` / `share` / `music` / `html` / `markdown` / `json` / `xml`.

## Web Panel Protocol (`/sandbox/ws`)

Connection auth: the WebSocket handshake must carry the query parameter `?token=<ws_token>`, compared in constant time against the configured `SandboxAdapter.ws_token`; when `ws_token` is unset (empty) or mismatched, the connection is rejected (close code `1008`) with a warning logged — the connection is not registered and no upstream messages are processed. The built-in Web UI obtains the token from the page URL `?token=`, localStorage, or a prompt; on a 1008 close it clears the stored token and prompts again on reconnect.

Listen address: default `127.0.0.1` (loopback only). When framework `ErisPulse.server.host` is an explicit non-wildcard address, the framework value is used; when it is a wildcard (`0.0.0.0` / `::` / empty), `SandboxAdapter.host` applies, and if the route server is already running the listen address is converged via `router.reload` (ErisPulse >= 2.9.0); when unavailable, only a warning is logged. For external access, explicitly set `SandboxAdapter.host = "0.0.0.0"`.

Client upstream (`type`):

| Type | Data | Semantics |
|------|------|------|
| `send_message` | `user_id` / `user_name` / `message_type` / `message` / `message_segments` / `group_id` / `group_name` | Send a message as a virtual user; converted to a standard event and emitted |
| `load_messages` | `contact_id` / `contact_type` | Fetch the history of a given session (`messages_loaded`) |
| `call_api` | `endpoint` + parameters | Proxy a call to the adapter's `call_api`, pushing back `api_response` |
| `create_group` | `group_name` / `members` | Create a virtual group (`group_created`) |
| `manage_group` | `action` (`add_member`/`remove_member`) / `group_id` / `user_id` / `user_name` | Member changes with synthesized `notice` events (`group_updated`) |

Server downstream `type`: `init` / `message` / `api_response` / `messages_loaded` / `group_created` / `group_updated` / `error`.