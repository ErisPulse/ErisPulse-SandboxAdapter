"""platform-features.md 与实现同步（离线）。

文档缺失或平台扩展字段未落文档时失败；不读取用户 config、不发起网络请求。
"""

from pathlib import Path

from SandboxAdapter import __version__
from SandboxAdapter.Converter import SandboxConverter

DOC = Path(__file__).resolve().parent.parent / "platform-features.md"


def test_platform_features_doc_exists():
    assert DOC.is_file(), "缺少 platform-features.md"


def test_platform_features_records_version():
    text = DOC.read_text(encoding="utf-8")
    assert f"对应模块版本: {__version__}" in text


def test_converter_emits_documented_extension_fields():
    event = SandboxConverter("bot_1").convert(
        {"type": "message", "message_type": "private", "user_id": "u1", "message": "hi"}
    )
    assert event is not None
    assert "sandbox_raw" in event and "sandbox_raw_type" in event

    text = DOC.read_text(encoding="utf-8")
    assert "sandbox_raw" in text
    assert "sandbox_raw_type" in text
