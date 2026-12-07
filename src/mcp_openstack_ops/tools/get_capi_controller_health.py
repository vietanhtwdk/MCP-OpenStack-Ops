"""Tool implementation for get_capi_controller_health."""

import json

from ..functions import get_capi_controller_health as _get_capi_controller_health
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_capi_controller_health(namespaces: str = "") -> str:
    """
    Health of the CAPI/CAPO controllers (capi-system, capo-system and the
    kubeadm bootstrap/control-plane providers by default): Deployment
    readiness plus Pod phase, restarts and waiting/terminated reasons.

    Requires CAPI_KUBECONFIG (a kubeconfig for the CAPI management cluster);
    without it the result is success=false, error_type="not_configured".
    Read-only: only get/list calls are made.

    Args:
        namespaces: Comma-separated namespaces to check (default: the CAPI
            controller namespaces, or CAPI_CONTROLLER_NAMESPACES)

    Returns:
        Per-namespace controller health in JSON format.
    """
    try:
        logger.info(f"Checking CAPI controller health (namespaces={namespaces})")
        ns_list = [n.strip() for n in namespaces.split(',') if n.strip()] or None
        result = _get_capi_controller_health(namespaces=ns_list)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to check CAPI controller health - {e!s}"
        logger.error(error_msg)
        return error_msg
