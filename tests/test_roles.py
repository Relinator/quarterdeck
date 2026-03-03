"""Unit tests for state/roles.py."""
import json
import os
import tempfile
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    """Point STATE_DIR at a temp directory and reset module state between tests."""
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    # Force module to re-read the env var
    import importlib
    import state.roles as roles_mod
    importlib.reload(roles_mod)
    yield roles_mod


def test_grant_and_get_role(isolated_state):
    roles = isolated_state
    roles.set_role("U001", "admin")
    assert roles.get_role("U001") == "admin"


def test_unknown_role_raises(isolated_state):
    roles = isolated_state
    with pytest.raises(ValueError, match="Unknown role"):
        roles.set_role("U001", "superadmin")


def test_revoke_role(isolated_state):
    roles = isolated_state
    roles.set_role("U001", "viewer")
    removed = roles.revoke_role("U001")
    assert removed is True
    assert roles.get_role("U001") is None


def test_revoke_nonexistent_role(isolated_state):
    roles = isolated_state
    assert roles.revoke_role("U999") is False


def test_has_permission_viewer(isolated_state):
    roles = isolated_state
    roles.set_role("U002", "viewer")
    assert roles.has_permission("U002", "view_pods") is True
    assert roles.has_permission("U002", "scale") is False


def test_has_permission_operator(isolated_state):
    roles = isolated_state
    roles.set_role("U003", "operator")
    assert roles.has_permission("U003", "scale") is True
    assert roles.has_permission("U003", "manage_roles") is False


def test_has_permission_admin(isolated_state):
    roles = isolated_state
    roles.set_role("U004", "admin")
    for perm in ("view_pods", "view_logs", "view_namespaces", "scale", "restart", "deploy", "manage_roles"):
        assert roles.has_permission("U004", perm) is True


def test_no_role_no_permission(isolated_state):
    roles = isolated_state
    assert roles.has_permission("U999", "view_pods") is False


def test_roles_persist_to_disk(isolated_state, tmp_path):
    roles = isolated_state
    roles.set_role("U010", "operator")
    roles_file = tmp_path / "roles.json"
    assert roles_file.exists()
    data = json.loads(roles_file.read_text())
    assert data["U010"] == "operator"


def test_admin_count(isolated_state):
    roles = isolated_state
    assert roles.admin_count() == 0
    roles.set_role("U100", "admin")
    roles.set_role("U101", "admin")
    roles.set_role("U102", "viewer")
    assert roles.admin_count() == 2
