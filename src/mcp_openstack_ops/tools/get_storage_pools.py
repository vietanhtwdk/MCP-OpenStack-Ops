"""Tool implementation for get_storage_pools."""

import json

from ..functions import get_storage_pools as _get_storage_pools
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_storage_pools() -> str:
    """
    Get Cinder backend storage pools with capacity/capability details -
    equivalent to `cinder get-pools --detail`.

    Use when checking backend storage capacity/health across the cluster's
    Cinder backends.

    Returns:
        List of storage pools in JSON format.
    """
    try:
        logger.info("Fetching storage pools")
        result = _get_storage_pools()
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch storage pools - {e!s}"
        logger.error(error_msg)
        return error_msg
