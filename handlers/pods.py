"""
Slash-command handlers for pod inspection.

Commands
--------
/pods [namespace]              – list pods in a namespace
/pod-describe <pod> [namespace] – describe a single pod
/pod-pin <pod>                 – pin a pod to your quick list
/pod-unpin <pod>               – remove a pod from your quick list
/pod-pins                      – show your pinned pods
"""
from __future__ import annotations

import logging

from kubernetes.client.rest import ApiException
from slack_bolt import App

from k8s import client as k8s
from k8s.slack_utils import error_block, pods_blocks, success_block
from state.pod_store import (
    get_pinned_pods,
    get_user_namespace,
    pin_pod,
    unpin_pod,
)
from state.roles import require_permission

logger = logging.getLogger(__name__)


def register_pod_handlers(app: App) -> None:

    @app.command("/pods")
    @require_permission("view_pods")
    def handle_pods(ack, say, command, logger=logger):
        ack()
        text = (command.get("text") or "").strip()
        user_id = command["user_id"]
        namespace = text or get_user_namespace(user_id)
        try:
            pods = k8s.list_pods(namespace)
            say(blocks=pods_blocks(pods, namespace))
        except ApiException as exc:
            logger.error("list_pods(%s): %s", namespace, exc)
            say(blocks=error_block(f"Could not list pods in `{namespace}`: {exc.reason}"))

    @app.command("/pod-describe")
    @require_permission("view_pods")
    def handle_pod_describe(ack, say, command, logger=logger):
        ack()
        args = (command.get("text") or "").split()
        user_id = command["user_id"]
        if not args:
            say(blocks=error_block("Usage: `/pod-describe <pod-name> [namespace]`"))
            return
        pod_name = args[0]
        namespace = args[1] if len(args) > 1 else get_user_namespace(user_id)
        try:
            pod = k8s.get_pod(pod_name, namespace)
            st = pod.status
            phase = (st.phase if st else "Unknown") or "Unknown"
            node = pod.spec.node_name or "unscheduled"
            containers = [c.name for c in pod.spec.containers]
            restarts = sum(
                (cs.restart_count or 0) for cs in (st.container_statuses or [])
            ) if st else 0
            text = (
                f"*Pod* `{pod_name}` in `{namespace}`\n"
                f"Phase: {phase}  |  Node: `{node}`\n"
                f"Containers: {', '.join(f'`{c}`' for c in containers)}\n"
                f"Total restarts: {restarts}"
            )
            say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}])
        except ApiException as exc:
            say(blocks=error_block(f"`{pod_name}` not found in `{namespace}`: {exc.reason}"))

    @app.command("/pod-pin")
    @require_permission("view_pods")
    def handle_pod_pin(ack, say, command):
        ack()
        pod_name = (command.get("text") or "").strip()
        if not pod_name:
            say(blocks=error_block("Usage: `/pod-pin <pod-name>`"))
            return
        pin_pod(command["user_id"], pod_name)
        say(blocks=success_block(f"Pinned `{pod_name}` to your list."))

    @app.command("/pod-unpin")
    @require_permission("view_pods")
    def handle_pod_unpin(ack, say, command):
        ack()
        pod_name = (command.get("text") or "").strip()
        if not pod_name:
            say(blocks=error_block("Usage: `/pod-unpin <pod-name>`"))
            return
        removed = unpin_pod(command["user_id"], pod_name)
        if removed:
            say(blocks=success_block(f"Unpinned `{pod_name}`."))
        else:
            say(blocks=error_block(f"`{pod_name}` was not in your pin list."))

    @app.command("/pod-pins")
    @require_permission("view_pods")
    def handle_pod_pins(ack, say, command):
        ack()
        pins = get_pinned_pods(command["user_id"])
        if not pins:
            say(text="You have no pinned pods.")
            return
        text = "*Your pinned pods:*\n" + "\n".join(f"  • `{p}`" for p in pins)
        say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}])
