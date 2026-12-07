"""Tool implementation for get_capi_controller_health."""

import json

from ..functions import get_capi_controller_health as _get_capi_controller_health
from ..mcp_main import capi_tool


@capi_tool
async def get_capi_controller_health(namespaces: str = "") -> str:
    """Show the health of the Cluster API (CAPI) controllers.

    Exists only when the server sets CAPI_KUBECONFIG. Checks capi-system,
    capo-system and the kubeadm bootstrap and control-plane providers by
    default: Deployment readiness plus Pod phase, restarts and
    waiting or terminated reasons. Only get and list calls are made.

    Args:
        namespaces: Comma-separated namespaces to check (default: the CAPI
            controller namespaces, or CAPI_CONTROLLER_NAMESPACES)

    Returns:
        JSON string with per-namespace controller health, or success=false
        with error_type (not_configured, unreachable, forbidden_or_scope or
        error).
    """
    names = [n.strip() for n in namespaces.split(',') if n.strip()] or None
    result = _get_capi_controller_health(namespaces=names)
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)
