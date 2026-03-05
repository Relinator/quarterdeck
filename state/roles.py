"""
Role-based access control for Quarterdeck.

Roles
-----
admin    – full access including role management
operator – view + scale / restart / deploy
viewer   – read-only (pods, logs, namespaces, deployments)

Permissions
-----------
view_pods, view_logs, view_namespaces, view_deployments
scale, restart, deploy
manage_roles
"""
from __future__ import annotations

import functools
import json
import logging
import os
from pathlib import Path
from typing import Callable, Iterable

logger = logging.getLogger(__name__)

# ── Definitions ───────────────────────────────────────────────────────────────

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {
        "view_pods", "view_logs", "view_namespaces", "view_deployments",
        "scale", "restart", "deploy",
        "manage_roles",
    },
    "operator": {
        "view_pods", "view_logs", "view_namespaces", "view_deployments",
        "scale", "restart", "deploy",
    },
    "viewer": {
        "view_pods", "view_logs", "view_namespaces", "view_deployments",
    },
}

VALID_ROLES = set(ROLE_PERMISSIONS.keys())

# ── Storage ───────────────────────────────────────────────────────────────────

_STATE_DIR = Path(os.getenv("STATE_DIR", "/data"))
_ROLES_FILE = _STATE_DIR / "roles.json"

# slack_user_id -> role
_user_roles: dict[str, str] = {}


def _load() -> None:
    global _user_roles
    if _ROLES_FILE.exists():
        try:
            _user_roles = json.loads(_ROLES_FILE.read_text())
            logger.info("Loaded %d user roles from %s", len(_user_roles), _ROLES_FILE)
        except Exception as exc:
            logger.warning("Could not load roles file: %s", exc)
            _user_roles = {}
    else:
        _user_roles = {}


def _save() -> None:
    _STATE_DIR.mkdir(parents=True, exist_ok=True)
    _ROLES_FILE.write_text(json.dumps(_user_roles, indent=2))


def load_roles() -> None:
    """Call once at startup."""
    _load()


# ── Public API ────────────────────────────────────────────────────────────────

def get_role(user_id: str) -> str | None:
    return _user_roles.get(user_id)


def set_role(user_id: str, role: str) -> None:
    if role not in VALID_ROLES:
        raise ValueError(f"Unknown role '{role}'. Valid: {', '.join(sorted(VALID_ROLES))}")
    _user_roles[user_id] = role
    _save()
    logger.info("Granted role '%s' to %s", role, user_id)


def revoke_role(user_id: str) -> bool:
    """Remove a user's role. Returns True if a role was removed."""
    if user_id in _user_roles:
        del _user_roles[user_id]
        _save()
        logger.info("Revoked role from %s", user_id)
        return True
    return False


def has_permission(user_id: str, permission: str) -> bool:
    role = get_role(user_id)
    if role is None:
        return False
    return permission in ROLE_PERMISSIONS.get(role, set())


def all_roles() -> dict[str, str]:
    """Return a copy of the full user-role mapping."""
    return dict(_user_roles)


def admin_count() -> int:
    return sum(1 for r in _user_roles.values() if r == "admin")


# ── Decorator ─────────────────────────────────────────────────────────────────

def require_permission(permission: str) -> Callable:
    """
    Slack Bolt command handler decorator that checks a user permission.

    Usage::

        @app.command("/scale")
        @require_permission("scale")
        def handle_scale(ack, say, command):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Extract ack and say from positional or keyword args
            ack = kwargs.get("ack") or next(
                (a for a in args if callable(a) and a.__name__ == "ack"), None
            )
            say = kwargs.get("say")
            command = kwargs.get("command", {})
            user_id = command.get("user_id", "")

            if not has_permission(user_id, permission):
                if ack:
                    ack()
                if say:
                    say(
                        blocks=[
                            {
                                "type": "section",
                                "text": {
                                    "type": "mrkdwn",
                                    "text": (
                                        f":no_entry: You don't have the `{permission}` permission. "
                                        f"Ask an admin to grant you the appropriate role."
                                    ),
                                },
                            }
                        ]
                    )
                return
            return func(*args, **kwargs)
        return wrapper
    return decorator
