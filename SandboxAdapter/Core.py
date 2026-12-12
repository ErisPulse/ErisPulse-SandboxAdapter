import asyncio
import hmac
import html as _html
import json
import os
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List

from ErisPulse import sdk
from ErisPulse.Core import router
from ErisPulse.Core.Bases import BaseConfig
from ErisPulse.runtime.tasks import spawn_background

__version__ = "4.2.7"

# 软依赖的框架最低版本（运行时检测，仅提示不强制）
MIN_FRAMEWORK_VERSION = (2, 7, 1)

# Web 服务默认监听地址（仅本地回环；SandboxAdapter.host 可覆盖）
DEFAULT_WEB_HOST = "127.0.0.1"

# 视为通配监听的框架 server host 取值
_WILDCARD_HOSTS = ("", "0.0.0.0", "::")

# ws 鉴权失败关闭码（RFC 6455 policy violation）
_WS_AUTH_CLOSE_CODE = 1008


def _forward_node_text(node: Dict) -> str:
    """提取合并转发节点 content 中全部 text 段文本（段间直接连接）"""
    data = node.get("data") or {}
    return "".join(
        str(seg.get("data", {}).get("text") or "")
        for seg in (data.get("content") or [])
        if isinstance(seg, dict) and seg.get("type") == "text"
    )


def _forward_nodes_plain(nodes, separator: str = "\n") -> str:
    """合并转发节点降级纯文本：每条「昵称: 正文」"""
    lines = []
    for node in nodes if isinstance(nodes, list) else [nodes]:
        if not isinstance(node, dict):
            continue
        data = node.get("data") or {}
        nickname = str(data.get("nickname") or "").strip()
        text = _forward_node_text(node).strip()
        if nickname and text:
            lines.append(f"{nickname}: {text}")
        elif text:
            lines.append(text)
    return separator.join(lines)


def _build_forward_html(nodes, title: str = "合并聊天记录") -> str:
    """渲染合并转发折叠 HTML 卡片（<details> 折叠 + CSS 系统色，自动适配明暗主题）"""
    bubbles = []
    for node in nodes if isinstance(nodes, list) else [nodes]:
        if not isinstance(node, dict):
            continue
        data = node.get("data") or {}
        nickname = str(data.get("nickname") or "")
        text = _forward_node_text(node).strip()
        if not text:
            continue
        body = _html.escape(text).replace("\n", "<br>")
        bubbles.append(
            '<div style="margin:8px 0;padding:10px 12px;border:1px solid GrayText;border-radius:8px;'
            'background:Canvas;color:CanvasText;">'
            '<div style="font-size:12px;line-height:1.4;margin-bottom:6px;color:GrayText;">'
            f"<strong>{_html.escape(nickname)}</strong></div>"
            '<div style="font-size:14px;line-height:1.6;word-break:break-word;color:CanvasText;">' + body + "</div></div>"
        )
    if not bubbles:
        return ""
    return (
        '<div style="color:CanvasText;color-scheme:light dark;">'
        '<details style="width:100%;box-sizing:border-box;border:1px solid GrayText;border-radius:10px;'
        'background:Canvas;color:CanvasText;overflow:hidden;">'
        '<summary style="list-style:none;cursor:pointer;padding:10px 12px;background:Canvas;'
        'border-bottom:1px solid GrayText;font-size:14px;font-weight:600;color:CanvasText;">'
        f"{_html.escape(title)}</summary>"
        '<div style="padding:8px 10px;">' + "".join(bubbles) + "</div></details></div>"
    )


from fastapi import WebSocket, WebSocketDisconnect  # noqa: E402


@dataclass
class SandboxConfig(BaseConfig):
    """沙箱全局配置

    `self_id` 与 `enable` 为已发布配置键，不得改名或改语义。
    """

    self_id: str = field(
        default="sandbox_bot",
        metadata={"description": "沙箱机器人ID", "required": False},
    )
    enable: bool = field(
        default=True,
        metadata={"description": "是否启用", "required": False},
    )
    ws_token: str = field(
        default="",
        metadata={
            "description": "Web 面板 WebSocket 注入鉴权 token（必填；留空拒绝所有 ws 注入）",
            "required": True,
            "secret": True,
            "ui": {"widget": "password"},
        },
    )
    host: str = field(
        default=DEFAULT_WEB_HOST,
        metadata={
            "description": "Web 服务监听地址（默认仅本地回环；需对外访问时设为 0.0.0.0）",
            "required": False,
        },
    )


