"""入口点适配器在未注入 sdk 时可直接实例化（兼容矩阵 smoke 契约）。"""

from SandboxAdapter import SandboxAdapter


def test_instantiate_without_sdk(tmp_path, monkeypatch):
    """sdk 缺省时构造与持久化加载不失败。"""
    monkeypatch.chdir(tmp_path)
    adapter = SandboxAdapter()
    assert adapter is not None
    assert adapter.storage is None
