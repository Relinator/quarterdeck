"""
Slash-command handlers for Quarterdeck administration.

Commands
--------
/qd-grant @user <role>  – grant a role to a Slack user
/qd-revoke @user        – remove a Slack user's role
/qd-roles               – list all users and their roles
/qd-whoami              – show your own role
/help                   – show available commands based on your role
"""
from __future__ import annotations

import logging
import re

from slack_bolt import App

from k8s.slack_utils import error_block, success_block
from state.roles import (
    ROLE_PERMISSIONS,
    VALID_ROLES,
    admin_count,
    all_roles,
    get_role,
    has_permission,
    require_permission,
    revoke_role,
    set_role,
)

logger = logging.getLogger(__name__)

_MENTION_RE = re.compile(r"<@([A-Z0-9]+)(?:\|[^>]+)?>")


def _extract_user_id(text: str) -> str | None:
    """Parse a Slack user mention like <@U12345|name> and return the ID."""
    m = _MENTION_RE.search(text)
    return m.group(1) if m else None


def register_admin_handlers(app: App) -> None:

    @app.command("/qd-grant")
    @require_permission("manage_roles")
    def handle_grant(ack, say, command, logger=logger):
        ack()
        text = (command.get("text") or "").strip()
        tokens = text.split()
        if len(tokens) < 2:
            say(blocks=error_block(
                f"Usage: `/qd-grant @user <role>`\nValid roles: {', '.join(sorted(VALID_ROLES))}"
            ))
            return

        target_id = _extract_user_id(tokens[0]) or tokens[0]
        role = tokens[1].lower()

        try:
            set_role(target_id, role)
            say(blocks=success_block(f"Granted role `{role}` to <@{target_id}>."))
        except ValueError as exc:
            say(blocks=error_block(str(exc)))

    @app.command("/qd-revoke")
    @require_permission("manage_roles")
    def handle_revoke(ack, say, command, logger=logger):
        ack()
        text = (command.get("text") or "").strip()
        if not text:
            say(blocks=error_block("Usage: `/qd-revoke @user`"))
            return

        target_id = _extract_user_id(text) or text

        # Guard: don't let the last admin revoke themselves.
        current_role = get_role(target_id)
        if current_role == "admin" and admin_count() <= 1:
            say(blocks=error_block(
                "Cannot revoke the last admin. Grant another user admin first."
            ))
            return

        removed = revoke_role(target_id)
        if removed:
            say(blocks=success_block(f"Revoked role from <@{target_id}>."))
        else:
            say(blocks=error_block(f"<@{target_id}> has no role to revoke."))

    @app.command("/qd-roles")
    @require_permission("manage_roles")
    def handle_roles(ack, say, command):
        ack()
        roles = all_roles()
        if not roles:
            say(text="No roles have been granted yet.")
            return
        lines = [f"  • <@{uid}>  →  `{role}`" for uid, role in sorted(roles.items())]
        say(blocks=[{
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*Quarterdeck roles:*\n" + "\n".join(lines)},
        }])

    @app.command("/qd-whoami")
    def handle_whoami(ack, say, command):
        ack()
        user_id = command["user_id"]
        role = get_role(user_id)
        if role:
            say(blocks=[{
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"You have the `{role}` role."},
            }])
        else:
            say(blocks=[{
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        "You don't have a Quarterdeck role yet. "
                        "Ask an admin to grant you one with `/qd-grant`."
                    ),
                },
            }])
    @app.command("/help")
    def handle_help(ack, say, command):
        ack()
        user_id = command["user_id"]
        role = get_role(user_id)
        
        # Define commands by permission with descriptions
        command_list = [
            # Viewer commands
            ("view_pods", "/pods [namespace]", "List pods with status"),
            ("view_pods", "/pod-describe <pod> [namespace]", "Describe a pod"),
            ("view_pods", "/pod-logs <pod> [--namespace ns] [--lines n] [--container c]", "Fetch pod logs"),
            ("view_pods", "/pod-pin <pod>", "Pin a pod to your quick list"),
            ("view_pods", "/pod-unpin <pod>", "Unpin a pod"),
            ("view_pods", "/pod-pins", "Show your pinned pods"),
            ("view_namespaces", "/namespaces", "List all namespaces"),
            ("view_namespaces", "/use-ns <namespace>", "Set your default namespace"),
            ("view_namespaces", "/my-ns", "Show your current default namespace"),
            ("view_deployments", "/deployments [namespace]", "List deployments with status"),
            ("view_deployments", "/deployment-describe <deployment> [namespace]", "Describe a deployment"),
            # Operator commands
            ("scale", "/scale <deployment> <replicas> [namespace]", "Scale a deployment"),
            ("restart", "/restart <deployment> [namespace]", "Rollout restart a deployment"),
            ("deploy", "/deploy <deployment> <image> [namespace]", "Update container image"),
            # Admin commands
            ("manage_roles", "/qd-grant @user <role>", "Grant a role"),
            ("manage_roles", "/qd-revoke @user", "Revoke a role"),
            ("manage_roles", "/qd-roles", "List all user roles"),
        ]
        
        # Build the help message
        if not role:
            text = (
                ":information_source: *Quarterdeck Help*\n\n"
                "You don't have a role yet. Ask an admin to grant you one with `/qd-grant`.\n\n"
                "*Available to everyone:*\n"
                "  • `/qd-whoami` — Show your role\n"
                "  • `/help` — Show this help message\n\n"
                f"*Available roles:* {', '.join(f'`{r}`' for r in sorted(VALID_ROLES))}"
            )
        else:
            # Filter commands by what the user has permission for
            viewer_cmds = []
            operator_cmds = []
            admin_cmds = []
            
            for perm, cmd, desc in command_list:
                if has_permission(user_id, perm):
                    entry = f"  • `{cmd}` — {desc}"
                    if perm in ["view_pods", "view_namespaces", "view_deployments"]:
                        viewer_cmds.append(entry)
                    elif perm in ["scale", "restart", "deploy"]:
                        operator_cmds.append(entry)
                    elif perm == "manage_roles":
                        admin_cmds.append(entry)
            
            text = f":information_source: *Quarterdeck Help* — Your role: `{role}`\n\n"
            
            if viewer_cmds:
                text += "*Viewing & Inspection:*\n" + "\n".join(viewer_cmds) + "\n\n"
            
            if operator_cmds:
                text += "*Operations:*\n" + "\n".join(operator_cmds) + "\n\n"
            
            if admin_cmds:
                text += "*Administration:*\n" + "\n".join(admin_cmds) + "\n\n"
            
            text += "*Utility:*\n  • `/qd-whoami` — Show your role\n  • `/help` — Show this help message"
        
        say(blocks=[{
            "type": "section",
            "text": {"type": "mrkdwn", "text": text},
        }])