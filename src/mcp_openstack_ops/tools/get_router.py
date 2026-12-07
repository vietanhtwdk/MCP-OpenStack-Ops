"""Tool implementation for get_router."""

import json

from ..functions import get_router as _get_router
from ..mcp_main import (
    logger,
    mcp,
)


@mcp.tool()
async def get_router(router_id: str) -> str:
    """
    Get a single router by ID, admin-scoped across all projects.

    Args:
        router_id: The router's ID

    Returns:
        Router details in JSON format, or success=false with error_type
        ('not_found' or 'forbidden_or_scope') on failure.
    """
    try:
        logger.info(f"Fetching router: {router_id}")
        result = _get_router(router_id)
        return json.dumps(result, separators=(",", ":"), ensure_ascii=False, default=str)
    except Exception as e:
        error_msg = f"Error: Failed to fetch router - {e!s}"
        logger.error(error_msg)
        return error_msg
