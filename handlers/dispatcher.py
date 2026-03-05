"""
Command dispatcher for /qd <subcommand> [args].

Routes all Quarterdeck commands through a single slash command.
"""
from __future__ import annotations

import logging

from slack_bolt import App

from k8s.slack_utils import error_block
from state.roles import get_role, has_permission

logger = logging.getLogger(__name__)


def register_dispatcher(app: App) -> None:
    """Register the main /qd command dispatcher."""
    
    # Import all handler modules
    from handlers.admin import (
        handle_grant,
        handle_help,
        handle_revoke,
        handle_roles,
        handle_whoami,
    )
    from handlers.deployments import (
        handle_deployment_describe,
        handle_deployments,
    )
    from handlers.logs import handle_logs
    from handlers.namespaces import (
        handle_my_ns,
        handle_namespaces,
        handle_use_ns,
    )
    from handlers.operations import (
        handle_deploy,
        handle_restart,
        handle_scale,
    )
    from handlers.pods import (
        handle_pod_describe,
        handle_pod_pin,
        handle_pod_pins,
        handle_pod_unpin,
        handle_pods,
    )

    # Command routing table: subcommand -> (handler, permission_required)
    # Permission of None means available to everyone
    COMMANDS = {
        # Pod commands
        "pods": (handle_pods, "view_pods"),
        "pod-describe": (handle_pod_describe, "view_pods"),
        "pod-pin": (handle_pod_pin, "view_pods"),
        "pod-unpin": (handle_pod_unpin, "view_pods"),
        "pod-pins": (handle_pod_pins, "view_pods"),
        # Log commands
        "logs": (handle_logs, "view_logs"),
        "pod-logs": (handle_logs, "view_logs"),  # alias
        # Namespace commands
        "namespaces": (handle_namespaces, "view_namespaces"),
        "use-ns": (handle_use_ns, "view_namespaces"),
        "my-ns": (handle_my_ns, "view_namespaces"),
        # Deployment commands
        "deployments": (handle_deployments, "view_deployments"),
        "deployment-describe": (handle_deployment_describe, "view_deployments"),
        # Operation commands
        "scale": (handle_scale, "scale"),
        "restart": (handle_restart, "restart"),
        "deploy": (handle_deploy, "deploy"),
        # Admin commands
        "grant": (handle_grant, "manage_roles"),
        "revoke": (handle_revoke, "manage_roles"),
        "roles": (handle_roles, "manage_roles"),
        "whoami": (handle_whoami, None),
        "help": (handle_help, None),
    }

    @app.command("/qd")
    def dispatch_qd_command(ack, say, command):
        ack()
        
        text = (command.get("text") or "").strip()
        user_id = command["user_id"]
        
        # Default to help if no subcommand provided
        if not text:
            text = "help"
        
        # Parse subcommand and remaining args
        parts = text.split(maxsplit=1)
        subcommand = parts[0].lower()
        remaining_text = parts[1] if len(parts) > 1 else ""
        
        # Look up the handler
        if subcommand not in COMMANDS:
            say(blocks=error_block(
                f"Unknown command: `{subcommand}`\n"
                f"Try `/qd help` to see available commands."
            ))
            return
        
        handler, permission = COMMANDS[subcommand]
        
        # Check permission if required
        if permission and not has_permission(user_id, permission):
            say(blocks=error_block(
                f":no_entry: You don't have the `{permission}` permission. "
                f"Ask an admin to grant you the appropriate role."
            ))
            return
        
        # Create a modified command dict with the remaining text
        modified_command = dict(command)
        modified_command["text"] = remaining_text
        
        # Call the handler
        try:
            handler(ack=lambda: None, say=say, command=modified_command, logger=logger)
        except Exception as exc:
            logger.exception("Error handling /qd %s", subcommand)
            say(blocks=error_block(f"Error executing command: {exc}"))
