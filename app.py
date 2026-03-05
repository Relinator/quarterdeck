"""
Quarterdeck – Slack bot for Kubernetes operations on OCI OKE.

Entry point. Initialises the Slack Bolt app in Socket Mode and registers
all command handlers.
"""
import logging
import os

from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)-8s %(name)s – %(message)s",
)
logger = logging.getLogger(__name__)

# ── Kubernetes client ─────────────────────────────────────────────────────────
from k8s.client import init_k8s_client

init_k8s_client()

# ── Persistent state ──────────────────────────────────────────────────────────
from state.pod_store import load_pod_store
from state.roles import load_roles

load_roles()
load_pod_store()

# ── Slack app ─────────────────────────────────────────────────────────────────
app = App(token=os.environ["SLACK_BOT_TOKEN"])

# ── Register handlers ─────────────────────────────────────────────────────────
from handlers.admin import register_admin_handlers
from handlers.deployments import register_deployment_handlers
from handlers.logs import register_log_handlers
from handlers.namespaces import register_namespace_handlers
from handlers.operations import register_operation_handlers
from handlers.pods import register_pod_handlers

register_pod_handlers(app)
register_log_handlers(app)
register_namespace_handlers(app)
register_operation_handlers(app)
register_deployment_handlers(app)
register_admin_handlers(app)

logger.info("All handlers registered.")

# ── Start ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    handler = SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    logger.info("Quarterdeck starting (Socket Mode)…")
    handler.start()
