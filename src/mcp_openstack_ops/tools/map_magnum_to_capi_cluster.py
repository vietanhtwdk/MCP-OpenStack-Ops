"""Tool implementation for map_magnum_to_capi_cluster."""

import json

from ..functions import map_magnum_to_capi_cluster as _map_magnum_to_capi_cluster
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def map_magnum_to_capi_cluster(identifier: str) -> str:
    """
    Map between a Magnum cluster and its CAPI cluster name (kube-xxxxx).
    Accepts a Magnum UUID, a Magnum name, or the CAPI cluster name. When
    CAPI_KUBECONFIG is configured it also confirms the Cluster object exists
    on the management cluster; otherwise that check is skipped (the mapping
    itself only needs OpenStack access).

    Args:
        identifier: Magnum cluster UUID/name, or CAPI cluster name

    Returns:
        The mapping in JSON format.
    """
    try:
        logger.info(f"Mapping Magnum/CAPI cluster: {identifier}")
        result = _map_magnum_to_capi_cluster(identifier)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to map Magnum cluster to CAPI cluster - {e!s}"
        logger.error(error_msg)
        return error_msg
