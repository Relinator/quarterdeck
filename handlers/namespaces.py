"""
Command handlers for namespace management.

Commands
--------
/qd namespaces               – list all namespaces
/qd use-ns <namespace>       – set your default namespace
/qd my-ns                    – show your current default namespace
"""
from __future__ import annotations

import logging

from kubernetes.client.rest import ApiException

from k8s import client as k8s
from k8s.slack_utils import error_block, namespaces_blocks, success_block
from state.pod_store import get_user_namespace, set_user_namespace

logger = logging.getLogger(__name__)


def handle_namespaces(ack, say, command, logger=logger):
    try:
        namespaces = k8s.list_namespaces()
        say(blocks=namespaces_blocks(namespaces))
    except ApiException as exc:
        logger.error("list_namespaces: %s", exc)
        say(blocks=error_block(f"Could not list namespaces: {exc.reason}"))


def handle_use_ns(ack, say, command):
    namespace = (command.get("text") or "").strip()
    if not namespace:
        say(blocks=error_block("Usage: `/qd use-ns <namespace>`"))
        return
    set_user_namespace(command["user_id"], namespace)
    say(blocks=success_block(f"Your default namespace is now `{namespace}`."))


def handle_my_ns(ack, say, command):
    ns = get_user_namespace(command["user_id"])
    say(blocks=[{
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"Your default namespace: `{ns}`"},
    }])
