"""
Kubernetes client initialisation and helper wrappers.

Tries in-cluster config first (OKE pod), falls back to KUBECONFIG for
local development.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from kubernetes import client, config
from kubernetes.client.rest import ApiException

logger = logging.getLogger(__name__)

# Module-level singletons, initialised once by init_k8s_client()
_core_v1: Optional[client.CoreV1Api] = None
_apps_v1: Optional[client.AppsV1Api] = None


def init_k8s_client() -> None:
    """Load cluster credentials. Call once at startup."""
    global _core_v1, _apps_v1

    kubeconfig = os.getenv("KUBECONFIG")
    if kubeconfig:
        logger.info("Loading kubeconfig from %s", kubeconfig)
        config.load_kube_config(config_file=kubeconfig)
    else:
        logger.info("Loading in-cluster Kubernetes config")
        config.load_incluster_config()

    _core_v1 = client.CoreV1Api()
    _apps_v1 = client.AppsV1Api()
    logger.info("Kubernetes client ready")


def core_v1() -> client.CoreV1Api:
    if _core_v1 is None:
        raise RuntimeError("K8s client not initialised – call init_k8s_client() first")
    return _core_v1


def apps_v1() -> client.AppsV1Api:
    if _apps_v1 is None:
        raise RuntimeError("K8s client not initialised – call init_k8s_client() first")
    return _apps_v1


# ── Pods ─────────────────────────────────────────────────────────────────────

def list_pods(namespace: str = "default") -> list[client.V1Pod]:
    """Return all pods in *namespace*."""
    return core_v1().list_namespaced_pod(namespace=namespace).items


def get_pod(name: str, namespace: str = "default") -> client.V1Pod:
    return core_v1().read_namespaced_pod(name=name, namespace=namespace)


def get_pod_logs(
    name: str,
    namespace: str = "default",
    container: Optional[str] = None,
    tail_lines: int = 100,
) -> str:
    """Return the last *tail_lines* log lines for *name*."""
    kwargs: dict = {"tail_lines": tail_lines}
    if container:
        kwargs["container"] = container
    return core_v1().read_namespaced_pod_log(
        name=name, namespace=namespace, **kwargs
    )


# ── Namespaces ───────────────────────────────────────────────────────────────

def list_namespaces() -> list[client.V1Namespace]:
    return core_v1().list_namespace().items


# ── Deployments ──────────────────────────────────────────────────────────────

def list_deployments(namespace: str = "default") -> list[client.V1Deployment]:
    return apps_v1().list_namespaced_deployment(namespace=namespace).items


def get_deployment(name: str, namespace: str = "default") -> client.V1Deployment:
    return apps_v1().read_namespaced_deployment(name=name, namespace=namespace)


def scale_deployment(name: str, replicas: int, namespace: str = "default") -> client.V1Deployment:
    patch = {"spec": {"replicas": replicas}}
    return apps_v1().patch_namespaced_deployment(
        name=name, namespace=namespace, body=patch
    )


def restart_deployment(name: str, namespace: str = "default") -> client.V1Deployment:
    """Trigger a rollout restart by patching the pod template annotation."""
    import datetime

    patch = {
        "spec": {
            "template": {
                "metadata": {
                    "annotations": {
                        "kubectl.kubernetes.io/restartedAt": datetime.datetime.utcnow().isoformat() + "Z"
                    }
                }
            }
        }
    }
    return apps_v1().patch_namespaced_deployment(
        name=name, namespace=namespace, body=patch
    )


def update_deployment_image(
    name: str, image: str, namespace: str = "default", container_index: int = 0
) -> client.V1Deployment:
    """Update the container image for a deployment."""
    deployment = get_deployment(name, namespace)
    deployment.spec.template.spec.containers[container_index].image = image
    return apps_v1().replace_namespaced_deployment(
        name=name, namespace=namespace, body=deployment
    )


def pod_phase_emoji(phase: Optional[str]) -> str:
    return {
        "Running": ":large_green_circle:",
        "Pending": ":large_yellow_circle:",
        "Succeeded": ":white_check_mark:",
        "Failed": ":red_circle:",
        "Unknown": ":white_circle:",
    }.get(phase or "Unknown", ":white_circle:")
