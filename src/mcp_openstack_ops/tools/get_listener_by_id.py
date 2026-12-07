"""Tool implementation for get_listener_by_id."""

import json

from ..functions import get_listener_by_id as _get_listener_by_id
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_listener_by_id(listener_id: str) -> str:
    """
    Get a single Octavia listener by its own ID, admin-scoped across all
    projects - unlike get_load_balancer_listeners, which lists listeners
    belonging to a load balancer.

    Args:
        listener_id: The listener's ID

    Returns:
        Listener details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching listener: {listener_id}")
        result = _get_listener_by_id(listener_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch listener - {e!s}"
        logger.error(error_msg)
        return error_msg
