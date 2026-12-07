"""Tool implementation for list_magnum_nodegroups."""

import json

from ..functions import list_magnum_nodegroups as _list_magnum_nodegroups
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def list_magnum_nodegroups(cluster: str) -> str:
    """
    List the nodegroups of a Magnum cluster (role, node counts, status, flavor).

    Args:
        cluster: Cluster UUID or name

    Returns:
        Nodegroups in JSON format.
    """
    try:
        logger.info(f"Listing Magnum nodegroups for cluster: {cluster}")
        result = _list_magnum_nodegroups(cluster)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to list Magnum nodegroups - {e!s}"
        logger.error(error_msg)
        return error_msg