class SandboxAdapter(sdk.BaseAdapter):
    min_sdk_version = "2.7.1"

    _platform = "sandbox"
    ConfigClass = SandboxConfig

    # ==================== 行为参数（集中定义） ====================
    # 心跳 meta 事件间隔（秒）：_heartbeat_loop 的发送周期
    HEARTBEAT_INTERVAL = 30
    # 事件 emit 超时（秒）：_handle_web_message 等待模块系统分发的上限
    EMIT_TIMEOUT = 30.0

    # ==================== Api DSL（最小集） ====================

    class Api(sdk.BaseAdapter.Api):
        """Sandbox 标准 API 动作实现（最小集）"""

        async def get_self_info(self) -> dict:
            ad = self._adapter
            return ad.make_response(
                data={"user_id": str(getattr(ad.config, "self_id", "")), "user_name": "sandbox"}
            )

        async def get_status(self) -> dict:
            ad = self._adapter
            bots = [{
                "self": {"platform": ad.platform, "user_id": str(getattr(ad.config, "self_id", ""))},
                "online": ad._running,
            }]
            return ad.make_response(data={"good": bots[0]["online"], "bots": bots})

        async def get_version(self) -> dict:
            from . import __version__

            return self._adapter.make_response(
                data={"impl": "ErisPulse-SandboxAdapter", "version": __version__, "onebot_version": "12"}
            )

        async def get_supported_actions(self) -> dict:
            actions = {"get_self_info", "get_status", "get_version", "get_supported_actions"}
            return self._adapter.make_response(data=sorted(actions))

    class Send(sdk.BaseAdapter.Send):
        def Text(self, text: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="text",
                    content=text,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Image(self, file: str, summary: str = None):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="image",
                    content=file,
                    summary=summary,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Face(self, face_id: int):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="face",
                    content=str(face_id),
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Recall(self, message_id: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="recall",
                    content=f"撤回消息 {message_id}",
                )
            )
            self._reset_modifiers()
            return task

        def Raw_ob12(self, message, **kwargs):
            # node 段解析：纯 node 列表自动路由合并转发；混合列表降级为纯文本
            if isinstance(message, dict) and message.get("type") == "node":
                message = [message]
            if isinstance(message, list) and message and all(
                isinstance(seg, dict) and seg.get("type") == "node" for seg in message
            ):
                return asyncio.create_task(
                    self._do_send_merge_forward([seg for seg in message])
                )
            if isinstance(message, list):
                message = [
                    {"type": "text", "data": {"text": _forward_nodes_plain(seg)}}
                    if isinstance(seg, dict) and seg.get("type") == "node"
                    else seg
                    for seg in message
                ]

            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="raw_ob12",
                    content=message,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Json(self, json_data: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="json",
                    content=json_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Xml(self, xml_data: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="xml",
                    content=xml_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Music(self, platform: str, id: str, title: str = None):
            music_data = {
                "type": "custom",
                "url": f"https://music.163.com/song/media/outer/url?id={id}.mp3",
                "audio": f"https://music.163.com/song/media/outer/url?id={id}.mp3",
                "title": title or f"音乐 {id}",
                "image": "https://webstatic.mihoyo.com/upload/static-resource/2022/02/23/6c7839055a7b6e3d8d8d8d8d8d8d8d_6966302954083748595.png",
            }
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="music",
                    content=music_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Record(self, file: str, magic: bool = False):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="record",
                    content=file,
                    magic=magic,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Voice(self, file: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="audio",
                    content=file,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Video(self, file: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="video",
                    content=file,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def HTML(self, html_data: str):
            """HTML 别名：与标准 Send 方法命名（全大写）保持一致"""
            return self.Html(html_data)

        def Html(self, html_data: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="html",
                    content=html_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def MergeForward(self, nodes, title: str = "合并聊天记录"):
            """发送合并转发消息（渲染为折叠 HTML 卡片，html 通道发出）

            :param nodes: go-cqhttp 扩展的 OneBot v11 合并转发节点数组（或单节点 dict）
            :param title: 折叠卡标题
            :return: asyncio.Task
            """
            if isinstance(nodes, dict):
                nodes = [nodes]
            return asyncio.create_task(
                self._do_send_merge_forward(
                    [n for n in nodes if isinstance(n, dict)], title
                )
            )

        async def _do_send_merge_forward(self, nodes, title: str = "合并聊天记录"):
            html = _build_forward_html(nodes, title)
            if not html:
                return self._adapter.make_error(
                    retcode=10006, message="MergeForward: 节点无有效文本内容"
                )
            result = await self._adapter.call_api(
                endpoint="send_msg",
                target_type=self._target_type,
                target_id=self._target_id,
                message_type="html",
                content=html,
                at_user_ids=self._at_user_ids,
                at_all=self._at_all,
                reply_message_id=self._reply_message_id,
            )
            self._reset_modifiers()
            return result

        def Markdown(self, markdown_data: str):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="markdown",
                    content=markdown_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Dice(self):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="dice",
                    content="",
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Rps(self):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="rps",
                    content="",
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Location(
            self, lat: float, lon: float, title: str = None, content: str = None
        ):
            location_data = {
                "lat": lat,
                "lon": lon,
                "title": title or "",
                "content": content or "",
            }
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="location",
                    content=location_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Poke(self, user_id: str, type: str = "poke"):
            poke_data = {"user_id": user_id, "type": type}
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="poke",
                    content=poke_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def Share(self, url: str, title: str, content: str = None, image: str = None):
            share_data = {
                "url": url,
                "title": title,
                "content": content or title,
                "image": image or "",
            }
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="share",
                    content=share_data,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def File(self, file: str, filename: str = None):
            task = asyncio.create_task(
                self._adapter.call_api(
                    endpoint="send_msg",
                    target_type=self._target_type,
                    target_id=self._target_id,
                    message_type="file",
                    content=file,
                    filename=filename,
                    at_user_ids=self._at_user_ids,
                    at_all=self._at_all,
                    reply_message_id=self._reply_message_id,
                )
            )
            self._reset_modifiers()
            return task

        def _reset_modifiers(self):
            self._at_user_ids = []
            self._reply_message_id = None
            self._at_all = False

    class Request(sdk.BaseAdapter.Request):
        """沙箱请求操作（无真实平台，模拟审批成功便于下游联调 approve()/reject()）"""

        async def _do_accept(self, **kwargs) -> dict:
            if not self._request_id:
                return self._adapter.make_error(retcode=34001, message="缺少 request_id")
            return self._adapter.make_response()

        async def _do_reject(self, **kwargs) -> dict:
            if not self._request_id:
                return self._adapter.make_error(retcode=34001, message="缺少 request_id")
            return self._adapter.make_response()

    def __init__(self, sdk=None):
        super().__init__(sdk)
        self.storage = getattr(sdk, "storage", None)

        self.self_id = self.config.self_id

        self.user_messages: Dict[str, List[Dict]] = {}
        self.groups: Dict[str, Dict] = {}
        self.group_messages: Dict[str, List[Dict]] = {}
        self._web_connections: List[WebSocket] = []

        self.convert = self._setup_converter()
        self._load_persisted_data()

    def _setup_converter(self):
        from .Converter import SandboxConverter

        converter = SandboxConverter(self.self_id)
        return converter.convert

    def _load_persisted_data(self):
        if self.storage is None:
            return
        try:
            persisted_messages = self.storage.get("sandbox:user_messages", {})
            if persisted_messages:
                self.user_messages = self._clean_for_serialization(persisted_messages)
                total_messages = sum(len(msgs) for msgs in self.user_messages.values())
                self._get_logger().info(
                    f"从存储加载了 {total_messages} 条消息，共 {len(self.user_messages)} 个用户"
                )
        except Exception as e:
            self._get_logger().warning(f"加载用户消息数据失败: {e}")

        try:
            persisted_groups = self.storage.get("sandbox:groups", {})
            if persisted_groups:
                self.groups = self._clean_for_serialization(persisted_groups)
                self._get_logger().info(f"从存储加载了 {len(self.groups)} 个群组")
        except Exception as e:
            self._get_logger().warning(f"加载群组数据失败: {e}")

        try:
            persisted_group_messages = self.storage.get("sandbox:group_messages", {})
            if persisted_group_messages:
                self.group_messages = self._clean_for_serialization(
                    persisted_group_messages
                )
                total_group_msgs = sum(
                    len(msgs) for msgs in self.group_messages.values()
                )
                self._get_logger().info(
                    f"从存储加载了 {total_group_msgs} 条群组消息，共 {len(self.group_messages)} 个群组"
                )
        except Exception as e:
            self._get_logger().warning(f"加载群组消息数据失败: {e}")

    def _clean_for_serialization(self, data):
        if isinstance(data, (str, int, float, bool, type(None))):
            return data
        elif isinstance(data, bytes):
            try:
                decoded = data.decode("utf-8")
                self._get_logger().debug(
                    f"_clean_for_serialization: bytes 值已按 utf-8 解码为字符串（{len(data)} 字节）"
                )
                return decoded
            except UnicodeDecodeError:
                import base64

                try:
                    encoded = base64.b64encode(data).decode("utf-8")
                    self._get_logger().debug(
                        f"_clean_for_serialization: bytes 值 utf-8 解码失败，已转为 base64 字符串（{len(data)} 字节）"
                    )
                    return encoded
                except Exception:
                    self._get_logger().debug("_clean_for_serialization: bytes 值转换失败，已替换为空字符串")
                    return ""
        elif isinstance(data, dict):
            return {
                key: self._clean_for_serialization(value) for key, value in data.items()
            }
        elif isinstance(data, list):
            return [self._clean_for_serialization(item) for item in data]
        else:
            return str(data)

    def _save_persisted_data(self):
        if self.storage is None:
            return
        try:
            messages_to_save = {}
            for user_id, msgs in self.user_messages.items():
                messages_to_save[user_id] = msgs[-1000:] if len(msgs) > 1000 else msgs

            messages_to_save = self._clean_for_serialization(messages_to_save)
            self.storage.set("sandbox:user_messages", messages_to_save)

            total_messages = sum(len(msgs) for msgs in messages_to_save.values())
            self._get_logger().debug(f"保存了 {total_messages} 条消息")

            groups_to_save = self._clean_for_serialization(self.groups)
            self.storage.set("sandbox:groups", groups_to_save)

            group_messages_to_save = {}
            for group_id, msgs in self.group_messages.items():
                group_messages_to_save[group_id] = (
                    msgs[-1000:] if len(msgs) > 1000 else msgs
                )
            group_messages_to_save = self._clean_for_serialization(
                group_messages_to_save
            )
            self.storage.set("sandbox:group_messages", group_messages_to_save)
        except Exception as e:
            self._get_logger().error(f"保存数据失败: {e}")
            import traceback

            self._get_logger().error(f"详细错误: {traceback.format_exc()}")

    async def call_api(self, endpoint: str, **params):
        # 单账户适配器：剔除多账户字段，避免泄漏到平台参数
        params.pop("account_id", None)
        params.pop("_account_id", None)

        if endpoint == "get_commands":
            return await self._handle_get_commands()

        elif endpoint == "send_msg":
            target_type = params.get("target_type", "user")
            target_id = params.get("target_id", "")
            message_type = params.get("message_type", "text")
            content = params.get("content", "")
            filename = params.get("filename", None)

            at_user_ids = params.get("at_user_ids", [])
            at_all = params.get("at_all", False)
            reply_message_id = params.get("reply_message_id", None)

            message_segments = self._build_message_segments(
                message_type, content, at_user_ids, at_all, reply_message_id, filename
            )

            chat_type = "group" if target_type == "group" else "private"

            message = {
                "type": "message",
                "message_type": chat_type,
                "user_id": self.self_id,
                "user_name": "机器人",
                "target_id": target_id,
                "message": content,
                "message_type_detail": message_type,
                "message_segments": message_segments,
                "timestamp": int(time.time()),
            }

            if chat_type == "group":
                message["group_id"] = target_id
                group_info = self.groups.get(target_id, {})
                message["group_name"] = group_info.get("group_name", "")

            message = self._clean_for_serialization(message)

            if chat_type == "group":
                if target_id not in self.group_messages:
                    self.group_messages[target_id] = []
                self.group_messages[target_id].append(message)
            else:
                if target_id not in self.user_messages:
                    self.user_messages[target_id] = []
                self.user_messages[target_id].append(message)

            self._save_persisted_data()

            await self._broadcast_to_web(
                {
                    "type": "message",
                    "data": message,
                }
            )

            if chat_type == "group":
                msg_index = len(self.group_messages.get(target_id, []))
            else:
                msg_index = len(self.user_messages.get(target_id, []))

            return self.make_response(
                data={"message_id": str(msg_index)},
                message_id=str(msg_index),
            )

        return self.make_error(retcode=10002, message="未知的API端点")

    def _build_message_segments(
        self, message_type, content, at_user_ids, at_all, reply_message_id, filename=None
    ):
        message_segments = []

        if message_type == "text":
            message_segments = [{"type": "text", "data": {"text": content}}]
        elif message_type == "image":
            message_segments = [{"type": "image", "data": {"file": content}}]
        elif message_type == "face":
            message_segments = [{"type": "face", "data": {"id": content}}]
        elif message_type == "audio":
            message_segments = [{"type": "audio", "data": {"file": content}}]
        elif message_type == "record":
            message_segments = [{"type": "record", "data": {"file": content}}]
        elif message_type == "video":
            message_segments = [{"type": "video", "data": {"file": content}}]
        elif message_type == "file":
            file_data = {"file": content}
            if filename:
                file_data["filename"] = filename
            message_segments = [{"type": "file", "data": file_data}]
        elif message_type == "raw_ob12":
            if isinstance(content, list):
                message_segments = list(content)
            elif isinstance(content, dict):
                message_segments = [content]
            else:
                message_segments = [{"type": "text", "data": {"text": str(content)}}]
        elif message_type == "dice":
            dice_value = random.randint(1, 6)
            message_segments = [{"type": "dice", "data": {"result": str(dice_value)}}]
        elif message_type == "rps":
            rps_types = ["石头", "剪刀", "布"]
            rps_value = random.choice(rps_types)
            message_segments = [{"type": "rps", "data": {"result": rps_value}}]
        elif message_type == "location":
            if isinstance(content, dict):
                message_segments = [{"type": "location", "data": content}]
            else:
                message_segments = [{"type": "text", "data": {"text": str(content)}}]
        elif message_type == "poke":
            if isinstance(content, dict):
                message_segments = [{"type": "poke", "data": content}]
            else:
                message_segments = [{"type": "text", "data": {"text": str(content)}}]
        elif message_type == "share":
            if isinstance(content, dict):
                message_segments = [{"type": "share", "data": content}]
            else:
                message_segments = [{"type": "text", "data": {"text": str(content)}}]
        elif message_type == "music":
            if isinstance(content, dict):
                message_segments = [{"type": "music", "data": content}]
            else:
                message_segments = [{"type": "text", "data": {"text": str(content)}}]
        elif message_type == "html":
            message_segments = [{"type": "html", "data": {"data": content}}]
        elif message_type == "markdown":
            message_segments = [{"type": "markdown", "data": {"data": content}}]
        elif message_type == "json":
            message_segments = [{"type": "json", "data": {"data": content}}]
        elif message_type == "xml":
            message_segments = [{"type": "xml", "data": {"data": content}}]
        else:
            message_segments = [{"type": "text", "data": {"text": str(content)}}]

        final_segments = []

        if reply_message_id:
            final_segments.append(
                {
                    "type": "reply",
                    "data": {"message_id": reply_message_id},
                }
            )
            final_segments.append(
                {
                    "type": "text",
                    "data": {"text": " "},
                }
            )

        if at_all:
            final_segments.append(
                {
                    "type": "mention_all",
                    "data": {},
                }
            )
            final_segments.append(
                {
                    "type": "text",
                    "data": {"text": " "},
                }
            )

        for user_id in at_user_ids:
            final_segments.append(
                {
                    "type": "mention",
                    "data": {"user_id": user_id},
                }
            )
            final_segments.append(
                {
                    "type": "text",
                    "data": {"text": " "},
                }
            )

        final_segments.extend(message_segments)

        return final_segments

    async def _broadcast_to_web(self, data: Dict):
        if not self._web_connections:
            return

        cleaned_data = self._clean_for_serialization(data)
        message = json.dumps(cleaned_data, ensure_ascii=False)
        disconnected = []

        for ws in self._web_connections:
            try:
                await ws.send_text(message)
            except Exception as e:
                self.logger.warning(f"向网页发送消息失败: {e}")
                disconnected.append(ws)

        for ws in disconnected:
            if ws in self._web_connections:
                self._web_connections.remove(ws)

    async def _web_ws_handler(self, websocket: WebSocket):
        expected_token = getattr(self.config, "ws_token", "") or ""
        provided_token = websocket.query_params.get("token", "")
        if not expected_token:
            self.logger.warning(
                "[Sandbox] 未配置 ws_token，拒绝 WebSocket 注入连接"
                "（请设置 SandboxAdapter.ws_token 后重试）"
            )
            await websocket.close(code=_WS_AUTH_CLOSE_CODE)
            return
        if not hmac.compare_digest(
            str(provided_token).encode("utf-8"), str(expected_token).encode("utf-8")
        ):
            self.logger.warning("[Sandbox] WebSocket token 不匹配，拒绝连接")
            await websocket.close(code=_WS_AUTH_CLOSE_CODE)
            return

        self._web_connections.append(websocket)
        self.logger.info("网页客户端已连接")

        await self.emit_meta(
            "connect", self.self_id, user_name="SandboxBot", nickname="沙箱机器人"
        )

        initial_data = {
            "type": "init",
            "data": {
                "self_id": self.self_id,
            },
        }
        cleaned_data = self._clean_for_serialization(initial_data)
        await websocket.send_text(json.dumps(cleaned_data, ensure_ascii=False))

        heartbeat_task = spawn_background(self._heartbeat_loop()) if spawn_background is not None else asyncio.create_task(self._heartbeat_loop())

        try:
            while True:
                data = await websocket.receive_text()
                self.logger.debug(f"[Sandbox] 收到WebSocket消息: {data[:200]}")
                asyncio.create_task(self._handle_web_message_safe(data))
                self.logger.debug("[Sandbox] 已创建消息处理任务")
        except WebSocketDisconnect:
            self.logger.info("网页客户端断开连接")
        except Exception as e:
            self.logger.error(f"WebSocket 处理异常: {e}")
            import traceback

            self.logger.error(f"详细错误: {traceback.format_exc()}")
        finally:
            heartbeat_task.cancel()
            if websocket in self._web_connections:
                self._web_connections.remove(websocket)
            await self.emit_meta("disconnect", self.self_id)

    async def _heartbeat_loop(self):
        """周期发送 heartbeat meta 事件；任务取消时 debug 留痕后退出"""
        try:
            while True:
                await asyncio.sleep(self.HEARTBEAT_INTERVAL)
                await self.emit_meta("heartbeat", self.self_id)
        except asyncio.CancelledError:
            # 连接关闭时心跳任务被取消，属正常清理路径
            self.logger.debug("[Sandbox] 心跳任务已取消")

    async def _handle_web_message_safe(self, raw_msg: str):
        try:
            await self._handle_web_message(raw_msg)
        except Exception as e:
            self.logger.error(f"[Sandbox] 后台消息处理任务异常: {e}")
            import traceback

            self.logger.error(f"详细错误: {traceback.format_exc()}")

    async def _handle_web_message(self, raw_msg: str):
        try:
            data = json.loads(raw_msg)
            msg_type = data.get("type")
            self.logger.info(f"[Sandbox] 处理消息类型: {msg_type}")

            if msg_type == "send_message":
                await self._handle_send_message(data.get("data", {}))
            elif msg_type == "load_messages":
                await self._handle_load_messages(data.get("data", {}))
            elif msg_type == "call_api":
                await self._handle_call_api(data.get("data", {}))
            elif msg_type == "create_group":
                await self._handle_create_group(data.get("data", {}))
            elif msg_type == "manage_group":
                await self._handle_manage_group(data.get("data", {}))

            self.logger.info(f"[Sandbox] 消息类型 {msg_type} 处理完成")
        except json.JSONDecodeError as e:
            # 原始帧可能携带注入 token，只记录长度与解析错误，不打印帧内容
            self.logger.error(f"JSON 解析失败(帧长度 {len(raw_msg)}): {e}")
        except Exception as e:
            self.logger.error(f"处理网页消息异常: {e}")
            import traceback

            self.logger.error(f"详细错误: {traceback.format_exc()}")

    async def _handle_send_message(self, message_data: Dict):
        user_id = message_data.get("user_id", "")
        user_name = message_data.get("user_name", "")
        message_type = message_data.get("message_type", "private")

        self.logger.info(
            f"[Sandbox] _handle_send_message 开始, user={user_name}({user_id}), type={message_type}"
        )

        raw_event = {
            "type": "message",
            "message_type": message_type,
            "user_id": user_id,
            "user_name": user_name,
            "message": message_data.get("message", ""),
            "message_type_detail": message_data.get("message_type_detail", "text"),
            "message_segments": message_data.get("message_segments", []),
            "target_id": self.self_id,
            "timestamp": int(time.time()),
        }

        if message_type == "group":
            group_id = message_data.get("group_id", "")
            group_name = message_data.get("group_name", "")
            raw_event["group_id"] = group_id
            raw_event["group_name"] = group_name
            raw_event["target_id"] = group_id

            if group_id not in self.group_messages:
                self.group_messages[group_id] = []
            self.group_messages[group_id].append(raw_event)
        else:
            if user_id not in self.user_messages:
                self.user_messages[user_id] = []
            self.user_messages[user_id].append(raw_event)

        self._save_persisted_data()

        onebot_event = self.convert(raw_event)

        if onebot_event:
            self.logger.info(
                f"[Sandbox] 开始 emit 事件到模块系统: {message_data.get('message', '')[:50]}"
            )
            try:
                await asyncio.wait_for(
                    self.sdk.adapter.emit(onebot_event), timeout=self.EMIT_TIMEOUT
                )
                self.logger.info("[Sandbox] emit 完成")
            except asyncio.TimeoutError:
                # emit 超时不重试（避免重复分发），warning 留痕后继续处理后续消息
                self.logger.warning(
                    f"[Sandbox] 事件 emit 超时({self.EMIT_TIMEOUT}s): "
                    f"type={onebot_event.get('type')} detail_type={onebot_event.get('detail_type')} "
                    f"id={onebot_event.get('id')}"
                )
            except Exception as e:
                self.logger.error(f"[Sandbox] emit 异常: {e}", exc_info=True)
        else:
            self.logger.warning("[Sandbox] convert 返回 None, 跳过 emit")

    async def _handle_load_messages(self, load_data: Dict):
        contact_id = load_data.get("contact_id", "")
        contact_type = load_data.get("contact_type", "private")

        if contact_type == "group":
            messages = self.group_messages.get(contact_id, [])
        else:
            messages = self.user_messages.get(contact_id, [])

        await self._broadcast_to_web(
            {
                "type": "messages_loaded",
                "data": {
                    "contact_id": contact_id,
                    "contact_type": contact_type,
                    "messages": messages,
                },
            }
        )

    async def _handle_get_commands(self):
        try:
            from ErisPulse.Core.Event import command as command_handler

            commands_dict = command_handler.get_visible_commands()

            commands_list = []
            for cmd_name, cmd_info in commands_dict.items():
                cmd_data = {
                    "name": cmd_name,
                    "help": cmd_info.get("help", ""),
                    "usage": cmd_info.get("usage", ""),
                    "group": cmd_info.get("group", ""),
                    "hidden": cmd_info.get("hidden", False),
                }

                aliases = [
                    alias
                    for alias, main_name in command_handler.aliases.items()
                    if main_name == cmd_name
                ]
                if aliases:
                    cmd_data["aliases"] = aliases

                commands_list.append(cmd_data)

            # prefix 可能是字符串或列表，统一返回主前缀和全部前缀
            raw_prefix = command_handler.prefix
            if isinstance(raw_prefix, list):
                all_prefixes = [str(p) for p in raw_prefix] if raw_prefix else ["/"]
                main_prefix = all_prefixes[0]
            else:
                all_prefixes = [str(raw_prefix)]
                main_prefix = str(raw_prefix)

            return self.make_response(
                data={
                    "prefix": main_prefix,
                    "prefixes": all_prefixes,
                    "commands": commands_list,
                    "total": len(commands_list),
                },
                message=f"获取了 {len(commands_list)} 个命令",
            )
        except ImportError:
            self.logger.warning("命令处理器模块未找到")
            return self.make_response(
                data={
                    "prefix": "/",
                    "commands": [],
                    "total": 0,
                },
                message="命令系统未启用",
            )
        except Exception as e:
            self.logger.error(f"获取命令列表失败: {e}")
            return self.make_error(
                retcode=-1,
                message=f"获取命令列表失败: {str(e)}",
            )

    async def _handle_call_api(self, api_data: Dict):
        endpoint = api_data.get("endpoint", "")

        if not endpoint:
            await self._broadcast_to_web(
                {
                    "type": "api_response",
                    "data": self.make_error(retcode=-1, message="缺少 endpoint 参数"),
                }
            )
            return

        try:
            result = await self.call_api(
                endpoint, **{k: v for k, v in api_data.items() if k != "endpoint"}
            )

            await self._broadcast_to_web(
                {
                    "type": "api_response",
                    "data": result,
                }
            )
        except Exception as e:
            self.logger.error(f"API 调用失败: {e}")
            await self._broadcast_to_web(
                {
                    "type": "api_response",
                    "data": self.make_error(
                        retcode=-1, message=f"API 调用失败: {str(e)}"
                    ),
                }
            )

    async def _handle_create_group(self, group_data: Dict):
        group_name = group_data.get("group_name", "未命名群组")
        members = group_data.get("members", [])

        group_id = f"g_{int(time.time())}_{uuid.uuid4().hex[:6]}"

        group_info = {
            "group_id": group_id,
            "group_name": group_name,
            "members": members,
            "created_at": int(time.time()),
        }

        self.groups[group_id] = group_info
        self._save_persisted_data()

        self.logger.info(
            f"[Sandbox] 创建群组: {group_name} ({group_id}), 成员: {members}"
        )

        await self._broadcast_to_web(
            {
                "type": "group_created",
                "data": group_info,
            }
        )

    async def _handle_manage_group(self, manage_data: Dict):
        action = manage_data.get("action", "")
        group_id = manage_data.get("group_id", "")
        user_id = manage_data.get("user_id", "")
        user_name = manage_data.get("user_name", "")

        if group_id not in self.groups:
            await self._broadcast_to_web(
                {
                    "type": "error",
                    "data": {"message": f"群组不存在: {group_id}"},
                }
            )
            return

        group_info = self.groups[group_id]

        if action == "add_member":
            if user_id not in group_info["members"]:
                group_info["members"].append(user_id)
                self._save_persisted_data()

                notice_event = {
                    "type": "notice",
                    "notice_type": "group_member_increase",
                    "group_id": group_id,
                    "group_name": group_info["group_name"],
                    "user_id": user_id,
                    "user_name": user_name,
                    "operator_id": self.self_id,
                }
                onebot_event = self.convert(notice_event)
                if onebot_event:
                    await self.sdk.adapter.emit(onebot_event)

                self.logger.info(
                    f"[Sandbox] 用户 {user_name}({user_id}) 加入群组 {group_info['group_name']}({group_id})"
                )

        elif action == "remove_member":
            if user_id in group_info["members"]:
                group_info["members"].remove(user_id)
                self._save_persisted_data()

                notice_event = {
                    "type": "notice",
                    "notice_type": "group_member_decrease",
                    "group_id": group_id,
                    "group_name": group_info["group_name"],
                    "user_id": user_id,
                    "user_name": user_name,
                    "operator_id": self.self_id,
                }
                onebot_event = self.convert(notice_event)
                if onebot_event:
                    await self.sdk.adapter.emit(onebot_event)

                self.logger.info(
                    f"[Sandbox] 用户 {user_name}({user_id}) 离开群组 {group_info['group_name']}({group_id})"
                )

        await self._broadcast_to_web(
            {
                "type": "group_updated",
                "data": self.groups[group_id],
            }
        )

    async def register_routes(self):
        router.register_websocket(
            "sandbox",
            "/ws",
            self._web_ws_handler,
        )

        async def serve_index():
            html_file = os.path.join(os.path.dirname(__file__), "static", "index.html")
            try:
                with open(html_file, "r", encoding="utf-8") as f:
                    html_content = f.read()
                from fastapi.responses import HTMLResponse

                return HTMLResponse(content=html_content, status_code=200)
            except Exception as e:
                self.logger.error(f"读取 HTML 文件失败: {e}")
                from fastapi.responses import HTMLResponse

                return HTMLResponse(
                    content=f"<h1>Error</h1><p>{str(e)}</p>", status_code=500
                )

        router.register_http_route(
            "sandbox",
            "/",
            serve_index,
            methods=["GET"],
        )

        self.logger.info("沙箱适配器路由已注册")

    def _is_dashboard_available(self):
        try:
            return "Dashboard" in self.sdk.module._loaded_modules
        except Exception as e:
            # 模块注册表不可读时按 Dashboard 不可用处理（软降级）
            self.logger.debug(f"[Sandbox] Dashboard 可用性探测失败(按不可用处理): {e}")
            return False

    def _try_register_dashboard_view(self):
        if not self._is_dashboard_available():
            return False
        try:
            dashboard = self.sdk.Dashboard
            dashboard.register_view(
                id="Sandbox",
                title="沙箱",
                title_en="Sandbox",
                icon_svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/></svg>',
                iframe_url="/sandbox/",
                group="group_tools",
            )
            self.logger.info("已注册 Dashboard 沙箱视窗")
            return True
        except Exception as e:
            self.logger.warning(f"Dashboard 视窗注册失败: {e}")
            return False

    def _setup_dashboard_view_registration(self):
        if self._try_register_dashboard_view():
            return

        async def _on_module_load(data):
            if (
                isinstance(data, dict)
                and data.get("module_name") == "Dashboard"
                and data.get("success")
            ):
                self._try_register_dashboard_view()
                self.sdk.lifecycle.unregister("module.load", _on_module_load)

        async def _on_init_complete(data):
            self._try_register_dashboard_view()
            self.sdk.lifecycle.unregister("core.init.complete", _on_init_complete)

        self.sdk.lifecycle.register("module.load", _on_module_load)
        self.sdk.lifecycle.register("core.init.complete", _on_init_complete)

    def _unregister_dashboard_view(self):
        if not self._is_dashboard_available():
            return
        try:
            self.sdk.Dashboard.unregister_view("Sandbox")
        except Exception as e:
            # 关闭期视窗注销属 best-effort 清理，失败不阻塞
            self.logger.debug(f"[Sandbox] Dashboard 视窗注销失败(忽略): {e}")

    def _resolve_web_host(self, server_config: dict) -> str:
        """解析 Web 服务生效监听地址

        框架 ``ErisPulse.server.host`` 为显式非通配地址时优先沿用；
        为通配（``0.0.0.0`` / ``::`` / 空）或未设置时取 ``SandboxAdapter.host``
        （默认 ``127.0.0.1``）。

        :param server_config: 框架 ``ErisPulse.server`` 配置节
        :return: 生效监听地址
        """
        framework_host = str(server_config.get("host", "") or "")
        if framework_host not in _WILDCARD_HOSTS:
            return framework_host
        return str(getattr(self.config, "host", "") or "") or DEFAULT_WEB_HOST

    async def _enforce_web_host(self, host: str):
        """将运行中的路由服务器监听地址收敛到 host（通配默认收敛为回环）

        依赖 ``router.reload``（ErisPulse >= 2.9.0）；不可用或失败时仅告警，
        不阻塞适配器启动。

        :param host: 生效监听地址
        """
        base_url = getattr(router, "base_url", "") or ""
        if not base_url:
            return
        try:
            from urllib.parse import urlparse

            current_host = urlparse(base_url).hostname or ""
        except Exception as e:
            # base_url 不可解析时跳过收敛，保持原监听地址
            self.logger.warning(f"[Sandbox] router.base_url 解析失败(跳过监听地址收敛): {e}")
            return
        if current_host == host:
            return
        reload_fn = getattr(router, "reload", None)
        if reload_fn is None:
            self.logger.warning(
                "[Sandbox] 当前 ErisPulse 不支持 router.reload（需 >= 2.9.0），"
                f"监听地址保持 {current_host}；请显式设置 ErisPulse.server.host"
            )
            return
        try:
            ok = await reload_fn(host=host)
            if ok:
                self.logger.info(f"[Sandbox] Web 服务监听地址已收敛为 {host}")
            else:
                self.logger.warning(
                    f"[Sandbox] 监听地址收敛到 {host} 失败，保持原地址 {current_host}"
                )
        except Exception as e:
            self.logger.warning(f"[Sandbox] 监听地址收敛异常，保持原地址: {e}")

    async def start(self):
        self.logger.info("正在启动沙箱适配器...")

        await self.register_routes()
        self._setup_dashboard_view_registration()

        server_config = self.sdk.config.getConfig("ErisPulse.server", {})
        host = self._resolve_web_host(server_config)
        port = server_config.get("port", 8000)

        await self._enforce_web_host(host)

        self.logger.info("沙箱适配器启动完成")
        self.logger.info(
            f"访问地址: http://{'localhost' if host in _WILDCARD_HOSTS else host}:{port}/sandbox/"
        )

    async def shutdown(self):
        self.logger.info("正在关闭沙箱适配器...")

        self._unregister_dashboard_view()

        router.unregister_websocket("sandbox", "/ws")
        router.unregister_http_route("sandbox", "/")

        for ws in self._web_connections:
            try:
                await ws.close()
            except Exception as e:
                self.logger.warning(f"关闭 WebSocket 连接失败: {e}")

        self._web_connections.clear()
        self.logger.info("沙箱适配器已关闭")
