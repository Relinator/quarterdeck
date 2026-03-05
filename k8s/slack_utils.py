"""
Formatting helpers that turn Kubernetes objects into Slack Block Kit payloads.
"""
from __future__ import annotations

from typing import Any

from kubernetes import client

from k8s.client import pod_phase_emoji


def pods_blocks(pods: list[client.V1Pod], namespace: str) -> list[dict[str, Any]]:
    """Render a pod list as Slack blocks."""
    if not pods:
        return [
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"No pods found in `{namespace}`."},
            }
        ]

    rows = []
    for pod in pods:
        phase = pod.status.phase if pod.status else "Unknown"
        emoji = pod_phase_emoji(phase)
        ready_containers = sum(
            1
            for cs in (pod.status.container_statuses or [])
            if cs.ready
        )
        total_containers = len(pod.spec.containers)
        restarts = sum(
            cs.restart_count or 0
            for cs in (pod.status.container_statuses or [])
        )
        rows.append(
            f"{emoji} `{pod.metadata.name}` — {phase} "
            f"({ready_containers}/{total_containers} ready, {restarts} restarts)"
        )

    header = f"*Pods in `{namespace}`* ({len(pods)} total)"
    blocks: list[dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": f"Pods — {namespace}"}},
        {"type": "section", "text": {"type": "mrkdwn", "text": header}},
        {"type": "divider"},
    ]
    # Slack sections have a 3000-char limit; chunk rows.
    chunk: list[str] = []
    for row in rows:
        chunk.append(row)
        if len("\n".join(chunk)) > 2800:
            blocks.append(
                {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(chunk[:-1])}}
            )
            chunk = [chunk[-1]]
    if chunk:
        blocks.append(
            {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(chunk)}}
        )
    return blocks


def namespaces_blocks(namespaces: list[client.V1Namespace]) -> list[dict[str, Any]]:
    names = [f"`{ns.metadata.name}`" for ns in namespaces]
    return [
        {"type": "header", "text": {"type": "plain_text", "text": "Namespaces"}},
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "  •  ".join(names)},
        },
    ]


def deployments_blocks(deployments: list[client.V1Deployment], namespace: str) -> list[dict[str, Any]]:
    """Render a deployment list as Slack blocks."""
    if not deployments:
        return [
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"No deployments found in `{namespace}`."},
            }
        ]

    rows = []
    for dep in deployments:
        name = dep.metadata.name
        desired = dep.spec.replicas or 0
        ready = (dep.status.ready_replicas or 0) if dep.status else 0
        available = (dep.status.available_replicas or 0) if dep.status else 0
        
        # Status indicator
        if ready == desired and available == desired and desired > 0:
            emoji = ":large_green_circle:"
            status = "Ready"
        elif ready == 0 and desired > 0:
            emoji = ":red_circle:"
            status = "Unavailable"
        elif ready < desired:
            emoji = ":large_yellow_circle:"
            status = "Partial"
        else:
            emoji = ":white_circle:"
            status = "Unknown"
        
        rows.append(
            f"{emoji} `{name}` — {status} "
            f"({ready}/{desired} ready, {available} available)"
        )

    header = f"*Deployments in `{namespace}`* ({len(deployments)} total)"
    blocks: list[dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": f"Deployments — {namespace}"}},
        {"type": "section", "text": {"type": "mrkdwn", "text": header}},
        {"type": "divider"},
    ]
    # Slack sections have a 3000-char limit; chunk rows.
    chunk: list[str] = []
    for row in rows:
        chunk.append(row)
        if len("\n".join(chunk)) > 2800:
            blocks.append(
                {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(chunk[:-1])}}
            )
            chunk = [chunk[-1]]
    if chunk:
        blocks.append(
            {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(chunk)}}
        )
    return blocks


def logs_blocks(pod: str, logs: str, namespace: str, lines: int) -> list[dict[str, Any]]:
    # Slack code blocks max ~3000 chars; truncate gracefully.
    max_chars = 2800
    display = logs[-max_chars:] if len(logs) > max_chars else logs
    truncated = len(logs) > max_chars
    note = f"_(showing last {lines} lines, truncated to fit Slack)_\n" if truncated else ""
    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"Logs — {pod}"},
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"Namespace: `{namespace}`  |  Lines: {lines}"},
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"{note}```{display}```"},
        },
    ]


def deployment_blocks(dep: client.V1Deployment) -> list[dict[str, Any]]:
    name = dep.metadata.name
    ns = dep.metadata.namespace
    desired = dep.spec.replicas or 0
    ready = (dep.status.ready_replicas or 0) if dep.status else 0
    image = dep.spec.template.spec.containers[0].image if dep.spec.template.spec.containers else "unknown"
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"*Deployment* `{name}` in `{ns}`\n"
                    f"Replicas: {ready}/{desired} ready\n"
                    f"Image: `{image}`"
                ),
            },
        }
    ]


def error_block(message: str) -> list[dict[str, Any]]:
    return [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f":red_circle: *Error* — {message}"},
        }
    ]


def success_block(message: str) -> list[dict[str, Any]]:
    return [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f":white_check_mark: {message}"},
        }
    ]
