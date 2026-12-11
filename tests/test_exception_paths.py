"""异常路径：emit 超时/坏帧/清理失败的留痕与软降级（离线桩，不触网不读用户 config）。"""

import asyncio
import logging
from types import SimpleNamespace

import pytest

from SandboxAdapter.Converter import SandboxConverter
from SandboxAdapter.Core import SandboxAdapter


def _make_adapter():
    ad = SandboxAdapter.__new__(SandboxAdapter)
    ad.logger = logging.getLogger("sandbox.test.exception")
    ad.self_id = "sandbox_bot"
    ad.user_messages = {}
    ad.group_messages = {}
    ad._save_persisted_data = lambda: None
    return ad


@pytest.mark.asyncio
async def test_emit_timeout_warns_without_crash(monkeypatch, caplog):
    """超时：事件分发挂起时按类常量超时，warning 留痕且不抛出。"""
    ad = _make_adapter()
    monkeypatch.setattr(SandboxAdapter, "EMIT_TIMEOUT", 0.01)

    async def hang(event):
        await asyncio.sleep(3600)

    ad.sdk = SimpleNamespace(adapter=SimpleNamespace(emit=hang))
    ad.convert = lambda raw: {
        "id": "evt-1", "type": "message", "detail_type": "private",
    }
    with caplog.at_level(logging.DEBUG):
        await ad._handle_web_message(
            '{"type":"send_message","data":{"user_id":"u1","message":"hi"}}'
        )
    assert any(
        r.levelno == logging.WARNING and "emit 超时" in r.message
        for r in caplog.records
    )
    assert not any(r.levelno >= logging.ERROR for r in caplog.records)


@pytest.mark.asyncio
async def test_bad_json_frame_logged_without_raw_content(caplog):
    """坏响应：非 JSON 帧 error 留痕但不打印原始报文（可能含注入 token）。"""
    ad = _make_adapter()
    secret_frame = '{"token": "super-secret-value", broken'
    with caplog.at_level(logging.DEBUG):
        await ad._handle_web_message(secret_frame)
    assert any(
        r.levelno == logging.ERROR and "JSON 解析失败" in r.message
        for r in caplog.records
    )
    assert all("super-secret-value" not in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_heartbeat_cancel_logs_debug(monkeypatch, caplog):
    """断线清理：心跳任务取消时 debug 留痕，不抛出 CancelledError。"""
    ad = _make_adapter()
    monkeypatch.setattr(SandboxAdapter, "HEARTBEAT_INTERVAL", 3600)

    async def noop_meta(*a, **k):
        pass

    ad.emit_meta = noop_meta
    with caplog.at_level(logging.DEBUG):
        task = asyncio.create_task(ad._heartbeat_loop())
        await asyncio.sleep(0)
        task.cancel()
        await task
    assert any("心跳任务已取消" in r.message for r in caplog.records)


def test_dashboard_unregister_failure_logs_debug(caplog):
    """清理路径：Dashboard 视窗注销失败 debug 留痕，不阻塞关闭。"""
    ad = _make_adapter()

    def broken_unregister(view_id):
        raise RuntimeError("stub unregister broken")

    ad.sdk = SimpleNamespace(
        module=SimpleNamespace(_loaded_modules={"Dashboard": object()}),
        Dashboard=SimpleNamespace(unregister_view=broken_unregister),
    )
    with caplog.at_level(logging.DEBUG):
        ad._unregister_dashboard_view()
    assert any("视窗注销失败" in r.message for r in caplog.records)


def test_converter_bad_bytes_soft_degrade(caplog):
    """坏响应：非 UTF-8 字节字段置空软降级，debug 留痕不打印字节内容。"""
    conv = SandboxConverter("sandbox_bot")
    with caplog.at_level(logging.DEBUG):
        cleaned = conv._clean_message_segments(
            [{"type": "text", "data": {"text": b"\xff\xfe\x00bad"}}]
        )
    assert cleaned[0]["data"]["text"] == ""
    assert any("UTF-8 解码失败" in r.message for r in caplog.records)