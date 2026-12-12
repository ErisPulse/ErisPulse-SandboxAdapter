"""get_status 契约：未启动时返回结构化未运行状态，不抛异常（离线桩）。"""

import asyncio
import logging
from types import SimpleNamespace

from SandboxAdapter.Core import SandboxAdapter


def _make_adapter():
    ad = SandboxAdapter.__new__(SandboxAdapter)
    ad.logger = logging.getLogger("sandbox.test.status")
    ad.config = SimpleNamespace(self_id="sandbox_bot")
    return ad


def test_get_status_without_start_returns_offline():
    """未执行 __init__/start 的实例调用 get_status：返回 ok 响应且 online=False"""
    ad = _make_adapter()
    resp = asyncio.run(SandboxAdapter.Api(ad).get_status())
    assert resp["status"] == "ok"
    assert resp["retcode"] == 0
    assert resp["data"]["good"] is False
    assert resp["data"]["bots"][0]["online"] is False
    assert resp["data"]["bots"][0]["self"] == {"platform": "sandbox", "user_id": "sandbox_bot"}


def test_get_status_reflects_running_flag():
    """_running 置 True 时 get_status 报告在线"""
    ad = _make_adapter()
    ad._running = True
    resp = asyncio.run(SandboxAdapter.Api(ad).get_status())
    assert resp["data"]["good"] is True
    assert resp["data"]["bots"][0]["online"] is True
