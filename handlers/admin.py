"""
Slash-command handlers for Quarterdeck administration.

Commands
--------
/qd-grant @user <role>  – grant a role to a Slack user
/qd-revoke @user        – remove a Slack user's role
/qd-roles               – list all users and their roles
/qd-whoami              – show your own role
"""
from __future__ import annotations

import logging
import re

from slack_bolt import App

from k8s.slack_utils import error_block, success_block
from state.roles import (
    VALID_ROLES,
    admin_count,
    all_roles,
    get_role,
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
