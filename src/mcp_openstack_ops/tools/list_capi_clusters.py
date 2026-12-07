"""Tool implementation for list_capi_clusters."""

import json

from ..functions import list_capi_clusters as _list_capi_clusters
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_capi_clusters(namespace: str | None = None) -> str:
    """
    List Cluster API (CAPI) Cluster objects on the management cluster with
    phase, readiness conditions and failure reasons. With Magnum's CAPI
    driver this is where the real state of each Kubernetes cluster lives.

    Requires CAPI_KUBECONFIG (a kubeconfig for the CAPI management cluster);
    without it the result is success=false, error_type="not_configured".
    Read-only: only get/list calls are made.

    Args:
        namespace: Namespace to list (default: CAPI_NAMESPACE, else magnum-system)

    Returns:
        CAPI clusters in JSON format.
    """
    try:
        logger.info(f"Listing CAPI clusters (namespace={namespace})")
        result = _list_capi_clusters(namespace=namespace)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to list CAPI clusters - {e!s}"
        logger.error(error_msg)
        return error_msg
