"""Unit tests for k8s/client.py helpers (no live cluster needed)."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


def test_pod_phase_emoji_known():
    from k8s.client import pod_phase_emoji
    assert "green" in pod_phase_emoji("Running")
    assert "yellow" in pod_phase_emoji("Pending")
    assert "red" in pod_phase_emoji("Failed")
    assert "check" in pod_phase_emoji("Succeeded")


def test_pod_phase_emoji_unknown():
    from k8s.client import pod_phase_emoji
    assert pod_phase_emoji(None) == ":white_circle:"
    assert pod_phase_emoji("Evicted") == ":white_circle:"


def test_core_v1_raises_before_init():
    import importlib
    import k8s.client as kc
    # Reset the global
    kc._core_v1 = None
    with pytest.raises(RuntimeError, match="not initialised"):
        kc.core_v1()


def test_apps_v1_raises_before_init():
    import k8s.client as kc
    kc._apps_v1 = None
    with pytest.raises(RuntimeError, match="not initialised"):
        kc.apps_v1()


def test_list_pods_calls_api():
    import k8s.client as kc

    mock_api = MagicMock()
    mock_api.list_namespaced_pod.return_value.items = ["pod1", "pod2"]
    kc._core_v1 = mock_api

    result = kc.list_pods("staging")
    mock_api.list_namespaced_pod.assert_called_once_with(namespace="staging")
    assert result == ["pod1", "pod2"]


def test_scale_deployment_sends_patch():
    import k8s.client as kc

    mock_api = MagicMock()
    kc._apps_v1 = mock_api

    kc.scale_deployment("my-deploy", 5, "prod")
    mock_api.patch_namespaced_deployment.assert_called_once_with(
        name="my-deploy",
        namespace="prod",
        body={"spec": {"replicas": 5}},
    )


def test_restart_deployment_patches_annotation():
    import k8s.client as kc

    mock_api = MagicMock()
    kc._apps_v1 = mock_api

    kc.restart_deployment("my-deploy", "prod")
    call_kwargs = mock_api.patch_namespaced_deployment.call_args
    body = call_kwargs.kwargs["body"]
    assert "restartedAt" in body["spec"]["template"]["metadata"]["annotations"].get(
        "kubectl.kubernetes.io/restartedAt", "restartedAt"
    )
