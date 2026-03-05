"""
Slash-command handlers for deployment inspection.

Commands
--------
/deployments [namespace]                 – list deployments in a namespace
/deployment-describe <deployment> [namespace] – describe a single deployment
"""
from __future__ import annotations

import logging

from kubernetes.client.rest import ApiException
from slack_bolt import App

from k8s import client as k8s
from k8s.slack_utils import deployments_blocks, error_block
from state.pod_store import get_user_namespace
from state.roles import require_permission

logger = logging.getLogger(__name__)


def register_deployment_handlers(app: App) -> None:

    @app.command("/deployments")
    @require_permission("view_deployments")
    def handle_deployments(ack, say, command, logger=logger):
        ack()
        text = (command.get("text") or "").strip()
        user_id = command["user_id"]
        namespace = text or get_user_namespace(user_id)
        try:
            deployments = k8s.list_deployments(namespace)
            say(blocks=deployments_blocks(deployments, namespace))
        except ApiException as exc:
            logger.error("list_deployments(%s): %s", namespace, exc)
            say(blocks=error_block(f"Could not list deployments in `{namespace}`: {exc.reason}"))

    @app.command("/deployment-describe")
    @require_permission("view_deployments")
    def handle_deployment_describe(ack, say, command, logger=logger):
        ack()
        args = (command.get("text") or "").split()
        user_id = command["user_id"]
        if not args:
            say(blocks=error_block("Usage: `/deployment-describe <deployment-name> [namespace]`"))
            return
        deployment_name = args[0]
        namespace = args[1] if len(args) > 1 else get_user_namespace(user_id)
        try:
            deployment = k8s.get_deployment(deployment_name, namespace)
            desired = deployment.spec.replicas or 0
            ready = (deployment.status.ready_replicas or 0) if deployment.status else 0
            available = (deployment.status.available_replicas or 0) if deployment.status else 0
            updated = (deployment.status.updated_replicas or 0) if deployment.status else 0
            
            containers = deployment.spec.template.spec.containers
            container_info = []
            for container in containers:
                container_info.append(f"  • `{container.name}`: `{container.image}`")
            
            text = (
                f"*Deployment* `{deployment_name}` in `{namespace}`\n\n"
                f"*Replicas:* {ready}/{desired} ready, {available} available, {updated} updated\n"
                f"*Containers:*\n" + "\n".join(container_info)
            )
            
            # Add selector labels if present
            if deployment.spec.selector and deployment.spec.selector.match_labels:
                labels = ", ".join(f"`{k}={v}`" for k, v in deployment.spec.selector.match_labels.items())
                text += f"\n*Selector:* {labels}"
            
            say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}])
        except ApiException as exc:
            say(blocks=error_block(f"`{deployment_name}` not found in `{namespace}`: {exc.reason}"))
