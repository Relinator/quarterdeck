"""
Lightweight persistent store for user preferences and pod watch lists.

Backed by a JSON file on the PVC.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_STATE_DIR = Path(os.getenv("STATE_DIR", "/data"))
_STORE_FILE = _STATE_DIR / "pod_store.json"

_DEFAULT: dict[str, Any] = {
    "user_namespaces": {},   # user_id -> namespace
    "pinned_pods": {},        # user_id -> [pod_name, ...]
}

_data: dict[str, Any] = {}


def _load() -> None:
    global _data
    if _STORE_FILE.exists():
        try:
            _data = json.loads(_STORE_FILE.read_text())
            logger.info("Pod store loaded from %s", _STORE_FILE)
        except Exception as exc:
            logger.warning("Could not read pod store: %s. Starting fresh.", exc)
            _data = dict(_DEFAULT)
    else:
        _data = dict(_DEFAULT)


def _save() -> None:
    _STATE_DIR.mkdir(parents=True, exist_ok=True)
    _STORE_FILE.write_text(json.dumps(_data, indent=2))


def load_pod_store() -> None:
    """Call once at startup."""
    _load()


# ── Namespace preferences ─────────────────────────────────────────────────────

_DEFAULT_NAMESPACE = os.getenv("DEFAULT_NAMESPACE", "default")


def get_user_namespace(user_id: str) -> str:
    return _data.get("user_namespaces", {}).get(user_id, _DEFAULT_NAMESPACE)


def set_user_namespace(user_id: str, namespace: str) -> None:
    _data.setdefault("user_namespaces", {})[user_id] = namespace
    _save()
    logger.debug("User %s default namespace -> %s", user_id, namespace)


# ── Pinned pods ───────────────────────────────────────────────────────────────

def get_pinned_pods(user_id: str) -> list[str]:
    return list(_data.get("pinned_pods", {}).get(user_id, []))


def pin_pod(user_id: str, pod_name: str) -> None:
    pins = _data.setdefault("pinned_pods", {}).setdefault(user_id, [])
    if pod_name not in pins:
        pins.append(pod_name)
        _save()


def unpin_pod(user_id: str, pod_name: str) -> bool:
    pins = _data.get("pinned_pods", {}).get(user_id, [])
    if pod_name in pins:
        pins.remove(pod_name)
        _save()
        return True
    return False
