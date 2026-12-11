"""配置声明形态契约（离线）：基类归属、默认值与键集合。

不读取用户 config、不发起网络请求；仅断言类声明与 dataclass 默认值。
"""

from dataclasses import fields, is_dataclass

from ErisPulse.Core.Bases import BaseConfig

from SandboxAdapter.Core import SandboxAdapter

# 已发布全局配置键，不得改名
CONFIG_KEYS = {"self_id", "enable", "ws_token", "host"}


def test_config_is_baseconfig_subclass():
    cls = SandboxAdapter.ConfigClass
    assert cls is not None
    assert is_dataclass(cls)
    assert issubclass(cls, BaseConfig)


def test_config_defaults_unchanged():
    cfg = SandboxAdapter.ConfigClass()
    assert cfg.self_id == "sandbox_bot"
    assert cfg.enable is True
    assert cfg.ws_token == ""
    assert cfg.host == "127.0.0.1"


def test_config_key_set_unchanged():
    names = {f.name for f in fields(SandboxAdapter.ConfigClass)}
    assert names == CONFIG_KEYS
    assert not any(n.startswith("_") for n in names)
