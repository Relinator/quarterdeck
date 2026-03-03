"""Unit tests for state/pod_store.py."""
import importlib

import pytest


@pytest.fixture(autouse=True)
def isolated_store(tmp_path, monkeypatch):
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    monkeypatch.setenv("DEFAULT_NAMESPACE", "default")
    import state.pod_store as ps
    importlib.reload(ps)
    ps.load_pod_store()
    yield ps


def test_default_namespace(isolated_store):
    ps = isolated_store
    assert ps.get_user_namespace("U001") == "default"


def test_set_user_namespace(isolated_store):
    ps = isolated_store
    ps.set_user_namespace("U001", "production")
    assert ps.get_user_namespace("U001") == "production"


def test_pin_and_get_pods(isolated_store):
    ps = isolated_store
    ps.pin_pod("U001", "my-pod-abc")
    ps.pin_pod("U001", "my-pod-def")
    assert "my-pod-abc" in ps.get_pinned_pods("U001")
    assert "my-pod-def" in ps.get_pinned_pods("U001")


def test_pin_deduplicates(isolated_store):
    ps = isolated_store
    ps.pin_pod("U001", "my-pod")
    ps.pin_pod("U001", "my-pod")
    assert ps.get_pinned_pods("U001").count("my-pod") == 1


def test_unpin_pod(isolated_store):
    ps = isolated_store
    ps.pin_pod("U001", "my-pod")
    removed = ps.unpin_pod("U001", "my-pod")
    assert removed is True
    assert "my-pod" not in ps.get_pinned_pods("U001")


def test_unpin_nonexistent(isolated_store):
    ps = isolated_store
    assert ps.unpin_pod("U001", "ghost-pod") is False


def test_store_persists(isolated_store, tmp_path):
    ps = isolated_store
    ps.set_user_namespace("U002", "staging")
    ps.pin_pod("U002", "frontend-abc")
    import json
    data = json.loads((tmp_path / "pod_store.json").read_text())
    assert data["user_namespaces"]["U002"] == "staging"
    assert "frontend-abc" in data["pinned_pods"]["U002"]
