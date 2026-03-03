"""
Slash-command handlers for Kubernetes operations that mutate cluster state.

Commands
--------
/scale <deployment> <replicas> [namespace]  – scale a deployment
/restart <deployment> [namespace]           – rollout restart a deployment
/deploy <deployment> <image> [namespace]    – update a deployment's container image
"""
from __future__ import annotations

import logging

from kubernetes.client.rest import ApiException
from slack_bolt import App

from k8s import client as k8s
from k8s.slack_utils import deployment_blocks, error_block, success_block
from state.pod_store import get_user_namespace
from state.roles import require_permission

logger = logging.getLogger(__name__)


def register_operation_handlers(app: App) -> None:

    @app.command("/scale")
    @require_permission("scale")
    def handle_scale(ack, say, command, logger=logger):
        ack()
        args = (command.get("text") or "").split()
        user_id = command["user_id"]
        if len(args) < 2:
            say(blocks=error_block("Usage: `/scale <deployment> <replicas> [namespace]`"))
            return

        dep_name, raw_replicas = args[0], args[1]
        namespace = args[2] if len(args) > 2 else get_user_namespace(user_id)

        try:
            replicas = int(raw_replicas)
        except ValueError:
            say(blocks=error_block(f"`{raw_replicas}` is not a valid replica count."))
            return

        if replicas < 0:
            say(blocks=error_block("Replica count cannot be negative."))
            return

        try:
            dep = k8s.scale_deployment(dep_name, replicas, namespace)
            say(blocks=success_block(
                f"Scaled `{dep_name}` to *{replicas}* replica(s) in `{namespace}`."
            ) + deployment_blocks(dep))
        except ApiException as exc:
            logger.error("scale_deployment(%s/%s, %d): %s", namespace, dep_name, replicas, exc)
            say(blocks=error_block(
                f"Could not scale `{dep_name}` in `{namespace}`: {exc.reason}"
            ))

    @app.command("/restart")
    @require_permission("restart")
    def handle_restart(ack, say, command, logger=logger):
        ack()
        args = (command.get("text") or "").split()
        user_id = command["user_id"]
        if not args:
            say(blocks=error_block("Usage: `/restart <deployment> [namespace]`"))
            return

        dep_name = args[0]
        namespace = args[1] if len(args) > 1 else get_user_namespace(user_id)

        try:
            dep = k8s.restart_deployment(dep_name, namespace)
            say(blocks=success_block(
                f"Rollout restart triggered for `{dep_name}` in `{namespace}`."
            ) + deployment_blocks(dep))
        except ApiException as exc:
            logger.error("restart_deployment(%s/%s): %s", namespace, dep_name, exc)
            say(blocks=error_block(
                f"Could not restart `{dep_name}` in `{namespace}`: {exc.reason}"
            ))

    @app.command("/deploy")
    @require_permission("deploy")
    def handle_deploy(ack, say, command, logger=logger):
        ack()
        args = (command.get("text") or "").split()
        user_id = command["user_id"]
        if len(args) < 2:
            say(blocks=error_block(
                "Usage: `/deploy <deployment> <image> [namespace]`\n"
                "Example: `/deploy api iad.ocir.io/mynamespace/api:v1.2.3`"
            ))
            return

        dep_name, image = args[0], args[1]
        namespace = args[2] if len(args) > 2 else get_user_namespace(user_id)

        try:
            dep = k8s.update_deployment_image(dep_name, image, namespace)
            say(blocks=success_block(
                f"Updated `{dep_name}` image to `{image}` in `{namespace}`."
            ) + deployment_blocks(dep))
        except ApiException as exc:
            logger.error("update_deployment_image(%s/%s, %s): %s", namespace, dep_name, image, exc)
            say(blocks=error_block(
                f"Could not update `{dep_name}` in `{namespace}`: {exc.reason}"
            ))
