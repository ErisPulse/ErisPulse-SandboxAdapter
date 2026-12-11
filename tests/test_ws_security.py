"""Web 面板 ws 注入鉴权与监听地址默认值契约（离线）。

不读取用户 config、不发起网络请求；WebSocket 与 router 均为桩对象。
"""

import asyncio
from types import SimpleNamespace

from SandboxAdapter.Core import DEFAULT_WEB_HOST, SandboxAdapter, SandboxConfig


class _StubLogger:
    def __init__(self):
        self.warnings = []
        self.infos = []
        self.errors = []

    def warning(self, msg, *a, **k):
        self.warnings.append(str(msg))

    def info(self, msg, *a, **k):
        self.infos.append(str(msg))

    def error(self, msg, *a, **k):
        self.errors.append(str(msg))

    def debug(self, msg, *a, **k):
        pass


class _StubWebSocket:
    def __init__(self, token=None, incoming=None):
        self.query_params = {} if token is None else {"token": token}
        self.closed_with = None
        self.sent = []
        self._incoming = list(incoming or [])

    async def close(self, code=1000):
        self.closed_with = code

    async def send_text(self, text):
        self.sent.append(text)

    async def receive_text(self):
        await asyncio.sleep(0)
        if self._incoming:
            return self._incoming.pop(0)
        from fastapi import WebSocketDisconnect

        raise WebSocketDisconnect()


class _OfflineSandboxAdapter(SandboxAdapter):
    """离线桩：config 返回固定实例，不触碰配置存储"""

    @property
    def config(self):
        return self._stub_config


def _make_adapter(ws_token=""):
    ad = _OfflineSandboxAdapter.__new__(_OfflineSandboxAdapter)
    ad._stub_config = SandboxConfig(ws_token=ws_token)
    ad.logger = _StubLogger()
    ad._web_connections = []
    ad.self_id = "sandbox_bot"
    ad.dispatched = []

    async def _emit_meta(*a, **k):
        pass

    async def _dispatch(raw):
        ad.dispatched.append(raw)

    async def _heartbeat():
        await asyncio.sleep(3600)

    ad.emit_meta = _emit_meta
    ad._handle_web_message_safe = _dispatch
    ad._heartbeat_loop = _heartbeat
    return ad


def test_ws_rejected_when_token_unset():
    ad = _make_adapter(ws_token="")
    ws = _StubWebSocket(token="anything")
    asyncio.run(ad._web_ws_handler(ws))
    assert ws.closed_with == 1008
    assert ad._web_connections == []
    assert ad.dispatched == []
    assert any("ws_token" in w for w in ad.logger.warnings)


def test_ws_rejected_when_token_missing():
    ad = _make_adapter(ws_token="secret")
    ws = _StubWebSocket(token=None)
    asyncio.run(ad._web_ws_handler(ws))
    assert ws.closed_with == 1008
    assert ad._web_connections == []


def test_ws_rejected_when_token_mismatch():
    ad = _make_adapter(ws_token="secret")
    ws = _StubWebSocket(token="wrong")
    asyncio.run(ad._web_ws_handler(ws))
    assert ws.closed_with == 1008
    assert ad._web_connections == []
    assert ad.dispatched == []


def test_ws_accepted_with_matching_token():
    import SandboxAdapter.Core as core_mod

    ad = _make_adapter(ws_token="secret")
    ws = _StubWebSocket(token="secret", incoming=['{"type":"send_message"}'])
    original_spawn = core_mod.spawn_background
    core_mod.spawn_background = None
    try:
        asyncio.run(ad._web_ws_handler(ws))
    finally:
        core_mod.spawn_background = original_spawn
    assert ws.closed_with is None
    assert ws.sent  # init 帧已下发
    assert ad.dispatched == ['{"type":"send_message"}']
    assert ad._web_connections == []  # 断开后清理


def test_default_host_is_loopback():
    assert SandboxConfig().host == DEFAULT_WEB_HOST == "127.0.0.1"


def test_resolve_host_defaults_to_loopback():
    ad = _make_adapter()
    assert ad._resolve_web_host({}) == "127.0.0.1"
    assert ad._resolve_web_host({"host": "0.0.0.0"}) == "127.0.0.1"
    assert ad._resolve_web_host({"host": ""}) == "127.0.0.1"


def test_resolve_host_explicit_framework_host_wins():
    ad = _make_adapter()
    assert ad._resolve_web_host({"host": "192.168.1.5"}) == "192.168.1.5"


def test_resolve_host_sandbox_override():
    ad = _make_adapter()
    ad._stub_config.host = "0.0.0.0"
    assert ad._resolve_web_host({"host": "0.0.0.0"}) == "0.0.0.0"
    ad._stub_config.host = "10.0.0.2"
    assert ad._resolve_web_host({}) == "10.0.0.2"


def test_start_reloads_wildcard_bind_to_loopback():
    ad = _make_adapter()
    reloaded = {}

    async def _reload(host=None, **k):
        reloaded["host"] = host
        return True

    router_stub = SimpleNamespace(base_url="http://0.0.0.0:8000", reload=_reload)
    ad.sdk = SimpleNamespace(
        config=SimpleNamespace(getConfig=lambda key, default=None: {}),
        lifecycle=SimpleNamespace(register=lambda *a, **k: None),
    )
    ad._setup_dashboard_view_registration = lambda: None

    async def _register_routes():
        pass

    ad.register_routes = _register_routes
    import SandboxAdapter.Core as core_mod

    original_router = core_mod.router
    core_mod.router = router_stub
    try:
        asyncio.run(ad.start())
    finally:
        core_mod.router = original_router
    assert reloaded.get("host") == "127.0.0.1"