"""Tool implementation for get_magnum_cluster."""

import json

from ..functions import get_magnum_cluster as _get_magnum_cluster
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_magnum_cluster(cluster: str) -> str:
    """
    Get one Magnum cluster by UUID or name: status/status_reason, health
    detail, addresses, labels plus labels_added/overridden/skipped (how the
    cluster's labels differ from its template), template and nodegroup summary.

    Args:
        cluster: Cluster UUID or name

    Returns:
        Cluster details in JSON format, or success=false with error_type
        (not_found / forbidden_or_scope).
    """
    try:
        logger.info(f"Fetching Magnum cluster: {cluster}")
        result = _get_magnum_cluster(cluster)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch Magnum cluster - {e!s}"
        logger.error(error_msg)
        return error_msg
