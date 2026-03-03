"""
Slash-command handler for pod log retrieval.

Commands
--------
/pod-logs <pod> [--namespace ns] [--lines n] [--container c]
"""
from __future__ import annotations

import logging
import os
import re

from kubernetes.client.rest import ApiException
from slack_bolt import App

from k8s import client as k8s
from k8s.slack_utils import error_block, logs_blocks
from state.pod_store import get_user_namespace
from state.roles import require_permission

logger = logging.getLogger(__name__)

_MAX_LINES = int(os.getenv("MAX_LOG_LINES", "500"))


def _parse_args(text: str) -> tuple[str, str | None, int, str | None]:
    """
    Parse `/pod-logs` argument string.

    Returns (pod_name, namespace_or_None, tail_lines, container_or_None).
    """
    tokens = text.split()
    if not tokens:
        return "", None, 100, None

    pod_name = tokens[0]
    namespace: str | None = None
    lines = 100
    container: str | None = None

    it = iter(tokens[1:])
    for tok in it:
        if tok in ("--namespace", "-n"):
            namespace = next(it, None)
        elif tok in ("--lines", "-l"):
            raw = next(it, "100")
            try:
                lines = min(int(raw), _MAX_LINES)
            except ValueError:
                lines = 100
        elif tok in ("--container", "-c"):
            container = next(it, None)

    return pod_name, namespace, lines, container


def register_log_handlers(app: App) -> None:

    @app.command("/pod-logs")
    @require_permission("view_logs")
    def handle_pod_logs(ack, say, command, logger=logger):
        ack()
        text = (command.get("text") or "").strip()
        if not text:
            say(blocks=error_block(
                "Usage: `/pod-logs <pod> [--namespace ns] [--lines n] [--container c]`"
            ))
            return

        pod_name, namespace, lines, container = _parse_args(text)
        if not pod_name:
            say(blocks=error_block("Pod name is required."))
            return

        namespace = namespace or get_user_namespace(command["user_id"])

        try:
            raw_logs = k8s.get_pod_logs(
                name=pod_name,
                namespace=namespace,
                container=container,
                tail_lines=lines,
            )
            say(blocks=logs_blocks(pod_name, raw_logs or "(no output)", namespace, lines))
        except ApiException as exc:
            logger.error("get_pod_logs(%s/%s): %s", namespace, pod_name, exc)
            say(blocks=error_block(
                f"Could not fetch logs for `{pod_name}` in `{namespace}`: {exc.reason}"
            ))
