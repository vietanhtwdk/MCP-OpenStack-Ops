"""Tool implementation for get_capi_cluster."""

import json

from ..functions import get_capi_cluster as _get_capi_cluster
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_capi_cluster(cluster: str, namespace: str | None = None) -> str:
    """
    Full CAPI status for one cluster: Cluster, OpenStackCluster,
    KubeadmControlPlane and Machine objects, each with conditions and
    failure reasons (failing_conditions lists every non-True condition).

    Use to find why a Magnum cluster is stuck or unhealthy.

    Requires CAPI_KUBECONFIG (a kubeconfig for the CAPI management cluster);
    without it the result is success=false, error_type="not_configured".
    Read-only: only get/list calls are made.

    Args:
        cluster: CAPI cluster name (kube-xxxxx) or a Magnum cluster UUID/name
        namespace: Namespace (default: CAPI_NAMESPACE, else magnum-system)

    Returns:
        Cluster status in JSON format.
    """
    try:
        logger.info(f"Fetching CAPI cluster: {cluster}")
        result = _get_capi_cluster(cluster, namespace=namespace)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch CAPI cluster - {e!s}"
        logger.error(error_msg)
        return error_msg
