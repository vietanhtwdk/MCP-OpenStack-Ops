"""Tool implementation for get_pool_by_id."""

import json

from ..functions import get_pool_by_id as _get_pool_by_id
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_pool_by_id(pool_id: str) -> str:
    """
    Get a single Octavia pool by its own ID, admin-scoped across all
    projects - unlike get_load_balancer_pools, which lists pools belonging
    to a listener.

    Args:
        pool_id: The pool's ID

    Returns:
        Pool details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching pool: {pool_id}")
        result = _get_pool_by_id(pool_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch pool - {e!s}"
        logger.error(error_msg)
        return error_msg
