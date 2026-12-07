"""Tool implementation for get_magnum_capi_mapping."""

import json

from ..functions import map_magnum_to_capi_cluster as _map_magnum_to_capi_cluster
from ..mcp_main import READ_ONLY_TOOL, mcp


@mcp.tool(annotations=READ_ONLY_TOOL)
async def get_magnum_capi_mapping(identifier: str) -> str:
    """Map a Magnum cluster to its Cluster API (CAPI) cluster name (kube-xxxxx).

    Accepts a Magnum cluster UUID or name, or the CAPI cluster name itself.
    The mapping needs only OpenStack access. When the server sets
    CAPI_KUBECONFIG it also confirms that the Cluster object exists on the
    management cluster; otherwise that check is reported as skipped.

    Args:
        identifier: Magnum cluster UUID or name, or CAPI cluster name

    Returns:
        JSON string with the Magnum cluster, capi_cluster_name, namespace and
        exists_on_management_cluster, or success=false with error_type.
    """
    result = _map_magnum_to_capi_cluster(identifier)
    return json.dumps(result, indent=2, ensure_ascii=False, default=str)
