"""Tool implementation for get_magnum_nodegroup."""

import json

from ..functions import get_magnum_nodegroup as _get_magnum_nodegroup
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_magnum_nodegroup(cluster: str, nodegroup: str) -> str:
    """
    Get one nodegroup of a Magnum cluster, including status_reason and labels.

    Args:
        cluster: Cluster UUID or name
        nodegroup: Nodegroup UUID or name

    Returns:
        Nodegroup details in JSON format, or success=false with error_type.
    """
    try:
        logger.info(f"Fetching Magnum nodegroup {nodegroup} of cluster {cluster}")
        result = _get_magnum_nodegroup(cluster, nodegroup)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch Magnum nodegroup - {e!s}"
        logger.error(error_msg)
        return error_msg
