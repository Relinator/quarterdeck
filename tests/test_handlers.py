"""
Integration-style tests for Slack command handlers using mocks.

We test the handler logic without a live Kubernetes cluster or Slack connection
by patching k8s.client functions and asserting on the blocks passed to `say`.
"""
from __future__ import annotations

import importlib
import types
from unittest.mock import MagicMock, patch

import pytest


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    import state.roles as r
    import state.pod_store as ps
    importlib.reload(r)
    importlib.reload(ps)
    r.load_roles()
    ps.load_pod_store()
    # Grant the test user admin rights so permission checks pass
    r.set_role("UTEST", "admin")
    yield


def _make_command(text: str = "", user_id: str = "UTEST") -> dict:
    return {"text": text, "user_id": user_id}


def _ack():
    pass


# ── Pod handler tests ─────────────────────────────────────────────────────────

class TestPodsHandler:
    def _get_handler(self):
        from handlers.pods import register_pod_handlers
        app = MagicMock()
        handlers: dict = {}

        def fake_command(name):
            def decorator(func):
                handlers[name] = func
                return func
            return decorator

        app.command.side_effect = fake_command
        register_pod_handlers(app)
        return handlers

    def test_pods_lists_pods(self):
        mock_pod = MagicMock()
        mock_pod.metadata.name = "web-abc"
        mock_pod.status.phase = "Running"
        mock_pod.status.container_statuses = []
        mock_pod.spec.containers = [MagicMock()]

        handlers = self._get_handler()
        say = MagicMock()

        with patch("k8s.client.list_pods", return_value=[mock_pod]):
            handlers["/pods"](ack=_ack, say=say, command=_make_command("default"))

        say.assert_called_once()
        blocks = say.call_args.kwargs["blocks"]
        assert any("web-abc" in str(b) for b in blocks)

    def test_pods_api_error(self):
        from kubernetes.client.rest import ApiException
        handlers = self._get_handler()
        say = MagicMock()

        with patch("k8s.client.list_pods", side_effect=ApiException(status=403, reason="Forbidden")):
            handlers["/pods"](ack=_ack, say=say, command=_make_command("default"))

        say.assert_called_once()
        blocks = say.call_args.kwargs["blocks"]
        assert any("Error" in str(b) or "error" in str(b).lower() for b in blocks)


# ── Log handler tests ─────────────────────────────────────────────────────────

class TestLogsHandler:
    def _get_handler(self):
        from handlers.logs import register_log_handlers
        app = MagicMock()
        handlers: dict = {}

        def fake_command(name):
            def decorator(func):
                handlers[name] = func
                return func
            return decorator

        app.command.side_effect = fake_command
        register_log_handlers(app)
        return handlers

    def test_logs_returned(self):
        handlers = self._get_handler()
        say = MagicMock()

        with patch("k8s.client.get_pod_logs", return_value="line1\nline2\n"):
            handlers["/pod-logs"](
                ack=_ack, say=say,
                command=_make_command("my-pod --namespace default --lines 50")
            )

        say.assert_called_once()
        blocks = say.call_args.kwargs["blocks"]
        assert any("line1" in str(b) for b in blocks)

    def test_logs_no_pod_name(self):
        handlers = self._get_handler()
        say = MagicMock()
        handlers["/pod-logs"](ack=_ack, say=say, command=_make_command(""))
        say.assert_called_once()
        blocks = say.call_args.kwargs["blocks"]
        assert any("Error" in str(b) or "Usage" in str(b) for b in blocks)


# ── Operations handler tests ──────────────────────────────────────────────────

class TestOperationsHandler:
    def _get_handler(self):
        from handlers.operations import register_operation_handlers
        app = MagicMock()
        handlers: dict = {}

        def fake_command(name):
            def decorator(func):
                handlers[name] = func
                return func
            return decorator

        app.command.side_effect = fake_command
        register_operation_handlers(app)
        return handlers

    def test_scale_valid(self):
        mock_dep = MagicMock()
        mock_dep.metadata.name = "api"
        mock_dep.metadata.namespace = "default"
        mock_dep.spec.replicas = 3
        mock_dep.status.ready_replicas = 3
        mock_dep.spec.template.spec.containers = [MagicMock(image="myimage:latest")]

        handlers = self._get_handler()
        say = MagicMock()

        with patch("k8s.client.scale_deployment", return_value=mock_dep):
            handlers["/scale"](ack=_ack, say=say, command=_make_command("api 3 default"))

        say.assert_called_once()
        blocks = say.call_args.kwargs["blocks"]
        assert any("Scaled" in str(b) for b in blocks)

    def test_scale_invalid_replicas(self):
        handlers = self._get_handler()
        say = MagicMock()
        handlers["/scale"](ack=_ack, say=say, command=_make_command("api notanumber"))
        say.assert_called_once()
        blocks = say.call_args.kwargs["blocks"]
        assert any("Error" in str(b) or "not a valid" in str(b).lower() for b in blocks)

    def test_scale_missing_args(self):
        handlers = self._get_handler()
        say = MagicMock()
        handlers["/scale"](ack=_ack, say=say, command=_make_command("api"))
        say.assert_called_once()
        blocks = say.call_args.kwargs["blocks"]
        assert any("Usage" in str(b) or "Error" in str(b) for b in blocks)
